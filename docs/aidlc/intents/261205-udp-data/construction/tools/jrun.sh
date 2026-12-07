#!/bin/bash
# 261205-udp-data 4.2에서 쓸 도구(제품 코드 아님, 3.5 질문 Q6 A. sg-udp 3.4 G1-G3의 run-069 jrun.sh에 VIEWER_DIR만 더함).
# 젯슨에서 표시기를 한 번 돌리고 UDP 커널 셈(/proc/net/snmp)을 앞뒤로 남긴다.
# 사용: jrun.sh <RUN 폴더> <이름> <초> <fs_hz> <ch_mask> <transport> [gui]
# 표시기 위치는 VIEWER_DIR(기본 ~/jetson-study/sw/jetson/iq-viewer, 4.1에서 적용한 판).
set -u
RUN=$1; NAME=$2; DUR=$3; FS=$4; CH=$5; TR=$6; GUI=${7:-}
cd "${VIEWER_DIR:-$HOME/jetson-study/sw/jetson/iq-viewer}" || exit 2
export PYTHONIOENCODING=utf-8
grep '^Udp:' /proc/net/snmp > "$RUN/$NAME.snmp-before"
date -Is > "$RUN/$NAME.started"
if [ -n "$GUI" ]; then
    sh run_viewer.sh --host 192.168.55.100 --port 5000 --fs "$FS" --ch-mask "$CH" --transport "$TR" \
        --start --duration "$DUR" --screenshot "$RUN/$NAME.png" > "$RUN/$NAME.log" 2> "$RUN/$NAME.err"
else
    python3 -m iqviewer --host 192.168.55.100 --port 5000 --fs "$FS" --ch-mask "$CH" --transport "$TR" \
        --no-gui --duration "$DUR" > "$RUN/$NAME.log" 2> "$RUN/$NAME.err"
fi
echo $? > "$RUN/$NAME.exit"
date -Is > "$RUN/$NAME.finished"
grep '^Udp:' /proc/net/snmp > "$RUN/$NAME.snmp-after"
cat /sys/devices/virtual/thermal/thermal_zone*/temp 2>/dev/null | tr '\n' ' ' > "$RUN/$NAME.temp"
