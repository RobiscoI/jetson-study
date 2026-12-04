"""화면과 무관한 표시 로직. PyQt를 불러오지 않아 PC(PyQt5 없음)에서도 단위 시험할 수 있다.

- GraphSet: 그래프 목록, 켜짐 여부, 필요한 샘플 수. 화면 타이머가 tick()을 부르면 스냅숏을 한 번
  복사하고 켜진 그래프의 계산 함수만 부른다(FR-38).
- 측정값 글자, 그래프 배치, 입력값 해석, RF 주파수 눈금 글자, 초당 그리기 횟수 통계.
"""
import decimal
import math

import numpy as np

from . import dsp

SPECTRUM, HISTOGRAM, TIME = "spectrum", "histogram", "time"
GRAPH_TITLES = {SPECTRUM: "스펙트럼", HISTOGRAM: "히스토그램", TIME: "시간 파형"}
FFT_SIZES = (1024, 2048, 4096)               # 팀 요구사항 SW-02의 1024/2048과 B1의 4096
RATE_PRESETS = (250000, 500000, 1000000, 2000000)
TIME_SAMPLES_RANGE = (256, 16384)
NAVG_RANGE = (1, 32)
HIST_BINS = 128
IDLE_NOTICE_S = 2.0                           # 수신 중 이 시간 넘게 DATA가 없으면 "응답 없음"을 붙인다


class ViewSettings(object):
    """그래프 계산에 쓰는 값. 화면에서 바꾸면 다음 tick()부터 적용된다."""

    def __init__(self, fc_hz=915000000, fs_hz=1000000, full_scale=32767.0, nfft=4096, navg=8,
                 time_samples=2048):
        self.fc_hz, self.fs_hz, self.full_scale = int(fc_hz), int(fs_hz), float(full_scale)
        self.nfft, self.navg, self.time_samples = int(nfft), int(navg), int(time_samples)

    def window(self):
        """스펙트럼, 히스토그램, 측정값이 쓰는 샘플 수."""
        return self.nfft * self.navg


class GraphSpec(object):
    """그래프 하나의 계산. needed(settings) -> 샘플 수, compute(iq, settings) -> 결과."""

    def __init__(self, name, needed, compute):
        self.name, self.needed, self.compute = name, needed, compute


def _compute_spectrum(iq, st):
    spectrum = dsp.spectrum_dbfs(iq, st.full_scale, st.nfft, st.navg)
    if spectrum is None:
        return None
    offsets = dsp.freq_axis(st.fs_hz, st.nfft)
    peak = dsp.peak_bin(spectrum)
    return dict(offset_hz=offsets, dbfs=spectrum, peak_offset_hz=float(offsets[peak]),
                peak_dbfs=dsp.tone_level_dbfs(spectrum, peak))


def _compute_histogram(iq, st):
    return dsp.histogram_iq(iq, st.full_scale, HIST_BINS)


def _compute_time(iq, st):
    iq = iq[-st.time_samples:]
    return dict(t_ms=dsp.time_axis_ms(iq.shape[0], st.fs_hz), i=iq[:, 0], q=iq[:, 1])


def default_specs():
    return [GraphSpec(SPECTRUM, lambda st: st.window(), _compute_spectrum),
            GraphSpec(HISTOGRAM, lambda st: st.window(), _compute_histogram),
            GraphSpec(TIME, lambda st: st.time_samples, _compute_time)]


class GraphSet(object):
    """켜진 그래프만 계산한다. 측정값(수신 전력)은 끌 수 없고 항상 계산한다."""

    def __init__(self, settings=None, specs=None, enabled=None):
        self.settings = settings or ViewSettings()
        self.specs = list(specs if specs is not None else default_specs())
        names = [spec.name for spec in self.specs]
        self.enabled = dict((name, True) for name in names)
        if enabled is not None:
            unknown = set(enabled) - set(names)
            if unknown:
                raise ValueError("알 수 없는 그래프: {}".format(", ".join(sorted(unknown))))
            for name in names:
                self.enabled[name] = name in enabled
        self.last_snapshot = None    # (first_index, contiguous, stream_id, 샘플 수)

    def names(self):
        return [spec.name for spec in self.specs]

    def set_enabled(self, name, on):
        if name not in self.enabled:
            raise ValueError("알 수 없는 그래프: {}".format(name))
        self.enabled[name] = bool(on)

    def needed(self):
        """스냅숏 크기: 켜진 그래프와 측정값이 필요한 샘플 수의 최댓값."""
        counts = [self.settings.window()]
        counts += [spec.needed(self.settings) for spec in self.specs if self.enabled[spec.name]]
        return max(counts)

    def tick(self, client, channel=0):
        """-> dict. 켜진 그래프 이름마다 계산 결과, 그리고 "power"(dBFS 또는 None)."""
        st = self.settings
        iq, first, contiguous, stream = client.snapshot(self.needed(), channel)
        self.last_snapshot = (first, contiguous, stream, iq.shape[0])
        results = {"power": dsp.power_dbfs(iq[-st.window():], st.full_scale)}
        for spec in self.specs:
            if self.enabled[spec.name]:
                results[spec.name] = spec.compute(iq[-spec.needed(st):], st)
        return results


