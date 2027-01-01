"""보드 흉내 서버 fw_board.py와 수신 스크립트 rx_rate.py를 시험한다(작업 261205-board-rx, 단위 fw-board).

시험 번호 T1-T14는 docs/aidlc/intents/261205-board-rx/construction/fw-board/design.md의 표와 같다.
T15(명령줄 실행)와 번호 없는 시험(상대가 끊음, 쪼개 보낸 명령, 거듭 보낸 STOP 등)은 구현하면서 더했다.
D3(--backlog-log)은 jetson-lan 설계의 "유선 측정에 더할 것"에서 더했다(2026-12-07).
모두 루프백(127.0.0.1)의 빈 포트를 쓴다. 합성 입력이고, 팀 보드에서 확인한 것이 아니다.

실행(저장소 최상위에서):  python -m unittest discover -s sw/shared/sdrp/tests -v
Python 3.6+ 표준 라이브러리만 쓴다.
"""
import cmath
import contextlib
import io
import json
import math
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SDRP_DIR = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, SDRP_DIR)
import fw_board  # noqa: E402
import rx_rate  # noqa: E402
import sdrp  # noqa: E402

BASE = {"fc_hz": 915000000, "fs_hz": 2560000, "bw_hz": 2000000, "ch_mask": 1, "gain_mode": 0, "gain_db": 0,
        "pkt_samples": 4096}
DROPPED = (ConnectionResetError, ConnectionAbortedError, BrokenPipeError)


def cfg(**changes):
    values = dict(BASE)
    values.update(changes)
    return values


class BoardThread(object):
    """같은 프로세스의 스레드에서 도는 흉내 서버."""

    def __init__(self, **options):
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.bind(("127.0.0.1", 0))
        self.listener.listen(4)
        self.port = self.listener.getsockname()[1]
        self.stop = threading.Event()
        self.out, self.err = io.StringIO(), io.StringIO()
        self.thread = threading.Thread(target=fw_board.serve, args=(
            self.listener, fw_board.Options(**options), self.stop, self.out, self.err))
        self.thread.daemon = True
        self.thread.start()

    def close(self):
        self.stop.set()
        self.thread.join(5.0)
        self.listener.close()

    def summaries(self, count=1, timeout=3.0):
        """FWBOARD 줄을 count개 이상 모일 때까지 기다려 dict 목록으로 돌려준다."""
        deadline = time.time() + timeout
        while True:
            lines = [line for line in self.out.getvalue().splitlines() if line.startswith("FWBOARD ")]
            if len(lines) >= count or time.time() > deadline:
                return [json.loads(line[len("FWBOARD "):]) for line in lines]
            time.sleep(0.02)


class Pc(object):
    """ICD의 PC 쪽. seq를 세고, 받은 seq가 이어지지 않으면 seq_errors에 적는다."""

    def __init__(self, port):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=5.0)
        self.tx_seq = 0
        self.rx_seq = 0
        self.seq_errors = []

    def close(self):
        self.sock.close()

    def send(self, msg_type, payload=b""):
        self.sock.sendall(sdrp.pack_msg(msg_type, self.tx_seq, payload))
        self.tx_seq += 1

    def raw(self, magic=sdrp.MAGIC, version=sdrp.VERSION, msg_type=sdrp.T_STOP, reserved=0, seq=0, length=0,
            payload=b""):
        self.sock.sendall(struct.pack("<IBBHII", magic, version, msg_type, reserved, seq, length) + payload)

    def recv(self):
        msg_type, seq, payload = sdrp.recv_msg(self.sock, 1 << 20)
        if seq != self.rx_seq:
            self.seq_errors.append((seq, self.rx_seq))
        self.rx_seq = seq + 1
        return msg_type, payload

    def ack(self):
        """다음 메시지가 ACK여야 한다. -> (cmd_type, status)"""
        msg_type, payload = self.recv()
        if msg_type != sdrp.T_ACK:
            raise AssertionError("ACK를 기다렸는데 type=0x{:02X}".format(msg_type))
        return sdrp.unpack_ack(payload)

    def next_ack(self):
        """DATA를 건너뛰고 다음 ACK를 받는다. -> (cmd_type, status, 건너뛴 DATA 수)"""
        skipped = 0
        while True:
            msg_type, payload = self.recv()
            if msg_type == sdrp.T_ACK:
                return sdrp.unpack_ack(payload) + (skipped,)
            skipped += 1

    def data(self):
        """다음 메시지가 DATA여야 한다. -> (first_sample, num_ch, fmt, n_samples, iq_bytes)"""
        msg_type, payload = self.recv()
        if msg_type != sdrp.T_DATA:
            raise AssertionError("DATA를 기다렸는데 type=0x{:02X}".format(msg_type))
        return sdrp.unpack_data(payload)

    def config(self, **changes):
        self.send(sdrp.T_CONFIG, sdrp.CONFIG.pack(*[cfg(**changes)[key] for key in (
            "fc_hz", "fs_hz", "bw_hz", "ch_mask", "gain_mode", "gain_db", "pkt_samples")]))
        return self.ack()

    def start(self, n_blocks=0):
        self.send(sdrp.T_START, sdrp.START.pack(n_blocks))
        return self.ack()

    def dropped(self, timeout=2.0):
        """보드가 접속을 끊었는가(RST나 종료). 시간 안에 아무 일도 없으면 False."""
        self.sock.settimeout(timeout)
        try:
            return self.sock.recv(16) == b""
        except DROPPED:
            return True
        except socket.timeout:
            return False

    def silent(self, timeout=0.3):
        """timeout 동안 아무것도 오지 않는가."""
        self.sock.settimeout(timeout)
        try:
            self.sock.recv(16)
            return False
        except socket.timeout:
            return True
        finally:
            self.sock.settimeout(5.0)


