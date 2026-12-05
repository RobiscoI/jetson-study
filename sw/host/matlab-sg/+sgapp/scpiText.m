function text = scpiText(state, options)
% sgapp.scpiText  SG 화면 연결 영역의 "원격 명령" 줄(sg-scpi 설계 3.1 "화면").
%   sgapp.scpiText("off")                                          "꺼짐"(ScpiPort 0)
%   sgapp.scpiText("noport")                                       "포트 열기 실패"
%   sgapp.scpiText("idle", Address="127.0.0.1", Port=5025)         "127.0.0.1:5025 대기"
%   sgapp.scpiText("connected", Peer="127.0.0.1:52344", Commands=12, Errors=1)
%                                                                  "연결됨(127.0.0.1:52344) · 명령 12 · 오류 1"
% 명령 수와 오류 수는 지금 연결에서 센 것이다(세 자리마다 쉼표).
arguments
    state (1,1) string
    options.Address (1,1) string = ""
    options.Port (1,1) double = NaN
    options.Peer (1,1) string = ""
    options.Commands (1,1) double = 0
    options.Errors (1,1) double = 0
end
switch state
    case "off"
        text = "꺼짐";
    case "noport"
        text = "포트 열기 실패";
    case "idle"
        text = sprintf("%s:%d 대기", options.Address, options.Port);
    case "connected"
        text = sprintf("연결됨(%s) · 명령 %s · 오류 %s", options.Peer, ...
            sgapp.formatCount(options.Commands), sgapp.formatCount(options.Errors));
    otherwise
        error("SgApp:scpiState", "알 수 없는 원격 명령 상태입니다: %s", state);
end
text = string(text);
end
