function [stats, settings] = run_signal_board(options)
% run_signal_board  SgSettings와 SignalSource로 가상 보드를 timer로 돌린다(SG 화면 없이).
%
%   run_signal_board()                                            CW 톤, USB 네트워크 주소에서 Ctrl+C까지
%   run_signal_board(BindAddress="127.0.0.1", Port=5100)          PC 안에서 시험
%   run_signal_board(Waveform="digital", Modulation="16qam", SymbolRate=100000, Rolloff=0.35)
%   run_signal_board(Waveform="noise", LevelDbfs=-20)             잡음만
%   run_signal_board(Waveform="am", ModFreqHz=1000, AmDepthPercent=50)
%   run_signal_board(Waveform="fm", ModFreqHz=1000, FmDeviationHz=5000)
%   run_signal_board(Waveform="digital", NoiseOn=true, SnrDb=15)  신호 + 잡음
%   [stats, settings] = run_signal_board(Duration=60)            60초 뒤 끝내고 통계와 설정을 돌려줌
%   run_signal_board(UdpAllowed=true)                             표시기가 TRANSPORT로 고르면 DATA를 UDP로(실험 기능)
%
% 신호 설정의 이름과 범위는 SgSettings와 같다. 범위를 벗어나면 시작하기 전에 오류가 난다.
% 샘플률과 중심 주파수는 접속한 쪽(표시기)이 CONFIG로 정한다. 신호는 기저대역에서 RfHz - fc_hz에 놓인다.
% sg-app(SG 화면)이 생기기 전에 젯슨 표시기를 여러 신호로 시험하기 위한 실행 함수다.
%
% UDP DATA(팀 ICD 확장 제안의 실험 기능, sg-udp 설계 3.1): UdpAllowed가 true이면 표시기가 TRANSPORT로 고른 대로 DATA를
% UDP로 보낸다. UDP로 전송하는 동안만 두 번째 timer(UdpPeriod 주기)가 가상 보드의 pump()를 불러 시간에 맞춰 조금씩
% 보낸다. 끄면(기본) 지금과 같다. 한 번에 보내는 양은 10 ms 분량, timer가 성기면 그 간격 분량, 최대 20 ms 분량이다
% (NFR-08, VirtualBoard.udpBurstCap).
arguments
    options.Waveform (1,1) string = "cw"
    options.RfOn (1,1) logical = true
    options.RfHz (1,1) double = 915100000
    options.LevelDbfs (1,1) double = -10
    options.Modulation (1,1) string = "qpsk"
    options.SymbolRate (1,1) double = 100000
    options.Rolloff (1,1) double = 0.35
    options.ModFreqHz (1,1) double = 1000
    options.AmDepthPercent (1,1) double = 50
    options.FmDeviationHz (1,1) double = 5000
    options.NoiseOn (1,1) logical = false
    options.SnrDb (1,1) double = 20
    options.Seed (1,1) double = 1
    options.BindAddress (1,1) string = "192.168.55.100"
    options.Port (1,1) double = 5000
    options.Duration (1,1) double = Inf        % 초. Inf이면 Ctrl+C까지
    options.Period (1,1) double = 0.05         % timer 주기(초)
    options.ReportEvery (1,1) double = 5       % 통계 출력 간격(초). 0이면 출력 안 함
    options.UdpAllowed (1,1) logical = false   % TRANSPORT로 UDP DATA를 고를 수 있게 할지(실험 기능)
    options.UdpPeriod (1,1) double {mustBePositive} = 0.005    % UDP 송신 timer 주기(초)
end

settings = SgSettings();
names = ["Waveform", "RfHz", "LevelDbfs", "Modulation", "SymbolRate", "Rolloff", "ModFreqHz", ...
    "AmDepthPercent", "FmDeviationHz", "NoiseOn", "SnrDb", "RfOn"];
for name = names
    settings.(name) = options.(name);          % 범위 밖이면 SgSettings:range 오류
end
source = SignalSource(settings, Seed = options.Seed);
try
    board = VirtualBoard(source, options.BindAddress, options.Port);
catch err
    error("run_signal_board:open", ...
        "%s:%d 포트를 열 수 없습니다. 주소가 이 PC에 있는지, 포트를 다른 프로그램이 쓰는지 확인하세요.\n%s", ...
        options.BindAddress, options.Port, err.message);
end
board.UdpAllowed = options.UdpAllowed;
ticker = timer("ExecutionMode", "fixedRate", "Period", options.Period, "BusyMode", "drop", ...
    "ErrorFcn", @(~, event) reportTimerError(event));
% 두 번째 timer는 UDP로 전송하는 동안만 돈다(tick이 켜고 끔). 오류로 멈추면 첫 timer도 멈춰 끝낸다.
udpTicker = timer("Name", "run_signal_board_udp", "ExecutionMode", "fixedRate", "Period", options.UdpPeriod, ...
    "BusyMode", "drop", "TimerFcn", @(~, ~) board.pump(), "ErrorFcn", @(~, event) stopAll(event, ticker));
ticker.TimerFcn = @(~, ~) tick(board, udpTicker);
cleanup = onCleanup(@() shutdown([ticker, udpTicker], board));

