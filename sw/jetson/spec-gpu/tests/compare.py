"""GPU 라이브러리와 기준 구현(sw/shared/spec/allframes.py)에 같은 입력을 넣어 견주는 도구.

단위 시험(test_specgpu.py)이 쓰고, 혼자 돌리면 조합마다의 가장 큰 차이를 JSON 줄로 낸다:

    python3 sw/jetson/spec-gpu/tests/compare.py > accuracy.jsonl
"""
import collections
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..", "..", "..")
sys.path.insert(0, os.path.join(HERE, "..", "python"))
sys.path.insert(0, os.path.join(ROOT, "sw", "shared", "spec"))
import allframes  # noqa: E402
import specgpu  # noqa: E402

VECTORS = os.path.join(ROOT, "sw", "shared", "test-vectors", "sg-signals")
VECTOR_NAMES = ("qpsk-sps4-r035", "16qam-sps8-r010", "64qam-sps10-r035", "8psk-sps2-r100")
SIZES = (1024, 4096, 16384)
OVERLAPS = (0, 50, 75)
BLOCK = 65536                  # 보드의 DMA 블록 하나(256 KiB, 1채널)의 샘플 수
STRONG_DBFS = -100.0           # NFR-01이 보는 칸
NEAR_DB = 85.0                 # 최대 유지도, 가장 큰 칸에서 이만큼 안쪽이면 단정밀도 FFT로 0.01 dB 안에 든다

Worst = collections.namedtuple("Worst", "avg_db peak_db avg_bins peak_bins")


def to_int16(x):
    return np.stack([np.round(x.real), np.round(x.imag)], axis=1).astype(np.int16)


def tone(cycles_per_sample, amplitude, count):
    return to_int16(amplitude * np.exp(2j * np.pi * cycles_per_sample * np.arange(count)))


def noise(count, sigma, seed=1):
    rng = np.random.RandomState(seed)
    return to_int16(rng.normal(0.0, sigma, count) + 1j * rng.normal(0.0, sigma, count))


def vector(name, count):
    """sg-signals의 파형을 되풀이해 count개로 만든다."""
    iq = np.fromfile(os.path.join(VECTORS, name + ".iq16"), dtype="<i2").reshape(-1, 2).astype(np.int16)
    return np.tile(iq, (count // len(iq) + 1, 1))[:count]


def signals(nfft, count):
    """NFR-01의 입력. (이름, iq, full_scale)"""
    yield "톤(칸 가운데)", tone(float(nfft // 8) / nfft, 16384.0, count), 32767.0
    yield "톤(칸 사이)", tone((nfft // 8 + 0.37) / nfft, 16384.0, count), 32767.0
    yield "잡음", noise(count, 300.0), 32767.0
    yield "톤+잡음", tone(0.0813, 9000.0, count) + noise(count, 300.0), 32767.0
    yield "보드 눈금(12비트)", tone(1.0 / 16, 1024.0, count) + noise(count, 4.0), 2048.0
    for name in VECTOR_NAMES:
        yield name, vector(name, count), 32767.0


def loud_tones(nfft, count):
    """가장 까다로운 입력: 0 dBFS에 가까운 톤과, 칸마다 -98, -104, -107 dBFS쯤인 잡음. (이름, iq, full_scale)

    한 프레임 안에서 큰 신호와 작은 칸이 100 dB쯤 벌어져 단정밀도(float32) FFT의 오차가 드러난다.
    """
    for level in (-98, -104, -107):
        # 칸마다의 잡음(dBFS) = 전체 잡음 - 10 log10(nfft) + 1.76 (Hann 창의 등가 잡음 대역폭)
        sigma = 32767.0 / 2 ** 0.5 * 10 ** ((level + 10 * np.log10(nfft) - 1.76) / 20.0)
        yield "큰 톤+잡음 {} dBFS".format(level), tone(-0.2071, 32000.0, count) + noise(count, sigma), 32767.0


def pieces(iq, split):
    """iq를 split개씩 자른다. split이 목록이면 그 크기들을 되풀이해 쓴다."""
    sizes = [split] if isinstance(split, int) else split
    pos = turn = 0
    while pos < len(iq):
        part = iq[pos:pos + sizes[turn % len(sizes)]]
        yield pos, part
        pos += len(part)
        turn += 1


def reference(iq, nfft, overlap, full_scale):
    frames = allframes.AllFrames(nfft, allframes.hop_for(nfft, overlap), full_scale)
    frames.push(iq, 0)
    return frames.take()


def on_gpu(iq, nfft, overlap, full_scale, split=BLOCK, copy_input=False):
    largest = split if isinstance(split, int) else max(split)
    with specgpu.SpecGpu(nfft, allframes.hop_for(nfft, overlap), full_scale, largest, copy_input) as gpu:
        for _, part in pieces(iq, split):
            gpu.push(part)
        return gpu.take()


def worst(want, got, floor=STRONG_DBFS):
    """둘 가운데 하나라도 floor(dBFS) 이상인 칸에서 가장 큰 차이(dB)와 그런 칸의 수. 한쪽에만 있는 봉우리도 잡는다."""
    out = []
    for a, b in ((want.avg, got.avg), (want.peak, got.peak)):
        strong = (a >= floor) | (b >= floor)
        out.append((float(np.max(np.abs(a - b)[strong])), int(np.count_nonzero(strong))))
    return Worst(out[0][0], out[1][0], out[0][1], out[1][1])


def main():
    for nfft in SIZES:
        for overlap in OVERLAPS:
            for copy_input in (False, True):
                for name, iq, full_scale in list(signals(nfft, 5 * BLOCK)) + list(loud_tones(nfft, 5 * BLOCK)):
                    want = reference(iq, nfft, overlap, full_scale)
                    got = on_gpu(iq, nfft, overlap, full_scale, copy_input=copy_input)
                    row = collections.OrderedDict([("nfft", nfft), ("overlap", overlap), ("copy_input", copy_input),
                                                   ("signal", name), ("frames", want.frames),
                                                   ("same_frames", want.frames == got.frames)])
                    row.update(worst(want, got)._asdict())
                    near = worst(want, got, max(STRONG_DBFS, want.peak.max() - NEAR_DB))
                    row.update(near_avg_db=near.avg_db, near_peak_db=near.peak_db)
                    print(json.dumps(row, ensure_ascii=False))
                    sys.stdout.flush()


if __name__ == "__main__":
    main()
