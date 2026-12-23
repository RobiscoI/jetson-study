classdef tVirtualBoard < matlab.unittest.TestCase
    % VirtualBoard 시험. 같은 MATLAB 안에서 tcpclient로 접속해 ICD의 절차와
    % ICD가 정하지 않은 상황의 처리(docs/interface.md)를 확인한다.
    % 받는 쪽이 멈추는 시험(무응답 닫기, 밀림 뒤 무손실)과 연결 시험(바로 다시 접속, 두 번째 접속, 끊긴 소켓 닫기)은
    % tcpclient 대신 tests/helpers/RawClient(.NET 소켓)를 쓴다. tcpclient는 읽지 않아도 MATLAB 안에 계속 받아 두어
    % TCP가 멈추지 않기 때문이다(sg-app 측정 pc-run-app08의 C). 이 시험들은 step()을 timer처럼 50 ms마다 부른다.

    properties (Constant)
        Fc = 915000000
        Fs = 250000
        Pkt = 1000
    end

    properties
        Board
        Source
        Client
        Port
        TxSeq = 0
        Notes = strings(0, 1)       % NoteFcn으로 받은 알림(notesGoToNoteFcn)
    end

    methods (TestClassSetup)
        function setup(tc)
            here = fileparts(mfilename('fullpath'));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(here)));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fullfile(here, "helpers")));   % RawClient
        end
    end

    methods (TestMethodSetup)
        function openBoard(tc)
            tc.Source = CwToneSource(tc.Fc + 25000, -10);
            tc.Board = [];
            for attempt = 1:5   %#ok<NASGU> 고른 포트를 누가 쓰고 있으면 다른 포트로 다시 시도
                tc.Port = 49152 + randi(16000);
                try
                    tc.Board = VirtualBoard(tc.Source, "127.0.0.1", tc.Port);
                    break
                catch
                end
            end
            tc.assertNotEmpty(tc.Board);
            tc.Board.Verbose = false;
            tc.addTeardown(@() tc.closeAll());
            tc.connect();
        end
    end

    methods (Test)
        function normalSequence(tc)
            tc.verifyEqual(tc.Board.State, "unconfigured");
            tc.sendConfig();
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Config, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.State, "ready");
            tc.sendCommand(sdrp.Type.Start, typecast(uint32(0), 'uint8'));
            tc.verifyAck(tc.readMessage(), 1, sdrp.Type.Start, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.State, "streaming");

            reference = CwToneSource(tc.Fc + 25000, -10);
            reference.reset(tc.Fc, tc.Fs);
            for k = 0:5
                d = tc.readData();
                tc.verifyEqual(d.seq, 2 + k);
                tc.verifyEqual(d.firstSample, k * tc.Pkt);
                tc.verifyEqual([d.numCh, d.fmt, d.nSamples], [1 1 tc.Pkt]);
                tc.verifyEqual(d.iq, reference.step(tc.Pkt));
            end

            tc.sendCommand(sdrp.Type.Stop, uint8([]));
            [ack, last] = tc.readUntilAck(d);
            tc.verifyAck(ack, last.seq + 1, sdrp.Type.Stop, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.State, "ready");
            tc.pump(0.2);
            tc.verifyEqual(tc.Client.NumBytesAvailable, 0);   % ACK(STOP) 뒤에는 DATA가 없다
            tc.verifyEqual(tc.Board.Stats.rxSeqErrors, 0);
        end

        function startBeforeConfigAndStopWhenIdle(tc)
            tc.sendCommand(sdrp.Type.Start, typecast(uint32(0), 'uint8'));
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Start, sdrp.Status.Einval);
            tc.verifyEqual(tc.Board.State, "unconfigured");
            tc.sendCommand(sdrp.Type.Stop, uint8([]));
            tc.verifyAck(tc.readMessage(), 1, sdrp.Type.Stop, sdrp.Status.Einval);
            tc.sendConfig();
            tc.verifyAck(tc.readMessage(), 2, sdrp.Type.Config, sdrp.Status.Ok);
            tc.sendCommand(sdrp.Type.Stop, uint8([]));
            tc.verifyAck(tc.readMessage(), 3, sdrp.Type.Stop, sdrp.Status.Einval);
            tc.verifyEqual(tc.Board.State, "ready");
        end

        function badConfigKeepsPreviousOne(tc)
            tc.sendConfig(fsHz = 300000);
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Config, sdrp.Status.Einval);
            tc.verifyEqual(tc.Board.State, "unconfigured");
            tc.sendConfig();
            tc.verifyAck(tc.readMessage(), 1, sdrp.Type.Config, sdrp.Status.Ok);
            tc.sendConfig(chMask = 0);
            tc.verifyAck(tc.readMessage(), 2, sdrp.Type.Config, sdrp.Status.Einval);
            tc.verifyEqual(tc.Board.State, "ready");
            tc.verifyEqual(tc.Board.Config.fsHz, tc.Fs);
            tc.verifyEqual(tc.Board.Config.chMask, 1);
            tc.sendConfig(fsHz = 500000, pktSamples = 512);   % 준비 상태에서는 다시 설정할 수 있다
            tc.verifyAck(tc.readMessage(), 3, sdrp.Type.Config, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.Config.fsHz, 500000);
        end

        function commandsWhileStreamingAreRejected(tc)
            tc.startStream(0);
            first = tc.readData();
            tc.sendConfig(fsHz = 500000);
            [ack, last] = tc.readUntilAck(first);
            tc.verifyAck(ack, last.seq + 1, sdrp.Type.Config, sdrp.Status.Einval);
            tc.sendCommand(sdrp.Type.Start, typecast(uint32(0), 'uint8'));
            [ack, last2] = tc.readUntilAck(last, ack.seq);
            tc.verifyAck(ack, last2.seq + 1, sdrp.Type.Start, sdrp.Status.Einval);
            tc.verifyEqual(tc.Board.State, "streaming");
            tc.verifyEqual(tc.Board.Config.fsHz, tc.Fs);
            % 거절 뒤에도 스트림이 끊기지 않는다
            next = tc.readData();
            tc.verifyEqual(next.firstSample, last2.firstSample + last2.nSamples);
            tc.verifyEqual(next.seq, ack.seq + 1);
        end

        function unknownTypeGetsEnosys(tc)
            tc.sendCommand(85, uint8([1 2 3 4]));
            tc.verifyAck(tc.readMessage(), 0, 85, sdrp.Status.Enosys);
            tc.sendCommand(sdrp.Type.Data, uint8([]));   % 보드가 받을 종류가 아니다
            tc.verifyAck(tc.readMessage(), 1, sdrp.Type.Data, sdrp.Status.Enosys);
            tc.verifyEqual(tc.Board.State, "unconfigured");
        end

        function badMagicClosesConnection(tc)
            bytes = sdrp.packHeader(sdrp.Type.Stop, 0, 0);
            bytes(4) = 0;   % "SDR\0": ICD 비고에 적힌 바이트. 이 저장소는 uint32 값을 따른다
            tc.verifyClosedAfter(bytes);
        end

        function badVersionClosesConnection(tc)
            bytes = sdrp.packHeader(sdrp.Type.Stop, 0, 0);
            bytes(5) = 2;
            tc.verifyClosedAfter(bytes);
        end

        function wrongCommandLengthClosesConnection(tc)
            tc.verifyClosedAfter([sdrp.packHeader(sdrp.Type.Config, 0, 23), zeros(1, 23, 'uint8')]);
        end

        function oversizedCommandClosesConnection(tc)
            tc.verifyClosedAfter(sdrp.packHeader(85, 0, 65));
        end

        function nBlocksStopsByItself(tc)
            tc.startStream(3);
            for k = 0:2
                d = tc.readData();
                tc.verifyEqual(d.firstSample, k * tc.Pkt);
                tc.verifyEqual(d.seq, 2 + k);
            end
            tc.verifyAck(tc.readMessage(), 5, sdrp.Type.Stop, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.State, "ready");
            tc.pump(0.2);
            tc.verifyEqual(tc.Client.NumBytesAvailable, 0);

            % 다시 START하면 first_sample은 0부터, seq는 이어진다
            tc.sendCommand(sdrp.Type.Start, typecast(uint32(1), 'uint8'));
            tc.verifyAck(tc.readMessage(), 6, sdrp.Type.Start, sdrp.Status.Ok);
            d = tc.readData();
            tc.verifyEqual([d.seq, d.firstSample], [7 0]);
            tc.verifyAck(tc.readMessage(), 8, sdrp.Type.Stop, sdrp.Status.Ok);
        end

        function commandArrivingInPieces(tc)
            payload = tc.configPayload();
            bytes = [sdrp.packHeader(sdrp.Type.Config, 0, numel(payload)), payload];
            tc.TxSeq = 1;
            for range = {1:5, 6:16, 17:30, 31:40}
                write(tc.Client, bytes(range{1}), "uint8");
                tc.pump(0.1);
                if range{1}(end) < 40
                    tc.verifyEqual(tc.Client.NumBytesAvailable, 0);
                    tc.verifyEqual(tc.Board.State, "unconfigured");
                end
            end
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Config, sdrp.Status.Ok);
        end

        function twoCommandsInOneWrite(tc)
            payload = tc.configPayload();
            bytes = [sdrp.packHeader(sdrp.Type.Config, 0, numel(payload)), payload, ...
                sdrp.packHeader(sdrp.Type.Start, 1, 4), typecast(uint32(2), 'uint8')];
            tc.TxSeq = 2;
            write(tc.Client, bytes, "uint8");
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Config, sdrp.Status.Ok);
            tc.verifyAck(tc.readMessage(), 1, sdrp.Type.Start, sdrp.Status.Ok);
            tc.verifyEqual(tc.readData().firstSample, 0);
            tc.verifyEqual(tc.readData().firstSample, tc.Pkt);
            tc.verifyAck(tc.readMessage(), 4, sdrp.Type.Stop, sdrp.Status.Ok);
        end

        function twoChannelsCarryTheSameSignal(tc)
            tc.sendConfig(chMask = 3);
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Config, sdrp.Status.Ok);
            tc.sendCommand(sdrp.Type.Start, typecast(uint32(2), 'uint8'));
            tc.verifyAck(tc.readMessage(), 1, sdrp.Type.Start, sdrp.Status.Ok);
            reference = CwToneSource(tc.Fc + 25000, -10);
            reference.reset(tc.Fc, tc.Fs);
            for k = 0:1
                m = tc.readMessage();
                tc.verifyEqual(m.type, double(sdrp.Type.Data));
                tc.verifyEqual(numel(m.payload), 16 + tc.Pkt * 2 * 4);
                tc.verifyEqual(double(typecast(m.payload(9:10), 'uint16')), 2);
                iq = reshape(typecast(m.payload(17:end), 'int16'), 4, []).';
                want = reference.step(tc.Pkt);
                tc.verifyEqual(iq(:, 1:2), want);
                tc.verifyEqual(iq(:, 3:4), want);
            end
        end

        function signalSourceDataMatchesDirectOutput(tc)
            % sg-signals: SignalSource(QPSK)를 끼운 가상 보드가 보낸 DATA의 샘플이 같은 설정의
            % SignalSource를 직접 부른 결과와 같다. 두 채널을 요청해 두 채널이 같은지도 본다.
            settings = SgSettings();
            settings.Waveform = "digital";
            settings.Modulation = "qpsk";
            settings.SymbolRate = 25000;                % fs 250 kS/s에서 sps 10
            settings.RfHz = tc.Fc + 25000;
            settings.RfOn = true;
            tc.closeAll();
            tc.Source = SignalSource(settings);
            tc.Board = [];
            for attempt = 1:5   %#ok<NASGU>
                tc.Port = 49152 + randi(16000);
                try
                    tc.Board = VirtualBoard(tc.Source, "127.0.0.1", tc.Port);
                    break
                catch
                end
            end
            tc.assertNotEmpty(tc.Board);
            tc.Board.Verbose = false;
            tc.connect();

            tc.sendConfig(chMask = 3);
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Config, sdrp.Status.Ok);
            tc.sendCommand(sdrp.Type.Start, typecast(uint32(3), 'uint8'));
            tc.verifyAck(tc.readMessage(), 1, sdrp.Type.Start, sdrp.Status.Ok);
            reference = SignalSource(settings);
            reference.reset(tc.Fc, tc.Fs);
            for k = 0:2
                m = tc.readMessage();
                tc.assertEqual(m.type, double(sdrp.Type.Data));
                d = tVirtualBoard.parseData(m);
                tc.verifyEqual([d.firstSample, d.numCh, d.nSamples], [k * tc.Pkt, 2, tc.Pkt]);
                want = reference.step(tc.Pkt);
                tc.verifyGreaterThan(max(abs(double(want(:)))), 0);
                tc.verifyEqual(d.iq(:, 1:2), want);
                tc.verifyEqual(d.iq(:, 3:4), want);
            end
        end

        function secondChannelAlone(tc)
            tc.sendConfig(chMask = 2);
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Config, sdrp.Status.Ok);
            tc.sendCommand(sdrp.Type.Start, typecast(uint32(1), 'uint8'));
            tc.verifyAck(tc.readMessage(), 1, sdrp.Type.Start, sdrp.Status.Ok);
            d = tc.readData();
            tc.verifyEqual([d.numCh, d.nSamples], [1 tc.Pkt]);
        end

        function clientLeavingWhileStreaming(tc)
            tc.startStream(0);
            tc.readData();
            tc.Client = [];   % 접속을 끊는다
            tc.waitFor(@() tc.Board.State == "idle", 3);
            tc.verifyEqual(tc.Board.State, "idle");
            tc.connect();
            tc.verifyEqual(tc.Board.State, "unconfigured");   % 설정이 남아 있지 않다
            tc.sendCommand(sdrp.Type.Start, typecast(uint32(0), 'uint8'));
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Start, sdrp.Status.Einval);   % seq도 0부터
            tc.verifyEqual(tc.Board.Stats.connections, 2);
        end

        function streamRateFollowsSampleRate(tc)
            tc.startStream(0);
            began = tic;
            tc.pump(1.0);
            elapsed = toc(began);
            sent = tc.Board.Stats.streamSamples;
            tc.verifyEqual(sent, elapsed * tc.Fs, 'RelTol', 0.1);
            % 받은 것을 모두 읽어 이어지는지 확인한다
            expected = 0;
            seq = 2;
            while tc.Client.NumBytesAvailable >= 16 + 16 + tc.Pkt * 4
                d = tc.readData(false);
                tc.assertEqual(d.firstSample, expected);
                tc.assertEqual(d.seq, seq);
                expected = expected + d.nSamples;
                seq = seq + 1;
            end
            tc.verifyGreaterThan(expected, 0.8 * tc.Fs * elapsed);
        end

        function incomingSeqErrorsAreCounted(tc)
            tc.TxSeq = 5;
            tc.sendConfig();
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Config, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.Stats.rxSeqErrors, 1);
            tc.sendConfig();   % seq 6: 이어지므로 오류가 아니다
            tc.verifyAck(tc.readMessage(), 1, sdrp.Type.Config, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.Stats.rxSeqErrors, 1);
        end

        function notesGoToNoteFcn(tc)
            % 알림을 NoteFcn에도 보낸다(SG 화면의 알림 칸). 받는 함수가 오류를 내도 명령 처리는 이어지고,
            % 그 오류는 명령 창(stderr)에 "NoteFcn 오류"로 나온다(이 시험의 기록에 한 줄 보이는 것이 정상).
            tc.Board.NoteFcn = @(text) tc.keepNote(text);
            tc.sendConfig();
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Config, sdrp.Status.Ok);
            tc.verifyEqual(tc.Notes, "CONFIG: fc 915000000 Hz, fs 250000 Hz, ch_mask 1, pkt_samples 1000");
            tc.Board.NoteFcn = @(text) error("tVirtualBoard:noteFcn", "시험용으로 일부러 낸 오류");
            tc.sendCommand(sdrp.Type.Start, typecast(uint32(2), 'uint8'));
            tc.verifyAck(tc.readMessage(), 1, sdrp.Type.Start, sdrp.Status.Ok);
            tc.Board.NoteFcn = [];      % 비우면 명령 창에만
            ack = tc.readUntilAck(tc.readData());
            tc.verifyAck(ack, 4, sdrp.Type.Stop, sdrp.Status.Ok);
            tc.verifyEqual(tc.Notes, "CONFIG: fc 915000000 Hz, fs 250000 Hz, ch_mask 1, pkt_samples 1000");
            tc.verifyError(@() tVirtualBoard.assign(tc.Board, "NoteFcn", "알림"), "VirtualBoard:noteFcn");
        end

        %% 연결과 쓰기(.NET 소켓, sg-app 구현 질문 Q1 A)
        function idleCloseAfterTenSeconds(tc)
            % 무응답 닫기(sg-app 설계 3.2): 받는 쪽이 START 뒤 읽지 않으면 운영체제 버퍼가 찬 뒤 보낸 샘플 수가 늘지
            % 않는다. 그때부터 10.0–10.3초 사이에 보드가 연결을 닫고 대기로 돌아간다. 이 시험의 시계로 잰다:
            % 마지막으로 늘어난 step()의 시작부터 닫은 step()의 끝까지(실제 간격보다 길게 잰다).
            tc.Board.NoteFcn = @(text) tc.keepNote(text);
            raw = tc.switchToRaw();
            tc.startRaw(raw, 1000000, 4096);
            rows = zeros(0, 4);         % [step 시작, step 끝, 보낸 샘플 수, 대기인가]
            began = tic;
            while toc(began) < 20
                before = toc(began);
                tc.Board.step();
                rows(end + 1, :) = [before, toc(began), tc.Board.Stats.streamSamples, ...
                    tc.Board.State == "idle"]; %#ok<AGROW>
                if rows(end, 4)
                    break
                end
                pause(max(0, 0.05 - (toc(began) - before)));
            end
            closeRow = find(rows(:, 4), 1);
            tc.assertNotEmpty(closeRow, "20초 안에 닫지 않음");
            samples = rows(1:closeRow, 3);
            tc.assertGreaterThan(samples(end), 0, "멈추기 전에 보낸 것이 있어야 함");
            progressRow = find(samples ~= samples(end), 1, "last") + 1;
            if isempty(progressRow)
                progressRow = 1;
            end
            idle = rows(closeRow, 2) - rows(progressRow, 1);
            tc.log(1, sprintf("보낸 샘플 수가 마지막으로 늘어난 step %.3f s, 닫은 step %.3f s, 간격 %.3f s(채널당 %d 샘플을 넘긴 뒤)", ...
                rows(progressRow, 1), rows(closeRow, 2), idle, samples(end)));
            tc.verifyGreaterThanOrEqual(idle, 10.0);
            tc.verifyLessThanOrEqual(idle, 10.3);
            tc.verifyEqual(tc.Board.Stats.closedByBoard, 1);
            tc.verifyEqual(tc.Board.Stats.lastError, "무응답 10초");
            tc.verifyEqual(tc.Notes(end), "무응답 10초: 연결을 닫음");
            tc.verifyEqual(tc.Board.Peer, "");
            % 받는 쪽은 받아 둔 것을 다 읽은 뒤 연결이 끝났음(RST)을 안다
            closed = false;
            began = tic;
            while ~closed && toc(began) < 3
                try
                    raw.poll();
                    closed = raw.closedByPeer();
                catch
                    closed = true;      % RST 뒤의 Receive 오류
                end
                pause(0.01);
            end
            tc.verifyTrue(closed, "클라이언트가 연결이 닫힌 것을 알아야 함");
        end

        function noLossAfterLag(tc)
            % 밀림 뒤 무손실(FR-22 바탕): 받는 쪽이 5초 읽지 않다가 다시 읽으면 DATA의 seq와 first_sample이 빈틈·겹침
            % 없이 이어진다. 그동안 밀림(Stats.lagSeconds)이 쌓이고, 보관한 것(Stats.pendingBytes)은 한 번에 만드는
            % 블록 하나(MaxCatchUpSeconds 분량)를 넘지 않는다. 다시 읽기 시작해 따라잡는 시간은 기록만 한다.
            fs = 1000000;
            pkt = 4096;
            raw = tc.switchToRaw();
            tc.startRaw(raw, fs, pkt);
            st = struct("seq", 2, "first", 0, "data", 0, "errors", 0);
            st = tc.readRawFor(raw, st, 1.0);
            maxPending = 0;
            maxLag = 0;
            began = tic;
            while toc(began) < 5            % 읽지 않는다
                before = toc(began);
                tc.Board.step();
                maxPending = max(maxPending, tc.Board.Stats.pendingBytes);
                maxLag = max(maxLag, tc.Board.Stats.lagSeconds);
                pause(max(0, 0.05 - (toc(began) - before)));
            end
            caughtUp = NaN;
            began = tic;
            while toc(began) < 15
                st = tc.readRawFor(raw, st, 0.05);
                if tc.Board.Stats.lagSeconds < 0.1 && tc.Board.Stats.pendingBytes == 0
                    caughtUp = toc(began);
                    break
                end
            end
            raw.sendCommand(sdrp.Type.Stop, 2);
            [st, stopAck] = tc.readRawUntilAck(raw, st, sdrp.Type.Stop);
            blockBytes = floor(VirtualBoard.MaxCatchUpSeconds * fs / pkt) * (32 + pkt * 4);
            tc.log(1, sprintf("밀림 최대 %.2f s, 보관 최대 %d B(블록 하나 %d B), 따라잡는 데 %.2f s, DATA %d개, 채널당 %d 샘플", ...
                maxLag, maxPending, blockBytes, caughtUp, st.data, st.first));
            tc.verifyEqual(st.errors, 0, "seq나 first_sample이 이어지지 않음");
            tc.verifyAck(stopAck, st.seq - 1, sdrp.Type.Stop, sdrp.Status.Ok);
            tc.verifyEqual(st.first, tc.Board.Stats.streamSamples, "넘긴 샘플을 모두 받음");
            tc.verifyGreaterThan(st.first, 6 * fs, "멈춘 동안의 몫까지 받음(1 + 5초 넘게)");
            tc.verifyGreaterThanOrEqual(maxLag, 4.0, "5초 멈춤에서 밀림이 4초 넘게 쌓임");
            tc.verifyGreaterThan(maxPending, 0, "넘기지 못한 것을 보관함");
            tc.verifyLessThanOrEqual(maxPending, blockBytes, "보관은 블록 하나까지");
            tc.verifyFalse(isnan(caughtUp), "15초 안에 따라잡음");
        end

        function sentSamplesAreWhatTheSystemTook(tc)
            % "보낸 샘플 수"(Stats.streamSamples)는 운영체제에 다 넘긴 DATA의 샘플 수다(만든 양이 아님). DATA 하나
            % (약 1 MB)를 운영체제가 받아 두는 양보다 크게 하고 받는 쪽이 읽지 않으면, 첫 DATA를 만들었어도 다 넘기지
            % 못하므로 보낸 샘플 수는 0에 머문다. 다시 읽으면 보관한 나머지가 이어져 DATA가 온전히 온다.
            pkt = 262144;
            messageBytes = 32 + 4 * pkt;
            raw = tc.switchToRaw();
            tc.Board.SendBufferSeconds = 0.01;      % 송신 버퍼 약 40 KB
            tc.startRaw(raw, 1000000, pkt);
            b0 = tc.Board.Stats.bytesSent;          % ACK까지 넘긴 양
            rows = zeros(0, 4);                     % [보낸 샘플 수, 다 넘긴 DATA 수, 그 뒤 넘긴 바이트, 보관한 바이트]
            began = tic;
            while toc(began) < 1.5                  % 읽지 않는다
                before = toc(began);
                tc.Board.step();
                s = tc.Board.Stats;
                rows(end + 1, :) = [s.streamSamples, s.dataMessages, s.bytesSent - b0, s.pendingBytes]; %#ok<AGROW>
                pause(max(0, 0.05 - (toc(began) - before)));
            end
            tc.log(1, sprintf("읽지 않은 1.5초: 넘긴 DATA 바이트 %d B(DATA 하나 %d B), 보관 %d B, 보낸 샘플 수 %d", ...
                rows(end, 3), messageBytes, rows(end, 4), rows(end, 1)));
            tc.verifyEqual(rows(:, 1), rows(:, 2) * pkt, "보낸 샘플 수 = 다 넘긴 DATA 수 × 패킷");
            tc.verifyEqual(rows(:, 2), floor(rows(:, 3) / messageBytes), "다 넘긴 DATA 수는 넘긴 바이트로 정해짐");
            tc.verifyEqual(rows(end, 1), 0, "첫 DATA를 다 넘기지 못함");
            tc.verifyGreaterThan(rows(end, 3), 0, "운영체제가 일부는 받아 둠");
            tc.verifyGreaterThan(rows(end, 4), 0, "넘기지 못한 나머지를 보관함");
            st = struct("seq", 2, "first", 0, "data", 0, "errors", 0);
            st = tc.readRawFor(raw, st, 1.0);
            raw.sendCommand(sdrp.Type.Stop, 2);
            [st, stopAck] = tc.readRawUntilAck(raw, st, sdrp.Type.Stop);
            tc.verifyAck(stopAck, st.seq - 1, sdrp.Type.Stop, sdrp.Status.Ok);
            tc.verifyGreaterThanOrEqual(st.data, 1, "다시 읽으면 DATA가 옴");
            tc.verifyEqual(st.errors, 0, "seq나 first_sample이 이어지지 않음");
            tc.verifyEqual(st.first, tc.Board.Stats.streamSamples, "넘긴 샘플을 모두 받음");
        end

        function reconnectRightAway(tc)
            % 바로 다시 접속(sg-app 설계 3.3, Q4): 끊고 곧바로(그 사이 step() 없이) 다시 접속해 CONFIG를 보내기를
            % 20번. 매번 접속이 0.2초 안에 붙고, 끊은 때부터 1초 안에 ACK(CONFIG)가 온다. 새 연결의 seq와
            % first_sample은 0부터다. 홀수 번째는 표시기처럼 STOP → ACK(STOP) → 닫기, 짝수 번째는 전송 중에 RST로 끊는다.
            raw = tc.switchToRaw();
            tc.startRaw(raw, tc.Fs, tc.Pkt);
            connectSeconds = zeros(1, 20);
            ackSeconds = zeros(1, 20);
            for k = 1:20
                if mod(k, 2) == 1
                    raw.sendCommand(sdrp.Type.Stop, 2);
                    st = struct("seq", NaN, "first", NaN, "data", 0, "errors", 0);
                    tc.readRawUntilAck(raw, st, sdrp.Type.Stop);
                    closedAt = tic;
                    raw.close();
                else
                    closedAt = tic;
                    raw.closeAbruptly();
                end
                raw = RawClient("127.0.0.1", tc.Port);
                tc.addTeardown(@() raw.close());
                connectSeconds(k) = raw.ConnectSeconds;
                raw.sendCommand(sdrp.Type.Config, 0, tc.configPayload());
                ack = tc.nextRaw(raw, 3);
                ackSeconds(k) = toc(closedAt);
                tc.verifyAck(ack, 0, sdrp.Type.Config, sdrp.Status.Ok);
                raw.sendCommand(sdrp.Type.Start, 1, typecast(uint32(0), 'uint8'));
                tc.verifyAck(tc.nextRaw(raw, 3), 1, sdrp.Type.Start, sdrp.Status.Ok);
                d = tc.nextRaw(raw, 3);
                tc.verifyEqual([d.type, d.seq, d.firstSample], [double(sdrp.Type.Data), 2, 0], sprintf("%d번째", k));
            end
            tc.log(1, sprintf("접속 시간 최대 %.4f s, 끊은 때부터 ACK(CONFIG)까지 최대 %.3f s(중앙값 %.3f s)", ...
                max(connectSeconds), max(ackSeconds), median(ackSeconds)));
            tc.verifyLessThanOrEqual(max(connectSeconds), 0.2);
            tc.verifyLessThanOrEqual(max(ackSeconds), 1.0);
            tc.verifyEqual(tc.Board.Stats.connections, 22);     % tcpclient 1 + RawClient 21
            tc.verifyEqual(tc.Board.Stats.closedByBoard, 0);
        end

        function secondClientWaitsUntilFirstLeaves(tc)
            % 한 번에 연결 하나(ADR-02): 연결이 있는 동안 온 두 번째 접속에는 응답하지 않는다. 운영체제의 대기열에서
            % TCP 접속은 이뤄지지만 보드는 받지 않는다. 첫 연결이 끝나면 다음 step()에서 받아, 그동안 온 CONFIG에 답한다.
            first = tc.Board.Peer;
            tc.verifyTrue(startsWith(first, "127.0.0.1:"), "접속한 쪽 주소:포트");
            second = RawClient("127.0.0.1", tc.Port);
            tc.addTeardown(@() second.close());
            second.sendCommand(sdrp.Type.Config, 0, tc.configPayload());
            tc.pump(0.5);
            tc.verifyEqual(second.available(), 0, "첫 연결이 있는 동안에는 응답하지 않음");
            tc.verifyEqual(tc.Board.Peer, first);
            tc.verifyEqual(tc.Board.Stats.connections, 1);
            tc.Client = [];                                     % 첫 연결이 끝난다
            tc.verifyAck(tc.nextRaw(second, 3), 0, sdrp.Type.Config, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.Peer, second.LocalEndPoint);
            tc.verifyEqual(tc.Board.State, "ready");
            tc.verifyEqual(tc.Board.Stats.connections, 2);
        end

        function boardClosesSocketWhenClientLeaves(tc)
            % 상대가 보내는 쪽을 닫으면(FIN) 보드는 끊김으로 보고 그 연결의 소켓을 닫는다(flush 없음). 그래서 상대는
            % 남은 것을 읽은 뒤 연결의 끝을 받는다. 보드는 대기로 돌아가 다음 접속을 받는다.
            raw = tc.switchToRaw();
            tc.startRaw(raw, tc.Fs, tc.Pkt);
            tc.pump(0.2);
            raw.shutdownSend();
            tc.waitFor(@() tc.Board.State == "idle", 3);
            tc.verifyEqual(tc.Board.State, "idle");
            tc.verifyEqual(tc.Board.Peer, "");
            tc.verifyEqual(tc.Board.Stats.closedByBoard, 0, "상대가 끊은 것");
            closed = false;
            began = tic;
            while ~closed && toc(began) < 2
                tc.Board.step();
                raw.poll();
                closed = raw.closedByPeer();
                pause(0.01);
            end
            tc.verifyTrue(closed, "보드가 소켓을 닫아 상대가 연결의 끝을 받음");
            tc.connect();
            tc.sendConfig();
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Config, sdrp.Status.Ok);
        end
    end

    methods (Access = private)
        function keepNote(tc, text)
            tc.Notes(end + 1, 1) = text;
        end

        function raw = switchToRaw(tc)
            % 준비 단계의 tcpclient를 끊고 RawClient로 다시 접속한다.
            tc.Client = [];
            tc.waitFor(@() tc.Board.State == "idle", 3);
            tc.assertEqual(tc.Board.State, "idle");
            raw = RawClient("127.0.0.1", tc.Port);
            tc.addTeardown(@() raw.close());
            tc.waitFor(@() tc.Board.State == "unconfigured", 3);
            tc.assertEqual(tc.Board.State, "unconfigured");
        end

        function startRaw(tc, raw, fsHz, pkt)
            raw.sendCommand(sdrp.Type.Config, 0, tc.configPayload(fsHz = fsHz, pktSamples = pkt));
            tc.verifyAck(tc.nextRaw(raw, 3), 0, sdrp.Type.Config, sdrp.Status.Ok);
            raw.sendCommand(sdrp.Type.Start, 1, typecast(uint32(0), 'uint8'));
            tc.verifyAck(tc.nextRaw(raw, 3), 1, sdrp.Type.Start, sdrp.Status.Ok);
            tc.assertEqual(tc.Board.State, "streaming");
        end

        function m = nextRaw(tc, raw, timeout)
            % RawClient의 다음 메시지 하나. 올 때까지 step()을 50 ms마다 부른다.
            began = tic;
            m = raw.next();
            while isempty(m) && toc(began) < timeout
                before = toc(began);
                tc.Board.step();
                m = raw.next();
                if isempty(m)
                    pause(max(0, 0.05 - (toc(began) - before)));
                    m = raw.next();
                end
            end
            tc.assertNotEmpty(m, "보드의 응답이 없음");
        end

        function st = readRawFor(tc, raw, st, seconds)
            % seconds 동안 step()을 50 ms마다 부르고, 그 사이에는 표시기처럼 계속 읽는다. 받은 것의 seq와
            % first_sample이 이어지는지 센다. poll()은 한 번에 수신 버퍼 하나(65,536 B)까지만 읽으므로, 받은 바이트가
            % 있으면 쉬지 않고 다시 읽고 없을 때만 2 ms 쉰다. 읽을 때마다 쉬면 pause(0.002)가 약 15 ms 걸리는 실행에서
            % 받는 속도가 약 4 MB/s에 묶여 1 MS/s의 밀림을 따라잡지 못한다(작업 261223-sg-lag-test). 50 ms에 한 번만
            % 읽어도 같은 까닭으로 1 MS/s를 따라가지 못한다(개발 확인 pc-run-app09의 new1).
            began = tic;
            while toc(began) < seconds
                before = toc(began);
                tc.Board.step();
                while toc(began) - before < 0.05
                    had = raw.ReceivedBytes;
                    st = tVirtualBoard.absorb(st, raw.poll());
                    if raw.ReceivedBytes == had
                        pause(0.002);
                    end
                end
            end
        end

        function [st, ack] = readRawUntilAck(tc, raw, st, cmdType)
            % cmdType의 ACK가 올 때까지 읽는다(그 앞의 DATA도 이어지는지 센다).
            began = tic;
            while toc(began) < 5
                tc.Board.step();
                messages = raw.poll();
                isAck = [messages.type] == double(sdrp.Type.Ack);
                hit = find(isAck & arrayfun(@(m) ~isempty(m.payload) && m.payload(1) == cmdType, messages), 1);
                if ~isempty(hit)
                    st = tVirtualBoard.absorb(st, messages(1:hit));
                    ack = messages(hit);
                    return
                end
                st = tVirtualBoard.absorb(st, messages);
                pause(0.01);
            end
            tc.assertFail("ACK가 오지 않음");
        end

        function closeAll(tc)
            tc.Client = [];
            if ~isempty(tc.Board) && isvalid(tc.Board)
                tc.Board.close();
            end
        end

        function connect(tc)
            tc.Client = tcpclient("127.0.0.1", tc.Port, "Timeout", 3);
            tc.TxSeq = 0;
            tc.waitFor(@() tc.Board.State == "unconfigured", 3);
            tc.assertEqual(tc.Board.State, "unconfigured");
        end

        function pump(tc, seconds)
            began = tic;
            while toc(began) < seconds
                tc.Board.step();
                pause(0.01);
            end
        end

        function waitFor(tc, condition, timeout)
            began = tic;
            while ~condition() && toc(began) < timeout
                tc.Board.step();
                pause(0.01);
            end
        end

        function payload = configPayload(tc, options)
            arguments
                tc
                options.fcHz = tc.Fc
                options.fsHz = tc.Fs
                options.bwHz = 200000
                options.chMask = 1
                options.gainMode = 0
                options.gainDb = 0
                options.pktSamples = tc.Pkt
            end
            payload = [typecast(uint64(options.fcHz), 'uint8'), typecast(uint32(options.fsHz), 'uint8'), ...
                typecast(uint32(options.bwHz), 'uint8'), uint8(options.chMask), uint8(options.gainMode), ...
                typecast(int16(options.gainDb), 'uint8'), typecast(uint32(options.pktSamples), 'uint8')];
        end

        function sendConfig(tc, varargin)
            tc.sendCommand(sdrp.Type.Config, tc.configPayload(varargin{:}));
        end

        function sendCommand(tc, msgType, payload)
            write(tc.Client, [sdrp.packHeader(msgType, tc.TxSeq, numel(payload)), payload], "uint8");
            tc.TxSeq = tc.TxSeq + 1;
        end

        function startStream(tc, nBlocks)
            tc.sendConfig();
            tc.assertEqual(tc.readMessage().type, double(sdrp.Type.Ack));
            tc.sendCommand(sdrp.Type.Start, typecast(uint32(nBlocks), 'uint8'));
            tc.verifyAck(tc.readMessage(), 1, sdrp.Type.Start, sdrp.Status.Ok);
        end

        function message = readMessage(tc, stepBoard)
            % 보드가 보낸 메시지 하나를 읽는다. 필요한 만큼 보드를 돌린다.
            if nargin < 2
                stepBoard = true;
            end
            if stepBoard
                tc.waitFor(@() tc.Client.NumBytesAvailable >= 16, 3);
            end
            tc.assertGreaterThanOrEqual(tc.Client.NumBytesAvailable, 16, '보드의 응답이 없음');
            header = sdrp.unpackHeader(uint8(read(tc.Client, 16, "uint8")));
            if stepBoard
                tc.waitFor(@() tc.Client.NumBytesAvailable >= header.payloadLen, 3);
            end
            tc.assertGreaterThanOrEqual(tc.Client.NumBytesAvailable, header.payloadLen);
            message = header;
            message.payload = uint8([]);
            if header.payloadLen > 0
                message.payload = uint8(reshape(read(tc.Client, header.payloadLen, "uint8"), 1, []));
            end
        end

        function d = readData(tc, varargin)
            m = tc.readMessage(varargin{:});
            tc.assertEqual(m.type, double(sdrp.Type.Data), 'DATA가 아님');
            d = tVirtualBoard.parseData(m);
            tc.assertEqual(numel(m.payload), 16 + d.nSamples * d.numCh * 4);
        end

        function [ack, last] = readUntilAck(tc, last, previousAckSeq)
            % ACK가 나올 때까지 DATA를 읽으며 이어지는지 확인한다. last는 마지막 DATA.
            % 바로 앞에 ACK가 끼어 있었다면 그 seq를 previousAckSeq로 준다.
            expectedSeq = last.seq + 1;
            if nargin >= 3
                expectedSeq = previousAckSeq + 1;
            end
            for guard = 1:10000 %#ok<NASGU>
                m = tc.readMessage();
                tc.assertEqual(m.seq, expectedSeq);
                expectedSeq = expectedSeq + 1;
                if m.type == double(sdrp.Type.Ack)
                    ack = m;
                    return
                end
                d = tVirtualBoard.parseData(m);
                tc.assertEqual(d.firstSample, last.firstSample + last.nSamples);
                last = d;
            end
            tc.assertFail('ACK가 오지 않음');
        end

        function verifyAck(tc, message, seq, cmdType, status)
            tc.verifyEqual(message.type, double(sdrp.Type.Ack));
            tc.verifyEqual(message.seq, seq);
            tc.verifyEqual(message.payload, sdrp.packAck(cmdType, status));
        end

        function verifyClosedAfter(tc, bytes)
            % 잘못된 바이트를 보내면 보드가 응답 없이 연결을 닫고, 다시 접속할 수 있다.
            write(tc.Client, bytes, "uint8");
            tc.waitFor(@() tc.Board.Stats.closedByBoard == 1, 3);
            tc.verifyEqual(tc.Board.Stats.closedByBoard, 1);
            tc.verifyEqual(tc.Board.State, "idle");
            tc.verifyGreaterThan(strlength(tc.Board.Stats.lastError), 0);
            tc.verifyEqual(tc.Board.Stats.acks, 0);
            tc.Client = [];
            tc.connect();
            tc.sendConfig();
            tc.verifyAck(tc.readMessage(), 0, sdrp.Type.Config, sdrp.Status.Ok);
        end
    end

    methods (Static, Access = private)
        function st = absorb(st, messages)
            % 받은 메시지들의 seq와 DATA의 first_sample이 앞에서 이어지는지 센다(st.seq가 NaN이면 세지 않음).
            if isempty(messages) || isnan(st.seq)
                return
            end
            seqs = [messages.seq];
            st.errors = st.errors + nnz(seqs ~= st.seq + (0:numel(seqs) - 1));
            st.seq = seqs(end) + 1;
            data = messages([messages.type] == double(sdrp.Type.Data));
            if ~isempty(data)
                n = [data.nSamples];
                expected = st.first + [0, cumsum(n(1:end - 1))];
                st.errors = st.errors + nnz([data.firstSample] ~= expected);
                st.first = data(end).firstSample + n(end);
                st.data = st.data + numel(data);
            end
        end

        function assign(obj, name, value)
            obj.(name) = value;
        end

        function d = parseData(message)
            p = message.payload;
            d.seq = message.seq;
            d.firstSample = double(typecast(p(1:8), 'uint64'));
            d.numCh = double(typecast(p(9:10), 'uint16'));
            d.fmt = double(typecast(p(11:12), 'uint16'));
            d.nSamples = double(typecast(p(13:16), 'uint32'));
            d.iq = reshape(typecast(p(17:end), 'int16'), 2 * d.numCh, []).';
        end
    end
end
