"""261205-udp-data 3.5 실제 연결 확인 도구: SG(MATLAB 가상 보드)에 명령을 직접 보내 제안 원고 12절의 T1-T3, T7, T8을 본다.

시험 도구다. 제품 코드가 아니고 SDR 저장소로 옮기지 않는다(3.5 질문 Q5, Q6 A).
표시기(iqviewer)는 올바른 TRANSPORT만 보내므로, 거절되는 경우와 끊김은 이 도구로 본다.
기준: docs/proposals/sdr-icd-udp-draft.md 8.1-8.6절과 12절, docs/interface.md의 UDP 모드.
Python 3.6.9(젯슨)과 3.12(PC)의 표준 라이브러리, 저장소의 sw/shared/sdrp/sdrp.py와 sdrp_udp.py만 쓴다.

    python3 probe_sg.py --sdrp <sw/shared/sdrp 폴더> --host <SG 주소> [--port 5000] --udp off|on [--json <파일>]

  --udp off : SG의 "UDP 허용"을 끈 채 본다(T1).
  --udp on  : 켠 채 본다(T2, T3, T7, T8, 그리고 UDP 허용을 켠 SG의 TCP 모드).
항목마다 기대와 관측을 한 줄로 찍는다. 묶음마다 연결을 새로 맺고, 한 묶음이 틀려도 다음 묶음을 본다.
끝 코드: 모두 맞으면 0, 하나라도 틀리면 1.

시각은 이 도구가 데이터그램을 읽은 때(time.monotonic)다. 커널이 받은 때가 아니다. "ACK(STOP) 뒤에 온 DATA"는
도구가 ACK를 읽은 직후 UDP 소켓을 비운 때를 경계로 센다.

보지 않는 것: ACK(TRANSPORT, -5)(SG가 UDP 송신을 준비하지 못할 때. 실제 연결로는 만들 수 없어 MATLAB 단위 시험으로만 봄),
케이블을 뽑았을 때의 keepalive(4.2 NFR-09), 손실, 순서 바뀜, 잘못된 데이터그램의 주입(T5, T6. 표시기 단위 시험),
SG 화면과 표시기 창의 글자(FR-03, FR-22. 화면을 갈무리해 사람이 봄).
"""
import argparse
import hashlib
import json
import os
import platform
import random
import select
import socket
import struct
import sys
import time

sdrp = None
sdrp_udp = None

FC_HZ = 915000000
BW_HZ = 1000000
ACK_TIMEOUT = 2.0        # 명령 하나의 ACK를 기다리는 시간(초)
LATE_WAIT = 0.1          # 제안 8.6절: ACK(STOP) 뒤 100 ms 동안 온 DATA는 그 스트림의 것
STOP_LIMIT = 1.0         # 제안 12절 T8: 전송 중 TCP를 정상으로 끊으면 1초 안에 UDP 송신이 멈춤
MAX_TCP_PAYLOAD = 16 + 8192 * 2 * 4


def load_sdrp(folder):
    global sdrp, sdrp_udp
    sys.path.insert(0, os.path.abspath(folder))
    import sdrp as _sdrp
    import sdrp_udp as _sdrp_udp
    sdrp, sdrp_udp = _sdrp, _sdrp_udp


def st_text(status):
    if status is None:
        return "답 없음"
    return "{}({})".format(status, sdrp.STATUS_NAME.get(status, "?"))


def config(fs_hz, ch_mask, pkt_samples):
    return sdrp.pack_config(FC_HZ, fs_hz, BW_HZ, ch_mask, 0, 0, pkt_samples)


def transport_raw(data_transport, reserved0, udp_port, reserved1):
    """값을 검사하지 않고 TRANSPORT Payload를 만든다(잘못된 값을 보내는 시험용)."""
    return sdrp_udp.TRANSPORT.pack(data_transport, reserved0, udp_port, reserved1)


class Report(object):
    def __init__(self):
        self.rows = []
        self.failed = 0
        self.passed = 0

    def check(self, test, item, expected, observed, ok=None):
        if ok is None:
            ok = expected == observed
        self.rows.append(dict(test=test, item=item, expected=str(expected), observed=str(observed), ok=bool(ok)))
        if ok:
            self.passed += 1
        else:
            self.failed += 1
        print("[{}] {} {}: 기대 {}, 관측 {}".format("맞음" if ok else "틀림", test, item, expected, observed))
        sys.stdout.flush()
        return ok

    def note(self, test, text):
        self.rows.append(dict(test=test, note=text))
        print("       {} {}".format(test, text))
        sys.stdout.flush()


