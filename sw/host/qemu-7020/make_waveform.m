function info = make_waveform(name, file)
% make_waveform  QEMU의 가짜 보드가 내보낼 파형을 파일로 쓴다(run_qemu.ps1 -Waveform).
%
%   make_waveform("qpsk", "qpsk.iq16")
%   info = make_waveform("bt", "bt.iq16")       info는 파일에 넣은 것(시험이 견주는 값)
%
%   이름     신호                                                                     샘플률       길이
%   "qpsk"  SG의 신호원(SignalSource). QPSK 640 ksym/s, 롤오프 0.35, SNR 30 dB       2.56 MS/s    1.64 s
%   "wifi"  802.11n 20 MHz 패킷(HT-mixed, MCS 7, 1500바이트). 사이마다 100 us 쉼     25.6 MS/s    81.9 ms
%   "bt"    블루투스처럼 625 us마다 채널을 옮기는 1 Msym/s GFSK 버스트(366 us)       25.6 MS/s    81.9 ms
%
% 파일: int16 리틀 엔디언, I와 Q 차례. 길이는 DMA 블록(65536샘플, 256 KiB)의 정수배. 0 dBFS는 2048(12비트)이다.
% 중심 주파수는 2437 MHz(Wi-Fi 채널 6)로 본다. 씨앗을 고정해, 같은 MATLAB이면 늘 같은 파일이 나온다.
% 가짜 보드는 파일이 끝나면 처음으로 돌아간다. "wifi"와 "bt"는 끝이 비어 있어 매끄럽고, "qpsk"는 그 자리에서 심볼이 끊긴다.
% 필요한 것: Communications, Signal Processing, WLAN Toolbox.
arguments
    name (1,1) string {mustBeMember(name, ["qpsk", "wifi", "bt"])}
    file (1,1) string
end
block = 65536;
stream = RandStream("mt19937ar", "Seed", 1);
info = struct("fcHz", 2437e6, "fsHz", 25.6e6, "samples", 32 * block);
switch name
    case "qpsk"
        info.fsHz = 2.56e6;
        info.samples = 64 * block;
        x = sgQpsk(info);
    case "wifi"
        [x, info] = wifiPackets(info, stream);
        x = 10^(-15 / 20) * x + noiseFloor(info, stream);
    case "bt"
        [x, info] = bluetoothBursts(info, stream);
        x = 10^(-20 / 20) * x + noiseFloor(info, stream);
end

iq = round(2048 * [real(x), imag(x)]).';
if max(abs(iq), [], "all") > 2047
    error("make_waveform:clip", "%s: 12비트 범위를 넘는 샘플이 있다.", name);
end
fid = fopen(file, "w");
if fid < 0
    error("make_waveform:open", "%s 파일을 쓸 수 없다.", file);
end
fwrite(fid, iq, "int16", 0, "ieee-le");
fclose(fid);
end

function x = sgQpsk(info)
% SG가 내는 신호 그대로. 크기만 0 dBFS = 1로 바꾼다.
before = addpath(fullfile(fileparts(fileparts(mfilename("fullpath"))), "matlab-sg"));
restore = onCleanup(@() path(before));
s = SgSettings();
s.RfOn = true;
s.Waveform = "digital";
s.Modulation = "qpsk";
s.SymbolRate = 640000;
s.Rolloff = 0.35;
s.RfHz = info.fcHz;
s.LevelDbfs = -15;
s.NoiseOn = true;
s.SnrDb = 30;
src = SignalSource(s);
src.reset(info.fcHz, info.fsHz);
iq = double(src.step(info.samples)) / src.FullScale;
x = complex(iq(:, 1), iq(:, 2));
end

function [x, info] = wifiPackets(info, stream)
% 평균 전력이 1인 패킷들. PSDU는 무작위 비트다(MAC 프레임이 아님). 20 MS/s로 만들어 보드의 25.6 MS/s로 바꾼다.
info.cfg = wlanHTConfig(ChannelBandwidth = "CBW20", MCS = 7, PSDULength = 1500);
bits = 8 * info.cfg.PSDULength;
gap = 100e-6;
info.period20 = numel(wlanWaveformGenerator(zeros(bits, 1), info.cfg, IdleTime = gap));   % 패킷 하나와 쉬는 시간(20 MS/s)
total = info.samples * 25 / 32;
packets = floor(total / info.period20);
info.psdu = randi(stream, [0 1], bits, packets);
x = wlanWaveformGenerator(info.psdu(:), info.cfg, NumPackets = packets, IdleTime = gap);
x(end + 1:total) = 0;
x = resample(x, 32, 25, 50);        % 50: 10 MHz 밖의 상이 남지 않게 기본(10)보다 긴 필터
end

function [x, info] = bluetoothBursts(info, stream)
% 슬롯마다 79개 채널(2402-2480 MHz) 중 하나를 골라 진폭 1인 GFSK(BT 0.5, 변조 지수 0.32) 366비트를 낸다.
% 보이는 대역 밖의 채널을 고른 슬롯은 비운다. hopHz(k)는 슬롯 k의 중심과 fc의 차이이고, 비운 슬롯은 NaN이다.
slot = info.fsHz / 1600;            % 1초에 1600번 옮김: 625 us, 16000샘플
sps = 128;                          % 128 MS/s로 만들어 다섯 개마다 하나를 쓰면 25.6 MS/s다
pulse = gaussdesign(0.5, 4, sps).';
slots = floor(info.samples / slot);
info.hopHz = 2402e6 + 1e6 * randi(stream, [0 78], slots, 1) - info.fcHz;
info.hopHz(abs(info.hopHz) > 12e6) = NaN;
x = complex(zeros(info.samples, 1));
for k = find(~isnan(info.hopHz)).'
    symbols = repelem(2 * randi(stream, [0 1], 366, 1) - 1, sps);
    phase = pi * 0.32 / sps * cumsum(conv(symbols, pulse, "same"));
    phase = phase(1:5:end);
    n = (0:numel(phase) - 1).';
    edge = sin(pi / 2 * min(1, min(n + 1, numel(n) - n) / 51)).^2;     % 2 us에 걸쳐 켜고 끈다. 갑자기 바꾸면 옆 채널로 샌다
    x((k - 1) * slot + 1 + n) = edge .* exp(1i * (phase + 2 * pi * info.hopHz(k) / info.fsHz * n));
end
end

function w = noiseFloor(info, stream)
% 쉬는 동안에도 값이 0으로 멈추지 않게 더하는 잡음. -60 dBFS
w = 10^(-60 / 20) / sqrt(2) * complex(randn(stream, info.samples, 1), randn(stream, info.samples, 1));
end
