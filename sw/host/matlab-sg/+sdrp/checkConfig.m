function [status, reason] = checkConfig(cfg)
% sdrp.checkConfig  가상 보드가 받는 수신 설정의 범위를 검사한다.
%   status: sdrp.Status.Ok 또는 sdrp.Status.Einval. reason: 거절한 이유(통과하면 "").
%   범위는 ICD가 아니라 이 저장소가 정한 것이다(docs/interface.md, ADR-02).
status = sdrp.Status.Einval;
rates = sdrp.supportedSampleRates();
if cfg.fcHz < 70e6 || cfg.fcHz > 6e9
    reason = "fc_hz는 70 MHz–6 GHz";
elseif ~ismember(cfg.fsHz, rates)
    reason = "fs_hz는 " + join(string(rates), ", ") + " 중 하나";
elseif cfg.bwHz < 1 || cfg.bwHz > 56e6
    reason = "bw_hz는 1 Hz–56 MHz";
elseif ~ismember(cfg.chMask, [1 2 3])
    reason = "ch_mask는 1, 2, 3";
elseif ~ismember(cfg.gainMode, [0 1 2])
    reason = "gain_mode는 0, 1, 2";
elseif cfg.pktSamples < 1 || cfg.pktSamples > 262144
    reason = "pkt_samples는 1–262144";
else
    status = sdrp.Status.Ok;
    reason = "";
end
end