class Board(object):
    """SG와의 TCP 연결 하나. 명령을 보내고, 받은 ACK와 TCP로 온 DATA를 남긴다."""

    def __init__(self, host, port):
        self.sock = socket.create_connection((host, port), timeout=3.0)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.local_ip = self.sock.getsockname()[0]
        self.peer_ip = self.sock.getpeername()[0]
        self.port = port
        self.seq = 0
        self.tcp_data = []      # TCP로 온 DATA: (읽은 시각, first_sample, num_ch, n_samples)
        self.acks = []          # 기다리지 않던 ACK: (cmd_type, status)
        self.closed = False

    def send(self, msg_type, payload=b""):
        self.sock.sendall(sdrp.pack_msg(msg_type, self.seq, payload))
        self.seq = (self.seq + 1) & 0xFFFFFFFF

    def read_one(self):
        """메시지 하나를 받는다. -> ("ack", cmd_type, status) | ("data",) | ("other", type). 끊기면 EOFError."""
        self.sock.settimeout(3.0)
        msg_type, _seq, payload = sdrp.recv_msg(self.sock, MAX_TCP_PAYLOAD)
        if msg_type == sdrp.T_ACK:
            cmd, status = sdrp.unpack_ack(payload)
            return ("ack", cmd, status)
        if msg_type == sdrp.T_DATA:
            first, nch, _fmt, ns, _iq = sdrp.unpack_data(payload)
            self.tcp_data.append((time.monotonic(), first, nch, ns))
            return ("data",)
        return ("other", msg_type)

    def close(self):
        if not self.closed:
            self.closed = True
            try:
                self.sock.close()
            except OSError:
                pass


class UdpRx(object):
    """TRANSPORT에 적는 UDP 포트 하나. SG(source)에서 온 DATA를 센다."""

    def __init__(self, local_ip, source):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
        except OSError:
            pass
        self.sock.bind((local_ip, 0))
        self.sock.setblocking(False)
        self.port = self.sock.getsockname()[1]
        self.source = source
        self.items = []         # (읽은 시각, seq, first_sample, num_ch, n_samples, 데이터그램 바이트 수)
        self.foreign = 0        # 다른 출발지에서 온 것
        self.bad = 0            # DATA로 읽을 수 없는 것

    def drain(self):
        """지금 와 있는 데이터그램을 모두 읽는다."""
        while True:
            try:
                data, addr = self.sock.recvfrom(4096)
            except (BlockingIOError, InterruptedError):
                return
            except ConnectionResetError:
                continue        # Windows가 ICMP 알림을 받기 오류로 알리는 경우. 이 도구는 UDP로 보내지 않는다
            now = time.monotonic()
            if (addr[0], addr[1]) != self.source:
                self.foreign += 1
                continue
            try:
                magic, version, msg_type, _r, seq, plen = sdrp.HEADER.unpack_from(data)
                first, nch, _fmt, ns = sdrp.DATA_HEAD.unpack_from(data, sdrp.HEADER.size)
                ok = (magic == sdrp.MAGIC and version == sdrp.VERSION and msg_type == sdrp.T_DATA
                      and plen == len(data) - sdrp.HEADER.size and plen == sdrp.DATA_HEAD.size + ns * nch * 4)
            except struct.error:
                ok = False
            if not ok:
                self.bad += 1
                continue
            self.items.append((now, seq, first, nch, ns, len(data)))

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


def pump(board, rxs, seconds, want_ack=None):
    """seconds 초 동안 TCP와 UDP를 함께 받는다. want_ack(cmd_type)의 ACK가 오면 UDP를 비우고 바로 돌아간다.

    -> 그 ACK의 status(오지 않으면 None). 받는 동안 온 다른 ACK는 board.acks에 남긴다.
    """
    end = time.monotonic() + seconds
    socks = [r.sock for r in rxs]
    if board is not None and not board.closed:
        socks.append(board.sock)
    while True:
        left = end - time.monotonic()
        if left <= 0:
            for r in rxs:
                r.drain()
            return None
        ready, _, _ = select.select(socks, [], [], left)
        for s in ready:
            if board is not None and s is board.sock:
                kind = board.read_one()
                if kind[0] == "ack":
                    if want_ack is not None and kind[1] == want_ack:
                        for r in rxs:
                            r.drain()
                        return kind[2]
                    board.acks.append(kind[1:])
            else:
                for r in rxs:
                    if r.sock is s:
                        r.drain()


