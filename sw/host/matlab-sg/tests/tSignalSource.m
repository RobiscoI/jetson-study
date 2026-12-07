classdef tSignalSource < matlab.unittest.TestCase
    % SignalSource 시험 (sg-signals 설계 3.3의 표). 입력은 모두 합성 신호, PC의 MATLAB에서 실행한다.
    % 측정값(전력, EVM, 최대 차이 등)은 log(3)으로 남긴다. 보려면 runtests("tests", LoggingLevel="Detailed").

    properties (Constant)
        Fc = 915000000
        Fs = 1000000
        FS = 32767
    end

    properties (TestParameter)
        modulation = {"bpsk", "qpsk", "8psk", "16qam", "64qam"}
        % sps, 롤오프
        shaping = struct('sps2_r010', {{2, 0.1}}, 'sps8_r035', {{8, 0.35}}, 'sps100_r100', {{100, 1.0}})
        waveform = {"cw", "bpsk", "qpsk", "8psk", "16qam", "64qam", "am", "fm", "noise", "qpsk+noise"}
        % 잡음이 없는 신호(skip 뒤의 값이 샘플 번호로 정해짐)
        deterministic = {"cw", "bpsk", "qpsk", "8psk", "16qam", "64qam", "am", "fm"}
    end

    methods (TestClassSetup)
        function setup(tc)
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(fileparts(mfilename('fullpath')))));
        end
    end

    methods (Test)
        function cwPositionAndLevel(tc)
            % FR-01: fc 915 MHz, fs 1 MS/s, RF 915.1 MHz, -10 dBFS
            [src, s] = tc.make("cw", RfHz = 915100000, LevelDbfs = -10);
            n = 2^16;
            iq = src.step(n);
            x = tSignalSource.toComplex(iq);
            [~, bin] = max(abs(fft(x)));
            tc.verifyEqual(bin - 1, round(100000 / tc.Fs * n));           % +100 kHz에 가장 가까운 칸
            tc.verifyEqual(tSignalSource.powerDbfs(x), -10, 'AbsTol', 0.05);
            % 같은 설정의 CwToneSource(B1)와 같은 값이다. 두 생성기가 같은 이상값을 따로 계산해 반올림하므로
            % 부동소수점 차이로 반올림이 갈리면 1 차이가 날 수 있다(허용 1)
            tone = CwToneSource(s.RfHz, s.LevelDbfs);
            tone.reset(tc.Fc, tc.Fs);
            gap = max(abs(double(iq(:)) - double(reshape(tone.step(n), [], 1))));
            tc.verifyLessThanOrEqual(gap, 1);
            tc.verifyTrue(src.Status.Active);
            tc.verifyEqual(src.Status.OffsetHz, 100000);
            tc.log(3, sprintf('CW: 피크 칸 %d, 전력 %.4f dBFS, CwToneSource와의 최대 차이 %d', ...
                bin - 1, tSignalSource.powerDbfs(x), gap));
        end

        function digitalRoundTrip(tc, modulation, shaping)
            % FR-02 (1), Q3: 기준 수신기로 되돌리면 같은 씨앗으로 뽑은 심볼과 모두 일치하고 EVM 1 % 이하.
            [sps, rolloff] = shaping{:};
            symbols = 2000;
            [src, ~] = tc.make("digital", Modulation = modulation, SymbolRate = tc.Fs / sps, ...
                Rolloff = rolloff, RfHz = tc.Fc, LevelDbfs = -20);
            x = tSignalSource.toComplex(src.step(symbols * sps));
            tc.verifyEqual(src.Status.ClippedTotal, 0);
            tc.verifyEqual(src.Status.Sps, sps);
            [z, k] = tSignalSource.matchedSamples(x, sps, rolloff, 0);
            points = sgsig.constellation(modulation);
            % 기준 심볼: 씨앗 1, randi 순서. 처음 10개는 심볼 -10..-1(미리 뽑아 둔 것)
            stream = RandStream("mt19937ar", "Seed", 1);
            want = randi(stream, numel(points), symbols + 10, 1);
            want = want(k + 11);
            keep = k >= 10 & k < symbols - 10;
            [evm, decided, g] = tSignalSource.evm(z(keep), points);
            tc.verifyEqual(decided, want(keep), '심볼이 다름');
            tc.verifyLessThanOrEqual(evm, 0.01);
            % 위상 기준(Q3): RF = fc이면 돌리지 않으므로 맞춘 이득의 위상이 0이어야 한다. EVM과 판정은 이득을
            % 맞춘 뒤의 값이라 판정 경계 안의 회전(예: BPSK ±90°, 8PSK ±22.5°)을 드러내지 못해 따로 본다.
            % 허용 1°: 이득 위상의 추정 흔들림은 약 EVM/√(2 × 심볼 수) rad(EVM 1 %, 약 2000심볼에서 0.01°)
            tc.verifyLessThan(abs(angle(g)), deg2rad(1), '위상 기준');
            tc.log(3, sprintf('%s, sps %d, 롤오프 %.2f: EVM %.3f %%, 이득 위상 %+.4f°', modulation, sps, ...
                rolloff, 100 * evm, rad2deg(angle(g))));
        end

        function constellationMatchesInterface(tc, modulation)
            % Q3 위상 기준: 성상점이 docs/interface.md에 적은 자리와 같다. 생성기와 시험이 함께 쓰는
            % sgsig.constellation을 여기서는 따로 적은 값과 비교한다. 가장 가까운 이웃끼리는 심볼 번호
            % (0부터)의 비트가 하나만 다르다(Gray 부호). 허용 1e-12는 부동소수점 계산 오차를 덮는 값.
            points = sgsig.constellation(modulation);
            switch modulation
                case "bpsk"
                    want = [1; -1];
                case "qpsk"
                    want = exp(1i * deg2rad([45; 135; 225; 315]));
                case "8psk"
                    want = exp(1i * deg2rad(45 * (0:7).'));
                case "16qam"
                    [re, im] = meshgrid([-3, -1, 1, 3]);
                    want = complex(re(:), im(:)) / sqrt(10);
                case "64qam"
                    [re, im] = meshgrid(-7:2:7);
                    want = complex(re(:), im(:)) / sqrt(42);
            end
            tc.verifySize(points, size(want));
            [distance, where] = min(abs(want - points.'), [], 2);   % 자리마다 가장 가까운 점
            tc.verifyLessThan(max(distance), 1e-12, '성상점의 자리');
            tc.verifyEqual(sort(where), (1:numel(want)).', '한 자리에 점 하나');
            tc.verifyEqual(mean(abs(points).^2), 1, 'AbsTol', 1e-12);
            d = abs(points - points.');
            nearest = min(d(d > 1e-9));
            [a, b] = find(triu(abs(d - nearest) < 1e-9));
            flips = arrayfun(@(u, v) nnz(dec2bin(bitxor(u - 1, v - 1)) == '1'), a, b);
            tc.verifyEqual(flips, ones(size(flips)), 'Gray 부호');
            tc.log(3, sprintf('%s: 자리 최대 오차 %.1e, 가장 가까운 이웃 %d쌍 모두 1비트 차이', ...
                modulation, max(distance), numel(a)));
        end

        function symbolGridKeptAfterRateChange(tc)
            % Q3: 도중에 심볼률을 바꾸면(sps 8 -> 5) 새 심볼은 n mod 5 = 0에 놓인다.
            [src, s] = tc.make("digital", Modulation = "qpsk", SymbolRate = 125000, Rolloff = 0.35, ...
                RfHz = tc.Fc, LevelDbfs = -20);
            a = src.step(10003);
            s.SymbolRate = 200000;
            b = src.step(20000);
            tc.verifyEqual(src.Status.Sps, 5);
            x = tSignalSource.toComplex([a; b]);
            points = sgsig.constellation("qpsk");
            k0 = ceil(10003 / 5);                                     % 새 심볼열의 첫 번호
            for shift = [0, 2]
                [z, k] = tSignalSource.matchedSamples(x, 5, 0.35, shift);
                keep = k >= k0 + 10 & k < floor(30003 / 5) - 10;
                evms(shift + 1) = tSignalSource.evm(z(keep), points); %#ok<AGROW>
            end
            tc.verifyLessThanOrEqual(evms(1), 0.01);                  % 약속한 시점
            % 2샘플(0.4심볼) 어긋나게 고르면 이웃 심볼 간섭으로 EVM이 크게 는다. 10 %는 통과 기준의 10배로,
            % 시점을 잘못 잡은 것과 확실히 구별되는 값
            tc.verifyGreaterThan(evms(3), 0.1);
            tc.log(3, sprintf('sps 8 -> 5: 약속한 시점 EVM %.3f %%, 2샘플 어긋난 시점 EVM %.1f %%', ...
                100 * evms(1), 100 * evms(3)));
        end

        function amDepth(tc)
            % FR-03: 포락선에서 구한 변조도가 설정의 +-1 %, 측파대가 반송파 +-fm에 있다.
            for depth = [30, 50, 100]
                [src, ~] = tc.make("am", AmDepthPercent = depth, ModFreqHz = 1000, RfHz = tc.Fc + 100000, ...
                    LevelDbfs = -10);
                x = tSignalSource.toComplex(src.step(tc.Fs));            % 1초, 1 Hz 칸
                envelope = abs(x);
                got = (max(envelope) - min(envelope)) / (max(envelope) + min(envelope));
                tc.verifyEqual(got, depth / 100, 'RelTol', 0.01, sprintf('변조도 %d %%', depth));
                % 평균 전력 기준(A-04). 1초는 변조 주기의 정수배라 평균 전력은 int16 반올림만큼만 벗어난다.
                % 허용 오차는 CW와 같은 근거로 ± 0.05 dB
                p = tSignalSource.powerDbfs(x);
                tc.verifyEqual(p, -10, 'AbsTol', 0.05);
                [~, order] = sort(abs(fft(x)), 'descend');
                tc.verifyEqual(sort(order(1:3).' - 1), [99000, 100000, 101000]);
                tc.log(3, sprintf('AM %d %%: 변조도 %.3f %%, 전력 %.4f dBFS', depth, 100 * got, p));
            end
        end

        function fmDeviation(tc)
            % FR-03: 순시 주파수의 최대 편이가 설정의 +-1 %, 반송파 +-fm에 베셀 함수 크기의 측파대.
            [src, ~] = tc.make("fm", FmDeviationHz = 5000, ModFreqHz = 1000, RfHz = tc.Fc + 100000, ...
                LevelDbfs = -10);
            x = tSignalSource.toComplex(src.step(tc.Fs));
            inst = diff(unwrap(angle(x))) * tc.Fs / (2 * pi) - 100000;
            deviation = max(abs(inst));
            tc.verifyEqual(deviation, 5000, 'RelTol', 0.01);
            spectrum = abs(fft(x)) / tc.Fs / (tc.FS * 10^(-10 / 20));
            beta = 5;
            % 칸 크기 = |J_k(beta)|. 허용 오차 0.005는 int16 반올림과 FFT 크기를 넉넉히 덮는 값(1초는 변조
            % 주기의 정수배라 선이 한 칸에 모인다). 편이가 1 % 틀리면 |J0|이 약 0.016 바뀌어 잡힌다
            tc.verifyEqual(spectrum(100000 + 1), abs(besselj(0, beta)), 'AbsTol', 0.005);
            tc.verifyEqual(spectrum(101000 + 1), abs(besselj(1, beta)), 'AbsTol', 0.005);
            tc.verifyEqual(spectrum(99000 + 1), abs(besselj(1, beta)), 'AbsTol', 0.005);
            tc.log(3, sprintf('FM: 최대 편이 %.2f Hz, 반송파 %.5f (|J0| %.5f), +fm %.5f, -fm %.5f (|J1| %.5f)', ...
                deviation, spectrum(100000 + 1), abs(besselj(0, beta)), spectrum(101000 + 1), ...
                spectrum(99000 + 1), abs(besselj(1, beta))));
        end

        function noiseAndSnr(tc)
            % FR-04: CW + SNR 20 dB, 잡음만 -20 dBFS, 신호 + 잡음의 전체 전력.
            n = 2^20;
            [src, ~] = tc.make("cw", NoiseOn = true, SnrDb = 20, RfHz = tc.Fc + 100000, LevelDbfs = -10);
            x = tSignalSource.toComplex(src.step(n));
            e = exp(1i * 2 * pi * 100000 * (0:n-1).' / tc.Fs);
            c = mean(x .* conj(e));
            snr = 10 * log10(abs(c)^2 / mean(abs(x - c * e).^2));
            tc.verifyEqual(snr, 20, 'AbsTol', 0.5);
            tc.verifyEqual(20 * log10(abs(c) / tc.FS), -10, 'AbsTol', 0.05);   % 크기는 신호 기준(Q2)
            tc.log(3, sprintf('CW + SNR 20 dB: SNR %.3f dB, 신호 크기 %.4f dBFS', snr, 20 * log10(abs(c) / tc.FS)));

            [src, ~] = tc.make("noise", LevelDbfs = -20);
            iq = double(src.step(n));
            sigma = tc.FS * 10^(-20 / 20) / sqrt(2);
            tc.verifyEqual(std(iq), [sigma sigma], 'RelTol', 0.05);
            % 평균 0. 4 표준오차는 올바른 생성기라도 성분마다 약 6e-5의 확률로 넘는 값(씨앗은 고정)
            tc.verifyLessThan(abs(mean(iq)), 4 * sigma / sqrt(n));
            tc.log(3, sprintf('잡음만 -20 dBFS: 표준편차 I %.1f, Q %.1f (기준 %.1f), 평균 I %+.2f, Q %+.2f (표준오차 %.2f)', ...
                std(iq(:, 1)), std(iq(:, 2)), sigma, mean(iq(:, 1)), mean(iq(:, 2)), sigma / sqrt(n)));

            % 신호 + 잡음의 전체 전력 = 크기 + 10*log10(1 + 10^(-SNR/10)). -20 dBFS라 클리핑이 없다.
            % CW는 +-0.05 dB(잡음 전력 추정의 흔들림 약 0.1 %), 변조 신호는 +-0.1 dB(FR-06과 같은 근거)
            cases = {"cw", 0, 0.05; "digital", 0, 0.1; "digital", 10, 0.1};
            for i = 1:size(cases, 1)
                [kind, snrDb, tol] = cases{i, :};
                [src, ~] = tc.make(kind, NoiseOn = true, SnrDb = snrDb, LevelDbfs = -20);
                x = tSignalSource.toComplex(src.step(n));
                tc.verifyEqual(src.Status.ClippedTotal, 0);
                want = -20 + 10 * log10(1 + 10^(-snrDb / 10));
                tc.verifyEqual(tSignalSource.powerDbfs(x), want, 'AbsTol', tol, sprintf('%s, SNR %g dB', kind, snrDb));
                tc.log(3, sprintf('%s + 잡음 SNR %g dB, -20 dBFS: 전체 전력 %.4f dBFS (기준 %.4f)', ...
                    kind, snrDb, tSignalSource.powerDbfs(x), want));
            end
        end

        function blocksJoinWithoutGap(tc, waveform)
            % FR-05: 블록을 나눠 만든 결과와 한 번에 만든 결과의 차이 1 이하. 큰 샘플 번호에서도.
            sizes = [1, 7, 4096, 99991];
            total = 120000;
            sizes(end + 1) = total - sum(sizes);
            for first = [0, 2^32 - 5000]
                src = tc.makeWaveform(waveform, first);
                whole = src.step(total);
                src = tc.makeWaveform(waveform, first);
                parts = zeros(0, 2, 'int16');
                for m = sizes
                    parts = [parts; src.step(m)]; %#ok<AGROW>
                end
                gap = max(abs(double(whole(:)) - double(parts(:))));
                tc.verifyLessThanOrEqual(gap, 1, sprintf('%s, 시작 %d', waveform, first));
                tc.verifyGreaterThan(max(abs(double(whole(:)))), 0);
                tc.log(3, sprintf('%s, 시작 %d: 최대 차이 %d', waveform, first, gap));
            end
        end

        function cwAtLargeSampleIndex(tc)
            % FR-05: 샘플 번호가 2^32를 넘어도 위상이 맞다. 기준은 64비트 정수 연산으로 따로 계산한다.
            first = 2^40 + 12345;
            [src, ~] = tc.make("cw", RfHz = tc.Fc - 123457, LevelDbfs = -6, First = first);
            got = src.step(200);
            index = int64(first) + int64(0:199).';
            turns = double(mod(int64(-123457) * index, int64(tc.Fs))) / tc.Fs;
            want = round(tc.FS * 10^(-6 / 20) * [cos(2 * pi * turns), sin(2 * pi * turns)]);
            % 허용 1: 같은 이상값을 따로 계산해 반올림하므로 반올림이 갈릴 수 있다(cwPositionAndLevel과 같은 근거).
            % 위상이 틀리면 차이는 수백 이상이다
            gap = max(abs(double(got(:)) - want(:)));
            tc.verifyLessThanOrEqual(gap, 1);
            tc.log(3, sprintf('CW, 샘플 번호 2^40 + 12345부터: 최대 차이 %d', gap));
        end

        function levelAndClipping(tc)
            % FR-06: 크기를 따라가고, 0 dBFS 16QAM은 클리핑을 세며 +-32767을 넘지 않는다.
            for level = [-30, -10, -3]
                [src, ~] = tc.make("cw", LevelDbfs = level, RfHz = tc.Fc + 100000);
                x = tSignalSource.toComplex(src.step(100000));
                tc.verifyEqual(tSignalSource.powerDbfs(x), level, 'AbsTol', 0.05);
                tc.log(3, sprintf('CW %d dBFS: 전력 %.4f dBFS', level, tSignalSource.powerDbfs(x)));
            end
            % 16QAM(롤오프 0.35)을 RF = fc + 100 kHz로 돌리면 I, Q 한쪽의 최댓값이 평균 전력의 제곱근의 약 2배라
            % (아래 log, 10^5심볼에서 1.976) 약 -6 dBFS 위에서는 클리핑으로 평균 전력이 줄어든다. 클리핑 없이
            % 따라가는지 보려고 -30, -20, -12 dBFS를 쓴다
            for level = [-30, -20, -12]
                [src, ~] = tc.make("digital", Modulation = "16qam", SymbolRate = 125000, Rolloff = 0.35, ...
                    LevelDbfs = level);
                x = tSignalSource.toComplex(src.step(8e5));           % 10^5 심볼
                tc.verifyEqual(tSignalSource.powerDbfs(x), level, 'AbsTol', 0.1);
                tc.verifyEqual(src.Status.ClippedTotal, 0);
                tc.log(3, sprintf('16QAM %d dBFS: 전력 %.4f dBFS, 클리핑 %d, I·Q 최댓값 / 평균 전력의 제곱근 %.3f', ...
                    level, tSignalSource.powerDbfs(x), src.Status.ClippedTotal, ...
                    max(abs([real(x); imag(x)])) / sqrt(mean(abs(x).^2))));
            end
            [src, ~] = tc.make("cw", LevelDbfs = 0, RfHz = tc.Fc + 123457);
            iq = src.step(100000);
            tc.verifyEqual(max(abs(double(iq(:)))), tc.FS);
            tc.verifyEqual(src.Status.ClippedLast, 0);

            [src, ~] = tc.make("digital", Modulation = "16qam", SymbolRate = 125000, Rolloff = 0.35, LevelDbfs = 0);
            iq = src.step(100000);
            tc.log(3, sprintf('16QAM 0 dBFS: 10만 샘플 중 클리핑 %d', src.Status.ClippedLast));
            tc.verifyGreaterThan(src.Status.ClippedLast, 0);
            tc.verifyEqual(src.Status.ClippedTotal, src.Status.ClippedLast);
            tc.verifyLessThan(src.Status.LastClipSample, 100000);
            tc.verifyLessThanOrEqual(max(double(iq(:))), tc.FS);
            tc.verifyGreaterThanOrEqual(min(double(iq(:))), -tc.FS);   % -32768은 쓰지 않는다
            before = src.Status.ClippedTotal;
            src.step(100000);                                         % 누적된다
            tc.verifyGreaterThan(src.Status.ClippedLast, 0);
            tc.verifyEqual(src.Status.ClippedTotal, before + src.Status.ClippedLast);
            src.reset(tc.Fc, tc.Fs);
            tc.verifyEqual(src.Status.ClippedTotal, 0);
        end

        function outOfBand(tc)
            % FR-13, A-21: 대역 밖이면 0. 경계 -fs/2는 안, +fs/2는 밖.
            [src, s] = tc.make("cw", RfHz = 915100000);
            s.RfHz = 916000000;
            tc.verifyEqual(src.step(1000), zeros(1000, 2, 'int16'));
            tc.verifyTrue(src.Status.OutOfBand);
            tc.verifyFalse(src.Status.Active);
            s.RfHz = tc.Fc - tc.Fs / 2;
            tc.verifyGreaterThan(max(abs(double(src.step(100))), [], 'all'), 0);
            tc.verifyFalse(src.Status.OutOfBand);
            s.RfHz = tc.Fc + tc.Fs / 2;
            tc.verifyEqual(src.step(100), zeros(100, 2, 'int16'));
            tc.verifyTrue(src.Status.OutOfBand);
            s.RfHz = 915100000;
            tc.verifyGreaterThan(max(abs(double(src.step(100))), [], 'all'), 0);
            % 잡음만 내보낼 때도 같은 규칙
            s.Waveform = "noise";
            s.RfHz = 916000000;
            tc.verifyEqual(src.step(100), zeros(100, 2, 'int16'));
            s.RfHz = 915100000;
            tc.verifyGreaterThan(max(abs(double(src.step(100))), [], 'all'), 0);
        end

        function rfOffKeepsSignalRunning(tc)
            % A-01: 켬 -> 끔 -> 켬의 출력이 계속 켠 출력과 같고 끈 구간만 0. 상태가 있는 신호(QPSK + 잡음)로 확인.
            for name = ["qpsk+noise", "cw"]
                src = tc.makeWaveform(name, 0);
                reference = src.step(3000);
                src = tc.makeWaveform(name, 0);
                s = src.Settings;
                first = src.step(1000);
                s.RfOn = false;
                tc.verifyEqual(src.step(1000), zeros(1000, 2, 'int16'));
                tc.verifyFalse(src.Status.Active);
                tc.verifyEqual(src.Status.NextSample, 2000);
                s.RfOn = true;
                last = src.step(1000);
                tc.verifyEqual([first; last], reference([1:1000, 2001:3000], :), name);
            end
        end

        function symbolRateMismatch(tc)
            % A-03: fs / 심볼률이 2 이상의 정수가 아니면 0.
            [src, s] = tc.make("digital", SymbolRate = 300000);
            tc.verifyEqual(src.step(500), zeros(500, 2, 'int16'));
            tc.verifyTrue(src.Status.RateMismatch);
            s.SymbolRate = 1000000;                                       % sps 1
            tc.verifyEqual(src.step(500), zeros(500, 2, 'int16'));
            tc.verifyTrue(src.Status.RateMismatch);
            s.SymbolRate = 250000;
            tc.verifyGreaterThan(max(abs(double(src.step(500))), [], 'all'), 0);
            tc.verifyFalse(src.Status.RateMismatch);
            tc.verifyEqual(src.Status.Sps, 4);
        end

        function skipMatchesContinuous(tc, deterministic)
            % 작업 261205 sg-udp 구현 질문 Q3 A: skip(n) 뒤의 출력이 그 n개도 만들었을 때의 같은 번호의 출력과 같다(차이 1
            % 이하, blocksJoinWithoutGap과 같은 기준). 위치·AM·FM은 샘플 번호로, 디지털 변조(sps 8)는 심볼 시점과 데이터가
            % 같아야 한다. 잡음은 건너뛰지 않으므로 잡음 없는 신호만 본다. 각 줄은 [만든 수, 건너뛴 수, 그 뒤 만든 수]:
            % 처음 만들기 전에 건너뜀, 심볼 하나보다 짧게, RRC 길이(160샘플)보다 길게, 0. 건너뛴 수는 톤 주기(10샘플)와
            % 심볼 길이(8샘플)의 배수가 아니다(배수면 번호를 옮기지 않아도 같은 값이 나올 수 있음).
            plans = [0, 1237, 1000; 1000, 3, 1000; 1000, 5003, 1000; 777, 0, 500];
            for p = plans.'
                src = tc.makeWaveform(deterministic, 0);
                head = src.step(p(1));
                src.skip(p(2));
                tail = src.step(p(3));
                ref = tc.makeWaveform(deterministic, 0);
                whole = ref.step(sum(p));
                label = sprintf('%s, 만든 %d, 건너뜀 %d', deterministic, p(1), p(2));
                tc.verifyEqual(src.NextSample, sum(p), label);
                tc.verifyLessThanOrEqual(tSignalSource.gap(head, whole(1:p(1), :)), 1, label);
                tc.verifyLessThanOrEqual(tSignalSource.gap(tail, whole(p(1) + p(2) + 1:end, :)), 1, label);
                tc.verifyGreaterThan(max(abs(double(tail(:)))), 0, label);
            end
        end

        function skipManySymbols(tc)
            % 건너뛴 심볼이 2^20개를 넘으면 DigitalModulator.skip이 난수를 나눠 뽑는다. 그래도 그 뒤 데이터가 건너뛰지
            % 않았을 때와 같다(QPSK, sps 2, 약 105만 심볼).
            n = [500, 2^21 + 1235, 2000];
            src = tc.make("digital", SymbolRate = 500000);
            head = src.step(n(1));
            src.skip(n(2));
            tail = src.step(n(3));
            ref = tc.make("digital", SymbolRate = 500000);
            whole = ref.step(sum(n));
            tc.verifyLessThanOrEqual(tSignalSource.gap(head, whole(1:n(1), :)), 1);
            tc.verifyLessThanOrEqual(tSignalSource.gap(tail, whole(n(1) + n(2) + 1:end, :)), 1);
        end

        function startRepeatsSameData(tc)
            % A-15: reset(START)마다 같은 씨앗으로 같은 출력. 씨앗이 다르면 다르다.
            src = tc.makeWaveform("qpsk+noise", 0);
            one = src.step(5000);
            src.reset(tc.Fc, tc.Fs);
            tc.verifyEqual(src.step(5000), one);
            s = src.Settings;
            other = SignalSource(s, Seed = 7);
            other.reset(tc.Fc, tc.Fs);
            tc.verifyNotEqual(other.step(5000), one);
        end
    end

    methods (Access = private)
        function [src, s] = make(tc, waveform, options)
            arguments
                tc
                waveform (1,1) string
                options.First (1,1) double = 0
                options.RfHz = tc.Fc + 100000
                options.LevelDbfs = -10
                options.Modulation = "qpsk"
                options.SymbolRate = 125000
                options.Rolloff = 0.35
                options.ModFreqHz = 1000
                options.AmDepthPercent = 50
                options.FmDeviationHz = 5000
                options.NoiseOn = false
                options.SnrDb = 20
            end
            s = SgSettings();
            s.Waveform = waveform;
            names = fieldnames(options);
            for i = 1:numel(names)
                if names{i} ~= "First"
                    s.(names{i}) = options.(names{i});
                end
            end
            s.RfOn = true;
            src = SignalSource(s);
            src.reset(tc.Fc, tc.Fs, options.First);
        end

        function src = makeWaveform(tc, name, first)
            % 블록 연속성 시험용: 이름으로 신호를 만든다.
            switch name
                case {"cw", "am", "fm", "noise"}
                    src = tc.make(name, First = first);
                case "qpsk+noise"
                    src = tc.make("digital", First = first, NoiseOn = true, SnrDb = 15);
                otherwise
                    src = tc.make("digital", First = first, Modulation = name, SymbolRate = 125000);
            end
        end
    end

    methods (Static, Access = private)
        function g = gap(a, b)
            % 두 int16 I/Q 블록의 가장 큰 차이(크기가 다르면 오류). 비어 있으면 0.
            assert(isequal(size(a), size(b)), "tSignalSource:size", "크기가 다름");
            g = max([0; abs(double(a(:)) - double(b(:)))]);
        end

        function x = toComplex(iq)
            x = complex(double(iq(:, 1)), double(iq(:, 2)));
        end

        function p = powerDbfs(x)
            p = 10 * log10(mean(abs(x).^2) / 32767^2);
        end

        function [z, k] = matchedSamples(x, sps, rolloff, shift)
            % 기준 수신기: 에너지 1인 RRC 정합 필터(길이 20심볼)를 지연 보상해 통과시키고
            % 샘플 번호 n = k*sps + shift의 값을 고른다. 생성기와 따로, conv로 계산한다.
            h = rcosdesign(rolloff, 20, sps, "sqrt");
            half = 10 * sps;
            y = conv(x, h(:));
            n = (shift:sps:numel(x) - 1).';
            z = y(n + half + 1);
            k = (n - shift) / sps;
        end

        function [e, decided, g] = evm(z, points)
            % 평균 전력으로 크기를 맞춰 가장 가까운 성상점으로 판정하고, 판정한 점으로 이득(복소)을
            % 최소제곱으로 다시 맞춘 뒤 다시 판정한다. RMS EVM은 성상점의 평균 전력 기준이다.
            % g는 마지막에 맞춘 복소 이득(위상 기준을 볼 때 씀).
            g = sqrt(mean(abs(z).^2) / mean(abs(points).^2));
            for pass = 1:2 %#ok<NASGU>
                [~, decided] = min(abs(z / g - points.'), [], 2);
                ref = points(decided);
                g = (ref' * z) / (ref' * ref);
            end
            e = sqrt(mean(abs(z / g - ref).^2) / mean(abs(points).^2));
        end
    end
end
