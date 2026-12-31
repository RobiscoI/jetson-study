"""GpuFrames(python/gpuframes.py)가 기준 구현 AllFrames와 같은 결과를 내는지 본다.

라이브러리가 있으면(젯슨) 진짜 GPU로, 없으면(PC) numpy로 만든 흉내 FakeGpu로 돌린다. 흉내로 통과한 것은 번호와
끊김을 붙이는 부분이 맞다는 뜻이지 GPU에서 됨이 아니다. 입력은 모두 합성이다.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/spec-gpu/tests -v
"""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "python"))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "shared", "spec"))
import allframes  # noqa: E402
import gpuframes  # noqa: E402
import specgpu  # noqa: E402

FULL_SCALE = 2048.0


class FakeGpu(object):
    """specgpu.SpecGpu와 같은 함수를 가진 numpy 흉내."""

    def __init__(self, nfft, hop, full_scale, max_push_samples):
        self._frames, self._at, self._most = allframes.AllFrames(nfft, hop, full_scale), 0, max_push_samples
        self.closed = 0

    def push(self, iq):
        if self.closed:
            raise specgpu.SpecGpuError(1, "없앤 핸들")
        if len(iq) > self._most:
            raise specgpu.SpecGpuError(3, "너무 많이 넣음")
        self._frames.push(iq, self._at)
        self._at += len(iq)

    def gap(self):
        self._at += 1
        self._frames.push(np.zeros((0, 2), np.int16), self._at)

    def take(self):
        result = self._frames.take()
        return specgpu.Result(result.avg, result.peak, result.frames) if result else None

    def counters(self):
        f = self._frames
        return specgpu.Counters(f.samples_in, f.frames_done, f.samples_unused, 0)

    def close(self):
        self.closed += 1


def backend():
    return specgpu.SpecGpu if os.path.exists(specgpu.library_path()) else FakeGpu


def signal(count, seed=1):
    """잡음(표준편차 60)과 진폭 300인 톤."""
    rng, t = np.random.RandomState(seed), np.arange(count)
    x = 300.0 * np.exp(2j * np.pi * 0.0813 * t) + rng.normal(0, 60, count) + 1j * rng.normal(0, 60, count)
    return np.stack([np.round(x.real), np.round(x.imag)], axis=1).astype(np.int16)


class TestGpuFrames(unittest.TestCase):
    def pair(self, nfft=1024, overlap=50, **options):
        hop = allframes.hop_for(nfft, overlap)
        gpu = gpuframes.GpuFrames(nfft, hop, FULL_SCALE, backend=backend(), **options)
        self.addCleanup(gpu.close)
        return allframes.AllFrames(nfft, hop, FULL_SCALE), gpu

    def assert_same_counters(self, want, got):
        self.assertEqual((got.samples_in, got.frames_done, got.samples_unused),
                         (want.samples_in, want.frames_done, want.samples_unused))

    def assert_same_result(self, want, got):
        if want is None:
            self.assertIsNone(got)
            return
        self.assertEqual((got.frames, got.first_sample, got.after_gap), (want.frames, want.first_sample, want.after_gap))
        for a, b in ((want.avg, got.avg), (want.peak, got.peak)):
            self.assertLessEqual(float(np.max(np.abs(a - b))), 0.01)

    def test_starts_empty(self):
        """만들 때 넣는 준비 블록은 셈과 결과에 들지 않는다."""
        want, gpu = self.pair()
        self.assertIsNone(gpu.take())
        self.assert_same_counters(want, gpu)
        iq = signal(5000)
        want.push(iq, 700)
        gpu.push(iq, 700)
        self.assert_same_counters(want, gpu)
        self.assert_same_result(want.take(), gpu.take())

    def test_random_streams(self):
        """아무렇게나 쪼개고, 빠뜨리고, 번호를 0으로 되돌리고, 꺼내도 기준 구현과 결과의 번호와 표시까지 같다."""
        for overlap in (0, 50, 75):
            for seed in range(4):
                rng = np.random.RandomState(100 * overlap + seed)
                want, gpu = self.pair(overlap=overlap)
                iq, at, results = signal(60000, seed), int(rng.randint(0, 5000)), 0
                for step in range(60):
                    count = int(rng.choice([1, 100, 511, 512, 1024, 1500, 4000]))
                    begin = int(rng.randint(0, len(iq) - count))
                    jump = rng.randint(0, 12)
                    if jump == 0:
                        at += int(rng.randint(1, 3000))
                    elif jump == 1:
                        at = 0
                    done = gpu.push(iq[begin:begin + count], at)
                    self.assertEqual(done, want.push(iq[begin:begin + count], at))
                    at += count
                    self.assert_same_counters(want, gpu)
                    if rng.randint(0, 4) == 0:
                        a, b = want.take(), gpu.take()
                        self.assert_same_result(a, b)
                        results += a is not None
                self.assertGreater(results, 3)

    def test_block_longer_than_one_push(self):
        """한 번에 넣을 수 있는 양보다 긴 블록은 나눠 넣는다. 준비 블록이 남긴 꼬리(3000개 가운데 440개)도 세지 않는다."""
        want, gpu = self.pair(max_push_samples=3000)
        iq = signal(20000)
        self.assertEqual(gpu.push(iq, 0), want.push(iq, 0))
        self.assert_same_counters(want, gpu)
        self.assert_same_result(want.take(), gpu.take())

    def test_close_twice(self):
        _want, gpu = self.pair()
        gpu.push(signal(2000), 0)
        gpu.close()
        gpu.close()
        self.assertEqual(gpu.samples_in, 2000)               # 계수기는 남는다
        with self.assertRaises(gpuframes.SpecGpuError):
            gpu.push(signal(10), 2000)


if __name__ == "__main__":
    unittest.main()
