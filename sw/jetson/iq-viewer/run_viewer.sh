#!/bin/sh
# 표시기를 실행한다. 옵션은 그대로 넘긴다:  ./run_viewer.sh --host 192.168.55.100 --fs 1000000
#
# pyqtgraph를 시스템에 설치하지 않고 사용자 폴더에 풀어 둔 경우 그 위치를 PYTHONPATH에 넣는다.
# 위치는 환경 변수 IQVIEWER_VENDOR로 바꿀 수 있다(README의 "pyqtgraph 준비" 참고).
here=$(cd "$(dirname "$0")" && pwd)
vendor=${IQVIEWER_VENDOR:-$here/../../../vendor/python3-pyqtgraph/usr/lib/python3/dist-packages}
if [ -d "$vendor/pyqtgraph" ]; then
    PYTHONPATH=$vendor${PYTHONPATH:+:$PYTHONPATH}
    export PYTHONPATH
fi
PYTHONIOENCODING=utf-8
export PYTHONIOENCODING
# SSH로 접속해 실행할 때는 젯슨에 연결된 모니터에 창을 띄운다.
if [ -z "${DISPLAY:-}" ]; then
    DISPLAY=:0
    export DISPLAY
fi
cd "$here" && exec python3 -m iqviewer "$@"
