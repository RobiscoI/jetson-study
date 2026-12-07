#!/bin/bash
# 젯슨의 받는 대기열을 1초마다 적는다(jetson-lan "유선 측정에 더할 것" D2). 젯슨에서 실행한다. sudo 없음.
#
# 사용:  bash recvq.sh <초> <PC 주소> [포트(기본 5000)] > recvq.tsv
# 출력(탭으로 나눔): 젯슨 time.time()과 같은 벽시계(초), /proc/uptime(초), Recv-Q, Send-Q, 연결(로컬->상대)
#   - 그 PC 주소와 포트로 이어진 TCP 연결(ESTABLISHED)마다 한 줄. 없으면 Recv-Q 칸에 "-".
#   - Recv-Q: 커널이 받아 두었으나 표시기가 아직 꺼내 가지 않은 바이트. 이것이 늘면 표시기가 밀리는 것이다.
#   - 1초 간격은 sleep 1이라 조금씩 늦어진다(한 줄에 1초 남짓). 벽시계 칸으로 맞춰 본다.
# 제품 코드가 아니다(작업 261205-board-rx의 측정 도구). bash와 젯슨의 ss(iproute2)만 쓴다.
set -u
dur=${1:?초}
host=${2:?PC 주소}
port=${3:-5000}
end=$(( $(date +%s) + dur ))
printf 'wall_s\tuptime_s\trecvq\tsendq\tconn\n'
while [ "$(date +%s)" -lt "$end" ]; do
    wall=$(date +%s.%N)
    up=$(cut -d' ' -f1 /proc/uptime)
    # state 거름을 주면 첫 칸(State)이 빠진다: Recv-Q Send-Q Local Peer
    rows=$(ss -tn state established "( dport = :$port )" 2>/dev/null | tail -n +2 \
           | awk -v h="$host:$port" '$4 == h {print $1 "\t" $2 "\t" $3 "->" $4}')
    if [ -z "$rows" ]; then
        printf '%s\t%s\t-\t-\t-\n' "$wall" "$up"
    else
        printf '%s\n' "$rows" | while IFS= read -r row; do printf '%s\t%s\t%s\n' "$wall" "$up" "$row"; done
    fi
    sleep 1
done
