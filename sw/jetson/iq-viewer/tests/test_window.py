"""표시기 창의 연기 시험. PyQt5와 pyqtgraph가 있을 때만 돈다(젯슨). PC(Python 3.12)에서는 건너뛴다.

실행(젯슨, 저장소 최상위에서):
  QT_QPA_PLATFORM=offscreen PYTHONPATH=<pyqtgraph를 푼 폴더> python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
QT_QPA_PLATFORM이 없으면 이 시험이 offscreen으로 정한다(모니터에 창을 띄우지 않는다).
"""
import contextlib
import io
import json
import os
import sys
import threading
import time
import unittest
from unittest import mock

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt5 import QtCore, QtGui, QtWidgets
    import pyqtgraph
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

from iqviewer import __main__ as cli  # noqa: E402
from iqviewer import client as icd  # noqa: E402
from iqviewer import dsp  # noqa: E402
from iqviewer import view  # noqa: E402

VECTOR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "shared",
                          "test-vectors", "sg-signals")
REJECT_FS = 2000000          # 가짜 보드가 거부하는 샘플률(viewer-core 통합 시험에서 거부된 조작을 흉내)
JETSON_WORK_HEIGHT = 1054    # 젯슨 화면 1920x1080에서 아래 패널(26줄)을 뺀 사용 영역의 높이(관찰, run-030)
FRAME_HEIGHT = 31            # 젯슨 화면(LXDE, openbox)의 창 테두리: 위 29(제목 줄) + 아래 2(관찰, run-030)


def qpsk_vector():
    """시험 벡터 qpsk-sps4-r035(1 MS/s, 심볼률 250,000) -> int16 (n, 2)."""
    with open(os.path.join(VECTOR_DIR, "qpsk-sps4-r035.json"), encoding="utf-8") as f:
        meta = json.load(f)
    return np.fromfile(os.path.join(VECTOR_DIR, meta["iq_file"]), dtype="<i2").reshape(-1, 2)


