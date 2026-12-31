"""보내는 프로그램: 보드에서 IQ를 받아 모든 프레임을 FFT하고, 합친 결과를 PC로 보낸다.

  보드 --ICD v1.0(TCP 5000)--> [받는 스레드] --대기열--> [계산하고 보내는 스레드] --SPF1(TCP 5300)--> PC

계산은 둘 가운데 고른다.
  --compute cpu(기본)  기준 구현(allframes.py, numpy). 어디서나 돌지만 낮은 샘플률(2.56, 5.12 MS/s)에서 쓴다.
  --compute gpu        젯슨의 GPU 라이브러리(sw/jetson/spec-gpu). 25.6 MS/s에서 쓴다. 먼저 빌드해야 한다.

  python ref_server.py --board-host 127.0.0.1 --fs 2560000 --nfft 4096 --overlap 50

- 결과 하나에 합치는 양은 시계가 아니라 샘플 수로 센다(fs x --period-ms). 그래서 결과마다 든 신호의 길이가 같다.
- 받는 스레드는 계산이나 PC를 기다리지 않는다. 대기열이 차면 새 블록을 버리고 센다(samples_dropped).
- PC가 없거나 느리면 그 결과를 버리고 센다(results_dropped). PC는 언제든 끊고 다시 접속해도 된다.
- 보드가 끊기면 2초 뒤 다시 접속한다. 보드가 스스로 전송을 끝냈거나 설정을 거절했으면 끝낸다.
- 상태가 바뀔 때마다 표준 오류에 "SPEC_..." 한 줄, 끝날 때 표준 출력에 "SPECREF {...}"(JSON) 한 줄을 낸다.
  --status-s를 주면 그 간격마다 지금 상태를 "SPEC_STATUS ..." 한 줄로 적는다.
- Ctrl+C, SIGTERM, SIGHUP(SSH가 끊김)이면 보드에 STOP을 보내고 받아 둔 것까지 계산한 뒤 끝낸다.

끝나는 값: 0 정상, 1 이 프로그램의 오류(포트를 열지 못함, GPU를 쓰지 못함도 1), 2 보드가 CONFIG나 START를 거절함(틀린 옵션도 2),
3 샘플을 하나도 받지 못함, 4 보드가 장애로 끝냄(ACK(STOP)의 status가 0이 아님).
Python 3.6 문법과 표준 라이브러리, numpy, sw/shared/sdrp/sdrp.py만 쓴다. 젯슨과 PC에서 같은 파일을 쓴다.
"""
import argparse
import collections
import json
import os
import queue
import select
import signal
import socket
import struct
import sys
import threading
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
GPU_DIR = os.path.join(HERE, "..", "..", "jetson", "spec-gpu", "python")
sys.path.insert(0, os.path.join(HERE, "..", "sdrp"))
import allframes  # noqa: E402
import sdrp  # noqa: E402
import specframe  # noqa: E402

STATE_NAME = {specframe.STATE_CONNECTING: "connecting", specframe.STATE_RECEIVING: "receiving",
              specframe.STATE_LOST: "lost"}

Block = collections.namedtuple("Block", "first_sample iq t_arrival samples_in samples_lost samples_dropped")
Block.__doc__ = """대기열에 넣는 블록 하나.

iq: int16 (n, 2), 계산할 채널 하나. t_arrival: 다 받은 시각(perf_counter).
samples_in, samples_lost, samples_dropped: 이 블록까지의 누적. 결과에는 이 값을 적는다. 계산하는 동안 더 받은
블록이 섞이지 않으므로, 결과 하나 안에서 "받은 샘플"과 "계산한 프레임"이 서로 맞는다.
"""


