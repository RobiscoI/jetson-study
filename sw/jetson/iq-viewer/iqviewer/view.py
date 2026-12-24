"""화면과 무관한 표시 로직. PyQt를 불러오지 않아 PC(PyQt5 없음)에서도 단위 시험할 수 있다.

- GraphSet: 그래프 목록, 켜짐 여부, 필요한 샘플 수. 화면 타이머가 tick()을 부르면 스냅숏을 한 번
  복사하고 켜진 그래프의 계산 함수만 부른다(FR-38). 스펙트럼은 워터폴이, 심볼 계산은 성상도와 눈
  다이어그램이 함께 쓴다(tick 한 번에 한 번만 계산).
- 신호 정보(SignalInfo), 워터폴(Waterfall), 축과 글자에 쓰는 수신 설정(ShownConfig).
- 측정값 글자, 그래프 배치, 입력값 해석, RF 주파수 눈금 글자, 초당 그리기 횟수 통계.
- 늘 보이는 상태 줄의 글자와 구분(status_summary), 손실이 늘고 있는지(LossWatch), 줄 높이 비율(layout_stretch).
- 그리기 자료: 성상도 점을 그리는 짧은 선(constellation_pairs), 처음 창 크기(fit_window_size),
  일정 간격마다 한 번(Every, 히스토그램 제목).
"""
import decimal
import math
import re

import numpy as np

from . import client as icd
from . import dsp

SPECTRUM, WATERFALL, CONSTELLATION, EYE, HISTOGRAM, TIME = (
    "spectrum", "waterfall", "constellation", "eye", "histogram", "time")
GRAPH_ORDER = (SPECTRUM, WATERFALL, CONSTELLATION, EYE, HISTOGRAM, TIME)     # 켜기/끄기와 배치의 순서
GRAPH_TITLES = {SPECTRUM: "스펙트럼", WATERFALL: "워터폴", CONSTELLATION: "성상도", EYE: "눈 다이어그램",
                HISTOGRAM: "히스토그램", TIME: "시간 파형"}
DEFAULT_GRAPHS = (SPECTRUM, CONSTELLATION, HISTOGRAM)   # 처음에 켜는 그래프(A-06의 목표 조합, Q3 A)
FULL_ROW = (SPECTRUM, WATERFALL)                         # 한 줄을 다 쓰는 그래프(가로축이 RF 주파수)
FFT_SIZES = (1024, 2048, 4096)               # 팀 요구사항 SW-02의 1024/2048과 B1의 4096
RATE_PRESETS = (250000, 500000, 1000000, 2000000)
TIME_SAMPLES_RANGE = (256, 16384)
NAVG_RANGE = (1, 32)
HIST_BINS = 128
IDLE_NOTICE_S = 2.0                           # 수신 중 이 시간 넘게 DATA가 없으면 "응답 없음"을 붙인다

CONSTELLATION_POINTS = 2048                   # 성상도에 그리는 최근 점(샘플 또는 심볼) 수
# 성상도 점은 점마다 I를 이만큼(데이터 단위) 옮긴 아주 짧은 선으로 그린다(구현 질문 Q2 A, constellation_pairs).
# 길이 0이면 Qt가 칸을 가로지르는 띠로 그리고, 길면 확대했을 때 점이 가로로 늘어난다. 고른 까닭은 measurements.md.
CONSTELLATION_STUB = 1e-8
EYE_TRACES = 200                              # 눈 다이어그램에 겹쳐 그리는 2심볼 구간 수
EYE_POINTS_PER_SYMBOL = 32                    # 눈 다이어그램에 그리는 심볼당 최대 점 수
SYMBOL_SAMPLES_MAX = 1 << 17                  # 심볼 계산에 쓰는 샘플 수의 상한(원형 버퍼 2^20 안)
# 상한 안에서 필터 길이 + 2심볼(22 x sps + 1개)을 채울 수 있는 가장 큰 sps. 넘으면 그리지 않는다(구현 질문 Q1 A).
SPS_DRAW_MAX = (SYMBOL_SAMPLES_MAX - 1) // (dsp.RRC_SPAN + 2)        # 5957
DEFAULT_ROLLOFF = 0.35
ROLLOFF_RANGE = (decimal.Decimal("0.1"), decimal.Decimal("1.0"))   # 0.01 간격
WATERFALL_ROWS = 256
WATERFALL_WIDTH = 1024                        # 워터폴의 가로 칸 수 상한(FFT 4096이면 4칸씩 묶음)
WF_LIMITS = (-150.0, 10.0)                    # 워터폴 색 범위로 넣을 수 있는 값(dBFS)
WF_DEFAULT = (-100.0, 0.0)                    # 워터폴 색 범위의 기본(Q2 A)

