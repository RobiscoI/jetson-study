function bytes = packTransport(dataTransport, udpPort)
% sdrp.packTransport  TRANSPORT의 Payload 8바이트를 만든다
%   (data_transport, reserved0, udp_port, reserved1). 팀 ICD 확장 제안(실험 기능)의 명령이다.
%   기준: docs/proposals/sdr-icd-udp-draft.md 6절
%   reserved0과 reserved1은 0으로 채운다. 필드의 범위만 검사하고 값의 뜻(UDP인데 포트 0 등)은
%   보지 않는다. 시험에서 잘못된 TRANSPORT를 만들 수 있게 하려는 것이다. 값의 검사는 checkTransport.
arguments
    dataTransport (1,1) {mustBeInteger, mustBeInRange(dataTransport, 0, 255)}
    udpPort (1,1) {mustBeInteger, mustBeInRange(udpPort, 0, 65535)}
end
bytes = [uint8(dataTransport), uint8(0), typecast(uint16(udpPort), 'uint8'), uint8([0 0 0 0])];
end
