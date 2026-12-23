#!/bin/bash
# 261205-udp-data 4.2에서 쓰는 도구(제품 코드 아님). NFR-09 (2): 젯슨이 PC의 SG 포트(5000)에서 온 TCP·UDP 패킷만
# 정한 시간 동안 버리게 했다가 저절로 되돌린다. SSH(22)는 막지 않는다.
# 관리자 권한이 필요하므로 사용자가 직접 실행한다(AI 도우미는 실행하지 않는다):
#   ssh -t <젯슨> 'sudo bash jetson-study/output/<run>/tools/nfr09-block.sh jetson-study/output/<run>/<이름>.block'
# 사용: nfr09-block.sh <기록 파일> [막는 초=20]
# 넣는 규칙은 아래 두 줄뿐이고, 끝날 때와 Ctrl-C 때 같은 두 줄을 지운다. 터미널이 끊겨도(HUP) 끝까지 돌아 지운다.
# 기록 파일에 규칙을 넣은 시각과 지운 시각(젯슨 시계), 앞뒤의 INPUT 규칙 목록을 남긴다. 재부팅하면 규칙은 사라진다.
set -u
OUT=${1:?기록 파일}; HOLD=${2:-20}
SRC=192.168.55.100; PORT=5000
if [ "$(id -u)" != 0 ]; then echo "관리자 권한으로 실행해야 합니다"; exit 1; fi
log() { echo "$*" >> "$OUT"; echo "$*" 2>/dev/null; }
undo() {
    iptables -D INPUT -s "$SRC" -p tcp --sport "$PORT" -j DROP 2>/dev/null
    iptables -D INPUT -s "$SRC" -p udp --sport "$PORT" -j DROP 2>/dev/null
}
trap '' HUP
trap 'undo; log "interrupted $(date +%s.%N)"; exit 130' INT TERM
log "before $(date -Is)"
log "$(iptables -S INPUT)"
a=$(date +%s.%N)
iptables -I INPUT -s "$SRC" -p tcp --sport "$PORT" -j DROP; r1=$?
iptables -I INPUT -s "$SRC" -p udp --sport "$PORT" -j DROP; r2=$?
b=$(date +%s.%N)
log "block $a $b rc=$r1,$r2 $(date -Is)"
log "$(iptables -S INPUT)"
log "막는 중: ${HOLD}초 뒤 저절로 풉니다. 기다려 주세요"
sleep "$HOLD"
a=$(date +%s.%N)
undo
b=$(date +%s.%N)
log "unblock $a $b $(date -Is)"
log "after"
log "$(iptables -S INPUT)"
log "끝: 위 after 목록에 DROP 줄이 없으면 되돌려진 것입니다"