def noisy_qpsk(rng, n=1 << 16, amp=8000.0, noise=1500.0):
    """QPSK(심볼당 8샘플, 무작위 심볼)에 가우스 잡음을 더한 int16 (n, 2). 새로 만들 때마다 히스토그램 개수가 바뀐다."""
    symbols = rng.randint(0, 4, n // 8)
    i = np.repeat(np.where(symbols & 1, amp, -amp), 8) + noise * rng.standard_normal(n)
    q = np.repeat(np.where(symbols & 2, amp, -amp), 8) + noise * rng.standard_normal(n)
    return np.stack((i, q), axis=1).round().astype(np.int16)


def dots(win):
    """성상도에 넣은 점 수(점마다 짧은 선 하나 = 자료 2개)."""
    x = win.c_const.xData
    return 0 if x is None else len(x) // 2


def image_array(pixmap):
    """QPixmap -> (높이, 폭, 4) uint8, 화소마다 B, G, R, A. Qt 5.9에는 sizeInBytes가 없어 byteCount를 쓴다."""
    image = pixmap.toImage().convertToFormat(QtGui.QImage.Format_RGB32)
    bits = image.constBits()
    bits.setsize(image.byteCount())
    rows = np.frombuffer(bits, dtype=np.uint8).reshape(image.height(), image.bytesPerLine())
    return rows[:, :image.width() * 4].reshape(image.height(), image.width(), 4).copy()


def settle(app, rounds=5):
    """쌓인 사건(다시 그리기 포함)을 처리한다. 그리기 안에서 요청된 다시 그리기는 다음 차례에 처리되므로 여러 번 돈다."""
    for _ in range(rounds):
        app.processEvents()
        time.sleep(0.01)


class FakeClient(object):
    """IcdClient 대신 쓰는 가짜. 받은 설정으로 +100 kHz, -10 dBFS 톤(RX1)과 0(RX2)을 돌려준다.

    샘플률이 REJECT_FS이면 보드가 설정을 거부한 것처럼 "설정 거부"로 끝난다. on_state는 IcdClient와
    같이 받아 두고, end_in_thread()가 다른 스레드에서 부른다.
    """

    def __init__(self, host, port, config, on_state=None):
        self.host, self.port, self.config = host, port, dict(config)
        self.on_state = on_state
        self.channels = {1: [0], 2: [1], 3: [0, 1]}[config["ch_mask"]]
        self.started = threading.Event()
        self.stopped = False
        self.rejected = config["fs_hz"] == REJECT_FS
        n = np.arange(1 << 16)
        phase = 2.0 * np.pi * 100000.0 * n / config["fs_hz"]
        amp = 32767.0 * 10.0 ** (-10.0 / 20.0)
        self.iq = np.stack((np.round(amp * np.cos(phase)), np.round(amp * np.sin(phase))), axis=1).astype(np.int16)

    def start(self):
        self.started.set()

    def stop(self, timeout=None):
        self.stopped = True
        return True

    def running(self):
        return self.started.is_set() and not self.stopped and not self.rejected

    def end_in_thread(self):
        """수신 스레드가 끝난 것처럼: 다른 스레드에서 "정지"로 바꾸고 on_state로 알린다(창의 타이머와 무관)."""
        def finish():
            self.stopped = True
            if self.on_state is not None:
                self.on_state(icd.STOPPED)

        thread = threading.Thread(target=finish)
        thread.start()
        thread.join()

    def stats(self):
        state = icd.STOPPED if self.stopped else icd.RECEIVING
        detail = ""
        if self.rejected:
            state, detail = icd.REJECTED, "보드가 설정을 거부함: EINVAL (-22)"
        return dict(state=state, detail=detail, idle_s=0.0, connects=1, samples=len(self.iq), bytes=0,
                    data_msgs=0, lost_samples=0, order_errors=0, format_errors=0, link_errors=0, unverified_gaps=0,
                    stream_samples=0, stream_id=1, time=0.0, config=dict(self.config))

    def snapshot(self, count, channel=0):
        iq = self.iq[-count:] if channel == 0 else np.zeros((min(count, len(self.iq)), 2), dtype=np.int16)
        return iq, len(self.iq) - iq.shape[0], True, 1

    def latest(self, count, channel=0):
        return self.snapshot(count, channel)[0]


@unittest.skipUnless(HAVE_QT, "PyQt5 또는 pyqtgraph가 없음(PC). 젯슨에서 실행한다")
class WindowSmokeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from iqviewer import window
        cls.window = window
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])

    def make(self, argv):
        self.made = []

        def factory(host, port, config, on_state=None):
            client = FakeClient(host, port, config, on_state)
            self.made.append(client)
            return client

        args = cli.parse_args(argv + ["--quiet"])
        win = self.window.MainWindow(args, factory)
        self.addCleanup(win.close)
        return win

    def test_start_refresh_toggle_stop(self):
        win = self.make(["--ch-mask", "3"])
        self.assertIsNone(win.client)                         # --start 없이: 정지 상태로 기다린다
        self.assertTrue(win.b_start.isEnabled())
        win.on_start()
        self.assertEqual(len(self.made), 1)
        self.assertEqual(self.made[0].config["ch_mask"], 3)
        self.assertFalse(win.f_fc.isEnabled())                # 동작 중에는 설정 칸을 잠근다
        self.assertNotIn("MS/s", win.windowTitle())           # 보드가 받아들이기 전에는 설정을 적지 않는다
        for _ in range(3):
            win.refresh()
        self.assertIn("중심 915.000000 MHz, 1 MS/s", win.windowTitle())
        labels = [label.text() for label in win.m_labels]
        self.assertEqual(labels[0], icd.RECEIVING)
        self.assertEqual(labels[2], "-10.0 dBFS")
        peak_mhz = float(labels[3].split(" MHz")[0])           # FR-01: 피크가 915.1 MHz에서 1칸(244 Hz) 안
        self.assertLessEqual(abs(peak_mhz - 915.1) * 1e6, 1e6 / 4096 + 1e-3, labels[3])
        self.assertTrue(labels[3].endswith(", -10.0 dBFS"), labels[3])
        self.assertTrue(win.r_rx2.isEnabled())
        win.r_rx2.setChecked(True)                            # RX2는 0이다
        win.refresh()
        self.assertEqual(win.m_labels[2].text(), "신호 없음")
        win.checks[view.HISTOGRAM].setChecked(False)          # FR-38
        self.assertTrue(win.plots[view.HISTOGRAM].isHidden())
        self.assertFalse(win.graphs.enabled[view.HISTOGRAM])
        win.checks[view.HISTOGRAM].setChecked(True)
        self.assertFalse(win.plots[view.HISTOGRAM].isHidden())
        win.on_stop()
        win.refresh()
        self.assertTrue(self.made[0].stopped)
        self.assertTrue(win.f_fc.isEnabled())
        self.assertEqual(win.m_labels[0].text(), icd.STOPPED)

    def test_rf_axis_labels(self):
        win = self.make(["--fc", "915000000"])
        axis = win.plots[view.SPECTRUM].getAxis("bottom")
        self.assertEqual(axis.tickStrings([-200000.0, 0.0, 200000.0], 1.0, 200000.0), ["914.8", "915.0", "915.2"])

    def test_bad_input_does_not_connect(self):
        win = self.make([])
        win.f_fc.setText("915.0000001")                       # 1 Hz보다 작은 단위
        win.on_start()
        self.assertEqual(self.made, [])
        self.assertTrue(win.input_error.text().startswith("중심 주파수: "), win.input_error.text())
        self.assertIn("1 Hz", win.input_error.text())
        win.f_fc.setText("915")
        win.f_fs.setEditText("5000 MS/s")                     # ICD fs_hz(uint32)를 넘음
        win.on_start()
        self.assertEqual(self.made, [])
        self.assertTrue(win.input_error.text().startswith("샘플률: fs_hz는 "), win.input_error.text())
        win.f_bw.setText("-1")
        win.f_fs.setEditText("1 MS/s")
        win.on_start()
        self.assertEqual(self.made, [])
        self.assertTrue(win.input_error.text().startswith("대역폭: bw_hz는 "), win.input_error.text())
        win.f_bw.setText("1000000")
        win.f_gain_db.setValue(-5)
        win.f_fs.setEditText("0.5 MS/s")
        win.on_start()
        self.assertEqual(self.made[0].config["fs_hz"], 500000)
        self.assertEqual(win.input_error.text(), "")

    def test_start_option_and_graph_option(self):
        win = self.make(["--start", "--graphs", "spectrum,time"])
        self.app.processEvents()                              # --start는 창이 뜬 뒤 바로 시작한다
        self.assertEqual(len(self.made), 1)
        self.assertTrue(win.plots[view.HISTOGRAM].isHidden())
        self.assertFalse(win.checks[view.HISTOGRAM].isChecked())

    # ---- viewer-mod -------------------------------------------------------------------

    def spectrum_x_range(self, win):
        return [round(v) for v in win.plots[view.SPECTRUM].getViewBox().viewRange()[0]]

    def test_rejected_config_keeps_axis_and_text(self):
        # (1): 거부된 설정으로 가로축과 "수신 설정"이 바뀌지 않는다. 처음에는 시작할 때의 기본, 받아들인 적이
        # 있으면 마지막으로 받아들인 설정. 상태 칸에 거부된 설정과 이유를 보인다.
        win = self.make([])
        default = view.config_text(win.shown_config.default)
        win.f_fs.setEditText("2 MS/s")
        win.on_start()
        win.refresh()
        labels = [label.text() for label in win.m_labels]
        self.assertEqual(labels[1], default)
        self.assertEqual(self.spectrum_x_range(win), [-500000, 500000])
        self.assertTrue(labels[0].startswith(icd.REJECTED + " | 보드가 설정을 거부함"), labels[0])
        self.assertIn("거부된 설정: 중심 915.000000 MHz, 2 MS/s", labels[0])
        self.assertTrue(win.b_start.isEnabled())
        win.f_fs.setEditText("1 MS/s")
        win.f_fc.setText("915.1")
        win.on_start()
        win.refresh()                                         # 받아들임: 축과 글자를 바꾼다
        accepted = view.config_text(self.made[-1].config)
        self.assertEqual(win.m_labels[1].text(), accepted)
        self.assertEqual(win.settings.fc_hz, 915100000)
        win.on_stop()
        win.refresh()
        win.f_fs.setEditText("2 MS/s")
        win.f_fc.setText("915.2")
        win.on_start()
        win.refresh()
        self.assertEqual(win.m_labels[1].text(), accepted)    # 마지막으로 받아들인 설정
        self.assertEqual((win.settings.fc_hz, win.settings.fs_hz), (915100000, 1000000))
        self.assertEqual(self.spectrum_x_range(win), [-500000, 500000])
        self.assertIn("거부된 설정: 중심 915.200000 MHz, 2 MS/s", win.m_labels[0].text())
        axis = win.plots[view.SPECTRUM].getAxis("bottom")
        self.assertEqual(axis.tickStrings([0.0], 1.0, 100000.0), ["915.1"])   # 눈금도 받아들인 중심

    def test_start_released_by_state_signal(self):
        # (2): 수신 스레드가 끝나면 화면 타이머를 기다리지 않고, 사건 처리만으로 [시작]이 풀린다.
        win = self.make([])
        win.timer.stop()                                      # 화면 갱신을 돌리지 않는다
        win.on_start()
        self.assertFalse(win.b_start.isEnabled())
        self.made[0].end_in_thread()
        self.assertFalse(win.b_start.isEnabled())             # 아직 사건을 처리하지 않았다
        self.app.processEvents()
        self.assertTrue(win.b_start.isEnabled())
        self.assertFalse(win.b_stop.isEnabled())
        self.assertTrue(win.f_fc.isEnabled())
        win.on_start()                                        # 바로 다시 시작할 수 있다
        self.assertEqual(len(self.made), 2)

    def test_signal_info_fields(self):
        win = self.make(["--symbol-rate", "250000", "--rolloff", "0.5", "--timing", "1"])
        self.assertEqual((win.f_symbol_rate.text(), win.f_rolloff.text(), win.f_timing.text()), ("250000", "0.50", "1"))
        self.assertEqual(win.settings.signal.symbol_rate, 250000)
        win.f_symbol_rate.setText("abc")
        win.f_rolloff.setText("1.2")
        errors = win.on_signal_info()                         # 틀린 칸은 이유를 보이고 이전 값을 쓴다
        self.assertEqual([e.split(":")[0] for e in errors], ["심볼률", "롤오프"])
        self.assertEqual(win.signal_error.text(), "\n".join(errors))
        self.assertEqual((win.settings.signal.symbol_rate, win.settings.signal.rolloff), (250000, 0.5))
        win.f_symbol_rate.setText("")
        win.f_rolloff.setText("0.35")
        win.f_symbol_rate.editingFinished.emit()              # Enter나 다른 칸으로 옮김
        self.assertEqual(win.signal_error.text(), "")
        self.assertEqual((win.settings.signal.symbol_rate, win.settings.signal.rolloff), (None, 0.35))

    def test_waterfall_range_field(self):
        win = self.make(["--wf-min", "-110", "--wf-max", "-10"])
        self.assertEqual(win.wf_levels, (-110.0, -10.0))
        win.f_wf_min.setText("0")
        win.f_wf_max.setText("-10")
        self.assertTrue(win.on_wf_range())                    # 최소 >= 최대는 거절, 이전 범위를 쓴다
        self.assertTrue(win.display_error.text().startswith("워터폴 색 범위: "), win.display_error.text())
        self.assertEqual(win.wf_levels, (-110.0, -10.0))
        win.f_wf_min.setText("-120")
        win.f_wf_max.setText("-20")
        self.assertEqual(win.on_wf_range(), "")
        self.assertEqual(win.display_error.text(), "")
        self.assertEqual(win.wf_levels, (-120.0, -20.0))

    def test_all_graphs_draw(self):
        # FR-25: 신호 정보 없이 6개를 모두 켜도 오류 없이 그리거나 안내 글을 보인다. 배치는 4줄.
        win = self.make(["--graphs", ",".join(view.GRAPH_ORDER)])
        for name, row, col, rowspan, colspan in view.layout_positions(list(view.GRAPH_ORDER)):
            index = win.grid.indexOf(win.plots[name])
            self.assertEqual(tuple(win.grid.getItemPosition(index)), (row, col, rowspan, colspan), name)
        win.on_start()
        for _ in range(3):
            win.refresh()
        self.assertEqual(win.m_labels[5].text(), "2,048점(받은 IQ)")
        self.assertEqual(dots(win), 2048)
        self.assertEqual(win.t_eye[0].textItem.toPlainText(), "심볼률 입력 필요")
        self.assertEqual(win.wf_image.image.shape, (256, 1024))
        self.assertEqual(win.last_results[view.WATERFALL]["rows"], 3)
        # 심볼률을 넣으면 다음 갱신부터 심볼 시점의 점과 눈을 그린다(가짜 보드의 IQ를 QPSK 벡터로 바꿈).
        self.made[0].iq = qpsk_vector()
        win.f_symbol_rate.setText("250000")
        self.assertEqual(win.on_signal_info(), [])
        win.refresh()
        self.assertEqual(win.last_results[view.CONSTELLATION]["mode"], "symbols")
        self.assertTrue(win.m_labels[5].text().endswith("점(심볼)"), win.m_labels[5].text())
        self.assertGreater(len(win.c_eye[0].xData), 0)
        self.assertEqual(win.t_eye[0].textItem.toPlainText(), "")
        win.f_symbol_rate.setText("300000")                   # sps 3.33: 점을 그리지 않고 이유를 보인다
        win.on_signal_info()
        win.refresh()
        self.assertEqual(win.t_const.textItem.toPlainText(), "심볼률이 샘플률과 맞지 않음: sps = 3.33")
        self.assertEqual(dots(win), 0)
        win.on_stop()
        win.refresh()                                         # 수신 중이 아니면 비운다
        self.assertEqual(dots(win), 0)
        self.assertEqual(win.t_const.textItem.toPlainText(), "")
        self.assertIsNone(win.c_eye[0].xData)

    def test_paint_all_graphs(self):
        # 그리기(paint)까지 거쳐도 예외가 없다: 워터폴 이미지(색표·색 범위), NaN으로 이은 눈 다이어그램 선,
        # 성상도 점. 화면은 offscreen이다. 그리는 중의 예외는 PyQt가 sys.excepthook으로 넘기므로 모아서 본다.
        caught = []
        hook = sys.excepthook
        sys.excepthook = lambda kind, value, tb: caught.append(repr(value))
        self.addCleanup(setattr, sys, "excepthook", hook)
        win = self.make(["--graphs", ",".join(view.GRAPH_ORDER), "--symbol-rate", "250000"])
        win.timer.stop()
        win.on_start()
        self.made[0].iq = qpsk_vector()
        for _ in range(3):
            win.refresh()
        win.show()
        self.app.processEvents()
        image = win.grab()
        self.assertFalse(image.isNull())
        self.assertEqual(win.last_results[view.EYE]["status"], "ok")
        self.assertEqual(caught, [])

    def test_new_graphs_toggle(self):
        # FR-38: 새 그래프를 끄면 숨기고 계산하지 않으며, 다시 켜면 다음 갱신에서 계산한다.
        win = self.make(["--graphs", ",".join(view.GRAPH_ORDER)])
        win.on_start()
        win.refresh()
        for name in (view.WATERFALL, view.CONSTELLATION, view.EYE):
            win.checks[name].setChecked(False)
            self.assertTrue(win.plots[name].isHidden())
            win.refresh()
            self.assertNotIn(name, win.last_results)
            win.checks[name].setChecked(True)
            self.assertFalse(win.plots[name].isHidden())
            win.refresh()
            self.assertIn(name, win.last_results)
            if name == view.WATERFALL:
                self.assertEqual(win.last_results[name]["rows"], 1)    # 다시 켜면 비우고 새로 쌓는다

    # ---- 구현 질문 Q2 A ---------------------------------------------------------------

    def test_constellation_dots_are_small_squares(self):
        # 성상도 점은 PlotCurveItem 하나(점마다 아주 짧은 선, 굵기 3, 네모 끝, 색 (0, 255, 255, 160))로 그려 3x3화소
        # 네모가 된다. 길이 0인 선이면 Qt가 칸을 가로지르는 띠로 그린다(run-030). 그린 그림의 화소로 본다.
        win = self.make(["--graphs", "constellation"])
        win.timer.stop()
        self.assertIsInstance(win.c_const, pyqtgraph.PlotCurveItem)
        values = np.arange(-0.8, 0.81, 0.4)
        grid_i, grid_q = np.meshgrid(values, values)
        points = (grid_i + 1j * grid_q).ravel()
        win._draw_constellation(dict(status="ok", mode="raw", points=points, message=""))
        self.assertEqual(dots(win), points.shape[0])
        win.show()
        settle(self.app)
        plot = win.plots[view.CONSTELLATION]
        box = plot.getViewBox()
        pixels = image_array(plot.grab())
        blue, green, red = (pixels[:, :, k].astype(int) for k in range(3))
        cyan = (green > 100) & (blue > 100) & (red < 80)
        near = np.zeros(cyan.shape, dtype=bool)
        sizes = []
        for p in points:
            pos = plot.mapFromScene(box.mapViewToScene(QtCore.QPointF(p.real, p.imag)))
            r, c = int(round(pos.y())), int(round(pos.x()))
            near[r - 6:r + 7, c - 6:c + 7] = True
            part = cyan[r - 6:r + 7, c - 6:c + 7]
            rows, cols = np.nonzero(part.any(axis=1))[0], np.nonzero(part.any(axis=0))[0]
            sizes.append((int(part.sum()), int(rows[-1] - rows[0] + 1) if rows.size else 0,
                          int(cols[-1] - cols[0] + 1) if cols.size else 0))
        self.assertEqual(set(sizes), {(9, 3, 3)})              # 점마다 3x3화소
        self.assertEqual(int(cyan[~near].sum()), 0)            # 점 둘레 밖(띠)에는 없다
        colors = {}
        for key in zip(red[cyan].tolist(), green[cyan].tolist(), blue[cyan].tolist()):
            colors[key] = colors.get(key, 0) + 1
        self.assertEqual(max(colors, key=colors.get), (0, 160, 160))   # 검은 바탕에 alpha 160인 청록(이전과 같은 색)

    def test_histogram_paints_once_per_refresh(self):
        # 히스토그램 세로축(개수)의 자동 범위를 setData 직후에 풀어, 개수가 갱신마다 바뀌어도(잡음 섞인 QPSK) 칸을
        # 갱신마다 한 번만 그린다. 고치기 전에는 그리기 안에서 범위가 바뀌어 한 번 더 그렸다(run-027).
        class PaintCounter(QtCore.QObject):
            count = 0

            def eventFilter(self, _obj, event):   # noqa: N802  (Qt의 이름)
                if event.type() == QtCore.QEvent.Paint:
                    self.count += 1
                return False

        win = self.make(["--graphs", "histogram"])
        win.timer.stop()
        win.on_start()
        rng = np.random.RandomState(7)
        self.made[0].iq = noisy_qpsk(rng)
        win.refresh()
        hist = win.last_results[view.HISTOGRAM]
        box = win.plots[view.HISTOGRAM].getViewBox()
        self.assertGreaterEqual(box.viewRange()[1][1], max(hist.i.max(), hist.q.max()))   # 그리기 전에 범위가 맞다
        win.show()
        settle(self.app)
        counter = PaintCounter()
        win.plots[view.HISTOGRAM].viewport().installEventFilter(counter)
        paints = []
        for _ in range(4):
            self.made[0].iq = noisy_qpsk(rng)
            counter.count = 0
            win.refresh()
            settle(self.app)
            paints.append(counter.count)
        self.assertEqual(paints, [1, 1, 1, 1])

    def test_histogram_title_once_per_second(self):
        # 히스토그램 제목(σ, 양 끝 칸 비율)은 1초에 한 번만 바꾼다. 곡선은 갱신마다 바꾼다.
        win = self.make(["--graphs", "histogram"])
        win.timer.stop()
        rng = np.random.RandomState(3)
        first = {view.HISTOGRAM: dsp.histogram_iq(noisy_qpsk(rng), 32767.0, view.HIST_BINS)}
        second = {view.HISTOGRAM: dsp.histogram_iq(noisy_qpsk(rng, noise=3000.0), 32767.0, view.HIST_BINS)}
        title = win.plots[view.HISTOGRAM].getPlotItem().titleLabel
        win.draw(first, now=100.0)
        text = title.text
        self.assertIn("I σ {:.1f}".format(first[view.HISTOGRAM].std[0]), text)
        win.draw(second, now=100.9)
        self.assertEqual(title.text, text)                     # 1초가 안 됨: 제목 그대로
        np.testing.assert_array_equal(win.c_hist_i.yData, second[view.HISTOGRAM].i)   # 곡선은 바뀜
        win.draw(second, now=101.0)
        self.assertNotEqual(title.text, text)
        self.assertIn("I σ {:.1f}".format(second[view.HISTOGRAM].std[0]), title.text)

    def test_rf_axis_ticks_each_rate(self):
        # 결함 7: 0.25·0.5·1·2 MS/s 모두 눈금 글자는 RF 주파수(MHz)이고 소수 자리는 눈금 간격을 나타내는 가장 짧은
        # 자릿수이며, 축 이름에 배율("(x1e+06)")이 붙지 않는다. 그릴 때와 같은 인자로 tickStrings를 부른다.
        win = self.make(["--fc", "915000000"])
        for name in (view.SPECTRUM, view.WATERFALL):
            axis = win.plots[name].getAxis("bottom")
            for fs in view.RATE_PRESETS:
                win.settings.fs_hz = fs
                win._apply_scale()
                low, high = win.plots[name].getViewBox().viewRange()[0]
                self.assertEqual((round(low), round(high)), (-fs // 2, fs // 2))
                self.assertNotIn("x1e", axis.labelString())
                for spacing, values in axis.tickValues(low, high, 600):
                    strings = axis.tickStrings(values, axis.autoSIPrefixScale * axis.scale, spacing)
                    decimals = 0
                    while abs(spacing / 1e6 * 10 ** decimals - round(spacing / 1e6 * 10 ** decimals)) > 1e-6:
                        decimals += 1
                    self.assertLessEqual(decimals, 3, (name, fs, spacing))
                    expected = ["{:.{}f}".format((915000000 + v) / 1e6, decimals) for v in values]
                    self.assertEqual(strings, expected, (name, fs, spacing))

    # ---- 가로축과 숨은 그래프(작업 261205-board-rx viewer-axis X1–X4, 3.5 X5–X6) ----------------------------------------
    # 고치기 전: pyqtgraph 0.10의 가로축 연결(워터폴 → 스펙트럼)은 범위가 바뀔 때 두 ViewBox의 화면 위치와 폭으로
    # 상대 범위를 맞춘다. 워터폴을 끄면 워터폴이 격자에 놓이지 않아 최상위 창의 기본 크기로 남고, [시작]의
    # _apply_scale()이 스펙트럼 범위를 늘이고 밀었다(젯슨 :0에서 sg 1 MS/s가 914.83–917.50 MHz, run-099).

    def x_range(self, win, name):
        return [round(v) for v in win.plots[name].getViewBox().viewRange()[0]]

    def started(self, argv):
        """창을 띄우고(이벤트 처리) [시작]해 가짜 보드가 설정을 받아들인 상태로 만든다."""
        win = self.make(argv)
        win.timer.stop()
        win.show()
        settle(self.app)
        win.on_start()
        win.refresh()
        settle(self.app)
        return win

    def test_x1_spectrum_axis_with_waterfall_off(self):
        # X1: 기본 그래프(워터폴 끔)로 띄우고 [시작]하면 스펙트럼 가로축이 중심 ±fs/2다. sg와 board 프리셋 둘.
        for preset, fs in (("sg", 1000000), ("board", 2560000)):
            win = self.started(["--preset", preset])
            self.assertFalse(win.graphs.enabled[view.WATERFALL])
            self.assertEqual(win.settings.fs_hz, fs)
            self.assertEqual(self.x_range(win, view.SPECTRUM), [-fs // 2, fs // 2], preset)

    def test_x2_waterfall_on_follows_spectrum(self):
        # X2: X1 뒤에 워터폴을 켜면 두 그래프 모두 ±fs/2이고, 스펙트럼 범위를 바꾸면 워터폴이 따라온다(FR-35).
        win = self.started(["--preset", "sg"])
        win.checks[view.WATERFALL].setChecked(True)
        settle(self.app)
        for name in (view.SPECTRUM, view.WATERFALL):
            self.assertEqual(self.x_range(win, name), [-500000, 500000], name)
        win.plots[view.SPECTRUM].setXRange(-100000, 200000, padding=0)
        settle(self.app)
        self.assertEqual(self.x_range(win, view.SPECTRUM), [-100000, 200000])
        self.assertEqual(self.x_range(win, view.WATERFALL), [-100000, 200000])

    def test_x3_waterfall_on_then_off(self):
        # X3: 워터폴을 켰다 끈 뒤 축을 다시 맞추면 스펙트럼이 ±fs/2다. 스펙트럼을 움직여도 숨은 워터폴에 끌리지 않는다.
        win = self.started(["--preset", "sg"])
        win.checks[view.WATERFALL].setChecked(True)
        settle(self.app)
        win.checks[view.WATERFALL].setChecked(False)
        settle(self.app)
        win._apply_scale()
        settle(self.app)
        self.assertEqual(self.x_range(win, view.SPECTRUM), [-500000, 500000])
        win.resize(win.width() - 200, win.height())
        settle(self.app)
        self.assertEqual(self.x_range(win, view.SPECTRUM), [-500000, 500000])

    def test_x4_waterfall_only(self):
        # X4: 스펙트럼을 끄고 워터폴만 켠 채 [시작]하면 워터폴이 ±fs/2이고, 창 크기를 바꿔도 그대로다
        # (고치기 전에는 숨은 스펙트럼의 기본 크기에 맞춰 범위가 바뀔 수 있었다).
        win = self.started(["--preset", "sg", "--graphs", "waterfall"])
        self.assertEqual(self.x_range(win, view.WATERFALL), [-500000, 500000])
        win.resize(win.width() - 200, win.height())
        settle(self.app)
        self.assertEqual(self.x_range(win, view.WATERFALL), [-500000, 500000])

    def test_x5_spectrum_follows_waterfall(self):
        # X5: 둘 다 켜져 있을 때 워터폴의 범위를 바꾸면 스펙트럼이 따라온다(X2의 반대 방향. 워터폴에서 끌거나 확대할 때).
        win = self.started(["--preset", "sg", "--graphs", "spectrum,waterfall"])
        win.plots[view.WATERFALL].setXRange(-100000, 200000, padding=0)
        settle(self.app)
        for name in (view.WATERFALL, view.SPECTRUM):
            self.assertEqual(self.x_range(win, name), [-100000, 200000], name)

    def test_x6_waterfall_on_keeps_zoom(self):
        # X6: 스펙트럼을 확대해 둔 채 꺼진 워터폴을 켜면 스펙트럼은 그대로이고 워터폴이 그 범위를 물려받는다.
        win = self.started(["--preset", "sg"])
        self.assertFalse(win.graphs.enabled[view.WATERFALL])
        win.plots[view.SPECTRUM].setXRange(-100000, 200000, padding=0)
        settle(self.app)
        win.checks[view.WATERFALL].setChecked(True)
        settle(self.app)
        for name in (view.SPECTRUM, view.WATERFALL):
            self.assertEqual(self.x_range(win, name), [-100000, 200000], name)

    def test_window_fits_jetson_screen(self):
        # 결함 8: 그래프 6개를 모두 켜도 창의 최소 높이가 젯슨 화면의 사용 영역(높이 1054)에서 창 테두리(31)를 뺀
        # 1023 이하다(고치기 전 1489). 처음 창 크기는 이 화면의 사용 영역에 맞춘다(offscreen의 화면은 젯슨과 다르다).
        win = self.make(["--graphs", ",".join(view.GRAPH_ORDER)])
        self.assertLessEqual(win.minimumSizeHint().height(), JETSON_WORK_HEIGHT - FRAME_HEIGHT)
        win.show()
        settle(self.app)
        self.assertLessEqual(win.minimumSize().height(), JETSON_WORK_HEIGHT - FRAME_HEIGHT)
        area = QtWidgets.QApplication.desktop().availableGeometry(win)
        self.assertLessEqual(win.height() + FRAME_HEIGHT, area.height())

    def test_status_label_not_clipped(self):
        # "발견한 것" 5: 설정 거부의 이유와 거부된 설정이 붙어 상태 칸이 세 줄로 접혀도 칸 높이가 글 높이 이상이다.
        win = self.make([])
        win.timer.stop()
        win.f_fs.setEditText("2 MS/s")                        # 가짜 보드가 거부한다
        win.on_start()
        win.refresh()
        win.show()
        settle(self.app)
        label = win.m_labels[0]
        self.assertIn("거부된 설정: ", label.text())
        need = label.heightForWidth(label.width())
        self.assertGreaterEqual(need, 3 * label.fontMetrics().lineSpacing())   # 시험 조건: 이 폭에서 세 줄 이상
        self.assertGreaterEqual(label.height(), need)



@unittest.skipUnless(HAVE_QT, "PyQt5 또는 pyqtgraph가 없음(PC). 젯슨에서 실행한다")
class UdpWindowTest(unittest.TestCase):
    """"전송" 칸(작업 261205 viewer-udp W1–W3, FR-12, FR-19)."""

    @classmethod
    def setUpClass(cls):
        from iqviewer import window
        cls.window = window
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])

    def make(self, argv):
        self.made = []
        self.extra = []

        def factory(host, port, config, on_state=None, **kwargs):
            self.extra.append(kwargs)
            client = FakeClient(host, port, config, on_state)
            self.made.append(client)
            return client

        win = self.window.MainWindow(cli.parse_args(argv + ["--quiet"]), factory)
        self.addCleanup(win.close)
        return win

    def test_w1_default_tcp(self):
        win = self.make([])
        self.assertEqual((win.f_transport.currentText(), win.transport(), win.f_pkt.value()), ("TCP", "tcp", 4096))
        win.on_start()
        self.assertEqual(self.extra, [{}])                    # TCP면 지금의 인수 그대로 만든다
        self.assertFalse(win.f_transport.isEnabled())         # 동작 중에는 잠근다
        win.on_stop()

    def test_w2_block_follows_transport_and_channels(self):
        win = self.make([])
        win.f_transport.setCurrentIndex(1)
        self.assertEqual((win.f_transport.currentText(), win.f_pkt.value()), ("UDP (실험)", 360))
        win.f_ch.setCurrentIndex(2)                           # RX1+RX2: 한도 180으로 줄인다
        self.assertEqual(win.f_pkt.value(), 180)
        win.f_ch.setCurrentIndex(1)                           # RX2 하나: 한도 360, 줄이기만 한다
        self.assertEqual(win.f_pkt.value(), 180)
        win.f_transport.setCurrentIndex(0)
        self.assertEqual(win.f_pkt.value(), 4096)             # 실행 옵션의 값으로
        win = self.make(["--transport", "udp", "--ch-mask", "3"])
        self.assertEqual((win.transport(), win.f_pkt.value()), ("udp", 180))
        win.f_transport.setCurrentIndex(0)
        self.assertEqual(win.f_pkt.value(), 4096)             # --pkt-samples를 주지 않았으면 4096

    def test_w3_udp_limit_and_start(self):
        win = self.make(["--transport", "udp"])
        win.f_pkt.setValue(361)
        win.on_start()
        self.assertEqual(self.made, [])
        self.assertEqual(win.input_error.text(), "블록: UDP에서는 1채널 360, 2채널 180 이하여야 합니다")
        win.f_pkt.setValue(360)
        win.on_start()
        self.assertEqual(self.extra, [{"transport": "udp"}])
        self.assertEqual(self.made[0].config["pkt_samples"], 360)
        self.assertEqual(win.input_error.text(), "")
        win.on_stop()


@unittest.skipUnless(HAVE_QT, "PyQt5 또는 pyqtgraph가 없음(PC). 젯슨에서 실행한다")
class StatusAndLayoutWindowTest(unittest.TestCase):
    """상태 줄, 이전 그림 표시, 그래프 배치(작업 261224-ui-review viewer-status, viewer-layout)."""

    @classmethod
    def setUpClass(cls):
        from iqviewer import window
        cls.window = window
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["test"])

    def make(self, argv):
        self.made = []

        def factory(host, port, config, on_state=None):
            client = FakeClient(host, port, config, on_state)
            self.made.append(client)
            return client

        win = self.window.MainWindow(cli.parse_args(argv + ["--quiet"]), factory)
        self.addCleanup(win.close)
        return win

    def stale(self, win):
        """그래프 위의 글이 떠 있는 그래프 이름 -> 글자."""
        return dict((name, label.text()) for name, label in win.stale_labels.items() if not label.isHidden())

    def test_panel_scroll_shows_the_whole_panel_with_a_narrow_font(self):
        """글꼴이 좁아 칸의 권장 폭이 최소 폭보다 작아도 스크롤 영역이 칸을 다 보인다(작업 261230-orin-port).

        Orin의 화면(Sans Serif 9)에서는 권장 폭이 362로 최소 폭 430보다 작았고, 칸의 오른쪽 끝이 잘렸다.
        """
        from PyQt5 import QtGui
        old = self.app.font()
        self.addCleanup(self.app.setFont, old)
        small = QtGui.QFont(old)
        small.setPointSize(5)
        self.app.setFont(small)
        win = self.make([])
        panel = win.panel_scroll.widget()
        bar = win.panel_scroll.verticalScrollBar().sizeHint().width()
        self.assertLess(panel.sizeHint().width(), panel.minimumWidth())      # 이 시험이 보려는 조건
        self.assertGreaterEqual(win.panel_scroll.width(), panel.minimumWidth() + bar)

    def test_status_strip_follows_state(self):
        win = self.make([])
        self.assertEqual(win.status_level, view.LEVEL_IDLE)             # FR-01, FR-02: 시작 전
        self.assertEqual(win.status_strip.text(), "정지 · [시작]을 누르면 받습니다")
        win.on_start()
        for _ in range(3):
            win.refresh()
        self.assertEqual(win.status_level, view.LEVEL_OK)
        self.assertTrue(win.status_strip.text().startswith("수신 중 · "), win.status_strip.text())
        self.assertIn(" · 손실 0 · 그리기 ", win.status_strip.text())
        win.on_stop()
        win.refresh()
        self.assertEqual((win.status_level, win.status_strip.text()), (view.LEVEL_IDLE, "정지"))
        win.f_fs.setEditText("2 MS/s")                                   # 가짜 보드가 거부하는 샘플률
        win.on_start()
        win.refresh()
        self.assertEqual(win.status_level, view.LEVEL_BAD)
        self.assertTrue(win.status_strip.text().startswith("설정 거부 · 보드가 설정을 거부함"), win.status_strip.text())

    def test_printed_clock_comes_from_one_reading(self):
        """출력하는 줄의 초와 밀리초는 한 번 읽은 시각에서 나온다(작업 261230-orin-port).

        Orin에서 strftime()이 스스로 읽는 초는 실제보다 3.75 ms쯤 늦게 바뀐다. 초와 밀리초를 따로 읽었을 때는
        그 사이에 찍힌 줄의 시각이 1초 일렀다(11시간에 여덟 줄).
        """
        win = self.make([])
        moment = 1800000000.0025                                 # 초가 바뀐 지 2.5 ms
        out = io.StringIO()
        with mock.patch.object(self.window.time, "time", return_value=moment), contextlib.redirect_stdout(out):
            win._print_status(None, None)
        clock = time.strftime("%H:%M:%S", time.localtime(moment)) + ".002"
        self.assertEqual(out.getvalue(), clock + " 정지(시작 전)\n")

    def test_status_strip_height_is_fixed(self):
        win = self.make([])
        height = win.status_strip.height()
        self.assertEqual((win.status_strip.minimumHeight(), win.status_strip.maximumHeight()), (height, height))

    def test_loss_changes_level(self):
        win = self.make([])
        win.on_start()
        win.fps_meter.update = lambda now, receiving: False      # 이 시험에서는 1초 경계를 시험이 정한다
        win.refresh()
        client = self.made[0]
        plain = client.stats
        client.stats = lambda: dict(plain(), lost_samples=4096)
        win.loss_growing = win.loss_watch.update(client.stats())    # 창은 1초마다 이렇게 부른다
        win.refresh()
        self.assertEqual(win.status_level, view.LEVEL_BAD)        # FR-04: 지난 1초에 늘었다
        self.assertIn("늘고 있음: 손실 4,096샘플", win.status_strip.text())
        win.loss_growing = win.loss_watch.update(client.stats())
        win.refresh()
        self.assertEqual(win.status_level, view.LEVEL_WARN)       # 늘지 않으면 주의로 남는다
        self.assertIn(" · 손실 4,096샘플 · ", win.status_strip.text())
        win.on_stop()
        win.refresh()
        win.on_start()                                            # 새로 시작하면 0부터
        self.assertEqual((win.loss_watch.last, win.loss_growing), (0, False))

    def test_stale_picture_is_marked(self):
        # FR-05: 수신 중이 아닌데 이전 그림이 남아 있으면 글을 띄우고 흐리게 한다. 다시 받으면 되돌린다.
        win = self.make(["--graphs", ",".join(view.GRAPH_ORDER)])
        win.refresh()
        self.assertEqual(self.stale(win), {})                     # 그린 적이 없으면 띄우지 않는다
        win.on_start()
        for _ in range(3):
            win.refresh()
        self.assertEqual(self.stale(win), {})
        self.assertEqual([item.opacity() for item in win.stale_items], [1.0] * 6)
        win.on_stop()
        win.refresh()
        text = "정지 · 마지막으로 받은 그림"
        self.assertEqual(self.stale(win), dict((name, text) for name in (
            view.SPECTRUM, view.WATERFALL, view.HISTOGRAM, view.TIME)))
        for item in win.stale_items:
            self.assertAlmostEqual(item.opacity(), view.STALE_OPACITY)
        self.assertGreater(len(win.c_spec.xData), 0)              # 그림은 지우지 않는다
        self.assertEqual(dots(win), 0)                            # 성상도는 지금처럼 지운다
        for name, label in win.stale_labels.items():              # 그래프의 부모 자식 관계: 그래프 위에 뜬다
            self.assertIs(label.parent(), win.plots[name])
        win.refresh()                                             # 같은 상태로 다시 불러도 그대로
        self.assertEqual(len(self.stale(win)), 4)
        win.on_start()                                            # 다시 시작: 수신 중이 되기 전까지는 남고
        win.refresh()                                             # 첫 그림을 그리면 되돌린다
        self.assertEqual(self.stale(win), {})
        self.assertEqual([item.opacity() for item in win.stale_items], [1.0] * 6)

    def test_stale_text_follows_state(self):
        win = self.make([])
        win.on_start()
        win.refresh()
        client = self.made[0]
        plain = client.stats
        client.stats = lambda: dict(plain(), state=icd.LOST, detail="EOFError: 보드가 연결을 닫음")
        win.refresh()
        self.assertEqual(self.stale(win)[view.SPECTRUM], "연결 끊김 · 마지막으로 받은 그림")
        self.assertEqual(win.status_level, view.LEVEL_BAD)
        client.stats = lambda: dict(plain(), state=icd.CONNECTING, detail="")
        win.refresh()
        self.assertEqual(self.stale(win)[view.SPECTRUM], "접속 중 · 마지막으로 받은 그림")
        self.assertEqual(win.status_level, view.LEVEL_BAD)        # 다시 접속하는 동안에도 앞선 실패를 남긴다
        self.assertEqual(win.status_strip.text(), "접속 중 · 앞선 시도: 연결 끊김, EOFError: 보드가 연결을 닫음")
        client.stats = plain                                      # 다시 받으면 잊는다
        win.refresh()
        self.assertEqual(win.status_level, view.LEVEL_OK)
        self.assertEqual(self.stale(win), {})

    def shown(self, argv, size):
        win = self.make(argv)
        win.show()
        win.resize(*size)
        for _ in range(3):
            self.app.processEvents()
        return win

    def test_six_graphs_share_space(self):
        # FR-07: 두 열의 폭이 같고 줄 높이는 3:3:4:4.
        win = self.shown(["--graphs", ",".join(view.GRAPH_ORDER)], (1800, 1000))
        size = dict((name, (plot.width(), plot.height())) for name, plot in win.plots.items())
        for left, right in ((view.CONSTELLATION, view.EYE), (view.HISTOGRAM, view.TIME)):
            self.assertLessEqual(abs(size[left][0] - size[right][0]), 2, size)
        self.assertEqual(size[view.SPECTRUM][0], size[view.WATERFALL][0])
        full, pair = size[view.SPECTRUM][1], size[view.CONSTELLATION][1]
        self.assertLessEqual(abs(size[view.WATERFALL][1] - full), 2, size)
        self.assertLessEqual(abs(size[view.HISTOGRAM][1] - pair), 2, size)
        self.assertLessEqual(abs(full / float(pair) - 0.75), 0.75 * 0.05, size)
        self.assertEqual(win.graph_scroll.verticalScrollBar().maximum(), 0, size)    # 스크롤 없이 다 보인다

    def test_default_graphs_share_space(self):
        win = self.shown([], (1800, 1000))
        spec, const, hist = (win.plots[name] for name in view.DEFAULT_GRAPHS)
        self.assertLessEqual(abs(const.width() - hist.width()), 2)
        self.assertLessEqual(abs(spec.height() / float(const.height()) - 0.75), 0.75 * 0.05)
        win.checks[view.CONSTELLATION].setChecked(False)          # 끄면 쓰지 않는 줄과 열이 자리를 차지하지 않는다
        win.checks[view.HISTOGRAM].setChecked(False)
        for _ in range(3):
            self.app.processEvents()
        self.assertGreaterEqual(spec.height(), win.graph_scroll.viewport().height() - 2)

    def test_small_window_scrolls(self):
        # FR-08: 창이 작으면 그래프마다 최소 높이를 지키고 그래프 영역을 스크롤한다.
        win = self.shown(["--graphs", ",".join(view.GRAPH_ORDER)], (1000, 500))
        for name, plot in win.plots.items():
            self.assertGreaterEqual(plot.height(), view.MIN_ROW_HEIGHT - 1, name)
        self.assertGreater(win.graph_scroll.verticalScrollBar().maximum(), 0)
        self.assertLessEqual(win.height(), 500)                   # 창의 높이는 그래프 수에 묶이지 않는다

if __name__ == "__main__":
    unittest.main()
