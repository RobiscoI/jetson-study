"""창(window.py)의 시험. 모니터에 띄우지 않고(QT_QPA_PLATFORM=offscreen) 결과를 넣어 그림이 채워지는지 본다."""
import argparse
import contextlib
import io
import os
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np

import fakes
from fakes import NFFT, lines, parsed, result, status, wait_for
from specui import link, model, window
from iqviewer import view
from iqviewer import window as viewer
from PyQt5 import QtCore, QtTest, QtWidgets

LEFT = QtCore.Qt.LeftButton


class FakeLink(object):
    """SpecLink 자리. 스레드 없이, 시험이 준 메시지를 세고 창의 모델에 넣는다."""

    def __init__(self, host, port, on_message):
        self.host, self.port, self.on_message = host, port, on_message
        self.counter = link.Counter()
        self.now = 0.0
        self.state, self.detail, self.header, self.result = link.IDLE, "", None, None
        self.format_errors = 0
        self.stopped = None

    def start(self):
        self.state = link.CONNECTED

    def stop(self, timeout=5.0):
        self.stopped = timeout
        self.state = link.IDLE
        return True

    def running(self):
        return self.state != link.IDLE

    def feed(self, message):
        header, avg, peak = parsed(message)
        self.now += 0.05
        self.counter.add(header, self.now)
        self.header = header
        self.result = header if header.n_traces else self.result
        self.on_message(header, avg, peak, self.now)

    def stats(self):
        out = dict(state=self.state, detail=self.detail, header=self.header, result=self.result, connects=1,
                   stalled=self.counter.stalled,
                   format_errors=self.format_errors, results=self.counter.results, missed=self.counter.missed,
                   restarts=self.counter.restarts, bytes=self.counter.bytes)
        out.update(self.counter.rates(self.now))
        return out


def options(**changes):
    return argparse.Namespace(**dict(dict(host=fakes.LOOPBACK, port=5300, start=False, duration=0.0,
                                          screenshot=""), **changes))


class WindowTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])

    def open(self, factory=FakeLink, **changes):
        win = window.SpecWindow(options(**changes), factory)
        win.timer.stop()                 # 갱신은 시험이 직접 부른다
        self.addCleanup(win.close)
        win.show()
        self.app.processEvents()
        return win

    def opened(self, **changes):
        win = self.open(**changes)
        QtTest.QTest.mouseClick(win.b_connect, LEFT)
        return win

    @staticmethod
    def drawn(curve):
        return curve.getData()[1]

    def has_data(self, curve):
        y = self.drawn(curve)
        return y is not None and len(y) > 0

    def test_lines_and_waterfall_are_filled(self):
        win = self.opened()
        first, second = lines(tone=5), lines(tone=40, level=-20.0)
        win.link.feed(result(*first))
        win.link.feed(result(*second, seq=1, samples_in=128000))
        win.refresh()
        np.testing.assert_array_equal(self.drawn(win.c_avg), second[0])
        np.testing.assert_array_equal(self.drawn(win.c_peak), second[1])
        np.testing.assert_array_equal(self.drawn(win.c_hold), np.maximum(first[1], second[1]))
        np.testing.assert_array_equal(win.c_avg.getData()[0], (np.arange(NFFT) - 32) * 40000.0)
        image = win.wf_image.image
        self.assertEqual((image[0, 40], image[1, 5]), (-15.0, -5.0))         # 순간 최대가 처음에 고른 선이다
        self.assertEqual(win.status_level, view.LEVEL_OK)
        self.assertIn("수신 중", win.status_strip.text())
        self.assertIn("2437.320000 MHz", win.m_labels["봉우리(평균)"].text())

    def test_waterfall_lines_up_with_the_spectrum(self):
        win = self.opened()
        win.link.feed(result(*lines(tone=40)))
        win.refresh()
        column = win.wf_image.mapToParent(QtCore.QPointF(40.5, 0.5))         # 40번 칸의 가운데
        self.assertAlmostEqual(column.x(), 8 * 40000.0, places=3)
        self.assertEqual(win.fall.getViewBox().linkedView(0), win.spec.getViewBox())
        low, high = win.spec.getViewBox().viewRange()[0]
        self.assertAlmostEqual(low, -1280000.0, delta=1.0)
        self.assertAlmostEqual(high, 1280000.0, delta=1.0)

    def test_axis_text_follows_a_new_center_frequency(self):
        """샘플 속도가 같으면 가로 범위가 그대로라, 눈금 글자를 따로 다시 그려야 한다."""
        win = self.opened()
        win.link.feed(result())
        win.refresh()
        self.app.processEvents()
        shown = []
        for plot in (win.spec, win.fall):
            axis = plot.getAxis("bottom")
            original = axis.tickStrings
            axis.tickStrings = lambda *a, original=original: shown.append(original(*a)) or shown[-1]
        win.link.feed(result(seq=1, fc_hz=5180000000))
        win.refresh()
        win.grab()
        self.assertGreaterEqual(len(shown), 2)
        self.assertTrue(all(text.startswith("51") for texts in shown for text in texts), shown)

    def test_new_sample_rate_moves_the_range(self):
        win = self.opened()
        win.link.feed(result())
        win.refresh()
        win.link.feed(result(seq=1, fs_hz=5120000))
        win.refresh()
        self.assertAlmostEqual(win.spec.getViewBox().viewRange()[0][1], 2560000.0, delta=1.0)

    def test_zoom_is_kept_while_the_axis_stays(self):
        win = self.opened()
        win.link.feed(result())
        win.refresh()
        win.spec.setXRange(0, 100000, padding=0)
        win.link.feed(result(seq=1))
        win.refresh()
        self.assertAlmostEqual(win.spec.getViewBox().viewRange()[0][1], 100000.0, delta=1.0)

    def test_nothing_is_redrawn_without_a_new_result(self):
        win = self.opened()
        win.link.feed(result())
        win.refresh()
        frames = win.fps_meter.frames
        win.refresh()
        win.link.feed(status(state=1))
        win.refresh()
        self.assertEqual((frames, win.fps_meter.frames), (1, 1))

    def test_line_switches(self):
        win = self.opened()
        win.link.feed(result())
        win.refresh()
        for check, curve in ((win.k_avg, win.c_avg), (win.k_peak, win.c_peak), (win.k_hold, win.c_hold)):
            self.assertTrue(curve.isVisible())
            check.setChecked(False)
            self.assertFalse(curve.isVisible())
            check.setChecked(True)
            self.assertTrue(curve.isVisible())

    def test_clear_button_empties_the_hold_line_at_once(self):
        win = self.opened()
        win.link.feed(result(*lines(tone=5)))
        win.refresh()
        QtTest.QTest.mouseClick(win.b_clear, LEFT)
        win.refresh()                    # 새 결과가 없어도 지워진 것이 보인다
        self.assertFalse(self.has_data(win.c_hold))
        avg, peak = lines(tone=9)
        win.link.feed(result(avg, peak, seq=1))
        win.refresh()
        np.testing.assert_array_equal(self.drawn(win.c_hold), peak)

    def test_waterfall_trace_choice_applies_at_once(self):
        win = self.opened()
        win.link.feed(result(*lines(tone=5, level=-30.0, burst=20.0)))
        win.refresh()
        self.assertEqual(win.wf_image.image[0, 5], -10.0)
        win.r_avg.setChecked(True)
        win.refresh()
        self.assertEqual(win.wf_image.image[0, 5], -30.0)
        win.r_peak.setChecked(True)
        win.refresh()
        self.assertEqual(win.wf_image.image[0, 5], -10.0)

    def test_ranges(self):
        win = self.opened()
        win.link.feed(result())
        win.refresh()
        win.f_y_min.setText("-90")
        win.f_y_max.setText("-10")
        win.on_ranges()
        self.assertEqual([round(v, 3) for v in win.spec.getViewBox().viewRange()[1]], [-90.0, -10.0])
        win.f_wf_min.setText("-80")
        win.f_wf_max.setText("-20")
        win.on_ranges()
        self.assertEqual(tuple(win.wf_image.getLevels()), (-80.0, -20.0))
        self.assertEqual(win.range_error.text(), "")
        win.f_y_min.setText("abc")           # 틀린 칸은 까닭을 보이고 앞의 범위를 그대로 쓴다
        win.f_wf_min.setText("5")
        win.on_ranges()
        self.assertIn("세로 범위", win.range_error.text())
        self.assertIn("워터폴 색", win.range_error.text())
        self.assertEqual([round(v, 3) for v in win.spec.getViewBox().viewRange()[1]], [-90.0, -10.0])
        win.link.feed(result(seq=1))
        win.refresh()
        self.assertEqual(tuple(win.wf_image.getLevels()), (-80.0, -20.0))

    def test_picture_fades_when_it_is_no_longer_live(self):
        win = self.opened()
        self.assertFalse(win.stale_label.isVisible())        # 그린 것이 없으면 흐리게 할 것도 없다
        win.link.feed(result())
        win.refresh()
        self.assertEqual((win.c_avg.opacity(), win.wf_image.opacity()), (1.0, 1.0))
        win.link.state, win.link.detail = link.LOST, "젯슨이 연결을 닫음"
        win.refresh()
        self.assertEqual((win.c_avg.opacity(), win.wf_image.opacity()), (view.STALE_OPACITY, view.STALE_OPACITY))
        self.assertTrue(win.stale_label.isVisible())
        self.assertEqual(win.status_level, view.LEVEL_BAD)
        win.link.state, win.link.detail = link.CONNECTED, ""
        win.link.feed(result(seq=1, samples_in=128000))
        win.refresh()
        self.assertEqual(win.c_avg.opacity(), 1.0)
        self.assertFalse(win.stale_label.isVisible())

    def test_connect_and_disconnect(self):
        win = self.open(port=5333)
        self.assertIsNone(win.link)
        self.assertEqual((win.b_connect.isEnabled(), win.b_disconnect.isEnabled()), (True, False))
        win.f_host.setText(" 192.0.2.7 ")
        QtTest.QTest.mouseClick(win.b_connect, LEFT)
        first = win.link
        self.assertEqual((first.host, first.port, first.state), ("192.0.2.7", 5333, link.CONNECTED))
        self.assertEqual((win.b_connect.isEnabled(), win.b_disconnect.isEnabled(), win.f_host.isEnabled()),
                         (False, True, False))
        first.feed(result(*lines(tone=5)))
        win.refresh()
        QtTest.QTest.mouseClick(win.b_disconnect, LEFT)
        self.assertEqual(first.stopped, 0)               # 화면이 멈추지 않게 기다리지 않는다
        win.refresh()
        self.assertEqual((win.status_level, win.b_connect.isEnabled()), (view.LEVEL_IDLE, True))
        QtTest.QTest.mouseClick(win.b_connect, LEFT)     # 새 접속은 빈 그림에서 시작한다
        self.assertIsNot(win.link, first)
        win.refresh()
        for curve in (win.c_avg, win.c_peak, win.c_hold):
            self.assertFalse(self.has_data(curve))
        self.assertIsNone(win.wf_image.image)
        self.assertEqual(win.m_labels["봉우리(평균)"].text(), "-")
        first.feed(result(*lines(tone=9), seq=1))        # 앞 접속에서 늦게 온 것은 섞이지 않는다
        self.assertEqual(win.model.count, 0)

    def test_empty_address_is_refused(self):
        win = self.open(host="")
        QtTest.QTest.mouseClick(win.b_connect, LEFT)
        self.assertIsNone(win.link)
        self.assertIn("주소", win.input_error.text())

    def test_start_option_connects_by_itself(self):
        win = self.open(start=True)
        self.app.processEvents()
        self.assertIsNotNone(win.link)

    def test_growing_loss_turns_the_strip_red(self):
        win = self.opened()
        win.link.feed(result())
        win.each_second(win.link.stats())
        win.link.feed(result(seq=1, samples_dropped=65536))
        win.each_second(win.link.stats())
        win.refresh()
        self.assertEqual(win.status_level, view.LEVEL_BAD)
        self.assertIn("늘고 있음", win.status_strip.text())

    def test_error_while_drawing_is_shown(self):
        """그리다 난 오류를 숨기면 멈춘 그림이 지금 신호처럼 보인다."""
        win = self.opened()
        win.link.feed(result(hop=0))                     # 형식에는 맞지만 셈할 수 없는 값
        with contextlib.redirect_stderr(io.StringIO()) as err:
            win.on_timer()
        self.assertIn("ZeroDivisionError", win.failure)
        self.assertIn("ZeroDivisionError", win.status_strip.text())
        self.assertEqual(win.status_level, view.LEVEL_BAD)
        self.assertFalse(win.timer.isActive())
        self.assertIn("Traceback", err.getvalue())
        self.assertFalse(win.live)
        self.assertIsNotNone(win.link.stopped)
        QtTest.QTest.mouseClick(win.b_connect, LEFT)     # 다시 접속하면 다시 그린다
        self.assertTrue(win.timer.isActive())
        win.link.feed(result())
        win.on_timer()
        self.assertEqual(win.status_level, view.LEVEL_OK)

    def test_screenshot(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "a.png")
            win = self.opened(screenshot=path)
            win.close()
            self.assertGreater(os.path.getsize(path), 1000)
            win.args.screenshot = os.path.join(folder, "none", "a.png")
            with contextlib.redirect_stderr(io.StringIO()) as err:
                win.close()
            self.assertIn("저장하지 못함", err.getvalue())
            win.args.screenshot = ""

    def test_closing_stops_the_link(self):
        win = self.opened()
        used = win.link
        win.close()
        self.assertEqual(used.state, link.IDLE)
        self.assertGreater(used.stopped, 0)              # 닫을 때는 받는 스레드가 끝나기를 기다린다

    def test_with_a_real_link(self):
        jetson = fakes.FakeJetson()
        self.addCleanup(jetson.close)
        win = self.open(factory=link.SpecLink, port=jetson.port)
        QtTest.QTest.mouseClick(win.b_connect, LEFT)
        jetson.accept()
        for seq in range(30):
            jetson.send(result(*lines(tone=seq), seq=seq))
        wait_for(lambda: win.model.count == 30, what="결과 30개")
        win.refresh()
        self.assertEqual(win.fps_meter.frames, 1)
        np.testing.assert_array_equal(np.argmax(win.wf_image.image[:30], axis=1), np.arange(30)[::-1])
        self.assertEqual(self.drawn(win.c_hold)[:30].max(), self.drawn(win.c_hold)[:30].min())

    def test_reused_viewer_parts(self):
        win = self.open()
        self.assertIsInstance(win.spec.getAxis("bottom"), viewer.RfAxis)
        self.assertIsInstance(win.fall.getAxis("bottom"), viewer.RfAxis)


if __name__ == "__main__":
    unittest.main()
