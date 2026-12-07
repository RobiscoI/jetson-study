#!/bin/bash
# 측정 한 번: 묶음의 표시기를 secs초 돌리고 자원을 기록한다.
#   bash measure.sh <이름> <초> gui|nogui <PC 주소> [표시기 옵션...]
# gui: <묶음>/iq-viewer <주소> --duration <초> --screenshot …,  nogui: … --no-gui --duration <초>
# 시작 전에 화면 보호기를 깨운다(xscreensaver-command -deactivate. 설정은 바꾸지 않음).
# 기록: 앞뒤의 free -m, 스왑 입출력(/proc/vmstat), 온도, 화면 보호기 상태, tegrastats(1초), procmon.tsv(표시기의 CPU 시간과
# RSS, 1초), top 한 번(시작 15초 뒤. 60초 미만 실행은 5초 뒤), viewer.log(1초 상태 줄과 SUMMARY), window.png(gui)
set -u
. "$(dirname "$0")/env.sh"
name=$1; secs=$2; mode=$3; host=$4; shift 4
D=$RUN/$name; mkdir -p "$D"
temps() { for z in /sys/devices/virtual/thermal/thermal_zone*; do echo "$(cat "$z/type") $(cat "$z/temp")"; done; }
if [ "$mode" = gui ]; then set -- "$host" --duration "$secs" --screenshot "$D/window.png" "$@"
else set -- "$host" --no-gui --duration "$secs" "$@"; fi
xscreensaver-command -time > "$D/screensaver-before.txt" 2>&1
xscreensaver-command -deactivate > "$D/screensaver-deactivate.txt" 2>&1
sleep 2
xscreensaver-command -time > "$D/screensaver-start.txt" 2>&1
free -m > "$D/free-before.txt"; grep -E "^(pswpin|pswpout) " /proc/vmstat > "$D/vmstat-before.txt"; temps > "$D/temp-before.txt"
echo "<묶음>/iq-viewer $*" | sed "s#$RUN#<결과 폴더>#g" > "$D/command.txt"
date -Is > "$D/started.txt"
tegrastats --interval 1000 > "$D/tegrastats.log" 2>&1 &
TS=$!
timeout $((secs + 40)) "$BUNDLE/iq-viewer" "$@" > "$D/viewer.log" 2> "$D/viewer-stderr.log" &
V=$!
P=""
for i in $(seq 1 100); do P=$(pgrep -P $V | head -n1); [ -n "$P" ] && break; sleep 0.02; done
echo "$P" > "$D/pid.txt"
python3 "$RUN/procmon.py" "$P" 1.0 "$D/procmon.tsv" &
PM=$!
if [ "$secs" -ge 60 ]; then w=15; else w=5; fi
( sleep $w; top -bn1 -o %CPU | sed -n '1,14p' | cut -c1-100 | sed -E "s/^( *[0-9]+ )[^ ]+/\1user/" > "$D/top.txt" ) &
wait $V; echo $? > "$D/exit.txt"
wait $PM 2>/dev/null
kill $TS 2>/dev/null; wait $TS 2>/dev/null
wait
free -m > "$D/free-after.txt"; grep -E "^(pswpin|pswpout) " /proc/vmstat > "$D/vmstat-after.txt"; temps > "$D/temp-after.txt"
xscreensaver-command -time > "$D/screensaver-after.txt" 2>&1
date -Is > "$D/finished.txt"
echo "== $name exit $(cat "$D/exit.txt") $(cat "$D/screensaver-start.txt" | cut -c18-60)"
grep "^SUMMARY" "$D/viewer.log" | python3 -c "
import json,sys
t=sys.stdin.read()
if t:
    s=json.loads(t[8:])
    print('  ', {k:s.get(k) for k in ('fs_hz','data_msgs','lost_samples','order_errors','format_errors','link_errors','unverified_gaps','connects','fps_median','late_median_ms','late_p95_ms','late_max_ms','max_rss_mb','avg_samples_per_s','final_state')})
else:
    print('   SUMMARY 없음')"
