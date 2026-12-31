"""명령줄(__main__.py)의 시험: 옵션, 창 없는 실행의 요약, 끝나는 값."""
import contextlib
import io
import json
import threading
import time
import unittest
import unittest.mock

import fakes
from fakes import lines, result, status
from specui import __main__ as cli
from specui import link
import specframe


def stream(k, samples=1280):
    """끊기지 않고 온 k번째 결과의 누적 값과 자리. 결과마다 samples개씩 더 받는다."""
    total, before = samples * (k + 1), (samples * k - 64) // 32 + 1 if k else 0
    done = (total - 64) // 32 + 1
    return dict(samples_in=total, frames_done=done, frames=done - before, first_sample=before * 32)


def run(*argv):
    """main()을 돌린다. -> (끝나는 값, 출력, SPECUI 요약)"""
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = cli.main(list(argv))
    text = out.getvalue()
    return code, text, json.loads(text.split("SPECUI ", 1)[1].splitlines()[0])


class ExitTest(unittest.TestCase):
    def test_error_while_drawing(self):
        """창에서 그리다 난 오류도 끝나는 값으로 알린다. run_specui.cmd는 이것을 보고 콘솔을 닫지 않는다."""
        ended = {"results": 5, "link": link.IDLE}
        with unittest.mock.patch("specui.window.run", return_value=dict(ended)):
            self.assertEqual(run()[0], 0)
        with unittest.mock.patch("specui.window.run", return_value=dict(ended, failure="ValueError: x")):
            self.assertEqual(run()[0], 1)


class OptionTest(unittest.TestCase):
    def test_defaults(self):
        args = cli.parse_args([])
        self.assertEqual((args.host, args.port, args.no_gui, args.start, args.duration),
                         ("192.168.55.1", 5300, False, False, 0.0))

    def test_bad_values(self):
        for argv in (["--port", "0"], ["--port", "65536"], ["--duration", "-1"], ["--host", ""]):
            with self.subTest(argv=argv), contextlib.redirect_stderr(io.StringIO()), \
                    self.assertRaises(SystemExit) as caught:
                cli.parse_args(argv)
            self.assertEqual(caught.exception.code, 2)


class RecordTest(unittest.TestCase):
    def test_counts_only_inside_the_window(self):
        """첫 결과부터 정한 시간 안에 온 것만 센다. 첫 결과는 시작점이라 세지 않는다."""
        record = cli.Record(1.0)
        for seq, now in enumerate((100.0, 100.5, 101.0, 101.2, 101.4)):
            record.add(*fakes.parsed(result(seq=seq, samples_in=64 * (seq + 1), frames_done=2 * seq + 1)), now)
        summary = record.summary(101.5)
        self.assertEqual((summary["results_per_s"], summary["bytes_per_s"]), (2.0, 2.0 * len(result())))
        self.assertEqual(summary["samples_in"], 192)
        self.assertEqual(summary["interval_ms"], {"median": 500.0, "p95": 500.0, "max": 500.0})

    def feed(self, record, count, **changes):
        for k in range(count):
            record.add(*fakes.parsed(result(seq=k, **dict(stream(k), **changes))), 100.0 + 0.05 * k)

    def test_ended_early_uses_the_time_it_really_measured(self):
        """20초를 재려다 10초에 끝내면 20이 아니라 10으로 나눈다."""
        record = cli.Record(20.0)
        self.feed(record, 201)
        summary = record.summary(110.0)
        self.assertEqual((summary["window_s"], summary["results_per_s"]), (10.0, 20.0))

    def test_frame_count_is_judged_only_without_a_gap(self):
        """신호가 끊긴 적이 있으면 받은 샘플 수로 프레임 수를 셈할 수 없다. 틀렸다고 하지 않고 모른다고 한다."""
        record = cli.Record(0.0)
        self.feed(record, 5)
        self.assertIs(record.summary(101.0)["frames_match"], True)
        # 보드와 다시 접속해 샘플 번호가 0부터 다시 시작함(누적 값은 이어짐)
        again = dict(stream(9), first_sample=0, frames=39, frames_done=39 + 199)
        record.add(*fakes.parsed(result(seq=5, **again)), 101.0)
        self.assertIsNone(record.summary(102.0)["frames_match"])
        # 샘플을 잃어 번호가 받은 수보다 앞서감
        record = cli.Record(0.0)
        values = stream(3)
        record.add(*fakes.parsed(result(seq=3, **dict(values, first_sample=values["first_sample"] + 4096))), 100.0)
        self.assertIsNone(record.summary(101.0)["frames_match"])
        # 계산이 밀려 버린 샘플은 번호가 어긋나지 않아도 프레임 수가 모자란다
        for name in ("samples_dropped", "samples_lost"):
            record = cli.Record(0.0)
            self.feed(record, 5, **{name: 64})
            self.assertIsNone(record.summary(101.0)["frames_match"])

    def test_one_frame_missing_inside_a_result(self):
        """끊긴 자리가 없는데 한 결과의 프레임이 하나 모자라면 "셈할 수 없음"이 아니라 틀린 것이다."""
        for changes in ({}, {"flags": specframe.FLAG_AFTER_GAP}):
            record = cli.Record(0.0)
            for k in range(6):
                values = stream(k)
                values["frames"] -= k == 3
                values["frames_done"] -= k >= 3
                if k == 3:
                    values.update(changes)
                record.add(*fakes.parsed(result(seq=k, **values)), 100.0 + 0.05 * k)
            self.assertIs(record.summary(101.0)["frames_match"], None if changes else False)

    def test_without_a_limit_the_window_ends_now(self):
        record = cli.Record(0.0)
        for seq in range(5):
            record.add(*fakes.parsed(result(seq=seq)), 100.0 + seq)
        self.assertFalse(record.over(10.0 ** 6))
        self.assertEqual(record.summary(108.0)["results_per_s"], 0.5)