class BoardReceiver(object):
    """ICD v1.0의 PC 쪽. 보드에 접속해 CONFIG와 START를 보내고, DATA를 검사해 대기열에 넣는다(스레드 하나)."""

    CONNECT_S = 2.0       # 접속의 시간 제한
    ACK_S = 5.0           # CONFIG, START의 ACK를 기다리는 시간
    STOP_S = 3.0          # STOP 뒤 ACK(STOP)을 기다리는 시간
    IDLE_S = 10.0         # 이만큼 아무것도 오지 않으면 끊긴 것으로 본다
    RETRY_S = 2.0         # 다시 접속하기 전에 쉬는 시간
    POLL_S = 0.1          # 끝내라는 요청을 확인하는 간격

    def __init__(self, args, blocks, log):
        self.args, self.blocks, self._log = args, blocks, log
        self.state = specframe.STATE_CONNECTING
        # 누적. 이 스레드만 고치고 다른 스레드는 읽기만 한다. 샘플 수는 채널 하나의 것이다.
        self.samples_in = self.samples_lost = self.samples_dropped = 0
        self.seq_errors = 0         # ICD의 seq가 이어지지 않거나 first_sample이 뒤로 간 횟수
        self.streams = 0            # START가 받아들여진 횟수
        self.end_code = 1           # 이 스레드가 끝날 때 정해진다. 예상하지 못한 오류로 죽으면 1이 남는다
        channels = sdrp.channels_of(args.ch_mask)
        self._num_ch, self._index = len(channels), channels.index(args.channel - 1)
        self._max_payload = max(64, sdrp.DATA_HEAD.size + args.pkt_samples * self._num_ch * 4)
        self._sock = None
        self._tx_seq = self._rx_seq = 0
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, name="board")
        self._thread.daemon = True

    def start(self):
        self._thread.start()

    def stop(self):
        """STOP을 보내고 끝내라고 알린다. 기다리지 않는다."""
        self._stop.set()

    def running(self):
        return self._thread.is_alive()

    def join(self, timeout=None):
        self._thread.join(timeout)

    def _run(self):
        code, told = 0, None
        while not self._stop.is_set():
            problem = None
            try:
                code = self._session()
            except (sdrp.ProtocolError, EOFError, OSError) as error:
                problem = "{}: {}".format(type(error).__name__, error)
            finally:
                if self._sock is not None:
                    self._sock.close()
                    self._sock = None
                if self.state == specframe.STATE_RECEIVING:
                    self.state = specframe.STATE_LOST
                    told = None
            if problem is None:
                break
            if problem != told:             # 같은 까닭으로 되풀이해 실패하면 한 번만 적는다
                self._log("SPEC_BOARD_LOST {}".format(problem))
                told = problem
            self._stop.wait(self.RETRY_S)
        self.end_code = code

    def _session(self):
        """접속 한 번. -> 끝나는 값(0 STOP으로 끝냈거나 보드가 스스로 끝냄, 2 거절, 4 장애). 끊기면 예외를 낸다."""
        args = self.args
        self._sock = socket.create_connection((args.board_host, args.board_port), self.CONNECT_S)
        self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._sock.settimeout(self.IDLE_S)      # 메시지 가운데에서 멈추면 이 시간 뒤에 끊긴 것으로 본다
        self._tx_seq = self._rx_seq = 0
        for cmd_type, payload in ((sdrp.T_CONFIG, config_payload(args)), (sdrp.T_START, sdrp.START.pack(0))):
            status = self._command(cmd_type, payload)
            if status != sdrp.ST_OK:
                self._log("SPEC_BOARD_REJECTED cmd={} status={}".format(sdrp.TYPE_NAME[cmd_type], status_text(status)))
                return 2
        self.streams += 1
        self.state = specframe.STATE_RECEIVING
        self._log("SPEC_BOARD_START host={} port={} fc_hz={} fs_hz={} ch_mask={}".format(
            args.board_host, args.board_port, args.fc, args.fs, args.ch_mask))
        return self._receive()

    def _receive(self):
        expected = 0                            # START마다 first_sample은 0부터 센다
        last_rx = time.perf_counter()
        stop_by = None                          # STOP을 보냈으면 ACK(STOP)을 기다릴 기한
        while True:
            if stop_by is None and self._stop.is_set():
                self._send(sdrp.T_STOP)
                stop_by = time.perf_counter() + self.STOP_S
            message = self._next(self.POLL_S)
            now = time.perf_counter()
            if stop_by is not None and now > stop_by:
                self._log("SPEC_BOARD_STOP no_ack")
                return 0
            if message is None:
                if now - last_rx > self.IDLE_S:
                    raise EOFError("{:g}초 동안 아무것도 오지 않음".format(self.IDLE_S))
                continue
            last_rx = now
            msg_type, payload = message
            if msg_type == sdrp.T_DATA:
                if stop_by is None:             # STOP을 보낸 뒤에 온 DATA는 쓰지 않는다
                    expected = self._store(payload, expected, now)
                continue
            acked, status = self._ack_of(msg_type, payload)
            if acked != sdrp.T_STOP:
                raise sdrp.ProtocolError("수신 중에 0x{:02X}의 ACK가 옴".format(acked))
            self._log("SPEC_BOARD_STOP {} status={}".format(
                "requested" if stop_by is not None else "by_board", status_text(status)))
            return 0 if status == sdrp.ST_OK else 4

    def _store(self, payload, expected, now):
        """DATA 하나를 검사해 대기열에 넣는다. -> 다음 DATA가 가져야 할 first_sample."""
        first_sample, num_ch, fmt, count, iq = sdrp.unpack_data(payload)
        if (num_ch, fmt) != (self._num_ch, sdrp.FMT_CI16):
            raise sdrp.ProtocolError("DATA의 num_ch {}, fmt {}가 요청과 다름".format(num_ch, fmt))
        if first_sample > expected:
            self.samples_lost += first_sample - expected
        elif first_sample < expected:
            self.seq_errors += 1
        samples = np.frombuffer(iq, dtype="<i2").reshape(count, num_ch, 2)[:, self._index]
        total = self.samples_in + count
        try:
            self.blocks.put_nowait(Block(first_sample, samples, now, total, self.samples_lost, self.samples_dropped))
        except queue.Full:
            self.samples_dropped += count
        self.samples_in = total                 # 맨 뒤에 고친다: 이 값을 본 스레드에게는 이 블록의 처리가 끝나 있다
        return first_sample + count

    def _command(self, cmd_type, payload):
        """전송 전의 명령 하나를 보내고 그 ACK를 기다린다. -> status."""
        self._send(cmd_type, payload)
        message = self._next(self.ACK_S)
        if message is None:
            raise EOFError("{:g}초 안에 ACK가 오지 않음".format(self.ACK_S))
        acked, status = self._ack_of(*message)
        if acked != cmd_type:
            raise sdrp.ProtocolError("0x{:02X}의 ACK를 기다렸는데 0x{:02X}의 것이 옴".format(cmd_type, acked))
        return status

    @staticmethod
    def _ack_of(msg_type, payload):
        if msg_type != sdrp.T_ACK:
            raise sdrp.ProtocolError("예상하지 않은 종류 0x{:02X}".format(msg_type))
        return sdrp.unpack_ack(payload)

    def _send(self, msg_type, payload=b""):
        self._sock.sendall(sdrp.pack_msg(msg_type, self._tx_seq, payload))
        self._tx_seq += 1

    def _next(self, wait_s):
        """wait_s 안에 시작된 메시지 하나를 끝까지 받는다. -> (종류, 본문). 아무것도 오지 않으면 None."""
        if not select.select([self._sock], [], [], wait_s)[0]:
            return None
        msg_type, seq, payload = sdrp.recv_msg(self._sock, self._max_payload)
        if seq != self._rx_seq:
            self.seq_errors += 1
        self._rx_seq = (seq + 1) & 0xFFFFFFFF
        return msg_type, payload