def layout_positions(visible):
    """켜진 그래프를 격자에 놓을 자리. -> [(name, row, col, rowspan, colspan)]

    스펙트럼은 첫 줄을 다 쓰고, 나머지는 한 줄에 둘씩 놓는다. 한 줄에 하나만 남으면 줄을 다 쓴다.
    """
    out, row = [], 0
    rest = [name for name in visible if name != SPECTRUM]
    if SPECTRUM in visible:
        out.append((SPECTRUM, 0, 0, 1, 2))
        row = 1
    for k in range(0, len(rest), 2):
        pair = rest[k:k + 2]
        if len(pair) == 1:
            out.append((pair[0], row, 0, 1, 2))
        else:
            out.append((pair[0], row, 0, 1, 1))
            out.append((pair[1], row, 1, 1, 1))
        row += 1
    return out


# ---- 입력값 해석 -----------------------------------------------------------------

def parse_mhz(text):
    """'915.1' (MHz) -> 915100000 (Hz). 1 Hz보다 작은 단위가 있거나 숫자가 아니면 ValueError."""
    try:
        value = decimal.Decimal(text.strip()) * 1000000
    except (decimal.InvalidOperation, AttributeError):
        raise ValueError("숫자가 아닙니다: {!r}".format(text))
    if value != value.to_integral_value():
        raise ValueError("1 Hz 단위까지만 쓸 수 있습니다: {} MHz".format(text.strip()))
    return int(value)


def parse_rate(text):
    """샘플률 '1 MS/s', '0.25 MS/s', '500 kS/s', '1000000' -> Hz(정수). 아니면 ValueError."""
    raw = text.strip()
    scale = 1
    lowered = raw.lower().replace(" ", "")
    for suffix, factor in (("ms/s", 1000000), ("ks/s", 1000), ("s/s", 1)):
        if lowered.endswith(suffix):
            lowered, scale = lowered[:-len(suffix)], factor
            break
    try:
        value = decimal.Decimal(lowered) * scale
    except decimal.InvalidOperation:
        raise ValueError("샘플률을 읽을 수 없습니다: {!r}".format(text))
    if value != value.to_integral_value() or value <= 0:
        raise ValueError("샘플률은 1 S/s 단위의 양수여야 합니다: {!r}".format(text))
    return int(value)


def format_rate(hz):
    """1000000 -> '1 MS/s', 250000 -> '0.25 MS/s'."""
    text = "{:.6f}".format(hz / 1e6).rstrip("0").rstrip(".")
    return text + " MS/s"


def parse_int(text, name):
    try:
        return int(text.strip())
    except (ValueError, AttributeError):
        raise ValueError("{}는 정수여야 합니다: {!r}".format(name, text))


# ---- 표시 글자 -------------------------------------------------------------------

def rf_tick_strings(values, spacing, fc_hz):
    """스펙트럼 가로축 눈금 글자. values는 중심과의 차이(Hz), 글자는 RF 주파수(MHz).

    곡선은 차이로 그리고 눈금 글자만 중심 주파수를 더한다. 소수 자리는 눈금 간격을 정확히 나타내는
    가장 짧은 자릿수다(간격 0.025 MHz이면 셋째 자리까지. 최대 여섯째 자리 = 1 Hz).
    """
    spacing_mhz = abs(float(spacing)) / 1e6
    decimals = 6
    for d in range(7):
        scaled = spacing_mhz * 10 ** d
        if abs(scaled - round(scaled)) < 1e-6 and round(scaled) >= 1:
            decimals = d
            break
    return ["{:.{}f}".format((fc_hz + v) / 1e6, decimals) for v in values]


