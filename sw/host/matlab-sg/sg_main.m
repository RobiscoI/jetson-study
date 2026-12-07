function sg_main(varargin)
% sg_main  SG 실행 파일(sg.exe)의 시작 함수. 인수를 읽고 SgApp을 띄운 뒤 창이 닫힐 때까지 기다린다.
%
%   sg.exe                                   SgApp의 기본값(192.168.55.100:5000, 원격 명령 127.0.0.1:5025)
%   sg.exe 192.168.55.100                    주소 하나만 줌(--bind와 같음)
%   sg.exe --bind 127.0.0.1 --port 5100      PC 안에서 시험
%   sg.exe --scpi-bind 127.0.0.1 --scpi-port 5026
%   sg.exe --scpi-port 0                     원격 명령을 열지 않음
%   sg.exe --help                            사용법
%
%   MATLAB에서도 같다: sg_main("--bind", "127.0.0.1", "--port", "5100"). 창을 닫으면 돌아온다.
%
% - 인수는 sgapp.mainArgs가 읽는다. 주지 않은 값은 SgApp의 기본값이다(여기에 기본값을 두지 않는다).
% - 잘못된 인수면 SG를 띄우지 않는다. 실행 파일(콘솔이 없는 Windows 프로그램)에서는 "무엇이 잘못됐는지 + 사용법"을
%   알림 창으로 보이고 끝낸 값 2로 끝낸다. MATLAB에서는 같은 글자로 sgmain:usage 오류를 낸다.
% - --help: 실행 파일에서는 사용법을 알림 창으로, MATLAB에서는 명령 창에 보인다.
% - PC에 없는 주소를 주면 SgApp처럼 창이 뜨고 "포트 열기 실패"가 보인다. 창의 주소 칸과 [다시 열기]로 고친다.
% - 실행 파일은 build_sg_exe로 만든다. 통신 형식(SDR ICD v1.0, SG 원격 명령)은 SgApp의 것 그대로다.
% 설계: docs/aidlc/intents/261205-board-rx/construction/sg-exe/design.md
try
    parsed = sgapp.mainArgs(string(varargin));
catch err
    if string(err.identifier) ~= "sgmain:usage"
        rethrow(err);
    end
    text = string(err.message) + newline + newline + usageText();
    if ~isdeployed
        error("sgmain:usage", "%s", text);
    end
    showDialog(text, "MATLAB SG: 인수 오류", "error");
    exit(2);
end
if parsed.Help
    if isdeployed
        showDialog(usageText(), "MATLAB SG: 사용법", "help");
    else
        disp(usageText());
    end
    return
end
try
    options = namedargs2cell(parsed.Options);
    app = SgApp(options{:});
    done = onCleanup(@() delete(app));      % 기다리는 중에 오류나 Ctrl+C가 나도 timer와 포트를 정리한다
    if ~isempty(app.Figure) && isvalid(app.Figure)
        waitfor(app.Figure);
    end
    delete(done);
catch err
    if ~isdeployed
        rethrow(err);
    end
    showDialog("SG를 띄우지 못했습니다." + newline + newline + string(err.message), "MATLAB SG: 오류", "error");
    exit(1);
end
end

function text = usageText()
text = strjoin([ ...
    "사용법: sg.exe [<주소>] [--bind <주소>] [--port <번호>] [--scpi-bind <주소>] [--scpi-port <번호>] [--help]"
    ""
    "  <주소> 또는 --bind <주소>   가상 보드가 접속을 받는 PC의 주소 (기본 192.168.55.100)"
    "  --port <번호>               가상 보드의 포트, 1–65535 (기본 5000)"
    "  --scpi-bind <주소>          원격 명령을 받는 주소 (기본 127.0.0.1)"
    "  --scpi-port <번호>          원격 명령의 포트, 0–65535 (기본 5025, 0이면 열지 않음)"
    "  --help                      이 사용법"
    ""
    "예: sg.exe 192.168.55.100"
    "    sg.exe --bind 127.0.0.1 --port 5100 --scpi-port 0"], newline);
end

function showDialog(text, title, icon)
% 알림 창을 띄우고 닫힐 때까지 기다린다. 글자를 TeX로 풀지 않게 한다.
uiwait(msgbox(char(text), char(title), char(icon), struct("WindowStyle", "modal", "Interpreter", "none")));
end
