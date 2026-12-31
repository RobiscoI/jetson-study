"""gpu-fft의 속도와 메모리를 Orin에서 재고(run), 잰 것을 표로 낸다(table). 저장소 최상위(~/jetson-study)에서:

    python3 docs/aidlc/intents/261230-orin-cuda-fft/construction/gpu-fft/tools/measure.py run output/run-NNN
    python3 .../measure.py table output/run-NNN

run이 하는 일(모두 25.6 MS/s, 256 KiB 블록, 합성 입력):
  sweep.jsonl   조합 9개 x (쉬지 않고 / 실제 간격) x (바로 읽기 / 복사), 블록 2,000개(앞 10개 뺌), 4바퀴. 첫 바퀴는 준비 실행
  cpu.jsonl     같은 조합 9개의 numpy 기준 구현, 블록 200개(앞 3개 뺌), 4바퀴. 첫 바퀴는 준비 실행
  minute.jsonl  4096점 50 %, 실제 간격으로 60초(블록 23,438개), 4번. 첫 번째는 준비 실행
실행마다 GPU 클럭, 온도, free -m의 available을 0.2초마다 읽어 함께 적는다.
"""
import collections
import json
import os
import subprocess
import sys
import threading
import time

BENCH = "sw/jetson/spec-gpu/build/specgpu_bench"
BENCH_CPU = "sw/jetson/spec-gpu/python/bench_cpu.py"
GPU_CLOCK = "/sys/class/devfreq/17000000.gpu/cur_freq"
CPU_CLOCK = "/sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq"
SIZES, OVERLAPS = (1024, 4096, 16384), (0, 50, 75)
ROUNDS = 4


def read_int(path):
    with open(path) as f:
        return int(f.read())


def temperatures():
    base = "/sys/devices/virtual/thermal"
    out = []
    for name in sorted(os.listdir(base)):
        try:
            out.append(read_int(os.path.join(base, name, "temp")) / 1000.0)
        except (IOError, OSError, ValueError, TypeError):
            pass                                # 꺼져 있는 센서는 읽히지 않는다(EAGAIN. 파이썬은 TypeError를 낸다)
    return out


def available_mb():
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024


