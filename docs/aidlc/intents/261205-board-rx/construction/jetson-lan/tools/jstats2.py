# -*- coding: utf-8 -*-
"""jetson-lan U2, U2n, U3의 결과 표.   python jstats2.py <run 폴더(젯슨 결과)>

조건마다 SUMMARY(viewer.log), procmon.tsv(CPU, RSS), tegrastats.log, free, vmstat, 온도를 읽는다.
-0은 첫 실행(통계에서 뺌). 3번이라 95번째 백분위수 대신 중앙값, 최솟값, 최댓값을 적는다.
"""
import io
import json
import os
import re
import statistics
import sys

run = sys.argv[1]


def read(path):
    with io.open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def one(name):
    d = os.path.join(run, name)
    log = read(os.path.join(d, "viewer.log"))
    summary = json.loads([line for line in log.splitlines() if line.startswith("SUMMARY ")][-1][8:])
    rows = [line.split("\t") for line in read(os.path.join(d, "procmon.tsv")).splitlines()[1:]]
    rows = [(float(t), float(c), int(r), int(h)) for t, c, r, h in rows if r != "None"]
    # 표시기 CPU: 첫 5초를 뺀 구간의 CPU 시간 / 벽시계 시간 (코어 하나가 100%)
    body = [row for row in rows if row[0] - rows[0][0] >= 5.0]
    cpu = 100.0 * (body[-1][1] - body[0][1]) / (body[-1][0] - body[0][0]) if len(body) > 1 else None
    teg = read(os.path.join(d, "tegrastats.log")).splitlines()
    loads, rams, swaps = [], [], []
    for line in teg:
        m = re.search(r"RAM (\d+)/(\d+)MB", line)
        s = re.search(r"SWAP (\d+)/(\d+)MB", line)
        c = re.search(r"CPU \[([^\]]+)\]", line)
        if m and c:
            rams.append(int(m.group(1)))
            swaps.append(int(s.group(1)) if s else 0)
            loads.append(sum(int(x.split("%")[0]) for x in c.group(1).split(",") if "%" in x))
    def swap(path):
        return dict((k, int(v)) for k, v in (line.split() for line in read(os.path.join(d, path)).splitlines()))
    before, after = swap("vmstat-before.txt"), swap("vmstat-after.txt")
    def avail(path):
        return int(read(os.path.join(d, path)).splitlines()[1].split()[-1])
    temps = [int(line.split()[1]) / 1000.0 for line in read(os.path.join(d, "temp-after.txt")).splitlines()]
    status = [line for line in log.splitlines() if u"샘플/s" in line]
    rates = [float(m.group(1).replace(",", "")) for line in status for m in [re.search(u"([0-9,]+) 샘플/s", line)] if m]
    rates = [x for x in rates if x > 0]
    lates = [(line[:12], float(m.group(1))) for line in status for m in [re.search(u"늦음 최대 ([0-9.]+) ms", line)] if m]
    states = sorted(set(line[13:].split(" | ")[0] for line in status))
    stderr = os.path.getsize(os.path.join(d, "viewer-stderr.log"))
    saver = [read(os.path.join(d, f)).strip()[18:] for f in ("screensaver-start.txt", "screensaver-after.txt")]
    return dict(name=name, rate=statistics.median(rates) if rates else None, rate_n=len(rates),
                rate_min=min(rates) if rates else None, rate_max=max(rates) if rates else None,
                lates=lates, states=states, stderr=stderr, saver=saver, exit=read(os.path.join(d, "exit.txt")).strip(), s=summary, cpu=cpu,
                rss_max=max(r[3] for r in rows) / 1024.0 if rows else None,
                sys_cpu=statistics.median(loads[5:]) if len(loads) > 6 else None, ram_max=max(rams) if rams else None,
                swap_used_max=max(swaps) if swaps else None,
                swapped=(after["pswpin"] - before["pswpin"], after["pswpout"] - before["pswpout"]),
                avail=(avail("free-before.txt"), avail("free-after.txt")), temp_max=max(temps),
                started=read(os.path.join(d, "started.txt")).strip(), finished=read(os.path.join(d, "finished.txt")).strip())



names = sorted(n for n in os.listdir(run) if re.match(r"(u2n?|u3)-\d+-(gui|nogui)-\d$", n))
results = [one(n) for n in names]
keys = ("fs_hz", "avg_samples_per_s", "samples_per_ch", "data_msgs", "lost_samples", "order_errors", "unverified_gaps",
        "format_errors", "link_errors", "connects", "late_median_ms", "late_p95_ms", "late_max_ms", "late_above",
        "fps_median", "fps_p5", "fps_p95", "fps_min", "frames", "cpu_s", "max_rss_mb", "elapsed_s",
        "final_state", "stopped_cleanly", "preset", "graphs")
