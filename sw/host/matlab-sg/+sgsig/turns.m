function t = turns(f, n, fs)
% sgsig.turns  mod(f*n, fs) / fs를 오차 없이 계산한다(위상을 바퀴 단위로, [0, 1)).
%
%   t = sgsig.turns(f, n, fs)
%
%   f   정수 주파수(Hz). 음수여도 된다
%   n   0 이상의 정수 샘플 번호(열 벡터 등)
%   fs  양의 정수 샘플률(Hz)
%
% 위상 exp(j*2*pi*f*n/fs)는 이 값에만 달려 있다. f와 n을 먼저 fs로 나눈 나머지로 바꿔
% 곱이 fs^2(2 MS/s에서 4e12) 아래에 머물게 하므로, 배정밀도의 정수 범위(2^53) 안에서
% 정확히 계산된다. 블록을 어떻게 나눠도, 샘플 번호가 아무리 커도 같은 값이 나온다.
arguments
    f (1,1) double {mustBeInteger}
    n double {mustBeInteger, mustBeNonnegative}
    fs (1,1) double {mustBeInteger, mustBePositive}
end
t = mod(mod(f, fs) * mod(n, fs), fs) / fs;
end
