#!/bin/bash
# 새 sg.exe → Orin 표시기(E5)를 한 번에: Orin에 스크립트를 옮김 → e5_orin.py → 결과 가져오기. 저장소 최상위에서.
set -u
export PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8
R=output/run-154; T=docs/aidlc/intents/261205-board-rx/construction/jetson-lan/tools/orin
echo "$(date -Is) E5 시작, HEAD $(git rev-parse --short=12 HEAD), sg.exe $(sha256sum build/sg-exe/sg.exe | cut -c1-16)"
ssh -o BatchMode=yes -o ConnectTimeout=5 orin 'mkdir -p jetson-study/output/run-154 && cat /proc/uptime && free -m | sed -n 2p && echo "도는 표시기 $(ps -eo args | grep -c "[i]qviewer")" && echo "화면 $(DISPLAY=:1 xdpyinfo | grep dimensions)" && readlink jetson-study/releases/iq-viewer/current' || exit 1
scp -q -o BatchMode=yes $R/orin-scripts/e5.sh $T/env.sh orin:jetson-study/output/run-154/ || exit 1
sha256sum $R/orin-scripts/e5.sh $T/env.sh | cut -c1-16; ssh -o BatchMode=yes orin 'cd jetson-study/output/run-154 && sha256sum e5.sh env.sh | cut -c1-16'
python output/run-154/e5_orin.py; echo "$(date -Is) e5_orin.py 종료 코드 $?"
mkdir -p $R/jetson && scp -rq -o BatchMode=yes "orin:jetson-study/output/run-154/e5*" $R/jetson/; echo "$(date -Is) 가져오기 종료 코드 $?"
