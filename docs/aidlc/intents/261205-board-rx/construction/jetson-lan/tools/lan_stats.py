# -*- coding: utf-8 -*-
"""lan_driver.sh가 모은 결과 폴더에서 measurements.md의 유선 절(L1, L2, L3)에 쓴 값을 낸다.

실행(저장소 최상위, PC):
    PYTHONIOENCODING=utf-8 python <이 폴더>/lan_stats.py output/run-NNN

- L1: l1-rx-0..5의 RXRATE 줄(첫 번을 뺀 5번의 중앙값과 범위).
- L2: u2-<샘플률>-gui-0..3(첫 번을 뺀 3번의 중앙값과 범위), 서버 기록의 밀린 양.
- L3: 이름이 l3로 시작하는 10분 실행 모두(이름 순서)의 자원 값과, 1초 상태 줄의 "늦음 최대"에서 그 시각의 시계 차이
  (젯슨 monotonic - PC perf_counter, clock_pair.py의 기록(60초 간격, 마지막만 40초)을 곧게 이어 읽음)를 뺀 값의 분별 중앙값.
  창 없는 실행의 상태 줄에는 시각이 없어 시작 시각 + 줄 번호(1초에 한 줄)를 쓴다(근사).
  상태 줄의 시각은 한국 시간(KST)으로 읽고, 첫 시계 읽기의 "젯슨 time - PC time"을 빼서 PC 벽시계로 바꾼다
  (2027-01-02에 더함. 그전에는 두 벽시계가 같다고 보았다. Orin은 PC와 몇 초 다를 수 있다).
- 온도는 tegrastats의 영역 가운데 PMIC(늘 50)를 뺀 최댓값.

jstats2.py, dstats.py의 값은 그대로 두고 여기서 따로 낸다. 표준 라이브러리만 쓴다.
"""
from __future__ import print_function

import datetime as dt
import io
import json
import os
import re
import statistics as st
import sys

KST = dt.timezone(dt.timedelta(hours=9))


def read(path):
    with io.open(path, encoding="utf-8", errors="replace") as f:
        return f.read()


def mmm(values, nd=2):
    values = [v for v in values if v is not None]
    if not values:
        return "-"
    return "%s (%s–%s)" % (round(st.median(values), nd), round(min(values), nd), round(max(values), nd))


def fw_totals(path):
    if not os.path.exists(path):
        return []
    return [json.loads(line[8:]) for line in read(path).splitlines() if line.startswith("FWBOARD ")]


def status_lines(log):
    return [line for line in log.splitlines() if u"샘플/s" in line]


