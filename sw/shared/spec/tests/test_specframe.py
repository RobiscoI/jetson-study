"""결과 형식 SPF1(specframe.py)의 시험. 젯슨 -> PC로 가는 바이트의 자리와 검사를 본다.

칸의 자리(offset)와 크기는 docs/interface.md "스펙트럼 결과 (젯슨 → PC)"의 표를 여기에 따로 옮겨 적었다.
specframe.py의 구조체를 쓰지 않는 까닭: 같은 실수를 양쪽이 함께 하면 왕복 시험만으로는 알 수 없다.

실행(저장소 최상위에서):  python -m unittest discover -s sw/shared/spec/tests -v
"""
import os
import struct
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import specframe  # noqa: E402

NFFT = 8
# 칸마다 서로 다른 값을 넣는다. 두 칸의 자리가 바뀌면 시험이 알아챈다. u64 칸에는 32비트를 넘는 값을 넣는다.
FIELDS = dict(seq=101, fc_hz=5180000000, fs_hz=2560000, nfft=NFFT, hop=2, frames=62, first_sample=(1 << 40) + 3,
              samples_in=(1 << 41) + 5, frames_done=(1 << 42) + 7, samples_lost=(1 << 43) + 11,
              samples_dropped=(1 << 44) + 13, results_dropped=17, lateness_us=51234, full_scale=2048.0,
              channel=1, state=1, flags=2, t_send_ns=1798000000123456789)
AVG = np.array([-100.0, -90.5, -80.25, -70.0, -6.5, -60.0, -50.0, -40.0])
PEAK = np.array([-90.0, -80.5, -70.25, -60.0, -6.0, -50.0, -40.0, -30.0])
# (칸, 자리, 형식). docs/interface.md의 표.
LAYOUT = (("version", 4, "<H"), ("header_len", 6, "<H"), ("payload_len", 8, "<I"), ("seq", 12, "<I"),
          ("fc_hz", 16, "<Q"), ("fs_hz", 24, "<I"), ("nfft", 28, "<I"), ("hop", 32, "<I"), ("frames", 36, "<I"),
          ("first_sample", 40, "<Q"), ("samples_in", 48, "<Q"), ("frames_done", 56, "<Q"),
          ("samples_lost", 64, "<Q"), ("samples_dropped", 72, "<Q"), ("results_dropped", 80, "<I"),
          ("lateness_us", 84, "<I"), ("full_scale", 88, "<f"), ("n_traces", 92, "<B"), ("channel", 93, "<B"),
          ("state", 94, "<B"), ("flags", 95, "<B"), ("t_send_ns", 96, "<Q"))


def result(**changes):
    return specframe.pack(AVG, PEAK, **dict(FIELDS, **changes))


def status(**changes):
    return specframe.pack(**dict(FIELDS, **changes))


def patched(message, offset, fmt, value):
    """message의 한 칸을 바꾼 사본."""
    data = bytearray(message)
    struct.pack_into(fmt, data, offset, value)
    return bytes(data)


def shaped(nfft, n_traces):
    """nfft와 n_traces만 있을 수 없는 값이고 나머지(payload_len, 전체 길이)는 그에 맞춘 메시지."""
    size = 4 * nfft * n_traces
    head = patched(patched(patched(result(), 28, "<I", nfft), 92, "<B", n_traces), 8, "<I", size)
    return head[:104] + bytes(size)


class TestLayout(unittest.TestCase):
    def test_result_bytes(self):
        """결과 메시지: 칸마다 정해진 자리에 값이 있고, 본문은 float32 평균 다음에 최대 유지."""
        message = result()
        self.assertEqual(len(message), 104 + 4 * 8 * 2)
        self.assertEqual(message[:4], b"SPF1")
        want = dict(FIELDS, version=1, header_len=104, payload_len=64, n_traces=2)
        for name, offset, fmt in LAYOUT:
            self.assertEqual(struct.unpack_from(fmt, message, offset)[0], want[name], name)
        self.assertEqual(list(struct.unpack_from("<8f", message, 104)), list(AVG))
        self.assertEqual(list(struct.unpack_from("<8f", message, 104 + 32)), list(PEAK))

    def test_status_bytes(self):
        """상태만 든 메시지: 머리 104바이트뿐이고 payload_len과 n_traces가 0."""
        message = status(state=2)
        self.assertEqual(len(message), 104)
        self.assertEqual(struct.unpack_from("<I", message, 8)[0], 0)
        self.assertEqual(struct.unpack_from("<B", message, 92)[0], 0)
        self.assertEqual(struct.unpack_from("<B", message, 94)[0], 2)

    def test_4096_point_result_is_32872_bytes(self):
        """4096점 두 선의 크기. docs/chain-budget.md의 데이터량(초당 20장이면 약 0.66 MB/s)이 이 값에서 나온다."""
        line = np.zeros(4096)
        self.assertEqual(len(specframe.pack(line, line, **dict(FIELDS, nfft=4096))), 32872)


