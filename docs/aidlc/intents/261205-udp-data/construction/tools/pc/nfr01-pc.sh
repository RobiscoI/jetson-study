#!/bin/bash
# 4.2 NFR-01·02·11: PC 쪽 진행. 저장소 최상위에서 부른다. 사용: nfr01-pc.sh <run-NNN> [초]
set -u
R=$1; DUR=${2:-1800}
S="$(cd "$(dirname "$0")" && pwd -W)"
REPO="$(pwd -W)"; OUT="$REPO/output/$R"
JR='~/jetson-study/output/'$R
T="$REPO/docs/aidlc/intents/261205-udp-data/construction/tools"
ps() { powershell -NoProfile -ExecutionPolicy Bypass -File "$@"; }
mkdir -p "$OUT"
ps "$S/start-sg.ps1" -Run "$R" | tee "$OUT/matlab-start.txt" || exit 3
ps "$S/rxprocs.ps1" -Out "$OUT/rx-procs.txt" -Label before
ps "$S/topmost.ps1" | tee -a "$OUT/topmost.txt"
python "$T/clock_offset.py" jetson > "$OUT/clock-before.txt" 2>&1
ps "$S/pccpu.ps1" -Out "$OUT/pc-cpu-warm.txt" -N 12 &
ssh -o BatchMode=yes jetson "bash $JR/tools/jrun.sh $JR warm 5 1000000 1 udp" 2>/dev/null; wait
ps "$S/pccpu.ps1" -Out "$OUT/pc-cpu-nfr01.txt" -N $((DUR + 40)) &
date -Is > "$OUT/pc-nfr01-started.txt"
ssh -o BatchMode=yes -o ServerAliveInterval=30 jetson "J=$JR/tools/jrun.sh bash $JR/tools/nfr01.sh $JR $DUR" > "$OUT/nfr01-ssh.out" 2>/dev/null
date -Is > "$OUT/pc-nfr01-finished.txt"
python "$T/clock_offset.py" jetson > "$OUT/clock-after.txt" 2>&1
ps "$S/rxprocs.ps1" -Out "$OUT/rx-procs.txt" -Label after
ps "$S/topmost.ps1" -Off | tee -a "$OUT/topmost.txt"
printf 'snapshot ../../../output/%s/sg-nfr01' "$R" > "$OUT/sgcmd.txt"
wait
ssh -o BatchMode=yes jetson "cd $JR && tar -cf - --exclude=tools ." 2>/dev/null | tar -xf - -C "$OUT/"
tail -c 1700 "$OUT/nfr01.log"
date -Is
