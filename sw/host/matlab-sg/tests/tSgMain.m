classdef tSgMain < matlab.unittest.TestCase
    % sg_main(SG 실행 파일의 시작 함수)을 MATLAB 안에서 부르는 시험. sg-exe 설계 3.3 "단위 시험"의 M6, M7.
    % PC 안(127.0.0.1), 포트 5190–5193. 원격 명령은 5192에 열거나 끈다(ScpiPort 0). 창이 실제로 떴다 닫힌다.
    % 포트를 쓰고 있는지는 같은 포트를 열어 보아(holdPort) 확인한다. 접속해서 주고받는 것은 tSgApp이 본다.
    % sg_main은 창이 닫힐 때까지 돌아오지 않으므로, 시험이 만든 timer가 창을 찾아 닫는다(닫기 단추와 같은 길:
    % close(창) -> CloseRequestFcn -> SgApp.close()). 그 timer는 1초 뒤부터 0.2초마다 보다가 SgApp이 다 뜬 뒤
    % (창이 보이고 SgApp의 timer가 돌 때)에만 닫는다. 창을 만드는 중에 닫으면 SgApp의 생성자가 오류를 낸다. 실행 파일에서만 타는 길(알림 창, 끝낸 값)은 여기서 보지 못한다.

    properties (Constant)
        WindowName = "MATLAB SG (가상 보드)"
    end

    methods (TestClassSetup)
        function setup(tc)
            here = fileparts(mfilename('fullpath'));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(here)));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fullfile(here, "helpers")));
        end
    end

    methods (TestMethodSetup)
        function nothingLeftBefore(tc)
            tc.assumeEmpty(tc.windows(), "시험 전에 SG 창이 열려 있으면 이 시험을 하지 않는다");
            tc.addTeardown(@() tSgMain.closeLeftovers());
        end
    end

    methods (Test)
        function runsUntilWindowCloses(tc)
            % M6: 창이 떴다가 sg_main이 돌아오고, 포트가 풀려 있고, 남은 timer가 없다
            seen = struct("Window", false, "BoardBusy", false, "ScpiBusy", false);
            closer = tSgMain.closerTimer(@check);
            tc.addTeardown(@() tSgMain.dropTimer(closer));
            function check()
                f = tc.windows();
                if ~tSgMain.appReady(f)
                    return
                end
                stop(closer);
                seen.Window = isscalar(f) && f.Visible == "on";
                try
                    held = holdPort("127.0.0.1", 5190);     % 가상 보드가 듣고 있으면 열 수 없다
                    held.Close();
                catch
                    seen.BoardBusy = true;
                end
                try
                    held = holdPort("127.0.0.1", 5192);     % 원격 명령도 같다
                    held.Close();
                catch
                    seen.ScpiBusy = true;
                end
                close(f);
            end
            start(closer);
            started = tic;
            sg_main("--bind", "127.0.0.1", "--port", "5190", "--scpi-port", "5192");
            elapsed = toc(started);
            tc.verifyGreaterThan(elapsed, 0.9, "창이 닫힐 때까지 기다려야 한다");
            tc.verifyTrue(seen.Window, "기다리는 동안 SG 창이 하나 떠 있어야 한다");
            tc.verifyTrue(seen.BoardBusy, "기다리는 동안 가상 보드가 127.0.0.1:5190을 쓰고 있어야 한다");
            tc.verifyTrue(seen.ScpiBusy, "기다리는 동안 원격 명령이 127.0.0.1:5192를 쓰고 있어야 한다");
            tc.verifyEmpty(tc.windows(), "돌아온 뒤에 창이 남으면 안 된다");
            tc.verifyEmpty(tSgMain.appTimers(), "돌아온 뒤에 SgApp의 timer가 남으면 안 된다");
            for port = [5190 5192]
                held = holdPort("127.0.0.1", port);         % 풀려 있지 않으면 여기서 오류
                held.Close();
            end
        end

        function addressOnlyAndNoScpi(tc)
            % M6: 주소 하나만 주는 꼴과 --scpi-port 0. 원격 명령의 포트(5192)는 열지 않는다
            seen = struct("Window", false, "ScpiFree", false);
            closer = tSgMain.closerTimer(@check);
            tc.addTeardown(@() tSgMain.dropTimer(closer));
            function check()
                f = tc.windows();
                if ~tSgMain.appReady(f)
                    return
                end
                stop(closer);
                seen.Window = isscalar(f);
                try
                    held = holdPort("127.0.0.1", 5192);
                    held.Close();
                    seen.ScpiFree = true;
                catch
                end
                close(f);
            end
            start(closer);
            sg_main("127.0.0.1", "--port", "5191", "--scpi-port", "0");
            tc.verifyTrue(seen.Window);
            tc.verifyTrue(seen.ScpiFree, "--scpi-port 0이면 원격 명령의 포트를 열지 않아야 한다");
            tc.verifyEmpty(tc.windows());
            tc.verifyEmpty(tSgMain.appTimers());
            held = holdPort("127.0.0.1", 5191);
            held.Close();
        end

        function badArgumentsDoNotOpenWindow(tc)
            % M7: 잘못된 인수면 SG 창이 뜨지 않고 sgmain:usage 오류(MATLAB에서)
            tc.verifyError(@() sg_main("--port", "abc"), "sgmain:usage");
            tc.verifyError(@() sg_main("--nope"), "sgmain:usage");
            tc.verifyError(@() sg_main("192.168.55.100", "--bind", "127.0.0.1"), "sgmain:usage");
            % 오류의 글자는 실행 파일의 알림 창에 보이는 것과 같다: 무엇이 잘못됐는지 + 사용법
            try
                sg_main("--port", "abc");
                tc.verifyFail("오류가 나야 한다");
            catch err
                tc.verifyEqual(err.identifier, 'sgmain:usage');
                tc.verifySubstring(err.message, "--port의 값은 1–65535의 정수여야 합니다(준 값: abc).");
                tc.verifySubstring(err.message, "사용법: sg.exe");
                tc.verifySubstring(err.message, "--scpi-port <번호>");
                tc.verifyGreaterThan(numel(splitlines(string(err.message))), 8, "여러 줄의 글자 하나여야 한다");
            end
            tc.verifyEmpty(tc.windows());
            tc.verifyEmpty(tSgMain.appTimers());
            held = holdPort("127.0.0.1", 5193);
            held.Close();
        end

        function helpPrintsUsageAndReturns(tc)
            % --help: MATLAB에서는 명령 창에 사용법을 보이고 돌아온다. 창은 뜨지 않는다
            text = evalc('sg_main("--help")');
            for word = ["sg.exe", "--bind", "--port", "--scpi-bind", "--scpi-port", "--help", "192.168.55.100", "5000", "5025"]
                tc.verifySubstring(text, word);
            end
            tc.verifyEmpty(tc.windows());
            tc.verifyEmpty(tSgMain.appTimers());
        end
    end

    methods
        function f = windows(tc)
            f = findall(groot, "Type", "figure", "Name", tc.WindowName);
        end
    end

    methods (Static)
        function t = appTimers()
            t = [timerfindall("Name", "SgApp"), timerfindall("Name", "SgAppUdp")];
        end

        function t = closerTimer(fcn)
            t = timer("Name", "tSgMainCloser", "StartDelay", 1, "Period", 0.2, "ExecutionMode", "fixedSpacing", ...
                "TasksToExecute", 150, "TimerFcn", @(~, ~) fcn());
        end

        function tf = appReady(f)
            % SgApp의 생성자가 끝났는지: 창이 하나 있고 보이며 SgApp의 50 ms timer가 돌고 있다
            ticker = timerfindall("Name", "SgApp");
            tf = isscalar(f) && isvalid(f) && f.Visible == "on" && isscalar(ticker) && ticker.Running == "on";
        end

        function dropTimer(t)
            if isvalid(t)
                stop(t);
                delete(t);
            end
        end

        function closeLeftovers()
            % 시험이 실패해 창이 남았으면 닫는다(닫으면 SgApp이 timer와 포트를 정리한다)
            f = findall(groot, "Type", "figure", "Name", tSgMain.WindowName);
            for k = 1:numel(f)
                close(f(k));
            end
        end
    end
end
