"""그래프와 측정값의 계산. 화면과 무관하다. numpy 1.13.3에서 동작한다."""
import collections

import numpy as np

# 한(Hann) 창의 등가 잡음 대역폭(칸 수). 톤의 전력은 주변 칸의 합을 이 값으로 나눠 구한다.
HANN_ENBW_BINS = 1.5
FLOOR_DBFS = -200.0
# 정합 필터(RRC)의 길이(심볼). 가상 보드의 송신 필터와 같다(docs/interface.md "디지털 변조의 심볼 시점").
RRC_SPAN = 20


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


# ---- 워터폴 -------------------------------------------------------------------------

def max_group(n, width=1024):
    """n칸을 width칸 이하로 줄일 때 한 칸에 묶는 이웃 칸 수. n이 width 이하이면 1."""
    n, width = int(n), int(width)
    if width < 1:
        raise ValueError("width는 1 이상이어야 합니다: {}".format(width))
    return max(1, -(-n // width))


def decimate_max(row, width=1024):
    """이웃 칸을 max_group(len(row), width)개씩 묶어 최댓값을 쓴다(좁은 톤이 사라지지 않게).

    -> float 배열, 길이 ceil(len(row) / 묶음). 마지막 묶음은 남은 칸만으로 정한다.
    """
    row = np.asarray(row)
    if row.ndim != 1:
        raise ValueError("row는 1차원이어야 합니다: {}".format(row.shape))
    group = max_group(row.shape[0], width)
    if group == 1:
        return row.copy()
    return np.maximum.reduceat(row, np.arange(0, row.shape[0], group))


# ---- 성상도와 눈 다이어그램 ---------------------------------------------------------------

def rrc_taps(rolloff, sps, span=RRC_SPAN):
    """루트 레이즈드 코사인 계수. float64 (span·sps + 1,), 에너지 1, 좌우 대칭.

    MATLAB rcosdesign(rolloff, span, sps, "sqrt")과 같은 식이다. t(심볼 단위) = 0과 t = ±1/(4·rolloff)의
    특이점은 극한값 식으로 계산한다(판정도 rcosdesign과 같게 |4·rolloff·|t| - 1| < sqrt(eps)).
    """
    beta, sps, span = float(rolloff), int(sps), int(span)
    if not 0.0 < beta <= 1.0:
        raise ValueError("롤오프는 0보다 크고 1 이하여야 합니다: {}".format(rolloff))
    if sps < 1 or span < 1 or (span * sps) % 2:
        raise ValueError("sps와 span은 1 이상이고 span x sps는 짝수여야 합니다: {}, {}".format(sps, span))
    delay = span * sps // 2
    t = np.arange(-delay, delay + 1) / float(sps)
    taps = np.empty(t.shape[0], dtype=np.float64)
    middle = t == 0.0
    edge = np.abs(np.abs(4.0 * beta * t) - 1.0) < np.sqrt(np.finfo(np.float64).eps)
    rest = ~(middle | edge)
    taps[middle] = -1.0 / (np.pi * sps) * (np.pi * (beta - 1.0) - 4.0 * beta)
    taps[edge] = 1.0 / (2.0 * np.pi * sps) * (
        np.pi * (beta + 1.0) * np.sin(np.pi * (beta + 1.0) / (4.0 * beta))
        - 4.0 * beta * np.sin(np.pi * (beta - 1.0) / (4.0 * beta))
        + np.pi * (beta - 1.0) * np.cos(np.pi * (beta - 1.0) / (4.0 * beta)))
    x = t[rest]
    taps[rest] = -4.0 * beta / sps * (np.cos((1.0 + beta) * np.pi * x)
                                      + np.sin((1.0 - beta) * np.pi * x) / (4.0 * beta * x)) / (
        np.pi * ((4.0 * beta * x) ** 2 - 1.0))
    return taps / np.sqrt(np.sum(taps ** 2))


_TAPS_FFT = {}       # (롤오프, sps, span, FFT 크기) -> 정합 필터의 FFT. 같은 설정이면 다시 쓴다


def _taps_fft(rolloff, sps, span, nfft):
    key = (float(rolloff), int(sps), int(span), int(nfft))
    spectrum = _TAPS_FFT.get(key)
    if spectrum is None:
        if len(_TAPS_FFT) >= 8:
            _TAPS_FFT.clear()
        spectrum = np.fft.fft(rrc_taps(rolloff, sps, span), nfft)
        _TAPS_FFT[key] = spectrum
    return spectrum


def matched_symbols(iq, first_index, fs_hz, symbol_rate, rolloff, timing=0, full_scale=32767.0):
    """정합 필터와 심볼 시점(가상 보드의 약속, ADR-03). 성상도와 눈 다이어그램이 같은 결과를 쓴다.

    iq: int16 (n, 2). first_index: iq[0]의 스트림 안 샘플 번호(IcdClient.snapshot).
    -> (filtered, picks, scale, status)
    filtered: complex128. 롤오프의 RRC(길이 RRC_SPAN 심볼, 에너지 1)를 지연(RRC_SPAN·sps/2)을 보상해
              통과시킨 값(풀스케일 기준). 필터가 다 차지 않는 양 끝 RRC_SPAN/2 심볼은 버렸다.
              filtered[0]은 iq[RRC_SPAN·sps/2]의 자리, 즉 스트림 안 번호 first_index + RRC_SPAN·sps/2다.
    picks: filtered에서 심볼 시점의 위치(int). (스트림 안 번호 - timing) mod sps = 0인 샘플.
    scale: 심볼 시점 값의 평균 전력을 1로 만드는 배율(모두 0이면 0.0).
    status: "ok", "rate_mismatch"(sps = fs / 심볼률이 2 이상의 정수가 아님, A-03),
            "too_short"(샘플이 필터 길이 + 2심볼보다 적음). ok가 아니면 filtered와 picks는 빈 배열이다.
    """
    if symbol_rate is None:
        raise ValueError("심볼률이 없으면 심볼 시점을 정할 수 없습니다")
    fs_hz, symbol_rate = int(fs_hz), int(symbol_rate)
    empty = (np.zeros(0, dtype=np.complex128), np.zeros(0, dtype=np.intp), 0.0)
    if symbol_rate <= 0 or fs_hz % symbol_rate or fs_hz // symbol_rate < 2:
        return empty + ("rate_mismatch",)
    sps = fs_hz // symbol_rate
    iq = np.asarray(iq)
    if iq.ndim != 2 or iq.shape[1] != 2:
        raise ValueError("iq는 (n, 2) 배열이어야 합니다: {}".format(iq.shape))
    n = iq.shape[0]
    length = RRC_SPAN * sps + 1
    if n < length + 2 * sps:
        return empty + ("too_short",)      # 필터 계수를 만들기 전에 본다(sps가 아주 크면 계수도 크다)
    x = np.empty(n, dtype=np.complex128)
    x.real = iq[:, 0]
    x.imag = iq[:, 1]
    x /= float(full_scale)
    # FFT로 한 번에 거른다(겹쳐 버리기). 쓰는 구간 [length - 1, n)은 원형 합성곱의 되감김과 겹치지 않는다.
    nfft = 1 << int(n - 1).bit_length()
    y = np.fft.ifft(np.fft.fft(x, nfft) * _taps_fft(rolloff, sps, RRC_SPAN, nfft))
    filtered = y[length - 1:n]
    first = int(first_index) + (length - 1) // 2          # filtered[0]의 스트림 안 번호
    picks = np.arange((int(timing) - first) % sps, filtered.shape[0], sps)
    power = float(np.mean(filtered[picks].real ** 2 + filtered[picks].imag ** 2))
    scale = 1.0 / np.sqrt(power) if power > 0.0 else 0.0
    return filtered, picks, scale, "ok"


def eye_traces(filtered, picks, sps, count=200, max_points=32):
    """눈 다이어그램: 심볼 시점을 가운데 둔 2심볼(-1 ~ +1 심볼) 구간을 최근 count개.

    -> (x, i, q). float 배열. 구간마다 점을 놓고 끝에 NaN을 하나 넣어 이어 붙였다(선 하나로 그리도록).
    x는 심볼 단위. 심볼당 점은 최대 max_points개: sps가 그보다 크면 ceil(sps / max_points) 간격으로
    고른다(가운데 점은 늘 들어간다). sps가 간격의 배수가 아니면 구간 끝은 ±1심볼보다 간격 - 1샘플까지
    짧다(예: sps 33, 간격 2이면 ±32샘플). 구간이 filtered 안에 다 있는 심볼 시점만 쓴다.
    """
    sps, count, max_points = int(sps), int(count), int(max_points)
    if sps < 1 or max_points < 1:
        raise ValueError("sps와 max_points는 1 이상이어야 합니다: {}, {}".format(sps, max_points))
    step = -(-sps // max_points)
    half = (sps // step) * step
    offsets = np.arange(-half, half + 1, step)
    picks = np.asarray(picks, dtype=np.intp)
    usable = picks[(picks - half >= 0) & (picks + half < len(filtered))]
    usable = usable[max(0, usable.shape[0] - count):] if count > 0 else usable[:0]
    rows, points = usable.shape[0], offsets.shape[0]
    segment = np.asarray(filtered)[usable[:, np.newaxis] + offsets[np.newaxis, :]]
    x = np.full((rows, points + 1), np.nan)
    i = np.full((rows, points + 1), np.nan)
    q = np.full((rows, points + 1), np.nan)
    x[:, :points] = offsets / float(sps)
    i[:, :points] = segment.real
    q[:, :points] = segment.imag
    return x.ravel(), i.ravel(), q.ravel()