ROW_STRETCH_FULL = 3                          # 격자의 줄 높이 비율: 스펙트럼·워터폴이 놓인 줄
ROW_STRETCH_PAIR = 4                          # 나머지 그래프가 둘씩(또는 하나) 놓인 줄
MIN_ROW_HEIGHT = 140                          # 그래프 한 줄의 최소 높이(화소). 모자라면 그래프 영역을 스크롤한다
LEVEL_IDLE, LEVEL_OK, LEVEL_WARN, LEVEL_BAD = "idle", "ok", "warn", "bad"   # 상태 줄의 구분(색)
STALE_OPACITY = 0.35                          # 수신 중이 아닐 때 이전 그림의 투명도
_BAD_STATES = (icd.DISCONNECTED, icd.LOST, icd.REJECTED, icd.CLOSED)
_RETRY_STATES = (icd.CONNECTING, icd.CONFIGURING)      # 실패한 뒤 다시 시도하는 동안 지나는 상태
_NORMAL_STOP = ("", "ACK(STOP) 받음")                   # 사용자가 정지해 정상으로 끝났을 때의 이유(client.py)
_REASONS = (
    (("timed out", "timeout"), "응답 없음(시간 초과)"),
    (("ConnectionRefusedError", "Connection refused"), "접속 거부(보드 프로그램이 떠 있지 않거나 포트가 다름)"),
    (("No route to host", "Network is unreachable"), "주소로 가는 길 없음(케이블과 주소 확인)"),
)

# 성상도와 눈 다이어그램의 상태별 안내 글. "ok"와 "empty"는 글이 없다.
SYMBOL_MESSAGES = {"need_rate": "심볼률 입력 필요", "gap": "이어지지 않은 구간: 건너뜀",
                   "too_short": "샘플 모으는 중"}


class SignalInfo(object):
    """신호 정보(Q1 A). 수신 설정이 아니라 그리는 방법이라 수신 중에도 바꾼다(다음 tick()부터).

    symbol_rate: 정수 sym/s 또는 None("없음": 성상도는 받은 IQ). rolloff: 0.1–1.0(0.01 간격).
    timing: 타이밍 오프셋(샘플, 0 이상). 심볼 시점은 (스트림 안 번호 - timing) mod sps = 0인 샘플이다.
    """

    def __init__(self, symbol_rate=None, rolloff=DEFAULT_ROLLOFF, timing=0):
        self.symbol_rate = None if symbol_rate is None else int(symbol_rate)
        self.rolloff = float(rolloff)
        self.timing = int(timing)

    def sps(self, fs_hz):
        """sps = fs / 심볼률이 2 이상의 정수이면 그 값, 아니거나 심볼률이 없으면 None(A-03)."""
        return sps_of(fs_hz, self.symbol_rate)

    def symbol_samples(self, fs_hz):
        """심볼 계산에 쓰는 샘플 수: min((2048 + 20) x sps, 2^17). sps가 맞지 않으면 0."""
        sps = self.sps(fs_hz)
        if sps is None:
            return 0
        return min((CONSTELLATION_POINTS + dsp.RRC_SPAN) * sps, SYMBOL_SAMPLES_MAX)

    def update(self, rate_text, rolloff_text, timing_text, fs_hz):
        """입력 칸의 글을 읽어 맞는 값만 바꾼다. -> 틀린 칸의 ["칸: 이유", ...] (없으면 빈 목록).

        틀린 칸은 이전 값을 그대로 쓴다. 타이밍은 (새로 받아들인) 심볼률로 sps를 알면 0–(sps - 1)인지 본다.
        """
        errors = []
        try:
            self.symbol_rate = parse_symbol_rate(rate_text)
        except ValueError as error:
            errors.append("심볼률: {}".format(error))
        try:
            self.rolloff = parse_rolloff(rolloff_text)
        except ValueError as error:
            errors.append("롤오프: {}".format(error))
        try:
            self.timing = parse_timing(timing_text, self.sps(fs_hz))
        except ValueError as error:
            errors.append("타이밍: {}".format(error))
        return errors


def sps_of(fs_hz, symbol_rate):
    if symbol_rate is None:
        return None
    fs_hz, symbol_rate = int(fs_hz), int(symbol_rate)
    if symbol_rate <= 0 or fs_hz % symbol_rate or fs_hz // symbol_rate < 2:
        return None
    return fs_hz // symbol_rate


def sps_text(fs_hz, symbol_rate):
    """fs / 심볼률을 소수 둘째 자리까지(필요 없는 0은 뺌). 1000000 / 300000 -> '3.33'."""
    return "{:.2f}".format(float(fs_hz) / float(symbol_rate)).rstrip("0").rstrip(".")


def rate_mismatch_text(fs_hz, symbol_rate):
    return "심볼률이 샘플률과 맞지 않음: sps = {}".format(sps_text(fs_hz, symbol_rate))


def rate_too_low_text(sps):
    return "심볼률이 너무 낮음: sps = {}({} 이하에서 그림)".format(sps, SPS_DRAW_MAX)


