"""창. 왼쪽은 접속·표시·측정값, 오른쪽은 상태 줄과 스펙트럼, 워터폴이다.

받기는 link.SpecLink의 스레드가, 쌓기와 글은 model이 맡고 이 파일은 입력과 그리기만 한다. RF 주파수 축, 워터폴의
색, 상태 줄의 색은 젯슨 표시기(iqviewer.window)의 것을 가져다 쓴다.
"""
import sys
import time
import traceback

import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets
import pyqtgraph as pg

from iqviewer import view
from iqviewer import window as viewer

from . import link
from . import model

WINDOW_SIZE = (1500, 900)    # 처음 창 크기. 화면의 사용 영역보다 크면 줄인다
PANEL_WIDTH = 430
PLOT_MARGINS = (6, 8, 1, 1)  # 그래프 안쪽 여백(왼쪽, 위, 오른쪽, 아래). 없으면 pyqtgraph 0.14가 한글 축 이름의 왼쪽과 맨 위 눈금을 자른다
FONT = ("Malgun Gothic", 9)  # Windows의 기본 글꼴(굴림)은 작은 글자에서 소수점이 쉼표처럼 보인다
AVG_COLOR, PEAK_COLOR, HOLD_COLOR = (255, 255, 0), (0, 200, 255), (255, 110, 110)
REFRESH_MS = 20              # 새 결과가 왔는지 보는 간격. 결과의 간격(50 ms쯤)과 비슷하면 둘이 한꺼번에 와 하나를 건너뛴다
CLOSE_WAIT_S = 2.0           # 창을 닫을 때 받는 스레드가 끝나기를 기다리는 시간


def _swatch(color):
    """선의 색을 보이는 작은 네모(표시 선택 칸 앞. 범례를 겸한다)."""
    pixmap = QtGui.QPixmap(16, 4)
    pixmap.fill(QtGui.QColor(*color))
    return QtGui.QIcon(pixmap)


