# Jetson Orin Nano Super의 측정 환경(jetson-lan). 결과 폴더의 스크립트가 source한다. RUN은 이 폴더의 절대 경로.
# 묶음 대신 적용한 판(작업 261203-matlab-sg-jetson의 operation/deployment.md)의 표시기를 쓴다. 그 폴더에는 아무것도 쓰지 않는다.
RUN=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REL=$HOME/jetson-study/releases/iq-viewer
VIEWER=$REL/current/sw/jetson/iq-viewer
export PYTHONIOENCODING=utf-8 PYTHONDONTWRITEBYTECODE=1 DISPLAY=:1
unset PYTHONPATH SDRP_PATH
