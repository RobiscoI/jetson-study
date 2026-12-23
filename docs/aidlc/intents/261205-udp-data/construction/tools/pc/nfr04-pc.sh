#!/bin/bash
# 4.2 NFR-04(멈춤 시험): PC 쪽 진행. 저장소 최상위에서 부른다.
# 사용: nfr03-pc.sh <run-NNN> <초> <이름:fs:ch:tr> ...
# 회차마다: 젯슨 상태 읽기 -> MATLAB 새로 띄움 -> 시계 차이 -> 준비 실행 5초(창 없이) -> 본 회차(창 켬) -> SG 통계 -> MATLAB 끝냄.
# 젯슨 eth0에 IPv4 주소가 생겼거나 stop 파일이 있으면 다음 회차를 시작하지 않고 끝낸다(종료 9, 8).
set -u
R=$1; DUR=$2; shift 2
S="$(cd "$(dirname "$0")" && pwd -W)"
REPO="$(pwd -W)"; OUT="$REPO/output/$R"
JR='~/jetson-study/output/'$R
T="$REPO/docs/aidlc/intents/261205-udp-data/construction/tools"
ps() { powershell -NoProfile -ExecutionPolicy Bypass -File "$@"; }
nmatlab() { powershell -NoProfile -Command "@(Get-Process MATLAB -ErrorAction SilentlyContinue).Count" | tr -d '\r'; }
mkdir -p "$OUT"
for spec in "$@"; do
    IFS=: read -r NAME FS CH TR <<< "$spec"
    if [ -e "$S/stop" ]; then echo "stop 파일: $NAME 전에 멈춤"; exit 8; fi
    B=$(ssh -o BatchMode=yes jetson 'echo "eth0inet $(ip -4 addr show eth0 | grep -c inet) rmem_max $(cat /proc/sys/net/core/rmem_max) avail $(free -m | awk "NR==2{print \$7}") viewers $(pgrep -f "[p]ython3 -m iqviewer" | wc -l)"' 2>/dev/null)
    echo "$(date -Is) $NAME $B" | tee -a "$OUT/between.txt"
    case "$B" in "eth0inet 0 "*) ;; *) echo "젯슨 상태가 예상과 다름: $NAME 전에 멈춤"; exit 9;; esac
    if [ "$(nmatlab)" != "0" ]; then echo "MATLAB이 남아 있음: $NAME 전에 멈춤"; exit 7; fi
    ps "$S/start-sg.ps1" -Run "$R" > "$OUT/$NAME.matlab-start.txt" || { echo "SG 준비 실패: $NAME"; exit 3; }
    ps "$S/rxprocs.ps1" -Out "$OUT/$NAME.rx-procs.txt" -Label before
    ps "$S/topmost.ps1" > "$OUT/$NAME.topmost.txt"
    python "$T/clock_offset.py" jetson > "$OUT/$NAME.clock-before.txt" 2>&1
    ps "$S/pccpu.ps1" -Out "$OUT/$NAME.pc-cpu-warm.txt" -N 12 &
    ssh -o BatchMode=yes jetson "bash $JR/tools/jrun.sh $JR $NAME-warm 5 $FS $CH $TR" 2>/dev/null; wait
    ps "$S/pccpu.ps1" -Out "$OUT/$NAME.pc-cpu.txt" -N $((DUR + 8)) &
    ssh -o BatchMode=yes -o ServerAliveInterval=30 jetson "J=$JR/tools/jrun.sh bash $JR/tools/nfr04.sh $JR $NAME $FS $CH $TR $DUR" > "$OUT/$NAME.ssh.out" 2>&1
    python "$T/clock_offset.py" jetson > "$OUT/$NAME.clock-after.txt" 2>&1
    ps "$S/rxprocs.ps1" -Out "$OUT/$NAME.rx-procs.txt" -Label after
    ps "$S/topmost.ps1" -Off >> "$OUT/$NAME.topmost.txt"
    printf 'snapshot ../../../output/%s/sg-%s' "$R" "$NAME" > "$OUT/sgcmd.txt"
    for i in $(seq 1 20); do [ -e "$OUT/sg-$NAME.json" ] && break; sleep 1; done
    sleep 1
    printf 'quit' > "$OUT/sgcmd.txt"
    wait
    for i in $(seq 1 40); do [ "$(nmatlab)" = "0" ] && break; sleep 1; done
    ssh -o BatchMode=yes jetson "cd $JR && tar -cf - $NAME.* $NAME-warm.*" 2>/dev/null | tar -xf - -C "$OUT/"
    PYTHONIOENCODING=utf-8 python "$S/one-line.py" "$OUT" "$NAME" | tee -a "$OUT/progress.txt"
done
echo "모두 끝남 $(date -Is)"
