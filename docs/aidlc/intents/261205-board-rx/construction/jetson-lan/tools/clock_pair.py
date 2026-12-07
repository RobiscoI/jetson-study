"""PC와 젯슨의 시계를 견준다(jetson-lan "유선 측정에 더할 것" D1). PC에서 실행한다.

표시기의 늦은 정도는 젯슨의 time.monotonic()으로, 흉내 서버의 내보내는 시각은 PC의 time.perf_counter()로
잰다. 두 시계의 빠르기가 다르면 받는 쪽이 멀쩡해도 늦은 정도가 천천히 늘거나 준다. 이 도구는 그 차이를 잰다.

방법: SSH 통로 하나를 열어 둔 채 젯슨의 작은 Python(3.6)과 한 줄씩 주고받는다. 한 번 주고받을 때
PC 시각 t0(보내기 전), t1(받은 뒤)과 젯슨 시각 j를 얻고, 젯슨 시각 - (t0+t1)/2를 그 순간의 차이로 본다.
왕복이 짧을수록 정확하므로 --count번 중 왕복이 가장 짧은 --best번의 중앙값을 쓴다. 이것을 "한 묶음"이라 한다.
묶음을 처음에 한 번, --every초마다, --duration초가 지나면 마지막으로 한 번 잰다. 한 프로세스 안에서 재므로
PC의 perf_counter 기준점이 묶음 사이에 같다(Windows의 perf_counter는 운영체제 전체의 카운터다. 다른
프로세스와 기준점이 같은지는 이 도구가 가정하지 않는다: 빠르기 차이만 쓴다).

출력(표준 출력, 묶음마다 한 줄): CLOCKPAIR {"pc_perf_s", "pc_time_s", "mono_minus_perf_s",
"time_minus_time_s", "rtt_best_ms", "rtt_used_max_ms", "rtt_median_ms", "count", "best"}
끝에 CLOCKPAIR_DRIFT {...}: 처음과 마지막 묶음 사이에 두 차이가 변한 양과 ppm.
  mono_minus_perf: 젯슨 time.monotonic() - PC time.perf_counter()
  time_minus_time: 젯슨 time.time() - PC time.time()

사용:  python clock_pair.py --target <젯슨> --duration 660 [--every 60] [--count 40] [--best 5]
Ctrl+C로 멈추면 그때까지의 묶음으로 끝 줄을 낸다. 표준 라이브러리만 쓴다(PC Python 3.12+, 젯슨 3.6).
제품 코드가 아니다(작업 261205-board-rx의 측정 도구).
"""
import argparse
import base64
import json
import statistics
import subprocess
import sys
import time

REMOTE = """
import sys, time
out = sys.stdout
while True:
    line = sys.stdin.readline()
    if not line or line.strip() == "q":
        break
    out.write("%r %r\\n" % (time.monotonic(), time.time()))
    out.flush()
"""


class Remote(object):
    def __init__(self, target):
        code = base64.b64encode(REMOTE.encode("ascii")).decode("ascii")
        command = "python3 -u -c 'import base64; exec(base64.b64decode(\"{}\").decode())'".format(code)
        self.proc = subprocess.Popen(["ssh", "-T", "-o", "BatchMode=yes", target, command],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, bufsize=0)

    def ask(self):
        """-> (PC perf t0, PC perf t1, PC time 중간, 젯슨 monotonic, 젯슨 time)"""
        t0 = time.perf_counter()
        w0 = time.time()
        self.proc.stdin.write(b"t\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        t1 = time.perf_counter()
        w1 = time.time()
        if not line:
            raise RuntimeError("젯슨 쪽이 끝났다(SSH 연결을 확인)")
        mono, wall = (float(value) for value in line.split())
        return t0, t1, (w0 + w1) / 2.0, mono, wall

    def close(self):
        try:
            self.proc.stdin.write(b"q\n")
            self.proc.stdin.flush()
            self.proc.stdin.close()
            self.proc.wait(5)
        except (OSError, subprocess.TimeoutExpired):
            self.proc.kill()


def burst(remote, count, best):
    samples = []
    for _ in range(count):
        t0, t1, wall_mid, mono, wall = remote.ask()
        samples.append({"rtt": t1 - t0, "perf_mid": (t0 + t1) / 2.0, "mono_off": mono - (t0 + t1) / 2.0,
                        "wall_off": wall - wall_mid})
    chosen = sorted(samples, key=lambda s: s["rtt"])[:best]
    return {
        "pc_perf_s": round(statistics.median(s["perf_mid"] for s in chosen), 6),
        "pc_time_s": round(time.time(), 3),
        "mono_minus_perf_s": statistics.median(s["mono_off"] for s in chosen),
        "time_minus_time_s": statistics.median(s["wall_off"] for s in chosen),
        "rtt_best_ms": round(chosen[0]["rtt"] * 1000, 3),
        "rtt_used_max_ms": round(chosen[-1]["rtt"] * 1000, 3),
        "rtt_median_ms": round(statistics.median(s["rtt"] for s in samples) * 1000, 3),
        "count": count, "best": best,
    }


def drift(first, last):
    span = last["pc_perf_s"] - first["pc_perf_s"]
    mono = last["mono_minus_perf_s"] - first["mono_minus_perf_s"]
    wall = last["time_minus_time_s"] - first["time_minus_time_s"]
    return {
        "span_s": round(span, 3),
        "mono_minus_perf_change_ms": round(mono * 1000, 3),
        "time_minus_time_change_ms": round(wall * 1000, 3),
        # 양수면 젯슨의 시계가 PC보다 빠르다(같은 시간 동안 더 많이 감).
        "mono_vs_perf_ppm": round(mono / span * 1e6, 2) if span > 0 else None,
        "time_vs_time_ppm": round(wall / span * 1e6, 2) if span > 0 else None,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--target", required=True, help="젯슨의 SSH 대상(별칭)")
    parser.add_argument("--duration", type=float, required=True, help="처음 묶음부터 마지막 묶음까지(초)")
    parser.add_argument("--every", type=float, default=0.0, help="이 간격(초)마다 묶음을 더 잰다. 0이면 처음과 끝만")
    parser.add_argument("--count", type=int, default=40, help="한 묶음에서 주고받는 횟수")
    parser.add_argument("--best", type=int, default=5, help="왕복이 짧은 것 몇 개의 중앙값을 쓸지")
    args = parser.parse_args(argv)
    if not 1 <= args.best <= args.count:
        parser.error("--best는 1-count")
    if args.duration < 0 or args.every < 0:
        parser.error("--duration, --every는 0 이상")

    remote = Remote(args.target)
    rows = []
    try:
        for _ in range(3):                    # 준비: SSH와 젯슨 Python이 뜨는 시간을 묶음에 넣지 않는다
            remote.ask()
        begin = time.perf_counter()
        marks = []
        if args.every > 0:
            step = args.every
            while step < args.duration:
                marks.append(step)
                step += args.every
        marks.append(args.duration)
        mark_index = -1
        while True:
            row = burst(remote, args.count, args.best)
            rows.append(row)
            print("CLOCKPAIR " + json.dumps(row, sort_keys=True), flush=True)
            mark_index += 1
            if mark_index >= len(marks):
                break
            wait = begin + marks[mark_index] - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
    except KeyboardInterrupt:
        print("CLOCKPAIR_STOPPED", file=sys.stderr, flush=True)
    finally:
        remote.close()
    if len(rows) >= 2:
        print("CLOCKPAIR_DRIFT " + json.dumps(drift(rows[0], rows[-1]), sort_keys=True), flush=True)
    return 0 if rows else 1


if __name__ == "__main__":
    sys.exit(main())
