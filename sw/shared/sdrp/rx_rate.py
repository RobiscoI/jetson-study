"""SDR ICD v1.0 스트림을 받기만 하고 바이트와 끊김을 세는 수신 스크립트(작업 261205-board-rx, ADR-06).

표시기 없이 "이 길로 얼마까지 받는가"를 잴 때 쓴다. DATA의 헤더만 읽어 seq와 first_sample이 이어지는지
확인하고 페이로드는 버린다. numpy와 디스크를 쓰지 않는다.

Python 3.6 문법과 표준 라이브러리, sdrp.py만 쓴다. Windows PC와 젯슨에서 같은 파일을 쓴다.
  python3 rx_rate.py --host 192.168.10.2 --fs 2560000 --duration 10

1초마다, 그리고 끝날 때 표준 출력에 "RXRATE {...}"(JSON) 한 줄을 낸다.
끝나는 값: 0 정상, 2 보드가 거절함, 3 접속이나 형식 오류(--idle-timeout 동안 아무것도 오지 않은 것 포함),
4 보드가 장애로 끝냄(ACK(STOP)의 status가 0이 아님). 옵션이 ICD의 칸에 들어가지 않으면 접속하지 않고 2(argparse).
"""
import argparse
import json
import socket
import struct
import sys
import time

import sdrp

BUFFER_BYTES = 1 << 20
ACK_MAX_PAYLOAD = 64


class Failure(Exception):
    def __init__(self, code, text):
        Exception.__init__(self, text)
        self.code = code


def _command(sock, msg_type, seq, payload, state):
    """명령을 보내고 그 ACK를 받아 status를 돌려준다. 전송 전(시작 전)에만 쓴다."""
    sock.sendall(sdrp.pack_msg(msg_type, seq, payload))
    got_type, got_seq, body = sdrp.recv_msg(sock, ACK_MAX_PAYLOAD)
    if got_seq != state["rx_seq"]:
        state["seq_errors"] += 1
    state["rx_seq"] = (got_seq + 1) & 0xFFFFFFFF
    if got_type != sdrp.T_ACK:
        raise Failure(3, "ACK를 기다렸는데 type=0x{:02X}".format(got_type))
    acked, status = sdrp.unpack_ack(body)
    if acked != msg_type:
        raise Failure(3, "ACK cmd_type=0x{:02X} (기대 0x{:02X})".format(acked, msg_type))
    return status


