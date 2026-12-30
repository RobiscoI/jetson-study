"""기준 구현 AllFrames(allframes.py)의 시험. 받은 샘플의 모든 프레임을 빠짐없이, 정의대로 계산하는지 본다.

기대값은 손으로 셈한 숫자이거나, 정의를 한 프레임씩 그대로 따라가는 느린 계산(by_definition)이다.
표시기와의 비교는 sw/jetson/iq-viewer의 dsp.spectrum_dbfs를, 변조 신호는 sw/shared/test-vectors/sg-signals를 쓴다.

실행(저장소 최상위에서):  python -m unittest discover -s sw/shared/spec/tests -v
"""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "jetson", "iq-viewer"))
import allframes  # noqa: E402
from iqviewer import dsp  # noqa: E402

VECTORS = os.path.join(HERE, "..", "..", "test-vectors", "sg-signals")
SIZES = (1024, 4096, 16384)
OVERLAPS = (0, 50, 75)


def to_int16(x):
    return np.stack([np.round(x.real), np.round(x.imag)], axis=1).astype(np.int16)


def tone(cycles_per_sample, amplitude, count):
    return to_int16(amplitude * np.exp(2j * np.pi * cycles_per_sample * np.arange(count)))


def noise(count, sigma=300.0, seed=1):
    rng = np.random.RandomState(seed)
    return to_int16(rng.normal(0.0, sigma, count) + 1j * rng.normal(0.0, sigma, count))


def by_definition(iq, nfft, hop, full_scale):
    """설계 문서의 정의를 한 프레임씩 그대로 계산한다(느림). -> 프레임마다의 전력 (프레임 수, nfft). 0 Hz가 가운데."""
    x = iq[:, 0].astype(np.float64) + 1j * iq[:, 1]
    window = 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(nfft) / nfft)
    rows = []
    start = 0
    while start + nfft <= len(x):
        rows.append(np.abs(np.fft.fft(x[start:start + nfft] * window)) ** 2 / (np.sum(window) * full_scale) ** 2)
        start += hop
    return np.fft.fftshift(np.array(rows), axes=1)


def db(power):
    return 10.0 * np.log10(np.maximum(power, 1e-20))


def push_split(frames, iq, size, first_sample=0):
    """iq를 size개씩 잘라 넣는다. size가 목록이면 그 크기들을 되풀이해 쓴다."""
    sizes = [size] if isinstance(size, int) else size
    pos = turn = 0
    while pos < len(iq):
        part = iq[pos:pos + sizes[turn % len(sizes)]]
        frames.push(part, first_sample + pos)
        pos += len(part)
        turn += 1


class TestLevel(unittest.TestCase):
    def test_full_scale_tone_is_0_dbfs(self):
        """진폭이 full_scale인 톤이 칸 가운데에 있으면 그 칸이 0 dBFS. 양의 주파수는 가운데의 오른쪽."""
        frames = allframes.AllFrames(4096, 2048, full_scale=2047.0)
        frames.push(tone(100.0 / 4096, 2047.0, 20000), 0)
        result = frames.take()
        self.assertEqual(int(np.argmax(result.avg)), 2048 + 100)
        self.assertAlmostEqual(result.avg[2148], 0.0, delta=0.01)
        self.assertAlmostEqual(result.peak[2148], 0.0, delta=0.01)

    def test_half_scale_tone_below_centre(self):
        """진폭이 절반이면 -6.02 dBFS. 주파수 -fs/8은 가운데에서 512칸 왼쪽."""
        frames = allframes.AllFrames(4096, 4096, full_scale=2048.0)
        frames.push(tone(-1.0 / 8, 1024.0, 4096), 0)
        result = frames.take()
        self.assertEqual(int(np.argmax(result.avg)), 2048 - 512)
        self.assertAlmostEqual(result.avg[1536], -6.0206, delta=0.01)

    def test_silence_is_the_floor(self):
        """모두 0이면 -200 dBFS(음의 무한대나 NaN이 아님)."""
        frames = allframes.AllFrames(1024, 512, full_scale=2048.0)
        frames.push(np.zeros((1024, 2), np.int16), 0)
        result = frames.take()
        self.assertTrue(np.all(result.avg == -200.0) and np.all(result.peak == -200.0))


class TestViewerAgreement(unittest.TestCase):
    """겹침 0에서 지금 표시기의 스펙트럼(dsp.spectrum_dbfs)과 0.01 dB 안에서 같다(FR-03, -100 dBFS 이상인 칸)."""

    def check(self, iq, nfft, full_scale, least_bins):
        count = len(iq) // nfft
        want = dsp.spectrum_dbfs(iq[:count * nfft], full_scale, nfft, count)
        frames = allframes.AllFrames(nfft, nfft, full_scale)
        frames.push(iq[:count * nfft], 0)
        result = frames.take()
        self.assertEqual(result.frames, count)
        strong = want >= -100.0
        self.assertGreaterEqual(int(np.count_nonzero(strong)), least_bins)
        self.assertLess(float(np.max(np.abs(result.avg - want)[strong])), 0.01)

    def test_tone_in_noise(self):
        for nfft in SIZES:
            count = 8 * nfft
            iq = tone(0.0813, 9000.0, count) + noise(count)
            self.check(iq, nfft, 32767.0, nfft)

    def test_modulated_vectors(self):
        for name in ("qpsk-sps4-r035", "16qam-sps8-r010", "64qam-sps10-r035", "8psk-sps2-r100"):
            iq = np.fromfile(os.path.join(VECTORS, name + ".iq16"), dtype="<i2").reshape(-1, 2)
            self.check(iq, 1024, 32767.0, 100)


