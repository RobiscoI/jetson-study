#!/bin/bash
# 4.2 NFR-09(연결 감시 시간): PC 쪽 진행. 저장소 최상위에서 부른다. 한 번은 두 걸음이다.
#   nfr09-pc.sh start  <run-NNN> <이름> [초=180] [fs_hz=1000000] [ch_mask=1]
#     젯슨 상태 읽기 -> MATLAB(SG)을 새로 띄움(명령 창 로그를 남김) -> 시계 차이 -> PC 송신 감시(netwatch.ps1)를 떼어 띄움
#     -> 젯슨에서 표시기와 감시(nfr09.sh)를 떼어 띄움(UDP, 창 켬). 여기서 돌아온다.
#     그 뒤 사용자가 USB 케이블을 뽑았다 꽂거나, 젯슨에서 nfr09-block.sh를 관리자 권한으로 실행한다.
#   nfr09-pc.sh finish <run-NNN> <이름>
#     젯슨의 회차가 끝나기를 기다림 -> 시계 차이 -> SG 통계 -> 이 회차의 MATLAB만 끝냄 -> 젯슨 기록을 가져옴.
# 이미 떠 있던 다른 MATLAB은 건드리지 않는다(새로 뜬 프로세스 번호만 본다).
set -u
MODE=$1; R=$2; NAME=$3
S="$(cd "$(dirname "$0")" && pwd -W)"
REPO="$(pwd -W)"; OUT="$REPO/output/$R"
JR='~/jetson-study/output/'$R
T="$REPO/docs/aidlc/intents/261205-udp-data/construction/tools"
ps() { powershell -NoProfile -ExecutionPolicy Bypass -File "$@"; }
alive() { powershell -NoProfile -Command "@(Get-Process -Id $1 -ErrorAction SilentlyContinue).Count" | tr -d '\r'; }
mkdir -p "$OUT"
case "$MODE" in
start)
    DUR=${4:-180}; FS=${5:-1000000}; CH=${6:-1}
    B=$(ssh -o BatchMode=yes -o ConnectTimeout=5 jetson 'echo "eth0inet $(ip -4 addr show eth0 | grep -c inet) rmem_max $(cat /proc/sys/net/core/rmem_max) avail $(free -m | awk "NR==2{print \$7}") viewers $(pgrep -f "[p]ython3 -m iqviewer" | wc -l)"' 2>/dev/null)
    echo "$(date -Is) $NAME $B" | tee -a "$OUT/between.txt"
    case "$B" in "eth0inet 0 rmem_max 212992 "*" viewers 0") ;; *) echo "젯슨 상태가 예상과 다름: 멈춤"; exit 9;; esac
    rm -f "$OUT/sgcmd.txt"    # 앞 회차의 MATLAB이 먼저 꺼져 읽지 못한 명령이 남아 있으면 새 MATLAB이 그것을 실행한다
    ps "$S/start-sg.ps1" -Run "$R" -LogFile "$OUT/$NAME.matlab.log" > "$OUT/$NAME.matlab-start.txt" || { echo "SG 준비 실패"; cat "$OUT/$NAME.matlab-start.txt"; exit 3; }
    cat "$OUT/$NAME.matlab-start.txt"
    ps "$S/rxprocs.ps1" -Out "$OUT/$NAME.rx-procs.txt" -Label before
    python "$T/clock_offset.py" jetson > "$OUT/$NAME.clock-before.txt" 2>&1
    powershell -NoProfile -Command "Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','\"$S/netwatch.ps1\"','-Out','\"$OUT/$NAME.netwatch.txt\"','-Seconds',$((DUR + 40))"
    powershell -NoProfile -Command "Start-Process powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','\"$S/pccpu.ps1\"','-Out','\"$OUT/$NAME.pc-cpu.txt\"','-N',$((DUR + 30))"
    sleep 2
    ssh -o BatchMode=yes jetson "touch $JR/$NAME.block; setsid nohup bash $JR/tools/nfr09.sh $JR $NAME $DUR $FS $CH udp > /dev/null 2>&1 < /dev/null &"
    echo "$(date -Is) 젯슨 표시기 시작을 부름 ($NAME, ${DUR}초)" | tee -a "$OUT/progress.txt"
    ;;
finish)
    for i in $(seq 1 150); do
        ssh -o BatchMode=yes -o ConnectTimeout=5 jetson "test -e $JR/$NAME.done" 2>/dev/null && break
        sleep 2
    done
    ssh -o BatchMode=yes -o ConnectTimeout=5 jetson "test -e $JR/$NAME.done" 2>/dev/null || { echo "젯슨 회차가 끝나지 않았거나 접속이 안 됨"; exit 4; }
    python "$T/clock_offset.py" jetson > "$OUT/$NAME.clock-after.txt" 2>&1
    ps "$S/rxprocs.ps1" -Out "$OUT/$NAME.rx-procs.txt" -Label after
    PIDS=$(grep '^pids' "$OUT/$NAME.matlab-start.txt" | tr -d '\r' | cut -d' ' -f2-)
    rm -f "$OUT/sg-$NAME.json"
    printf 'snapshot ../../../output/%s/sg-%s' "$R" "$NAME" > "$OUT/sgcmd.txt"
    for i in $(seq 1 20); do [ -e "$OUT/sg-$NAME.json" ] && break; sleep 1; done
    sleep 1
    printf 'quit' > "$OUT/sgcmd.txt"
    for p in $PIDS; do
        for i in $(seq 1 40); do [ "$(alive "$p")" = "0" ] && break; sleep 1; done
        echo "MATLAB $p 남음: $(alive "$p")"
    done
    rm -f "$OUT/sgcmd.txt"
    ssh -o BatchMode=yes jetson "cd $JR && tar -cf - $NAME.*" 2>/dev/null | tar -xf - -C "$OUT/"
    echo "$(date -Is) $NAME 끝" | tee -a "$OUT/progress.txt"
    ls "$OUT" | grep "^$NAME\.\|^sg-$NAME"
    ;;
*) echo "start 또는 finish"; exit 2;;
esac