for r in results:
    s = r["s"]
    print("\n== {} exit={} {} ~ {} stderr={}B states={} saver={}".format(r["name"], r["exit"], r["started"][11:19],
          r["finished"][11:19], r["stderr"], "/".join(r["states"]), r["saver"]))
    print("  " + " ".join("{}={}".format(k, s.get(k)) for k in keys if k in s))
    print("  tones={}".format(s.get("tones")))
    print("  status_rate median={} n={} min={} max={}".format(r["rate"], r["rate_n"], r["rate_min"], r["rate_max"]))
    print("  viewer_cpu%={} rss_max_mb={} sys_cpu_sum%={} ram_max={} swap_used_max={} swapped(in,out)={} avail={} temp_max={}".format(
        None if r["cpu"] is None else round(r["cpu"], 1), None if r["rss_max"] is None else round(r["rss_max"], 1),
        r["sys_cpu"], r["ram_max"], r["swap_used_max"], r["swapped"], r["avail"], r["temp_max"]))
    if r["name"].startswith("u3-") and r["lates"]:
        # 1분마다: 그 분의 1초 상태 줄 "늦음 최대"의 중앙값과 최댓값
        base = r["lates"][0][0]
        def sec(t):
            h, m, x = t.split(":"); return int(h) * 3600 + int(m) * 60 + float(x)
        buckets = {}
        for t, v in r["lates"]:
            buckets.setdefault(int((sec(t) - sec(base)) % 86400 // 60), []).append(v)
        for k in sorted(buckets):
            v = buckets[k]
            print("  minute {:2d}: n={} late median={:.1f} max={:.1f}".format(k, len(v), statistics.median(v), max(v)))
print()
groups = sorted(set(n.rsplit("-", 1)[0] for n in names))
for group in groups:
    rows = [r for r in results if r["name"].startswith(group + "-") and (not r["name"].endswith("-0") or sum(1 for n in names if n.startswith(group + "-")) == 1)]
    def stat(get):
        values = [get(r) for r in rows]
        values = [v for v in values if v is not None]
        if not values:
            return u"없음"
        return u"중앙값 {:.1f} (최소 {:.1f}, 최대 {:.1f}, {}번)".format(statistics.median(values), min(values), max(values), len(values))
    print(u"[{}] 상태 줄 샘플률 {}".format(group, stat(lambda r: r["rate"])))
    print(u"[{}] 요약 샘플률 {}".format(group, stat(lambda r: r["s"].get("avg_samples_per_s"))))
    print(u"[{}] 손실 합 {} 순서 오류 합 {} 미확인 구간 합 {} 형식 오류 합 {} 연결 오류 합 {} 접속 {} exit {}".format(
        group, sum(r["s"]["lost_samples"] for r in rows), sum(r["s"]["order_errors"] for r in rows),
        sum(r["s"]["unverified_gaps"] for r in rows), sum(r["s"]["format_errors"] for r in rows),
        sum(r["s"]["link_errors"] for r in rows), [r["s"]["connects"] for r in rows], [r["exit"] for r in rows]))
    for key in ("late_median_ms", "late_p95_ms", "late_max_ms", "fps_median", "fps_p5", "fps_min"):
        print(u"[{}] {} {}".format(group, key, stat(lambda r, key=key: r["s"].get(key))))
    print(u"[{}] 표시기 CPU% {}".format(group, stat(lambda r: r["cpu"])))
    print(u"[{}] 표시기 RSS 최대 MB {}".format(group, stat(lambda r: r["rss_max"])))
    print(u"[{}] 전체 CPU 합% {}".format(group, stat(lambda r: r["sys_cpu"])))
    print(u"[{}] RAM 최대 MB {}".format(group, stat(lambda r: r["ram_max"])))
    print(u"[{}] available 최소 MB {}".format(group, min(min(r["avail"]) for r in rows)))
    print(u"[{}] 스왑 in/out 합 {} 스왑 사용 최대 {}".format(group, (sum(r["swapped"][0] for r in rows), sum(r["swapped"][1] for r in rows)), max(r["swap_used_max"] or 0 for r in rows)))
    print(u"[{}] 온도 최대 {}".format(group, stat(lambda r: r["temp_max"])))
    print(u"[{}] 톤 {}".format(group, sorted(set((t["offset_hz"], t["level_dbfs"]) for r in rows for t in (r["s"].get("tones") or [])))))
