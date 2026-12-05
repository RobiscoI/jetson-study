"""팀 ICD 확장 제안(실험 기능)의 UDP 형식 코드 sdrp_udp.py를 시험한다.

TRANSPORT는 공유 시험 벡터(packet_vectors.json)의 transports, transport_messages로 확인한다.
MATLAB 쪽(sw/host/matlab-sg/tests/tSdrpPacket.m)이 같은 벡터를 읽는다.
seq 판정은 Python만 쓰므로 이 파일에 표로 둔다.

실행(저장소 최상위에서):  python -m unittest discover -s sw/shared/sdrp/tests -v
Python 3.6+ 표준 라이브러리만 쓴다.
"""
import binascii
import io
import json
import os
import struct
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import sdrp  # noqa: E402
import sdrp_udp  # noqa: E402

with io.open(os.path.join(HERE, "..", "vectors", "packet_vectors.json"), encoding="utf-8") as f:
    VEC = json.load(f)

KEYS = ("data_transport", "reserved0", "udp_port", "reserved1")
TOP = 1 << 32
HALF = 1 << 31


def unhex(text):
    return binascii.unhexlify(text)


class TransportTest(unittest.TestCase):
    def test_constants(self):
        self.assertEqual((sdrp_udp.T_TRANSPORT, sdrp_udp.TRANSPORT_SIZE, sdrp_udp.DT_TCP, sdrp_udp.DT_UDP),
                         (0x13, 8, 0, 1))
        self.assertEqual(sdrp_udp.UDP_MAX_DATAGRAM, 1472)

    def test_vectors(self):
        """맞는 것과 틀린 것을 모두 읽고, 값 검사의 결과가 벡터의 status와 같다."""
        self.assertTrue(VEC["transports"])
        statuses = set()
        for v in VEC["transports"]:
            raw = unhex(v["hex"])
            fields = sdrp_udp.unpack_transport(raw)
            self.assertEqual(fields, dict((k, v[k]) for k in KEYS), v["why"])
            status, reason = sdrp_udp.check_transport(fields)
            self.assertEqual(status, v["status"], v["why"])
            statuses.add(status)
            if v["status"] == sdrp.ST_OK:
                self.assertEqual(reason, "", v["why"])
                self.assertEqual(sdrp_udp.pack_transport(v["data_transport"], v["udp_port"]), raw, v["why"])
            else:
                self.assertTrue(reason, v["why"])
        self.assertEqual(statuses, {sdrp.ST_OK, sdrp.ST_EINVAL})

    def test_messages(self):
        """헤더와 Payload를 이은 메시지가 제안 6절의 예와 같다 (FR-24)."""
        self.assertTrue(VEC["transport_messages"])
        for v in VEC["transport_messages"]:
            payload = sdrp_udp.pack_transport(v["data_transport"], v["udp_port"])
            self.assertEqual(sdrp.pack_msg(sdrp_udp.T_TRANSPORT, v["seq"], payload), unhex(v["hex"]), v["why"])

    def test_example_bytes(self):
        """제안 6절의 예를 벡터 파일을 거치지 않고 한 번 더 적어 확인한다."""
        want = bytes(bytearray([0x53, 0x44, 0x52, 0x50, 0x01, 0x13, 0x00, 0x00,
                                0x00, 0x00, 0x00, 0x00, 0x08, 0x00, 0x00, 0x00,
                                0x01, 0x00, 0x50, 0xC3, 0x00, 0x00, 0x00, 0x00]))
        got = sdrp.pack_msg(sdrp_udp.T_TRANSPORT, 0, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, 50000))
        self.assertEqual(got, want)

    def test_bad_length(self):
        for count in (0, 7, 9):
            with self.assertRaises(sdrp.ProtocolError):
                sdrp_udp.unpack_transport(b"\0" * count)

    def test_pack_range(self):
        for args in ((256, 0), (-1, 0), (1, 65536), (1, -1)):
            with self.assertRaises(struct.error):
                sdrp_udp.pack_transport(*args)

    def test_type_name(self):
        self.assertEqual(sdrp_udp.TYPE_NAME[0x13], "TRANSPORT")
        self.assertNotIn(0x13, sdrp.TYPE_NAME)   # 가져온 모듈의 표는 그대로다
        for msg_type, name in sdrp.TYPE_NAME.items():
            self.assertEqual(sdrp_udp.TYPE_NAME[msg_type], name)


