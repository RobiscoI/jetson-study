classdef tVirtualBoard < matlab.unittest.TestCase
    % VirtualBoard 시험. 같은 MATLAB 안에서 tcpclient로 접속해 ICD의 절차와
    % ICD가 정하지 않은 상황의 처리(docs/interface.md)를 확인한다.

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
    end

    methods (TestClassSetup)
        function setup(tc)
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(fileparts(mfilename('fullpath')))));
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
    end

    methods (Access = private)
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
