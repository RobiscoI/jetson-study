"""젯슨에 접속해 결과(SPF1)를 받는 스레드. 끊기면 다시 접속한다. 화면(Qt)과 무관하다.

규칙은 docs/interface.md "스펙트럼 결과 (젯슨 → PC)"를 따른다: 순번이 건너뛰면 그만큼 못 받은 결과로 세고,
순번이 앞 결과보다 크지 않으면 보내는 프로그램이 다시 시작한 것으로 본다. 젯슨에는 아무것도 보내지 않는다.
"""
import collections
import socket
import threading
import time
import traceback

import specframe

clock = time.perf_counter    # 받은 시각. Windows의 time.monotonic()은 15.6 ms 눈금이다(Python 3.12)

IDLE, CONNECTING, CONNECTED, LOST, FAILED = "끊음", "접속 중", "연결됨", "연결 끊김", "오류로 멈춤"

CONNECT_TIMEOUT_S = 3.0      # Windows는 닫힌 포트의 "접속 거부"를 약 2초 뒤에 알려 준다. 그보다 길게 기다린다
RETRY_S = 1.0                # 끊긴 뒤 다시 접속하기까지 쉬는 시간
SILENT_S = 3.0               # 젯슨은 결과가 없어도 1초마다 상태를 보낸다. 이만큼 조용하면 끊긴 것으로 본다
POLL_S = 0.2                 # 받기를 기다리다 정지 요청을 보는 간격
RATE_WINDOW_S = 2.0          # 초당 값을 구하는 구간
STALL_S = 0.9                # 받은 샘플 수가 이만큼 늘지 않았으면 IQ가 멈춘 것. 상태 메시지의 간격(1초)보다 조금 짧다

Arrival = collections.namedtuple("Arrival", "time bytes samples_in frames_done")


def _per_second(entries, amount):
    """첫 항목과 마지막 항목 사이의 초당 값. 항목이 둘이 안 되거나 값이 줄었으면 None."""
    if len(entries) < 2 or entries[-1].time <= entries[0].time or amount < 0:
        return None
    return amount / (entries[-1].time - entries[0].time)


class Counter(object):
    """받은 결과와 못 받은 결과를 세고, 지난 2초의 초당 값과 IQ가 멈췄는지를 구한다."""

    def __init__(self):
        self.results = self.missed = self.restarts = self.bytes = 0
        self._last_seq = None
        self._messages = collections.deque()      # 결과와 상태 메시지 모두
        self._results = collections.deque()       # 결과만
        self.new_link()

    def new_link(self):
        """새로 접속했다. 끊겨 있던 시간이 초당 값과 멈춤 판정에 들지 않게 한다. 센 수와 순번은 이어 간다."""
        self._forget_rates()
        self._most_samples = self._grew_at = None    # 가장 컸던 samples_in과, 그것이 마지막으로 늘어난 때
        self.stalled = False                         # 받은 샘플 수가 늘지 않고 있는가

    def _forget_rates(self):
        self._messages.clear()
        self._results.clear()

    def add(self, header, now):
        """메시지 하나(결과나 상태)를 now(초)에 받았다."""
        size = specframe.HEADER.size + specframe.body_len(header)
        self.bytes += size
        entry = Arrival(now, size, header.samples_in, header.frames_done)
        # 다시 시작한 것은 순번으로만 안다. 누적 값은 상태(그 순간까지)보다 뒤에 온 결과(그 결과의 끝까지)가 작을 수 있다
        if self._last_seq is not None and header.seq <= self._last_seq:
            self.restarts += 1
            self._last_seq = None
            self.new_link()
        if self._grew_at is None or header.samples_in > self._most_samples:
            stalled, self._most_samples, self._grew_at = False, header.samples_in, now
        else:                                     # 밀린 결과의 값은 옛것이므로, 그 순간의 값인 상태 메시지로만 본다
            stalled = self.stalled or not header.n_traces and now - self._grew_at >= STALL_S
        if stalled != self.stalled:               # 흐르던 때와 멈춘 때를 한 구간에 섞어 재지 않는다
            self.stalled = stalled
            self._forget_rates()
        self._messages.append(entry)
        if not header.n_traces:                   # 상태 메시지는 순번을 쓰지 않는다(다음 결과의 번호가 적혀 있다)
            return
        self._results.append(entry)
        self.results += 1
        if self._last_seq is not None:
            self.missed += header.seq - self._last_seq - 1
        self._last_seq = header.seq

    def rates(self, now):
        """지난 RATE_WINDOW_S초의 초당 값. 알 수 없으면(메시지가 둘이 안 되거나 오지 않게 됨) None."""
        messages, results = self._recent(self._messages, now), self._recent(self._results, now)
        out = dict(results_per_s=_per_second(results, len(results) - 1),
                   bytes_per_s=None, samples_per_s=None, frames_per_s=None)
        if messages:
            out["bytes_per_s"] = _per_second(messages, sum(m.bytes for m in messages) - messages[0].bytes)
        entries = results if len(results) >= 2 else messages     # 결과끼리 견준다. 결과가 없을 때만 상태 메시지로 본다
        if entries:
            out["samples_per_s"] = _per_second(entries, entries[-1].samples_in - entries[0].samples_in)
            out["frames_per_s"] = _per_second(entries, entries[-1].frames_done - entries[0].frames_done)
        if self.stalled:
            out["samples_per_s"] = 0.0
        return out

    @staticmethod
    def _recent(entries, now):
        """구간보다 오래된 것을 버린다. 바로 앞의 하나는 남겨, 주기가 구간보다 길어도 두 결과의 사이를 잴 수 있게 한다."""
        while len(entries) > 2 and now - entries[1].time > RATE_WINDOW_S:
            entries.popleft()
        if len(entries) < 2:
            return entries
        gap = entries[-1].time - entries[-2].time
        return entries if now - entries[-1].time <= max(RATE_WINDOW_S, 1.5 * gap) else ()


