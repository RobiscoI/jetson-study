#!/bin/bash
# 261205-udp-data 4.2에서 쓰는 도구(제품 코드 아님). NFR-04(젯슨): 표시기를 창을 켠 채 돌리다가 정한 때에 잠시 멈췄다 푼다(SIGSTOP -> SIGCONT).
# PC의 SgApp(데스크톱 MATLAB, UDP 허용 켬)이 192.168.55.100:5000에서 기다리는 동안 실행한다.
# 사용: nfr04.sh <RUN 폴더> <이름> <fs_hz> <ch_mask> <tcp|udp> [전체 초=50] [시작 뒤 멈추는 때=20] [멈춤 초=5]
# 신호를 보낸 시각(젯슨 시계, 보내기 직전과 직후)을 <이름>.sig에 남긴다. 그 밖의 기록은 jrun.sh와 같다.
set -u
RUN=${1:?RUN 폴더}; NAME=${2:?이름}; FS=${3:?fs_hz}; CH=${4:?ch_mask}; TR=${5:?tcp|udp}
DUR=${6:-50}; AT=${7:-20}; HOLD=${8:-5}
J=${J:-$(dirname "$0")/jrun.sh}
export DISPLAY=:0
cat /proc/sys/net/core/rmem_max > "$RUN/$NAME.rmem_max"
bash "$J" "$RUN" "$NAME" "$DUR" "$FS" "$CH" "$TR" gui &
JP=$!
sleep "$AT"
pid=$(pgrep -f "python3 -m iqviewer" | head -n1)
if [ -z "$pid" ]; then
    echo "표시기 프로세스 없음 $(date -Is)" > "$RUN/$NAME.sig"
else
    {
        echo "pid $pid"
        a=$(date +%s.%N); kill -STOP "$pid"; b=$(date +%s.%N)
        echo "stop $a $b $(date -Is)"
        sleep "$HOLD"
        a=$(date +%s.%N); kill -CONT "$pid"; b=$(date +%s.%N)
        echo "cont $a $b $(date -Is)"
    } > "$RUN/$NAME.sig"
fi
wait "$JP"
