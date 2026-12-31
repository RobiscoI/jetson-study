"""ref_server.py --compute gpu의 시험. 모의 보드 -> ref_server -> PC(이 시험)를 한 기기 안에서 잇는다.

모의 보드와 PC는 sw/shared/spec/tests/test_ref_server.py의 것을 쓴다. 라이브러리가 없는 PC에서는 GPU 자리에 numpy
흉내(test_gpuframes.FakeGpu)를 넣는다. 흉내로 통과한 것은 GPU에서 됨이 아니다. 입력은 모두 합성이다.
"""
import io
import os
import subprocess
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = os.path.join(HERE, "..", "..", "..", "shared", "spec")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(SPEC, "tests"))
import test_ref_server as common  # noqa: E402
from test_gpuframes import backend, signal  # noqa: E402
import gpuframes  # noqa: E402
import ref_server  # noqa: E402
import specframe  # noqa: E402

SMALL = ("--nfft", "1024", "--overlap", "50", "--period-ms", "2")      # 2.56 MS/s에서 5,120샘플마다 결과 하나


class Case(common.Case):
    def setUp(self):
        real, gpuframes.DEFAULT_BACKEND = gpuframes.DEFAULT_BACKEND, backend()
        self.addCleanup(setattr, gpuframes, "DEFAULT_BACKEND", real)


class TestSameAsCpu(Case):
    def run_server(self, compute, sessions, num_ch=1, options=()):
        board = self.board(common.ScriptedBoard(sessions, num_ch=num_ch))
        server = self.server(board.port, "--compute", compute, *(SMALL + tuple(options)), RETRY_S=0.1)
        pc = self.pc(server)
        board.go.set()
        total = sum(len(iq) // num_ch for blocks in sessions for _first, iq in blocks)
        common.wait_for(lambda: server.receiver.samples_in == total, "모두 받음")
        server.stop()
        got = pc.rest()
        server.join(10.0)
        self.assertEqual(server.exit_code, 0)
        if compute == "gpu":                                 # 끝낼 때 GPU의 자원을 놓았다
            with self.assertRaises(gpuframes.SpecGpuError):
                server.frames.push(signal(10), 0)
        return got, server.summary()

    def compare(self, *args, **options):
        """같은 DATA를 두 계산에 넣는다. 보내는 때의 값(시각, 늦음, 상태)과 계산 장치 표시를 뺀 나머지는 같아야 한다."""
        (want, want_sum), (got, got_sum) = [self.run_server(c, *args, **options) for c in ("cpu", "gpu")]
        self.assertGreater(len(want), 3)
        self.assertEqual(len(got), len(want))
        for (a, a_avg, a_peak), (b, b_avg, b_peak) in zip(want, got):
            self.assertEqual((a.flags & specframe.FLAG_GPU, b.flags & specframe.FLAG_GPU), (0, specframe.FLAG_GPU))
            a, b = [h._replace(t_send_ns=0, lateness_us=0, state=0, flags=h.flags & specframe.FLAG_AFTER_GAP) for h in (a, b)]
            self.assertEqual(b, a)
            for x, y in ((a_avg, b_avg), (a_peak, b_peak)):
                self.assertLessEqual(float(np.max(np.abs(x - y))), 0.01)
        for name in ("samples_in", "samples_lost", "samples_dropped", "samples_unused", "frames_done", "results"):
            self.assertEqual(got_sum[name], want_sum[name], name)
        self.assertEqual((want_sum["compute"], got_sum["compute"]), ("cpu", "gpu"))
        return want

    def test_missing_samples_and_reconnect(self):
        """쪼갠 DATA, 빠진 샘플, 끊겼다 다시 이어진 접속."""
        iq = signal(60000)
        first = [(0, iq[:7000]), (7000, iq[7000:7300]), (7300, iq[7300:20000]), (23000, iq[23000:36000])]
        second = [(0, iq[:9999]), (9999, iq[9999:40000])]
        got = self.compare([first, second])
        self.assertEqual(sum(1 for h, _a, _p in got if h.flags & specframe.FLAG_AFTER_GAP), 2)
        self.assertEqual(got[-1][0].samples_lost, 3000)

    def test_second_channel(self):
        both = np.empty((40000, 2), np.int16)
        both[0::2], both[1::2] = signal(20000, 1), signal(20000, 2)
        self.compare([[(0, both)]], num_ch=2, options=("--ch-mask", "3", "--channel", "2"))


class TestGpuTrouble(Case):
    def test_gpu_error_stops_the_board(self):
        """계산하다 GPU 오류가 나면 보드에 STOP을 보내고 1로 끝낸다. 틀린 결과를 이어 보내지 않는다."""
        board = self.board(common.ScriptedBoard([[(0, signal(10000))]]))
        server = self.server(board.port, "--compute", "gpu", *SMALL, POLL_S=0.5)       # STOP이 0.5초쯤 늦게 나간다

        def broken_push(_iq, _first_sample):
            raise gpuframes.SpecGpuError(1002, "시험용 오류")
        server.frames.push = broken_push
        stderr, sys.stderr = sys.stderr, io.StringIO()       # 스레드가 죽으며 내는 Traceback
        try:
            board.go.set()
            server.join(10.0)
        finally:
            trace, sys.stderr = sys.stderr.getvalue(), stderr
        self.assertFalse(server.running())
        self.assertIn("시험용 오류", trace)
        self.assertTrue(board.got_stop.is_set())             # join이 STOP을 보낼 때까지 기다린다
        self.assertEqual((server.exit_code, server.results), (1, 0))

    def test_no_library(self):
        """라이브러리가 없으면 포트를 열지 않고 까닭을 한 줄로 적은 뒤 1로 끝낸다."""
        process = subprocess.Popen(
            [sys.executable, os.path.join(SPEC, "ref_server.py"), "--compute", "gpu", "--pc-port", "0", "--duration", "5"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            env=dict(os.environ, SPECGPU_LIB=os.path.join(HERE, "없는-파일.so"), PYTHONIOENCODING="utf-8"))
        out, err = [text.decode("utf-8") for text in process.communicate(timeout=20.0)]
        self.assertEqual((process.returncode, out), (1, ""))
        self.assertTrue(err.startswith("SPEC_GPU_FAILED "), err)
        self.assertEqual(len(err.splitlines()), 1, err)


if __name__ == "__main__":
    unittest.main()