class TestFrameCount(unittest.TestCase):
    # 샘플 100,000개에서 (100000 - nfft) / hop의 몫 + 1. 예: 4096점 50%면 95904 / 2048 = 46.8 -> 47
    COUNTS = {(1024, 0): 97, (1024, 50): 194, (1024, 75): 387,
              (4096, 0): 24, (4096, 50): 47, (4096, 75): 94,
              (16384, 0): 6, (16384, 50): 11, (16384, 75): 21}

    def test_hop_for_overlap(self):
        self.assertEqual([allframes.hop_for(4096, p) for p in OVERLAPS], [4096, 2048, 1024])
        for bad in (-1, 25, 100):
            with self.assertRaises(ValueError):
                allframes.hop_for(4096, bad)

    def test_all_sizes_overlaps_and_splits(self):
        """FFT 크기 셋 x 겹침 셋(FR-04). 어떻게 쪼개 넣어도 프레임 수와 결과가 같고, 정의대로 계산한 값과 같다."""
        iq = tone(0.21, 6000.0, 100000) + noise(100000)
        for (nfft, overlap), want in sorted(self.COUNTS.items()):
            hop = allframes.hop_for(nfft, overlap)
            power = by_definition(iq, nfft, hop, 32767.0)
            for split in (100000, 65536, 1000, [1, 4999, 77, 20011]):
                case = "nfft {} 겹침 {} 쪼갬 {}".format(nfft, overlap, split)
                frames = allframes.AllFrames(nfft, hop, 32767.0)
                push_split(frames, iq, split)
                self.assertEqual((frames.samples_in, frames.frames_done), (100000, want), case)
                result = frames.take()
                self.assertEqual(result.frames, want, case)
                np.testing.assert_allclose(result.avg, db(power.mean(axis=0)), atol=1e-6, rtol=0, err_msg=case)
                np.testing.assert_allclose(result.peak, db(power.max(axis=0)), atol=1e-6, rtol=0, err_msg=case)

    def test_board_block(self):
        """보드의 블록 하나(65,536샘플), 4096점, 50%: 첫 블록 31장, 꼬리가 붙은 다음부터 32장(docs/chain-budget.md)."""
        frames = allframes.AllFrames(4096, 2048, 2048.0)
        block = np.zeros((65536, 2), np.int16)
        self.assertEqual([frames.push(block, 65536 * k) for k in range(4)], [31, 32, 32, 32])

    def test_block_shorter_than_a_frame(self):
        """블록이 프레임보다 짧으면 모일 때까지 0장이고, 모이면 센다."""
        frames = allframes.AllFrames(1024, 1024, 2048.0)
        block = np.zeros((400, 2), np.int16)
        self.assertEqual([frames.push(block, 400 * k) for k in range(6)], [0, 0, 1, 0, 0, 1])


class TestPeakHold(unittest.TestCase):
    def test_short_burst(self):
        """16장 가운데 한 장에만 있는 톤: 평균에서는 12.04 dB(= 10 log10 16) 낮고, 최대 유지에서는 제 크기."""
        iq = np.zeros((16 * 1024, 2), np.int16)
        iq[5 * 1024:6 * 1024] = tone(64.0 / 1024, 1024.0, 1024)
        frames = allframes.AllFrames(1024, 1024, 2048.0)
        frames.push(iq, 0)
        result = frames.take()
        self.assertAlmostEqual(result.peak[512 + 64], -6.0206, delta=0.01)
        self.assertAlmostEqual(result.avg[512 + 64], -6.0206 - 12.0412, delta=0.01)


class TestTake(unittest.TestCase):
    def test_nothing_yet(self):
        frames = allframes.AllFrames(1024, 512, 2048.0)
        self.assertIsNone(frames.take())
        frames.push(np.zeros((1023, 2), np.int16), 0)
        self.assertIsNone(frames.take())

    def test_take_empties_but_keeps_the_tail(self):
        """꺼내면 누적은 비우지만 꼬리는 남긴다: 결과를 꺼내는 자리를 넘는 프레임은 다음 결과에 든다."""
        loud, quiet = tone(0.125, 1000.0, 5000), noise(5000, sigma=5.0)
        frames = allframes.AllFrames(1024, 512, 2048.0)
        frames.push(loud, 0)
        first = frames.take()
        frames.push(quiet, 5000)
        second = frames.take()
        self.assertEqual((first.first_sample, first.frames), (0, 8))              # (5000 - 1024) / 512 = 7.8
        self.assertEqual((second.first_sample, second.frames), (8 * 512, 10))     # 모두 18장: (10000 - 1024) / 512 = 17.5
        power = by_definition(np.concatenate((loud, quiet)), 1024, 512, 2048.0)
        np.testing.assert_allclose(second.avg, db(power[8:].mean(axis=0)), atol=1e-6, rtol=0)
        np.testing.assert_allclose(second.peak, db(power[8:].max(axis=0)), atol=1e-6, rtol=0)
        self.assertIsNone(frames.take())
        self.assertEqual((frames.samples_in, frames.frames_done), (10000, 18))    # 누적 계수기는 비우지 않는다


