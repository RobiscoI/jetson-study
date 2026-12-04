"""스펙트럼 계산. numpy 1.13.3에서 동작한다."""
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
