#!/bin/bash
# 261205-udp-data 4.2에서 쓸 도구(제품 코드 아님, 3.5 질문 Q6 A). NFR-01·NFR-02·NFR-11(젯슨): 1 MS/s 1채널 UDP 1800초, 표시기 창을 켠 채(기본 그래프).
# PC의 SgApp(데스크톱 MATLAB, UDP 허용 켬)이 192.168.55.100:5000에서 기다리는 동안 실행한다.
# 10초마다 표시기 프로세스의 RSS·CPU와 free의 available을 남기고(mem.log), 60초마다 화면 보호기를 깨운다
# (xscreensaver-command -deactivate. 설정은 바꾸지 않음. 창을 켠 채라는 조건을 지키려는 것, 깨운 시각은 saver.log).
set -u
RUN=${1:?RUN 폴더}
DUR=${2:-1800}
J=${J:-$(dirname "$0")/jrun.sh}
export DISPLAY=:0
{ uname -a; head -n1 /etc/nv_tegra_release; } > "$RUN/system.txt"
python3 --version > "$RUN/python.txt" 2>&1
python3 -c "import numpy; print(numpy.__version__)" > "$RUN/numpy.txt" 2>&1
cat /proc/sys/net/core/rmem_max > "$RUN/rmem_max.txt"
nvpmodel -q > "$RUN/nvpmodel.txt" 2>&1
xscreensaver-command -time > "$RUN/saver-before.txt" 2>&1
date -Is > "$RUN/started.txt"
free -m > "$RUN/free-before.txt"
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
            { date -Is; xscreensaver-command -deactivate; } >> "$RUN/saver.log" 2>&1
        fi
        k=$((k + 1))
        sleep 10
    done
) > "$RUN/mem.log" 2>&1 &
SAMPLER=$!
bash "$J" "$RUN" nfr01 "$DUR" 1000000 1 udp gui
kill "$SAMPLER" 2>/dev/null
wait "$SAMPLER" 2>/dev/null
xscreensaver-command -time > "$RUN/saver-after.txt" 2>&1
free -m > "$RUN/free-after.txt"
cat /sys/devices/virtual/thermal/thermal_zone*/temp > "$RUN/temp.txt" 2>/dev/null
date -Is > "$RUN/finished.txt"
