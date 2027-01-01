#!/bin/bash
# 실행 환경 기록(Jetson Orin Nano Super).   bash header.sh <PC 주소>
# ../header.sh(Nano 2GB)와 같은 일을 한다. 묶음 대신 적용한 판을, 화면 보호기 대신 xset의 값을 적는다.
set -u
. "$(dirname "$0")/env.sh"
{ uname -srm; head -n1 /etc/nv_tegra_release; tr -d '\0' < /proc/device-tree/model; echo; readlink -f /bin/sh; uptime -s; } > "$RUN/system.txt"
{ python3 --version 2>&1
  python3 -c "import numpy, PyQt5.QtCore as q, pyqtgraph; print('numpy', numpy.__version__); print('PyQt5', q.PYQT_VERSION_STR, 'Qt', q.QT_VERSION_STR); print('pyqtgraph', pyqtgraph.__version__, pyqtgraph.__file__.replace('$HOME', '~'))" 2>&1
} > "$RUN/versions.txt"
nvpmodel -q 2>/dev/null | grep -i "power mode" > "$RUN/power-mode.txt"
V=$(readlink "$REL/current")
{ echo "current $V"; (cd "$REL/current" && sha256sum -c --quiet "$REL/$V.files.sha256" && echo "파일 $(wc -l < "$REL/$V.files.sha256")개 확인: 옮긴 그대로임"); } > "$RUN/release.txt" 2>&1
{ echo "tcp_rmem $(cat /proc/sys/net/ipv4/tcp_rmem)"; echo "rmem_max $(cat /proc/sys/net/core/rmem_max)"
  ip route get "$1" 2>&1 | head -n1; ip -4 -o addr show | awk '{print $2, $4}'; } > "$RUN/net.txt"
xset q > "$RUN/xset-at-header.txt" 2>&1
xdpyinfo 2>/dev/null | grep dimensions > "$RUN/screen.txt"
{ echo "표시기: $(pgrep -fc 'python3 -m iqviewer')"; echo "VNC 뷰어(5901번 연결): $(ss -tn state established '( sport = :5901 )' | tail -n +2 | wc -l)"
  ps -eo pcpu,comm --sort=-pcpu | sed -n '1,8p'; } > "$RUN/processes.txt"
free -m > "$RUN/free-at-header.txt"; date -Is > "$RUN/header-time.txt"
cat "$RUN/system.txt" "$RUN/versions.txt" "$RUN/power-mode.txt" "$RUN/release.txt" "$RUN/net.txt" "$RUN/screen.txt" "$RUN/processes.txt"