class HeadlessTest(unittest.TestCase):
    def serve(self, script):
        """가짜 젯슨을 띄우고 접속이 오면 script(젯슨)를 다른 스레드에서 돌린다. -> 옵션 목록"""
        jetson = fakes.FakeJetson()

        def work():
            jetson.accept()
            with contextlib.suppress(OSError):        # 받는 쪽이 먼저 끝나면 보내기가 실패한다
                script(jetson)
        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        self.addCleanup(jetson.close)
        self.addCleanup(thread.join, 5.0)
        return ["--no-gui", "--host", fakes.LOOPBACK, "--port", str(jetson.port)]

    def test_summary(self):
        def script(jetson):
            jetson.send(status(state=0))
            begin = time.monotonic()
            for k in range(60):                       # 25 ms마다 하나. 세 장은 순번을 건너뛴다
                time.sleep(max(0.0, begin + 0.025 * k - time.monotonic()))
                avg, peak = lines(tone=36, level=-10.0)
                jetson.send(result(avg, peak, seq=k + (3 if k >= 20 else 0), lateness_us=1000 * (k + 1), **stream(k)))
        code, text, summary = run(*self.serve(script), "--duration", "1.2")
        self.assertEqual(code, 0)
        self.assertAlmostEqual(summary["results_per_s"], 40.0, delta=5.0)
        self.assertAlmostEqual(summary["bytes_per_s"], summary["results_per_s"] * len(result()), delta=1.0)
        self.assertEqual(summary["window_s"], 1.2)
        self.assertEqual((summary["missed"], summary["connects"], summary["format_errors"]), (3, 1, 0))
        self.assertEqual((summary["fc_hz"], summary["fs_hz"], summary["nfft"], summary["hop"], summary["device"]),
                         (2437000000, 2560000, 64, 32, "CPU"))
        self.assertEqual(summary["avg_peak"], {"offset_hz": 160000.0, "level_dbfs": -11.76})
        self.assertEqual(summary["max_peak"], {"offset_hz": 160000.0, "level_dbfs": -5.0})
        self.assertIs(summary["frames_match"], True)
        self.assertAlmostEqual(summary["interval_ms"]["median"], 25.0, delta=8.0)
        self.assertGreater(summary["lateness_ms"]["max"], summary["lateness_ms"]["median"])
        self.assertIn("수신 중", text)                 # 1초마다의 상태 줄

    def test_wrong_frame_count_is_reported(self):
        def script(jetson):
            for k in range(40):
                values = stream(k)
                values["frames_done"] -= k == 5       # 한 장이라도 어긋나면 알린다
                jetson.send(result(seq=k, **values))
                time.sleep(0.01)
        self.assertIs(run(*self.serve(script), "--duration", "0.3")[2]["frames_match"], False)

    def test_no_result_at_all(self):
        def script(jetson):
            for _ in range(20):
                jetson.send(status(state=0))
                time.sleep(0.1)
        code, _text, summary = run(*self.serve(script), "--duration", "1.0")
        self.assertEqual((code, summary["results"]), (3, 0))
        self.assertIn("보드에 접속 중", summary["state"])

    def test_error_inside_the_receiver_is_not_a_success(self):
        def broken(_self, *message):
            broken.calls += 1
            if broken.calls == 2:
                raise ZeroDivisionError("시험")
        broken.calls = 0

        def script(jetson):
            for seq in range(20):
                jetson.send(result(seq=seq))
                time.sleep(0.02)
        with unittest.mock.patch.object(cli.Record, "add", broken), contextlib.redirect_stderr(io.StringIO()):
            code, _text, summary = run(*self.serve(script), "--duration", "5")
        self.assertEqual(code, 1)
        self.assertIn("ZeroDivisionError", summary["state"])
        self.assertLess(summary["elapsed_s"], 4.0)          # 정한 시간까지 기다리지 않고 끝낸다

    def test_nobody_there(self):
        jetson = fakes.FakeJetson()
        port = jetson.port
        jetson.close()
        code, _text, summary = run("--no-gui", "--host", fakes.LOOPBACK, "--port", str(port), "--duration", "3.5")
        self.assertEqual((code, summary["results"], summary["connects"]), (3, 0, 0))
        self.assertIn("접속 거부", summary["state"])


if __name__ == "__main__":
    unittest.main()
