function sg_remote(cmdFile)
% 261205-udp-data 3.5·4.2 측정용 도구(제품 코드 아님, 3.5 질문 Q6 A). 사용자가 명령 창에 칠 수 없을 때
% (2026-12-07 사전 지시 "새벽 6시까지 권장안으로 자동진행") SgApp을 띄우고 명령 파일로 조작한다.
%   데스크톱 MATLAB에서, 현재 폴더 sw/host/matlab-sg:
%     addpath("../../../docs/aidlc/intents/261205-udp-data/construction/tools")
%     sg_remote("../../../output/run-092/retry1/sgcmd.txt")
% SgApp(UdpAllowed=true)를 띄우고 RF를 켠 뒤(README의 3단계와 같음) 명령 창으로 돌아간다(명령 창은 쉬는 상태).
% 1초 timer가 cmdFile을 보고, 있으면 한 줄을 읽어 지우고 실행한 뒤 결과를 cmdFile + ".done"에 덧붙인다.
%   udp on | udp off      app.UdpAllowed (연결이 없을 때만 바뀜)
%   snapshot <stem>       sg_snapshot(app, stem) -> <stem>.json. 상태 칸을 다시 쓰므로 전송이 끝난 뒤에만
%   close                 app.close(), timer 멈춤
%   quit                  close 뒤 MATLAB을 끝냄
% 띄운 뒤 cmdFile + ".ready"를 만든다. app은 base 작업 공간에도 둔다(손으로 볼 때).
arguments
    cmdFile (1,1) string
end
app = SgApp(UdpAllowed=true);
app.Settings.RfOn = true;
assignin("base", "app", app);
t = timer(Name="sg_remote", Period=1, ExecutionMode="fixedSpacing", BusyMode="drop", ...
    TimerFcn=@(tm, ~) poll(tm, app, cmdFile));
start(t);
note(cmdFile + ".ready", "ready");
end

function poll(tm, app, cmdFile)
if ~isfile(cmdFile)
    return
end
line = strtrim(string(fileread(cmdFile)));
delete(cmdFile);
try
    parts = split(line);
    switch parts(1)
        case "udp"
            app.UdpAllowed = (parts(2) == "on");
            msg = "UdpAllowed=" + string(app.UdpAllowed);
        case "snapshot"
            s = sg_snapshot(app, parts(2));
            msg = "snapshot " + parts(2) + " | " + s.State;
        case {"close", "quit"}
            stop(tm);
            delete(tm);
            app.close();
            msg = "closed";
        otherwise
            msg = "모르는 명령";
    end
catch err
    msg = "오류: " + err.message;
end
note(cmdFile + ".done", string(datetime("now", Format="HH:mm:ss.SSS")) + " " + line + " -> " + msg);
if line == "quit"
    quit force
end
end

function note(path, text)
fid = fopen(path, "a", "n", "UTF-8");
fprintf(fid, "%s\n", text);
fclose(fid);
end
