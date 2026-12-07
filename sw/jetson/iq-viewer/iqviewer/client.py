"""ICD 클라이언트(수신 스레드). 접속, 설정, 수신, 검사, 손실 계산, 버퍼, 통계를 맡는다.

화면과 무관하다. PyQt를 불러오지 않는다.
UDP 모드(실험 기능, 작업 261205 viewer-udp): 명령과 ACK는 TCP, DATA만 UDP로 받는다(팀에 제안한 ICD 확장,
docs/proposals/sdr-icd-udp-draft.md). 기본은 TCP이고, TCP를 고르면 이전과 같은 바이트를 보낸다.
"""
import select
import socket
import threading
import time

import numpy as np

from . import SDRP_DIR  # noqa: F401  (sdrp를 불러올 경로를 준비한다)
from . import lateness
import sdrp
import sdrp_udp

# 상태 이름. 화면과 출력에 그대로 쓴다.
STOPPED = "정지"                    # 시작 전, 사용자가 정지해 ACK(STOP)을 받음(status가 0이 아니면 이유에 적음), 보드가 전송을 끝냄
                                    # (status가 0이 아니면 "보드가 장애로 전송을 끝냄"), 정지를 요청했으나 STOP을 보내기 전에
                                    # 끝남(이유에 "정지 요청 중 ..."을 적음)
STOPPED_NO_ACK = "정지(ACK 없음)"   # 사용자가 정지했으나 ACK(STOP)을 받지 못하고 끝남(기한, 보드가 닫음, 형식 오류)
CONNECTING = "접속 중"
DISCONNECTED = "연결 안 됨"         # 이번 시작 뒤 한 번도 수신하지 못함
LOST = "연결 끊김"                  # 수신한 적이 있는데 연결이 끊김(다시 접속을 시도함)
CONFIGURING = "설정 중"
RECEIVING = "수신 중"
REJECTED = "설정 거부"
STOPPING = "정지 중"
CLOSED = "닫힘"                     # 위 어느 것도 아닌 채로 수신 스레드가 끝남(정상 경로에서는 나오지 않음)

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


TRANSPORTS = ("tcp", "udp")
UDP_LIMIT_TEXT = "UDP에서는 1채널 {}, 2채널 {} 이하여야 합니다".format(
    sdrp_udp.max_pkt_samples(1), sdrp_udp.max_pkt_samples(2))


def udp_pkt_limit(ch_mask):
    """UDP에서 쓸 수 있는 pkt_samples의 상한(DATA 하나가 1,472바이트 이하, 제안 8.2). ch_mask 1, 2 -> 360, 3 -> 180."""
    return sdrp_udp.max_pkt_samples(len(sdrp.channels_of(ch_mask)))


def check_transport(config, transport):
    """전송 방식과 설정이 맞지 않으면 그 설명을, 맞으면 None을 돌려준다. config는 check_config를 통과한 것."""
    if transport not in TRANSPORTS:
        return "transport는 tcp 또는 udp여야 합니다: {!r}".format(transport)
    if transport == "udp" and config["pkt_samples"] > udp_pkt_limit(config["ch_mask"]):
        return "pkt_samples: {}: {}".format(UDP_LIMIT_TEXT, config["pkt_samples"])
    return None


class _Abort(Exception):
    """사용자가 요청한 정지가 끝나 접속을 닫는다."""


class _StopRequested(Exception):
    """메시지 사이에서 정지 요청을 발견했다."""


class _StopNoAck(Exception):
    """STOP을 보냈으나 ACK(STOP)을 받지 못하고 끝났다(기한, 보드가 닫음, 형식 오류). 메시지는 그 이유."""


class _StopUnsent(Exception):
    """정지를 요청했으나 STOP을 보내지 못했다. args[0]은 보낼 때 난 OSError."""


class _UdpTailDone(Exception):
    """UDP 모드에서 ACK(STOP)을 받고 100 ms 더 받은 뒤의 끝. 처리는 TCP 모드의 ACK(STOP)과 같다."""


