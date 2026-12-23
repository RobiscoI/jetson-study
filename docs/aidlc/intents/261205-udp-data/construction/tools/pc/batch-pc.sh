#!/bin/bash
# 4.2: 회차를 하나씩 돌린다. 회차마다 PC가 한가한지(최대 5분) 보고, 남은 메모리가 모자라면 시작하지 않는다(종료 6).
# 사용: batch-pc.sh <nfr03|nfr04> <run-NNN> <초> <이름:fs:ch:tr> ...   (저장소 최상위에서)
set -u
KIND=$1; R=$2; DUR=$3; shift 3
S="$(cd "$(dirname "$0")" && pwd -W)"
OUT="$(pwd -W)/output/$R"; mkdir -p "$OUT"
MEMMIN=${MEMMIN:-4000}
avail() { powershell -NoProfile -Command "[int]((Get-Counter '\Memory\Available MBytes').CounterSamples[0].CookedValue)" | tr -d '\r'; }
for spec in "$@"; do
    NAME=${spec%%:*}
    if [ -e "$OUT/$NAME.exit" ]; then echo "$NAME 이미 있음, 건너뜀"; continue; fi
    powershell -NoProfile -ExecutionPolicy Bypass -File "$S/pc-idle-wait.ps1" -Out "$OUT/$NAME.pc-idle.txt" -MaxMinutes 5 -MemMinMB "$MEMMIN" > /dev/null
    IDLE=$?
    A=$(avail)
    echo "$(date -Is) $NAME idle_exit $IDLE avail_mb $A" | tee -a "$OUT/gate.txt"
    if [ "$A" -lt "$MEMMIN" ]; then echo "남은 메모리 $A MB < $MEMMIN MB: $NAME 전에 멈춤"; exit 6; fi
    bash "$S/$KIND-pc.sh" "$R" "$DUR" "$spec" || { echo "$NAME 에서 멈춤(종료 $?)"; exit 5; }
done
echo "묶음 끝남 $(date -Is)"
