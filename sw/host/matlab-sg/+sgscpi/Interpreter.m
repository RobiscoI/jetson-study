classdef Interpreter < handle
    % sgscpi.Interpreter  SG 원격 명령(SCPI 형태)의 해석기. 한 줄을 실행하고 질의의 답을 만든다. 소켓은 다루지 않는다.
    %
    %   it = sgscpi.Interpreter(settings)              settings는 화면과 같은 SgSettings
    %   reply = it.execute("FREQ 915.1 MHZ;FREQ?")     보낼 답(없으면 ""). 끝의 LF는 붙이지 않는다
    %   it.addError(-363, detail, reason)              서버가 찾은 오류(긴 줄)를 대기열에 넣는다
    %   it.clearErrors()                               오류 대기열을 비운다(새 연결)
    %   it.ErrorQueue                                  대기열(오래된 것부터, 구조체 배열 Code, Description)
    %   it.Counts                                      처리한 명령·질의 수와 대기열에 넣은 오류 수(누적)
    %   it.NoteFcn = @(text) ...                       오류 알림(한국어 이유 포함)을 받을 함수
    %
    % - 한 줄에 ;로 여러 명령을 쓸 수 있고, ; 뒤의 명령도 처음(뿌리)부터 해석한다. 한 명령에서 오류가 나면 그 줄의
    %   나머지는 실행하지 않는다. 오류 앞에 있던 질의의 답은 ;로 이어 돌려준다.
    % - 설정 명령에는 답하지 않는다. 오류는 대기열(QueueSize개)에 넣고 SYSTem:ERRor?로 꺼낸다(표준 SCPI 방식, 설계 Q2 A).
    % - 단위의 배수는 숫자 글자의 지수에 더해 한 번에 바꾼다(915.1 MHZ -> 915.1e6). 곱하면 1 Hz 단위 입력의 일부가
    %   정수가 아니게 된다(설계 3.1 "명령 해석").
    % - 값의 범위, 정수 검사, 반올림은 SgSettings가 한다(화면과 같음). 거절되면 -222.
    % - 답과 오류 설명은 ASCII만 쓴다. 한국어 이유는 NoteFcn으로 알린다.
    % 명령 목록: sgscpi.commandTable. 설계: docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-scpi/design.md

    properties (Constant)
        QueueSize = 10                              % 오류 대기열의 크기
        Identity = "jetson-study,MATLAB SG,0,1.0"   % *IDN?의 답: 만든 곳, 모델, 일련번호(없음), 명령 목록의 판
        EchoChars = 40                              % 오류 설명에 넣는 받은 명령의 길이
        MaxDescription = 255                        % 오류 설명의 최대 길이
    end

    properties
        Verbose (1,1) logical = true    % 예상하지 못한 오류(-200)를 명령 창에 자세히 출력
        NoteFcn = []                    % 알림 글(string 하나)을 받을 함수. 비어 있으면 알리지 않는다
    end

    properties (SetAccess = private)
        Settings                        % SgSettings
        ErrorQueue                      % 구조체 배열(Code, Description). 오래된 것부터
        Counts (1,1) struct             % commands(처리한 명령, 질의 포함), queries, errors(대기열에 넣은 오류)
    end

    properties (Access = private)
        Table                           % sgscpi.commandTable()
        Defaults                        % *RST가 되돌릴 값(SgSettings를 새로 만들 때의 값)
    end

    methods
        function obj = Interpreter(settings)
            arguments
                settings (1,1) SgSettings
            end
            obj.Settings = settings;
            obj.Table = sgscpi.commandTable();
            obj.Defaults = SgSettings().snapshot();
            obj.ErrorQueue = struct("Code", {}, "Description", {});
            obj.Counts = struct("commands", 0, "queries", 0, "errors", 0);
        end

        function set.NoteFcn(obj, fcn)
            if ~(isempty(fcn) || isa(fcn, "function_handle"))
                error("sgscpi:noteFcn", "NoteFcn은 함수 핸들이나 []여야 합니다(넣은 값: %s).", class(fcn));
            end
            obj.NoteFcn = fcn;
        end

        function reply = execute(obj, line)
            % 한 줄(LF 없이)을 실행하고 보낼 답을 돌려준다. 답이 없으면 "".
            arguments
                obj
                line {mustBeTextScalar}
            end
            reply = "";
            text = char(line);
            bad = find(~(text == 9 | (text >= 32 & text <= 126)), 1);
            if ~isempty(bad)
                obj.fail(-101, sgscpi.Interpreter.echo(text) + ...
                    sprintf(": code 0x%02X at column %d", double(text(bad)), bad));
                return
            end
            if all(text == ' ' | text == 9)
                return                      % 빈 줄과 공백만 있는 줄은 무시
            end
            answers = strings(1, 0);
            for unit = strtrim(split(string(text), ";")).'
                obj.Counts.commands = obj.Counts.commands + 1;
                try
                    [ok, answer] = obj.run(unit);
                catch err
                    ok = obj.unexpected(unit, err);
                    answer = "";
                end
                if strlength(answer) > 0
                    answers(end + 1) = answer; %#ok<AGROW>
                end
                if ~ok
                    break
                end
            end
            reply = strjoin(answers, ";");
        end

        function addError(obj, code, detail, reason)
            % 오류를 대기열에 넣고 알린다(서버가 찾은 오류). reason은 알림에 쓸 이유(없으면 설명).
            arguments
                obj
                code (1,1) double
                detail (1,1) string
                reason (1,1) string = ""
            end
            obj.fail(code, detail, reason);
        end

        function clearErrors(obj)
            obj.ErrorQueue(:) = [];
        end
    end

    methods (Access = private)
        function [ok, answer] = run(obj, unit)
            % 명령 하나(;로 나눈 것)를 실행한다. ok가 false이면 오류를 대기열에 넣은 것이다.
            answer = "";
            if strlength(unit) == 0
                ok = obj.fail(-102, "empty command");
                return
            end
            parts = regexp(char(unit), '^(\S+)\s*(.*)$', 'tokens', 'once');
            header = string(parts{1});
            param = string(parts{2});
            isQuery = endsWith(header, "?");
            if isQuery
                header = extractBefore(header, strlength(header));
                obj.Counts.queries = obj.Counts.queries + 1;
            end
            if contains(header, "?")
                ok = obj.fail(-102, sgscpi.Interpreter.echo(unit) + ": '?' must end the header");
                return
            end
            if startsWith(header, "*")
                [ok, answer] = obj.runCommon(unit, upper(header), isQuery, param);
                return
            end
            if startsWith(header, ":")
                header = extractAfter(header, 1);
            end
            nodes = split(header, ":");
            if any(strlength(nodes) == 0) || ~all(matches(nodes, regexpPattern('[A-Za-z]\w*')))
                ok = obj.fail(-102, sgscpi.Interpreter.echo(unit) + ": bad header");
                return
            end
            cmd = obj.lookup(upper(nodes));
            if isempty(cmd)
                ok = obj.fail(-113, sgscpi.Interpreter.echo(unit));
                return
            end
            if isQuery
                if strlength(param) > 0
                    ok = obj.fail(-108, sgscpi.Interpreter.echo(unit) + ": query takes no parameter");
                    return
                end
                answer = obj.query(cmd);
                ok = true;
                return
            end
            if cmd.QueryOnly
                ok = obj.fail(-113, sgscpi.Interpreter.echo(unit) + ": query only");
                return
            end
            if strlength(param) == 0
                ok = obj.fail(-109, sgscpi.Interpreter.echo(unit));
                return
            end
            [ok, value] = obj.parseValue(cmd, unit, param);
            if ok
                ok = obj.apply(cmd, unit, value);
            end
        end

        function [ok, answer] = runCommon(obj, unit, header, isQuery, param)
            % 공통 명령(*IDN? 등). 질의만·설정만 있는 명령을 반대로 쓰면 -113, 값을 붙이면 -108.
            answer = "";
            names = ["*IDN", "*OPC", "*RST", "*CLS", "*WAI"];
            queryOnly = [true, true, false, false, false];
            k = find(header == names, 1);
            if isempty(k) || isQuery ~= queryOnly(k)
                ok = obj.fail(-113, sgscpi.Interpreter.echo(unit));
                return
            end
            if strlength(param) > 0
                ok = obj.fail(-108, sgscpi.Interpreter.echo(unit) + ": no parameter");
                return
            end
            ok = true;
            switch header
                case "*IDN"
                    answer = obj.Identity;
                case "*OPC"
                    answer = "1";       % 명령은 받은 순서대로 그 자리에서 적용된다
                case "*RST"
                    for name = string(fieldnames(obj.Defaults)).'
                        obj.Settings.(name) = obj.Defaults.(name);
                    end
                case "*CLS"
                    obj.clearErrors();
                case "*WAI"
                    % 명령을 차례대로 처리하므로 할 일이 없다
            end
        end

        function cmd = lookup(obj, nodes)
            % 마디 목록에 맞는 명령. 없으면 [].
            cmd = [];
            for k = 1:numel(obj.Table)
                if sgscpi.Interpreter.matchNodes(obj.Table(k).Nodes, nodes)
                    cmd = obj.Table(k);
                    return
                end
            end
        end

        function [ok, value] = parseValue(obj, cmd, unit, param)
            % 값 하나를 읽는다. 따옴표 글, #(16진수 등)은 -104, ,로 값을 더 붙이면 -108.
            value = [];
            ok = false;
            echo = sgscpi.Interpreter.echo(unit);
            first = extractBetween(param, 1, 1);
            if any(first == ["""", "'", "#"])
                obj.fail(-104, echo + ": string, block or non-decimal data not accepted");
                return
            end
            if contains(param, ",")
                obj.fail(-108, echo + ": one parameter only");
                return
            end
            word = string(regexp(char(param), '^[A-Za-z]\w*$', 'match', 'once'));   % 글자 값(없으면 "")
            [number, suffix, isNumber] = sgscpi.Interpreter.splitNumber(param);
            switch cmd.Kind
                case "bool"
                    if strlength(word) > 0 && any(upper(word) == ["ON", "OFF"])
                        value = upper(word) == "ON";
                    elseif strlength(word) > 0
                        obj.fail(-141, echo + ": ON, OFF, 1 or 0");
                        return
                    elseif ~isNumber
                        obj.fail(-104, echo + ": ON, OFF, 1 or 0");
                        return
                    elseif strlength(suffix) > 0
                        obj.fail(-138, echo);
                        return
                    else
                        number = sgscpi.Interpreter.toNumber(number, 0);
                        if number ~= 0 && number ~= 1
                            obj.fail(-224, echo + ": ON, OFF, 1 or 0");
                            return
                        end
                        value = number == 1;
                    end
                case "choice"
                    names = strjoin(cmd.Choices(2, :), ", ");
                    if strlength(word) == 0
                        obj.fail(-104, echo + ": " + names);
                        return
                    end
                    k = find(upper(word) == cmd.Choices(2, :) | upper(word) == cmd.Choices(3, :), 1);
                    if isempty(k)
                        obj.fail(-141, echo + ": " + names);
                        return
                    end
                    value = cmd.Choices(1, k);
                case "number"
                    if ~isNumber
                        obj.fail(-104, echo + ": decimal number expected");
                        return
                    end
                    exponent = 0;
                    if strlength(suffix) > 0
                        if isempty(cmd.Suffixes)
                            obj.fail(-138, echo);
                            return
                        end
                        k = find(upper(suffix) == [cmd.Suffixes.Name], 1);
                        if isempty(k)
                            obj.fail(-131, echo + ": " + strjoin([cmd.Suffixes.Name], ", "));
                            return
                        end
                        exponent = cmd.Suffixes(k).Exponent;
                    end
                    value = sgscpi.Interpreter.toNumber(number, exponent);
            end
            ok = true;
        end

        function ok = apply(obj, cmd, unit, value)
            % SgSettings에 넣는다. 거절되면 -222(범위와 함께), 그 밖의 오류는 unexpected(-200).
            try
                obj.Settings.(cmd.Setting) = value;
                ok = true;
            catch err
                if err.identifier ~= "SgSettings:range"
                    rethrow(err);
                end
                ok = obj.fail(-222, sgscpi.Interpreter.echo(unit) + ": " + ...
                    sgscpi.Interpreter.rangeText(cmd.Setting), string(err.message));
            end
        end

        function answer = query(obj, cmd)
            if cmd.Kind == "error"
                answer = obj.popError();
                return
            end
            v = obj.Settings.(cmd.Setting);
            switch cmd.Kind
                case "bool"
                    answer = string(double(v));
                case "choice"
                    answer = cmd.Choices(2, cmd.Choices(1, :) == v);
                case "number"
                    answer = string(sprintf(cmd.Format, v + 0));   % + 0: -0을 0으로
            end
        end

        function answer = popError(obj)
            if isempty(obj.ErrorQueue)
                answer = "0,""No error""";
                return
            end
            e = obj.ErrorQueue(1);
            obj.ErrorQueue(1) = [];
            answer = string(sprintf('%d,"%s"', e.Code, e.Description));
        end

        function ok = unexpected(obj, unit, err)
            % 명령을 처리하다 난 예상하지 못한 오류: -200. 알림과 명령 창에 자세히 적는다.
            ok = obj.fail(-200, sgscpi.Interpreter.echo(unit) + ": " + string(err.identifier), ...
                "예상하지 못한 오류: " + string(err.message));
            if obj.Verbose
                fprintf(2, "%s [원격 명령] %s 처리 중 오류: %s\n", string(datetime("now", "Format", "HH:mm:ss.SSS")), ...
                    unit, getReport(err, "extended", "hyperlinks", "off"));
            end
        end

        function ok = fail(obj, code, detail, reason)
            % 오류를 대기열에 넣고 알린다. 가득 찼으면 마지막 칸을 -350으로 바꾼다(SCPI). ok는 늘 false.
            if nargin < 4
                reason = "";
            end
            description = sgscpi.Interpreter.describe(code, detail);
            obj.Counts.errors = obj.Counts.errors + 1;
            if numel(obj.ErrorQueue) >= obj.QueueSize
                obj.ErrorQueue(end) = struct("Code", -350, "Description", sgscpi.Interpreter.describe(-350, ""));
            else
                obj.ErrorQueue(end + 1) = struct("Code", code, "Description", description);
            end
            if strlength(reason) == 0
                reason = description;
            end
            obj.note(sprintf("원격 명령 오류 %d: %s", code, reason));
            ok = false;
        end

        function note(obj, text)
            if isempty(obj.NoteFcn)
                return
            end
            try
                obj.NoteFcn(string(text));
            catch err
                fprintf(2, "%s [원격 명령] NoteFcn 오류: %s\n", string(datetime("now", "Format", "HH:mm:ss.SSS")), ...
                    err.message);
            end
        end
    end

    methods (Static)
        function text = echo(raw)
            % 오류 설명에 넣을 받은 명령: ASCII 글자만(다른 것은 ?, 탭은 공백, "는 '), EchoChars자까지.
            text = char(raw);
            text(text == 9) = ' ';
            text(text < 32 | text > 126) = '?';
            text(text == '"') = '''';
            limit = sgscpi.Interpreter.EchoChars;
            if numel(text) > limit
                text = [text(1:limit - 3), '...'];
            end
            text = string(text);
        end
    end

    methods (Static, Access = private)
        function tf = matchNodes(nodes, given)
            % 마디 목록(given, 대문자)이 명령의 마디(nodes)와 맞는가. [ ] 마디는 건너뛸 수 있다.
            if isempty(nodes)
                tf = isempty(given);
                return
            end
            node = nodes(1);
            tf = ~isempty(given) && (given(1) == node.Short || given(1) == node.Long) && ...
                sgscpi.Interpreter.matchNodes(nodes(2:end), given(2:end));
            if ~tf && node.Optional
                tf = sgscpi.Interpreter.matchNodes(nodes(2:end), given);
            end
        end

        function [number, suffix, isNumber] = splitNumber(param)
            % SCPI 십진수(부호, 소수점, 지수 E)와 단위. number는 struct(Mantissa, Exponent) 글자.
            % 묶음 셋이 늘 참여하게 쓴다(MATLAB은 참여하지 않은 묶음의 토큰을 빼고 돌려준다). 지수는 "e9"처럼 E를 포함
            parts = regexp(char(param), '^([+-]?(?:\d+\.?\d*|\.\d+))((?:[eE][+-]?\d+)?)\s*([A-Za-z]*)$', 'tokens', 'once');
            isNumber = ~isempty(parts);
            number = struct("Mantissa", "", "Exponent", "");
            suffix = "";
            if isNumber
                number = struct("Mantissa", string(parts{1}), "Exponent", string(parts{2}));
                suffix = string(parts{3});
            end
        end

        function value = toNumber(number, extra)
            % 지수에 extra(단위의 10의 지수)를 더해 한 번에 숫자로 바꾼다(곱하지 않음).
            exponent = 0;
            if strlength(number.Exponent) > 0
                exponent = str2double(extractAfter(number.Exponent, 1));    % "e9" -> 9
            end
            value = str2double(number.Mantissa + "e" + sprintf("%.0f", exponent + extra));
        end

        function text = rangeText(name)
            % -222의 자세한 내용: 받는 범위(ASCII).
            limit = SgSettings.Limits.(name);
            text = sprintf("%s to %s", string(limit.min), string(limit.max));
            if strlength(limit.unit) > 0
                text = text + " " + limit.unit;
            end
            if limit.integer
                text = text + ", integer";
            else
                text = text + ", step " + string(limit.step);
            end
        end

        function text = describe(code, detail)
            % 오류 설명: "<표준 글>;<자세한 내용>". ASCII, "는 ', MaxDescription자까지.
            switch code
                case -101, text = "Invalid character";
                case -102, text = "Syntax error";
                case -104, text = "Data type error";
                case -108, text = "Parameter not allowed";
                case -109, text = "Missing parameter";
                case -113, text = "Undefined header";
                case -131, text = "Invalid suffix";
                case -138, text = "Suffix not allowed";
                case -141, text = "Invalid character data";
                case -200, text = "Execution error";
                case -222, text = "Data out of range";
                case -224, text = "Illegal parameter value";
                case -350, text = "Queue overflow";
                case -363, text = "Input buffer overrun";
                otherwise, error("sgscpi:code", "모르는 오류 번호 %d", code);
            end
            if strlength(detail) > 0
                text = text + ";" + detail;
            end
            text = char(text);
            text(text < 32 | text > 126) = '?';
            text(text == '"') = '''';
            text = string(text(1:min(end, sgscpi.Interpreter.MaxDescription)));
        end
    end
end