class ResultLink(object):
    """결과를 받는 PC와의 접속 하나. 어떤 호출도 PC를 기다리지 않는다."""

    # 운영체제의 보내기 버퍼(바이트). 크게 두면 느린 PC가 다시 읽을 때 한참 지난 결과부터 받는다.
    SEND_BUFFER = 1 << 18

    def __init__(self, bind, port, log):
        self._log = log
        self._listener = open_listener(bind, port)
        self._listener.setblocking(False)
        self.address = self._listener.getsockname()
        self.accepted = 0                       # 받아들인 접속 수
        self._conn = None
        self._rest = memoryview(b"")            # 앞 메시지에서 아직 못 보낸 나머지

    def connected(self):
        return self._conn is not None

    def poll(self):
        """새 접속을 받고, PC가 끊었는지 보고, 남은 조각을 이어 보낸다. 되풀이해서 부른다."""
        while True:
            try:
                conn, peer = self._listener.accept()
            except OSError:
                break                           # 온 접속이 없다. 받기 전에 끊긴 접속이었어도 다음 poll에서 다시 본다
            self._drop("replaced")              # 한 번에 하나. 나중에 온 PC가 이긴다
            conn.setblocking(False)
            conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            conn.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, self.SEND_BUFFER)
            self._conn = conn
            self.accepted += 1
            self._log("SPEC_PC_CONNECT ip={} port={}".format(*peer[:2]))
        if self._conn is not None:
            try:
                if not self._conn.recv(4096):   # PC가 보낸 것은 읽어서 버린다(PC는 보기만 한다)
                    self._drop("closed_by_pc")
            except (BlockingIOError, InterruptedError):
                pass
            except OSError as error:
                self._drop(type(error).__name__)
        self._flush()

    def send(self, message):
        """-> 보내기 시작했으면 True. PC가 없거나 앞 메시지가 아직 남아 있으면 False(이 메시지는 버린다).

        앞 메시지를 다 보내기 전에는 새 메시지를 시작하지 않는다. 그래서 버려도 메시지의 경계는 깨지지 않는다.
        """
        self.poll()
        if self._conn is None or len(self._rest):
            return False
        self._rest = memoryview(message)
        self._flush()
        return True

    def close(self):
        self._drop("server_closed")
        self._listener.close()

    def _flush(self):
        while self._conn is not None and len(self._rest):
            try:
                self._rest = self._rest[self._conn.send(self._rest):]
            except (BlockingIOError, InterruptedError):
                return                          # 버퍼가 찼다: 다음 poll에서 잇는다
            except OSError as error:
                self._drop(type(error).__name__)

    def _drop(self, reason):
        if self._conn is not None:
            self._conn.close()
            self._conn = None
            self._log("SPEC_PC_CLOSE reason={}".format(reason))
        self._rest = memoryview(b"")


