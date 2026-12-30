"""기준 구현: 받은 IQ의 모든 프레임을 FFT하고 평균과 최대 유지로 합친다(numpy, 배정밀도).

정의(작업 261230-orin-cuda-fft, construction/spec-link/design.md):
  - 프레임은 연속한 nfft개 샘플이고 다음 프레임은 hop개 뒤에서 시작한다.
  - 프레임마다 주기형 Hann 창 -> FFT -> 크기의 제곱 -> (창의 합 x full_scale)^2으로 나눔.
    진폭이 full_scale인 톤이 칸 가운데에 있으면 0 dBFS다(표시기의 dsp.spectrum_dbfs와 같은 기준).
  - 프레임을 못 채우고 남은 샘플(꼬리)은 다음 블록 앞에 붙인다. 그래서 연속한 n개(n >= nfft)에서
    프레임은 (n - nfft) // hop + 1장이고, 블록을 어떻게 쪼개 넣어도 같다.
  - 샘플 번호가 이어지지 않으면 꼬리를 버린다. 끊긴 자리를 넘는 프레임은 만들지 않는다.

빠르게 만든 것이 아니라 맞는지 견줄 기준이다. GPU 라이브러리(gpu-fft)의 시험이 이 결과와 비교한다.
Python 3.6 문법, numpy 1.13에 있는 함수만 쓴다.
"""
import collections

import numpy as np

FLOOR_DBFS = -200.0
HOPS = {0: 1, 50: 2, 75: 4}       # 겹침(%) -> nfft / hop
BATCH_SAMPLES = 1 << 18           # 한 번에 FFT하는 양(프레임 수 x nfft). 한꺼번에 큰 배열을 만들지 않게 나눈다

Result = collections.namedtuple("Result", "avg peak frames first_sample after_gap")
Result.__doc__ = """AllFrames.take의 결과.

avg, peak: 평균과 최대 유지(dBFS, float64, 길이 nfft, 0 Hz가 nfft // 2 자리). frames: 합친 프레임 수.
first_sample: 첫 프레임이 시작한 샘플 번호. after_gap: 앞 결과 뒤로 샘플이 끊긴 자리가 있었는가.
"""


def hop_for(nfft, overlap):
    """겹침(0, 50, 75 %)에 맞는 프레임 간격(샘플)."""
    if overlap not in HOPS:
        raise ValueError("겹침은 {} 가운데 하나여야 합니다: {}".format(sorted(HOPS), overlap))
    return nfft // HOPS[overlap]


class AllFrames(object):
    """push로 블록을 차례로 넣고, take로 그동안의 결과를 꺼낸다."""

    def __init__(self, nfft, hop, full_scale):
        if nfft < 8 or nfft & (nfft - 1):
            raise ValueError("nfft는 8 이상의 2의 거듭제곱이어야 합니다: {}".format(nfft))
        if not 1 <= hop <= nfft:
            raise ValueError("hop은 1-{}이어야 합니다: {}".format(nfft, hop))
        self.nfft, self.hop = nfft, hop
        self.samples_in = 0               # 누적: 넣은 샘플
        self.frames_done = 0              # 누적: 계산한 프레임
        self.samples_unused = 0           # 누적: 끊긴 자리에서 버린 꼬리 가운데 어느 프레임에도 들지 못한 샘플
        self._window = 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(nfft) / nfft)
        self._reference = (float(self._window.sum()) * float(full_scale)) ** 2
        self._tail = np.zeros(0, dtype=np.complex128)
        self._tail_used = 0               # 꼬리의 앞부분에서 이미 앞 프레임이 쓴 샘플 수(겹침)
        self._next = None                 # 이어지는 블록이 가져야 할 첫 샘플 번호
        self._after_gap = False
        self._clear()

    def _clear(self):
        self._sum = np.zeros(self.nfft)
        self._max = np.zeros(self.nfft)
        self._frames = 0
        self._first = 0

    def push(self, iq, first_sample):
        """블록 하나를 넣는다. iq: int16 (n, 2) 배열(I, Q). first_sample: 그 첫 샘플의 번호. -> 계산한 프레임 수."""
        iq = np.asarray(iq)
        if iq.ndim != 2 or iq.shape[1] != 2:
            raise ValueError("iq는 (n, 2) 배열이어야 합니다: {}".format(iq.shape))
        if self._next is not None and first_sample != self._next:
            self.samples_unused += len(self._tail) - self._tail_used
            self._tail, self._tail_used = self._tail[:0], 0
            self._after_gap = True
        count = iq.shape[0]
        self._next = first_sample + count
        self.samples_in += count

        kept = len(self._tail)
        x = np.empty(kept + count, dtype=np.complex128)
        x[:kept] = self._tail
        x.real[kept:] = iq[:, 0]
        x.imag[kept:] = iq[:, 1]
        done = max(0, (len(x) - self.nfft) // self.hop + 1)
        if done:
            if not self._frames:
                self._first = first_sample - kept
            self._accumulate(x, done)
            self._tail_used = self.nfft - self.hop
        self._tail = x[done * self.hop:].copy()
        return done

    def _accumulate(self, x, count):
        """x의 앞에서부터 프레임 count장을 계산해 더한다."""
        size = x.strides[0]
        # 겹치는 프레임을 복사하지 않고 hop만큼 밀어 읽는 (count, nfft) 배열로 본다.
        frames = np.lib.stride_tricks.as_strided(x, (count, self.nfft), (self.hop * size, size))
        batch = max(1, BATCH_SAMPLES // self.nfft)
        for begin in range(0, count, batch):
            spectrum = np.fft.fft(frames[begin:begin + batch] * self._window, axis=1)
            power = spectrum.real ** 2 + spectrum.imag ** 2
            self._sum += power.sum(axis=0)
            np.maximum(self._max, power.max(axis=0), out=self._max)
        self._frames += count
        self.frames_done += count

    def take(self):
        """앞에서 꺼낸 뒤로 쌓인 결과를 꺼내고 비운다(꼬리는 남긴다). -> Result. 프레임이 없으면 None."""
        if not self._frames:
            return None
        result = Result(self._dbfs(self._sum / self._frames), self._dbfs(self._max), self._frames, self._first,
                        self._after_gap)
        self._after_gap = False
        self._clear()
        return result

    def _dbfs(self, power):
        power = np.fft.fftshift(power) / self._reference
        return 10.0 * np.log10(np.maximum(power, 10.0 ** (FLOOR_DBFS / 10.0)))
