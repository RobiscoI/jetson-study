classdef tCwToneSource < matlab.unittest.TestCase
    % CwToneSource 시험: 블록 사이의 연속성, 큰 샘플 번호, 대역 밖, 크기.

    properties (Constant)
        Fc = 915000000
        Fs = 1000000
    end

    methods (TestClassSetup)
        function setup(tc)
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fileparts(fileparts(mfilename('fullpath')))));
        end
    end

    methods (Test)
        function blocksJoinWithoutGap(tc)
            % 크기가 서로 다른 블록으로 나눠 만든 결과가 한 번에 만든 결과와 같다(FR-05: 차이 1 이하).
            for offset = [100000, -250000, 1, 499999, -500000, 123457]
                src = CwToneSource(tc.Fc + offset, -10);
                src.reset(tc.Fc, tc.Fs);
                whole = src.step(10000);
                src.reset(tc.Fc, tc.Fs);
                parts = [src.step(1); src.step(4095); src.step(0); src.step(4096); src.step(1808)];
                tc.verifySize(parts, [10000 2]);
                tc.verifyLessThanOrEqual(max(abs(double(whole(:)) - double(parts(:)))), 1);
                tc.verifyEqual(parts, whole);
                tc.verifyEqual(src.NextSample, 10000);
            end
        end

        function skipMatchesContinuous(tc)
            % skip(n) 뒤의 출력은 그 n개도 만들었을 때와 같다(위상은 샘플 번호로 계산). 가상 보드의 UDP 모드 건너뜀,
            % 작업 261205 sg-udp 구현 질문 Q3 A.
            for offset = [100000, 123457]
                src = CwToneSource(tc.Fc + offset, -10);
                src.reset(tc.Fc, tc.Fs);
                whole = src.step(10000);
                src.reset(tc.Fc, tc.Fs);
                head = src.step(1000);
                src.skip(7777);
                tail = src.step(1223);
                tc.verifyEqual(src.NextSample, 10000);
                tc.verifyEqual([head; tail], whole([1:1000, 8778:10000], :), sprintf('offset %d', offset));
            end
        end

        function largeSampleIndex(tc)
            % 샘플 번호가 2^32를 넘어도 맞다. 기준은 64비트 정수 연산으로 따로 계산한다.
            level = -6;
            for offset = [100000, -250000, 123457]
                for first = [2^32 - 100, 2^40 + 12345]
                    src = CwToneSource(tc.Fc + offset, level);
                    src.reset(tc.Fc, tc.Fs, first);
                    got = src.step(200);
                    index = int64(first) + int64(0:199).';
                    turns = double(mod(int64(offset) * index, int64(tc.Fs))) / tc.Fs;
                    amplitude = 32767 * 10^(level / 20);
                    want = int16(round(amplitude * [cos(2 * pi * turns), sin(2 * pi * turns)]));
                    tc.verifyLessThanOrEqual(max(abs(double(got(:)) - double(want(:)))), 1, ...
                        sprintf('offset %d, first %g', offset, first));
                end
            end
        end

        function toneFrequencyAndLevel(tc)
            src = CwToneSource(tc.Fc + 100000, -10);
            src.reset(tc.Fc, tc.Fs);
            x = double(src.step(1000)) * [1; 1i];
            spectrum = abs(fft(x)) / 1000;
            [peak, bin] = max(spectrum);
            tc.verifyEqual(bin - 1, 100);                                   % +100 kHz
            tc.verifyEqual(20 * log10(peak / 32767), -10, 'AbsTol', 0.01);
            tc.verifyEqual(10 * log10(mean(abs(x).^2) / 32767^2), -10, 'AbsTol', 0.01);

            src = CwToneSource(tc.Fc - 250000, -20);
            src.reset(tc.Fc, tc.Fs);
            x = double(src.step(1000)) * [1; 1i];
            [~, bin] = max(abs(fft(x)));
            tc.verifyEqual(bin - 1, 750);                                   % -250 kHz
        end

        function fullScaleDoesNotOverflow(tc)
            src = CwToneSource(tc.Fc + 123457, 0);
            src.reset(tc.Fc, tc.Fs);
            iq = src.step(100000);
            tc.verifyEqual(max(abs(double(iq(:)))), 32767);
            tc.verifyEqual(iq(1, :), int16([32767 0]));
        end

        function outOfBandIsSilent(tc)
            src = CwToneSource(tc.Fc, -10);
            for offset = [tc.Fs / 2, tc.Fs / 2 + 1000, -tc.Fs / 2 - 1, 10 * tc.Fs]
                src.RfHz = tc.Fc + offset;
                src.reset(tc.Fc, tc.Fs);
                tc.verifyFalse(src.inBand());
                tc.verifyEqual(src.step(64), zeros(64, 2, 'int16'), sprintf('offset %d', offset));
            end
            for offset = [-tc.Fs / 2, tc.Fs / 2 - 1, 0]
                src.RfHz = tc.Fc + offset;
                src.reset(tc.Fc, tc.Fs);
                tc.verifyTrue(src.inBand());
                tc.verifyGreaterThan(max(abs(double(src.step(64))), [], 'all'), 0);
            end
        end

        function rfOffSendsZerosAndKeepsCounting(tc)
            src = CwToneSource(tc.Fc + 100000, -10);
            src.reset(tc.Fc, tc.Fs);
            reference = src.step(300);
            src.reset(tc.Fc, tc.Fs);
            first = src.step(100);
            src.RfOn = false;
            tc.verifyEqual(src.step(100), zeros(100, 2, 'int16'));
            src.RfOn = true;
            last = src.step(100);
            tc.verifyEqual([first; last], reference([1:100, 201:300], :));
        end

        function rejectsBadSettings(tc)
            src = CwToneSource();
            tc.verifyError(@() setfield(src, 'RfHz', 915e6 + 0.5), 'MATLAB:validators:mustBeInteger'); %#ok<SFLD>
            tc.verifyError(@() setfield(src, 'LevelDbfs', 1), 'MATLAB:validators:mustBeLessThanOrEqual'); %#ok<SFLD>
            tc.verifyError(@() src.step(-1), 'MATLAB:validators:mustBeNonnegative');
        end
    end
end
