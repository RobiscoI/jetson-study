#!/bin/bash
# 실행 환경 기록.   bash header.sh <PC 주소>
set -u
. "$(dirname "$0")/env.sh"
if [ ! -d "$BUNDLE" ]; then (cd "$BUNDLE_DIR" && tar xzf iq-viewer-1885e3e.tar.gz); fi
{ uname -a; head -n1 /etc/nv_tegra_release; tr -d '\0' < /proc/device-tree/model; echo; readlink -f /bin/sh; } > "$RUN/system.txt"
{ python3 --version 2>&1
  PYTHONPATH=$BUNDLE/vendor python3 -c "import numpy, PyQt5.QtCore as q, pyqtgraph; print('numpy', numpy.__version__); print('PyQt5', q.PYQT_VERSION_STR, 'Qt', q.QT_VERSION_STR); print('pyqtgraph', pyqtgraph.__version__, pyqtgraph.__file__.replace('$HOME', '~'))" 2>&1
} > "$RUN/versions.txt"
nvpmodel -q 2>/dev/null | grep -i "power mode" > "$RUN/power-mode.txt"
sha256sum "$BUNDLE_DIR/iq-viewer-1885e3e.tar.gz" | sed "s#$HOME#~#" > "$RUN/bundle.sha256"
"$BUNDLE/iq-viewer" --verify > "$RUN/bundle-verify.txt" 2>&1
"$BUNDLE/iq-viewer" --version > "$RUN/bundle-version.txt" 2>&1
sha256sum "$SRC/sw/shared/sdrp/rx_rate.py" "$SRC/sw/shared/sdrp/sdrp.py" | sed "s#$HOME#~#" > "$RUN/rx_rate.sha256"
{ echo "tcp_rmem $(cat /proc/sys/net/ipv4/tcp_rmem)"; echo "rmem_max $(cat /proc/sys/net/core/rmem_max)"
  ip route get "$1" 2>&1 | head -n1; ip -4 -o addr show | awk '{print $2, $4}'; } > "$RUN/net.txt"
xscreensaver-command -time > "$RUN/screensaver-at-header.txt" 2>&1
grep -E "^(timeout|mode|dpmsEnabled):" ~/.xscreensaver > "$RUN/screensaver-settings.txt" 2>/dev/null
xrandr 2>/dev/null | grep -E "\*|connected" > "$RUN/screen.txt"
free -m > "$RUN/free-at-header.txt"; date -Is > "$RUN/header-time.txt"
cat "$RUN/versions.txt" "$RUN/power-mode.txt" "$RUN/net.txt" "$RUN/screen.txt" "$RUN/bundle-verify.txt" "$RUN/screensaver-at-header.txt"
