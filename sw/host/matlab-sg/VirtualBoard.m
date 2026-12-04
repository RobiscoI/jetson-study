classdef VirtualBoard < handle
    % VirtualBoard  팀 SDR ICD v1.0의 보드처럼 동작하는 TCP 서버(가상 보드).
    %
    %   board = VirtualBoard(source, bindAddress, port)
    %   board.step()     들어온 명령을 처리하고, 전송 중이면 지금까지 보냈어야 할 DATA를 보낸다
    %   board.close()    포트를 닫는다
    %
    % step()을 일정한 주기로 불러야 한다(timer 등). 한 번에 클라이언트 하나만 받는다.
    % source는 reset(fcHz, fsHz)와 step(n)(int16, n x 2)을 가진 신호 생성기다.
    %
    % 상태(State): "idle" 대기, "unconfigured" 설정 전, "ready" 준비, "streaming" 전송 중.
    % ICD가 정하지 않은 상황의 처리는 docs/interface.md에 적었다.

    properties (Constant)
        MaxCommandPayload = 64      % 명령의 payload_len 상한. 넘으면 연결을 닫는다
        MaxCatchUpSeconds = 0.5     % 한 번의 step()에서 만드는 양의 상한(초 분량)
        WriteTimeoutSeconds = 5
    end

    properties
        Verbose (1,1) logical = true    % 접속, 명령, 오류를 명령 창에 출력
    end

    properties (SetAccess = private)
        Source
        BindAddress (1,1) string
        Port (1,1) double
        State (1,1) string = "idle"
        Config = []                 % 마지막으로 받아들인 수신 설정(sdrp.unpackConfig의 구조체)
        Stats (1,1) struct
    end

    properties (Access = private)
        Server
        RxBuffer (1,:) uint8 = uint8([])
        TxSeq (1,1) double = 0
        RxSeq (1,1) double = 0
        FirstSample (1,1) double = 0
        NBlocks (1,1) double = 0
        BlocksSent (1,1) double = 0
        StreamTimer
        SawDisconnect (1,1) logical = false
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
            obj.Stats = struct('connections', 0, 'commands', 0, 'rxSeqErrors', 0, ...
                'acks', 0, 'dataMessages', 0, 'bytesSent', 0, 'closedByBoard', 0, ...
                'streams', 0, 'streamSamples', 0, 'streamSeconds', 0, 'maxLagSeconds', 0, ...
                'lastError', "");
            obj.openServer();
        end

        function delete(obj)
            obj.close();
        end

        function close(obj)
            if ~isempty(obj.Server) && isvalid(obj.Server)
                delete(obj.Server);
            end
            obj.Server = [];
            obj.State = "idle";
        end

        function step(obj)
            if isempty(obj.Server) || ~isvalid(obj.Server)
                return
            end
            if obj.SawDisconnect || ~obj.Server.Connected
                obj.SawDisconnect = false;
                if obj.State ~= "idle"
                    obj.note("클라이언트가 연결을 끊음 (상태 " + obj.State + ")");
                    obj.toIdle();
                end
                if ~obj.Server.Connected
                    return
                end
            end
            if obj.State == "idle"
                obj.onConnect();
            end
            obj.readCommands();
            if obj.State == "streaming"
                obj.sendDue();
            end
        end
    end

    methods (Access = private)
        function openServer(obj)
            obj.Server = tcpserver(obj.BindAddress, obj.Port, ...
                "Timeout", obj.WriteTimeoutSeconds, ...
                "ConnectionChangedFcn", @(~, event) obj.onConnectionChanged(event));
        end

        function onConnectionChanged(obj, event)
            % 두 번의 step() 사이에 끊겼다가 다시 접속한 경우를 놓치지 않기 위한 표시.
            if ~event.Connected
                obj.SawDisconnect = true;
            end
        end

        function onConnect(obj)
            obj.State = "unconfigured";
            obj.Config = [];
            obj.TxSeq = 0;
            obj.RxSeq = 0;
            obj.RxBuffer = uint8([]);
            obj.Stats.connections = obj.Stats.connections + 1;
            obj.note("접속: " + string(obj.Server.ClientAddress));
        end

        function toIdle(obj)
            if obj.State == "streaming"
                obj.Stats.streamSeconds = toc(obj.StreamTimer);
            end
            obj.State = "idle";
            obj.RxBuffer = uint8([]);
            if ~obj.Server.Connected
                flush(obj.Server);
            end
        end

        function closeConnection(obj, reason)
            % tcpserver에는 클라이언트만 끊는 방법이 없어 서버를 다시 연다.
            obj.Stats.lastError = string(reason);
            obj.Stats.closedByBoard = obj.Stats.closedByBoard + 1;
            obj.note("연결을 닫음: " + string(reason));
            if obj.State == "streaming"
                obj.Stats.streamSeconds = toc(obj.StreamTimer);
            end
            delete(obj.Server);
            obj.State = "idle";
            obj.RxBuffer = uint8([]);
            obj.SawDisconnect = false;
            obj.openServer();
        end

        function ok = send(obj, bytes)
            try
                write(obj.Server, bytes, "uint8");
                obj.Stats.bytesSent = obj.Stats.bytesSent + numel(bytes);
                ok = true;
            catch err
                ok = false;
                obj.closeConnection("쓰기 실패: " + string(err.message));
            end
        end

        function ok = ack(obj, cmdType, status)
            bytes = [sdrp.packHeader(sdrp.Type.Ack, obj.TxSeq, sdrp.Type.AckSize), ...
                sdrp.packAck(cmdType, status)];
            ok = obj.send(bytes);
            if ok
                obj.TxSeq = mod(obj.TxSeq + 1, 2^32);
                obj.Stats.acks = obj.Stats.acks + 1;
            end
        end

        function readCommands(obj)
            count = obj.Server.NumBytesAvailable;
            if count > 0
                obj.RxBuffer = [obj.RxBuffer, uint8(reshape(read(obj.Server, count, "uint8"), 1, []))];
            end
            headerSize = sdrp.Type.HeaderSize;
            while obj.State ~= "idle" && numel(obj.RxBuffer) >= headerSize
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

        function beginStream(obj, nBlocks)
            obj.NBlocks = nBlocks;
            obj.BlocksSent = 0;
            obj.FirstSample = 0;
            obj.Source.reset(obj.Config.fcHz, obj.Config.fsHz);
            obj.Stats.streams = obj.Stats.streams + 1;
            obj.Stats.streamSamples = 0;
            obj.Stats.streamSeconds = 0;
            obj.Stats.maxLagSeconds = 0;
            obj.StreamTimer = tic;
            obj.State = "streaming";
            obj.note(sprintf("START: n_blocks %d", nBlocks));
        end

        function endStream(obj, why)
            obj.Stats.streamSeconds = toc(obj.StreamTimer);
            obj.State = "ready";
            obj.note(sprintf("전송 끝(%s): 채널당 %d 샘플, %.3f s, 가장 크게 밀린 시간 %.3f s", ...
                why, obj.Stats.streamSamples, obj.Stats.streamSeconds, obj.Stats.maxLagSeconds));
            obj.ack(sdrp.Type.Stop, sdrp.Status.Ok);   % 요청한 정지와 자동 종료 모두 cmd_type은 STOP
        end

        function sendDue(obj)
            cfg = obj.Config;
            pkt = cfg.pktSamples;
            numCh = 1 + (cfg.chMask == 3);
            backlog = floor(toc(obj.StreamTimer) * cfg.fsHz) - obj.FirstSample;
            obj.Stats.maxLagSeconds = max(obj.Stats.maxLagSeconds, backlog / cfg.fsHz);
            blocks = floor(backlog / pkt);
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
                if ~obj.send(bytes)
                    return
                end
                obj.TxSeq = mod(obj.TxSeq + blocks, 2^32);
                obj.FirstSample = obj.FirstSample + blocks * pkt;
                obj.BlocksSent = obj.BlocksSent + blocks;
                obj.Stats.dataMessages = obj.Stats.dataMessages + blocks;
                obj.Stats.streamSamples = obj.FirstSample;
            end
            obj.Stats.streamSeconds = toc(obj.StreamTimer);
            if obj.NBlocks > 0 && obj.BlocksSent >= obj.NBlocks
                obj.endStream("n_blocks");
            end
        end

        function note(obj, text)
            if obj.Verbose
                fprintf("%s [가상 보드] %s\n", string(datetime("now", "Format", "HH:mm:ss.SSS")), text);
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
    end
end