class IcdClient(object):
    """보드에 접속해 CONFIG와 START를 보내고 DATA를 받아 원형 버퍼에 쌓는다.

    client = IcdClient("192.168.55.100", 5000, config)
    client.start()
    iq = client.latest(32768)        # int16 (n, 2). 아직 그만큼 없으면 있는 만큼
    iq, first, contiguous, stream = client.snapshot(32768)   # 샘플 번호와 함께
    stats = client.stats()           # dict
    client.stop()                    # STOP을 보내고 ACK(STOP)을 기다린 뒤 닫는다
    client.stop(timeout=0)           # 정지만 요청하고 바로 돌아온다(화면에서 쓴다)

    on_state(state)를 주면 상태가 바뀔 때마다 수신 스레드에서 부른다(인수는 새 상태 이름). 화면은 이것을
    Qt 신호로 화면 스레드에 넘겨 버튼을 바로 다시 정한다((2) 고침). 끝난 상태를 알릴 때는 running()이
    이미 False다. 함수 안에서 오래 걸리는 일을 하지 않고(수신이 그만큼 멈춘다) 예외를 내지 않는다(내면 수신
    스레드가 끝난다).

    transport="udp"(실험 기능): 접속마다 CONFIG 뒤에 TRANSPORT(UDP, 새 포트)를 보내고 DATA를 UDP로 받는다.
    보드가 −38(TRANSPORT를 모름)로 답하면 그 접속은 TCP로 받고 다음 접속에서 다시 보낸다. 답이 없거나 그사이
    끊기면 다시 접속하고, 이 객체가 끝날 때까지 TRANSPORT를 보내지 않는다(제안 8.8).
    """

    RECONNECT_S = 2.0        # 다시 접속하는 간격
    CONNECT_TIMEOUT_S = 2.0  # FR-24 (1): 보드가 없으면 3초 안에 "연결 안 됨"을 보이기 위해 2초
    ACK_TIMEOUT_S = 5.0      # CONFIG, START의 ACK를 기다리는 시간
    STOP_TIMEOUT_S = 3.0     # STOP 뒤 ACK(STOP)을 기다리는 시간
    IDLE_TIMEOUT_S = 10.0    # 수신 중에 이 시간 동안 아무것도 오지 않으면 다시 접속한다
    POLL_S = 0.2             # 정지 요청을 확인하는 간격
    UDP_BATCH = 64           # UDP를 읽을 수 있을 때 한 번에 이어서 꺼내는 최대 개수(2 MS/s 2채널에서 약 5.8 ms 분량)
    UDP_TAIL_S = 0.1         # ACK(STOP) 뒤 UDP를 더 받는 시간(제안 8.6, 13절 6의 제안값)
    UDP_SEQ_START = 0        # 접속마다 처음 기대하는 UDP seq(제안 8.3). 시험에서 2^32 근처로 바꿔 넘어감을 본다
    UDP_BUF_BYTES = 65536    # 받는 버퍼. UDP 데이터그램의 최대(65,507)보다 커서 잘리지 않고 받은 길이가 정확하다
    UDP_RCVBUF_DEFAULT = 4 << 20   # /proc/sys/net/core/rmem_max를 읽지 못할 때(Windows 등) 요청하는 SO_RCVBUF
    RMEM_MAX_PATH = "/proc/sys/net/core/rmem_max"

    def __init__(self, host, port, config=None, buffer_samples=1 << 20, on_state=None, transport="tcp"):
        self.host, self.port = host, int(port)
        self.config = dict(DEFAULT_CONFIG)
        self.config.update(config or {})
        problem = check_config(self.config) or check_transport(self.config, transport)
        if problem:
            raise ValueError(problem)
        self.transport = transport
        self.channels = sdrp.channels_of(self.config["ch_mask"])   # 예: [0], [1], [0, 1]
        self.num_ch = len(self.channels)
        self.max_payload = sdrp.DATA_HEAD.size + self.config["pkt_samples"] * self.num_ch * 4
        self._ring = np.zeros((int(buffer_samples), self.num_ch, 2), dtype=np.int16)
        self._lock = threading.Lock()
        self._write = 0              # 다음에 쓸 위치
        self._stored = 0             # 버퍼에 들어 있는 샘플 수(최대 버퍼 크기)
        # 샘플 번호. _written은 버퍼에 넣은 샘플의 누적 수, _segment는 지금 이어지는 구간이 시작된
        # 때의 _written 값(손실, 뒤로 간 first_sample, 새 스트림에서 새로 잡는다), _end_index는 버퍼
        # 마지막 샘플 다음의 스트림 안 번호(first_sample 기준)다.
        self._written = 0
        self._segment = 0
        self._end_index = 0
        self._last_data = None       # 마지막 DATA를 받은 시각(time.monotonic). 수신 중일 때만
        self._ever_received = False  # 이번 시작 뒤 한 번이라도 수신 중이 됐는가
        # notice: 안내 글자(접속 중인 주소 등). 끝나면 지운다. reason: 끝난 이유(거부, 연결이 끊긴 이유,
        # 정지 절차의 끝). stats()의 detail은 화면과 출력에 붙이는 글자로 reason, 없으면 notice다.
        self._stats = dict(state=STOPPED, notice="", reason="", connects=0, samples=0, bytes=0,
                           data_msgs=0, lost_samples=0, order_errors=0, format_errors=0,
                           link_errors=0, stream_samples=0, unverified_gaps=0, stream_id=0)
        # 표시기가 STOP을 보내기 전에 보드가 ACK(STOP, status ≠ 0)으로 전송을 끝냈으면 그 status(작업
        # 261205-board-rx FR-13. [정지]를 눌렀으나 STOP을 보내기 전이었던 경우도 든다). 그런 일이 없었으면 0.
        # STOP을 보낸 뒤의 ACK(STOP)은 STOP의 답으로 보므로 status가 0이 아니어도 여기에 넣지 않는다.
        self._stats["board_fault_status"] = 0
        # UDP 모드의 통계(작업 261205 FR-22). TCP 모드에서도 같은 키가 있다(값은 0이나 빈 글자).
        # transport, transport_note, udp_port는 지금(또는 마지막) 스트림의 것이다. 접속 전은 "-", "", 0.
        self._stats.update(transport_req=transport.upper(), transport="-", transport_note="", udp_port=0,
                           udp_rcvbuf_req=0, udp_rcvbuf=0, udp_lost=0, udp_late=0, udp_skipped=0,
                           udp_after_stop=0, udp_last_error="")
        self._late = lateness.Lateness()   # 실시간보다 늦은 정도(FR-21). 잠근 채 고치고 읽는다
        self._t0 = None              # 늦은 정도의 기준 시각: 지금 스트림의 ACK(START)를 받은 때(time.monotonic)
        self._udp_allowed = transport == "udp"   # TRANSPORT를 보낼지. 답이 없으면 False가 된다
        self._fallback_note = ""     # TRANSPORT를 그만 보내게 된 까닭(다음 접속부터 transport_note에 적음)
        self._udp = None             # 지금 접속의 UDP 소켓
        self._udp_port_prev = None   # 앞 접속에서 쓴 UDP 포트(새 포트가 같으면 다른 것을 연다)
        self._peer_ip = None         # TCP 연결 상대의 IP. 다른 출발지의 데이터그램은 버린다
        self._ubuf = bytearray(self.UDP_BUF_BYTES)
        self._uview = memoryview(self._ubuf)
        self._stop = threading.Event()
        self._stop_sent = False
        # 정지 절차가 끝난 모양 (상태, 이유). STOP을 보낸 뒤, 그리고 정지를 요청했으나 STOP을 보내기 전에
        # 수신 중인 연결이 끝났을 때 정한다((3) 고침).
        self._stop_end = None
        self._on_state = on_state
        self._finished = False       # 수신 스레드가 끝난 상태를 정했다(running()이 False)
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
        """정지를 요청하고 수신 스레드가 끝나기를 기다린다. 끝났으면 True.

        timeout=0이면 기다리지 않는다(화면 스레드를 막지 않으려고). 끝났는지는 running()으로 본다.
        """
        self._stop.set()
        thread = self._thread
        if thread is None:
            return True
        thread.join(self.STOP_TIMEOUT_S + self.ACK_TIMEOUT_S + 2.0 if timeout is None else timeout)
        return not thread.is_alive()

    def running(self):
        """수신 스레드가 일하는 중이면 True. 끝난 상태를 정한 뒤에는 스레드가 막 끝나는 중이어도 False."""
        return self._thread is not None and self._thread.is_alive() and not self._finished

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

    def snapshot(self, count, channel=0):
        """최신 샘플과 그 위치. -> (iq, first_index, contiguous, stream_id)

        iq: int16 (n, 2), n <= count. first_index: iq[0]의 스트림 안 번호(START 뒤 first_sample 기준).
        구간 끝에서 거꾸로 센 값이라 contiguous가 False이면 끊긴 지점 앞쪽의 번호는 맞지 않는다.
        contiguous: 구간 안에 손실, 뒤로 간 first_sample, 새 스트림 시작이 없으면 True.
        stream_id: START에 성공할 때마다 1씩 늘어나는 번호(처음 0, 첫 스트림 1).
        """
        if not 0 <= channel < self.num_ch:
            raise ValueError("channel {}이 범위를 벗어났습니다(받는 채널 {}개)".format(channel, self.num_ch))
        size = self._ring.shape[0]
        with self._lock:
            count = min(int(count), self._stored)
            begin = (self._write - count) % size
            if begin + count <= size:
                iq = self._ring[begin:begin + count, channel, :].copy()
            else:
                iq = np.concatenate((self._ring[begin:, channel, :],
                                     self._ring[:begin + count - size, channel, :]))
            contiguous = self._written - count >= self._segment
            return iq, self._end_index - count, contiguous, self._stats["stream_id"]

    def stats(self):
        """누적 통계의 복사본. time은 읽은 시각(time.monotonic)이다.

        idle_s: 수신 중일 때 마지막 DATA 뒤 지난 시간(초). 그 밖에는 0.
        config: 보낸(수신 중이면 보드가 받아들인) 수신 설정.
        notice: 안내 글자. reason: 끝난 이유. detail: reason, 없으면 notice(화면과 출력에 붙이는 글자).
        """
        now = time.monotonic()
        with self._lock:
            out = dict(self._stats)
            last = self._last_data
            out["late_count"] = self._late.count
            late = self._late.recent_max()
        out["late_max_1s_ms"] = None if late is None else round(late * 1000.0, 1)
        out["detail"] = out["reason"] or out["notice"]
        out["time"] = now
        out["idle_s"] = now - last if (last is not None and out["state"] == RECEIVING) else 0.0
        out["config"] = dict(self.config)
        return out

    def lateness_summary(self):
        """실시간보다 늦은 정도의 요약(끝날 때 한 번): late_count, late_median_ms, late_p95_ms, late_max_ms,
        late_below(−100 ms 미만), late_above(60초 이상). 중앙값과 95번째 백분위수는 칸의 위 끝 값이다."""
        with self._lock:
            counts = self._late.copy_counts()
        return lateness.summary(counts)

    # ---- 수신 스레드 -------------------------------------------------------------

    def _set(self, state, notice="", reason=""):
        with self._lock:
            self._stats["state"] = state
            self._stats["notice"] = notice
            self._stats["reason"] = reason
        self._notify(state)

    def _notify(self, state):
        """상태가 바뀌었음을 알린다. 잠금 밖에서 부른다(받는 쪽이 stats()를 불러도 막히지 않게)."""
        if self._on_state is not None:
            self._on_state(state)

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
            except _StopNoAck as end:
                self._stop_end = (STOPPED_NO_ACK, str(end))
            except _StopUnsent as failure:
                # 연결 오류로 세고 수신 중이었으면 미확인 구간으로 센다(아래 OSError와 같음).
                error = failure.args[0]
                self._count("link_errors")
                reason = "{}: {}".format(type(error).__name__, error)
                self._lost_link(reason, "STOP을 보내지 못함: " + reason)
            except sdrp.ProtocolError as error:
                self._count("format_errors")
                self._lost_link("형식 오류: {}".format(error))
            except (OSError, EOFError) as error:
                # socket.timeout과 ConnectionError는 OSError에 속한다.
                self._count("link_errors")
                reason = "{}: {}".format(type(error).__name__, error)
                self._lost_link(reason, str(error) if isinstance(error, EOFError) else "연결이 끊김: " + reason)
            finally:
                self._close_socket()
            if finished or self._stop.is_set():
                break
            self._stop.wait(self.RECONNECT_S)
        with self._lock:
            self._last_data = None
            state = self._stats["state"]
            if self._stop_end is not None:
                state, self._stats["reason"] = self._stop_end    # 정지 절차의 끝, 정지 요청 중의 끝((3))
            elif state in (REJECTED, STOPPED):
                pass                     # 거부 이유, 보드가 끝낸 사실을 그대로 둔다
            elif self._stop.is_set():
                state = STOPPED          # STOP을 보내기 전에 멈춤(접속 중, 설정 중, 다시 접속 대기). 이유 없음
                self._stats["reason"] = ""
            else:
                state = CLOSED
            self._stats["state"] = state
            self._stats["notice"] = ""
            self._finished = True
        self._notify(state)

    def _lost_link(self, reason, stop_reason=None):
        """접속이 끝났다(예외). 수신하던 스트림이 끊겼으면 미확인 구간으로 센다.

        STOP을 보낸 뒤의 끝은 여기로 오지 않는다(_StopNoAck). 사용자가 끝낸 스트림이라 미확인 구간이 아니다.
        정지를 요청했으나 STOP을 보내기 전에(또는 보내다가) 수신 중인 연결이 끝났으면 미확인 구간과 연결
        오류는 지금처럼 세고, 끝난 상태는 "정지", 이유는 "정지 요청 중 " + stop_reason이다((3) 고침).
        """
        with self._lock:
            if self._stats["state"] == RECEIVING:
                self._stats["unverified_gaps"] += 1
                if self._stop.is_set() and not self._stop_sent:
                    self._stop_end = (STOPPED, "정지 요청 중 " + (stop_reason or reason))
            self._last_data = None
            state = LOST if self._ever_received else DISCONNECTED
            self._stats["state"] = state
            self._stats["notice"] = ""
            self._stats["reason"] = reason
        self._notify(state)

    def _close_socket(self):
        self._close_udp()
        sock, self._sock = self._sock, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    def _close_udp(self):
        sock, self._udp = self._udp, None
        if sock is not None:
            try:
                sock.close()
            except OSError:
                pass

    def _session(self):
        """접속 한 번. 설정이 거부되거나 보드가 전송을 끝내면 돌아오고, 그 밖의 끝은 예외로 알린다."""
        self._set(CONNECTING, notice="{}:{}".format(self.host, self.port))
        self._sock = socket.create_connection((self.host, self.port), self.CONNECT_TIMEOUT_S)
        self._sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self._sock.settimeout(self.POLL_S)
        self._count("connects")
        self._tx_seq = 0
        self._rx_seq = 0             # ICD: seq는 방향마다 접속할 때 0부터 시작한다
        self._stop_sent = False
        self._set(CONFIGURING)

        use_udp, note, what = False, self._fallback_note, "설정을"   # what: 거절된 명령(이유 글자에 넣는다)
        try:
            self._send(sdrp.T_CONFIG, sdrp.pack_config(**self.config))
            status = self._expect_ack(sdrp.T_CONFIG)
            if status == sdrp.ST_OK and self._udp_allowed:
                # TRANSPORT는 CONFIG 뒤에 보낸다: 보드가 크기 한도를 방금 받아들인 설정으로 검사하게(설계 3.1).
                status, note = self._negotiate_udp()
                use_udp = status == sdrp.ST_OK
                if status == sdrp.ST_ENOSYS:     # TRANSPORT를 모르는 보드: 이 접속은 TCP로 받는다
                    status = sdrp.ST_OK
                elif status != sdrp.ST_OK:
                    what = "TRANSPORT를"
            if status == sdrp.ST_OK:
                self._send(sdrp.T_START, sdrp.START.pack(0))
                status = self._expect_ack(sdrp.T_START)
                if status != sdrp.ST_OK:
                    what = "START를"
        except _StopRequested:
            raise _Abort()           # 아직 받기 전이므로 STOP 없이 연결을 닫는다
        if status != sdrp.ST_OK:
            self._close_udp()
            self._set(REJECTED, reason="보드가 {} 거부함: {} ({})".format(
                what, sdrp.STATUS_NAME.get(status, "알 수 없는 오류"), status))
            return
        if not use_udp:
            self._close_udp()

        with self._lock:
            self._stats["state"] = RECEIVING
            self._stats["notice"] = ""
            self._stats["reason"] = ""
            self._stats["stream_samples"] = 0
            self._stats["stream_id"] += 1
            self._stats["transport"] = "UDP" if use_udp else "TCP"
            self._stats["transport_note"] = "" if use_udp else note
            self._stats["udp_port"] = self._udp.getsockname()[1] if use_udp else 0
            self._segment = self._written    # 새 스트림: 앞 스트림과 이어지지 않는다
            self._end_index = 0
            self._last_data = time.monotonic()
            self._t0 = self._last_data       # 늦은 정도의 기준: ACK(START)를 받은 때(설계 3.1)
            self._ever_received = True
        self._notify(RECEIVING)
        if use_udp:
            return self._stream_udp()
        return self._stream_tcp()

    def _negotiate_udp(self):
        """UDP 소켓을 열고 TRANSPORT(UDP, 포트)를 보내 ACK를 받는다. -> (status, 까닭).

        −38이면 소켓을 닫지 않고 돌려준다(부르는 쪽이 닫음). 답이 없거나, 그사이 연결이 끊기거나, 맞지 않는
        메시지가 오면 이번 실행에서 TRANSPORT를 그만 보내고 예외를 그대로 낸다(다시 접속, 제안 8.8).
        """
        port = self._open_udp()
        try:
            self._send(sdrp_udp.T_TRANSPORT, sdrp_udp.pack_transport(sdrp_udp.DT_UDP, port))
            status = self._expect_ack(sdrp_udp.T_TRANSPORT)
        except socket.timeout:
            self._give_up_udp("TRANSPORT에 답이 없어 TCP로 다시 접속함")
            raise
        except (OSError, EOFError):
            self._give_up_udp("TRANSPORT 뒤 연결이 끊겨 TCP로 다시 접속함")
            raise
        except sdrp.ProtocolError:
            self._give_up_udp("TRANSPORT에 맞지 않는 답이 와 TCP로 다시 접속함")
            raise
        if status == sdrp.ST_ENOSYS:
            return status, "보드가 UDP를 받지 않음(−38)"
        return status, ""

    def _give_up_udp(self, note):
        self._udp_allowed = False
        self._fallback_note = note

    def _open_udp(self):
        """TCP 연결의 내 주소에 UDP 소켓을 연다. -> 포트. 앞 접속의 포트와 같으면 다른 포트를 연다(제안 8.6)."""
        self._close_udp()
        local_ip = self._sock.getsockname()[0]
        self._peer_ip = self._sock.getpeername()[0]
        sock = self._new_udp_socket(local_ip)
        if sock.getsockname()[1] == self._udp_port_prev:
            other = self._new_udp_socket(local_ip)   # 앞 것을 연 채로 열어 다른 포트를 받는다
            sock.close()
            sock = other
        self._udp = sock
        port = sock.getsockname()[1]
        self._udp_port_prev = port
        request = self._rcvbuf_request()
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, request)
        except OSError:
            pass                     # 실제 값을 아래에서 읽어 남긴다
        actual = sock.getsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF)
        sock.setblocking(False)
        with self._lock:
            self._stats["udp_rcvbuf_req"] = request
            self._stats["udp_rcvbuf"] = actual
        return port

    def _new_udp_socket(self, ip):
        """ip의 운영체제가 고른 포트에 묶은 UDP 소켓. 시험이 바꿔 끼운다."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind((ip, 0))
        except OSError:
            sock.close()
            raise
        return sock

    def _rcvbuf_request(self):
        """요청할 SO_RCVBUF: 리눅스는 rmem_max(설정을 바꾸지 않고 그 상한을 씀), 읽지 못하면 4 MiB."""
        try:
            with open(self.RMEM_MAX_PATH) as f:
                return int(f.read().strip())
        except (IOError, OSError, ValueError):
            return self.UDP_RCVBUF_DEFAULT

    def _stream_tcp(self):
        """TCP 모드의 받기 반복. 보드가 전송을 끝내면(_board_ended, 또는 STOP의 답) 돌아오고, 그 밖의 끝은 예외."""
        expected_first = 0           # first_sample은 START마다 0부터다
        deadline = None
        while True:
            if self._stop.is_set() and not self._stop_sent:
                try:
                    self._send(sdrp.T_STOP)
                except OSError as error:
                    raise _StopUnsent(error)
                self._stop_sent = True
                self._set(STOPPING)
                deadline = time.monotonic() + self.STOP_TIMEOUT_S
            try:
                msg_type, length = self._recv_msg(self.max_payload, deadline, self.IDLE_TIMEOUT_S)
                if msg_type == sdrp.T_DATA:
                    expected_first = self._on_data(length, expected_first, discard=self._stop_sent)
                    continue
                if msg_type != sdrp.T_ACK:
                    raise sdrp.ProtocolError("예상하지 않은 메시지 종류 0x{:02X}".format(msg_type))
                cmd_type, status = sdrp.unpack_ack(bytes(self._view[16:16 + length]))
                # ACK(STOP)만 받는다. STOP을 보내기 전에 온 것은 보드가 전송을 끝냈다는 알림이다(status가 0이
                # 아니면 장애로 끝낸 것, _board_ended).
                if cmd_type != sdrp.T_STOP:
                    raise sdrp.ProtocolError(
                        "예상하지 않은 ACK: cmd_type 0x{:02X}, status {}".format(cmd_type, status))
            except _StopRequested:
                continue             # 정지 요청이 들어왔다. STOP을 보내러 간다
            except (OSError, EOFError) as error:
                if self._stop_sent:
                    raise _StopNoAck(self._stop_failure(error))
                raise
            except sdrp.ProtocolError as error:
                if self._stop_sent:
                    self._count("format_errors")     # 형식 오류로 세지만 미확인 구간으로는 세지 않는다
                    raise _StopNoAck("STOP 뒤 형식 오류: {}".format(error))
                raise
            if not self._stop_sent:
                self._board_ended(status)
                return
            if status == sdrp.ST_OK:
                self._stop_end = (STOPPED, "ACK(STOP) 받음")
            else:                    # ICD가 정하지 않은 경우(docs/interface.md "팀에 확인할 것" 6). 오류를 보인다
                self._stop_end = (STOPPED, "ACK(STOP) 받음, status {} ({})".format(
                    sdrp.STATUS_NAME.get(status, "알 수 없는 오류"), status))
            raise _Abort()           # 요청한 정지가 끝났다

    def _stream_udp(self):
        """UDP 모드의 받기 반복(ADR-05): 수신 스레드 하나가 select로 TCP와 UDP를 함께 기다린다.

        TCP로는 ACK(STOP)만 받는다. ACK(STOP)을 받으면 UDP_TAIL_S 동안 UDP만 더 받고, 그 뒤의 처리는 TCP 모드와
        같다(보드가 끝냄이면 돌아오고, 요청한 정지면 _Abort).
        """
        tcp = self._sock
        state = dict(seq=self.UDP_SEQ_START, first=0)   # 기대하는 UDP seq와 first_sample
        last_rx = time.monotonic()   # 검사를 통과한 데이터그램(늦게 옴 포함)이나 TCP 메시지를 마지막으로 받은 때
        deadline = None
        while True:
            if self._stop.is_set() and not self._stop_sent:
                try:
                    self._send(sdrp.T_STOP)
                except OSError as error:
                    raise _StopUnsent(error)
                self._stop_sent = True
                self._set(STOPPING)
                deadline = time.monotonic() + self.STOP_TIMEOUT_S
            try:
                now = time.monotonic()
                wait = self.POLL_S if deadline is None else max(0.0, min(self.POLL_S, deadline - now))
                readable = select.select([tcp, self._udp], [], [], wait)[0]
                if self._udp in readable and self._drain_udp(state):
                    last_rx = time.monotonic()
                if tcp in readable:
                    msg_type, length = self._recv_msg(self.max_payload, deadline, self.IDLE_TIMEOUT_S)
                    last_rx = time.monotonic()
                    if msg_type != sdrp.T_ACK:
                        raise sdrp.ProtocolError(
                            "UDP 모드에서 TCP로 예상하지 않은 메시지 종류 0x{:02X}가 옴".format(msg_type))
                    cmd_type, status = sdrp.unpack_ack(bytes(self._view[16:16 + length]))
                    if cmd_type != sdrp.T_STOP:
                        raise sdrp.ProtocolError(
                            "예상하지 않은 ACK: cmd_type 0x{:02X}, status {}".format(cmd_type, status))
                    self._udp_tail(state)
                    raise _UdpTailDone(status)
                now = time.monotonic()
                if deadline is not None and now > deadline:
                    raise socket.timeout("응답을 기다리다 시간이 지남")
                if now - last_rx > self.IDLE_TIMEOUT_S:
                    raise socket.timeout("{:.0f}초 동안 아무것도 오지 않음".format(self.IDLE_TIMEOUT_S))
            except _UdpTailDone as done:
                status = done.args[0]
                break
            except _StopRequested:
                continue
            except (OSError, EOFError) as error:
                if self._stop_sent:
                    raise _StopNoAck(self._stop_failure(error))
                raise
            except sdrp.ProtocolError as error:
                if self._stop_sent:
                    self._count("format_errors")
                    raise _StopNoAck("STOP 뒤 형식 오류: {}".format(error))
                raise
        if not self._stop_sent:
            self._board_ended(status)
            return
        if status == sdrp.ST_OK:
            self._stop_end = (STOPPED, "ACK(STOP) 받음")
        else:
            self._stop_end = (STOPPED, "ACK(STOP) 받음, status {} ({})".format(
                sdrp.STATUS_NAME.get(status, "알 수 없는 오류"), status))
        raise _Abort()

    def _board_ended(self, status):
        """STOP을 보내기 전에 ACK(STOP)을 받았다: 보드가 스스로 전송을 끝냈다. TCP와 UDP가 함께 쓴다.

        ICD v1.0은 ACK를 "명령 결과 또는 스트림 종료 통보"로, ACK(STOP)을 "스트림 종료. 자동 종료 때에도
        cmd_type = STOP인 ACK를 보낸다"로 적는다. STOP을 보내지 않았으므로 스트림 종료 통보로 읽는다.
        status가 0이 아닌 경우는 ICD가 정하지 않았다(docs/interface.md "팀에 확인할 것" 5, 6). 팀 펌웨어의
        소스(aa2e848)는 수신 장애(수집 경로 넘침, DMA 보충 늦음, 0.5초 무진행, 64 MiB 링 가득) 때 −5를
        보낸다(소스를 읽은 것, 보드에서 본 것이 아님). 형식 오류·연결 오류·미확인 구간으로 세지 않고
        끝난 상태는 "정지", 이유에 오류 이름과 값을 적는다. 돌아가면 _run이 다시 접속하지 않고 끝낸다
        (작업 261205-board-rx FR-13, 사용자 결정 2026-12-07).
        """
        if status == sdrp.ST_OK:
            reason = "보드가 전송을 끝냄"
        else:
            reason = "보드가 장애로 전송을 끝냄: {} ({})".format(
                sdrp.STATUS_NAME.get(status, "알 수 없는 오류"), status)
            with self._lock:
                self._stats["board_fault_status"] = status
        if self._stop.is_set():      # 정지 요청과 엇갈림: STOP을 보내기 전에 ACK(STOP)이 옴((3))
            self._stop_end = (STOPPED, "정지 요청 중 " + reason)
        self._set(STOPPED, reason=reason)

    def _udp_tail(self, state):
        """ACK(STOP) 뒤 UDP_TAIL_S 동안 UDP만 더 받는다(제안 8.6). 그사이 다른 일은 하지 않는다."""
        end = time.monotonic() + self.UDP_TAIL_S
        while True:
            wait = end - time.monotonic()
            if wait <= 0:
                return
            try:
                if select.select([self._udp], [], [], wait)[0]:
                    self._drain_udp(state)
            except OSError:
                return               # ACK(STOP)은 받았다. 남은 데이터그램을 받지 못해도 끝낸다

    def _drain_udp(self, state):
        """UDP를 UDP_BATCH개까지 이어서 꺼내 처리한다. -> 검사를 통과한 것이 있었는가.

        더 없으면(BlockingIOError) 멈춘다. 그 밖의 OSError는 그대로 낸다(연결 오류로 다시 접속).
        """
        valid = False
        sock, buf = self._udp, self._ubuf
        for _ in range(self.UDP_BATCH):
            try:
                size, address = sock.recvfrom_into(buf)
            except BlockingIOError:
                break
            if self._on_datagram(size, address, state):
                valid = True
        return valid

    def _on_datagram(self, size, address, state):
        """데이터그램 하나(제안 8.4의 검사, 8.3의 seq 판정). -> 검사(1–4)를 통과했는가.

        실패하면 그것만 버리고 format_errors를 1 늘리고 까닭을 udp_last_error에 남긴다. TCP 연결은 끊지 않는다.
        STOP을 보낸 뒤의 데이터그램은 검사만 하고 버린다(udp_after_stop).
        """
        buf = self._ubuf
        try:
            if address[0] != self._peer_ip:
                raise sdrp.ProtocolError("출발지 {}가 보드({})가 아님".format(address[0], self._peer_ip))
            if size < sdrp.HEADER.size:
                raise sdrp.ProtocolError("길이 {}이 16보다 작음".format(size))
            magic, version, msg_type, _reserved, seq, length = sdrp.HEADER.unpack_from(buf, 0)
            if size != sdrp.HEADER.size + length:
                raise sdrp.ProtocolError("길이 {}이 16 + payload_len {}과 다름".format(size, length))
            if magic != sdrp.MAGIC:
                raise sdrp.ProtocolError("magic 0x{:08X}가 0x{:08X}와 다름".format(magic, sdrp.MAGIC))
            if version != sdrp.VERSION:
                raise sdrp.ProtocolError("version {}이 {}과 다름".format(version, sdrp.VERSION))
            if msg_type != sdrp.T_DATA:
                raise sdrp.ProtocolError("종류 0x{:02X}가 DATA가 아님".format(msg_type))
            if length > self.max_payload:
                raise sdrp.ProtocolError("payload_len {}이 상한 {}을 넘음".format(length, self.max_payload))
            first_sample, n = self._check_data(buf, length)
        except sdrp.ProtocolError as error:
            with self._lock:
                self._stats["format_errors"] += 1
                self._stats["udp_last_error"] = str(error)
            return False
        if self._stop_sent:
            self._count("udp_after_stop")
            return True
        accept, lost, state["seq"] = sdrp_udp.judge_seq(seq, state["seq"])
        if not accept:
            self._count("udp_late")     # 늦게 왔거나 중복. 이미 잃은 것으로 셌다
            return True
        jump = first_sample - state["first"]
        # SG가 건너뛴 샘플(계산값): 잃은 데이터그램마다 pkt_samples개가 있었다고 본다(제안 8.3). 음수는 세지 않는다.
        skipped = max(0, jump - lost * self.config["pkt_samples"]) if jump > 0 else 0
        if lost or skipped:
            with self._lock:
                self._stats["udp_lost"] += lost
                self._stats["udp_skipped"] += skipped
        self._store_data(buf, length, first_sample, n, state["first"])
        state["first"] = first_sample + n
        return True

    def _stop_failure(self, error):
        """STOP을 보낸 뒤 ACK(STOP)을 받기 전에 연결이 끝난 이유."""
        if isinstance(error, socket.timeout):
            return "{:.0f}초 안에 ACK(STOP)이 오지 않아 연결을 닫음".format(self.STOP_TIMEOUT_S)
        if isinstance(error, EOFError):
            return "ACK(STOP) 없이 보드가 연결을 닫음"
        return "ACK(STOP)을 받기 전에 연결이 끊김: {}: {}".format(type(error).__name__, error)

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
        """TCP로 받은 DATA(self._buf). 형식이 틀리면 ProtocolError(연결을 끊음). -> 다음 기대 first_sample."""
        first_sample, n = self._check_data(self._buf, length)
        if discard:
            return first_sample + n      # STOP 뒤에 도착한 DATA는 버린다
        self._store_data(self._buf, length, first_sample, n, expected_first)
        return first_sample + n

    def _check_data(self, buf, length):
        """DATA Payload(buf[16:16+length])의 머리 검사. -> (first_sample, n_samples). TCP와 UDP가 함께 쓴다."""
        if length < sdrp.DATA_HEAD.size:
            raise sdrp.ProtocolError("DATA의 payload_len {}이 16보다 작음".format(length))
        first_sample, num_ch, fmt, n = sdrp.DATA_HEAD.unpack_from(buf, 16)
        if length != sdrp.DATA_HEAD.size + n * num_ch * 4:
            raise sdrp.ProtocolError("DATA의 payload_len {}이 16 + {} x {} x 4와 다름".format(length, n, num_ch))
        if num_ch != self.num_ch or fmt != sdrp.FMT_CI16:
            raise sdrp.ProtocolError("DATA의 num_ch {} 또는 fmt {}가 요청과 다름".format(num_ch, fmt))
        return first_sample, n

    def _store_data(self, buf, length, first_sample, n, expected_first):
        """검사한 DATA를 원형 버퍼에 넣고 셈과 늦은 정도를 고친다. TCP와 UDP가 함께 쓴다."""
        num_ch = self.num_ch
        lost = first_sample - expected_first
        now = time.monotonic()
        samples = np.frombuffer(buf, dtype="<i2", count=n * num_ch * 2, offset=32)
        samples = samples.reshape(n, num_ch, 2)
        size = self._ring.shape[0]
        if n > size:                     # 버퍼보다 큰 블록은 뒷부분만 남긴다
            samples = samples[n - size:]
        kept = samples.shape[0]
        fs = self.config["fs_hz"]
        with self._lock:
            if lost != 0:
                self._segment = self._written    # 끊긴 지점부터 새 구간
            end = self._write + kept
            if end <= size:
                self._ring[self._write:end] = samples
            else:
                split = size - self._write
                self._ring[self._write:] = samples[:split]
                self._ring[:end - size] = samples[split:]
            self._write = end % size
            self._stored = min(size, self._stored + kept)
            if n > kept:
                self._segment = max(self._segment, self._written)   # 버퍼보다 큰 블록의 앞부분은 버렸다
            self._written += kept
            self._end_index = first_sample + n
            self._last_data = now
            stats = self._stats
            stats["samples"] += n
            stats["stream_samples"] += n
            stats["bytes"] += sdrp.HEADER.size + length
            stats["data_msgs"] += 1
            if lost > 0:
                stats["lost_samples"] += lost
            elif lost < 0:
                stats["order_errors"] += 1   # first_sample이 뒤로 감
            if fs > 0 and self._t0 is not None:   # 늦은 정도(FR-21): 받은 시각 - (기준 + first_sample/fs)
                self._late.add(now - (self._t0 + first_sample / float(fs)), now)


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