def command(board, rxs, msg_type, payload=b""):
    board.send(msg_type, payload)
    return pump(board, rxs, ACK_TIMEOUT, want_ack=msg_type)


def udp_summary(items):
    """UDP로 받은 DATA의 이어짐. seq가 0부터 하나씩인지, first_sample이 이어지는지(뛴 횟수와 샘플 수)."""
    seq_ok = all(it[1] == k for k, it in enumerate(items))
    jumps, skipped = 0, 0
    expect = items[0][2] if items else 0
    for it in items:
        if it[2] != expect:
            jumps += 1
            skipped += it[2] - expect
        expect = it[2] + it[4]
    return dict(count=len(items), seq_from_0=seq_ok, first0=(items[0][2] if items else None), jumps=jumps,
                skipped=skipped, n_samples=sorted(set(it[4] for it in items)),
                num_ch=sorted(set(it[3] for it in items)), sizes=sorted(set(it[5] for it in items)))


def tcp_summary(rows):
    jumps = 0
    expect = rows[0][1] if rows else 0
    for r in rows:
        if r[1] != expect:
            jumps += 1
        expect = r[1] + r[3]
    return dict(count=len(rows), first0=(rows[0][1] if rows else None), jumps=jumps,
                n_samples=sorted(set(r[3] for r in rows)))


def stop_stream(board, rxs, rep, test, label):
    """STOP을 보내 ACK(STOP, 0)을 확인하고, 그 뒤 100 ms 동안 온 데이터그램 수를 돌려준다."""
    before = [len(r.items) for r in rxs]
    st = command(board, rxs, sdrp.T_STOP)
    rep.check(test, label + " STOP", st_text(0), st_text(st))
    at_ack = [len(r.items) for r in rxs]
    pump(board, rxs, LATE_WAIT)
    late = sum(len(r.items) - n for r, n in zip(rxs, at_ack))
    return late, [a - b for a, b in zip(at_ack, before)]


# ---------------------------------------------------------------- T1: UDP 허용을 끈 SG
def group_t1(args, rep):
    """T1: TRANSPORT를 모르는 보드처럼 어떤 TRANSPORT에도 -38. 그 뒤 TCP로 CONFIG, START, STOP이 지금과 같다."""
    b = Board(args.host, args.port)
    rx = UdpRx(b.local_ip, (b.peer_ip, args.port))
    try:
        st = command(b, [rx], sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, rx.port))
        rep.check("T1", "TRANSPORT(UDP)", st_text(-38), st_text(st))
        st = command(b, [rx], sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_TCP, 0))
        rep.check("T1", "TRANSPORT(TCP)", st_text(-38), st_text(st))
        st = command(b, [rx], sdrp_udp.T_TRANSPORT, b"\x01" * 7)
        rep.check("T1", "TRANSPORT(payload 7바이트)", st_text(-38), st_text(st))
        st = command(b, [rx], sdrp.T_CONFIG, config(args.fs, 1, 4096))
        rep.check("T1", "CONFIG(1채널, pkt_samples 4096)", st_text(0), st_text(st))
        st = command(b, [rx], sdrp.T_START, sdrp.START.pack(0))
        rep.check("T1", "START(n_blocks 0)", st_text(0), st_text(st))
        pump(b, [rx], 1.0)
        stop_stream(b, [rx], rep, "T1", "수동")
        s = tcp_summary(b.tcp_data)
        rep.check("T1", "TCP로 온 DATA(1초)", "1개 이상, first_sample 0부터 이어짐, n_samples 4096",
                  "{}개, 처음 {}, 뜀 {}번, n_samples {}".format(s["count"], s["first0"], s["jumps"], s["n_samples"]),
                  ok=s["count"] > 0 and s["first0"] == 0 and s["jumps"] == 0 and s["n_samples"] == [4096])
        rep.check("T1", "UDP로 온 것", 0, len(rx.items) + rx.foreign + rx.bad)
        b.tcp_data = []
        st = command(b, [rx], sdrp.T_START, sdrp.START.pack(10))
        rep.check("T1", "START(n_blocks 10)", st_text(0), st_text(st))
        st = pump(b, [rx], 5.0, want_ack=sdrp.T_STOP)
        rep.check("T1", "n_blocks 10 뒤 ACK(STOP)", st_text(0), st_text(st))
        s = tcp_summary(b.tcp_data)
        rep.check("T1", "n_blocks 10의 DATA(TCP)", "10개, 이어짐", "{}개, 뜀 {}번".format(s["count"], s["jumps"]),
                  ok=s["count"] == 10 and s["jumps"] == 0)
    finally:
        b.close()
        rx.close()


