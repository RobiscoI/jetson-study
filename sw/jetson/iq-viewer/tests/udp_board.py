"""UDP 시험 상대(작업 261205 FR-25, ADR-02). Python 3.6.9와 3.12, 표준 라이브러리, numpy, sdrp, sdrp_udp만 쓴다.

두 가지로 쓴다.

1. 단위 시험의 대본 상대: test_client.py의 FakeBoard, Link를 불러 넓힌다(그 파일은 고치지 않음).
   board = UdpBoard(script)            # script(link, 접속 번호), link는 UdpLink
   link.handshake()                    # CONFIG, TRANSPORT, START에 답한다
   link.udp_data(seq, first_sample)    # DATA 하나를 데이터그램 하나로

2. 혼자 도는 보드(측정용, 실제 SG가 UDP를 보내기 전까지의 상대):
   python3 udp_board.py --bind 0.0.0.0 --port 5000 [--once] [--duration 초] [--tick 0.01]
   CONFIG, TRANSPORT, START, STOP에 답하고, fs_hz에 맞춰 --tick(기본 10 ms) 분량씩 DATA를 UDP(TRANSPORT가 없으면
   TCP)로 보낸다. 신호는 고정 톤(약 fs/10, -10 dBFS). 제때 못 보낸 샘플은 건너뛰지 않고 몰아 보낸다.
   스트림이 끝날 때마다 "BOARD {...}" 한 줄(JSON)을 출력한다.

이 파일의 보드는 시험용이다. 팀 SDR 보드나 SG의 동작을 흉내 내지 않는다(SG의 UDP 송신은 작업 단위 sg-udp).
"""
import argparse
import json
import os
import select
import socket
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from test_client import PKT, FakeBoard, Link, data_payload  # noqa: E402  (iqviewer와 sdrp 경로도 준비한다)
import sdrp  # noqa: E402
import sdrp_udp  # noqa: E402

UDP_ALT_SOURCE = "127.0.0.2"     # 보드가 아닌 출발지(시험)


