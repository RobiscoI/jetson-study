classdef SgApp < handle
    % SgApp  MATLAB SG 화면. SgSettings를 칸으로 바꾸고, 가상 보드(VirtualBoard)로 표시기에 IQ를 보낸다.
    %
    %   app = SgApp()                                       USB 네트워크 주소 192.168.55.100:5000에서 접속을 받는다
    %   app = SgApp(BindAddress="127.0.0.1", Port=5100)     PC 안에서 시험
    %   app.Settings.RfHz = 916e6                           명령 창이나 원격 명령으로 바꿔도 화면이 따라온다
    %   s = app.statusSnapshot()                            상태 칸과 같은 값(구조체). timer 한 주기쯤 기다린다
    %   ok = app.reopen("127.0.0.1", 5101)                  [다시 열기]와 같다. 연결이 있으면 SgApp:busy 오류
    %   app.close()                                         timer, 가상 보드의 서버, 창을 닫는다(창을 닫아도 같음)
    %
    % 이름-값 인수: BindAddress(기본 "192.168.55.100"), Port(5000), Period(timer 주기, 0.05 s), Seed(신호의 난수 씨앗, 1),
    % Visible(true. 화면 조작이 없는 시험에서는 false로 숨김), Source(시험용: SignalSource나 그 하위 클래스. 그 Settings를 쓴다),
    % ScpiAddress(원격 명령을 받는 주소, "127.0.0.1"), ScpiPort(5025. 0이면 원격 명령을 열지 않음),
    % UdpAllowed(UDP DATA를 허용할지, false), UdpPeriod(UDP 송신 timer 주기, 0.005 s).
    %
    % - UDP DATA(팀 ICD 확장 제안의 실험 기능, sg-udp 설계 3.1): "UDP 허용"(UdpAllowed, 화면의 단추)을 켜면 표시기가
    %   TRANSPORT로 고른 대로 DATA를 UDP로 보낸다. 연결이 있는 동안에는 바꿀 수 없다(SgApp:busy). UDP로 전송하는 동안만
    %   두 번째 timer(이름 SgAppUdp, UdpPeriod 주기)가 가상 보드의 pump()를 불러 시간에 맞춰 조금씩 보낸다. 켜고 끄는
    %   것은 50 ms timer가 step() 뒤에 정한다. 끄면(기본) TCP로만 보내고 지금과 같다.
    %   설계: docs/aidlc/intents/261205-udp-data/construction/sg-udp/design.md
    %
    % - 원격 명령(SCPI 형태의 텍스트 줄, ScpiServer)은 timer의 한 주기에서 가상 보드보다 먼저 처리한다. 원격으로 바꾼 값은
    %   같은 주기에 만드는 블록부터 신호에 쓰이고, Changed 듣기로 화면 칸에도 보인다. 원격 명령 처리의 예상하지 못한
    %   오류는 알림과 명령 창에 적고 원격 연결만 닫는다(가상 보드의 전송은 계속).
    %   설계: docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-scpi/design.md
    %
    % - RF 출력은 꺼진 채 시작한다(SgSettings 기본값). 칸에서 값을 확정하면 바로 SgSettings에 넣고, 거절되면 칸을
    %   되돌리고 이유를 알림 칸에 빨간 글자로 보인다. RF 주파수 칸은 MHz로 받는다.
    % - 처음에 포트를 열지 못해도 창은 뜨고 상태가 "포트 열기 실패"다. 주소와 포트를 고쳐 [다시 열기]를 누른다.
    % - 가상 보드는 공개 약속(생성 인수, step, pump, State, Config, Stats, Peer, DataPath, UdpTarget, UdpAllowed, close,
    %   NoteFcn)으로만 쓴다.
    % - 상태 칸의 밀림: 보드의 Stats.lagSeconds(보냈어야 할 양 - 운영체제에 넘긴 양)가 0.2초를 넘으면 주황 "밀림 n.n s",
    %   0.1초 아래가 1초 이어지면 지운다(sgapp.lagIndicator). 가장 크게 밀린 값은 보드의 Stats.maxLagSeconds.
    % - TickDurations: 최근 TimerFcn 실행 시간(초, 최대 TickHistory개). 막히는 시간과 한 주기의 일을 재는 데 쓴다.
    %   UdpTickDurations는 두 번째 timer(pump())의 것이다.
    % - 전송 중에 SG의 상태는 statusSnapshot()으로 읽는다. Board.Stats나 TickDurations처럼 timer 콜백이 바꾸는 속성을 바로
    %   읽으면, 읽는 사이 콜백이 끼어들어 MATLAB이 접근 위반으로 끝나거나 있어야 할 필드가 없다는 오류가 날 수 있다
    %   (README "알려진 제한").
    %   설계: docs/aidlc/intents/261230-sg-matlab-crash/construction/sg-safe-read/design.md
    % 설계: docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-app/design.md

    properties (Constant)
        NoteLines = 20          % 알림 칸에 남기는 줄 수
        StatusEvery = 5         % 상태 칸을 timer 몇 주기마다 다시 쓰는지(0.05 s x 5 = 0.25 s)
        % UDP로 전송하는 동안의 StatusEvery(0.05 s x 20 = 1 s). 화면을 다시 쓰는 동안은 UDP 송신 timer가 돌지 못해
        % (콜백은 겹치지 않음) 덜 자주 쓴다(sg-udp 구현 질문 Q2)
        UdpStatusEvery = 20
        ErrorLimit = 10         % 같은 오류가 이만큼 이어지면 timer를 멈춘다
        HistorySeconds = 12     % 전송 속도(최근 1초, 10초 평균) 계산에 남기는 기록의 길이
        TickHistory = 2000      % TickDurations에 남기는 TimerFcn 실행 시간의 수
        WindowWant = [100 60 900 900]   % 창의 원하는 위치 [x y w h]. 화면이 작으면 sgapp.fitWindow가 줄인다
        NotesHeight = 150       % 창 높이를 줄였을 때 알림 칸의 높이(창 안을 스크롤). 줄이지 않았으면 남는 높이를 쓴다
    end

    properties
        Verbose (1,1) logical = true    % 가상 보드의 알림과 timer 오류를 명령 창에도 출력한다
        % "UDP 허용"(화면의 단추와 같음). 가상 보드에 넘기고, 다시 열 때도 넘긴다. 연결이 있으면 바꿀 수 없다(SgApp:busy)
        UdpAllowed (1,1) logical = false
    end

    properties (SetAccess = private)
        Settings                % SgSettings. 화면과 원격 명령(sg-scpi)이 함께 바꾼다
        Source                  % SignalSource
        Board = []              % VirtualBoard. 포트를 열지 못했으면 []. reopen하면 새 객체가 된다
        BindAddress (1,1) string    % 가상 보드가 접속을 받는(열지 못했으면 받으려 한) 주소
        Port (1,1) double
        Figure = []             % uifigure
        Controls = struct()     % 화면 부품(시험과 조작 스크립트용). 설정 칸의 이름은 SgSettings의 이름과 같다
        TickDurations (1,:) double = []     % 최근 TimerFcn 실행 시간(초, 오래된 것부터, 최대 TickHistory개)
        Scpi = []               % ScpiServer(원격 명령). ScpiPort가 0이거나 열지 못했으면 []
        ScpiAddress (1,1) string    % 원격 명령을 받는(열지 못했으면 받으려 한) 주소
        ScpiPort (1,1) double       % 0이면 원격 명령을 열지 않음
        UdpPeriod (1,1) double = 0.005      % UDP 송신 timer(SgAppUdp)의 주기(초)
        UdpTickDurations (1,:) double = []  % 최근 UDP 송신 timer의 TimerFcn(pump()) 실행 시간(초, 최대 TickHistory개)
        SnapshotTimeouts (1,1) double = 0   % statusSnapshot()이 timer가 도는데도 답을 받지 못해 바로 계산한 횟수
    end

    properties (Access = private)
        Ticker = []
        UdpTicker = []          % UDP로 전송하는 동안만 도는 두 번째 timer(SgAppUdp)
        UdpErrorText (1,1) string = ""      % 두 번째 timer의 같은 오류가 이어진 횟수(ErrorText, ErrorRun과 따로 셈)
        UdpErrorRun (1,1) double = 0
        Listener = []
        Notes (:,1) string = strings(0, 1)
        InputError (1,1) string = ""
        TickCount (1,1) double = 0
        Clock
        % 전송 속도 기록(Stream: 스트림 번호, T: 시각, N: 보낸 수)과 밀림 표시(Stream, State). timer와 앞쪽 코드가 함께
        % 고칠 수 있으므로 한 문장으로 읽고 한 문장으로 쓴다(updateRates, updateLag).
        Rates (1,1) struct = struct("Stream", NaN, "T", zeros(1, 0), "N", zeros(1, 0))
        ClipState
        Lag (1,1) struct = struct("Stream", NaN, "State", sgapp.lagIndicator())
        ErrorText (1,1) string = ""
        ErrorRun (1,1) double = 0
        Halted (1,1) logical = false
        Last = struct()
        Request = []            % statusSnapshot()의 답을 기다리는 sgapp.StatusRequest(Next로 이어짐). timer는 읽기만 한다
        RestLimit (1,1) double = 400        % askTimer가 RestSeconds씩 쉬는 횟수의 한도(생성자가 주기를 보고 늘린다)
        Closed (1,1) logical = false
        ScpiFailed (1,1) logical = false    % 원격 명령의 포트를 열지 못함
    end

    properties (Constant, Access = private)
        NumberNames = ["LevelDbfs", "SymbolRate", "Rolloff", "ModFreqHz", "AmDepthPercent", "FmDeviationHz", "SnrDb"]
        NumberFormats = ["%.1f", "%.0f", "%.2f", "%.0f", "%.0f", "%.0f", "%.1f"]
        WaveformLabels = ["CW", "디지털 변조", "AM", "FM", "잡음만"]
        ModulationLabels = ["BPSK", "QPSK", "8PSK", "16QAM", "64QAM"]
        ConfigNames = ["Center", "Rate", "Channels", "Bandwidth", "Gain", "Packet"]
        RestSeconds = 0.005     % askTimer가 한 번에 쉬는 시간
        Red = [0.80 0.10 0.10]
        Orange = [0.85 0.45 0.00]
        Black = [0 0 0]
        Green = [0.20 0.65 0.30]
        Gray = [0.88 0.88 0.88]
    end

    methods
        function obj = SgApp(options)
            arguments
                options.BindAddress (1,1) string = "192.168.55.100"
                options.Port (1,1) double {mustBeInteger, mustBeInRange(options.Port, 1, 65535)} = 5000
                options.Period (1,1) double {mustBePositive} = 0.05
                options.Seed (1,1) double {mustBeInteger, mustBeNonnegative} = 1
                options.Visible (1,1) logical = true
                options.Source = []
                options.ScpiAddress (1,1) string = "127.0.0.1"
                options.ScpiPort (1,1) double {mustBeInteger, mustBeInRange(options.ScpiPort, 0, 65535)} = 5025
                options.UdpAllowed (1,1) logical = false
                options.UdpPeriod (1,1) double {mustBePositive} = 0.005
            end
            if isempty(options.Source)
                obj.Settings = SgSettings();
                obj.Source = SignalSource(obj.Settings, Seed = options.Seed);
            else
                if ~isa(options.Source, "SignalSource")
                    error("SgApp:source", "Source는 SignalSource나 그 하위 클래스여야 합니다(넣은 값: %s).", ...
                        class(options.Source));
                end
                obj.Source = options.Source;
                obj.Settings = options.Source.Settings;
            end
            obj.Clock = tic;
            obj.ClipState = sgapp.clipIndicator();
            obj.BindAddress = options.BindAddress;
            obj.Port = options.Port;
            obj.ScpiAddress = options.ScpiAddress;
            obj.ScpiPort = options.ScpiPort;
            obj.UdpAllowed = options.UdpAllowed;    % 보드가 없을 때라 값만 둔다(openBoard가 넘김)
            obj.UdpPeriod = options.UdpPeriod;
            obj.RestLimit = max(obj.RestLimit, ceil(4 * options.Period / obj.RestSeconds));     % 주기가 길면 네 주기만큼
            obj.buildUi(options.Visible);
            obj.Listener = listener(obj.Settings, "Changed", @(~, ~) obj.refreshFields());
            obj.refreshFields();
            obj.openBoard(options.BindAddress, options.Port);   % 실패해도 창은 남긴다("포트 열기 실패")
            obj.openScpi();                                     % 실패해도 창은 남긴다(원격 명령 줄 "포트 열기 실패")
            obj.refreshStatus();
            % 두 번째 timer는 만들어만 둔다. UDP로 전송하는 동안만 50 ms timer가 켠다(syncUdpTimer).
            obj.UdpTicker = timer("Name", "SgAppUdp", "ExecutionMode", "fixedRate", "Period", options.UdpPeriod, ...
                "BusyMode", "drop", "TimerFcn", @(~, ~) obj.onUdpTick(), ...
                "ErrorFcn", @(~, event) obj.onTimerFault(event));
            obj.Ticker = timer("Name", "SgApp", "ExecutionMode", "fixedRate", "Period", options.Period, ...
                "BusyMode", "drop", "TimerFcn", @(~, ~) obj.onTick(), ...
                "ErrorFcn", @(~, event) obj.onTimerFault(event));
            start(obj.Ticker);
        end

        function delete(obj)
            obj.close();
        end

        function close(obj)
            % timer를 멈추고, 설정 듣기를 끝내고, 가상 보드와 원격 명령의 서버와 창을 닫는다. 여러 번 불러도 된다.
            if obj.Closed
                return
            end
            obj.Closed = true;
            for t = {obj.Ticker, obj.UdpTicker}
                if ~isempty(t{1}) && isvalid(t{1})
                    stop(t{1});
                    delete(t{1});
                end
            end
            obj.Ticker = [];
            obj.UdpTicker = [];
            if ~isempty(obj.Listener) && isvalid(obj.Listener)
                delete(obj.Listener);
            end
            obj.Listener = [];
            obj.closeBoard();
            obj.closeScpi();
            if obj.hasUi()
                delete(obj.Figure);
            end
            obj.Figure = [];
        end

        function ok = reopen(obj, address, port)
            % [다시 열기]와 같다. 서버를 닫고 address:port로 연다. 열 수 없으면 알림에 이유를 적고 이전 주소로
            % 다시 연다. 이전 주소도 열 수 없으면 "포트 열기 실패"로 둔다. ok는 새 주소로 열었으면 true.
            % 연결이 있으면(상태가 "대기"가 아니면) SgApp:busy 오류. reopen 뒤에는 Board가 새 객체다.
            arguments
                obj
                address (1,1) string
                port (1,1) double {mustBeInteger, mustBeInRange(port, 1, 65535)}
            end
            obj.mustBeOpen();
            if obj.isBusy()
                error("SgApp:busy", "연결이 있는 동안에는 주소와 포트를 바꿀 수 없습니다(지금 상태: %s).", ...
                    sgapp.statusText(obj.Board.State));
            end
            previous = {obj.BindAddress, obj.Port};
            obj.closeBoard();
            ok = obj.openBoard(address, port);
            if ok
                obj.addNote(sprintf("포트를 열었습니다: %s:%d", address, port));
            elseif obj.openBoard(previous{:})
                obj.addNote(sprintf("이전 주소로 다시 열었습니다: %s:%d", previous{:}));
            end
            obj.showAddress();
            obj.refreshStatus();
        end

        function s = statusSnapshot(obj)
            % 상태 칸과 같은 값을 SG의 timer가 다음 주기의 끝에 계산해 돌려준다(화면도 함께 다시 쓴다). 그래서 timer 한
            % 주기(0.05 s)쯤 기다린다. 부른 쪽이 바로 계산하지 않는 까닭: timer 콜백은 실행 중인 코드의 문장 사이에도
            % 끼어들고, 앞쪽 코드가 읽는 구조체 속성을 콜백이 바꾸면 MATLAB이 접근 위반으로 끝나거나 있어야 할 필드가
            % 없다는 오류가 난다. timer 콜백 안에서 부르거나 timer가 돌지 않으면 바로 계산한다(겹칠 콜백이 없음).
            % timer가 도는데도 끝내 답이 없으면(RestLimit) 그만 기다리고 바로 계산한다. 겹칠 수 있는 길이므로
            % SnapshotTimeouts에 센다. 필드:
            %   State(화면의 연결 상태 글자), BoardState(VirtualBoard.State, 포트가 없으면 ""), PortOpen, Halted,
            %   BindAddress, Port, Peer(접속한 쪽 "주소:포트", 연결이 없으면 ""), Rf, Rate1·Rate10(S/s, 없으면 NaN),
            %   RateText, Rate10Text, Lag("밀림 n.n s" | "" | 전송 중이 아니면 "-"), LagSeconds(보드의 Stats.lagSeconds,
            %   전송 중이 아니면 NaN), LagMaxText("가장 크게 밀린 값 n.n s" | ""),
            %   Clip("클리핑" | "" | "수신 설정 없음"), ClippedTotal(전송 중이 아니면 NaN), ClipCountText,
            %   OutOfBand, RateMismatch(경고 글, 없으면 ""), SentSamples, StreamSeconds, SentText, StreamTimeText,
            %   Config(전송 중이면 VirtualBoard.Config, 아니면 []), ConfigText, InputError, Notes(오래된 것부터),
            %   Scpi(원격 명령 줄의 글자), ScpiState("off" | "noport" | "idle" | "connected"), ScpiPeer,
            %   ScpiCommands·ScpiErrors(지금 연결에서 센 명령 수와 오류 수, 연결이 없으면 NaN),
            %   UdpAllowed, DataPath(VirtualBoard.DataPath: "" | "tcp" | "udp"), DataPathText(전송 방식 줄의 글자),
            %   UdpDatagrams·UdpSkipped(이 스트림에서 UDP로 보낸 DATA 수와 건너뛴 샘플 수, UDP가 아니면 NaN),
            %   UdpText·UdpSkipText(UDP 송신 줄의 두 칸, sgapp.transportText)
            % 수신 설정과 경고 세 칸은 전송 중에만 값이 있다(설계: START 전이면 "없음", "수신 설정 없음").
            obj.mustBeOpen();
            if ~SgApp.inTimerCallback()
                [answered, s] = obj.askTimer();
                if answered
                    return
                end
                obj.mustBeOpen();       % 기다리는 동안 창이 닫혔을 수 있다
            end
            obj.refreshStatus();
            s = obj.Last;
        end

        function set.UdpAllowed(obj, value)
            % 연결이 있으면 SgApp:busy 오류(가상 보드도 바꾸지 않음). 보드가 있으면 그 값도 바꾸고 단추를 맞춘다.
            if ~isempty(obj.Board) && isvalid(obj.Board) %#ok<MCSUP> 가상 보드에 같은 값을 준다
                if obj.Board.State ~= "idle" %#ok<MCSUP>
                    error("SgApp:busy", "연결이 있는 동안에는 UDP 허용을 바꿀 수 없습니다(지금 상태: %s).", ...
                        sgapp.statusText(obj.Board.State)); %#ok<MCSUP>
                end
                obj.Board.UdpAllowed = value; %#ok<MCSUP>
            end
            obj.UdpAllowed = value;
            obj.showUdpAllowed();
        end

        function set.Verbose(obj, value)
            obj.Verbose = value;
            if ~isempty(obj.Board) && isvalid(obj.Board) %#ok<MCSUP> 보드에도 같은 값을 준다
                obj.Board.Verbose = value; %#ok<MCSUP>
            end
            if ~isempty(obj.Scpi) && isvalid(obj.Scpi) %#ok<MCSUP> 원격 명령에도 같은 값을 준다
                obj.Scpi.Verbose = value; %#ok<MCSUP>
            end
        end
    end

    methods (Access = private)
        %% 가상 보드
        function ok = openBoard(obj, address, port)
            % address:port에 가상 보드를 연다. 실패하면 알림에 이유를 적고 false(주소와 포트는 그대로 둔다).
            try
                board = VirtualBoard(obj.Source, address, port);
            catch err
                obj.addNote(sprintf("포트 열기 실패(%s:%d): %s", address, port, SgApp.firstLine(err.message)));
                ok = false;
                return
            end
            board.Verbose = obj.Verbose;
            board.UdpAllowed = obj.UdpAllowed;      % 새 보드는 대기 상태라 바꿀 수 있다
            board.NoteFcn = @(text) obj.addNote(text);
            obj.Board = board;
            obj.BindAddress = address;
            obj.Port = port;
            ok = true;
        end

        function closeBoard(obj)
            % 먼저 Board를 비운다. 닫는 동안 timer가 끼어들어도 지운 객체를 부르지 않게 하려는 것이다.
            board = obj.Board;
            obj.Board = [];
            obj.syncUdpTimer();             % 보드가 없으면 두 번째 timer는 멈춘다
            if ~isempty(board) && isvalid(board)
                board.NoteFcn = [];
                delete(board);              % VirtualBoard.delete가 서버를 닫는다
            end
        end

        function busy = isBusy(obj)
            busy = ~isempty(obj.Board) && isvalid(obj.Board) && obj.Board.State ~= "idle";
        end

        %% 원격 명령 (sg-scpi)
        function openScpi(obj)
            % ScpiAddress:ScpiPort에 원격 명령 서버를 연다. ScpiPort가 0이면 열지 않는다. 실패하면 알림에 이유를 적는다.
            if obj.ScpiPort == 0
                return
            end
            try
                server = ScpiServer(obj.Settings, obj.ScpiAddress, obj.ScpiPort);
            catch err
                obj.ScpiFailed = true;
                obj.addNote(sprintf("원격 명령 포트 열기 실패(%s:%d): %s", obj.ScpiAddress, obj.ScpiPort, ...
                    SgApp.firstLine(err.message)));
                return
            end
            server.Verbose = obj.Verbose;
            server.NoteFcn = @(text) obj.addNote(text);
            obj.Scpi = server;
        end

        function closeScpi(obj)
            % 먼저 Scpi를 비운다(닫는 동안 timer가 끼어들어도 지운 객체를 부르지 않게).
            server = obj.Scpi;
            obj.Scpi = [];
            if ~isempty(server) && isvalid(server)
                server.NoteFcn = [];
                delete(server);             % ScpiServer.delete가 연결과 서버를 닫는다
            end
        end

        function stepScpi(obj)
            % 원격 명령을 처리한다. 예상하지 못한 오류는 알림과 명령 창에 적고 원격 연결만 닫는다(설계 3.1 "상태와 제어").
            if isempty(obj.Scpi) || ~isvalid(obj.Scpi)
                return
            end
            try
                obj.Scpi.step();
            catch err
                obj.addNote("원격 명령 처리 오류: " + SgApp.firstLine(err.message));
                if obj.Verbose
                    fprintf(2, "%s [SG 화면] 원격 명령 처리 오류: %s\n", string(datetime("now", "Format", "HH:mm:ss.SSS")), ...
                        getReport(err, "extended", "hyperlinks", "off"));
                end
                try
                    obj.Scpi.disconnect("예상하지 못한 오류");
                catch
                end
            end
        end

        function s = scpiStatus(obj)
            % 원격 명령 줄의 값(statusSnapshot의 Scpi* 필드).
            s = struct("State", "off", "Peer", "", "Commands", NaN, "Errors", NaN);
            if ~isempty(obj.Scpi) && isvalid(obj.Scpi)
                s.State = obj.Scpi.State;
                if s.State == "connected"
                    s.Peer = obj.Scpi.Peer;
                    s.Commands = obj.Scpi.Session.commands;
                    s.Errors = obj.Scpi.Session.errors;
                end
            elseif obj.ScpiFailed
                s.State = "noport";
            end
            if s.State == "connected"
                s.Text = sgapp.scpiText(s.State, Peer = s.Peer, Commands = s.Commands, Errors = s.Errors);
            else
                s.Text = sgapp.scpiText(s.State, Address = obj.ScpiAddress, Port = obj.ScpiPort);
            end
        end

        function mustBeOpen(obj)
            if obj.Closed
                error("SgApp:closed", "닫힌 SG 화면입니다. 새로 SgApp()을 실행하세요.");
            end
        end

        %% timer
        function onTick(obj)
            began = tic;
            obj.stepScpi();             % 원격 명령을 먼저: 바꾼 값이 이 주기에 만드는 블록부터 쓰인다(따로 오류 처리)
            try
                if ~isempty(obj.Board) && isvalid(obj.Board)
                    obj.Board.step();
                end
                udp = obj.syncUdpTimer();
                obj.TickCount = obj.TickCount + 1;
                every = obj.StatusEvery;
                if udp
                    every = obj.UdpStatusEvery;
                end
                if mod(obj.TickCount, every) == 0
                    obj.refreshStatus();
                end
                obj.ErrorRun = 0;
                obj.ErrorText = "";
            catch err
                obj.onTickError(err);
            end
            obj.serveRequests();        % 맨 끝에: 이 주기까지의 상태를 돌려준다
            obj.TickDurations(end + 1) = toc(began);
            if numel(obj.TickDurations) > obj.TickHistory
                obj.TickDurations(1) = [];
            end
        end

        function [answered, s] = askTimer(obj)
            % statusSnapshot()의 값을 timer에 부탁하고 받을 때까지 쉰다. timer가 돌지 않거나 한도까지 답이 없으면
            % answered가 false다. 계산이 낸 오류는 여기서 다시 낸다.
            % - 앞쪽 코드는 상자(StatusRequest)를 만들어 Request에 걸고, timer(serveRequests)는 상자를 채우기만 한다.
            %   앞쪽은 Done이 켜진 뒤에만 연다.
            % - 기다리는 동안 다른 콜백(단추, afterEach 등)이 또 부르면 그 상자가 앞에 걸린다(Next). timer는 걸린 것을
            %   모두 채운다.
            % - 한도(RestLimit)는 멈춰 서지 않으려고 둔다. timer가 도는데 한도로 빠져 바로 계산하면 겹칠 수 있으므로 넉넉히
            %   잡는다: 콜백이 몰리면 MATLAB의 모든 timer가 0.3–0.9초 함께 멈추는 구간이 있다(2026-12-30). 400번이면 한
            %   번에 5–16 ms라 약 2–6초다. 지난 시간이 아니라 쉰 횟수로 세는 까닭은, 다른 콜백이 오래 붙잡으면 timer도
            %   그동안 돌지 못하기 때문이다. 한도로 빠진 횟수는 SnapshotTimeouts에 남긴다.
            s = struct();
            ticker = obj.Ticker;
            r = sgapp.StatusRequest();
            r.Next = obj.Request;
            obj.Request = r;
            left = obj.RestLimit;
            while ~r.Done && left > 0 && SgApp.isRunning(ticker)
                pause(obj.RestSeconds);     % 쉬어야 timer가 돈다
                left = left - 1;
            end
            obj.Request = r.Next;
            answered = r.Done;
            if ~answered
                if SgApp.isRunning(ticker)
                    obj.SnapshotTimeouts = obj.SnapshotTimeouts + 1;
                end
                return
            end
            if ~isempty(r.Error)
                rethrow(r.Error);
            end
            s = r.Value;
        end

        function serveRequests(obj)
            % 기다리는 요청(askTimer)이 있으면 상태를 한 번 계산해 모두 채운다. 채운 상자(Done)는 다시 만지지 않는다.
            % 계산이 낸 오류는 부른 쪽으로 보낸다(timer의 오류로 세지 않음).
            r = obj.Request;
            if isempty(r) || r.Done
                return                  % 걸린 상자는 새것부터 이어지므로, 첫 상자를 채웠으면 나머지도 채운 것이다
            end
            value = [];
            fault = [];
            try
                obj.refreshStatus();
                value = obj.Last;
            catch err
                fault = err;
            end
            while ~isempty(r) && ~r.Done
                r.Value = value;
                r.Error = fault;
                r.Done = true;
                r = r.Next;
            end
        end

        function onTickError(obj, err, udp)
            % 예상하지 못한 오류: 알림에 적고 다음 주기에 계속한다. 같은 오류가 ErrorLimit번 이어지면 두 timer를 모두
            % 멈춘다. udp가 true이면 두 번째 timer(pump())의 오류다. 이어진 횟수는 timer마다 따로 센다(한 timer가
            % 성공해도 다른 timer의 횟수를 지우지 않게).
            if nargin < 3
                udp = false;
            end
            key = string(err.identifier) + " " + string(err.message);
            if udp
                [obj.UdpErrorText, obj.UdpErrorRun] = SgApp.countError(obj.UdpErrorText, obj.UdpErrorRun, key);
                run = obj.UdpErrorRun;
                what = "UDP 송신 ";
            else
                [obj.ErrorText, obj.ErrorRun] = SgApp.countError(obj.ErrorText, obj.ErrorRun, key);
                run = obj.ErrorRun;
                what = "";
            end
            obj.addNote(sprintf("%s오류(%d번 연속): %s", what, run, SgApp.firstLine(err.message)));
            if obj.Verbose
                fprintf(2, "%s [SG 화면] %stimer 오류(%d번 연속): %s\n", ...
                    string(datetime("now", "Format", "HH:mm:ss.SSS")), what, run, ...
                    getReport(err, "extended", "hyperlinks", "off"));
            end
            if run >= obj.ErrorLimit
                obj.Halted = true;
                obj.stopTimers();           % timer의 콜백 안에서 불러도 된다
                obj.addNote(sprintf("같은 오류가 %d번 이어져 timer를 멈춤(창은 남김)", run));
                obj.refreshStatus();
            end
        end

        function onTimerFault(obj, event)
            % TimerFcn 밖의 오류로 timer가 멈췄을 때. TimerFcn 안의 오류는 onTickError가 받는다. 두 timer를 모두 멈춘다.
            obj.Halted = true;
            obj.stopTimers();
            obj.addNote("timer가 오류로 멈춤: " + SgApp.firstLine(event.Data.message));
            obj.refreshStatus();
        end

        function stopTimers(obj)
            for t = {obj.Ticker, obj.UdpTicker}
                if ~isempty(t{1}) && isvalid(t{1})
                    stop(t{1});
                end
            end
        end

        %% UDP 송신 timer (sg-udp)
        function onUdpTick(obj)
            % 두 번째 timer: UDP로 전송 중이면 보낼 때가 된 DATA를 보낸다(VirtualBoard.pump).
            began = tic;
            try
                board = obj.Board;
                if ~isempty(board) && isvalid(board)
                    board.pump();
                end
                obj.UdpErrorRun = 0;
                obj.UdpErrorText = "";
            catch err
                obj.onTickError(err, true);
            end
            obj.UdpTickDurations(end + 1) = toc(began);
            if numel(obj.UdpTickDurations) > obj.TickHistory
                obj.UdpTickDurations(1) = [];
            end
        end

        function want = syncUdpTimer(obj)
            % 두 번째 timer를 UDP로 전송하는 동안만 돌린다(설계 3.1 "UDP 송신"). 멈춘 상태(Halted)면 켜지 않는다.
            % 돌려야 하는지를 돌려준다(onTick이 상태 칸을 다시 쓰는 주기를 고르는 데 씀).
            want = false;
            t = obj.UdpTicker;
            if isempty(t) || ~isvalid(t)
                return
            end
            board = obj.Board;
            want = ~obj.Halted && ~isempty(board) && isvalid(board) && board.State == "streaming" && ...
                board.DataPath == "udp";
            running = strcmp(t.Running, "on");
            if want && ~running
                start(t);
            elseif ~want && running
                stop(t);
            end
        end

        %% 설정 칸
        function apply(obj, name, value)
            % 칸에서 확정한 값을 SgSettings에 넣는다. 거절되면 칸을 설정 값으로 되돌리고 이유를 보인다.
            try
                obj.Settings.(name) = value;
            catch err
                if err.identifier ~= "SgSettings:range"
                    rethrow(err);
                end
                obj.InputError = string(err.message);
                obj.addNote("범위 밖 입력: " + err.message);
                obj.refreshFields();
                obj.showInputError();
                return
            end
            obj.InputError = "";
            obj.refreshFields();            % 반올림된 값으로 다시 쓴다(값이 같아 Changed가 없어도)
            obj.showInputError();
        end

        function refreshFields(obj)
            % 모든 칸을 SgSettings 값으로 다시 쓰고, 지금 신호 종류에 쓰지 않는 칸을 흐리게 한다.
            if ~obj.hasUi()
                return
            end
            s = obj.Settings.snapshot();
            c = obj.Controls;
            SgApp.setIfChanged(c.RfOn, "Value", s.RfOn);
            if s.RfOn
                SgApp.setIfChanged(c.RfOn, "Text", "RF ON");
                SgApp.setIfChanged(c.RfOn, "BackgroundColor", obj.Green);
                SgApp.setIfChanged(c.RfOn, "FontColor", [1 1 1]);
            else
                SgApp.setIfChanged(c.RfOn, "Text", "RF OFF");
                SgApp.setIfChanged(c.RfOn, "BackgroundColor", obj.Gray);
                SgApp.setIfChanged(c.RfOn, "FontColor", obj.Black);
            end
            SgApp.setIfChanged(c.Waveform, "Value", s.Waveform);
            SgApp.setIfChanged(c.RfHz, "Value", sgapp.hzToMhzText(s.RfHz));
            for name = obj.NumberNames
                SgApp.setIfChanged(c.(name), "Value", s.(name));
            end
            SgApp.setIfChanged(c.Modulation, "Value", s.Modulation);
            SgApp.setIfChanged(c.NoiseOn, "Value", s.NoiseOn);
            if s.NoiseOn
                SgApp.setIfChanged(c.NoiseOn, "Text", "켬");
            else
                SgApp.setIfChanged(c.NoiseOn, "Text", "끔");
            end
            on = sgapp.enabledFields(s.Waveform);
            for name = string(fieldnames(on)).'
                SgApp.setIfChanged(c.(name), "Enable", matlab.lang.OnOffSwitchState(on.(name)));
            end
        end

        function showInputError(obj)
            if obj.hasUi()
                SgApp.setIfChanged(obj.Controls.InputError, "Text", obj.InputError);
            end
        end

        %% 연결 칸
        function onReopen(obj)
            try
                obj.reopen(string(obj.Controls.Address.Value), obj.Controls.Port.Value);
            catch err
                obj.addNote("다시 열지 못함: " + SgApp.firstLine(err.message));
                obj.showAddress();
            end
        end

        function showAddress(obj)
            if obj.hasUi()
                obj.Controls.Address.Value = char(obj.BindAddress);
                obj.Controls.Port.Value = obj.Port;
            end
        end

        function onUdpAllowed(obj, value)
            % "UDP 허용" 단추. 바꿀 수 없으면(연결 중) 단추를 되돌리고 알림에 적는다.
            try
                obj.UdpAllowed = value;
            catch err
                obj.addNote("UDP 허용을 바꾸지 못함: " + SgApp.firstLine(err.message));
                obj.showUdpAllowed();
                return
            end
            obj.addNote("UDP 허용: " + SgApp.onOffText(obj.UdpAllowed));
            obj.refreshStatus();
        end

        function showUdpAllowed(obj)
            % "UDP 허용" 단추를 UdpAllowed에 맞춘다.
            if ~obj.hasUi() || ~isfield(obj.Controls, "UdpAllowed")
                return
            end
            button = obj.Controls.UdpAllowed;
            SgApp.setIfChanged(button, "Value", obj.UdpAllowed);
            SgApp.setIfChanged(button, "Text", SgApp.onOffText(obj.UdpAllowed));
        end

        %% 알림
        function addNote(obj, text)
            obj.Notes = sgapp.addNote(obj.Notes, text, datetime("now"), obj.NoteLines);
            if obj.hasUi()
                obj.Controls.Notes.Value = flipud(obj.Notes);   % 새 알림이 위
            end
        end

        %% 상태 칸
        function refreshStatus(obj)
            s = obj.computeStatus();
            obj.Last = s;
            if ~obj.hasUi()
                return
            end
            c = obj.Controls;
            SgApp.setIfChanged(c.State, "Text", s.State);
            SgApp.setIfChanged(c.Peer, "Text", s.Peer);
            SgApp.setIfChanged(c.Scpi, "Text", s.Scpi);
            SgApp.setIfChanged(c.Rf, "Text", s.Rf);
            SgApp.setIfChanged(c.Rate, "Text", s.RateText);
            SgApp.setIfChanged(c.Rate10, "Text", s.Rate10Text);
            SgApp.setIfChanged(c.Lag, "Text", s.Lag);
            SgApp.setIfChanged(c.Lag, "FontColor", obj.pick(startsWith(s.Lag, "밀림"), obj.Orange));
            SgApp.setIfChanged(c.LagMax, "Text", s.LagMaxText);
            SgApp.setIfChanged(c.Clip, "Text", s.Clip);
            SgApp.setIfChanged(c.Clip, "FontColor", obj.pick(s.Clip == "클리핑", obj.Red));
            SgApp.setIfChanged(c.ClipCount, "Text", s.ClipCountText);
            SgApp.setIfChanged(c.OutOfBand, "Text", s.OutOfBand);
            SgApp.setIfChanged(c.OutOfBand, "FontColor", obj.pick(startsWith(s.OutOfBand, "수신 대역 밖"), obj.Red));
            SgApp.setIfChanged(c.Mismatch, "Text", s.RateMismatch);
            SgApp.setIfChanged(c.Mismatch, "FontColor", obj.pick(startsWith(s.RateMismatch, "심볼률 불일치"), obj.Orange));
            SgApp.setIfChanged(c.Sent, "Text", s.SentText);
            SgApp.setIfChanged(c.StreamTime, "Text", s.StreamTimeText);
            SgApp.setIfChanged(c.DataPath, "Text", s.DataPathText);
            SgApp.setIfChanged(c.UdpSent, "Text", s.UdpText);
            SgApp.setIfChanged(c.UdpSkipped, "Text", s.UdpSkipText);
            SgApp.setIfChanged(c.UdpSkipped, "FontColor", obj.pick(s.UdpSkipped > 0, obj.Orange));
            for name = obj.ConfigNames
                SgApp.setIfChanged(c.("Config" + name), "Text", s.ConfigText.(name));
            end
            unlocked = matlab.lang.OnOffSwitchState(~obj.isBusy());
            SgApp.setIfChanged(c.Address, "Enable", unlocked);
            SgApp.setIfChanged(c.Port, "Enable", unlocked);
            SgApp.setIfChanged(c.Reopen, "Enable", unlocked);
            SgApp.setIfChanged(c.UdpAllowed, "Enable", unlocked);
        end

        function s = computeStatus(obj)
            now = toc(obj.Clock);
            portOpen = ~isempty(obj.Board) && isvalid(obj.Board);
            boardState = "";
            if portOpen
                boardState = obj.Board.State;
            end
            streaming = boardState == "streaming";
            s.State = sgapp.statusText(boardState, PortOpen = portOpen, Halted = obj.Halted);
            s.BoardState = boardState;
            s.PortOpen = portOpen;
            s.Halted = obj.Halted;
            s.BindAddress = obj.BindAddress;
            s.Port = obj.Port;
            s.Peer = "";
            if portOpen
                s.Peer = obj.Board.Peer;
            end
            [s.Rate1, s.Rate10] = obj.updateRates(now, streaming);
            s.RateText = sgapp.rateText(s.Rate1);
            s.Rate10Text = "10초 평균 " + sgapp.rateText(s.Rate10);
            [s.Lag, s.LagSeconds, s.LagMaxText] = obj.updateLag(now, streaming);
            if streaming
                % 경고는 SignalSource가 START 뒤에만 판단한다(수신 설정이 있어야 대역과 sps를 안다).
                st = obj.Source.Status;
                s.Rf = sgapp.rfText(obj.Settings.RfOn, st);
                [obj.ClipState, s.Clip] = sgapp.clipIndicator(obj.ClipState, st.ClippedTotal, now);
                s.ClippedTotal = st.ClippedTotal;
                s.ClipCountText = "누적 " + sgapp.formatCount(st.ClippedTotal) + " 샘플";
                [s.OutOfBand, s.RateMismatch] = sgapp.warningText(st, obj.Source.FsHz);
            else
                s.Rf = sgapp.rfText(obj.Settings.RfOn);
                obj.ClipState = sgapp.clipIndicator();
                s.Clip = "수신 설정 없음";
                s.ClippedTotal = NaN;
                s.ClipCountText = "";
                [s.OutOfBand, s.RateMismatch] = sgapp.warningText([]);
            end
            if portOpen
                stats = obj.Board.Stats;
                s.SentSamples = stats.streamSamples;
                s.StreamSeconds = stats.streamSeconds;
                s.SentText = sgapp.formatCount(stats.streamSamples);
                s.StreamTimeText = string(sprintf("%.1f s", stats.streamSeconds));
            else
                s.SentSamples = NaN;
                s.StreamSeconds = NaN;
                s.SentText = "-";
                s.StreamTimeText = "-";
            end
            s.Config = [];
            if streaming
                s.Config = obj.Board.Config;    % 설계: START 전이면 "없음"(경고 세 칸과 같은 때에 보인다)
            end
            s.ConfigText = sgapp.configText(s.Config);
            s.InputError = obj.InputError;
            s.Notes = obj.Notes;
            scpi = obj.scpiStatus();
            s.Scpi = scpi.Text;
            s.ScpiState = scpi.State;
            s.ScpiPeer = scpi.Peer;
            s.ScpiCommands = scpi.Commands;
            s.ScpiErrors = scpi.Errors;
            % 전송 방식과 UDP 송신(sg-udp). UDP 송신의 수는 DATA 경로가 UDP일 때만(이 스트림에서 센 값)
            s.UdpAllowed = obj.UdpAllowed;
            s.DataPath = "";
            target = "";
            s.UdpDatagrams = NaN;
            s.UdpSkipped = NaN;
            if portOpen
                s.DataPath = obj.Board.DataPath;
                target = obj.Board.UdpTarget;
                if s.DataPath == "udp"
                    s.UdpDatagrams = stats.udpDatagrams;
                    s.UdpSkipped = stats.udpSkippedSamples;
                end
            end
            if s.DataPath == "udp"
                [s.DataPathText, s.UdpText, s.UdpSkipText] = sgapp.transportText(s.DataPath, Target = target, ...
                    Datagrams = s.UdpDatagrams, Skipped = s.UdpSkipped);
            else
                [s.DataPathText, s.UdpText, s.UdpSkipText] = sgapp.transportText(s.DataPath);
            end
        end

        function [rate1, rate10] = updateRates(obj, now, streaming)
            % 보낸 샘플 수(채널당)의 기록으로 최근 1초와 10초 평균 속도를 계산한다. 스트림마다 새로 센다.
            % timer 콜백은 실행 중인 코드의 문장 사이에도 끼어든다. 전송 중에 statusSnapshot()이 기록을 고치는 사이에
            % timer가 같은 기록을 고치면 시각과 보낸 수의 길이가 어긋났다(sg-scpi 구현 질문 Q1). 그래서 기록(obj.Rates)을
            % 지역 변수로 읽어 고친 뒤 한 문장으로 쓴다. 겹치면 한쪽이 더한 기록 하나가 빠질 뿐이다. 겹쳐서 늦게 쓰는 쪽의
            % 시각이 앞서면 덧붙이지 않는다(시각은 늘어나기만 한다).
            rate1 = NaN;
            rate10 = NaN;
            if ~streaming
                obj.Rates = SgApp.emptyRates(NaN);
                return
            end
            stats = obj.Board.Stats;
            h = obj.Rates;
            if stats.streams ~= h.Stream
                h = SgApp.emptyRates(stats.streams);
            end
            if isempty(h.T) || now > h.T(end)
                h.T(end + 1) = now;
                h.N(end + 1) = stats.streamSamples;
                keep = h.T >= now - obj.HistorySeconds;
                h.T = h.T(keep);
                h.N = h.N(keep);
            end
            obj.Rates = h;
            rate1 = sgapp.windowRate(h.T, h.N, 1);
            rate10 = sgapp.windowRate(h.T, h.N, 10);
        end

        function [text, seconds, maxText] = updateLag(obj, now, streaming)
            % 밀림 줄. 스트림마다 표시 상태를 새로 만든다(sgapp.lagIndicator). 상태(obj.Lag)는 updateRates와 같은 까닭으로
            % 지역 변수로 읽어 고친 뒤 한 문장으로 쓴다.
            if ~streaming
                obj.Lag = struct("Stream", NaN, "State", sgapp.lagIndicator());
                text = "-";
                seconds = NaN;
                maxText = "";
                return
            end
            stats = obj.Board.Stats;
            lag = obj.Lag;
            if stats.streams ~= lag.Stream
                lag = struct("Stream", stats.streams, "State", sgapp.lagIndicator());
            end
            seconds = stats.lagSeconds;
            [lag.State, text] = sgapp.lagIndicator(lag.State, seconds, now);
            obj.Lag = lag;
            maxText = string(sprintf("가장 크게 밀린 값 %.1f s", stats.maxLagSeconds));
        end

        function color = pick(obj, warn, warnColor)
            color = obj.Black;
            if warn
                color = warnColor;
            end
        end

        %% 화면 만들기
        function tf = hasUi(obj)
            tf = ~isempty(obj.Figure) && isvalid(obj.Figure);
        end

        function buildUi(obj, visible)
            % 창을 주 화면 안에 들어오게 한다(작업 261224-ui-review sg-window). 화면이 작아 높이를 줄였으면 알림 칸의
            % 높이를 지키고 창 안을 세로로 스크롤한다. 화면 크기는 여기서 한 번만 읽는다.
            pos = sgapp.fitWindow(SgApp.WindowWant, get(groot, "ScreenSize"));
            notes = "1x";
            if pos(4) < SgApp.WindowWant(4)
                notes = SgApp.NotesHeight;
            end
            f = uifigure("Name", "MATLAB SG (가상 보드)", "Visible", "off", "Position", pos);
            f.CloseRequestFcn = @(~, ~) obj.close();
            obj.Figure = f;
            main = uigridlayout(f, [5 1], "RowHeight", {"fit", "fit", "fit", "fit", notes}, "RowSpacing", 8, ...
                "Scrollable", "on");
            c = struct();

            % RF 출력(실제 SG의 앞면)
            g = SgApp.panelGrid(main, "RF 출력", [2 4]);
            uilabel(g, "Text", "RF 출력");
            c.RfOn = uibutton(g, "state", "Text", "RF OFF", "FontWeight", "bold", ...
                "ValueChangedFcn", @(src, ~) obj.apply("RfOn", src.Value));
            uilabel(g, "Text", "신호 종류");
            c.Waveform = uidropdown(g, "Items", obj.WaveformLabels, "ItemsData", SgSettings.Waveforms, ...
                "ValueChangedFcn", @(src, ~) obj.apply("Waveform", src.Value));
            uilabel(g, "Text", "RF 주파수 (MHz)");
            c.RfHz = uieditfield(g, "text", "HorizontalAlignment", "right", ...
                "ValueChangedFcn", @(src, ~) obj.apply("RfHz", sgapp.mhzToHz(src.Value)));
            uilabel(g, "Text", SgApp.fieldLabel("LevelDbfs"));
            c.LevelDbfs = obj.numberField(g, "LevelDbfs");

            % 신호별 설정: 모든 칸을 늘 보이고, 지금 신호 종류에 쓰지 않는 칸은 흐리게 한다
            g = SgApp.panelGrid(main, "신호별 설정", [3 6]);
            uilabel(g, "Text", "변조 방식");
            c.Modulation = uidropdown(g, "Items", obj.ModulationLabels, "ItemsData", SgSettings.Modulations, ...
                "ValueChangedFcn", @(src, ~) obj.apply("Modulation", src.Value));
            for name = ["SymbolRate", "Rolloff", "ModFreqHz", "AmDepthPercent", "FmDeviationHz"]
                uilabel(g, "Text", SgApp.fieldLabel(name));
                c.(name) = obj.numberField(g, name);
            end
            uilabel(g, "Text", "잡음 더하기");
            c.NoiseOn = uibutton(g, "state", "Text", "끔", ...
                "ValueChangedFcn", @(src, ~) obj.apply("NoiseOn", src.Value));
            uilabel(g, "Text", SgApp.fieldLabel("SnrDb"));
            c.SnrDb = obj.numberField(g, "SnrDb");

            % 연결과 수신 설정(읽기 전용)
            row = uigridlayout(main, [1 2], "ColumnWidth", {"1x", "1x"}, "RowHeight", {"fit"}, "Padding", 0);
            g = SgApp.panelGrid(row, "연결", [8 2]);
            SgApp.place(uilabel(g, "Text", "접속을 받을 주소"), 1, 1);
            c.Address = SgApp.place(uieditfield(g, "text", "Value", char(obj.BindAddress)), 1, 2);
            SgApp.place(uilabel(g, "Text", "포트"), 2, 1);
            c.Port = SgApp.place(uieditfield(g, "numeric", "Limits", [1 65535], "RoundFractionalValues", "on", ...
                "ValueDisplayFormat", "%.0f", "Value", obj.Port), 2, 2);
            c.Reopen = SgApp.place(uibutton(g, "Text", "다시 열기", "ButtonPushedFcn", @(~, ~) obj.onReopen()), 3, 2);
            SgApp.place(uilabel(g, "Text", "연결 상태"), 4, 1);
            c.State = SgApp.place(uilabel(g, "Text", "", "FontWeight", "bold"), 4, 2);
            SgApp.place(uilabel(g, "Text", "접속한 쪽"), 5, 1);
            c.Peer = SgApp.place(uilabel(g, "Text", ""), 5, 2);
            SgApp.place(uilabel(g, "Text", "원격 명령"), 6, 1);           % 주소와 포트는 실행 인수로만 정한다
            c.Scpi = SgApp.place(uilabel(g, "Text", ""), 6, 2);
            SgApp.place(uilabel(g, "Text", "UDP 허용"), 7, 1);            % 실험 기능(sg-udp). 연결 중에는 흐림
            c.UdpAllowed = SgApp.place(uibutton(g, "state", "Text", "끔", "Value", obj.UdpAllowed, ...
                "ValueChangedFcn", @(src, ~) obj.onUdpAllowed(src.Value)), 7, 2);
            SgApp.place(uilabel(g, "Text", "전송 방식"), 8, 1);
            c.DataPath = SgApp.place(uilabel(g, "Text", "-"), 8, 2);
            g = SgApp.panelGrid(row, "수신 설정 (표시기가 정한 값, 읽기 전용)", [6 2]);
            titles = ["중심 주파수", "샘플률", "채널", "RF 대역폭", "이득 방식·값", "패킷 샘플 수"];
            for k = 1:numel(titles)
                SgApp.place(uilabel(g, "Text", titles(k)), k, 1);
                c.("Config" + obj.ConfigNames(k)) = SgApp.place(uilabel(g, "Text", "없음"), k, 2);
            end

            % 상태
            g = SgApp.panelGrid(main, "상태", [9 3], {"fit", "1x", "1x"});
            c.Rf = SgApp.statusRow(g, 1, "RF 출력");
            [c.Rate, c.Rate10] = SgApp.statusRow(g, 2, "실제 전송 속도", true);
            [c.Lag, c.LagMax] = SgApp.statusRow(g, 3, "밀림", true);
            [c.Clip, c.ClipCount] = SgApp.statusRow(g, 4, "클리핑", true);
            c.OutOfBand = SgApp.statusRow(g, 5, "수신 대역 밖");
            c.Mismatch = SgApp.statusRow(g, 6, "심볼률 불일치");
            c.Sent = SgApp.statusRow(g, 7, "보낸 샘플 수(채널당)");
            c.StreamTime = SgApp.statusRow(g, 8, "스트림 시간");
            [c.UdpSent, c.UdpSkipped] = SgApp.statusRow(g, 9, "UDP 송신", true);

            % 알림: 입력 오류(빨간 글자, 다음에 받아들여진 값이 있으면 지움)와 최근 알림
            p = uipanel(main, "Title", "알림 (새 알림이 위)");
            g = uigridlayout(p, [2 1], "RowHeight", {"fit", "1x"}, "RowSpacing", 4, "Padding", [10 6 10 6]);
            c.InputError = uilabel(g, "Text", "", "FontColor", obj.Red, "WordWrap", "on");
            c.Notes = uitextarea(g, "Editable", "off", "Value", "");

            obj.Controls = c;
            obj.showUdpAllowed();
            f.Visible = visible;
        end

        function field = numberField(obj, parent, name)
            field = uieditfield(parent, "numeric", "ValueDisplayFormat", obj.NumberFormats(obj.NumberNames == name), ...
                "ValueChangedFcn", @(~, event) obj.apply(name, event.Value));
        end
    end

    methods (Static, Access = private)
        function h = emptyRates(stream)
            % 전송 속도 기록의 처음 상태(updateRates)
            h = struct("Stream", stream, "T", zeros(1, 0), "N", zeros(1, 0));
        end

        function setIfChanged(component, prop, value)
            % 값이 바뀐 칸만 다시 쓴다(설계 3.2 "한 주기의 일").
            current = component.(prop);
            if isstring(value) || ischar(value)
                same = isequal(string(current), string(value));
            else
                same = isequal(current, value);
            end
            if ~same
                component.(prop) = value;
            end
        end

        function g = panelGrid(parent, title, shape, columnWidth)
            % 제목이 있는 묶음과 그 안의 격자. 열은 기본으로 (이름, 칸) 쌍이다.
            if nargin < 4
                columnWidth = repmat({"fit", "1x"}, 1, shape(2) / 2);
            end
            p = uipanel(parent, "Title", title);
            g = uigridlayout(p, shape, "RowHeight", repmat({"fit"}, 1, shape(1)), "ColumnWidth", columnWidth, ...
                "RowSpacing", 6, "Padding", [10 6 10 6]);
        end

        function component = place(component, row, column)
            component.Layout.Row = row;
            component.Layout.Column = column;
        end

        function text = fieldLabel(name)
            limit = SgSettings.Limits.(name);
            text = limit.label;
            if strlength(limit.unit) > 0
                text = text + " (" + limit.unit + ")";
            end
        end

        function [value, extra] = statusRow(grid, row, title, twoValues)
            % 상태 칸 한 줄: 이름과 값(twoValues이면 값 두 개).
            if nargin < 4
                twoValues = false;
            end
            SgApp.place(uilabel(grid, "Text", title), row, 1);
            extra = [];
            if twoValues
                value = SgApp.place(uilabel(grid, "Text", ""), row, 2);
                extra = SgApp.place(uilabel(grid, "Text", ""), row, 3);
            else
                value = SgApp.place(uilabel(grid, "Text", ""), row, [2 3]);
            end
        end

        function text = firstLine(message)
            % 오류 글의 첫 줄(여러 줄인 오류 글에서 뒤의 안내를 뺀다).
            lines = splitlines(string(message));
            text = strip(lines(1));
        end

        function tf = inTimerCallback()
            % 지금 코드가 timer의 콜백 안에서 도는가. timer의 콜백은 모두 MATLAB의 timercb가 부른다(R2026b에서 확인).
            stack = dbstack();
            tf = any(strcmp({stack.name}, "timercb"));
        end

        function tf = isRunning(t)
            tf = ~isempty(t) && isvalid(t) && strcmp(t.Running, "on");
        end

        function text = onOffText(tf)
            if tf
                text = "켬";
            else
                text = "끔";
            end
        end

        function [text, run] = countError(text, run, key)
            % 같은 오류(key)가 이어진 횟수를 센다(onTickError).
            if key == text
                run = run + 1;
            else
                text = key;
                run = 1;
            end
        end
    end
end
