"""팀 bare-metal 펌웨어의 ICD 서버를 흉내 낸 시험 서버(작업 261205-board-rx, ADR-01).

실제 보드가 없을 때 표시기를 "보드와 같은 조건"으로 시험하려고 만든 것이다. 이 서버로 통과한 결과는
"보드에서 됨"이 아니다.

Python 3.6 문법과 표준 라이브러리, sdrp.py만 쓴다. Windows PC(3.12)와 젯슨(3.6.9)에서 같은 파일을 쓴다.
  python fw_board.py --bind 127.0.0.1 --port 5000 [--no-pace] [--limits fw|icd] [--once]

본뜬 팀 소스: SDR 저장소 origin/main aa2e848 (2026-12-06)의
  vivado_project/sdr/vitis/sdr/src/icd_server.c, rx_config.h, rx_config.c, icd_protocol.h
소스를 읽고 동작과 콘솔 줄의 이름을 옮긴 것이고(코드를 복사하지 않음) 보드에서 확인한 것이 아니다.
아래의 "펌웨어는 ..."은 모두 그 소스를 읽은 내용이다. 팀 소스가 바뀌면 이 파일도 맞춘다.
팀 저장소(공개, 2026-12-23 확인)의 최상위에 LICENSE 파일은 없다.

따르는 것
  - 헤더 검사(식별자, 버전, 예약 칸 0, seq, payload_len <= 64). 틀리면 ACK 없이 접속을 끊는다(RST).
  - CONFIG 범위: fc 70 MHz-6 GHz, fs 2.56-25.6 MS/s(RX1 단독이 아니면 12.8 MS/s까지), bw 200 kHz-fs,
    ch_mask 1/2/3, gain_mode 0/1/2, pkt_samples 1-65536, 길이 24. 벗어나면 ACK -22.
  - START: 설정이 없거나 길이가 틀리면 -22. 성공하면 ACK(START, 0) 뒤에 DATA.
  - 전송 중의 CONFIG, START에 -22. 모르는 종류에는 언제나 -38. ACK는 DATA 사이에만 낀다.
  - STOP: 전송 중이면 ACK(STOP, 0)으로 끝낸다. 쉬는 중이면 바로 ACK(STOP, 0). 길이가 0이 아니면 -22.
    멈추는 중(전송을 끝내는 ACK(STOP)이 아직 나가지 않았거나, 같은 묶음으로 함께 읽힌 명령)에 온 STOP에는
    답하지 않는다. 그 전송의 ACK(STOP) 하나가 답이다.
  - n_blocks만큼 보내면 ACK(STOP, 0).
  - first_sample은 START마다 0부터, seq는 접속 동안 이어진다.
  - 256 KiB 블록이 찰 때마다 그만큼 내보낸다(펌웨어의 DMA 블록. 2.56 MS/s 1채널이면 25.6 ms마다).
    이 서버가 깨어나는 시각은 운영체제의 타이머에 달려 있어 블록이 찬 뒤 수 ms-수십 ms 늦게 나갈 수 있다.
    늦으면 건너뛰지 않고 몰아 보낸다.
  - 접속은 하나. 전송 중에 온 둘째 접속은 끊고, 쉬는 접속은 새 접속으로 바꾼다.
    전송 중에 상대가 끊으면 전송을 멈추고 RST로 닫는다.
  - 펌웨어 콘솔과 같은 이름의 줄(ICD_LISTEN, ICD_CONNECT, ICD_CONFIG, ICD_START, ICD_STOP, ...)을
    표준 오류로 낸다.

흉내 내지 않는 것
  - RF, 이득, 잡음. fc, bw는 범위만 검사한다.
  - gain_db의 범위. 펌웨어는 gain_mode 0(수동)에서 라디오 드라이버의 이득 표보다 높으면 -22, 표보다
    낮으면 되읽은 값이 달라 -5로 답한다. 이 서버는 어떤 gain_db에도 0으로 답한다(표의 값은 옮기지 않았다).
  - CONFIG의 -5(펌웨어: 라디오 적용이나 되읽기 실패, 포트 5002가 수신 중). 이 서버에서는 나지 않는다.
  - 64 MiB 링이 차서 멈추는 것(펌웨어는 ACK(STOP, -5)로 끝낸다). 이 서버는 기다렸다가 몰아 보내고,
    가장 많이 밀린 양을 요약 줄에 적는다. 받는 쪽이 30초 동안 아무것도 받지 않으면 접속을 끊는다
    (이 서버만의 동작).
  - 라디오가 실제로 적용한 샘플률과 요청값의 차이, 수신 시작 때 버리는 블록, 포트 5001/5002.
  - 멈추는 중에 온 CONFIG, START에 펌웨어가 어떻게 답하는지(읽은 기록이 없다). 이 서버는 쉬는 중처럼 처리한다.
  - START의 -5와 수신 장애는 저절로 나지 않는다. --fail-start, --fault-after로 일부러 낸다.
    --fail-start는 "라디오가 준비 안 됨, 5002가 쓰는 중"을 본뜬 것이라 설정이 남는다(펌웨어에서 5001이
    설정을 바꾼 경우는 설정도 지워져 다음 START가 -22다. 이 경우는 흉내 내지 않는다).
    --fault-after가 내는 ICD_FAULT, ICD_STOP 줄의 장애 값 0x00000008(시간 초과)은 정해 둔 값이다.
  - 새 접속을 끊는 조건. 펌웨어는 보낸 DATA를 상대가 TCP로 확인할 때까지 "전송 중"으로 본다.
    이 서버는 운영체제에 넘긴 뒤에는 쉬는 것으로 본다.

신호: RX1은 진폭 --amp(기본 1024, 0 dBFS 기준 2048에서 -6.02 dBFS), 주파수 +fs/16.
      RX2는 진폭 절반, 주파수 -fs/8. 주기가 16샘플이라 어떤 pkt_samples에서도 위상이 이어진다.

전송이 끝날 때마다 표준 출력에 "FWBOARD {...}"(JSON) 한 줄을 낸다.
--backlog-log <초>를 주면 전송 중 그 간격마다 표준 오류에 "FW_BACKLOG ..." 한 줄을 낸다(이 서버만의 기록.
펌웨어 콘솔에는 없음. 작업 261205-board-rx jetson-lan의 D3). 기본은 끔이고 보내는 바이트는 그대로다.
"""
import argparse
import collections
import json
import math
import select
import socket
import struct
import sys
import time

