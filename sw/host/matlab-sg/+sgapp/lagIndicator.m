function [state, text, maxText] = lagIndicator(state, lagSeconds, now)
% sgapp.lagIndicator  밀림 표시 판단(설계 3.2 "밀림 표시").
%   state = sgapp.lagIndicator()                          처음 상태(스트림을 시작할 때마다 새로)
%   [state, text, maxText] = sgapp.lagIndicator(state, lagSeconds, now)
%   lagSeconds  보냈어야 할 양 - 보낸 양(초),  now  지금 시각(초, tic 기준 등 늘어나기만 하는 값)
%   0.2초를 넘으면 보이고, 보이는 동안 0.1초 아래가 1초 이어지면 지운다(그 사이 값이면 그대로 둔다).
%   text     보일 때 "밀림 n.n s", 아니면 ""
%   maxText  "가장 크게 밀린 값 n.n s"(state.Max, 이 상태를 만든 뒤 넣은 값 중 가장 큰 값)
%   SgApp은 가상 보드의 Stats.lagSeconds를 상태 칸을 갱신할 때마다(0.25초) 넣고, 가장 크게 밀린 값은 보드가
%   step()마다 센 Stats.maxLagSeconds로 보인다(0.25초마다 넣은 값보다 정확하다).
arguments
    state (1,1) struct = struct("Showing", false, "LowSince", NaN, "Max", 0)
    lagSeconds (1,1) double {mustBeNonNan} = 0
    now (1,1) double {mustBeFinite} = 0
end
showAbove = 0.2;
clearBelow = 0.1;
clearAfter = 1;
text = "";
maxText = "";
if nargin == 0
    return
end
state.Max = max(state.Max, lagSeconds);
if lagSeconds > showAbove
    state.Showing = true;
    state.LowSince = NaN;
elseif state.Showing
    if lagSeconds < clearBelow
        if isnan(state.LowSince)
            state.LowSince = now;
        end
        if now - state.LowSince >= clearAfter
            state.Showing = false;
            state.LowSince = NaN;
        end
    else
        state.LowSince = NaN;
    end
end
if state.Showing
    text = string(sprintf("밀림 %.1f s", lagSeconds));
end
maxText = string(sprintf("가장 크게 밀린 값 %.1f s", state.Max));
end
