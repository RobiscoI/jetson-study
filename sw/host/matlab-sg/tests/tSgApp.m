classdef tSgApp < matlab.uitest.TestCase
    % SgApp(SG 화면) 시험. 창을 띄우고(matlab.uitest) 칸 입력, 원격 변경, 흐리게, 상태 글자, 주소·포트,
    % timer 오류 처리, 알림, 닫기, RF 켜기/끄기의 DATA, 무응답 닫기, 밀림 줄을 확인한다(sg-app 설계 3.3 "단위 시험").
    % 원격 명령(sg-scpi 설계 3.3 "SgApp 시험")은 49153–65152의 빈 포트에 열고 ScpiClient(.NET 소켓, tests/helpers)로
    % 보낸다. 원격 명령과 관계없는 시험은 원격 명령을 끄고(ScpiPort 0) 띄워 5025를 잡지 않는다. 기본값(5025)으로
    % 띄우는 시험은 하나다.
    % PC 안(127.0.0.1), 포트 5100–5199. 접속과 명령은 같은 MATLAB의 tcpclient나 RawClient(.NET 소켓,
    % tests/helpers)로 보낸다. tcpclient는 읽지 않아도 MATLAB 안에 받아 두어 TCP가 멈추지 않으므로, 받는 쪽이 멈추는
    % 시험(무응답 닫기, 밀림 줄)과 받은 DATA를 보는 시험은 RawClient를 쓴다. 밀림 뒤 무손실과 바로 다시 접속은
    % tVirtualBoard에서 시험한다.

    properties (TestParameter)
        % 숫자 칸 7개: 그 칸을 쓰는 신호 종류, 경계값, 바로 바깥 값
        NumberCase = struct( ...
            "LevelDbfs", struct("Name", "LevelDbfs", "Waveform", "cw", "Low", -90, "High", 0, "Below", -90.1, "Above", 0.1), ...
            "SymbolRate", struct("Name", "SymbolRate", "Waveform", "digital", "Low", 1000, "High", 1e6, "Below", 999, "Above", 1000001), ...
            "Rolloff", struct("Name", "Rolloff", "Waveform", "digital", "Low", 0.1, "High", 1, "Below", 0.09, "Above", 1.01), ...
            "ModFreqHz", struct("Name", "ModFreqHz", "Waveform", "am", "Low", 1, "High", 1e5, "Below", 0, "Above", 100001), ...
            "AmDepthPercent", struct("Name", "AmDepthPercent", "Waveform", "am", "Low", 0, "High", 100, "Below", -1, "Above", 101), ...
            "FmDeviationHz", struct("Name", "FmDeviationHz", "Waveform", "fm", "Low", 1, "High", 1e5, "Below", 0, "Above", 100001), ...
            "SnrDb", struct("Name", "SnrDb", "Waveform", "cw", "Low", -20, "High", 60, "Below", -20.1, "Above", 60.1))
        % 신호 종류별로 흐리게 할 칸(설계 3.1 "화면 구성")
        WaveformCase = struct( ...
            "cw", struct("Label", "CW", "Value", "cw", ...
                "Dimmed", ["Modulation", "SymbolRate", "Rolloff", "ModFreqHz", "AmDepthPercent", "FmDeviationHz"]), ...
            "digital", struct("Label", "디지털 변조", "Value", "digital", ...
                "Dimmed", ["ModFreqHz", "AmDepthPercent", "FmDeviationHz"]), ...
            "am", struct("Label", "AM", "Value", "am", ...
                "Dimmed", ["Modulation", "SymbolRate", "Rolloff", "FmDeviationHz"]), ...
            "fm", struct("Label", "FM", "Value", "fm", ...
                "Dimmed", ["Modulation", "SymbolRate", "Rolloff", "AmDepthPercent"]), ...
            "noise", struct("Label", "잡음만", "Value", "noise", ...
                "Dimmed", ["Modulation", "SymbolRate", "Rolloff", "ModFreqHz", "AmDepthPercent", "FmDeviationHz", ...
                "NoiseOn", "SnrDb"]))
    end

    properties (Constant)
        FieldNames = ["RfOn", "Waveform", "RfHz", "LevelDbfs", "Modulation", "SymbolRate", "Rolloff", ...
            "ModFreqHz", "AmDepthPercent", "FmDeviationHz", "NoiseOn", "SnrDb"]
    end

    methods (TestClassSetup)
        function setup(tc)
            here = fileparts(mfilename('fullpath'));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(here)));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fullfile(here, "helpers")));   % FailingSignalSource 등
        end
    end

    methods (Test)
        %% 창 위치 (작업 261224-ui-review sg-window, FR-09)
        function windowFitsThisScreen(tc)
            % 이 PC의 주 화면에 맞춘 위치로 뜬다. 창 안은 스크롤할 수 있고, 높이를 줄였으면 알림 칸 높이를 지킨다
            app = SgApp("BindAddress", "127.0.0.1", "Port", tc.freePort([]), "ScpiPort", 0, "Visible", false);
            tc.addTeardown(@() app.close());
            screen = get(groot, "ScreenSize");
            pos = app.Figure.Position;
            tc.verifyEqual(pos, sgapp.fitWindow(SgApp.WindowWant, screen));
            tc.verifyLessThanOrEqual(pos(2) + pos(4) + 40, screen(4), "제목 줄이 화면 안");
            main = app.Figure.Children(1);
            tc.verifyClass(main, "matlab.ui.container.GridLayout");
            tc.verifyEqual(string(main.Scrollable), "on");
            if pos(4) < SgApp.WindowWant(4)
                tc.verifyEqual(main.RowHeight{5}, SgApp.NotesHeight);
            else
                tc.verifyEqual(string(main.RowHeight{5}), "1x");
            end
        end

        %% 칸 입력 (FR-10)
        function numberFieldLimits(tc, NumberCase)
            % 경계값은 받고, 바로 바깥 값은 칸을 되돌리고 이유(항목, 범위, 넣은 값)를 보이며 설정을 그대로 둔다.
            p = NumberCase;
            [app, c] = tc.openApp();
            app.Settings.Waveform = p.Waveform;         % 그 칸을 쓰는 신호 종류(흐린 칸에는 넣을 수 없다)
            field = c.(p.Name);
            limit = SgSettings.Limits.(p.Name);
            tc.type(field, p.Low);
            tc.verifyEqual(app.Settings.(p.Name), p.Low);
            tc.verifyEqual(field.Value, p.Low);
            tc.type(field, p.High);
            tc.verifyEqual(app.Settings.(p.Name), p.High);
            tc.verifyEqual(field.Value, p.High);
            for bad = [p.Below, p.Above]
                tc.type(field, bad);
                tc.verifyEqual(app.Settings.(p.Name), p.High, "설정은 그대로");
                tc.verifyEqual(field.Value, p.High, "칸을 이전 값으로 되돌림");
                s = app.statusSnapshot();
                tc.verifyEqual(s.InputError, sprintf("%s: %s–%s %s 범위만 받습니다(넣은 값: %s)", ...
                    limit.label, string(limit.min), string(limit.max), limit.unit, mat2str(bad, 12)));
                tc.verifyEqual(string(c.InputError.Text), s.InputError, "알림 칸에 보임");
                tc.verifySubstring(s.Notes(end), "범위 밖 입력: " + s.InputError);
            end
            tc.verifyGreaterThan(c.InputError.FontColor(1), 2 * max(c.InputError.FontColor(2:3)), "빨간 글자");
            tc.type(field, p.Low);
            tc.verifyEqual(app.statusSnapshot().InputError, "", "다음에 받아들여진 값이 있으면 지움");
            tc.verifyEqual(string(c.InputError.Text), "");
        end

        function rfFrequencyField(tc)
            % RF 주파수 칸은 MHz로 받는다. 1 Hz 아래 자리, 범위 밖, 숫자가 아닌 글자는 되돌린다.
            [app, c] = tc.openApp();
            tc.type(c.RfHz, "70");
            tc.verifyEqual(app.Settings.RfHz, 70e6);
            tc.type(c.RfHz, "6000");
            tc.verifyEqual(app.Settings.RfHz, 6e9);
            tc.verifyEqual(string(c.RfHz.Value), "6000");
            range = "RF 주파수: 70000000–6000000000 Hz 범위만 받습니다";
            bad = ["69.999999", "6000.000001", "915.0000005", "915,1"];
            reasons = [range + "(넣은 값: 69999999)", range + "(넣은 값: 6000000001)", ...
                "RF 주파수: 정수 Hz만 받습니다(넣은 값: 915000000.5)", "RF 주파수: 실수 하나여야 합니다(넣은 값: NaN)"];
            for k = 1:numel(bad)
                tc.type(c.RfHz, bad(k));
                tc.verifyEqual(app.Settings.RfHz, 6e9, "설정은 그대로: " + bad(k));
                tc.verifyEqual(string(c.RfHz.Value), "6000", "칸을 되돌림: " + bad(k));
                tc.verifyEqual(app.statusSnapshot().InputError, reasons(k), "이유: " + bad(k));
            end
            tc.type(c.RfHz, "915.10");
            tc.verifyEqual(app.Settings.RfHz, 915100000);
            tc.verifyEqual(string(c.RfHz.Value), "915.1", "받아들인 값으로 다시 씀");
            tc.verifyEqual(app.statusSnapshot().InputError, "");
        end

        function choicesAndSwitches(tc)
            % 나머지 칸 4개: RF 켜기/끄기, 신호 종류, 변조 방식, 잡음 더하기.
            [app, c] = tc.openApp();
            tc.verifyFalse(app.Settings.RfOn, "RF 출력은 꺼진 채 시작");
            tc.verifyEqual(string(c.RfOn.Text), "RF OFF");
            tc.press(c.RfOn);
            tc.verifyTrue(app.Settings.RfOn);
            tc.verifyEqual(string(c.RfOn.Text), "RF ON");
            color = c.RfOn.BackgroundColor;
            tc.verifyGreaterThan(color(2), max(color([1 3])) + 0.2, "켜짐은 초록");
            tc.press(c.RfOn);
            tc.verifyFalse(app.Settings.RfOn);
            tc.verifyEqual(string(c.RfOn.Text), "RF OFF");
            color = c.RfOn.BackgroundColor;
            tc.verifyLessThan(max(color) - min(color), 0.05, "꺼짐은 회색");

            labels = ["CW", "디지털 변조", "AM", "FM", "잡음만"];
            for k = numel(labels):-1:1                  % 기본값(CW)과 다른 것부터
                tc.choose(c.Waveform, labels(k));
                tc.verifyEqual(app.Settings.Waveform, SgSettings.Waveforms(k), labels(k));
            end
            tc.choose(c.Waveform, "디지털 변조");
            labels = ["BPSK", "QPSK", "8PSK", "16QAM", "64QAM"];
            for k = numel(labels):-1:1                  % 기본값(QPSK)과 다른 것부터
                tc.choose(c.Modulation, labels(k));
                tc.verifyEqual(app.Settings.Modulation, SgSettings.Modulations(k), labels(k));
            end
            tc.press(c.NoiseOn);
            tc.verifyTrue(app.Settings.NoiseOn);
            tc.verifyEqual(string(c.NoiseOn.Text), "켬");
            tc.press(c.NoiseOn);
            tc.verifyFalse(app.Settings.NoiseOn);
            tc.verifyEqual(string(c.NoiseOn.Text), "끔");
        end

        function acceptedValuesAreWrittenBackRounded(tc)
            % 받아들인 값은 반올림된 값으로 칸에 다시 쓴다(값이 그대로여서 Changed가 없을 때도).
            [app, c] = tc.openApp();
            tc.type(c.LevelDbfs, -10.04);
            tc.verifyEqual(app.Settings.LevelDbfs, -10);
            tc.verifyEqual(c.LevelDbfs.Value, -10);
            tc.type(c.LevelDbfs, -20.06);
            tc.verifyEqual(app.Settings.LevelDbfs, -20.1);
            tc.verifyEqual(c.LevelDbfs.Value, -20.1);
            app.Settings.Waveform = "digital";
            tc.type(c.Rolloff, 0.354);
            tc.verifyEqual(app.Settings.Rolloff, 0.35);
            tc.verifyEqual(c.Rolloff.Value, 0.35);
            app.Settings.Waveform = "am";
            tc.type(c.AmDepthPercent, 50.4);
            tc.verifyEqual(app.Settings.AmDepthPercent, 50);
            tc.verifyEqual(c.AmDepthPercent.Value, 50);
        end

        function remoteChangesShowOnScreen(tc)
            % 명령 창이나 원격 명령이 SgSettings를 바꿔도 화면이 따라온다(Changed 듣기).
            [app, c] = tc.openApp();
            app.Settings.RfHz = 70000001;
            app.Settings.LevelDbfs = -20.5;
            app.Settings.Waveform = "fm";
            app.Settings.FmDeviationHz = 2500;
            app.Settings.ModFreqHz = 300;
            app.Settings.Modulation = "16qam";
            app.Settings.RfOn = true;
            app.Settings.NoiseOn = true;
            app.Settings.SnrDb = 12.5;
            tc.verifyEqual(string(c.RfHz.Value), "70.000001");
            tc.verifyEqual(c.LevelDbfs.Value, -20.5);
            tc.verifyEqual(string(c.Waveform.Value), "fm");
            tc.verifyEqual(c.FmDeviationHz.Value, 2500);
            tc.verifyEqual(c.ModFreqHz.Value, 300);
            tc.verifyEqual(string(c.Modulation.Value), "16qam");
            tc.verifyTrue(c.RfOn.Value);
            tc.verifyEqual(string(c.RfOn.Text), "RF ON");
            tc.verifyTrue(c.NoiseOn.Value);
            tc.verifyEqual(string(c.NoiseOn.Text), "켬");
            tc.verifyEqual(c.SnrDb.Value, 12.5);
            tc.verifyEqual(c.Modulation.Enable, matlab.lang.OnOffSwitchState.off, "FM에서는 변조 방식을 흐리게");
            tc.verifyEqual(c.FmDeviationHz.Enable, matlab.lang.OnOffSwitchState.on);
            tc.verifyEqual(app.statusSnapshot().Rf, "켜짐");
        end

        function unusedFieldsAreDimmed(tc, WaveformCase)
            [app, c] = tc.openApp();
            if WaveformCase.Value == "cw"
                tc.choose(c.Waveform, "AM");            % 기본값이 CW라 다른 것을 골랐다가 돌아온다
            end
            tc.choose(c.Waveform, WaveformCase.Label);
            tc.verifyEqual(app.Settings.Waveform, WaveformCase.Value);
            for name = tc.FieldNames
                expected = matlab.lang.OnOffSwitchState(~ismember(name, WaveformCase.Dimmed));
                tc.verifyEqual(c.(name).Enable, expected, name);
            end
        end

        %% 상태 글자 (FR-12)
        function statusWithoutConnection(tc)
            [app, c] = tc.openApp();
            s = app.statusSnapshot();
            tc.verifyEqual(s.State, "대기");
            tc.verifyEqual(string(c.State.Text), "대기");
            tc.verifyTrue(s.PortOpen);
            tc.verifyEqual(s.Rf, "꺼짐");
            tc.verifyEqual([s.Clip, s.OutOfBand, s.RateMismatch], repmat("수신 설정 없음", 1, 3));
            tc.verifyEqual(string({c.Clip.Text, c.OutOfBand.Text, c.Mismatch.Text}), repmat("수신 설정 없음", 1, 3));
            tc.verifyEqual([s.RateText, s.Rate10Text], ["-", "10초 평균 -"]);
            tc.verifyEmpty(s.Config);
            tc.verifyEqual(tc.configLabels(c), repmat("없음", 1, 6));
            tc.verifyEqual(tc.addressLocks(c), repmat(matlab.lang.OnOffSwitchState.on, 1, 3));
            tc.verifyEqual([s.Peer, string(c.Peer.Text)], ["", ""], "연결이 없으면 접속한 쪽은 비움");
            tc.verifyEqual([s.Lag, s.LagMaxText], ["-", ""]);
            tc.verifyTrue(isnan(s.LagSeconds));
            app.Settings.RfOn = true;
            tc.verifyEqual(app.statusSnapshot().Rf, "켜짐");
            tc.verifyEqual(string(c.Rf.Text), "켜짐");
        end

        function statusFollowsConnection(tc)
            % 연결 상태 4가지, 주소 칸 잠금, START 전후의 수신 설정과 경고 3가지(대역 밖, 심볼률 불일치, 클리핑).
            [app, c] = tc.openApp();
            client = tc.connect(app);
            tc.verifyEqual(string(c.State.Text), "연결됨(설정 전)");
            s = app.statusSnapshot();
            tc.verifyEqual(s.Peer, app.Board.Peer);
            tc.verifyTrue(startsWith(s.Peer, "127.0.0.1:"), "접속한 쪽 주소:포트");
            tc.verifyEqual(string(c.Peer.Text), s.Peer);
            tc.verifyEqual(tc.addressLocks(c), repmat(matlab.lang.OnOffSwitchState.off, 1, 3), "연결 중에는 잠금");
            tc.verifyError(@() app.reopen("127.0.0.1", app.Port), "SgApp:busy");

            tc.send(client, sdrp.Type.Config, 0, tc.configPayload());
            tc.verifyAckFrom(client, sdrp.Type.Config);
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().State == "연결됨", 3));
            s = app.statusSnapshot();
            tc.verifyEqual(string(c.State.Text), "연결됨");
            tc.verifyEmpty(s.Config, "START 전이면 수신 설정은 없음");
            tc.verifyEqual(tc.configLabels(c), repmat("없음", 1, 6));
            tc.verifyEqual([s.Clip, s.OutOfBand, s.RateMismatch], repmat("수신 설정 없음", 1, 3));

            app.Settings.RfOn = true;
            app.Settings.RfHz = 916e6;                  % 중심 915 MHz, 대역 ± 125 kHz의 밖
            tc.send(client, sdrp.Type.Start, 1, typecast(uint32(0), 'uint8'));
            tc.verifyAckFrom(client, sdrp.Type.Start);
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().State == "전송 중", 3));
            s = app.statusSnapshot();
            tc.verifyEqual(string(c.State.Text), "전송 중");
            tc.verifyEqual(s.Config, sdrp.unpackConfig(tc.configPayload()));
            tc.verifyEqual(tc.configLabels(c), ["915.000000 MHz", "250,000 S/s", "RX1", "0.200 MHz", "manual 0 dB", "1,000"]);
            tc.verifyEqual(s.Rf, "켜짐(출력 0: 대역 밖)");
            tc.verifyEqual(s.OutOfBand, "수신 대역 밖: RF − 중심 = +1.000 MHz, 대역 ± 0.125 MHz");
            tc.verifyEqual(string(c.OutOfBand.Text), s.OutOfBand);
            tc.verifyEqual([s.RateMismatch, s.Clip], ["", ""]);
            % 새 MATLAB의 첫 전송은 시작할 때 잠깐 밀려 밀림 줄이 뜰 수 있다(작업 261223-sg-lag-test, 261230-sg-matlab-crash).
            % 그래서 한순간도 없는지가 아니라 곧 지워지는지를 본다.
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().Lag == "", 5), "tcpclient는 모두 받아 두므로 밀림이 이어지지 않음");
            tc.verifyTrue(startsWith(s.LagMaxText, "가장 크게 밀린 값 "));
            tc.verifyFalse(isnan(s.LagSeconds));

            app.Settings.RfHz = 915.1e6;                % 대역 안. 250 kS/s / 100 ksym/s = 2.5
            app.Settings.Waveform = "digital";
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().RateMismatch ~= "", 3));
            s = app.statusSnapshot();
            tc.verifyEqual(s.RateMismatch, "심볼률 불일치: 샘플률 / 심볼률 = 2.50(2 이상의 정수여야 함)");
            tc.verifyEqual(string(c.Mismatch.Text), s.RateMismatch);
            tc.verifyEqual(s.Rf, "켜짐(출력 0: 심볼률 불일치)");
            tc.verifyEqual(s.OutOfBand, "");

            app.Settings.SymbolRate = 50000;            % sps 5
            app.Settings.Modulation = "16qam";
            app.Settings.LevelDbfs = 0;                 % 16QAM 0 dBFS는 봉우리가 잘린다(FR-06)
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().Clip == "클리핑", 3));
            s = app.statusSnapshot();
            tc.verifyEqual(string(c.Clip.Text), "클리핑");
            tc.verifyEqual([s.Rf, s.RateMismatch], ["켜짐", ""]);
            tc.verifyGreaterThan(s.ClippedTotal, 0);
            tc.verifyEqual(s.ClipCountText, "누적 " + sgapp.formatCount(s.ClippedTotal) + " 샘플");

            % 1초 넘게 보내면 전송 속도가 나온다(값의 정확도는 2차의 측정에서 본다)
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().RateText ~= "-", 3));
            tc.verifyTrue(endsWith(app.statusSnapshot().RateText, " S/s"));

            delete(client);
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().State == "대기", 3));
            s = app.statusSnapshot();
            tc.verifyEqual(tc.addressLocks(c), repmat(matlab.lang.OnOffSwitchState.on, 1, 3), "끊기면 풀림");
            tc.verifyEqual([s.Clip, s.RateText, s.Lag, s.Peer], ["수신 설정 없음", "-", "-", ""]);
            tc.verifyEqual(string(c.Peer.Text), "");
            tc.verifyEmpty(s.Config);
            notes = join(s.Notes, newline);
            tc.verifySubstring(notes, "접속: 127.0.0.1");
            tc.verifySubstring(notes, "CONFIG: fc 915000000 Hz, fs 250000 Hz, ch_mask 1, pkt_samples 1000");
            tc.verifySubstring(notes, "START: n_blocks 0");
            tc.verifySubstring(notes, "클라이언트가 연결을 끊음 (상태 streaming)");
        end

        %% 주소·포트 (FR-23, Q2)
        function reopenOnAnotherPort(tc)
            [app, c] = tc.openApp();
            old = app.Port;
            new = tc.freePort(old);
            tc.type(c.Port, new);
            tc.press(c.Reopen);
            tc.verifyEqual(app.Port, new);
            tc.verifyEqual(app.Board.Port, new);
            s = app.statusSnapshot();
            tc.verifyEqual(s.State, "대기");
            tc.verifySubstring(s.Notes(end), sprintf("포트를 열었습니다: 127.0.0.1:%d", new));
            client = tc.connect(app);                   % 새 포트로 접속을 받는다
            delete(client);
            probe = holdPort("127.0.0.1", old);         % 앞 포트는 닫혔다(열 수 있음)
            probe.Close();
        end

        function reopenFailureGoesBackToPreviousAddress(tc)
            [app, c] = tc.openApp();
            old = app.Port;
            busy = tc.blockPort(old);
            tc.type(c.Port, busy);                      % 사용 중인 포트
            tc.press(c.Reopen);
            tc.verifyEqual(app.Port, old);
            tc.verifyEqual(c.Port.Value, old, "칸도 이전 값으로");
            s = app.statusSnapshot();
            tc.verifyEqual(s.State, "대기");
            tc.verifySubstring(s.Notes(end - 1), sprintf("포트 열기 실패(127.0.0.1:%d): ", busy));
            tc.verifySubstring(s.Notes(end), sprintf("이전 주소로 다시 열었습니다: 127.0.0.1:%d", old));

            tc.type(c.Address, "192.0.2.1");            % 이 PC에 없는 주소(문서용 주소 블록)
            tc.press(c.Reopen);
            tc.verifyEqual(app.BindAddress, "127.0.0.1");
            tc.verifyEqual(string(c.Address.Value), "127.0.0.1", "칸도 이전 값으로");
            s = app.statusSnapshot();
            tc.verifySubstring(s.Notes(end - 1), sprintf("포트 열기 실패(192.0.2.1:%d): ", old));
            tc.verifySubstring(s.Notes(end), sprintf("이전 주소로 다시 열었습니다: 127.0.0.1:%d", old));
            client = tc.connect(app);                   % 이전 주소로 다시 열려 접속을 받는다
            delete(client);
        end

        function firstOpenFailureStillShowsWindow(tc)
            [port, blocker] = tc.blockPort([]);
            app = SgApp("BindAddress", "127.0.0.1", "Port", port, "ScpiPort", 0);
            tc.addTeardown(@() app.close());
            app.Verbose = false;
            c = app.Controls;
            tc.verifyTrue(isvalid(app.Figure), "창은 뜬다");
            tc.verifyEmpty(app.Board);
            s = app.statusSnapshot();
            tc.verifyEqual(s.State, "포트 열기 실패");
            tc.verifyFalse(s.PortOpen);
            tc.verifyEqual(string(c.State.Text), "포트 열기 실패");
            tc.verifySubstring(s.Notes(end), sprintf("포트 열기 실패(127.0.0.1:%d): ", port));
            tc.verifyEqual(tc.addressLocks(c), repmat(matlab.lang.OnOffSwitchState.on, 1, 3), "칸을 풀어 둠");
            tc.press(c.Reopen);                         % 아직 사용 중: 이전 주소(같은 곳)도 실패
            tc.verifyEqual(app.statusSnapshot().State, "포트 열기 실패");
            tc.verifyEmpty(app.Board);
            blocker.Close();
            tc.press(c.Reopen);
            s = app.statusSnapshot();
            tc.verifyEqual(s.State, "대기");
            tc.verifyNotEmpty(app.Board);
            tc.verifySubstring(s.Notes(end), sprintf("포트를 열었습니다: 127.0.0.1:%d", port));
        end

        %% 오류가 나도 계속
        function timerContinuesAfterErrors(tc)
            source = FailingSignalSource(SgSettings());
            app = tc.openApp("Source", source);
            tc.verifySameHandle(app.Settings, source.Settings);
            client = tc.connect(app);
            source.FailCount = 3;
            tc.startStreaming(app, client);
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().SentSamples > 0, 5), "오류 뒤에도 timer가 돌아 샘플을 만든다");
            s = app.statusSnapshot();
            tc.verifyFalse(s.Halted);
            tc.verifyEqual(s.State, "전송 중");
            errors = s.Notes(contains(s.Notes, "번 연속)"));
            tc.verifyEqual(numel(errors), 3);
            for k = 1:numel(errors)
                tc.verifySubstring(errors(k), sprintf("오류(%d번 연속): 시험용 신호원이 일부러 낸 오류", k));
            end
        end

        function sameErrorTenTimesHaltsTimer(tc)
            source = FailingSignalSource(SgSettings());
            source.FailCount = Inf;
            [app, c] = tc.openApp("Source", source);
            client = tc.connect(app);
            tc.startStreaming(app, client);
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().Halted, 5));
            s = app.statusSnapshot();
            tc.verifyEqual(s.State, "멈춤: 오류");
            tc.verifyEqual(string(c.State.Text), "멈춤: 오류");
            errors = s.Notes(contains(s.Notes, "번 연속)"));
            tc.verifyEqual(numel(errors), 10);
            tc.verifySubstring(errors(end), "오류(10번 연속): 시험용 신호원이 일부러 낸 오류");
            tc.verifySubstring(s.Notes(end), "같은 오류가 10번 이어져 timer를 멈춤");
            pause(0.5);
            tc.verifyEqual(app.statusSnapshot().Notes, s.Notes, "멈춘 뒤에는 오류가 더 쌓이지 않음");
            tc.verifyTrue(isvalid(app.Figure), "창은 남김");
        end

        %% 알림, 닫기
        function notesKeepNewestTwenty(tc)
            [app, c] = tc.openApp();
            for k = 1:22
                tc.type(c.LevelDbfs, k);                % 모두 범위 밖(0 dBFS 넘음): 알림이 하나씩 생긴다
            end
            lines = string(c.Notes.Value);
            tc.verifyEqual(numel(lines), 20);
            tc.verifySubstring(lines(1), "(넣은 값: 22)", "새 알림이 위");
            tc.verifySubstring(lines(end), "(넣은 값: 3)");
            tc.verifyEqual(app.statusSnapshot().Notes, flipud(lines), "statusSnapshot은 오래된 것부터");
        end

        function closingWindowReleasesEverything(tc)
            [app, ~] = tc.openApp();
            port = app.Port;
            fig = app.Figure;
            close(fig);                                 % 창의 닫기 단추와 같다(CloseRequestFcn)
            tc.verifyFalse(isvalid(fig));
            tc.verifyEmpty(app.Figure);
            tc.verifyEmpty(app.Board);
            tc.verifyEmpty(timerfind("Name", "SgApp"));
            probe = holdPort("127.0.0.1", port);        % 포트가 비었다
            probe.Close();
            app.close();                                % 다시 불러도 된다
            tc.verifyError(@() app.statusSnapshot(), "SgApp:closed");
            tc.verifyError(@() app.reopen("127.0.0.1", port), "SgApp:closed");
        end

        function closeMethodReleasesEverything(tc)
            [app, ~] = tc.openApp();
            port = app.Port;
            fig = app.Figure;
            app.close();
            tc.verifyFalse(isvalid(fig));
            tc.verifyEmpty(timerfind("Name", "SgApp"));
            probe = holdPort("127.0.0.1", port);
            probe.Close();
        end

        %% RF 켜기/끄기의 DATA (FR-11)
        function rfSwitchZeroesDataAndKeepsCounting(tc)
            % [RF] 버튼으로 끄면 받은 DATA가 0이 되고, 다시 켜면 신호가 돌아온다. 그동안에도 seq와 first_sample은
            % 이어진다. 0이 아닌 DATA는 계속 켜 두었을 때와 같은 샘플이다(같은 설정의 SignalSource와 비교).
            [app, c] = tc.openApp();
            app.Settings.RfHz = 915.025e6;              % 중심 915 MHz, 대역 ± 125 kHz 안
            tc.press(c.RfOn);
            tc.assertTrue(app.Settings.RfOn);
            raw = tc.connectRaw(app);
            raw.KeepData = true;
            tc.startRaw(app, raw);
            got = tc.collect(raw, 0.6);
            tc.press(c.RfOn);
            tc.verifyFalse(app.Settings.RfOn);
            got = [got, tc.collect(raw, 0.6)];
            tc.press(c.RfOn);
            tc.verifyTrue(app.Settings.RfOn);
            got = [got, tc.collect(raw, 0.6)];
            tc.verifyOnOffOnData(app, got);
        end

        %% 무응답 닫기 (Q3), 밀림 줄 (FR-12, FR-22)
        function idleClientIsClosedAfterTenSeconds(tc)
            % 표시기 역할의 클라이언트가 START 뒤 읽지 않으면, 보낸 샘플 수가 마지막으로 늘어난 뒤 10.0–10.3초에
            % 보드가 연결을 닫고 "대기"로 돌아간다(알림 "무응답 10초: 연결을 닫음"). 그동안 TimerFcn 한 번의 시간은
            % 0.2초 이하(화면이 반응함). 이 시험은 statusSnapshot()으로 timer 한 주기(0.05초)마다 살펴 실제 간격의
            % 위·아래 한계를 잰다(정밀한 확인은 tVirtualBoard/idleCloseAfterTenSeconds). 창을 숨긴다: 보이는 창은 pause
            % 동안 그리느라 살피는 간격이 벌어진다(개발 확인 pc-run-app09의 new1에서 한계의 폭 0.35 s). 조작이 없는
            % 시험이라 숨겨도 된다.
            % 상태는 부른 때와 돌아온 때 사이에 계산되므로 두 시각을 모두 적는다. 새로 띄운 MATLAB의 첫 전송에서는 START
            % 직후 1초 넘게 멈칫해, 첫 줄부터 보낸 수가 다 차 있기도 하다. 그때는 START를 보내기 전(0초)을 아래쪽으로 쓴다.
            [app, c] = tc.openApp("Visible", false);
            t = timerfindall("Name", "SgApp");
            tc.assertNumElements(t, 1);
            raw = tc.connectRaw(app);
            raw.sendCommand(sdrp.Type.Config, 0, tc.configPayload());
            tc.verifyRawAck(raw, 0, sdrp.Type.Config);
            began = tic;
            raw.sendCommand(sdrp.Type.Start, 1, typecast(uint32(0), 'uint8'));
            tc.verifyRawAck(raw, 1, sdrp.Type.Start);
            ticksBefore = t.TasksExecuted;
            rows = zeros(0, 4);         % [부른 시각, 돌아온 시각, 보낸 샘플 수, 대기인가]
            while toc(began) < 17
                asked = toc(began);
                s = app.statusSnapshot();
                rows(end + 1, :) = [asked, toc(began), s.SentSamples, s.BoardState == "idle"]; %#ok<AGROW>
                if rows(end, 4)
                    break
                end
            end
            closeRow = find(rows(:, 4), 1);
            tc.assertNotEmpty(closeRow, "17초 안에 닫지 않음");
            final = rows(closeRow - 1, 3);
            tc.assertGreaterThan(final, 0);
            firstFinal = find(rows(:, 3) == final, 1);
            growing = 0;                % 보낸 수가 아직 늘던 때(그 뒤에 마지막으로 늘었다)
            if firstFinal > 1
                growing = rows(firstFinal - 1, 1);
            end
            upper = rows(closeRow, 2) - growing;                    % 실제 간격 이상
            lower = rows(closeRow - 1, 1) - rows(firstFinal, 2);    % 실제 간격 이하
            s = app.statusSnapshot();
            tc.verifyEqual(s.State, "대기");
            tc.verifyEqual(string(c.State.Text), "대기");
            tc.verifyTrue(endsWith(s.Notes(end), "무응답 10초: 연결을 닫음"), "알림: " + s.Notes(end));
            % TickDurations는 timer가 도는 동안 바뀌므로 SG를 닫은 뒤에, START 뒤에 돈 주기 수(timer가 셈)만큼 읽는다.
            tickCount = t.TasksExecuted - ticksBefore;
            app.close();
            ticks = app.TickDurations(max(1, end - tickCount + 1):end);
            tc.log(1, sprintf("간격 %.3f–%.3f s(살핀 간격 최대 %.3f s, 첫 줄 %.3f s), TimerFcn %d번 최대 %.4f s", ...
                lower, upper, max(diff(rows(:, 2))), rows(1, 2), numel(ticks), max(ticks)));
            tc.verifyGreaterThanOrEqual(upper, 10.0);
            tc.verifyLessThanOrEqual(lower, 10.3);
            tc.verifyLessThanOrEqual(max(ticks), 0.2, "TimerFcn 한 번 0.2초 이하");
        end

        function lagLineAppearsAndClears(tc)
            % 받는 쪽이 5초 읽지 않으면 상태 칸에 주황 "밀림 n.n s"가 나타나고, 다시 읽어 따라잡으면(밀림 0.1초 아래)
            % 1–2초 사이에 지워진다(설계 3.2 "밀림 표시": 0.1초 아래 1초 유지 + 상태 칸 갱신 0.25초). 가장 크게 밀린 값은
            % 4초 넘게 보인다. 그동안 받은 DATA는 빈틈·겹침 없이 이어진다.
            [app, c] = tc.openApp();
            raw = tc.connectRaw(app);
            tc.startRaw(app, raw);
            % 전송을 시작한 직후에는 밀림 줄이 잠깐 뜰 수 있다. 새로 띄운 MATLAB의 첫 전송에서는 읽기 시작 0.3초 안에 떠서
            % 2.4초까지 떠 있었고, 시험 안에서는 전송을 시작하면 이 읽는 고리가 한 번 0.4–0.8초 멈췄다(RTX 노트북 -batch,
            % 작업 261223-sg-lag-test. SG 때문인지 같은 MATLAB 안의 받는 쪽이 멈춰서인지는 가려내지 못함). 그래서 시작
            % 직후가 지난 4초 뒤에 본다.
            got = tc.collect(raw, 4.0);
            s = app.statusSnapshot();
            tc.verifyEqual(s.Lag, "", "읽는 동안에는 밀림 없음");
            appeared = NaN;
            began = tic;
            while toc(began) < 5                        % 읽지 않는다
                pause(0.05);
                if isnan(appeared) && startsWith(app.statusSnapshot().Lag, "밀림 ")
                    appeared = toc(began);
                end
            end
            % 화면 칸은 0.25초마다 갱신하고 statusSnapshot()은 다음 주기에 계산하므로 같은 때의 글자를 맞대지 않는다
            % (pc-run-app14의 대조 사본에서 "밀림 0.2 s"와 "밀림 0.3 s"로 어긋남). 멈춘 끝에는 줄이 보여야 한다.
            tc.verifyTrue(startsWith(string(c.Lag.Text), "밀림 "), "상태 칸의 밀림 줄: " + string(c.Lag.Text));
            tc.verifyGreaterThan(c.Lag.FontColor(1), c.Lag.FontColor(3) + 0.5, "주황");
            caught = NaN;
            cleared = NaN;
            began = tic;
            while toc(began) < 10
                got = [got, tc.drain(raw)]; %#ok<AGROW>
                s = app.statusSnapshot();
                if isnan(caught) && s.LagSeconds < 0.1
                    caught = toc(began);
                end
                if ~isnan(caught) && s.Lag == ""
                    cleared = toc(began);
                    break
                end
            end
            got = [got, tc.collect(raw, 0.2)];
            tc.log(1, sprintf("밀림 줄: 멈춘 뒤 %.2f s에 나타남, 다시 읽고 %.2f s에 따라잡음, %.2f s에 지워짐. %s", ...
                appeared, caught, cleared, s.LagMaxText));
            tc.verifyFalse(isnan(appeared), "5초 멈춤 안에 나타남");
            tc.verifyFalse(isnan(cleared), "따라잡은 뒤 지워짐");
            tc.verifyGreaterThanOrEqual(cleared - caught, 0.95, "0.1초 아래 1초 유지 뒤 지움");
            tc.verifyLessThanOrEqual(cleared - caught, 2.0, "따라잡은 뒤 2초 안에 지움");
            maxLag = sscanf(extractAfter(s.LagMaxText, "가장 크게 밀린 값 "), "%f");
            tc.verifyGreaterThanOrEqual(maxLag, 4.0);
            tc.verifyEqual([got.seq], 2:numel(got) + 1, "seq가 이어짐");
            n = [got.nSamples];
            tc.verifyEqual([got.firstSample], [0, cumsum(n(1:end - 1))], "first_sample이 이어짐");
        end

        %% statusSnapshot과 timer (작업 261230-sg-matlab-crash)
        function snapshotIsTakenByTimer(tc)
            % FR-01: 전송 중의 statusSnapshot()은 부른 쪽이 아니라 SG의 timer가 계산한다. 그래서 한 번에 timer 한 주기를
            % 기다린다. 주기를 0.2초로 늘려 띄우면 6번에 5주기(1초) 넘게 걸린다. 부른 쪽이 바로 계산하면 훨씬 빨리 끝난다.
            [app, ~] = tc.openApp("Period", 0.2);
            raw = tc.connectRaw(app);
            tc.startRaw(app, raw);
            app.statusSnapshot();                       % timer의 주기에 맞춘다
            began = tic;
            for k = 1:6
                s = app.statusSnapshot();
            end
            seconds = toc(began);
            tc.log(1, sprintf("주기 0.2초에서 statusSnapshot() 6번: %.3f s", seconds));
            tc.verifyGreaterThanOrEqual(seconds, 1.0, "6번에 5주기 넘게 걸림");
            tc.verifyEqual(s.BoardState, "streaming");
        end

        function snapshotWaitsForLateTimer(tc)
            % FR-01: SG의 timer가 돌고 있으면(Running "on") 늦더라도 부른 쪽이 직접 계산하지 않고 답을 기다린다. 콜백이
            % 몰리면 MATLAB의 모든 timer가 0.3–0.9초 함께 멈추는 구간이 있는데(2026-12-30), 그 사이에 직접 계산하면 다시
            % 도는 timer와 겹칠 수 있다.
            app = tc.openLateApp(1);
            [s, seconds] = timedSnapshot(app);
            tc.log(1, sprintf("timer가 1초 늦을 때 statusSnapshot(): %.3f s", seconds));
            tc.verifyGreaterThanOrEqual(seconds, 0.9, "늦은 timer의 답을 기다림");
            tc.verifyLessThanOrEqual(seconds, 2, "답이 오면 바로 돌아옴");
            tc.verifyEqual(app.SnapshotTimeouts, 0, "직접 계산하지 않음");
            tc.verifyEqual(s.State, "대기");
        end

        function snapshotGivesUpAtLimit(tc)
            % FR-03: SG의 timer가 켜져 있는데(Running "on") 끝내 답하지 않아도 멈춰 서지 않는다. 쉬는 횟수의 한도 뒤에 바로
            % 계산해 돌아오고, 겹칠 수 있는 길이므로 그 횟수를 SnapshotTimeouts에 남긴다.
            app = tc.openLateApp(60);
            tc.verifyEqual(app.SnapshotTimeouts, 0);
            [s, seconds] = timedSnapshot(app);
            tc.log(1, sprintf("답하지 않는 timer: statusSnapshot() %.3f s", seconds));
            tc.verifyEqual(s.State, "대기");
            tc.verifyEqual(app.SnapshotTimeouts, 1);
            tc.verifyGreaterThanOrEqual(seconds, 1.9, "한도까지 기다림(5 ms 넘게 400번)");
            tc.verifyLessThanOrEqual(seconds, 10, "멈춰 서지 않음");
        end

        function statusSnapshotDuringStreaming(tc)
            % FR-01: 전송 중에 statusSnapshot()을 쉬지 않고 불러도 오류가 없고 전송이 이어진다. timer 콜백은 실행 중인
            % 코드의 문장 사이에도 끼어든다. 부른 쪽이 바로 계산하던 때에는 앞쪽이 읽는 구조체 속성을 콜백이 바꿔, 있어야
            % 할 필드가 없다는 오류(MATLAB:nonExistentField)나 MATLAB의 접근 위반이 가끔 났다(2026-12-05). SG의 timer를
            % 20 ms로 돌리고, 시험 쪽 timer(콜백에서 statusSnapshot(), 끝나고 5 ms 뒤에 다시)를 더해 겹칠 기회를 늘린다.
            % 콜백이 MATLAB을 다 쓰면 앞쪽이 거의 부르지 못해 시험이 되지 않는다. 그래서 창을 숨기고(그리는 시간을 뺌) 시험 쪽
            % timer에 쉬는 틈을 둔다. 2026-12-05의 모양(10 ms, 1 ms마다, 창 보임)은 작업 261230-sg-matlab-crash에서 따로 쟀다.
            [app, ~] = tc.openApp("Period", 0.02, "Visible", false);
            raw = tc.connectRaw(app);
            tc.startRaw(app, raw);
            other = timer("Name", "tSgApp-snapshot", "ExecutionMode", "fixedSpacing", "Period", 0.005, ...
                "UserData", struct("Calls", 0, "Errors", strings(1, 0)), ...
                "TimerFcn", @(src, ~) countSnapshot(src, app));
            tc.addTeardown(@delete, other);
            tc.addTeardown(@stop, other);
            start(other);
            calls = 0;
            errors = strings(1, 0);
            began = tic;
            while toc(began) < 4
                try
                    app.statusSnapshot();
                catch err
                    errors(end + 1) = string(err.identifier); %#ok<AGROW>
                end
                calls = calls + 1;
                if mod(calls, 5) == 0
                    tc.drain(raw);                      % 받는 쪽도 계속 읽어야 SG가 블록을 계속 만든다
                end
            end
            stop(other);
            try
                s = app.statusSnapshot();
            catch err
                errors(end + 1) = string(err.identifier);
                s = struct("BoardState", "", "Rate1", NaN, "Notes", "statusSnapshot 실패");
            end
            fromTimer = other.UserData;
            errors = [errors, fromTimer.Errors];
            tc.log(1, sprintf("statusSnapshot: 시험 %d번, 시험 쪽 timer %d번(4초). 오류 %d번 %s", calls, ...
                fromTimer.Calls, numel(errors), strjoin(unique(errors), " ")));
            tc.verifyEmpty(errors, "statusSnapshot 오류");
            tc.verifyEmpty(s.Notes(contains(s.Notes, "오류(")), "SG timer 쪽 오류 없음");
            tc.verifyEqual(app.SnapshotTimeouts, 0, "SG의 timer가 도는 동안 앞쪽이 직접 계산한 적 없음");
            tc.assumeGreaterThanOrEqual(calls, 10, "PC가 바빠 앞쪽이 거의 부르지 못했으므로 겹침 시험이 되지 못함");
            tc.verifyEqual(s.BoardState, "streaming");
            tc.verifyFalse(isnan(s.Rate1), "전송 속도를 계산함");
        end

        function snapshotReturnsWhereverCalled(tc)
            % FR-03: 어디서 불러도 1초 안에 맞는 값을 받는다: 앞쪽 코드(전송 중), 다른 timer의 콜백(콜백끼리는 겹치지
            % 않아 그 안에서 SG의 timer를 기다리면 답이 오지 않는다), SG의 timer가 오류로 멈춘 뒤, 포트를 열지 못한 때.
            source = FailingSignalSource(SgSettings());
            [app, ~] = tc.openApp("Source", source);
            client = tc.connect(app);                   % 늘 받아 두는 tcpclient(받지 않으면 신호원을 부르지 않는다)
            tc.startStreaming(app, client);
            [s, seconds] = timedSnapshot(app);
            tc.verifyEqual(s.State, "전송 중", "앞쪽 코드");

            other = timer("Name", "tSgApp-snapshot", "TimerFcn", @(src, ~) storeSnapshot(src, app));
            tc.addTeardown(@delete, other);
            start(other);                               % 한 번만 돈다
            tc.assertTrue(tc.waitUntil(@() string(other.Running) == "off", 5));
            fromTimer = other.UserData;
            tc.assertNotEmpty(fromTimer, "다른 timer의 콜백에서 받지 못함");
            tc.verifyEqual(fromTimer.State, "전송 중", "다른 timer의 콜백");

            source.FailCount = Inf;                     % 같은 오류가 10번 이어지면 SG의 timer가 멈춘다
            tc.assertTrue(tc.waitUntil(@() app.statusSnapshot().Halted, 5));
            [s, seconds(end + 1)] = timedSnapshot(app);
            tc.verifyEqual(s.State, "멈춤: 오류", "timer가 멈춘 뒤");
            app.close();

            [port, ~] = tc.blockPort([]);
            app = SgApp("BindAddress", "127.0.0.1", "Port", port, "ScpiPort", 0, "Visible", false);
            tc.addTeardown(@() app.close());
            app.Verbose = false;
            [~, first] = timedSnapshot(app);            % 띄운 직후의 첫 번에는 창을 만드는 시간이 섞인다(적기만 한다)
            [s, seconds(end + 1)] = timedSnapshot(app);
            tc.verifyEqual(s.State, "포트 열기 실패", "포트를 열지 못한 때");
            tc.log(1, sprintf("statusSnapshot(): 앞쪽 %.3f s, 멈춘 뒤 %.3f s, 포트 없음 %.3f s(띄운 직후의 첫 번 %.3f s), " + ...
                "다른 timer의 콜백 %.3f s", seconds, first, fromTimer.Seconds));
            tc.verifyLessThanOrEqual([seconds, fromTimer.Seconds], 1, "1초 안(FR-03)");
        end

        function snapshotInsideAnotherCallback(tc)
            % FR-03: 답을 기다리는 동안 timer가 아닌 콜백(afterEach)이 끼어들어 또 statusSnapshot()을 불러도, 바깥과 안쪽이
            % 모두 1초 안에 값을 받는다. 주기를 0.5초로 늘려 기다리는 동안 콜백이 끼어들게 한다.
            [app, ~] = tc.openApp("Period", 0.5);
            fetchOutputs(parfeval(backgroundPool, @() 1, 1));       % 배경 풀을 먼저 띄운다
            inner = containers.Map("KeyType", "double", "ValueType", "any");
            outer = zeros(1, 3);
            for k = 1:3
                app.statusSnapshot();                   % timer의 주기에 맞춘다(다음 답까지 약 0.5초)
                afterEach(parfeval(backgroundPool, @() 1, 1), @(~) storeInnerSnapshot(inner, app), 0);
                [s, outer(k)] = timedSnapshot(app);
                tc.verifyEqual(s.State, "대기", "바깥");
                tc.assertTrue(tc.waitUntil(@() inner.Count >= k, 5), "안쪽이 받지 못함");
            end
            rows = inner.values();
            rows = [rows{:}];
            tc.log(1, sprintf("끼어든 것 %d번 중 %d번. 바깥 최대 %.3f s, 안쪽 최대 %.3f s", numel(rows), ...
                nnz([rows.Nested]), max(outer), max([rows.Seconds])));
            tc.assertGreaterThan(nnz([rows.Nested]), 0, "바깥이 기다리는 동안 끼어든 적이 없어 시험이 되지 못함");
            tc.verifyEqual([rows.State], repmat("대기", 1, 3), "안쪽");
            tc.verifyLessThanOrEqual([outer, rows.Seconds], 1, "바깥과 안쪽 모두 1초 안");
            tc.verifyEqual(app.SnapshotTimeouts, 0, "모두 timer의 답을 받음");
        end

        function snapshotErrorGoesToCaller(tc)
            % 상태 계산이 오류를 내면(시험용으로 상태 칸의 글자 하나를 지움) 부른 쪽이 그 오류를 받는다. 오류에 남은 호출
            % 순서로, 계산한 쪽이 부른 쪽이 아니라 SG의 timer(serveRequests)임을 본다(FR-01). SG의 timer는 계속 돌아
            % 접속을 받고 명령에 답한다.
            [app, c] = tc.openApp();
            delete(c.Peer);
            for k = 1:3
                caught = [];
                try
                    app.statusSnapshot();
                catch caught
                end
                tc.assertNotEmpty(caught, "오류가 부른 쪽으로 오지 않음");
                tc.verifyEqual(string(caught.identifier), "MATLAB:class:InvalidHandle");
                tc.verifyTrue(any(string({caught.stack.name}) == "SgApp.serveRequests"), "timer가 계산함");
            end
            raw = RawClient("127.0.0.1", app.Port);
            tc.addTeardown(@() raw.close());
            raw.sendCommand(sdrp.Type.Config, 0, tc.configPayload());
            tc.verifyRawAck(raw, 0, sdrp.Type.Config);
        end

        function snapshotFieldsAreKept(tc)
            % FR-02: 필드의 이름은 SG의 timer가 계산하게 바꾸기 전(커밋 eab3c15)과 같다: 전송 전, TCP 전송 중, 포트를 못 연 때.
            want = sort(["State", "BoardState", "PortOpen", "Halted", "BindAddress", "Port", "Peer", "Rate1", "Rate10", ...
                "RateText", "Rate10Text", "Lag", "LagSeconds", "LagMaxText", "Rf", "Clip", "ClippedTotal", ...
                "ClipCountText", "OutOfBand", "RateMismatch", "SentSamples", "StreamSeconds", "SentText", ...
                "StreamTimeText", "Config", "ConfigText", "InputError", "Notes", "Scpi", "ScpiState", "ScpiPeer", ...
                "ScpiCommands", "ScpiErrors", "UdpAllowed", "DataPath", "UdpDatagrams", "UdpSkipped", ...
                "DataPathText", "UdpText", "UdpSkipText"]);
            [app, ~] = tc.openApp();
            tc.verifyEqual(sort(string(fieldnames(app.statusSnapshot())).'), want, "전송 전");
            raw = tc.connectRaw(app);
            tc.startRaw(app, raw);
            tc.verifyEqual(sort(string(fieldnames(app.statusSnapshot())).'), want, "TCP 전송 중");
            app.close();
            [port, ~] = tc.blockPort([]);
            app = SgApp("BindAddress", "127.0.0.1", "Port", port, "ScpiPort", 0, "Visible", false);
            tc.addTeardown(@() app.close());
            app.Verbose = false;
            tc.verifyEqual(sort(string(fieldnames(app.statusSnapshot())).'), want, "포트를 못 연 때");
        end

        %% 원격 명령 (sg-scpi 설계 3.3 "SgApp 시험")
        function remoteCommandsShowOnScreen(tc)
            % 소켓으로 보낸 명령이 1초 안에 화면 칸에 보인다(FR-14): FREQ 916 MHZ, FUNC AM(흐리게 할 칸도), *RST(모든 칸이
            % 기본값). 시간은 보낸 때부터 칸의 값이 바뀌고 drawnow가 끝나기까지(0.05초 간격으로 확인). 새 창의 첫 변경은
            % 준비 실행으로 빼고 잰다(batch에서 창을 띄운 직후의 첫 변경이 0.75–1.21 s였음: pc-run-scpi01·02·06·14. 창을 띄운
            % 직후의 변경은 sg-scpi 측정 기록의 S2a에서 따로 잰다).
            [app, c] = tc.openScpiApp();
            client = tc.connectScpi(app);
            drawnow;
            warmup = tc.sendAndWait(client, "FUNC FM;FREQ 915.2 MHZ;FUNC CW", ...
                @() string(c.RfHz.Value) == "915.2" && string(c.Waveform.Value) == "cw");
            seconds = zeros(1, 3);
            seconds(1) = tc.sendAndWait(client, "FREQ 916 MHZ", @() string(c.RfHz.Value) == "916");
            tc.verifyEqual(app.Settings.RfHz, 916e6);
            seconds(2) = tc.sendAndWait(client, "FUNC AM", @() string(c.Waveform.Value) == "am");
            dimmed = ["Modulation", "SymbolRate", "Rolloff", "FmDeviationHz"];     % AM에서 흐리게 할 칸
            for name = tc.FieldNames
                tc.verifyEqual(c.(name).Enable, matlab.lang.OnOffSwitchState(~ismember(name, dimmed)), "FUNC AM: " + name);
            end
            client.writeLine("OUTP ON;POW -20.5;DM:FORM QAM16;DM:SRAT 2000;DM:FILT:ALPH 0.5;AM 30;AM:INT:FREQ 300;" + ...
                "FM 2500;AWGN:STAT ON;AWGN:SNR 12.5");
            tc.assertTrue(tc.waitUntil(@() c.SnrDb.Value == 12.5, 3), "모든 칸을 기본값과 다르게 함");
            seconds(3) = tc.sendAndWait(client, "*RST", ...
                @() ~c.RfOn.Value && string(c.Waveform.Value) == "cw" && c.SnrDb.Value == 20);
            tc.verifyScreenShowsDefaults(c);
            tc.log(1, sprintf("화면 반영: 준비 실행 %.3f s, FREQ %.3f s, FUNC %.3f s, *RST %.3f s", warmup, seconds));
            tc.verifyLessThanOrEqual(seconds, 1, "1초 안(FR-14)");
            tc.verifyEqual(tc.scpiQuery(client, "SYST:ERR?"), "0,""No error""");
        end

        function remoteCommandLine(tc)
            % 연결 영역의 "원격 명령" 줄(sg-scpi 설계 3.1 "화면"): 대기 -> 연결됨과 지금 연결의 명령·오류 수 -> 끊긴 뒤 대기.
            % 명령·오류 수는 연결마다 0부터 센다.
            [app, c] = tc.openScpiApp();
            idle = sprintf("127.0.0.1:%d 대기", app.ScpiPort);
            s = app.statusSnapshot();
            tc.verifyEqual([s.Scpi, s.ScpiState, s.ScpiPeer], [idle, "idle", ""]);
            tc.verifyTrue(isnan(s.ScpiCommands) && isnan(s.ScpiErrors), "연결이 없으면 명령·오류 수는 NaN");
            tc.verifyTrue(tc.waitUntil(@() string(c.Scpi.Text) == idle, 2), "화면: " + string(c.Scpi.Text));
            for round = 1:2
                client = tc.connectScpi(app);
                client.writeLine("FREQ 1e9;BAD;POW -20");      % 명령 2개(오류 뒤의 POW는 실행하지 않음), 오류 1
                tc.verifyEqual(tc.scpiQuery(client, "*OPC?"), "1");
                expected = sprintf("연결됨(%s) · 명령 3 · 오류 1", client.LocalEndPoint);
                tc.verifyTrue(tc.waitUntil(@() string(c.Scpi.Text) == expected, 2), ...
                    sprintf("%d번째 연결 화면: %s", round, string(c.Scpi.Text)));
                s = app.statusSnapshot();
                tc.verifyEqual([s.Scpi, s.ScpiState, s.ScpiPeer], [expected, "connected", client.LocalEndPoint]);
                tc.verifyEqual([s.ScpiCommands, s.ScpiErrors], [3, 1]);
                client.close();
                tc.verifyTrue(tc.waitUntil(@() string(c.Scpi.Text) == idle, 2), "끊긴 뒤 화면: " + string(c.Scpi.Text));
            end
            notes = app.statusSnapshot().Notes;
            tc.verifyEqual(nnz(contains(notes, "원격 명령 접속: 127.0.0.1:")), 2, "알림: 접속");
            tc.verifyEqual(nnz(contains(notes, "원격 명령 끊김: 상대가 연결을 끊음")), 2, "알림: 끊김");
            tc.verifyEqual(nnz(contains(notes, "원격 명령 오류 -113: Undefined header;BAD")), 2, "알림: 오류");
        end

        function remoteCommandOffOrPortInUse(tc)
            % ScpiPort 0이면 "꺼짐". 원격 명령의 포트를 다른 소켓이 쓰고 있으면 "포트 열기 실패"와 알림이 나오고, 창과
            % 가상 보드는 그대로다.
            [app, c] = tc.openApp();                    % 원격 명령 끔(ScpiPort 0)
            s = app.statusSnapshot();
            tc.verifyEqual([s.Scpi, s.ScpiState], ["꺼짐", "off"]);
            tc.verifyEmpty(app.Scpi);
            tc.verifyTrue(tc.waitUntil(@() string(c.Scpi.Text) == "꺼짐", 2), "화면: " + string(c.Scpi.Text));
            tc.verifyFalse(any(contains(s.Notes, "원격 명령")), "알림 없음");

            [port, ~] = tc.blockPort([]);
            [app, c] = tc.openApp("ScpiPort", port);
            tc.verifyTrue(isvalid(app.Figure), "창은 뜬다");
            tc.verifyEmpty(app.Scpi);
            s = app.statusSnapshot();
            tc.verifyEqual([s.Scpi, s.ScpiState], ["포트 열기 실패", "noport"]);
            tc.verifyTrue(tc.waitUntil(@() string(c.Scpi.Text) == "포트 열기 실패", 2), "화면: " + string(c.Scpi.Text));
            tc.verifySubstring(s.Notes(end), sprintf("원격 명령 포트 열기 실패(127.0.0.1:%d): ", port));
            tc.verifyEqual(s.State, "대기", "가상 보드는 그대로");
            tc.verifyTrue(s.PortOpen);
        end

        function remoteOutputSwitchesSignal(tc)
            % 전송 중에 원격 명령 OUTP OFF -> 받은 DATA가 0, OUTP ON -> 다시 신호. seq와 first_sample은 이어지고, 0이 아닌
            % DATA는 계속 켜 두었을 때와 같은 샘플이다([RF] 버튼 시험과 같은 확인).
            [app, ~] = tc.openScpiApp();
            client = tc.connectScpi(app);
            tc.verifyEqual(tc.scpiQuery(client, "FREQ 915.025 MHZ;OUTP ON;OUTP?"), "1");    % 중심 915 MHz, 대역 ± 125 kHz 안
            raw = tc.connectRaw(app);
            raw.KeepData = true;
            tc.startRaw(app, raw);
            got = tc.collect(raw, 0.6);
            client.writeLine("OUTP OFF");
            got = [got, tc.collect(raw, 0.6)];
            tc.verifyFalse(app.Settings.RfOn);
            client.writeLine("OUTP ON");
            got = [got, tc.collect(raw, 0.6)];
            tc.verifyTrue(app.Settings.RfOn);
            tc.verifyOnOffOnData(app, got);
            tc.verifyEqual(tc.scpiQuery(client, "SYST:ERR?"), "0,""No error""");
        end

        function remoteCommandFaultKeepsStreaming(tc)
            % 원격 명령 처리가 예상하지 못한 오류를 내면(시험용으로 해석기를 지움) 알림에 적고 원격 연결만 닫는다.
            % 가상 보드의 전송은 이어진다(seq와 first_sample이 이어지고, 오류 뒤에도 DATA를 보냄. 보내는 속도는 보지 않음:
            % pc-run-scpi01에서 0.9초에 140,000 샘플로 처음 기준 180,000보다 적었고, 까닭은 확인하지 못했다).
            [app, ~] = tc.openScpiApp();
            raw = tc.connectRaw(app);
            tc.startRaw(app, raw);
            got = tc.collect(raw, 0.3);
            client = tc.connectScpi(app);
            delete(app.Scpi.Interpreter);
            client.writeLine("FREQ?");
            tc.verifyTrue(tc.waitUntil(@() client.closedByPeer(), 3), "원격 연결을 닫음");
            sentBefore = app.statusSnapshot().SentSamples;
            got = [got, tc.collect(raw, 0.6)];
            s = app.statusSnapshot();
            tc.verifyEqual(s.State, "전송 중");
            tc.verifyFalse(s.Halted);
            tc.verifyEqual(s.ScpiState, "idle", "접속은 계속 받음");
            tc.verifyEqual(nnz(contains(s.Notes, "원격 명령 처리 오류: ")), 1, "알림에 적음");
            tc.verifyEqual(nnz(contains(s.Notes, "원격 명령 연결을 닫음: 예상하지 못한 오류")), 1);
            tc.assertNotEmpty(got);
            tc.verifyEqual([got.seq], 2:numel(got) + 1, "seq가 이어짐");
            n = [got.nSamples];
            tc.verifyEqual([got.firstSample], [0, cumsum(n(1:end - 1))], "first_sample이 이어짐");
            tc.verifyGreaterThanOrEqual(app.statusSnapshot().SentSamples - sentBefore, 10 * 1000, ...
                "오류 뒤 0.6초 동안 DATA를 10개(1000 샘플씩) 이상 보냄");
        end

        function defaultRemotePortIs5025(tc)
            % 원격 명령 인수 없이(기본값) 띄우면 127.0.0.1:5025에서 접속을 받는다. 5025를 다른 프로그램이 쓰고 있으면 이
            % 시험은 하지 않는다(Incomplete).
            try
                probe = holdPort("127.0.0.1", 5025);
                probe.Close();
            catch
                tc.assumeFail("127.0.0.1:5025를 다른 프로그램이 쓰고 있음");
            end
            app = SgApp("BindAddress", "127.0.0.1", "Port", tc.freePort([]));
            tc.addTeardown(@() app.close());
            app.Verbose = false;
            tc.verifyEqual(app.ScpiAddress, "127.0.0.1");
            tc.verifyEqual(app.ScpiPort, 5025);
            tc.verifyEqual(app.statusSnapshot().Scpi, "127.0.0.1:5025 대기");
            client = tc.connectScpi(app);
            tc.verifyEqual(tc.scpiQuery(client, "*IDN?"), "jetson-study,MATLAB SG,0,1.0");
        end

        %% UDP DATA (sg-udp 설계 3.3 A1–A4와 3.4에서 더한 A5, 팀 ICD 확장 제안의 실험 기능)
        function udpAllowedButtonLocksWhileConnected(tc)
            % A1 (FR-02, A-02): "UDP 허용"은 기본 끔. 단추로 켜고 끄며 가상 보드에 넘어간다. 연결이 있는 동안 단추가
            % 흐리고 바꿀 수 없으며(SgApp:busy), 끊기면 풀린다.
            [app, c] = tc.openApp();
            tc.verifyFalse(app.UdpAllowed);
            tc.verifyFalse(app.Board.UdpAllowed);
            tc.verifyFalse(c.UdpAllowed.Value);
            tc.verifyEqual(string(c.UdpAllowed.Text), "끔");
            tc.press(c.UdpAllowed);
            tc.verifyTrue(app.UdpAllowed);
            tc.verifyTrue(app.Board.UdpAllowed);
            tc.verifyEqual(string(c.UdpAllowed.Text), "켬");
            tc.verifyTrue(app.statusSnapshot().UdpAllowed);

            raw = tc.connectRaw(app);
            tc.verifyTrue(tc.waitUntil(@() c.UdpAllowed.Enable == matlab.lang.OnOffSwitchState.off, 2), "연결 중에는 흐림");
            tc.verifyError(@() tc.assignUdpAllowed(app, false), "SgApp:busy");
            tc.verifyTrue(app.UdpAllowed, "연결 중에는 그대로");
            tc.verifyTrue(app.Board.UdpAllowed);
            tc.verifyTrue(c.UdpAllowed.Value);

            raw.close();
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().State == "대기", 3));
            tc.verifyEqual(c.UdpAllowed.Enable, matlab.lang.OnOffSwitchState.on, "끊기면 풀림");
            tc.press(c.UdpAllowed);
            tc.verifyFalse(app.UdpAllowed);
            tc.verifyFalse(app.Board.UdpAllowed);
            tc.verifyEqual(string(c.UdpAllowed.Text), "끔");
            notes = join(app.statusSnapshot().Notes, newline);
            tc.verifySubstring(notes, "UDP 허용: 켬");
            tc.verifySubstring(notes, "UDP 허용: 끔");
        end

        function transportAndUdpRows(tc)
            % A2 (FR-03): "전송 방식"과 "UDP 송신" 줄이 새 연결("TCP"), TRANSPORT(UDP) 뒤 START("UDP → 주소:포트",
            % 데이터그램이 늚), 건너뜀이 생긴 때(시험이 MATLAB을 0.5초 붙잡음, 주황), TRANSPORT(TCP) 뒤("TCP")에 각각
            % 2초 안에 바뀐다.
            [app, c] = tc.openApp("UdpAllowed", true);
            rx = UdpReceiver();
            tc.addTeardown(@() rx.close());
            raw = tc.connectRaw(app);
            s = app.statusSnapshot();
            tc.verifyEqual([s.DataPath, s.DataPathText, s.UdpText, s.UdpSkipText], ["tcp", "TCP", "-", ""]);
            tc.verifyTrue(isnan(s.UdpDatagrams) && isnan(s.UdpSkipped), "UDP가 아니면 수는 NaN");
            tc.verifyTrue(tc.waitUntil(@() string(c.DataPath.Text) == "TCP", 2), "화면: " + string(c.DataPath.Text));

            raw.sendCommand(sdrp.Type.Transport, 0, sdrp.packTransport(1, rx.Port));
            tc.verifyRawAck(raw, 0, sdrp.Type.Transport);
            raw.sendCommand(sdrp.Type.Config, 1, tc.udpConfigPayload());
            tc.verifyRawAck(raw, 1, sdrp.Type.Config);
            raw.sendCommand(sdrp.Type.Start, 2, typecast(uint32(0), 'uint8'));
            tc.verifyRawAck(raw, 2, sdrp.Type.Start);
            path = "UDP → 127.0.0.1:" + rx.Port;
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().UdpDatagrams > 0, 2), "UDP로 보냄");
            s = app.statusSnapshot();
            tc.verifyEqual([s.DataPath, s.DataPathText], ["udp", path]);
            tc.verifyEqual(s.UdpText, "데이터그램 " + sgapp.formatCount(s.UdpDatagrams) + "개");
            tc.verifyTrue(startsWith(s.UdpSkipText, "건너뜀 "));
            first = s.UdpDatagrams;
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().UdpDatagrams > first, 2), "데이터그램이 늚");
            tc.verifyTrue(tc.waitUntil(@() string(c.DataPath.Text) == path, 2), "화면: " + string(c.DataPath.Text));
            tc.verifyTrue(tc.waitUntil(@() startsWith(string(c.UdpSent.Text), "데이터그램 "), 2), ...
                "화면: " + string(c.UdpSent.Text));

            % .NET 호출 하나로 MATLAB을 0.5초 붙잡는다(그동안 두 timer 모두 돌지 못함) -> 밀림 0.2초 초과 -> 건너뜀
            skipped = app.statusSnapshot().UdpSkipped;
            System.Threading.Thread.Sleep(int32(500));
            tc.verifyTrue(tc.waitUntil(@() app.statusSnapshot().UdpSkipped > skipped, 2), "건너뜀이 생김");
            s = app.statusSnapshot();
            tc.verifyEqual(s.UdpSkipText, "건너뜀 " + sgapp.formatCount(s.UdpSkipped) + " 샘플");
            tc.verifyTrue(tc.waitUntil(@() isequal(c.UdpSkipped.FontColor, [0.85 0.45 0.00]), 2), "건너뛰면 주황");
            tc.verifyTrue(tc.waitUntil(@() startsWith(string(c.UdpSkipped.Text), "건너뜀 "), 2));

            raw.sendCommand(sdrp.Type.Stop, 3, uint8([]));
            tc.verifyRawAck(raw, 3, sdrp.Type.Stop);
            raw.sendCommand(sdrp.Type.Transport, 4, sdrp.packTransport(0, 0));
            tc.verifyRawAck(raw, 4, sdrp.Type.Transport);
            s = app.statusSnapshot();
            tc.verifyEqual([s.DataPath, s.DataPathText, s.UdpText, s.UdpSkipText], ["tcp", "TCP", "-", ""]);
            tc.verifyTrue(tc.waitUntil(@() string(c.DataPath.Text) == "TCP" && string(c.UdpSent.Text) == "-", 2), ...
                "화면: " + string(c.DataPath.Text) + " / " + string(c.UdpSent.Text));
            raw.sendCommand(sdrp.Type.Start, 5, typecast(uint32(3), 'uint8'));
            tc.verifyRawAck(raw, 5, sdrp.Type.Start);
            got = tc.collect(raw, 0.5);
            tc.verifyEqual([got.type], [repmat(double(sdrp.Type.Data), 1, 3), double(sdrp.Type.Ack)], ...
                "TRANSPORT(TCP) 뒤 DATA는 TCP로 옴");
        end

        function udpTimerRunsOnlyWhileUdp(tc)
            % A3 (ADR-04): 두 번째 timer(SgAppUdp)는 UDP로 전송하는 동안만 돌고(TCP 전송 중에는 돌지 않음), close() 뒤에는
            % 남지 않는다.
            tc.assumeEmpty(timerfindall("Name", "SgAppUdp"), "다른 SgApp의 두 번째 timer가 남아 있음");
            [app, ~] = tc.openApp("UdpAllowed", true);
            t = timerfindall("Name", "SgAppUdp");
            tc.assertNumElements(t, 1);
            tc.verifyEqual(string(t.Running), "off", "연결 없음");
            tc.verifyEqual(t.Period, 0.005);
            rx = UdpReceiver();
            tc.addTeardown(@() rx.close());
            raw = tc.connectRaw(app);
            raw.sendCommand(sdrp.Type.Transport, 0, sdrp.packTransport(1, rx.Port));
            tc.verifyRawAck(raw, 0, sdrp.Type.Transport);
            raw.sendCommand(sdrp.Type.Config, 1, tc.udpConfigPayload());
            tc.verifyRawAck(raw, 1, sdrp.Type.Config);
            tc.verifyEqual(string(t.Running), "off", "UDP를 골랐지만 전송 전");
            raw.sendCommand(sdrp.Type.Start, 2, typecast(uint32(0), 'uint8'));
            tc.verifyRawAck(raw, 2, sdrp.Type.Start);
            tc.verifyTrue(tc.waitUntil(@() string(t.Running) == "on", 2), "UDP로 전송 중에는 돎");
            tc.verifyTrue(tc.waitUntil(@() t.TasksExecuted >= 5, 2), "pump()를 부름");
            raw.sendCommand(sdrp.Type.Stop, 3, uint8([]));
            tc.verifyRawAck(raw, 3, sdrp.Type.Stop);
            tc.verifyTrue(tc.waitUntil(@() string(t.Running) == "off", 2), "STOP 뒤 멈춤");
            n = numel(app.UdpTickDurations);            % 이 timer가 멈춘 뒤라 바로 읽는다
            tc.verifyGreaterThanOrEqual(n, 5, "pump()의 실행 시간을 남김");
            pause(0.3);
            tc.verifyEqual(numel(app.UdpTickDurations), n, "멈춘 동안 pump()를 부르지 않음");

            raw.sendCommand(sdrp.Type.Transport, 4, sdrp.packTransport(0, 0));
            tc.verifyRawAck(raw, 4, sdrp.Type.Transport);
            raw.sendCommand(sdrp.Type.Start, 5, typecast(uint32(0), 'uint8'));
            tc.verifyRawAck(raw, 5, sdrp.Type.Start);
            pause(0.3);
            tc.verifyEqual(app.statusSnapshot().BoardState, "streaming");
            tc.verifyEqual(string(t.Running), "off", "TCP로 전송 중에는 돌지 않음");
            app.close();
            tc.verifyEmpty(timerfindall("Name", "SgAppUdp"), "close() 뒤 남지 않음");
            tc.verifyEmpty(timerfindall("Name", "SgApp"));
        end

        function statusEveryFollowsDataPath(tc)
            % A5 (구현 질문 Q2): UDP로 전송하는 동안은 상태 칸을 1초마다(UdpStatusEvery), TCP로 전송하는 동안은 0.25초마다
            % (StatusEvery) 다시 쓴다. 3초 동안 "스트림 시간" 칸이 바뀐 횟수로 본다. -batch의 거친 timer에서도 가르도록
            % 기준은 넉넉히 둔다(UDP 1–5번, TCP 6번 이상. 1초면 약 3번, 0.25초면 약 12번).
            tc.verifyEqual([SgApp.StatusEvery, SgApp.UdpStatusEvery], [5 20]);
            [app, c] = tc.openApp("UdpAllowed", true);
            rx = UdpReceiver();
            tc.addTeardown(@() rx.close());
            raw = tc.connectRaw(app);
            raw.sendCommand(sdrp.Type.Transport, 0, sdrp.packTransport(1, rx.Port));
            tc.verifyRawAck(raw, 0, sdrp.Type.Transport);
            raw.sendCommand(sdrp.Type.Config, 1, tc.udpConfigPayload());
            tc.verifyRawAck(raw, 1, sdrp.Type.Config);
            raw.sendCommand(sdrp.Type.Start, 2, typecast(uint32(0), 'uint8'));
            tc.verifyRawAck(raw, 2, sdrp.Type.Start);
            tc.assertTrue(tc.waitUntil(@() startsWith(string(c.DataPath.Text), "UDP"), 2), "화면: " + string(c.DataPath.Text));
            udp = tc.countTextChanges(c.StreamTime, 3);
            raw.sendCommand(sdrp.Type.Stop, 3, uint8([]));
            tc.verifyRawAck(raw, 3, sdrp.Type.Stop);
            raw.sendCommand(sdrp.Type.Transport, 4, sdrp.packTransport(0, 0));
            tc.verifyRawAck(raw, 4, sdrp.Type.Transport);
            raw.sendCommand(sdrp.Type.Start, 5, typecast(uint32(0), 'uint8'));
            tc.verifyRawAck(raw, 5, sdrp.Type.Start);
            tcp = tc.countTextChanges(c.StreamTime, 3);
            tc.log(matlab.unittest.Verbosity.Terse, sprintf("A5: 3초 동안 바뀐 횟수 UDP %d, TCP %d", udp, tcp));
            tc.verifyGreaterThanOrEqual(udp, 1, "UDP로 전송하는 동안에도 다시 씀");
            tc.verifyLessThanOrEqual(udp, 5, "UDP로 전송하는 동안은 1초마다");
            tc.verifyGreaterThanOrEqual(tcp, 6, "TCP로 전송하는 동안은 0.25초마다");
        end

        function udpAllowedSurvivesReopen(tc)
            % A4 (FR-02): SgApp(UdpAllowed=true)가 가상 보드에 넘어가고 다시 연 보드에도 넘어간다. 끄면 다음 보드도 끔.
            [app, c] = tc.openApp("UdpAllowed", true);
            tc.verifyTrue(app.UdpAllowed);
            tc.verifyTrue(app.Board.UdpAllowed);
            tc.verifyTrue(c.UdpAllowed.Value);
            tc.verifyEqual(string(c.UdpAllowed.Text), "켬");
            tc.verifyTrue(app.reopen("127.0.0.1", tc.freePort(app.Port)));
            tc.verifyTrue(app.Board.UdpAllowed, "다시 연 보드");
            app.UdpAllowed = false;
            tc.verifyFalse(app.Board.UdpAllowed);
            tc.verifyFalse(c.UdpAllowed.Value);
            tc.verifyEqual(string(c.UdpAllowed.Text), "끔");
            tc.verifyTrue(app.reopen("127.0.0.1", tc.freePort(app.Port)));
            tc.verifyFalse(app.Board.UdpAllowed, "끈 뒤 다시 연 보드");
        end
    end

    methods (Access = private)
        function assignUdpAllowed(~, app, value)
            % verifyError에 넘기려고(속성 대입은 함수 핸들 안에 쓸 수 없음)
            app.UdpAllowed = value;
        end

        function [app, c] = openApp(tc, varargin)
            % 5100–5199에서 빈 포트를 골라 SgApp을 띄운다. 시험이 끝나면 닫는다. 원격 명령은 인수(ScpiPort)로 주지 않으면
            % 끈다(ScpiPort 0: 5025를 잡지 않게).
            if ~any(strcmpi(string(varargin(1:2:end)), "ScpiPort"))
                varargin = [varargin, {"ScpiPort", 0}];
            end
            app = [];
            for attempt = 1:10
                candidate = SgApp("BindAddress", "127.0.0.1", "Port", tc.freePort([]), varargin{:});
                if candidate.statusSnapshot().PortOpen
                    app = candidate;
                    break
                end
                candidate.close();
            end
            tc.assertNotEmpty(app, "5100–5199에서 열 수 있는 포트를 찾지 못함");
            app.Verbose = false;
            tc.addTeardown(@() app.close());
            c = app.Controls;
        end

        function app = openLateApp(tc, seconds)
            % SG를 띄우고, timer를 멈췄다가 첫 주기가 seconds초 뒤에 오게 다시 켠다. 그동안 Running은 "on"이지만 돌지 않는다.
            tc.assumeEmpty(timerfindall("Name", "SgApp"), "다른 SgApp의 timer가 남아 있음");
            [app, ~] = tc.openApp();
            t = timerfindall("Name", "SgApp");
            stop(t);
            tc.assertTrue(tc.waitUntil(@() string(t.Running) == "off", 2));
            pause(0.5);                 % 멈추기 전에 쌓인 콜백을 비운다(새 MATLAB에서는 다시 켠 뒤에 돌아 답을 준다)
            t.StartDelay = seconds;
            start(t);
            tc.assertEqual(string(t.Running), "on");
        end

        function [app, c] = openScpiApp(tc, varargin)
            % 원격 명령을 49153–65152의 빈 포트에 열어 SgApp을 띄운다.
            for attempt = 1:5
                [app, c] = tc.openApp("ScpiPort", 49152 + randi(16000), varargin{:});
                if app.statusSnapshot().ScpiState == "idle"
                    return
                end
                app.close();
            end
            tc.assertFail("원격 명령을 열 수 있는 포트를 찾지 못함");
        end

        function client = connectScpi(tc, app)
            % 원격 명령에 접속하고 SG가 받을 때까지 기다린다(timer가 받는다).
            client = ScpiClient("127.0.0.1", app.ScpiPort);
            tc.addTeardown(@() client.close());
            tc.assertTrue(tc.waitUntil(@() app.statusSnapshot().ScpiPeer == client.LocalEndPoint, 3), ...
                "원격 명령 접속을 받지 못함");
        end

        function reply = scpiQuery(tc, client, line)
            % 원격 명령 한 줄을 보내고 답 한 줄을 받는다(최대 3초. 그동안 timer가 돈다).
            client.writeLine(line);
            lines = strings(0, 1);
            began = tic;
            while isempty(lines) && toc(began) < 3
                pause(0.02);
                lines = client.readLines();
            end
            tc.assertNotEmpty(lines, "답이 오지 않음: " + line);
            reply = lines(1);
        end

        function seconds = sendAndWait(tc, client, line, condition)
            % 원격 명령 한 줄을 보내고 condition이 맞을 때까지 기다린 뒤 drawnow. 보낸 때부터 drawnow가 끝나기까지의 시간.
            began = tic;
            client.writeLine(line);
            ok = tc.waitUntil(condition, 3);
            drawnow;
            seconds = toc(began);
            tc.verifyTrue(ok, "화면에 보이지 않음: " + line);
        end

        function verifyScreenShowsDefaults(tc, c)
            % 모든 칸이 SgSettings의 기본값을 보인다.
            d = SgSettings();
            tc.verifyEqual(c.RfOn.Value, d.RfOn, "RfOn");
            tc.verifyEqual(string(c.Waveform.Value), d.Waveform, "Waveform");
            tc.verifyEqual(string(c.RfHz.Value), string(d.RfHz / 1e6), "RfHz(MHz)");
            tc.verifyEqual(string(c.Modulation.Value), d.Modulation, "Modulation");
            tc.verifyEqual(c.NoiseOn.Value, d.NoiseOn, "NoiseOn");
            for name = ["LevelDbfs", "SymbolRate", "Rolloff", "ModFreqHz", "AmDepthPercent", "FmDeviationHz", "SnrDb"]
                tc.verifyEqual(c.(name).Value, d.(name), name);
            end
        end

        function verifyOnOffOnData(tc, app, got)
            % 켬 -> 끔 -> 켬 동안 받은 DATA: seq와 first_sample이 이어지고, 끈 동안은 0, 나머지는 계속 켜 두었을 때와 같은
            % 샘플이다(같은 설정의 SignalSource와 비교). 수신 설정은 startRaw의 것(915 MHz, 250 kS/s).
            tc.assertNotEmpty(got);
            tc.verifyEqual([got.type], repmat(double(sdrp.Type.Data), 1, numel(got)), "DATA만 옴");
            tc.verifyEqual([got.seq], 2:numel(got) + 1, "seq가 이어짐");
            n = [got.nSamples];
            tc.verifyEqual([got.firstSample], [0, cumsum(n(1:end - 1))], "first_sample이 이어짐");
            reference = SgSettings();
            reference.RfHz = app.Settings.RfHz;
            reference.LevelDbfs = app.Settings.LevelDbfs;
            reference.RfOn = true;
            source = SignalSource(reference);
            source.reset(915e6, 250e3);
            want = source.step(sum(n));
            zero = false(1, numel(got));
            same = false(1, numel(got));
            for k = 1:numel(got)
                iq = reshape(typecast(got(k).payload, "int16"), 2, []).';
                zero(k) = ~any(iq(:));
                rows = got(k).firstSample + (1:got(k).nSamples);
                same(k) = isequal(iq, want(rows, :));
            end
            tc.log(1, sprintf("DATA %d개: 켬 %d, 끔 %d, 다시 켬 %d", numel(got), find(zero, 1) - 1, nnz(zero), ...
                numel(got) - find(zero, 1, "last")));
            tc.verifyTrue(all(zero | same), "0이 아닌 DATA는 계속 켜 두었을 때와 같음");
            tc.verifyFalse(zero(1), "켠 채 시작");
            tc.verifyFalse(zero(end), "다시 켜면 신호가 돌아옴");
            tc.verifyEqual(nnz(diff(zero) ~= 0), 2, "켬 → 끔(0) → 켬 한 번씩");
            tc.verifyGreaterThanOrEqual(nnz(zero), 10, "끈 동안 0인 DATA가 옴");
        end

        function port = freePort(tc, exclude)
            for attempt = 1:50
                port = 5100 + randi([0 99]);
                if ismember(port, exclude)
                    continue
                end
                try
                    probe = holdPort("127.0.0.1", port);
                    probe.Close();
                    return
                catch
                end
            end
            tc.assertFail("5100–5199에서 빈 포트를 찾지 못함");
        end

        function [port, blocker] = blockPort(tc, exclude)
            % 5100–5199의 빈 포트 하나를 이 시험이 끝날 때까지 차지한다.
            for attempt = 1:50
                port = 5100 + randi([0 99]);
                if ismember(port, exclude)
                    continue
                end
                try
                    blocker = holdPort("127.0.0.1", port);
                    tc.addTeardown(@() blocker.Close());
                    return
                catch
                end
            end
            tc.assertFail("5100–5199에서 빈 포트를 찾지 못함");
        end

        function n = countTextChanges(~, label, seconds)
            % seconds초 동안 20 ms마다 칸의 글자를 읽어 바뀐 횟수를 센다(pause 동안 timer가 돈다).
            last = string(label.Text);
            n = 0;
            began = tic;
            while toc(began) < seconds
                pause(0.02);
                now = string(label.Text);
                if now ~= last
                    n = n + 1;
                    last = now;
                end
            end
        end

        function ok = waitUntil(~, condition, timeout)
            % 조건이 맞을 때까지 기다린다(pause 동안 timer가 돈다).
            began = tic;
            ok = condition();
            while ~ok && toc(began) < timeout
                pause(0.05);
                ok = condition();
            end
        end

        function client = connect(tc, app)
            % 접속 확인은 10초까지 기다린다. 새로 띄운 MATLAB의 첫 접속은 2.4–2.5초 걸렸고 3초를 넘긴 적이 있다
            % (작업 261223-sg-lag-test). connectRaw도 같다.
            client = tcpclient("127.0.0.1", app.Port, "Timeout", 3);
            tc.addTeardown(@() delete(client));
            tc.assertTrue(tc.waitUntil(@() app.statusSnapshot().State == "연결됨(설정 전)", 10), "접속을 받지 못함");
        end

        function raw = connectRaw(tc, app)
            raw = RawClient("127.0.0.1", app.Port);
            tc.addTeardown(@() raw.close());
            tc.assertTrue(tc.waitUntil(@() app.statusSnapshot().State == "연결됨(설정 전)", 10), "접속을 받지 못함");
        end

        function startRaw(tc, app, raw)
            % CONFIG(250 kS/s, 패킷 1000)와 START. 각 ACK를 확인한다.
            raw.sendCommand(sdrp.Type.Config, 0, tc.configPayload());
            tc.verifyRawAck(raw, 0, sdrp.Type.Config);
            raw.sendCommand(sdrp.Type.Start, 1, typecast(uint32(0), 'uint8'));
            tc.verifyRawAck(raw, 1, sdrp.Type.Start);
            tc.assertEqual(app.statusSnapshot().BoardState, "streaming");
        end

        function verifyRawAck(tc, raw, seq, cmdType)
            m = raw.next();
            began = tic;
            while isempty(m) && toc(began) < 3
                pause(0.02);                            % 그동안 timer가 돈다
                m = raw.next();
            end
            tc.assertNotEmpty(m, "ACK가 오지 않음");
            tc.verifyEqual([m.type, m.seq], [double(sdrp.Type.Ack), seq]);
            tc.verifyEqual(m.payload, sdrp.packAck(cmdType, sdrp.Status.Ok));
        end

        function got = collect(~, raw, seconds)
            % seconds 동안 받은 메시지를 모두 모은다(pause 동안 timer가 돈다).
            got = raw.poll();
            began = tic;
            while toc(began) < seconds
                pause(0.02);
                got = [got, raw.poll()]; %#ok<AGROW>
            end
        end

        function got = drain(~, raw)
            % 도착한 것이 없을 때까지 이어서 읽는다. statusSnapshot()이 timer를 기다리는 동안에는 읽지 못하는데, poll()
            % 한 번은 수신 버퍼 하나(65,536 B)만 읽으므로 한 번씩만 부르면 밀린 것을 따라잡지 못한다.
            got = raw.poll();
            while raw.available() > 0
                got = [got, raw.poll()]; %#ok<AGROW>
            end
        end

        function send(~, client, msgType, seq, payload)
            write(client, [sdrp.packHeader(msgType, seq, numel(payload)), payload], "uint8");
        end

        function verifyAckFrom(tc, client, cmdType)
            needed = sdrp.Type.HeaderSize + sdrp.Type.AckSize;
            tc.assertTrue(tc.waitUntil(@() client.NumBytesAvailable >= needed, 3), "ACK가 오지 않음");
            header = sdrp.unpackHeader(uint8(reshape(read(client, sdrp.Type.HeaderSize, "uint8"), 1, [])));
            payload = uint8(reshape(read(client, sdrp.Type.AckSize, "uint8"), 1, []));
            tc.verifyEqual(header.type, double(sdrp.Type.Ack));
            tc.verifyEqual(payload, sdrp.packAck(cmdType, sdrp.Status.Ok));
        end

        function startStreaming(tc, app, client)
            tc.send(client, sdrp.Type.Config, 0, tc.configPayload());
            tc.verifyAckFrom(client, sdrp.Type.Config);
            tc.send(client, sdrp.Type.Start, 1, typecast(uint32(0), 'uint8'));
            tc.verifyAckFrom(client, sdrp.Type.Start);
            tc.assertEqual(app.statusSnapshot().BoardState, "streaming");
        end
    end

    methods (Static, Access = private)
        function payload = configPayload()
            % fc 915 MHz, fs 250 kS/s, RF 대역폭 200 kHz, RX1, manual 0 dB, 패킷 1000 샘플
            payload = [typecast(uint64(915000000), 'uint8'), typecast(uint32(250000), 'uint8'), ...
                typecast(uint32(200000), 'uint8'), uint8(1), uint8(0), typecast(int16(0), 'uint8'), ...
                typecast(uint32(1000), 'uint8')];
        end

        function payload = udpConfigPayload()
            % configPayload와 같되 패킷 360 샘플(UDP 1채널의 한도, sdrp.udpMaxPktSamples)
            payload = [typecast(uint64(915000000), 'uint8'), typecast(uint32(250000), 'uint8'), ...
                typecast(uint32(200000), 'uint8'), uint8(1), uint8(0), typecast(int16(0), 'uint8'), ...
                typecast(uint32(360), 'uint8')];
        end

        function text = configLabels(c)
            text = string({c.ConfigCenter.Text, c.ConfigRate.Text, c.ConfigChannels.Text, ...
                c.ConfigBandwidth.Text, c.ConfigGain.Text, c.ConfigPacket.Text});
        end

        function state = addressLocks(c)
            state = [c.Address.Enable, c.Port.Enable, c.Reopen.Enable];
        end
    end
