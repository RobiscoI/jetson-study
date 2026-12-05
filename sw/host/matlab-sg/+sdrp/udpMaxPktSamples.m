function n = udpMaxPktSamples(numCh)
% sdrp.udpMaxPktSamples  UDP 모드에서 쓸 수 있는 pkt_samples의 상한.
%   DATA 메시지 하나(공통 헤더 16 + DATA 머리 16 + pkt_samples * numCh * 4바이트)가
%   데이터그램 하나(1,472바이트)에 들어가는 가장 큰 값이다. 1채널 360, 2채널 180.
%   numCh: 전송 채널 수(ch_mask 1, 2 -> 1, 3 -> 2).
%   팀 ICD 확장 제안(실험 기능). 기준: docs/proposals/sdr-icd-udp-draft.md 8.2절
arguments
    numCh (1,1) {mustBeMember(numCh, [1 2])}
end
n = floor((sdrp.Type.UdpMaxDatagram - sdrp.Type.HeaderSize - sdrp.Type.DataHeadSize) / (4 * numCh));
end
