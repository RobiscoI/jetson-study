#!/bin/bash
# 261205-udp-data 4.2에서 쓰는 도구(제품 코드 아님). NFR-09(젯슨): 표시기를 창을 켠 채 돌리면서 nfr09_watch.py로
# UDP 셈과 USB 네트워크 장치의 상태를 0.05초마다 남긴다. 도는 동안 사용자가 USB 케이블을 뽑거나 nfr09-block.sh를 실행한다.
# 케이블이 뽑혀 SSH가 끊겨도 계속 돌게, PC에서는 setsid nohup으로 떼어 부른다(pc/nfr09-pc.sh).
# 사용: nfr09.sh <RUN 폴더> <이름> <초> <fs_hz> <ch_mask> <tcp|udp>
# 끝나면 <이름>.done을 만든다. 그 밖의 기록은 jrun.sh와 같다.
set -u
RUN=${1:?RUN 폴더}; NAME=${2:?이름}; DUR=${3:?초}; FS=${4:?fs_hz}; CH=${5:?ch_mask}; TR=${6:?tcp|udp}
T=$(cd "$(dirname "$0")" && pwd)
export DISPLAY=:0
cat /proc/sys/net/core/rmem_max > "$RUN/$NAME.rmem_max"
free -m > "$RUN/$NAME.free-before"
{ date -Is; xscreensaver-command -deactivate; } > "$RUN/$NAME.saver" 2>&1
python3 "$T/nfr09_watch.py" "$RUN/$NAME.watch" $((DUR + 15)) > "$RUN/$NAME.watch.err" 2>&1 &
W=$!
bash "$T/jrun.sh" "$RUN" "$NAME" "$DUR" "$FS" "$CH" "$TR" gui
wait "$W"
free -m > "$RUN/$NAME.free-after"
date -Is > "$RUN/$NAME.done"
