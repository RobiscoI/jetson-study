"""화면과 무관한 표시 로직(view.py) 시험. PyQt5 없이 돈다.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
"""
import math
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from iqviewer import view  # noqa: E402

FS = 1000000
FULL = 32767.0


def tone(freq_hz, level_dbfs, count, fs=FS):
    n = np.arange(count)
    amp = FULL * 10.0 ** (level_dbfs / 20.0)
    phase = 2.0 * np.pi * freq_hz * n / fs
    return np.stack((np.round(amp * np.cos(phase)), np.round(amp * np.sin(phase))), axis=1).astype(np.int16)


class FakeClient(object):
    """snapshot()만 흉내 낸다. 요청받은 샘플 수를 기록한다."""

    def __init__(self, iq):
        self.iq = iq
        self.requests = []

    def snapshot(self, count, channel=0):
        self.requests.append((count, channel))
        iq = self.iq[-count:]
        return iq, 1000 - iq.shape[0], True, 1


class Spy(object):
    def __init__(self, name, needed):
        self.name, self.calls, self.sizes = name, 0, []
        self.spec = view.GraphSpec(name, lambda st: needed, self.compute)

    def compute(self, iq, _settings):
        self.calls += 1
        self.sizes.append(iq.shape[0])
        return self.name


class GraphSetTest(unittest.TestCase):
    def test_disabled_graph_is_not_computed(self):
        # FR-38: 끈 그래프의 계산 함수는 불리지 않고, 다시 켜면 다음 tick()에서 불린다.
        a, b = Spy("a", 100), Spy("b", 5000)
        st = view.ViewSettings(nfft=256, navg=2)              # 측정값 구간 512
        graphs = view.GraphSet(st, specs=[a.spec, b.spec])
        client = FakeClient(tone(1000, -10, 8000))
        results = graphs.tick(client)
        self.assertEqual((a.calls, b.calls), (1, 1))
        self.assertEqual((results["a"], results["b"]), ("a", "b"))
        self.assertEqual(client.requests[-1][0], 5000)        # 켜진 그래프가 필요한 수의 최댓값
        graphs.set_enabled("b", False)
        results = graphs.tick(client)
        self.assertEqual((a.calls, b.calls), (2, 1))
        self.assertNotIn("b", results)
        self.assertEqual(client.requests[-1][0], 512)         # 측정값 구간이 남는다
        self.assertEqual(a.sizes[-1], 100)
        graphs.set_enabled("b", True)
        graphs.tick(client)
        self.assertEqual((a.calls, b.calls), (3, 2))
        self.assertEqual(len(client.requests), 3)             # tick() 한 번에 스냅숏 한 번
        self.assertEqual(graphs.last_snapshot, (1000 - 5000, True, 1, 5000))

    def test_all_off_still_measures_power(self):
        graphs = view.GraphSet(view.ViewSettings(nfft=1024, navg=4), enabled=[])
        results = graphs.tick(FakeClient(tone(1000, -10, 8192)))
        self.assertEqual(sorted(results), ["power"])
        self.assertAlmostEqual(results["power"], -10.0, delta=0.01)

    def test_unknown_graph(self):
        with self.assertRaises(ValueError):
            view.GraphSet(enabled=["waterfall"])
        with self.assertRaises(ValueError):
            view.GraphSet().set_enabled("eye", True)

    def test_default_graphs(self):
        st = view.ViewSettings(fc_hz=915000000, fs_hz=FS, nfft=4096, navg=8, time_samples=2048)
        graphs = view.GraphSet(st)
        self.assertEqual(graphs.names(), [view.SPECTRUM, view.HISTOGRAM, view.TIME])
        results = graphs.tick(FakeClient(tone(100000, -10, 40000)))
        spec = results[view.SPECTRUM]
        self.assertAlmostEqual(spec["peak_offset_hz"], 100000, delta=FS / 4096.0)   # FR-01: 분해능 1칸
        self.assertAlmostEqual(spec["peak_dbfs"], -10.0, delta=0.5)
        self.assertEqual(int(results[view.HISTOGRAM].i.sum()), 4096 * 8)
        self.assertEqual(len(results[view.TIME]["t_ms"]), 2048)

    def test_time_waveform_q_lags_i_by_90_degrees(self):
        # FR-34: 중심에서 +1 kHz 톤의 시간 파형은 주기 1 ms이고 Q가 I보다 90° 늦다.
        st = view.ViewSettings(fs_hz=FS, time_samples=4000, nfft=1024, navg=1)
        results = view.GraphSet(st, enabled=[view.TIME]).tick(FakeClient(tone(1000, -10, 6000)))
        wave = results[view.TIME]
        t = wave["t_ms"] / 1000.0
        ref = np.exp(-2j * np.pi * 1000.0 * t)
        phase_i = np.angle(np.sum(wave["i"] * ref))
        phase_q = np.angle(np.sum(wave["q"] * ref))
        lag = math.degrees((phase_i - phase_q + np.pi) % (2 * np.pi) - np.pi)
        self.assertAlmostEqual(lag, 90.0, delta=1.0)
        self.assertAlmostEqual(wave["t_ms"][1000], 1.0)       # 1000샘플 = 1 ms = 한 주기


