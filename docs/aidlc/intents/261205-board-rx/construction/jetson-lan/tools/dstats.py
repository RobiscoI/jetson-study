# -*- coding: utf-8 -*-
"""jetson-lan D1–D6(10분 실행)의 늦은 정도를 시계, 서버 밀림, 젯슨 받는 대기열과 나란히 놓는 표.  PC에서 실행한다.

    python dstats.py <run 폴더> <이름>...      예: python dstats.py output/run-097 d4-1 d4-2 d5 d6

읽는 파일(이름이 d4-1이면):
  <run>/jetson/d4-1/viewer.log      표시기의 1초 상태 줄("늦음 최대 … ms")과 SUMMARY
  <run>/jetson/d4-1-recvq.tsv       recvq.sh(D2): 젯슨의 Recv-Q
  <run>/pc/d4-1-fw.log              fw_board.py --backlog-log 1(D3): FW_BACKLOG 줄
  <run>/pc/d4-1-clock.txt           clock_pair.py(D1): CLOCKPAIR 줄
D6은 한 서버가 두 접속(10 MS/s 창 없는 60초, 2.56 MS/s 창 10분)을 받으므로 FW_BACKLOG를 ICD_START마다 나눠 마지막 것을 쓴다.

분마다(각 기록의 시작부터 0분, 1분, …): 늦음 최대의 중앙값, 서버에 밀린 양(backlog_bytes)의 최댓값,
보내기 대기열(outq_bytes)의 최댓값, 젯슨 Recv-Q의 최댓값. 밀린 양은 ms로도 적는다(START의 bytes_per_second로 나눔).
시계: 표시기가 돈 시간 안팎의 CLOCKPAIR에서 "젯슨 monotonic − PC perf_counter"의 변화(ms)와 빠르기 차이(ppm).
이 값이 +이면 젯슨 시계가 PC보다 빨라, 받는 쪽이 멀쩡해도 늦은 정도가 그만큼 늘어 보인다.
표준 라이브러리만 쓴다. 제품 코드가 아니다(작업 261205-board-rx의 측정 도구).
"""
import io
import json
import os
import re
import statistics
import sys


