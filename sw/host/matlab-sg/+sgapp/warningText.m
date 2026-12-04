function [outOfBand, mismatch] = warningText(status, fsHz)
% sgapp.warningText  상태 칸의 "수신 대역 밖"과 "심볼률 불일치" 글자. 경고가 없으면 "".
%   status  전송 중이면 SignalSource.Status, 아니면 []. []이면 둘 다 "수신 설정 없음"
%   fsHz    수신 샘플률(SignalSource.FsHz). 대역은 ± fsHz/2(SignalSource와 같음)
%   예: "수신 대역 밖: RF − 중심 = +1.000 MHz, 대역 ± 0.5 MHz"
%       "심볼률 불일치: 샘플률 / 심볼률 = 3.33(2 이상의 정수여야 함)"
arguments
    status
    fsHz (1,1) double = NaN
end
if isempty(status)
    outOfBand = "수신 설정 없음";
    mismatch = "수신 설정 없음";
    return
end
outOfBand = "";
if status.OutOfBand
    outOfBand = string(sprintf("수신 대역 밖: RF − 중심 = %+.3f MHz, 대역 ± %s MHz", ...
        status.OffsetHz / 1e6, string(fsHz / 2 / 1e6)));
end
mismatch = "";
if status.RateMismatch
    mismatch = string(sprintf("심볼률 불일치: 샘플률 / 심볼률 = %.2f(2 이상의 정수여야 함)", status.Sps));
end
end
