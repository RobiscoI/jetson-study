"""GPU 라이브러리(libspecgpu.so)의 시험. Orin에서 build.sh로 빌드한 뒤 돌린다.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/spec-gpu/tests -v

GPU가 없는 PC에서는 라이브러리를 빌드하지 않으므로 건너뛴다. 젯슨(aarch64)에서 라이브러리가 없으면 실패다.
"""
import ctypes
import os
import platform
import subprocess
import sys
import tempfile
import threading
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import compare  # noqa: E402
from compare import BLOCK, OVERLAPS, SIZES, allframes, noise, pieces, specgpu, tone  # noqa: E402

LIMIT_DB = 0.01                # NFR-01


def setUpModule():
    if platform.machine() != "aarch64" and not os.path.exists(specgpu.library_path()):
        raise unittest.SkipTest("이 PC에는 libspecgpu.so가 없음(젯슨에서 빌드한다)")
    specgpu.load()


class TestKnownLevels(unittest.TestCase):
    """기준 구현 없이, 손으로 셈한 값과 견준다."""

    def test_full_scale_tone_is_0_dbfs(self):
        """진폭이 full_scale인 톤은 0 dBFS이고, 양의 주파수는 가운데의 오른쪽에 온다."""
        for nfft in SIZES:
            got = compare.on_gpu(tone(100.0 / nfft, 2047.0, 3 * nfft), nfft, 50, 2047.0)
            self.assertEqual((int(np.argmax(got.avg)), int(np.argmax(got.peak))), (nfft // 2 + 100,) * 2)
            self.assertAlmostEqual(float(got.avg.max()), 0.0, delta=0.01)
            self.assertAlmostEqual(float(got.peak.max()), 0.0, delta=0.01)

    def test_half_scale_tone_below_centre(self):
        got = compare.on_gpu(tone(-1.0 / 8, 1024.0, 4096), 4096, 0, 2048.0)
        self.assertEqual((got.frames, int(np.argmax(got.avg))), (1, 2048 - 512))
        self.assertAlmostEqual(float(got.avg[1536]), -6.0206, delta=0.01)

    def test_silence_is_the_floor(self):
        got = compare.on_gpu(np.zeros((2048, 2), np.int16), 1024, 50, 2048.0)
        self.assertTrue(np.all(got.avg == -200.0) and np.all(got.peak == -200.0))

    def test_last_sample_counts(self):
        """블록의 마지막 샘플까지 계산에 든다. 그 샘플의 창 값은 sin^2(pi / 1024)로 작아 따로 본다."""
        iq = np.zeros((1024, 2), np.int16)
        iq[-1] = 32767, 0
        want = 20 * np.log10(np.sin(np.pi / 1024) ** 2 / 512)             # 임펄스라 모든 칸이 같다: -154.7 dBFS
        for copy_input in (False, True):
            got = compare.on_gpu(iq, 1024, 0, 32767.0, copy_input=copy_input)
            np.testing.assert_allclose(got.avg, want, atol=0.01, rtol=0, err_msg=str(copy_input))

    def test_short_burst(self):
        """16장 가운데 한 장에만 있는 톤: 평균에서는 12.04 dB 낮고, 최대 유지에서는 제 크기(FR-05)."""
        iq = np.zeros((16 * 1024, 2), np.int16)
        iq[5 * 1024:6 * 1024] = tone(64.0 / 1024, 1024.0, 1024)
        got = compare.on_gpu(iq, 1024, 0, 2048.0)
        self.assertEqual(got.frames, 16)
        self.assertAlmostEqual(float(got.peak[512 + 64]), -6.0206, delta=0.01)
        self.assertAlmostEqual(float(got.avg[512 + 64]), -6.0206 - 12.0412, delta=0.01)


class TestAccuracy(unittest.TestCase):
    """-100 dBFS 이상인 칸에서 기준 구현과 0.01 dB 안(NFR-01). FFT 크기 셋 x 겹침 셋(FR-04) x 입력 아홉 가지."""

    def check(self, copy_input):
        for nfft in SIZES:
            for name, iq, full_scale in compare.signals(nfft, 5 * BLOCK):
                for overlap in OVERLAPS:
                    case = "{}점 {}% {}".format(nfft, overlap, name)
                    want = compare.reference(iq, nfft, overlap, full_scale)
                    got = compare.on_gpu(iq, nfft, overlap, full_scale, copy_input=copy_input)
                    self.assertEqual(got.frames, want.frames, case)
                    worst = compare.worst(want, got)
                    self.assertGreaterEqual(min(worst.avg_bins, worst.peak_bins), 3, case)
                    self.assertLessEqual(max(worst.avg_db, worst.peak_db), LIMIT_DB, "{} {}".format(case, worst))

    def test_mapped_input(self):
        self.check(False)

    def test_copied_input(self):
        self.check(True)

    def test_next_to_a_loud_tone(self):
        """0 dBFS에 가까운 톤과 함께 있는 -100 dBFS 근처의 칸. 단정밀도 FFT의 오차가 드러나는 곳이다.

        20장 이상 합친 평균은 0.01 dB 안이다. 최대 유지는 가장 큰 칸에서 85 dB 안쪽만 0.01 dB 안이고, 그보다 작은 칸은
        넘을 수 있다(NFR-01을 채우지 못하는 조건. 측정 기록에 적는다). 그런 칸은 0.05 dB를 넘지 않는지만 본다. 0.05는 이
        입력에서 잰 가장 큰 값 0.029보다 조금 큰 값으로, 더 나빠지는 것을 잡으려는 것이지 요구사항의 기준이 아니다.
        """
        for nfft in SIZES:
            for name, iq, full_scale in compare.loud_tones(nfft, 5 * BLOCK):
                for overlap in OVERLAPS:
                    case = "{}점 {}% {}".format(nfft, overlap, name)
                    want = compare.reference(iq, nfft, overlap, full_scale)
                    self.assertGreater(want.avg.max(), -2.0, case)               # 입력이 정말 까다로운가
                    self.assertGreater(np.count_nonzero((want.peak >= -100.0) & (want.peak < -85.0)), nfft // 10, case)
                    got = compare.on_gpu(iq, nfft, overlap, full_scale)
                    every = compare.worst(want, got)
                    near = compare.worst(want, got, want.peak.max() - compare.NEAR_DB)
                    self.assertLessEqual(max(every.avg_db, near.peak_db), LIMIT_DB, "{} {} {}".format(case, every, near))
                    self.assertLessEqual(every.peak_db, 0.05, "{} {}".format(case, every))

    def test_compare_sees_extra_peaks(self):
        """견주는 도구의 확인: 기준에는 없고 GPU에만 있는 봉우리도 차이로 본다."""
        want = compare.reference(tone(0.125, 1000.0, 4096), 1024, 0, 2048.0)
        avg = want.avg.copy()
        avg[100] = -60.0
        self.assertGreater(compare.worst(want, want._replace(avg=avg)).avg_db, 100.0)
        self.assertEqual(compare.worst(want, want)[:2], (0.0, 0.0))

    def test_many_frames(self):
        """백만 장을 합쳐도 평균이 밀리지 않는다(합은 배정밀도).

        톤의 주기(8샘플)가 hop을 나누어 모든 프레임이 똑같으므로, 몇 장을 합치든 평균이 같아야 한다.
        진폭 1000은 전력의 유효숫자가 길어, 단정밀도로 더하면 장 수가 늘수록 평균이 밀린다.
        """
        block = tone(1.0 / 8, 1000.0, BLOCK)
        with specgpu.SpecGpu(1024, 256, 2048.0, BLOCK) as gpu:
            gpu.push(block)
            few = gpu.take()
            for _ in range(4000):
                gpu.push(block)
            many = gpu.take()
        self.assertEqual((few.frames, many.frames), (253, 4000 * 256))
        self.assertAlmostEqual(float(few.avg[512 + 128]), 20 * np.log10(1000.0 / 2048.0), delta=0.01)
        self.assertAlmostEqual(float(many.avg[512 + 128]), float(few.avg[512 + 128]), delta=3e-6)


class TestSplit(unittest.TestCase):
    def test_any_split_gives_the_same_result(self):
        """같은 입력을 어떻게 쪼개 넣어도 프레임 수와 결과가 같다(FR-06). 프레임 수는 (n - nfft) / hop의 몫 + 1."""
        iq = tone(0.21, 6000.0, 100000) + noise(100000, 300.0)
        for nfft in SIZES:
            for overlap in OVERLAPS:
                hop = allframes.hop_for(nfft, overlap)
                want = compare.reference(iq, nfft, overlap, 32767.0)
                for split in (100000, BLOCK, 1000, [1, 4999, 77, 20011], [nfft, hop, nfft - 1, nfft + 1]):
                    case = "{}점 {}% 쪼갬 {}".format(nfft, overlap, split)
                    got = compare.on_gpu(iq, nfft, overlap, 32767.0, split)
                    self.assertEqual(got.frames, (100000 - nfft) // hop + 1, case)
                    worst = compare.worst(want, got)
                    self.assertLessEqual(max(worst.avg_db, worst.peak_db), LIMIT_DB, case)

    def test_board_block(self):
        """보드의 블록 하나(65,536샘플), 4096점, 50%: 첫 블록 31장, 그다음부터 32장(docs/chain-budget.md)."""
        block = np.zeros((BLOCK, 2), np.int16)
        done = []
        with specgpu.SpecGpu(4096, 2048, 2048.0, BLOCK) as gpu:
            for _ in range(4):
                gpu.push(block)
                done.append(gpu.counters().frames_done)
        self.assertEqual(done, [31, 63, 95, 127])

    def test_caller_may_reuse_the_buffer(self):
        """넣은 배열을 나중에 덮어써도 남겨 둔 꼬리와 결과는 바뀌지 않는다."""
        iq = noise(3000, 300.0)
        want = compare.reference(iq, 1024, 50, 32767.0)
        buf = iq[:1500].copy()
        with specgpu.SpecGpu(1024, 512, 32767.0, 1500) as gpu:
            gpu.push(buf)
            buf[:] = 30000
            gpu.push(iq[1500:])
            got = gpu.take()
        self.assertLessEqual(max(compare.worst(want, got)[:2]), LIMIT_DB)


class TestTake(unittest.TestCase):
    def test_nothing_yet(self):
        with specgpu.SpecGpu(1024, 512, 2048.0, 2000) as gpu:
            self.assertIsNone(gpu.take())
            gpu.push(np.zeros((1023, 2), np.int16))
            self.assertIsNone(gpu.take())
            gpu.push(np.zeros((1, 2), np.int16))
            self.assertEqual(gpu.take().frames, 1)

    def test_nothing_leaves_the_arrays_alone(self):
        lib = specgpu.load()
        handle, frames = ctypes.c_int32(0), ctypes.c_int64(-1)
        self.assertEqual(lib.sg_create(1024, 512, 2000, 2048.0, 0, ctypes.byref(handle)), 0)
        avg, peak = (ctypes.c_float * 1024)(*[7.0] * 1024), (ctypes.c_float * 1024)(*[8.0] * 1024)
        self.assertEqual(lib.sg_take(handle, avg, peak, ctypes.byref(frames)), 0)
        self.assertEqual((frames.value, set(avg), set(peak)), (0, {7.0}, {8.0}))
        self.assertEqual(lib.sg_destroy(handle), 0)

    def test_take_empties_but_keeps_the_tail(self):
        """꺼내면 누적은 비우지만 꼬리는 남긴다: 꺼내는 자리를 넘는 프레임은 다음 결과에 든다. 계수기는 이어진다."""
        loud, quiet = tone(0.125, 1000.0, 5000), noise(5000, 5.0)
        want = allframes.AllFrames(1024, 512, 2048.0)
        with specgpu.SpecGpu(1024, 512, 2048.0, 5000) as gpu:
            for number, block in enumerate((loud, quiet)):
                want.push(block, 5000 * number)
                gpu.push(block)
                a, b = want.take(), gpu.take()
                self.assertEqual((a.frames, b.frames), ([8, 10][number],) * 2)
                self.assertLessEqual(max(compare.worst(a, b)[:2]), LIMIT_DB)
            self.assertIsNone(gpu.take())
            self.assertEqual(gpu.counters()[:3], (10000, 18, 0))


class TestGap(unittest.TestCase):
    A, B = noise(5000, 300.0, seed=2), noise(7000, 300.0, seed=3)

    def test_no_frame_crosses_a_gap(self):
        """끊긴 자리를 넘는 프레임이 없고, 결과와 버린 샘플 수가 기준 구현과 같다(FR-06)."""
        for overlap in OVERLAPS:
            hop = allframes.hop_for(1024, overlap)
            want = allframes.AllFrames(1024, hop, 32767.0)
            want.push(self.A, 0)
            want.push(self.B, 10000)
            with specgpu.SpecGpu(1024, hop, 32767.0, 7000) as gpu:
                gpu.push(self.A)
                gpu.gap()
                gpu.push(self.B)
                counters, got = gpu.counters(), gpu.take()
            result = want.take()
            self.assertEqual(counters[:3], (12000, want.frames_done, want.samples_unused), overlap)
            self.assertEqual(got.frames, result.frames, overlap)
            self.assertLessEqual(max(compare.worst(result, got)[:2]), LIMIT_DB, overlap)

    def test_unused_samples(self):
        """어느 프레임에도 들지 못하고 버려진 샘플만 센다. 겹침으로 이미 쓴 샘플은 세지 않는다."""
        with specgpu.SpecGpu(1024, 512, 32767.0, 7000) as gpu:
            gpu.gap()                          # 넣은 것이 없으면 버릴 것도 없다
            gpu.push(self.A)                   # 7 x 512 + 1024 = 4608까지 썼다: 392개가 남음
            self.assertEqual(gpu.counters().samples_unused, 0)
            gpu.gap()
            self.assertEqual(gpu.counters().samples_unused, 392)
            gpu.gap()                          # 두 번 불러도 한 번 센다
            self.assertEqual(gpu.counters().samples_unused, 392)
            gpu.push(self.B[:300])             # 프레임 하나도 못 채운 300개
            gpu.gap()
            self.assertEqual(gpu.counters().samples_unused, 692)


    def test_first_sample_from_counters(self):
        """README의 방법: 라이브러리가 주지 않는 '결과의 첫 샘플 번호'를 부르는 쪽이 계수기로 셈한다."""
        rng = np.random.RandomState(7)
        want = allframes.AllFrames(1024, 512, 32767.0)
        results = gaps_inside = 0
        with specgpu.SpecGpu(1024, 512, 32767.0, 4000) as gpu:
            number = 0                                      # 다음 블록의 첫 샘플 번호
            begin, begin_frames, first = 0, 0, None         # 이어진 구간의 시작 번호, 그때의 frames_done, 결과의 첫 샘플
            for _ in range(300):
                if rng.randint(4) == 0:
                    number += rng.randint(1, 9999)
                    gpu.gap()
                    begin, begin_frames = number, gpu.counters().frames_done
                    gaps_inside += first is not None
                block = np.zeros((rng.randint(1, 4000), 2), np.int16)
                before = gpu.counters().frames_done
                gpu.push(block)
                if first is None and gpu.counters().frames_done > before:
                    first = begin + (before - begin_frames) * 512
                want.push(block, number)
                number += len(block)
                if rng.randint(3) == 0:
                    a, b = want.take(), gpu.take()
                    self.assertEqual(a is None, b is None)
                    if a:
                        self.assertEqual((a.first_sample, a.frames), (first, b.frames))
                        results += 1
                        first = None
        self.assertGreater(results, 50)
        self.assertGreater(gaps_inside, 10)                 # 결과 하나의 가운데에서 끊긴 경우도 들었는가


class TestCounters(unittest.TestCase):
    def test_push_time_adds_up(self):
        block = np.zeros((BLOCK, 2), np.int16)
        with specgpu.SpecGpu(4096, 2048, 2048.0, BLOCK) as gpu:
            self.assertEqual(gpu.counters(), (0, 0, 0, 0))
            gpu.push(block)
            first = gpu.counters().push_ns
            gpu.push(block)
            second = gpu.counters().push_ns
        self.assertGreater(first, 1000)             # 1 us보다 짧을 수 없다
        self.assertGreater(second, first)
        self.assertLess(second, 5 * 10 ** 9)        # ns 단위인가

    def test_two_handles_do_not_mix(self):
        a, b = tone(0.125, 1000.0, 9000), noise(9000, 300.0)
        with specgpu.SpecGpu(1024, 512, 2048.0, 3000) as one, specgpu.SpecGpu(4096, 1024, 32767.0, 3000, True) as two:
            for (_, x), (_, y) in zip(pieces(a, 3000), pieces(b, 3000)):
                one.push(x)
                two.push(y)
            got = one.take(), two.take()
        for want, result in zip((compare.reference(a, 1024, 50, 2048.0), compare.reference(b, 4096, 75, 32767.0)), got):
            self.assertEqual(result.frames, want.frames)
            self.assertLessEqual(max(compare.worst(want, result)[:2]), LIMIT_DB)


    def test_new_handle_starts_empty(self):
        """없앤 핸들이 쓰던 GPU 메모리를 다시 받아도 앞의 값이 섞이지 않는다."""
        with specgpu.SpecGpu(1024, 1024, 2048.0, BLOCK):                        # 열려 있는 핸들이 있어야 메모리가 되돌려지지 않는다
            for _ in range(5):
                with specgpu.SpecGpu(1024, 1024, 2048.0, BLOCK) as gpu:         # 꺼내지 않고 없앰
                    gpu.push(tone(0.125, 30000.0, BLOCK))
                got = compare.on_gpu(np.zeros((BLOCK, 2), np.int16), 1024, 0, 2048.0)
                self.assertTrue(np.all(got.avg == -200.0) and np.all(got.peak == -200.0))

    def test_two_threads(self):
        """핸들이 다르면 두 스레드에서 함께 써도 된다(ctypes는 부르는 동안 GIL을 놓는다)."""
        inputs = [(tone(0.125, 1000.0, 10 * BLOCK), 1024, 50), (noise(10 * BLOCK, 300.0), 4096, 75)]
        got = [None, None]

        def work(number):
            iq, nfft, overlap = inputs[number]
            with specgpu.SpecGpu(nfft, allframes.hop_for(nfft, overlap), 32767.0, BLOCK) as gpu:
                for _ in range(10):                     # 겹치는 시간을 늘린다. 마지막 바퀴의 결과만 견준다
                    gpu.take()
                    gpu.gap()
                    for _, part in pieces(iq, BLOCK):
                        gpu.push(part)
                got[number] = gpu.take()

        threads = [threading.Thread(target=work, args=(number,)) for number in range(2)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        for (iq, nfft, overlap), result in zip(inputs, got):
            want = compare.reference(iq, nfft, overlap, 32767.0)
            self.assertEqual(result.frames, want.frames)
            self.assertLessEqual(max(compare.worst(want, result)[:2]), LIMIT_DB)


class TestErrors(unittest.TestCase):
    def setUp(self):
        self.lib = specgpu.load()

    def create(self, nfft=1024, hop=512, max_push=2000, full_scale=2048.0, flags=0):
        handle = ctypes.c_int32(-1)
        code = self.lib.sg_create(nfft, hop, max_push, full_scale, flags, ctypes.byref(handle))
        return code, handle

    def test_create_arguments(self):
        """2 = nfft, 3 = hop, 4 = 그 밖. 실패하면 핸들은 0."""
        cases = [(2, dict(nfft=n)) for n in (0, -1024, 1000, 2048, 8192, 32768)]
        cases += [(3, dict(hop=h)) for h in (0, -512, 1, 128, 511, 2048)]
        cases += [(4, dict(max_push=m)) for m in (0, -1, 2 ** 31 - 1)]
        cases += [(4, dict(full_scale=f)) for f in (0.0, -1.0, float("nan"), float("inf"))]
        cases += [(4, dict(flags=f)) for f in (2, -1)]
        for want, arguments in cases:
            code, handle = self.create(**arguments)
            self.assertEqual((code, handle.value), (want, 0), arguments)
        self.assertEqual(self.lib.sg_create(1024, 512, 2000, 2048.0, 0, None), 4)

    def test_push_too_much_changes_nothing(self):
        iq = noise(2001, 300.0)
        with specgpu.SpecGpu(1024, 512, 32767.0, 2000) as gpu:
            gpu.push(iq[:1500])
            before = gpu.counters()
            with self.assertRaises(specgpu.SpecGpuError) as caught:
                gpu.push(iq)
            self.assertEqual(caught.exception.code, 5)
            self.assertEqual(gpu.counters(), before)
            gpu.push(iq[1500:])                # 그 뒤에도 이어서 쓸 수 있다
            got = gpu.take()
        self.assertLessEqual(max(compare.worst(compare.reference(iq, 1024, 50, 32767.0), got)[:2]), LIMIT_DB)

    def test_other_errors_do_not_stick(self):
        """GPU 메모리가 모자라 만들지 못한 뒤에도, 다른 CUDA 코드가 오류를 남긴 뒤에도, 멀쩡한 핸들은 그대로 돈다."""
        iq = noise(5000, 300.0)
        want = compare.reference(iq, 1024, 50, 32767.0)

        def too_big():
            code, handle = self.create(hop=256, max_push=260000000)                 # GPU 메모리 8.3 GB. 젯슨 전체보다 크다
            self.assertGreaterEqual(code, 1000)
            self.assertEqual(handle.value, 0)

        def elsewhere():
            self.assertNotEqual(ctypes.CDLL("libcudart.so.12").cudaSetDevice(99), 0)

        with specgpu.SpecGpu(1024, 512, 32767.0, 5000) as gpu:
            for spoil in (too_big, elsewhere):
                spoil()
                gpu.push(iq)
                spoil()
                self.assertLessEqual(max(compare.worst(want, gpu.take())[:2]), LIMIT_DB)
                gpu.gap()
            too_big()
            self.assertLessEqual(max(compare.worst(want, compare.on_gpu(iq, 1024, 50, 32767.0))[:2]), LIMIT_DB)

    def test_push_and_take_arguments(self):
        code, handle = self.create()
        self.assertEqual(code, 0)
        iq, out, frames = (ctypes.c_int16 * 4)(), (ctypes.c_float * 1024)(), ctypes.c_int64(0)
        self.assertEqual(self.lib.sg_push(handle, iq, -1), 5)
        self.assertEqual(self.lib.sg_push(handle, None, 2), 4)
        self.assertEqual(self.lib.sg_push(handle, None, 0), 0)          # 0개는 할 일이 없는 것
        self.assertEqual(self.lib.sg_take(handle, None, out, ctypes.byref(frames)), 4)
        self.assertEqual(self.lib.sg_take(handle, out, None, ctypes.byref(frames)), 4)
        self.assertEqual(self.lib.sg_take(handle, out, out, None), 4)
        self.assertEqual(self.lib.sg_counters(handle, None), 4)
        self.assertEqual(self.lib.sg_destroy(handle), 0)

    def test_destroyed_or_unknown_handle(self):
        """없앤 핸들은 새 핸들을 만든 뒤에도 잘못된 핸들이다."""
        code, old = self.create()
        self.assertEqual((code, self.lib.sg_destroy(old)), (0, 0))
        code, new = self.create()
        self.assertEqual(code, 0)
        self.assertNotEqual(old.value, new.value)
        iq, out, frames = (ctypes.c_int16 * 4)(), (ctypes.c_float * 1024)(), ctypes.c_int64(0)
        for bad in (old, ctypes.c_int32(0), ctypes.c_int32(-1), ctypes.c_int32(12345678)):
            self.assertEqual([self.lib.sg_push(bad, iq, 2), self.lib.sg_gap(bad), self.lib.sg_destroy(bad),
                              self.lib.sg_take(bad, out, out, ctypes.byref(frames)),
                              self.lib.sg_counters(bad, ctypes.byref(specgpu._Counters()))], [1] * 5, bad)
        self.assertEqual(self.lib.sg_destroy(new), 0)

    def test_texts(self):
        texts = [self.lib.sg_strerror(code).decode("utf-8") for code in range(8)]
        self.assertEqual(len(set(texts)), 8, texts)
        self.assertIn("out of memory", self.lib.sg_strerror(1002).decode("utf-8"))      # cudaErrorMemoryAllocation
        self.assertIn("cuFFT 오류 5 ", self.lib.sg_strerror(2005).decode("utf-8"))      # CUFFT_INTERNAL_ERROR
        self.assertIn("-3", self.lib.sg_strerror(-3).decode("utf-8"))
        number = ctypes.c_int(0)
        self.assertEqual(ctypes.CDLL("libcufft.so.11").cufftGetVersion(ctypes.byref(number)), 0)       # 예: 11206
        self.assertRegex(self.lib.sg_version().decode("utf-8"), r"^specgpu 1, cuFFT {}\.{}\.{}, GPU [^ ]".format(
            number.value // 1000, number.value // 100 % 10, number.value % 100))

    def test_wrapper_takes_any_layout(self):
        """띄엄띄엄한 배열(예: 두 채널에서 하나를 뗀 것)도 이어진 배열로 만들어 넣는다."""
        iq = noise(6000, 300.0)
        want = compare.reference(iq[::2].copy(), 1024, 50, 32767.0)
        self.assertLessEqual(max(compare.worst(want, compare.on_gpu(iq[::2], 1024, 50, 32767.0, 3000))[:2]), LIMIT_DB)

    def test_wrapper(self):
        with self.assertRaises(specgpu.SpecGpuError) as caught:
            specgpu.SpecGpu(1000, 500, 2048.0, 2000)
        self.assertEqual(caught.exception.code, 2)
        with specgpu.SpecGpu(1024, 512, 2048.0, 2000) as gpu:
            for bad in (np.zeros((10, 2), np.float32), np.zeros(10, np.int16), np.zeros((10, 3), np.int16)):
                with self.assertRaises(ValueError):
                    gpu.push(bad)
        gpu.close()
        with self.assertRaises(specgpu.SpecGpuError) as caught:
            gpu.take()
        self.assertEqual(caught.exception.code, 1)


class TestHeader(unittest.TestCase):
    def test_header_is_plain_c(self):
        """specgpu.h는 C 컴파일러로도 경고 없이 읽힌다(FR-05: C에서 부를 수 있는 함수)."""
        include = os.path.join(HERE, "..", "include")
        with tempfile.TemporaryDirectory() as folder:
            source = os.path.join(folder, "use.c")
            with open(source, "w") as f:
                f.write('#include "specgpu.h"\nint main(void) { sg_handle h; return sg_create(1024, 512, 1, 1.0, SG_INPUT_COPY, &h); }\n')
            subprocess.check_output(["gcc", "-std=c99", "-Wall", "-Wextra", "-pedantic", "-Werror", "-fsyntax-only",
                                     "-I", include, source], stderr=subprocess.STDOUT)


if __name__ == "__main__":
    unittest.main()
