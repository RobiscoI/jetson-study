function reproTimerRead(seconds, sameObject)
% Reads a struct-valued property of a handle object in a loop while a 1 ms timer callback reads, modifies and
% writes back the same property. Run it in a new MATLAB each time:
%
%   matlab -batch "reproTimerRead(8)"            the MATLAB process usually ends with an access violation
%   matlab -batch "reproTimerRead(8, false)"     control: the callback changes another object of the same class
arguments
    seconds (1,1) double = 8
    sameObject (1,1) logical = true
end
box = SharedState();
target = box;
if ~sameObject
    target = SharedState();
end
clock = tic;
t = timer("ExecutionMode", "fixedRate", "Period", 0.001, "BusyMode", "drop", ...
    "TimerFcn", @(~, ~) update(target, clock));
cleanup = onCleanup(@() delete(t));
start(t);
reads = 0;
while toc(clock) < seconds
    n = numel(box.S.T) + box.S.Id; %#ok<NASGU> read only
    reads = reads + 1;
end
stop(t);
fprintf("no crash: %d reads, %d timer calls in %g s\n", reads, t.TasksExecuted, seconds);
end

function update(target, clock)
s = target.S;                               % read
s.T(end + 1) = toc(clock);                  % modify
s.T = s.T(s.T >= s.T(end) - 1);
target.S = s;                               % write back
end
