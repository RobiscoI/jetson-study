#!/bin/bash
# 받기만 하는 측정 한 번(rx_rate.py).   bash rx.sh <이름> <초> <PC 주소> [rx_rate 옵션...]
set -u
. "$(dirname "$0")/env.sh"
name=$1; secs=$2; host=$3; shift 3
D=$RUN/$name; mkdir -p "$D"
free -m > "$D/free-before.txt"
echo "python3 rx_rate.py --host $host --duration $secs $*" > "$D/command.txt"
date -Is > "$D/started.txt"
python3 "$SRC/sw/shared/sdrp/rx_rate.py" --host "$host" --duration "$secs" "$@" > "$D/rx.log" 2> "$D/rx-stderr.log" &
V=$!
python3 "$RUN/procmon.py" "$V" 1.0 "$D/procmon.tsv" &
PM=$!
( sleep 4; top -bn1 -o %CPU | sed -n '1,12p' | cut -c1-100 | sed -E "s/^( *[0-9]+ )[^ ]+/\1user/" > "$D/top.txt" ) &
wait $V; echo $? > "$D/exit.txt"
wait
for z in /sys/devices/virtual/thermal/thermal_zone*; do echo "$(cat "$z/type") $(cat "$z/temp")"; done > "$D/temp-after.txt"
date -Is > "$D/finished.txt"
echo "== $name exit $(cat "$D/exit.txt")"; grep "^RXRATE" "$D/rx.log" | tail -n1 | cut -c1-420
