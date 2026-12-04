function [state, text] = clipIndicator(state, clippedTotal, now)
% sgapp.clipIndicator  클리핑 표시 판단(설계 3.1: 자른 샘플이 있으면 마지막으로 자른 뒤 1초 동안 "클리핑").
%   state = sgapp.clipIndicator()                       처음 상태(스트림을 시작할 때마다 새로)
%   [state, text] = sgapp.clipIndicator(state, clippedTotal, now)
%   clippedTotal  SignalSource.Status.ClippedTotal(START마다 0부터 센다)
%   now           지금 시각(초, 늘어나기만 하는 값)
%   누적 값이 바뀌었고 0보다 크면 그때 자른 것으로 본다. text는 "클리핑" 또는 "".
arguments
    state (1,1) struct = struct("LastTotal", 0, "LastClip", -Inf)
    clippedTotal (1,1) double {mustBeNonnegative} = 0
    now (1,1) double {mustBeFinite} = 0
end
holdSeconds = 1;
text = "";
if nargin == 0
    return
end
if clippedTotal ~= state.LastTotal && clippedTotal > 0
    state.LastClip = now;
end
state.LastTotal = clippedTotal;
if now - state.LastClip < holdSeconds
    text = "클리핑";
end
end
