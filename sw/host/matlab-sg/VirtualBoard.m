classdef VirtualBoard < handle
    % VirtualBoard  팀 SDR ICD v1.0의 보드처럼 동작하는 TCP 서버(가상 보드).
    %
    %   board = VirtualBoard(source, bindAddress, port)
    %   board.step()     접속·끊김을 처리하고, 들어온 명령을 처리하고, 전송 중이면 보냈어야 할 DATA를 보낸다
    %   board.close()    포트를 닫는다(연결이 있으면 끊는다)
    %   board.NoteFcn = @(text) ...   접속, 명령, 오류 알림을 받을 함수(SG 화면의 알림 칸)
    %
    % step()을 일정한 주기로 불러야 한다(timer 등). 한 번에 클라이언트 하나만 받는다.
    % source는 reset(fcHz, fsHz)와 step(n)(int16, n x 2)을 가진 신호 생성기다.
    %
    % 상태(State): "idle" 대기, "unconfigured" 설정 전, "ready" 준비, "streaming" 전송 중.
    % ICD가 정하지 않은 상황의 처리는 docs/interface.md에 적었다.
    %
    % 연결은 MATLAB의 .NET 인터페이스(System.Net.Sockets.Socket)로 만든다(Windows에서 확인. sg-app 구현 질문 Q1 A).
    % - 접속을 받는 소켓은 열어 둔 동안 늘 듣는다(대기열 ListenBacklog). 연결마다 따로 소켓을 쓰고, 연결이 있는
    %   동안 온 접속은 받지 않고 대기열에 둔다(응답하지 않음). 앞 연결이 끝나면 다음 step()에서 받는다.
    % - 끊기면 그 연결의 소켓을 닫는다. 연결마다 따로 받으므로 앞 연결의 입력이 다음 연결에 섞이지 않는다.
    %   상대가 보통으로 닫았어도(FIN) 아직 읽을 바이트가 있으면 그 step()에서 남은 명령을 처리하고(ACK를 보냄)
    %   다음 step()에서 닫는다. RST나 받기 실패로 끊겼으면 남은 입력은 버린다.
    % - 쓰기는 비차단이다. 운영체제가 받아 주는 만큼만(한 번에 SendChunkBytes까지) 넘기고, 남은 것은 보관했다가
    %   다음 step()에서 먼저 넘긴다. 보관한 것이 있는 동안에는 새 블록을 만들지 않는다. 바이트가 빠지거나
    %   겹치지 않는다. Stats의 "보낸" 양(bytesSent, dataMessages, streamSamples)은 운영체제에 넘긴 양이다.
    % - 전송 중 보낸 샘플 수가 IdleCloseSeconds 동안 늘지 않으면 연결을 닫는다(무응답).

    properties (Constant)
        MaxCommandPayload = 64      % 명령의 payload_len 상한. 넘으면 연결을 닫는다
        MaxCatchUpSeconds = 0.5     % 한 번의 step()에서 만드는 양의 상한(초 분량)
        IdleCloseSeconds = 10       % 전송 중 보낸 샘플 수가 이만큼 늘지 않으면 연결을 닫는다(sg-app 설계 Q3 A)
        SendChunkBytes = 65536      % 한 번의 Send에 넘기는 최대 바이트. 운영체제가 버퍼보다 많이 받아 두지 않게 한다
        ListenBacklog = 4           % 접속을 받는 소켓의 대기열
    end

    properties
        Verbose (1,1) logical = true    % 접속, 명령, 오류를 명령 창에 출력
        NoteFcn = []                    % 알림 글(string 하나)을 받을 함수(예: SG 화면의 알림 칸). 비어 있으면 명령 창에만
        % 운영체제의 송신 버퍼(SO_SNDBUF)를 START 때 DATA 몇 초 분량으로 정할지. NaN이면 운영체제 기본값을 둔다.
        % 받는 쪽이 멈췄을 때 운영체제가 받아 두는 양이 이것으로 정해진다(밀림 표시가 늦게 시작하는 만큼).
        % 기본값 0.25초는 PC 안(127.0.0.1)의 측정에서 정했다(2026-12-04, pc-run-app10. 젯슨 쪽은 아직 재지 않음).
        % 근거: docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-app/measurements.md
        SendBufferSeconds (1,1) double = 0.25
    end

    properties (SetAccess = private)
        Source
        BindAddress (1,1) string
        Port (1,1) double
        State (1,1) string = "idle"
        Config = []                 % 마지막으로 받아들인 수신 설정(sdrp.unpackConfig의 구조체)
        Stats (1,1) struct
        Peer (1,1) string = ""      % 접속한 쪽의 "주소:포트". 연결이 없으면 ""
    end

    properties (Access = private)
        Listener = []               % 접속을 받는 소켓(System.Net.Sockets.Socket)
        Conn = []                   % 연결된 소켓
        Queue = {}                  % 운영체제에 아직 넘기지 못한 것(보낼 순서대로)
        RxBuffer (1,:) uint8 = uint8([])
        TxSeq (1,1) double = 0
        RxSeq (1,1) double = 0
        FirstSample (1,1) double = 0    % 다음에 만들 샘플 번호
        NBlocks (1,1) double = 0
        BlocksSent (1,1) double = 0     % 만든 블록 수
        StreamTimer
        Clock                           % Stats.lastProgress의 기준(tic)
    end

    methods
        function obj = VirtualBoard(source, bindAddress, port)
            arguments
                source
                bindAddress (1,1) string = "127.0.0.1"
                port (1,1) double {mustBeInteger, mustBeInRange(port, 1, 65535)} = 5000
            end
            obj.Source = source;
            obj.BindAddress = bindAddress;
            obj.Port = port;
            obj.Clock = tic;
            obj.Stats = struct('connections', 0, 'commands', 0, 'rxSeqErrors', 0, ...
                'acks', 0, 'dataMessages', 0, 'bytesSent', 0, 'closedByBoard', 0, ...
                'streams', 0, 'streamSamples', 0, 'streamSeconds', 0, 'maxLagSeconds', 0, ...
                'lastError', "", 'lagSeconds', 0, 'lastProgress', 0, 'pendingBytes', 0);
            obj.openServer();
        end

        function delete(obj)
            obj.close();
        end

        function set.NoteFcn(obj, fcn)
            if ~(isempty(fcn) || isa(fcn, "function_handle"))
                error("VirtualBoard:noteFcn", "NoteFcn은 함수 핸들이나 []여야 합니다(넣은 값: %s).", class(fcn));
            end
            obj.NoteFcn = fcn;
        end

        function set.SendBufferSeconds(obj, value)
            if ~(isnan(value) || (isfinite(value) && value > 0))
                error("VirtualBoard:sendBuffer", "SendBufferSeconds는 양수나 NaN이어야 합니다(넣은 값: %g).", value);
            end
            obj.SendBufferSeconds = value;
        end

        function close(obj)
            % 연결이 있으면 바로 끊고(RST) 접속을 받는 소켓을 닫는다. 여러 번 불러도 된다.
            if ~isempty(obj.Conn)
                if obj.State == "streaming"
                    obj.Stats.streamSeconds = toc(obj.StreamTimer);
                end
                VirtualBoard.closeSocket(obj.Conn, true);
                obj.Conn = [];
            end
            if ~isempty(obj.Listener)
                VirtualBoard.closeSocket(obj.Listener, false);
                obj.Listener = [];
            end
            obj.resetConnection();
        end

        function step(obj)
            if isempty(obj.Listener)
                return
            end
            if ~isempty(obj.Conn) && obj.peerClosed()
                obj.dropConnection("클라이언트가 연결을 끊음 (상태 " + obj.State + ")");
            end
            if isempty(obj.Conn)
                if ~obj.Listener.Poll(0, System.Net.Sockets.SelectMode.SelectRead)
                    return
                end
                obj.onConnect(obj.Listener.Accept());
            end
            obj.readCommands();
            if ~isempty(obj.Conn)
                obj.flushQueue();
            end
            if ~isempty(obj.Conn) && obj.State == "streaming"
                obj.sendDue();
            end
            if ~isempty(obj.Conn) && obj.State == "streaming" && ...
                    toc(obj.Clock) - obj.Stats.lastProgress >= obj.IdleCloseSeconds
                obj.closeConnection(sprintf("무응답 %g초", obj.IdleCloseSeconds), ...
                    sprintf("무응답 %g초: 연결을 닫음", obj.IdleCloseSeconds));
            end
            obj.Stats.pendingBytes = obj.queuedBytes();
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
                error("VirtualBoard:open", "%s", VirtualBoard.errorText(err));
            end
            obj.Listener = listener;
        end

        function closed = peerClosed(obj)
            % 상대가 닫았거나(FIN) 끊었으면(RST) 읽을 수 있다고 나오고 읽을 바이트가 없다.
            try
                closed = obj.Conn.Poll(0, System.Net.Sockets.SelectMode.SelectRead) && obj.Conn.Available == 0;
            catch
                closed = true;      % 이미 끊긴 소켓(예외)도 끊김으로 본다
            end
        end

        function onConnect(obj, conn)
            conn.Blocking = false;
            conn.NoDelay = true;
            obj.Conn = conn;
            obj.Peer = string(conn.RemoteEndPoint.ToString());
            obj.State = "unconfigured";
            obj.Config = [];
            obj.TxSeq = 0;
            obj.RxSeq = 0;
            obj.RxBuffer = uint8([]);
            obj.Queue = {};
            obj.Stats.connections = obj.Stats.connections + 1;
            obj.note("접속: " + obj.Peer);
        end

        function dropConnection(obj, why)
            % 상대가 끊은 연결을 정리한다. 소켓을 닫고(남은 입력과 넘기지 못한 것도 버림) 대기로 돌아간다.
            obj.note(why);
            if obj.State == "streaming"
                obj.Stats.streamSeconds = toc(obj.StreamTimer);
            end
            VirtualBoard.closeSocket(obj.Conn, false);
            obj.Conn = [];
            obj.resetConnection();
        end

        function closeConnection(obj, reason, noteText)
            % 보드가 연결을 닫는다(형식 오류, 쓰기 실패, 무응답). 운영체제에 남은 것도 버리고 바로 끊는다(RST).
            % 접속을 받는 소켓은 그대로 두므로 다음 접속을 바로 받는다.
            if nargin < 3
                noteText = "연결을 닫음: " + string(reason);
            end
            obj.Stats.lastError = string(reason);
            obj.Stats.closedByBoard = obj.Stats.closedByBoard + 1;
            obj.note(noteText);
            if obj.State == "streaming"
                obj.Stats.streamSeconds = toc(obj.StreamTimer);
            end
            VirtualBoard.closeSocket(obj.Conn, true);
            obj.Conn = [];
            obj.resetConnection();
        end

        function resetConnection(obj)
            % 연결이 끝날 때마다 부른다. seq도 여기서 0으로 두어, 다음 연결의 처리(onConnect)가 도중에 오류로
            % 끝나도 앞 연결의 seq가 이어지지 않게 한다(ICD: seq는 연결할 때 0부터).
            obj.State = "idle";
            obj.Peer = "";
            obj.TxSeq = 0;
            obj.RxSeq = 0;
            obj.RxBuffer = uint8([]);
            obj.Queue = {};
            obj.Stats.lagSeconds = 0;
            obj.Stats.pendingBytes = 0;
        end

        %% 보내기
        function ok = enqueue(obj, bytes, msgBytes, msgSamples, firstSample)
            % 보낼 바이트를 줄 끝에 놓고 운영체제가 받아 주는 만큼 넘긴다. ok는 연결이 남아 있으면 true.
            % msgBytes가 0이면 ACK, 아니면 msgBytes 크기 DATA 메시지들(메시지마다 채널당 msgSamples 샘플).
            item = struct("Data", NET.convertArray(bytes, "System.Byte"), "Length", numel(bytes), "Offset", 0, ...
                "MsgBytes", msgBytes, "MsgSamples", msgSamples, "FirstSample", firstSample, ...
                "Stream", obj.Stats.streams, "Done", 0);
            obj.Queue{end + 1} = item;
            obj.flushQueue();
            ok = ~isempty(obj.Conn);
        end

        function flushQueue(obj)
            % 줄 앞에서부터 운영체제가 받아 주는 만큼 넘긴다. 받아 주지 않으면 이번 step()은 멈춘다(막히지 않음).
            while ~isempty(obj.Queue) && ~isempty(obj.Conn)
                if ~obj.Conn.Poll(0, System.Net.Sockets.SelectMode.SelectWrite)
                    return
                end
                item = obj.Queue{1};
                count = min(obj.SendChunkBytes, item.Length - item.Offset);
                try
                    n = double(obj.Conn.Send(item.Data, item.Offset, count, System.Net.Sockets.SocketFlags.None));
                catch err
                    if VirtualBoard.wouldBlock(err)
                        return
                    end
                    obj.closeConnection("쓰기 실패: " + VirtualBoard.errorText(err));
                    return
                end
                if n <= 0
                    return
                end
                item.Offset = item.Offset + n;
                obj.Stats.bytesSent = obj.Stats.bytesSent + n;
                if item.MsgBytes > 0
                    done = floor(item.Offset / item.MsgBytes);
                    if done > item.Done
                        obj.Stats.dataMessages = obj.Stats.dataMessages + (done - item.Done);
                        item.Done = done;
                        if item.Stream == obj.Stats.streams
                            obj.Stats.streamSamples = item.FirstSample + done * item.MsgSamples;
                            obj.Stats.lastProgress = toc(obj.Clock);
                        end
                    end
                end
                if item.Offset >= item.Length
                    obj.Queue(1) = [];
                else
                    obj.Queue{1} = item;
                end
            end
        end

        function n = queuedBytes(obj)
            n = 0;
            for k = 1:numel(obj.Queue)
                n = n + obj.Queue{k}.Length - obj.Queue{k}.Offset;
            end
        end

        function ok = ack(obj, cmdType, status)
            bytes = [sdrp.packHeader(sdrp.Type.Ack, obj.TxSeq, sdrp.Type.AckSize), ...
                sdrp.packAck(cmdType, status)];
            obj.TxSeq = mod(obj.TxSeq + 1, 2^32);
            ok = obj.enqueue(bytes, 0, 0, 0);
            if ok
                obj.Stats.acks = obj.Stats.acks + 1;
            end
        end

        %% 받기
        function readCommands(obj)
            count = obj.Conn.Available;
            if count > 0
                buffer = NET.createArray("System.Byte", count);
                try
                    got = double(obj.Conn.Receive(buffer, 0, count, System.Net.Sockets.SocketFlags.None));
                catch err
                    if VirtualBoard.wouldBlock(err)
                        return
                    end
                    obj.dropConnection("받기 실패: " + VirtualBoard.errorText(err));
                    return
                end
                bytes = reshape(uint8(buffer), 1, []);
                obj.RxBuffer = [obj.RxBuffer, bytes(1:got)];
            end
            headerSize = sdrp.Type.HeaderSize;
            while ~isempty(obj.Conn) && numel(obj.RxBuffer) >= headerSize
                try
                    header = sdrp.unpackHeader(obj.RxBuffer(1:headerSize));
                catch err
                    if startsWith(err.identifier, "sdrp:")
                        obj.closeConnection("헤더 오류: " + string(err.message));
                        return
                    end
                    rethrow(err);
                end
                expected = VirtualBoard.commandPayloadSize(header.type);
                if header.payloadLen > obj.MaxCommandPayload || ...
                        (~isnan(expected) && header.payloadLen ~= expected)
                    obj.closeConnection(sprintf("type 0x%02X의 payload_len %d가 맞지 않음", ...
                        header.type, header.payloadLen));
                    return
                end
                total = headerSize + header.payloadLen;
                if numel(obj.RxBuffer) < total
                    break   % 덜 온 명령은 다음 주기에 이어 받는다
                end
                payload = obj.RxBuffer(headerSize+1:total);
                obj.RxBuffer = obj.RxBuffer(total+1:end);
                if header.seq ~= obj.RxSeq
                    obj.Stats.rxSeqErrors = obj.Stats.rxSeqErrors + 1;
                end
                obj.RxSeq = mod(header.seq + 1, 2^32);
                obj.Stats.commands = obj.Stats.commands + 1;
                obj.handleCommand(header.type, payload);
            end
        end

        function handleCommand(obj, msgType, payload)
            switch msgType
                case sdrp.Type.Config
                    if obj.State == "streaming"
                        obj.ack(msgType, sdrp.Status.Einval);
                        return
                    end
                    cfg = sdrp.unpackConfig(payload);
                    [status, reason] = sdrp.checkConfig(cfg);
                    if status == sdrp.Status.Ok
                        obj.Config = cfg;
                        obj.State = "ready";
                        obj.note(sprintf("CONFIG: fc %.0f Hz, fs %.0f Hz, ch_mask %d, pkt_samples %d", ...
                            cfg.fcHz, cfg.fsHz, cfg.chMask, cfg.pktSamples));
                    else
                        obj.note("CONFIG 거절: " + reason);
                    end
                    obj.ack(msgType, status);
                case sdrp.Type.Start
                    if obj.State ~= "ready"
                        obj.ack(msgType, sdrp.Status.Einval);
                        return
                    end
                    nBlocks = sdrp.unpackStart(payload);
                    if obj.ack(msgType, sdrp.Status.Ok)
                        obj.beginStream(nBlocks);
                    end
                case sdrp.Type.Stop
                    if obj.State == "streaming"
                        obj.endStream("STOP");
                    else
                        obj.ack(msgType, sdrp.Status.Einval);
                    end
                otherwise
                    obj.ack(msgType, sdrp.Status.Enosys);
            end
        end

        %% 전송
        function beginStream(obj, nBlocks)
            cfg = obj.Config;
            numCh = 1 + (cfg.chMask == 3);
            if ~isnan(obj.SendBufferSeconds)
                % 운영체제가 받아 두는 양을 DATA SendBufferSeconds 분량으로 정한다(4 KB–2 GB로 자름).
                bytesPerSecond = cfg.fsHz * numCh * 4 * (1 + 32 / (cfg.pktSamples * numCh * 4));
                obj.Conn.SendBufferSize = int32(min(max(round(obj.SendBufferSeconds * bytesPerSecond), 4096), 2^31 - 1));
            end
            obj.NBlocks = nBlocks;
            obj.BlocksSent = 0;
            obj.FirstSample = 0;
            obj.Source.reset(cfg.fcHz, cfg.fsHz);
            obj.Stats.streams = obj.Stats.streams + 1;
            obj.Stats.streamSamples = 0;
            obj.Stats.streamSeconds = 0;
            obj.Stats.maxLagSeconds = 0;
            obj.Stats.lagSeconds = 0;
            obj.Stats.lastProgress = toc(obj.Clock);
            obj.StreamTimer = tic;
            obj.State = "streaming";
            obj.note(sprintf("START: n_blocks %d", nBlocks));
        end

        function endStream(obj, why)
            obj.Stats.streamSeconds = toc(obj.StreamTimer);
            obj.State = "ready";
            obj.note(sprintf("전송 끝(%s): 채널당 %d 샘플, %.3f s, 가장 크게 밀린 시간 %.3f s", ...
                why, obj.Stats.streamSamples, obj.Stats.streamSeconds, obj.Stats.maxLagSeconds));
            obj.ack(sdrp.Type.Stop, sdrp.Status.Ok);   % 요청한 정지와 자동 종료 모두 cmd_type은 STOP. 남은 DATA 뒤에 간다
        end

        function sendDue(obj)
            cfg = obj.Config;
            pkt = cfg.pktSamples;
            numCh = 1 + (cfg.chMask == 3);
            due = floor(toc(obj.StreamTimer) * cfg.fsHz);
            % 밀림: 보냈어야 할 양 - 운영체제에 넘긴 양. 밀림이 없어도 한 주기 안팎이 나온다.
            obj.Stats.lagSeconds = max(0, due - obj.Stats.streamSamples) / cfg.fsHz;
            obj.Stats.maxLagSeconds = max(obj.Stats.maxLagSeconds, obj.Stats.lagSeconds);
            obj.Stats.streamSeconds = toc(obj.StreamTimer);
            if ~isempty(obj.Queue)
                return      % 넘기지 못한 것이 있는 동안에는 새 블록을 만들지 않는다
            end
            blocks = floor((due - obj.FirstSample) / pkt);
            % 한 번에 만드는 양을 제한한다. 넘는 만큼은 버리지 않고 다음 주기에 보낸다.
            blocks = min(blocks, max(1, floor(obj.MaxCatchUpSeconds * cfg.fsHz / pkt)));
            if obj.NBlocks > 0
                blocks = min(blocks, obj.NBlocks - obj.BlocksSent);
            end
            if blocks >= 1
                iq = obj.Source.step(blocks * pkt);
                if numCh == 2
                    iq = [iq, iq];   % 두 채널에 같은 신호
                end
                bytes = sdrp.packDataStream(obj.TxSeq, obj.FirstSample, numCh, pkt, iq);
                first = obj.FirstSample;
                obj.TxSeq = mod(obj.TxSeq + blocks, 2^32);
                obj.FirstSample = obj.FirstSample + blocks * pkt;
                obj.BlocksSent = obj.BlocksSent + blocks;
                if ~obj.enqueue(bytes, numel(bytes) / blocks, pkt, first)
                    return
                end
            end
            if obj.NBlocks > 0 && obj.BlocksSent >= obj.NBlocks
                obj.endStream("n_blocks");
            end
        end

        function note(obj, text)
            if obj.Verbose
                fprintf("%s [가상 보드] %s\n", string(datetime("now", "Format", "HH:mm:ss.SSS")), text);
            end
            if ~isempty(obj.NoteFcn)
                % 받는 쪽의 오류가 접속·명령 처리를 멈추지 않게 하되, 숨기지 않고 명령 창에 알린다.
                try
                    obj.NoteFcn(string(text));
                catch err
                    fprintf(2, "%s [가상 보드] NoteFcn 오류: %s\n", ...
                        string(datetime("now", "Format", "HH:mm:ss.SSS")), err.message);
                end
            end
        end
    end

    methods (Static, Access = private)
        function size = commandPayloadSize(msgType)
            % 아는 명령의 Payload 길이. 모르는 종류는 NaN.
            switch msgType
                case sdrp.Type.Config
                    size = sdrp.Type.ConfigSize;
                case sdrp.Type.Start
                    size = sdrp.Type.StartSize;
                case sdrp.Type.Stop
                    size = 0;
                otherwise
                    size = NaN;
            end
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
            % 비차단 소켓이 지금 받거나 보낼 수 없음(WSAEWOULDBLOCK 10035). System.Net.Sockets.SocketError 열거형은
            % 같은 이름의 멤버가 있어 MATLAB에서 쓸 수 없으므로 Winsock 오류 번호로 본다.
            tf = isa(err, "NET.NetException") && isa(err.ExceptionObject, "System.Net.Sockets.SocketException") && ...
                double(err.ExceptionObject.ErrorCode) == 10035;
        end

        function text = errorText(err)
            % .NET 예외는 그 Message(한 줄)를, 아니면 MATLAB 오류 글을 돌려준다.
            if isa(err, "NET.NetException")
                text = string(err.ExceptionObject.Message);
            else
                text = string(err.message);
            end
        end
    end
end
