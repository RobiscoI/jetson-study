classdef tMakeWaveform < matlab.unittest.TestCase
    % make_waveform 시험. 입력은 모두 합성 신호이고 PC의 MATLAB에서 실행한다.
    % 파일을 다시 읽어 본다. 가짜 보드가 내보내는 것이 이 파일이기 때문이다.

    properties (TestParameter)
        name = {"qpsk", "wifi", "bt"}
    end

    properties
        Folder
    end

    methods (TestClassSetup)
        function setup(tc)
            tool = fileparts(fileparts(mfilename("fullpath")));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(tool));
            tc.applyFixture(matlab.unittest.fixtures.PathFixture(fullfile(fileparts(tool), "matlab-sg")));
            tc.Folder = tc.applyFixture(matlab.unittest.fixtures.TemporaryFolderFixture).Folder;
        end
    end

    methods (Test)
        function fileHoldsWholeBlocksOf12BitSamples(tc, name)
            [x, info] = tc.make(name);
            tc.verifyEqual(mod(numel(x), 65536), 0);            % DMA 블록(256 KiB)
            tc.verifyEqual(info.samples, numel(x));
            peak = 2048 * max(abs([real(x); imag(x)]));
            tc.verifyLessThanOrEqual(peak, 2047);
            tc.verifyGreaterThan(peak, 100);
        end

        function sameFileEveryTime(tc, name)
            a = tc.make(name);
            b = tc.make(name);
            tc.verifyEqual(a, b);
        end

        function qpskCarriesTheSymbolsOfTheSg(tc)
            [x, info] = tc.make("qpsk");
            tc.verifyEqual(info.fsHz, 2.56e6);
            sps = 4;
            y = conv(x, rcosdesign(0.35, 20, sps, "sqrt").');   % 정합 필터, 지연 10심볼
            k = (10:2009).';                                    % 심볼 k의 펄스 중심은 샘플 k*sps
            z = y((k + 10) * sps + 1);
            points = sgsig.constellation("qpsk");
            drawn = randi(RandStream("mt19937ar", "Seed", 1), 4, 2020, 1);   % 처음 10개는 심볼 -10..-1
            a = points(drawn(k + 11));
            evm = rms(z * (z' * a) / (z' * z) - a) / rms(a);
            tc.log(3, sprintf("QPSK EVM %.2f %%", 100 * evm));
            tc.verifyLessThan(evm, 0.03);                       % SNR 30 dB, 정합 필터 이득 6 dB
        end

        function wifiPacketsDecode(tc)
            [x, info] = tc.make("wifi");
            tc.verifyEqual(info.fsHz, 25.6e6);
            width = obw(x, info.fsHz);                          % 20 MHz 채널에서 실제로 쓰는 폭은 약 17.8 MHz
            tc.log(3, sprintf("Wi-Fi OBW %.2f MHz, 패킷 %d개", width / 1e6, size(info.psdu, 2)));
            tc.verifyEqual(width, 17.8e6, AbsTol = 0.5e6);
            rx = resample(x, 25, 32, 50);                       % 20 MS/s로 되돌린다
            field = wlanFieldIndices(info.cfg);
            for p = [1, size(info.psdu, 2)]                     % 첫 패킷과 마지막 패킷
                packet = rx((p - 1) * info.period20 + (1:field.HTData(2)));
                training = wlanHTLTFDemodulate(packet(field.HTLTF(1):field.HTLTF(2)), info.cfg);
                channel = wlanHTLTFChannelEstimate(training, info.cfg);
                bits = wlanHTDataRecover(packet(field.HTData(1):field.HTData(2)), channel, 1e-6, info.cfg);
                tc.verifyEqual(double(bits), info.psdu(:, p));
            end
        end

        function bluetoothSendsOneBurstPerSlot(tc)
            [x, info] = tc.make("bt");
            tc.verifyEqual(info.fsHz, 25.6e6);
            tc.verifyGreaterThan(nnz(~isnan(info.hopHz)), 20);  % 수신 대역 안의 버스트
            slot = 16000;                                       % 625 us
            quiet = 10^(-55 / 20);                              % 잡음은 -60 dBFS
            for k = 1:numel(info.hopHz)
                s = x((k - 1) * slot + (1:slot));
                if isnan(info.hopHz(k))
                    tc.verifyLessThan(rms(s), quiet);
                    continue
                end
                on = s(1:9369);                                 % 366 us
                hz = mean(angle(on(2:end) .* conj(on(1:end - 1)))) * info.fsHz / (2 * pi);
                tc.verifyEqual(hz, info.hopHz(k), AbsTol = 50e3);
                tc.verifyEqual(mag2db(rms(on)), -20, AbsTol = 0.1);
                tc.verifyEqual(obw(on, info.fsHz), 0.9e6, AbsTol = 0.3e6);
                tc.verifyLessThan(rms(s(9371:end)), quiet);
            end
        end

        function bluetoothEdgesDoNotSpillOverTheBand(tc)
            % 버스트가 켜지는 순간을 가운데에 둔 FFT 한 장. 3 MHz 넘게 떨어진 곳에는 잡음(칸마다 평균 -94.4 dBFS)만 있다.
            [x, info] = tc.make("bt");
            n = 4096;
            w = hann(n, "periodic");
            hz = (-n / 2:n / 2 - 1).' / n * info.fsHz;
            for k = 1 + find(~isnan(info.hopHz(2:end))).'
                s = x((k - 1) * 16000 + (1 - n / 2:n / 2));
                p = abs(fftshift(fft(s .* w)) / sum(w)).^2;
                tc.verifyLessThan(pow2db(mean(p(abs(hz - info.hopHz(k)) > 3e6))), -92);
            end
        end
    end

    methods
        function [x, info] = make(tc, name)
            % 파일로 쓰고 다시 읽은 것. 0 dBFS = 1
            file = fullfile(tc.Folder, name + ".iq16");
            info = make_waveform(name, file);
            fid = fopen(file);
            raw = fread(fid, [2, Inf], "int16=>double", 0, "ieee-le").' / 2048;
            fclose(fid);
            x = complex(raw(:, 1), raw(:, 2));
        end
    end
end
