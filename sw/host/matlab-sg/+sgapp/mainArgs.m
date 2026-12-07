function parsed = mainArgs(args)
% sgapp.mainArgs  SG 실행 파일(sg.exe, sg_main)의 실행 인수를 읽는다(sg-exe 설계 3.1 "동작").
%   parsed = sgapp.mainArgs(["--bind" "127.0.0.1" "--port" "5100"])
%   parsed.Options   SgApp에 넘길 이름-값(구조체). 준 것만 들어 있다: BindAddress, Port, ScpiAddress, ScpiPort
%   parsed.Help      --help(-h)가 있었는지. 있으면 다른 인수는 읽지 않는다
%
%   인수                    SgApp의 이름     값
%   --bind <주소>           BindAddress      가상 보드가 접속을 받는 주소
%   <주소>                  BindAddress      주소 하나만 줘도 같다(IPv4 꼴 a.b.c.d만). --bind와 함께 줄 수 없다
%   --port <번호>           Port             1–65535
%   --scpi-bind <주소>      ScpiAddress      원격 명령을 받는 주소
%   --scpi-port <번호>      ScpiPort         0–65535. 0이면 원격 명령을 열지 않는다
%
% 잘못된 인수(모르는 옵션, 값이 빠짐, 숫자가 아닌 포트, 범위 밖 포트, 같은 것을 두 번 줌)는 sgmain:usage 오류이고
% 메시지에 무엇이 잘못됐는지 적는다. 기본값은 갖지 않는다(주지 않은 값은 SgApp의 기본값을 쓴다).
% --bind와 --scpi-bind의 주소는 꼴을 보지 않고 그대로 넘긴다. PC에 없는 주소면 SgApp이 창에 "포트 열기 실패"를
% 보인다(FR-07). 화면도 소켓도 건드리지 않는다.
arguments
    args (1,:) string = strings(1, 0)
end
parsed = struct("Options", struct(), "Help", false);
if any(args == "--help" | args == "-h")
    parsed.Help = true;
    return
end
names = dictionary(["--bind", "--port", "--scpi-bind", "--scpi-port"], ...
    ["BindAddress", "Port", "ScpiAddress", "ScpiPort"]);
k = 1;
while k <= numel(args)
    arg = args(k);
    if isKey(names, arg)
        name = names(arg);
        if k == numel(args) || startsWith(args(k + 1), "--")
            usageError("%s 뒤에 값이 없습니다.", arg);
        end
        value = args(k + 1);
        k = k + 2;
    elseif startsWith(arg, "-")
        usageError("모르는 옵션입니다: %s", arg);
    elseif ~isempty(regexp(arg, "^\d{1,3}(\.\d{1,3}){3}$", "once"))
        name = "BindAddress";       % 주소 하나만 주는 꼴
        value = arg;
        k = k + 1;
    else
        usageError("알 수 없는 인수입니다: %s (주소는 192.168.55.100 같은 꼴로 줍니다)", arg);
    end
    if isfield(parsed.Options, name)
        if name == "BindAddress"
            usageError("접속을 받을 주소를 두 번 줬습니다(주소 하나와 --bind는 함께 줄 수 없습니다).");
        end
        usageError("%s를 두 번 줬습니다.", arg);
    end
    if endsWith(name, "Port")
        value = portNumber(arg, value, name == "ScpiPort");
    end
    parsed.Options.(name) = value;
end
end

function port = portNumber(arg, text, zeroAllowed)
low = 1 - double(zeroAllowed);
if isempty(regexp(text, "^\d{1,6}$", "once"))
    usageError("%s의 값은 %d–65535의 정수여야 합니다(준 값: %s).", arg, low, text);
end
port = str2double(text);
if port < low || port > 65535
    usageError("%s의 값은 %d–65535의 정수여야 합니다(준 값: %s).", arg, low, text);
end
end

function usageError(format, varargin)
throwAsCaller(MException("sgmain:usage", format, varargin{:}));
end
