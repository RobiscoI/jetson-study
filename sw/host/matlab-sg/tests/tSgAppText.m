classdef tSgAppText < matlab.unittest.TestCase
    % SG 화면의 글자 함수(+sgapp) 시험. 화면 없이 정확히 일치하는지 본다(sg-app 설계 3.3 "상태 글자" 등).

    properties (TestParameter)
        Waveform = {"cw", "digital", "am", "fm", "noise"}
    end

    methods (TestClassSetup)
        function setup(tc)
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(fileparts(mfilename('fullpath')))));
        end
    end

    methods (Test)
        function connectionStates(tc)
            tc.verifyEqual(sgapp.statusText("idle"), "대기");
            tc.verifyEqual(sgapp.statusText("unconfigured"), "연결됨(설정 전)");
            tc.verifyEqual(sgapp.statusText("ready"), "연결됨");
            tc.verifyEqual(sgapp.statusText("streaming"), "전송 중");
            tc.verifyEqual(sgapp.statusText("", PortOpen=false), "포트 열기 실패");
            tc.verifyEqual(sgapp.statusText("streaming", Halted=true), "멈춤: 오류");
            tc.verifyError(@() sgapp.statusText("busy"), "SgApp:state");
        end

        function remoteCommandLine(tc)
            % SG 화면 연결 영역의 "원격 명령" 줄(sg-scpi 설계 3.1 "화면")
            tc.verifyEqual(sgapp.scpiText("off"), "꺼짐");
            tc.verifyEqual(sgapp.scpiText("noport"), "포트 열기 실패");
            tc.verifyEqual(sgapp.scpiText("idle", Address="127.0.0.1", Port=5025), "127.0.0.1:5025 대기");
            tc.verifyEqual(sgapp.scpiText("connected", Peer="127.0.0.1:52344", Commands=12, Errors=1), ...
                "연결됨(127.0.0.1:52344) · 명령 12 · 오류 1");
            tc.verifyEqual(sgapp.scpiText("connected", Peer="127.0.0.1:52344", Commands=1234567, Errors=0), ...
                "연결됨(127.0.0.1:52344) · 명령 1,234,567 · 오류 0");
            tc.verifyError(@() sgapp.scpiText("halted"), "SgApp:scpiState");
        end

        function rfOutput(tc)
            ok = struct("OutOfBand", false, "RateMismatch", false);
            tc.verifyEqual(sgapp.rfText(false), "꺼짐");
            tc.verifyEqual(sgapp.rfText(false, setfield(ok, "OutOfBand", true)), "꺼짐"); %#ok<SFLD>
            tc.verifyEqual(sgapp.rfText(true), "켜짐");
            tc.verifyEqual(sgapp.rfText(true, ok), "켜짐");
            tc.verifyEqual(sgapp.rfText(true, setfield(ok, "OutOfBand", true)), "켜짐(출력 0: 대역 밖)"); %#ok<SFLD>
            tc.verifyEqual(sgapp.rfText(true, setfield(ok, "RateMismatch", true)), "켜짐(출력 0: 심볼률 불일치)"); %#ok<SFLD>
        end

        function warningsBeforeStart(tc)
            [outOfBand, mismatch] = sgapp.warningText([]);
            tc.verifyEqual([outOfBand, mismatch], ["수신 설정 없음", "수신 설정 없음"]);
        end

        function warningsWhileStreaming(tc)
            % 설계 3.1 "상태 표시"의 보기 글과 같아야 한다.
            st = struct("OutOfBand", true, "OffsetHz", 1e6, "RateMismatch", true, "Sps", 10/3);
            [outOfBand, mismatch] = sgapp.warningText(st, 1e6);
            tc.verifyEqual(outOfBand, "수신 대역 밖: RF − 중심 = +1.000 MHz, 대역 ± 0.5 MHz");
            tc.verifyEqual(mismatch, "심볼률 불일치: 샘플률 / 심볼률 = 3.33(2 이상의 정수여야 함)");
            st = struct("OutOfBand", true, "OffsetHz", -125000, "RateMismatch", false, "Sps", NaN);
            outOfBand = sgapp.warningText(st, 250000);
            tc.verifyEqual(outOfBand, "수신 대역 밖: RF − 중심 = -0.125 MHz, 대역 ± 0.125 MHz");
            st = struct("OutOfBand", false, "OffsetHz", 1e5, "RateMismatch", false, "Sps", 10);
            [outOfBand, mismatch] = sgapp.warningText(st, 1e6);
            tc.verifyEqual([outOfBand, mismatch], ["", ""]);
        end

        function counts(tc)
            tc.verifyEqual(sgapp.formatCount(0), "0");
            tc.verifyEqual(sgapp.formatCount(999), "999");
            tc.verifyEqual(sgapp.formatCount(1000), "1,000");
            tc.verifyEqual(sgapp.formatCount(1000123), "1,000,123");
            tc.verifyEqual(sgapp.formatCount(-1234567.4), "-1,234,567");
            tc.verifyEqual(sgapp.formatCount(2^53), "9,007,199,254,740,992");
            tc.verifyEqual(sgapp.rateText(NaN), "-");
            tc.verifyEqual(sgapp.rateText(1000123), "1,000,123 S/s");
            tc.verifyEqual(sgapp.rateText(999999.6), "1,000,000 S/s");
        end

        function rateOverWindow(tc)
            t = 0:0.25:12;
            n = 1e6 * t;
            n(end) = n(end) + 2500;                         % 마지막 1초에 2500 샘플 더
            tc.verifyEqual(sgapp.windowRate(t, n, 1), 1e6 + 2500, "AbsTol", 1e-6);
            tc.verifyEqual(sgapp.windowRate(t, n, 10), 1e6 + 250, "AbsTol", 1e-6);
            tc.verifyTrue(isnan(sgapp.windowRate(t(1:4), n(1:4), 1)), "1초가 안 된 기록");
            tc.verifyTrue(isnan(sgapp.windowRate(5, 1e6, 1)));
            tc.verifyTrue(isnan(sgapp.windowRate([], [], 1)));
            tc.verifyError(@() sgapp.windowRate(t, n(1:end-1), 1), "SgApp:history");
        end

        function lagThreshold(tc)
            % 설계 3.3: 0.19 s는 없음, 0.21 s는 있음.
            s0 = sgapp.lagIndicator();
            [~, text] = sgapp.lagIndicator(s0, 0.19, 0);
            tc.verifyEqual(text, "");
            [~, text] = sgapp.lagIndicator(s0, 0.21, 0);
            tc.verifyEqual(text, "밀림 0.2 s");
            [~, text] = sgapp.lagIndicator(s0, 5.26, 0);
            tc.verifyEqual(text, "밀림 5.3 s");
        end

        function lagClearsAfterOneSecondBelow(tc)
            % 0.1 s 아래가 1초 이어지면 지운다. 그 사이 값(0.1–0.2 s)은 표시를 그대로 두고 1초를 다시 센다.
            s = sgapp.lagIndicator();
            s = sgapp.lagIndicator(s, 0.5, 0);
            [s, text] = sgapp.lagIndicator(s, 0.09, 10);
            tc.verifyEqual(text, "밀림 0.1 s");
            [s, text] = sgapp.lagIndicator(s, 0.09, 10.99);
            tc.verifyEqual(text, "밀림 0.1 s", "1초가 안 됨");
            [s, text] = sgapp.lagIndicator(s, 0.16, 11.2);
            tc.verifyEqual(text, "밀림 0.2 s", "사이 값은 표시를 그대로 둠");
            [s, text] = sgapp.lagIndicator(s, 0.09, 11.5);
            tc.verifyEqual(text, "밀림 0.1 s");
            [s, text] = sgapp.lagIndicator(s, 0.09, 12.49);
            tc.verifyEqual(text, "밀림 0.1 s", "사이 값 뒤로 1초를 다시 셈");
            [s, text, maxText] = sgapp.lagIndicator(s, 0.09, 12.5);
            tc.verifyEqual(text, "");
            tc.verifyEqual(maxText, "가장 크게 밀린 값 0.5 s");
            [~, text] = sgapp.lagIndicator(s, 0.15, 13);
            tc.verifyEqual(text, "", "지운 뒤에는 0.2 s를 넘어야 다시 보임");
        end

        function lagStaysWhileHigh(tc)
            s = sgapp.lagIndicator();
            for now = 0:0.25:5
                [s, text] = sgapp.lagIndicator(s, 0.26, now);
                tc.verifyEqual(text, "밀림 0.3 s");
            end
            [~, ~, maxText] = sgapp.lagIndicator(s, 0, 5.25);
            tc.verifyEqual(maxText, "가장 크게 밀린 값 0.3 s");
        end

        function clippingHoldsOneSecond(tc)
            s = sgapp.clipIndicator();
            [s, text] = sgapp.clipIndicator(s, 0, 1);
            tc.verifyEqual(text, "");
            [s, text] = sgapp.clipIndicator(s, 7, 2);
            tc.verifyEqual(text, "클리핑");
            [s, text] = sgapp.clipIndicator(s, 7, 2.99);
            tc.verifyEqual(text, "클리핑", "마지막으로 자른 뒤 1초 안");
            [s, text] = sgapp.clipIndicator(s, 7, 3.01);
            tc.verifyEqual(text, "", "1초가 지나 지움");
            [s, text] = sgapp.clipIndicator(s, 9, 5);
            tc.verifyEqual(text, "클리핑", "다시 잘림");
            [~, text] = sgapp.clipIndicator(s, 9, 6.01);
            tc.verifyEqual(text, "");
            [~, text] = sgapp.clipIndicator(sgapp.clipIndicator(), 0, 100);
            tc.verifyEqual(text, "", "새 스트림(누적 0)");
        end

        function receiverConfig(tc)
            none = sgapp.configText([]);
            for name = ["Center", "Rate", "Channels", "Bandwidth", "Gain", "Packet"]
                tc.verifyEqual(none.(name), "없음");
            end
            cfg = struct("fcHz", 915100000, "fsHz", 1000000, "bwHz", 1000000, "chMask", 3, ...
                "gainMode", 0, "gainDb", -5, "pktSamples", 4096);
            t = sgapp.configText(cfg);
            tc.verifyEqual(t.Center, "915.100000 MHz");
            tc.verifyEqual(t.Rate, "1,000,000 S/s");
            tc.verifyEqual(t.Channels, "RX1, RX2");
            tc.verifyEqual(t.Bandwidth, "1.000 MHz");
            tc.verifyEqual(t.Gain, "manual -5 dB");
            tc.verifyEqual(t.Packet, "4,096");
            cfg.chMask = 1;
            cfg.gainMode = 1;
            t = sgapp.configText(cfg);
            tc.verifyEqual([t.Channels, t.Gain], ["RX1", "slow_attack"]);
            cfg.chMask = 2;
            cfg.gainMode = 2;
            t = sgapp.configText(cfg);
            tc.verifyEqual([t.Channels, t.Gain], ["RX2", "fast_attack"]);
        end

        function notesKeepTwentyLines(tc)
            notes = strings(0, 1);
            when = datetime(2026, 12, 4, 19, 0, 0);
            for k = 1:25
                notes = sgapp.addNote(notes, sprintf("알림 %d", k), when + seconds(k));
            end
            tc.verifyEqual(numel(notes), 20);
            tc.verifyEqual(notes(1), "19:00:06 알림 6");
            tc.verifyEqual(notes(end), "19:00:25 알림 25");
            notes = sgapp.addNote(strings(0, 1), "첫 줄" + newline + "  둘째 줄", when);
            tc.verifyEqual(notes, "19:00:00 첫 줄 둘째 줄", "여러 줄은 한 줄로");
        end

        function megahertzField(tc)
            % RF 주파수 칸: MHz 글자를 2진 소수 오차 없이 Hz로 바꾼다.
            cases = {"915.1", 915100000; "915", 915000000; " 433.92 ", 433920000; "70", 70000000; ...
                "6000", 6000000000; "6000.000001", 6000000001; "69.999999", 69999999; "+1.5", 1500000; ...
                "-1.5", -1500000; ".5", 500000; "5.", 5000000; "915.1000000", 915100000; "0070", 70000000};
            for k = 1:size(cases, 1)
                tc.verifyEqual(sgapp.mhzToHz(cases{k, 1}), cases{k, 2}, "넣은 글자: " + cases{k, 1});
            end
            hz = sgapp.mhzToHz("915.0000005");
            tc.verifyNotEqual(hz, round(hz), "1 Hz 아래 자리는 정수가 아닌 값으로 남김(SgSettings가 거절)");
            for text = ["abc", "", " ", ".", "-", "915,1", "1e3", "915.1.2", "915 MHz"]
                tc.verifyTrue(isnan(sgapp.mhzToHz(text)), "십진수 글자가 아님: """ + text + """");
            end
        end

        function megahertzRoundTrip(tc)
            % 정수 Hz -> 칸의 글자 -> Hz가 정확히 같다(무작위 2000개와 경계).
            stream = RandStream("mt19937ar", "Seed", 3);
            hz = [70e6, 6e9, 915100000, 70000001, 5999999999, randi(stream, [70e6, 6e9], 1, 2000)];
            for k = 1:numel(hz)
                text = sgapp.hzToMhzText(hz(k));
                if sgapp.mhzToHz(text) ~= hz(k)
                    tc.verifyFail(sprintf("%d Hz -> ""%s"" -> %.1f Hz", hz(k), text, sgapp.mhzToHz(text)));
                    return
                end
            end
        end

        function megahertzText(tc)
            tc.verifyEqual(sgapp.hzToMhzText(915100000), "915.1");
            tc.verifyEqual(sgapp.hzToMhzText(915000000), "915");
            tc.verifyEqual(sgapp.hzToMhzText(6e9), "6000");
            tc.verifyEqual(sgapp.hzToMhzText(70000001), "70.000001");
            tc.verifyEqual(sgapp.hzToMhzText(100e6), "100");
            tc.verifyEqual(sgapp.hzToMhzText(0), "0");
            tc.verifyError(@() sgapp.hzToMhzText(915000000.5), "MATLAB:validators:mustBeInteger");
        end

        function dimmedFields(tc, Waveform)
            % 신호 종류별로 쓰는 칸(설계 3.1 "화면 구성"). 잡음만이면 잡음 더하기와 SNR도 흐리게.
            on = sgapp.enabledFields(Waveform);
            expected = struct("RfOn", true, "Waveform", true, "RfHz", true, "LevelDbfs", true, ...
                "Modulation", Waveform == "digital", "SymbolRate", Waveform == "digital", ...
                "Rolloff", Waveform == "digital", "ModFreqHz", any(Waveform == ["am", "fm"]), ...
                "AmDepthPercent", Waveform == "am", "FmDeviationHz", Waveform == "fm", ...
                "NoiseOn", Waveform ~= "noise", "SnrDb", Waveform ~= "noise");
            tc.verifyEqual(on, expected);
            tc.verifyEqual(sort(string(fieldnames(on))), sort(string(fieldnames(SgSettings().snapshot()))), ...
                "SgSettings의 모든 설정에 대해 정함");
        end

        function unknownWaveform(tc)
            tc.verifyError(@() sgapp.enabledFields("pulse"), "MATLAB:validators:mustBeMember");
        end

        %% 전송 방식과 UDP 송신 (sg-udp 설계 3.3 X1–X3, FR-03)
        function transportWithoutConnection(tc)
            % X1: 연결 없음
            [path, sent, skipped] = sgapp.transportText("");
            tc.verifyEqual([path, sent, skipped], ["-", "-", ""]);
        end

        function transportTcp(tc)
            % X2: TCP(새 연결, TRANSPORT(TCP) 뒤). UDP 송신 줄은 "-"(수를 주어도 쓰지 않음)
            [path, sent, skipped] = sgapp.transportText("tcp");
            tc.verifyEqual([path, sent, skipped], ["TCP", "-", ""]);
            [path, sent, skipped] = sgapp.transportText("tcp", Datagrams=5, Skipped=360);
            tc.verifyEqual([path, sent, skipped], ["TCP", "-", ""]);
        end

        function transportUdpAndSkips(tc)
            % X3: UDP와 건너뜀(세 자리마다 쉼표), 모르는 전송 방식
            [path, sent, skipped] = sgapp.transportText("udp", Target="127.0.0.1:6000", Datagrams=1234, Skipped=0);
            tc.verifyEqual([path, sent, skipped], ["UDP → 127.0.0.1:6000", "데이터그램 1,234개", "건너뜀 0 샘플"]);
            [path, sent, skipped] = sgapp.transportText("udp", Target="192.168.55.1:51234", Datagrams=0, ...
                Skipped=1234567);
            tc.verifyEqual([path, sent, skipped], ["UDP → 192.168.55.1:51234", "데이터그램 0개", "건너뜀 1,234,567 샘플"]);
            tc.verifyError(@() sgapp.transportText("quic"), "SgApp:dataPath");
        end

        function windowFitsScreen(tc)
            % 창 위치(작업 261224-ui-review sg-window, FR-09). 화면 크기는 MATLAB 단위(배율이 반영된 화소)
            want = [100 60 900 900];
            tc.verifyEqual(sgapp.fitWindow(want, [1 1 1920 1080]), want, "큰 화면에서는 그대로");
            tc.verifyEqual(sgapp.fitWindow(want, [1 1 2560 1440]), want);
            tc.verifyEqual(sgapp.fitWindow(want, [1 1 1536 864]), [100 50 900 774], "1920x1080, 배율 125 %");
            tc.verifyEqual(sgapp.fitWindow(want, [1 1 1280 720]), [100 50 900 630], "1920x1080, 배율 150 %");
            tc.verifyEqual(sgapp.fitWindow(want, [1 1 800 600]), [10 50 780 510], "폭도 모자란 화면");
            tc.verifyEqual(sgapp.fitWindow([900 60 900 900], [1 1 1920 1080]), [900 60 900 900]);
            tc.verifyEqual(sgapp.fitWindow([1500 400 900 900], [1 1 1920 1080]), [1010 140 900 900], ...
                "오른쪽과 위로 넘치면 넘치지 않는 데까지 옮긴다");
            tc.verifyEqual(sgapp.fitWindow([-50 0 900 900], [1 1 1920 1080]), [10 50 900 900], "왼쪽과 아래의 여유");
            tc.verifyEqual(sgapp.fitWindow(want, [1 1 20 20]), [10 50 1 1], "아주 작은 화면에서도 크기는 1 이상");
            for screen = {[1 1 1536 864], [1 1 1280 720], [1 1 1366 768], [1 1 1920 1080], [1 1 3840 2160]}
                pos = sgapp.fitWindow(want, screen{1});
                tc.verifyLessThanOrEqual(pos(2) + pos(4) + 40, screen{1}(4), "제목 줄이 화면 안");
                tc.verifyGreaterThanOrEqual(pos(2), 50, "작업 표시줄 위");
                tc.verifyLessThanOrEqual(pos(1) + pos(3) + 10, screen{1}(3));
            end
        end
    end
end
