# 261205-udp-data 4.2에서 쓸 도구(제품 코드 아님, 3.5 질문 Q6 A. sg-udp 3.4의 run-074, 075에서 쓴 것 그대로).
# PC와 젯슨의 시계 차이를 한 번 잰다(PC에서 실행).  python clock_offset.py <ssh 대상>
# 이미 열린 ssh 통로로 한 줄을 보내고 젯슨의 time.time()을 받는 일을 40번 한다. 왕복 시간이 가장 짧은 5번의
# (젯슨 시각 - PC가 보낸 시각과 받은 시각의 가운데)의 중앙값을 차이로 적는다.
import json, statistics, subprocess, sys, time
p = subprocess.Popen(["ssh", "-o", "BatchMode=yes", sys.argv[1],
                      "python3 -u -c 'import sys,time\nfor line in sys.stdin:\n    print(repr(time.time())); sys.stdout.flush()'"],
                     stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
rows = []
for i in range(45):
    t0 = time.time(); p.stdin.write(b"x\n"); p.stdin.flush()
    tj = float(p.stdout.readline()); t1 = time.time()
    if i >= 5:
        rows.append((t1 - t0, tj - (t0 + t1) / 2.0, (t0 + t1) / 2.0))
    time.sleep(0.02)
p.stdin.close(); p.wait()
best = sorted(rows)[:5]
print("CLOCK " + json.dumps({"pc_time": round(statistics.median(r[2] for r in best), 3), "offset_s": round(statistics.median(r[1] for r in best), 6),
      "offset_min": round(min(r[1] for r in best), 6), "offset_max": round(max(r[1] for r in best), 6),
      "rtt_ms_best5": [round(1000 * r[0], 2) for r in best], "rtt_ms_median_all": round(1000 * statistics.median(r[0] for r in rows), 2), "n": len(rows)}))
