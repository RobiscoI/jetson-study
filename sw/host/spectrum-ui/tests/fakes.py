"""시험에 함께 쓰는 것: 가짜 젯슨(SPF1을 보내는 쪽)과 결과를 만드는 함수."""
import os
import socket
import sys
import time

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import specui  # noqa: E402,F401  (저장소의 다른 폴더를 import 경로에 넣는다)
import specframe  # noqa: E402

LOOPBACK = "127.0.0.1"
NFFT = 64

FIELDS = dict(seq=0, fc_hz=2437000000, fs_hz=2560000, nfft=NFFT, hop=NFFT // 2, frames=10, first_sample=0,
              samples_in=0, frames_done=0, samples_lost=0, samples_dropped=0, results_dropped=0, lateness_us=12300,
              full_scale=2048.0, channel=0, state=specframe.STATE_RECEIVING, flags=0, t_send_ns=0)


def fields(**changes):
    unknown = set(changes) - set(FIELDS)
    if unknown:
        raise TypeError("모르는 칸: {}".format(sorted(unknown)))
    return dict(FIELDS, **changes)


def lines(nfft=NFFT, tone=None, level=-10.0, floor=-90.0, burst=5.0):
    """평균 선과 순간 최대 선. tone(칸 번호)에 level, 나머지는 floor. 순간 최대는 burst만큼 높다."""
    avg = np.full(nfft, floor, dtype=np.float32)
    if tone is not None:
        avg[tone] = level
    return avg, avg + np.float32(burst)


def result(avg=None, peak=None, **changes):
    """결과 하나의 바이트. 선을 주지 않으면 톤이 없는 선."""
    values = fields(**changes)
    if avg is None:
        avg, peak = lines(values["nfft"])
    return specframe.pack(avg, peak, **values)


def status(**changes):
    """상태만 든 메시지의 바이트."""
    return specframe.pack(**fields(**dict(dict(frames=0, lateness_us=0), **changes)))


def parsed(message):
    """바이트 -> (Header, avg, peak)"""
    return specframe.unpack(message)


def wait_for(condition, timeout=5.0, what="조건"):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = condition()
        if value:
            return value
        time.sleep(0.005)
    raise AssertionError("{}초 안에 이뤄지지 않음: {}".format(timeout, what))


class FakeJetson(object):
    """접속을 기다렸다가 시험이 주는 바이트를 그대로 보낸다."""

    def __init__(self, port=0):
        self.listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.listener.bind((LOOPBACK, port))
        self.listener.listen(4)
        self.listener.settimeout(8.0)
        self.port = self.listener.getsockname()[1]
        self.sock = None

    def accept(self):
        self.sock = self.listener.accept()[0]
        self.sock.settimeout(5.0)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        return self.sock

    def send(self, data):
        self.sock.sendall(data)

    def hang_up(self):
        if self.sock is not None:
            self.sock.close()
            self.sock = None

    def close(self):
        self.hang_up()
        self.listener.close()
