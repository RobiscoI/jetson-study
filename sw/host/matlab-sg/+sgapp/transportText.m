function [path, sent, skipped] = transportText(dataPath, options)
% sgapp.transportText  SG 화면 "연결" 칸의 "전송 방식" 줄과 "상태" 칸의 "UDP 송신" 줄(두 칸)의 글자
% (sg-udp 설계 3.1 "SG 화면과 run_signal_board").
%   [path, sent, skipped] = sgapp.transportText("")        "-", "-", ""                       연결 없음
%   [path, sent, skipped] = sgapp.transportText("tcp")     "TCP", "-", ""
%   [path, sent, skipped] = sgapp.transportText("udp", Target="127.0.0.1:6000", Datagrams=1234, Skipped=0)
%                                                          "UDP → 127.0.0.1:6000", "데이터그램 1,234개", "건너뜀 0 샘플"
% dataPath는 VirtualBoard.DataPath, Target은 VirtualBoard.UdpTarget이다. Datagrams와 Skipped는 이 스트림에서 센
% 값(Stats.udpDatagrams, Stats.udpSkippedSamples: 채널당 샘플 수)이고 UDP일 때만 쓴다(세 자리마다 쉼표).
arguments
    dataPath (1,1) string
    options.Target (1,1) string = ""
    options.Datagrams (1,1) double = 0
    options.Skipped (1,1) double = 0
end
switch dataPath
    case ""
        path = "-";
    case "tcp"
        path = "TCP";
    case "udp"
        path = "UDP → " + options.Target;
    otherwise
        error("SgApp:dataPath", "알 수 없는 전송 방식입니다: %s", dataPath);
end
sent = "-";
skipped = "";
if dataPath == "udp"
    sent = "데이터그램 " + sgapp.formatCount(options.Datagrams) + "개";
    skipped = "건너뜀 " + sgapp.formatCount(options.Skipped) + " 샘플";
end
end
