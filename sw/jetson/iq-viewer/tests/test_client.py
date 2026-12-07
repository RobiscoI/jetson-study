"""수신 스레드(IcdClient) 시험. 시험 안의 모의 보드로 손실, 순서 오류, 형식 오류를 일부러 만든다.

실행(저장소 최상위에서):  python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
Python 3.6과 numpy 1.13에서 동작해야 한다.
"""
import os
import socket
import struct
import sys
import threading
import time
import unittest

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from iqviewer import client as icd  # noqa: E402
import sdrp  # noqa: E402

PKT = 256
CONFIG = dict(fc_hz=915000000, fs_hz=1000000, bw_hz=1000000, ch_mask=1,
              gain_mode=0, gain_db=-3, pkt_samples=PKT)


def ramp(first_sample, count, num_ch=1):
    """내용으로 위치를 알 수 있는 샘플. (count, num_ch, 2) int16.

    I = 샘플 번호 mod 30000, Q = -I. 둘째 채널은 I에 1을 더한다.
    """
    index = (first_sample + np.arange(count)) % 30000
    out = np.empty((count, num_ch, 2), dtype=np.int16)
    for ch in range(num_ch):
        out[:, ch, 0] = index + ch
        out[:, ch, 1] = -index
    return out


def data_payload(first_sample, count=PKT, num_ch=1):
    return sdrp.pack_data(first_sample, num_ch, count, ramp(first_sample, count, num_ch).astype("<i2").tobytes())


def wait_until(condition, timeout=5.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.01)
    return condition()


class Link(object):
    """모의 보드 쪽의 연결 하나."""

    def __init__(self, conn):
        self.conn = conn
        self.conn.settimeout(5.0)
        self.tx_seq = 0
        self.received = []       # (type, seq, payload)

    def send(self, msg_type, payload=b""):
        self.conn.sendall(sdrp.pack_msg(msg_type, self.tx_seq, payload))
        self.tx_seq += 1

    def ack(self, cmd_type, status=sdrp.ST_OK):
        self.send(sdrp.T_ACK, sdrp.pack_ack(cmd_type, status))

    def data(self, first_sample, count=PKT, num_ch=1):
        self.send(sdrp.T_DATA, data_payload(first_sample, count, num_ch))

    def recv(self):
        message = sdrp.recv_msg(self.conn, 64)
        self.received.append(message)
        return message

    def handshake(self):
        """CONFIG와 START를 받아 둘 다 성공으로 답한다. -> 받은 설정"""
        msg_type, _seq, payload = self.recv()
        assert msg_type == sdrp.T_CONFIG, msg_type
        self.ack(sdrp.T_CONFIG)
        msg_type, _seq, payload_start = self.recv()
        assert msg_type == sdrp.T_START, msg_type
        assert payload_start == sdrp.START.pack(0), payload_start
        self.ack(sdrp.T_START)
        return sdrp.unpack_config(payload)

    def wait_stop(self):
        msg_type, seq, payload = self.recv()
        assert (msg_type, payload) == (sdrp.T_STOP, b""), (msg_type, payload)
        return seq

    def wait_closed(self, timeout=5.0):
        """상대가 연결을 닫을 때까지 기다린다."""
        self.conn.settimeout(timeout)
        try:
            while self.conn.recv(4096):
                pass
        except OSError:
            pass


