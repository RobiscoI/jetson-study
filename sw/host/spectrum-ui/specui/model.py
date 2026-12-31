"""화면(Qt)과 무관한 계산: 누적 최대 유지, 워터폴, 봉우리, 상태와 측정값의 글.

받는 스레드가 결과마다 SpecModel.add를 부르고, 화면은 제 속도로 snapshot을 가져간다. 화면이 느려도 누적 최대와
워터폴에는 받은 결과가 모두 들어간다. 워터폴과 봉우리의 계산은 젯슨 표시기(iqviewer)의 것을 그대로 쓴다.
"""
import collections
import threading

import numpy as np

import specframe
from iqviewer import dsp, view

from . import link

AVG, PEAK = "avg", "peak"                 # 결과에 든 두 선: 평균, 순간 최대(결과 한 장에 합친 프레임 가운데 최댓값)

Picture = collections.namedtuple("Picture", "count header offset_hz avg peak hold image rows x0_hz dx_hz")
Picture.__doc__ = """화면 한 번에 그릴 것(SpecModel.snapshot의 결과).

count: 지금까지 넣은 결과 수. header: 마지막 결과의 머리. offset_hz: 선의 가로축(중심과의 차이).
avg, peak, hold: 평균, 순간 최대, 누적 최대(dBFS). hold는 지운 뒤 새 결과가 없으면 None.
image: 워터폴(0번 줄이 가장 최근), rows: 채운 줄 수. 칸 c의 왼쪽 끝 주파수 = x0_hz + c x dx_hz.
"""


