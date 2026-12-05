classdef ScpiClient < handle
    % ScpiClient  시험용 원격 명령 클라이언트(MATLAB의 .NET 인터페이스, System.Net.Sockets.Socket). 줄 단위 텍스트.
    %
    %   c = ScpiClient(address, port)        접속한다(c.ConnectSeconds에 걸린 시간)
    %   c.writeLine("FREQ 1e9")              LF를 붙여 보낸다
    %   c.send(bytesOrText)                  그대로 보낸다(LF를 붙이지 않음. 막힐 수 있음)
    %   n = c.trySend(bytes)                 막히지 않게 보내고, 운영체제가 받은 바이트 수를 돌려준다
    %   lines = c.readLines()                지금 도착한 완전한 줄들(LF 뺌, string 배열). 막히지 않음
    %   tf = c.closedByPeer()                상대가 연결을 닫았는가(읽을 것이 남아 있으면 false)
    %   c.shutdownSend()                     보내는 쪽만 닫는다(FIN). 받기는 계속할 수 있다
    %   c.close(), c.closeAbruptly()         보통 닫기(FIN), RST로 끊기
    %
    % 서버의 step()은 시험이 부른다(같은 MATLAB 스레드). 그래서 이 클라이언트는 기다리지 않는다.

    properties (SetAccess = private)
        ConnectSeconds (1,1) double = NaN
        LocalEndPoint (1,1) string = ""     % 이 클라이언트의 "주소:포트"
        ReceivedBytes (1,1) double = 0
    end

    properties (Access = private)
        Socket = []
        Pending (1,:) uint8 = uint8([])
    end

    methods
        function obj = ScpiClient(address, port, options)
            arguments
                address (1,1) string
                port (1,1) double
                options.ReceiveBufferSize (1,1) double = NaN    % 운영체제의 수신 버퍼(SO_RCVBUF). NaN이면 기본값
            end
            NET.addAssembly("System");
            s = System.Net.Sockets.Socket(System.Net.Sockets.AddressFamily.InterNetwork, ...
                System.Net.Sockets.SocketType.Stream, System.Net.Sockets.ProtocolType.Tcp);
            s.NoDelay = true;
            if ~isnan(options.ReceiveBufferSize)
                s.ReceiveBufferSize = int32(options.ReceiveBufferSize);
            end
            began = tic;
            s.Connect(System.Net.IPEndPoint(System.Net.IPAddress.Parse(char(address)), port));
            obj.ConnectSeconds = toc(began);
            obj.Socket = s;
            obj.LocalEndPoint = string(s.LocalEndPoint.ToString());
        end

        function delete(obj)
            obj.close();
        end

        function close(obj)
            if ~isempty(obj.Socket)
                try
                    obj.Socket.Close();
                catch
                end
                obj.Socket = [];
            end
        end

        function closeAbruptly(obj)
            if ~isempty(obj.Socket)
                obj.Socket.LingerState = System.Net.Sockets.LingerOption(true, 0);
            end
            obj.close();
        end

        function writeLine(obj, text)
            obj.send([uint8(char(text)), uint8(10)]);
        end

        function send(obj, data)
            if ~isa(data, "uint8")
                data = uint8(char(data));
            end
            obj.Socket.Send(NET.convertArray(data, "System.Byte"));
        end

        function n = trySend(obj, bytes)
            % 비차단으로 보낸다. 운영체제가 받지 않으면 0.
            obj.Socket.Blocking = false;
            cleanup = onCleanup(@() obj.setBlocking());
            try
                n = double(obj.Socket.Send(NET.convertArray(uint8(bytes), "System.Byte"), 0, numel(bytes), ...
                    System.Net.Sockets.SocketFlags.None));
            catch err
                if isa(err, "NET.NetException") && isa(err.ExceptionObject, "System.Net.Sockets.SocketException") && ...
                        double(err.ExceptionObject.ErrorCode) == 10035
                    n = 0;
                else
                    rethrow(err);
                end
            end
        end

        function lines = readLines(obj)
            obj.receive();
            lines = strings(0, 1);
            lfs = find(obj.Pending == 10);
            if isempty(lfs)
                return
            end
            starts = [1, lfs(1:end - 1) + 1];
            for k = 1:numel(lfs)
                lines(end + 1, 1) = string(char(obj.Pending(starts(k):lfs(k) - 1))); %#ok<AGROW>
            end
            obj.Pending = obj.Pending(lfs(end) + 1:end);
        end

        function shutdownSend(obj)
            obj.Socket.Shutdown(System.Net.Sockets.SocketShutdown.Send);
        end

        function tf = closedByPeer(obj)
            try
                tf = obj.Socket.Poll(0, System.Net.Sockets.SelectMode.SelectRead) && obj.Socket.Available == 0;
            catch
                tf = true;
            end
        end
    end

    methods (Access = private)
        function receive(obj)
            n = double(obj.Socket.Available);
            if n > 0
                buffer = NET.createArray("System.Byte", n);
                got = double(obj.Socket.Receive(buffer, 0, n, System.Net.Sockets.SocketFlags.None));
                bytes = reshape(uint8(buffer), 1, []);
                obj.Pending = [obj.Pending, bytes(1:got)];
                obj.ReceivedBytes = obj.ReceivedBytes + got;
            end
        end

        function setBlocking(obj)
            if ~isempty(obj.Socket)
                try
                    obj.Socket.Blocking = true;
                catch
                end
            end
        end
    end
end