def reason_text(error):
    """접속과 받기의 오류를 읽을 수 있는 글로."""
    if isinstance(error, ConnectionRefusedError):
        return "접속 거부: 젯슨에서 보내는 프로그램이 떠 있지 않거나 포트가 다름"
    if isinstance(error, socket.timeout):
        return "응답 없음: 주소, 케이블, 젯슨의 전원을 확인"
    if isinstance(error, (ConnectionResetError, ConnectionAbortedError)):
        return "젯슨이 연결을 끊음"
    if isinstance(error, UnicodeError):              # "192.168.55..1"처럼 점이 겹친 주소
        return "주소를 읽을 수 없음: 잘못 적은 곳이 있는지 확인"
    return "{}: {}".format(type(error).__name__, error)


class SpecLink(object):
    """받는 스레드 하나. on_message(header, avg, peak, 받은 시각)를 메시지마다 그 스레드에서 부른다.

    상태만 든 메시지는 avg와 peak이 None이다. 시각은 clock()의 초.
    """

    def __init__(self, host, port, on_message, retry_s=RETRY_S, silent_s=SILENT_S):
        self.host, self.port = host, int(port)
        self._on_message = on_message
        self._retry_s, self._silent_s = retry_s, silent_s
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._counter = Counter()
        self._state, self._detail = IDLE, ""
        self._header = self._result = None           # 이 접속에서 마지막으로 받은 메시지의 머리와, 결과의 머리
        self._connects = self._format_errors = 0
        self._thread = threading.Thread(target=self._run, name="spec-link", daemon=True)

    def start(self):
        self._set(CONNECTING)
        self._thread.start()

    def stop(self, timeout=5.0):
        """끝내라고 하고 기다린다. -> 끝났는가. timeout이 0이면 기다리지 않는다."""
        self._stop.set()
        self._thread.join(timeout)
        return not self._thread.is_alive()

    def running(self):
        return self._thread.is_alive()

    def stats(self):
        """지금까지의 값과 초당 값. header는 이 접속에서 마지막으로 받은 머리(결과나 상태), result는 마지막 결과의 머리."""
        with self._lock:
            out = dict(state=self._state, detail=self._detail, header=self._header, result=self._result,
                       connects=self._connects, format_errors=self._format_errors, results=self._counter.results,
                       missed=self._counter.missed, restarts=self._counter.restarts, bytes=self._counter.bytes,
                       stalled=self._counter.stalled)
            out.update(self._counter.rates(clock()))
        return out

    # ---- 받는 스레드 ------------------------------------------------------------------

    def _set(self, state, detail=""):
        with self._lock:
            self._state, self._detail = state, detail

    def _run(self):
        try:
            while not self._stop.is_set():
                self._set(LOST, self._session())
                self._stop.wait(self._retry_s)
            self._set(IDLE)
        except Exception as error:       # 조용히 멈추면 화면이 굳은 까닭을 알 수 없다
            traceback.print_exc()
            self._set(FAILED, "{}: {}".format(type(error).__name__, error))

    def _session(self):
        """한 번 접속해 끊길 때까지 받는다. -> 끊긴 까닭."""
        with self._lock:                 # 다시 시도하는 동안에도 앞선 까닭(detail)은 남긴다
            self._state = CONNECTING
        try:
            sock = socket.create_connection((self.host, self.port), CONNECT_TIMEOUT_S)
        except (OSError, UnicodeError) as error:
            return reason_text(error)
        with sock:
            with self._lock:
                self._connects += 1
                self._state, self._detail = CONNECTED, ""
                self._header = self._result = None
                self._counter.new_link()
            return self._receive(sock)

    def _receive(self, sock):
        parser = specframe.Parser()      # 접속마다 새로 만든다. 앞 접속에서 잘린 메시지는 버린다
        sock.settimeout(POLL_S)
        heard = clock()
        while not self._stop.is_set():
            try:
                data = sock.recv(1 << 18)
            except socket.timeout:
                if clock() - heard >= self._silent_s:
                    return "{:g}초 동안 아무것도 오지 않음".format(self._silent_s)
                continue
            except OSError as error:
                return reason_text(error)
            if not data:
                return "젯슨이 연결을 닫음(프로그램이 끝났거나 다른 화면이 접속함)"
            heard = clock()
            try:
                messages = parser.feed(data)
            except specframe.FormatError as error:
                with self._lock:
                    self._format_errors += 1
                return "형식 오류: {}".format(error)
            for header, avg, peak in messages:
                with self._lock:
                    self._counter.add(header, heard)
                    self._header = header
                    if header.n_traces:
                        self._result = header
                self._on_message(header, avg, peak, heard)
        return ""
