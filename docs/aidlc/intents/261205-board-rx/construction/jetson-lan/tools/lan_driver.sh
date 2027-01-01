#!/bin/bash
# jetson-lan "나"(유선) 실행. PC(Git Bash), 저장소 최상위에서:
#   HOST=<PC의 유선 주소> bash docs/aidlc/intents/261205-board-rx/construction/jetson-lan/tools/lan_driver.sh <단계…>
#   J=<SSH 대상 이름>(기본 jetson), RUN=<결과 폴더 번호>(기본 run-101)를 환경 변수로 바꿀 수 있다.
#   먼저 output/$RUN/pc/ 폴더를 만들고, 젯슨의 ~/jetson-study/output/$RUN/ 에 이 폴더의 젯슨 쪽 스크립트를 옮겨 둔다(README).
#   2026-12-23에 output/run-101/pc/driver.sh로 만든 것의 사본. 주소와 폴더를 환경 변수로 받게만 바꿨다. 2026-12-24에 이 스크립트로 유선 측정을 했다(header l1, 이어서 l2 l3 fetch).
#   header  환경 기록        l1  최대 처리량(--no-pace, 10초 6번)     l2  표시기 1·2.56·5·10 MS/s 60초 4번씩
#   l2n     밀리거나 끊긴 단계만 창 없이 60초 1번(L2N_FS=샘플률, 기본 10000000). l2 결과를 보고 부른다
#   l3      10분 창 3번(L3, D4. 질문 Q1 B의 "세 번 이상")과 창 없이 1번(D5). D1–D3을 함께 씀    fetch  결과 가져오기
#           L3_RUNS="이름:gui|nogui …"로 실행 목록을 바꿀 수 있다(기본 "l3-1:gui l3-2:gui l3-3:gui l3n:nogui").
#           L3_SECS=<초>로 길이(기본 600)를, VOPT="<표시기 옵션>"으로 표시기 옵션을 바꿀 수 있다(2027-01-02에 더함. 준비 실행과 Orin 측정에 씀).
#   Jetson Orin Nano Super면 젯슨 쪽 env.sh, header.sh, measure.sh를 tools/orin/의 것으로 옮기고 header, l3, fetch만 쓴다.
#   l1은 시작 전에 젯슨 화면 보호기를 깨운다(2026-12-24 밤 첫 유선 측정 뒤에 더함. 그 측정의 L1은 깨우지 않고 쟀다).
# 명령(SSH)은 USB 네트워크로, IQ는 유선(HOST)으로 간다.
set -u
HOST=${HOST:?HOST에 젯슨이 접속할 PC의 주소를 준다}; J=${J:-jetson}; RUN=${RUN:-run-101}; JR=jetson-study/output/$RUN
R=output/$RUN; P=$R/pc; HERE=$(dirname "$0")
TOOLS=docs/aidlc/intents/261205-board-rx/construction/jetson-lan/tools
VOPT=${VOPT:---fs 2560000 --bw 2000000 --graphs spectrum,waterfall}; L3_SECS=${L3_SECS:-600}
SSH="ssh -o BatchMode=yes -o ServerAliveInterval=30"
log() { echo "$(date -Is) $*" | tee -a "$P/driver.log"; }
FW=
server() { python -u sw/shared/sdrp/fw_board.py --bind $HOST --port 5000 "${@:2}" > "$P/$1-fw.log" 2>&1 & FW=$!; sleep 2; }
stop_server() { local w; w=$(cat /proc/$FW/winpid 2>/dev/null); [ -n "$w" ] && taskkill //PID "$w" //F >> "$P/driver.log" 2>&1; wait $FW 2>/dev/null; FW=; }
jet() { $SSH $J "cd $JR && $1" 2>/dev/null | tee -a "$P/driver.log"; }
mon_start() { rm -f "$P/pcmon.stop"; powershell -NoProfile -ExecutionPolicy Bypass -File "$(cygpath -w "$HERE/pcmon.ps1")" -Out "$(cygpath -w "$P/cpu.txt")" -Stop "$(cygpath -w "$P/pcmon.stop")" & PM=$!; }
mon_stop() { touch "$P/pcmon.stop"; wait $PM; }
long_run() {  # 이름, gui|nogui
    local name=$1 mode=$2 t0 CP
    log "== $name 시작"
    server "$name" --once --backlog-log 1
    python "$TOOLS/clock_pair.py" --target $J --duration $((L3_SECS + 40)) --every 60 > "$P/$name-clock.txt" 2>&1 & CP=$!
    sleep 8; t0=$(date +%s)
    jet "timedatectl > $name-timedatectl-before.txt 2>&1; nohup bash recvq.sh $((L3_SECS + 15)) $HOST > $name-recvq.tsv 2>&1 < /dev/null & bash measure.sh $name $L3_SECS $mode $HOST $VOPT"
    $SSH $J "cd $JR && timedatectl > $name-timedatectl-after.txt 2>&1; journalctl -u systemd-timesyncd --since \"\$(date -d @$((t0-60)) '+%F %T')\" --no-pager > $name-timesyncd.txt 2>&1" 2>/dev/null
    wait $CP; log "$name clock_pair exit $?"; wait $FW; log "$name fw_board exit $?"; sleep 10
}
log "driver 시작: $* (커밋 $(git rev-parse --short HEAD))"
mon_start
for step in "$@"; do case $step in
  header) jet "bash header.sh $HOST; ethtool eth0 2>/dev/null | grep -E 'Speed|Duplex|Link' | tee ethtool.txt; ip route get $HOST | head -1 > route.txt; ping -c 5 -i 0.2 $HOST | tail -2 | tee ping.txt";;
  l1) server l1 --no-pace; jet "DISPLAY=:0 xscreensaver-command -time > screensaver-l1-before.txt 2>&1; DISPLAY=:0 xscreensaver-command -deactivate > /dev/null 2>&1; sleep 2; DISPLAY=:0 xscreensaver-command -time > screensaver-l1-start.txt 2>&1; for i in 0 1 2 3 4 5; do bash rx.sh l1-rx-\$i 10 $HOST --fs 2560000 --quiet; sleep 2; done"; stop_server;;
  l2) server l2-icd --limits icd; jet "bash seq_u2.sh $HOST 60 1000000"; stop_server
      server l2-fw; jet "bash seq_u2.sh $HOST 60 2560000 5000000 10000000"; stop_server;;
  l2n) server l2n-fw; jet "bash measure.sh l2n-${L2N_FS:-10000000} 60 nogui $HOST --fs ${L2N_FS:-10000000} --bw 2000000"; stop_server;;
  l3) for r in ${L3_RUNS:-l3-1:gui l3-2:gui l3-3:gui l3n:nogui}; do long_run "${r%%:*}" "${r##*:}"; done;;
  fetch) mkdir -p "$R/jetson" && $SSH $J "cd $JR && tar -cf - --exclude=./d --exclude=./src ." 2>/dev/null | tar -xf - -C "$R/jetson" && log "결과 가져옴";;
esac; done
mon_stop
log "driver 끝: $*"
