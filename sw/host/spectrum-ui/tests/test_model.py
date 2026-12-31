"""화면과 무관한 계산(model.py)의 시험: 누적 최대, 워터폴, 봉우리, 상태 글."""
import threading
import unittest

import numpy as np

import fakes
from fakes import NFFT, lines, parsed, result, status
from specui import link, model
import allframes
import specframe
from iqviewer import dsp, view


def add(target, *args, **changes):
    target.add(*parsed(result(*args, **changes)))


class PictureTest(unittest.TestCase):
    def setUp(self):
        self.model = model.SpecModel()

    def test_nothing_to_draw_before_the_first_result(self):
        self.assertIsNone(self.model.snapshot(model.AVG))
        self.model.add(*parsed(status()))
        self.assertIsNone(self.model.snapshot(model.AVG))
        self.assertEqual(self.model.count, 0)

    def test_lines_and_axis_of_the_last_result(self):
        add(self.model, *lines(tone=3))
        avg, peak = lines(tone=40, level=-20.0)
        add(self.model, avg, peak, seq=1)
        picture = self.model.snapshot(model.AVG)
        np.testing.assert_array_equal(picture.avg, avg)
        np.testing.assert_array_equal(picture.peak, peak)
        self.assertEqual((picture.header.seq, picture.count), (1, 2))
        # 형식의 정의: k번째 값의 주파수는 fc + (k - nfft/2) x fs / nfft
        np.testing.assert_allclose(picture.offset_hz, (np.arange(NFFT) - 32) * 2560000 / 64.0)

    def test_hold_is_the_highest_peak_of_every_result(self):
        for seq, tone in enumerate((5, 20, 50)):
            add(self.model, *lines(tone=tone, level=-10.0 - tone, burst=3.0), seq=seq)
        want = np.full(NFFT, -87.0)
        want[[5, 20, 50]] = (-12.0, -27.0, -57.0)
        np.testing.assert_allclose(self.model.snapshot(model.AVG).hold, want)

    def test_cleared_hold_starts_again_from_the_next_result(self):
        add(self.model, *lines(tone=5))
        self.model.clear_hold()
        self.assertIsNone(self.model.snapshot(model.AVG).hold)
        avg, peak = lines(tone=9, level=-40.0)
        add(self.model, avg, peak, seq=1)
        np.testing.assert_array_equal(self.model.snapshot(model.AVG).hold, peak)

    def test_every_result_is_a_waterfall_row(self):
        for k in range(5):                       # 화면이 한 번도 가져가지 않아도 모두 쌓인다
            add(self.model, *lines(floor=-100.0 + k, burst=30.0), seq=k)
        picture = self.model.snapshot(model.AVG)
        self.assertEqual(picture.rows, 5)
        np.testing.assert_array_equal(picture.image[:6, 0], [-96, -97, -98, -99, -100, dsp.FLOOR_DBFS])
        # 고른 선을 바꾸면 지나간 줄도 그 선으로 보인다
        np.testing.assert_array_equal(self.model.snapshot(model.PEAK).image[:5, 0], [-66, -67, -68, -69, -70])

    def test_waterfall_column_covers_the_frequency_of_the_tone(self):
        for nfft, tone in ((64, 40), (4096, 2304), (4096, 0), (4096, 4095), (16384, 9001)):
            with self.subTest(nfft=nfft, tone=tone):
                spec = model.SpecModel()
                add(spec, *lines(nfft, tone=tone), nfft=nfft, hop=nfft // 2)
                picture = spec.snapshot(model.PEAK)
                self.assertLessEqual(picture.image.shape[1], view.WATERFALL_WIDTH)
                column = int(np.argmax(picture.image[0]))
                self.assertEqual(picture.image[0, column], -5.0)       # 좁은 톤이 묶이면서 사라지지 않는다
                left = picture.x0_hz + column * picture.dx_hz
                self.assertLess(left, picture.offset_hz[tone])
                self.assertGreater(left + picture.dx_hz, picture.offset_hz[tone])

    def test_new_axis_empties_hold_and_waterfall(self):
        for change in (dict(fc_hz=2440000000), dict(fs_hz=5120000), dict(channel=1), dict(full_scale=32767.0),
                       dict(nfft=128, hop=64)):
            with self.subTest(**change):
                spec = model.SpecModel()
                add(spec, *lines(tone=5))
                add(spec, *lines(tone=5), seq=1)
                avg, peak = lines(change.get("nfft", NFFT), tone=9)
                add(spec, avg, peak, seq=2, **change)
                for trace in (model.AVG, model.PEAK):
                    picture = spec.snapshot(trace)
                    self.assertEqual(picture.rows, 1)
                    self.assertEqual(np.count_nonzero(picture.image[1:] != dsp.FLOOR_DBFS), 0)
                np.testing.assert_array_equal(picture.hold, peak)

    def test_restart_with_the_same_axis_keeps_the_picture(self):
        add(self.model, *lines(tone=5), seq=1000)
        add(self.model, *lines(tone=9), seq=0, hop=NFFT, flags=specframe.FLAG_AFTER_GAP)
        picture = self.model.snapshot(model.AVG)
        self.assertEqual(picture.rows, 2)
        self.assertEqual(picture.hold[5], -5.0)

    def test_snapshot_does_not_change_afterwards(self):
        add(self.model, *lines(tone=5))
        picture = self.model.snapshot(model.AVG)
        hold, image = picture.hold.copy(), picture.image.copy()
        add(self.model, *lines(tone=9, level=0.0), seq=1)
        np.testing.assert_array_equal(picture.hold, hold)
        np.testing.assert_array_equal(picture.image, image)

    def test_adding_and_drawing_at_the_same_time(self):
        """받는 스레드가 넣는 동안 가져가도 한 장 안의 값이 섞이지 않는다."""
        messages = [parsed(result(*lines(floor=-100.0 + k, burst=0.0), seq=k)) for k in range(50)]
        added, stop = [0], threading.Event()

        def keep_adding():
            while not stop.is_set():
                header, avg, peak = messages[added[0] % 50]
                self.model.add(header, avg, peak)
                added[0] += 1
        thread = threading.Thread(target=keep_adding)
        thread.start()
        try:
            fakes.wait_for(lambda: self.model.count, what="첫 결과")
            mixed, counts = 0, set()
            for _ in range(300):
                picture = self.model.snapshot(model.AVG)
                counts.add(picture.count)
                newest = np.unique(picture.image[0])
                mixed += (newest.shape[0] != 1 or newest[0] != picture.avg[0]
                          or picture.header.seq != (picture.count - 1) % 50)
        finally:
            stop.set()
            thread.join()
        self.assertEqual(mixed, 0)
        self.assertGreater(len(counts), 10)              # 넣는 것과 가져가는 것이 실제로 겹쳤다
        self.assertEqual(self.model.count, added[0])


class PeakTest(unittest.TestCase):
    def test_same_value_as_the_viewer(self):
        """같은 IQ를 젯슨 표시기의 계산과 이 길(기준 계산 -> SPF1 -> 화면)로 보면 봉우리가 같다."""
        fs, nfft = 2560000, 4096
        n = np.arange(nfft * 8)
        rng = np.random.RandomState(1)
        for offset_hz in (160000.0, -412345.6):          # 칸 가운데, 칸 사이
            x = 1024.0 * np.exp(2j * np.pi * offset_hz * n / fs)
            iq = np.stack((x.real, x.imag), axis=1) + rng.normal(0.0, 3.0, (n.shape[0], 2))
            iq = np.round(iq).astype(np.int16)
            want_hz, want_dbfs = dsp.find_tone(iq, fs, 2048.0, nfft, 8)
            frames = allframes.AllFrames(nfft, nfft, 2048.0)
            frames.push(iq, 0)
            taken = frames.take()
            head, avg, peak = parsed(result(taken.avg, taken.peak, nfft=nfft, hop=nfft, fs_hz=fs))
            got_hz, got_dbfs = model.peak_of(head, avg)
            self.assertEqual(got_hz, want_hz)
            self.assertAlmostEqual(got_dbfs, want_dbfs, delta=0.01)


class HighestTest(unittest.TestCase):
    def test_value_on_the_line(self):
        """순간 최대는 칸마다 다른 때의 값이라, 이웃 칸을 더하면 움직인 신호가 실제보다 크게 나온다."""
        line = np.full(NFFT, -90.0, dtype=np.float32)
        line[20:30] = -6.0
        line[25] = -5.5
        header = parsed(result())[0]
        self.assertEqual(model.highest_of(header, line), ((25 - 32) * 40000.0, -5.5))
        self.assertGreater(model.peak_of(header, line)[1], -2.0)


def stats_of(message=None, **changes):
    """SpecLink.stats()와 같은 모양. message는 마지막으로 받은 메시지의 바이트."""
    header = parsed(message)[0] if message is not None else None
    out = dict(state=link.CONNECTED, detail="", header=header, result=header if header and header.n_traces else None,
               stalled=False, connects=1, format_errors=0, results=100, missed=0, restarts=0, bytes=1000,
               results_per_s=20.0, bytes_per_s=657000.0, samples_per_s=2560000.0, frames_per_s=1250.0)
    out.update(changes)
    return out


class StatusTest(unittest.TestCase):
    def summary(self, stats, growing=False):
        return model.status_summary(stats, growing)

    def test_link_states(self):
        for stats, level, words in (
                (None, view.LEVEL_IDLE, "[접속]"),
                (stats_of(state=link.IDLE), view.LEVEL_IDLE, "[접속]"),
                (stats_of(state=link.CONNECTING), view.LEVEL_WARN, "젯슨에 접속 중"),
                (stats_of(state=link.CONNECTING, detail="접속 거부"), view.LEVEL_BAD, "접속 거부"),
                (stats_of(state=link.LOST, detail="접속 거부"), view.LEVEL_BAD, "접속 거부"),
                (stats_of(state=link.FAILED, detail="KeyError: 1"), view.LEVEL_BAD, "KeyError: 1"),
                (stats_of(), view.LEVEL_WARN, "첫 메시지")):
            with self.subTest(words=words, state=stats and stats["state"]):
                got = self.summary(stats)
                self.assertEqual(got[0], level)
                self.assertIn(words, got[1])

    def test_lost_link_does_not_claim_the_last_state(self):
        text = self.summary(stats_of(result(), state=link.LOST, detail="젯슨이 연결을 닫음"))[1]
        self.assertNotIn("수신 중", text)

    def test_board_states(self):
        self.assertEqual(self.summary(stats_of(status(state=0)))[0], view.LEVEL_WARN)
        self.assertIn("보드에 접속 중", self.summary(stats_of(status(state=0)))[1])
        self.assertEqual(self.summary(stats_of(status(state=2)))[0], view.LEVEL_BAD)
        self.assertIn("보드와 끊김", self.summary(stats_of(status(state=2)))[1])

    def test_receiving(self):
        level, text = self.summary(stats_of(result(flags=specframe.FLAG_GPU)))
        self.assertEqual(level, view.LEVEL_OK)
        for word in ("수신 중", "2.56 MS/s", "빠진 샘플 0", "1,250 프레임/s", "늦음 12.3 ms", "결과 20.0장/s",
                     "못 받은 결과 0", "GPU"):
            self.assertIn(word, text)
        self.assertIn("CPU", self.summary(stats_of(result(flags=specframe.FLAG_AFTER_GAP)))[1])

    def test_unknown_rates_are_a_dash_not_zero(self):
        text = self.summary(stats_of(result(), results_per_s=None, samples_per_s=None, frames_per_s=None))[1]
        self.assertIn("결과 -장/s", text)
        self.assertNotIn("0.0", text)

    def test_lost_samples_are_told_apart(self):
        level, text = self.summary(stats_of(result(samples_lost=4096, samples_dropped=65536)))
        self.assertEqual(level, view.LEVEL_WARN)
        self.assertIn("빠진 샘플 69,632(보드에서 4,096, 계산이 밀려 65,536)", text)

    def test_either_kind_of_loss_is_a_warning(self):
        for change in (dict(samples_lost=1), dict(samples_dropped=1)):
            self.assertEqual(self.summary(stats_of(result(**change)))[0], view.LEVEL_WARN)

    def test_growing_loss_is_bad(self):
        level, text = self.summary(stats_of(result(samples_dropped=1)), growing=True)
        self.assertEqual(level, view.LEVEL_BAD)
        self.assertIn("늘고 있음", text)

    def test_no_iq_while_receiving(self):
        level, text = self.summary(stats_of(status(state=1), stalled=True, samples_per_s=None, results_per_s=None))
        self.assertEqual(level, view.LEVEL_WARN)
        self.assertIn("IQ가 오지 않음", text)
        # 주기가 1초보다 길면 수신 중에도 상태 메시지가 온다. 샘플이 늘고 있으면 정상이다
        level, text = self.summary(stats_of(status(state=1), result=parsed(result())[0]))
        self.assertEqual(level, view.LEVEL_OK)
        self.assertNotIn("IQ가 오지 않음", text)

    def test_receiving_but_no_result_yet(self):
        level, text = self.summary(stats_of(status(state=1)))
        self.assertEqual(level, view.LEVEL_WARN)
        self.assertIn("첫 결과를 기다림", text)

    def test_live(self):
        self.assertTrue(model.is_live(stats_of(result())))
        last = parsed(result())[0]
        self.assertTrue(model.is_live(stats_of(status(state=1), result=last)))
        for stats in (None, stats_of(), stats_of(result(), state=link.LOST), stats_of(status(state=2), result=last),
                      stats_of(status(state=1), result=last, stalled=True), stats_of(status(state=1))):
            self.assertFalse(model.is_live(stats))


class LossWatchTest(unittest.TestCase):
    def test_growth_between_calls(self):
        watch = model.LossWatch()
        self.assertFalse(watch.update(stats_of(result(samples_lost=100))))     # 접속하기 전에 잃은 것은 "늘고 있음"이 아니다
        self.assertFalse(watch.update(stats_of(result(samples_lost=100))))
        self.assertTrue(watch.update(stats_of(result(samples_lost=101))))
        self.assertFalse(watch.update(stats_of(result(samples_lost=101))))
        self.assertTrue(watch.update(stats_of(result(samples_lost=101, samples_dropped=5))))
        self.assertTrue(watch.update(stats_of(result(samples_lost=101, samples_dropped=5), missed=3)))
        self.assertFalse(watch.update(stats_of(result(), missed=3)))            # 다시 시작해 0부터 센다
        self.assertFalse(watch.update(stats_of()))                              # 아직 받은 것이 없음
        self.assertFalse(watch.update(stats_of(result(samples_lost=500), missed=9)))

    def test_what_was_lost_while_disconnected_is_not_growing(self):
        """다시 접속하면 첫 메시지가 바로 온다. 1초마다 보는 쪽은 그 사이의 '받은 것 없음'을 놓친다."""
        watch = model.LossWatch()
        watch.update(stats_of(result()))
        self.assertFalse(watch.update(stats_of(result(samples_lost=1000), missed=40, connects=2)))
        self.assertTrue(watch.update(stats_of(result(samples_lost=1001), missed=40, connects=2)))


class MeasurementTest(unittest.TestCase):
    def test_before_the_first_result(self):
        rows = dict(model.measurement_lines(None, None, 0.0))
        self.assertEqual(set(rows.values()), {"-"})
        self.assertEqual(list(rows), [name for name, _ in model.measurement_lines(stats_of(result()), None, 0.0)])

    def test_values(self):
        spec = model.SpecModel()
        avg, peak = lines(tone=36, level=-10.0)
        peak[50] = -3.0                                    # 순간 최대에만 있는 짧은 신호
        message = result(avg, peak, frames=62, lateness_us=45678)
        spec.add(*parsed(message))
        rows = dict(model.measurement_lines(stats_of(message, missed=4, restarts=1, format_errors=2, connects=3),
                                            spec.snapshot(model.AVG), 19.8))
        self.assertIn("중심 2437.000000 MHz, 2.56 MS/s, RX1", rows["젯슨 설정"])
        self.assertIn("64점, 겹침 50 %", rows["계산"])
        self.assertIn("62프레임", rows["계산"])
        self.assertIn("2437.160000 MHz (+160.000 kHz), -11.8 dBFS", rows["봉우리(평균)"])
        self.assertIn("2437.720000 MHz (+720.000 kHz), -3.0 dBFS", rows["봉우리(순간 최대)"])
        self.assertIn("2.56 MS/s", rows["받는 속도"])
        self.assertIn("1,250 /s (빠짐없이 계산하면 80,000 /s)", rows["계산한 프레임"])
        self.assertEqual(rows["빠진 샘플"], "보드에서 0, 계산이 밀려 0")
        self.assertEqual(rows["늦음"], "45.7 ms")
        self.assertIn("20.0장/s, 0.66 MB/s", rows["결과"])
        self.assertIn("못 받음 4", rows["결과"])
        self.assertIn("접속 3번, 형식 오류 2, 보내는 쪽 다시 시작 1", rows["연결"])
        self.assertIn("약 12.8초", rows["워터폴"])
        self.assertEqual(rows["그리기"], "19.8 회/s")


if __name__ == "__main__":
    unittest.main()
