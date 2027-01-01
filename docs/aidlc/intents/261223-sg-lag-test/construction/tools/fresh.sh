#!/bin/bash
# 새 MATLAB 5번에서 lagLineAppearsAndClears를 2번씩, 새 MATLAB 1번에서 noLossAfterLag를 3번(작업용 PC, 저장소 최상위에서).
set -u
P=output/run-154/fresh; export PYTHONDONTWRITEBYTECODE=1
say() { echo "$(date -Is) $*" | tee -a "$P/run.log"; }
say "시작, HEAD $(git rev-parse --short=12 HEAD), sw/host/matlab-sg의 바뀐 파일: $(git status --porcelain -- sw/host/matlab-sg | tr '\n' ';')"
one() { powershell -NoProfile -Command "'{0} MB 남음, CPU {1} %' -f [int]((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory/1024), (Get-CimInstance Win32_PerfFormattedData_PerfOS_Processor -Filter \"Name='_Total'\").PercentProcessorTime" > "$P/$1-pc.txt"
  matlab -batch "addpath('$P'); fresh('$2', $3)" > "$P/$1.log" 2>&1; say "$1 종료 코드 $? $(cat "$P/$1-pc.txt" | tr -d '\r')"; grep -a "FRESH result" "$P/$1.log" | tee -a "$P/run.log"; }
for k in 1 2 3 4 5; do one "lagline-$k" lagLineAppearsAndClears 2; done
one noloss noLossAfterLag 3
say 끝