class LayoutTest(unittest.TestCase):
    def test_positions(self):
        all3 = view.layout_positions([view.SPECTRUM, view.HISTOGRAM, view.TIME])
        self.assertEqual(all3, [(view.SPECTRUM, 0, 0, 1, 2), (view.HISTOGRAM, 1, 0, 1, 1), (view.TIME, 1, 1, 1, 1)])
        self.assertEqual(view.layout_positions([view.SPECTRUM, view.TIME]),
                         [(view.SPECTRUM, 0, 0, 1, 2), (view.TIME, 1, 0, 1, 2)])
        self.assertEqual(view.layout_positions([view.HISTOGRAM, view.TIME]),
                         [(view.HISTOGRAM, 0, 0, 1, 1), (view.TIME, 0, 1, 1, 1)])
        self.assertEqual(view.layout_positions([]), [])


class ParseTest(unittest.TestCase):
    def test_mhz(self):
        self.assertEqual(view.parse_mhz("915"), 915000000)
        self.assertEqual(view.parse_mhz(" 915.100001 "), 915100001)
        self.assertEqual(view.parse_mhz("6000.000000"), 6000000000)
        for bad in ("915.1000001", "abc", ""):
            with self.assertRaises(ValueError):
                view.parse_mhz(bad)

    def test_rate(self):
        self.assertEqual(view.parse_rate("1 MS/s"), 1000000)
        self.assertEqual(view.parse_rate("0.25 MS/s"), 250000)
        self.assertEqual(view.parse_rate("500 kS/s"), 500000)
        self.assertEqual(view.parse_rate("300000"), 300000)
        for bad in ("0.0000001 MS/s", "-1", "0", "fast"):
            with self.assertRaises(ValueError):
                view.parse_rate(bad)
        for hz in view.RATE_PRESETS:
            self.assertEqual(view.parse_rate(view.format_rate(hz)), hz)
        self.assertEqual(view.format_rate(250000), "0.25 MS/s")

    def test_int(self):
        self.assertEqual(view.parse_int(" 42 ", "x"), 42)
        with self.assertRaises(ValueError):
            view.parse_int("4.2", "x")


class TextTest(unittest.TestCase):
    def test_rf_ticks(self):
        # FR-31, 질문 Q1 A: 눈금 글자는 RF 주파수(MHz). 곡선은 중심과의 차이로 그린다.
        self.assertEqual(view.rf_tick_strings([-200000, 0, 200000], 200000, 915000000), ["914.8", "915.0", "915.2"])
        self.assertEqual(view.rf_tick_strings([25000, 50000], 25000, 915000000), ["915.025", "915.050"])
        self.assertEqual(view.rf_tick_strings([1], 1, 915000000), ["915.000001"])
        self.assertEqual(view.rf_tick_strings([1000000], 1000000, 2400000000), ["2401"])

    def test_peak_text(self):
        self.assertEqual(view.format_peak(915000000, 100000.0, -10.04), "915.100000 MHz (+100.000 kHz), -10.0 dBFS")

    def stats(self, **kwargs):
        base = dict(state="수신 중", detail="", idle_s=0.0, lost_samples=0, order_errors=0, unverified_gaps=0,
                    format_errors=0, connects=1,
                    config=dict(fc_hz=915000000, fs_hz=1000000, bw_hz=1000000, ch_mask=3, gain_mode=0,
                                gain_db=0, pkt_samples=4096))
        base.update(kwargs)
        return base

    def test_measurement_lines(self):
        results = {"power": -10.0, view.SPECTRUM: dict(peak_offset_hz=100000.0, peak_dbfs=-10.0)}
        lines = dict(view.measurement_lines(self.stats(), 1000012.0, results, 20.0, True))
        self.assertEqual(lines["수신 전력"], "-10.0 dBFS")
        self.assertEqual(lines["피크"], "915.100000 MHz (+100.000 kHz), -10.0 dBFS")
        self.assertEqual(lines["받은 샘플률"], "1,000,012 /s")
        self.assertIn("미확인 구간 0", lines["손실·오류"])
        self.assertIn("RX1+RX2", lines["수신 설정"])
        lines = dict(view.measurement_lines(self.stats(), 0.0, {"power": None}, 0.0, True))
        self.assertEqual(lines["수신 전력"], "신호 없음")               # FR-11: 모두 0
        self.assertEqual(lines["피크"], "스펙트럼 꺼짐")                 # FR-38: 끈 그래프는 계산하지 않는다
        lines = dict(view.measurement_lines(None, 0.0, None, 0.0, False))
        self.assertEqual(lines["상태"], "정지")

    def test_idle_notice(self):
        self.assertEqual(view.state_text(self.stats(idle_s=1.9)), "수신 중")
        self.assertEqual(view.state_text(self.stats(idle_s=4.2)), "수신 중 (응답 없음 4초)")
        self.assertEqual(view.state_text(self.stats(state="연결 끊김", detail="EOFError: 보드가 연결을 닫음")),
                         "연결 끊김 | EOFError: 보드가 연결을 닫음")


class FpsTest(unittest.TestCase):
    def test_meter_and_summary(self):
        meter = view.FpsMeter(0.0)
        now = 0.0
        for second in range(12):
            for _ in range(10 + second):
                meter.frame()
            now += 1.0
            self.assertTrue(meter.update(now, receiving=second != 5))
        self.assertFalse(meter.update(now + 0.5, True))
        self.assertEqual(len(meter.history), 11)              # 수신하지 않던 1초는 빼고 기록
        summary = meter.summary(skip=1)
        self.assertEqual(summary["fps_n"], 10)
        self.assertEqual(summary["fps_min"], 11.0)
        self.assertEqual(summary["fps_p95"], 21.0)
        self.assertEqual(summary["fps_p5"], 11.0)
        self.assertEqual(view.percentile([1, 2, 3, 4], 50), 2)
        self.assertIsNone(view.percentile([], 95))
        self.assertEqual(view.FpsMeter(0.0).summary(), {})


if __name__ == "__main__":
    unittest.main()
