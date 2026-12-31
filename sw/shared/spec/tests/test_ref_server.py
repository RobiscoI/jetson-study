"""시험용 보내는 프로그램(ref_server.py)의 시험. 모의 보드 -> ref_server -> PC(이 시험)를 한 PC 안에서 잇는다.

보통의 경우는 sw/shared/sdrp/fw_board.py(팀 펌웨어를 본뜬 모의 보드)를 상대로 한다. 샘플이 빠지거나, 보드가
끊거나, 블록이 몰려오는 경우는 fw_board.py가 내지 않으므로 정해 준 DATA를 그대로 보내는 ScriptedBoard를 쓴다.
모두 루프백(127.0.0.1)의 빈 포트와 합성 입력이다. 실제 보드에서 확인한 것이 아니다.

실행(저장소 최상위에서):  python -m unittest discover -s sw/shared/spec/tests -v
"""
import collections
import io
import json
import os
import queue
import signal
import socket
import subprocess
import sys
import threading
import time
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_DIR = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, SPEC_DIR)
import ref_server  # noqa: E402
import specframe  # noqa: E402
sys.path.insert(0, os.path.join(SPEC_DIR, "..", "sdrp"))
import fw_board  # noqa: E402
import sdrp  # noqa: E402

LOOPBACK = "127.0.0.1"
CLOSED = (EOFError, ConnectionResetError, ConnectionAbortedError, BrokenPipeError)


def wait_for(condition, what, timeout=8.0):
    deadline = time.time() + timeout
    while not condition():
        if time.time() > deadline:
            raise AssertionError("{:.0f}초 안에 일어나지 않음: {}".format(timeout, what))
        time.sleep(0.005)


def listen(port=0):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if sys.platform != "win32":
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((LOOPBACK, port))
    listener.listen(4)
    return listener


def noise(count, seed=1):
    return np.random.RandomState(seed).randint(-300, 300, (count, 2)).astype(np.int16)


def finish(process):
    """띄운 프로그램이 아직 돌면 끄고 파이프를 닫는다."""
    if process.poll() is None:
        process.kill()
        process.wait()
    process.stdout.close()
    process.stderr.close()


class FwBoard(object):
    """스레드에서 도는 fw_board.py. 2.56 MS/s면 65,536샘플 블록이 25.6 ms마다 나온다."""

    def __init__(self, port=0, **options):
        self.listener = listen(port)
        self.port = self.listener.getsockname()[1]
        self._stop, self._out = threading.Event(), io.StringIO()
        self._thread = threading.Thread(target=fw_board.serve, args=(
            self.listener, fw_board.Options(**options), self._stop, self._out, io.StringIO()))
        self._thread.daemon = True
        self._thread.start()

    def close(self):
        self._stop.set()
        self._thread.join(5.0)
        self.listener.close()

    def summary(self):
        """첫 전송의 요약(FWBOARD 줄)."""
        wait_for(lambda: "FWBOARD " in self._out.getvalue(), "모의 보드의 요약 줄")
        return json.loads(self._out.getvalue().split("FWBOARD ", 1)[1].splitlines()[0])


