"""팀 ICD 확장 제안(실험 기능)의 형식과 계산: DATA를 UDP로도 보내기.

이 저장소에서 만든 파일이다. 가져온 sdrp.py, board_sim.py, pc_client.py와 달리 여기서 고친다.
기준 문서: docs/proposals/sdr-icd-udp-draft.md
  - 6절   TRANSPORT (0x13, PC -> 보드, Payload 8 Bytes)
  - 8.1절 TRANSPORT 처리와 값 오류
  - 8.2절 데이터그램 크기 (UDP 데이터그램 하나 = DATA 메시지 하나, 1,472 Bytes 이하)
  - 8.3절 UDP로 보내는 DATA의 seq
기본 전송은 TCP이고, 팀이 확장을 다르게 정하면 그에 맞춘다.
Python 3.6+ 표준 라이브러리와 같은 폴더의 sdrp.py만 쓴다 (Jetson Nano 2GB의 Python 3.6.9, Windows PC 공통).
"""
import struct

import sdrp

T_TRANSPORT = 0x13
TYPE_NAME = dict(sdrp.TYPE_NAME)   # sdrp.TYPE_NAME은 바꾸지 않는다
TYPE_NAME[T_TRANSPORT] = "TRANSPORT"

DT_TCP, DT_UDP = 0, 1              # data_transport 값

# "<"는 Little-endian + 패딩 없음. 문자 하나가 제안 6절 필드 정의 표의 한 행이다.
TRANSPORT = struct.Struct("<BBHI")  # data_transport, reserved0, udp_port, reserved1
TRANSPORT_SIZE = TRANSPORT.size
assert TRANSPORT_SIZE == 8
_TRANSPORT_KEYS = ("data_transport", "reserved0", "udp_port", "reserved1")

# IPv4에서 이더넷 MTU 1500 - IP 헤더 20 - UDP 헤더 8. IP 조각내기를 피하는 크기다.
UDP_MAX_DATAGRAM = 1472
DATA_OVERHEAD = sdrp.HEADER.size + sdrp.DATA_HEAD.size   # 공통 헤더 16 + DATA 머리 16
assert DATA_OVERHEAD == 32

SEQ_MOD = 1 << 32
_SEQ_HALF = 1 << 31


def pack_transport(data_transport, udp_port):
    """TRANSPORT Payload 8 Bytes를 만든다. reserved0, reserved1은 0으로 채운다.

    필드의 범위(0-255, 0-65535)만 검사하고(struct.error) 값의 뜻은 보지 않는다.
    시험에서 잘못된 TRANSPORT를 만들 수 있게 하려는 것이다. 값의 검사는 check_transport.
    """
    return TRANSPORT.pack(data_transport, 0, udp_port, 0)


def unpack_transport(payload):
    """TRANSPORT Payload 8 Bytes -> dict. 값은 검사하지 않는다(check_transport).

    길이가 8이 아니면 sdrp.ProtocolError. 보드 역할을 하는 쪽은 길이가 틀린 TRANSPORT에 연결을 닫지 않고
    -22로 답해야 하므로(제안 8.1) 이 함수를 부르기 전에 길이를 본다.
    """
    if len(payload) != TRANSPORT_SIZE:
        raise sdrp.ProtocolError("TRANSPORT payload_len {} != {}".format(len(payload), TRANSPORT_SIZE))
    return dict(zip(_TRANSPORT_KEYS, TRANSPORT.unpack(payload)))


def check_transport(fields):
    """TRANSPORT의 값 오류 검사(제안 8.1) -> (status, reason). 처음 걸린 이유 하나만 돌려준다.

    길이, 전송 중, 데이터그램 크기 한도, UDP 송신 준비처럼 연결 상태에 따라 달라지는 검사는
    보드 역할을 하는 쪽이 한다.
    """
    data_transport = fields["data_transport"]
    if data_transport not in (DT_TCP, DT_UDP):
        return sdrp.ST_EINVAL, "data_transport는 0(TCP) 또는 1(UDP)"
    if fields["reserved0"] != 0 or fields["reserved1"] != 0:
        return sdrp.ST_EINVAL, "reserved0, reserved1은 0"
    if data_transport == DT_UDP and fields["udp_port"] == 0:
        return sdrp.ST_EINVAL, "UDP는 udp_port 1-65535"
    if data_transport == DT_TCP and fields["udp_port"] != 0:
        return sdrp.ST_EINVAL, "TCP는 udp_port 0"
    return sdrp.ST_OK, ""


def max_pkt_samples(num_ch):
    """UDP 모드에서 쓸 수 있는 pkt_samples의 상한(제안 8.2). 1채널 360, 2채널 180.

    num_ch는 전송 채널 수다(ch_mask 1, 2 -> 1, 3 -> 2. len(sdrp.channels_of(ch_mask))).
    """
    if num_ch not in (1, 2):
        raise ValueError("num_ch는 1 또는 2여야 합니다: {!r}".format(num_ch))
    return (UDP_MAX_DATAGRAM - DATA_OVERHEAD) // (4 * num_ch)


def data_message_size(pkt_samples, num_ch):
    """DATA 메시지 하나의 바이트 수: 공통 헤더 16 + DATA 머리 16 + pkt_samples * num_ch * 4."""
    return DATA_OVERHEAD + pkt_samples * num_ch * 4


def judge_seq(seq, expected):
    """UDP로 받은 DATA의 seq 판정(제안 8.3) -> (accept, lost, next_expected).

    d = (seq - expected) mod 2^32
      d == 0         -> (True, 0, seq + 1)     정상
      1 <= d < 2^31  -> (True, d, seq + 1)     앞의 d개를 아직 못 받음. d개를 손실로 세고 받는다
      d >= 2^31      -> (False, 0, expected)   늦게 왔거나 중복. 버린다
    next_expected도 2^32에서 0으로 돌아간다. 셈(잃은 데이터그램, 늦게 옴·중복)은 부르는 쪽이 한다.
    START마다 첫 기대값은 0이다.
    """
    d = (seq - expected) % SEQ_MOD
    if d >= _SEQ_HALF:
        return False, 0, expected
    return True, d, (seq + 1) % SEQ_MOD
