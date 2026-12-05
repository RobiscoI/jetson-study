classdef ScpiServer < handle
    % ScpiServer  SG 원격 명령(SCPI 형태의 텍스트 줄)을 TCP로 받는 서버. 해석과 실행은 sgscpi.Interpreter가 한다.
    %
    %   server = ScpiServer(settings, address, port)   포트를 열고 접속을 기다린다. 열지 못하면 ScpiServer:open 오류
    %   server.step()               접속·끊김을 처리하고, 받은 줄을 실행하고, 답을 보낸다(주기마다 부름)
    %   server.disconnect(reason)   지금 연결만 닫는다(접속을 받는 소켓은 그대로. SgApp이 예상하지 못한 오류 뒤에 부름)
    %   server.close()              연결과 접속을 받는 소켓을 닫는다(delete도 같음). 여러 번 불러도 된다
    %   server.NoteFcn = @(text) ...     접속, 끊김, 오류 알림을 받을 함수(SG 화면의 알림 칸)
    %
    % settings는 화면과 같은 SgSettings다. 원격으로 바꾼 값은 SgSettings의 Changed로 화면에도 보인다.
    %
    % - 연결은 하나만 받는다. 연결이 있는 동안 온 접속은 운영체제의 대기열(ListenBacklog)에 두고(응답하지 않음),
    %   앞 연결이 끝나면 다음 step()에서 받는다(가상 보드와 같음). 새 연결은 빈 오류 대기열로 시작한다.
    % - 한 줄은 LF로 끝나고 바로 앞의 CR은 버린다. LF 없이 MaxLineBytes를 넘으면 LF가 올 때까지 버리고 -363을 넣는다.
    %   연결이 끝날 때 LF로 끝나지 않은 마지막 줄은 실행하지 않는다.
    % - step() 한 번에 읽는 양은 MaxReadBytes, 실행하는 줄은 MaxLinesPerStep까지다. 실행을 기다리는 줄이 남아 있으면
    %   새로 읽지 않는다(운영체제의 수신 버퍼가 차면 상대의 보내기가 기다린다).
    % - 답은 비차단으로 보낸다. 운영체제가 받지 못한 것은 보관했다가 다음 step()에서 먼저 보낸다. 보관한 답이
    %   MaxPendingReplyBytes를 넘으면(상대가 답을 읽지 않음) 연결을 닫는다.
    % - 시간으로 판단하는 것이 없어 step()을 부르는 주기에 기대지 않는다(무응답 닫기 없음). 주기가 짧으면 답이 빨라진다.
    % - 연결은 MATLAB의 .NET 인터페이스(System.Net.Sockets.Socket)로 만든다(VirtualBoard와 같은 방법, 설계 Q1 A).
    % 설계: docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-scpi/design.md

    properties (Constant)
        MaxLineBytes = 1024             % 한 줄(LF와 그 앞의 CR을 뺀 것)의 최대 바이트
        MaxReadBytes = 65536            % step() 한 번에 읽는 최대 바이트
        MaxLinesPerStep = 100           % step() 한 번에 실행하는 최대 줄 수
        MaxPendingReplyBytes = 65536    % 보내지 못하고 보관한 답이 이것을 넘으면 연결을 닫는다
        ListenBacklog = 4               % 접속을 받는 소켓의 대기열
    end

    properties
        Verbose (1,1) logical = true    % 접속, 끊김, 오류를 명령 창에도 출력
        NoteFcn = []                    % 알림 글(string 하나)을 받을 함수. 비어 있으면 명령 창에만
    end

    properties (SetAccess = private)
        Interpreter                     % sgscpi.Interpreter
        BindAddress (1,1) string
        Port (1,1) double
        State (1,1) string = "idle"     % "idle" 대기, "connected" 연결됨
        Peer (1,1) string = ""          % 접속한 쪽의 "주소:포트". 연결이 없으면 ""
        % 서버를 연 뒤의 누적: connections, lines, commands(질의 포함), queries, errors(대기열에 넣은 오류),
        % bytesReceived, bytesSent, closedByServer(서버가 닫은 연결), lastError(서버가 연결을 닫은 이유)
        Stats (1,1) struct
        % 지금(연결이 끝났으면 마지막) 연결의 lines, commands, queries, errors, bytesReceived, bytesSent. 접속할 때 0부터
        Session (1,1) struct
    end

    properties (Access = private)
        Listener = []                   % 접속을 받는 소켓
        Conn = []                       % 연결된 소켓
        Carry (1,:) uint8 = uint8([])   % LF를 아직 받지 못한 줄의 앞부분
        Discarding (1,1) logical = false    % 긴 줄을 LF가 올 때까지 버리는 중
        Data (1,:) uint8 = uint8([])    % 실행을 기다리는 줄들(Starts(k):Ends(k), LF 앞까지)
        Starts (1,:) double = []
        Ends (1,:) double = []
        Next (1,1) double = 1           % 다음에 실행할 줄의 번호
        TailOverrun (1,1) logical = false   % 기다리는 줄들 뒤에 -363(LF 없이 긴 줄)을 넣을 것
        TailHead (1,1) string = ""      % 그 긴 줄의 앞부분(오류 설명용)
        Outbox (1,:) uint8 = uint8([])  % 운영체제에 아직 넘기지 못한 답
    end

    methods
        function obj = ScpiServer(settings, bindAddress, port)
            arguments
                settings (1,1) SgSettings
                bindAddress (1,1) string = "127.0.0.1"
                port (1,1) double {mustBeInteger, mustBeInRange(port, 1, 65535)} = 5025
            end
            obj.Interpreter = sgscpi.Interpreter(settings);
            obj.Interpreter.NoteFcn = @(text) obj.note(text);
            obj.BindAddress = bindAddress;
            obj.Port = port;
            obj.Stats = struct('connections', 0, 'lines', 0, 'commands', 0, 'queries', 0, 'errors', 0, ...
                'bytesReceived', 0, 'bytesSent', 0, 'closedByServer', 0, 'lastError', "");
            obj.Session = ScpiServer.emptySession();
            obj.openServer();
        end

        function delete(obj)
            obj.close();
        end

        function set.NoteFcn(obj, fcn)
            if ~(isempty(fcn) || isa(fcn, "function_handle"))
                error("ScpiServer:noteFcn", "NoteFcn은 함수 핸들이나 []여야 합니다(넣은 값: %s).", class(fcn));
            end
            obj.NoteFcn = fcn;
        end

        function set.Verbose(obj, value)
            obj.Verbose = value;
            if ~isempty(obj.Interpreter) && isvalid(obj.Interpreter) %#ok<MCSUP> 해석기의 -200 출력도 같게
                obj.Interpreter.Verbose = value; %#ok<MCSUP>
            end
        end

        function close(obj)
            % 연결이 있으면 바로 끊고(RST) 접속을 받는 소켓을 닫는다.
            if ~isempty(obj.Conn)
                ScpiServer.closeSocket(obj.Conn, true);
                obj.Conn = [];
            end
            if ~isempty(obj.Listener)
                ScpiServer.closeSocket(obj.Listener, false);
                obj.Listener = [];
            end
            obj.resetConnection();
            if ~isempty(obj.Interpreter) && isvalid(obj.Interpreter)
                obj.Interpreter.NoteFcn = [];       % 해석기 -> 이 서버의 참조를 끊는다
            end
        end

        function disconnect(obj, reason)
            % 지금 연결만 닫는다(RST). 접속을 받는 소켓은 그대로라 다음 접속을 받는다. 연결이 없으면 아무것도 하지 않는다.
            arguments
                obj
                reason (1,1) string = "요청"
            end
            if ~isempty(obj.Conn)
                obj.closeConnection(reason);
            end
        end

        function step(obj)
            if isempty(obj.Listener)
                return
            end
            if isempty(obj.Conn)
                if ~obj.Listener.Poll(0, System.Net.Sockets.SelectMode.SelectRead)
                    return
                end
                try
                    conn = obj.Listener.Accept();
                catch err
                    % 대기열에서 기다리던 접속이 받기 전에 끊긴 경우 등. 다음 step()에서 다시 기다린다
                    obj.note("원격 명령 접속을 받지 못함: " + ScpiServer.errorText(err));
                    return
                end
                obj.onConnect(conn);
            end
            if ~obj.hasPending()
                obj.receive();
            end
            if ~isempty(obj.Conn)
                obj.runLines();
            end
            if ~isempty(obj.Conn)
                obj.flush();
            end
            if ~isempty(obj.Conn) && numel(obj.Outbox) > obj.MaxPendingReplyBytes
                obj.closeConnection(obj.overflowText());
            end
            if ~isempty(obj.Conn) && ~obj.hasPending() && obj.peerClosed()
                obj.dropConnection("상대가 연결을 끊음");
            end
        end
    end

    methods (Access = private)
        %% 연결
        function openServer(obj)
            NET.addAssembly("System");
            listener = System.Net.Sockets.Socket(System.Net.Sockets.AddressFamily.InterNetwork, ...
                System.Net.Sockets.SocketType.Stream, System.Net.Sockets.ProtocolType.Tcp);
            try
                listener.Bind(System.Net.IPEndPoint(System.Net.IPAddress.Parse(char(obj.BindAddress)), obj.Port));
                listener.Listen(obj.ListenBacklog);
            catch err
                listener.Close();
                error("ScpiServer:open", "%s", ScpiServer.errorText(err));
            end
            obj.Listener = listener;
        end

        function onConnect(obj, conn)
            conn.Blocking = false;
            conn.NoDelay = true;
            obj.Conn = conn;
            obj.resetConnection();
            obj.State = "connected";
            try
                obj.Peer = string(conn.RemoteEndPoint.ToString());
            catch
                obj.Peer = "?";         % 받자마자 끊긴 소켓. 다음 step()에서 끊김으로 정리된다
            end
            obj.Session = ScpiServer.emptySession();
            obj.Interpreter.clearErrors();      % 앞 연결의 오류가 다음 스크립트에 보이지 않게
            obj.Stats.connections = obj.Stats.connections + 1;
            obj.note("원격 명령 접속: " + obj.Peer);
        end

        function closed = peerClosed(obj)
            % 상대가 닫았거나(FIN) 끊었으면(RST) 읽을 수 있다고 나오고 읽을 바이트가 없다.
            try
                closed = obj.Conn.Poll(0, System.Net.Sockets.SelectMode.SelectRead) && obj.Conn.Available == 0;
            catch
                closed = true;
            end
        end

        function dropConnection(obj, why)
            % 상대가 끊은 연결을 정리한다. 운영체제에 넘긴 답은 보내고 닫는다.
            obj.note("원격 명령 끊김: " + why);
            ScpiServer.closeSocket(obj.Conn, false);
            obj.Conn = [];
            obj.resetConnection();
        end

        function closeConnection(obj, reason)
            % 서버가 연결을 닫는다(보내기 실패, 답이 쌓임, 예상하지 못한 오류). 남은 것은 버리고 바로 끊는다(RST).
            obj.Stats.closedByServer = obj.Stats.closedByServer + 1;
            obj.Stats.lastError = string(reason);
            obj.note("원격 명령 연결을 닫음: " + reason);
            ScpiServer.closeSocket(obj.Conn, true);
            obj.Conn = [];
            obj.resetConnection();
        end

        function resetConnection(obj)
            obj.State = "idle";
            obj.Peer = "";
            obj.Carry = uint8([]);
            obj.Discarding = false;
            obj.clearLines();
            obj.TailOverrun = false;
            obj.TailHead = "";
            obj.Outbox = uint8([]);
        end

        %% 받기
        function tf = hasPending(obj)
            tf = obj.Next <= numel(obj.Starts) || obj.TailOverrun;
        end

        function clearLines(obj)
            obj.Data = uint8([]);
            obj.Starts = [];
            obj.Ends = [];
            obj.Next = 1;
        end

        function receive(obj)
            try
                count = min(double(obj.Conn.Available), obj.MaxReadBytes);
                if count <= 0
                    return
                end
                buffer = NET.createArray("System.Byte", count);
                got = double(obj.Conn.Receive(buffer, 0, count, System.Net.Sockets.SocketFlags.None));
            catch err
                if ScpiServer.wouldBlock(err)
                    return
                end
                obj.dropConnection("받기 실패: " + ScpiServer.errorText(err));
                return
            end
            bytes = reshape(uint8(buffer), 1, []);
            bytes = bytes(1:got);
            obj.Stats.bytesReceived = obj.Stats.bytesReceived + got;
            obj.Session.bytesReceived = obj.Session.bytesReceived + got;
            obj.splitLines(bytes);
        end

        function splitLines(obj, bytes)
            % 받은 바이트를 줄로 나눠 실행을 기다리게 한다. LF가 없는 끝부분은 Carry에 남긴다.
            if obj.Discarding
                lf = find(bytes == 10, 1);
                if isempty(lf)
                    return              % 긴 줄의 끝(LF)이 아직 오지 않음: 모두 버린다
                end
                bytes = bytes(lf + 1:end);
                obj.Discarding = false;
            end
            data = [obj.Carry, bytes];
            lfs = find(data == 10);
            obj.clearLines();
            if isempty(lfs)
                obj.Carry = data;
            else
                obj.Data = data(1:lfs(end));
                obj.Starts = [1, lfs(1:end - 1) + 1];
                obj.Ends = lfs - 1;
                obj.Carry = data(lfs(end) + 1:end);
            end
            if numel(obj.Carry) > obj.MaxLineBytes + 1      % 끝의 CR 하나는 줄에 들지 않는다
                obj.TailOverrun = true;
                obj.TailHead = sgscpi.Interpreter.echo(char(obj.Carry(1:sgscpi.Interpreter.EchoChars + 1)));   % 잘렸음(...)이 보이게
                obj.Carry = uint8([]);
                obj.Discarding = true;
            end
        end

        function runLines(obj)
            % 기다리는 줄을 순서대로 MaxLinesPerStep개까지 실행한다.
            done = 0;
            while done < obj.MaxLinesPerStep && ~isempty(obj.Conn) && obj.hasPending()
                done = done + 1;
                obj.Stats.lines = obj.Stats.lines + 1;
                obj.Session.lines = obj.Session.lines + 1;
                before = obj.Interpreter.Counts;
                if obj.Next <= numel(obj.Starts)
                    k = obj.Next;
                    obj.Next = k + 1;
                    line = obj.Data(obj.Starts(k):obj.Ends(k));
                    if ~isempty(line) && line(end) == 13
                        line(end) = [];
                    end
                    if numel(line) > obj.MaxLineBytes
                        obj.overrun(sgscpi.Interpreter.echo(char(line(1:sgscpi.Interpreter.EchoChars + 1))));
                        reply = "";
                    else
                        reply = obj.Interpreter.execute(char(line));
                    end
                else
                    obj.TailOverrun = false;
                    obj.overrun(obj.TailHead);
                    reply = "";
                end
                obj.tally(before);
                if strlength(reply) > 0
                    obj.Outbox = [obj.Outbox, uint8(char(reply)), uint8(10)];
                    if numel(obj.Outbox) > obj.MaxPendingReplyBytes
                        obj.flush();            % 넘으면 한 번 보내 보고, 그래도 넘으면 닫는다
                        if ~isempty(obj.Conn) && numel(obj.Outbox) > obj.MaxPendingReplyBytes
                            obj.closeConnection(obj.overflowText());
                        end
                    end
                end
            end
            if ~obj.hasPending()
                obj.clearLines();
            end
        end

        function overrun(obj, head)
            obj.Interpreter.addError(-363, head + sprintf(": line longer than %d bytes", obj.MaxLineBytes), ...
                sprintf("한 줄이 %d바이트를 넘어 실행하지 않음(LF까지 버림): %s", obj.MaxLineBytes, head));
        end

        function tally(obj, before)
            % 해석기가 센 명령·질의·오류 수의 늘어난 만큼을 Stats와 Session에 더한다.
            after = obj.Interpreter.Counts;
            for name = ["commands", "queries", "errors"]
                added = after.(name) - before.(name);
                obj.Stats.(name) = obj.Stats.(name) + added;
                obj.Session.(name) = obj.Session.(name) + added;
            end
        end

        %% 보내기
        function flush(obj)
            % 보관한 답을 운영체제가 받아 주는 만큼 넘긴다(막히지 않음).
            while ~isempty(obj.Outbox) && ~isempty(obj.Conn)
                try
                    if ~obj.Conn.Poll(0, System.Net.Sockets.SelectMode.SelectWrite)
                        return
                    end
                    n = double(obj.Conn.Send(NET.convertArray(obj.Outbox, "System.Byte"), 0, numel(obj.Outbox), ...
                        System.Net.Sockets.SocketFlags.None));
                catch err
                    if ScpiServer.wouldBlock(err)
                        return
                    end
                    obj.closeConnection("보내기 실패: " + ScpiServer.errorText(err));
                    return
                end
                if n <= 0
                    return
                end
                obj.Outbox = obj.Outbox(n + 1:end);
                obj.Stats.bytesSent = obj.Stats.bytesSent + n;
                obj.Session.bytesSent = obj.Session.bytesSent + n;
            end
        end

        function text = overflowText(obj)
            text = sprintf("보낼 답이 %d바이트를 넘음(상대가 답을 읽지 않음)", obj.MaxPendingReplyBytes);
        end

        function note(obj, text)
            if obj.Verbose
                fprintf("%s %s\n", string(datetime("now", "Format", "HH:mm:ss.SSS")), text);   % 글에 "원격 명령"이 있다
            end
            if ~isempty(obj.NoteFcn)
                try
                    obj.NoteFcn(string(text));
                catch err
                    fprintf(2, "%s [원격 명령] NoteFcn 오류: %s\n", ...
                        string(datetime("now", "Format", "HH:mm:ss.SSS")), err.message);
                end
            end
        end
    end

    methods (Static, Access = private)
        function s = emptySession()
            s = struct('lines', 0, 'commands', 0, 'queries', 0, 'errors', 0, 'bytesReceived', 0, 'bytesSent', 0);
        end

        function closeSocket(sock, abortive)
            % abortive이면 운영체제에 남은 것을 버리고 RST로 끊는다. 닫는 중의 오류는 무시한다(이미 끊긴 소켓).
            try
                if abortive
                    sock.LingerState = System.Net.Sockets.LingerOption(true, 0);
                end
                sock.Close();
            catch
            end
        end

        function tf = wouldBlock(err)
            % 비차단 소켓이 지금 받거나 보낼 수 없음(WSAEWOULDBLOCK 10035). VirtualBoard와 같은 방법.
            tf = isa(err, "NET.NetException") && isa(err.ExceptionObject, "System.Net.Sockets.SocketException") && ...
                double(err.ExceptionObject.ErrorCode) == 10035;
        end

        function text = errorText(err)
            if isa(err, "NET.NetException")
                text = string(err.ExceptionObject.Message);
            else
                text = string(err.message);
            end
        end
    end
end
