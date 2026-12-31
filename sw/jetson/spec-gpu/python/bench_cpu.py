"""specgpu_bench와 같은 블록, 주기, 입력으로 CPU 기준 구현(numpy, sw/shared/spec/allframes.py)을 재는 프로그램(NFR-02의 CPU 값).

기준 구현은 배정밀도이고 한 프로세스로 돌며 빠르게 만든 것이 아니다. 이 값은 CPU로 낼 수 있는 한계가 아니다.

    python3 sw/jetson/spec-gpu/python/bench_cpu.py --nfft 4096 --overlap 50 --blocks 200 --skip 3

옵션과 JSON의 칸은 specgpu_bench와 같다(--copy만 없다). Python 3.6 문법, numpy만 쓴다.
"""
import argparse
import collections
import json
import os
import sys
import time

import numpy as np

try:
    import resource
except ImportError:            # Windows
    resource = None

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "shared", "spec"))
import allframes  # noqa: E402

FULL_SCALE = 2048.0            # 보드의 12비트 값에 맞춘 0 dBFS
POOL_BLOCKS = 64               # 입력을 이만큼 만들어 돌려 쓴다(specgpu_bench와 같음)


def positive(kind, least):
    def convert(text):
        value = kind(text)
        if not least <= value <= 2 ** 30:
            raise ValueError(text)
        return value
    convert.__name__ = kind.__name__
    return convert


def parse(argv):
    parser = argparse.ArgumentParser(description="numpy 기준 구현의 블록마다 걸린 시간을 JSON 한 줄로 낸다")
    parser.add_argument("--nfft", type=int, choices=(1024, 4096, 16384), default=4096)
    parser.add_argument("--overlap", type=int, choices=(0, 50, 75), default=50)
    parser.add_argument("--fs", type=positive(int, 1), default=25600000)
    parser.add_argument("--block-bytes", type=positive(int, 4), default=262144)
    parser.add_argument("--blocks", type=positive(int, 1), default=2000)
    parser.add_argument("--skip", type=positive(int, 0), default=10)
    parser.add_argument("--period-ms", type=positive(float, 1e-6), default=50.0)
    parser.add_argument("--input", default="", help="int16 IQ 파일. 주지 않으면 합성 톤(+fs/16, -6.02 dBFS)과 잡음")
    parser.add_argument("--pace", action="store_true", help="블록을 실제로 들어오는 간격으로 넣음")
    options = parser.parse_args(argv)
    if options.block_bytes % 4:
        parser.error("--block-bytes는 4의 배수(샘플 하나가 4바이트)")
    return options


def make_input(path, count):
    """샘플 count개의 int16 (n, 2) 배열. 파일이 짧으면 되풀이한다."""
    if not path:
        rng = np.random.RandomState(1)
        phase = 2.0 * np.pi * (np.arange(count) % 16) / 16.0
        x = np.stack([np.cos(phase), np.sin(phase)], axis=1) * 1024.0 + rng.normal(0.0, 4.0, (count, 2))
        return np.round(x).astype(np.int16)
    with open(path, "rb") as f:
        data = f.read(count * 4)
    iq = np.frombuffer(data[:len(data) // 4 * 4], dtype="<i2").reshape(-1, 2).astype(np.int16)
    if not len(iq):
        raise IOError("샘플이 없음: " + path)
    return np.tile(iq, (count // len(iq) + 1, 1))[:count]


def summary(values, scale=1.0, digits=1):
    out = collections.OrderedDict([("count", len(values)), ("median", None), ("p95", None), ("max", None)])
    if values:
        picked = np.percentile(values, 50), np.percentile(values, 95), max(values)
        out.update(zip(("median", "p95", "max"), [round(float(v) * scale, digits) for v in picked]))
    return out


def run(options):
    samples = options.block_bytes // 4
    hop = allframes.hop_for(options.nfft, options.overlap)
    period = max(1, int(round(options.fs * options.period_ms / 1000.0)))
    block_s = float(samples) / options.fs
    total = options.skip + options.blocks
    pool = min(POOL_BLOCKS, total)
    iq = make_input(options.input, pool * samples)

    frames = allframes.AllFrames(options.nfft, hop, FULL_SCALE)
    skipped_us, push_us, take_us, both_us, with_take_us = [], [], [], [], []
    last, waiting, clock = None, 0, time.perf_counter
    start = clock()
    for b in range(total):
        if options.pace:
            time.sleep(max(0.0, start + b * block_s - clock()))
        block = iq[(b % pool) * samples:(b % pool + 1) * samples]
        t0 = clock()
        frames.push(block, b * samples)
        t1 = clock()
        waiting += samples
        warming = b < options.skip              # 넣기와 꺼내기의 첫 준비를 재는 값에서 뺀다
        due = warming or waiting >= period
        if due:
            last = frames.take() or last
            waiting = 0
        t2 = clock()
        both = 1e6 * (t2 - t0)
        if warming:
            skipped_us.append(both)
            continue
        push_us.append(1e6 * (t1 - t0))
        both_us.append(both)
        if due:
            take_us.append(1e6 * (t2 - t1))
            with_take_us.append(both)
    elapsed = clock() - start
    last = frames.take() or last            # 주기를 못 채운 나머지. 재는 값에 넣지 않는다
    top = int(np.argmax(last.avg)) if last else 0
    return collections.OrderedDict([
        ("program", "numpy " + np.__version__), ("input", os.path.basename(options.input) or "tone"), ("input_mode", "cpu"),
        ("nfft", options.nfft), ("overlap", options.overlap), ("fs_hz", options.fs), ("block_bytes", options.block_bytes),
        ("block_samples", samples), ("block_ms", round(1e3 * block_s, 6)), ("period_ms", options.period_ms),
        ("paced", options.pace), ("blocks", options.blocks), ("skipped", options.skip),
        ("push_us", summary(push_us)), ("take_us", summary(take_us)), ("block_us", summary(both_us)),
        ("ratio", summary(both_us, 1e-6 / block_s, 5)), ("ratio_with_take", summary(with_take_us, 1e-6 / block_s, 5)),
        ("ratio_total", round(1e-6 * sum(both_us) / (block_s * options.blocks), 5)),
        ("skipped_max_us", round(max(skipped_us), 1) if skipped_us else None), ("elapsed_s", round(elapsed, 3)),
        ("samples_in", frames.samples_in), ("frames_done", frames.frames_done),
        ("frames_expected", max(0, (frames.samples_in - options.nfft) // hop + 1)),
        ("samples_unused", frames.samples_unused),
        ("peak_hz", float(top - options.nfft // 2) * options.fs / options.nfft),
        ("peak_dbfs", round(float(last.avg[top]), 3) if last else None),
        ("rss_peak_kb", resource.getrusage(resource.RUSAGE_SELF).ru_maxrss if resource else None)])


def main(argv=None):
    options = parse(argv)
    try:
        print(json.dumps(run(options), ensure_ascii=False))
    except IOError as error:
        sys.stderr.write("{}\n".format(error))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
