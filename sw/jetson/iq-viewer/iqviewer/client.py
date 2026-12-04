"""ICD 클라이언트(수신 스레드). 접속, 설정, 수신, 검사, 손실 계산, 버퍼, 통계를 맡는다.

화면과 무관하다. PyQt를 불러오지 않는다.
"""
import socket
import threading
import time

import numpy as np

from . import SDRP_DIR  # noqa: F401  (sdrp를 불러올 경로를 준비한다)
import sdrp

# 상태 이름. 화면과 출력에 그대로 쓴다.
DISCONNECTED = "연결 안 됨"
CONFIGURING = "설정 중"
RECEIVING = "수신 중"
STOPPED = "정지"
REJECTED = "설정 거부"
STOPPING = "정지 중"
CLOSED = "닫힘"

DEFAULT_CONFIG = dict(fc_hz=915000000, fs_hz=1000000, bw_hz=1000000, ch_mask=1,
                      gain_mode=0, gain_db=0, pkt_samples=4096)

# CONFIG 필드가 가질 수 있는 값(ICD v1.0의 형식). ch_mask와 pkt_samples는 ICD의 뜻에 맞춰 좁혔다.
CONFIG_LIMITS = (("fc_hz", 0, (1 << 64) - 1), ("fs_hz", 0, (1 << 32) - 1), ("bw_hz", 0, (1 << 32) - 1),
                 ("ch_mask", 1, 3), ("gain_mode", 0, 255), ("gain_db", -32768, 32767),
                 ("pkt_samples", 1, (1 << 32) - 1))


def check_config(config):
    """CONFIG로 보낼 수 없는 값이 있으면 그 설명을, 없으면 None을 돌려준다."""
    for key, low, high in CONFIG_LIMITS:
        value = config.get(key)
        if isinstance(value, bool) or not isinstance(value, int):
            return "{}는 정수여야 합니다: {!r}".format(key, value)
        if not low <= value <= high:
            return "{}는 {}–{}이어야 합니다: {}".format(key, low, high, value)
    return None


class _Abort(Exception):
    """사용자가 요청한 정지가 끝나 접속을 닫는다."""


class _StopRequested(Exception):
    """메시지 사이에서 정지 요청을 발견했다."""


