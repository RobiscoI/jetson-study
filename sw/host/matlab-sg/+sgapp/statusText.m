function text = statusText(boardState, options)
% sgapp.statusText  SG 화면의 연결 상태 글자(설계 3.1 "상태 표시").
%   sgapp.statusText("idle")                 "대기"
%   sgapp.statusText("unconfigured")         "연결됨(설정 전)"
%   sgapp.statusText("ready")                "연결됨"
%   sgapp.statusText("streaming")            "전송 중"
%   sgapp.statusText("", PortOpen=false)     "포트 열기 실패"(가상 보드의 서버를 열지 못함)
%   sgapp.statusText(state, Halted=true)     "멈춤: 오류"(같은 오류가 이어져 timer를 멈춤. 다른 상태보다 먼저)
arguments
    boardState (1,1) string
    options.PortOpen (1,1) logical = true
    options.Halted (1,1) logical = false
end
if options.Halted
    text = "멈춤: 오류";
elseif ~options.PortOpen
    text = "포트 열기 실패";
else
    switch boardState
        case "idle"
            text = "대기";
        case "unconfigured"
            text = "연결됨(설정 전)";
        case "ready"
            text = "연결됨";
        case "streaming"
            text = "전송 중";
        otherwise
            error("SgApp:state", "알 수 없는 보드 상태입니다: %s", boardState);
    end
end
end