def late_points(log, started):
    """(초 단위 시각, 늦음 최대 ms). 시각이 없는 줄은 시작 시각 + 줄 번호."""
    day = dt.datetime.strptime(started[:10], "%Y-%m-%d").replace(tzinfo=KST).timestamp()
    t_start = dt.datetime.strptime(started[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=KST).timestamp()
    out, n = [], 0
    for line in status_lines(log):
        m = re.search(u"늦음 최대 ([0-9.]+) ms", line)
        if not m:
            continue
        if re.match(r"\d\d:\d\d:\d\d", line):
            h, mi, se = line[:12].split(":")
            t = day + int(h) * 3600 + int(mi) * 60 + float(se)
        else:
            t = t_start + n
            n += 1
        out.append((t, float(m.group(1))))
    return out


def one(run, name):
    d = os.path.join(run, "jetson", name)
    log = read(os.path.join(d, "viewer.log"))
    s = json.loads([line for line in log.splitlines() if line.startswith("SUMMARY ")][-1][8:])
    rows = [line.split("\t") for line in read(os.path.join(d, "procmon.tsv")).splitlines()[1:]]
    rows = [(float(t), float(c)) for t, c, r, _ in rows if r != "None"]
    body = [row for row in rows if row[0] - rows[0][0] >= 5.0]
    loads, temps = [], []
    for line in read(os.path.join(d, "tegrastats.log")).splitlines():
        c = re.search(r"CPU \[([^\]]+)\]", line)
        if c:
            loads.append(sum(int(x.split("%")[0]) for x in c.group(1).split(",") if "%" in x))
        # PMIC@50C는 변하지 않는 값이라 뺀다(가장 높은 영역의 온도를 보려는 것)
        temps += [float(v) for zone, v in re.findall(r"(\w+)@([0-9.]+)C", line) if zone != "PMIC"]

    def counters(path):
        return dict((k, int(v)) for k, v in (line.split() for line in read(os.path.join(d, path)).splitlines()))

    def free(path, row, col):
        return int(read(os.path.join(d, path)).splitlines()[row].split()[col])

    before, after = counters("vmstat-before.txt"), counters("vmstat-after.txt")
    started = read(os.path.join(d, "started.txt")).strip()
    status = status_lines(log)
    rates = [float(m.group(1).replace(",", "")) for line in status for m in [re.search(u"([0-9,]+) 샘플/s", line)] if m]
    rates = [x for x in rates if x > 0]
    lates = late_points(log, started)
    return dict(
        name=name, s=s, started=started, finished=read(os.path.join(d, "finished.txt")).strip(),
        exit=read(os.path.join(d, "exit.txt")).strip(), stderr=os.path.getsize(os.path.join(d, "viewer-stderr.log")),
        rate=st.median(rates) if rates else None, lates=lates,
        cpu=100.0 * (body[-1][1] - body[0][1]) / (body[-1][0] - body[0][0]) if len(body) > 1 else None,
        sys_cpu=st.median(loads[5:]) if len(loads) > 6 else None, temp=max(temps) if temps else None,
        avail=(free("free-before.txt", 1, -1), free("free-after.txt", 1, -1)),
        swap_used=(free("free-before.txt", 2, 2), free("free-after.txt", 2, 2)),
        swapped=(after["pswpin"] - before["pswpin"], after["pswpout"] - before["pswpout"]),
        saver=[read(os.path.join(d, f)).strip()[18:] for f in ("screensaver-start.txt", "screensaver-after.txt")])


def errors(s):
    return [s.get(k) for k in ("lost_samples", "order_errors", "unverified_gaps", "format_errors", "link_errors")]


def l1(run):
    print("== L1 (받기만, --no-pace)")
    totals = []
    for i in range(6):
        d = os.path.join(run, "jetson", "l1-rx-%d" % i)
        if not os.path.isdir(d):
            continue
        j = [json.loads(line[7:]) for line in read(os.path.join(d, "rx.log")).splitlines() if line.startswith("RXRATE ")]
        j = [x for x in j if x.get("kind") == "total"][-1]
        hwm = max(int(line.split("\t")[3]) for line in read(os.path.join(d, "procmon.tsv")).splitlines()[1:] if line.strip())
        j["cpu_pct"] = 100.0 * j["cpu_s"] / j["elapsed_s"]
        j["hwm_mib"] = hwm / 1024.0
        totals.append(j)
        print("  %d %s ~ %s exit=%s %.2f MB/s %.0f S/s cpu=%.1f%% gaps=%d seq_errors=%d rcvbuf=%d hwm=%.1f MiB stderr=%dB" % (
            i, read(os.path.join(d, "started.txt")).strip()[11:19], read(os.path.join(d, "finished.txt")).strip()[11:19],
            read(os.path.join(d, "exit.txt")).strip(), j["bytes_per_s"] / 1e6, j["samples_per_s"], j["cpu_pct"],
            j["gaps"], j["seq_errors"], j["rcvbuf"], j["hwm_mib"], os.path.getsize(os.path.join(d, "rx-stderr.log"))))
    use = totals[1:]
    if use:
        print("  첫 번 제외 %d번: %s MB/s, %s S/s, cpu %s %%, 메모리 최댓값 %s MiB" % (
            len(use), mmm([j["bytes_per_s"] / 1e6 for j in use]), mmm([j["samples_per_s"] for j in use], 0),
            mmm([j["cpu_pct"] for j in use], 1), mmm([j["hwm_mib"] for j in use], 1)))


def l2(run):
    servers = {}
    for f in ("l2-icd-fw.log", "l2-fw-fw.log"):
        for x in fw_totals(os.path.join(run, "pc", f)):
            servers.setdefault(x["fs_hz"], []).append(x)
    for fs in (1000000, 2560000, 5000000, 10000000):
        names = ["u2-%d-gui-%d" % (fs, i) for i in range(4)]
        if not all(os.path.isdir(os.path.join(run, "jetson", n)) for n in names):
            continue
        rs = [one(run, n) for n in names]
        print("== L2 %d S/s (창, 60초 4번. 통계는 첫 번 제외 3번)" % fs)
        for r in rs:
            first = [v for t, v in r["lates"] if t - r["lates"][0][0] < 10.0]
            last = [v for t, v in r["lates"] if r["lates"][-1][0] - t < 10.0]
            print("  %s %s ~ %s exit=%s stderr=%dB 오류(손실,순서,미확인,형식,연결)=%s 접속=%s 끝=%s 상태줄 늦음 최대=%.1f 첫10초→끝10초 중앙값 %.1f→%.1f (%+.1f)" % (
                r["name"], r["started"][11:19], r["finished"][11:19], r["exit"], r["stderr"], errors(r["s"]), r["s"].get("connects"),
                r["s"].get("final_state"), max(v for _, v in r["lates"]), st.median(first), st.median(last), st.median(last) - st.median(first)))
        use = rs[1:]
        rate = st.median([r["rate"] for r in use])
        print("  받은 샘플률(상태 줄 중앙값): %s, 요청과의 차이 %+.3f %%" % (mmm([r["rate"] for r in use], 0), 100.0 * (rate / fs - 1)))
        for label, key in ((u"늦음 중앙값 ms", "late_median_ms"), (u"늦음 95번째 ms", "late_p95_ms"), (u"늦음 최댓값 ms", "late_max_ms"),
                           (u"초당 그린 횟수 중앙값", "fps_median"), (u"초당 그린 횟수 가장 낮은 1초", "fps_min"), (u"메모리 최댓값 MiB", "max_rss_mb")):
            print("  %s: %s" % (label, mmm([r["s"].get(key) for r in use])))
        print("  표시기 CPU %%: %s / 네 코어 합 %%: %s / 온도 최댓값(tegrastats) °C: %s" % (
            mmm([r["cpu"] for r in use], 1), mmm([r["sys_cpu"] for r in use], 0), mmm([r["temp"] for r in use], 1)))
        print("  available 최솟값(앞뒤, 4번) %d MB, 스왑 들어옴·나감 %s, 스왑 사용 %s" % (
            min(min(r["avail"]) for r in rs), [r["swapped"] for r in rs], [r["swap_used"] for r in rs]))
        print("  톤: %s" % sorted(set(json.dumps(r["s"].get("tones"), sort_keys=True) for r in use)))
        print("  화면 보호기: %s" % sorted(set(x for r in rs for x in r["saver"])))
        sv = servers.get(fs, [])
        print("  서버(4번): 밀린 양 최댓값 MB %s, 64 MiB 넘음 %s, 보낸 샘플률 %s" % (
            [round(x["max_backlog_bytes"] / 1e6, 2) for x in sv], [x["ring_would_overflow"] for x in sv], [x["samples_per_s"] for x in sv]))


def interp(xs, ys, x):
    if x <= xs[0]:
        i = 0
    elif x >= xs[-1]:
        i = len(xs) - 2
    else:
        i = max(j for j in range(len(xs) - 1) if xs[j] <= x)
    return ys[i] + (ys[i + 1] - ys[i]) * (x - xs[i]) / (xs[i + 1] - xs[i])


def l3(run):
    base = os.path.join(run, "jetson")
    for name in sorted(n for n in os.listdir(base) if n.startswith("l3") and os.path.isdir(os.path.join(base, n))):
        r = one(run, name)
        s = r["s"]
        print("== L3 %s %s ~ %s exit=%s stderr=%dB" % (name, r["started"][11:19], r["finished"][11:19], r["exit"], r["stderr"]))
        print("  받은 샘플 %s (DATA %s), 오류(손실,순서,미확인,형식,연결)=%s 접속=%s 끝=%s" % (
            s.get("samples_per_ch"), s.get("data_msgs"), errors(s), s.get("connects"), s.get("final_state")))
        print("  늦음(DATA마다, 보정 없음) 중앙값/95번째/최댓값 %s/%s/%s ms, 상태 줄의 최댓값 %.1f ms, 받은 샘플률(상태 줄 중앙값) %.0f" % (
            s.get("late_median_ms"), s.get("late_p95_ms"), s.get("late_max_ms"), max(v for _, v in r["lates"]), r["rate"]))
        print("  초당 그린 횟수 중앙값/5번째/가장 낮은 1초 %s/%s/%s, 그린 화면 %s장" % (s.get("fps_median"), s.get("fps_p5"), s.get("fps_min"), s.get("frames")))
        print("  표시기 CPU %.1f %%, 네 코어 합 %s %%, 메모리 최댓값 %s MiB, available %d → %d MB, 스왑 들어옴·나감 %s, 스왑 사용 %s, 온도 최댓값 %.1f °C" % (
            r["cpu"], r["sys_cpu"], s.get("max_rss_mb"), r["avail"][0], r["avail"][1], r["swapped"], r["swap_used"], r["temp"]))
        sv = fw_totals(os.path.join(run, "pc", name + "-fw.log"))
        print("  서버: 밀린 양 최댓값 MB %s, 64 MiB 넘음 %s, 보낸 샘플 %s, %s초" % (
            [round(x["max_backlog_bytes"] / 1e6, 2) for x in sv], [x["ring_would_overflow"] for x in sv],
            [x["samples_per_channel"] for x in sv], [x["elapsed_s"] for x in sv]))
        cl = [json.loads(line[10:]) for line in read(os.path.join(run, "pc", name + "-clock.txt")).splitlines() if line.startswith("CLOCKPAIR ")]
        xs = [c["pc_time_s"] for c in cl]
        ys = [1000.0 * c["mono_minus_perf_s"] for c in cl]
        print("  시계(젯슨 monotonic − PC perf_counter) 읽기 %d개, 처음부터의 변화 ms: %s" % (len(cl), [round(y - ys[0], 1) for y in ys]))
        print("  시계(젯슨 time − PC time) 처음부터의 변화 ms: %s" % [round(1000.0 * (c["time_minus_time_s"] - cl[0]["time_minus_time_s"]), 1) for c in cl])
        lates = [(t - cl[0]["time_minus_time_s"], v) for t, v in r["lates"]]
        t0 = lates[0][0]
        print("  첫 상태 줄은 첫 시계 읽기보다 %.1f초 뒤, 마지막 상태 줄은 마지막 시계 읽기보다 %.1f초 앞" % (t0 - xs[0], xs[-1] - lates[-1][0]))
        raw, cor = {}, {}
        for t, v in lates:
            k = int((t - t0) // 60)
            raw.setdefault(k, []).append(v)
            cor.setdefault(k, []).append(v - (interp(xs, ys, t) - interp(xs, ys, t0)))
        ks = sorted(k for k in raw if len(raw[k]) >= 30)
        print("  분: %s" % ks)
        print("  늦음 최대의 분별 중앙값(보정 없음): %s" % [round(st.median(raw[k]), 1) for k in ks])
        print("  늦음 최대의 분별 최댓값(보정 없음): %s" % [round(max(raw[k]), 1) for k in ks])
        print("  늦음 최대의 분별 중앙값(줄마다 시계 보정): %s" % [round(st.median(cor[k]), 1) for k in ks])
        d_raw = st.median(raw[ks[-1]]) - st.median(raw[ks[0]])
        print("  마지막 분 − 첫 분: 보정 없음 %+.1f ms / 기록 전체의 시계 변화(%+.1f ms)를 뺌 %+.1f ms / 줄마다 보정 %+.1f ms (두 분의 가운데 사이 시계 변화 %+.1f ms)" % (
            d_raw, ys[-1] - ys[0], d_raw - (ys[-1] - ys[0]), st.median(cor[ks[-1]]) - st.median(cor[ks[0]]),
            interp(xs, ys, t0 + 60 * ks[-1] + 30) - interp(xs, ys, t0 + 60 * ks[0] + 30)))


def main():
    run = sys.argv[1]
    l1(run)
    l2(run)
    l3(run)


if __name__ == "__main__":
    main()
