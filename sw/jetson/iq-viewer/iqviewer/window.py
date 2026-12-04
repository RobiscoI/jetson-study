"""표시기 창. PyQt5 5.10과 pyqtgraph 0.10(Ubuntu 18.04의 패키지)에서 동작해야 한다.

왼쪽: 수신 설정, 시작·정지, 표시 선택, 측정값. 오른쪽: 켜진 그래프만 격자로 놓는다.
계산과 켜고 끄기의 판단은 view.GraphSet(Qt 없음)이 맡고, 이 파일은 입력과 그리기만 한다.
"""
import sys
import time

from PyQt5 import QtCore, QtWidgets
import pyqtgraph as pg

from . import client as icd
from . import report
from . import view

REFRESH_MS = 50       # 화면 타이머 주기. 초당 최대 20회 그린다
SPECTRUM_Y = (-130, 5)


class RfAxis(pg.AxisItem):
    """곡선은 중심과의 차이(Hz)로 그리고, 눈금 글자만 RF 주파수(MHz)로 적는다(FR-31, 질문 Q1 A).

    915,000,000 같은 큰 값을 좌표로 쓰면 그리기 단계에서 정밀도 문제가 생길 수 있어서다.
    """

    def __init__(self, fc_getter, **kwargs):
        super(RfAxis, self).__init__("bottom", **kwargs)
        self._fc = fc_getter

    def tickStrings(self, values, scale, spacing):   # noqa: N802  (pyqtgraph의 이름)
        return view.rf_tick_strings(values, spacing * scale, self._fc())


