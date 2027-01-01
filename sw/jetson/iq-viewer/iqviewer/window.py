"""표시기 창. 두 젯슨의 Ubuntu 패키지에서 모두 동작해야 한다: PyQt5 5.10과 pyqtgraph 0.10(18.04, Nano 2GB),
PyQt5 5.15와 pyqtgraph 0.12(22.04, Orin Nano Super).

왼쪽(세로 스크롤): 수신 설정, 시작·정지, 신호 정보, 표시 선택, 측정값. 오른쪽: 위에 늘 보이는 상태 줄,
아래에 켜진 그래프만 격자로 놓는다(창이 작으면 그래프 영역을 세로로 스크롤).
계산과 켜고 끄기의 판단은 view.GraphSet(Qt 없음)이 맡고, 이 파일은 입력과 그리기만 한다.
"""
import sys
import time

import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets
import pyqtgraph as pg

from . import client as icd
from . import report
from . import view

REFRESH_MS = 50       # 화면 타이머 주기. 초당 최대 20회 그린다
SPECTRUM_Y = (-130, 5)
LEFT_AXIS_WIDTH = 60  # 스펙트럼과 워터폴의 왼쪽 축 폭을 같게 해 가로축(RF 주파수)을 위아래로 맞춘다
# 워터폴 색표(5단계): 어두운 파랑 -> 파랑 -> 청록 -> 노랑 -> 빨강
WATERFALL_COLORS = ((0, 0, 64), (0, 64, 255), (0, 255, 255), (255, 255, 0), (255, 0, 0))
CONSTELLATION_RANGE = {"raw": 1.0, "symbols": 1.5}   # 받은 IQ는 풀스케일 기준 ±1, 심볼은 평균 전력 1 기준 ±1.5
CONSTELLATION_COLOR = (0, 255, 255, 160)   # 성상도 점의 색(alpha 160, 겹치면 밝아짐)
CONSTELLATION_DOT = 3                      # 성상도 점: 굵기 3, 네모 끝인 아주 짧은 선 -> 3x3화소 네모
EYE_Y = 1.5
MESSAGE_COLOR = (255, 200, 0)
HIST_TITLE_S = 1.0    # 히스토그램 제목(σ, 양 끝 칸 비율)을 바꾸는 간격(초). 갱신마다 바꾸면 제목 칸 배치가 다시 돈다
WINDOW_SIZE = (1800, 1000)   # 처음 창 크기. 화면의 사용 영역보다 크면 줄인다
# 창 관리자가 창 밖에 붙이는 테두리(가로 합, 세로 합). 젯슨 화면(LXDE, openbox)의 _NET_FRAME_EXTENTS 2, 2, 29, 2(관찰).
FRAME_ALLOWANCE = (4, 31)
GRID_SPACING = 6      # 그래프 사이 간격(화소). 그래프 영역의 최소 높이를 계산하는 데도 쓴다
# 상태 줄의 색(작업 261224-ui-review viewer-status): 구분 -> (바탕, 글자)
STATUS_COLORS = {view.LEVEL_IDLE: ("#d8d8d8", "#202020"), view.LEVEL_OK: ("#1e7d32", "#ffffff"),
                 view.LEVEL_WARN: ("#f2c200", "#202020"), view.LEVEL_BAD: ("#c62828", "#ffffff")}
STALE_STYLE = "color: rgb(255, 200, 0); background: rgba(0, 0, 0, 190); padding: 3px 10px; font-weight: bold"
STALE_TOP = 40        # 그래프 위쪽 끝에서 "마지막으로 받은 그림" 글까지(화소). 히스토그램의 제목 줄 아래
# 수신 중이 아닐 때 이전 그림이 남는 그래프. 성상도와 눈 다이어그램은 수신 중이 아니면 지운다.
STALE_GRAPHS = (view.SPECTRUM, view.WATERFALL, view.HISTOGRAM, view.TIME)


class RfAxis(pg.AxisItem):
    """곡선은 중심과의 차이(Hz)로 그리고, 눈금 글자만 RF 주파수(MHz)로 적는다(FR-31, 질문 Q1 A).

    915,000,000 같은 큰 값을 좌표로 쓰면 그리기 단계에서 정밀도 문제가 생길 수 있어서다.
    """

    def __init__(self, fc_getter, **kwargs):
        super(RfAxis, self).__init__("bottom", **kwargs)
        self._fc = fc_getter
        # 자동 SI 배율을 끈다(결함 7). 켜 두면 범위가 ±1 MHz 이상(2 MS/s 이상)일 때 배율 1e-6이 tickStrings의
        # scale로 와서 간격을 0.2 Hz로 읽어 소수 여섯째 자리까지 적고, 축 이름에 "(x1e+06)"이 붙는다.
        # 축 이름을 붙이기 전(지금)에 꺼야 배율이 1로 남는다.
        self.enableAutoSIPrefix(False)

    def tickStrings(self, values, scale, spacing):   # noqa: N802  (pyqtgraph의 이름)
        return view.rf_tick_strings(values, spacing * scale, self._fc())