class ScriptedBoard(object):
    """정해 준 DATA를 그대로 보내는 보드.

    sessions: 접속마다 보낼 [(first_sample, iq), ...]. 사이에 숫자를 넣으면 그 초만큼 쉬고, Event를 넣으면 그것이
    설 때까지 기다린다. 마지막 접속이 아니면 보낸 뒤 접속을 끊고, 마지막 접속은 STOP을 기다려
    ACK(STOP, stop_status)로 답한다(None이면 답하지 않는다).
    None이면 START까지만 답하고, 상대가 끊을 때까지 아무것도 보내지 않는다.
    DATA는 go가 설 때까지 보내지 않는다.
    """

    def __init__(self, sessions, stop_status=sdrp.ST_OK, num_ch=1):
        self.listener = listen()
        self.port = self.listener.getsockname()[1]
        self.go, self.got_stop, self.configs = threading.Event(), threading.Event(), []
        self._sessions, self._stop_status, self._num_ch = sessions, stop_status, num_ch
        self._thread = threading.Thread(target=self._serve)
        self._thread.daemon = True
        self._thread.start()

    def close(self):
        self.go.set()
        self.listener.close()

    def _serve(self):
        try:
            for index, blocks in enumerate(self._sessions):
                conn = self.listener.accept()[0]
                with conn:
                    self._session(conn, blocks, last=index == len(self._sessions) - 1)
        except (OSError, EOFError):
            pass                          # 시험이 끝나 소켓이 닫힘

    def _session(self, conn, blocks, last):
        for seq, want in enumerate((sdrp.T_CONFIG, sdrp.T_START)):
            msg_type, _seq, payload = sdrp.recv_msg(conn, 64)
            if want == sdrp.T_CONFIG:
                self.configs.append(sdrp.unpack_config(payload))
            conn.sendall(sdrp.pack_msg(sdrp.T_ACK, seq, sdrp.pack_ack(msg_type, sdrp.ST_OK)))
        if blocks is None:
            conn.recv(1)
            return
        self.go.wait(10.0)
        seq = 2
        for block in blocks:
            if isinstance(block, float):
                time.sleep(block)
                continue
            if isinstance(block, threading.Event):
                block.wait(10.0)
                continue
            first_sample, iq = block
            conn.sendall(sdrp.pack_msg(sdrp.T_DATA, seq, sdrp.pack_data(
                first_sample, self._num_ch, len(iq) // self._num_ch, iq.tobytes())))
            seq += 1
        if last and sdrp.recv_msg(conn, 64)[0] == sdrp.T_STOP:
            self.got_stop.set()
            if self._stop_status is not None:
                conn.sendall(sdrp.pack_msg(sdrp.T_ACK, seq, sdrp.pack_ack(sdrp.T_STOP, self._stop_status)))
            else:
                conn.recv(1)              # 상대가 끊을 때까지 잡고 있는다


class Pc(object):
    """결과를 받는 PC."""

    def __init__(self, port, rcvbuf=0):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if rcvbuf:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, rcvbuf)
        self.sock.settimeout(5.0)
        self.sock.connect((LOOPBACK, port))
        self._parser, self._ready = specframe.Parser(), collections.deque()

    def close(self):
        self.sock.close()

    def message(self):
        while not self._ready:
            data = self.sock.recv(1 << 16)
            if not data:
                raise EOFError("서버가 접속을 닫음")
            self._ready.extend(self._parser.feed(data))
        return self._ready.popleft()

    def results(self, count):
        """상태만 든 메시지를 건너뛰고 결과 count개. -> [(Header, avg, peak), ...]"""
        got = []
        while len(got) < count:
            message = self.message()
            if message[0].n_traces:
                got.append(message)
        return got

    def rest(self):
        """서버가 닫을 때까지 온 결과 전부."""
        got = []
        try:
            while True:
                got += self.results(1)
        except CLOSED:
            return got


class Case(unittest.TestCase):
    def board(self, board):
        self.addCleanup(board.close)
        return board

    def server(self, board_port, *options, **times):
        """times: 기다리는 시간(BoardReceiver의 상수)을 시험에 맞게 줄인 값."""
        args = ref_server.parse_args(["--board-port", str(board_port), "--pc-port", "0"] + list(options))
        server = ref_server.SpectrumServer(args, err=io.StringIO())
        for name, value in times.items():
            self.assertTrue(hasattr(server.receiver, name), name)
            setattr(server.receiver, name, value)
        server.start()
        self.addCleanup(server.join, 10.0)
        self.addCleanup(server.stop)
        return server

    def pc(self, server, **options):
        """접속하고, 서버가 그 접속을 받을 때까지 기다린다."""
        before = server.link.accepted
        pc = Pc(server.port, **options)
        self.addCleanup(pc.close)
        wait_for(lambda: server.link.accepted > before, "서버가 PC의 접속을 받음")
        return pc


class TestStreaming(Case):
    def test_results_from_the_board(self):
        """2.56 MS/s, 4096점, 50%, 50 ms: 결과마다 128,000샘플이 들고, 받은 샘플로 셈한 프레임을 모두 계산한다."""
        server = self.server(self.board(FwBoard()).port, "--fc", "2437000000", "--fs", "2560000", "--nfft", "4096",
                             "--overlap", "50", "--period-ms", "50")
        got = self.pc(server).results(12)
        for header, avg, peak in got:
            self.assertEqual((header.fc_hz, header.fs_hz, header.nfft, header.hop), (2437000000, 2560000, 4096, 2048))
            self.assertEqual((header.state, header.channel, header.flags, header.full_scale), (1, 0, 0, 2048.0))
            self.assertEqual(header.samples_in % 128000, 0)
            self.assertEqual(header.frames_done, (header.samples_in - 4096) // 2048 + 1)
            self.assertEqual(header.first_sample, 2048 * (header.frames_done - header.frames))
            self.assertEqual((header.samples_lost, header.samples_dropped), (0, 0))
            self.assertTrue(0 < header.lateness_us < 1000000, header.lateness_us)
            for line in (avg, peak):      # 모의 보드의 톤: 진폭 1024(-6.02 dBFS), +fs/16 = 가운데에서 256칸 오른쪽
                self.assertEqual(int(np.argmax(line)), 2048 + 256)
                self.assertAlmostEqual(float(line[2304]), -6.02, delta=0.02)
        for (before, _a, _p), (after, _b, _q) in zip(got, got[1:]):
            self.assertEqual(after.seq, before.seq + 1)
            self.assertEqual(after.samples_in, before.samples_in + 128000)
            self.assertEqual(after.frames_done, before.frames_done + after.frames)
        seconds = (got[-1][0].t_send_ns - got[0][0].t_send_ns) / 1e9
        self.assertAlmostEqual(seconds, 11 * 0.05, delta=0.2)

    def test_second_channel(self):
        """두 채널을 받으면 고른 채널 하나만 계산한다. 모의 보드의 RX2는 진폭 512(-12.04 dBFS), -fs/8."""
        server = self.server(self.board(FwBoard()).port, "--ch-mask", "3", "--channel", "2")
        header, avg, _peak = self.pc(server).results(1)[0]
        self.assertEqual(header.channel, 1)
        self.assertEqual(int(np.argmax(avg)), 2048 - 512)
        self.assertAlmostEqual(float(avg[1536]), -12.04, delta=0.02)
        self.assertEqual(header.samples_in % 128000, 0)      # 채널마다의 샘플 수다(두 채널의 합이 아님)


class TestPcSide(Case):
    """PC가 없거나, 느리거나, 바뀌어도 받기와 계산은 멈추지 않는다(FR-10)."""

    def assert_nothing_missed(self, header):
        self.assertEqual((header.samples_lost, header.samples_dropped), (0, 0))
        self.assertEqual(header.frames_done, (header.samples_in - header.nfft) // header.hop + 1)

    def test_pc_goes_away_and_comes_back(self):
        server = self.server(self.board(FwBoard()).port)
        first = self.pc(server)
        before = first.results(3)[-1][0]
        first.close()
        time.sleep(0.6)
        after = self.pc(server).results(1)[0][0]
        missed = after.seq - before.seq - 1
        self.assertGreaterEqual(missed, 8)                   # 0.6초면 12장 안팎. 번호는 그동안에도 나아간다
        self.assertGreaterEqual(after.results_dropped - before.results_dropped, missed - 2)
        self.assertLessEqual(after.results_dropped - before.results_dropped, missed)
        self.assert_nothing_missed(after)

    def test_new_pc_replaces_the_old_one(self):
        server = self.server(self.board(FwBoard()).port)
        old = self.pc(server)
        old.results(1)
        new = self.pc(server)
        self.assert_nothing_missed(new.results(3)[-1][0])
        old.rest()                                           # 닫히지 않으면 5초 뒤 시간 초과로 실패한다

    def test_slow_pc_loses_results_not_samples(self):
        """읽지 않는 PC: 못 보낸 결과는 버리고 센다. 다시 읽으면 메시지의 경계가 맞고 최근 결과가 온다."""
        server = self.server(self.board(FwBoard()).port, "--nfft", "16384", "--overlap", "0", "--period-ms", "20")
        pc = self.pc(server, rcvbuf=65536)                   # 131 KB 결과가 초당 50장: 1초면 6.5 MB
        time.sleep(1.2)
        got = pc.results(20)
        self.assertGreater(got[-1][0].results_dropped, 5)
        jumps = [after[0].seq - before[0].seq for before, after in zip(got, got[1:])]
        self.assertEqual(sum(jump > 1 for jump in jumps), 1, jumps)
        self.assert_nothing_missed(got[-1][0])

    def test_messages_from_the_pc_are_ignored(self):
        """PC는 보기만 한다(가정 A-01). 무엇을 보내도 결과는 이어진다."""
        server = self.server(self.board(FwBoard()).port)
        pc = self.pc(server)
        pc.sock.sendall(b"hello")
        got = pc.results(4)
        self.assertEqual([m[0].seq - got[0][0].seq for m in got], [0, 1, 2, 3])


class Trickle(object):
    """한 번에 limit바이트까지만 받아 주고, 한 번 걸러 "버퍼가 참"이라고 답하는 소켓. 나머지는 진짜 소켓 그대로다."""

    def __init__(self, sock, limit):
        self._sock, self._limit, self._full = sock, limit, True

    def send(self, data):
        self._full = not self._full
        if self._full:
            raise BlockingIOError()
        return self._sock.send(data[:self._limit])

    def __getattr__(self, name):
        return getattr(self._sock, name)


class TestPartialSends(unittest.TestCase):
    """운영체제가 메시지의 앞부분만 받아 주는 경우.

    Linux(젯슨)에서는 흔하지만 Windows의 소켓은 보통 통째로 받아 주어 저절로는 나지 않는다. 그래서 일부러 만든다.
    """

    def setUp(self):
        self.link = ref_server.ResultLink(LOOPBACK, 0, log=lambda text: None)
        self.addCleanup(self.link.close)

    def connect(self):
        before = self.link.accepted
        pc = Pc(self.link.address[1])
        self.addCleanup(pc.close)
        wait_for(lambda: self.link.poll() or self.link.accepted > before, "접속을 받음")
        return pc

    def message(self, seq):
        line = np.full(4096, float(seq))
        fields = dict.fromkeys([name for name in specframe.Header._fields if name != "n_traces"], 0)
        return specframe.pack(line, line, **dict(fields, seq=seq, nfft=4096))

    def test_message_goes_out_in_pieces(self):
        """32,872바이트를 1,000바이트씩 잇는다. 다 나가기 전에 온 메시지는 버리고, 그 뒤의 것은 온전히 간다."""
        pc = self.connect()
        self.link._conn = Trickle(self.link._conn, 1000)
        self.assertTrue(self.link.send(self.message(1)))
        self.assertFalse(self.link.send(self.message(2)))
        for _ in range(40):
            self.link.poll()
        self.assertTrue(self.link.send(self.message(3)))
        for _ in range(40):
            self.link.poll()
        got = pc.results(2)
        self.assertEqual([(header.seq, avg[0], peak[-1]) for header, avg, peak in got], [(1, 1.0, 1.0), (3, 3.0, 3.0)])

    def test_new_pc_starts_at_a_message_boundary(self):
        """앞 PC에 보내다 만 조각이 새 PC로 이어지지 않는다. 새 접속은 늘 머리부터 받는다."""
        self.connect()
        self.link._conn = Trickle(self.link._conn, 1000)
        self.assertTrue(self.link.send(self.message(1)))
        pc = self.connect()
        self.assertTrue(self.link.send(self.message(2)))
        self.assertEqual(pc.results(1)[0][0].seq, 2)


class TestBoardSide(Case):
    SMALL = ("--nfft", "1024", "--overlap", "50", "--period-ms", "2")      # 2.56 MS/s에서 5,120샘플마다 결과 하나

    def test_status_until_the_board_answers(self):
        """보드가 없으면 1초마다 상태(접속 중)만 보내고, 보드가 나타나면 결과를 보낸다."""
        probe = listen()
        port = probe.getsockname()[1]
        probe.close()
        pc = self.pc(self.server(port, CONNECT_S=0.3, RETRY_S=0.1))
        begin = time.time()
        for _ in range(2):
            header, avg, _peak = pc.message()
            self.assertIsNone(avg)
            self.assertEqual((header.state, header.n_traces, header.nfft, header.samples_in), (0, 0, 4096, 0))
        self.assertAlmostEqual(time.time() - begin, 2.0, delta=1.0)
        self.board(FwBoard(port))
        self.assertEqual(pc.results(1)[0][0].state, 1)

    def test_board_disconnects_and_returns(self):
        """보드가 끊기면 남은 샘플까지 계산해 내보내고 '끊김'을 알린다. 다시 이어지면 첫 결과에 표시한다."""
        blocks = [(0, noise(10000)), (10000, noise(10000, seed=2))]
        board = self.board(ScriptedBoard([blocks, blocks]))
        server = self.server(board.port, *self.SMALL, RETRY_S=1.4)
        pc = self.pc(server)
        board.go.set()
        got = [pc.message()[0] for _ in range(8)]            # 첫 접속 3장과 나머지 1장, 상태, 둘째 접속 3장
        self.assertEqual([h.n_traces for h in got], [2, 2, 2, 2, 0, 2, 2, 2])
        self.assertEqual([h.seq for h in got], [0, 1, 2, 3, 4, 4, 5, 6])             # 상태는 번호를 쓰지 않는다
        self.assertEqual(got[4].state, 2)
        self.assertEqual([h.flags for h in got], [0, 0, 0, 0, 0, specframe.FLAG_AFTER_GAP, 0, 0])
        self.assertEqual((got[3].samples_in, got[3].frames_done), (20000, 38))       # (20000 - 1024) / 512 = 37.06
        self.assertEqual((got[5].samples_in, got[5].first_sample), (25120, 0))       # 누적은 이어지고 번호는 0부터
        server.stop()
        last = pc.rest()[-1][0]                              # 둘째 접속의 나머지
        self.assertEqual((last.samples_in, last.frames_done), (40000, 76))

    def test_end_of_stream_is_one_result(self):
        """대기열이 비었다고 본 바로 그때 마지막 블록과 끊김이 함께 와도, 남은 샘플은 결과 하나로 나간다."""
        more = threading.Event()
        board = self.board(ScriptedBoard([[(0, noise(10000)), more, (10000, noise(10000))], None]))
        server = self.server(board.port, *self.SMALL, RETRY_S=30.0)
        get = server.blocks.get

        def late_get(timeout):
            try:
                return get(timeout=timeout)
            except queue.Empty:
                if server.frames.samples_in == 10000:        # 첫 블록까지 계산하고 처음 비었을 때
                    more.set()
                    wait_for(lambda: server.receiver.state == specframe.STATE_LOST, "마지막 블록과 끊김이 옴")
                raise
        server.blocks.get = late_get
        pc = self.pc(server)
        board.go.set()
        got = [m[0] for m in pc.results(4)]
        self.assertEqual([h.samples_in for h in got], [5120, 10240, 15360, 20000])

    def test_end_seen_between_two_checks(self):
        """상태를 살피는 바로 그 사이에 전송이 끝나도 남은 결과를 잃지 않는다."""
        board = self.board(ScriptedBoard([[(0, noise(10000))]]))
        server = self.server(board.port, *self.SMALL)
        running = server.receiver.running

        def late_running():
            if server.frames.samples_in == 10000:            # 다 계산했고 대기열은 비었다. 이때 끝난다
                server.receiver.stop()
                wait_for(lambda: not running(), "받는 스레드가 끝남")
            return running()
        server.receiver.running = late_running
        pc = self.pc(server)
        board.go.set()
        self.assertEqual([m[0].samples_in for m in pc.rest()], [5120, 10000])

    def test_missing_samples(self):
        """first_sample이 건너뛰면 빠진 샘플로 세고, 끊긴 자리를 넘는 프레임을 만들지 않는다."""
        board = self.board(ScriptedBoard([[(0, noise(10000)), (10000, noise(10000)), (23000, noise(10000))]]))
        server = self.server(board.port, *self.SMALL)
        pc = self.pc(server)
        board.go.set()
        wait_for(lambda: server.receiver.samples_in == 30000, "블록 셋을 받음")
        server.stop()
        got = [m[0] for m in pc.rest()]
        self.assertEqual((got[-1].samples_in, got[-1].samples_lost, got[-1].samples_dropped), (30000, 3000, 0))
        self.assertEqual(got[-1].frames_done, 38 + 18)       # 앞 20,000샘플에서 38장, 뒤 10,000샘플에서 18장
        self.assertEqual(sum(h.frames for h in got), 38 + 18)
        self.assertEqual([h.seq for h in got if h.flags & specframe.FLAG_AFTER_GAP], [3])

    def test_lateness_counts_from_the_oldest_block(self):
        """늦음은 결과의 첫 샘플이 든 블록이 도착한 때부터다. 마지막 블록이나 앞 결과의 블록부터가 아니다."""
        board = self.board(ScriptedBoard([[(0, noise(3000)), 0.4, (3000, noise(3000))]]))
        server = self.server(board.port, *self.SMALL)
        pc = self.pc(server)
        board.go.set()
        first = pc.results(1)[0][0]                          # 샘플 0-5119. 첫 블록이 0.4초 기다렸다
        server.stop()
        second = pc.rest()[-1][0]                            # 첫 프레임이 4608에서 시작한다: 둘째 블록(3000-5999)
        self.assertEqual((first.first_sample, second.first_sample), (0, 4608))
        self.assertGreater(first.lateness_us, 300000)
        self.assertLess(second.lateness_us, 300000)

    def test_full_queue_drops_and_counts(self):
        """계산이 밀려 대기열이 차면 새 블록을 버리고 센다. 대기열에 든 블록은 그때까지의 누적 수를 함께 갖는다."""
        board = self.board(ScriptedBoard([[(1000 * k, noise(1000)) for k in range(5)]]))
        blocks = queue.Queue(2)
        receiver = ref_server.BoardReceiver(ref_server.parse_args(["--board-port", str(board.port)]), blocks,
                                            log=lambda text: None)
        receiver.start()
        self.addCleanup(receiver.stop)
        board.go.set()
        wait_for(lambda: receiver.samples_in == 5000, "블록 다섯을 받음")
        self.assertEqual((receiver.samples_dropped, receiver.samples_lost), (3000, 0))
        kept = [blocks.get_nowait() for _ in range(2)]
        self.assertEqual([(b.first_sample, len(b.iq), b.samples_in, b.samples_dropped) for b in kept],
                         [(0, 1000, 1000, 0), (1000, 1000, 2000, 0)])

    def test_overload_is_visible_in_the_results(self):
        """계산이 밀린 동안 온 블록은 버린다. 그 수와 끊김이 뒤의 결과에 보이고, 받은 것 = 계산에 넣은 것 + 버린 것이다."""
        resume = threading.Event()
        blocks = [(65536 * k, noise(65536)) for k in range(11)]
        board = self.board(ScriptedBoard([blocks[:10] + [resume] + blocks[10:]]))
        server = self.server(board.port, "--queue-blocks", "1")
        receiver, push = server.receiver, server.frames.push

        def slow_push(iq, first_sample):                     # 느린 기기: 첫 블록을 계산하는 동안 블록 열이 다 온다
            wait_for(lambda: receiver.samples_in >= 10 * 65536, "블록 열을 받음")
            return push(iq, first_sample)
        server.frames.push = slow_push
        pc = self.pc(server)
        board.go.set()
        wait_for(lambda: server.frames.samples_in + receiver.samples_dropped == 10 * 65536, "밀린 블록을 모두 처리함")
        dropped = receiver.samples_dropped
        self.assertEqual(server.summary()["queue_max"], 1)
        self.assertGreaterEqual(dropped, 8 * 65536)          # 남은 것은 계산하던 하나와 대기열의 하나뿐이다
        resume.set()
        wait_for(lambda: receiver.samples_in == 11 * 65536, "마지막 블록을 받음")
        server.stop()
        headers = [m[0] for m in pc.rest()]
        last = headers[-1]
        self.assertEqual((last.samples_in, last.samples_dropped), (11 * 65536, dropped))
        self.assertEqual(last.samples_lost, 0)               # 보드는 빠뜨리지 않았다. 버린 것은 이쪽이다
        self.assertEqual(server.frames.samples_in, 11 * 65536 - dropped)
        self.assertTrue(any(h.flags & specframe.FLAG_AFTER_GAP for h in headers))

    def test_silent_board(self):
        """접속은 됐는데 아무것도 오지 않으면 상태(수신 중)를 1초마다 보내고, 정해 둔 시간이 지나면 다시 접속한다."""
        board = self.board(ScriptedBoard([None, None]))
        pc = self.pc(self.server(board.port, IDLE_S=1.3, RETRY_S=0.1))
        header = pc.message()[0]
        self.assertEqual((header.state, header.n_traces), (1, 0))
        wait_for(lambda: len(board.configs) == 2, "다시 접속해 CONFIG를 보냄")

    def test_wrong_data_is_not_used(self):
        """요청한 채널 수와 다른 DATA는 계산에 넣지 않고 접속을 끊는다."""
        board = self.board(ScriptedBoard([[(0, noise(2000))]], num_ch=2))
        server = self.server(board.port, RETRY_S=30.0)
        board.go.set()
        wait_for(lambda: server.receiver.state == specframe.STATE_LOST, "접속을 끊음")
        self.assertEqual((server.receiver.samples_in, server.frames.samples_in), (0, 0))


class TestEnding(Case):
    def test_stop_command_reaches_the_board(self):
        """끝낼 때 STOP을 보내고, 받아 둔 블록을 모두 계산한 뒤 끝낸다."""
        board = self.board(FwBoard())
        server = self.server(board.port)
        pc = self.pc(server)
        pc.results(2)
        server.stop()
        last = pc.rest()[-1][0]
        server.join(10.0)
        self.assertEqual(board.summary()["end"], "stop")
        self.assertEqual(server.exit_code, 0)
        summary = server.summary()
        self.assertEqual(last.samples_in, summary["samples_in"])
        self.assertEqual(summary["frames_done"], (summary["samples_in"] - 4096) // 2048 + 1)

    def test_board_that_never_answers_stop(self):
        board = self.board(ScriptedBoard([[(0, noise(5000))]], stop_status=None))
        server = self.server(board.port, STOP_S=0.3)
        board.go.set()
        wait_for(lambda: server.receiver.samples_in == 5000, "블록을 받음")
        server.stop()
        begin = time.time()
        server.join(5.0)
        self.assertLess(time.time() - begin, 2.0)
        self.assertTrue(board.got_stop.is_set())
        self.assertEqual(server.exit_code, 0)

    def test_rejected_config(self):
        """보드가 설정을 거절하면(1 MS/s는 팀 펌웨어의 범위 밖) 되풀이하지 않고 2로 끝낸다."""
        server = self.server(self.board(FwBoard()).port, "--fs", "1000000", "--bw", "1000000")
        server.join(5.0)
        self.assertFalse(server.running())
        self.assertEqual(server.exit_code, 2)

    def test_board_fault(self):
        """보드가 장애로 끝내면(ACK(STOP, -5)) 받은 것까지 계산해 내보내고 4로 끝낸다."""
        server = self.server(self.board(FwBoard(fault_after=5)).port)
        pc = self.pc(server)
        frames = sum(m[0].frames for m in pc.rest())
        server.join(5.0)
        self.assertEqual(server.exit_code, 4)
        self.assertEqual(server.summary()["samples_in"], 5 * 65536)
        self.assertEqual(server.summary()["frames_done"], 159)       # (327680 - 4096) / 2048 = 158
        self.assertLessEqual(frames, 159)

    def test_fault_while_stopping(self):
        """STOP을 보낸 바로 그때 보드에 장애가 났으면(ACK(STOP, -5)) 장애로 끝낸다. 0으로 숨기지 않는다."""
        board = self.board(ScriptedBoard([[(0, noise(5000))]], stop_status=sdrp.ST_EIO))
        server = self.server(board.port)
        board.go.set()
        wait_for(lambda: server.receiver.samples_in == 5000, "블록을 받음")
        server.stop()
        server.join(5.0)
        self.assertEqual(server.exit_code, 4)

    def test_unexpected_error_is_not_a_clean_end(self):
        """받는 스레드가 예상하지 못한 오류로 죽으면 받아 둔 것까지 내보내고 1로 끝낸다."""
        board = self.board(ScriptedBoard([[(0, noise(10000)), (10000, noise(10000))]]))
        server = self.server(board.port, "--nfft", "1024")
        store = server.receiver._store

        def broken_store(payload, expected, now):
            if expected:
                raise ValueError("시험용 오류")
            return store(payload, expected, now)
        server.receiver._store = broken_store
        pc = self.pc(server)
        stderr, sys.stderr = sys.stderr, io.StringIO()       # 스레드가 죽으며 내는 Traceback
        try:
            board.go.set()
            headers = [m[0] for m in pc.rest()]
            server.join(5.0)
        finally:
            trace, sys.stderr = sys.stderr.getvalue(), stderr
        self.assertIn("ValueError", trace)
        self.assertEqual(server.exit_code, 1)
        self.assertEqual([(h.frames, h.state) for h in headers], [(18, specframe.STATE_LOST)])   # (10000 - 1024) / 512 = 17.5

    def test_closed_terminal(self):
        """상태를 적을 곳이 사라져도(SSH가 끊김) 계속 받고, 끝낼 때 STOP을 보낸 뒤 정상으로 끝낸다."""
        class Closed(object):
            def write(self, _text):
                raise OSError(5, "Input/output error")

            def flush(self):
                pass
        board = self.board(FwBoard())
        server = ref_server.SpectrumServer(ref_server.parse_args(["--board-port", str(board.port), "--pc-port", "0"]),
                                           err=Closed())
        server.start()
        self.addCleanup(server.join, 10.0)
        self.addCleanup(server.stop)
        wait_for(lambda: server.receiver.samples_in > 0, "블록을 받음")
        server.stop()
        server.join(10.0)
        self.assertEqual(server.exit_code, 0)
        self.assertEqual(board.summary()["end"], "stop")

    def test_no_samples_at_all(self):
        """한 번도 받지 못하고 끝내면 3."""
        probe = listen()
        port = probe.getsockname()[1]
        probe.close()
        server = self.server(port, CONNECT_S=0.2, RETRY_S=0.1)
        time.sleep(0.2)
        server.stop()
        server.join(5.0)
        self.assertEqual(server.exit_code, 3)


class TestCommandLine(Case):
    def test_run_from_the_command_line(self):
        """명령줄로 띄워 결과를 받고, --duration 뒤에 스스로 끝나며 요약 한 줄을 낸다."""
        board = self.board(FwBoard())
        process = subprocess.Popen(
            [sys.executable, os.path.join(SPEC_DIR, "ref_server.py"), "--board-port", str(board.port),
             "--pc-port", "0", "--duration", "1.5"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.addCleanup(finish, process)
        line = process.stderr.readline().decode("utf-8")
        self.assertTrue(line.startswith("SPEC_LISTEN ip=127.0.0.1 port="), line)
        pc = Pc(int(line.split("port=")[1].split()[0]))
        self.addCleanup(pc.close)
        got = pc.rest()
        out, _err = process.communicate(timeout=10.0)
        self.assertEqual(process.returncode, 0)
        summary = json.loads(out.decode("utf-8").split("SPECREF ", 1)[1])
        self.assertGreater(len(got), 10)
        self.assertEqual(got[-1][0].samples_in, summary["samples_in"])
        self.assertEqual((summary["samples_lost"], summary["samples_dropped"], summary["seq_errors"]), (0, 0, 0))
        self.assertGreaterEqual(summary["elapsed_s"], 1.5)
        self.assertGreater(summary["cpu_s"], 0.0)

    def test_status_lines(self):
        """--status-s를 주면 그 간격마다 지금 상태를 한 줄로 적는다. 주지 않으면 적지 않는다."""
        server = self.server(self.board(FwBoard()).port, "--status-s", "0.5")
        self.pc(server).results(35)                          # 1.75초
        lines = [line for line in server._err.getvalue().splitlines() if line.startswith("SPEC_STATUS ")]
        self.assertTrue(2 <= len(lines) <= 4, lines)
        got = dict(item.split("=", 1) for item in lines[-1].split()[1:])
        self.assertEqual((got["state"], got["pc"], got["lost"], got["dropped"], got["seq_errors"], got["results_dropped"]),
                         ("receiving", "yes", "0", "0", "0", "0"), got)
        self.assertAlmostEqual(float(got["rx_msps"]), 2.56, delta=0.4)       # 블록이 25.6 ms마다 와서 0.5초에 한 개쯤 어긋남
        self.assertAlmostEqual(float(got["frames_per_s"]), 1250, delta=200)
        self.assertAlmostEqual(float(got["results_per_s"]), 20, delta=4.1)
        self.assertTrue(20 < float(got["late_ms_max"]) < 1000, got)
        self.assertRegex(got["queue_max"], r"^[1-9]\d*/64$")
        quiet = self.server(self.board(FwBoard()).port)
        self.pc(quiet).results(5)
        self.assertNotIn("SPEC_STATUS", quiet._err.getvalue())

    @unittest.skipIf(sys.platform == "win32", "Windows에는 이 신호가 없음")
    def test_signals_stop_the_board(self):
        """SIGTERM이나 SIGHUP(SSH가 끊김)에도 STOP을 보내고 요약을 낸 뒤 0으로 끝낸다. nohup으로 띄웠으면 SIGHUP은 무시한다."""
        for number, ignored in ((signal.SIGTERM, False), (signal.SIGHUP, False), (signal.SIGHUP, True)):
            board = self.board(FwBoard())
            process = subprocess.Popen(
                [sys.executable, os.path.join(SPEC_DIR, "ref_server.py"), "--board-port", str(board.port), "--pc-port", "0"],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                preexec_fn=(lambda: signal.signal(signal.SIGHUP, signal.SIG_IGN)) if ignored else None)
            self.addCleanup(finish, process)
            pc = Pc(int(process.stderr.readline().decode("utf-8").split("port=")[1].split()[0]))
            self.addCleanup(pc.close)
            pc.results(2)
            process.send_signal(number)
            if ignored:
                pc.results(20)                               # 1초 넘게 계속 돈다
                process.send_signal(signal.SIGTERM)
            out, _err = process.communicate(timeout=10.0)
            self.assertEqual(process.returncode, 0)
            self.assertIn("SPECREF {", out.decode("utf-8"))
            self.assertEqual(board.summary()["end"], "stop")

    @unittest.skipIf(sys.platform == "win32", "Windows에는 pty가 없음")
    def test_terminal_hangs_up(self):
        """프로그램이 붙어 있던 터미널이 사라지면(ssh -t가 끊김) STOP을 보내고 0으로 끝낸다. 요약을 적을 곳은 없다."""
        import fcntl
        import termios
        board = self.board(FwBoard())
        master, slave = os.openpty()

        def own_terminal():
            os.setsid()
            fcntl.ioctl(0, termios.TIOCSCTTY, 0)
        process = subprocess.Popen(
            [sys.executable, os.path.join(SPEC_DIR, "ref_server.py"), "--board-port", str(board.port), "--pc-port", "0",
             "--status-s", "0.2"], stdin=slave, stdout=slave, stderr=slave, preexec_fn=own_terminal)
        self.addCleanup(lambda: process.poll() is None and process.kill())
        os.close(slave)
        seen = b""
        while b"SPEC_STATUS" not in seen:
            seen += os.read(master, 4096)
        os.close(master)
        self.assertEqual(process.wait(timeout=10.0), 0)
        self.assertEqual(board.summary()["end"], "stop")

    def test_bandwidth_follows_the_sample_rate(self):
        """--bw를 주지 않으면 팀 기준(샘플률 = 1.28 x 대역폭)대로 정한다."""
        self.assertEqual(ref_server.parse_args([]).bw, 2000000)
        self.assertEqual(ref_server.parse_args(["--fs", "5120000"]).bw, 4000000)
        self.assertEqual(ref_server.parse_args(["--fs", "5120000", "--bw", "1000000"]).bw, 1000000)

    def test_bad_options(self):
        for options in (["--channel", "2"], ["--nfft", "1000"], ["--overlap", "30"], ["--period-ms", "0"],
                        ["--full-scale", "0"], ["--queue-blocks", "0"], ["--gain-db", "40000"], ["--compute", "tpu"],
                        ["--status-s", "-1"]):
            with self.assertRaises(SystemExit, msg=options):
                stderr, sys.stderr = sys.stderr, io.StringIO()
                try:
                    ref_server.parse_args(options)
                finally:
                    sys.stderr = stderr


if __name__ == "__main__":
    unittest.main()