# ---------------------------------------------------------------- T2: TRANSPORT 값 검사
def group_t2(args, rep):
    """T2: 8.1절 표의 거절(-22)마다 바꾸지 않음. 거절 뒤 START의 DATA 경로가 바뀌지 않음. 전송 중 TRANSPORT는 -22."""
    b = Board(args.host, args.port)
    rx = UdpRx(b.local_ip, (b.peer_ip, args.port))
    try:
        st = command(b, [rx], sdrp.T_CONFIG, config(args.fs, 1, 360))
        rep.check("T2", "CONFIG(1채널, pkt_samples 360)", st_text(0), st_text(st))
        cases = [
            ("data_transport 2", transport_raw(2, 0, rx.port, 0)),
            ("reserved0 1", transport_raw(1, 1, rx.port, 0)),
            ("reserved1 1", transport_raw(1, 0, rx.port, 1)),
            ("UDP인데 udp_port 0", transport_raw(1, 0, 0, 0)),
            ("TCP인데 udp_port {}".format(rx.port), transport_raw(0, 0, rx.port, 0)),
            ("payload 7바이트", transport_raw(1, 0, rx.port, 0)[:7]),
            ("payload 9바이트", transport_raw(1, 0, rx.port, 0) + b"\x00"),
        ]
        for label, payload in cases:
            st = command(b, [rx], sdrp_udp.T_TRANSPORT, payload)
            rep.check("T2", "TRANSPORT(" + label + ")", st_text(-22), st_text(st))
        # 거절만 받은 연결은 TCP 그대로
        st = command(b, [rx], sdrp.T_START, sdrp.START.pack(20))
        rep.check("T2", "거절 뒤 START(n_blocks 20)", st_text(0), st_text(st))
        st = pump(b, [rx], 5.0, want_ack=sdrp.T_STOP)
        rep.check("T2", "n_blocks 20 뒤 ACK(STOP)", st_text(0), st_text(st))
        s = tcp_summary(b.tcp_data)
        rep.check("T2", "거절 뒤 DATA 경로", "TCP 20개, UDP 0개",
                  "TCP {}개, UDP {}개".format(s["count"], len(rx.items)), ok=s["count"] == 20 and not rx.items)
        # UDP로 바꾼 뒤 전송 중 TRANSPORT
        st = command(b, [rx], sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, rx.port))
        rep.check("T2", "TRANSPORT(UDP, 맞는 값)", st_text(0), st_text(st))
        b.tcp_data = []
        st = command(b, [rx], sdrp.T_START, sdrp.START.pack(0))
        rep.check("T2", "START(n_blocks 0)", st_text(0), st_text(st))
        pump(b, [rx], 0.5)
        n0 = len(rx.items)
        st = command(b, [rx], sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_TCP, 0))
        rep.check("T2", "전송 중 TRANSPORT(TCP)", st_text(-22), st_text(st))
        st = command(b, [rx], sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, rx.port))
        rep.check("T2", "전송 중 TRANSPORT(UDP)", st_text(-22), st_text(st))
        pump(b, [rx], 0.5)
        late, _ = stop_stream(b, [rx], rep, "T2", "수동")
        rep.check("T2", "전송 중 거절 뒤 DATA 경로", "UDP로 계속, TCP 0개",
                  "UDP {}개(거절 전 {}개), TCP {}개".format(len(rx.items), n0, len(b.tcp_data)),
                  ok=n0 > 0 and len(rx.items) > n0 and not b.tcp_data)
        s = udp_summary(rx.items)
        rep.check("T2", "UDP DATA의 이어짐", "seq 0부터 하나씩, first_sample 0부터 이어짐",
                  "seq {}, 처음 {}, 뜀 {}번({} 샘플)".format("이어짐" if s["seq_from_0"] else "어긋남", s["first0"],
                                                       s["jumps"], s["skipped"]),
                  ok=s["seq_from_0"] and s["first0"] == 0 and s["jumps"] == 0)
        rep.note("T2", "ACK(STOP) 뒤 100 ms 동안 온 데이터그램 {}개(제안 8.6절대로 그 스트림의 것으로 셈)".format(late))
        # UDP 모드에서 거절된 TRANSPORT는 경로를 바꾸지 않는다
        st = command(b, [rx], sdrp_udp.T_TRANSPORT, transport_raw(2, 0, 0, 0))
        rep.check("T2", "UDP 모드에서 TRANSPORT(data_transport 2)", st_text(-22), st_text(st))
        rx.items = []
        b.tcp_data = []
        st = command(b, [rx], sdrp.T_START, sdrp.START.pack(10))
        rep.check("T2", "그 뒤 START(n_blocks 10)", st_text(0), st_text(st))
        st = pump(b, [rx], 5.0, want_ack=sdrp.T_STOP)
        rep.check("T2", "n_blocks 10 뒤 ACK(STOP)", st_text(0), st_text(st))
        pump(b, [rx], LATE_WAIT)
        rep.check("T2", "그 스트림의 DATA 경로", "UDP 10개, TCP 0개",
                  "UDP {}개, TCP {}개".format(len(rx.items), len(b.tcp_data)),
                  ok=len(rx.items) == 10 and not b.tcp_data)
        rep.check("T2", "다른 출발지·읽을 수 없는 데이터그램", "0, 0", "{}, {}".format(rx.foreign, rx.bad))
        rep.note("T2", "ACK(TRANSPORT, -5)(UDP 송신 준비 실패)는 실제 연결로 만들 수 없어 보지 않음(MATLAB 단위 시험)")
    finally:
        b.close()
        rx.close()


