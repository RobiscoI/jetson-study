#!/bin/sh
# 바탕화면에 IQ 표시기 아이콘을 만든다(선택. sudo를 쓰지 않는다).
#
#   ./add-desktop-icon.sh <주소> [옵션...]
#
# ~/Desktop/iq-viewer.desktop 파일 하나를 만든다. 누르면 "./iq-viewer <주소> [옵션...]"이 실행된다.
# 지울 때는 그 파일을 지운다. 묶음 폴더를 옮겼으면 다시 실행한다.
# IQVIEWER_DESKTOP_DIR을 정하면 ~/Desktop 대신 그 폴더에 만든다(시험용).
here=$(cd "$(dirname "$0")" && pwd)

if [ $# -lt 1 ] || [ "${1#-}" != "$1" ]; then
    echo "사용법: $0 <주소> [옵션...]    예: $0 192.168.10.2" >&2
    exit 2
fi
desktop=${IQVIEWER_DESKTOP_DIR:-$HOME/Desktop}
if [ ! -d "$desktop" ]; then
    echo "바탕화면 폴더가 없습니다: $desktop" >&2
    exit 1
fi
file=$desktop/iq-viewer.desktop
{
    echo "[Desktop Entry]"
    echo "Type=Application"
    echo "Name=IQ 표시기 ($1)"
    echo "Comment=SDR ICD v1.0 IQ 표시기"
    echo "Exec=\"$here/iq-viewer\" $*"
    echo "Terminal=false"
    echo "Categories=Utility;"
} > "$file"
chmod +x "$file"
echo "만들었습니다: $file"
