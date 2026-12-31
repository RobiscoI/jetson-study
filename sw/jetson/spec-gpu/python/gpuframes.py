"""기준 구현 AllFrames(sw/shared/spec/allframes.py)와 같은 함수를 가진 GPU 쪽 짝. ref_server.py --compute gpu가 쓴다.

    frames = GpuFrames(4096, 2048, full_scale=2048.0)
    frames.push(iq, first_sample)    # int16 (n, 2) 배열과 그 첫 샘플의 번호
    result = frames.take()           # Result(avg, peak, frames, first_sample, after_gap) 또는 None

GPU 라이브러리는 샘플 번호를 모르므로 여기서 번호를 세고, 이어지지 않으면 라이브러리에 알린다(sg_gap).
한 번에 한 스레드에서만 쓴다. Python 3.6 문법, numpy만 쓴다.
"""
import collections

import numpy as np

import specgpu
from specgpu import SpecGpuError  # noqa: F401  (부르는 쪽이 여기서 가져다 쓴다)

DEFAULT_BACKEND = specgpu.SpecGpu      # 시험은 이 자리에 numpy 흉내를 넣는다

Result = collections.namedtuple("Result", "avg peak frames first_sample after_gap")      # allframes.Result와 같은 뜻


class GpuFrames(object):
    def __init__(self, nfft, hop, full_scale, max_push_samples=65536, backend=None):
        self.nfft, self.hop = nfft, hop
        self.samples_in = self.frames_done = self.samples_unused = 0       # 누적. AllFrames와 같은 뜻
        self._most = max_push_samples
        self._next = None                 # 이어지는 블록이 가져야 할 첫 샘플 번호
        self._origin = (0, 0)             # 끊기지 않고 이어진 구간의 (첫 샘플 번호, 그 앞까지 계산한 프레임 수)
        self._first = None                # 아직 꺼내지 않은 첫 프레임이 시작한 샘플 번호
        self._after_gap = False
        self._gpu = (backend or DEFAULT_BACKEND)(nfft, hop, full_scale, max_push_samples)
        try:
            self._base = self._warm_up()
        except Exception:
            self._gpu.close()
            raise

    def _warm_up(self):
        """GPU의 첫 실행은 몇 ms 더 걸린다. 0을 넣어 미리 치르고 지운다. -> 셈에서 뺄 계수기."""
        for _ in range(self.nfft // self._most + 1):
            self._gpu.push(np.zeros((self._most, 2), np.int16))
        self._gpu.take()
        self._gpu.gap()
        return self._gpu.counters()

    def push(self, iq, first_sample):
        """블록 하나를 넣는다. iq: int16 (n, 2) 배열(I, Q). first_sample: 그 첫 샘플의 번호. -> 계산한 프레임 수."""
        before = self.frames_done
        if first_sample != self._next:
            if self._next is not None:
                self._gpu.gap()
                self._after_gap = True
            self._origin = (first_sample, before)
        for begin in range(0, len(iq), self._most):
            self._gpu.push(iq[begin:begin + self._most])
        self._next = first_sample + len(iq)
        now = self._gpu.counters()
        self.samples_in = now.samples_in - self._base.samples_in
        self.frames_done = now.frames_done - self._base.frames_done
        self.samples_unused = now.samples_unused - self._base.samples_unused
        if self._first is None and self.frames_done > before:
            self._first = self._origin[0] + (before - self._origin[1]) * self.hop
        return self.frames_done - before

    def take(self):
        """앞에서 꺼낸 뒤로 쌓인 결과를 꺼내고 비운다. -> Result. 프레임이 없으면 None."""
        got = self._gpu.take()
        if got is None:
            return None
        result = Result(got.avg, got.peak, got.frames, self._first, self._after_gap)
        self._first, self._after_gap = None, False
        return result

    def close(self):
        """GPU의 자원을 놓는다. 계수기는 남는다. 두 번 불러도 된다."""
        self._gpu.close()
