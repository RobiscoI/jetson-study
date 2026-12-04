classdef RawClient < handle
    % RawClient  시험용 TCP 클라이언트(MATLAB의 .NET 인터페이스, System.Net.Sockets.Socket).
    %
    %   c = RawClient(address, port)      접속한다(c.ConnectSeconds에 걸린 시간)
    %   c.sendCommand(type, seq, payload) 명령 하나를 보낸다
    %   m = c.poll()                      지금 도착한 완전한 메시지를 모두 읽어 돌려준다(막히지 않음)
    %   m = c.next()                      다음 메시지 하나(없으면 []). 나머지는 다음 next()나 poll()이 돌려준다
    %   c.shutdownSend()                  보내는 쪽만 닫는다(FIN). 받기는 계속할 수 있다
    %   tf = c.closedByPeer()             상대가 연결을 닫았는가(읽을 것이 남아 있으면 false)
    %   c.close()
    %
    % tcpclient는 받는 쪽이 읽지 않아도 MATLAB 안에서 계속 받아 두므로 TCP가 멈추지 않는다(sg-app 측정
    % pc-run-app08의 C). 이 클라이언트는 poll()을 부르지 않으면 운영체제의 수신 버퍼가 차서 보드 쪽 쓰기가
    % 멈춘다. 그래서 "표시기가 받지 못할 때"를 흉내 낼 수 있다.
    %
    % poll()이 돌려주는 메시지(struct 배열)의 필드: type, seq, payloadLen, firstSample, numCh, nSamples(DATA가 아니면
    % NaN), payload(ACK의 Payload. DATA는 KeepData가 true일 때만 IQ 바이트를 담고, 아니면 빈 값).

    properties
        KeepData (1,1) logical = false      % DATA의 Payload(IQ 바이트)도 돌려줄지
    end

    properties (SetAccess = private)
        ConnectSeconds (1,1) double = NaN
        LocalEndPoint (1,1) string = ""     % 이 클라이언트의 "주소:포트"
        ReceivedBytes (1,1) double = 0
    end

    properties (Access = private)
        Socket = []
        Pending (1,:) uint8 = uint8([])
        Inbox = struct("type", {}, "seq", {}, "payloadLen", {}, "firstSample", {}, "numCh", {}, ...
            "nSamples", {}, "payload", {})
    end

    methods
        function obj = RawClient(address, port)
            NET.addAssembly("System");
            s = System.Net.Sockets.Socket(System.Net.Sockets.AddressFamily.InterNetwork, ...
                System.Net.Sockets.SocketType.Stream, System.Net.Sockets.ProtocolType.Tcp);
            s.NoDelay = true;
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
            % 운영체제에 남은 것을 버리고 RST로 끊는다(표시기 프로세스가 죽은 경우 흉내).
            if ~isempty(obj.Socket)
                obj.Socket.LingerState = System.Net.Sockets.LingerOption(true, 0);
            end
            obj.close();
        end

        function sendCommand(obj, msgType, seq, payload)
            if nargin < 4
                payload = uint8([]);
            end
            obj.sendBytes([sdrp.packHeader(msgType, seq, numel(payload)), uint8(payload)]);
        end

        function sendBytes(obj, bytes)
            obj.Socket.Send(NET.convertArray(uint8(bytes), "System.Byte"));
        end

        function shutdownSend(obj)
            obj.Socket.Shutdown(System.Net.Sockets.SocketShutdown.Send);
        end

        function n = available(obj)
            n = double(obj.Socket.Available);
        end

        function tf = closedByPeer(obj)
            % 상대가 닫았고(FIN이나 RST) 읽을 것도 남지 않았으면 true.
            try
                tf = obj.Socket.Poll(0, System.Net.Sockets.SelectMode.SelectRead) && obj.Socket.Available == 0;
            catch
                tf = true;
            end
        end

        function messages = poll(obj)
            % 도착한 바이트를 모두 읽고, 완전한 메시지만 돌려준다. 덜 온 메시지는 다음 poll()에 이어 받는다.
            obj.receive();
            messages = obj.Inbox;
            obj.Inbox(:) = [];
        end

        function message = next(obj)
            obj.receive();
            message = [];
            if ~isempty(obj.Inbox)
                message = obj.Inbox(1);
                obj.Inbox(1) = [];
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
            messages = obj.Inbox;
            b = obj.Pending;
            offset = 0;
            total = numel(b);
            while total - offset >= 16
                if typecast(b(offset+1:offset+4), "uint32") ~= sdrp.Type.Magic
                    error("RawClient:magic", "magic이 맞지 않음(받은 %d번째 바이트부터)", offset + 1);
                end
                payloadLen = double(typecast(b(offset+13:offset+16), "uint32"));
                if total - offset < 16 + payloadLen
                    break
                end
                m.type = double(b(offset + 6));
                m.seq = double(typecast(b(offset+9:offset+12), "uint32"));
                m.payloadLen = payloadLen;
                m.firstSample = NaN;
                m.numCh = NaN;
                m.nSamples = NaN;
                m.payload = uint8([]);
                if m.type == double(sdrp.Type.Data)
                    m.firstSample = double(typecast(b(offset+17:offset+24), "uint64"));
                    m.numCh = double(typecast(b(offset+25:offset+26), "uint16"));
                    m.nSamples = double(typecast(b(offset+29:offset+32), "uint32"));
                    if obj.KeepData
                        m.payload = b(offset+33:offset+16+payloadLen);
                    end
                else
                    m.payload = b(offset+17:offset+16+payloadLen);
                end
                messages(end + 1) = m; %#ok<AGROW>
                offset = offset + 16 + payloadLen;
            end
            obj.Pending = b(offset+1:end);
            obj.Inbox = messages;
        end
    end
end