class UdpLink(Link):
    """모의 보드 쪽의 연결 하나와 그 연결의 UDP 송신."""

    def __init__(self, conn):
        super(UdpLink, self).__init__(conn)
        self.board_ip = conn.getsockname()[0]
        self.peer_ip = conn.getpeername()[0]
        self.udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.udp.bind((self.board_ip, 0))    # 출발지 = 보드의 TCP 주소(제안 8.4의 출발지 검사)
        self.udp_port = None                 # TRANSPORT로 받은 표시기의 포트
        self.transport = None                # TRANSPORT Payload(dict)
        self.sent = 0                        # 보낸 데이터그램 수

    def close_udp(self):
        self.udp.close()

    def recv_transport(self, status=sdrp.ST_OK):
        """TRANSPORT를 받아 status로 답한다. -> 받은 TRANSPORT(dict)."""
        msg_type, _seq, payload = self.recv()
        assert msg_type == sdrp_udp.T_TRANSPORT, msg_type
        self.transport = sdrp_udp.unpack_transport(payload)
        self.udp_port = self.transport["udp_port"]
        self.ack(sdrp_udp.T_TRANSPORT, status)
        return self.transport

    def handshake(self, transport_status=sdrp.ST_OK):
        """CONFIG, TRANSPORT, START를 받아 답한다(TRANSPORT는 transport_status). -> 받은 설정.

        transport_status가 0이나 -38이 아니면 표시기는 START를 보내지 않으므로 거기서 돌아온다.
        """
        msg_type, _seq, payload = self.recv()
        assert msg_type == sdrp.T_CONFIG, msg_type
        self.ack(sdrp.T_CONFIG)
        self.recv_transport(transport_status)
        if transport_status not in (sdrp.ST_OK, sdrp.ST_ENOSYS):
            return sdrp.unpack_config(payload)
        msg_type, _seq, payload_start = self.recv()
        assert msg_type == sdrp.T_START, msg_type
        assert payload_start == sdrp.START.pack(0), payload_start
        self.ack(sdrp.T_START)
        return sdrp.unpack_config(payload)

    @staticmethod
    def datagram(seq, first_sample, count=PKT, num_ch=1):
        return sdrp.pack_msg(sdrp.T_DATA, seq, data_payload(first_sample, count, num_ch))

    def udp_raw(self, raw, port=None):
        """바이트열을 그대로 표시기의 UDP 포트(port를 주면 그 포트)로 보낸다."""
        self.udp.sendto(raw, (self.peer_ip, self.udp_port if port is None else port))
        self.sent += 1

    def udp_data(self, seq, first_sample, count=PKT, num_ch=1):
        self.udp_raw(self.datagram(seq, first_sample, count, num_ch))

    def udp_to(self, port, seq, first_sample, count=PKT, num_ch=1):
        """다른 포트(앞 스트림의 포트 등)로 DATA를 보낸다."""
        self.udp_raw(self.datagram(seq, first_sample, count, num_ch), port)

    def udp_from(self, ip, raw):
        """다른 출발지 IP에서 보낸다."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind((ip, 0))
            sock.sendto(raw, (self.peer_ip, self.udp_port))
        finally:
            sock.close()


class UdpBoard(FakeBoard):
    """접속마다 UdpLink를 만들어 script(link, 접속 번호)를 실행하는 모의 보드."""

    def __init__(self, script, port=0):
        self.udp_links = []

        def wrapped(link, session):
            ulink = UdpLink(link.conn)
            self.udp_links.append(ulink)
            try:
                script(ulink, session)
            finally:
                ulink.close_udp()

        super(UdpBoard, self).__init__(wrapped, port)


# ---- 혼자 도는 보드(측정용) ------------------------------------------------------------

TICK_S = 0.01                    # 기본: 10 ms마다 보낼 분량을 본다(--tick)
TONE_LEVEL = 10 ** (-10 / 20.0)  # -10 dBFS


def tone_table(pkt_samples, num_ch, blocks=64):
    """블록 blocks개 길이의 톤 표(int16, (blocks * pkt, num_ch, 2)). 표 끝에서 위상이 이어진다(약 fs/10)."""
    length = pkt_samples * blocks
    k = max(1, int(round(length / 10.0)))
    phase = 2 * np.pi * k * np.arange(length) / length
    amp = TONE_LEVEL * 32767
    out = np.empty((length, num_ch, 2), dtype="<i2")
    for ch in range(num_ch):
        out[:, ch, 0] = np.round(amp * np.cos(phase))
        out[:, ch, 1] = np.round(amp * np.sin(phase))
    return out, blocks


class Stream(object):
    """스트림 하나(START부터 STOP까지)의 송신 상태."""

    def __init__(self, config, udp_target, tick_s=TICK_S):
        self.tick_s = tick_s
        self.fs = config["fs_hz"]
        self.pkt = config["pkt_samples"]
        self.num_ch = len(sdrp.channels_of(config["ch_mask"]))
        self.table, self.blocks = tone_table(self.pkt, self.num_ch)
        self.udp_target = udp_target     # (ip, port) 또는 None(TCP)
        self.t0 = time.perf_counter()     # 송신 시계. Windows의 monotonic은 15.6 ms 단위라 쓰지 않는다
        self.next_tick = self.t0
        self.sent_blocks = 0
        self.ticks = 0                   # 보낸 차례 수
        self.max_burst = 0               # 한 차례에 보낸 최대 블록 수
        self.per_tick = self.fs * tick_s / float(self.pkt)   # 제때라면 한 차례에 보낼 블록 수
        self.late_ticks = 0              # 한 차례 분량의 두 배보다 많이 몰아 보낸 차례 수(한 차례 넘게 밀림)
        self.send_errors = 0

    def due_blocks(self, now):
        return int((now - self.t0) * self.fs) // self.pkt

    def payload(self, index):
        start = (index % self.blocks) * self.pkt
        iq = self.table[start:start + self.pkt]
        return sdrp.pack_data(index * self.pkt, self.num_ch, self.pkt, iq.tobytes())

    def summary(self, transport):
        elapsed = time.perf_counter() - self.t0
        return {"transport": transport, "datagrams_or_msgs": self.sent_blocks,
                "samples": self.sent_blocks * self.pkt, "elapsed_s": round(elapsed, 3), "tick_s": self.tick_s,
                "ticks": self.ticks, "per_tick": round(self.per_tick, 1),
                "mean_burst": round(self.sent_blocks / float(max(self.ticks, 1)), 1),
                "max_burst": self.max_burst, "late_ticks": self.late_ticks, "send_errors": self.send_errors,
                "fs_hz": self.fs, "pkt_samples": self.pkt, "num_ch": self.num_ch}


def serve_connection(conn, args):
    """연결 하나를 처리한다. -> 끝난 스트림들의 요약 목록."""
    conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    board_ip = conn.getsockname()[0]
    peer_ip = conn.getpeername()[0]
    udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    udp.bind((board_ip, 0))
    tx_seq = [0]
    config = None
    udp_port = None
    stream = None
    udp_seq = 0
    summaries = []

    def send(msg_type, payload=b""):
        conn.sendall(sdrp.pack_msg(msg_type, tx_seq[0], payload))
        tx_seq[0] = (tx_seq[0] + 1) & 0xFFFFFFFF

    def ack(cmd_type, status):
        send(sdrp.T_ACK, sdrp.pack_ack(cmd_type, status))

    try:
        while True:
            if stream is not None:
                # 다음 차례까지 time.sleep으로 쉰다(Windows의 select 대기는 시스템 타이머 간격(15.6 ms)에 묶일 수 있음).
                wait = stream.next_tick - time.perf_counter()
                if wait > 0:
                    time.sleep(wait)
                stream.next_tick = max(stream.next_tick + stream.tick_s, time.perf_counter())
                ready = select.select([conn], [], [], 0)[0]
            else:
                ready = select.select([conn], [], [], 0.5)[0]
            if ready:
                conn.settimeout(5.0)
                msg_type, _seq, payload = sdrp.recv_msg(conn, 64)
                if msg_type == sdrp.T_CONFIG:
                    if stream is not None:
                        ack(sdrp.T_CONFIG, sdrp.ST_EINVAL)
                        continue
                    config = sdrp.unpack_config(payload)
                    bad = (config["ch_mask"] not in (1, 2, 3) or config["pkt_samples"] < 1 or config["fs_hz"] < 1
                           or (udp_port is not None and
                               config["pkt_samples"] > sdrp_udp.max_pkt_samples(len(sdrp.channels_of(config["ch_mask"])))))
                    ack(sdrp.T_CONFIG, sdrp.ST_EINVAL if bad else sdrp.ST_OK)
                    if bad:
                        config = None
                elif msg_type == sdrp_udp.T_TRANSPORT:
                    if len(payload) != sdrp_udp.TRANSPORT_SIZE or stream is not None:
                        ack(sdrp_udp.T_TRANSPORT, sdrp.ST_EINVAL)
                        continue
                    fields = sdrp_udp.unpack_transport(payload)
                    status, _reason = sdrp_udp.check_transport(fields)
                    if status == sdrp.ST_OK and fields["data_transport"] == sdrp_udp.DT_UDP and config is not None:
                        num_ch = len(sdrp.channels_of(config["ch_mask"]))
                        if config["pkt_samples"] > sdrp_udp.max_pkt_samples(num_ch):
                            status = sdrp.ST_EINVAL
                    if status == sdrp.ST_OK:
                        udp_port = fields["udp_port"] if fields["data_transport"] == sdrp_udp.DT_UDP else None
                    ack(sdrp_udp.T_TRANSPORT, status)
                elif msg_type == sdrp.T_START:
                    if config is None or stream is not None:
                        ack(sdrp.T_START, sdrp.ST_EINVAL)
                        continue
                    ack(sdrp.T_START, sdrp.ST_OK)
                    stream = Stream(config, (peer_ip, udp_port) if udp_port is not None else None, args.tick)
                    udp_seq = 0
                elif msg_type == sdrp.T_STOP:
                    if stream is None:
                        ack(sdrp.T_STOP, sdrp.ST_EINVAL)
                        continue
                    ack(sdrp.T_STOP, sdrp.ST_OK)     # 마지막 DATA를 보낸 뒤(제안 8.6)
                    summaries.append(stream.summary("UDP" if stream.udp_target else "TCP"))
                    print("BOARD " + json.dumps(summaries[-1], sort_keys=True))
                    sys.stdout.flush()
                    stream = None
                else:
                    ack(msg_type, sdrp.ST_ENOSYS)
            if stream is None:
                continue
            due = stream.due_blocks(time.perf_counter())
            burst = due - stream.sent_blocks
            if burst <= 0:
                continue
            stream.ticks += 1
            if burst > 2 * stream.per_tick + 1:
                stream.late_ticks += 1
            stream.max_burst = max(stream.max_burst, burst)
            for _ in range(burst):
                payload = stream.payload(stream.sent_blocks)
                if stream.udp_target is not None:
                    try:
                        udp.sendto(sdrp.pack_msg(sdrp.T_DATA, udp_seq, payload), stream.udp_target)
                    except OSError:
                        stream.send_errors += 1
                    udp_seq = (udp_seq + 1) & 0xFFFFFFFF
                else:
                    send(sdrp.T_DATA, payload)
                stream.sent_blocks += 1
    except (OSError, EOFError, sdrp.ProtocolError) as error:
        if stream is not None:
            summaries.append(stream.summary("UDP" if stream.udp_target else "TCP"))
            summaries[-1]["ended"] = "{}: {}".format(type(error).__name__, error)
            print("BOARD " + json.dumps(summaries[-1], sort_keys=True, ensure_ascii=False))
            sys.stdout.flush()
    finally:
        udp.close()
    return summaries


def main(argv=None):
    p = argparse.ArgumentParser(description="UDP 시험 상대(혼자 도는 보드, 측정용)")
    p.add_argument("--bind", default="0.0.0.0")
    p.add_argument("--port", type=int, default=sdrp.DEFAULT_PORT)
    p.add_argument("--once", action="store_true", help="연결 하나가 끝나면 끝낸다")
    p.add_argument("--duration", type=float, default=0.0, help="이 시간(초)이 지나면 새 연결을 받지 않고 끝낸다")
    p.add_argument("--tick", type=float, default=TICK_S, help="보낼 분량을 보는 간격(초). 한 번에 보내는 양이 이만큼")
    args = p.parse_args(argv)
    listener = socket.socket()
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((args.bind, args.port))
    listener.listen(1)
    listener.settimeout(0.5)
    began = time.monotonic()
    print("udp_board: {}:{} 에서 기다림".format(args.bind, args.port))
    sys.stdout.flush()
    try:
        while args.duration <= 0 or time.monotonic() - began < args.duration:
            try:
                conn, address = listener.accept()
            except socket.timeout:
                continue
            print("udp_board: 접속 {}".format(address[0]))
            sys.stdout.flush()
            try:
                serve_connection(conn, args)
            finally:
                conn.close()
            if args.once:
                break
    except KeyboardInterrupt:
        pass
    finally:
        listener.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
