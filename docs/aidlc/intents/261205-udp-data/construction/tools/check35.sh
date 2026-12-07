#!/bin/bash
# 261205-udp-data 3.5 실제 연결 확인(젯슨 쪽). 시험 도구다(제품 코드 아님, 3.5 질문 Q5, Q6 A).
# 커밋한 판을 RUN/src에 따로 풀어 쓴다. ~/jetson-study/sw는 건드리지 않는다(질문 Q1 A, 바꾸는 것은 4.1).
# PC의 SG(SgApp)가 SG_HOST:SG_PORT(기본 192.168.55.100:5000)에서 기다리는 동안 단계마다 한 번씩 실행한다.
# 단계 사이에 PC에서 SG의 "UDP 허용"을 바꾼다(연결이 없을 때만 바뀜). 순서는 같은 폴더의 README.md.
#
#   check35.sh <RUN 폴더> warm  켬: 준비 회차, 판정에 쓰지 않음. 표시기 --transport udp 5초(창 없음). 새 PC의 방화벽 확인 창과
#                               새로 띄운 SgApp의 첫 UDP 스트림(건너뛴 적 있음)을 판정하는 단계 전에 겪게 한다
#   check35.sh <RUN 폴더> off   "UDP 허용" 끔: probe_sg.py --udp off(T1), 표시기 --transport udp 20초(창 없음, -38 뒤 TCP)
#   check35.sh <RUN 폴더> on    켬: probe_sg.py --udp on(T2, T3, T7, T8, UDP 허용을 켠 SG의 TCP 모드)
#   check35.sh <RUN 폴더> t4    켬: 표시기 창을 켠 채(기본 그래프) UDP 1 MS/s 1채널 60초(T4에 해당, 질문 Q2 A). 끝날 때 창을 갈무리(FR-22)
#   check35.sh <RUN 폴더> tcp   켬: 표시기 창을 켠 채 TCP 1 MS/s 1채널 30초(FR-11, FR-23). 끝날 때 창을 갈무리
#
# 결과: RUN/<이름>.log(표시기 요약 또는 도구 출력), .err, .exit, .started, .finished, UDP 커널 셈(.snmp-before/after), free, 온도.
set -u
RUN=${1:?RUN 폴더}
STEP=${2:?단계(warm, off, on, t4, tcp)}
SG_HOST=${SG_HOST:-192.168.55.100}
SG_PORT=${SG_PORT:-5000}
SRC=$RUN/src
TOOLS=$SRC/docs/aidlc/intents/261205-udp-data/construction/tools
export IQVIEWER_VENDOR=${IQVIEWER_VENDOR:-$HOME/jetson-study/vendor/python3-pyqtgraph/usr/lib/python3/dist-packages}
export PYTHONIOENCODING=utf-8
cd "$SRC" || exit 2
if [ ! -f "$RUN/system.txt" ]; then
    { uname -a; head -n1 /etc/nv_tegra_release; } > "$RUN/system.txt"
    python3 --version > "$RUN/python.txt" 2>&1
    python3 -c "import numpy; print(numpy.__version__)" > "$RUN/numpy.txt" 2>&1
    nvpmodel -q > "$RUN/nvpmodel.txt" 2>&1
    cat /proc/sys/net/core/rmem_max > "$RUN/rmem_max.txt"
fi

viewer() {  # <이름> <초> <tcp|udp> [gui]
    local name=$1 dur=$2 tr=$3 gui=${4:-}
    grep '^Udp:' /proc/net/snmp > "$RUN/$name.snmp-before"
    free -m > "$RUN/$name.free-before"
    date -Is > "$RUN/$name.started"
    if [ -n "$gui" ]; then
        DISPLAY=:0 xscreensaver-command -deactivate > "$RUN/$name.saver" 2>&1
        sh sw/jetson/iq-viewer/run_viewer.sh --host "$SG_HOST" --port "$SG_PORT" --fs 1000000 --ch-mask 1 \
            --transport "$tr" --start --duration "$dur" --screenshot "$RUN/$name.png" > "$RUN/$name.log" 2> "$RUN/$name.err"
    else
        (cd sw/jetson/iq-viewer && python3 -m iqviewer --host "$SG_HOST" --port "$SG_PORT" --fs 1000000 --ch-mask 1 \
            --transport "$tr" --no-gui --duration "$dur") > "$RUN/$name.log" 2> "$RUN/$name.err"
    fi
    echo $? > "$RUN/$name.exit"
    date -Is > "$RUN/$name.finished"
    free -m > "$RUN/$name.free-after"
    grep '^Udp:' /proc/net/snmp > "$RUN/$name.snmp-after"
    cat /sys/devices/virtual/thermal/thermal_zone*/temp 2>/dev/null | tr '\n' ' ' > "$RUN/$name.temp"
}

probe() {  # <on|off>
    date -Is > "$RUN/probe-$1.started"
    python3 "$TOOLS/probe_sg.py" --sdrp sw/shared/sdrp --host "$SG_HOST" --port "$SG_PORT" --udp "$1" \
        --json "$RUN/probe-$1.json" > "$RUN/probe-$1.log" 2>&1
    echo $? > "$RUN/probe-$1.exit"
    date -Is > "$RUN/probe-$1.finished"
    tail -n 1 "$RUN/probe-$1.log"
}

case "$STEP" in
    warm) viewer warm 5 udp ;;
    off) probe off; viewer t1-viewer 20 udp ;;
    on) probe on ;;
    t4) viewer t4 60 udp gui ;;
    tcp) viewer tcp 30 tcp gui ;;
    *) echo "모르는 단계: $STEP" >&2; exit 2 ;;
esac
for f in "$RUN"/*.exit; do printf '%s=%s ' "$(basename "$f" .exit)" "$(cat "$f")"; done
echo
