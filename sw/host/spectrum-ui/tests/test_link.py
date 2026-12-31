"""받는 스레드(link.py)의 시험. 가짜 젯슨과 진짜 소켓(127.0.0.1)으로 본다.

실행(저장소 최상위에서):  python -m unittest discover -s sw/host/spectrum-ui/tests -v
"""
import contextlib
import io
import socket
import time
import unittest

import numpy as np

import fakes
from fakes import parsed, result, status, wait_for
from specui import link


def header(**changes):
    return parsed(result(**changes))[0]


class CounterTest(unittest.TestCase):
    def setUp(self):
        self.counter = link.Counter()

    def feed(self, *seqs):
        for seq in seqs:
            self.counter.add(header(seq=seq), 0.0)

    def test_consecutive_results_are_not_missed(self):
        self.feed(0, 1, 2)
        self.assertEqual((self.counter.results, self.counter.missed), (3, 0))

    def test_jump_counts_the_results_between(self):
        self.feed(0, 1, 5)
        self.assertEqual((self.counter.results, self.counter.missed), (3, 3))

    def test_first_result_may_have_any_number(self):
        self.feed(500, 501)
        self.assertEqual(self.counter.missed, 0)

    def test_smaller_number_means_sender_restarted(self):
        self.feed(100, 0, 1, 3)
        self.assertEqual((self.counter.missed, self.counter.restarts), (1, 1))      # 빠진 것은 2번 하나

    def test_same_number_means_sender_restarted(self):
        self.feed(5, 5, 6)
        self.assertEqual((self.counter.missed, self.counter.restarts), (0, 1))

    def test_status_does_not_use_a_number(self):
        self.feed(0, 1)
        self.counter.add(parsed(status(seq=2))[0], 0.0)
        self.counter.add(parsed(status(seq=2))[0], 0.0)
        self.feed(2, 3)
        self.assertEqual((self.counter.results, self.counter.missed, self.counter.restarts), (4, 0, 0))

    def test_bytes_count_header_and_lines(self):
        self.counter.add(header(), 0.0)
        self.counter.add(parsed(status())[0], 0.0)
        self.assertEqual(self.counter.bytes, len(result()) + len(status()))

    def test_rates(self):
        for k in range(100):            # 50 ms마다 결과 하나, 샘플 128,000개, 프레임 62개
            self.counter.add(header(seq=k, samples_in=128000 * k, frames_done=62 * k), 10.0 + 0.05 * k)
        rates = self.counter.rates(10.0 + 0.05 * 99)
        self.assertAlmostEqual(rates["results_per_s"], 20.0, places=6)
        self.assertAlmostEqual(rates["bytes_per_s"], 20.0 * len(result()), places=3)
        self.assertAlmostEqual(rates["samples_per_s"], 2560000.0, places=2)
        self.assertAlmostEqual(rates["frames_per_s"], 1240.0, places=6)

    def test_rates_follow_a_change_within_the_window(self):
        for k in range(100):
            self.counter.add(header(seq=k), 0.05 * k)
        for k in range(30):             # 0.1초마다로 느려진 뒤 3초
            self.counter.add(header(seq=100 + k), 5.0 + 0.1 * k)
        self.assertAlmostEqual(self.counter.rates(7.9)["results_per_s"], 10.0, places=6)

    def test_rates_are_unknown_without_two_messages(self):
        self.assertEqual(set(self.counter.rates(0.0).values()), {None})
        self.counter.add(header(), 0.0)
        self.assertEqual(set(self.counter.rates(0.0).values()), {None})

    def test_rates_are_forgotten_when_nothing_comes(self):
        for k in range(10):
            self.counter.add(header(seq=k), 0.05 * k)
        self.assertIsNone(self.counter.rates(0.45 + link.RATE_WINDOW_S + 0.01)["results_per_s"])

    def test_rates_with_a_period_longer_than_the_window(self):
        """주기가 2.5초면 결과 사이가 창(2초)보다 길다. 결과가 오는 동안에는 값이 사라지지 않는다."""
        for k in range(4):
            self.counter.add(header(seq=k), 2.5 * k)
        for now in (7.5, 8.5, 9.9):
            self.assertAlmostEqual(self.counter.rates(now)["results_per_s"], 0.4, places=6)
        self.assertIsNone(self.counter.rates(20.0)["results_per_s"])

    def test_stalled_iq_does_not_flicker(self):
        """상태 메시지는 1초보다 조금 늦게(1.02초쯤) 온다. 멈춘 동안 '흐른다'로 돌아가는 때가 없어야 한다."""
        for k in range(20):
            self.counter.add(header(seq=k, samples_in=128000 * (k + 1)), 0.05 * k)
        self.assertFalse(self.counter.stalled)
        arrivals = [0.95 + 1.02 * (k + 1) for k in range(8)]
        seen = []
        for step in range(200):
            now = 1.0 + 0.05 * step
            while arrivals and arrivals[0] <= now:
                self.counter.add(parsed(status(seq=20, samples_in=2560000))[0], arrivals.pop(0))
            rates = self.counter.rates(now)
            seen.append(self.counter.stalled)
            if self.counter.stalled:
                self.assertEqual(rates["samples_per_s"], 0.0)    # 멈추기 전의 속도를 적지 않는다
        self.assertEqual(seen, sorted(seen))                 # 한 번 멈춤이 되면 그대로다
        self.assertLess(seen.index(True) * 0.05, 1.2)        # 첫 상태 메시지에서 안다
        self.counter.add(header(seq=20, samples_in=2688000), 12.0)
        self.assertFalse(self.counter.stalled)

    def test_long_period_is_not_a_stall(self):
        """주기가 3초면 수신 중에도 상태 메시지만 온다. 샘플이 늘고 있으면 멈춘 것이 아니다."""
        for k in range(6):
            self.counter.add(parsed(status(samples_in=2600000 * k))[0], 1.02 * k)
            self.assertFalse(self.counter.stalled)

    def test_rates_right_after_the_iq_comes_back(self):
        """멈춰 있던 시간이 초당 값에 들면, 받고 있는데 0에 가까운 속도로 보인다."""
        for k in range(20):
            self.counter.add(header(seq=k, samples_in=128000 * (k + 1), frames_done=62 * (k + 1)), 0.05 * k)
        for k in range(5):
            self.counter.add(parsed(status(seq=20, samples_in=2560000, frames_done=1240))[0], 1.97 + 1.02 * k)
            rates = self.counter.rates(1.97 + 1.02 * k)
            self.assertIsNone(rates["results_per_s"])            # 멈춘 동안 앞의 속도를 적지 않는다
            self.assertIn(rates["frames_per_s"], (None, 0.0))
        for k in range(20, 80):
            now = 7.0 + 0.05 * (k - 20)
            self.counter.add(header(seq=k, samples_in=128000 * (k + 1), frames_done=62 * (k + 1)), now)
            rates = self.counter.rates(now)
            if k == 20:
                self.assertEqual(set(rates.values()), {None})
            else:
                self.assertAlmostEqual(rates["samples_per_s"], 2560000.0, delta=1.0)
                self.assertAlmostEqual(rates["results_per_s"], 20.0, places=3)

    def test_late_result_is_not_a_stall(self):
        """계산이 밀리면 결과의 샘플 수가 앞선 상태 메시지보다 작다. IQ는 계속 오고 있다."""
        for k in range(6):
            at = 1.95 * k
            self.counter.add(header(seq=k, samples_in=3840000 * k), at)
            self.assertFalse(self.counter.stalled, k)
            self.counter.add(parsed(status(seq=k + 1, samples_in=int(2560000 * (at + 1.0))))[0], at + 1.0)
            self.assertFalse(self.counter.stalled, k)

    def test_new_link_forgets_the_window_but_not_the_counts(self):
        for k in range(10):
            self.counter.add(header(seq=k, samples_in=128000 * k), 0.05 * k)
        self.counter.new_link()
        self.assertEqual(set(self.counter.rates(0.45).values()), {None})
        self.counter.add(parsed(status(seq=30, samples_in=128000 * 9))[0], 6.0)
        self.assertFalse(self.counter.stalled)               # 끊겨 있던 시간은 멈춘 시간이 아니다
        self.counter.add(header(seq=30), 6.1)
        self.assertEqual((self.counter.results, self.counter.missed), (11, 20))

    def test_restarted_counters_do_not_give_a_negative_rate(self):
        self.counter.add(header(seq=50, samples_in=10 ** 9, frames_done=10 ** 6), 0.0)
        self.counter.add(header(seq=0, samples_in=128000, frames_done=61), 0.5)
        self.assertEqual(set(self.counter.rates(0.5).values()), {None})
        self.counter.add(header(seq=1, samples_in=256000, frames_done=124), 0.6)
        self.assertAlmostEqual(self.counter.rates(0.6)["samples_per_s"], 1280000.0, places=3)

    def test_restart_is_seen_from_the_status_too(self):
        """상태 메시지의 순번은 다음 결과가 쓸 번호다. 앞 결과보다 크지 않으면 다시 시작한 것이다."""
        self.feed(5, 6)
        self.counter.add(parsed(status(seq=0))[0], 0.0)
        self.feed(0, 1)
        self.assertEqual((self.counter.missed, self.counter.restarts), (0, 1))

    def test_status_ahead_of_the_next_result_is_not_a_restart(self):
        """상태의 누적 값은 그 순간의 것, 결과의 것은 그 결과의 끝까지라서 뒤에 온 결과의 값이 더 작을 수 있다."""
        for k in range(8):
            at = 1.5 * k
            self.counter.add(header(seq=k, samples_in=3840000 * k), at)
            self.counter.add(parsed(status(seq=k + 1, samples_in=3840000 * k + 4500000))[0], at + 1.0)
        rates = self.counter.rates(11.5)
        self.assertAlmostEqual(rates["results_per_s"], 1 / 1.5, places=6)
        self.assertAlmostEqual(rates["samples_per_s"], 2560000.0, places=3)     # 결과끼리 견준 값
        self.assertEqual(self.counter.restarts, 0)


