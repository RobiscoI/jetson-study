classdef tScpiServer < matlab.unittest.TestCase
    % ScpiServer(원격 명령 서버) 시험. 같은 MATLAB 안에서 .NET 소켓 클라이언트(tests/helpers/ScpiClient)로 접속해
    % 줄 나눔, 긴 줄, 한 주기의 상한, 끊김과 다시 접속, 두 번째 접속, 포트 사용 중, 답을 읽지 않는 클라이언트를 본다
    % (sg-scpi 설계 3.3 "PC 안 소켓 시험"). 서버의 step()은 시험이 timer처럼 Period마다 부른다. Period가 10 ms인
    % 경우는 UDP DATA 작업이 검토하는 짧은 주기다(설계 머리말). PC 안(127.0.0.1), 포트는 49153–65152에서 고른다.

    properties (TestParameter)
        Period = struct("p50ms", 0.05, "p10ms", 0.01)
    end

    properties
        Settings
        Server
        Port
        Notes = strings(0, 1)
    end

    methods (TestClassSetup)
        function setup(tc)
            here = fileparts(mfilename('fullpath'));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(here)));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fullfile(here, "helpers")));   % ScpiClient, holdPort
        end
    end

    methods (TestMethodSetup)
        function openServer(tc)
            tc.Settings = SgSettings();
            tc.Server = [];
            for attempt = 1:5   % 고른 포트를 누가 쓰고 있으면 다른 포트로 다시 시도
                tc.Port = 49152 + randi(16000);
                try
                    tc.Server = ScpiServer(tc.Settings, "127.0.0.1", tc.Port);
                    break
                catch
                end
            end
            tc.assertNotEmpty(tc.Server);
            tc.Server.Verbose = false;
            tc.Notes = strings(0, 1);
            tc.Server.NoteFcn = @(text) tc.keepNote(text);
            tc.addTeardown(@() tc.Server.close());
        end
    end

    methods (Test)
        function connectAndQuery(tc, Period)
            % 접속해 *IDN?를 보내면 답이 온다. FREQ 1e9 뒤 FREQ? -> 1000000000. 답은 0.2초 안.
            c = tc.connect(Period);
            tc.verifyEqual(tc.Server.State, "connected");
            tc.verifyEqual(tc.Server.Peer, c.LocalEndPoint);
            [reply, seconds] = tc.query(c, "*IDN?", Period);
            tc.verifyEqual(reply, "jetson-study,MATLAB SG,0,1.0");
            tc.verifyLessThanOrEqual(seconds, 0.2);
            c.writeLine("FREQ 1e9");
            [reply, seconds] = tc.query(c, "FREQ?", Period);
            tc.verifyEqual(reply, "1000000000");
            tc.verifyLessThanOrEqual(seconds, 0.2);
            tc.verifyEqual(tc.Settings.RfHz, 1e9);
            tc.verifyEqual(tc.Notes, "원격 명령 접속: " + c.LocalEndPoint);
            s = tc.Server.Session;
            tc.verifyEqual([s.lines, s.commands, s.queries, s.errors], [3, 3, 2, 0]);
        end

        function linesAreSplitAndKeptInOrder(tc, Period)
            % CR LF, 한 줄을 세 번에 나눠 보냄, 다섯 줄을 한 번에 보냄 -> 모두 순서대로 처리.
            c = tc.connect(Period);
            c.send("FREQ 915.2 MHZ" + char([13 10]) + "FREQ?" + char([13 10]));
            tc.verifyEqual(tc.readLines(c, 1, Period), "915200000", "CR LF");
            c.send("FRE");
            tc.pump(Period, 0.1);
            c.send("Q 9");
            tc.pump(Period, 0.1);
            c.send("16 MHZ;FREQ?" + newline);
            tc.verifyEqual(tc.readLines(c, 1, Period), "916000000", "세 번에 나눠 보낸 줄");
            c.send(strjoin(["POW -11", "POW?", "POW -12", "POW?", "*OPC?"], newline) + newline);
            tc.verifyEqual(tc.readLines(c, 3, Period), ["-11.0"; "-12.0"; "1"], "다섯 줄을 한 번에");
            tc.verifyEqual(tc.query(c, "SYST:ERR?", Period), "0,""No error""");
        end

        function longLineAndInvalidByte(tc)
            % 1025바이트(CR 빼고)와 1500바이트(설계의 예) 줄 -> -363이고 다음 줄은 정상. 1024바이트 줄과 그 뒤의 CR은 받는다.
            % LF 없이 1024바이트를 넘으면 LF가 올 때까지 버린다(-363 하나). 0xFF가 든 줄 -> -101.
            c = tc.connect(0.05);
            ok1024 = "*OPC?" + string(repmat(' ', 1, 1019));
            c.send(ok1024 + newline + ok1024 + char([13 10]));
            tc.verifyEqual(tc.readLines(c, 2, 0.05), ["1"; "1"], "1024바이트 줄(CR은 빼고 셈)");
            c.send(ok1024 + " " + newline + "*IDN?" + newline);
            tc.verifyEqual(tc.readLines(c, 1, 0.05), "jetson-study,MATLAB SG,0,1.0", "긴 줄 다음 줄은 정상");
            tc.verifyEqual(tc.query(c, "SYST:ERR?", 0.05), "-363,""Input buffer overrun;*OPC?" + ...
                string(repmat(' ', 1, 32)) + "...: line longer than 1024 bytes""");
            c.send("OUTP ON;" + string(repmat('A', 1, 1492)) + newline + "OUTP?" + newline);   % 1500바이트 줄
            tc.verifyEqual(tc.readLines(c, 1, 0.05), "0", "긴 줄은 앞부분(OUTP ON)도 실행하지 않음");
            tc.verifyEqual(tc.query(c, "SYST:ERR?;SYST:ERR?", 0.05), "-363,""Input buffer overrun;OUTP ON;" + ...
                string(repmat('A', 1, 29)) + "...: line longer than 1024 bytes"";0,""No error""");
            c.send("FREQ " + string(repmat('9', 1, 2000)));       % LF 없이 2000바이트
            tc.pump(0.05, 0.2);
            c.send(string(repmat('9', 1, 3000)));                  % 계속 버림
            tc.pump(0.05, 0.2);
            c.send("99" + newline + "FREQ?" + newline);
            tc.verifyEqual(tc.readLines(c, 1, 0.05), "915100000", "버린 긴 줄은 실행하지 않음");
            tc.verifyEqual(tc.query(c, "SYST:ERR?;SYST:ERR?", 0.05), "-363,""Input buffer overrun;FREQ " + ...
                string(repmat('9', 1, 32)) + "...: line longer than 1024 bytes"";0,""No error""", "-363 하나");
            c.send(uint8([uint8('FREQ'), 255, uint8(' 1e9'), 10]));
            tc.verifyEqual(tc.query(c, "SYST:ERR?", 0.05), "-101,""Invalid character;FREQ? 1e9: code 0xFF at column 5""");
            tc.verifyEqual(tc.Settings.RfHz, 915100000);
            tc.verifyTrue(any(contains(tc.Notes, "한 줄이 1024바이트를 넘어 실행하지 않음")), "알림");
        end

        function manyLinesAreSpreadOverSteps(tc, Period)
            % 300줄을 한 번에 보내면 step() 한 번에 100줄씩 처리되고(세 번 이상), 답의 순서가 유지된다.
            c = tc.connect(Period);
            lines = compose("AM:INT:FREQ %d;AM:INT:FREQ?", (1:300).');
            c.send(strjoin(lines, newline) + newline);
            pause(0.1);                                     % 모두 서버 쪽 운영체제에 도착하게
            processed = zeros(1, 3);
            for k = 1:3
                tc.Server.step();
                processed(k) = tc.Server.Session.lines;
            end
            tc.verifyEqual(processed, [100, 200, 300], "step() 한 번에 100줄");
            got = tc.readLines(c, 300, Period);
            tc.verifyEqual(got, string((1:300).'), "답의 순서");
        end

        function reconnectRightAway(tc)
            % 끊고 바로 다시 접속하기를 20번(홀수 번째는 보통 닫기, 짝수 번째는 RST). 매번 접속이 0.2초 안에 붙고,
            % 새 연결로 *IDN?의 답이 오고, 새 연결의 오류 대기열은 비어 있다(앞 연결에서 오류를 낸 뒤).
            c = tc.connect(0.05);
            connectSeconds = zeros(1, 20);
            for k = 1:20
                c.writeLine("BAD" + k);
                tc.verifyEqual(tc.query(c, "*OPC?", 0.05), "1");
                if mod(k, 2) == 1
                    c.close();
                else
                    c.closeAbruptly();
                end
                c = ScpiClient("127.0.0.1", tc.Port);
                tc.addTeardown(@() c.close());
                connectSeconds(k) = c.ConnectSeconds;
                tc.verifyEqual(tc.query(c, "SYST:ERR?", 0.05), "0,""No error""", sprintf("%d번째: 빈 대기열", k));
                tc.verifyEqual(tc.query(c, "*IDN?", 0.05), "jetson-study,MATLAB SG,0,1.0");
            end
            tc.log(1, sprintf("접속 시간 최대 %.4f s", max(connectSeconds)));
            tc.verifyLessThanOrEqual(max(connectSeconds), 0.2);
            tc.verifyEqual(tc.Server.Stats.connections, 21);
            tc.verifyEqual(tc.Server.Stats.closedByServer, 0);
            tc.verifyEqual(tc.Server.Stats.errors, 20);
        end

        function secondClientWaitsUntilFirstLeaves(tc)
            % 연결 중에 온 두 번째 접속에는 답하지 않다가, 첫 연결이 끝나면 받아서 그동안 온 명령에 답한다.
            first = tc.connect(0.05);
            second = ScpiClient("127.0.0.1", tc.Port);
            tc.addTeardown(@() second.close());
            second.writeLine("*IDN?");
            tc.pump(0.05, 0.5);
            tc.verifyEmpty(second.readLines(), "첫 연결이 있는 동안에는 답하지 않음");
            tc.verifyEqual(tc.Server.Peer, first.LocalEndPoint);
            first.close();
            tc.verifyEqual(tc.readLines(second, 1, 0.05), "jetson-study,MATLAB SG,0,1.0");
            tc.verifyEqual(tc.Server.Peer, second.LocalEndPoint);
            tc.verifyEqual(tc.Server.Stats.connections, 2);
            tc.verifyTrue(any(startsWith(tc.Notes, "원격 명령 끊김: 상대가 연결을 끊음")));
        end

        function portInUse(tc)
            blocker = [];
            for attempt = 1:10   % 빈 포트 하나를 차지한다
                port = 49152 + randi(16000);
                try
                    blocker = holdPort("127.0.0.1", port);
                    break
                catch
                end
            end
            tc.assertNotEmpty(blocker);
            tc.addTeardown(@() blocker.Close());
            tc.verifyError(@() ScpiServer(SgSettings(), "127.0.0.1", port), "ScpiServer:open", "다른 소켓이 잡은 포트");
            tc.verifyError(@() ScpiServer(SgSettings(), "127.0.0.1", tc.Port), "ScpiServer:open", "이 시험의 서버가 쓰는 포트");
        end

        function clientThatDoesNotReadIsClosed(tc)
            % 질의만 보내고 답을 읽지 않으면, 운영체제가 받지 못해 보관한 답이 64 KB를 넘을 때 연결을 닫고 알린다.
            % 이 클라이언트는 운영체제의 수신 버퍼를 작게(4 KB) 잡아 서버 쪽이 빨리 막히게 한다.
            c = ScpiClient("127.0.0.1", tc.Port, ReceiveBufferSize = 4096);
            tc.addTeardown(@() c.close());
            tc.pump(0.05, 0.1);
            tc.assertEqual(tc.Server.State, "connected");
            line = uint8(char(strjoin(repmat("*IDN?", 1, 150), ";") + newline));     % 답 한 줄 약 4.3 KB
            line = repmat(line, 1, 5);                                                 % 한 번에 다섯 줄
            began = tic;
            while tc.Server.State == "connected" && toc(began) < 30
                c.trySend(line);
                tc.Server.step();
                pause(0.01);
            end
            tc.log(1, sprintf("닫을 때까지 %.2f s, 처리한 줄 %d, 보낸 답 %d 바이트", toc(began), ...
                tc.Server.Stats.lines, tc.Server.Stats.bytesSent));
            tc.verifyEqual(tc.Server.State, "idle");
            tc.verifyEqual(tc.Server.Stats.closedByServer, 1);
            tc.verifyEqual(tc.Server.Stats.lastError, "보낼 답이 65536바이트를 넘음(상대가 답을 읽지 않음)");
            tc.verifyEqual(tc.Notes(end), "원격 명령 연결을 닫음: 보낼 답이 65536바이트를 넘음(상대가 답을 읽지 않음)");
            next = tc.connect(0.05);
            tc.verifyEqual(tc.query(next, "*IDN?", 0.05), "jetson-study,MATLAB SG,0,1.0", "다음 접속은 받는다");
        end

        function lastLineWithoutLfIsDropped(tc)
            % 연결이 끝날 때 LF로 끝나지 않은 줄은 실행하지 않는다. 보내는 쪽만 닫아도(FIN) 앞 줄의 답은 받는다.
            c = tc.connect(0.05);
            c.send("FREQ 2e9" + newline + "*IDN?" + newline + "OUTP ON");
            c.shutdownSend();
            got = tc.readLines(c, 1, 0.05);
            tc.verifyEqual(got, "jetson-study,MATLAB SG,0,1.0");
            tc.pump(0.05, 0.2);
            tc.verifyEqual(tc.Server.State, "idle");
            tc.verifyEqual(tc.Settings.RfHz, 2e9);
            tc.verifyFalse(tc.Settings.RfOn, "LF 없는 마지막 줄은 실행하지 않음");
        end

        function closeReleasesPort(tc)
            c = tc.connect(0.05);
            tc.Server.close();
            tc.Server.close();                              % 다시 불러도 된다
            probe = holdPort("127.0.0.1", tc.Port);         % 포트가 비었다
            probe.Close();
            tc.verifyEqual(tc.Server.State, "idle");
            began = tic;
            while ~c.closedByPeer() && toc(began) < 2
                pause(0.01);
            end
            tc.verifyTrue(c.closedByPeer(), "연결도 끊김");
        end

        function disconnectKeepsListening(tc)
            c = tc.connect(0.05);
            tc.Server.disconnect("시험");
            tc.verifyEqual(tc.Server.State, "idle");
            tc.verifyEqual(tc.Notes(end), "원격 명령 연결을 닫음: 시험");
            tc.verifyEqual(tc.Server.Stats.lastError, "시험");
            c.close();
            next = tc.connect(0.05);
            tc.verifyEqual(tc.query(next, "*OPC?", 0.05), "1");
        end
    end

    methods (Access = private)
        function keepNote(tc, text)
            tc.Notes(end + 1, 1) = text;
        end

        function c = connect(tc, period)
            c = ScpiClient("127.0.0.1", tc.Port);
            tc.addTeardown(@() c.close());
            began = tic;
            while ~(tc.Server.State == "connected" && tc.Server.Peer == c.LocalEndPoint) && toc(began) < 3
                tc.Server.step();
                pause(period);
            end
            tc.assertEqual(tc.Server.Peer, c.LocalEndPoint, "접속을 받지 못함");
        end

        function pump(tc, period, seconds)
            began = tic;
            while toc(began) < seconds
                tc.Server.step();
                pause(period);
            end
        end

        function lines = readLines(tc, c, count, period)
            % count줄을 받을 때까지 step()을 부른다(최대 5초).
            lines = strings(0, 1);
            began = tic;
            while numel(lines) < count && toc(began) < 5
                tc.Server.step();
                lines = [lines; c.readLines()]; %#ok<AGROW>
                if numel(lines) < count
                    pause(period);
                end
            end
            tc.assertEqual(numel(lines), count, "답의 줄 수");
        end

        function [reply, seconds] = query(tc, c, text, period)
            % 질의 한 줄을 보내고 답 한 줄을 받는다. seconds는 보낸 때부터 답을 읽은 때까지.
            began = tic;
            c.writeLine(text);
            reply = tc.readLines(c, 1, period);
            seconds = toc(began);
        end
    end
end
