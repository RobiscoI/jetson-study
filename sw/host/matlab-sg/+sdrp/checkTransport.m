function [status, reason] = checkTransport(t)
% sdrp.checkTransport  TRANSPORT의 값을 검사한다(팀 ICD 확장 제안 8.1의 값 오류).
%   t: unpackTransport의 결과. status: sdrp.Status.Ok 또는 sdrp.Status.Einval.
%   reason: 거절한 이유(통과하면 ""). 처음 걸린 이유 하나만 돌려준다.
%   길이, 전송 중, 데이터그램 크기 한도, UDP 송신 준비처럼 연결 상태에 따라 달라지는 검사는
%   가상 보드가 한다(크기 한도는 udpMaxPktSamples).
status = sdrp.Status.Einval;
isTcp = t.dataTransport == double(sdrp.Type.TransportTcp);
isUdp = t.dataTransport == double(sdrp.Type.TransportUdp);
if ~isTcp && ~isUdp
    reason = "data_transport는 0(TCP) 또는 1(UDP)";
elseif t.reserved0 ~= 0 || t.reserved1 ~= 0
    reason = "reserved0, reserved1은 0";
elseif isUdp && t.udpPort == 0
    reason = "UDP는 udp_port 1–65535";
elseif isTcp && t.udpPort ~= 0
    reason = "TCP는 udp_port 0";
else
    status = sdrp.Status.Ok;
    reason = "";
end
end