import sdrp

FW_SOURCE = "SDR origin/main aa2e848 (2026-12-06) icd_server.c"
PERIOD = 16                      # 톤 표의 주기(샘플)
MAX_CMD_PAYLOAD = 64             # ICD_MAX_COMMAND_PAYLOAD
PKT_SAMPLES_MAX = 65536          # ICD_PKT_SAMPLES_MAX
BLOCK_BYTES = 262144             # RX_STREAM_BLOCK_BYTES (DMA 블록)
RING_BYTES = 64 * 1024 * 1024    # 펌웨어의 DDR 링. 밀린 양과 견주는 참고값
SEND_BUDGET = 8                  # 명령을 다시 보기 전에 보내는 DATA 수(펌웨어의 한 회차 쓰기 횟수와 비슷하게 잡은 값)
FAULT_TIMEOUT = 8                # 펌웨어의 FAULT_TIMEOUT. --fault-after가 내는 줄에 쓴다
STALL_TIMEOUT_S = 30.0           # 받는 쪽이 이만큼 아무것도 받지 않으면 접속을 끊는다(이 서버의 동작. 펌웨어에는 없음)
IDLE_WAIT_S = 0.2

# fw: 팀 펌웨어(rx_config.h). icd: 참조 모의 보드 board_sim.py의 범위(fc, fs, bw). 이름과 달리 ICD가 정한 값이 아니다
# (ICD v1.0은 fs_hz, bw_hz의 범위를 정하지 않는다).
# bw_max가 None이면 fs. pkt_samples 상한은 둘 다 65536이다.
LIMITS = {
    "fw": {"fc": (70000000, 6000000000), "fs_min": 2560000, "fs_max": 25600000, "fs_max_2r": 12800000,
           "bw_min": 200000, "bw_max": None},
    "icd": {"fc": (70000000, 6000000000), "fs_min": 1, "fs_max": 61440000, "fs_max_2r": 61440000,
            "bw_min": 1, "bw_max": 56000000},
}


