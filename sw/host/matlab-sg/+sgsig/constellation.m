function points = constellation(modulation)
% sgsig.constellation  변조 방식의 성상점(평균 전력 1). 심볼 번호 0..M-1 순서, Gray 부호.
%
%   points = sgsig.constellation("qpsk")     complex M x 1
%
% | 방식  | 성상점                              |
% | bpsk  | +1, -1                              |
% | qpsk  | 45, 135, 225, 315도 (크기 1)        |
% | 8psk  | 0, 45, ..., 315도 (크기 1)          |
% | 16qam | I, Q in {+-1, +-3} / sqrt(10)       |
% | 64qam | I, Q in {+-1, +-3, +-5, +-7} / sqrt(42) |
%
% 이 표는 가상 보드의 약속(위상 기준)의 일부다. docs/interface.md에 같은 내용이 있다.
arguments
    modulation (1,1) string
end
switch lower(modulation)
    case "bpsk"
        points = pskmod((0:1).', 2, 0, "gray");
    case "qpsk"
        points = pskmod((0:3).', 4, pi/4, "gray");
    case "8psk"
        points = pskmod((0:7).', 8, 0, "gray");
    case "16qam"
        points = qammod((0:15).', 16, "gray", UnitAveragePower=true);
    case "64qam"
        points = qammod((0:63).', 64, "gray", UnitAveragePower=true);
    otherwise
        error("sgsig:constellation", "알 수 없는 변조 방식입니다: %s", modulation);
end
points = complex(double(points(:)));
end
