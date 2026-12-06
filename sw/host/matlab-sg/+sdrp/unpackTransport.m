function t = unpackTransport(bytes)
% sdrp.unpackTransport  TRANSPORT의 Payload 8바이트를 읽는다. 값은 모두 double이다.
%   t.dataTransport, t.reserved0, t.udpPort, t.reserved1. 값은 검사하지 않는다(checkTransport).
%   팀 ICD 확장 제안(실험 기능)의 명령이다. 기준: docs/proposals/sdr-icd-udp-draft.md 6절
%   길이가 8바이트가 아니면 오류를 낸다. 가상 보드는 길이가 틀린 TRANSPORT에 연결을 닫지 않고
%   -22로 답해야 하므로(제안 8.1) 이 함수를 부르기 전에 길이를 본다.
if ~isa(bytes, 'uint8') || numel(bytes) ~= sdrp.Type.TransportSize
    error('sdrp:badLength', 'TRANSPORT의 Payload는 uint8 %d개여야 합니다.', sdrp.Type.TransportSize);
end
bytes = reshape(bytes, 1, []);
t.dataTransport = double(bytes(1));
t.reserved0 = double(bytes(2));
t.udpPort = double(typecast(bytes(3:4), 'uint16'));
t.reserved1 = double(typecast(bytes(5:8), 'uint32'));
end
