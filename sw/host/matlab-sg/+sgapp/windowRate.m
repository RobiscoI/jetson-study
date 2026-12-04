function rate = windowRate(times, counts, window)
% sgapp.windowRate  최근 window초 동안의 평균 속도(개/초). 기록이 window초보다 짧으면 NaN.
%   times   기록한 시각(초, 오름차순)
%   counts  그 시각까지 보낸 수(채널당 샘플 수)
%   가장 새 기록과, 그보다 window초 이상 앞선 기록 가운데 가장 새 것의 차이로 계산한다.
arguments
    times (1,:) double
    counts (1,:) double
    window (1,1) double {mustBePositive}
end
if numel(times) ~= numel(counts)
    error("SgApp:history", "시각(%d개)과 보낸 수(%d개)의 개수가 다릅니다.", numel(times), numel(counts));
end
rate = NaN;
if numel(times) < 2
    return
end
last = numel(times);
k = find(times <= times(last) - window, 1, "last");
if isempty(k)
    return
end
rate = (counts(last) - counts(k)) / (times(last) - times(k));
end
