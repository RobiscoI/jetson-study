"""UDP 모드(작업 261205 viewer-udp, 실험 기능)의 수신 스레드 시험 C1–C20. 입력은 모두 합성.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
Python 3.6과 numpy 1.13에서 동작해야 한다. 시험 상대는 udp_board.py(UdpBoard, UdpLink).
"""
import os
import socket
import subprocess
import sys
import threading
import time
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_client import CONFIG, PKT, FakeBoard, Link, free_port, ramp, wait_until  # noqa: E402
from udp_board import UDP_ALT_SOURCE, UdpBoard, UdpLink  # noqa: E402
from iqviewer import client as icd  # noqa: E402
import sdrp  # noqa: E402
import sdrp_udp  # noqa: E402

SDRP_DIR = os.path.dirname(os.path.abspath(sdrp.__file__))


def can_bind(ip):
    """다른 출발지 시험(127.0.0.2)을 할 수 있는가."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.bind((ip, 0))
        return True
    except OSError:
        return False


def blocks(*firsts):
    """first_sample들의 ramp를 이은 것(첫 채널). (n, 2) int16."""
    return np.concatenate([ramp(f, PKT)[:, 0, :] for f in firsts])


class UdpTestBase(unittest.TestCase):
    """시험의 준비와 정리. 시험은 아래 두 클래스에 있다."""

    def setUp(self):
        self.board = None
        self.client = None
        self.states = []

    def tearDown(self):
        if self.client is not None:
            self.client.stop(timeout=10.0)
        if self.board is not None:
            self.board.close()
            self.assertEqual(self.board.failures, [])

    def make_client(self, port, config=None, cls=icd.IcdClient, **kwargs):
        kwargs.setdefault("transport", "udp")
        client = cls("127.0.0.1", port, dict(CONFIG, **(config or {})), on_state=self.states.append, **kwargs)
        client.RECONNECT_S = 0.1     # 시험을 빨리 끝내기 위해
        client.STOP_TIMEOUT_S = 1.0
        return client

    def start(self, script, config=None, board_cls=UdpBoard, prepare=None, **kwargs):
        self.board = board_cls(script)
        self.client = self.make_client(self.board.port, config, **kwargs)
        if prepare is not None:
            prepare(self.client)
        self.client.start()
        return self.client

    def stats(self):
        return self.client.stats()

    def assert_udp_counts_zero(self, stats):
        self.assertEqual((stats["lost_samples"], stats["order_errors"], stats["format_errors"], stats["udp_lost"],
                          stats["udp_late"], stats["udp_skipped"]), (0, 0, 0, 0, 0, 0), stats)


class UdpClientTest(UdpTestBase):
    # ---- C1–C5: 전송 방식 고르기, 정상 경로, 포트 ------------------------------------------

    def test_c01_tcp_sends_no_transport(self):
        """C1: TCP를 고르면 TRANSPORT를 보내지 않고 메시지가 지금과 같다(FR-12, FR-23)."""
        done = threading.Event()

        def script(link, _session):
            link.handshake()
            for k in range(3):
                link.data(k * PKT)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()
            done.set()

        client = self.start(script, board_cls=FakeBoard, transport="tcp")
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 3 * PKT))
        stats = client.stats()
        self.assertEqual((stats["transport_req"], stats["transport"], stats["transport_note"], stats["udp_port"]),
                         ("TCP", "TCP", "", 0))
        self.assertTrue(client.stop())
        self.assertTrue(done.wait(5.0))
        received = self.board.links[0].received
        expected = [(sdrp.T_CONFIG, 0, sdrp.pack_config(**dict(CONFIG))), (sdrp.T_START, 1, sdrp.START.pack(0)),
                    (sdrp.T_STOP, 2, b"")]
        self.assertEqual([(t, s, bytes(p)) for t, s, p in received], expected)
        self.assertEqual((stats["udp_rcvbuf_req"], stats["udp_rcvbuf"]), (0, 0))

    def test_c02_udp_normal(self):
        """C2: CONFIG, TRANSPORT(UDP, 포트), START 순서와 바이트, UDP 수신, 정지(FR-12, FR-13)."""
        n = 12
        done = threading.Event()

        def script(link, _session):
            link.handshake()
            for k in range(n):
                link.udp_data(k, k * PKT)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()
            done.set()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == n * PKT))
        stats = client.stats()
        link = self.board.udp_links[0]
        self.assertEqual((stats["transport_req"], stats["transport"], stats["transport_note"]), ("UDP", "UDP", ""))
        self.assertEqual(stats["udp_port"], link.udp_port)
        self.assertEqual(stats["data_msgs"], n)
        self.assert_udp_counts_zero(stats)
        np.testing.assert_array_equal(client.latest(n * PKT), blocks(*[k * PKT for k in range(n)]))
        self.assertTrue(client.stop())
        self.assertTrue(done.wait(5.0))
        stats = client.stats()
        self.assertEqual((stats["state"], stats["reason"]), (icd.STOPPED, "ACK(STOP) 받음"))
        self.assertEqual(stats["udp_after_stop"], 0)
        received = [(t, s, bytes(p)) for t, s, p in link.received]
        self.assertEqual(received, [
            (sdrp.T_CONFIG, 0, sdrp.pack_config(**dict(CONFIG))),
            (sdrp_udp.T_TRANSPORT, 1, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, link.udp_port)),
            (sdrp.T_START, 2, sdrp.START.pack(0)), (sdrp.T_STOP, 3, b"")])

    def test_c03_datagram_before_ack_start(self):
        """C3: ACK(START)보다 먼저 보낸 데이터그램도 받는다(FR-13, 제안 8.6)."""
        def script(link, _session):
            assert link.recv()[0] == sdrp.T_CONFIG
            link.ack(sdrp.T_CONFIG)
            link.recv_transport()
            assert link.recv()[0] == sdrp.T_START
            link.udp_data(0, 0)                  # ACK(START) 앞
            time.sleep(0.05)
            link.ack(sdrp.T_START)
            link.udp_data(1, PKT)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 2 * PKT))
        self.assert_udp_counts_zero(client.stats())
        np.testing.assert_array_equal(client.latest(2 * PKT), blocks(0, PKT))

    def test_c03b_batch_limit(self):
        """C3 보탬: UDP를 읽을 수 있을 때 한 번에 UDP_BATCH개까지만 꺼낸다(설계 3.1 "수신 반복" 3)."""
        per_drain = []

        class Counting(icd.IcdClient):
            def _drain_udp(self, state):
                before = self.stats()["data_msgs"]
                valid = super(Counting, self)._drain_udp(state)
                per_drain.append(self.stats()["data_msgs"] - before)
                return valid

        def script(link, _session):
            assert link.recv()[0] == sdrp.T_CONFIG
            link.ack(sdrp.T_CONFIG)
            link.recv_transport()
            assert link.recv()[0] == sdrp.T_START
            for k in range(10):                  # 받기 전에 10개가 쌓인다
                link.udp_data(k, k * PKT)
            time.sleep(0.05)
            link.ack(sdrp.T_START)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script, cls=Counting, prepare=lambda c: setattr(c, "UDP_BATCH", 4))
        self.assertTrue(wait_until(lambda: client.stats()["data_msgs"] == 10))
        self.assertEqual(max(per_drain), 4, per_drain)

    def test_c04_reconnect_uses_new_port(self):
        """C4: 다시 접속하면 포트가 바뀌고, 앞 포트로 보낸 데이터그램은 새 스트림에 들어가지 않는다(FR-13, T7)."""
        seen = {}

        def script(link, session):
            link.handshake()
            if session == 1:
                seen["port1"] = link.udp_port
                link.udp_data(0, 0)
                link.udp_data(1, PKT)
                assert wait_until(lambda: self.client.stats()["samples"] == 2 * PKT)
                return                           # 연결을 닫는다: 표시기는 다시 접속한다
            seen["port2"] = link.udp_port
            link.udp_to(seen["port1"], 7, 99 * PKT)   # 앞 스트림의 포트로(받으면 늦게 옴·손실로 셈)
            for k in range(3):
                link.udp_data(k, k * PKT)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["stream_id"] == 2 and client.stats()["stream_samples"] == 3 * PKT))
        time.sleep(0.2)
        stats = client.stats()
        self.assertNotEqual(seen["port1"], seen["port2"])
        self.assertEqual(stats["udp_port"], seen["port2"])
        self.assert_udp_counts_zero(stats)
        self.assertEqual((stats["connects"], stats["unverified_gaps"]), (2, 1))

    def test_c05_same_port_is_not_reused(self):
        """C5: 새 포트가 앞 포트와 같게 나오면 다른 포트를 쓰고 남는 소켓이 없다(FR-13)."""
        made = []

        class SamePort(icd.IcdClient):
            forced = None

            def _new_udp_socket(self, ip):
                if self._udp_port_prev is not None and self.forced is None:
                    self.forced = self._udp_port_prev
                    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
                    sock.bind((ip, self._udp_port_prev))   # 앞 접속과 같은 포트를 일부러 준다
                else:
                    sock = super(SamePort, self)._new_udp_socket(ip)
                made.append(sock)
                return sock

        ports = []

        def script(link, session):
            link.handshake()
            ports.append(link.udp_port)
            link.udp_data(0, 0)
            if session == 1:
                assert wait_until(lambda: self.client.stats()["samples"] == PKT)
                return
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script, cls=SamePort)
        self.assertTrue(wait_until(lambda: client.stats()["stream_id"] == 2 and client.stats()["stream_samples"] == PKT))
        self.assertEqual(client.forced, ports[0])         # 두 번째 접속의 첫 소켓은 앞 포트에 묶였다
        self.assertEqual(len(made), 3)
        self.assertNotEqual(ports[0], ports[1])
        self.assertEqual(made[1].fileno(), -1)           # 같은 포트로 연 것은 닫았다
        self.assertEqual(made[0].fileno(), -1)           # 앞 접속의 소켓도 닫았다
        self.assertTrue(client.stop())
        self.assertEqual([s.fileno() for s in made], [-1, -1, -1])

    # ---- C6–C10: TRANSPORT의 답 --------------------------------------------------------

    def test_c06_enosys_falls_back_to_tcp_and_retries(self):
        """C6: ACK(TRANSPORT, -38) -> TCP로 받고 까닭을 남김. 다음 접속에서 다시 TRANSPORT를 보낸다(FR-14)."""
        def script(link, session):
            link.handshake(transport_status=sdrp.ST_ENOSYS)
            for k in range(2):
                link.data(k * PKT)               # TCP로
            if session == 1:
                assert wait_until(lambda: self.client.stats()["samples"] == 2 * PKT)
                return
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["stream_id"] == 2 and client.stats()["stream_samples"] == 2 * PKT))
        stats = client.stats()
        self.assertEqual((stats["transport"], stats["transport_note"], stats["udp_port"]),
                         ("TCP", "보드가 UDP를 받지 않음(−38)", 0))
        self.assertIsNone(client._udp)                    # UDP 소켓은 닫았다
        self.assertEqual([link.transport["udp_port"] > 0 for link in self.board.udp_links], [True, True])
        self.assertEqual((stats["lost_samples"], stats["format_errors"]), (0, 0))

    def test_c07_transport_rejected(self):
        """C7: -22, -5 -> "설정 거부", 다시 접속하지 않음, START를 보내지 않음(FR-14)."""
        for status, name in ((sdrp.ST_EINVAL, "EINVAL"), (sdrp.ST_EIO, "EIO")):
            with self.subTest(status=status):
                self.states = []

                def script(link, _session, status=status):
                    link.handshake(transport_status=status)
                    link.wait_closed()

                client = self.start(script)
                self.assertTrue(wait_until(lambda: not client.running()))
                stats = client.stats()
                self.assertEqual((stats["state"], stats["reason"]),
                                 (icd.REJECTED, "보드가 TRANSPORT를 거부함: {} ({})".format(name, status)))
                time.sleep(0.3)
                self.assertEqual(self.board.sessions, 1)
                types = [t for t, _s, _p in self.board.udp_links[0].received]
                self.assertEqual(types, [sdrp.T_CONFIG, sdrp_udp.T_TRANSPORT])
                self.assertIsNone(client._udp)
                self.client.stop(timeout=5.0)
                self.board.close()
                self.assertEqual(self.board.failures, [])
                self.client = self.board = None

    def _fallback_after(self, first_session, note):
        def script(link, session):
            if session == 1:
                first_session(link)
                return
            Link.handshake(link)                  # TRANSPORT 없이 CONFIG, START
            link.data(0)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script, prepare=lambda c: setattr(c, "ACK_TIMEOUT_S", 0.5))
        self.assertTrue(wait_until(lambda: client.stats()["stream_id"] == 1 and client.stats()["samples"] == PKT))
        stats = client.stats()
        self.assertEqual((stats["transport"], stats["transport_note"], stats["connects"]), ("TCP", note, 2))
        types = [t for t, _s, _p in self.board.udp_links[1].received]
        self.assertEqual(types, [sdrp.T_CONFIG, sdrp.T_START])
        self.assertIn(icd.DISCONNECTED, self.states)

    def test_c08_no_answer_to_transport(self):
        """C8: TRANSPORT에 답하지 않음 -> 다시 접속해 TRANSPORT 없이 TCP(FR-14, 제안 8.8)."""
        def first(link):
            assert link.recv()[0] == sdrp.T_CONFIG
            link.ack(sdrp.T_CONFIG)
            assert link.recv()[0] == sdrp_udp.T_TRANSPORT
            link.wait_closed()                   # 답하지 않는다

        self._fallback_after(first, "TRANSPORT에 답이 없어 TCP로 다시 접속함")

    def test_c09_close_after_transport(self):
        """C9: TRANSPORT를 받고 연결을 끊음 -> C8과 같다(FR-14)."""
        def first(link):
            assert link.recv()[0] == sdrp.T_CONFIG
            link.ack(sdrp.T_CONFIG)
            assert link.recv()[0] == sdrp_udp.T_TRANSPORT

        self._fallback_after(first, "TRANSPORT 뒤 연결이 끊겨 TCP로 다시 접속함")

    def test_c10_reference_board_sim(self):
        """C10: 참조 모의 보드 board_sim.py(바꾸지 않은 파일)에 UDP로 접속 -> TCP로 받는다(FR-14, T1)."""
        port = free_port()
        proc = subprocess.Popen([sys.executable, os.path.join(SDRP_DIR, "board_sim.py"), "--bind", "127.0.0.1",
                                 "--port", str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(proc.wait, 10)
        self.addCleanup(proc.kill)
        self.client = self.make_client(port)
        self.client.RECONNECT_S = 0.3                    # board_sim이 뜨는 동안 다시 접속한다
        self.client.start()
        self.assertTrue(wait_until(lambda: self.client.stats()["samples"] >= 4 * PKT, timeout=15.0))
        stats = self.client.stats()
        self.assertEqual((stats["transport"], stats["transport_note"]), ("TCP", "보드가 UDP를 받지 않음(−38)"))
        self.assertEqual((stats["lost_samples"], stats["format_errors"]), (0, 0))
        self.assertTrue(self.client.stop())
        self.assertEqual(self.client.stats()["reason"], "ACK(STOP) 받음")

    # ---- C11–C13: 데이터그램 검사와 seq 판정 ------------------------------------------------

    def test_c11_bad_datagrams(self):
        """C11: 잘못된 데이터그램은 하나씩 버리고 형식 오류로 센다. TCP 연결은 유지한다(FR-15, T6)."""
        H = sdrp.HEADER
        good = UdpLink.datagram(0, 0)
        data = good[16:]

        def header(magic=sdrp.MAGIC, version=sdrp.VERSION, msg_type=sdrp.T_DATA, seq=0, length=len(data)):
            return H.pack(magic, version, msg_type, 0, seq, length)

        def data_msg(first, count, num_ch=1, fmt=sdrp.FMT_CI16, n_field=None):
            iq = ramp(first, count, num_ch).astype("<i2").tobytes()
            payload = sdrp.DATA_HEAD.pack(first, num_ch, fmt, count if n_field is None else n_field) + iq
            return header(length=len(payload)) + payload

        cases = [
            ("출발지", "from", good, "출발지 127.0.0.2"),
            ("짧음", "raw", good[:3], "길이 3이 16보다 작음"),
            ("김", "raw", good + b"\0", "길이 {}이 16 + payload_len {}과 다름".format(len(good) + 1, len(data))),
            ("1472 초과", "raw", good + b"\0" * (1500 - len(good)), "길이 1500이 16 + payload_len {}과 다름".format(len(data))),
            ("magic", "raw", header(magic=0x12345678) + data, "magic 0x12345678"),
            ("version", "raw", header(version=2) + data, "version 2"),
            ("type", "raw", header(msg_type=sdrp.T_ACK) + data, "종류 0x20가 DATA가 아님"),
            ("n_samples", "raw", data_msg(0, PKT, n_field=PKT - 1), "DATA의 payload_len"),
            ("num_ch", "raw", data_msg(0, PKT // 2, num_ch=2), "num_ch 2"),
            ("fmt", "raw", data_msg(0, PKT, fmt=0), "fmt 0"),
            ("상한", "raw", data_msg(0, PKT + 1), "상한 {}".format(16 + PKT * 4)),
        ]
        if not can_bind(UDP_ALT_SOURCE):
            cases = cases[1:]
        results = []

        def script(link, _session):
            link.handshake()
            for i, (name, how, raw, _text) in enumerate(cases):
                if how == "from":
                    link.udp_from(UDP_ALT_SOURCE, raw)
                else:
                    link.udp_raw(raw)
                assert wait_until(lambda: self.client.stats()["format_errors"] == i + 1), name
                results.append((name, self.client.stats()["udp_last_error"]))
                link.udp_data(i, i * PKT)        # 그 뒤의 정상 데이터그램
                assert wait_until(lambda: self.client.stats()["data_msgs"] == i + 1), name
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["data_msgs"] == len(cases), timeout=15.0))
        stats = client.stats()
        self.assertEqual(stats["format_errors"], len(cases))
        for (name, _how, _raw, text), (got_name, error) in zip(cases, results):
            self.assertEqual(name, got_name)
            self.assertIn(text, error, name)
        self.assertEqual((stats["state"], stats["connects"], stats["udp_lost"], stats["udp_late"],
                          stats["lost_samples"]), (icd.RECEIVING, 1, 0, 0, 0))
        np.testing.assert_array_equal(client.latest(len(cases) * PKT), blocks(*[k * PKT for k in range(len(cases))]))

    def test_c12_loss_reorder_duplicate_skip(self):
        """C12: 손실, 순서 바뀜, 중복, SG 건너뜀을 섞은 대본(FR-16, T5). 기대값은 손으로 계산했다."""
        plan = [(0, 0), (1, 256), (3, 768), (5, 1280), (4, 1024), (5, 1280), (6, 1792), (7, 2048), (9, 2660),
                (10, 2916)]

        def script(link, _session):
            link.handshake()
            for seq, first in plan:
                link.udp_data(seq, first)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["udp_late"] + client.stats()["data_msgs"] == len(plan)))
        stats = client.stats()
        # seq 2, 4(늦게 옴), 8 손실 = 3. 늦게 옴·중복 = 4와 두 번째 5. SG 건너뜀 = 1792-1536 + (356-256) = 356.
        # lost_samples(first_sample이 뛴 양) = 256 + 256 + 256 + 356 = 1124.
        self.assertEqual((stats["udp_lost"], stats["udp_late"], stats["udp_skipped"], stats["lost_samples"]),
                         (3, 2, 356, 1124))
        self.assertEqual((stats["data_msgs"], stats["samples"], stats["order_errors"], stats["format_errors"]),
                         (8, 8 * PKT, 0, 0))

    def test_c13_seq_wraps(self):
        """C13: seq가 2^32에서 0으로 넘어감. 넘어가는 자리에 손실 하나(FR-16)."""
        start = (1 << 32) - 3
        plan = [(start, 0), (start + 1, PKT), (0, 3 * PKT), (1, 4 * PKT)]   # 2^32-1 하나를 잃음

        def script(link, _session):
            link.handshake()
            for seq, first in plan:
                link.udp_data(seq, first)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script, prepare=lambda c: setattr(c, "UDP_SEQ_START", start))
        self.assertTrue(wait_until(lambda: client.stats()["data_msgs"] == len(plan)))
        stats = client.stats()
        self.assertEqual((stats["udp_late"], stats["udp_lost"], stats["lost_samples"], stats["udp_skipped"]),
                         (0, 1, PKT, 0))
        np.testing.assert_array_equal(client.latest(4 * PKT), blocks(0, PKT, 3 * PKT, 4 * PKT))

    # ---- C14–C17: 정지와 끝 --------------------------------------------------------------

    def test_c14_user_stop_tail(self):
        """C14: 사용자 정지. STOP 뒤와 ACK(STOP) 뒤 50 ms는 검사만, 300 ms 뒤는 받지 않음(FR-17, T7)."""
        done = threading.Event()

        def script(link, _session):
            link.handshake()
            for k in range(3):
                link.udp_data(k, k * PKT)
            link.wait_stop()
            link.udp_data(3, 3 * PKT)            # STOP 뒤, ACK(STOP) 앞
            link.udp_data(4, 4 * PKT)
            link.ack(sdrp.T_STOP)
            time.sleep(0.05)
            link.udp_data(5, 5 * PKT)            # ACK(STOP) 뒤 50 ms: 검사만
            time.sleep(0.3)
            link.udp_data(6, 6 * PKT)            # 350 ms: 소켓이 닫혀 받지 않는다
            link.wait_closed()
            done.set()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 3 * PKT))
        self.assertTrue(client.stop())
        self.assertTrue(done.wait(5.0))
        time.sleep(0.1)
        stats = client.stats()
        self.assertEqual((stats["state"], stats["reason"]), (icd.STOPPED, "ACK(STOP) 받음"))
        self.assertEqual((stats["udp_after_stop"], stats["samples"], stats["data_msgs"]), (3, 3 * PKT, 3))
        self.assertEqual((stats["udp_lost"], stats["format_errors"], stats["lost_samples"]), (0, 0, 0))
        self.assertIsNone(client._udp)

    def test_c15_board_ends_tail_is_stored(self):
        """C15: 보드가 스스로 끝냄. ACK(STOP) 뒤 50 ms에 온 마지막 데이터그램은 버퍼에 넣는다(FR-17, 제안 8.6)."""
        def script(link, _session):
            link.handshake()
            link.udp_data(0, 0)
            link.udp_data(1, PKT)
            link.ack(sdrp.T_STOP)                # 보드가 끝냄
            time.sleep(0.05)
            link.udp_data(2, 2 * PKT)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: not client.running()))
        stats = client.stats()
        self.assertEqual((stats["state"], stats["reason"]), (icd.STOPPED, "보드가 전송을 끝냄"))
        self.assertEqual((stats["samples"], stats["udp_after_stop"], stats["udp_lost"]), (3 * PKT, 0, 0))
        np.testing.assert_array_equal(client.latest(3 * PKT), blocks(0, PKT, 2 * PKT))

    def test_f4_board_ends_with_fault(self):
        """viewer-fault F4: UDP 모드에서 보드가 ACK(STOP, −5)를 TCP로 보내 끝냄. 형식 오류가 아니라 "정지"이고
        다시 접속하지 않는다. ACK 앞뒤의 데이터그램은 C15와 같이 다룬다. 팀 보드는 UDP를 지원하지 않으므로
        이 경우는 시험용 보드에서만 난다."""
        def script(link, _session):
            link.handshake()
            link.udp_data(0, 0)
            link.udp_data(1, PKT)
            link.ack(sdrp.T_STOP, sdrp.ST_EIO)
            time.sleep(0.05)
            link.udp_data(2, 2 * PKT)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: not client.running()))
        time.sleep(0.5)
        stats = client.stats()
        self.assertEqual((stats["state"], stats["reason"]),
                         (icd.STOPPED, "보드가 장애로 전송을 끝냄: EIO (-5)"))
        self.assertEqual((stats["samples"], stats["udp_after_stop"], stats["udp_lost"]), (3 * PKT, 0, 0))
        self.assertEqual((stats["link_errors"], stats["unverified_gaps"], stats["format_errors"], stats["connects"]),
                         (0, 0, 0, 1))
        self.assertEqual(stats["board_fault_status"], sdrp.ST_EIO)
        self.assertEqual(self.board.sessions, 1)
        np.testing.assert_array_equal(client.latest(3 * PKT), blocks(0, PKT, 2 * PKT))

    def test_f7_other_ack_while_receiving_is_format_error(self):
        """viewer-fault F7(UDP): 수신 중 TCP로 STOP이 아닌 명령의 ACK(START, −5)가 오면 지금처럼 형식 오류로
        세고 다시 접속한다. 장애 종료(board_fault_status)로 보지 않는다. (icd-checker 권고 5로 더함)"""
        def script(link, session):
            link.handshake()
            link.udp_data(0, 0)
            if session == 1:
                assert wait_until(lambda: self.client.stats()["samples"] == PKT)
                link.ack(sdrp.T_START, sdrp.ST_EIO)
                link.wait_closed()
                return
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["stream_id"] == 2 and client.stats()["stream_samples"] == PKT))
        stats = client.stats()
        self.assertEqual((stats["format_errors"], stats["connects"], stats["board_fault_status"]), (1, 2, 0))
        self.assertEqual(stats["state"], icd.RECEIVING)

    def test_c16_udp_silence_reconnects(self):
        """C16: UDP만 멈추고 TCP는 열어 둠 -> 무응답으로 다시 접속(FR-18). UDP가 오는 동안은 끊지 않는다."""
        def script(link, session):
            link.handshake()
            link.udp_data(0, 0)
            if session == 1:
                for k in range(1, 11):           # 1초 동안 UDP만 온다(무응답 0.5초보다 길게)
                    time.sleep(0.1)
                    link.udp_data(k, k * PKT)
                assert self.client.stats()["connects"] == 1, "UDP가 오는 동안 다시 접속함"
                link.wait_closed()               # 표시기가 무응답으로 닫을 때까지
                return
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script, prepare=lambda c: setattr(c, "IDLE_TIMEOUT_S", 0.5))
        self.assertTrue(wait_until(lambda: client.stats()["stream_id"] == 2 and client.stats()["stream_samples"] == PKT))
        stats = client.stats()
        self.assertEqual((stats["connects"], stats["unverified_gaps"], stats["link_errors"]), (2, 1, 1))
        self.assertIn(icd.LOST, self.states)

    def test_c17_tcp_closed_while_receiving(self):
        """C17: 받는 중 TCP를 닫음 -> "연결 끊김"과 다시 접속(TCP 모드와 같은 처리)."""
        def script(link, session):
            link.handshake()
            link.udp_data(0, 0)
            if session == 1:
                assert wait_until(lambda: self.client.stats()["samples"] == PKT)
                return
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["stream_id"] == 2 and client.stats()["stream_samples"] == PKT))
        stats = client.stats()
        self.assertEqual((stats["connects"], stats["unverified_gaps"]), (2, 1))
        self.assertIn(icd.LOST, self.states)

    # ---- C18–C20: 크기 한도, 수신 버퍼, 늦은 정도 --------------------------------------------

    def test_c18_size_limits(self):
        """C18: UDP 크기 한도(FR-19). ch_mask 2(RX2 하나)의 360은 받아들인다(B1 넘겨받은 것 (4))."""
        for ch_mask, pkt in ((1, 361), (2, 361), (3, 181)):
            with self.assertRaises(ValueError) as caught:
                icd.IcdClient("127.0.0.1", 1, dict(CONFIG, ch_mask=ch_mask, pkt_samples=pkt), transport="udp")
            self.assertIn("UDP에서는 1채널 360, 2채널 180 이하여야 합니다", str(caught.exception))
        for ch_mask, pkt in ((1, 360), (2, 360), (3, 180)):
            icd.IcdClient("127.0.0.1", 1, dict(CONFIG, ch_mask=ch_mask, pkt_samples=pkt), transport="udp")
        icd.IcdClient("127.0.0.1", 1, dict(CONFIG, pkt_samples=4096), transport="tcp")
        icd.IcdClient("127.0.0.1", 1, dict(CONFIG, pkt_samples=4096))
        with self.assertRaises(ValueError):
            icd.IcdClient("127.0.0.1", 1, dict(CONFIG), transport="UDP")
        self.assertEqual([icd.udp_pkt_limit(m) for m in (1, 2, 3)], [360, 360, 180])

    def test_c19_receive_buffer(self):
        """C19: 수신 버퍼 요청값과 실제 값이 통계에 있다(FR-20)."""
        def script(link, _session):
            link.handshake()
            link.udp_data(0, 0)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        stats = client.stats()
        try:
            with open(icd.IcdClient.RMEM_MAX_PATH) as f:
                request = int(f.read().strip())
        except (IOError, OSError, ValueError):
            request = 4 << 20
        self.assertEqual(stats["udp_rcvbuf_req"], request)
        self.assertGreater(stats["udp_rcvbuf"], 0)
        if sys.platform.startswith("linux"):
            self.assertEqual(stats["udp_rcvbuf"], 2 * request)   # 리눅스는 요청값의 두 배를 잡는다
        print("\n  C19: udp_rcvbuf_req {} udp_rcvbuf {} ({})".format(stats["udp_rcvbuf_req"], stats["udp_rcvbuf"],
                                                                    sys.platform))

    def test_c20_lateness_grows_with_delay(self):
        """C20: 일부러 0.3초 늦게 보낸 데이터그램의 늦은 정도가 앞의 것보다 0.25초 이상 크다(FR-21)."""
        def script(link, _session):
            link.handshake()
            link.udp_data(0, 0)
            link.udp_data(1, PKT)
            time.sleep(0.3)
            link.udp_data(2, 2 * PKT)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 3 * PKT))
        summary = client.lateness_summary()
        self.assertEqual(summary["late_count"], 3)
        self.assertGreaterEqual(summary["late_max_ms"] - summary["late_median_ms"], 250.0, summary)
        self.assertIsNotNone(client.stats()["late_max_1s_ms"])


class TcpLatenessTest(UdpTestBase):
    """늦은 정도는 TCP에서도 센다(FR-21). 통계 키는 TCP에서도 있다(FR-22)."""

    def test_tcp_lateness_and_keys(self):
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.data(PKT)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script, board_cls=FakeBoard, transport="tcp")
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 2 * PKT))
        stats = client.stats()
        self.assertEqual(stats["late_count"], 2)
        for key in ("udp_lost", "udp_late", "udp_skipped", "udp_after_stop", "udp_port", "udp_rcvbuf"):
            self.assertEqual(stats[key], 0, key)
        self.assertEqual(stats["udp_last_error"], "")
        self.assertEqual(client.lateness_summary()["late_count"], 2)



if __name__ == "__main__":
    unittest.main()