def format_peak(fc_hz, offset_hz, level_dbfs):
    return "{:.6f} MHz ({:+.3f} kHz), {:.1f} dBFS".format((fc_hz + offset_hz) / 1e6, offset_hz / 1e3, level_dbfs)


def state_text(stats):
    """상태 칸의 글자. 수신 중 DATA가 2초 넘게 없으면 "응답 없음 N초"를 붙인다."""
    text = stats["state"]
    if stats.get("idle_s", 0.0) >= IDLE_NOTICE_S:
        text += " (응답 없음 {:.0f}초)".format(stats["idle_s"])
    if stats.get("detail"):
        text += " | " + stats["detail"]
    return text


def config_text(config):
    ch = {1: "RX1", 2: "RX2", 3: "RX1+RX2"}.get(config["ch_mask"], str(config["ch_mask"]))
    return "중심 {:.6f} MHz, {}, 대역폭 {:,} Hz, {}, 이득 {}/{} dB, 블록 {}".format(
        config["fc_hz"] / 1e6, format_rate(config["fs_hz"]), config["bw_hz"], ch,
        config["gain_mode"], config["gain_db"], config["pkt_samples"])


def measurement_lines(stats, rate, results, fps, receiving):
    """측정값 칸(FR-37). -> [(이름, 글자)]. stats가 None이면 시작 전."""
    if stats is None:
        return [("상태", "정지"), ("수신 설정", "-"), ("수신 전력", "-"), ("피크", "-"),
                ("받은 샘플률", "-"), ("손실·오류", "-"), ("그리기", "-")]
    fc = stats["config"]["fc_hz"]
    if not receiving or results is None:
        power, peak = "-", "-"
    else:
        power = "신호 없음" if results.get("power") is None else "{:.1f} dBFS".format(results["power"])
        if SPECTRUM not in results:
            peak = "스펙트럼 꺼짐"
        elif results[SPECTRUM] is None:
            peak = "샘플 모자람"
        else:
            spec = results[SPECTRUM]
            peak = format_peak(fc, spec["peak_offset_hz"], spec["peak_dbfs"])
    errors = "손실 {}  순서 오류 {}  미확인 구간 {}  형식 오류 {}  접속 {}회".format(
        stats["lost_samples"], stats["order_errors"], stats["unverified_gaps"],
        stats["format_errors"], stats["connects"])
    return [("상태", state_text(stats)), ("수신 설정", config_text(stats["config"])),
            ("수신 전력", power), ("피크", peak), ("받은 샘플률", "{:,.0f} /s".format(rate)),
            ("손실·오류", errors), ("그리기", "{:.1f} 회/s".format(fps))]


# ---- 초당 그리기 횟수 ---------------------------------------------------------------

def percentile(sorted_values, q):
    """가장 가까운 순위 방식의 백분위수. sorted_values는 정렬된 목록."""
    if not sorted_values:
        return None
    rank = max(1, int(math.ceil(q / 100.0 * len(sorted_values))))
    return sorted_values[rank - 1]


class FpsMeter(object):
    """그린 횟수를 1초마다 초당 횟수로 바꾼다. 수신 중이었던 1초 구간만 기록한다."""

    def __init__(self, now):
        self.frames = 0
        self.fps = 0.0
        self.history = []
        self._frames, self._time = 0, now

    def frame(self):
        self.frames += 1

    def update(self, now, receiving):
        """1초가 지났으면 초당 횟수를 새로 구하고 True."""
        if now - self._time < 1.0:
            return False
        self.fps = (self.frames - self._frames) / (now - self._time)
        if receiving:
            self.history.append(self.fps)
        self._frames, self._time = self.frames, now
        return True

    def summary(self, skip=1):
        """첫 skip개 구간(접속과 첫 그리기)을 뺀 횟수, 중앙값, 5·95번째 백분위수, 최솟값.

        그리기 횟수는 낮은 쪽이 목표(초당 10회)와 관계있어 5번째 백분위수도 함께 낸다.
        """
        steady = sorted(self.history[skip:])
        if not steady:
            return {}
        return {"fps_n": len(steady), "fps_median": round(float(np.median(steady)), 2),
                "fps_p5": round(percentile(steady, 5), 2), "fps_p95": round(percentile(steady, 95), 2),
                "fps_min": round(steady[0], 2)}