def samples(iq_bytes, num_ch):
    """IQ 바이트 -> 채널별 복소수 목록."""
    raw = struct.unpack("<{}h".format(len(iq_bytes) // 2), iq_bytes)
    count = len(raw) // (2 * num_ch)
    return [[complex(raw[2 * (k * num_ch + ch)], raw[2 * (k * num_ch + ch) + 1]) for k in range(count)]
            for ch in range(num_ch)]


class Case(unittest.TestCase):
    OPTIONS = {"no_pace": True}

    def setUp(self):
        self.board = BoardThread(**self.OPTIONS)
        self.addCleanup(self.board.close)
        self.pcs = []

    def pc(self):
        pc = Pc(self.board.port)
        self.pcs.append(pc)
        self.addCleanup(pc.close)
        return pc

    def refused(self):
        """새로 접속하면 끊기는가. 보드가 받자마자 RST로 끊으므로 connect()가 끝나기 전에 끊길 수도 있다.

        그때는 connect()가 ConnectionResetError를 낸다(Jetson Orin에서 3,000번 중 2번, 작업 261230-orin-port).
        """
        try:
            return self.pc().dropped()
        except DROPPED:
            return True

    def assert_tone(self, values, amplitude, turns_per_16):
        """진폭과, 이웃한 샘플 사이의 위상 증가가 맞는지 본다(메시지 경계를 넘어서도)."""
        step = 2 * math.pi * turns_per_16 / 16.0
        for value in values:
            self.assertLessEqual(max(abs(value.real), abs(value.imag)), 2047)
            self.assertAlmostEqual(abs(value), amplitude, delta=1.0)
        for before, after in zip(values, values[1:]):
            self.assertAlmostEqual(cmath.phase(after * before.conjugate() * cmath.exp(-1j * step)), 0.0, delta=0.01)


class TestConfig(Case):
    def test_t1_limits_table(self):
        """T1: CONFIG 경계값(함수). 범위 안은 None, 밖은 이유."""
        inside = [{}, {"fs_hz": 2560000}, {"fs_hz": 25600000, "bw_hz": 25600000},
                  {"ch_mask": 3, "fs_hz": 12800000}, {"ch_mask": 2, "fs_hz": 12800000},
                  {"bw_hz": 200000}, {"bw_hz": 2560000}, {"fc_hz": 70000000}, {"fc_hz": 6000000000},
                  {"gain_mode": 2}, {"pkt_samples": 1}, {"pkt_samples": 65536}]
        outside = [{"fs_hz": 2559999}, {"fs_hz": 25600001}, {"ch_mask": 3, "fs_hz": 12800001},
                   {"ch_mask": 2, "fs_hz": 12800001}, {"bw_hz": 199999}, {"bw_hz": 2560001},
                   {"fc_hz": 69999999}, {"fc_hz": 6000000001}, {"ch_mask": 0}, {"ch_mask": 4},
                   {"gain_mode": 3}, {"pkt_samples": 0}, {"pkt_samples": 65537}]
        for changes in inside:
            self.assertIsNone(fw_board.check_config(cfg(**changes)), changes)
        for changes in outside:
            self.assertIsNotNone(fw_board.check_config(cfg(**changes)), changes)

    def test_gain_db_is_not_checked(self):
        """이 서버만의 동작: gain_db는 검사하지 않는다(펌웨어는 수동 이득에서 표보다 높으면 -22, 낮으면 -5로 거절한다)."""
        for gain_db in (-32768, 0, 32767):
            self.assertIsNone(fw_board.check_config(cfg(gain_db=gain_db)))

    def test_t1_over_the_wire(self):
        """T1: 범위 밖 CONFIG와 길이가 틀린 CONFIG에 ACK -22, 범위 안에 0."""
        pc = self.pc()
        self.assertEqual(pc.config(), (sdrp.T_CONFIG, sdrp.ST_OK))
        self.assertEqual(pc.config(fs_hz=2559999), (sdrp.T_CONFIG, sdrp.ST_EINVAL))
        self.assertEqual(pc.config(pkt_samples=65537), (sdrp.T_CONFIG, sdrp.ST_EINVAL))
        self.assertEqual(pc.config(gain_mode=3), (sdrp.T_CONFIG, sdrp.ST_EINVAL))
        self.assertEqual(pc.config(bw_hz=2560001), (sdrp.T_CONFIG, sdrp.ST_EINVAL))     # bw_hz > fs_hz
        self.assertEqual(pc.config(pkt_samples=0), (sdrp.T_CONFIG, sdrp.ST_EINVAL))
        self.assertEqual(pc.config(ch_mask=0), (sdrp.T_CONFIG, sdrp.ST_EINVAL))
        self.assertEqual(pc.config(fc_hz=69999999), (sdrp.T_CONFIG, sdrp.ST_EINVAL))
        for length in (23, 25):
            pc.send(sdrp.T_CONFIG, b"\x00" * length)
            self.assertEqual(pc.ack(), (sdrp.T_CONFIG, sdrp.ST_EINVAL))
        self.assertEqual(pc.config(fs_hz=25600000), (sdrp.T_CONFIG, sdrp.ST_OK))
        self.assertEqual(pc.seq_errors, [])
        self.assertIn("ICD_CONFIG fc_hz=915000000 fs_hz=2559999", self.board.err.getvalue())

    def test_t2_start_without_config(self):
        """T2: 설정 없는 START, 길이가 틀린 START, 실패한 CONFIG 뒤의 START는 -22."""
        pc = self.pc()
        self.assertEqual(pc.start(), (sdrp.T_START, sdrp.ST_EINVAL))
        self.assertEqual(pc.config(), (sdrp.T_CONFIG, sdrp.ST_OK))
        pc.send(sdrp.T_START, b"\x00" * 5)
        self.assertEqual(pc.ack(), (sdrp.T_START, sdrp.ST_EINVAL))
        self.assertEqual(pc.config(fs_hz=1), (sdrp.T_CONFIG, sdrp.ST_EINVAL))    # 앞의 설정도 지워진다
        self.assertEqual(pc.start(), (sdrp.T_START, sdrp.ST_EINVAL))
        for length in (0, 3):                                                    # 설정 없음과 길이 틀림이 겹침
            pc.send(sdrp.T_START, b"\x00" * length)
            self.assertEqual(pc.ack(), (sdrp.T_START, sdrp.ST_EINVAL))
        self.assertEqual(pc.config(), (sdrp.T_CONFIG, sdrp.ST_OK))
        pc.send(sdrp.T_CONFIG, b"\x00" * 23)                                     # 길이가 틀린 CONFIG도 설정을 지운다
        self.assertEqual(pc.ack(), (sdrp.T_CONFIG, sdrp.ST_EINVAL))
        self.assertEqual(pc.start(), (sdrp.T_START, sdrp.ST_EINVAL))
        self.assertEqual(pc.seq_errors, [])

    def test_t12_icd_limits(self):
        """T12: 기본(fw)에서는 1 MS/s가 -22."""
        self.assertEqual(self.pc().config(fs_hz=1000000, bw_hz=1000000), (sdrp.T_CONFIG, sdrp.ST_EINVAL))
        self.assertIsNone(fw_board.check_config(cfg(fs_hz=1000000, bw_hz=1000000), "icd"))
        self.assertIsNone(fw_board.check_config(cfg(ch_mask=3, fs_hz=61440000, bw_hz=56000000), "icd"))
        self.assertIsNotNone(fw_board.check_config(cfg(fs_hz=61440001), "icd"))


class TestIcdLimits(Case):
    OPTIONS = {"no_pace": True, "limits": "icd"}

    def test_t12_one_msps_accepted(self):
        """T12: --limits icd이면 1 MS/s를 받는다."""
        pc = self.pc()
        self.assertEqual(pc.config(fs_hz=1000000, bw_hz=1000000), (sdrp.T_CONFIG, sdrp.ST_OK))
        self.assertEqual(pc.start(2), (sdrp.T_START, sdrp.ST_OK))
        self.assertEqual(pc.next_ack(), (sdrp.T_STOP, sdrp.ST_OK, 2))
        self.assertEqual(self.board.summaries()[0]["limits"], "icd")


class TestStream(Case):
    def stream_check(self, pkt_samples):
        pc = self.pc()
        self.assertEqual(pc.config(pkt_samples=pkt_samples), (sdrp.T_CONFIG, sdrp.ST_OK))
        self.assertEqual(pc.start(), (sdrp.T_START, sdrp.ST_OK))
        values = []
        for index in range(5):
            first_sample, num_ch, fmt, n_samples, iq = pc.data()
            self.assertEqual((first_sample, num_ch, fmt, n_samples),
                             (index * pkt_samples, 1, sdrp.FMT_CI16, pkt_samples))
            values += samples(iq, 1)[0]
        pc.send(sdrp.T_STOP)
        self.assertEqual(pc.next_ack()[:2], (sdrp.T_STOP, sdrp.ST_OK))
        self.assert_tone(values, 1024, 1)
        self.assertEqual(pc.seq_errors, [])

    def test_t3_stream_4096(self):
        """T3: pkt_samples 4096. 헤더 값, 12비트 범위, 위상 연속."""
        self.stream_check(4096)

    def test_t3_stream_1000(self):
        """T3: pkt_samples 1000(16의 배수가 아님)에서도 메시지 경계에서 위상이 이어진다."""
        self.stream_check(1000)

    def test_t4_n_blocks_and_restart(self):
        """T4: n_blocks 3 -> DATA 3개 뒤 ACK(STOP, 0). 다시 시작하면 first_sample 0, seq는 이어진다."""
        pc = self.pc()
        pc.config()
        self.assertEqual(pc.start(3), (sdrp.T_START, sdrp.ST_OK))
        self.assertEqual([pc.data()[0] for _ in range(3)], [0, 4096, 8192])
        self.assertEqual(pc.ack(), (sdrp.T_STOP, sdrp.ST_OK))
        self.assertTrue(pc.silent())
        self.assertEqual(pc.start(1), (sdrp.T_START, sdrp.ST_OK))
        self.assertEqual(pc.data()[0], 0)
        self.assertEqual(pc.ack(), (sdrp.T_STOP, sdrp.ST_OK))
        self.assertEqual(pc.seq_errors, [])
        first, second = self.board.summaries(2)
        self.assertEqual((first["end"], first["data_messages"], first["samples_per_channel"]), ("n_blocks", 3, 12288))
        self.assertEqual(second["data_messages"], 1)
        self.assertIn("ICD_STOP status=0 fault=0x00000000 sent_blocks=3 samples_per_channel=12288",
                      self.board.err.getvalue())

    def test_t5_stop(self):
        """T5: 전송 중 STOP -> ACK(STOP, 0) 뒤 DATA 없음. 쉬는 중 STOP -> 0. 페이로드가 있는 STOP -> -22."""
        pc = self.pc()
        pc.send(sdrp.T_STOP)
        self.assertEqual(pc.ack(), (sdrp.T_STOP, sdrp.ST_OK))
        pc.send(sdrp.T_STOP, b"\x00")
        self.assertEqual(pc.ack(), (sdrp.T_STOP, sdrp.ST_EINVAL))
        pc.config()
        pc.start()
        pc.data()
        pc.send(sdrp.T_STOP)
        self.assertEqual(pc.next_ack()[:2], (sdrp.T_STOP, sdrp.ST_OK))
        self.assertTrue(pc.silent())
        self.assertEqual(self.board.summaries()[0]["end"], "stop")

    def test_t5_stop_with_payload_while_streaming(self):
        """T5: 전송 중의 페이로드가 있는 STOP은 -22이고 전송은 이어진다."""
        pc = self.pc()
        pc.config()
        pc.start()
        pc.send(sdrp.T_STOP, b"\x00")
        self.assertEqual(pc.next_ack()[:2], (sdrp.T_STOP, sdrp.ST_EINVAL))
        before = pc.data()[0]
        self.assertEqual(pc.data()[0], before + 4096)
        pc.send(sdrp.T_STOP)
        self.assertEqual(pc.next_ack()[:2], (sdrp.T_STOP, sdrp.ST_OK))

    def test_stop_twice_in_one_write(self):
        """전송 중에 STOP 둘이 한 묶음으로 오면 ACK(STOP)은 하나다(멈추는 중의 STOP에는 답하지 않음)."""
        pc = self.pc()
        pc.config()
        pc.start()
        pc.data()
        pc.sock.sendall(sdrp.pack_msg(sdrp.T_STOP, pc.tx_seq) + sdrp.pack_msg(sdrp.T_STOP, pc.tx_seq + 1))
        pc.tx_seq += 2
        self.assertEqual(pc.next_ack()[:2], (sdrp.T_STOP, sdrp.ST_OK))
        self.assertTrue(pc.silent())
        pc.send(sdrp.T_STOP)                               # 쉬게 된 뒤의 STOP에는 다시 0으로 답한다
        self.assertEqual(pc.ack(), (sdrp.T_STOP, sdrp.ST_OK))
        self.assertEqual(pc.seq_errors, [])

    def test_t6_commands_while_streaming(self):
        """T6: 전송 중 CONFIG, START에 -22, 모르는 종류에 -38. 전송은 이어진다."""
        pc = self.pc()
        pc.send(0x55)
        self.assertEqual(pc.ack(), (0x55, sdrp.ST_ENOSYS))
        pc.config()
        pc.start()
        pc.send(sdrp.T_CONFIG, sdrp.CONFIG.pack(915000000, 2560000, 2000000, 1, 0, 0, 4096))
        self.assertEqual(pc.next_ack()[:2], (sdrp.T_CONFIG, sdrp.ST_EINVAL))
        pc.send(sdrp.T_START, sdrp.START.pack(0))
        self.assertEqual(pc.next_ack()[:2], (sdrp.T_START, sdrp.ST_EINVAL))
        pc.send(0x55, b"\x01\x02")
        self.assertEqual(pc.next_ack()[:2], (0x55, sdrp.ST_ENOSYS))
        pc.send(sdrp.T_CONFIG, b"\x00" * 5)                # 전송 중에는 길이가 틀려도 -22이고 설정은 남는다
        self.assertEqual(pc.next_ack()[:2], (sdrp.T_CONFIG, sdrp.ST_EINVAL))
        pc.send(sdrp.T_START, b"\x00" * 3)
        self.assertEqual(pc.next_ack()[:2], (sdrp.T_START, sdrp.ST_EINVAL))
        before = pc.data()[0]
        self.assertEqual(pc.data()[0], before + 4096)
        pc.send(sdrp.T_STOP)
        self.assertEqual(pc.next_ack()[:2], (sdrp.T_STOP, sdrp.ST_OK))
        self.assertEqual(pc.start(1), (sdrp.T_START, sdrp.ST_OK))      # 전송 중에 거절된 CONFIG는 설정을 지우지 않았다
        self.assertEqual(pc.next_ack(), (sdrp.T_STOP, sdrp.ST_OK, 1))
        self.assertEqual(pc.seq_errors, [])

    def test_t9_two_channels(self):
        """T9: ch_mask 3 -> RX1, RX2 순서로 교차. RX2는 진폭 512, -fs/8. ch_mask 2는 RX2만."""
        pc = self.pc()
        self.assertEqual(pc.config(ch_mask=3, pkt_samples=1000), (sdrp.T_CONFIG, sdrp.ST_OK))
        pc.start(2)
        rx1, rx2 = [], []
        for index in range(2):
            first_sample, num_ch, _fmt, n_samples, iq = pc.data()
            self.assertEqual((first_sample, num_ch, n_samples, len(iq)), (index * 1000, 2, 1000, 8000))
            both = samples(iq, 2)
            rx1 += both[0]
            rx2 += both[1]
        self.assertEqual(pc.ack(), (sdrp.T_STOP, sdrp.ST_OK))
        self.assert_tone(rx1, 1024, 1)
        self.assert_tone(rx2, 512, -2)
        pc.config(ch_mask=2, pkt_samples=64)
        pc.start(1)
        _first, num_ch, _fmt, _n, iq = pc.data()
        self.assertEqual(num_ch, 1)
        self.assert_tone(samples(iq, 1)[0], 512, -2)


class TestConnection(Case):
    def test_t7_header_errors(self):
        """T7: 헤더가 틀리면 ACK 없이 접속을 끊는다. 그 뒤에도 서버는 새 접속을 받는다."""
        bad = [{"magic": 0x50524400}, {"version": 2}, {"reserved": 1}, {"reserved": 0x0100}, {"seq": 5},
               {"length": 65, "payload": b"\x00" * 65}]
        for fields in bad:
            pc = self.pc()
            pc.raw(**fields)
            self.assertTrue(pc.dropped(), fields)
        self.assertEqual(self.pc().config(), (sdrp.T_CONFIG, sdrp.ST_OK))
        self.assertEqual(self.board.err.getvalue().count("ICD_PROTOCOL_ERROR"), len(bad))

    def test_t7_payload_len_64_is_accepted(self):
        """T7: payload_len 64까지는 끊지 않는다(모르는 종류라 -38)."""
        pc = self.pc()
        pc.send(0x55, b"\x00" * 64)
        self.assertEqual(pc.ack(), (0x55, sdrp.ST_ENOSYS))

    def test_t7_header_error_while_streaming(self):
        """T7: 전송 중의 헤더 오류에도 ACK 없이 끊고 전송을 끝낸다."""
        pc = self.pc()
        pc.config()
        pc.start()
        pc.data()
        pc.raw(msg_type=sdrp.T_STOP, seq=99)
        with self.assertRaises((EOFError, OSError)):
            for _ in range(100000):
                msg_type, _payload = pc.recv()
                self.assertEqual(msg_type, sdrp.T_DATA)    # 끊기기 전에 온 것은 DATA뿐이다
        self.assertEqual(self.board.summaries()[0]["end"], "protocol_error")

    def test_split_and_joined_commands(self):
        """명령을 한 바이트씩 보내도, 여러 명령을 한 번에 보내도 같게 처리한다."""
        pc = self.pc()
        for byte in sdrp.pack_msg(sdrp.T_CONFIG, 0, sdrp.CONFIG.pack(915000000, 2560000, 2000000, 1, 0, 0, 256)):
            pc.sock.sendall(bytes(bytearray([byte])))
        pc.tx_seq = 1
        self.assertEqual(pc.ack(), (sdrp.T_CONFIG, sdrp.ST_OK))
        pc.sock.sendall(sdrp.pack_msg(0x55, 1) + sdrp.pack_msg(sdrp.T_START, 2, sdrp.START.pack(2)))
        pc.tx_seq = 3
        self.assertEqual(pc.ack(), (0x55, sdrp.ST_ENOSYS))
        self.assertEqual(pc.ack(), (sdrp.T_START, sdrp.ST_OK))
        self.assertEqual(pc.next_ack(), (sdrp.T_STOP, sdrp.ST_OK, 2))
        self.assertEqual(pc.seq_errors, [])

    def test_t7_second_message_wrong_seq(self):
        """T7: 둘째 메시지의 seq가 이어지지 않아도 끊는다."""
        pc = self.pc()
        pc.config()
        pc.raw(msg_type=sdrp.T_STOP, seq=5)
        self.assertTrue(pc.dropped())

    def test_t8_idle_client_is_replaced(self):
        """T8: 쉬는 접속은 새 접속으로 바뀐다."""
        first = self.pc()
        first.config()
        second = self.pc()
        self.assertEqual(second.config(), (sdrp.T_CONFIG, sdrp.ST_OK))
        self.assertTrue(first.dropped())
        self.assertIn("ICD_REPLACE_IDLE_CLIENT", self.board.err.getvalue())
        self.assertEqual(second.start(1), (sdrp.T_START, sdrp.ST_OK))

    def test_peer_close_ends_stream(self):
        """상대가 끊으면 전송을 멈추고, 다음 접속을 받는다."""
        pc = self.pc()
        pc.config()
        pc.start()
        pc.data()
        pc.close()
        self.assertIn(self.board.summaries()[0]["end"], ("peer_closed", "send_error"))
        self.assertEqual(self.pc().config(), (sdrp.T_CONFIG, sdrp.ST_OK))


class TestPaced(Case):
    OPTIONS = {}

    def test_t8_second_client_while_streaming(self):
        """T8: 전송 중에 온 둘째 접속은 끊기고 첫째는 이어진다."""
        first = self.pc()
        first.config()
        first.start()
        first.data()
        self.assertTrue(self.refused())
        before = first.data()[0]
        self.assertEqual(first.data()[0], before + 4096)
        first.send(sdrp.T_STOP)
        self.assertEqual(first.next_ack()[:2], (sdrp.T_STOP, sdrp.ST_OK))
        self.assertNotIn("ICD_REPLACE_IDLE_CLIENT", self.board.err.getvalue())

    def test_t10_pacing(self):
        """T10: 2.56 MS/s로 3초. 낸 샘플률이 요청의 +-2% 안이고 256 KiB 단위로 나온다."""
        pc = self.pc()
        pc.config()
        pc.start()
        begin = time.perf_counter()
        pc.data()
        first_arrival = time.perf_counter() - begin
        while time.perf_counter() - begin < 3.0:
            pc.data()
        pc.send(sdrp.T_STOP)
        pc.next_ack()
        info = self.board.summaries()[0]
        self.assertTrue(info["paced"])
        self.assertAlmostEqual(info["samples_per_s"] / 2560000.0, 1.0, delta=0.02)
        self.assertGreaterEqual(first_arrival, 0.020)      # 첫 블록(25.6 ms)이 차기 전에는 나오지 않는다
        self.assertFalse(info["ring_would_overflow"])
        self.assertEqual(pc.seq_errors, [])


    def test_d3_backlog_log_is_off_by_default(self):
        """D3(jetson-lan): --backlog-log를 주지 않으면 FW_BACKLOG 줄이 없다."""
        pc = self.pc()
        pc.config()
        pc.start()
        begin = time.perf_counter()
        while time.perf_counter() - begin < 0.5:
            pc.data()
        pc.send(sdrp.T_STOP)
        pc.next_ack()
        self.board.summaries()
        self.assertNotIn("FW_BACKLOG", self.board.err.getvalue())


def backlog_lines(text):
    """FW_BACKLOG 줄을 dict 목록으로. 값이 "-"면 None."""
    rows = []
    for line in text.splitlines():
        if line.startswith("FW_BACKLOG "):
            fields = dict(item.split("=", 1) for item in line[len("FW_BACKLOG "):].split())
            rows.append({key: (None if value == "-" else float(value)) for key, value in fields.items()})
    return rows


class TestBacklogLog(Case):
    """D3(작업 261205-board-rx jetson-lan "유선 측정에 더할 것"): 전송 중 정해 둔 간격마다 밀린 양을 적는다."""
    OPTIONS = {"backlog_log": 0.2}

    def test_d3_backlog_log_lines(self):
        pc = self.pc()
        pc.config()
        pc.start()
        begin = time.perf_counter()
        while time.perf_counter() - begin < 1.1:
            pc.data()
        pc.send(sdrp.T_STOP)
        pc.next_ack()
        info = self.board.summaries()[0]
        rows = backlog_lines(self.board.err.getvalue())
        # 1.1초 남짓 동안 0.2초마다: 약 5줄. 깨어나는 시각의 흔들림을 감안해 4-7줄.
        self.assertGreaterEqual(len(rows), 4, self.board.err.getvalue())
        self.assertLessEqual(len(rows), 7, self.board.err.getvalue())
        payload = 4096 * 4
        # 줄은 0.2초 칸마다 그 칸이 지난 뒤 처음 깨어날 때 나온다. 평균 간격이 0.2초 가까이인지만 본다.
        self.assertAlmostEqual((rows[-1]["t_s"] - rows[0]["t_s"]) / (len(rows) - 1), 0.2, delta=0.05)
        self.assertGreaterEqual(rows[0]["t_s"], 0.2)
        for before, after in zip(rows, rows[1:]):
            self.assertGreater(after["t_s"], before["t_s"])
            self.assertLess(after["t_s"] - before["t_s"], 0.5)
            self.assertAlmostEqual(after["perf_s"] - before["perf_s"], after["t_s"] - before["t_s"], delta=0.002)
            self.assertGreaterEqual(after["data_messages"], before["data_messages"])
        for row in rows:
            self.assertEqual(row["sent_bytes"], row["data_messages"] * payload)
            # 만든 양은 샘플률대로 흐른 양(2.56 MS/s x 4바이트 x t_s)과 같다.
            self.assertAlmostEqual(row["produced_bytes"], 2560000 * 4 * row["t_s"], delta=2560000 * 4 * 0.002)
            self.assertEqual(row["backlog_bytes"], row["produced_bytes"] - row["sent_bytes"])
            # 받는 쪽이 따라오면 밀린 양은 DMA 블록(256 KiB) 하나와 조금 남짓이다. 넉넉히 블록 4개 미만.
            self.assertGreaterEqual(row["backlog_bytes"], 0)
            self.assertLess(row["backlog_bytes"], 4 * fw_board.BLOCK_BYTES)
            self.assertGreaterEqual(row["outq_bytes"], 0)
        self.assertLessEqual(max(row["backlog_bytes"] for row in rows), info["max_backlog_bytes"])

    def test_d3_backlog_log_counts_unsent_queue(self):
        """받는 쪽이 읽지 않으면 밀린 양과(소켓 버퍼가 찬 뒤) 보내지 못한 줄이 는다."""
        pc = self.pc()
        pc.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 65536)
        pc.config()
        pc.start()
        time.sleep(2.5)                     # 읽지 않는다: 10 MB/s x 2.5초는 양쪽 소켓 버퍼보다 크다
        rows = backlog_lines(self.board.err.getvalue())
        self.assertGreaterEqual(len(rows), 8)
        last = rows[-1]
        self.assertGreater(last["outq_bytes"], 0)
        self.assertGreater(last["backlog_bytes"], 4 * fw_board.BLOCK_BYTES)
        self.assertGreater(last["backlog_bytes"], rows[0]["backlog_bytes"])


class TestBacklogLogOption(unittest.TestCase):
    def test_d3_negative_interval_is_rejected(self):
        for value in ("-1", "0.001", "nan"):     # 음수, 너무 짧은 간격(0.01초 미만), 숫자가 아님
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as caught:
                    fw_board.main(["--backlog-log", value])
            self.assertEqual(caught.exception.code, 2, value)


class TestUnpaced(Case):
    def test_t10_no_pace_is_faster(self):
        """T10: --no-pace는 샘플률보다 빨리 보낸다."""
        pc = self.pc()
        pc.config()
        pc.start(2000)
        self.assertEqual(pc.next_ack(), (sdrp.T_STOP, sdrp.ST_OK, 2000))
        info = self.board.summaries()[0]
        self.assertFalse(info["paced"])
        self.assertGreater(info["samples_per_s"], 2 * 2560000)


class TestInjected(Case):
    OPTIONS = {"no_pace": True, "fail_start": 1, "fault_after": 5}

    def test_t11_fail_start_and_fault(self):
        """T11: 첫 START는 -5, 둘째는 0. DATA 5개 뒤 ACK(STOP, -5)."""
        pc = self.pc()
        pc.config()
        self.assertEqual(pc.start(), (sdrp.T_START, sdrp.ST_EIO))
        self.assertEqual(pc.start(), (sdrp.T_START, sdrp.ST_OK))
        self.assertEqual(pc.next_ack(), (sdrp.T_STOP, sdrp.ST_EIO, 5))
        self.assertEqual(self.board.summaries()[0]["end"], "fault")

    def test_t13_rx_rate_reports_fault(self):
        """T13: 보드가 장애로 끝내면 rx_rate는 4로 끝난다(첫 START의 -5는 2)."""
        argv = ["--port", str(self.board.port), "--duration", "5", "--quiet"]
        code, total = rx_rate.run(rx_rate.parse(argv), io.StringIO())
        self.assertEqual((code, total["rejected_status"], total["stop_status"]), (2, sdrp.ST_EIO, None))
        code, total = rx_rate.run(rx_rate.parse(argv), io.StringIO())
        self.assertEqual((code, total["stop_status"], total["data_messages"]), (4, sdrp.ST_EIO, 5))
        self.assertFalse(total["stop_sent"])
        self.assertIn("ICD_FAULT reason=0x00000008 sent_blocks=5", self.board.err.getvalue())
        self.assertIn("ICD_STOP status=-5 fault=0x00000008 sent_blocks=5", self.board.err.getvalue())


class TestTools(Case):
    OPTIONS = {}

    def test_t13_rx_rate(self):
        """T13: rx_rate가 끊김 없이 받고, 받은 바이트가 서버의 요약과 같다."""
        out = io.StringIO()
        code, total = rx_rate.run(rx_rate.parse(["--port", str(self.board.port), "--duration", "1.2"]), out)
        info = self.board.summaries()[0]
        self.assertEqual(code, 0, total)
        self.assertEqual((total["gaps"], total["seq_errors"], total["stop_status"]), (0, 0, sdrp.ST_OK))
        self.assertEqual((total["n_samples_mismatch"], total["stop_sent"], total["rejected_status"]), (0, True, None))
        self.assertEqual(total["data_bytes"], info["data_bytes"])
        self.assertEqual(total["samples_per_channel"], info["samples_per_channel"])
        self.assertGreater(total["data_messages"], 100)
        lines = [json.loads(line[len("RXRATE "):]) for line in out.getvalue().splitlines()]
        self.assertEqual(lines[-1]["kind"], "total")
        self.assertEqual(lines[0]["kind"], "second")

    def test_t13_rx_rate_rejected(self):
        """T13: 보드가 설정을 거절하면 2로 끝난다."""
        code, total = rx_rate.run(rx_rate.parse(["--port", str(self.board.port), "--fs", "1000000", "--quiet"]),
                                  io.StringIO())
        self.assertEqual((code, total["rejected_status"]), (2, sdrp.ST_EINVAL))
        self.assertIn("CONFIG", total["error"])

    def test_t13_rx_rate_blocks(self):
        """T13: --blocks N이면 STOP을 보내지 않고 보드의 ACK(STOP)으로 끝난다."""
        code, total = rx_rate.run(rx_rate.parse(
            ["--port", str(self.board.port), "--blocks", "40", "--pkt-samples", "1000", "--quiet"]), io.StringIO())
        self.assertEqual((code, total["data_messages"], total["samples_per_channel"]), (0, 40, 40000), total)
        self.assertEqual((total["gaps"], total["seq_errors"], total["stop_sent"]), (0, 0, False))

    def test_t13_rx_rate_bad_option(self):
        """T13: ICD의 칸에 들어가지 않는 옵션은 접속하지 않고 끝난다."""
        for argv in (["--gain-db", "40000"], ["--pkt-samples", "-1"], ["--fs", "5000000000"], ["--pkt-samples", "0"]):
            with self.assertRaises(SystemExit) as caught:
                with contextlib.redirect_stderr(io.StringIO()):
                    rx_rate.parse(["--port", str(self.board.port)] + argv)
            self.assertEqual(caught.exception.code, 2, argv)
        self.assertNotIn("ICD_CONNECT", self.board.err.getvalue())

    def test_t13_rx_rate_no_server(self):
        """T13: 접속하지 못하면 3으로 끝난다."""
        spare = socket.socket()
        spare.bind(("127.0.0.1", 0))
        port = spare.getsockname()[1]
        spare.close()
        code, total = rx_rate.run(rx_rate.parse(["--port", str(port), "--quiet"]), io.StringIO())
        self.assertEqual(code, 3, total)

    def test_t14_reference_pc_client(self):
        """T14: 참조 클라이언트 pc_client.py(가져온 파일, 고치지 않음)가 흉내 서버에서 정상 종료한다."""
        folder = tempfile.mkdtemp(prefix="fw_board_test_")
        self.addCleanup(shutil.rmtree, folder, True)
        proc = subprocess.Popen(
            [sys.executable, os.path.join(SDRP_DIR, "pc_client.py"), "--host", "127.0.0.1",
             "--port", str(self.board.port), "--fs", "2560000", "--bw", "2000000", "--ch-mask", "1",
             "--pkt-samples", "4096", "--blocks", "4", "--output", folder],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        output = proc.communicate(timeout=30)[0]
        self.assertEqual(proc.returncode, 0, output)
        with io.open(os.path.join(folder, "capture.json"), encoding="utf-8") as f:
            meta = json.load(f)
        self.assertEqual((meta["blocks"], meta["first_sample_gaps"], meta["seq_errors"]), (4, 0, 0))
        peak = meta["first_block"][0]
        self.assertAlmostEqual(peak["peak_hz"], 2560000 / 16.0, delta=1.0)
        self.assertAlmostEqual(peak["peak_amplitude"], 1024, delta=1.0)


class TestCommandLine(unittest.TestCase):
    def test_t15_command_line_once(self):
        """T15: 명령줄로 띄운 서버가 --once로 첫 접속 뒤 끝나고 요약 줄을 낸다."""
        spare = socket.socket()
        spare.bind(("127.0.0.1", 0))
        port = spare.getsockname()[1]
        spare.close()
        proc = subprocess.Popen(
            [sys.executable, os.path.join(SDRP_DIR, "fw_board.py"), "--port", str(port), "--once", "--no-pace"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        try:
            deadline = time.time() + 10.0
            while True:
                try:
                    pc = Pc(port)
                    break
                except OSError:
                    if time.time() > deadline:
                        raise
                    time.sleep(0.1)
            self.assertEqual(pc.config(), (sdrp.T_CONFIG, sdrp.ST_OK))
            self.assertEqual(pc.start(2), (sdrp.T_START, sdrp.ST_OK))
            self.assertEqual(pc.next_ack(), (sdrp.T_STOP, sdrp.ST_OK, 2))
            pc.close()
            out, err = proc.communicate(timeout=10)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()
        self.assertEqual(proc.returncode, 0, err)
        self.assertIn(b"FWBOARD ", out)
        self.assertIn(b"ICD_LISTEN ip=127.0.0.1 port=" + str(port).encode("ascii"), err)
        self.assertIn(b"ICD_START n_blocks=2", err)


if __name__ == "__main__":
    unittest.main()