def run(args, out=None):
    """받고 센다. -> (끝나는 값, 요약 dict)."""
    out = out if out is not None else sys.stdout

    def emit(info):
        print("RXRATE " + json.dumps(info, sort_keys=True), file=out)
        out.flush()

    num_ch = len(sdrp.channels_of(args.ch_mask))
    state = {"rx_seq": 0, "seq_errors": 0}
    total = {"kind": "total", "fs_hz": args.fs, "ch_mask": args.ch_mask, "pkt_samples": args.pkt_samples,
             "data_messages": 0, "data_bytes": 0, "samples_per_channel": 0, "gaps": 0, "seq_errors": 0,
             "n_samples_mismatch": 0, "elapsed_s": 0.0, "samples_per_s": 0.0, "bytes_per_s": 0.0, "cpu_s": 0.0,
             "rejected_status": None,      # CONFIG나 START를 거절한 ACK의 status
             "stop_sent": False,           # 이 스크립트가 STOP을 보냈는가
             "stop_status": None,          # ACK(STOP)의 status
             "error": ""}
    code = 0
    sock = None
    cpu_begin = time.process_time()
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        if args.rcvbuf:               # 접속하기 전에 넣어야 TCP 창 크기에 반영된다
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, args.rcvbuf)
        sock.settimeout(5.0)
        sock.connect((args.host, args.port))
        total["rcvbuf"] = sock.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
        config = sdrp.pack_config(args.fc, args.fs, args.bw, args.ch_mask, args.gain_mode, args.gain_db,
                                  args.pkt_samples)
        for tx_seq, (msg_type, payload) in enumerate(((sdrp.T_CONFIG, config),
                                                      (sdrp.T_START, sdrp.START.pack(args.blocks)))):
            status = _command(sock, msg_type, tx_seq, payload, state)
            if status != sdrp.ST_OK:
                total["rejected_status"] = status
                raise Failure(2, "보드가 {} 거부함: {} ({})".format(
                    sdrp.TYPE_NAME[msg_type], status, sdrp.STATUS_NAME.get(status, "?")))
        tx_seq = 2

        buf = bytearray(BUFFER_BYTES)
        view = memoryview(buf)
        head = bytearray()           # 모으는 중인 헤더(공통 16 B, 그 뒤 DATA 헤더 16 B나 ACK 본문)
        need, stage = sdrp.HEADER.size, 0      # stage 0 공통 헤더, 1 DATA 헤더, 2 ACK 등의 본문
        skip = 0                     # 버릴 페이로드 바이트
        msg_type = length = 0
        expected_first = 0
        first_n = 0                  # 첫 DATA의 샘플 수
        max_data_len = sdrp.DATA_HEAD.size + args.pkt_samples * num_ch * 4
        begin = last_report = last_rx = time.perf_counter()
        first_data = last_data = None
        window_bytes = 0
        stop_sent = False
        finished = False
        sock.settimeout(0.5)
        while not finished:
            now = time.perf_counter()
            if args.blocks == 0 and not stop_sent and now - begin >= args.duration:
                sock.sendall(sdrp.pack_msg(sdrp.T_STOP, tx_seq))     # STOP 뒤에도 이미 보낸 DATA가 더 온다
                stop_sent = total["stop_sent"] = True
            if stop_sent and now - begin >= args.duration + 10.0:
                raise Failure(3, "STOP을 보내고 10초가 지나도록 ACK(STOP)이 오지 않음")
            if not args.quiet and now - last_report >= 1.0:
                emit({"kind": "second", "t_s": round(now - begin, 3),
                      "bytes_per_s": round(window_bytes / (now - last_report), 1),
                      "gaps": total["gaps"], "seq_errors": state["seq_errors"]})
                last_report, window_bytes = now, 0
            try:
                count = sock.recv_into(buf)
            except socket.timeout:
                if time.perf_counter() - last_rx >= args.idle_timeout:
                    raise Failure(3, "{:g}초 동안 아무것도 오지 않음".format(args.idle_timeout))
                continue
            last_rx = time.perf_counter()
            if count == 0:
                raise Failure(3, "보드가 접속을 닫음")
            pos = 0
            while pos < count and not finished:
                if skip:
                    take = min(skip, count - pos)
                    skip -= take
                    pos += take
                    continue
                take = min(need - len(head), count - pos)
                head += view[pos:pos + take]
                pos += take
                if len(head) < need:
                    continue
                if stage == 0:
                    magic, version, msg_type, _reserved, seq, length = sdrp.HEADER.unpack(bytes(head))
                    if magic != sdrp.MAGIC or version != sdrp.VERSION:
                        raise Failure(3, "식별자나 버전이 다름: 0x{:08X}, {}".format(magic, version))
                    if seq != state["rx_seq"]:
                        state["seq_errors"] += 1
                    state["rx_seq"] = (seq + 1) & 0xFFFFFFFF
                    if msg_type == sdrp.T_DATA:
                        if not sdrp.DATA_HEAD.size <= length <= max_data_len:
                            raise Failure(3, "DATA payload_len {}가 16-{} 밖".format(length, max_data_len))
                        stage, need = 1, sdrp.DATA_HEAD.size
                    elif length > ACK_MAX_PAYLOAD:
                        raise Failure(3, "type 0x{:02X}의 payload_len {}".format(msg_type, length))
                    else:
                        stage, need = 2, length
                        if length:
                            head = bytearray()
                            continue
                    if stage == 1:
                        head = bytearray()
                        continue
                if stage == 1:
                    first_sample, got_ch, fmt, n_samples = sdrp.DATA_HEAD.unpack(bytes(head))
                    body = length - sdrp.DATA_HEAD.size
                    if (got_ch, fmt) != (num_ch, sdrp.FMT_CI16) or body != n_samples * got_ch * 4:
                        raise Failure(3, "DATA 헤더가 맞지 않음: num_ch={} fmt={} n_samples={} payload_len={}".format(
                            got_ch, fmt, n_samples, length))
                    if first_sample != expected_first:
                        total["gaps"] += 1
                    if n_samples != args.pkt_samples:
                        total["n_samples_mismatch"] += 1
                    if not total["data_messages"]:
                        first_n = n_samples
                    expected_first = first_sample + n_samples
                    total["data_messages"] += 1
                    total["data_bytes"] += sdrp.HEADER.size + length
                    window_bytes += sdrp.HEADER.size + length
                    last_data = time.perf_counter()
                    first_data = first_data if first_data is not None else last_data
                    skip = body
                else:
                    if msg_type != sdrp.T_ACK:
                        raise Failure(3, "예상하지 않은 type=0x{:02X}".format(msg_type))
                    acked, status = sdrp.unpack_ack(bytes(head))
                    if acked != sdrp.T_STOP:
                        raise Failure(3, "예상하지 않은 ACK cmd_type=0x{:02X} status={}".format(acked, status))
                    total["stop_status"] = status
                    finished = True
                    if status != sdrp.ST_OK:
                        code = 4
                        total["error"] = "보드가 장애로 끝냄: {} ({})".format(
                            status, sdrp.STATUS_NAME.get(status, "?"))
                head = bytearray()
                stage, need = 0, sdrp.HEADER.size
        total["samples_per_channel"] = expected_first
        if first_data is not None and last_data > first_data:
            # 첫 DATA부터 마지막 DATA까지. 첫 메시지의 샘플은 구간 밖이므로 뺀다.
            span = last_data - first_data
            per_message = total["data_bytes"] / float(total["data_messages"])
            total["elapsed_s"] = round(span, 6)
            total["bytes_per_s"] = round((total["data_bytes"] - per_message) / span, 1)
            total["samples_per_s"] = round((expected_first - first_n) / span, 1)
    except Failure as failure:
        code, total["error"] = failure.code, str(failure)
    except (sdrp.ProtocolError, EOFError, OSError) as error:
        code, total["error"] = 3, "{}: {}".format(error.__class__.__name__, error)
    finally:
        if sock is not None:
            sock.close()
    total["seq_errors"] = state["seq_errors"]
    total["cpu_s"] = round(time.process_time() - cpu_begin, 3)      # 이 프로세스가 쓴 CPU 시간
    emit(total)
    return code, total