class SpectrumServer(object):
    """받은 블록을 계산해 결과를 보낸다. start로 두 스레드를 띄우고, stop 뒤 join으로 끝을 기다린다."""

    STATUS_S = 1.0        # 보낼 결과가 이만큼 없으면 상태만 든 메시지를 보낸다
    POLL_S = 0.02         # 블록이 없을 때 PC 쪽을 살피는 간격

    def __init__(self, args, err=None):
        self.args = args
        self._err = err if err is not None else sys.stderr
        self.hop = allframes.hop_for(args.nfft, args.overlap)
        self.frames = make_frames(args, self.hop)       # 포트를 열기 전에 GPU 준비를 끝낸다
        self.blocks = queue.Queue(args.queue_blocks)
        self.receiver = BoardReceiver(args, self.blocks, self._log)
        self.link = ResultLink(args.pc_bind, args.pc_port, self._log)
        self.port = self.link.address[1]
        self.results = 0                        # 만든 결과 수. 다음 결과의 순번이기도 하다
        self.results_dropped = 0                # 그중 PC로 보내지 못하고 버린 수
        self.queue_max = 0                      # 계산을 기다린 블록이 가장 많았을 때의 수
        self.exit_code = 1                      # 계산 스레드가 오류로 죽으면 이 값이 남는다
        self._period = max(1, int(round(args.fs * args.period_ms / 1000.0)))      # 결과 하나에 넣을 샘플 수
        self._room = self._period               # 이번 결과에 더 넣을 샘플 수
        self._arrivals = collections.deque()    # (블록의 끝 샘플 번호, 도착한 시각). 늦음을 셈하는 데 쓴다
        self._counts = (0, 0, 0)                # 마지막으로 계산에 넣은 샘플까지의 누적(받음, 빠짐, 버림)
        self._begin = self._last_message = self._cpu_begin = 0.0
        self._mark = (0.0, 0, 0, 0)             # 앞 상태 줄을 적은 시각과 그때의 샘플, 프레임, 결과 수
        self._queue_top, self._late_top = 0, None       # 앞 상태 줄 뒤로 가장 큰 대기열과 늦음(초)
        self._thread = threading.Thread(target=self._run, name="compute")
        self._thread.daemon = True

    def start(self):
        self._log("SPEC_LISTEN ip={} port={} format=SPF1".format(*self.link.address[:2]))
        self._begin = self._last_message = time.perf_counter()
        self._cpu_begin = time.process_time()
        self._mark = (self._begin, 0, 0, 0)
        self.receiver.start()
        self._thread.start()

    def stop(self):
        """보드에 STOP을 보내고, 받아 둔 블록까지 계산한 뒤 끝내라고 알린다. 기다리지 않는다."""
        self.receiver.stop()

    def running(self):
        return self._thread.is_alive()

    def join(self, timeout=None):
        self._thread.join(timeout)

    def summary(self):
        receiver = self.receiver
        return {"compute": self.args.compute, "queue_max": self.queue_max, "queue_blocks": self.args.queue_blocks,
                "fc_hz": self.args.fc, "fs_hz": self.args.fs, "nfft": self.args.nfft, "hop": self.hop,
                "period_samples": self._period, "streams": receiver.streams, "seq_errors": receiver.seq_errors,
                "samples_in": receiver.samples_in, "samples_lost": receiver.samples_lost,
                "samples_dropped": receiver.samples_dropped, "samples_unused": self.frames.samples_unused,
                "frames_done": self.frames.frames_done, "results": self.results,
                "results_dropped": self.results_dropped,
                "elapsed_s": round(time.perf_counter() - self._begin, 3),
                "cpu_s": round(time.process_time() - self._cpu_begin, 3)}       # start 뒤로 쓴 CPU 시간(모든 스레드)

    def _log(self, text):
        try:
            print(text, file=self._err)
            self._err.flush()
        except OSError:
            pass                                 # 터미널이 사라졌다(SSH가 끊김). 적지 못해도 받기와 STOP은 계속한다

    def _run(self):
        try:
            while True:
                self.link.poll()
                # 받는 스레드가 고치는 차례(블록을 넣음 -> 상태를 바꿈 -> 끝남)의 거꾸로 본다. 그래야 전송이 끝난 것을
                # 보고도 대기열이 비어 있으면, 그 전송의 블록을 정말 다 꺼낸 것이다.
                ended = not self.receiver.running()
                receiving = self.receiver.state == specframe.STATE_RECEIVING
                waiting = self.blocks.qsize()            # 꺼내는 것은 이 스레드뿐이라 꺼내기 바로 앞이 가장 많다
                try:
                    block = self.blocks.get(timeout=self.POLL_S)
                except queue.Empty:
                    if not receiving:
                        self._emit()                     # 스트림이 끝났다: 주기가 안 찼어도 남은 결과를 내보낸다
                    if ended:
                        break
                else:
                    self._queue_top = max(self._queue_top, waiting, 1)
                    self.queue_max = max(self.queue_max, self._queue_top)
                    self._compute(block)
                now = time.perf_counter()
                if now - self._last_message >= self.STATUS_S:
                    self._send_status()
                if 0 < self.args.status_s <= now - self._mark[0]:
                    self._log_status(now)
            self.exit_code = self.receiver.end_code or (0 if self.receiver.samples_in else 3)
        finally:
            self.receiver.stop()
            self.link.close()
            # 계산이 오류로 죽었을 때, 보드에 STOP을 보내기 전에 프로그램이 끝나지 않게 기다린다.
            self.receiver.join(self.receiver.STOP_S + 2.0)
            if self.args.compute == "gpu":
                self.frames.close()

    def _compute(self, block):
        """블록을 계산에 넣는다. 결과 하나의 분량이 차면 블록 가운데에서라도 잘라 내보낸다."""
        if self._arrivals and block.first_sample < self._arrivals[-1][0]:
            self._emit()                                 # 샘플 번호가 0부터 다시 시작했다: 앞 스트림의 남은 결과
            self._arrivals.clear()
        count = len(block.iq)
        self._arrivals.append((block.first_sample + count, block.t_arrival))
        done = 0
        while done < count:
            part = block.iq[done:done + self._room]
            self.frames.push(part, block.first_sample + done)
            done += len(part)
            self._room -= len(part)
            self._counts = (block.samples_in - (count - done), block.samples_lost, block.samples_dropped)
            if not self._room:
                self._emit()

    def _emit(self):
        """쌓인 프레임을 결과 하나로 보낸다. 프레임이 없으면 보내지 않는다."""
        self._room = self._period
        result = self.frames.take()
        if result is None:
            return
        while self._arrivals[0][0] <= result.first_sample:
            self._arrivals.popleft()                     # 이제 맨 앞이 이 결과의 첫 샘플이 든 블록이다
        lateness_s = time.perf_counter() - self._arrivals[0][1]
        self._late_top = max(self._late_top or 0.0, lateness_s)
        sent = self.link.send(self._message(
            self._counts, result.avg, result.peak, frames=result.frames, first_sample=result.first_sample,
            flags=specframe.FLAG_AFTER_GAP if result.after_gap else 0,
            lateness_us=min(int(lateness_s * 1e6), 0xFFFFFFFF)))
        self.results += 1
        if not sent:
            self.results_dropped += 1
        self._last_message = time.perf_counter()

    def _send_status(self):
        receiver = self.receiver
        self.link.send(self._message((receiver.samples_in, receiver.samples_lost, receiver.samples_dropped)))
        self._last_message = time.perf_counter()

    def _log_status(self, now):
        """앞 상태 줄 뒤로의 속도와 지금까지의 누적을 한 줄로 적는다."""
        receiver, (then, samples, frames, results) = self.receiver, self._mark
        self._mark = (now, receiver.samples_in, self.frames.frames_done, self.results)
        self._log("SPEC_STATUS state={} pc={} rx_msps={:.2f} frames_per_s={:.0f} results_per_s={:.1f} late_ms_max={} "
                  "queue_max={}/{} lost={} dropped={} seq_errors={} results_dropped={}".format(
                      STATE_NAME[receiver.state], "yes" if self.link.connected() else "no",
                      (self._mark[1] - samples) / (now - then) / 1e6, (self._mark[2] - frames) / (now - then),
                      (self._mark[3] - results) / (now - then),
                      "-" if self._late_top is None else "{:.1f}".format(1000.0 * self._late_top),
                      self._queue_top, self.args.queue_blocks, receiver.samples_lost, receiver.samples_dropped,
                      receiver.seq_errors, self.results_dropped))
        self._queue_top, self._late_top = 0, None

    def _message(self, counts, avg=None, peak=None, frames=0, first_sample=0, flags=0, lateness_us=0):
        args = self.args
        return specframe.pack(
            avg, peak, seq=self.results & 0xFFFFFFFF, fc_hz=args.fc, fs_hz=args.fs, nfft=args.nfft, hop=self.hop,
            frames=frames, first_sample=first_sample, samples_in=counts[0], frames_done=self.frames.frames_done,
            samples_lost=counts[1], samples_dropped=counts[2], results_dropped=self.results_dropped & 0xFFFFFFFF,
            lateness_us=lateness_us, full_scale=args.full_scale, channel=args.channel - 1, state=self.receiver.state,
            flags=flags | (specframe.FLAG_GPU if args.compute == "gpu" else 0), t_send_ns=int(time.time() * 1e9))