def _client_factory(host, port, config):
    return icd.IcdClient(host, port, config)


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, args, client_factory=None):
        super(MainWindow, self).__init__()
        self.args = args
        self.client_factory = client_factory or _client_factory
        self.client = None
        self.client_channels = [c - 1 for c in args.channels]    # 지금 클라이언트가 받는 채널(0부터)
        self.settings = view.ViewSettings(args.fc, args.fs, args.full_scale, args.nfft, args.navg,
                                          args.time_samples)
        self.graphs = view.GraphSet(self.settings, enabled=args.graphs)
        self.rate_meter = icd.RateMeter()
        self.rate = 0.0
        self.began = time.monotonic()
        self.fps_meter = view.FpsMeter(self.began)
        self.last_results = None
        self.print_status = not getattr(args, "quiet", False)
        self.printed_state = None
        self.titled = None              # 창 제목에 설정을 적은 (클라이언트, 스트림 번호)

        self.setWindowTitle("IQ 표시기")
        root = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(root)
        layout.addWidget(self._build_panel(), 0)
        self.graph_area = QtWidgets.QWidget()
        self.grid = QtWidgets.QGridLayout(self.graph_area)
        self.grid.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.graph_area, 1)
        self.setCentralWidget(root)
        self._build_graphs()
        self._relayout()
        self._update_controls()
        self.resize(1800, 1000)

        self.timer = QtCore.QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(REFRESH_MS)
        if args.start:
            QtCore.QTimer.singleShot(0, self.on_start)
        if args.duration > 0:
            QtCore.QTimer.singleShot(int(args.duration * 1000), self.close)

    # ---- 화면 만들기 ----------------------------------------------------------------

    def _build_panel(self):
        a = self.args
        panel = QtWidgets.QWidget()
        panel.setMinimumWidth(430)
        box = QtWidgets.QVBoxLayout(panel)

        setup = QtWidgets.QGroupBox("수신 설정")
        form = QtWidgets.QFormLayout(setup)
        self.f_host = QtWidgets.QLineEdit(a.host)
        self.f_port = QtWidgets.QSpinBox()
        self.f_port.setRange(1, 65535)
        self.f_port.setValue(a.port)
        self.f_fc = QtWidgets.QLineEdit("{:.6f}".format(a.fc / 1e6))
        self.f_fs = QtWidgets.QComboBox()
        self.f_fs.setEditable(True)
        for hz in view.RATE_PRESETS:
            self.f_fs.addItem(view.format_rate(hz))
        self.f_fs.setEditText(view.format_rate(a.fs))
        self.f_bw = QtWidgets.QLineEdit(str(a.bw))
        self.f_ch = QtWidgets.QComboBox()
        for text in ("RX1", "RX2", "RX1+RX2"):
            self.f_ch.addItem(text)
        self.f_ch.setCurrentIndex(a.ch_mask - 1)
        self.f_gain_mode = QtWidgets.QComboBox()
        for mode in (0, 1, 2):
            self.f_gain_mode.addItem(str(mode))
        self.f_gain_mode.setCurrentIndex(a.gain_mode if a.gain_mode in (0, 1, 2) else 0)
        self.f_gain_db = QtWidgets.QSpinBox()
        self.f_gain_db.setRange(-32768, 32767)
        self.f_gain_db.setValue(a.gain_db)
        self.f_pkt = QtWidgets.QSpinBox()
        self.f_pkt.setRange(1, 2147483647)
        self.f_pkt.setValue(a.pkt_samples)
        self.f_full = QtWidgets.QDoubleSpinBox()
        self.f_full.setDecimals(1)
        self.f_full.setRange(1.0, 1e9)
        self.f_full.setValue(a.full_scale)
        form.addRow("주소", self.f_host)
        form.addRow("포트", self.f_port)
        form.addRow("중심 주파수 (MHz)", self.f_fc)
        form.addRow("샘플률", self.f_fs)
        form.addRow("대역폭 (Hz)", self.f_bw)
        form.addRow("채널", self.f_ch)
        gain = QtWidgets.QHBoxLayout()
        gain.addWidget(self.f_gain_mode)
        gain.addWidget(self.f_gain_db)
        form.addRow("이득 모드 / dB", gain)
        form.addRow("블록 (샘플)", self.f_pkt)
        form.addRow("풀스케일", self.f_full)
        buttons = QtWidgets.QHBoxLayout()
        self.b_start = QtWidgets.QPushButton("시작")
        self.b_stop = QtWidgets.QPushButton("정지")
        self.b_start.clicked.connect(self.on_start)
        self.b_stop.clicked.connect(self.on_stop)
        buttons.addWidget(self.b_start)
        buttons.addWidget(self.b_stop)
        form.addRow(buttons)
        self.input_error = QtWidgets.QLabel("")
        self.input_error.setStyleSheet("color: #c00000")
        self.input_error.setWordWrap(True)
        form.addRow(self.input_error)
        self.setup_fields = [self.f_host, self.f_port, self.f_fc, self.f_fs, self.f_bw, self.f_ch,
                             self.f_gain_mode, self.f_gain_db, self.f_pkt, self.f_full]
        box.addWidget(setup)

        show = QtWidgets.QGroupBox("표시")
        grid = QtWidgets.QGridLayout(show)
        self.r_rx1 = QtWidgets.QRadioButton("RX1")
        self.r_rx2 = QtWidgets.QRadioButton("RX2")
        (self.r_rx2 if a.show_ch == 2 else self.r_rx1).setChecked(True)
        grid.addWidget(QtWidgets.QLabel("채널"), 0, 0)
        grid.addWidget(self.r_rx1, 0, 1)
        grid.addWidget(self.r_rx2, 0, 2)
        self.checks = {}
        for row, name in enumerate(self.graphs.names(), start=1):
            check = QtWidgets.QCheckBox(view.GRAPH_TITLES.get(name, name))
            check.setChecked(self.graphs.enabled[name])
            check.toggled.connect(lambda on, name=name: self.on_toggle(name, on))
            self.checks[name] = check
            grid.addWidget(check, row, 0)
        self.f_nfft = QtWidgets.QComboBox()
        sizes = sorted(set(view.FFT_SIZES) | {a.nfft})
        for size in sizes:
            self.f_nfft.addItem(str(size))
        self.f_nfft.setCurrentIndex(sizes.index(a.nfft))
        self.f_nfft.currentIndexChanged.connect(self.on_display_option)
        self.f_navg = QtWidgets.QSpinBox()
        self.f_navg.setRange(*view.NAVG_RANGE)
        self.f_navg.setValue(min(max(a.navg, view.NAVG_RANGE[0]), view.NAVG_RANGE[1]))
        self.f_navg.valueChanged.connect(self.on_display_option)
        self.f_tsamp = QtWidgets.QSpinBox()
        self.f_tsamp.setRange(*view.TIME_SAMPLES_RANGE)
        self.f_tsamp.setValue(a.time_samples)
        self.f_tsamp.valueChanged.connect(self.on_display_option)
        grid.addWidget(QtWidgets.QLabel("FFT"), 1, 1)
        grid.addWidget(self.f_nfft, 1, 2)
        grid.addWidget(QtWidgets.QLabel("평균"), 1, 3)
        grid.addWidget(self.f_navg, 1, 4)
        grid.addWidget(QtWidgets.QLabel("샘플"), 3, 1)
        grid.addWidget(self.f_tsamp, 3, 2)
        box.addWidget(show)

        meas = QtWidgets.QGroupBox("측정값")
        mform = QtWidgets.QFormLayout(meas)
        self.m_labels = []
        for name, _text in view.measurement_lines(None, 0.0, None, 0.0, False):
            label = QtWidgets.QLabel("-")
            label.setWordWrap(True)
            label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            mform.addRow(name, label)
            self.m_labels.append(label)
        # 상태 칸은 오류 이유가 붙으면 두 줄이 된다. 처음부터 두 줄 높이를 잡아 왼쪽 칸들이 흔들리지 않게 한다.
        self.m_labels[0].setMinimumHeight(2 * self.m_labels[0].fontMetrics().lineSpacing())
        box.addWidget(meas)
        box.addStretch(1)
        return panel

    def _build_graphs(self):
        self.plots = {}
        spec = pg.PlotWidget(axisItems={"bottom": RfAxis(lambda: self.settings.fc_hz)})
        spec.setLabel("bottom", "RF 주파수 (MHz)")
        spec.setLabel("left", "크기 (dBFS)")
        spec.showGrid(x=True, y=True, alpha=0.3)
        spec.setYRange(*SPECTRUM_Y)
        self.c_spec = spec.plot(pen=pg.mkPen("y"))
        self.plots[view.SPECTRUM] = spec

        hist = pg.PlotWidget()
        hist.addLegend()
        hist.setLabel("bottom", "값 (int16)")
        hist.setLabel("left", "개수")
        hist.showGrid(x=True, y=True, alpha=0.3)
        self.c_hist_i = hist.plot([0, 1], [0], stepMode=True, pen=pg.mkPen("c"), name="I")
        self.c_hist_q = hist.plot([0, 1], [0], stepMode=True, pen=pg.mkPen("m"), name="Q")
        self.l_fs_lo = pg.InfiniteLine(angle=90, pen=pg.mkPen("r", style=QtCore.Qt.DashLine))
        self.l_fs_hi = pg.InfiniteLine(angle=90, pen=pg.mkPen("r", style=QtCore.Qt.DashLine))
        hist.addItem(self.l_fs_lo)
        hist.addItem(self.l_fs_hi)
        self.plots[view.HISTOGRAM] = hist

        tplot = pg.PlotWidget()
        tplot.addLegend()
        tplot.setLabel("bottom", "시간 (ms)")
        tplot.setLabel("left", "값 (int16)")
        tplot.showGrid(x=True, y=True, alpha=0.3)
        self.c_time_i = tplot.plot(pen=pg.mkPen("c"), name="I")
        self.c_time_q = tplot.plot(pen=pg.mkPen("m"), name="Q")
        self.plots[view.TIME] = tplot
        self._apply_scale()

    def _apply_scale(self):
        fs = self.settings.full_scale
        self.l_fs_lo.setValue(-fs)
        self.l_fs_hi.setValue(fs)
        self.plots[view.HISTOGRAM].setXRange(-fs * 1.05, fs * 1.05, padding=0)
        self.plots[view.TIME].setYRange(-fs, fs, padding=0.02)
        half = self.settings.fs_hz / 2.0
        self.plots[view.SPECTRUM].setXRange(-half, half, padding=0)

    def _relayout(self):
        for widget in self.plots.values():
            self.grid.removeWidget(widget)
            widget.hide()
        visible = [name for name in self.graphs.names() if self.graphs.enabled[name]]
        for name, row, col, rowspan, colspan in view.layout_positions(visible):
            self.grid.addWidget(self.plots[name], row, col, rowspan, colspan)
            self.plots[name].show()

    # ---- 조작 -----------------------------------------------------------------------

    def read_fields(self):
        """입력값 -> (host, port, config, full_scale).

        형식이 틀리면 "칸 이름: 이유"의 ValueError를 내고 그 칸으로 입력 위치를 옮긴다.
        """
        def field(widget, label, parse):
            try:
                return parse()
            except ValueError as error:
                widget.setFocus()
                raise ValueError("{}: {}".format(label, error))

        def need_host():
            if not self.f_host.text().strip():
                raise ValueError("주소를 넣으세요")
            return self.f_host.text().strip()

        host = field(self.f_host, "주소", need_host)
        config = dict(fc_hz=field(self.f_fc, "중심 주파수", lambda: view.parse_mhz(self.f_fc.text())),
                      fs_hz=field(self.f_fs, "샘플률", lambda: view.parse_rate(self.f_fs.currentText())),
                      bw_hz=field(self.f_bw, "대역폭", lambda: view.parse_int(self.f_bw.text(), "대역폭")),
                      ch_mask=self.f_ch.currentIndex() + 1, gain_mode=self.f_gain_mode.currentIndex(),
                      gain_db=self.f_gain_db.value(), pkt_samples=self.f_pkt.value())
        problem = icd.check_config(config)
        if problem:
            widgets = dict(fc_hz=(self.f_fc, "중심 주파수"), fs_hz=(self.f_fs, "샘플률"), bw_hz=(self.f_bw, "대역폭"),
                           gain_db=(self.f_gain_db, "이득"), pkt_samples=(self.f_pkt, "블록"))
            key = problem.split("는", 1)[0]
            widget, label = widgets.get(key, (None, None))
            if widget is not None:
                widget.setFocus()
                problem = "{}: {}".format(label, problem)
            raise ValueError(problem)
        return host, self.f_port.value(), config, self.f_full.value()

    def running(self):
        return self.client is not None and self.client.running()

    def on_start(self):
        if self.running():
            return
        try:
            host, port, config, full_scale = self.read_fields()
        except ValueError as error:
            self.input_error.setText(str(error))
            return
        self.input_error.setText("")
        client = self.client_factory(host, port, config)
        self.client = client
        self.client_channels = list(client.channels)
        self.settings.fc_hz, self.settings.fs_hz = config["fc_hz"], config["fs_hz"]
        self.settings.full_scale = float(full_scale)
        self._apply_scale()
        self.rate_meter = icd.RateMeter()
        self.rate = 0.0
        self.last_results = None
        client.start()
        self._update_controls()
        self.setWindowTitle("IQ 표시기 - {}:{}".format(host, port))   # 설정은 보드가 받아들인 뒤 refresh()가 적는다

    def on_stop(self):
        if self.client is not None:
            self.client.stop(timeout=0)     # 정지만 요청한다. 끝나면 refresh()가 버튼을 바꾼다
        self._update_controls()

    def on_toggle(self, name, on):
        self.graphs.set_enabled(name, on)
        self._relayout()

    def on_display_option(self, *_ignored):
        self.settings.nfft = int(self.f_nfft.currentText())
        self.settings.navg = self.f_navg.value()
        self.settings.time_samples = self.f_tsamp.value()

    def _update_controls(self):
        busy = self.running()
        for field in self.setup_fields:
            field.setEnabled(not busy)
        self.b_start.setEnabled(not busy)
        self.b_stop.setEnabled(busy)
        channels = self.client_channels if busy else [
            c - 1 for c in ((1,), (2,), (1, 2))[self.f_ch.currentIndex()]]
        self.r_rx1.setEnabled(0 in channels)
        self.r_rx2.setEnabled(1 in channels)
        if not self.r_rx1.isEnabled() and self.r_rx1.isChecked():
            self.r_rx2.setChecked(True)
        if not self.r_rx2.isEnabled() and self.r_rx2.isChecked():
            self.r_rx1.setChecked(True)

    def channel_index(self):
        """그릴 채널의 위치(받는 채널 중 몇 번째인가)."""
        wanted = 1 if self.r_rx2.isChecked() else 0
        return self.client_channels.index(wanted) if wanted in self.client_channels else 0

    # ---- 갱신 -----------------------------------------------------------------------

    def refresh(self):
        now = time.monotonic()
        client = self.client
        stats = client.stats() if client is not None else None
        receiving = stats is not None and stats["state"] == icd.RECEIVING
        new_second = self.fps_meter.update(now, receiving)
        if new_second and stats is not None:
            self.rate = self.rate_meter.update(stats)[0]
        results = None
        if receiving and (client, stats["stream_id"]) != self.titled:
            self.titled = (client, stats["stream_id"])
            self.setWindowTitle("IQ 표시기 - {}:{} | {}".format(client.host, client.port, view.config_text(stats["config"])))
        if receiving:
            results = self.graphs.tick(client, self.channel_index())
            self.draw(results)
            self.fps_meter.frame()
            self.last_results = results
        for label, (_name, text) in zip(self.m_labels, view.measurement_lines(
                stats, self.rate, results, self.fps_meter.fps, receiving)):
            label.setText(text)
        self._update_controls()
        state = stats["state"] if stats is not None else None
        if self.print_status and (new_second or state != self.printed_state):
            self._print_status(stats, results)      # 1초마다, 그리고 상태가 바뀐 갱신에서 바로
        self.printed_state = state

    def draw(self, results):
        spec = results.get(view.SPECTRUM)
        if spec is not None:
            self.c_spec.setData(spec["offset_hz"], spec["dbfs"])
        hist = results.get(view.HISTOGRAM)
        if hist is not None:
            self.c_hist_i.setData(hist.edges, hist.i, stepMode=True)
            self.c_hist_q.setData(hist.edges, hist.q, stepMode=True)
            self.plots[view.HISTOGRAM].setTitle(
                "I σ {:.1f}, Q σ {:.1f} | 양 끝 칸 {:.2f} %".format(hist.std[0], hist.std[1], 100.0 * hist.end_fraction))
        wave = results.get(view.TIME)
        if wave is not None:
            self.c_time_i.setData(wave["t_ms"], wave["i"])
            self.c_time_q.setData(wave["t_ms"], wave["q"])

    def _print_status(self, stats, results):
        """상태 한 줄(1초마다와 상태가 바뀔 때). 측정 기록에서 상태가 바뀐 시각을 찾는 데 쓴다."""
        clock = time.strftime("%H:%M:%S") + ".{:03d}".format(int((time.time() % 1) * 1000))
        if stats is None:
            print("{} 정지(시작 전)".format(clock))
        else:
            text = report.status_line(stats, self.rate) + " | 초당 {:.1f}회 그림".format(self.fps_meter.fps)
            if results is not None:
                if results.get("power") is not None:
                    text += " | 전력 {:.2f} dBFS".format(results["power"])
                spec = results.get(view.SPECTRUM)
                if spec is not None:
                    text += " | 피크 " + view.format_peak(stats["config"]["fc_hz"], spec["peak_offset_hz"], spec["peak_dbfs"])
                hist = results.get(view.HISTOGRAM)
                if hist is not None:
                    text += " | σ I {:.1f} Q {:.1f}, 양 끝 {:.3f} %".format(hist.std[0], hist.std[1], 100.0 * hist.end_fraction)
            print("{} {}".format(clock, text))
        sys.stdout.flush()

    def closeEvent(self, event):   # noqa: N802  (Qt의 이름)
        self.timer.stop()
        if self.args.screenshot:
            self.grab().save(self.args.screenshot)
        self.elapsed = time.monotonic() - self.began
        event.accept()


def run(args, client_factory=None):
    """창을 띄우고, 닫히면 요약을 돌려준다."""
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(sys.argv[:1])
    win = MainWindow(args, client_factory)
    win.show()
    app.exec_()
    elapsed = getattr(win, "elapsed", time.monotonic() - win.began)
    extra = {"frames": win.fps_meter.frames, "refresh_ms": REFRESH_MS,
             "graphs": [name for name in win.graphs.names() if win.graphs.enabled[name]],
             "nfft": win.settings.nfft, "navg": win.settings.navg}
    extra.update(win.fps_meter.summary(skip=1))   # 첫 1초(접속과 첫 그리기)는 뺀다
    summary = report.summarize(args, win.client, elapsed, extra)
    return report.finish(summary, win.client)