class LinkTest(unittest.TestCase):
    def setUp(self):
        self.jetson = fakes.FakeJetson()
        self.addCleanup(lambda: self.jetson.close())      # 시험이 가짜 젯슨을 바꿔 끼울 수 있다
        self.got = []
        self.links = []

    def tearDown(self):
        for item in self.links:
            item.stop()

    def connect(self, port=None, on_message=None, **options):
        item = link.SpecLink(fakes.LOOPBACK, port or self.jetson.port,
                             on_message or (lambda *message: self.got.append(message)), **options)
        self.links.append(item)
        item.start()
        return item

    def wait_results(self, count):
        wait_for(lambda: len(self.got) >= count, what="메시지 {}개(받은 것 {}개)".format(count, len(self.got)))

    def test_message_split_and_glued(self):
        item = self.connect()
        self.jetson.accept()
        sent = []
        for seq in range(5):
            avg = np.random.RandomState(seq).uniform(-120.0, 0.0, fakes.NFFT).astype(np.float32)
            sent.append(result(avg, avg + 1, seq=seq))
        data = b"".join(sent)
        for start, stop in ((0, 3), (3, 104), (104, 500), (500, 1700), (1700, len(data))):
            self.jetson.send(data[start:stop])
            time.sleep(0.02)
        self.wait_results(5)
        for message, (head, avg, peak, _time) in zip(sent, self.got):
            want = parsed(message)
            self.assertEqual(head, want[0])
            np.testing.assert_array_equal(avg, want[1])
            np.testing.assert_array_equal(peak, want[2])
        stats = item.stats()
        self.assertEqual((stats["state"], stats["results"], stats["missed"], stats["connects"]),
                         (link.CONNECTED, 5, 0, 1))
        self.assertEqual(stats["bytes"], len(data))
        self.assertEqual(stats["header"].seq, 4)

    def test_arrival_times_are_finer_than_the_windows_tick(self):
        """Windows의 time.monotonic()은 15.6 ms 눈금이라 50 ms 간격을 재기에 거칠다(Python 3.12)."""
        self.connect()
        self.jetson.accept()
        for seq in range(20):
            self.jetson.send(result(seq=seq))
            self.wait_results(seq + 1)           # 앞의 것을 받은 뒤에 보낸다. 붙어 오면 시각이 같은 것이 맞다
        self.assertEqual(len({message[3] for message in self.got}), 20)

    def test_reconnects_and_counts_missed_results(self):
        item = self.connect(retry_s=0.3)
        self.jetson.accept()
        self.jetson.send(result(seq=0) + result(seq=1))
        self.wait_results(2)
        closed = time.monotonic()
        self.jetson.hang_up()
        self.jetson.accept()
        self.assertGreaterEqual(time.monotonic() - closed, 0.25)     # 바로 다시 붙지 않고 쉰다
        wait_for(lambda: item.stats()["state"] == link.CONNECTED, what="다시 접속")
        self.assertEqual((item.stats()["header"], item.stats()["result"]), (None, None))   # 앞 접속의 머리는 지금이 아니다
        self.jetson.send(result(seq=9))
        self.wait_results(3)
        stats = item.stats()
        self.assertEqual((stats["results"], stats["missed"], stats["connects"]), (3, 7, 2))

    def test_last_result_is_kept_apart_from_status(self):
        item = self.connect()
        self.jetson.accept()
        self.jetson.send(result(seq=7) + status(seq=8, state=2))
        self.wait_results(2)
        stats = item.stats()
        self.assertEqual((stats["header"].state, stats["header"].n_traces), (2, 0))
        self.assertEqual((stats["result"].seq, stats["result"].lateness_us), (7, 12300))

    def test_reason_is_shown_while_disconnected(self):
        item = self.connect(retry_s=5.0)
        self.jetson.accept()
        self.jetson.hang_up()
        wait_for(lambda: item.stats()["state"] == link.LOST, what="끊김")
        self.assertIn("젯슨이 연결을 닫음", item.stats()["detail"])

    def test_cut_message_is_dropped(self):
        self.connect(retry_s=0.05)
        self.jetson.accept()
        self.jetson.send(result(seq=0) + result(seq=1)[:300])
        self.wait_results(1)
        self.jetson.hang_up()
        self.jetson.accept()
        self.jetson.send(result(seq=2))              # 앞 연결의 조각에 이어 붙으면 형식 오류가 난다
        self.wait_results(2)
        self.assertEqual([message[0].seq for message in self.got], [0, 2])

    def test_format_error_is_shown(self):
        item = self.connect(retry_s=30.0)
        self.jetson.accept()
        self.jetson.send(b"X" * 104)
        wait_for(lambda: item.stats()["state"] == link.LOST, what="끊김")
        self.assertIn("형식 오류", item.stats()["detail"])

    def test_address_that_cannot_be_read(self):
        """주소의 오타는 프로그램의 오류가 아니다."""
        item = link.SpecLink("192.168.55..1", 5300, lambda *message: None, retry_s=30.0)
        self.links.append(item)
        item.start()
        wait_for(lambda: item.stats()["state"] != link.CONNECTING, what="접속 실패")
        self.assertEqual(item.stats()["state"], link.LOST)
        self.assertIn("주소", item.stats()["detail"])

    def test_rates_start_over_after_reconnecting(self):
        item = self.connect(retry_s=0.05)
        self.jetson.accept()
        for k in range(3):
            self.jetson.send(result(seq=k, samples_in=128000 * k))
            time.sleep(0.02)
        wait_for(lambda: item.stats()["results_per_s"], what="초당 값")
        self.jetson.hang_up()
        self.jetson.accept()
        self.jetson.send(result(seq=3, samples_in=128000 * 3))
        wait_for(lambda: item.stats()["results"] == 4, what="다시 접속한 뒤의 결과")
        self.assertIsNone(item.stats()["results_per_s"])     # 끊겨 있던 시간이 초당 값에 들지 않는다

    def test_format_error_reconnects(self):
        item = self.connect(retry_s=0.05)
        self.jetson.accept()
        self.jetson.send(result(seq=0))
        self.wait_results(1)
        self.jetson.send(b"X" * 104)
        self.assertEqual(self.jetson.sock.recv(1), b"")      # 다음 메시지의 경계를 모르므로 PC가 끊는다
        self.jetson.hang_up()
        self.jetson.accept()
        self.jetson.send(result(seq=1))
        self.wait_results(2)
        stats = item.stats()
        self.assertEqual((stats["format_errors"], stats["connects"], stats["detail"]), (1, 2, ""))

    def test_waits_for_a_sender_that_is_not_up_yet(self):
        port = self.jetson.port
        self.jetson.close()
        item = self.connect(port=port, retry_s=0.1)
        wait_for(lambda: item.stats()["state"] == link.LOST, what="접속 실패")
        self.assertIn("접속 거부", item.stats()["detail"])
        self.assertEqual(item.stats()["connects"], 0)
        self.jetson = fakes.FakeJetson(port)
        self.jetson.accept()
        self.jetson.send(result())
        self.wait_results(1)

    def test_silence_is_a_broken_link(self):
        item = self.connect(silent_s=0.4, retry_s=5.0)
        self.jetson.accept()
        began = time.monotonic()
        self.jetson.send(status())
        wait_for(lambda: item.stats()["state"] == link.LOST, what="아무것도 오지 않아 끊음")
        self.assertGreater(time.monotonic() - began, 0.35)
        self.assertIn("아무것도 오지 않음", item.stats()["detail"])

    def test_status_every_second_keeps_the_link(self):
        item = self.connect(silent_s=1.0)
        self.jetson.accept()
        for _ in range(6):
            self.jetson.send(status())
            time.sleep(0.25)
        self.assertEqual((item.stats()["state"], item.stats()["connects"]), (link.CONNECTED, 1))

    def test_stop_closes_and_does_not_come_back(self):
        item = self.connect(retry_s=0.05)
        self.jetson.accept()
        self.jetson.send(result())
        self.wait_results(1)
        self.assertTrue(item.running())
        self.assertTrue(item.stop())
        self.assertFalse(item.running())
        self.assertEqual((item.stats()["state"], item.stats()["detail"]), (link.IDLE, ""))
        self.assertEqual(self.jetson.sock.recv(1), b"")   # PC는 아무것도 보내지 않고 닫기만 했다
        self.jetson.listener.settimeout(0.4)
        with self.assertRaises(socket.timeout):
            self.jetson.accept()

    def test_stop_does_not_wait_for_the_retry(self):
        item = self.connect(retry_s=30.0)
        self.jetson.accept()
        self.jetson.hang_up()
        wait_for(lambda: item.stats()["state"] == link.LOST, what="끊김")
        began = time.monotonic()
        self.assertTrue(item.stop())
        self.assertLess(time.monotonic() - began, 1.0)

    def test_error_in_the_receiver_is_shown(self):
        def broken(*_message):
            raise ZeroDivisionError("시험")

        with contextlib.redirect_stderr(io.StringIO()) as err:
            item = self.connect(on_message=broken)
            self.jetson.accept()
            self.jetson.send(result())
            wait_for(lambda: not item.running(), what="스레드가 끝남")
        self.assertEqual(item.stats()["state"], link.FAILED)
        self.assertIn("ZeroDivisionError", item.stats()["detail"])
        self.assertIn("Traceback", err.getvalue())


if __name__ == "__main__":
    unittest.main()