class TestGap(unittest.TestCase):
    A, B = noise(5000, seed=2), noise(7000, seed=3)

    def test_no_frame_crosses_a_gap(self):
        """샘플 번호가 건너뛰면 꼬리를 버린다. 끊긴 자리를 넘는 프레임이 없고, 양쪽의 결과는 따로 계산해 합친 것과 같다."""
        frames = allframes.AllFrames(1024, 512, 32767.0)
        self.assertEqual(frames.push(self.A, 0), 8)          # (5000 - 1024) / 512 = 7.8
        self.assertEqual(frames.push(self.B, 10000), 12)     # (7000 - 1024) / 512 = 11.7. 꼬리를 이었다면 14
        result = frames.take()
        power = np.concatenate([by_definition(part, 1024, 512, 32767.0) for part in (self.A, self.B)])
        self.assertEqual(result.frames, 20)
        np.testing.assert_allclose(result.avg, db(power.mean(axis=0)), atol=1e-6, rtol=0)
        np.testing.assert_allclose(result.peak, db(power.max(axis=0)), atol=1e-6, rtol=0)

    def test_after_gap_marks_one_result(self):
        """끊긴 뒤 첫 결과에만 표시한다. 맨 처음 스트림은 끊긴 것이 아니다."""
        frames = allframes.AllFrames(1024, 512, 32767.0)
        frames.push(self.A, 0)
        self.assertFalse(frames.take().after_gap)
        frames.push(self.B, 10000)
        result = frames.take()
        self.assertEqual((result.after_gap, result.first_sample), (True, 10000))
        frames.push(self.B, 17000)
        self.assertFalse(frames.take().after_gap)

    def test_new_stream_restarts_from_zero(self):
        """보드에 다시 접속하면 샘플 번호가 0부터다. 이것도 끊긴 자리다."""
        frames = allframes.AllFrames(1024, 512, 32767.0)
        frames.push(self.A, 0)
        self.assertEqual(frames.push(self.A, 0), 8)
        self.assertTrue(frames.take().after_gap)

    def test_gap_waits_for_the_next_frame(self):
        """끊긴 뒤 아직 프레임이 안 된 채로 꺼내면(None), 표시는 프레임이 든 다음 결과까지 남는다."""
        frames = allframes.AllFrames(1024, 512, 32767.0)
        frames.push(self.A, 0)
        frames.take()
        frames.push(self.B[:500], 10000)
        self.assertIsNone(frames.take())
        frames.push(self.B[500:], 10500)
        self.assertTrue(frames.take().after_gap)

    def test_unused_samples(self):
        """어느 프레임에도 들지 못하고 버려진 샘플을 센다. 겹침으로 이미 쓴 샘플은 세지 않는다."""
        frames = allframes.AllFrames(1024, 512, 32767.0)
        frames.push(self.A, 0)
        self.assertEqual(frames.samples_unused, 0)
        frames.push(self.B[:300], 10000)      # A는 7 x 512 + 1024 = 4608까지 썼다: 392개가 남아 버려짐
        self.assertEqual(frames.samples_unused, 392)
        frames.push(self.B, 20000)            # 300개는 프레임 하나도 못 채웠다
        self.assertEqual(frames.samples_unused, 692)


class TestInput(unittest.TestCase):
    def test_caller_may_reuse_the_buffer(self):
        """넣은 배열을 나중에 덮어써도(받기 버퍼를 다시 쓰는 경우) 남겨 둔 꼬리는 바뀌지 않는다."""
        iq = noise(3000)
        want = allframes.AllFrames(1024, 512, 32767.0)
        want.push(iq, 0)
        got = allframes.AllFrames(1024, 512, 32767.0)
        buf = iq[:1500].copy()
        got.push(buf, 0)
        buf[:] = 30000
        got.push(iq[1500:], 1500)
        np.testing.assert_allclose(got.take().peak, want.take().peak, atol=1e-6, rtol=0)

    def test_bad_arguments(self):
        for nfft, hop in ((1000, 500), (0, 0), (1024, 0), (1024, 1025)):
            with self.assertRaises(ValueError, msg=(nfft, hop)):
                allframes.AllFrames(nfft, hop, 2048.0)
        frames = allframes.AllFrames(1024, 512, 2048.0)
        for shape in ((2048,), (1024, 3)):
            with self.assertRaises(ValueError, msg=shape):
                frames.push(np.zeros(shape, np.int16), 0)


if __name__ == "__main__":
    unittest.main()