class TestRoundTrip(unittest.TestCase):
    def test_result(self):
        header, avg, peak = specframe.unpack(result())
        for name, value in FIELDS.items():
            self.assertEqual(getattr(header, name), value, name)
        self.assertEqual(header.n_traces, 2)
        np.testing.assert_array_equal(avg, AVG.astype(np.float32))
        np.testing.assert_array_equal(peak, PEAK.astype(np.float32))

    def test_status(self):
        header, avg, peak = specframe.unpack(status())
        self.assertEqual((header.n_traces, header.nfft, header.samples_in), (0, NFFT, FIELDS["samples_in"]))
        self.assertIsNone(avg)
        self.assertIsNone(peak)


class TestBadInput(unittest.TestCase):
    def test_unpack_rejects(self):
        """잘린 입력, 틀린 식별자·판·길이, 있을 수 없는 선의 수와 FFT 크기는 FormatError."""
        good = result()
        cases = [
            ("머리보다 짧음", good[:103]),
            ("본문이 잘림", good[:-1]),
            ("뒤에 더 붙음", good + b"\x00"),
            ("magic", b"SPF2" + good[4:]),
            ("version", patched(good, 4, "<H", 2)),
            ("header_len", patched(good, 6, "<H", 96)),
            ("payload_len", patched(good, 8, "<I", 60)),
            ("n_traces 1", shaped(8, 1)),
            ("nfft 0", shaped(0, 2)),
            ("nfft 4", shaped(4, 2)),
            ("2의 거듭제곱이 아닌 nfft", shaped(12, 2)),
            ("너무 큰 nfft", shaped(131072, 2)),
        ]
        for what, data in cases:
            with self.assertRaises(specframe.FormatError, msg=what):
                specframe.unpack(data)

    def test_pack_rejects(self):
        """선의 길이가 nfft와 다르거나 하나만 주면 ValueError. 칸을 빠뜨리면 조용히 0을 쓰지 않고 오류."""
        with self.assertRaises(ValueError):
            specframe.pack(AVG[:7], PEAK, **FIELDS)
        with self.assertRaises(ValueError):
            specframe.pack(AVG, PEAK[:7], **FIELDS)
        with self.assertRaises(ValueError):
            specframe.pack(AVG, None, **FIELDS)
        missing = dict(FIELDS)
        del missing["samples_lost"]
        with self.assertRaises(TypeError):
            specframe.pack(AVG, PEAK, **missing)
        with self.assertRaises(TypeError):
            specframe.pack(AVG, PEAK, typo=1, **FIELDS)


class TestParser(unittest.TestCase):
    """TCP는 메시지를 나누거나 붙여서 전달한다. 어디서 잘려 와도 같은 메시지가 같은 차례로 나와야 한다."""

    STREAM = result(seq=0) + status(seq=1) + result(seq=1, frames=5) + status(seq=2, state=2)

    def check(self, chunks):
        parser = specframe.Parser()
        got = [message for chunk in chunks for message in parser.feed(chunk)]
        self.assertEqual([(h.seq, h.n_traces, h.state) for h, _avg, _peak in got],
                         [(0, 2, 1), (1, 0, 1), (1, 2, 1), (2, 0, 2)])
        self.assertEqual(got[2][0].frames, 5)
        np.testing.assert_array_equal(got[2][2], PEAK.astype(np.float32))

    def test_all_at_once(self):
        self.check([self.STREAM])

    def test_every_chunk_size(self):
        for size in range(1, 180):
            self.check([self.STREAM[i:i + size] for i in range(0, len(self.STREAM), size)])

    def test_message_is_returned_as_soon_as_it_is_complete(self):
        """마지막 바이트가 오기 전에는 내지 않고, 오면 바로 낸다(다음 메시지를 기다리지 않는다)."""
        parser = specframe.Parser()
        message = result()
        self.assertEqual(parser.feed(message[:-1]), [])
        self.assertEqual(len(parser.feed(message[-1:])), 1)

    def test_huge_length_is_refused_at_once(self):
        """깨진 길이를 믿고 오지 않을 본문을 기다리지 않는다. 머리만 보고 바로 거절한다."""
        with self.assertRaises(specframe.FormatError):
            specframe.Parser().feed(shaped(131072, 2)[:104])

    def test_garbage_raises(self):
        """경계를 잃었거나 다른 프로그램에 접속한 경우. 본문을 기다리며 멈춰 있지 않는다."""
        with self.assertRaises(specframe.FormatError):
            specframe.Parser().feed(b"HTTP/1.1 400 Bad Request\r\n" + b"x" * 100)


if __name__ == "__main__":
    unittest.main()