# ---------------------------------------------------------------- T3: 크기 한도
def group_t3(args, rep):
    """T3: UDP 모드에서 pkt_samples 361(1채널), 181(2채널)은 -22, 360, 180은 0. CONFIG를 먼저 보내도 같음."""
    b = Board(args.host, args.port)
    rx = UdpRx(b.local_ip, (b.peer_ip, args.port))
    try:
        st = command(b, [rx], sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, rx.port))
        rep.check("T3", "TRANSPORT(UDP) 먼저", st_text(0), st_text(st))
        for ch_mask, pkt, want in ((1, 361, -22), (1, 360, 0), (3, 181, -22), (3, 180, 0)):
            st = command(b, [rx], sdrp.T_CONFIG, config(args.fs, ch_mask, pkt))
            rep.check("T3", "그 뒤 CONFIG(ch_mask {}, pkt_samples {})".format(ch_mask, pkt), st_text(want), st_text(st))
        st = command(b, [rx], sdrp.T_START, sdrp.START.pack(5))
        rep.check("T3", "START(n_blocks 5, 2채널 180)", st_text(0), st_text(st))
        st = pump(b, [rx], 5.0, want_ack=sdrp.T_STOP)
        rep.check("T3", "n_blocks 5 뒤 ACK(STOP)", st_text(0), st_text(st))
        pump(b, [rx], LATE_WAIT)
        s = udp_summary(rx.items)
        rep.check("T3", "2채널 180의 데이터그램", "5개, 1,472바이트, num_ch 2, n_samples 180",
                  "{}개, {}바이트, num_ch {}, n_samples {}".format(s["count"], s["sizes"], s["num_ch"], s["n_samples"]),
                  ok=s["count"] == 5 and s["sizes"] == [1472] and s["num_ch"] == [2] and s["n_samples"] == [180])
    finally:
        b.close()
        rx.close()

    b = Board(args.host, args.port)
    rx = UdpRx(b.local_ip, (b.peer_ip, args.port))
    try:
        steps = (
            ((1, 4096), -22, "CONFIG(1채널, 4096) 먼저 -> TRANSPORT(UDP)"),
            ((1, 361), -22, "CONFIG(1채널, 361) 먼저 -> TRANSPORT(UDP)"),
            ((3, 181), -22, "CONFIG(2채널, 181) 먼저 -> TRANSPORT(UDP)"),
            ((1, 360), 0, "CONFIG(1채널, 360) 먼저 -> TRANSPORT(UDP)"),
        )
        for (ch_mask, pkt), want, label in steps:
            st = command(b, [rx], sdrp.T_CONFIG, config(args.fs, ch_mask, pkt))
            rep.check("T3", "TCP 모드의 CONFIG(ch_mask {}, pkt_samples {})".format(ch_mask, pkt), st_text(0), st_text(st))
            st = command(b, [rx], sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, rx.port))
            rep.check("T3", label, st_text(want), st_text(st))
        st = command(b, [rx], sdrp.T_START, sdrp.START.pack(5))
        rep.check("T3", "START(n_blocks 5, 1채널 360)", st_text(0), st_text(st))
        st = pump(b, [rx], 5.0, want_ack=sdrp.T_STOP)
        rep.check("T3", "n_blocks 5 뒤 ACK(STOP)", st_text(0), st_text(st))
        pump(b, [rx], LATE_WAIT)
        s = udp_summary(rx.items)
        rep.check("T3", "1채널 360의 데이터그램", "5개, 1,472바이트, num_ch 1, n_samples 360, TCP 0개",
                  "{}개, {}바이트, num_ch {}, n_samples {}, TCP {}개".format(
                      s["count"], s["sizes"], s["num_ch"], s["n_samples"], len(b.tcp_data)),
                  ok=s["count"] == 5 and s["sizes"] == [1472] and s["num_ch"] == [1] and s["n_samples"] == [360]
                  and not b.tcp_data)
    finally:
        b.close()
        rx.close()


