# 젯슨 측정 환경(jetson-lan). 결과 폴더의 스크립트가 source한다. RUN은 이 폴더의 절대 경로.
RUN=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
BUNDLE_DIR=$HOME/iq-viewer-test/d
BUNDLE=$BUNDLE_DIR/iq-viewer-1885e3e
SRC=$HOME/iq-viewer-test/src
export PYTHONIOENCODING=utf-8 DISPLAY=:0
unset PYTHONPATH SDRP_PATH
