"""시험 벡터(packet_vectors.json)와 참조 모듈 sdrp.py가 서로 일치하는지 확인한다.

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

with io.open(os.path.join(HERE, "..", "vectors", "packet_vectors.json"), encoding="utf-8") as f:
    VEC = json.load(f)


def unhex(text):
    return binascii.unhexlify(text)


class VectorTest(unittest.TestCase):
    def test_magic(self):
        self.assertEqual(VEC["magic"], sdrp.MAGIC)
        self.assertEqual(struct.pack("<I", sdrp.MAGIC), b"SDRP")

    def test_headers(self):
        self.assertTrue(VEC["headers"])
        for v in VEC["headers"]:
            packed = sdrp.pack_msg(v["type"], v["seq"], b"\0" * v["payload_len"])[:16]
            self.assertEqual(packed, unhex(v["hex"]), v)
            magic, version, msg_type, reserved, seq, length = sdrp.HEADER.unpack(unhex(v["hex"]))
            self.assertEqual((magic, version, msg_type, reserved, seq, length),
                             (sdrp.MAGIC, 1, v["type"], 0, v["seq"], v["payload_len"]))

    def test_bad_headers_differ(self):
        for v in VEC["bad_headers"]:
            magic, version = sdrp.HEADER.unpack(unhex(v["hex"]))[:2]
            self.assertTrue(magic != sdrp.MAGIC or version != sdrp.VERSION, v)

    def test_configs(self):
        keys = ("fc_hz", "fs_hz", "bw_hz", "ch_mask", "gain_mode", "gain_db", "pkt_samples")
        self.assertTrue(VEC["configs"])
        for v in VEC["configs"]:
            fields = dict((k, v[k]) for k in keys)
            self.assertEqual(sdrp.pack_config(**fields), unhex(v["hex"]), v)
            self.assertEqual(sdrp.unpack_config(unhex(v["hex"])), fields)

    def test_starts(self):
        for v in VEC["starts"]:
            self.assertEqual(sdrp.START.pack(v["n_blocks"]), unhex(v["hex"]))

    def test_acks(self):
        for v in VEC["acks"]:
            self.assertEqual(sdrp.pack_ack(v["cmd_type"], v["status"]), unhex(v["hex"]), v)
            self.assertEqual(sdrp.unpack_ack(unhex(v["hex"])), (v["cmd_type"], v["status"]))

    def test_data(self):
        self.assertTrue(VEC["data"])
        for v in VEC["data"]:
            iq = struct.pack("<{}h".format(len(v["iq"])), *v["iq"])
            self.assertEqual(len(v["iq"]), v["n_samples"] * v["num_ch"] * 2)
            self.assertEqual(sdrp.pack_data(v["first_sample"], v["num_ch"], v["n_samples"], iq), unhex(v["hex"]), v)
            first, num_ch, fmt, n, body = sdrp.unpack_data(unhex(v["hex"]))
            self.assertEqual((first, num_ch, fmt, n, body), (v["first_sample"], v["num_ch"], 1, v["n_samples"], iq))


if __name__ == "__main__":
    unittest.main()
