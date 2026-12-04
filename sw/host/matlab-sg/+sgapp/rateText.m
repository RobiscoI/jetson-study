function text = rateText(samplesPerSecond)
% sgapp.rateText  전송 속도 글자. sgapp.rateText(1000123.4)는 "1,000,123 S/s", 값이 없으면(NaN) "-".
arguments
    samplesPerSecond (1,1) double
end
if isnan(samplesPerSecond)
    text = "-";
else
    text = sgapp.formatCount(samplesPerSecond) + " S/s";
end
end
