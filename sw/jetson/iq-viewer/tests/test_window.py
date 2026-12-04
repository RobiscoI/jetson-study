"""표시기 창의 연기 시험. PyQt5와 pyqtgraph가 있을 때만 돈다(젯슨). PC(Python 3.12)에서는 건너뛴다.

실행(젯슨, 저장소 최상위에서):
  QT_QPA_PLATFORM=offscreen PYTHONPATH=<pyqtgraph를 푼 폴더> python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
QT_QPA_PLATFORM이 없으면 이 시험이 offscreen으로 정한다(모니터에 창을 띄우지 않는다).
"""
import os
import sys
import threading
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

try:
    from PyQt5 import QtWidgets
    import pyqtgraph  # noqa: F401
    HAVE_QT = True
except ImportError:
    HAVE_QT = False

from iqviewer import __main__ as cli  # noqa: E402
from iqviewer import client as icd  # noqa: E402
from iqviewer import view  # noqa: E402


class FakeClient(object):
    """IcdClient 대신 쓰는 가짜. 받은 설정으로 +100 kHz, -10 dBFS 톤(RX1)과 0(RX2)을 돌려준다."""

    def __init__(self, host, port, config):
        self.host, self.port, self.config = host, port, dict(config)
        self.channels = {1: [0], 2: [1], 3: [0, 1]}[config["ch_mask"]]
        self.started = threading.Event()
        self.stopped = False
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
        return self.started.is_set() and not self.stopped

    def stats(self):
        state = icd.STOPPED if self.stopped else icd.RECEIVING
        return dict(state=state, detail="", idle_s=0.0, connects=1, samples=len(self.iq), bytes=0, data_msgs=0,
                    lost_samples=0, order_errors=0, format_errors=0, link_errors=0, unverified_gaps=0,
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

        def factory(host, port, config):
            client = FakeClient(host, port, config)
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


if __name__ == "__main__":
    unittest.main()
