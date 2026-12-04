function text = formatCount(n)
% sgapp.formatCount  수를 가장 가까운 정수로 반올림해 세 자리마다 쉼표를 넣은 글자.
%   sgapp.formatCount(1000123.4)   "1,000,123"
%   sgapp.formatCount(-1234)       "-1,234"
arguments
    n (1,1) double {mustBeFinite}
end
n = round(n);
digits = regexprep(sprintf("%.0f", abs(n)), "\d(?=(\d{3})+$)", "$0,");
text = string(digits);
if n < 0
    text = "-" + text;
end
end