class Options(object):
    """serve()에 넘기는 설정. 명령줄 옵션과 이름이 같다."""

    def __init__(self, **values):
        self.no_pace = False
        self.block_bytes = BLOCK_BYTES
        self.amp = 1024
        self.limits = "fw"
        self.fail_start = 0
        self.fault_after = 0
        self.once = False
        self.backlog_log = 0.0       # 0보다 크면 전송 중 이 간격(초)마다 FW_BACKLOG 줄을 낸다
        for name, value in values.items():
            if not hasattr(self, name):
                raise TypeError("모르는 옵션: {}".format(name))
            setattr(self, name, value)


def check_config(cfg, limits="fw"):
    """CONFIG 값의 범위 검사. 통과하면 None, 아니면 이유 문자열. 펌웨어의 apply_config()와 같은 조건이다(gain_db 제외)."""
    lim = LIMITS[limits]
    if not lim["fc"][0] <= cfg["fc_hz"] <= lim["fc"][1]:
        return "fc_hz는 {}-{}".format(*lim["fc"])
    if cfg["ch_mask"] not in (1, 2, 3):
        return "ch_mask는 1, 2, 3"
    if cfg["gain_mode"] not in (0, 1, 2):
        return "gain_mode는 0, 1, 2"
    if not 1 <= cfg["pkt_samples"] <= PKT_SAMPLES_MAX:
        return "pkt_samples는 1-{}".format(PKT_SAMPLES_MAX)
    # 펌웨어: RX2 단독도 칩의 두 채널을 켜므로(2R2T) RX1 단독이 아니면 낮은 상한이 걸린다.
    fs_max = lim["fs_max"] if cfg["ch_mask"] == 1 else lim["fs_max_2r"]
    if not lim["fs_min"] <= cfg["fs_hz"] <= fs_max:
        return "fs_hz는 {}-{}".format(lim["fs_min"], fs_max)
    bw_max = cfg["fs_hz"] if lim["bw_max"] is None else lim["bw_max"]
    if not lim["bw_min"] <= cfg["bw_hz"] <= bw_max:
        return "bw_hz는 {}-{}".format(lim["bw_min"], bw_max)
    return None


