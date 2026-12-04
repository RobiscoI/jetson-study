function hz = mhzToHz(text)
% sgapp.mhzToHz  RF 주파수 칸에 MHz로 넣은 글자를 Hz로 바꾼다(설계 3.1 "값 적용" 5).
%   sgapp.mhzToHz("915.1")         915100000
%   sgapp.mhzToHz("915.0000005")   915000000.5(1 Hz 아래 자리가 있음. SgSettings가 정수가 아니라고 거절한다)
%   십진 글자에서 바로 계산하므로 2진 소수의 오차(915.1 * 1e6 등)가 생기지 않는다.
%   "부호, 숫자, 소수점, 숫자" 꼴만 받는다. 아니면(빈칸, 글자, 쉼표, 지수 표기) NaN이고 SgSettings가 거절한다.
arguments
    text (1,1) string
end
token = regexp(strip(text), "^([+-]?)(\d*)(\.?)(\d*)$", "tokens", "once");
if numel(token) ~= 4 || strlength(token(2)) + strlength(token(4)) == 0
    hz = NaN;
    return
end
whole = token(2);
fraction = pad(token(4), max(6, strlength(token(4))), "right", "0");
if strlength(whole) > 9 || any(char(extractAfter(fraction, 6)) ~= '0')
    hz = str2double(strip(text)) * 1e6;     % 아주 큰 값이나 1 Hz 아래 자리: 정수가 아닌 값 그대로
    return
end
hz = str2double("0" + whole) * 1e6 + str2double(extractBefore(fraction, 7));
if token(1) == "-"
    hz = -hz;
end
end