class FakeBoard(object):
    """접속을 차례로 받아 script(link, 접속 번호)를 실행하는 모의 보드."""

    def __init__(self, script, port=0):
        self.script = script
        self.sessions = 0
        self.links = []
        self.failures = []       # script 안에서 난 예상하지 못한 오류(시험이 확인한다)
        self.listener = socket.socket()
        self.listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.listener.bind(("127.0.0.1", port))
        self.listener.listen(1)
        self.listener.settimeout(0.1)    # 리눅스에서는 close()가 accept()를 깨우지 않는다
        self.closed = False
        self.port = self.listener.getsockname()[1]
        self.thread = threading.Thread(target=self._serve)
        self.thread.daemon = True
        self.thread.start()

    def _serve(self):
        while not self.closed:
            try:
                conn, _address = self.listener.accept()
            except socket.timeout:
                continue
            except OSError:
                return
            self.sessions += 1
            link = Link(conn)
            self.links.append(link)
            try:
                self.script(link, self.sessions)
            except (OSError, EOFError):
                pass             # 클라이언트가 먼저 끊은 경우
            except Exception as error:   # noqa: B902
                self.failures.append(repr(error))
            finally:
                conn.close()

    def close(self):
        self.closed = True
        self.listener.close()
        self.thread.join(5.0)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class ClientTest(unittest.TestCase):
    def setUp(self):
        self.board = None
        self.client = None

    def tearDown(self):
        if self.client is not None:
            self.client.stop(timeout=10.0)
        if self.board is not None:
            self.board.close()
            self.assertEqual(self.board.failures, [])

    def start(self, script, config=None, **kwargs):
        self.board = FakeBoard(script)
        self.client = self.make_client(self.board.port, config, **kwargs)
        self.client.start()
        return self.client

    def make_client(self, port, config=None, **kwargs):
        client = icd.IcdClient("127.0.0.1", port, dict(CONFIG, **(config or {})), **kwargs)
        client.RECONNECT_S = 0.1     # 시험을 빨리 끝내기 위해
        client.STOP_TIMEOUT_S = 1.0
        return client

    def state(self):
        return self.client.stats()["state"]

    # ---- 정상 경로 ----------------------------------------------------------------

    def test_normal_stream_and_stop(self):
        blocks = 20
        seen = {}

        def script(link, _session):
            seen["config"] = link.handshake()
            for k in range(blocks):
                link.data(k * PKT)
            seen["stop_seq"] = link.wait_stop()
            link.data(blocks * PKT)              # STOP 뒤에 도착하는 DATA
            link.data((blocks + 1) * PKT)
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == blocks * PKT))
        stats = client.stats()
        self.assertEqual(stats["state"], icd.RECEIVING)
        self.assertEqual((stats["lost_samples"], stats["order_errors"], stats["format_errors"]), (0, 0, 0))
        self.assertEqual(stats["data_msgs"], blocks)
        self.assertEqual(stats["bytes"], blocks * (32 + PKT * 4))
        np.testing.assert_array_equal(client.latest(blocks * PKT), ramp(0, blocks * PKT)[:, 0, :])
        np.testing.assert_array_equal(client.latest(100), ramp(blocks * PKT - 100, 100)[:, 0, :])

        self.assertTrue(client.stop())
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED)        # ACK(STOP)을 받으면 "정지"(FR-26)
        self.assertEqual(stats["detail"], "ACK(STOP) 받음")
        self.assertEqual(stats["samples"], blocks * PKT)     # STOP 뒤의 DATA는 버렸다
        self.assertEqual((stats["lost_samples"], stats["order_errors"], stats["link_errors"]), (0, 0, 0))
        self.assertEqual(seen["config"], CONFIG)
        self.assertEqual(seen["stop_seq"], 2)                # CONFIG 0, START 1, STOP 2
        self.assertEqual([m[1] for m in self.board.links[0].received], [0, 1, 2])
        self.assertEqual(self.board.sessions, 1)

    def test_two_channels(self):
        def script(link, _session):
            link.handshake()
            for k in range(4):
                link.data(k * PKT, num_ch=2)
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script, dict(ch_mask=3))
        self.assertEqual(client.num_ch, 2)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 4 * PKT))
        want = ramp(0, 4 * PKT, 2)
        np.testing.assert_array_equal(client.latest(4 * PKT, 0), want[:, 0, :])
        np.testing.assert_array_equal(client.latest(4 * PKT, 1), want[:, 1, :])
        with self.assertRaises(ValueError):
            client.latest(10, 2)

    def test_messages_split_and_joined(self):
        blocks = 12

        def script(link, _session):
            link.handshake()
            stream = b"".join(sdrp.pack_msg(sdrp.T_DATA, link.tx_seq + k, data_payload(k * PKT))
                              for k in range(blocks))
            link.tx_seq += blocks
            # 앞의 절반은 크기가 제각각인 조각으로, 나머지는 한 번에 보낸다.
            cut = len(stream) // 2
            position = 0
            for size in (1, 3, 15, 16, 17, 33, 1000, 7, 2048):
                link.conn.sendall(stream[position:position + size])
                position += size
                time.sleep(0.005)
            link.conn.sendall(stream[position:cut])
            time.sleep(0.02)
            link.conn.sendall(stream[cut:])
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == blocks * PKT))
        stats = client.stats()
        self.assertEqual((stats["lost_samples"], stats["order_errors"], stats["format_errors"]), (0, 0, 0))
        np.testing.assert_array_equal(client.latest(blocks * PKT), ramp(0, blocks * PKT)[:, 0, :])

    def test_ring_buffer_wraps(self):
        def script(link, _session):
            link.handshake()
            for k in range(10):
                link.data(k * 300, count=300)
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script, dict(pkt_samples=300), buffer_samples=1000)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 3000))
        np.testing.assert_array_equal(client.latest(1000), ramp(2000, 1000)[:, 0, :])
        np.testing.assert_array_equal(client.latest(5000), ramp(2000, 1000)[:, 0, :])   # 있는 만큼만
        np.testing.assert_array_equal(client.latest(250), ramp(2750, 250)[:, 0, :])
        self.assertEqual(client.latest(0).shape, (0, 2))

    def test_block_larger_than_buffer(self):
        def script(link, _session):
            link.handshake()
            link.data(0, count=500)
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script, dict(pkt_samples=500), buffer_samples=200)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 500))
        np.testing.assert_array_equal(client.latest(200), ramp(300, 200)[:, 0, :])

    def test_board_finishes_by_itself(self):
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.ack(sdrp.T_STOP)        # n_blocks를 다 보낸 보드가 알리는 종료
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: self.state() == icd.STOPPED))
        self.assertTrue(wait_until(lambda: not client.running()))
        self.assertEqual(client.stats()["samples"], PKT)
        self.assertEqual(self.board.sessions, 1)             # 다시 접속하지 않는다

    # ---- 손실과 순서 --------------------------------------------------------------

    def test_gap_in_first_sample_counts_as_loss(self):
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.data(PKT + 1000)                # 1000개를 건너뜀
            link.data(2 * PKT + 1000)            # 그 뒤로는 이어짐
            link.data(3 * PKT + 1000 + 7)        # 7개를 더 건너뜀
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 4 * PKT))
        stats = client.stats()
        self.assertEqual(stats["lost_samples"], 1007)
        self.assertEqual(stats["order_errors"], 0)
        self.assertEqual(stats["state"], icd.RECEIVING)      # 손실이 있어도 계속 받는다

    def test_seq_jump_and_backward_first_sample(self):
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.tx_seq += 1                     # seq를 하나 건너뜀
            link.data(PKT)
            link.data(2 * PKT)                   # 그 뒤로는 받은 값 기준으로 이어짐
            link.data(PKT)                       # first_sample이 뒤로 감
            link.data(2 * PKT)
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 5 * PKT))
        stats = client.stats()
        self.assertEqual(stats["order_errors"], 2)           # seq 건너뜀 1 + 뒤로 감 1
        self.assertEqual(stats["lost_samples"], 0)

    def test_seq_wraps_without_error(self):
        def script(link, _session):
            link.handshake()
            link.tx_seq = 0xFFFFFFFE
            link.data(0)                         # 건너뛰었으므로 순서 오류 1
            link.data(PKT)                       # seq 0xFFFFFFFF
            link.tx_seq = 0
            link.data(2 * PKT)                   # seq 0: 돌아간 것은 오류가 아니다
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 3 * PKT))
        self.assertEqual(client.stats()["order_errors"], 1)

    # ---- 형식 오류 ----------------------------------------------------------------

    def check_format_error(self, bad_bytes):
        """수신 중에 잘못된 바이트를 받으면 형식 오류로 세고 다시 접속해 이어 받는다."""
        def script(link, session):
            link.handshake()
            link.data(0)
            if session == 1:
                link.conn.sendall(bad_bytes)
                link.wait_closed()
                return
            link.data(PKT)
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 3 * PKT))
        stats = client.stats()
        self.assertEqual(stats["format_errors"], 1)
        self.assertEqual(stats["connects"], 2)
        self.assertEqual(stats["lost_samples"], 0)           # 다시 접속하면 기준을 새로 잡는다
        self.assertEqual(stats["order_errors"], 0)
        self.assertEqual(stats["state"], icd.RECEIVING)
        self.assertEqual(self.board.links[1].received[0][1], 0)   # 새 접속의 seq는 0부터

    def test_bad_magic(self):
        self.check_format_error(b"SDR\x00" + sdrp.pack_msg(sdrp.T_DATA, 3, data_payload(PKT))[4:])

    def test_bad_version(self):
        message = bytearray(sdrp.pack_msg(sdrp.T_DATA, 3, data_payload(PKT)))
        message[4] = 2
        self.check_format_error(bytes(message))

    def test_payload_len_over_limit(self):
        self.check_format_error(sdrp.HEADER.pack(sdrp.MAGIC, 1, sdrp.T_DATA, 0, 3, 16 + PKT * 4 + 4))

    def test_data_length_mismatch(self):
        payload = sdrp.DATA_HEAD.pack(PKT, 1, sdrp.FMT_CI16, 10) + b"\0" * 36   # 10개라면서 9개
        self.check_format_error(sdrp.pack_msg(sdrp.T_DATA, 3, payload))

    def test_data_too_short(self):
        self.check_format_error(sdrp.pack_msg(sdrp.T_DATA, 3, b"\0" * 8))

    def test_wrong_channel_count(self):
        self.check_format_error(sdrp.pack_msg(sdrp.T_DATA, 3, data_payload(PKT, PKT // 2, num_ch=2)))

    def test_wrong_sample_format(self):
        payload = sdrp.DATA_HEAD.pack(PKT, 1, 2, 4) + b"\0" * 16
        self.check_format_error(sdrp.pack_msg(sdrp.T_DATA, 3, payload))

    def test_unexpected_message_type(self):
        self.check_format_error(sdrp.pack_msg(sdrp.T_CONFIG, 3, b""))

    def test_unexpected_ack(self):
        # 수신 중에 STOP이 아닌 명령의 ACK가 오면 형식 오류다(viewer-fault F7). STOP을 보내기 전의
        # ACK(STOP, status ≠ 0)은 형식 오류가 아니라 "보드가 장애로 전송을 끝냄"이다(아래 F1–F3).
        self.check_format_error(sdrp.pack_msg(sdrp.T_ACK, 3, sdrp.pack_ack(sdrp.T_CONFIG, sdrp.ST_OK)))

    def test_unexpected_ack_with_error_status(self):
        self.check_format_error(sdrp.pack_msg(sdrp.T_ACK, 3, sdrp.pack_ack(sdrp.T_START, sdrp.ST_EIO)))

    # ---- 연결 ---------------------------------------------------------------------

    def test_board_drops_connection(self):
        def script(link, session):
            link.handshake()
            link.data(0)
            if session == 1:
                link.conn.sendall(sdrp.pack_msg(sdrp.T_DATA, 3, data_payload(PKT))[:100])   # 메시지 중간에 끊음
                return
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 2 * PKT))
        stats = client.stats()
        self.assertTrue(client.running())
        self.assertEqual((stats["link_errors"], stats["connects"], stats["format_errors"]), (1, 2, 0))
        self.assertEqual(stats["lost_samples"], 0)

    def test_no_board_then_board_appears(self):
        port = free_port()
        self.client = self.make_client(port)
        self.client.start()
        self.assertTrue(wait_until(lambda: self.client.stats()["link_errors"] >= 2, 10.0))
        stats = self.client.stats()
        self.assertIn(stats["state"], (icd.DISCONNECTED, icd.CONNECTING))   # 다시 시도하는 순간일 수 있다
        self.assertTrue(stats["detail"])
        self.assertTrue(self.client.running())
        self.assertEqual(stats["connects"], 0)

        def script(link, _session):
            link.handshake()
            link.data(0)
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        self.board = FakeBoard(script, port)
        self.assertTrue(wait_until(lambda: self.client.stats()["samples"] == PKT, 10.0))
        self.assertEqual(self.state(), icd.RECEIVING)

    def test_stop_while_disconnected(self):
        self.client = self.make_client(free_port())
        self.client.start()
        self.assertTrue(wait_until(lambda: self.client.stats()["link_errors"] >= 1, 10.0))
        self.assertTrue(self.client.stop(timeout=5.0))
        self.assertEqual(self.state(), icd.STOPPED)
        self.assertEqual(self.client.stats()["detail"], "")   # STOP을 보낼 연결이 없었다

    def test_config_rejected(self):
        def script(link, _session):
            msg_type, _seq, _payload = link.recv()
            assert msg_type == sdrp.T_CONFIG
            link.ack(sdrp.T_CONFIG, sdrp.ST_EINVAL)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: self.state() == icd.REJECTED))
        self.assertTrue(wait_until(lambda: not client.running()))
        stats = client.stats()
        self.assertIn("EINVAL", stats["detail"])
        self.assertEqual(stats["connects"], 1)
        time.sleep(0.4)
        self.assertEqual(self.board.sessions, 1)             # 다시 시도하지 않는다
        self.assertEqual(len(self.board.links[0].received), 1)   # START를 보내지 않았다
        self.assertTrue(client.stop())
        self.assertEqual(self.state(), icd.REJECTED)         # 끈 뒤에도 이유가 남는다

    def test_start_rejected(self):
        def script(link, _session):
            link.recv()
            link.ack(sdrp.T_CONFIG)
            link.recv()
            link.ack(sdrp.T_START, sdrp.ST_EIO)
            link.wait_closed()

        self.start(script)
        self.assertTrue(wait_until(lambda: self.state() == icd.REJECTED))
        # viewer-fault F5: 거절한 명령이 START임을 보인다(CONFIG 거절은 "설정을 거부함" 그대로).
        self.assertEqual(self.client.stats()["detail"], "보드가 START를 거부함: EIO (-5)")
        self.assertEqual(self.client.stats()["board_fault_status"], 0)

    def test_ack_for_other_command_is_format_error(self):
        def script(link, session):
            link.recv()
            if session == 1:
                link.ack(sdrp.T_START)           # CONFIG를 보냈는데 START의 ACK가 옴
                link.wait_closed()
                return
            link.ack(sdrp.T_CONFIG)
            link.recv()
            link.ack(sdrp.T_START)
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script)
        self.assertTrue(wait_until(lambda: self.state() == icd.RECEIVING))
        self.assertEqual(client.stats()["format_errors"], 1)

    def test_stop_without_ack_times_out(self):
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.wait_stop()
            link.wait_closed()                   # ACK(STOP)을 보내지 않는다

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        began = time.monotonic()
        self.assertTrue(client.stop())
        self.assertLess(time.monotonic() - began, 3.0)       # STOP_TIMEOUT_S(시험에서는 1초) 뒤에 닫는다
        self.assertEqual(self.state(), icd.STOPPED_NO_ACK)
        self.assertEqual(client.stats()["detail"], "1초 안에 ACK(STOP)이 오지 않아 연결을 닫음")

    def test_stop_during_fast_stream(self):
        # DATA가 쉬지 않고 올 때도 STOP이 나가고 ACK(STOP)까지 읽는다.
        def script(link, _session):
            link.handshake()
            link.conn.settimeout(0.0)
            k = 0
            while True:
                try:
                    message = sdrp.recv_msg(link.conn, 64)
                    link.received.append(message)
                    break
                except (BlockingIOError, socket.timeout):
                    pass
                link.conn.settimeout(5.0)
                link.data(k * PKT)
                link.conn.settimeout(0.0)
                k += 1
            link.conn.settimeout(5.0)
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] >= 50 * PKT))
        self.assertTrue(client.stop())
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED)
        self.assertEqual((stats["lost_samples"], stats["order_errors"], stats["format_errors"],
                          stats["link_errors"]), (0, 0, 0, 0))
        self.assertEqual(self.board.links[0].received[-1][0], sdrp.T_STOP)

    def test_seq_not_starting_at_zero(self):
        def script(link, _session):
            link.tx_seq = 100                    # ICD: 접속할 때 0부터여야 한다
            link.handshake()
            link.data(0)
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        self.assertEqual(client.stats()["order_errors"], 1)  # 첫 메시지에서 한 번만 센다

    def test_stop_ignored_while_streaming(self):
        # 보드가 STOP을 무시하고 DATA를 쉬지 않고 보내도 STOP_TIMEOUT_S 뒤에 닫는다.
        def script(link, _session):
            link.handshake()
            k = 0
            while True:
                link.data(k * PKT)
                k += 1

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] >= 20 * PKT))
        began = time.monotonic()
        self.assertTrue(client.stop(timeout=6.0))
        self.assertLess(time.monotonic() - began, 3.0)       # STOP_TIMEOUT_S는 시험에서 1초
        self.assertEqual(self.state(), icd.STOPPED_NO_ACK)
        self.assertEqual(client.stats()["link_errors"], 0)   # 연결 오류가 아니라 정지 절차의 끝이다
        self.assertEqual(client.stats()["unverified_gaps"], 0)

    def test_stop_board_closes_without_ack(self):
        # STOP 뒤 보드가 ACK(STOP) 없이 닫으면 기한을 기다리지 않고 "정지(ACK 없음)"으로 끝내고 이유를 적는다.
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.wait_stop()                     # 돌아가면 FakeBoard가 연결을 닫는다

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        self.assertTrue(client.stop())
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED_NO_ACK)
        self.assertEqual(stats["detail"], "ACK(STOP) 없이 보드가 연결을 닫음")
        self.assertEqual((stats["link_errors"], stats["unverified_gaps"]), (0, 0))
        self.assertEqual(self.board.sessions, 1)             # 다시 접속하지 않는다

    def test_stop_ends_with_format_error(self):
        # STOP 뒤에 형식이 틀린 메시지가 오면 ACK(STOP)을 받지 못한 것으로 끝낸다. 형식 오류로 세지만
        # 사용자가 끝낸 스트림이므로 미확인 구간으로 세지 않는다(docs/interface.md "표시기의 검사").
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.wait_stop()
            link.conn.sendall(b"SDR\x00" + sdrp.pack_msg(sdrp.T_DATA, 3, data_payload(PKT))[4:])
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        self.assertTrue(client.stop())
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED_NO_ACK)
        self.assertTrue(stats["detail"].startswith("STOP 뒤 형식 오류: magic"), stats["detail"])
        self.assertEqual((stats["format_errors"], stats["unverified_gaps"], stats["link_errors"]), (1, 0, 0))
        self.assertEqual(self.board.sessions, 1)

    def test_stop_ack_with_error_status(self):
        # ACK(STOP)의 status가 0이 아니면(ICD가 정하지 않은 경우) "정지"로 끝내고 이유에 오류를 보인다.
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.wait_stop()
            link.ack(sdrp.T_STOP, sdrp.ST_EINVAL)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        self.assertTrue(client.stop())
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED)
        self.assertEqual(stats["detail"], "ACK(STOP) 받음, status EINVAL (-22)")
        self.assertEqual((stats["format_errors"], stats["unverified_gaps"]), (0, 0))

    def test_stop_ends_with_unexpected_ack(self):
        # STOP 뒤에 ACK(STOP)이 아닌 ACK(CONFIG)가 오면 형식 오류로 세고 "정지(ACK 없음)"으로 끝낸다.
        # 메시지 종류와 ACK의 검사가 정지 절차의 예외 처리 안에 있는지를 가린다(ICD 재검토).
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.wait_stop()
            link.ack(sdrp.T_CONFIG)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        self.assertTrue(client.stop())
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED_NO_ACK)
        self.assertTrue(stats["detail"].startswith("STOP 뒤 형식 오류: 예상하지 않은 ACK"), stats["detail"])
        self.assertEqual((stats["format_errors"], stats["unverified_gaps"], stats["link_errors"]), (1, 0, 0))
        self.assertEqual(self.board.sessions, 1)

    def test_stop_board_resets_connection(self):
        # STOP 뒤 보드가 RST로 끊으면(SO_LINGER 0으로 닫음) "정지(ACK 없음)"과 끊긴 이유로 끝낸다.
        # 연결 오류나 미확인 구간으로 세지 않는다.
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.wait_stop()
            link.conn.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("ii", 1, 0))
            link.conn.close()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        self.assertTrue(client.stop())
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED_NO_ACK)
        self.assertTrue(stats["detail"].startswith("ACK(STOP)을 받기 전에 연결이 끊김: "), stats["detail"])
        self.assertEqual((stats["link_errors"], stats["unverified_gaps"], stats["format_errors"]), (0, 0, 0))
        self.assertEqual(self.board.sessions, 1)

    # ---- viewer-core: 샘플 번호, 연결 상태, 미확인 구간, 무응답 --------------------------

    def test_snapshot_index_and_contiguity(self):
        gap = 100
        after = 10 * PKT + gap               # 건너뛴 뒤 첫 first_sample

        def script(link, _session):
            link.handshake()
            for k in range(10):
                link.data(k * PKT)
            for k in range(4):
                link.data(after + k * PKT)
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 14 * PKT))
        iq, first, contiguous, stream = client.snapshot(4 * PKT)
        self.assertEqual((first, contiguous, stream), (after, True, 1))
        np.testing.assert_array_equal(iq, ramp(after, 4 * PKT)[:, 0, :])
        _iq, first, contiguous, _stream = client.snapshot(4 * PKT + 1)   # 건너뛴 지점을 넘어감
        self.assertEqual((first, contiguous), (after - 1, False))
        _iq, first, contiguous, _stream = client.snapshot(PKT)
        self.assertEqual((first, contiguous), (after + 3 * PKT, True))
        self.assertEqual(client.stats()["lost_samples"], gap)

    def test_snapshot_after_ring_wraps(self):
        def script(link, _session):
            link.handshake()
            for k in range(10):
                link.data(k * PKT)
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        client = self.start(script, buffer_samples=1000)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 10 * PKT))
        iq, first, contiguous, stream = client.snapshot(5000)          # 버퍼보다 많이 달라고 함
        self.assertEqual((iq.shape[0], first, contiguous, stream), (1000, 10 * PKT - 1000, True, 1))
        np.testing.assert_array_equal(iq, ramp(10 * PKT - 1000, 1000)[:, 0, :])

    def test_snapshot_bad_channel(self):
        client = self.make_client(free_port())
        with self.assertRaises(ValueError):
            client.snapshot(10, channel=1)
        iq, first, contiguous, stream = client.snapshot(10)           # 아직 아무것도 받지 않음
        self.assertEqual((iq.shape, first, contiguous, stream), ((0, 2), 0, True, 0))

    def test_drop_counts_unverified_gap_and_new_stream(self):
        release = threading.Event()

        def script(link, session):
            link.handshake()
            link.data(0)
            link.data(PKT)
            if session == 1:
                return                           # 수신 중에 끊는다(보드를 끈 경우와 같음)
            release.wait(5.0)
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        self.board = FakeBoard(script)
        self.client = self.make_client(self.board.port)
        self.client.RECONNECT_S = 1.0            # "연결 끊김"을 볼 수 있게 다시 접속을 늦춘다
        self.client.start()
        client = self.client
        self.assertTrue(wait_until(lambda: self.state() == icd.LOST))
        stats = client.stats()
        self.assertEqual((stats["unverified_gaps"], stats["lost_samples"], stats["stream_id"]), (1, 0, 1))
        self.assertIn("EOFError", stats["detail"])
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 4 * PKT))
        stats = client.stats()
        self.assertEqual((stats["state"], stats["stream_id"], stats["unverified_gaps"]), (icd.RECEIVING, 2, 1))
        self.assertEqual(stats["lost_samples"], 0)           # 새 스트림의 first_sample 0은 손실이 아니다
        _iq, first, contiguous, stream = client.snapshot(2 * PKT)
        self.assertEqual((first, contiguous, stream), (0, True, 2))
        _iq, _first, contiguous, _stream = client.snapshot(2 * PKT + 1)   # 앞 스트림까지 걸침
        self.assertFalse(contiguous)
        release.set()

    def test_no_board_shows_disconnected_within_3s(self):
        # FR-24 (1): 보드 없이 시작하면 3초 안에 "연결 안 됨". 접속 제한(2초)은 바꾸지 않는다.
        client = icd.IcdClient("127.0.0.1", free_port(), CONFIG)
        self.client = client
        began = time.monotonic()
        client.start()
        self.assertTrue(wait_until(lambda: self.state() == icd.DISCONNECTED, 3.0))
        self.assertLess(time.monotonic() - began, 3.0)
        self.assertTrue(client.stats()["detail"])
        self.assertEqual(icd.IcdClient.CONNECT_TIMEOUT_S, 2.0)

    def test_idle_notice_and_reconnect(self):
        def script(link, session):
            link.handshake()
            link.data(0)
            if session == 1:
                link.wait_closed(10.0)           # 아무것도 보내지 않고 기다린다
                return
            link.wait_stop()
            link.ack(sdrp.T_STOP)

        self.board = FakeBoard(script)
        self.client = self.make_client(self.board.port)
        self.client.IDLE_TIMEOUT_S = 3.0         # 시험 시간을 줄이려고 10초 대신 3초(같은 경로)
        self.client.start()
        client = self.client
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        began = time.monotonic()
        self.assertTrue(wait_until(lambda: client.stats()["idle_s"] >= 2.0, 4.0))
        stats = client.stats()
        self.assertEqual(stats["state"], icd.RECEIVING)
        self.assertGreaterEqual(time.monotonic() - began, 1.9)
        self.assertTrue(wait_until(lambda: client.stats()["connects"] == 2, 6.0))
        waited = time.monotonic() - began
        self.assertGreaterEqual(waited, 2.5)                 # 3초 ± 0.5초(폴링 0.2초, 다시 접속 0.1초)
        self.assertLessEqual(waited, 3.5)
        stats = client.stats()
        self.assertEqual(stats["unverified_gaps"], 1)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == 2 * PKT))
        self.assertLess(client.stats()["idle_s"], 2.0)

    def test_stats_carry_config(self):
        client = self.make_client(free_port())
        stats = client.stats()
        self.assertEqual(stats["config"], CONFIG)
        self.assertEqual((stats["state"], stats["idle_s"], stats["unverified_gaps"], stats["stream_id"]),
                         (icd.STOPPED, 0.0, 0, 0))          # 시작 전은 "정지"

    def test_bad_ch_mask(self):
        for ch_mask in (0, 4, 5, 6, 7):
            with self.assertRaises(ValueError):
                icd.IcdClient("127.0.0.1", 1, dict(CONFIG, ch_mask=ch_mask))

    def test_config_out_of_icd_range(self):
        for key, value in (("gain_db", 40000), ("gain_db", -40000), ("fs_hz", 1 << 32), ("fc_hz", -1),
                           ("pkt_samples", 0), ("gain_mode", 256), ("fs_hz", 1.5e6)):
            with self.assertRaises(ValueError):
                icd.IcdClient("127.0.0.1", 1, dict(CONFIG, **{key: value}))
        self.assertIsNone(icd.check_config(dict(CONFIG, gain_db=-32768, fc_hz=(1 << 64) - 1)))

    def test_rate_meter(self):
        meter = icd.RateMeter()
        self.assertEqual(meter.update(dict(time=10.0, samples=0, bytes=0)), (0.0, 0.0))
        self.assertEqual(meter.update(dict(time=12.0, samples=2000, bytes=8000)), (1000.0, 4000.0))
        self.assertEqual(meter.update(dict(time=12.0, samples=2000, bytes=8000)), (0.0, 0.0))

    # ---- viewer-mod: 정지 요청 직후의 끝 이유((3)), 안내와 이유, 상태 알림(on_state) -------------
    # (3)의 세 경우는 viewer-core 탐침(pc-run-014/probe.py)의 P10–P12를 옮긴 것이다. 끝난 상태 이름과
    # 연결 오류·미확인 구간 수는 viewer-core와 같고(탐침 결과: P10 1·1, P11 0·0, P12 1·1), 이유가 남는다.

    def race_client(self, script):
        """P11, P12용. 폴링 간격(POLL_S)을 3초로 늘려, 보드가 보낸 것이 정지 요청을 알아채는 폴링보다 먼저
        도착하게 한다(STOP을 보내기 전의 끝을 매번 같은 순서로 만든다). 보드는 0.5초 뒤에 움직인다."""
        self.board = FakeBoard(script)
        self.client = self.make_client(self.board.port)
        self.client.POLL_S = 3.0
        self.client.start()
        return self.client

    def test_stop_unsent_keeps_reason(self):
        # P10: 정지를 요청했으나 STOP을 보내지 못함(보내기에서 BrokenPipeError를 흉내).
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.wait_closed()

        self.board = FakeBoard(script)
        client = self.client = self.make_client(self.board.port)
        send = client._send

        def broken_send(msg_type, payload=b""):
            if msg_type == sdrp.T_STOP:
                raise BrokenPipeError(32, "Broken pipe (시험)")
            return send(msg_type, payload)

        client._send = broken_send
        client.start()
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        self.assertTrue(client.stop())
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED)
        self.assertEqual(stats["reason"], "정지 요청 중 STOP을 보내지 못함: BrokenPipeError: [Errno 32] Broken pipe (시험)")
        self.assertEqual(stats["detail"], stats["reason"])
        self.assertEqual((stats["link_errors"], stats["unverified_gaps"], stats["format_errors"], stats["connects"]),
                         (1, 1, 0, 1))
        self.assertEqual(self.board.sessions, 1)

    def test_board_finishes_as_stop_is_requested(self):
        # P11: 정지 요청과 거의 같은 때 보드가 ACK(STOP, 0)을 먼저 보냄(STOP을 보내기 전에 도착).
        def script(link, _session):
            link.handshake()
            link.data(0)
            time.sleep(0.5)
            self.client.stop(timeout=0)          # 창의 [정지]와 같은 요청. STOP은 아직 나가지 않았다
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.race_client(script)
        self.assertTrue(wait_until(lambda: not client.running(), 8.0))
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED)
        self.assertEqual(stats["reason"], "정지 요청 중 보드가 전송을 끝냄")
        self.assertEqual((stats["link_errors"], stats["unverified_gaps"], stats["format_errors"], stats["connects"]),
                         (0, 0, 0, 1))
        self.assertEqual(self.board.sessions, 1)

    def test_board_closes_as_stop_is_requested(self):
        # P12: 정지 요청과 거의 같은 때 보드가 연결을 닫음(STOP을 보내기 전에 EOF).
        def script(link, _session):
            link.handshake()
            link.data(0)
            time.sleep(0.5)
            self.client.stop(timeout=0)
            link.conn.shutdown(socket.SHUT_WR)
            link.wait_closed()

        client = self.race_client(script)
        self.assertTrue(wait_until(lambda: not client.running(), 8.0))
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED)
        self.assertEqual(stats["reason"], "정지 요청 중 보드가 연결을 닫음")
        self.assertEqual((stats["link_errors"], stats["unverified_gaps"], stats["format_errors"], stats["connects"]),
                         (1, 1, 0, 1))
        self.assertEqual(self.board.sessions, 1)

    def test_format_error_as_stop_is_requested(self):
        # P12와 같은 경로의 다른 끝: 정지 요청 뒤 STOP을 보내기 전에 형식이 틀린 메시지가 옴. 형식 오류 1,
        # 미확인 구간 1(viewer-core와 같음)이고 끝난 상태는 "정지", 이유가 남는다.
        def script(link, _session):
            link.handshake()
            link.data(0)
            time.sleep(0.5)
            self.client.stop(timeout=0)
            link.conn.sendall(b"SDR\x00" + sdrp.pack_msg(sdrp.T_DATA, 3, data_payload(PKT))[4:])
            link.wait_closed()

        client = self.race_client(script)
        self.assertTrue(wait_until(lambda: not client.running(), 8.0))
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED)
        self.assertTrue(stats["reason"].startswith("정지 요청 중 형식 오류: magic"), stats["reason"])
        self.assertEqual((stats["link_errors"], stats["unverified_gaps"], stats["format_errors"], stats["connects"]),
                         (0, 1, 1, 1))
        self.assertEqual(self.board.sessions, 1)

    def test_board_finishes_without_stop_request(self):
        # 정지를 요청하지 않았으면 보드가 끝낸 이유는 viewer-core와 같다("보드가 전송을 끝냄").
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: not client.running()))
        stats = client.stats()
        self.assertEqual((stats["state"], stats["reason"], stats["detail"]),
                         (icd.STOPPED, "보드가 전송을 끝냄", "보드가 전송을 끝냄"))
        self.assertEqual(stats["board_fault_status"], 0)

    # ---- viewer-fault: 보드가 장애로 전송을 끝냄(STOP을 보내기 전의 ACK(STOP), status ≠ 0) --------------
    # 팀 펌웨어 소스(aa2e848)에서 읽은 경우: 수집 경로 넘침, DMA 보충 늦음, 0.5초 무진행, 64 MiB 링 가득 -> −5.
    # 보드에서 본 것이 아니다. ICD v1.0은 ACK(STOP)의 status ≠ 0을 정하지 않았다(docs/interface.md 5, 6번).

    def check_board_fault(self, status, name):
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.data(PKT)
            link.ack(sdrp.T_STOP, status)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: not client.running()))
        time.sleep(0.5)                          # 다시 접속했다면 이 사이에 접속이 는다(RECONNECT_S 0.1)
        stats = client.stats()
        reason = "보드가 장애로 전송을 끝냄: {} ({})".format(name, status)
        self.assertEqual((stats["state"], stats["reason"], stats["detail"]), (icd.STOPPED, reason, reason))
        self.assertEqual((stats["link_errors"], stats["unverified_gaps"], stats["format_errors"], stats["connects"]),
                         (0, 0, 0, 1))
        self.assertEqual((stats["samples"], stats["data_msgs"], stats["lost_samples"]), (2 * PKT, 2, 0))
        self.assertEqual(stats["board_fault_status"], status)
        self.assertEqual(self.board.sessions, 1)
        self.assertEqual([item[0] for item in self.board.links[0].received], [sdrp.T_CONFIG, sdrp.T_START])
        np.testing.assert_array_equal(client.latest(2 * PKT), ramp(0, 2 * PKT)[:, 0, :])   # 받아 둔 샘플은 그대로다

    def test_f1_board_ends_with_fault(self):
        self.check_board_fault(sdrp.ST_EIO, "EIO")

    def test_f3_board_ends_with_unknown_status(self):
        self.check_board_fault(-7, "알 수 없는 오류")

    def test_f3_board_ends_with_other_known_status(self):
        # 이유 글자는 status의 값에 따라 가르지 않는다(설계 "승인 때 확인할 것").
        self.check_board_fault(sdrp.ST_EINVAL, "EINVAL")

    def test_f2_board_fault_as_stop_is_requested(self):
        # 정지 요청과 거의 같은 때 보드가 ACK(STOP, −5)를 먼저 보냄(STOP을 보내기 전에 도착).
        def script(link, _session):
            link.handshake()
            link.data(0)
            time.sleep(0.5)
            self.client.stop(timeout=0)
            link.ack(sdrp.T_STOP, sdrp.ST_EIO)
            link.wait_closed()

        client = self.race_client(script)
        self.assertTrue(wait_until(lambda: not client.running(), 8.0))
        stats = client.stats()
        self.assertEqual(stats["state"], icd.STOPPED)
        self.assertEqual(stats["reason"], "정지 요청 중 보드가 장애로 전송을 끝냄: EIO (-5)")
        self.assertEqual((stats["link_errors"], stats["unverified_gaps"], stats["format_errors"], stats["connects"]),
                         (0, 0, 0, 1))
        self.assertEqual(stats["board_fault_status"], sdrp.ST_EIO)
        self.assertEqual(self.board.sessions, 1)
        self.assertEqual([item[0] for item in self.board.links[0].received], [sdrp.T_CONFIG, sdrp.T_START])

    def test_f7_fault_status_is_zero_otherwise(self):
        # 보드가 status 0으로 끝냈거나 요청한 정지의 ACK(STOP)이 오류여도 board_fault_status는 0이다.
        def script(link, _session):
            link.handshake()
            link.data(0)
            link.wait_stop()
            link.ack(sdrp.T_STOP, sdrp.ST_EIO)
            link.wait_closed()

        client = self.start(script)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        self.assertTrue(client.stop())
        stats = client.stats()
        self.assertEqual((stats["state"], stats["reason"]), (icd.STOPPED, "ACK(STOP) 받음, status EIO (-5)"))
        self.assertEqual(stats["board_fault_status"], 0)

    def test_notice_and_reason(self):
        # 안내 글자(notice: 접속 중인 주소)와 끝난 이유(reason)를 나눠 보관한다. detail은 reason, 없으면 notice.
        port = free_port()
        seen = []
        client = self.client = self.make_client(port, on_state=lambda state: seen.append(self.client.stats()))
        stats = client.stats()
        self.assertEqual((stats["notice"], stats["reason"], stats["detail"]), ("", "", ""))
        client.start()
        self.assertTrue(wait_until(lambda: client.stats()["link_errors"] >= 1, 10.0))
        self.assertTrue(client.stop(timeout=5.0))
        connecting = [st for st in seen if st["state"] == icd.CONNECTING][0]
        self.assertEqual((connecting["notice"], connecting["reason"]), ("127.0.0.1:{}".format(port), ""))
        self.assertEqual(connecting["detail"], connecting["notice"])
        failed = [st for st in seen if st["state"] == icd.DISCONNECTED][0]
        self.assertEqual(failed["notice"], "")
        self.assertTrue(failed["reason"])                     # 접속하지 못한 이유
        self.assertEqual(failed["detail"], failed["reason"])
        stats = client.stats()
        self.assertEqual((stats["state"], stats["notice"], stats["reason"]), (icd.STOPPED, "", ""))

    def test_on_state_from_receive_thread(self):
        # (2) 바탕: 상태가 바뀔 때마다 수신 스레드에서 on_state를 부른다. 알릴 때 stats()가 이미 그 상태이고
        # (잠금 밖에서 부르므로 stats()를 불러도 막히지 않는다), 끝난 상태를 알릴 때는 running()이 이미 False다.
        seen = []

        def script(link, _session):
            link.handshake()
            link.data(0)
            link.wait_stop()
            link.ack(sdrp.T_STOP)
            link.wait_closed()

        def on_state(state):
            seen.append((state, threading.current_thread().name, self.client.running(), self.client.stats()["state"]))

        client = self.start(script, on_state=on_state)
        self.assertTrue(wait_until(lambda: client.stats()["samples"] == PKT))
        self.assertTrue(client.stop())
        states = [item[0] for item in seen]
        self.assertEqual(states, [icd.CONNECTING, icd.CONFIGURING, icd.RECEIVING, icd.STOPPING, icd.STOPPED])
        self.assertEqual(set(item[1] for item in seen), {"icd-rx"})
        self.assertEqual([item[2] for item in seen], [True, True, True, True, False])
        self.assertEqual([item[3] for item in seen], states)


class ConfigBytesTest(unittest.TestCase):
    def test_config_message_matches_icd_layout(self):
        # 표시기가 보내는 CONFIG가 ICD의 필드 순서와 크기대로인지 바이트로 확인한다.
        seen = {}

        def script(link, _session):
            link.conn.settimeout(5.0)
            seen["raw"] = sdrp.recv_exact(link.conn, 40)
            link.ack(sdrp.T_CONFIG, sdrp.ST_EINVAL)

        board = FakeBoard(script)
        client = icd.IcdClient("127.0.0.1", board.port, CONFIG)
        client.start()
        try:
            self.assertTrue(wait_until(lambda: client.stats()["state"] == icd.REJECTED))
        finally:
            client.stop()
            board.close()
        want = struct.pack("<IBBHII", 0x50524453, 1, 0x10, 0, 0, 24) + struct.pack(
            "<QIIBBhI", 915000000, 1000000, 1000000, 1, 0, -3, PKT)
        self.assertEqual(seen["raw"], want)
        self.assertEqual(board.failures, [])


if __name__ == "__main__":
    unittest.main()