class IcdClient(object):
    """보드에 접속해 CONFIG와 START를 보내고 DATA를 받아 원형 버퍼에 쌓는다.

    client = IcdClient("192.168.55.100", 5000, config)
    client.start()
    iq = client.latest(32768)        # int16 (n, 2). 아직 그만큼 없으면 있는 만큼
    stats = client.stats()           # dict
    client.stop()                    # STOP을 보내고 ACK(STOP)을 기다린 뒤 닫는다
    """

    RECONNECT_S = 2.0        # 다시 접속하는 간격
    CONNECT_TIMEOUT_S = 3.0
    ACK_TIMEOUT_S = 5.0      # CONFIG, START의 ACK를 기다리는 시간
    STOP_TIMEOUT_S = 3.0     # STOP 뒤 ACK(STOP)을 기다리는 시간
    IDLE_TIMEOUT_S = 10.0    # 수신 중에 이 시간 동안 아무것도 오지 않으면 다시 접속한다
    POLL_S = 0.2             # 정지 요청을 확인하는 간격

    def __init__(self, host, port, config=None, buffer_samples=1 << 20):
        self.host, self.port = host, int(port)
        self.config = dict(DEFAULT_CONFIG)
        self.config.update(config or {})
        problem = check_config(self.config)
        if problem:
            raise ValueError(problem)
        self.channels = sdrp.channels_of(self.config["ch_mask"])   # 예: [0], [1], [0, 1]
        self.num_ch = len(self.channels)
        self.max_payload = sdrp.DATA_HEAD.size + self.config["pkt_samples"] * self.num_ch * 4
        self._ring = np.zeros((int(buffer_samples), self.num_ch, 2), dtype=np.int16)
        self._lock = threading.Lock()
        self._write = 0              # 다음에 쓸 위치
        self._stored = 0             # 버퍼에 들어 있는 샘플 수(최대 버퍼 크기)
        self._stats = dict(state=DISCONNECTED, detail="", connects=0, samples=0, bytes=0,
                           data_msgs=0, lost_samples=0, order_errors=0, format_errors=0,
                           link_errors=0, stream_samples=0)
        self._stop = threading.Event()
        self._stop_sent = False
        self._thread = None
        self._sock = None
        self._tx_seq = 0
        self._rx_seq = 0
        self._buf = bytearray(sdrp.HEADER.size + max(self.max_payload, 64))
        self._view = memoryview(self._buf)

    # ---- 화면 쪽에서 부르는 함수 -------------------------------------------------

    def start(self):
        if self._thread is not None:
            raise RuntimeError("이미 시작했습니다")
        self._thread = threading.Thread(target=self._run, name="icd-rx")
        self._thread.daemon = True
        self._thread.start()

    def stop(self, timeout=None):
        """정지를 요청하고 수신 스레드가 끝나기를 기다린다. 끝났으면 True."""
        self._stop.set()
        thread = self._thread
        if thread is None:
            return True
        thread.join(self.STOP_TIMEOUT_S + self.ACK_TIMEOUT_S + 2.0 if timeout is None else timeout)
        return not thread.is_alive()

    def running(self):
        return self._thread is not None and self._thread.is_alive()

    def latest(self, count, channel=0):
        """가장 최근의 샘플 count개를 복사해 돌려준다. int16 (n, 2), n <= count.

        channel은 받은 채널 중 몇 번째인가(0부터). ch_mask가 3이면 0은 RX1, 1은 RX2다.
        """
        if not 0 <= channel < self.num_ch:
            raise ValueError("channel {}이 범위를 벗어났습니다(받는 채널 {}개)".format(channel, self.num_ch))
        size = self._ring.shape[0]
        with self._lock:
            count = min(int(count), self._stored)
            begin = (self._write - count) % size
            if begin + count <= size:
                return self._ring[begin:begin + count, channel, :].copy()
            head = self._ring[begin:, channel, :]
            tail = self._ring[:begin + count - size, channel, :]
            return np.concatenate((head, tail))

    def stats(self):
        """누적 통계의 복사본. time은 읽은 시각(time.monotonic)이다."""
        with self._lock:
            out = dict(self._stats)
        out["time"] = time.monotonic()
        return out

    # ---- 수신 스레드 -------------------------------------------------------------

    def _set(self, state, detail=""):
        with self._lock:
            self._stats["state"] = state
            self._stats["detail"] = detail

    def _count(self, key, amount=1):
        with self._lock:
            self._stats[key] += amount

    def _run(self):
        while not self._stop.is_set():
            finished = False
            try:
                self._session()
                finished = True          # 설정 거부 또는 보드가 전송을 끝냄: 다시 접속하지 않는다
            except _Abort:
                pass
            except sdrp.ProtocolError as error:
                self._count("format_errors")
                self._set(DISCONNECTED, "형식 오류: {}".format(error))
            except (OSError, EOFError) as error:
                # socket.timeout과 ConnectionError는 OSError에 속한다.
                self._count("link_errors")
                self._set(DISCONNECTED, "{}: {}".format(type(error).__name__, error))
            finally:
                self._close_socket()
            if finished or self._stop.is_set():
                break
            self._stop.wait(self.RECONNECT_S)
        with self._lock:
            if self._stats["state"] not in (REJECTED, STOPPED):
                self._stats["state"] = CLOSED

    def _close_socket(self):
        sock, self._sock = self._sock, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    def _session(self):
        """접속 한 번. 설정이 거부되거나 보드가 전송을 끝내면 돌아오고, 그 밖의 끝은 예외로 알린다."""
        self._set(DISCONNECTED, "접속 시도: {}:{}".format(self.host, self.port))
        self._sock = socket.create_connection((self.host, self.port), self.CONNECT_TIMEOUT_S)
        self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._sock.settimeout(self.POLL_S)
        self._count("connects")
        self._tx_seq = 0
        self._rx_seq = 0             # ICD: seq는 방향마다 접속할 때 0부터 시작한다
        self._stop_sent = False
        self._set(CONFIGURING)

        try:
            self._send(sdrp.T_CONFIG, sdrp.pack_config(**self.config))
            status = self._expect_ack(sdrp.T_CONFIG)
            if status == sdrp.ST_OK:
                self._send(sdrp.T_START, sdrp.START.pack(0))
                status = self._expect_ack(sdrp.T_START)
        except _StopRequested:
            raise _Abort()           # 아직 받기 전이므로 STOP 없이 연결을 닫는다
        if status != sdrp.ST_OK:
            self._set(REJECTED, "보드가 설정을 거부함: {} ({})".format(
                sdrp.STATUS_NAME.get(status, "알 수 없는 오류"), status))
            return

        self._set(RECEIVING)
        with self._lock:
            self._stats["stream_samples"] = 0
        expected_first = 0           # first_sample은 START마다 0부터다
        deadline = None
        while True:
            if self._stop.is_set() and not self._stop_sent:
                self._send(sdrp.T_STOP)
                self._stop_sent = True
                self._set(STOPPING)
                deadline = time.monotonic() + self.STOP_TIMEOUT_S
            try:
                msg_type, length = self._recv_msg(self.max_payload, deadline, self.IDLE_TIMEOUT_S)
            except _StopRequested:
                continue             # 정지 요청이 들어왔다. STOP을 보내러 간다
            if msg_type == sdrp.T_DATA:
                expected_first = self._on_data(length, expected_first, discard=self._stop_sent)
            elif msg_type == sdrp.T_ACK:
                cmd_type, status = sdrp.unpack_ack(bytes(self._view[16:16 + length]))
                if cmd_type != sdrp.T_STOP or status != sdrp.ST_OK:
                    raise sdrp.ProtocolError(
                        "예상하지 않은 ACK: cmd_type 0x{:02X}, status {}".format(cmd_type, status))
                if self._stop_sent:
                    raise _Abort()   # 요청한 정지가 끝났다
                self._set(STOPPED, "보드가 전송을 끝냄")
                return
            else:
                raise sdrp.ProtocolError("예상하지 않은 메시지 종류 0x{:02X}".format(msg_type))

    def _send(self, msg_type, payload=b""):
        self._sock.settimeout(self.ACK_TIMEOUT_S)
        try:
            self._sock.sendall(sdrp.pack_msg(msg_type, self._tx_seq, payload))
        finally:
            self._sock.settimeout(self.POLL_S)
        self._tx_seq += 1

    def _expect_ack(self, cmd_type):
        deadline = time.monotonic() + self.ACK_TIMEOUT_S
        msg_type, length = self._recv_msg(64, deadline, None)
        if msg_type != sdrp.T_ACK:
            raise sdrp.ProtocolError("ACK를 기다렸는데 종류 0x{:02X}가 옴".format(msg_type))
        acked, status = sdrp.unpack_ack(bytes(self._view[16:16 + length]))
        if acked != cmd_type:
            raise sdrp.ProtocolError("ACK의 cmd_type 0x{:02X}가 보낸 명령 0x{:02X}와 다름".format(acked, cmd_type))
        return status

    def _recv_msg(self, max_payload, deadline, idle_timeout):
        """메시지 하나를 self._buf에 받는다. -> (type, payload_len). Payload는 self._view[16:16+len].

        메시지가 시작되기 전에 정지 요청이 들어오면 _StopRequested를 낸다(STOP을 아직 보내지 않았을 때).
        """
        self._recv_into(0, 16, deadline, idle_timeout, True)
        magic, version, msg_type, _reserved, seq, length = sdrp.HEADER.unpack_from(self._buf, 0)
        if magic != sdrp.MAGIC:
            raise sdrp.ProtocolError("magic 0x{:08X}가 0x{:08X}와 다름".format(magic, sdrp.MAGIC))
        if version != sdrp.VERSION:
            raise sdrp.ProtocolError("version {}이 {}과 다름".format(version, sdrp.VERSION))
        if length > max_payload:
            raise sdrp.ProtocolError("payload_len {}이 상한 {}을 넘음".format(length, max_payload))
        self._recv_into(16, length, deadline, idle_timeout, False)
        if seq != self._rx_seq:
            self._count("order_errors")
        self._rx_seq = (seq + 1) & 0xFFFFFFFF
        return msg_type, length

    def _recv_into(self, offset, count, deadline, idle_timeout, at_boundary):
        """count 바이트가 모일 때까지 받는다. TCP는 메시지를 나누거나 붙여서 전달한다.

        메시지 중간에서는 정지 요청이 있어도 그만두지 않는다(메시지의 경계를 잃지 않기 위해).
        """
        got = 0
        last_data = time.monotonic()
        while got < count:
            try:
                n = self._sock.recv_into(self._view[offset + got:offset + count])
            except socket.timeout:
                now = time.monotonic()
                if at_boundary and got == 0 and self._stop.is_set() and not self._stop_sent:
                    raise _StopRequested()
                if deadline is not None and now > deadline:
                    raise socket.timeout("응답을 기다리다 시간이 지남")
                if idle_timeout is not None and now - last_data > idle_timeout:
                    raise socket.timeout("{:.0f}초 동안 아무것도 오지 않음".format(idle_timeout))
                continue
            if n == 0:
                raise EOFError("보드가 연결을 닫음")
            got += n
            last_data = time.monotonic()
            # 바이트가 끊기지 않고 오면 위의 시간 초과가 나지 않으므로 여기서도 기한을 본다.
            if deadline is not None and last_data > deadline:
                raise socket.timeout("응답을 기다리다 시간이 지남")

    def _on_data(self, length, expected_first, discard):
        if length < sdrp.DATA_HEAD.size:
            raise sdrp.ProtocolError("DATA의 payload_len {}이 16보다 작음".format(length))
        first_sample, num_ch, fmt, n = sdrp.DATA_HEAD.unpack_from(self._buf, 16)
        if length != sdrp.DATA_HEAD.size + n * num_ch * 4:
            raise sdrp.ProtocolError("DATA의 payload_len {}이 16 + {} x {} x 4와 다름".format(length, n, num_ch))
        if num_ch != self.num_ch or fmt != sdrp.FMT_CI16:
            raise sdrp.ProtocolError("DATA의 num_ch {} 또는 fmt {}가 요청과 다름".format(num_ch, fmt))
        if discard:
            return first_sample + n      # STOP 뒤에 도착한 DATA는 버린다
        lost = first_sample - expected_first
        samples = np.frombuffer(self._buf, dtype="<i2", count=n * num_ch * 2, offset=32)
        samples = samples.reshape(n, num_ch, 2)
        size = self._ring.shape[0]
        if n > size:                     # 버퍼보다 큰 블록은 뒷부분만 남긴다
            samples = samples[n - size:]
        kept = samples.shape[0]
        with self._lock:
            end = self._write + kept
            if end <= size:
                self._ring[self._write:end] = samples
            else:
                split = size - self._write
                self._ring[self._write:] = samples[:split]
                self._ring[:end - size] = samples[split:]
            self._write = end % size
            self._stored = min(size, self._stored + kept)
            stats = self._stats
            stats["samples"] += n
            stats["stream_samples"] += n
            stats["bytes"] += sdrp.HEADER.size + length
            stats["data_msgs"] += 1
            if lost > 0:
                stats["lost_samples"] += lost
            elif lost < 0:
                stats["order_errors"] += 1   # first_sample이 뒤로 감
        return first_sample + n


class RateMeter(object):
    """stats()를 두 번 읽은 차이로 초당 샘플 수와 바이트 수를 구한다."""

    def __init__(self):
        self._last = None

    def update(self, stats):
        """-> (samples_per_s, bytes_per_s). 처음 부르면 (0.0, 0.0)."""
        last, self._last = self._last, stats
        if last is None:
            return 0.0, 0.0
        dt = stats["time"] - last["time"]
        if dt <= 0:
            return 0.0, 0.0
        return ((stats["samples"] - last["samples"]) / dt, (stats["bytes"] - last["bytes"]) / dt)