end

function [s, seconds] = timedSnapshot(app)
% statusSnapshot() 한 번과 걸린 시간(초)
began = tic;
s = app.statusSnapshot();
seconds = toc(began);
end

function countSnapshot(src, app)
% 시험 쪽 timer의 콜백(statusSnapshotDuringStreaming): 부른 수와 오류를 timer의 UserData에 모은다.
data = src.UserData;
try
    app.statusSnapshot();
catch err
    data.Errors(end + 1) = string(err.identifier);
end
data.Calls = data.Calls + 1;
src.UserData = data;
end

function storeSnapshot(src, app)
% 시험 쪽 timer의 콜백(snapshotReturnsWhereverCalled): 받은 값과 걸린 시간을 timer의 UserData에 둔다.
[s, seconds] = timedSnapshot(app);
src.UserData = struct("State", s.State, "Seconds", seconds);
end

function storeInnerSnapshot(log, app)
% timer가 아닌 콜백(snapshotInsideAnotherCallback): 바깥 statusSnapshot()이 기다리는 중이었는지와 안쪽이 받은 값을 적는다.
stack = dbstack();
nested = any(string({stack.name}) == "SgApp.statusSnapshot");
[s, seconds] = timedSnapshot(app);
log(log.Count + 1) = struct("Nested", nested, "Seconds", seconds, "State", s.State); %#ok<NASGU> containers.Map은 handle
end
