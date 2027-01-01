#!/bin/bash
# 측정 한 번(Jetson Orin Nano Super): 적용한 판의 표시기를 secs초 돌리고 자원을 기록한다.
#   bash measure.sh <이름> <초> gui|nogui <PC 주소> [표시기 옵션...]
# ../measure.sh(Nano 2GB)와 남기는 파일의 이름이 같아 lan_stats.py와 dstats.py를 그대로 쓴다. 다른 것:
#   - 묶음의 iq-viewer 대신 적용한 판의 run_viewer.sh를 쓴다(묶음이 주는 --preset board --start를 여기서 준다).
#   - 화면은 VNC(:1)이고 xscreensaver가 없다. 600초 동안 입력이 없으면 화면이 꺼지므로 시작할 때와 그 뒤 2분마다
#     xset s reset으로 쉬는 시간만 되돌린다(설정은 바꾸지 않음). screensaver-*.txt에는 xset q의 화면 상태를 적는다.
#   - vnc.txt: VNC 뷰어가 붙어 있으면 화면을 보내는 일이 더해지므로 붙은 수를 10초마다 적는다.
set -u
. "$(dirname "$0")/env.sh"
name=$1; secs=$2; mode=$3; host=$4; shift 4
D=$RUN/$name; mkdir -p "$D"
temps() { for z in /sys/devices/virtual/thermal/thermal_zone*; do echo "$(cat "$z/type") $(cat "$z/temp" 2>/dev/null)"; done; }
saver() { printf 'xset q            %s\n' "$(xset q 2>&1 | grep -E 'Monitor is|timeout:' | tr -s ' ' | tr '\n' ';')"; }
if [ "$mode" = gui ]; then set -- --preset board --host "$host" --start --duration "$secs" --screenshot "$D/window.png" "$@"
else set -- --preset board --host "$host" --no-gui --duration "$secs" "$@"; fi
saver > "$D/screensaver-before.txt"
xset s reset; sleep 2
saver > "$D/screensaver-start.txt"
free -m > "$D/free-before.txt"; grep -E "^(pswpin|pswpout) " /proc/vmstat > "$D/vmstat-before.txt"; temps > "$D/temp-before.txt"
readlink "$REL/current" > "$D/release.txt"
echo "sh run_viewer.sh $*" | sed "s#$RUN#<결과 폴더>#g" > "$D/command.txt"
date -Is > "$D/started.txt"
tegrastats --interval 1000 > "$D/tegrastats.log" 2>&1 &
TS=$!
timeout $((secs + 40)) sh "$VIEWER/run_viewer.sh" "$@" > "$D/viewer.log" 2> "$D/viewer-stderr.log" &
V=$!
P=""
for i in $(seq 1 100); do P=$(pgrep -P $V | head -n1); [ -n "$P" ] && break; sleep 0.02; done
echo "$P" > "$D/pid.txt"
python3 "$RUN/procmon.py" "$P" 1.0 "$D/procmon.tsv" &
PM=$!
( while kill -0 $V 2>/dev/null; do xset s reset; sleep 120; done ) < /dev/null > /dev/null 2>&1 &
KA=$!
( while kill -0 $V 2>/dev/null; do echo "$(date +%T) $(ss -tn state established '( sport = :5901 )' | tail -n +2 | wc -l)"; sleep 10; done ) < /dev/null > "$D/vnc.txt" 2>/dev/null &
VN=$!
if [ "$secs" -ge 60 ]; then w=15; else w=5; fi
( sleep $w; top -bn1 -o %CPU | sed -n '1,14p' | cut -c1-100 | sed -E "s/^( *[0-9]+ )[^ ]+/\1user/" > "$D/top.txt" ) &
TP=$!
wait $V; echo $? > "$D/exit.txt"
saver > "$D/screensaver-after.txt"
kill $KA $VN 2>/dev/null; wait $PM $TP 2>/dev/null
kill $TS 2>/dev/null; wait $TS 2>/dev/null
free -m > "$D/free-after.txt"; grep -E "^(pswpin|pswpout) " /proc/vmstat > "$D/vmstat-after.txt"; temps > "$D/temp-after.txt"
date -Is > "$D/finished.txt"
echo "== $name exit $(cat "$D/exit.txt") $(cut -c19-60 "$D/screensaver-start.txt")"
grep "^SUMMARY" "$D/viewer.log" | python3 -c "
import json,sys
t=sys.stdin.read()
if t:
    s=json.loads(t[8:])
    print('  ', {k:s.get(k) for k in ('preset','fs_hz','data_msgs','lost_samples','order_errors','format_errors','link_errors','unverified_gaps','connects','fps_median','late_median_ms','late_p95_ms','late_max_ms','max_rss_mb','final_state')})
else:
    print('   SUMMARY 없음')"