def middle(values):
    return sorted(values)[len(values) // 2]


def measure(command):
    """프로그램을 한 번 돌린다. -> 그 JSON에 이 실행 동안의 클럭, 온도, 메모리를 더한 것"""
    before = available_mb()
    seen, stop = [], threading.Event()

    def watch():
        while not stop.wait(0.2):
            seen.append((read_int(GPU_CLOCK) // 1000000, read_int(CPU_CLOCK) // 1000, max(temperatures()), available_mb()))

    watcher = threading.Thread(target=watch)
    started = time.strftime("%Y-%m-%dT%H:%M:%S")
    watcher.start()
    try:
        out = subprocess.check_output(command)
    finally:
        stop.set()
        watcher.join()
    row = json.loads(out.decode("utf-8"), object_pairs_hook=collections.OrderedDict)
    gpu, cpu, hot, free = zip(*seen)
    row.update([("started", started), ("gpu_mhz", [min(gpu), middle(gpu), max(gpu)]),
                ("cpu0_mhz", [min(cpu), middle(cpu), max(cpu)]), ("hottest_c", max(hot)),
                ("available_before_mb", before), ("available_least_mb", min(free)), ("available_after_mb", available_mb())])
    return row


def run(folder):
    os.makedirs(folder, exist_ok=True)

    def record(name, number, command):
        row = measure(command)
        row["round"] = number
        with open(os.path.join(folder, name), "a") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
        print(name, number, row["input_mode"], row["nfft"], row["overlap"], row["paced"], row["ratio"])
        sys.stdout.flush()

    for number in range(ROUNDS):
        for nfft in SIZES:
            for overlap in OVERLAPS:
                shape = ["--nfft", str(nfft), "--overlap", str(overlap)]
                modes = [[], ["--copy"]]
                for mode in modes if number % 2 else modes[::-1]:            # 바퀴마다 차례를 바꾼다
                    for pace in ([], ["--pace"]):
                        record("sweep.jsonl", number, [BENCH] + shape + mode + pace)
    for number in range(ROUNDS):
        for nfft in SIZES:
            for overlap in OVERLAPS:
                record("cpu.jsonl", number, [sys.executable, BENCH_CPU, "--nfft", str(nfft), "--overlap", str(overlap),
                                             "--blocks", "200", "--skip", "3"])
    for number in range(ROUNDS):
        record("minute.jsonl", number, [BENCH, "--pace", "--blocks", "23438"])


def load(folder, name):
    """첫 바퀴(준비 실행)를 뺀 줄들."""
    with open(os.path.join(folder, name)) as f:
        rows = [json.loads(line) for line in f]
    return [row for row in rows if row["round"] > 0]


def spread(rows, block, key, form="{:.3f}"):
    values = [row[block][key] for row in rows]
    low, high = form.format(min(values)), form.format(max(values))
    return low if low == high else low + "–" + high


def table(folder):
    sweep, cpu, minute = [load(folder, name) for name in ("sweep.jsonl", "cpu.jsonl", "minute.jsonl")]
    for row in sweep + cpu + minute:
        assert row["frames_done"] == row["frames_expected"] and row["samples_unused"] == 0, row
        assert abs(row["peak_hz"] - 1.6e6) < 1 and abs(row["peak_dbfs"] + 6.02) < 0.05, row
    print("## 실시간 비율(준비 바퀴를 뺀 {}번의 가장 작은 값–가장 큰 값)\n".format(max(r["round"] for r in sweep)))
    print("| FFT, 겹침 | 넣는 방식 | 읽는 방식 | 중앙값 | 95번째 | 최댓값 | 꺼낸 블록만 95번째 | 전체 | sg_push 중앙값 µs | sg_take 중앙값 µs | GPU MHz(중앙값) |")
    print("| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |")
    for nfft in SIZES:
        for overlap in OVERLAPS:
            for paced in (True, False):
                for mode in ("mapped", "copy"):
                    rows = [r for r in sweep if (r["nfft"], r["overlap"], r["paced"], r["input_mode"]) == (nfft, overlap, paced, mode)]
                    total = ["{:.3f}".format(r["ratio_total"]) for r in rows]
                    print("| {}점 {} % | {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
                        nfft, overlap, "실제 간격" if paced else "쉬지 않고", "바로 읽기" if mode == "mapped" else "복사",
                        spread(rows, "ratio", "median"), spread(rows, "ratio", "p95"), spread(rows, "ratio", "max"),
                        spread(rows, "ratio_with_take", "p95"), min(total) if min(total) == max(total) else min(total) + "–" + max(total),
                        spread(rows, "push_us", "median", "{:.0f}"), spread(rows, "take_us", "median", "{:.0f}"),
                        "/".join(str(r["gpu_mhz"][1]) for r in rows)))
    print("\n## CPU(numpy)\n\n| FFT, 겹침 | 중앙값 | 95번째 | 최댓값 |\n| --- | --- | --- | --- |")
    for nfft in SIZES:
        for overlap in OVERLAPS:
            rows = [r for r in cpu if (r["nfft"], r["overlap"]) == (nfft, overlap)]
            print("| {}점 {} % | {} | {} | {} |".format(nfft, overlap, *[spread(rows, "ratio", k, "{:.2f}") for k in ("median", "p95", "max")]))
    print("\n## 60초\n")
    for r in minute:
        print(json.dumps({k: r[k] for k in ("started", "elapsed_s", "samples_in", "frames_done", "frames_expected", "samples_unused",
                                            "ratio", "ratio_with_take", "ratio_total", "skipped_max_us", "push_us", "take_us", "gpu_mhz", "cpu0_mhz", "hottest_c", "rss_peak_kb",
                                            "available_before_mb", "available_least_mb", "available_after_mb")}))
    every = sweep + minute
    print("\n가장 높은 온도 {:.1f} °C, GPU 프로그램의 RSS 최댓값 {:.0f} MB, 실행 중 줄어든 available의 최댓값 {} MB".format(
        max(r["hottest_c"] for r in every + cpu), max(r["rss_peak_kb"] for r in every) / 1024.0,
        max(r["available_before_mb"] - r["available_least_mb"] for r in every)))


if __name__ == "__main__":
    {"run": run, "table": table}[sys.argv[1]](sys.argv[2])
