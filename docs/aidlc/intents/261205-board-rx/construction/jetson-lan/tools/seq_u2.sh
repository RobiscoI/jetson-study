#!/bin/bash
# U2: 묶음의 표시기로 한 샘플률을 4번(첫 번은 통계에서 뺌).   bash seq_u2.sh <PC 주소> <초> <fs> [fs...]
set -u
here=$(dirname "$0"); pc=$1; secs=$2; shift 2
for fs in "$@"; do
  if [ "$fs" -lt 2000000 ]; then bw=$fs; else bw=2000000; fi
  for i in 0 1 2 3; do
    bash "$here/measure.sh" "u2-$fs-gui-$i" "$secs" gui "$pc" --fs "$fs" --bw "$bw" --graphs spectrum,waterfall
    sleep 3
  done
done
date -Is > "$here/seq-u2-finished-$1.txt"
