classdef Type
    % sdrp.Type  SDR ICD v1.0의 고정 값(헤더의 magic·version, 메시지 종류, 길이).
    % 기준: docs/references/sdr-icd-v1.0.md

    properties (Constant)
        Magic = uint32(1347568723)   % 0x50524453. 리틀 엔디언으로 보내면 53 44 52 50 ("SDRP")
        Version = uint8(1)
        HeaderSize = 16
        Config = uint8(16)           % 0x10, PC -> 보드
        Start = uint8(17)            % 0x11, PC -> 보드
        Stop = uint8(18)             % 0x12, PC -> 보드
        Ack = uint8(32)              % 0x20, 보드 -> PC
        Data = uint8(48)             % 0x30, 보드 -> PC
        ConfigSize = 24
        StartSize = 4
        AckSize = 8
        DataHeadSize = 16
        FormatCi16 = uint16(1)       % int16 I, int16 Q
    end

    properties (Constant)
        % 팀 ICD 확장 제안(실험 기능)의 값. ICD v1.0에는 없다.
        % 기준: docs/proposals/sdr-icd-udp-draft.md 6절, 8.2절
        Transport = uint8(19)        % 0x13, PC -> 보드. DATA를 보낼 경로(TCP, UDP) 선택
        TransportSize = 8
        TransportTcp = uint8(0)      % data_transport 값
        TransportUdp = uint8(1)
        UdpMaxDatagram = 1472        % 바이트. IPv4에서 이더넷 MTU 1500 - IP 헤더 20 - UDP 헤더 8
    end
end