def parse(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1", help="보드(흉내 서버)의 IPv4 주소")
    parser.add_argument("--port", type=int, default=sdrp.DEFAULT_PORT)
    parser.add_argument("--fc", type=int, default=915000000, help="중심 주파수(Hz)")
    parser.add_argument("--fs", type=int, default=2560000, help="샘플률(Hz)")
    parser.add_argument("--bw", type=int, default=None, help="RF 대역폭(Hz). 기본은 샘플률과 2 MHz 중 작은 값")
    parser.add_argument("--ch-mask", type=int, default=1, choices=(1, 2, 3))
    parser.add_argument("--gain-mode", type=int, default=0, choices=(0, 1, 2))
    parser.add_argument("--gain-db", type=int, default=0)
    parser.add_argument("--pkt-samples", type=int, default=4096)
    parser.add_argument("--blocks", type=int, default=0, help="DATA 개수. 0이면 --duration 뒤에 STOP을 보낸다")
    parser.add_argument("--duration", type=float, default=10.0, help="--blocks 0일 때 STOP까지의 시간(초)")
    parser.add_argument("--rcvbuf", type=int, default=0, help="SO_RCVBUF(바이트). 0이면 바꾸지 않는다")
    parser.add_argument("--idle-timeout", type=float, default=10.0,
                        help="이 시간(초) 동안 아무것도 오지 않으면 3으로 끝낸다")
    parser.add_argument("--quiet", action="store_true", help="1초마다의 줄을 내지 않는다")
    args = parser.parse_args(argv)
    if args.bw is None:
        args.bw = min(args.fs, 2000000)
    try:                              # ICD의 칸(u64, u32, i16)에 들어가는 값인지 접속하기 전에 본다
        sdrp.pack_config(args.fc, args.fs, args.bw, args.ch_mask, args.gain_mode, args.gain_db, args.pkt_samples)
        sdrp.START.pack(args.blocks)
    except struct.error as error:
        parser.error("ICD의 칸에 들어가지 않는 값: {}".format(error))
    if args.pkt_samples < 1:
        parser.error("--pkt-samples는 1 이상")
    return args


def main(argv=None):
    return run(parse(argv))[0]


if __name__ == "__main__":
    sys.exit(main())
