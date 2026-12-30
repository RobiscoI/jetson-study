"""스펙트럼 결과의 전송 형식 SPF1(젯슨 -> PC)을 만들고 읽는다.

형식의 기준은 docs/interface.md "스펙트럼 결과 (젯슨 → PC)"의 표다. 이 저장소가 정한 형식이고 팀 SDR ICD와는
관계없다. 표를 바꾸면 이 파일과 시험(tests/test_specframe.py), 형식을 쓰는 프로그램을 함께 고친다.

메시지 = 머리 104바이트 + 본문. 모든 값은 리틀 엔디언이고 칸 사이에 빈 자리가 없다.
본문은 float32 avg[nfft](평균), 이어서 float32 peak[nfft](최대 유지). dBFS이고 0 Hz가 nfft // 2 자리다.
상태만 든 메시지는 머리뿐이다.

Python 3.6 문법과 표준 라이브러리, numpy만 쓴다. 젯슨과 PC에서 같은 파일을 쓴다.
"""
import collections
import struct

import numpy as np

MAGIC = b"SPF1"
VERSION = 1
DEFAULT_PORT = 5300          # 5100-5199는 MATLAB SG를 PC 안에서 시험할 때 쓴다(sw/host/matlab-sg/README.md)
NFFT_RANGE = (8, 65536)      # 받는 쪽이 받아들이는 FFT 크기. 깨진 길이로 큰 메모리를 잡지 않게 한다

STATE_CONNECTING, STATE_RECEIVING, STATE_LOST = 0, 1, 2      # 보드에 접속 중, 수신 중, 보드와 끊김
FLAG_GPU = 1                 # 비트 0: GPU로 계산함(0이면 CPU)
FLAG_AFTER_GAP = 2           # 비트 1: 샘플이 끊긴 뒤 첫 결과

# 전송하는 차례 그대로다. 그 앞의 네 칸(magic, version, header_len, payload_len)은 여기서 채우고 검사한다.
Header = collections.namedtuple("Header", (
    "seq", "fc_hz", "fs_hz", "nfft", "hop", "frames",
    "first_sample", "samples_in", "frames_done", "samples_lost", "samples_dropped",
    "results_dropped", "lateness_us", "full_scale", "n_traces", "channel", "state", "flags", "t_send_ns"))
HEADER = struct.Struct("<4sHHI" "IQIIII" "QQQQQ" "IIfBBBBQ")
assert HEADER.size == 104


class FormatError(Exception):
    """SPF1이 아니거나 깨진 메시지. 다음 메시지의 경계를 믿을 수 없으므로 연결을 끊어야 한다."""


def pack(avg=None, peak=None, **fields):
    """메시지 하나를 만든다. avg와 peak(dBFS, 길이 nfft)을 주지 않으면 상태만 든 메시지다.

    fields: Header의 칸에서 n_traces를 뺀 전부. 빠뜨리거나 모르는 이름을 주면 TypeError.
    """
    if (avg is None) != (peak is None):
        raise ValueError("평균과 최대 유지는 함께 주거나 함께 빼야 합니다")
    header = Header(n_traces=0 if avg is None else 2, **fields)
    body = b""
    if avg is not None:
        for line in (avg, peak):
            line = np.asarray(line, dtype="<f4")
            if line.shape != (header.nfft,):
                raise ValueError("선의 모양 {}이 nfft {}와 맞지 않습니다".format(line.shape, header.nfft))
            body += line.tobytes()
    return HEADER.pack(MAGIC, VERSION, HEADER.size, len(body), *header) + body


def unpack_header(data):
    """앞 104바이트를 읽고 검사한다. -> Header. 틀리면 FormatError."""
    if len(data) < HEADER.size:
        raise FormatError("머리 {}바이트가 {}바이트보다 짧음".format(len(data), HEADER.size))
    values = HEADER.unpack_from(data)
    magic, version, header_len, payload_len = values[:4]
    header = Header(*values[4:])
    if magic != MAGIC:
        raise FormatError("magic {!r}이 {!r}과 다름".format(magic, MAGIC))
    if (version, header_len) != (VERSION, HEADER.size):
        raise FormatError("version {}, header_len {}을 모름".format(version, header_len))
    if not NFFT_RANGE[0] <= header.nfft <= NFFT_RANGE[1] or header.nfft & (header.nfft - 1):
        raise FormatError("nfft {}은 {}-{} 사이의 2의 거듭제곱이 아님".format(header.nfft, *NFFT_RANGE))
    if header.n_traces not in (0, 2):
        raise FormatError("n_traces {}은 0이나 2가 아님".format(header.n_traces))
    if payload_len != body_len(header):
        raise FormatError("payload_len {}이 4 x {} x {}와 다름".format(payload_len, header.nfft, header.n_traces))
    return header


def body_len(header):
    """머리 뒤에 오는 본문의 바이트 수."""
    return 4 * header.nfft * header.n_traces


def unpack(data):
    """메시지 하나(앞뒤에 남는 바이트 없음)를 읽는다. -> (Header, avg, peak). 상태만 들었으면 avg와 peak은 None."""
    header = unpack_header(data)
    if len(data) != HEADER.size + body_len(header):
        raise FormatError("메시지 길이 {}이 {} + {}과 다름".format(len(data), HEADER.size, body_len(header)))
    if not header.n_traces:
        return header, None, None
    lines = np.frombuffer(data, dtype="<f4", offset=HEADER.size)
    return header, lines[:header.nfft], lines[header.nfft:]


class Parser(object):
    """소켓에서 받은 바이트를 넣으면 완성된 메시지를 차례로 돌려준다.

    TCP의 recv 한 번은 메시지 하나가 아니다. 메시지가 여러 조각으로 오거나 여럿이 붙어 올 수 있다.
    """

    def __init__(self):
        self._data = bytearray()

    def feed(self, chunk):
        """-> [(Header, avg, peak), ...]. 완성된 것이 없으면 빈 목록. 형식이 틀리면 FormatError."""
        self._data.extend(chunk)
        messages = []
        while len(self._data) >= HEADER.size:
            size = HEADER.size + body_len(unpack_header(self._data))
            if len(self._data) < size:
                break
            messages.append(unpack(bytes(self._data[:size])))
            del self._data[:size]
        return messages