class ViewSettings(object):
    """그래프 계산에 쓰는 값. 화면에서 바꾸면 다음 tick()부터 적용된다.

    fc_hz, fs_hz는 보드가 받아들인 수신 설정의 값이다(창이 ShownConfig로 정한다).
    """

    def __init__(self, fc_hz=915000000, fs_hz=1000000, full_scale=32767.0, nfft=4096, navg=8,
                 time_samples=2048, signal=None):
        self.fc_hz, self.fs_hz, self.full_scale = int(fc_hz), int(fs_hz), float(full_scale)
        self.nfft, self.navg, self.time_samples = int(nfft), int(navg), int(time_samples)
        self.signal = signal if signal is not None else SignalInfo()

    def window(self):
        """스펙트럼, 워터폴, 히스토그램, 측정값이 쓰는 샘플 수."""
        return self.nfft * self.navg


class GraphSpec(object):
    """그래프 하나의 계산. needed(settings) -> 샘플 수, compute(iq, settings, tick) -> 결과.

    tick(Tick)은 그 갱신의 스냅숏 정보와 그래프 사이에 다시 쓰는 계산(스펙트럼, 심볼)을 갖는다.
    """

    def __init__(self, name, needed, compute):
        self.name, self.needed, self.compute = name, needed, compute


def _tail(iq, count):
    """iq의 마지막 count개(count가 0이면 빈 배열. iq[-0:]처럼 전체가 되지 않게)."""
    count = max(0, min(int(count), iq.shape[0]))
    return iq[iq.shape[0] - count:]


class Tick(object):
    """tick() 한 번의 스냅숏과 다시 쓰는 계산 결과. 계산은 처음 부를 때 한 번만 한다."""

    def __init__(self, iq, first_index, contiguous, stream_id, settings, waterfall):
        self.iq, self.first_index, self.contiguous = iq, first_index, contiguous
        self.stream_id, self.settings, self.waterfall = stream_id, settings, waterfall
        self._spectrum = self._symbols = None
        self._done = set()

    def spectrum(self):
        """스펙트럼 계산(스펙트럼과 워터폴이 같이 쓴다). 샘플이 nfft개보다 적으면 None."""
        if "spectrum" not in self._done:
            self._done.add("spectrum")
            st = self.settings
            spectrum = dsp.spectrum_dbfs(_tail(self.iq, st.window()), st.full_scale, st.nfft, st.navg)
            if spectrum is not None:
                offsets = dsp.freq_axis(st.fs_hz, st.nfft)
                peak = dsp.peak_bin(spectrum)
                self._spectrum = dict(offset_hz=offsets, dbfs=spectrum, peak_offset_hz=float(offsets[peak]),
                                      peak_dbfs=dsp.tone_level_dbfs(spectrum, peak))
        return self._spectrum

    def symbols(self):
        """심볼 계산(성상도와 눈 다이어그램이 같이 쓴다). 심볼률이 있을 때만 부른다.

        -> dict(status, sps, filtered, picks, scale). status는 "ok", "rate_mismatch", "rate_too_low", "gap",
        "too_short".
        """
        if "symbols" not in self._done:
            self._done.add("symbols")
            self._symbols = self._compute_symbols()
        return self._symbols

    def _compute_symbols(self):
        st = self.settings
        info = st.signal
        sps = info.sps(st.fs_hz)
        if sps is None:
            return dict(status="rate_mismatch", sps=None,
                        message=rate_mismatch_text(st.fs_hz, info.symbol_rate))
        if sps > SPS_DRAW_MAX:
            # 상한(2^17) 안에서는 샘플이 모자라 기다려도 그릴 수 없다. "샘플 모으는 중"과 나눠 보인다.
            return dict(status="rate_too_low", sps=sps, message=rate_too_low_text(sps))
        if not self.contiguous:
            # 끊김이 있으면 스냅숏의 샘플 번호를 믿을 수 없다(IcdClient.snapshot). 이 갱신은 건너뛴다.
            return dict(status="gap", sps=sps, message=SYMBOL_MESSAGES["gap"])
        iq = _tail(self.iq, info.symbol_samples(st.fs_hz))
        first = self.first_index + (self.iq.shape[0] - iq.shape[0])
        filtered, picks, scale, status = dsp.matched_symbols(
            iq, first, st.fs_hz, info.symbol_rate, info.rolloff, info.timing % sps, st.full_scale)
        return dict(status=status, sps=sps, filtered=filtered, picks=picks, scale=scale,
                    message=SYMBOL_MESSAGES.get(status, ""))


def _compute_spectrum(_iq, _st, tick):
    return tick.spectrum()


