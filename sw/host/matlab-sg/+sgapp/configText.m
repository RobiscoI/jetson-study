function t = configText(cfg)
% sgapp.configText  수신 설정(읽기 전용) 칸의 글자.
%   cfg  VirtualBoard.Config(sdrp.unpackConfig의 구조체). 받아들인 설정이 없으면 []
%   t.Center "915.000000 MHz", t.Rate "1,000,000 S/s", t.Channels "RX1" | "RX2" | "RX1, RX2",
%   t.Bandwidth "1.000 MHz", t.Gain "manual 0 dB" | "slow_attack" | "fast_attack", t.Packet "4,096"
%   설정이 없으면 모두 "없음". 이득 방식의 이름은 ICD의 gain_mode(0 manual, 1 slow_attack, 2 fast_attack)다.
arguments
    cfg
end
if isempty(cfg)
    t = struct("Center", "없음", "Rate", "없음", "Channels", "없음", "Bandwidth", "없음", ...
        "Gain", "없음", "Packet", "없음");
    return
end
t.Center = string(sprintf("%.6f MHz", cfg.fcHz / 1e6));
t.Rate = sgapp.formatCount(cfg.fsHz) + " S/s";
switch cfg.chMask
    case 1
        t.Channels = "RX1";
    case 2
        t.Channels = "RX2";
    case 3
        t.Channels = "RX1, RX2";
    otherwise
        t.Channels = string(sprintf("ch_mask %d", cfg.chMask));
end
t.Bandwidth = string(sprintf("%.3f MHz", cfg.bwHz / 1e6));
switch cfg.gainMode
    case 0
        t.Gain = string(sprintf("manual %d dB", cfg.gainDb));
    case 1
        t.Gain = "slow_attack";
    case 2
        t.Gain = "fast_attack";
    otherwise
        t.Gain = string(sprintf("gain_mode %d", cfg.gainMode));
end
t.Packet = sgapp.formatCount(cfg.pktSamples);
end
