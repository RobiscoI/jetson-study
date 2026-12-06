classdef tVirtualBoardUdp < matlab.unittest.TestCase
    % VirtualBoard의 UDP DATA(팀 ICD 확장 제안의 실험 기능) 시험. 같은 MATLAB 안에서 RawClient(TCP, 명령)와
    % UdpReceiver(UDP, DATA)로 127.0.0.1의 보드에 붙는다. 보드는 시험이 돌린다: step()은 50 ms마다, pump()는
    % 5 ms마다(SgApp의 두 timer와 같은 주기). 시간에 기대는 판정은 간격이 거친 matlab -batch에서도 맞게 보낸 수,
    % 번호, 상한 같은 불변식으로 본다.
    % 기준: docs/aidlc/intents/261205-udp-data/construction/sg-udp/design.md 3.3 "시험 방법"(U1–U17). U18(상한이 지난
    % 시간을 따름, 구현 질문 Q1 A)과 U19(.NET 안의 송신 반복문)는 3.4에서 더했다.

    properties (Constant)
        Fc = 915000000
        Fs = 250000
        Pkt = 360
    end

    properties
        Board
        Source
        Client
        Rx
        Port
        TxSeq = 0
        Holds = {}      % 시험이 차지한 소켓(닫기)
    end

    methods (TestClassSetup)
        function setup(tc)
            here = fileparts(mfilename('fullpath'));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(here)));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fullfile(here, "helpers")));
        end
    end

    methods (TestMethodSetup)
        function openBoard(tc)
            tc.addTeardown(@() tc.closeAll());
            tc.reopen(@VirtualBoard, true);
        end
    end

    methods (Test)
        function udpOffRepliesEnosys(tc)
            % U1 (FR-02, T1; FR-11): UDP 허용을 끄면 TRANSPORT는 길이·값과 관계없이 -38이고, 그 뒤는 지금처럼 TCP다.
            tc.reopen(@VirtualBoard, false);
            tc.sendTransport(1, tc.Rx.Port);
            tc.verifyAck(tc.nextTcp(), 0, sdrp.Type.Transport, sdrp.Status.Enosys);
            tc.sendTransport(0, 0);
            tc.verifyAck(tc.nextTcp(), 1, sdrp.Type.Transport, sdrp.Status.Enosys);
            tc.send(sdrp.Type.Transport, uint8([1 0 0 0 0 0 0]));
            tc.verifyAck(tc.nextTcp(), 2, sdrp.Type.Transport, sdrp.Status.Enosys);
            tc.verifyEqual(tc.Board.DataPath, "tcp");
            tc.verifyTcpStream(3);
            tc.verifyEmpty(tc.Rx.Datagrams);
            tc.verifyEqual(tc.Board.Stats.udpDatagrams, 0);
        end

        function badTransportGetsEinval(tc)
            % U2 (FR-01, T2): 값 오류와 길이 7·9는 -22이고 연결이 남는다. 그 뒤 START는 TCP. 길이 65는 응답 없이 닫힌다.
            bad = {uint8([2 0 0 0 0 0 0 0]), ...                        % data_transport 2
                [uint8([1 1]), typecast(uint16(6000), 'uint8'), uint8([0 0 0 0])], ...   % reserved0
                [uint8([1 0]), typecast(uint16(6000), 'uint8'), uint8([1 0 0 0])], ...   % reserved1
                sdrp.packTransport(1, 0), ...                           % UDP인데 포트 0
                sdrp.packTransport(0, 6000), ...                        % TCP인데 포트가 있음
                uint8([1 0 112 23 0 0 0]), ...                          % 길이 7
                uint8([1 0 112 23 0 0 0 0 0])};                         % 길이 9
            for k = 1:numel(bad)
                tc.send(sdrp.Type.Transport, bad{k});
                tc.verifyAck(tc.nextTcp(), k - 1, sdrp.Type.Transport, sdrp.Status.Einval);
                tc.verifyEqual(tc.Board.State, "unconfigured");
                tc.verifyEqual(tc.Board.DataPath, "tcp");
            end
            tc.verifyTcpStream(numel(bad));         % 보드의 ACK seq는 7부터
            tc.verifyEmpty(tc.Rx.Datagrams);
            tc.verifyEqual(tc.Board.Stats.closedByBoard, 0);

            acks = tc.Board.Stats.acks;
            tc.send(sdrp.Type.Transport, zeros(1, 65, 'uint8'));
            tc.waitFor(@() tc.Board.Stats.closedByBoard == 1, 3);
            tc.verifyEqual(tc.Board.Stats.closedByBoard, 1);
            tc.verifyEqual(tc.Board.State, "idle");
            tc.verifyEqual(tc.Board.Stats.acks, acks);      % ACK 없이 닫음
            tc.verifyTrue(tc.Client.closedByPeer());
        end

        function transportWhileStreamingRejected(tc)
            % U3 (FR-01): 전송 중 TRANSPORT는 -22이고 전송은 같은 경로로 이어진다(UDP, TCP 각각).
            tc.startUdp(tc.Fs, 1, tc.Pkt, 0);        % ACK seq 0, 1, 2
            tc.drive(0.3);
            before = tc.Board.Stats.udpDatagrams;
            tc.verifyGreaterThan(before, 0);
            tc.sendTransport(0, 0);
            tc.verifyAck(tc.nextTcp(), 3, sdrp.Type.Transport, sdrp.Status.Einval);
            tc.drive(0.3);
            tc.verifyEqual(tc.Board.DataPath, "udp");
            tc.verifyGreaterThan(tc.Board.Stats.udpDatagrams, before);
            tc.stopAndDrain(4);
            tc.verifyContiguous(tc.Rx.Datagrams, 0, tc.Board.Stats.udpSkippedSamples);

            % TCP로 전송 중
            tc.sendTransport(0, 0);
            tc.verifyAck(tc.nextTcp(), 5, sdrp.Type.Transport, sdrp.Status.Ok);
            tc.Rx.clear();
            tc.send(sdrp.Type.Start, typecast(uint32(0), 'uint8'));
            tc.verifyAck(tc.nextTcp(), 6, sdrp.Type.Start, sdrp.Status.Ok);
            tc.sendTransport(1, tc.Rx.Port);
            m = tc.nextTcpSkippingData();
            tc.verifyAck(m, m.seq, sdrp.Type.Transport, sdrp.Status.Einval);
            tc.drive(0.2);
            tc.verifyEqual(tc.Board.DataPath, "tcp");
            tc.verifyEmpty(tc.Rx.Datagrams);
        end

        function datagramSizeLimit(tc)
            % U4 (FR-04, T3): UDP 연결의 CONFIG 한도와, 한도를 넘는 설정 뒤의 TRANSPORT(UDP).
            tc.sendTransport(1, tc.Rx.Port);
            tc.verifyAck(tc.nextTcp(), 0, sdrp.Type.Transport, sdrp.Status.Ok);
            cases = [1 361 -22; 1 360 0; 3 181 -22; 3 180 0; 2 360 0; 2 361 -22];
            for k = 1:size(cases, 1)
                before = tc.Board.Config;
                tc.sendConfig(tc.Fs, cases(k, 1), cases(k, 2));
                tc.verifyAck(tc.nextTcp(), k, sdrp.Type.Config, int32(cases(k, 3)));
                if cases(k, 3) == 0
                    tc.verifyEqual([tc.Board.Config.chMask, tc.Board.Config.pktSamples], cases(k, 1:2));
                else
                    tc.verifyEqual(tc.Board.Config, before);    % 앞 설정이 남음
                end
            end
            % TCP에서 한도를 넘는 설정을 받아들인 뒤 UDP를 요청하면 -22
            n = size(cases, 1) + 1;
            tc.sendTransport(0, 0);
            tc.verifyAck(tc.nextTcp(), n, sdrp.Type.Transport, sdrp.Status.Ok);
            tc.sendConfig(tc.Fs, 1, 361);
            tc.verifyAck(tc.nextTcp(), n + 1, sdrp.Type.Config, sdrp.Status.Ok);
            tc.sendTransport(1, tc.Rx.Port);
            tc.verifyAck(tc.nextTcp(), n + 2, sdrp.Type.Transport, sdrp.Status.Einval);
            tc.verifyEqual(tc.Board.DataPath, "tcp");
            tc.verifyEqual(tc.Board.Config.pktSamples, 361);
            % 2채널 181도 같음
            tc.sendConfig(tc.Fs, 3, 181);
            tc.verifyAck(tc.nextTcp(), n + 3, sdrp.Type.Config, sdrp.Status.Ok);
            tc.sendTransport(1, tc.Rx.Port);
            tc.verifyAck(tc.nextTcp(), n + 4, sdrp.Type.Transport, sdrp.Status.Einval);
        end

        function udpPortBusyGivesEio(tc)
            % U5 (FR-01): 보드의 UDP 포트를 다른 소켓이 쓰고 있으면 -5, 전송은 TCP로. 풀리면 다시 고를 수 있다.
            hold = tc.holdUdp(tc.Port);
            tc.sendTransport(1, tc.Rx.Port);
            tc.verifyAck(tc.nextTcp(), 0, sdrp.Type.Transport, sdrp.Status.Eio);
            tc.verifyEqual(tc.Board.DataPath, "tcp");
            tc.verifyEmpty(tc.Board.Stats.udpKeepAlive);
            tc.verifyTcpStream(1);
            tc.verifyEmpty(tc.Rx.Datagrams);
            hold.Close();
            tc.sendTransport(1, tc.Rx.Port);
            tc.verifyAck(tc.nextTcp(), 7, sdrp.Type.Transport, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.DataPath, "udp");
        end

        function normalUdpStream(tc)
            % U6 (FR-05, FR-06): 출발 주소, 길이, 헤더, seq, first_sample, IQ. TCP로는 ACK만 오고 그 seq가 이어진다.
            tc.Rx.KeepData = true;
            tc.startUdp(tc.Fs, 1, tc.Pkt, 0);
            tc.drive(1.0);
            tc.stopAndDrain(3);
            got = tc.Rx.Datagrams;
            tc.assertGreaterThan(numel(got), 100);
            tc.verifyEqual(numel(got), tc.Board.Stats.udpDatagrams);
            tc.verifyEqual(unique([got.from]), "127.0.0.1:" + tc.Port);
            tc.verifyEqual(unique([got.length]), 32 + tc.Pkt * 4);
            tc.verifyEqual(unique([got.type]), double(sdrp.Type.Data));
            tc.verifyTrue(all([got.headerOk]), "magic, version, reserved, fmt");
            tc.verifyEqual(unique([got.payloadLen]), 16 + tc.Pkt * 4);
            tc.verifyEqual(unique([got.numCh]), 1);
            tc.verifyEqual(unique([got.nSamples]), tc.Pkt);
            tc.verifyContiguous(got, 0, 0);
            tc.verifyEqual(tc.Board.Stats.udpSkippedSamples, 0);
            reference = CwToneSource(tc.Fc + 25000, -10);
            reference.reset(tc.Fc, tc.Fs);
            want = reference.step(numel(got) * tc.Pkt);
            tc.verifyEqual(vertcat(got.iq), want);
            tc.verifyEqual(tc.Board.Stats.streamSamples, numel(got) * tc.Pkt);
            tc.verifyEqual(tc.Client.ReceivedBytes, 4 * 24);    % ACK 넷(헤더 16 + 8)만

            % 2채널(블록 180): 두 채널이 같다
            tc.Rx.clear();
            tc.sendConfig(tc.Fs, 3, 180);
            tc.verifyAck(tc.nextTcp(), 4, sdrp.Type.Config, sdrp.Status.Ok);
            tc.send(sdrp.Type.Start, typecast(uint32(5), 'uint8'));
            tc.verifyAck(tc.nextTcp(), 5, sdrp.Type.Start, sdrp.Status.Ok);
            tc.verifyAck(tc.nextTcp(), 6, sdrp.Type.Stop, sdrp.Status.Ok);
            tc.Rx.poll();
            got = tc.Rx.Datagrams;
            tc.assertEqual(numel(got), 5);
            tc.verifyEqual(unique([got.length]), 32 + 180 * 8);
            tc.verifyTrue(all([got.headerOk]), "magic, version, reserved, fmt");
            iq = vertcat(got.iq);
            tc.verifyEqual(iq(:, 1:2), iq(:, 3:4));
            tc.verifyContiguous(got, 0, 0);
        end

        function newPortEachStream(tc)
            % U7 (FR-06, FR-08): STOP 뒤 새 포트로 TRANSPORT(UDP), START. 새 스트림의 seq와 first_sample이 0부터이고,
            % 앞 포트에는 ACK(STOP) 뒤 아무것도 오지 않는다.
            tc.startUdp(tc.Fs, 1, tc.Pkt, 0);
            tc.drive(0.3);
            tc.stopAndDrain(3);
            first = tc.Rx;
            countAtStop = numel(first.Datagrams);
            tc.verifyEqual(countAtStop, tc.Board.Stats.udpDatagrams);
            second = UdpReceiver();
            tc.addTeardown(@() second.close());
            tc.sendTransport(1, second.Port);
            tc.verifyAck(tc.nextTcp(), 4, sdrp.Type.Transport, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.UdpTarget, "127.0.0.1:" + second.Port);
            tc.send(sdrp.Type.Start, typecast(uint32(0), 'uint8'));
            tc.verifyAck(tc.nextTcp(), 5, sdrp.Type.Start, sdrp.Status.Ok);
            tc.drive(0.3, second);
            first.poll();
            tc.verifyEqual(numel(first.Datagrams), countAtStop);
            got = second.Datagrams;
            tc.assertNotEmpty(got);
            tc.verifyEqual(got(1).seq, 0);
            tc.verifyEqual(got(1).firstSample, 0);
            tc.verifyContiguous(got, 0, tc.Board.Stats.udpSkippedSamples);
        end

        function backToTcpClosesUdp(tc)
            % U8 (FR-01, FR-11): TRANSPORT(UDP) 뒤 TRANSPORT(TCP). DATA는 TCP로 오고 UDP 소켓이 닫힌다.
            tc.sendTransport(1, tc.Rx.Port);
            tc.verifyAck(tc.nextTcp(), 0, sdrp.Type.Transport, sdrp.Status.Ok);
            tc.sendTransport(0, 0);
            tc.verifyAck(tc.nextTcp(), 1, sdrp.Type.Transport, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.DataPath, "tcp");
            tc.verifyEqual(tc.Board.UdpTarget, "");
            tc.verifyEmpty(tc.Board.Stats.udpKeepAlive);
            hold = tc.holdUdp(tc.Port);     % 보드가 UDP 포트를 놓았다
            hold.Close();
            tc.verifyTcpStream(2);
            tc.verifyEmpty(tc.Rx.Datagrams);
        end

        function skipAfterStall(tc)
            % U9 (FR-07): 전송 중 0.6초 동안 step()·pump()를 부르지 않은 뒤 한 번 부르면, 한 번 분량만 보내고 나머지는
            % 건너뛰어 first_sample로 드러낸다. 건너뛴 만큼 신호원의 샘플 번호도 나아간다(구현 질문 Q3 A): first_sample이
            % n인 샘플이 신호원의 n번 샘플이다. 톤을 25,001 Hz에 두어(주기 250,000샘플) 건너뛴 양(360의 배수)이 주기의
            % 배수가 되지 않게 한다(25 kHz면 주기 10샘플이라 번호를 옮기지 않아도 같은 값이 나온다).
            tc.Source.RfHz = tc.Fc + 25001;
            tc.Rx.KeepData = true;
            tc.startUdp(tc.Fs, 1, tc.Pkt, 0);
            tc.drive(0.3);
            tc.Rx.poll();
            last = tc.Rx.Datagrams(end);
            skippedBefore = tc.Board.Stats.udpSkippedSamples;
            pause(0.6);
            tc.Board.pump();
            tc.Rx.poll();
            after = tc.Rx.Datagrams([tc.Rx.Datagrams.seq] > last.seq);
            % 0.6초 만의 차례라 상한은 최대(20 ms 분량)이고, 건너뛴 뒤 남긴 것이 꼭 그만큼이다.
            cap = floor(max(tc.Board.UdpBurstSeconds, VirtualBoard.UdpBurstMaxSeconds) * tc.Fs / tc.Pkt);
            tc.assertNotEmpty(after);
            tc.verifyEqual(numel(after), cap);
            jump = after(1).firstSample - (last.firstSample + tc.Pkt);
            tc.verifyEqual(jump, tc.Board.Stats.udpSkippedSamples - skippedBefore);
            tc.verifyLessThanOrEqual(abs(0.6 * tc.Fs - jump), 0.2 * tc.Fs + tc.Pkt);
            tc.verifyGreaterThanOrEqual(tc.Board.Stats.udpSkipEvents, 1);
            tc.verifyEqual(after(1).seq, last.seq + 1);     % seq는 건너뛰지 않는다
            tc.verifyEqual(mod(jump, tc.Pkt), 0);
            tc.verifyEqual(diff([after.firstSample]), repmat(tc.Pkt, 1, numel(after) - 1));
            reference = CwToneSource(tc.Fc + 25001, -10);
            reference.reset(tc.Fc, tc.Fs, after(1).firstSample);
            tc.verifyEqual(vertcat(after.iq), reference.step(numel(after) * tc.Pkt), "건너뛴 뒤의 IQ");
        end

        function burstCapAndSkipAccounting(tc)
            % U10 (NFR-08, FR-07): 한 번에 보내는 수가 상한 이하이고, 받은 수와 건너뛴 양이 통계와 맞는다.
            conditions = [1e6 1 360; 2e6 3 180];
            for k = 1:size(conditions, 1)
                tc.Rx.clear();
                fs = conditions(k, 1);
                if k == 1
                    tc.startUdp(fs, conditions(k, 2), conditions(k, 3), 0);
                    ackSeq = 3;
                else
                    tc.sendConfig(fs, conditions(k, 2), conditions(k, 3));
                    tc.verifyAck(tc.nextTcp(), ackSeq, sdrp.Type.Config, sdrp.Status.Ok);
                    tc.send(sdrp.Type.Start, typecast(uint32(0), 'uint8'));
                    tc.verifyAck(tc.nextTcp(), ackSeq + 1, sdrp.Type.Start, sdrp.Status.Ok);
                    ackSeq = ackSeq + 2;
                end
                tc.drive(2.0);
                tc.stopAndDrain(ackSeq);
                ackSeq = ackSeq + 1;
                got = tc.Rx.Datagrams;
                cap = floor(max(tc.Board.UdpBurstSeconds, VirtualBoard.UdpBurstMaxSeconds) * fs / conditions(k, 3));
                tc.verifyLessThanOrEqual(tc.Board.Stats.udpMaxBurst, cap, sprintf("조건 %d", k));
                tc.verifyGreaterThan(tc.Board.Stats.udpMaxBurst, 0);
                tc.verifyEqual(numel(got), tc.Board.Stats.udpDatagrams);
                tc.verifyEqual(tc.Board.Stats.streamSamples, numel(got) * conditions(k, 3));
                tc.verifyContiguous(got, 0, tc.Board.Stats.udpSkippedSamples);
                tc.log(matlab.unittest.Verbosity.Terse, sprintf( ...
                    "U10 조건 %d: 데이터그램 %d, 한 번에 최대 %d(상한 %d), 건너뜀 %d 샘플 %d번", k, numel(got), ...
                    tc.Board.Stats.udpMaxBurst, cap, tc.Board.Stats.udpSkippedSamples, tc.Board.Stats.udpSkipEvents));
            end
        end

        function burstFollowsInterval(tc)
            % U18 (NFR-08, 구현 질문 Q1 A): 한 번에 보내는 양은 10 ms 분량, 직전 차례 뒤 지난 시간이 더 길면 그 시간 분량
            % (새로 보낼 때가 된 블록 수), 최대 20 ms 분량이다. (1) 보드에서: 밀림을 0.2초 안으로 만들어 둔 뒤(건너뛰지
            % 않게) pump()를 차례로 부른다. (2) 상한 계산만: 차례 간격을 정해 10초를 흉내 내어, 간격이 20 ms 이하이면 밀림이
            % 늘지 않는지(블록으로 자르고 남은 몫이 쌓이지 않는지) 본다.
            fs = 1e6;
            pkt = 360;
            cap10 = floor(0.010 * fs / pkt);        % 27
            cap20 = floor(0.020 * fs / pkt);        % 55
            tc.startUdp(fs, 1, pkt, 0);
            pause(0.1);                             % 0.1초 밀림(277개 분량)
            sent = tc.Board.Stats.udpDatagrams;
            tc.Board.pump();                        % 지난 시간 약 0.1초 -> 최대 20 ms 분량
            tc.verifyEqual(tc.Board.Stats.udpDatagrams - sent, cap20);
            sent = tc.Board.Stats.udpDatagrams;
            second = tic;
            tc.Board.pump();                        % 바로 다시 -> 10 ms 분량
            took = toc(second);
            began = tic;
            tc.verifyEqual(tc.Board.Stats.udpDatagrams - sent, cap10);
            sent = tc.Board.Stats.udpDatagrams;
            pause(0.015);
            before = toc(began);
            tc.Board.pump();                        % 15 ms 남짓 -> 그 시간 분량(10 ms 분량 이상, 20 ms 분량 이하)
            after = toc(began);
            n = tc.Board.Stats.udpDatagrams - sent;
            % 두 차례 사이는 before 이상, after + took 이하다. 그 사이에 지난 블록 경계의 수가 n이다.
            clampCap = @(x) min(max(x, cap10), cap20);
            tc.verifyGreaterThanOrEqual(n, clampCap(floor(before * fs / pkt)));
            tc.verifyLessThanOrEqual(n, clampCap(ceil((after + took) * fs / pkt)));
            tc.verifyEqual(tc.Board.Stats.udpSkippedSamples, 0);
            tc.verifyEqual(tc.Board.Stats.udpMaxBurst, cap20);
            tc.log(matlab.unittest.Verbosity.Terse, sprintf("U18: 기다린 %.1f-%.1f ms 뒤 %d개(10 ms %d, 20 ms %d)", ...
                before * 1e3, (after + took) * 1e3, n, cap10, cap20));

            % (2) 상한 계산만(VirtualBoard.udpBurstCap). 조건: [fs, pkt, 차례 간격 s]
            conditions = [1e6 360 0.005; 1e6 360 0.015625; 1e6 360 0.0163; 2e6 360 0.015625; 2e6 180 0.0171; ...
                1e6 360 0.019; 1e6 360 0.025];
            for k = 1:size(conditions, 1)
                [f, p, interval] = deal(conditions(k, 1), conditions(k, 2), conditions(k, 3));
                low = floor(0.010 * f / p);
                high = floor(0.020 * f / p);
                next = 0;           % 다음에 보낼 샘플 번호
                lastDue = 0;
                caps = zeros(1, 0);
                for call = 1:round(10 / interval)
                    due = floor(call * interval * f);
                    cap = VirtualBoard.udpBurstCap(due, lastDue, f, p, 0.010, 0.020);
                    lastDue = due;
                    caps(end + 1) = cap; %#ok<AGROW>
                    next = next + min(floor((due - next) / p), cap) * p;
                end
                lag = (due - next) / f;
                tc.verifyGreaterThanOrEqual(min(caps), low, sprintf("U18 조건 %d", k));
                tc.verifyLessThanOrEqual(max(caps), high, sprintf("U18 조건 %d", k));
                if interval * f / p <= high
                    % 한 차례에 새로 생기는 블록이 상한 안이면 밀림은 한 차례 분량(블록 경계까지)을 넘지 않는다: 10초
                    % 동안 늘지 않음
                    tc.verifyLessThanOrEqual(lag, interval + p / f, sprintf("U18 조건 %d: 밀림 %.4f s", k, lag));
                else
                    % 상한(20 ms 분량을 블록으로 자른 수)보다 성기면 밀림이 는다(건너뛰기로 드러냄, 설계 3.1)
                    tc.verifyEqual(max(caps), high);
                    tc.verifyGreaterThan(lag, 1);
                end
            end
        end

        function stopOrder(tc)
            % U11 (FR-08, T7): STOP과 n_blocks 자동 종료 뒤에는 데이터그램이 더 오지 않는다. 같은 호출 안에서
            % ACK(STOP)을 먼저 보내고 DATA를 보내는 일도 없다(UdpFaultBoard.SentAfterEnd: 오류는 넣지 않음).
            tc.reopen(@UdpFaultBoard, true);
            tc.startUdp(tc.Fs, 1, tc.Pkt, 0);
            tc.drive(0.3);
            tc.stopAndDrain(3);
            n = numel(tc.Rx.Datagrams);
            tc.verifyEqual(n, tc.Board.Stats.udpDatagrams);
            tc.drive(0.5);
            tc.verifyEqual(numel(tc.Rx.Datagrams), n);

            tc.Rx.clear();
            tc.send(sdrp.Type.Start, typecast(uint32(50), 'uint8'));
            tc.verifyAck(tc.nextTcp(), 4, sdrp.Type.Start, sdrp.Status.Ok);
            tc.verifyAck(tc.nextTcp(), 5, sdrp.Type.Stop, sdrp.Status.Ok);
            tc.Rx.poll();
            got = tc.Rx.Datagrams;
            tc.verifyEqual(numel(got), 50);
            tc.verifyEqual(got(end).seq, 49);
            tc.verifyEqual(tc.Board.Stats.udpDatagrams, 50);
            tc.drive(0.5);
            tc.verifyEqual(numel(tc.Rx.Datagrams), 50);
            tc.verifyEqual(tc.Board.SentAfterEnd, 0);
        end

        function clientLeavingStopsUdp(tc)
            % U12 (FR-09, T8): 전송 중 클라이언트가 TCP를 닫으면(FIN, RST) 다음 step() 뒤로 데이터그램이 오지 않고
            % UDP 소켓이 닫힌다. 끊긴 까닭: RST면 알림과 Stats.lastError에 소켓 오류 번호(10054)가 붙고, FIN이면 붙지
            % 않는다(3.4에서 더함. 번호를 읽는 방법을 SO_ERROR에서 바꾼 것의 확인).
            for abrupt = [false true]
                tc.Rx.clear();
                tc.startUdp(tc.Fs, 1, tc.Pkt, 0);
                tc.drive(0.2);
                if abrupt
                    tc.Client.closeAbruptly();
                else
                    tc.Client.close();
                end
                tc.waitFor(@() tc.Board.State == "idle", 3);
                tc.verifyEqual(tc.Board.State, "idle");
                tc.verifyEqual(tc.Board.DataPath, "");
                if abrupt
                    tc.verifyEqual(tc.Board.Stats.lastError, "클라이언트가 연결을 끊음 (상태 streaming) (소켓 오류 10054)");
                else
                    tc.verifyFalse(contains(tc.Board.Stats.lastError, "소켓 오류"), tc.Board.Stats.lastError);
                end
                tc.Rx.poll();
                n = numel(tc.Rx.Datagrams);
                tc.drive(1.0);
                tc.verifyEqual(numel(tc.Rx.Datagrams), n, sprintf("RST %d", abrupt));
                hold = tc.holdUdp(tc.Port);
                hold.Close();
                tc.connect();
            end
        end

        function keepAliveFollowsTransport(tc)
            % U13 (FR-09): TRANSPORT(UDP)가 성공하면 keepalive 2·1·3, TRANSPORT(TCP) 뒤에는 꺼짐.
            tc.verifyEmpty(tc.Board.Stats.udpKeepAlive);
            tc.sendTransport(1, tc.Rx.Port);
            tc.verifyAck(tc.nextTcp(), 0, sdrp.Type.Transport, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.Stats.udpKeepAlive, [2 1 3]);
            tc.sendTransport(1, tc.Rx.Port);         % 같은 연결에서 다시: 그대로
            tc.verifyAck(tc.nextTcp(), 1, sdrp.Type.Transport, sdrp.Status.Ok);
            tc.verifyEqual(tc.Board.Stats.udpKeepAlive, [2 1 3]);
            tc.sendTransport(0, 0);
            tc.verifyAck(tc.nextTcp(), 2, sdrp.Type.Transport, sdrp.Status.Ok);
            tc.verifyEmpty(tc.Board.Stats.udpKeepAlive);
        end

        function receiverPortClosed(tc)
            % U14 (FR-10): 받는 쪽이 UDP 소켓을 닫아도 보드는 MATLAB 오류 없이 계속 보내고 세며, 그 뒤 새 연결도 정상.
            % 받는 포트 닫힘은 Windows가 주는 ICMP 알림으로만 안다. Windows는 이 알림의 수를 제한한다(sg-udp 3.4 측정 E2,
            % 2026-12-07 PC: 2초에 약 430-570개, 약 1분 동안 3,000개를 보낸 뒤 1-2분 동안 0개). 앞 시험들이 받는 쪽을 닫은
            % 채 보내 알림을 다 쓰면 이 시험 때 알림이 없을 수 있다. 그래서 3초까지 기다리고, 그래도 없으면 지금 이 PC가
            % 알림을 주는지 .NET 소켓만으로 보고, 주지 않으면 미완료로 끝낸다.
            tc.startUdp(tc.Fs, 1, tc.Pkt, 0);
            tc.drive(0.3);
            tc.Rx.close();
            tc.drive(1.0);
            began = tic;
            while tc.Board.Stats.udpPortClosed < 1 && toc(began) < 2
                tc.drive(0.1);
            end
            if tc.Board.Stats.udpPortClosed < 1
                tc.assumeTrue(tc.icmpDelivered(), ...
                    "이 PC가 지금 닫힌 UDP 포트의 ICMP 알림을 1초 안에 주지 않음(보드와 무관. Windows의 알림 수 제한으로 봄, sg-udp 3.4 measurements.md ""ICMP 알림"")");
            end
            tc.verifyEqual(tc.Board.State, "streaming");
            tc.verifyGreaterThanOrEqual(tc.Board.Stats.udpPortClosed, 1);
            tc.verifySubstring(tc.Board.Stats.lastError, "포트 닫힘");
            tc.stopAndDrain(3);
            tc.Client.close();
            tc.waitFor(@() tc.Board.State == "idle", 3);
            tc.connect();
            tc.verifyTcpStream(0);
        end

        function sendFailureClosesConnection(tc)
            % U15 (a) (FR-10): 그 밖의 송신 실패(여기서는 10051)는 연결을 닫고(RST) 다음 연결은 정상.
            % 보드가 RST로 끊으면 클라이언트가 아직 읽지 않은 ACK도 버려지므로(Windows), START의 ACK를 읽은 뒤에 실패하게
            % 100번째(250 kS/s에서 약 0.14초 뒤)에 넣는다.
            tc.reopen(@UdpFaultBoard, true);
            tc.Board.FailAt = 100;
            tc.Board.FailCode = 10051;
            tc.startUdp(tc.Fs, 1, tc.Pkt, 0);
            tc.waitFor(@() tc.Board.State == "idle", 3);
            tc.verifyEqual(tc.Board.State, "idle");
            tc.verifyEqual(tc.Board.Stats.udpSendErrors, 1);
            tc.verifyEqual(tc.Board.Stats.closedByBoard, 1);
            tc.verifyTrue(startsWith(tc.Board.Stats.lastError, "UDP 송신 실패"));
            tc.Rx.poll();
            tc.verifyEqual(numel(tc.Rx.Datagrams), 99);
            tc.verifyTrue(tc.Client.closedByPeer());
            tc.connect();
            tc.verifyTcpStream(0);
        end

        function wouldBlockCountsAsSkip(tc)
            % U15 (b) (FR-10, FR-07): 보내다 막히면(10035) 그 차례의 나머지를 건너뛴 것으로 센다. seq는 이어진다.
            tc.reopen(@UdpFaultBoard, true);
            tc.Board.FailAt = 3;
            tc.Board.FailCode = 10035;
            tc.startUdp(tc.Fs, 1, tc.Pkt, 0);
            tc.drive(0.5);
            tc.stopAndDrain(3);
            got = tc.Rx.Datagrams;
            tc.verifyEqual(tc.Board.Stats.udpWouldBlock, 1);
            tc.verifyGreaterThan(tc.Board.Stats.udpSkippedSamples, 0);
            tc.verifyEqual(numel(got), tc.Board.Stats.udpDatagrams);
            tc.verifyContiguous(got, 0, tc.Board.Stats.udpSkippedSamples);
            tc.verifyEqual(tc.Board.State, "ready");
        end

        function udpAllowedLockedWhileConnected(tc)
            % U16 (FR-02, A-02): 연결이 있는 동안 UdpAllowed를 바꾸면 VirtualBoard:busy, 대기에서는 바뀐다.
            tc.verifyError(@() tc.setUdpAllowed(false), "VirtualBoard:busy");
            tc.verifyTrue(tc.Board.UdpAllowed);
            tc.Client.close();
            tc.waitFor(@() tc.Board.State == "idle", 3);
            tc.setUdpAllowed(false);
            tc.verifyFalse(tc.Board.UdpAllowed);
            tc.verifyError(@() tc.setBurst(0), "VirtualBoard:udpBurst");
        end

        function seqWrapsAround(tc)
            % U17 (FR-06): UDP DATA seq가 2^32 - 1 다음에 0으로 돌아간다.
            tc.reopen(@UdpFaultBoard, true);
            tc.Board.setSeqStart(2^32 - 3);
            tc.startUdp(tc.Fs, 1, tc.Pkt, 6);
            tc.verifyAck(tc.nextTcp(), 3, sdrp.Type.Stop, sdrp.Status.Ok);
            tc.Rx.poll();
            tc.verifyEqual([tc.Rx.Datagrams.seq], [2^32 - 3, 2^32 - 2, 2^32 - 1, 0, 1, 2]);
            tc.verifyEqual([tc.Rx.Datagrams.firstSample], (0:5) * tc.Pkt);
        end

        function sendLoopReportsFailures(tc)
            % U19 (FR-10, 구현 질문 Q1 A의 송신 경로): 묶음을 .NET 안에서 보내는 함수(VirtualBoard.udpSendLoop)가 보낸 수와
            % 오류 번호를 돌려준다. 실제 .NET 예외로 본다: 정상, 소켓 예외(SO_BROADCAST 없이 브로드캐스트 주소로 보냄,
            % 10013), 소켓 예외가 아닌 .NET 예외(셋째가 배열 밖, -1), 그 뒤 정상(오류 번호가 0으로 돌아옴).
            sock = tc.holdUdp(0);
            f = VirtualBoard.udpSendLoop(sock.GetType());
            result = NET.createArray("System.Int32", 2);
            iq = int16(reshape(1:60, 30, 2));
            bytes = sdrp.packDataStream(0, 0, 1, 10, iq);          % DATA 셋, 하나에 32 + 10 x 4 = 72 바이트
            data = NET.convertArray(bytes, "System.Byte");
            here = System.Net.IPEndPoint(System.Net.IPAddress.Parse('127.0.0.1'), tc.Rx.Port);
            got = @() [double(result(1)), double(result(2))];

            f.Invoke(sock, data, int32(0), int32(72), int32(3), here, result);
            tc.verifyEqual(got(), [3 0]);
            tc.Rx.poll();
            tc.verifyEqual([tc.Rx.Datagrams.seq], [0 1 2]);
            tc.verifyEqual([tc.Rx.Datagrams.firstSample], [0 10 20]);
            tc.verifyEqual(unique([tc.Rx.Datagrams.from]), string(sock.LocalEndPoint.ToString()));

            broadcast = System.Net.IPEndPoint(System.Net.IPAddress.Broadcast, tc.Rx.Port);
            f.Invoke(sock, data, int32(0), int32(72), int32(3), broadcast, result);
            tc.verifyEqual(got(), [0 10013]);
            tc.verifySubstring(VirtualBoard.winsockText(10013), "(10013)");

            tc.Rx.clear();
            f.Invoke(sock, data, int32(72), int32(72), int32(3), here, result);   % 72, 144, 216(배열 밖)
            tc.verifyEqual(got(), [2 -1]);
            tc.verifyEqual(VirtualBoard.winsockText(-1), "알 수 없는 .NET 예외");
            f.Invoke(sock, data, int32(144), int32(72), int32(1), here, result);
            tc.verifyEqual(got(), [1 0]);
            tc.Rx.poll();
            tc.verifyEqual([tc.Rx.Datagrams.seq], [1 2 2]);
        end
    end

    methods (Access = private)
        function reopen(tc, boardClass, udpAllowed)
            % 보드를 새로 만든다. TCP 포트와 같은 번호의 UDP 포트도 묶을 수 있는 포트를 고른다(Windows는 일부 UDP 포트
            % 범위를 막아 둔다. sg-udp 3.2 P3).
            tc.closeAll();
            tc.Source = CwToneSource(tc.Fc + 25000, -10);
            tc.Board = [];
            for attempt = 1:10
                port = 20000 + randi(20000);
                try
                    probe = tc.holdUdp(port);
                    probe.Close();
                    tc.Board = boardClass(tc.Source, "127.0.0.1", port);
                    tc.Port = port;
                    break
                catch
                end
            end
            tc.assertNotEmpty(tc.Board);
            tc.Board.Verbose = false;
            tc.Board.UdpAllowed = udpAllowed;
            tc.Rx = UdpReceiver();
            tc.connect();
        end

        function connect(tc)
            tc.Client = RawClient("127.0.0.1", tc.Port);
            tc.TxSeq = 0;
            tc.waitFor(@() tc.Board.State == "unconfigured", 3);
            tc.assertEqual(tc.Board.State, "unconfigured");
        end

        function closeAll(tc)
            if ~isempty(tc.Client)
                tc.Client.close();
                tc.Client = [];
            end
            if ~isempty(tc.Board) && isvalid(tc.Board)
                tc.Board.close();
            end
            if ~isempty(tc.Rx) && isvalid(tc.Rx)
                tc.Rx.close();
            end
            for k = 1:numel(tc.Holds)
                try
                    tc.Holds{k}.Close();
                catch
                end
            end
            tc.Holds = {};
        end

        function sock = holdUdp(tc, port)
            NET.addAssembly("System");
            sock = System.Net.Sockets.Socket(System.Net.Sockets.AddressFamily.InterNetwork, ...
                System.Net.Sockets.SocketType.Dgram, System.Net.Sockets.ProtocolType.Udp);
            try
                sock.Bind(System.Net.IPEndPoint(System.Net.IPAddress.Parse('127.0.0.1'), port));
            catch err
                sock.Close();
                rethrow(err);
            end
            tc.Holds{end + 1} = sock;
        end

        function seen = icmpDelivered(tc)
            % 이 PC가 지금 닫힌 UDP 포트(127.0.0.1)로 보낸 것에 ICMP 알림(Receive의 10054)을 1초 안에 주는지 .NET 소켓만으로
            % 본다(보드를 쓰지 않음). U14가 알림을 받지 못했을 때 그것이 보드 탓인지 가리려고 쓴다.
            lo = System.Net.IPAddress.Parse('127.0.0.1');
            tx = tc.holdUdp(0);
            rx = tc.holdUdp(0);
            tx.Blocking = false;
            dest = System.Net.IPEndPoint(lo, rx.LocalEndPoint.Port);
            rx.Close();
            data = NET.createArray("System.Byte", 64);
            buffer = NET.createArray("System.Byte", 2048);
            seen = false;
            began = tic;
            while ~seen && toc(began) < 1
                tx.SendTo(data, 0, 64, System.Net.Sockets.SocketFlags.None, dest);
                pause(0.005);
                if tx.Available > 0
                    try
                        tx.Receive(buffer, 0, 2048, System.Net.Sockets.SocketFlags.None);
                    catch err
                        seen = isa(err, "NET.NetException") && ...
                            isa(err.ExceptionObject, "System.Net.Sockets.SocketException") && ...
                            err.ExceptionObject.ErrorCode == 10054;
                    end
                end
            end
        end

        function setUdpAllowed(tc, value)
            tc.Board.UdpAllowed = value;
        end

        function setBurst(tc, value)
            tc.Board.UdpBurstSeconds = value;
        end

        function send(tc, msgType, payload)
            tc.Client.sendCommand(msgType, tc.TxSeq, payload);
            tc.TxSeq = tc.TxSeq + 1;
        end

        function sendTransport(tc, dataTransport, udpPort)
            tc.send(sdrp.Type.Transport, sdrp.packTransport(dataTransport, udpPort));
        end

        function sendConfig(tc, fsHz, chMask, pkt)
            payload = [typecast(uint64(tc.Fc), 'uint8'), typecast(uint32(fsHz), 'uint8'), ...
                typecast(uint32(200000), 'uint8'), uint8(chMask), uint8(0), ...
                typecast(int16(0), 'uint8'), typecast(uint32(pkt), 'uint8')];
            tc.send(sdrp.Type.Config, payload);
        end

        function startUdp(tc, fsHz, chMask, pkt, nBlocks)
            % TRANSPORT(UDP, 받는 포트), CONFIG, START. ACK seq 0, 1, 2.
            tc.sendTransport(1, tc.Rx.Port);
            tc.verifyAck(tc.nextTcp(), 0, sdrp.Type.Transport, sdrp.Status.Ok);
            tc.sendConfig(fsHz, chMask, pkt);
            tc.verifyAck(tc.nextTcp(), 1, sdrp.Type.Config, sdrp.Status.Ok);
            tc.send(sdrp.Type.Start, typecast(uint32(nBlocks), 'uint8'));
            tc.verifyAck(tc.nextTcp(), 2, sdrp.Type.Start, sdrp.Status.Ok);
            tc.assertEqual(tc.Board.State, "streaming");
            tc.assertEqual(tc.Board.DataPath, "udp");
        end

        function stopAndDrain(tc, ackSeq)
            tc.send(sdrp.Type.Stop, uint8([]));
            tc.verifyAck(tc.nextTcp(), ackSeq, sdrp.Type.Stop, sdrp.Status.Ok);
            tc.Rx.poll();
        end

        function verifyTcpStream(tc, firstAckSeq)
            % CONFIG, START(n_blocks 3)을 보내 DATA 셋이 TCP로 오고 ACK(STOP)으로 끝나는지 본다.
            tc.sendConfig(tc.Fs, 1, tc.Pkt);
            tc.verifyAck(tc.nextTcp(), firstAckSeq, sdrp.Type.Config, sdrp.Status.Ok);
            tc.send(sdrp.Type.Start, typecast(uint32(3), 'uint8'));
            tc.verifyAck(tc.nextTcp(), firstAckSeq + 1, sdrp.Type.Start, sdrp.Status.Ok);
            for k = 0:2
                m = tc.nextTcp();
                tc.verifyEqual(m.type, double(sdrp.Type.Data));
                tc.verifyEqual([m.seq, m.firstSample], [firstAckSeq + 2 + k, k * tc.Pkt]);
            end
            tc.verifyAck(tc.nextTcp(), firstAckSeq + 5, sdrp.Type.Stop, sdrp.Status.Ok);
            tc.Rx.poll();
        end

        function m = nextTcp(tc)
            % TCP로 온 다음 메시지. 올 때까지 보드를 돌린다(step 50 ms, pump 5 ms).
            began = tic;
            m = tc.Client.next();
            lastStep = -inf;
            while isempty(m) && toc(began) < 3
                now = toc(began);
                if now - lastStep >= 0.05
                    tc.Board.step();
                    lastStep = now;
                end
                tc.Board.pump();
                tc.Rx.poll();
                m = tc.Client.next();
                if isempty(m)
                    pause(0.005);
                    m = tc.Client.next();
                end
            end
            tc.assertNotEmpty(m, "보드의 응답이 없음");
        end

        function m = nextTcpSkippingData(tc)
            m = tc.nextTcp();
            while m.type == double(sdrp.Type.Data)
                m = tc.nextTcp();
            end
        end

        function drive(tc, seconds, rx)
            % seconds 동안 step()을 50 ms마다, pump()를 5 ms마다 부르고 받는 쪽을 읽는다.
            if nargin < 3
                rx = tc.Rx;
            end
            began = tic;
            lastStep = -inf;
            while toc(began) < seconds
                now = toc(began);
                if now - lastStep >= 0.05
                    tc.Board.step();
                    lastStep = now;
                end
                tc.Board.pump();
                if isvalid(rx)
                    rx.poll();
                end
                pause(0.005);
            end
        end

        function waitFor(tc, condition, timeout)
            began = tic;
            while ~condition() && toc(began) < timeout
                tc.Board.step();
                tc.Board.pump();
                pause(0.01);
            end
        end

        function verifyAck(tc, message, seq, cmdType, status)
            tc.verifyEqual(message.type, double(sdrp.Type.Ack));
            tc.verifyEqual(message.seq, seq);
            tc.verifyEqual(message.payload, sdrp.packAck(cmdType, status));
        end

        function verifyContiguous(tc, got, firstSeq, skipped)
            % seq가 firstSeq부터 빈틈없이 이어지고, first_sample이 뛴 양의 합이 skipped인지 본다.
            tc.assertNotEmpty(got);
            seqs = [got.seq];
            tc.verifyEqual(seqs, mod(firstSeq + (0:numel(got) - 1), 2^32));
            firsts = [got.firstSample];
            ends = firsts + [got.nSamples];
            tc.verifyEqual(firsts(1), 0);
            gaps = firsts(2:end) - ends(1:end - 1);
            tc.verifyGreaterThanOrEqual(gaps, 0);
            tc.verifyEqual(sum(gaps), skipped);
        end
    end
end