# ---------------------------------------------------------------- T7: 종료와 다음 스트림
def group_t7(args, rep):
    """T7: n_blocks 자동 종료와 수동 STOP의 ACK(STOP). START마다 새 포트로 바로 다음 스트림."""
    b = Board(args.host, args.port)
    src = (b.peer_ip, args.port)
    rx1, rx2, rx3 = UdpRx(b.local_ip, src), UdpRx(b.local_ip, src), UdpRx(b.local_ip, src)
    try:
        st = command(b, [rx1], sdrp.T_CONFIG, config(args.fs, 1, 360))
        rep.check("T7", "CONFIG(1채널, 360)", st_text(0), st_text(st))
        st = command(b, [rx1], sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, rx1.port))
        rep.check("T7", "TRANSPORT(UDP, 포트 1)", st_text(0), st_text(st))
        st = command(b, [rx1], sdrp.T_START, sdrp.START.pack(50))
        rep.check("T7", "START(n_blocks 50)", st_text(0), st_text(st))
        st = pump(b, [rx1], 5.0, want_ack=sdrp.T_STOP)
        rep.check("T7", "n_blocks 50 뒤 ACK(STOP)", st_text(0), st_text(st))
        at_ack = len(rx1.items)
        pump(b, [rx1], LATE_WAIT)
        s = udp_summary(rx1.items)
        rep.check("T7", "자동 종료 스트림", "ACK 전에 50개, seq 0-49, first_sample 이어짐",
                  "ACK 전 {}개, 모두 {}개, seq {}, 처음 {}, 뜀 {}번".format(
                      at_ack, s["count"], "이어짐" if s["seq_from_0"] else "어긋남", s["first0"], s["jumps"]),
                  ok=at_ack == 50 and s["count"] == 50 and s["seq_from_0"] and s["first0"] == 0 and s["jumps"] == 0)
        rep.note("T7", "자동 종료의 ACK(STOP) 뒤 100 ms 동안 온 데이터그램 {}개".format(s["count"] - at_ack))

        st = command(b, [rx1, rx2], sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, rx2.port))
        rep.check("T7", "TRANSPORT(UDP, 포트 2)", st_text(0), st_text(st))
        n1 = len(rx1.items)
        st = command(b, [rx1, rx2], sdrp.T_START, sdrp.START.pack(0))
        rep.check("T7", "START(n_blocks 0)", st_text(0), st_text(st))
        pump(b, [rx1, rx2], 1.0)
        late, _ = stop_stream(b, [rx1, rx2], rep, "T7", "수동")
        n2_end = len(rx2.items)
        s = udp_summary(rx2.items)
        rep.check("T7", "수동 STOP 스트림(포트 2)", "seq 0부터, first_sample 0부터 이어짐",
                  "{}개, seq {}, 처음 {}, 뜀 {}번({} 샘플)".format(
                      s["count"], "이어짐" if s["seq_from_0"] else "어긋남", s["first0"], s["jumps"], s["skipped"]),
                  ok=s["count"] > 0 and s["seq_from_0"] and s["first0"] == 0 and s["jumps"] == 0)
        rep.check("T7", "그동안 포트 1로 온 것", 0, len(rx1.items) - n1)
        rep.note("T7", "수동 STOP의 ACK(STOP) 뒤 100 ms 동안 온 데이터그램 {}개".format(late))

        st = command(b, [rx1, rx2, rx3], sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, rx3.port))
        rep.check("T7", "바로 TRANSPORT(UDP, 포트 3)", st_text(0), st_text(st))
        st = command(b, [rx1, rx2, rx3], sdrp.T_START, sdrp.START.pack(0))
        rep.check("T7", "바로 START(n_blocks 0)", st_text(0), st_text(st))
        pump(b, [rx1, rx2, rx3], 0.5)
        stop_stream(b, [rx1, rx2, rx3], rep, "T7", "다음 스트림")
        s = udp_summary(rx3.items)
        rep.check("T7", "다음 스트림(포트 3)", "seq 0부터, first_sample 0부터 이어짐",
                  "{}개, seq {}, 처음 {}, 뜀 {}번".format(
                      s["count"], "이어짐" if s["seq_from_0"] else "어긋남", s["first0"], s["jumps"]),
                  ok=s["count"] > 0 and s["seq_from_0"] and s["first0"] == 0 and s["jumps"] == 0)
        rep.check("T7", "다음 스트림 동안 앞 포트(1, 2)로 온 것", 0,
                  (len(rx1.items) - n1) + (len(rx2.items) - n2_end))
        rep.check("T7", "다른 출발지·읽을 수 없는 데이터그램", "0, 0",
                  "{}, {}".format(sum(r.foreign for r in (rx1, rx2, rx3)), sum(r.bad for r in (rx1, rx2, rx3))))
    finally:
        b.close()
        for r in (rx1, rx2, rx3):
            r.close()


