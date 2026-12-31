"""GPU 라이브러리 libspecgpu.so(../include/specgpu.h)를 Python에서 부르는 얇은 감싸개.

    with SpecGpu(4096, 2048, full_scale=2048.0, max_push_samples=65536) as gpu:
        gpu.push(iq)                 # int16 (n, 2) 배열
        result = gpu.take()          # Result(avg, peak, frames) 또는 None

시험과 gpuframes.py(ref_server.py --compute gpu)가 쓴다. 라이브러리는 환경 변수 SPECGPU_LIB가 가리키는 파일, 없으면 ../build/libspecgpu.so를 연다.
Python 3.6 문법, numpy만 쓴다.
"""
import collections
import ctypes
import os

import numpy as np

DEFAULT_LIB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "build", "libspecgpu.so")
SG_INPUT_MAPPED, SG_INPUT_COPY = 0, 1

Result = collections.namedtuple("Result", "avg peak frames")
Counters = collections.namedtuple("Counters", "samples_in frames_done samples_unused push_ns")


class SpecGpuError(Exception):
    """라이브러리가 돌려준 오류. code는 specgpu.h의 번호."""

    def __init__(self, code, text):
        Exception.__init__(self, "{} (오류 {})".format(text, code))
        self.code = code


class _Counters(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint64) for name in Counters._fields]


def library_path():
    return os.environ.get("SPECGPU_LIB") or os.path.normpath(DEFAULT_LIB)


def load(path=None):
    """라이브러리를 열고 함수의 인자 형을 적는다. -> ctypes.CDLL"""
    lib = ctypes.CDLL(path or library_path())
    handle, floats = ctypes.c_int32, ctypes.POINTER(ctypes.c_float)
    signatures = {
        "sg_create": [ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_double, ctypes.c_int, ctypes.POINTER(handle)],
        "sg_push": [handle, ctypes.POINTER(ctypes.c_int16), ctypes.c_int],
        "sg_gap": [handle],
        "sg_take": [handle, floats, floats, ctypes.POINTER(ctypes.c_int64)],
        "sg_counters": [handle, ctypes.POINTER(_Counters)],
        "sg_destroy": [handle],
    }
    for name, argtypes in signatures.items():
        function = getattr(lib, name)
        function.argtypes, function.restype = argtypes, ctypes.c_int
    lib.sg_strerror.argtypes, lib.sg_strerror.restype = [ctypes.c_int], ctypes.c_char_p
    lib.sg_version.argtypes, lib.sg_version.restype = [], ctypes.c_char_p
    return lib


class SpecGpu(object):
    def __init__(self, nfft, hop, full_scale, max_push_samples, copy_input=False, lib=None):
        self._handle = ctypes.c_int32(0)
        self._lib = lib or load()
        self.nfft, self.hop = nfft, hop
        flags = SG_INPUT_COPY if copy_input else SG_INPUT_MAPPED
        self._check(self._lib.sg_create(nfft, hop, max_push_samples, full_scale, flags, ctypes.byref(self._handle)))

    def _check(self, code):
        if code:
            raise SpecGpuError(code, self._lib.sg_strerror(code).decode("utf-8"))

    def push(self, iq):
        """블록 하나를 넣는다. iq: int16 (n, 2) 배열(I, Q)."""
        iq = np.asarray(iq)
        if iq.dtype != np.int16 or iq.ndim != 2 or iq.shape[1] != 2:
            raise ValueError("iq는 int16 (n, 2) 배열이어야 합니다: {} {}".format(iq.dtype, iq.shape))
        iq = np.ascontiguousarray(iq)
        self._check(self._lib.sg_push(self._handle, iq.ctypes.data_as(ctypes.POINTER(ctypes.c_int16)), len(iq)))

    def gap(self):
        self._check(self._lib.sg_gap(self._handle))

    def take(self):
        """-> Result(dBFS float32 배열 둘, 프레임 수). 합친 프레임이 없으면 None."""
        avg, peak = np.empty(self.nfft, np.float32), np.empty(self.nfft, np.float32)
        frames = ctypes.c_int64(0)
        floats = ctypes.POINTER(ctypes.c_float)
        self._check(self._lib.sg_take(self._handle, avg.ctypes.data_as(floats), peak.ctypes.data_as(floats),
                                      ctypes.byref(frames)))
        return Result(avg, peak, frames.value) if frames.value else None

    def counters(self):
        out = _Counters()
        self._check(self._lib.sg_counters(self._handle, ctypes.byref(out)))
        return Counters(*[getattr(out, name) for name in Counters._fields])

    def close(self):
        """두 번 불러도 된다."""
        if self._handle.value:
            handle, self._handle = self._handle, ctypes.c_int32(0)
            self._check(self._lib.sg_destroy(handle))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()
