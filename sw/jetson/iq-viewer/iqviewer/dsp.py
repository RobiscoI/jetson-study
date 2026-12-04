"""그래프와 측정값의 계산. 화면과 무관하다. numpy 1.13.3에서 동작한다."""
import collections

import numpy as np

# 한(Hann) 창의 등가 잡음 대역폭(칸 수). 톤의 전력은 주변 칸의 합을 이 값으로 나눠 구한다.
HANN_ENBW_BINS = 1.5
FLOOR_DBFS = -200.0


def to_complex(iq):
    """int16 (n, 2) 배열(I, Q) -> complex64 (n,)."""
    iq = np.asarray(iq)
    if iq.ndim != 2 or iq.shape[1] != 2:
        raise ValueError("iq는 (n, 2) 배열이어야 합니다: {}".format(iq.shape))
    out = np.empty(iq.shape[0], dtype=np.complex64)
    out.real = iq[:, 0]
    out.imag = iq[:, 1]
    return out


def hann(nfft):
    """주기형 한 창. 칸 가운데 톤의 에너지가 정확히 세 칸에만 놓인다."""
    return (0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(nfft) / nfft)).astype(np.float32)


def freq_axis(fs_hz, nfft):
    """spectrum_dbfs 결과의 주파수 축(Hz). -fs/2부터 fs/2 - fs/nfft까지."""
    return (np.arange(nfft) - nfft // 2) * (float(fs_hz) / nfft)


def spectrum_dbfs(iq, full_scale=32767.0, nfft=4096, navg=8):
    """전력 스펙트럼(dBFS). 0 Hz가 가운데(nfft // 2)에 온다.

    iq의 마지막 nfft * navg개를 겹치지 않는 구간으로 나눠 한 창을 곱하고 전력을 평균한다.
    샘플이 그보다 적으면 있는 만큼만 평균하고, nfft개보다 적으면 None을 돌려준다.
    진폭이 full_scale인 CW 톤이 칸 가운데에 있을 때 그 칸이 0 dBFS가 되게 맞춘다.
    """
    if nfft < 8 or nfft & (nfft - 1):
        raise ValueError("nfft는 8 이상의 2의 거듭제곱이어야 합니다: {}".format(nfft))
    x = to_complex(iq)
    segments = min(int(navg), x.shape[0] // nfft)
    if segments < 1:
        return None
    x = x[x.shape[0] - segments * nfft:].reshape(segments, nfft)
    window = hann(nfft)
    spectrum = np.fft.fft(x * window, axis=1)
    power = (spectrum.real ** 2 + spectrum.imag ** 2).mean(axis=0)
    power = power / (float(window.sum()) * float(full_scale)) ** 2
    power = np.fft.fftshift(power)
    return 10.0 * np.log10(np.maximum(power, 10.0 ** (FLOOR_DBFS / 10.0)))


def peak_bin(spectrum):
    return int(np.argmax(spectrum))


def tone_level_dbfs(spectrum, peak, span=2):
    """피크와 양옆 span칸의 전력을 합한 톤의 크기(dBFS).

    한 창에서는 톤이 칸 사이에 있으면 피크 한 칸의 값이 최대 약 1.4 dB 낮게 나온다.
    주변 칸을 합해 창의 대역폭으로 나누면 톤의 위치와 거의 무관한 값이 된다.
    """
    n = len(spectrum)
    index = np.arange(peak - span, peak + span + 1) % n
    power = np.sum(10.0 ** (np.asarray(spectrum, dtype=np.float64)[index] / 10.0))
    return float(10.0 * np.log10(max(power / HANN_ENBW_BINS, 10.0 ** (FLOOR_DBFS / 10.0))))


def find_tone(iq, fs_hz, full_scale=32767.0, nfft=4096, navg=8):
    """가장 큰 톤의 (주파수 Hz, 크기 dBFS). 샘플이 모자라면 None."""
    spectrum = spectrum_dbfs(iq, full_scale, nfft, navg)
    if spectrum is None:
        return None
    peak = peak_bin(spectrum)
    return float(freq_axis(fs_hz, nfft)[peak]), tone_level_dbfs(spectrum, peak)


def power_dbfs(iq, full_scale=32767.0):
    """평균 전력 (I^2 + Q^2) / full_scale^2 을 dBFS로. 샘플이 없거나 모두 0이면 None("신호 없음")."""
    iq = np.asarray(iq)
    if iq.size == 0:
        return None
    x = iq.astype(np.float64)
    power = float(np.mean(x[:, 0] ** 2 + x[:, 1] ** 2)) / (float(full_scale) ** 2)
    if power <= 0.0:
        return None
    return 10.0 * np.log10(power)


Histogram = collections.namedtuple("Histogram", "edges i q end_fraction mean std")
Histogram.__doc__ = """histogram_iq의 결과.

edges: 칸 경계(bins + 1개, -full_scale..+full_scale). i, q: 칸마다의 개수(int64).
end_fraction: I와 Q 값 중 양 끝 칸(맨 왼쪽, 맨 오른쪽)에 든 비율(클리핑이 있으면 커진다).
mean, std: (I, Q) 각각의 평균과 표준편차(int16 값 단위).
"""


def histogram_iq(iq, full_scale=32767.0, bins=128):
    """I와 Q 각각의 히스토그램. -full_scale..+full_scale을 bins칸으로 나누고, 범위 밖 값은 양 끝 칸에 넣는다."""
    iq = np.asarray(iq)
    if iq.ndim != 2 or iq.shape[1] != 2:
        raise ValueError("iq는 (n, 2) 배열이어야 합니다: {}".format(iq.shape))
    bins = int(bins)
    if bins < 2:
        raise ValueError("bins는 2 이상이어야 합니다: {}".format(bins))
    fs = float(full_scale)
    edges = np.linspace(-fs, fs, bins + 1)
    n = iq.shape[0]
    if n == 0:
        zeros = np.zeros(bins, dtype=np.int64)
        return Histogram(edges, zeros, zeros.copy(), 0.0, (0.0, 0.0), (0.0, 0.0))
    x = iq.astype(np.float64)
    index = np.floor((x + fs) * (bins / (2.0 * fs))).astype(np.intp)
    np.clip(index, 0, bins - 1, out=index)
    counts_i = np.bincount(index[:, 0], minlength=bins).astype(np.int64)
    counts_q = np.bincount(index[:, 1], minlength=bins).astype(np.int64)
    ends = counts_i[0] + counts_i[-1] + counts_q[0] + counts_q[-1]
    mean = (float(x[:, 0].mean()), float(x[:, 1].mean()))
    std = (float(x[:, 0].std()), float(x[:, 1].std()))
    return Histogram(edges, counts_i, counts_q, float(ends) / (2.0 * n), mean, std)


def time_axis_ms(n, fs_hz):
    """시간 파형의 가로축(ms). 0부터 (n - 1) / fs까지."""
    return np.arange(int(n)) * (1000.0 / float(fs_hz))
