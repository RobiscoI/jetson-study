function stats = run_skeleton_board(options)
% run_skeleton_board  CW 톤을 내는 가상 보드를 timer로 돌린다(SG 화면이 없는 뼈대).
%
%   run_skeleton_board()                                     USB 네트워크 주소에서 Ctrl+C까지 실행
%   run_skeleton_board(BindAddress="127.0.0.1")              PC 안에서 시험
%   stats = run_skeleton_board(Duration=60, RfHz=915.1e6)    60초 뒤 끝내고 통계를 돌려줌
%
% 샘플률과 중심 주파수는 접속한 쪽(표시기)이 CONFIG로 정한다.
% 톤은 기저대역에서 RfHz - fc_hz에 보인다.
arguments
    options.RfHz (1,1) double = 915100000
    options.LevelDbfs (1,1) double = -10
    options.BindAddress (1,1) string = "192.168.55.100"
    options.Port (1,1) double = 5000
    options.Duration (1,1) double = Inf        % 초. Inf이면 Ctrl+C까지
    options.Period (1,1) double = 0.05         % timer 주기(초)
    options.ReportEvery (1,1) double = 5       % 통계 출력 간격(초). 0이면 출력 안 함
end

source = CwToneSource(options.RfHz, options.LevelDbfs);
try
    board = VirtualBoard(source, options.BindAddress, options.Port);
catch err
    error("run_skeleton_board:open", ...
        "%s:%d 포트를 열 수 없습니다. 주소가 이 PC에 있는지, 포트를 다른 프로그램이 쓰는지 확인하세요.\n%s", ...
        options.BindAddress, options.Port, err.message);
end
ticker = timer("ExecutionMode", "fixedRate", "Period", options.Period, "BusyMode", "drop", ...
    "TimerFcn", @(~, ~) board.step(), "ErrorFcn", @(~, event) reportTimerError(event));
cleanup = onCleanup(@() shutdown(ticker, board));

fprintf("가상 보드: %s:%d에서 접속을 기다립니다. 톤 RF %.0f Hz, %.1f dBFS.\n", ...
    options.BindAddress, options.Port, options.RfHz, options.LevelDbfs);
start(ticker);
began = tic;
lastReport = 0;
while toc(began) < options.Duration && strcmp(ticker.Running, "on")
    pause(0.2);
    if options.ReportEvery > 0 && toc(began) - lastReport >= options.ReportEvery
        lastReport = toc(began);
        printStats(board);
    end
end
if strcmp(ticker.Running, "off") && toc(began) < options.Duration
    warning("run_skeleton_board:timerStopped", "timer가 오류로 멈췄습니다. 위의 오류를 확인하세요.");
end
stop(ticker);
stats = board.Stats;
stats.state = board.State;
printStats(board);
end

function printStats(board)
s = board.Stats;
rate = 0;
if s.streamSeconds > 0
    rate = s.streamSamples / s.streamSeconds;
end
fprintf("상태 %s | 접속 %d회 | 이번 전송: 채널당 %d 샘플, %.1f s, %.0f 샘플/s, 가장 크게 밀린 시간 %.3f s | 보낸 양 %.1f MB\n", ...
    board.State, s.connections, s.streamSamples, s.streamSeconds, rate, s.maxLagSeconds, s.bytesSent / 1e6);
if strlength(s.lastError) > 0
    fprintf("마지막 오류: %s\n", s.lastError);
end
end

function reportTimerError(event)
fprintf(2, "timer 오류: %s\n", event.Data.message);
end

function shutdown(ticker, board)
if isvalid(ticker)
    stop(ticker);
    delete(ticker);
end
if isvalid(board)
    board.close();
end
end
