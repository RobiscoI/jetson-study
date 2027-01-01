#!/bin/bash
# E5를 다시: PC의 sg.exe에 적용한 판의 표시기를 붙인다(Jetson Orin Nano Super). 준비 10초(창 없이) → 창 60초.
set -u
. "$(dirname "$0")/env.sh"
H=192.168.55.100
for w in "e5-pre 10 --no-gui" "e5 60 --start"; do set -- $w; D=$RUN/$1; mkdir -p "$D"
  readlink "$REL/current" > "$D/release.txt"; free -m > "$D/free-before.txt"; date -Is > "$D/started.txt"; xset s reset
  set -- "$1" --host $H --fc 2437000000 --duration "$2" "$3"; [ "$1" = e5 ] && set -- "$@" --screenshot "$D/window.png"; shift
  echo "sh run_viewer.sh $*" | sed "s#$RUN#<결과 폴더>#g" > "$D/command.txt"
  timeout 100 sh "$VIEWER/run_viewer.sh" "$@" > "$D/viewer.log" 2> "$D/viewer-stderr.log"; echo $? > "$D/exit.txt"
  free -m > "$D/free-after.txt"; date -Is > "$D/finished.txt"; echo "== ${D##*/} exit $(cat "$D/exit.txt") stderr $(wc -c < "$D/viewer-stderr.log") B"; grep "^SUMMARY" "$D/viewer.log" | cut -c1-1800; sleep 2
done
