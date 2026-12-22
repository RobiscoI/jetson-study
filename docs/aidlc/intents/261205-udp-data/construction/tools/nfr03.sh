#!/bin/bash
# 261205-udp-data 4.2에서 쓰는 도구(제품 코드 아님). NFR-03·05·06(젯슨): 한 조건을 표시기 창을 켠 채(기본 그래프) 한 번 잰다.
# nfr01.sh에서 조건(샘플률, 채널, 전송 방식, 시간)을 인자로 받게 한 것이고, 기록 파일 이름에 <이름>을 앞에 붙인다.
# PC의 SgApp(데스크톱 MATLAB, UDP 허용 켬)이 192.168.55.100:5000에서 기다리는 동안 실행한다.
# 사용: nfr03.sh <RUN 폴더> <이름> <초> <fs_hz> <ch_mask> <tcp|udp>
# 10초마다 표시기 프로세스의 RSS·CPU와 free의 available을 남기고(<이름>.mem), 60초마다 화면 보호기를 깨운다(<이름>.saver).
set -u
RUN=${1:?RUN 폴더}; NAME=${2:?이름}; DUR=${3:?초}; FS=${4:?fs_hz}; CH=${5:?ch_mask}; TR=${6:?tcp|udp}
J=${J:-$(dirname "$0")/jrun.sh}
export DISPLAY=:0
cat /proc/sys/net/core/rmem_max > "$RUN/$NAME.rmem_max"
free -m > "$RUN/$NAME.free-before"
(
    k=0
    while true; do
        now=$(date +%s.%N)
        pid=$(pgrep -f "python3 -m iqviewer" | head -n1)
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
bash "$J" "$RUN" "$NAME" "$DUR" "$FS" "$CH" "$TR" gui
kill "$SAMPLER" 2>/dev/null
wait "$SAMPLER" 2>/dev/null
free -m > "$RUN/$NAME.free-after"