class SpecWindow(QtWidgets.QMainWindow):
    def __init__(self, args, link_factory=link.SpecLink):
        super(SpecWindow, self).__init__()
        self.args = args
        self.link_factory = link_factory
        self.link = None
        self.model = model.SpecModel()
        self.picture = None             # 마지막으로 그린 것
        self.drawn = None               # 그때의 결과 수. None이면 새 결과가 없어도 다시 그린다
        self.axis = None                # 가로축을 맞춘 (중심 주파수, 샘플 속도)
        self.live = True                # 지금 신호의 그림으로 보이는가(흐리게 하지 않음)
        self.loss_watch = model.LossWatch()
        self.growing = False
        self.failure = ""               # 그리다 난 오류
        self.began = time.monotonic()
        self.fps_meter = view.FpsMeter(self.began)

        self.setWindowTitle("스펙트럼 화면")
        root = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(root)
        layout.addWidget(self._build_panel(), 0)
        right = QtWidgets.QVBoxLayout()
        right.setSpacing(viewer.GRID_SPACING)
        right.addWidget(self._build_status_strip(), 0)
        self._build_graphs()
        right.addWidget(self.spec, 1)
        right.addWidget(self.fall, 1)
        layout.addLayout(right, 1)
        self.setCentralWidget(root)
        self._update_controls()
        area = QtWidgets.QApplication.desktop().availableGeometry(self)
        self.resize(*view.fit_window_size(WINDOW_SIZE, (area.width(), area.height()), viewer.FRAME_ALLOWANCE))

        self.timer = QtCore.QTimer(self)
        self.timer.setTimerType(QtCore.Qt.PreciseTimer)   # 기본 시계는 Windows에서 50 ms가 62 ms쯤으로 늘어난다
        self.timer.timeout.connect(self.on_timer)
        self.timer.start(REFRESH_MS)
        if args.start:
            QtCore.QTimer.singleShot(0, self.on_connect)
        if args.duration > 0:
            QtCore.QTimer.singleShot(int(args.duration * 1000), self.close)

    # ---- 화면 만들기 ----------------------------------------------------------------

    def _build_panel(self):
        panel = QtWidgets.QWidget()
        panel.setMinimumWidth(PANEL_WIDTH)
        box = QtWidgets.QVBoxLayout(panel)
        box.addWidget(self._build_connection())
        box.addWidget(self._build_display())
        box.addWidget(self._build_measurements())
        box.addStretch(1)
        scroll = QtWidgets.QScrollArea()             # 낮은 화면에서는 세로로 밀어 본다
        scroll.setWidget(panel)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        scroll.setFixedWidth(PANEL_WIDTH + scroll.verticalScrollBar().sizeHint().width())
        return scroll

    @staticmethod
    def _error_label():
        label = QtWidgets.QLabel("")
        label.setStyleSheet("color: #c00000")
        label.setWordWrap(True)
        return label

    def _build_connection(self):
        group = QtWidgets.QGroupBox("젯슨 접속")
        form = QtWidgets.QFormLayout(group)
        self.f_host = QtWidgets.QLineEdit(self.args.host)
        self.f_port = QtWidgets.QSpinBox()
        self.f_port.setRange(1, 65535)
        self.f_port.setValue(self.args.port)
        self.b_connect = QtWidgets.QPushButton("접속")
        self.b_disconnect = QtWidgets.QPushButton("끊기")
        self.b_connect.clicked.connect(self.on_connect)
        self.b_disconnect.clicked.connect(self.on_disconnect)
        buttons = QtWidgets.QHBoxLayout()
        buttons.addWidget(self.b_connect)
        buttons.addWidget(self.b_disconnect)
        self.input_error = self._error_label()
        form.addRow("주소", self.f_host)
        form.addRow("포트", self.f_port)
        form.addRow(buttons)
        form.addRow(self.input_error)
        return group

    def _build_display(self):
        group = QtWidgets.QGroupBox("표시")
        grid = QtWidgets.QGridLayout(group)
        self.k_avg = QtWidgets.QCheckBox("평균")
        self.k_peak = QtWidgets.QCheckBox("순간 최대")
        self.k_hold = QtWidgets.QCheckBox("누적 최대")
        for column, (check, color) in enumerate(((self.k_avg, AVG_COLOR), (self.k_peak, PEAK_COLOR),
                                                 (self.k_hold, HOLD_COLOR))):
            check.setIcon(_swatch(color))
            check.setChecked(True)
            grid.addWidget(check, 0, column)
        self.b_clear = QtWidgets.QPushButton("누적 최대 지우기")
        self.b_clear.clicked.connect(self.on_clear_hold)
        grid.addWidget(self.b_clear, 1, 2)
        grid.addWidget(QtWidgets.QLabel("워터폴로 볼 선"), 2, 0)
        self.r_avg = QtWidgets.QRadioButton("평균")
        self.r_peak = QtWidgets.QRadioButton("순간 최대")
        self.r_peak.setChecked(True)                 # 한 프레임에만 있는 짧은 신호도 보이는 쪽
        self.r_peak.toggled.connect(self.on_trace)
        grid.addWidget(self.r_avg, 2, 1)
        grid.addWidget(self.r_peak, 2, 2)
        fields = []
        for row, (title, limits) in enumerate((("세로 범위 (dBFS)", viewer.SPECTRUM_Y),
                                               ("워터폴 색 (dBFS)", view.WF_DEFAULT)), start=3):
            grid.addWidget(QtWidgets.QLabel(title), row, 0)
            for column, value in enumerate(limits, start=1):
                field = QtWidgets.QLineEdit("{:g}".format(value))
                field.editingFinished.connect(self.on_ranges)
                grid.addWidget(field, row, column)
                fields.append(field)
        self.f_y_min, self.f_y_max, self.f_wf_min, self.f_wf_max = fields
        self.range_error = self._error_label()
        grid.addWidget(self.range_error, 5, 0, 1, 3)
        return group

    def _build_measurements(self):
        group = QtWidgets.QGroupBox("측정값")
        form = QtWidgets.QFormLayout(group)
        self.m_labels = {}
        for name, text in model.measurement_lines(None, None, 0.0):
            label = QtWidgets.QLabel(text)
            label.setWordWrap(True)
            label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            form.addRow(name, label)
            self.m_labels[name] = label
        return group

    def _build_status_strip(self):
        """그래프 위에 늘 보이는 상태 줄. 높이를 두 줄로 고정해 글이 바뀌어도 그래프가 움직이지 않는다."""
        strip = QtWidgets.QLabel("")
        strip.setWordWrap(True)
        strip.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        font = strip.font()
        font.setBold(True)
        strip.setFont(font)
        strip.setFixedHeight(2 * QtGui.QFontMetrics(font).lineSpacing() + 10)
        self.status_strip = strip
        self.status_level = None
        self._set_status(*model.status_summary(None))
        return strip

    def _set_status(self, level, text):
        self.status_strip.setText(text)
        if level != self.status_level:               # 색은 구분이 바뀔 때만
            self.status_level = level
            self.status_strip.setStyleSheet("background: {}; color: {}; padding: 2px 10px".format(
                *viewer.STATUS_COLORS[level]))

    def _rf_plot(self, left):
        """가로축이 RF 주파수인 그래프. 자료는 중심과의 차이(Hz)로 넣고 눈금 글자만 RF로 적는다."""
        plot = pg.PlotWidget(axisItems={"bottom": viewer.RfAxis(lambda: self.axis[0] if self.axis else 0)})
        plot.setLabel("bottom", "RF 주파수 (MHz)")
        plot.setLabel("left", left)
        plot.getAxis("left").setWidth(viewer.LEFT_AXIS_WIDTH)
        plot.getPlotItem().layout.setContentsMargins(*PLOT_MARGINS)
        plot.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Ignored)
        return plot

    def _build_graphs(self):
        self.spec = self._rf_plot("크기 (dBFS)")
        self.spec.showGrid(x=True, y=True, alpha=0.3)
        self.spec.setYRange(*viewer.SPECTRUM_Y, padding=0)
        # 나중에 넣은 선이 위에 그려진다
        self.c_hold = self.spec.plot(pen=pg.mkPen(HOLD_COLOR))
        self.c_peak = self.spec.plot(pen=pg.mkPen(PEAK_COLOR))
        self.c_avg = self.spec.plot(pen=pg.mkPen(AVG_COLOR))
        for check, curve in ((self.k_avg, self.c_avg), (self.k_peak, self.c_peak), (self.k_hold, self.c_hold)):
            check.toggled.connect(curve.setVisible)

        self.fall = self._rf_plot("지난 결과 (장)")
        self.fall.invertY(True)                      # 0번 줄(가장 최근)이 맨 위
        self.fall.setYRange(0, view.WATERFALL_ROWS, padding=0)
        self.wf_levels = view.WF_DEFAULT
        self.wf_image = pg.ImageItem(axisOrder="row-major")
        self.wf_image.setLookupTable(viewer.waterfall_lut())
        self.wf_image.setLevels(self.wf_levels)
        self.fall.addItem(self.wf_image)
        self.fall.setXLink(self.spec.getViewBox())

        self.stale_label = QtWidgets.QLabel("마지막으로 받은 그림", self.spec)
        self.stale_label.setStyleSheet(viewer.STALE_STYLE)
        self.stale_label.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
        self.stale_label.adjustSize()
        self.stale_label.hide()

    # ---- 조작 -----------------------------------------------------------------------

    def _update_controls(self):
        busy = self.link is not None and self.link.running()
        for widget in (self.f_host, self.f_port, self.b_connect):
            widget.setEnabled(not busy)
        self.b_disconnect.setEnabled(busy)

    def on_connect(self):
        host = self.f_host.text().strip()
        if not host:
            self.input_error.setText("주소를 넣으세요")
            self.f_host.setFocus()
            return
        self.input_error.setText("")
        self.model = model.SpecModel()               # 앞 접속에서 늦게 오는 결과가 섞이지 않게 새로 만든다
        self.picture = self.drawn = None
        for curve in (self.c_avg, self.c_peak, self.c_hold):
            curve.setData(np.empty(0), np.empty(0))
        self.wf_image.clear()
        self.loss_watch, self.growing = model.LossWatch(), False
        self.link = self.link_factory(host, self.f_port.value(), self.model.add)
        self.link.start()
        self.timer.start()                           # 그리다 난 오류로 멈췄으면 다시 돌린다
        self.setWindowTitle("스펙트럼 화면 - {}:{}".format(host, self.f_port.value()))
        self._update_controls()

    def on_disconnect(self):
        if self.link is not None:
            self.link.stop(0)                        # 요청만 한다. 끝난 것은 다음 갱신에서 본다
        self._update_controls()

    def on_clear_hold(self):
        self.model.clear_hold()
        self.drawn = None

    def on_trace(self, _checked=None):
        self.drawn = None

    def on_ranges(self):
        """세로 범위와 워터폴 색 범위를 읽는다. 틀린 것은 까닭을 보이고 앞의 값을 그대로 쓴다."""
        errors = []
        try:
            self.spec.setYRange(*view.parse_wf_range(self.f_y_min.text(), self.f_y_max.text()), padding=0)
        except ValueError as error:
            errors.append("세로 범위: {}".format(error))
        try:
            self.wf_levels = view.parse_wf_range(self.f_wf_min.text(), self.f_wf_max.text())
            self.wf_image.setLevels(self.wf_levels)
        except ValueError as error:
            errors.append("워터폴 색: {}".format(error))
        self.range_error.setText("\n".join(errors))

    # ---- 갱신 -----------------------------------------------------------------------

    def each_second(self, stats):
        self.growing = self.loss_watch.update(stats)

    def on_timer(self):
        try:
            self.refresh()
        except Exception as error:   # 숨기면 멈춘 그림이 지금 신호처럼 보인다
            traceback.print_exc()
            self.timer.stop()
            self.failure = "{}: {}".format(type(error).__name__, error)
            if self.link is not None:
                self.link.stop(CLOSE_WAIT_S)
            self._set_live(False)
            self._set_status(view.LEVEL_BAD, "그리다 오류가 나서 멈춤 · " + self.failure)
            self._update_controls()

    def refresh(self):
        stats = self.link.stats() if self.link is not None else None
        live = model.is_live(stats)
        if self.fps_meter.update(time.monotonic(), live) and stats is not None:
            self.each_second(stats)
        if self.model.count and self.drawn != self.model.count:
            self._draw(self.model.snapshot(model.PEAK if self.r_peak.isChecked() else model.AVG))
        self._set_live(live or self.picture is None)
        self._set_status(*model.status_summary(stats, self.growing))
        for name, text in model.measurement_lines(stats, self.picture, self.fps_meter.fps):
            self.m_labels[name].setText(text)
        self._update_controls()

    def _draw(self, picture):
        self.picture, self.drawn = picture, picture.count
        axis = (picture.header.fc_hz, picture.header.fs_hz)
        if axis != self.axis:
            self._set_axis(axis)
        x = picture.offset_hz
        self.c_avg.setData(x, picture.avg)
        self.c_peak.setData(x, picture.peak)
        if picture.hold is None:
            self.c_hold.setData(np.empty(0), np.empty(0))
        else:
            self.c_hold.setData(x, picture.hold)
        self.wf_image.setImage(picture.image, autoLevels=False, levels=self.wf_levels)
        self.wf_image.setTransform(QtGui.QTransform(picture.dx_hz, 0.0, 0.0, 1.0, picture.x0_hz, 0.0))
        self.fps_meter.frame()

    def _set_axis(self, axis):
        self.axis = axis
        half = axis[1] / 2.0
        self.spec.setXRange(-half, half, padding=0)  # 워터폴은 이어져 있어 따라온다
        for plot in (self.spec, self.fall):          # 범위가 그대로여도 눈금 글자(RF 주파수)는 다시 만든다
            bottom = plot.getAxis("bottom")
            bottom.picture = None
            bottom.update()

    def _set_live(self, live):
        """지금 신호가 아니면 남은 그림을 흐리게 하고 글을 띄운다."""
        if not live:
            self.stale_label.move(max(0, (self.spec.width() - self.stale_label.width()) // 2), viewer.STALE_TOP)
        if live == self.live:
            return
        self.live = live
        for item in (self.c_avg, self.c_peak, self.c_hold, self.wf_image):
            item.setOpacity(1.0 if live else view.STALE_OPACITY)
        self.stale_label.setVisible(not live)

    def closeEvent(self, event):   # noqa: N802  (Qt의 이름)
        self.timer.stop()
        if self.args.screenshot:
            if not self.grab().save(self.args.screenshot):
                print("화면을 저장하지 못함: " + self.args.screenshot, file=sys.stderr)
        if self.link is not None:
            self.link.stop(CLOSE_WAIT_S)
        event.accept()


def run(args):
    """창을 띄우고, 닫히면 요약(dict)을 돌려준다."""
    # 화면 배율(125 %, 150 %)에 맞춰 글자와 칸을 함께 키운다. 앱을 만들기 전에 정해야 한다
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling)
    QtGui.QGuiApplication.setHighDpiScaleFactorRoundingPolicy(QtCore.Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QtWidgets.QApplication(sys.argv[:1])
    app.setFont(QtGui.QFont(*FONT))
    win = SpecWindow(args)
    win.show()
    app.exec_()
    out = {"elapsed_s": round(time.monotonic() - win.began, 3), "frames_drawn": win.fps_meter.frames}
    out.update(win.fps_meter.summary(skip=1))        # 첫 1초(접속과 첫 그리기)는 뺀다
    if win.link is not None:
        stats = win.link.stats()
        out.update((key, stats[key]) for key in ("results", "missed", "restarts", "bytes", "connects", "format_errors"))
        out["link"] = stats["state"]
    if win.failure:
        out["failure"] = win.failure
    return out