def make_pattern(ch_mask, amp):
    """16샘플 한 주기의 CI16 바이트. 샘플 순서로 채널을 교차 배치한다(ICD의 I/Q 배열 규칙)."""
    tones = [(amp, 1), (amp // 2, -2)]       # (진폭, 16샘플당 회전 수). RX1 = +fs/16, RX2 = -fs/8
    values = []
    for n in range(PERIOD):
        for ch in sdrp.channels_of(ch_mask):
            level, turns = tones[ch]
            angle = 2 * math.pi * turns * n / PERIOD
            values += [int(round(level * math.cos(angle))), int(round(level * math.sin(angle)))]
    return struct.pack("<{}h".format(len(values)), *values)


class Stream(object):
    """START부터 끝날 때까지의 전송 하나."""

    def __init__(self, cfg, n_blocks, options):
        self.cfg = cfg
        self.n_blocks = n_blocks
        self.paced = not options.no_pace
        self.block_bytes = options.block_bytes
        self.num_ch = len(sdrp.channels_of(cfg["ch_mask"]))
        self.unit = self.num_ch * 4                        # 복소 샘플 1개(모든 채널)의 바이트 수
        self.pkt = cfg["pkt_samples"]
        self.payload_bytes = self.pkt * self.unit
        self.byte_rate = cfg["fs_hz"] * self.unit
        pattern = make_pattern(cfg["ch_mask"], options.amp)
        self.table = pattern * ((PERIOD + self.pkt + PERIOD - 1) // PERIOD)
        self.cache = {}                                    # 위상(0-15) -> 그 위상에서 시작하는 IQ 바이트
        self.sent = 0                                      # 보낸 DATA 수
        self.first_sample = 0
        self.max_backlog = 0
        self.begin = time.perf_counter()
        self.cpu_begin = time.process_time()
        self.next_log = None                               # --backlog-log: 다음 줄을 낼 perf_counter 시각

    def produced(self, now):
        """지금까지 '수신된' 바이트 수(샘플률대로 흐른 양)."""
        return int((now - self.begin) * self.byte_rate)

    def sendable(self, now):
        """다음 DATA를 보낼 수 있는가. 펌웨어는 DMA 블록이 다 찬 만큼만 내보낸다."""
        if not self.paced:
            return True
        completed = self.produced(now) // self.block_bytes * self.block_bytes
        return (self.sent + 1) * self.payload_bytes <= completed

    def wait(self, now):
        """다음 DATA를 보낼 수 있을 때까지 남은 시간(초)."""
        if self.sendable(now):
            return 0.0
        need = -(-(self.sent + 1) * self.payload_bytes // self.block_bytes) * self.block_bytes
        return max(0.0, self.begin + need / float(self.byte_rate) - now)

    def note_backlog(self, now):
        if self.paced:
            self.max_backlog = max(self.max_backlog, self.produced(now) - self.sent * self.payload_bytes)

    def next_iq(self):
        phase = self.first_sample % PERIOD
        iq = self.cache.get(phase)
        if iq is None:
            iq = self.table[phase * self.unit:(phase + self.pkt) * self.unit]
            self.cache[phase] = iq
        return iq


class Board(object):
    """듣는 소켓 하나와 접속 하나. 스레드 하나로 돈다."""

    def __init__(self, listener, options, out=None, err=None):
        self.listener = listener
        self.options = options
        self.out = out if out is not None else sys.stdout
        self.err = err if err is not None else sys.stderr
        self.conn = None
        self.peer = None
        self.stream = None
        self.done = False
        self.fail_start_left = options.fail_start
        self._reset_connection()

    # ---- 출력 ----
    def log(self, text):
        print(text, file=self.err)
        self.err.flush()

    def summary(self, stream, end, elapsed):
        info = {
            "limits": self.options.limits, "paced": stream.paced, "block_bytes": stream.block_bytes,
            "fc_hz": stream.cfg["fc_hz"], "fs_hz": stream.cfg["fs_hz"], "bw_hz": stream.cfg["bw_hz"],
            "ch_mask": stream.cfg["ch_mask"], "pkt_samples": stream.pkt, "n_blocks": stream.n_blocks,
            "data_messages": stream.sent, "samples_per_channel": stream.first_sample,
            "data_bytes": stream.sent * (sdrp.HEADER.size + sdrp.DATA_HEAD.size + stream.payload_bytes),
            "elapsed_s": round(elapsed, 6),
            "samples_per_s": round(stream.first_sample / elapsed, 1) if elapsed > 0 else 0.0,
            "cpu_s": round(time.process_time() - stream.cpu_begin, 3),      # 이 프로세스가 쓴 CPU 시간
            "max_backlog_bytes": stream.max_backlog,
            # 참고 표시일 뿐이다. 이 서버는 링이 차는 것을 흉내 내지 않는다.
            "ring_would_overflow": stream.max_backlog > RING_BYTES,
            "end": end,
        }
        print("FWBOARD " + json.dumps(info, sort_keys=True), file=self.out)
        self.out.flush()

    # ---- 접속 ----
    def _reset_connection(self):
        self.inbuf = bytearray()
        self.outq = collections.deque()               # 아직 다 못 보낸 메시지(통째로, 순서대로)
        self.out_offset = 0                           # outq[0]에서 이미 보낸 바이트
        self.stopping = False                         # 전송을 끝내는 ACK(STOP)이 아직 나가는 중
        self.last_progress = time.perf_counter()
        self.rx_seq = 0
        self.tx_seq = 0
        self.cfg = None

    @staticmethod
    def _reset_socket(sock):
        """RST로 끊는다(펌웨어의 tcp_abort)."""
        linger = struct.pack("hh" if sys.platform == "win32" else "ii", 1, 0)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, linger)
        except OSError:
            pass
        sock.close()

    def _drop(self, reset, end=None, final=True):
        """지금 접속을 닫는다. 전송 중이었으면 요약을 남긴다. final이면 --once의 '첫 접속이 끝남'으로 센다."""
        if self.stream is not None:
            self._finish_stream(end or "peer_closed", None)
        if self.conn is not None:
            if reset:
                self._reset_socket(self.conn)
            else:
                self.conn.close()
            self.conn = None
            if final and self.options.once:
                self.done = True
        self._reset_connection()

    def _accept(self):
        try:
            conn, peer = self.listener.accept()
        except (socket.timeout, OSError):
            return
        if self.conn is not None:
            if self.stream is not None or self.outq:
                self._reset_socket(conn)              # 접속은 하나. 전송 중이거나 보낼 것이 남았으면 새 접속을 끊는다
                return
            self.log("ICD_REPLACE_IDLE_CLIENT")       # 쉬는 접속은 죽은 접속일 수 있어 새 접속으로 바꾼다
            self._drop(reset=True, final=False)
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        conn.setblocking(False)                       # 보내다가 멈추지 않는다(펌웨어의 tcp_write와 같음)
        self.conn, self.peer = conn, peer
        self._reset_connection()
        self.log("ICD_CONNECT port={}".format(self.listener.getsockname()[1]))

    # ---- 보내기 ----
    def _send(self, msg_type, payload):
        """메시지 하나를 보낼 줄에 통째로 넣고 보낼 수 있는 만큼 보낸다. 접속이 죽었으면 닫고 False.

        메시지를 통째로 줄에 넣으므로 ACK는 언제나 DATA와 DATA 사이에 낀다.
        """
        head = sdrp.HEADER.pack(sdrp.MAGIC, sdrp.VERSION, msg_type, 0, self.tx_seq & 0xFFFFFFFF, len(payload))
        if not self.outq:
            self.last_progress = time.perf_counter()
        self.outq.append(head + payload)
        self.tx_seq += 1
        return self._flush()

    def _flush(self):
        """줄에 있는 것을 소켓이 받는 만큼 보낸다. 접속이 죽었으면 닫고 False."""
        while self.outq:
            chunk = self.outq[0]
            try:
                sent = self.conn.send(memoryview(chunk)[self.out_offset:])
            except (BlockingIOError, InterruptedError):
                break                                 # 받는 쪽이 느림: 다음에 이어서 보낸다
            except OSError as error:
                self.log("FW_BOARD send failed: {}".format(error))
                self._drop(reset=True, end="send_error")
                return False
            self.last_progress = time.perf_counter()
            self.out_offset += sent
            if self.out_offset == len(chunk):
                self.outq.popleft()
                self.out_offset = 0
        return True

    def _ack(self, cmd_type, status):
        return self._send(sdrp.T_ACK, sdrp.pack_ack(cmd_type, status))

    # ---- 명령 ----
    def _read(self):
        try:
            data = self.conn.recv(4096)
        except (BlockingIOError, InterruptedError):
            return
        except OSError:
            data = b""
        if not data:
            self._drop(reset=self.stream is not None)  # 상대가 끊음: 전송을 멈추고 닫는다(전송 중이었으면 RST)
            return
        self.inbuf.extend(data)
        while self.conn is not None and len(self.inbuf) >= sdrp.HEADER.size:
            magic, version, msg_type, reserved, seq, length = sdrp.HEADER.unpack_from(bytes(self.inbuf[:16]))
            if (magic != sdrp.MAGIC or version != sdrp.VERSION or reserved != 0
                    or seq != self.rx_seq & 0xFFFFFFFF or length > MAX_CMD_PAYLOAD):
                self.log("ICD_PROTOCOL_ERROR magic=0x{:08x} version={} seq={} expected={} len={}".format(
                    magic, version, seq, self.rx_seq & 0xFFFFFFFF, length))
                self._drop(reset=True, end="protocol_error")
                return
            total = sdrp.HEADER.size + length
            if len(self.inbuf) < total:
                break
            payload = bytes(self.inbuf[sdrp.HEADER.size:total])
            del self.inbuf[:total]
            self.rx_seq += 1
            self._command(msg_type, payload)

    def _command(self, msg_type, payload):
        running = self.stream is not None
        if msg_type == sdrp.T_CONFIG:
            if running:
                self._ack(msg_type, sdrp.ST_EINVAL)   # 전송 중에는 STOP만 받는다
                return
            self.cfg = None                           # 실패하면 앞의 설정도 지워진다
            status, cfg = sdrp.ST_EINVAL, dict.fromkeys(
                ("fc_hz", "fs_hz", "bw_hz", "ch_mask", "gain_mode", "gain_db", "pkt_samples"), 0)
            if len(payload) == sdrp.CONFIG.size:
                cfg = sdrp.unpack_config(payload)
                if check_config(cfg, self.options.limits) is None:
                    status, self.cfg = sdrp.ST_OK, cfg
            self.log("ICD_CONFIG fc_hz={fc_hz} fs_hz={fs_hz} bw_hz={bw_hz} ch_mask={ch_mask} gain_mode={gain_mode} "
                     "gain_db={gain_db} pkt_samples={pkt_samples} status={status}".format(status=status, **cfg))
            self._ack(msg_type, status)
        elif msg_type == sdrp.T_START:
            if running or len(payload) != sdrp.START.size or self.cfg is None:
                self._ack(msg_type, sdrp.ST_EINVAL)
                return
            if self.fail_start_left > 0:              # 일부러 내는 거절(펌웨어: 라디오 준비 안 됨, 5002가 쓰는 중)
                self.fail_start_left -= 1
                self._ack(msg_type, sdrp.ST_EIO)
                return
            n_blocks = sdrp.START.unpack(payload)[0]
            if not self._ack(msg_type, sdrp.ST_OK):   # ACK(START)이 어떤 DATA보다 먼저다
                return
            self.stream = Stream(self.cfg, n_blocks, self.options)
            self.stopping = False
            self.log("ICD_START n_blocks={} pkt_samples={} rx_mask={} fs_hz={} bytes_per_second={}".format(
                n_blocks, self.stream.pkt, self.cfg["ch_mask"], self.cfg["fs_hz"], self.stream.byte_rate))
        elif msg_type == sdrp.T_STOP:
            if payload:
                self._ack(msg_type, sdrp.ST_EINVAL)
            elif running:
                self._finish_stream("stop", sdrp.ST_OK)
            elif self.stopping:
                pass                                  # 멈추는 중: 그 전송의 ACK(STOP)이 이 STOP의 답이기도 하다
            else:
                self._ack(msg_type, sdrp.ST_OK)       # 쉬는 중의 STOP에도 펌웨어는 0으로 답한다
        else:
            self._ack(msg_type, sdrp.ST_ENOSYS)

    # ---- 전송 ----
    def _finish_stream(self, end, status):
        """전송을 끝낸다. status가 None이 아니면 ACK(STOP, status)를 보낸다."""
        stream, self.stream = self.stream, None
        elapsed = time.perf_counter() - stream.begin
        if status is not None:
            fault = 0 if status == sdrp.ST_OK else FAULT_TIMEOUT
            if fault:
                self.log("ICD_FAULT reason=0x{:08x} sent_blocks={} dma_completed={}".format(
                    fault, stream.sent, stream.produced(time.perf_counter()) // stream.block_bytes))
            self.log("ICD_STOP status={} fault=0x{:08x} sent_blocks={} samples_per_channel={}".format(
                status, fault, stream.sent, stream.first_sample))
            self.stopping = True
            self._ack(sdrp.T_STOP, status)
        self.summary(stream, end, elapsed)

    def _pump(self):
        stream = self.stream
        stream.note_backlog(time.perf_counter())
        for _ in range(SEND_BUDGET):
            if self.outq or not stream.sendable(time.perf_counter()):
                break                                 # 앞의 것을 다 보낸 뒤에 다음 DATA를 만든다
            head = sdrp.DATA_HEAD.pack(stream.first_sample, stream.num_ch, sdrp.FMT_CI16, stream.pkt)
            if not self._send(sdrp.T_DATA, head + stream.next_iq()):
                return
            stream.sent += 1
            stream.first_sample += stream.pkt
            if stream.n_blocks and stream.sent == stream.n_blocks:
                self._finish_stream("n_blocks", sdrp.ST_OK)
                return
            if self.options.fault_after and stream.sent == self.options.fault_after:
                self._finish_stream("fault", sdrp.ST_EIO)
                return

    # ---- 주 반복 ----
    def step(self):
        if self.stopping and not self.outq:
            self.stopping = False                     # ACK(STOP)이 나갔다: 이제 쉬는 중
        pending = bool(self.outq)
        if self.stream is not None and not pending:
            wait = min(IDLE_WAIT_S, self.stream.wait(time.perf_counter()))
        else:
            wait = IDLE_WAIT_S
        watch = [self.listener] + ([self.conn] if self.conn is not None else [])
        readable = select.select(watch, [self.conn] if pending else [], [], wait)[0]
        if self.listener in readable:
            self._accept()
        if self.conn is not None and self.conn in readable:
            self._read()
        if self.conn is not None and self.outq and self._flush() and self.outq:
            if time.perf_counter() - self.last_progress > STALL_TIMEOUT_S:
                self.log("FW_BOARD receiver stalled for {:.0f} s".format(STALL_TIMEOUT_S))
                self._drop(reset=True, end="stalled")
        if self.stream is not None:
            self._pump()
        if self.stream is not None and self.options.backlog_log > 0:
            self._log_backlog()

    def _log_backlog(self):
        """--backlog-log: 정해 둔 간격마다 이 전송에서 만든 양과 보낸 양을 한 줄로 적는다.

        produced_bytes: 샘플률대로 흐른 IQ 바이트(펌웨어라면 DMA가 링에 쓴 양). --no-pace면 "-".
        sent_bytes: DATA로 만든 IQ 바이트(헤더 제외. 요약의 max_backlog_bytes와 같은 기준).
        backlog_bytes: produced - sent. 요약의 max_backlog_bytes가 보는 값이다. --no-pace면 "-".
        outq_bytes: 만들었으나 아직 운영체제 소켓에 넘기지 못한 바이트(헤더 포함). 받는 쪽이 느리면 는다.
        운영체제 소켓 버퍼와 길에 든 양은 어느 값에도 잡히지 않는다.
        perf_s는 이 프로세스의 time.perf_counter(), time_s는 time.time()이다(다른 기록과 맞춰 보려고).
        """
        stream = self.stream
        period = self.options.backlog_log
        now = time.perf_counter()
        if stream.next_log is None:
            stream.next_log = stream.begin + period
        if now < stream.next_log:
            return
        # 다음 칸: now 뒤의 첫 칸. 늦게 깨어났으면 놓친 칸은 건너뛴다(줄 하나만 낸다).
        stream.next_log = stream.begin + (math.floor((now - stream.begin) / period) + 1) * period
        sent_bytes = stream.sent * stream.payload_bytes
        outq_bytes = sum(len(chunk) for chunk in self.outq) - self.out_offset
        if stream.paced:
            produced = stream.produced(now)
            produced_text, backlog_text = str(produced), str(produced - sent_bytes)
        else:
            produced_text = backlog_text = "-"
        self.log("FW_BACKLOG t_s={:.3f} perf_s={:.6f} time_s={:.3f} produced_bytes={} sent_bytes={} "
                 "backlog_bytes={} outq_bytes={} data_messages={}".format(
                     now - stream.begin, now, time.time(), produced_text, sent_bytes, backlog_text, outq_bytes,
                     stream.sent))

    def close(self):
        self._drop(reset=False, end="server_closed", final=False)


def serve(listener, options=None, stop_event=None, out=None, err=None):
    """listener(이미 bind, listen한 소켓)로 접속을 받아 처리한다. stop_event가 서거나 --once의 접속이 끝나면 돌아온다."""
    board = Board(listener, options or Options(), out, err)
    address = listener.getsockname()
    board.log("ICD_LISTEN ip={} port={} protocol=SDR_ICD_v1.0 max_pkt_samples={}".format(
        address[0], address[1], PKT_SAMPLES_MAX))
    board.log("FW_BOARD emulator limits={} source=\"{}\"".format(board.options.limits, FW_SOURCE))
    try:
        while not board.done and not (stop_event is not None and stop_event.is_set()):
            board.step()
    finally:
        board.close()
    return board


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bind", default="127.0.0.1", help="접속을 받을 IPv4 주소")
    parser.add_argument("--port", type=int, default=sdrp.DEFAULT_PORT)
    parser.add_argument("--no-pace", action="store_true", help="샘플률에 맞춰 기다리지 않고 최대 속도로 보낸다")
    parser.add_argument("--block-bytes", type=int, default=BLOCK_BYTES, help="내보내는 단위(펌웨어의 DMA 블록)")
    parser.add_argument("--amp", type=int, default=1024, help="RX1 진폭(RX2는 절반). 1-2047")
    parser.add_argument("--limits", choices=sorted(LIMITS), default="fw",
                        help="fw: 팀 펌웨어의 범위. icd: 참조 모의 보드의 범위(ICD가 정한 값도 보드 조건도 아님)")
    parser.add_argument("--fail-start", type=int, default=0, help="처음 N번의 START에 -5로 답한다")
    parser.add_argument("--fault-after", type=int, default=0, help="DATA를 N개 보낸 뒤 ACK(STOP, -5)로 끝낸다")
    parser.add_argument("--once", action="store_true", help="첫 접속이 끝나면 프로그램을 끝낸다")
    parser.add_argument("--backlog-log", type=float, default=0.0, metavar="SECONDS",
                        help="전송 중 이 간격(초, 0.01 이상)마다 FW_BACKLOG 줄(만든 양, 보낸 양, 밀린 양)을 표준 오류로 낸다. 0이면 끔")
    args = parser.parse_args(argv)
    if not 1 <= args.amp <= 2047:
        parser.error("--amp는 1-2047")
    if args.block_bytes < 1:
        parser.error("--block-bytes는 1 이상")
    if args.backlog_log != 0 and not args.backlog_log >= 0.01:
        parser.error("--backlog-log는 0(끔) 또는 0.01 이상")
    options = Options(no_pace=args.no_pace, block_bytes=args.block_bytes, amp=args.amp, limits=args.limits,
                      fail_start=args.fail_start, fault_after=args.fault_after, once=args.once,
                      backlog_log=args.backlog_log)
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if sys.platform == "win32":
        # Windows의 SO_REUSEADDR는 같은 포트를 두 프로그램이 함께 열게 한다. 그 반대인 독점 옵션을 쓴다.
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((args.bind, args.port))
    listener.listen(4)
    try:
        serve(listener, options)
    except KeyboardInterrupt:
        print("FW_BOARD stopped", file=sys.stderr)
    finally:
        listener.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