class LimitTest(unittest.TestCase):
    def test_max_pkt_samples(self):
        self.assertEqual((sdrp_udp.max_pkt_samples(1), sdrp_udp.max_pkt_samples(2)), (360, 180))
        for num_ch in (1, 2):
            top = sdrp_udp.max_pkt_samples(num_ch)
            self.assertEqual(sdrp_udp.data_message_size(top, num_ch), sdrp_udp.UDP_MAX_DATAGRAM)
            self.assertGreater(sdrp_udp.data_message_size(top + 1, num_ch), sdrp_udp.UDP_MAX_DATAGRAM)
        for bad in (0, 3):
            with self.assertRaises(ValueError):
                sdrp_udp.max_pkt_samples(bad)

    def test_limit_from_ch_mask(self):
        """인수는 ch_mask가 아니라 채널 수다. ch_mask 2(RX2만)는 1채널이므로 360이다."""
        got = [sdrp_udp.max_pkt_samples(len(sdrp.channels_of(ch_mask))) for ch_mask in (1, 2, 3)]
        self.assertEqual(got, [360, 360, 180])

    def test_message_size(self):
        # (pkt_samples, 채널 수) -> DATA 메시지 전체 바이트. 마지막은 ICD의 크기 예시(1채널 2,048샘플)
        cases = [((360, 1), 1472), ((361, 1), 1476), ((180, 2), 1472), ((181, 2), 1480), ((2048, 1), 8224)]
        for (pkt_samples, num_ch), size in cases:
            self.assertEqual(sdrp_udp.data_message_size(pkt_samples, num_ch), size)

    def test_size_matches_packed_data(self):
        """계산한 크기가 실제로 만든 DATA 메시지의 길이와 같다."""
        for num_ch in (1, 2):
            n = sdrp_udp.max_pkt_samples(num_ch)
            msg = sdrp.pack_msg(sdrp.T_DATA, 0, sdrp.pack_data(0, num_ch, n, b"\0" * (n * num_ch * 4)))
            self.assertEqual(len(msg), sdrp_udp.data_message_size(n, num_ch))
            self.assertEqual(len(msg), 1472)


class SeqTest(unittest.TestCase):
    def test_table(self):
        # (기대값, 받은 seq) -> (accept, lost, next_expected)
        cases = [
            ((0, 0), (True, 0, 1)),                    # 스트림의 첫 데이터그램
            ((5, 5), (True, 0, 6)),                    # 정상
            ((5, 8), (True, 3, 9)),                    # 5, 6, 7을 아직 못 받음
            ((5, 4), (False, 0, 5)),                   # 늦게 옴
            ((6, 5), (False, 0, 6)),                   # 5를 받은 뒤 5가 다시 옴(중복)
            ((TOP - 1, TOP - 1), (True, 0, 0)),        # 다음 기대값이 0으로 돌아감
            ((TOP - 1, 0), (True, 1, 1)),              # 2^32 - 1을 잃고 0을 받음
            ((TOP - 2, 1), (True, 3, 2)),              # 2^32 - 2, 2^32 - 1, 0을 잃음
            ((0, TOP - 1), (False, 0, 0)),             # 돌아가기 전의 것이 늦게 옴
            ((0, HALF - 1), (True, HALF - 1, HALF)),   # 경계: d = 2^31 - 1은 받음
            ((0, HALF), (False, 0, 0)),                # 경계: d = 2^31은 버림
            ((HALF, 0), (False, 0, HALF)),             # 경계(반대쪽): d = 2^31
            ((HALF + 1, 0), (True, HALF - 1, 1)),      # 경계(반대쪽): d = 2^31 - 1
        ]
        for (expected, seq), want in cases:
            self.assertEqual(sdrp_udp.judge_seq(seq, expected), want, (expected, seq))

    def test_stream(self):
        """FR-16의 T5와 같은 모양: 2^32 - 3부터 6개. 2^32 - 1은 늦게 오고 1은 두 번 온다."""
        sent = [TOP - 3, TOP - 2, TOP - 1, 0, 1, 2]
        arrivals = [sent[0], sent[1], sent[3], sent[2], sent[4], sent[4], sent[5]]
        expected, accepted, lost, late = TOP - 3, 0, 0, 0
        for seq in arrivals:
            accept, count, expected = sdrp_udp.judge_seq(seq, expected)
            if accept:
                accepted += 1
                lost += count
            else:
                late += 1
        self.assertEqual((accepted, lost, late, expected), (5, 1, 2, 3))

    def test_far_ahead_first(self):
        """알려진 한계(제안 8.3에 다시 맞추는 규칙이 없음)를 그대로 적어 둔다.

        멀리 앞선 seq 7이 먼저 오면 7개를 손실로 세고, 뒤따르는 0-6은 늦게 옴으로, 7은 중복으로 버린다.
        8, 9는 받는다. 앞 스트림의 데이터그램이 섞이지 않게 하는 것은 받는 쪽의 일이다(제안 8.6).
        """
        expected, accepted, lost, late = 0, 0, 0, 0
        for seq in [7] + list(range(10)):
            accept, count, expected = sdrp_udp.judge_seq(seq, expected)
            if accept:
                accepted += 1
                lost += count
            else:
                late += 1
        self.assertEqual((accepted, lost, late, expected), (3, 7, 8, 10))

    def test_no_loss_stream(self):
        """빠짐없이 온 스트림은 손실도 늦게 옴도 0이다. 2^32를 넘겨도 같다."""
        expected, lost, late = TOP - 500, 0, 0
        for k in range(1000):
            accept, count, expected = sdrp_udp.judge_seq((TOP - 500 + k) % TOP, expected)
            lost += count
            late += 0 if accept else 1
        self.assertEqual((lost, late, expected), (0, 0, 500))


if __name__ == "__main__":
    unittest.main()
