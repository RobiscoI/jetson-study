function p7_setup(app)
% sg-udp 3.4 P7 측정용(제품 코드 아님, 3.5 질문 Q6 A로 이 폴더에 둠). 띄운 SgApp에 측정 고리를 단다.
% - 가상 보드의 알림(NoteFcn)을 감싸, "START:" 알림에서 그 스트림의 시작을 표시하고 "전송 끝" 알림에서 그 스트림의
%   통계(Stats), 두 번째 timer의 pump() 실행 시간(UdpTickDurations의 그 스트림 몫), pump 시각의 간격을 모은다.
%   알림은 timer 콜백(step()) 안에서 불리므로 다른 timer 콜백과 겹치지 않는다(같은 날 PC에서 확인: 한 timer의 콜백이
%   도는 동안 다른 timer의 콜백이 끼어들지 않음, interleave.log). 명령 창에서 전송 중에 상태를 읽지 않으려는 것이다.
% - 두 번째 timer(SgAppUdp)의 TimerFcn을 감싸 부른 시각을 남긴다(원래 함수를 그대로 부름).
% 결과는 전역 변수 P7(구조체)에 쌓이고 p7_dump로 출력한다.
global P7 %#ok<GVMIS>
P7 = struct("clock", tic, "pumpTimes", zeros(1, 0), "streams", struct([]), "startIndex", NaN, ...
    "startTickCount", NaN, "app", app);
udp = timerfindall("Name", "SgAppUdp");
assert(numel(udp) == 1, "SgAppUdp timer가 하나가 아님");
assert(strcmp(udp.Running, "off"), "UDP timer가 돌고 있음");
orig = udp.TimerFcn;
udp.TimerFcn = @(src, ev) p7_pump(src, ev, orig);
board = app.Board;
old = board.NoteFcn;
board.NoteFcn = @(text) p7_note(text, old);
fprintf("P7 고리 설치: %s\n", string(datetime("now", "Format", "HH:mm:ss.SSS")));
end

function p7_pump(src, ev, orig)
global P7 %#ok<GVMIS>
P7.pumpTimes(end + 1) = toc(P7.clock);
orig(src, ev);
end

function p7_note(text, old)
global P7 %#ok<GVMIS>
if ~isempty(old)
    old(text);
end
if startsWith(text, "START:")
    P7.startIndex = numel(P7.pumpTimes) + 1;
    P7.startTickCount = numel(P7.app.UdpTickDurations);
elseif startsWith(text, "전송 끝")
    app = P7.app;
    s = app.Board.Stats;
    t = P7.pumpTimes(P7.startIndex:end);
    n = numel(t);
    d = app.UdpTickDurations;
    d = d(max(1, numel(d) - n + 1):end);
    k = numel(P7.streams) + 1;
    P7.streams(k).at = string(datetime("now", "Format", "HH:mm:ss.SSS"));
    P7.streams(k).note = string(text);
    P7.streams(k).fs = app.Board.Config.fsHz;
    P7.streams(k).chMask = app.Board.Config.chMask;
    P7.streams(k).pkt = app.Board.Config.pktSamples;
    P7.streams(k).stats = s;
    P7.streams(k).pumpCount = n;
    P7.streams(k).pumpDur = d;
    P7.streams(k).pumpGap = diff(t);
    P7.streams(k).mainDur = app.TickDurations(max(1, end - 199):end);
end
end