# ---------------------------------------------------------------- T8: 연결 끊김
def group_t8(args, rep):
    """T8: 전송 중 TCP를 정상으로 끊으면 1초 안에 UDP 송신이 멈춘다. 그 뒤 SG는 새 연결을 받는다. 세 번 본다.

    SG는 명령과 끊김을 50 ms 주기(step)로 보므로 ACK(START)를 받은 때가 그 주기에 맞물린다. 정확히 1.0초 뒤에
    끊으면 SG가 거의 바로 알아채 멈추는 시간이 짧게만 나온다(2026-12-07 PC 안 도구 확인). 그래서 끊는 때를
    1.00-1.05초 사이에서 무작위로 고른다.
    """
    for k in range(1, 4):
        t8_once(args, rep, "T8-{}".format(k))


def t8_once(args, rep, test):
    b = Board(args.host, args.port)
    rx = UdpRx(b.local_ip, (b.peer_ip, args.port))
    try:
        st = command(b, [rx], sdrp.T_CONFIG, config(args.fs, 1, 360))
        rep.check(test, "CONFIG(1채널, 360)", st_text(0), st_text(st))
        st = command(b, [rx], sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, rx.port))
        rep.check(test, "TRANSPORT(UDP)", st_text(0), st_text(st))
        st = command(b, [rx], sdrp.T_START, sdrp.START.pack(0))
        rep.check(test, "START(n_blocks 0)", st_text(0), st_text(st))
        wait = 1.0 + random.uniform(0.0, 0.05)
        pump(b, [rx], wait)
        n_before = len(rx.items)
        # 읽지 않은 바이트가 남아 있으면 리눅스는 FIN 대신 RST를 보내므로 먼저 비운다(UDP 모드라 보통 없음)
        b.sock.setblocking(False)
        try:
            while b.sock.recv(65536):
                pass
        except (BlockingIOError, InterruptedError):
            pass
        t0 = time.monotonic()
        try:
            b.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        b.close()
        last = t0
        end = t0 + 6.0
        while time.monotonic() < end:
            ready, _, _ = select.select([rx.sock], [], [], 0.2)
            if ready:
                rx.drain()
            if rx.items and rx.items[-1][0] > last:
                last = rx.items[-1][0]
            if time.monotonic() - last > 2.0:
                break
        after = [it for it in rx.items if it[0] > t0]
        stop_after = (after[-1][0] - t0) if after else 0.0
        rep.check(test, "TCP를 끊은 뒤 UDP가 멈추기까지(마지막 데이터그램을 읽은 때)", "1초 미만",
                  "{:.3f} s(START 뒤 {:.3f} s에 끊음, 끊기 전 {}개, 뒤 {}개)".format(
                      stop_after, wait, n_before, len(after)),
                  ok=n_before > 0 and stop_after < STOP_LIMIT)
    finally:
        b.close()
        rx.close()
    time.sleep(0.2)
    b2 = Board(args.host, args.port)
    try:
        st = command(b2, [], sdrp.T_CONFIG, config(args.fs, 1, 360))
        rep.check(test, "끊은 뒤 새 연결의 CONFIG", st_text(0), st_text(st))
    finally:
        b2.close()


