classdef VirtualBoard < handle
    % VirtualBoard  팀 SDR ICD v1.0의 보드처럼 동작하는 TCP 서버(가상 보드).
    %
    %   board = VirtualBoard(source, bindAddress, port)
    %   board.step()     접속·끊김을 처리하고, 들어온 명령을 처리하고, 전송 중이면 보냈어야 할 DATA를 보낸다
    %   board.pump()     UDP 모드로 전송 중이면 보냈어야 할 DATA만 보낸다(그 밖에는 아무것도 하지 않음)
    %   board.close()    포트를 닫는다(연결이 있으면 끊는다)
    %   board.NoteFcn = @(text) ...   접속, 명령, 오류 알림을 받을 함수(SG 화면의 알림 칸)
    %
    % step()을 일정한 주기로 불러야 한다(timer 등). 한 번에 클라이언트 하나만 받는다.
    % source는 reset(fcHz, fsHz), step(n)(int16, n x 2), skip(n)(n개를 만들지 않고 샘플 번호만 옮김. UDP 모드의
    % 건너뜀에서만 부름)을 가진 신호 생성기다.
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
    %
    % UDP DATA(팀 ICD 확장 제안의 실험 기능, 기준: docs/proposals/sdr-icd-udp-draft.md 8절. 설계:
    % docs/aidlc/intents/261205-udp-data/construction/sg-udp/design.md):
    % - UdpAllowed가 false(기본)이면 TRANSPORT(0x13)에 -38로 답하고 지금과 같게 TCP로만 보낸다.
    % - true이면 TRANSPORT로 그 연결의 DATA 경로(DataPath)를 고른다. 다음 START부터 적용한다. UDP 소켓은 연결마다
    %   하나, (TCP 연결의 내 주소, Port)에 묶고 목적지는 (TCP 연결 상대의 IP, udp_port)뿐이다. 그 연결에 TCP
    %   keepalive(KeepAliveValues)를 켠다.
    % - UDP 모드에서는 시간에 맞춰 한 번에 UdpBurstSeconds(10 ms) 분량까지 보낸다. 직전 송신 뒤 지난 시간이 더 길면
    %   (Windows timer가 15.6 ms 단위로 도는 때) 그 시간 분량(새로 보낼 때가 된 블록 수)까지, 최대 UdpBurstMaxSeconds
    %   (20 ms) 분량(NFR-08, sg-udp 구현 질문 Q1 A, udpBurstCap). step()이 50 ms마다라 너무 성기므로 부르는 쪽이 전송
    %   동안 pump()를 짧은 주기(SgApp은 5 ms)로 부른다. UdpMaxLagSeconds보다 밀리면 한 번 분량만 남기고 건너뛰어 first_sample로 드러낸다.
    %   건너뛴 샘플은 만들지 않고 신호원의 샘플 번호만 옮겨(source.skip), first_sample이 n인 샘플이 늘 신호원의
    %   n번 샘플이게 한다(실제 보드에서 샘플을 잃은 것과 같음, 구현 질문 Q3 A). 보내다 막혀도(10035) 그 차례의
    %   나머지를 건너뛴다(이때는 만든 것을 버림).
    % - 데이터그램을 하나씩 SendTo로 보내되, 그 반복문은 .NET 안에서 돈다(System.Linq.Expressions로 한 번 컴파일한 함수,
    %   udpSendLoop). MATLAB에서 .NET을 부르는 비용(하나에 약 50 us)을 묶음마다 한 번으로 줄이려는 것이다(sg-udp 3.4 측정:
    %   111개를 MATLAB 반복 6.1 ms, .NET 안 반복 0.95 ms).
    % - 받는 쪽 포트가 닫혔다는 알림(ICMP, Receive의 10054)은 세기만 하고 계속 보낸다. 그 밖의 송신 실패는
    %   쓰기 실패처럼 연결을 닫는다. ACK(STOP, -5)로 스트림을 끝내지 않는다.

    properties (Constant)
        MaxCommandPayload = 64      % 명령의 payload_len 상한. 넘으면 연결을 닫는다
        MaxCatchUpSeconds = 0.5     % 한 번의 step()에서 만드는 양의 상한(초 분량)
        IdleCloseSeconds = 10       % 전송 중 보낸 샘플 수가 이만큼 늘지 않으면 연결을 닫는다(sg-app 설계 Q3 A)
        SendChunkBytes = 65536      % 한 번의 Send에 넘기는 최대 바이트. 운영체제가 버퍼보다 많이 받아 두지 않게 한다
        ListenBacklog = 4           % 접속을 받는 소켓의 대기열
        UdpMaxLagSeconds = 0.2      % UDP 모드에서 이만큼 넘게 밀리면 건너뛴다(SG 화면의 밀림 표시와 같은 값)
        UdpBurstMaxSeconds = 0.020  % 직전 송신 뒤 지난 시간을 따라 늘리는 한 번 분량의 최대(NFR-08, 구현 질문 Q1 A)
        UdpSendBufferBytes = 1048576    % UDP 소켓의 송신 버퍼
        % UDP 모드의 TCP keepalive [쉬는 시간 s, 간격 s, 횟수](제안 8.7). .NET Framework 4.8에는 이름이 없어 번호로 넣는다
        % (TCP_KEEPIDLE 3, TCP_KEEPINTVL 17, TCP_KEEPCNT 16. sg-udp 3.2 P2)
        KeepAliveValues = [2 1 3]
        UdpReceiveGuard = 64        % 한 번의 step()에서 UDP 소켓의 오류 알림·들어온 데이터그램을 읽는 최대 횟수
    end

    properties
        Verbose (1,1) logical = true    % 접속, 명령, 오류를 명령 창에 출력
        NoteFcn = []                    % 알림 글(string 하나)을 받을 함수(예: SG 화면의 알림 칸). 비어 있으면 명령 창에만
        % 운영체제의 송신 버퍼(SO_SNDBUF)를 START 때 DATA 몇 초 분량으로 정할지. NaN이면 운영체제 기본값을 둔다.
        % 받는 쪽이 멈췄을 때 운영체제가 받아 두는 양이 이것으로 정해진다(밀림 표시가 늦게 시작하는 만큼).
        % 기본값 0.25초는 PC 안(127.0.0.1)의 측정에서 정했다(2026-12-04, pc-run-app10. 젯슨 쪽은 아직 재지 않음).
        % 근거: docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-app/measurements.md
        SendBufferSeconds (1,1) double = 0.25
        % TRANSPORT로 UDP DATA를 고를 수 있게 할지(실험 기능, 기본 끔). 연결이 있는 동안에는 바꿀 수 없다(VirtualBoard:busy)
        UdpAllowed (1,1) logical = false
        % UDP 모드에서 한 번의 pump()·step()에 보내는 기본 상한(초). NFR-08: 10 ms. 직전 송신 뒤 지난 시간이 더 길면
        % 그 시간 분량까지(최대 UdpBurstMaxSeconds) 보낸다. 이 값을 그보다 크게 두면 이 값이 상한이다
        UdpBurstSeconds (1,1) double = 0.010
    end

    properties (SetAccess = private)
        Source
        BindAddress (1,1) string
        Port (1,1) double
        State (1,1) string = "idle"
        Config = []                 % 마지막으로 받아들인 수신 설정(sdrp.unpackConfig의 구조체)
        Stats (1,1) struct
        Peer (1,1) string = ""      % 접속한 쪽의 "주소:포트". 연결이 없으면 ""
        DataPath (1,1) string = ""  % 그 연결의 DATA 경로 "tcp" | "udp". 연결이 없으면 ""
        UdpTarget (1,1) string = "" % UDP 모드의 목적지 "주소:포트". TCP 모드이거나 연결이 없으면 ""
    end

    properties (Access = protected)
        UdpSeqStart (1,1) double = 0    % UDP DATA의 seq를 START마다 이 값부터 센다(시험에서 넘침을 보려고 바꿈)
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
        Udp = []                        % UDP 송신 소켓. 연결이 UDP를 고른 동안만
        UdpEndPoint = []                % 목적지(System.Net.IPEndPoint)
        UdpSender = []                  % 묶음을 보내는 .NET 함수(udpSendLoop)
        UdpResult = []                  % 그 결과(System.Int32[2]: 보낸 수, 오류 번호)
        UdpLastDue (1,1) double = 0     % 직전 UDP 송신 차례에 보낼 때가 된 샘플 수(상한 계산용)
        UdpSeq (1,1) double = 0         % 다음 UDP DATA의 seq
        UdpNoted (1,1) logical = false  % 이 스트림에서 "받는 쪽 포트 닫힘"을 알렸는지
        KeepAliveOn (1,1) logical = false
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
                'lastError', "", 'lagSeconds', 0, 'lastProgress', 0, 'pendingBytes', 0, ...
                'udpDatagrams', 0, 'udpSkippedSamples', 0, 'udpSkipEvents', 0, 'udpMaxBurst', 0, ...
                'udpWouldBlock', 0, 'udpPortClosed', 0, 'udpSendErrors', 0, 'udpKeepAlive', []);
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

        function set.UdpAllowed(obj, value)
            if obj.State ~= "idle" %#ok<MCSUP> 연결 상태를 보고 막는다
                error("VirtualBoard:busy", "연결이 있는 동안에는 UDP 허용을 바꿀 수 없습니다(상태 %s).", obj.State); %#ok<MCSUP>
            end
            obj.UdpAllowed = value;
        end

        function set.UdpBurstSeconds(obj, value)
            if ~(isfinite(value) && value > 0)
                error("VirtualBoard:udpBurst", "UdpBurstSeconds는 양수여야 합니다(넣은 값: %g).", value);
            end
            obj.UdpBurstSeconds = value;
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
            if ~isempty(obj.Conn) && ~isempty(obj.Udp)
                obj.readUdp();
            end
            if ~isempty(obj.Conn) && obj.State == "streaming"
                if obj.DataPath == "udp"
                    obj.sendDueUdp();
                else
                    obj.sendDue();
                end
            end
            if ~isempty(obj.Conn) && obj.State == "streaming" && ...
                    toc(obj.Clock) - obj.Stats.lastProgress >= obj.IdleCloseSeconds
                obj.closeConnection(sprintf("무응답 %g초", obj.IdleCloseSeconds), ...
                    sprintf("무응답 %g초: 연결을 닫음", obj.IdleCloseSeconds));
            end
            obj.Stats.pendingBytes = obj.queuedBytes();
        end

        function pump(obj)
            % UDP 모드로 전송 중이면 보낼 때가 된 DATA를 보낸다. 그 밖에는 아무것도 하지 않는다(접속, 명령, 끊김 확인은
            % step()이 한다). TCP로는 n_blocks를 다 보내 스트림이 끝날 때의 ACK(STOP)만 보낸다(sendDueUdp -> endStream).
            % 부르는 쪽이 UDP로 전송하는 동안 짧은 주기로 부른다.
            if ~isempty(obj.Conn) && obj.State == "streaming" && obj.DataPath == "udp"
                obj.sendDueUdp();
            end
        end
    end

    methods (Access = protected)
        function [sent, code, text] = udpSendBatch(obj, data, offset, msgBytes, count)
            % data의 offset부터 msgBytes 바이트짜리 데이터그램 count개를 차례로 UDP 목적지로 보낸다. sent는 보낸 수.
            % 실패하면 거기서 멈추고 code(Winsock 오류 번호, .NET 소켓 예외가 아니면 -1)와 글을 돌려준다. 다 보내면 code 0.
            % 반복문은 .NET 안에서 돈다(udpSendLoop). 시험의 하위 클래스가 오류를 넣으려고 바꾼다.
            result = obj.UdpResult;
            obj.UdpSender.Invoke(obj.Udp, data, int32(offset), int32(msgBytes), int32(count), obj.UdpEndPoint, result);
            sent = double(result(1));
            code = double(result(2));
            text = "";
            if code ~= 0
                text = VirtualBoard.winsockText(code);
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
            obj.DataPath = "tcp";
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
            % 지금 keepalive가 켜진 연결(TRANSPORT(UDP)가 성공했고 그 뒤 TRANSPORT(TCP)로 돌아가지 않음)이면 소켓 오류
            % 번호를 붙인다(keepalive 시간 초과 등, NFR-09 측정용).
            if obj.KeepAliveOn
                code = VirtualBoard.pendingSocketError(obj.Conn);
                if code ~= 0
                    why = sprintf("%s (소켓 오류 %d)", why, code);
                    obj.Stats.lastError = string(why);
                end
            end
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
            obj.closeUdp();         % 연결 소켓은 이미 닫혔으므로 keepalive는 끄지 않는다
            obj.KeepAliveOn = false;
            obj.Stats.udpKeepAlive = [];
            obj.DataPath = "";
        end

        %% UDP(실험 기능)
        function [ok, why] = prepareUdp(obj, udpPort)
            % TRANSPORT(UDP): 소켓이 없으면 (TCP 연결의 내 주소, Port)에 묶어 열고 keepalive를 켠다. 있으면 목적지만 바꾼다.
            % 실패하면 이번에 연 것을 닫고 앞 상태로 둔다.
            ok = false;
            why = "";
            opened = false;
            try
                if isempty(obj.Udp)
                    udp = System.Net.Sockets.Socket(System.Net.Sockets.AddressFamily.InterNetwork, ...
                        System.Net.Sockets.SocketType.Dgram, System.Net.Sockets.ProtocolType.Udp);
                    obj.Udp = udp;
                    opened = true;
                    udp.Bind(System.Net.IPEndPoint(obj.Conn.LocalEndPoint.Address, obj.Port));
                    udp.Blocking = false;
                    udp.SendBufferSize = int32(obj.UdpSendBufferBytes);
                    obj.UdpSender = VirtualBoard.udpSendLoop(udp.GetType());
                    obj.UdpResult = NET.createArray("System.Int32", 2);
                    obj.setKeepAlive(true);
                end
                endPoint = System.Net.IPEndPoint(obj.Conn.RemoteEndPoint.Address, udpPort);
            catch err
                why = VirtualBoard.errorText(err);
                if opened
                    if obj.KeepAliveOn
                        try
                            obj.setKeepAlive(false);
                        catch
                        end
                    end
                    obj.closeUdp();
                end
                return
            end
            obj.UdpEndPoint = endPoint;
            obj.UdpTarget = string(endPoint.ToString());
            ok = true;
        end

        function closeUdp(obj)
            % UDP 소켓을 닫는다. 연결이 남아 있으면(TRANSPORT(TCP)) keepalive도 끈다.
            if ~isempty(obj.Udp)
                VirtualBoard.closeSocket(obj.Udp, false);
                obj.Udp = [];
            end
            obj.UdpEndPoint = [];
            obj.UdpTarget = "";
            if obj.KeepAliveOn && ~isempty(obj.Conn)
                try
                    obj.setKeepAlive(false);
                catch
                end
            end
        end

        function setKeepAlive(obj, on)
            % 연결 소켓의 TCP keepalive를 켜거나 끈다. 켜면 KeepAliveValues를 넣고 읽어서 Stats.udpKeepAlive에 둔다.
            socketLevel = System.Net.Sockets.SocketOptionLevel.Socket;
            obj.Conn.SetSocketOption(socketLevel, System.Net.Sockets.SocketOptionName.KeepAlive, on);
            obj.KeepAliveOn = on;
            if ~on
                obj.Stats.udpKeepAlive = [];
                return
            end
            tcpLevel = System.Net.Sockets.SocketOptionLevel.Tcp;
            optType = System.Net.Sockets.SocketOptionName.KeepAlive.GetType();
            numbers = [3 17 16];    % TCP_KEEPIDLE, TCP_KEEPINTVL, TCP_KEEPCNT
            got = zeros(1, 3);
            for k = 1:3
                name = System.Enum.ToObject(optType, int32(numbers(k)));
                obj.Conn.SetSocketOption(tcpLevel, name, int32(obj.KeepAliveValues(k)));
                got(k) = double(obj.Conn.GetSocketOption(tcpLevel, name));
            end
            obj.Stats.udpKeepAlive = got;
        end

        function readUdp(obj)
            % UDP 소켓에 쌓인 것을 비운다. 받는 쪽 포트가 닫혔다는 알림(ICMP)은 Receive의 10054로 나온다(sg-udp 3.2 P4).
            % 들어온 데이터그램은 버린다.
            for guard = 1:obj.UdpReceiveGuard
                if isempty(obj.Udp) || obj.Udp.Available <= 0
                    return
                end
                buffer = NET.createArray("System.Byte", 65536);
                try
                    obj.Udp.Receive(buffer, 0, 65536, System.Net.Sockets.SocketFlags.None);
                catch err
                    code = VirtualBoard.socketError(err);
                    if code == 10054
                        obj.Stats.udpPortClosed = obj.Stats.udpPortClosed + 1;
                        obj.Stats.lastError = "받는 쪽 UDP 포트 닫힘(" + obj.UdpTarget + ")";
                        if ~obj.UdpNoted
                            obj.UdpNoted = true;
                            obj.note("받는 쪽 UDP 포트 닫힘(" + obj.UdpTarget + "): 계속 보냄");
                        end
                    elseif code == 10035
                        return
                    end
                end
            end
        end

        function handleTransport(obj, payload)
            % TRANSPORT(제안 8.1). 처음 걸린 줄의 답을 보낸다(설계 3.1 "TRANSPORT 처리"의 순서).
            msgType = sdrp.Type.Transport;
            if ~obj.UdpAllowed
                obj.ack(msgType, sdrp.Status.Enosys);   % 모르는 명령과 같다
                return
            end
            if numel(payload) ~= sdrp.Type.TransportSize
                obj.rejectTransport(sprintf("payload_len %d (8이어야 함)", numel(payload)));
                return
            end
            t = sdrp.unpackTransport(payload);
            [status, reason] = sdrp.checkTransport(t);
            if status ~= sdrp.Status.Ok
                obj.rejectTransport(reason);
                return
            end
            if obj.State == "streaming"
                obj.rejectTransport("전송 중");
                return
            end
            isUdp = t.dataTransport == double(sdrp.Type.TransportUdp);
            if isUdp && ~isempty(obj.Config)
                limit = sdrp.udpMaxPktSamples(VirtualBoard.channelCount(obj.Config));
                if obj.Config.pktSamples > limit
                    obj.rejectTransport(sprintf("pkt_samples %d가 UDP 한도 %d를 넘음", obj.Config.pktSamples, limit));
                    return
                end
            end
            if isUdp
                [ok, why] = obj.prepareUdp(t.udpPort);
                if ~ok
                    obj.note("TRANSPORT 거절: UDP 송신 준비 실패: " + why);
                    obj.Stats.lastError = "UDP 송신 준비 실패: " + why;
                    obj.ack(msgType, sdrp.Status.Eio);
                    return
                end
                obj.DataPath = "udp";
                obj.note("TRANSPORT: UDP → " + obj.UdpTarget);
            else
                obj.closeUdp();
                obj.DataPath = "tcp";
                obj.note("TRANSPORT: TCP");
            end
            obj.ack(msgType, sdrp.Status.Ok);
        end

        function rejectTransport(obj, reason)
            obj.note("TRANSPORT 거절: " + reason);
            obj.ack(sdrp.Type.Transport, sdrp.Status.Einval);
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
                    if status == sdrp.Status.Ok && obj.DataPath == "udp"
                        limit = sdrp.udpMaxPktSamples(VirtualBoard.channelCount(cfg));
                        if cfg.pktSamples > limit
                            status = sdrp.Status.Einval;
                            reason = sprintf("UDP에서는 pkt_samples가 %d 이하(받은 값 %d)", limit, cfg.pktSamples);
                        end
                    end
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
                case sdrp.Type.Transport
                    obj.handleTransport(payload);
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
            obj.Stats.udpDatagrams = 0;
            obj.Stats.udpSkippedSamples = 0;
            obj.Stats.udpSkipEvents = 0;
            obj.Stats.udpMaxBurst = 0;
            obj.Stats.udpWouldBlock = 0;
            obj.Stats.udpPortClosed = 0;
            obj.UdpSeq = obj.UdpSeqStart;
            obj.UdpNoted = false;
            obj.UdpLastDue = 0;
            obj.StreamTimer = tic;
            obj.State = "streaming";
            if obj.DataPath == "udp"
                obj.note(sprintf("START: n_blocks %d, UDP → %s", nBlocks, obj.UdpTarget));
            else
                obj.note(sprintf("START: n_blocks %d", nBlocks));
            end
        end

        function endStream(obj, why)
            obj.Stats.streamSeconds = toc(obj.StreamTimer);
            obj.State = "ready";
            text = sprintf("전송 끝(%s): 채널당 %d 샘플, %.3f s, 가장 크게 밀린 시간 %.3f s", ...
                why, obj.Stats.streamSamples, obj.Stats.streamSeconds, obj.Stats.maxLagSeconds);
            if obj.DataPath == "udp"
                text = sprintf("%s, UDP 데이터그램 %d개, 건너뜀 %d 샘플, 한 번에 최대 %d개", text, ...
                    obj.Stats.udpDatagrams, obj.Stats.udpSkippedSamples, obj.Stats.udpMaxBurst);
            end
            obj.note(text);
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

        function sendDueUdp(obj)
            % UDP 모드의 송신(설계 3.1 "UDP 송신"). 시간에 맞춰 데이터그램 하나에 DATA 하나씩 보낸다. seq는 실제로 보낸 것만
            % 세고, first_sample은 건너뛴 샘플도 센다. n_blocks는 보낸 DATA 수다.
            cfg = obj.Config;
            pkt = cfg.pktSamples;
            numCh = VirtualBoard.channelCount(cfg);
            elapsed = toc(obj.StreamTimer);
            due = floor(elapsed * cfg.fsHz);
            % 밀림: 보냈어야 할 양 - 다음에 보낼 샘플 번호(건너뛴 것 포함). 밀림이 없어도 한 주기 안팎이 나온다.
            obj.Stats.lagSeconds = max(0, due - obj.FirstSample) / cfg.fsHz;
            obj.Stats.maxLagSeconds = max(obj.Stats.maxLagSeconds, obj.Stats.lagSeconds);
            obj.Stats.streamSeconds = elapsed;
            % 한 번에 보내는 양의 상한(NFR-08, 구현 질문 Q1 A): 직전 차례 뒤 새로 보낼 때가 된 블록 수. 10 ms 분량보다 적으면
            % 10 ms 분량(밀림을 따라잡게), 20 ms 분량보다 많으면 20 ms 분량(udpBurstCap).
            cap = VirtualBoard.udpBurstCap(due, obj.UdpLastDue, cfg.fsHz, pkt, obj.UdpBurstSeconds, obj.UdpBurstMaxSeconds);
            obj.UdpLastDue = due;
            if due - obj.FirstSample > obj.UdpMaxLagSeconds * cfg.fsHz
                % 한 번 분량만 남기고 블록 단위로 건너뛴다. 건너뛴 샘플은 만들지 않고 신호원의 샘플 번호만 옮긴다
                % (first_sample n의 샘플 = 신호원의 n번 샘플, 구현 질문 Q3 A).
                skip = floor((due - obj.FirstSample - cap * pkt) / pkt) * pkt;
                if skip > 0
                    obj.Source.skip(skip);
                    obj.FirstSample = obj.FirstSample + skip;
                    obj.Stats.udpSkippedSamples = obj.Stats.udpSkippedSamples + skip;
                    obj.Stats.udpSkipEvents = obj.Stats.udpSkipEvents + 1;
                end
            end
            blocks = min(floor((due - obj.FirstSample) / pkt), cap);
            if obj.NBlocks > 0
                blocks = min(blocks, obj.NBlocks - obj.BlocksSent);
            end
            if blocks >= 1
                iq = obj.Source.step(blocks * pkt);
                if numCh == 2
                    iq = [iq, iq];   % 두 채널에 같은 신호
                end
                bytes = sdrp.packDataStream(obj.UdpSeq, obj.FirstSample, numCh, pkt, iq);
                data = NET.convertArray(bytes, "System.Byte");
                [sent, failure, text] = obj.udpSendBatch(data, 0, numel(bytes) / blocks, blocks);
                obj.FirstSample = obj.FirstSample + blocks * pkt;
                obj.UdpSeq = mod(obj.UdpSeq + sent, 2^32);
                obj.BlocksSent = obj.BlocksSent + sent;
                obj.Stats.udpDatagrams = obj.Stats.udpDatagrams + sent;
                obj.Stats.dataMessages = obj.Stats.dataMessages + sent;
                obj.Stats.streamSamples = obj.Stats.streamSamples + sent * pkt;
                obj.Stats.udpMaxBurst = max(obj.Stats.udpMaxBurst, sent);
                if sent > 0
                    obj.Stats.lastProgress = toc(obj.Clock);
                end
                if failure == 10035
                    % 지금 보낼 수 없음: 이 차례의 나머지는 건너뛴 것으로 센다(만든 것은 버림)
                    obj.Stats.udpWouldBlock = obj.Stats.udpWouldBlock + 1;
                    obj.Stats.udpSkipEvents = obj.Stats.udpSkipEvents + 1;
                    obj.Stats.udpSkippedSamples = obj.Stats.udpSkippedSamples + (blocks - sent) * pkt;
                elseif failure ~= 0
                    obj.Stats.udpSendErrors = obj.Stats.udpSendErrors + 1;
                    obj.closeConnection("UDP 송신 실패: " + text);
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

    methods (Static, Hidden)
        function cap = udpBurstCap(due, lastDue, fs, pkt, minSeconds, maxSeconds)
            % 한 번의 UDP 송신 차례에 보낼 최대 블록 수(NFR-08, sg-udp 구현 질문 Q1 A). 직전 차례(그때 보낼 때가 된 샘플
            % 수 lastDue) 뒤로 새로 보낼 때가 된 블록 수를 블록 경계로 센다. 그래서 차례마다 블록으로 자르고 남은 몫이
            % 밀림으로 쌓이지 않는다(timer가 15.6 ms마다 돌아도 밀림이 늘지 않음). 그 수가 minSeconds 분량보다 적으면
            % minSeconds 분량(밀림을 따라잡게), maxSeconds 분량보다 많으면 maxSeconds 분량으로 한다. 적어도 1.
            % 한 차례는 지난 시간 분량보다 1블록 미만 많을 수 있다(경계를 센 값). 시험에서 부르려고 드러내 둔다.
            low = max(1, floor(minSeconds * fs / pkt));
            high = max(low, floor(maxSeconds * fs / pkt));
            fresh = floor(due / pkt) - floor(lastDue / pkt);
            cap = min(max(fresh, low), high);
        end

        function f = udpSendLoop(socketType)
            % 데이터그램 묶음을 보내는 .NET 함수(System.Action`7)를 System.Linq.Expressions로 만들어 컴파일한다(컴파일러나
            % 새 파일 없이 .NET Framework만 씀). 처음 한 번만 만들고(약 65 ms) 그 뒤로는 같은 것을 돌려준다.
            % 인수: (s, data, offset, msgBytes, count, endPoint, result). C#으로 쓰면 다음과 같다.
            %   int k = 0; result[1] = 0;
            %   try { for (; k < count; k++) s.SendTo(data, offset + k * msgBytes, msgBytes, SocketFlags.None, endPoint); }
            %   catch (SocketException e) { result[1] = e.ErrorCode; } catch (Exception) { result[1] = -1; }
            %   result[0] = k;      // 보낸 수
            % 시험(U19)에서 실제 .NET 예외로 부르려고 드러내 둔다.
            persistent cached
            if ~isempty(cached)
                f = cached;
                return
            end
            NET.addAssembly("System.Core");
            X = "System.Linq.Expressions.Expression.";
            ex = @(name, varargin) feval(X + name, varargin{:});
            asm = socketType.Assembly;                                  % System.dll
            tInt = System.Type.GetType("System.Int32");
            tVoid = System.Type.GetType("System.Void");
            tBytes = System.Type.GetType("System.Byte[]");
            tEnd = asm.GetType("System.Net.EndPoint");
            tFlags = asm.GetType("System.Net.Sockets.SocketFlags");
            argTypes = NET.createArray("System.Type", 5);
            argTypes(1) = tBytes;
            argTypes(2) = tInt;
            argTypes(3) = tInt;
            argTypes(4) = tFlags;
            argTypes(5) = tEnd;
            sendTo = socketType.GetMethod("SendTo", argTypes);
            s = ex("Parameter", socketType, "s");
            data = ex("Parameter", tBytes, "data");
            offset = ex("Parameter", tInt, "offset");
            msgBytes = ex("Parameter", tInt, "msgBytes");
            count = ex("Parameter", tInt, "count");
            endPoint = ex("Parameter", tEnd, "endPoint");
            result = ex("Parameter", System.Type.GetType("System.Int32[]"), "result");
            k = ex("Variable", tInt, "k");
            zero = ex("Constant", int32(0), tInt);
            one = ex("Constant", int32(1), tInt);
            done = ex("Label", "done");
            call = ex("Call", s, sendTo, VirtualBoard.exprs(data, ex("Add", offset, ex("Multiply", k, msgBytes)), ...
                msgBytes, ex("Constant", System.Net.Sockets.SocketFlags.None, tFlags), endPoint));
            loop = ex("Loop", ex("IfThenElse", ex("LessThan", k, count), ex("Block", VirtualBoard.exprs(call, ...
                ex("AddAssign", k, one))), ex("Break", done)), done);
            errorSlot = ex("ArrayAccess", result, VirtualBoard.exprs(one));
            socketEx = ex("Parameter", asm.GetType("System.Net.Sockets.SocketException"), "e1");
            otherEx = ex("Parameter", System.Type.GetType("System.Exception"), "e2");
            catches = NET.createArray("System.Linq.Expressions.CatchBlock", 2);
            catches(1) = ex("Catch", socketEx, ex("Block", tVoid, VirtualBoard.exprs( ...
                ex("Assign", errorSlot, ex("Property", socketEx, "ErrorCode")))));
            catches(2) = ex("Catch", otherEx, ex("Block", tVoid, VirtualBoard.exprs( ...
                ex("Assign", errorSlot, ex("Constant", int32(-1), tInt)))));
            guarded = ex("TryCatch", ex("Block", tVoid, VirtualBoard.exprs(loop)), catches);
            locals = NET.createArray("System.Linq.Expressions.ParameterExpression", 1);
            locals(1) = k;
            body = ex("Block", tVoid, locals, VirtualBoard.exprs(ex("Assign", k, zero), ex("Assign", errorSlot, zero), ...
                guarded, ex("Assign", ex("ArrayAccess", result, VirtualBoard.exprs(zero)), k)));
            params = NET.createArray("System.Linq.Expressions.ParameterExpression", 7);
            params(1) = s;
            params(2) = data;
            params(3) = offset;
            params(4) = msgBytes;
            params(5) = count;
            params(6) = endPoint;
            params(7) = result;
            f = ex("Lambda", body, params).Compile();
            cached = f;
        end

        function text = winsockText(code)
            % Winsock 오류 번호의 글(운영체제 언어). -1은 소켓 예외가 아닌 .NET 예외. 시험(U19)에서 부른다.
            if code == -1
                text = "알 수 없는 .NET 예외";
                return
            end
            try
                text = string(System.Net.Sockets.SocketException(int32(code)).Message) + sprintf(" (%d)", code);
            catch
                text = sprintf("Winsock 오류 %d", code);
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
                    size = NaN;     % TRANSPORT도 여기다. 길이가 틀리면 연결을 닫지 않고 -22로 답한다(제안 8.1)
            end
        end

        function n = channelCount(cfg)
            % 전송 채널 수(ch_mask 1, 2 -> 1, 3 -> 2)
            n = 1 + (cfg.chMask == 3);
        end

        function code = pendingSocketError(sock)
            % 끊긴 연결의 오류 번호. 1바이트를 받아 보고 그 예외의 Winsock 번호를 쓴다(RST면 10054, keepalive 시간 초과도
            % 여기서 번호가 나옴). 상대가 정상으로 닫았으면(FIN) 0바이트를 받으므로 0, 소켓 예외가 아니어도 0.
            % 설계(3.3)는 SO_ERROR를 읽기로 했으나, Windows에서는 keepalive로 끊긴 뒤에도 0이 나와 바꿨다
            % (2026-12-06 젯슨 G 첫 시도, sg-udp 3.4).
            code = 0;
            try
                sock.Receive(NET.createArray("System.Byte", 1), 0, 1, System.Net.Sockets.SocketFlags.None);
            catch err
                code = max(VirtualBoard.socketError(err), 0);
            end
        end

        function a = exprs(varargin)
            % System.Linq.Expressions.Expression[]을 만든다(.NET 메서드의 params 인수에 넘기려고).
            a = NET.createArray("System.Linq.Expressions.Expression", numel(varargin));
            for k = 1:numel(varargin)
                a(k) = varargin{k};
            end
        end

        function [code, text] = socketError(err)
            % .NET 소켓 예외의 Winsock 오류 번호와 글. 소켓 예외가 아니면 -1.
            text = VirtualBoard.errorText(err);
            if isa(err, "NET.NetException") && isa(err.ExceptionObject, "System.Net.Sockets.SocketException")
                code = double(err.ExceptionObject.ErrorCode);
            else
                code = -1;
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
