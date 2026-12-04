function text = hzToMhzText(hz)
% sgapp.hzToMhzText  정수 Hz를 RF 주파수 칸에 쓸 MHz 글자로 바꾼다. 끝의 0과 소수점은 뺀다.
%   sgapp.hzToMhzText(915100000)    "915.1"
%   sgapp.hzToMhzText(6000000000)   "6000"
%   sgapp.hzToMhzText(70000001)     "70.000001"
arguments
    hz (1,1) double {mustBeInteger, mustBeNonnegative}
end
whole = floor(hz / 1e6);
rest = hz - whole * 1e6;
text = regexprep(string(sprintf("%.0f.%06.0f", whole, rest)), "\.?0+$", "");
end