class ComputeError(Exception):
    """계산할 장치를 쓸 수 없다."""


def make_frames(args, hop):
    """--compute에 맞는 계산. -> AllFrames 또는 같은 함수를 가진 GpuFrames."""
    if args.compute == "cpu":
        return allframes.AllFrames(args.nfft, hop, args.full_scale)
    if GPU_DIR not in sys.path:
        sys.path.insert(0, GPU_DIR)
    try:
        import gpuframes
    except ImportError as error:
        raise ComputeError("{}: {}".format(os.path.normpath(GPU_DIR), error))
    try:
        return gpuframes.GpuFrames(args.nfft, hop, args.full_scale)
    except (OSError, gpuframes.SpecGpuError) as error:
        raise ComputeError(" ".join(str(error).split()))


def open_listener(bind, port):
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    if sys.platform == "win32":
        # Windows의 SO_REUSEADDR는 같은 포트를 두 프로그램이 함께 열게 한다. 그 반대인 독점 옵션을 쓴다.
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    else:
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind((bind, port))
    listener.listen(4)
    return listener


def config_payload(args):
    return sdrp.pack_config(args.fc, args.fs, args.bw, args.ch_mask, args.gain_mode, args.gain_db, args.pkt_samples)


def status_text(status):
    return "{} ({})".format(status, sdrp.STATUS_NAME.get(status, "?"))


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    board = p.add_argument_group("보드 쪽")
    board.add_argument("--board-host", default="127.0.0.1", help="보드(모의 보드)의 주소")
    board.add_argument("--board-port", type=int, default=sdrp.DEFAULT_PORT)
    board.add_argument("--fc", type=int, default=2437000000, help="중심 주파수(Hz). 기본은 Wi-Fi 채널 6")
    board.add_argument("--fs", type=int, default=2560000, help="샘플률(Hz)")
    board.add_argument("--bw", type=int, default=None, help="RF 대역폭(Hz). 기본은 fs / 1.28(팀 기준)")
    board.add_argument("--ch-mask", type=int, default=1, choices=(1, 2, 3), help="1=RX1, 2=RX2, 3=둘 다")
    board.add_argument("--gain-mode", type=int, default=0, choices=(0, 1, 2))
    board.add_argument("--gain-db", type=int, default=0)
    board.add_argument("--pkt-samples", type=int, default=65536, help="DATA 하나의 채널당 샘플 수")
    board.add_argument("--queue-blocks", type=int, default=64, help="계산을 기다리는 블록(DATA)의 최대 수")
    calc = p.add_argument_group("계산")
    calc.add_argument("--compute", default="cpu", choices=("cpu", "gpu"),
                      help="cpu = numpy(기본), gpu = 젯슨의 GPU 라이브러리(sw/jetson/spec-gpu를 먼저 빌드)")
    calc.add_argument("--channel", type=int, default=None, choices=(1, 2), help="계산할 채널. 기본은 받는 첫 채널")
    calc.add_argument("--full-scale", type=float, default=2048.0, help="0 dBFS로 볼 int16 값. 보드 2048, SG 32767")
    calc.add_argument("--nfft", type=int, default=4096, choices=(1024, 4096, 16384))
    calc.add_argument("--overlap", type=int, default=50, choices=sorted(allframes.HOPS), help="프레임의 겹침(%%)")
    calc.add_argument("--period-ms", type=float, default=50.0, help="결과 하나에 합치는 신호의 길이(ms)")
    pc = p.add_argument_group("PC 쪽")
    pc.add_argument("--pc-bind", default="127.0.0.1", help="PC의 접속을 받을 주소. 다른 기기에서 받으려면 이 기기의 주소(USB로 이은 PC면 192.168.55.1)")
    pc.add_argument("--pc-port", type=int, default=specframe.DEFAULT_PORT)
    p.add_argument("--duration", type=float, default=0.0, help="이 시간(초) 뒤에 끝낸다. 0이면 Ctrl+C까지")
    p.add_argument("--status-s", type=float, default=0.0, help="이 간격(초)마다 지금 상태를 한 줄 적는다. 0이면 적지 않는다")
    args = p.parse_args(argv)
    if args.status_s < 0:
        p.error("--status-s는 0 이상이어야 합니다")
    if args.bw is None:
        args.bw = int(round(args.fs / 1.28))
    channels = [index + 1 for index in sdrp.channels_of(args.ch_mask)]
    if args.channel is None:
        args.channel = channels[0]
    if args.channel not in channels:
        p.error("--channel {}은 --ch-mask {}에 없는 채널입니다".format(args.channel, args.ch_mask))
    for name in ("full_scale", "period_ms", "queue_blocks", "pkt_samples"):
        if getattr(args, name) <= 0:
            p.error("--{}은 0보다 커야 합니다".format(name.replace("_", "-")))
    try:
        config_payload(args)
    except struct.error as error:
        p.error("ICD의 CONFIG 칸에 들어가지 않는 값이 있습니다: {}".format(error))
    return args