# ---------------------------------------------------------------- UDP 허용을 켠 SG의 TCP 모드
def group_tcp(args, rep):
    """UDP 허용을 켜도 TRANSPORT를 보내지 않은 연결은 지금처럼 TCP로 받는다(FR-11, FR-23 쪽)."""
    b = Board(args.host, args.port)
    try:
        st = command(b, [], sdrp.T_CONFIG, config(args.fs, 1, 4096))
        rep.check("TCP", "CONFIG(1채널, 4096)", st_text(0), st_text(st))
        st = command(b, [], sdrp.T_START, sdrp.START.pack(0))
        rep.check("TCP", "START(n_blocks 0)", st_text(0), st_text(st))
        pump(b, [], 1.0)
        stop_stream(b, [], rep, "TCP", "수동")
        s = tcp_summary(b.tcp_data)
        rep.check("TCP", "TCP로 온 DATA(1초)", "1개 이상, first_sample 0부터 이어짐, n_samples 4096",
                  "{}개, 처음 {}, 뜀 {}번, n_samples {}".format(s["count"], s["first0"], s["jumps"], s["n_samples"]),
                  ok=s["count"] > 0 and s["first0"] == 0 and s["jumps"] == 0 and s["n_samples"] == [4096])
    finally:
        b.close()


GROUPS = {"off": (group_t1,), "on": (group_t2, group_t3, group_t7, group_t8, group_tcp)}


def main(argv=None):
    ap = argparse.ArgumentParser(description="SG(가상 보드)에 명령을 직접 보내 제안 원고 12절 T1-T3, T7, T8을 본다")
    ap.add_argument("--sdrp", required=True, help="sw/shared/sdrp 폴더")
    ap.add_argument("--host", required=True, help="SG 주소")
    ap.add_argument("--port", type=int, default=5000)
    ap.add_argument("--udp", choices=("on", "off"), required=True, help="SG의 \"UDP 허용\" 상태")
    ap.add_argument("--fs", type=int, default=250000, help="CONFIG의 샘플률(Hz). 기본 250000")
    ap.add_argument("--json", help="결과를 이 파일(JSON)에 남긴다")
    args = ap.parse_args(argv)
    load_sdrp(args.sdrp)
    with open(os.path.abspath(__file__), "rb") as f:
        tool_sha = hashlib.sha256(f.read()).hexdigest()
    info = dict(tool="probe_sg.py", tool_sha256=tool_sha, python=platform.python_version(),
                platform=platform.platform(), host=args.host, port=args.port, udp=args.udp, fs=args.fs,
                started=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    print("probe_sg.py: {} {}:{} UDP 허용 {}, fs {} (Python {})".format(
        info["started"], args.host, args.port, args.udp, args.fs, info["python"]))
    rep = Report()
    for group in GROUPS[args.udp]:
        name = group.__name__.replace("group_", "").upper()
        try:
            group(args, rep)
        except Exception as e:      # 한 묶음이 멈춰도 다음 묶음을 본다
            rep.check(name, "묶음 진행", "끝까지", "{}: {}".format(type(e).__name__, e), ok=False)
    info["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    print("모두 {}개: 맞음 {}, 틀림 {}".format(rep.passed + rep.failed, rep.passed, rep.failed))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(dict(info=info, passed=rep.passed, failed=rep.failed, rows=rep.rows), f,
                      ensure_ascii=False, indent=1)
    return 0 if rep.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
