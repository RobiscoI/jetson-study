"""스펙트럼 창. PyQt5 5.10과 pyqtgraph 0.10(Ubuntu 18.04의 패키지)에서 동작해야 한다."""
import sys
import time

from PyQt5 import QtCore, QtWidgets
import pyqtgraph as pg

from . import client as icd
from . import dsp
from . import report

REFRESH_MS = 50       # 화면 타이머 주기. 초당 최대 20회 그린다


class SpectrumWindow(QtWidgets.QMainWindow):
    def __init__(self, args, client):
        super(SpectrumWindow, self).__init__()
        self.args, self.client = args, client
        self.meter = icd.RateMeter()
        self.rate = (0.0, 0.0)
        self.freq = dsp.freq_axis(args.fs, args.nfft)
        self.frames = 0                  # 그린 횟수(누적)
        self.fps = 0.0
        self.fps_history = []            # 1초마다 잰 초당 그리기 횟수(수신 중일 때만)
        self._fps_frames, self._fps_time = 0, time.monotonic()
        self.began = time.monotonic()

        self.setWindowTitle("IQ 표시기 - RX{} | 중심 {:.6f} MHz | {:.3f} MS/s".format(
            args.show_ch, args.fc / 1e6, args.fs / 1e6))
        self.plot = pg.PlotWidget()
        self.plot.setLabel("bottom", "중심 주파수와의 차이", units="Hz")
        self.plot.setLabel("left", "크기 (dBFS)")
        self.plot.showGrid(x=True, y=True, alpha=0.3)
        self.plot.setYRange(-130, 5)
        self.plot.setXRange(self.freq[0], self.freq[-1], padding=0)
        self.curve = self.plot.plot(pen=pg.mkPen("y"))
        self.status = QtWidgets.QLabel("")
        self.status.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)

        box = QtWidgets.QWidget()
        layout = QtWidgets.QVBoxLayout(box)
        layout.addWidget(self.plot, 1)
        layout.addWidget(self.status)
        self.setCentralWidget(box)
        self.resize(1000, 600)

        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(REFRESH_MS)
        if args.duration > 0:
            QtCore.QTimer.singleShot(int(args.duration * 1000), self.close)

    def refresh(self):
        stats = self.client.stats()
        now = stats["time"]
        if now - self._fps_time >= 1.0:
            self.fps = (self.frames - self._fps_frames) / (now - self._fps_time)
            if stats["state"] == icd.RECEIVING:
                self.fps_history.append(self.fps)
            self._fps_frames, self._fps_time = self.frames, now
            self.rate = self.meter.update(stats)
        tone_text = ""
        if stats["state"] == icd.RECEIVING:
            iq = self.client.latest(self.args.nfft * self.args.navg, self.args.show_index)
            spectrum = dsp.spectrum_dbfs(iq, self.args.full_scale, self.args.nfft, self.args.navg)
            if spectrum is not None:
                self.curve.setData(self.freq, spectrum)
                self.frames += 1
                peak = dsp.peak_bin(spectrum)
                tone_text = " | 피크 {:+,.0f} Hz, {:.1f} dBFS".format(
                    self.freq[peak], dsp.tone_level_dbfs(spectrum, peak))
        self.status.setText(report.status_line(stats, self.rate[0]) + " | 초당 {:.1f}회 그림".format(self.fps) + tone_text)

    def closeEvent(self, event):
        self.timer.stop()
        if self.args.screenshot:
            self.grab().save(self.args.screenshot)
        self.elapsed = time.monotonic() - self.began
        event.accept()


def run(args, client):
    """창을 띄우고, 닫히면 요약을 돌려준다."""
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    win = SpectrumWindow(args, client)
    win.show()
    app.exec_()
    elapsed = getattr(win, "elapsed", time.monotonic() - win.began)
    extra = {"frames": win.frames, "refresh_ms": REFRESH_MS}
    steady = sorted(win.fps_history[1:])     # 첫 1초(접속과 첫 그리기)는 뺀다
    if steady:
        extra["fps_n"] = len(steady)
        extra["fps_median"] = round(steady[len(steady) // 2], 2)
        extra["fps_min"] = round(steady[0], 2)
    summary = report.summarize(args, client, elapsed, extra)
    return report.finish(summary, client)