def _compute_waterfall(_iq, st, tick):
    """스펙트럼 한 줄을 1024칸 이하로 줄여(최댓값) 워터폴 맨 위에 넣는다."""
    spectrum = tick.spectrum()
    waterfall = tick.waterfall
    if spectrum is not None:
        waterfall.push(dsp.decimate_max(spectrum["dbfs"], WATERFALL_WIDTH))
    bin_hz = float(st.fs_hz) / st.nfft
    group = dsp.max_group(st.nfft, WATERFALL_WIDTH)
    # 칸 c의 왼쪽 끝 주파수 = x0_hz + c * dx_hz (중심과의 차이, Hz). 묶지 않으면 칸 가운데가 FFT 칸의 주파수다.
    return dict(image=waterfall.image(), rows=waterfall.count, x0_hz=-(st.nfft // 2 + 0.5) * bin_hz,
                dx_hz=group * bin_hz, width=waterfall.width)


def _compute_constellation(iq, st, tick):
    """심볼률이 없으면 최근 2048개 샘플(풀스케일 기준), 있으면 심볼 시점의 값(평균 전력 1)."""
    if tick.iq.shape[0] == 0:
        return dict(status="empty", mode=None, points=None, count=0, message="")
    if st.signal.symbol_rate is None:
        raw = _tail(iq, CONSTELLATION_POINTS).astype(np.float64) / st.full_scale
        points = raw[:, 0] + 1j * raw[:, 1]
        return dict(status="ok", mode="raw", points=points, count=points.shape[0], message="")
    sym = tick.symbols()
    if sym["status"] != "ok":
        return dict(status=sym["status"], mode="symbols", points=None, count=0, message=sym["message"])
    picks = sym["picks"][max(0, sym["picks"].shape[0] - CONSTELLATION_POINTS):]
    points = sym["filtered"][picks] * sym["scale"]
    return dict(status="ok", mode="symbols", points=points, count=points.shape[0], message="")


def _compute_eye(iq, st, tick):
    """심볼률이 있으면 정합 필터 출력의 2심볼 구간 200개(성상도와 같은 정규화). 없으면 안내 글."""
    if tick.iq.shape[0] == 0:
        return dict(status="empty", message="", traces=0)
    if st.signal.symbol_rate is None:
        return dict(status="need_rate", message=SYMBOL_MESSAGES["need_rate"], traces=0)
    sym = tick.symbols()
    if sym["status"] != "ok":
        return dict(status=sym["status"], message=sym["message"], traces=0)
    x, i, q = dsp.eye_traces(sym["filtered"], sym["picks"], sym["sps"], EYE_TRACES, EYE_POINTS_PER_SYMBOL)
    traces = int(np.count_nonzero(np.isnan(x)))
    return dict(status="ok", message="", x=x, i=i * sym["scale"], q=q * sym["scale"], traces=traces)


def _compute_histogram(iq, st, _tick):
    return dsp.histogram_iq(iq, st.full_scale, HIST_BINS)


def _compute_time(iq, st, _tick):
    iq = iq[-st.time_samples:]
    return dict(t_ms=dsp.time_axis_ms(iq.shape[0], st.fs_hz), i=iq[:, 0], q=iq[:, 1])


def _constellation_samples(st):
    if st.signal.symbol_rate is None:
        return CONSTELLATION_POINTS
    return st.signal.symbol_samples(st.fs_hz)


def default_specs():
    return [GraphSpec(SPECTRUM, lambda st: st.window(), _compute_spectrum),
            GraphSpec(WATERFALL, lambda st: st.window(), _compute_waterfall),
            GraphSpec(CONSTELLATION, _constellation_samples, _compute_constellation),
            GraphSpec(EYE, lambda st: st.signal.symbol_samples(st.fs_hz), _compute_eye),
            GraphSpec(HISTOGRAM, lambda st: st.window(), _compute_histogram),
            GraphSpec(TIME, lambda st: st.time_samples, _compute_time)]


class Waterfall(object):
    """워터폴의 줄들. 미리 잡은 (rows, 칸 수) float32 배열에 새 줄을 돌려 넣는다.

    image()의 0번 줄이 가장 최근 줄이고, 아래로 갈수록 오래된 줄이다. 아직 채우지 않은 줄은 fill
    (기본 -200 dBFS: 색 범위 아래라 가장 어두운 색). 칸 수가 바뀌면(FFT 크기를 바꿈) 비우고 새로 잡는다.
    """

    def __init__(self, rows=WATERFALL_ROWS, fill=dsp.FLOOR_DBFS):
        self.rows, self.fill = int(rows), float(fill)
        if self.rows < 1:
            raise ValueError("rows는 1 이상이어야 합니다: {}".format(rows))
        self.width = 0
        self.count = 0           # 채운 줄 수(최대 rows)
        self._data = np.full((self.rows, 0), self.fill, dtype=np.float32)
        self._top = 0            # 가장 최근 줄의 자리

    def clear(self):
        self._data.fill(self.fill)
        self.count = 0
        self._top = 0

    def push(self, row):
        row = np.asarray(row, dtype=np.float32)
        if row.ndim != 1:
            raise ValueError("row는 1차원이어야 합니다: {}".format(row.shape))
        if row.shape[0] != self.width:
            self.width = row.shape[0]
            self._data = np.full((self.rows, self.width), self.fill, dtype=np.float32)
            self.count = 0
        self._top = (self._top - 1) % self.rows
        self._data[self._top] = row
        self.count = min(self.count + 1, self.rows)

    def image(self):
        """(rows, 칸 수) float32 복사본. 0번 줄이 가장 최근 줄."""
        return np.concatenate((self._data[self._top:], self._data[:self._top]))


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
        self.waterfall = Waterfall()
        self._waterfall_key = None   # 쌓인 줄의 가로축을 정한 (클라이언트, 스트림, 중심, 샘플률, FFT 크기)

    def names(self):
        return [spec.name for spec in self.specs]

    def set_enabled(self, name, on):
        if name not in self.enabled:
            raise ValueError("알 수 없는 그래프: {}".format(name))
        if name == WATERFALL and on and not self.enabled[name]:
            self.waterfall.clear()   # 꺼져 있던 동안의 빈 시간을 이어 붙이지 않는다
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
        key = (client, (stream, st.fc_hz, st.fs_hz, st.nfft))
        old = self._waterfall_key
        if old is None or old[0] is not client or old[1] != key[1]:
            self.waterfall.clear()   # 수신 설정이 바뀌거나 새 스트림: 가로축의 뜻이 바뀐다(FR-35)
            self._waterfall_key = key
        tick = Tick(iq, first, contiguous, stream, st, self.waterfall)
        results = {"power": dsp.power_dbfs(_tail(iq, st.window()), st.full_scale)}
        for spec in self.specs:
            if self.enabled[spec.name]:
                results[spec.name] = spec.compute(_tail(iq, spec.needed(st)), st, tick)
        return results


class ShownConfig(object):
    """축과 측정값 글자에 쓰는 수신 설정((1) 고침). 보드가 받아들인(수신 중이 된) 설정으로만 바뀐다.

    거부되면 마지막으로 받아들인 설정, 한 번도 받아들인 적이 없으면 시작할 때의 기본을 쓴다.
    """

    def __init__(self, default):
        self.default = dict(default)
        self.accepted = None

    def accept(self, config):
        """수신 중이 된 설정을 받는다. -> 축을 다시 정해야 하면(바뀌었으면) True."""
        before = self.shown()
        self.accepted = dict(config)
        return self.accepted != before

    def shown(self):
        return self.accepted if self.accepted is not None else self.default


def layout_positions(visible):
    """켜진 그래프를 격자에 놓을 자리. -> [(name, row, col, rowspan, colspan)]

    스펙트럼과 워터폴은 각각 한 줄을 다 쓰고(위에서부터, 가로축이 같아 위아래로 맞춘다), 나머지는
    한 줄에 둘씩 놓는다. 한 줄에 하나만 남으면 줄을 다 쓴다. 여섯 개를 모두 켜면 4줄이다.
    """
    out, row = [], 0
    for name in visible:
        if name in FULL_ROW:
            out.append((name, row, 0, 1, 2))
            row += 1
    rest = [name for name in visible if name not in FULL_ROW]
    for k in range(0, len(rest), 2):
        pair = rest[k:k + 2]
        if len(pair) == 1:
            out.append((pair[0], row, 0, 1, 2))
        else:
            out.append((pair[0], row, 0, 1, 1))
            out.append((pair[1], row, 1, 1, 1))
        row += 1
    return out


def layout_stretch(visible):
    """격자의 줄마다의 높이 비율(작업 261224-ui-review viewer-layout). layout_positions와 같은 줄 순서다.

    스펙트럼이나 워터폴이 놓인 줄은 ROW_STRETCH_FULL, 나머지 그래프가 놓인 줄은 ROW_STRETCH_PAIR.
    """
    rows = {}
    for name, row, _col, _rowspan, _colspan in layout_positions(visible):
        rows[row] = ROW_STRETCH_FULL if name in FULL_ROW else ROW_STRETCH_PAIR
    return [rows[row] for row in sorted(rows)]


def layout_min_height(stretch, spacing=0):
    """그래프 영역의 최소 높이(화소): 비율이 가장 작은 줄이 MIN_ROW_HEIGHT가 되는 높이에 줄 사이 간격을 더한다."""
    if not stretch:
        return 0
    rows = int(math.ceil(MIN_ROW_HEIGHT * sum(stretch) / float(min(stretch))))
    return rows + (len(stretch) - 1) * spacing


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


_DIGITS = re.compile(r"[0-9]+\Z")


def parse_symbol_rate(text):
    """심볼률 '100000' -> 100000 (sym/s). 빈칸이면 None("없음"). 1 이상의 정수가 아니면 ValueError.

    천 단위 쉼표는 받는다('100,000'). sps가 맞는지는 샘플률을 알 때 따로 본다(A-03).
    """
    raw = (text or "").strip().replace(",", "")
    if not raw:
        return None
    if not _DIGITS.match(raw):
        raise ValueError("1 이상의 정수(sym/s)여야 합니다: {!r}".format(text))
    value = int(raw)
    if value < 1:
        raise ValueError("1 이상의 정수(sym/s)여야 합니다: {!r}".format(text))
    return value


def parse_rolloff(text):
    """롤오프 '0.35' -> 0.35. 0.1–1.0, 0.01 간격이 아니면 ValueError."""
    try:
        value = decimal.Decimal((text or "").strip())
    except decimal.InvalidOperation:
        raise ValueError("숫자가 아닙니다: {!r}".format(text))
    low, high = ROLLOFF_RANGE
    if not value.is_finite() or not low <= value <= high:
        raise ValueError("{}–{}이어야 합니다: {!r}".format(low, high, text))
    if value * 100 != (value * 100).to_integral_value():
        raise ValueError("0.01 간격이어야 합니다: {!r}".format(text))
    return float(value)


def parse_timing(text, sps=None):
    """타이밍 오프셋 '0' -> 0 (샘플). 0 이상의 정수. sps를 알면 0–(sps - 1)인지도 본다."""
    raw = (text or "").strip()
    if not _DIGITS.match(raw):
        raise ValueError("0 이상의 정수(샘플)여야 합니다: {!r}".format(text))
    value = int(raw)
    if sps is not None and value >= sps:
        raise ValueError("0–{}이어야 합니다(sps {}): {}".format(sps - 1, sps, value))
    return value


def parse_wf_range(low_text, high_text):
    """워터폴 색 범위(dBFS) -> (최소, 최대). 둘 다 -150–+10이고 최소 < 최대가 아니면 ValueError."""
    values = []
    for name, text in (("최소", low_text), ("최대", high_text)):
        try:
            value = float((text or "").strip())
        except ValueError:
            raise ValueError("{}가 숫자가 아닙니다: {!r}".format(name, text))
        if not WF_LIMITS[0] <= value <= WF_LIMITS[1]:
            raise ValueError("{}는 {:g}–{:+g} dBFS여야 합니다: {:g}".format(name, WF_LIMITS[0], WF_LIMITS[1], value))
        values.append(value)
    if values[0] >= values[1]:
        raise ValueError("최소({:g})가 최대({:g})보다 작아야 합니다".format(values[0], values[1]))
    return values[0], values[1]


# ---- 그리기 자료 -----------------------------------------------------------------

def constellation_pairs(points, stub=CONSTELLATION_STUB):
    """성상도 점(복소수 N개) -> 점마다 아주 짧은 선 하나의 (x, y). 둘 다 float64, 길이 2N.

    짝수 번째는 점 자리, 홀수 번째는 I만 stub만큼 옮긴 자리다. 창은 이것을 PlotCurveItem(connect="pairs",
    굵기 3, 네모 끝) 하나에 넣어 점 2048개를 경로 하나로 그린다. float32에 stub을 더하면 반올림으로 길이가
    0이 될 수 있어 float64로 바꾼 뒤 더한다.
    """
    points = np.asarray(points)
    x = np.repeat(points.real.astype(np.float64), 2)
    y = np.repeat(points.imag.astype(np.float64), 2)
    x[1::2] += stub
    return x, y


def fit_window_size(want, available, frame):
    """처음 창 크기 (가로, 세로). 원하는 크기와 (화면의 사용 영역 - 창 테두리) 중 작은 쪽, 최소 1.

    want, available, frame: (가로, 세로). frame은 창 관리자가 창 밖에 붙이는 테두리(제목 줄 포함)의 합이다.
    """
    return tuple(max(1, min(int(w), int(a) - int(f))) for w, a, f in zip(want, available, frame))


class Every(object):
    """period초에 한 번만 due()가 참이다. 처음과 reset() 뒤 첫 번은 바로 참."""

    def __init__(self, period):
        self.period = float(period)
        self.last = None

    def due(self, now):
        if self.last is None or now - self.last >= self.period:
            self.last = now
            return True
        return False

    def reset(self):
        self.last = None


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
    """상태 칸의 글자. 수신 중 DATA가 2초 넘게 없으면 "응답 없음 N초"를 붙인다.

    이유나 안내(detail)를 붙이고, 설정이 거부됐으면 거부된 설정(보낸 값)도 붙인다((1) 고침).
    """
    text = stats["state"]
    if stats.get("idle_s", 0.0) >= IDLE_NOTICE_S:
        text += " (응답 없음 {:.0f}초)".format(stats["idle_s"])
    if stats.get("detail"):
        text += " | " + stats["detail"]
    if stats["state"] == icd.REJECTED and stats.get("config"):
        text += " | 거부된 설정: " + config_text(stats["config"])
    return text


def config_text(config):
    ch = {1: "RX1", 2: "RX2", 3: "RX1+RX2"}.get(config["ch_mask"], str(config["ch_mask"]))
    return "중심 {:.6f} MHz, {}, 대역폭 {:,} Hz, {}, 이득 {}/{} dB, 블록 {}".format(
        config["fc_hz"] / 1e6, format_rate(config["fs_hz"]), config["bw_hz"], ch,
        config["gain_mode"], config["gain_db"], config["pkt_samples"])


def signal_text(settings):
    """측정값 칸의 신호 정보. sps는 보드가 받아들인 샘플률(settings.fs_hz)로 계산한다."""
    info = settings.signal
    if info.symbol_rate is None:
        return "심볼률 없음(성상도는 받은 IQ)"
    sps = info.sps(settings.fs_hz)
    shown = str(sps) if sps is not None else "{}(맞지 않음)".format(sps_text(settings.fs_hz, info.symbol_rate))
    return "심볼률 {:,} sym/s, sps {}, 롤오프 {:.2f}, 타이밍 {}".format(
        info.symbol_rate, shown, info.rolloff, info.timing)


def constellation_text(result):
    """성상도에 그린 점 수(심볼률이 있으면 심볼 수) 또는 그리지 못한 이유."""
    if result is None:
        return "-"
    if result["status"] == "ok":
        return "{:,}점({})".format(result["count"], "심볼" if result["mode"] == "symbols" else "받은 IQ")
    return result["message"] or "-"


def waterfall_text(fps, rows=WATERFALL_ROWS):
    """워터폴이 보이는 시간 폭. 세로축은 갱신 횟수라 지금 갱신률로 계산한다."""
    if fps <= 0.0:
        return "{}줄".format(rows)
    return "약 {:.1f}초({}줄, 초당 {:.1f}회 기준)".format(rows / fps, rows, fps)


def measurement_lines(stats, rate, results, fps, receiving, shown=None, settings=None):
    """측정값 칸(FR-37). -> [(이름, 글자)]. stats가 None이면 시작 전.

    shown: "수신 설정"에 적고 피크의 RF 주파수에 쓰는 설정. 창은 보드가 받아들인 설정(ShownConfig)을
    준다((1) 고침). None이면 stats의 설정(보낸 설정). settings: 신호 정보 줄에 쓰는 ViewSettings.
    """
    signal = signal_text(settings) if settings is not None else "-"
    if stats is None:
        return [("상태", "정지"), ("수신 설정", "-"), ("수신 전력", "-"), ("피크", "-"),
                ("신호 정보", signal), ("성상도", "-"), ("워터폴", "-"),
                ("받은 샘플률", "-"), ("손실·오류", "-"), ("그리기", "-")]
    config = shown if shown is not None else stats["config"]
    if not receiving or results is None:
        power, peak, const, fall = "-", "-", "-", "-"
    else:
        power = "신호 없음" if results.get("power") is None else "{:.1f} dBFS".format(results["power"])
        if SPECTRUM not in results:
            peak = "스펙트럼 꺼짐"
        elif results[SPECTRUM] is None:
            peak = "샘플 모자람"
        else:
            spec = results[SPECTRUM]
            peak = format_peak(config["fc_hz"], spec["peak_offset_hz"], spec["peak_dbfs"])
        const = constellation_text(results[CONSTELLATION]) if CONSTELLATION in results else "꺼짐"
        fall = waterfall_text(fps) if WATERFALL in results else "꺼짐"
    errors = "손실 {}  순서 오류 {}  미확인 구간 {}  형식 오류 {}  접속 {}회".format(
        stats["lost_samples"], stats["order_errors"], stats["unverified_gaps"],
        stats["format_errors"], stats["connects"])
    rate_text = "{:,.0f} /s".format(rate)
    # UDP 모드(작업 261205 FR-22): 있는 줄 끝에 붙인다. 키가 없으면(시험의 가짜 통계) 이전과 같은 글자다.
    if stats.get("late_max_1s_ms") is not None:
        rate_text += " · 늦음 최대 {:.1f} ms".format(stats["late_max_1s_ms"])
    if stats.get("transport") == "UDP":
        errors += "\nUDP: 받음 {:,}  잃음 {:,}  늦게 옴·중복 {:,}  SG 건너뜀 {:,}".format(
            stats["data_msgs"], stats["udp_lost"], stats["udp_late"], stats["udp_skipped"])
    return [("상태", state_text(stats)), ("수신 설정", config_text(config) + transport_text(stats)),
            ("수신 전력", power), ("피크", peak), ("신호 정보", signal), ("성상도", const), ("워터폴", fall),
            ("받은 샘플률", rate_text), ("손실·오류", errors), ("그리기", "{:.1f} 회/s".format(fps))]


def transport_text(stats):
    """"수신 설정" 끝에 붙이는 전송 방식(작업 261205 FR-22). 통계에 키가 없으면 "".

    접속 전("-")에는 고른 방식을 보인다. UDP를 골랐는데 TCP가 됐으면 그 까닭을 괄호에 적는다.
    """
    actual = stats.get("transport")
    if actual is None:
        return ""
    if actual == "-":
        actual = stats.get("transport_req", "-")
    elif actual == "UDP":
        return " · 전송 UDP (포트 {})".format(stats.get("udp_port", 0))
    note = stats.get("transport_note", "")
    return " · 전송 {}{}".format(actual, " ({})".format(note) if note else "")


# ---- 늘 보이는 상태 줄(작업 261224-ui-review viewer-status) -----------------------------

def friendly_reason(detail):
    """자주 나오는 접속 실패 이유에 한국어 설명을 앞에 붙인다. 원래 글자는 대괄호에 남긴다. 모르면 그대로."""
    if not detail:
        return ""
    for keys, text in _REASONS:
        if any(key in detail for key in keys):
            return "{} [{}]".format(text, detail)
    return detail


def loss_counts(stats):
    """(잃은 샘플, 잃은 데이터그램, SG 건너뜀, 순서·형식 오류). 통계에 없는 항목은 0."""
    return (stats.get("lost_samples", 0), stats.get("udp_lost", 0), stats.get("udp_skipped", 0),
            stats.get("order_errors", 0) + stats.get("format_errors", 0))


class LossWatch(object):
    """손실이 지난 호출 뒤로 늘었는지 본다. 창이 1초마다 부른다. 새로 시작하면 새로 만든다(0부터)."""

    def __init__(self):
        self.last = 0

    def update(self, stats):
        total = sum(loss_counts(stats))
        grew = total > self.last
        self.last = total
        return grew


def _strip_transport(stats):
    """상태 줄의 전송 방식 글자와, 고른 것과 다른가. 통계에 항목이 없거나 접속 전이면 ("", False)."""
    actual = stats.get("transport")
    if actual in (None, "-"):
        return "", False
    if actual == "TCP" and stats.get("transport_req") == "UDP":
        return "TCP (UDP를 골랐으나 {})".format(stats.get("transport_note") or "TCP로 받음"), True
    return actual, False


def _strip_loss(stats):
    lost, datagrams, skipped, errors = loss_counts(stats)
    if not (lost or datagrams or skipped):
        text = "손실 0"
    elif stats.get("transport") == "UDP":
        text = "손실 {:,}샘플(잃은 데이터그램 {:,}, SG 건너뜀 {:,})".format(lost, datagrams, skipped)
    else:
        text = "손실 {:,}샘플".format(lost)
    if errors:
        text += " · 순서·형식 오류 {:,}".format(errors)
    return text, bool(lost or datagrams or skipped or errors)


class FailureMemory(object):
    """접속 실패나 끊김 뒤 다시 접속하는 동안에도 앞선 실패를 상태 줄에 남긴다.

    클라이언트는 실패하면 2초 뒤 "접속 중"으로 돌아가고 그때 이유를 지운다. 그대로 보이면 상태 줄이 빨강과
    노랑을 오가고 이유가 2초마다 사라진다. 수신 중이 되거나 정지 등 다른 상태가 되면 잊는다.
    """

    def __init__(self):
        self.text = ""

    def update(self, stats):
        """갱신마다 부른다. -> 앞선 실패의 글자(없으면 "")."""
        if stats is None:
            self.text = ""
        elif stats["state"] in (icd.DISCONNECTED, icd.LOST):
            reason = friendly_reason(stats.get("detail", ""))
            self.text = stats["state"] + (", " + reason if reason else "")
        elif stats["state"] not in _RETRY_STATES:
            self.text = ""
        return self.text


def status_summary(stats, rate, fps, receiving, growing=False, failure=""):
    """그래프 위에 늘 보이는 상태 줄. -> (구분, 글자). 구분은 LEVEL_IDLE/OK/WARN/BAD.

    stats가 None이면 시작 전. growing: 지난 1초에 손실이 늘었는가(LossWatch).
    failure: 다시 접속하는 중이면 앞선 실패의 글자(FailureMemory). 있으면 접속·설정 중에도 문제로 남긴다.
    수신 중: 상태, 전송 방식, 받은 샘플률, 손실, 그리기 횟수. 그 밖: 상태와 이유(friendly_reason).
    """
    if stats is None:
        return LEVEL_IDLE, "정지 · [시작]을 누르면 받습니다"
    state = stats["state"]
    if not receiving or state != icd.RECEIVING:
        reason = friendly_reason(stats.get("detail", ""))
        text = state + (" · " + reason if reason else "")
        if state in _BAD_STATES:
            level = LEVEL_BAD
        elif state == icd.STOPPED:
            # 사용자가 정지해 정상으로 끝났으면 회색. 다른 이유(보드가 끝냄, ACK의 status가 0이 아님)는 주의,
            # 장애면 문제로 본다.
            ended = stats.get("reason", stats.get("detail", ""))
            level = LEVEL_IDLE if ended in _NORMAL_STOP else (LEVEL_BAD if "장애" in ended else LEVEL_WARN)
        elif state in _RETRY_STATES and failure:
            level = LEVEL_BAD
            text += " · 앞선 시도: " + failure
        else:
            level = LEVEL_WARN
        return level, text
    level = LEVEL_OK
    head = state
    if stats.get("idle_s", 0.0) >= IDLE_NOTICE_S:
        head += " (응답 없음 {:.0f}초)".format(stats["idle_s"])
        level = LEVEL_WARN
    parts = [head]
    transport, differs = _strip_transport(stats)
    if transport:
        parts.append(transport)
    parts.append("{:,.0f} 샘플/s".format(rate))
    loss, any_loss = _strip_loss(stats)
    if growing:
        loss = "늘고 있음: " + loss
    parts.append(loss)
    parts.append("그리기 {:.1f}회/s".format(fps))
    if stats.get("detail"):
        parts.append(stats["detail"])
    if differs or any_loss:
        level = LEVEL_WARN
    if growing:
        level = LEVEL_BAD
    return level, " · ".join(parts)


def stale_text(stats):
    """수신 중이 아닐 때 이전 그림 위에 띄우는 글."""
    return "{} · 마지막으로 받은 그림".format(stats["state"] if stats is not None else icd.STOPPED)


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
