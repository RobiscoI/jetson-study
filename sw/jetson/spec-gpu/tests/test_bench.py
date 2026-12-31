"""속도 재는 프로그램 둘(specgpu_bench, bench_cpu.py)의 시험. 재는 값이 아니라 셈과 보고가 맞는지를 본다.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/spec-gpu/tests -v

specgpu_bench의 시험은 빌드한 뒤 Orin에서만 돈다. bench_cpu.py의 시험은 PC에서도 돈다.
"""
import json
import os
import platform
import subprocess
import sys
import tempfile
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from compare import tone  # noqa: E402

BENCH = [os.environ.get("SPECGPU_BENCH") or os.path.join(HERE, "..", "build", "specgpu_bench")]
BENCH_CPU = [sys.executable, os.path.join(HERE, "..", "python", "bench_cpu.py")]
SMALL = ["--nfft", "1024", "--overlap", "50", "--fs", "2560000", "--block-bytes", "65536", "--blocks", "40", "--skip", "5"]


class Cases(object):
    """두 프로그램에 똑같이 돌리는 시험. 아래 두 클래스가 command를 정한다."""
    command = None

    def call(self, arguments):
        env = dict(os.environ, PYTHONIOENCODING="utf-8")             # Windows의 기본은 UTF-8이 아니다
        process = subprocess.Popen(self.command + arguments, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        out, err = process.communicate(timeout=60)
        return process.returncode, out.decode("utf-8"), err.decode("utf-8")

    def run_ok(self, arguments):
        code, out, err = self.call(arguments)
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.count("\n"), 1, "JSON 한 줄이어야 한다")
        return json.loads(out)

    def test_arithmetic(self):
        """블록 64 KiB = 16,384샘플 = 2.56 MS/s에서 6.4 ms. 비율 = 걸린 시간 / 6.4 ms. 앞 5개는 빼고 40개를 잰다."""
        got = self.run_ok(SMALL)
        self.assertEqual((got["nfft"], got["overlap"], got["fs_hz"], got["block_bytes"], got["block_samples"]),
                         (1024, 50, 2560000, 65536, 16384))
        self.assertAlmostEqual(got["block_ms"], 6.4)
        self.assertEqual((got["blocks"], got["skipped"], got["push_us"]["count"], got["block_us"]["count"]), (40, 5, 40, 40))
        self.assertEqual(got["samples_in"], 45 * 16384)
        self.assertEqual(got["frames_done"], (45 * 16384 - 1024) // 512 + 1)
        self.assertEqual((got["frames_expected"], got["samples_unused"]), (got["frames_done"], 0))
        for name in ("push_us", "take_us", "block_us", "ratio"):
            stats = got[name]
            self.assertTrue(0 < stats["median"] <= stats["p95"] <= stats["max"], (name, stats))
        for name in ("median", "p95", "max"):
            self.assertAlmostEqual(got["ratio"][name], got["block_us"][name] / 6400.0, delta=2e-4 + 1e-3 * got["ratio"][name])

    def test_takes_once_per_period(self):
        """50 ms = 128,000샘플 = 블록 7.8개 -> 8블록마다 꺼낸다. 주기는 재는 첫 블록부터 센다: 40블록이면 5번, 7블록이면 0번."""
        got = self.run_ok(SMALL)
        self.assertEqual((got["period_ms"], got["take_us"]["count"], got["ratio_with_take"]["count"]), (50, 5, 5))
        self.assertEqual(self.run_ok(SMALL + ["--period-ms", "6.4"])["take_us"]["count"], 40)      # 블록마다. 뺀 5번은 세지 않음
        got = self.run_ok(SMALL + ["--blocks", "7"])
        self.assertEqual(got["take_us"], {"count": 0, "median": None, "p95": None, "max": None})
        self.assertEqual(got["ratio_with_take"], got["take_us"])
        self.assertAlmostEqual(got["peak_dbfs"], -6.02, delta=0.05)              # 끝난 뒤 남은 것을 꺼내 보고한다

    def test_total_ratio(self):
        """ratio_total = 걸린 시간의 합 / 샘플이 들어오는 시간의 합 = 비율의 평균. 값이 둘이면 평균과 중앙값이 같다."""
        got = self.run_ok(SMALL + ["--skip", "0", "--blocks", "2"])
        self.assertAlmostEqual(got["ratio_total"], got["ratio"]["median"], delta=2e-5)
        got = self.run_ok(SMALL + ["--period-ms", "6.4"])
        self.assertEqual(got["ratio_with_take"], got["ratio"])                   # 블록마다 꺼내면 같은 것을 센 것

    def test_skipped_blocks_are_reported(self):
        """뺀 블록도 가장 오래 걸린 시간은 알린다(처음 한 번의 준비가 얼마나 긴가). 뺀 것이 없으면 null."""
        got = self.run_ok(SMALL)
        self.assertGreater(got["skipped_max_us"], got["push_us"]["median"])
        self.assertIsNone(self.run_ok(SMALL + ["--skip", "0"])["skipped_max_us"])

    def test_block_time_includes_the_take(self):
        """블록마다 꺼내면, 블록의 시간 = 넣기 + 꺼내기."""
        got = self.run_ok(SMALL + ["--period-ms", "6.4"])
        self.assertGreater(got["block_us"]["median"], got["push_us"]["median"] + 0.5 * got["take_us"]["median"])
        self.assertLessEqual(got["block_us"]["max"], got["push_us"]["max"] + got["take_us"]["max"] + 1.0)
        self.assertAlmostEqual(got["peak_dbfs"], -6.02, delta=0.05)              # 나머지 없이 끝나도 마지막 결과를 보고한다

    def test_percentiles(self):
        """값이 둘(a <= b)이면 중앙값 m은 그 가운데, 95번째 백분위수는 a + 0.95 (b - a) = b - 0.1 (b - m)."""
        # 맨 처음 블록은 준비 때문에 오래 걸려 두 값이 크게 벌어진다
        stats = self.run_ok(SMALL + ["--skip", "0", "--blocks", "2"])["push_us"]
        self.assertGreater(stats["max"] - stats["median"], 5.0)
        self.assertEqual(stats["count"], 2)
        self.assertAlmostEqual(stats["p95"], stats["max"] - 0.1 * (stats["max"] - stats["median"]), delta=0.15)

    def test_tone_input(self):
        """합성 입력은 +fs/16의 -6.02 dBFS 톤과 잡음. 계산이 맞게 돌고 있음을 결과에서 볼 수 있다."""
        got = self.run_ok(SMALL)
        self.assertEqual(got["input"], "tone")
        self.assertAlmostEqual(got["peak_hz"], 160000.0)
        self.assertAlmostEqual(got["peak_dbfs"], -6.02, delta=0.05)
        got = self.run_ok(SMALL + ["--fs", "12345678"])
        self.assertAlmostEqual(got["peak_hz"], 771604.875, delta=0.01)           # fs / 16. 유효숫자를 줄이지 않는다

    def test_file_input(self):
        """파일(int16 IQ)을 넣으면 그 신호가 나온다. 블록보다 짧은 파일은 되풀이한다."""
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "tone.iq16")
            tone(-1.0 / 8, 512.0, 5120).astype("<i2").tofile(path)
            got = self.run_ok(SMALL + ["--input", path])
            self.assertEqual(got["input"], "tone.iq16")
            self.assertAlmostEqual(got["peak_hz"], -320000.0)
            self.assertAlmostEqual(got["peak_dbfs"], -12.04, delta=0.02)
            with open(path, "wb") as f:
                f.write(b"\x01\x02\x03")
            code, _, err = self.call(SMALL + ["--input", path])                  # 샘플 하나(4바이트)도 안 됨
            self.assertEqual((code, "샘플이 없음" in err, "Traceback" in err), (1, True, False))

    def test_paced(self):
        """--pace: 블록을 실제로 들어오는 간격으로 넣는다. 재는 것은 기다린 시간을 뺀 계산 시간이다."""
        got = self.run_ok(SMALL + ["--pace"])
        self.assertTrue(got["paced"])
        self.assertGreaterEqual(got["elapsed_s"], 44 * 0.0064)
        self.assertLess(got["elapsed_s"], 2.0)
        self.assertLess(got["push_us"]["median"], 6400.0)
        self.assertFalse(self.run_ok(SMALL)["paced"])

    def test_bad_options(self):
        """틀린 옵션은 2, 열지 못한 파일은 1로 끝난다. 표준 출력에는 아무것도 내지 않는다."""
        for want, extra in ((2, ["--nfft", "1000"]), (2, ["--overlap", "30"]), (2, ["--blocks", "0"]), (2, ["--fs", "abc"]),
                            (2, ["--skip", "-1"]), (2, ["--block-bytes", "6"]), (2, ["--period-ms", "0"]), (2, ["--nope"]),
                            (2, ["--blocks"]), (1, ["--input", "/no/such/file.iq16"])):
            code, out, err = self.call(SMALL + extra)
            self.assertEqual((code, out), (want, ""), extra)
            self.assertNotEqual(err, "", extra)
            self.assertNotIn("Traceback", err, extra)


