"""실시간보다 늦은 정도(iqviewer/lateness.py, 작업 261205 FR-21) 시험 L1–L4. 입력은 손으로 정한 값.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
"""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from iqviewer import lateness  # noqa: E402
from iqviewer.lateness import Lateness  # noqa: E402


def summary_of(values, now=0.0):
    late = Lateness()
    for value in values:
        late.add(value, now)
    return lateness.summary(late.copy_counts())


class LatenessTest(unittest.TestCase):
    def test_l1_bin_edges(self):
        """L1: 칸 경계. -100 ms-1초는 0.1 ms, 1-60초는 10 ms, 그 밖은 칸이 없다."""
        self.assertEqual(lateness.FINE_BINS + lateness.COARSE_BINS, 16900)
        index = Lateness.index
        self.assertEqual(index(-0.1), 0)
        self.assertIsNone(index(-0.10001))
        self.assertEqual(index(0.00005), 1000)
        self.assertEqual(index(0.99995), 10999)
        self.assertEqual(index(1.0), 11000)
        self.assertEqual(index(1.005), 11000)
        self.assertEqual(index(1.015), 11001)
        self.assertEqual(index(59.995), 16899)
        self.assertIsNone(index(60.0))
        self.assertAlmostEqual(Lateness.upper_edge(0), -0.0999, places=9)
        self.assertAlmostEqual(Lateness.upper_edge(1000), 0.0001, places=9)
        self.assertAlmostEqual(Lateness.upper_edge(11000), 1.01, places=9)
        self.assertAlmostEqual(Lateness.upper_edge(16899), 60.0, places=9)

    def test_l2_median_p95_max(self):
        """L2: 1.05-100.05 ms 100개. 중앙값·95번째는 그 값이 든 0.1 ms 칸의 위 끝, 최댓값은 정확한 값."""
        values = [(k + 0.05) / 1000.0 for k in range(1, 101)]
        out = summary_of(values)
        self.assertEqual(out["late_count"], 100)
        self.assertEqual(out["late_median_ms"], 50.1)
        self.assertEqual(out["late_p95_ms"], 95.1)
        self.assertEqual(out["late_max_ms"], round(values[-1] * 1000.0, 1))
        self.assertEqual((out["late_below"], out["late_above"]), (0, 0))
        coarse = summary_of([2.345, 2.345, 2.345])          # 1초 넘으면 10 ms 칸
        self.assertEqual(coarse["late_median_ms"], 2345.0)  # 위 끝 2.35초보다 최댓값이 작아 최댓값
        coarse = summary_of([2.341, 2.341, 2.349])
        self.assertEqual(coarse["late_median_ms"], 2349.0)  # 칸 위 끝 2.35, 최댓값 2.349로 자름
        self.assertEqual(summary_of([0.00315, 0.5])["late_median_ms"], 3.2)

    def test_l3_out_of_range(self):
        """L3: 범위 밖. -100 ms 미만은 below(백분위수는 -100 ms), 60초 이상은 above(백분위수는 최댓값)."""
        out = summary_of([-0.2, -0.15, 0.00005, 61.0, 70.0])
        self.assertEqual((out["late_count"], out["late_below"], out["late_above"]), (5, 2, 2))
        self.assertEqual(out["late_median_ms"], 0.1)
        self.assertEqual(out["late_p95_ms"], 70000.0)
        self.assertEqual(out["late_max_ms"], 70000.0)
        late = Lateness()
        for value in (-0.2, -0.15, 0.00005, 61.0, 70.0):
            late.add(value, 0.0)
        self.assertEqual(lateness.percentile(late.copy_counts(), 20), lateness.LOW_S)
        empty = lateness.summary(Lateness().copy_counts())
        self.assertEqual((empty["late_count"], empty["late_median_ms"], empty["late_p95_ms"], empty["late_max_ms"]),
                         (0, None, None, None))

    def test_l4_recent_max(self):
        """L4: 최근 1초 최댓값. 받을 때 넣어 준 시각으로 1초 구간을 나눈다."""
        late = Lateness()
        self.assertIsNone(late.recent_max())
        late.add(0.005, 10.0)
        late.add(0.002, 10.5)
        self.assertEqual(late.recent_max(), 0.005)        # 끝난 구간이 아직 없으면 지금 구간
        late.add(0.001, 11.0)                             # 구간이 끝남: 앞 구간 최댓값 0.005
        self.assertEqual(late.recent_max(), 0.005)
        late.add(0.003, 11.5)
        self.assertEqual(late.recent_max(), 0.005)
        late.add(0.0, 12.1)                               # 11.0-12.1 구간의 최댓값 0.003
        self.assertEqual(late.recent_max(), 0.003)
        self.assertEqual(late.max_s, 0.005)
        self.assertEqual(late.count, 5)


if __name__ == "__main__":
    unittest.main()