class ClientSignal(QtCore.QObject):
    """수신 스레드에서 상태가 바뀐 것을 화면 스레드로 넘긴다((2) 고침).

    IcdClient의 on_state로 state_changed.emit을 주고, 창은 대기열 연결로 받는다. 수신 스레드에서
    위젯을 직접 건드리지 않는다.
    """
    state_changed = QtCore.pyqtSignal(str)


def _client_factory(host, port, config, on_state=None, transport="tcp"):
    return icd.IcdClient(host, port, config, on_state=on_state, transport=transport)


TRANSPORT_ITEMS = ("TCP", "UDP (실험)")   # "전송" 칸(작업 261205 FR-12). 순서는 icd.TRANSPORTS와 같다


def waterfall_lut():
    """워터폴의 색표(256 x RGB, uint8). pyqtgraph 0.10의 ColorMap으로 만든다."""
    colors = np.array([color + (255,) for color in WATERFALL_COLORS], dtype=np.ubyte)
    cmap = pg.ColorMap(np.linspace(0.0, 1.0, len(colors)), colors)
    return cmap.getLookupTable(0.0, 1.0, 256, alpha=False)


def _message_item(plot):
    """그래프 가운데에 안내 글을 보이는 글자 항목."""
    item = pg.TextItem("", color=MESSAGE_COLOR, anchor=(0.5, 0.5))
    plot.addItem(item)
    item.setPos(0.0, 0.0)
    return item


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, args, client_factory=None):
        super(MainWindow, self).__init__()
        self.args = args
        self.client_factory = client_factory or _client_factory
        self.client = None
        self.client_channels = [c - 1 for c in args.channels]    # 지금 클라이언트가 받는 채널(0부터)
        signal = view.SignalInfo(args.symbol_rate, args.rolloff, args.timing)
        self.settings = view.ViewSettings(args.fc, args.fs, args.full_scale, args.nfft, args.navg,
                                          args.time_samples, signal)
        self.graphs = view.GraphSet(self.settings, enabled=args.graphs)
        # 축과 측정값 글자에 쓰는 수신 설정. 보드가 받아들인 설정으로만 바뀐다((1) 고침).
        self.shown_config = view.ShownConfig(dict(
            fc_hz=args.fc, fs_hz=args.fs, bw_hz=args.bw, ch_mask=args.ch_mask, gain_mode=args.gain_mode,
            gain_db=args.gain_db, pkt_samples=args.pkt_samples))
        self.wf_levels = (args.wf_min, args.wf_max)
        self.rate_meter = icd.RateMeter()
        self.rate = 0.0
        self.began = time.monotonic()
        self.fps_meter = view.FpsMeter(self.began)
        self.last_results = None
        self.print_status = not getattr(args, "quiet", False)
        self.printed_state = None
        self.titled = None              # 창 제목에 설정을 적은 (클라이언트, 스트림 번호)
        self.symbols_drawn = False      # 성상도나 눈 다이어그램에 점, 선, 안내 글 중 무엇인가 있음
        self.constellation_mode = None  # 성상도 축을 맞춘 모드("raw", "symbols")
        self.hist_title = view.Every(HIST_TITLE_S)
        self.loss_watch = view.LossWatch()
        self.loss_growing = False       # 지난 1초에 손실이 늘었다(상태 줄의 색)
        self.failure = view.FailureMemory()   # 다시 접속하는 동안 상태 줄에 남기는 앞선 실패
        self.picture_drawn = False      # 그래프에 받은 그림을 그린 적이 있다
        self.stale_shown = False        # 이전 그림을 흐리게 하고 글을 띄운 상태다

        self.client_signal = ClientSignal(self)
        self.client_signal.state_changed.connect(self.on_client_state, QtCore.Qt.QueuedConnection)

        self.setWindowTitle("IQ 표시기")
        root = QtWidgets.QWidget()
        layout = QtWidgets.QHBoxLayout(root)
        layout.addWidget(self._panel_scroll(self._build_panel()), 0)
        right = QtWidgets.QWidget()
        rbox = QtWidgets.QVBoxLayout(right)
        rbox.setContentsMargins(0, 0, 0, 0)
        rbox.setSpacing(GRID_SPACING)
        rbox.addWidget(self._build_status_strip(), 0)
        self.graph_area = QtWidgets.QWidget()
        self.grid = QtWidgets.QGridLayout(self.graph_area)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(GRID_SPACING)
        self.grid.setColumnStretch(0, 1)    # 두 열의 폭을 같게(viewer-layout)
        self.grid.setColumnStretch(1, 1)
        rbox.addWidget(self._graph_scroll(self.graph_area), 1)
        layout.addWidget(right, 1)
        self.setCentralWidget(root)
        self._build_graphs()
        self._relayout()
        self._update_controls()
        area = QtWidgets.QApplication.desktop().availableGeometry(self)
        self.resize(*view.fit_window_size(WINDOW_SIZE, (area.width(), area.height()), FRAME_ALLOWANCE))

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
        transport = getattr(a, "transport", "tcp")
        self.f_transport = QtWidgets.QComboBox()
        for text in TRANSPORT_ITEMS:
            self.f_transport.addItem(text)
        self.f_transport.setCurrentIndex(icd.TRANSPORTS.index(transport))
        # TCP로 되돌릴 때의 블록 값: 실행 옵션의 값. UDP로 띄우며 --pkt-samples를 주지 않았으면 4096.
        self.tcp_pkt = a.pkt_samples if (transport == "tcp" or getattr(a, "pkt_samples_given", True)) else 4096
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
        form.addRow("전송", self.f_transport)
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
        self.setup_fields = [self.f_host, self.f_port, self.f_transport, self.f_fc, self.f_fs, self.f_bw, self.f_ch,
                             self.f_gain_mode, self.f_gain_db, self.f_pkt, self.f_full]
        self.f_transport.currentIndexChanged.connect(self.on_transport_changed)
        self.f_ch.currentIndexChanged.connect(self.on_channel_changed)
        box.addWidget(setup)

        # 신호 정보(Q1 A): 수신 설정이 아니라 그리는 방법이라 수신 중에도 바꾼다. Enter나 다른 칸으로
        # 옮기면 다음 갱신부터 쓴다. 형식이 틀리면 아래에 이유를 보이고 이전 값을 쓴다.
        info = QtWidgets.QGroupBox("신호 정보")
        iform = QtWidgets.QFormLayout(info)
        sig = self.settings.signal
        self.f_symbol_rate = QtWidgets.QLineEdit("" if sig.symbol_rate is None else str(sig.symbol_rate))
        self.f_symbol_rate.setPlaceholderText("없음")
        self.f_rolloff = QtWidgets.QLineEdit("{:.2f}".format(sig.rolloff))
        self.f_timing = QtWidgets.QLineEdit(str(sig.timing))
        for field in (self.f_symbol_rate, self.f_rolloff, self.f_timing):
            field.editingFinished.connect(self.on_signal_info)
        iform.addRow("심볼률 (sym/s)", self.f_symbol_rate)
        iform.addRow("롤오프", self.f_rolloff)
        iform.addRow("타이밍 (샘플)", self.f_timing)
        self.signal_error = QtWidgets.QLabel("")
        self.signal_error.setStyleSheet("color: #c00000")
        self.signal_error.setWordWrap(True)
        iform.addRow(self.signal_error)
        box.addWidget(info)

        show = QtWidgets.QGroupBox("표시")
        grid = QtWidgets.QGridLayout(show)
        self.r_rx1 = QtWidgets.QRadioButton("RX1")
        self.r_rx2 = QtWidgets.QRadioButton("RX2")
        (self.r_rx2 if a.show_ch == 2 else self.r_rx1).setChecked(True)
        grid.addWidget(QtWidgets.QLabel("채널"), 0, 0)
        grid.addWidget(self.r_rx1, 0, 1)
        grid.addWidget(self.r_rx2, 0, 2)
        self.checks = {}
        rows = {}
        for row, name in enumerate(self.graphs.names(), start=1):
            check = QtWidgets.QCheckBox(view.GRAPH_TITLES.get(name, name))
            check.setChecked(self.graphs.enabled[name])
            check.toggled.connect(lambda on, name=name: self.on_toggle(name, on))
            self.checks[name] = check
            grid.addWidget(check, row, 0)
            rows[name] = row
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
        self.f_wf_min = QtWidgets.QLineEdit("{:g}".format(a.wf_min))
        self.f_wf_max = QtWidgets.QLineEdit("{:g}".format(a.wf_max))
        for field in (self.f_wf_min, self.f_wf_max):
            field.setMaximumWidth(60)
            field.editingFinished.connect(self.on_wf_range)
        # 그래프마다의 선택은 그 그래프의 켜기 칸과 같은 줄에 놓는다.
        if view.SPECTRUM in rows:
            grid.addWidget(QtWidgets.QLabel("FFT"), rows[view.SPECTRUM], 1)
            grid.addWidget(self.f_nfft, rows[view.SPECTRUM], 2)
            grid.addWidget(QtWidgets.QLabel("평균"), rows[view.SPECTRUM], 3)
            grid.addWidget(self.f_navg, rows[view.SPECTRUM], 4)
        if view.WATERFALL in rows:
            grid.addWidget(QtWidgets.QLabel("색 (dBFS)"), rows[view.WATERFALL], 1)
            grid.addWidget(self.f_wf_min, rows[view.WATERFALL], 2)
            grid.addWidget(QtWidgets.QLabel("–"), rows[view.WATERFALL], 3)
            grid.addWidget(self.f_wf_max, rows[view.WATERFALL], 4)
        if view.TIME in rows:
            grid.addWidget(QtWidgets.QLabel("샘플"), rows[view.TIME], 1)
            grid.addWidget(self.f_tsamp, rows[view.TIME], 2)
        self.display_error = QtWidgets.QLabel("")
        self.display_error.setStyleSheet("color: #c00000")
        self.display_error.setWordWrap(True)
        grid.addWidget(self.display_error, len(rows) + 1, 0, 1, 5)
        box.addWidget(show)

        meas = QtWidgets.QGroupBox("측정값")
        mform = QtWidgets.QFormLayout(meas)
        self.m_labels = []
        for name, text in view.measurement_lines(None, 0.0, None, 0.0, False, settings=self.settings):
            label = QtWidgets.QLabel(text)
            label.setWordWrap(True)
            label.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
            mform.addRow(name, label)
            self.m_labels.append(label)
        # 상태 칸은 오류 이유가 붙으면 두 줄, 거부된 설정까지 붙으면 세 줄이 된다. 처음부터 두 줄 높이를 잡아
        # 왼쪽 칸들이 덜 흔들리게 한다. 더 필요한 높이는 스크롤 영역(_panel_scroll)이 글 폭에 맞춰 준다.
        self.m_labels[0].setMinimumHeight(2 * self.m_labels[0].fontMetrics().lineSpacing())
        box.addWidget(meas)
        box.addStretch(1)
        return panel

    def _panel_scroll(self, panel):
        """왼쪽 칸을 세로 스크롤 영역에 넣는다(결함 8, 구현 질문 Q2 A).

        창의 최소 높이가 왼쪽 칸의 높이(약 1489)에 묶이지 않아 젯슨 화면(1920x1080)에 들어간다. 스크롤 영역은
        칸의 폭에 맞는 높이(줄바꿈하는 글의 높이 포함)를 주므로 상태 칸의 셋째 줄도 잘리지 않는다.
        """
        scroll = QtWidgets.QScrollArea()
        scroll.setWidget(panel)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        # 세로 막대가 생겨도 칸이 좁아지지 않게 막대 폭만큼 넓게 잡는다. 글꼴이 좁으면 권장 폭이 칸의 최소 폭보다
        # 작게 나오므로(Orin의 화면에서 362 대 430) 둘 중 큰 쪽을 쓴다. 작은 쪽을 쓰면 칸의 오른쪽 끝이 잘린다.
        width = max(panel.sizeHint().width(), panel.minimumWidth())
        scroll.setFixedWidth(width + scroll.verticalScrollBar().sizeHint().width())
        self.panel_scroll = scroll
        return scroll

    def _build_status_strip(self):
        """그래프 위에 늘 보이는 상태 줄(FR-01). 높이를 두 줄로 고정해 글자가 바뀌어도 그래프가 움직이지 않는다."""
        strip = QtWidgets.QLabel("")
        strip.setWordWrap(True)
        strip.setTextInteractionFlags(QtCore.Qt.TextSelectableByMouse)
        strip.setAlignment(QtCore.Qt.AlignLeft | QtCore.Qt.AlignVCenter)
        font = strip.font()
        font.setBold(True)
        strip.setFont(font)
        strip.setFixedHeight(2 * QtGui.QFontMetrics(font).lineSpacing() + 10)
        self.status_strip = strip
        self.status_level = None
        self._set_status(*view.status_summary(None, 0.0, 0.0, False))
        return strip

    def _set_status(self, level, text):
        self.status_strip.setText(text)             # 같은 글자면 Qt가 다시 그리지 않는다
        if level != self.status_level:              # 색은 구분이 바뀔 때만
            self.status_level = level
            self.status_strip.setStyleSheet("background: {}; color: {}; padding: 2px 10px".format(
                *STATUS_COLORS[level]))

    def _graph_scroll(self, area):
        """그래프 영역을 세로 스크롤 영역에 넣는다(FR-08). 창이 줄마다의 최소 높이보다 크면 꽉 채운다."""
        scroll = QtWidgets.QScrollArea()
        scroll.setWidget(area)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QtWidgets.QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
        self.graph_scroll = scroll
        return scroll

    def _build_graphs(self):
        self.plots = {}
        spec = pg.PlotWidget(axisItems={"bottom": RfAxis(lambda: self.settings.fc_hz)})
        spec.setLabel("bottom", "RF 주파수 (MHz)")
        spec.setLabel("left", "크기 (dBFS)")
        spec.showGrid(x=True, y=True, alpha=0.3)
        spec.setYRange(*SPECTRUM_Y)
        spec.getAxis("left").setWidth(LEFT_AXIS_WIDTH)
        self.c_spec = spec.plot(pen=pg.mkPen("y"))
        self.plots[view.SPECTRUM] = spec

        # 워터폴(FR-35): 0번 줄(가장 최근)이 맨 위. 가로축은 스펙트럼과 같은 RF 주파수이고, 둘 다 켜져 있으면
        # 함께 움직인다(가로축 연결은 _relayout에서).
        fall = pg.PlotWidget(axisItems={"bottom": RfAxis(lambda: self.settings.fc_hz)})
        fall.setLabel("bottom", "RF 주파수 (MHz)")
        fall.setLabel("left", "지난 갱신 (회)")
        fall.getAxis("left").setWidth(LEFT_AXIS_WIDTH)
        fall.invertY(True)
        fall.setYRange(0, view.WATERFALL_ROWS, padding=0)
        self.wf_image = pg.ImageItem(axisOrder="row-major")
        self.wf_image.setLookupTable(waterfall_lut())
        self.wf_image.setLevels(self.wf_levels)
        fall.addItem(self.wf_image)
        self.plots[view.WATERFALL] = fall

        # 성상도(FR-32): 점 모양·색·크기를 하나로 고정하고 갱신마다 setData 한 번(점마다 스타일을 주면 느림).
        # 점마다 아주 짧은 선(view.constellation_pairs)을 굵기 3, 네모 끝으로 그려 3x3화소 네모로 보인다. 점 2048개를
        # 경로 하나로 한 번에 그린다(구현 질문 Q2 A. ScatterPlotItem은 점마다 Python 반복이 돌아 젯슨에서 느렸다).
        const = pg.PlotWidget()
        const.setLabel("bottom", "I")
        const.setLabel("left", "Q")
        const.showGrid(x=True, y=True, alpha=0.3)
        const.setAspectLocked(True)
        pen = pg.mkPen(color=CONSTELLATION_COLOR, width=CONSTELLATION_DOT)
        pen.setCapStyle(QtCore.Qt.SquareCap)
        self.c_const = pg.PlotCurveItem(pen=pen, connect="pairs", antialias=False)
        const.addItem(self.c_const)
        self.t_const = _message_item(const)
        self.plots[view.CONSTELLATION] = const
        self._set_constellation_range("raw")

        # 눈 다이어그램(FR-36): I와 Q를 위아래 두 칸에. 2심볼 구간을 NaN으로 이어 붙인 선 하나씩.
        eye = pg.GraphicsLayoutWidget()
        self.eye_plots = []
        self.c_eye = []
        self.t_eye = []
        for row, label in enumerate(("I", "Q")):
            plot = eye.addPlot(row=row, col=0)
            plot.setLabel("left", label)
            plot.setLabel("bottom", "시간 (심볼)")
            plot.showGrid(x=True, y=True, alpha=0.3)
            plot.setXRange(-1.0, 1.0, padding=0)
            plot.setYRange(-EYE_Y, EYE_Y, padding=0)
            if row > 0:
                plot.setXLink(self.eye_plots[0])
            self.c_eye.append(plot.plot(pen=pg.mkPen((0, 255, 255, 70)), connect="finite"))
            self.t_eye.append(_message_item(plot))
            self.eye_plots.append(plot)
        self.plots[view.EYE] = eye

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

        # 크기 힌트를 무시하게 해 줄 높이와 열 폭이 격자의 비율만 따르게 한다(FR-07).
        for widget in self.plots.values():
            widget.setSizePolicy(QtWidgets.QSizePolicy.Ignored, QtWidgets.QSizePolicy.Ignored)
        # 수신 중이 아닐 때 흐리게 하는 자료 항목과, 그래프 위에 띄우는 글(FR-05).
        self.stale_items = [self.c_spec, self.wf_image, self.c_hist_i, self.c_hist_q, self.c_time_i, self.c_time_q]
        self.stale_labels = {}
        for name in STALE_GRAPHS:
            label = QtWidgets.QLabel("", self.plots[name])
            label.setStyleSheet(STALE_STYLE)
            label.setAttribute(QtCore.Qt.WA_TransparentForMouseEvents)
            label.hide()
            self.stale_labels[name] = label

    def _apply_scale(self):
        fs = self.settings.full_scale
        self.l_fs_lo.setValue(-fs)
        self.l_fs_hi.setValue(fs)
        self.plots[view.HISTOGRAM].setXRange(-fs * 1.05, fs * 1.05, padding=0)
        self.plots[view.TIME].setYRange(-fs, fs, padding=0.02)
        half = self.settings.fs_hz / 2.0
        # 워터폴, 스펙트럼 순으로 정한다. 둘이 이어져 있으면 마지막에 정한 스펙트럼의 범위를 워터폴이 따른다
        # (거꾸로 하면 워터폴의 범위가 스펙트럼으로 되돌아가 화면 위치로 맞춰진다. 작업 261205-board-rx viewer-axis).
        self.plots[view.WATERFALL].setXRange(-half, half, padding=0)
        self.plots[view.SPECTRUM].setXRange(-half, half, padding=0)

    def _set_constellation_range(self, mode):
        limit = CONSTELLATION_RANGE[mode]
        plot = self.plots[view.CONSTELLATION]
        plot.setXRange(-limit, limit, padding=0)
        plot.setYRange(-limit, limit, padding=0)
        self.constellation_mode = mode

    def _relayout(self):
        for widget in self.plots.values():
            self.grid.removeWidget(widget)
            widget.hide()
        visible = [name for name in self.graphs.names() if self.graphs.enabled[name]]
        for name, row, col, rowspan, colspan in view.layout_positions(visible):
            self.grid.addWidget(self.plots[name], row, col, rowspan, colspan)
            self.plots[name].show()
        # 줄 높이의 비율과 그래프 영역의 최소 높이(viewer-layout). 쓰지 않는 줄은 비율 0으로 되돌린다.
        stretch = view.layout_stretch(visible)
        for row in range(len(view.GRAPH_ORDER)):
            self.grid.setRowStretch(row, stretch[row] if row < len(stretch) else 0)
        self.graph_area.setMinimumHeight(view.layout_min_height(stretch, GRID_SPACING))
        # 워터폴의 가로축은 스펙트럼과 워터폴이 둘 다 켜져 있을 때만 스펙트럼에 잇는다(작업 261205-board-rx
        # viewer-axis). pyqtgraph 0.10의 연결은 범위가 바뀔 때 두 ViewBox의 화면 위치와 폭으로 상대 범위를 맞춘다.
        # 숨은 그래프는 격자에 놓인 적이 없으면 최상위 창의 기본 크기로 남아, 켜진 쪽의 범위를 늘이고 밀었다(run-099).
        both = self.graphs.enabled[view.SPECTRUM] and self.graphs.enabled[view.WATERFALL]
        self.plots[view.WATERFALL].setXLink(self.plots[view.SPECTRUM].getViewBox() if both else None)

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
        if icd.check_transport(config, self.transport()):
            self.f_pkt.setFocus()
            raise ValueError("블록: " + icd.UDP_LIMIT_TEXT)
        return host, self.f_port.value(), config, self.f_full.value()

    def transport(self):
        """"전송" 칸의 값: "tcp" 또는 "udp"."""
        return icd.TRANSPORTS[self.f_transport.currentIndex()]

    def on_transport_changed(self, _index=None):
        """UDP로 바꾸면 블록을 그 채널 수의 한도로, TCP로 바꾸면 실행 옵션의 값으로(설계 3.1)."""
        if self.transport() == "udp":
            self.f_pkt.setValue(icd.udp_pkt_limit(self.f_ch.currentIndex() + 1))
        else:
            self.f_pkt.setValue(self.tcp_pkt)

    def on_channel_changed(self, _index=None):
        """UDP에서 채널을 바꿔 블록이 새 한도를 넘으면 한도로 줄인다."""
        if self.transport() == "udp":
            limit = icd.udp_pkt_limit(self.f_ch.currentIndex() + 1)
            if self.f_pkt.value() > limit:
                self.f_pkt.setValue(limit)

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
        # TCP면 이전과 같은 인수로 부른다(시험의 가짜 클라이언트 등 지금의 만드는 함수를 그대로 쓰게).
        extra = {"transport": "udp"} if self.transport() == "udp" else {}
        client = self.client_factory(host, port, config, on_state=self.client_signal.state_changed.emit, **extra)
        self.client = client
        self.client_channels = list(client.channels)
        # 중심 주파수와 샘플률(축)은 보드가 받아들인 뒤 refresh()가 바꾼다((1) 고침). 풀스케일은 표시기의 값이다.
        self.settings.full_scale = float(full_scale)
        self._apply_scale()
        self.rate_meter = icd.RateMeter()
        self.rate = 0.0
        self.last_results = None
        self.hist_title.reset()                 # 새로 시작하면 첫 갱신에서 히스토그램 제목을 바로 적는다
        self.loss_watch = view.LossWatch()      # 손실은 새 클라이언트의 0부터 다시 센다
        self.loss_growing = False
        client.start()
        self._update_controls()
        self.setWindowTitle("IQ 표시기 - {}:{}".format(host, port))   # 설정은 보드가 받아들인 뒤 refresh()가 적는다

    def on_stop(self):
        if self.client is not None:
            self.client.stop(timeout=0)     # 정지만 요청한다. 끝나면 수신 스레드의 알림으로 버튼을 바꾼다
        self._update_controls()

    def on_client_state(self, _state):
        """수신 스레드가 상태를 바꿨다(대기열 연결로 화면 스레드에서 불림). 버튼을 바로 다시 정한다((2))."""
        self._update_controls()

    def on_toggle(self, name, on):
        self.graphs.set_enabled(name, on)
        self._relayout()

    def on_display_option(self, *_ignored):
        self.settings.nfft = int(self.f_nfft.currentText())
        self.settings.navg = self.f_navg.value()
        self.settings.time_samples = self.f_tsamp.value()

    def on_signal_info(self):
        """신호 정보 칸을 읽어 다음 갱신부터 쓴다. 틀린 칸은 이유를 보이고 이전 값을 쓴다. -> 이유 목록."""
        errors = self.settings.signal.update(self.f_symbol_rate.text(), self.f_rolloff.text(),
                                             self.f_timing.text(), self.settings.fs_hz)
        self.signal_error.setText("\n".join(errors))
        return errors

    def on_wf_range(self):
        """워터폴 색 범위를 읽는다. 틀리면 이유를 보이고 이전 범위를 쓴다. -> 이유(없으면 "")."""
        try:
            self.wf_levels = view.parse_wf_range(self.f_wf_min.text(), self.f_wf_max.text())
        except ValueError as error:
            self.display_error.setText("워터폴 색 범위: {}".format(error))
            return str(error)
        self.display_error.setText("")
        self.wf_image.setLevels(self.wf_levels)
        return ""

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
            self.loss_growing = self.loss_watch.update(stats)
        results = None
        if receiving:
            if self.shown_config.accept(stats["config"]):   # 보드가 받아들인 설정으로만 축을 바꾼다((1))
                self.settings.fc_hz = stats["config"]["fc_hz"]
                self.settings.fs_hz = stats["config"]["fs_hz"]
                self._apply_scale()
            if (client, stats["stream_id"]) != self.titled:
                self.titled = (client, stats["stream_id"])
                self.setWindowTitle("IQ 표시기 - {}:{} | {}".format(client.host, client.port,
                                                                  view.config_text(stats["config"])))
            results = self.graphs.tick(client, self.channel_index())
            self.draw(results, now)
            self.fps_meter.frame()
            self.last_results = results
            self.picture_drawn = True
            if self.stale_shown:
                self._set_stale(False)
        else:
            if self.symbols_drawn:
                self._clear_symbol_graphs()        # 수신 중이 아니면 성상도와 눈 다이어그램을 비운다
            if self.picture_drawn:
                self._set_stale(True, stats)       # 남은 그림은 흐리게 하고 "마지막으로 받은 그림"을 띄운다
        self._set_status(*view.status_summary(stats, self.rate, self.fps_meter.fps, receiving, self.loss_growing,
                                              self.failure.update(stats)))
        for label, (_name, text) in zip(self.m_labels, view.measurement_lines(
                stats, self.rate, results, self.fps_meter.fps, receiving, self.shown_config.shown(),
                self.settings)):
            label.setText(text)
        self._update_controls()
        state = stats["state"] if stats is not None else None
        if self.print_status and (new_second or state != self.printed_state):
            self._print_status(stats, results)      # 1초마다, 그리고 상태가 바뀐 갱신에서 바로
        self.printed_state = state

    def draw(self, results, now=None):
        """계산 결과를 그래프에 넣는다. now(time.monotonic())는 히스토그램 제목을 1초에 한 번 바꾸는 데 쓴다."""
        now = time.monotonic() if now is None else now
        spec = results.get(view.SPECTRUM)
        if spec is not None:
            self.c_spec.setData(spec["offset_hz"], spec["dbfs"])
        fall = results.get(view.WATERFALL)
        if fall is not None and fall["width"] > 0:
            self.wf_image.setImage(fall["image"], autoLevels=False, levels=self.wf_levels)
            self.wf_image.setTransform(QtGui.QTransform(fall["dx_hz"], 0.0, 0.0, 1.0, fall["x0_hz"], 0.0))
        const = results.get(view.CONSTELLATION)
        if const is not None:
            self._draw_constellation(const)
        eye = results.get(view.EYE)
        if eye is not None:
            self._draw_eye(eye)
        hist = results.get(view.HISTOGRAM)
        if hist is not None:
            self.c_hist_i.setData(hist.edges, hist.i, stepMode=True)
            self.c_hist_q.setData(hist.edges, hist.q, stepMode=True)
            # 세로축(개수)의 자동 범위와 좌표 변환을 그리기 전에 푼다(구현 질문 Q2 A). pyqtgraph 0.10은 이것을 그리기
            # 안에서 풀어, 범위가 바뀌면 그리기 중에 다시 그리기를 요청해 칸을 갱신마다 두 번 그렸다.
            self.plots[view.HISTOGRAM].getViewBox().prepareForPaint()
            if self.hist_title.due(now):
                self.plots[view.HISTOGRAM].setTitle("I σ {:.1f}, Q σ {:.1f} | 양 끝 칸 {:.2f} %".format(
                    hist.std[0], hist.std[1], 100.0 * hist.end_fraction))
        wave = results.get(view.TIME)
        if wave is not None:
            self.c_time_i.setData(wave["t_ms"], wave["i"])
            self.c_time_q.setData(wave["t_ms"], wave["q"])

    def _draw_constellation(self, result):
        status = result["status"]
        if status == "ok":
            points = result["points"]
            if result["mode"] != self.constellation_mode:
                self._set_constellation_range(result["mode"])
            x, y = view.constellation_pairs(points)
            self.c_const.setData(x=x, y=y)
        elif status != "gap":                   # 끊김이면 이전 그림을 남기고 글만 보인다
            self._clear_constellation()
        self.t_const.setText(result["message"])
        self.symbols_drawn = True

    def _clear_constellation(self):
        # PlotCurveItem.clear()는 다시 그리기를 요청하지 않아(0.10) 빈 자료를 넣는다.
        self.c_const.setData(x=np.empty(0), y=np.empty(0))

    def _draw_eye(self, result):
        status = result["status"]
        for k, curve in enumerate(self.c_eye):
            if status == "ok":
                curve.setData(result["x"], result["i"] if k == 0 else result["q"])
            elif status != "gap":
                curve.clear()
            self.t_eye[k].setText(result["message"])
        self.symbols_drawn = True

    def _clear_symbol_graphs(self):
        self._clear_constellation()
        self.t_const.setText("")
        for curve, text in zip(self.c_eye, self.t_eye):
            curve.clear()
            text.setText("")
        self.symbols_drawn = False

    def _set_stale(self, on, stats=None):
        """수신 중이 아닐 때 남은 그림을 흐리게 하고 그래프마다 글을 띄운다(FR-05). on이 False면 되돌린다."""
        if on:
            text = view.stale_text(stats)
            for name, label in self.stale_labels.items():
                if label.text() != text:
                    label.setText(text)
                    label.adjustSize()
                # 창 크기가 바뀌어도 위쪽 가운데에 있게 갱신마다 자리를 정한다(같은 자리면 Qt가 아무것도 하지 않는다)
                label.move(max(0, (self.plots[name].width() - label.width()) // 2), STALE_TOP)
                if label.isHidden():
                    label.show()
                    label.raise_()
        if on == self.stale_shown:
            return
        self.stale_shown = on
        for item in self.stale_items:
            item.setOpacity(view.STALE_OPACITY if on else 1.0)
        if not on:
            for label in self.stale_labels.values():
                label.hide()

    def _print_status(self, stats, results):
        """상태 한 줄(1초마다와 상태가 바뀔 때). 측정 기록에서 상태가 바뀐 시각을 찾는 데 쓴다."""
        now = time.time()      # 초와 밀리초를 한 번에 읽는다. strftime()이 스스로 읽는 초는 몇 ms 늦게 바뀐다
        clock = time.strftime("%H:%M:%S", time.localtime(now)) + ".{:03d}".format(int(now % 1 * 1000))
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
                if view.CONSTELLATION in results:
                    text += " | 성상도 " + view.constellation_text(results[view.CONSTELLATION])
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
    signal = win.settings.signal
    extra = {"frames": win.fps_meter.frames, "refresh_ms": REFRESH_MS,
             "graphs": [name for name in win.graphs.names() if win.graphs.enabled[name]],
             "nfft": win.settings.nfft, "navg": win.settings.navg,
             "symbol_rate": signal.symbol_rate, "rolloff": signal.rolloff, "timing": signal.timing,
             "wf_range": list(win.wf_levels)}
    extra.update(win.fps_meter.summary(skip=1))   # 첫 1초(접속과 첫 그리기)는 뺀다
    summary = report.summarize(args, win.client, elapsed, extra)
    return report.finish(summary, win.client)