class TestGpuBench(Cases, unittest.TestCase):
    command = BENCH

    def setUp(self):
        if platform.machine() != "aarch64" and not os.path.exists(BENCH[0]):
            self.skipTest("이 PC에는 specgpu_bench가 없음(젯슨에서 빌드한다)")

    def test_input_modes(self):
        self.assertEqual(self.run_ok(SMALL)["input_mode"], "mapped")
        got = self.run_ok(SMALL + ["--copy"])
        self.assertEqual(got["input_mode"], "copy")
        self.assertAlmostEqual(got["peak_dbfs"], -6.02, delta=0.05)
        self.assertRegex(got["program"], r"^specgpu \d+, cuFFT .+, GPU .+$")

    def test_same_keys_as_the_cpu_bench(self):
        """두 프로그램의 보고를 나란히 놓을 수 있다."""
        process = subprocess.Popen(BENCH_CPU + SMALL, stdout=subprocess.PIPE)
        other = json.loads(process.communicate(timeout=60)[0].decode("utf-8"))
        self.assertEqual(sorted(self.run_ok(SMALL)), sorted(other))


class TestCpuBench(Cases, unittest.TestCase):
    command = BENCH_CPU

    def test_program(self):
        got = self.run_ok(SMALL)
        self.assertEqual((got["program"], got["input_mode"]), ("numpy " + np.__version__, "cpu"))


if __name__ == "__main__":
    unittest.main()