class SpecModel(object):
    """받은 결과를 모두 쌓는다. add와 snapshot을 서로 다른 스레드에서 불러도 된다."""

    def __init__(self):
        self.count = 0
        self._lock = threading.Lock()
        self._axis = None
        self._header = self._avg = self._peak = self._hold = None
        self._falls = {AVG: view.Waterfall(), PEAK: view.Waterfall()}

    def add(self, header, avg, peak, _received=None):
        """메시지 하나를 넣는다(SpecLink의 on_message). 상태만 든 메시지는 그릴 것이 없다."""
        if not header.n_traces:
            return
        axis = (header.fc_hz, header.fs_hz, header.nfft, header.channel, header.full_scale)
        with self._lock:
            if axis != self._axis:        # 가로축이나 크기의 뜻이 바뀌면 앞 그림과 이을 수 없다
                self._axis, self._hold = axis, None
                for fall in self._falls.values():
                    fall.clear()
            self._header, self._avg, self._peak = header, avg, peak
            self._hold = peak if self._hold is None else np.maximum(self._hold, peak)
            for name, line in ((AVG, avg), (PEAK, peak)):
                self._falls[name].push(dsp.decimate_max(line, view.WATERFALL_WIDTH))
            self.count += 1

    def clear_hold(self):
        """누적 최대를 지운다. 다음 결과부터 다시 쌓는다."""
        with self._lock:
            self._hold = None

    def snapshot(self, trace):
        """그릴 것을 한꺼번에 가져온다. trace: 워터폴로 볼 선(AVG, PEAK). -> Picture, 받은 결과가 없으면 None."""
        with self._lock:
            if self._header is None:
                return None
            header, fall = self._header, self._falls[trace]
            count, avg, peak, hold, image, rows = (self.count, self._avg, self._peak, self._hold, fall.image(),
                                                   fall.count)
        bin_hz = float(header.fs_hz) / header.nfft
        return Picture(count, header, dsp.freq_axis(header.fs_hz, header.nfft), avg, peak, hold, image, rows,
                       -(header.nfft // 2 + 0.5) * bin_hz, dsp.max_group(header.nfft, view.WATERFALL_WIDTH) * bin_hz)


def peak_of(header, line):
    """선에서 가장 높은 봉우리의 (중심과의 차이 Hz, 크기 dBFS). 크기는 젯슨 표시기와 같은 방법으로 잰다."""
    top = dsp.peak_bin(line)
    return float(dsp.freq_axis(header.fs_hz, header.nfft)[top]), dsp.tone_level_dbfs(line, top)


def highest_of(header, line):
    """선에서 가장 높은 칸의 (중심과의 차이 Hz, 그 칸의 값 dBFS).

    순간 최대에 쓴다. 칸마다 다른 때의 값이라 peak_of처럼 이웃 칸을 더하면 움직인 신호가 실제보다 크게 나온다.
    """
    top = dsp.peak_bin(line)
    return float(dsp.freq_axis(header.fs_hz, header.nfft)[top]), float(line[top])


# ---- 상태 --------------------------------------------------------------------------

def _iq_stalled(stats):
    """젯슨은 수신 중이라는데 받은 샘플이 늘지 않는다."""
    return stats["header"].state == specframe.STATE_RECEIVING and stats["stalled"]


def is_live(stats):
    """지금 화면의 그림이 지금 신호인가. 아니면 화면이 그림을 흐리게 한다. 이 접속에서 받은 결과가 있어야 한다."""
    return bool(stats and stats["state"] == link.CONNECTED and stats["result"]
                and stats["header"].state == specframe.STATE_RECEIVING and not _iq_stalled(stats))


class LossWatch(object):
    """빠진 샘플, 못 받은 결과, 형식 오류가 지난 호출 뒤로 늘었는지 본다. 화면이 1초마다 부른다."""

    def __init__(self):
        self._last = self._connects = None

    def update(self, stats):
        header = stats["header"]
        if header is None or stats["connects"] != self._connects:
            self._last, self._connects = None, stats["connects"]    # 끊겨 있던 동안의 것은 지금 느는 것이 아니다
        if header is None:
            return False
        now = (header.samples_lost, header.samples_dropped, stats["missed"], stats["format_errors"])
        last, self._last = self._last, now
        return last is not None and any(a > b for a, b in zip(now, last))


def _number(text, value, scale=1.0):
    return "-" if value is None else text.format(value * scale)


def _lost_text(header):
    lost = header.samples_lost + header.samples_dropped
    if not lost:
        return "빠진 샘플 0"
    return "빠진 샘플 {:,}(보드에서 {:,}, 계산이 밀려 {:,})".format(lost, header.samples_lost, header.samples_dropped)


def _device(header):
    return "GPU" if header.flags & specframe.FLAG_GPU else "CPU"


def status_summary(stats, growing=False):
    """그래프 위에 늘 보이는 상태 줄. -> (구분, 글). 구분은 view.LEVEL_*(색). growing: LossWatch의 답."""
    if stats is None or stats["state"] == link.IDLE:
        return view.LEVEL_IDLE, "끊음 · [접속]을 누르면 받습니다"
    state, detail, header = stats["state"], stats["detail"], stats["header"]
    if state == link.CONNECTING:
        if not detail:
            return view.LEVEL_WARN, "젯슨에 접속 중"
        return view.LEVEL_BAD, "젯슨에 다시 접속 중 · " + detail
    if state != link.CONNECTED:
        return view.LEVEL_BAD, "젯슨과 {} · {}".format(state, detail)
    if header is None:
        return view.LEVEL_WARN, "젯슨과 연결됨 · 첫 메시지를 기다림"
    if header.state == specframe.STATE_CONNECTING:
        return view.LEVEL_WARN, "젯슨과 연결됨 · 젯슨이 보드에 접속 중 · " + _lost_text(header)
    if header.state != specframe.STATE_RECEIVING:
        return view.LEVEL_BAD, "젯슨과 연결됨 · 젯슨이 보드와 끊김 · " + _lost_text(header)
    stalled = _iq_stalled(stats)
    last = stats["result"]
    doing = "IQ가 오지 않음" if stalled else "수신 중" if last else "수신 중 · 첫 결과를 기다림"
    parts = ["젯슨과 연결됨", doing,
             _number("{:.2f} MS/s", stats["samples_per_s"], 1e-6), _lost_text(header),
             _number("{:,.0f}", stats["frames_per_s"]) + " 프레임/s",
             "늦음 " + _number("{:.1f} ms", last.lateness_us if last else None, 1e-3),
             "결과 " + _number("{:.1f}", stats["results_per_s"]) + "장/s",
             "못 받은 결과 {:,}".format(stats["missed"]), _device(header)]
    if growing:
        return view.LEVEL_BAD, "늘고 있음 · " + " · ".join(parts)
    lost = header.samples_lost or header.samples_dropped
    return view.LEVEL_WARN if stalled or lost or not last else view.LEVEL_OK, " · ".join(parts)


NAMES = ("젯슨 설정", "계산", "봉우리(평균)", "봉우리(순간 최대)", "받는 속도", "계산한 프레임", "빠진 샘플", "늦음",
         "결과", "연결", "워터폴", "그리기")


def measurement_lines(stats, picture, fps):
    """측정값 칸. -> [(이름, 글)]. 모르는 값은 0이 아니라 "-"다. picture가 None이면 아직 받은 결과가 없다."""
    values = dict.fromkeys(NAMES, "-")
    if picture is not None:
        header = picture.header
        values["젯슨 설정"] = "중심 {:.6f} MHz, {}, RX{}, 0 dBFS = {:g}".format(
            header.fc_hz / 1e6, view.format_rate(header.fs_hz), header.channel + 1, header.full_scale)
        values["계산"] = "{}점, 겹침 {:.0f} %, 결과 하나에 {:,}프레임, {}".format(
            header.nfft, 100.0 * (1.0 - float(header.hop) / header.nfft), header.frames, _device(header))
        values["봉우리(평균)"] = view.format_peak(header.fc_hz, *peak_of(header, picture.avg))
        values["봉우리(순간 최대)"] = view.format_peak(header.fc_hz, *highest_of(header, picture.peak))
        values["늦음"] = "{:.1f} ms".format(header.lateness_us / 1e3)
        values["그리기"] = "{:.1f} 회/s".format(fps)
    if stats is not None:
        header = stats["header"]
        values["연결"] = "접속 {}번, 형식 오류 {}, 보내는 쪽 다시 시작 {}".format(
            stats["connects"], stats["format_errors"], stats["restarts"])
        values["결과"] = "{}장/s, {} MB/s, 받음 {:,}, 못 받음 {:,}".format(
            _number("{:.1f}", stats["results_per_s"]), _number("{:.2f}", stats["bytes_per_s"], 1e-6),
            stats["results"], stats["missed"])
        if header is not None:
            values["받는 속도"] = _number("{:.2f} MS/s", stats["samples_per_s"], 1e-6)
            values["계산한 프레임"] = "{} /s (빠짐없이 계산하면 {:,.0f} /s)".format(
                _number("{:,.0f}", stats["frames_per_s"]), float(header.fs_hz) / header.hop)
            values["빠진 샘플"] = "보드에서 {:,}, 계산이 밀려 {:,}".format(header.samples_lost, header.samples_dropped)
        if stats["results_per_s"]:
            values["워터폴"] = view.waterfall_text(stats["results_per_s"])
    return [(name, values[name]) for name in NAMES]