fprintf("가상 보드: %s:%d에서 접속을 기다립니다. %s\n", options.BindAddress, options.Port, describe(settings));
if options.UdpAllowed
    fprintf("UDP 허용: 켬(실험 기능). UDP 송신 timer 주기 %.3f s\n", options.UdpPeriod);
end
start(ticker);
began = tic;
lastReport = 0;
while toc(began) < options.Duration && strcmp(ticker.Running, "on")
    pause(0.2);
    if options.ReportEvery > 0 && toc(began) - lastReport >= options.ReportEvery
        lastReport = toc(began);
        printStats(board, source);
    end
end
if strcmp(ticker.Running, "off") && toc(began) < options.Duration
    warning("run_signal_board:timerStopped", "timer가 오류로 멈췄습니다. 위의 오류를 확인하세요.");
end
stop([ticker, udpTicker]);
stats = board.Stats;
stats.state = board.State;
stats.dataPath = board.DataPath;
stats.source = source.Status;
printStats(board, source);
end

function text = describe(s)
text = sprintf("신호 %s, RF %.0f Hz, %.1f dBFS, RF 출력 %s", s.Waveform, s.RfHz, s.LevelDbfs, onOff(s.RfOn));
switch s.Waveform
    case "digital"
        text = text + sprintf(", %s, %d sym/s, 롤오프 %.2f", upper(s.Modulation), s.SymbolRate, s.Rolloff);
    case "am"
        text = text + sprintf(", 변조 주파수 %d Hz, 변조도 %d %%", s.ModFreqHz, s.AmDepthPercent);
    case "fm"
        text = text + sprintf(", 변조 주파수 %d Hz, 편이 %d Hz", s.ModFreqHz, s.FmDeviationHz);
end
if s.NoiseOn && s.Waveform ~= "noise"
    text = text + sprintf(", 잡음 SNR %.1f dB", s.SnrDb);
end
end

function tick(board, udpTicker)
% 첫 timer: 가상 보드를 돌리고, 두 번째 timer를 UDP로 전송하는 동안만 돌린다(sg-udp 설계 3.1 "UDP 송신").
board.step();
want = board.State == "streaming" && board.DataPath == "udp";
running = strcmp(udpTicker.Running, "on");
if want && ~running
    start(udpTicker);
elseif ~want && running
    stop(udpTicker);
end
end

function stopAll(event, ticker)
% 두 번째 timer가 오류로 멈추면 첫 timer도 멈춘다(run_signal_board가 경고를 내고 끝남).
reportTimerError(event);
if isvalid(ticker)
    stop(ticker);
end
end

function text = onOff(tf)
if tf
    text = "켬";
else
    text = "끔";
end
end

function printStats(board, source)
s = board.Stats;
rate = 0;
if s.streamSeconds > 0
    rate = s.streamSamples / s.streamSeconds;
end
fprintf("상태 %s | 접속 %d회 | 이번 전송: 채널당 %d 샘플, %.1f s, %.0f 샘플/s, 가장 크게 밀린 시간 %.3f s | 보낸 양 %.1f MB\n", ...
    board.State, s.connections, s.streamSamples, s.streamSeconds, rate, s.maxLagSeconds, s.bytesSent / 1e6);
st = source.Status;
warnings = strings(0);
if st.OutOfBand
    warnings(end + 1) = sprintf("수신 대역 밖(RF - fc = %+.0f Hz)", st.OffsetHz);
end
if st.RateMismatch
    warnings(end + 1) = "심볼률이 샘플률과 맞지 않음(fs / 심볼률이 2 이상의 정수가 아님)";
end
if st.ClippedTotal > 0
    warnings(end + 1) = sprintf("클리핑 누적 %d 샘플", st.ClippedTotal);
end
if ~isempty(warnings)
    fprintf("신호 경고: %s\n", strjoin(warnings, "; "));
end
if board.DataPath == "udp" || s.udpDatagrams > 0 || s.udpSendErrors > 0
    % UDP 모드의 통계(sg-udp 설계 3.1 "통계"). 데이터그램, 건너뜀, 한 번 최대, 막힘, 포트 닫힘은 이번 전송의 값
    fprintf("UDP: %s | 이번 전송: 데이터그램 %d, 건너뜀 %d 샘플(%d번), 한 번에 최대 %d개, 막힘 %d번, " + ...
        "받는 포트 닫힘 %d번 | 연결을 닫은 송신 실패 %d번\n", sgapp.transportText(board.DataPath, ...
        Target = board.UdpTarget), s.udpDatagrams, s.udpSkippedSamples, s.udpSkipEvents, s.udpMaxBurst, ...
        s.udpWouldBlock, s.udpPortClosed, s.udpSendErrors);
end
if strlength(s.lastError) > 0
    fprintf("마지막 오류: %s\n", s.lastError);
end
end

function reportTimerError(event)
fprintf(2, "timer 오류: %s\n", event.Data.message);
end

function shutdown(tickers, board)
for t = tickers
    if isvalid(t)
        stop(t);
        delete(t);
    end
end
if isvalid(board)
    board.close();
end
end