def read(path):
    if not os.path.exists(path):
        return None
    with io.open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def sec(hms):
    h, m, s = hms.split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def by_minute(points):
    """points: (시작부터 초, 값) → {분: [값…]}"""
    out = {}
    for t, v in points:
        if t >= 0:
            out.setdefault(int(t // 60), []).append(v)
    return out


def viewer(run, name):
    log = read(os.path.join(run, "jetson", name, "viewer.log")) or ""
    lates = []
    n = 0
    for line in log.splitlines():
        m = re.search(u"늦음 최대 ([0-9.]+) ms", line)
        if not m:
            continue
        if re.match(r"\d\d:\d\d:\d\d", line):
            lates.append((sec(line[:12]), float(m.group(1))))
        else:
            # 창 없는 실행(--no-gui)의 상태 줄에는 시각이 없다. 1초에 한 줄이므로 줄 번호를 초로 쓴다(근사)
            lates.append((float(n), float(m.group(1))))
            n += 1
    summary = None
    for line in log.splitlines():
        if line.startswith("SUMMARY "):
            summary = json.loads(line[8:])
    t0 = lates[0][0] if lates else 0.0
    return [((t - t0) % 86400, v) for t, v in lates], summary


def backlog(run, name):
    text = read(os.path.join(run, "pc", name + "-fw.log")) or ""
    streams, rate = [], []
    for line in text.splitlines():
        if line.startswith("ICD_START"):
            streams.append([])
            m = re.search(r"bytes_per_second=(\d+)", line)
            rate.append(int(m.group(1)) if m else None)
        elif line.startswith("FW_BACKLOG") and streams:
            kv = dict(x.split("=", 1) for x in line.split()[1:])
            streams[-1].append(kv)
    if not streams:
        return [], None, []
    rows = streams[-1]
    pts = [(float(r["t_s"]), int(r["backlog_bytes"]) if r["backlog_bytes"] != "-" else None, int(r["outq_bytes"])) for r in rows]
    stops = [line for line in text.splitlines() if line.startswith("ICD_STOP")]
    return pts, rate[-1], stops


def recvq(run, name):
    text = read(os.path.join(run, "jetson", name + "-recvq.tsv")) or ""
    pts = []
    for line in text.splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) >= 4 and cols[2] not in ("-", ""):
            pts.append((float(cols[0]), int(cols[2])))
    if not pts:
        return []
    t0 = pts[0][0]
    return [(t - t0, v) for t, v in pts]


def clock(run, name):
    text = read(os.path.join(run, "pc", name + "-clock.txt")) or ""
    rows = [json.loads(line[10:]) for line in text.splitlines() if line.startswith("CLOCKPAIR {")]
    drift = [json.loads(line[16:]) for line in text.splitlines() if line.startswith("CLOCKPAIR_DRIFT ")]
    return rows, (drift[-1] if drift else None)


def main():
    run = sys.argv[1]
    for name in sys.argv[2:]:
        lates, summary = viewer(run, name)
        bl, bps, stops = backlog(run, name)
        rq = recvq(run, name)
        pairs, drift = clock(run, name)
        print(u"\n== {}".format(name))
        if summary:
            keys = ("fs_hz", "samples_per_ch", "lost_samples", "order_errors", "unverified_gaps", "format_errors", "link_errors",
                    "connects", "late_median_ms", "late_p95_ms", "late_max_ms", "fps_median", "max_rss_mb", "cpu_s",
                    "elapsed_s", "final_state")
            print(u"  SUMMARY " + " ".join("{}={}".format(k, summary.get(k)) for k in keys if k in summary))
        else:
            print(u"  SUMMARY 없음")
        for s in stops[-1:]:
            print(u"  서버 " + s)
        lm = by_minute(lates)
        bm = by_minute([(t, b) for t, b, _ in bl if b is not None])
        om = by_minute([(t, o) for t, _, o in bl])
        rm = by_minute(rq)
        ms = (lambda b: 1000.0 * b / bps) if bps else (lambda b: float("nan"))
        print(u"  분 | 늦음 최대 중앙값 ms | 서버 밀림 최대 B (ms) | outq 최대 B | Recv-Q 최대 B (중앙값)")
        for k in sorted(set(lm) | set(bm) | set(rm)):
            late = statistics.median(lm[k]) if k in lm else None
            b = max(bm[k]) if k in bm else None
            o = max(om[k]) if k in om else None
            r = (max(rm[k]), statistics.median(rm[k])) if k in rm else None
            print(u"  {:2d} | {} | {} | {} | {}".format(
                k, "-" if late is None else "{:.1f}".format(late),
                "-" if b is None else "{:,} ({:.1f})".format(b, ms(b)), "-" if o is None else "{:,}".format(o),
                "-" if r is None else "{:,} ({:,.0f})".format(r[0], r[1])))
        if lm:
            ks = sorted(lm)
            first, last = statistics.median(lm[ks[0]]), statistics.median(lm[ks[-1]])
            print(u"  늦음: 첫 분 {:.1f} → 마지막 분({}) {:.1f}, 차이 {:+.1f} ms".format(first, ks[-1], last, last - first))
        if pairs:
            a, z = pairs[0], pairs[-1]
            span = z["pc_perf_s"] - a["pc_perf_s"]
            change = 1000.0 * (z["mono_minus_perf_s"] - a["mono_minus_perf_s"])
            print(u"  시계: 묶음 {}개, {:.0f}초 동안 mono-perf {:+.3f} ms ({:+.2f} ppm), time-time {:+.3f} ms. 왕복 최소 {:.2f}–{:.2f} ms".format(
                len(pairs), span, change, 1e6 * change / 1000.0 / span if span else float("nan"),
                1000.0 * (z["time_minus_time_s"] - a["time_minus_time_s"]),
                min(p["rtt_best_ms"] for p in pairs), max(p["rtt_best_ms"] for p in pairs)))
            if drift:
                print(u"  CLOCKPAIR_DRIFT " + json.dumps(drift, sort_keys=True))


if __name__ == "__main__":
    main()
