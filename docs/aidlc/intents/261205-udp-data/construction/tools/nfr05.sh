#!/bin/bash
# 261205-udp-data 4.2에서 쓰는 도구(제품 코드 아님). NFR-05(젯슨): 수신 스레드가 DATA 하나를 처리하는 시간을 한 조건에서 잰다.
# 표시기를 nfr05_probe.py로 감싸 창을 켠 채(기본 그래프) 돌린다. 그 밖의 기록은 nfr03.sh, jrun.sh와 같다.
# PC의 SgApp(데스크톱 MATLAB, UDP 허용 켬)이 192.168.55.100:5000에서 기다리는 동안 실행한다.
# 사용: nfr05.sh <RUN 폴더> <이름> <초> <fs_hz> <ch_mask> <tcp|udp>
# 처리 시간은 <이름>.proc.json과 <이름>.log의 PROC 줄에 남는다. 감싼 함수의 시간이 더해지므로 손실과 늦은 정도는 nfr03.sh의 회차에서 읽는다.
set -u
RUN=${1:?RUN 폴더}; NAME=${2:?이름}; DUR=${3:?초}; FS=${4:?fs_hz}; CH=${5:?ch_mask}; TR=${6:?tcp|udp}
TOOLS=$(cd "$(dirname "$0")" && pwd)
VIEWER=${VIEWER_DIR:-$HOME/jetson-study/sw/jetson/iq-viewer}
export DISPLAY=:0
export PYTHONIOENCODING=utf-8
# run_viewer.sh와 같은 위치의 pyqtgraph를 쓴다.
vendor=${IQVIEWER_VENDOR:-$VIEWER/../../../vendor/python3-pyqtgraph/usr/lib/python3/dist-packages}
if [ -d "$vendor/pyqtgraph" ]; then
    export PYTHONPATH=$vendor${PYTHONPATH:+:$PYTHONPATH}
fi
cd "$VIEWER" || exit 2
cat /proc/sys/net/core/rmem_max > "$RUN/$NAME.rmem_max"
free -m > "$RUN/$NAME.free-before"
(
    k=0
    while true; do
        now=$(date +%s.%N)
        pid=$(pgrep -f "python3 .*nfr05_probe[.]py" | head -n1)
        if [ -n "$pid" ]; then
            ps -o rss=,pcpu=,etimes= -p "$pid" | awk -v t="$now" -v p="$pid" '{print t, p, $1, $2, $3}' | tr '\n' ' '
        else
            printf '%s - - - - ' "$now"
        fi
        free -m | awk 'NR==2{print "avail", $7}'
        if [ $((k % 6)) -eq 0 ]; then
            { date -Is; xscreensaver-command -deactivate; } >> "$RUN/$NAME.saver" 2>&1
        fi
        k=$((k + 1))
        sleep 10
    done
) > "$RUN/$NAME.mem" 2>&1 &
SAMPLER=$!
grep '^Udp:' /proc/net/snmp > "$RUN/$NAME.snmp-before"
date -Is > "$RUN/$NAME.started"
python3 "$TOOLS/nfr05_probe.py" "$RUN/$NAME.proc.json" --host 192.168.55.100 --port 5000 --fs "$FS" --ch-mask "$CH" \
    --transport "$TR" --start --duration "$DUR" --screenshot "$RUN/$NAME.png" > "$RUN/$NAME.log" 2> "$RUN/$NAME.err"
echo $? > "$RUN/$NAME.exit"
date -Is > "$RUN/$NAME.finished"
grep '^Udp:' /proc/net/snmp > "$RUN/$NAME.snmp-after"
cat /sys/devices/virtual/thermal/thermal_zone*/temp 2>/dev/null | tr '\n' ' ' > "$RUN/$NAME.temp"
kill "$SAMPLER" 2>/dev/null
wait "$SAMPLER" 2>/dev/null
free -m > "$RUN/$NAME.free-after"