def main(argv=None):
    args = parse_args(argv)
    told = []                                    # 받은 끝내기 신호
    for name in ("SIGTERM", "SIGHUP"):           # Windows에는 SIGHUP이 없다
        number = getattr(signal, name, None)
        if number is not None and signal.getsignal(number) != signal.SIG_IGN:       # nohup으로 띄웠으면 그대로 무시한다
            signal.signal(number, lambda got, _frame: told.append(got))
    try:
        server = SpectrumServer(args)
    except ComputeError as error:
        print("SPEC_GPU_FAILED {}".format(error), file=sys.stderr)
        return 1
    begin = time.perf_counter()
    server.start()
    try:
        while server.running() and not told and not 0 < args.duration <= time.perf_counter() - begin:
            time.sleep(0.05)
    except KeyboardInterrupt:
        pass
    server.stop()
    server.join()
    try:
        print("SPECREF " + json.dumps(server.summary(), sort_keys=True))
    except OSError:
        pass
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.flush()
        except OSError:                          # 터미널이 사라졌다. 파이썬이 끝나며 다시 적다가 끝나는 값을 120으로 바꾸지 않게 한다
            os.dup2(os.open(os.devnull, os.O_WRONLY), stream.fileno())
    return server.exit_code


if __name__ == "__main__":
    sys.exit(main())
