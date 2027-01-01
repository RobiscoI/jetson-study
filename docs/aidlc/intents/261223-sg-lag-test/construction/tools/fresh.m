function fresh(name, n)
% 새로 띄운 MATLAB에서 밀림 시험 하나를 n번 이어 돌린다(작업 261223-sg-lag-test 4.3의 확인). 첫 번이 그 MATLAB의 첫 전송이다.
% 앞뒤로 pause(0.002)를 41번 재어 첫 번을 뺀 40번의 중앙값과 95번째를 적는다.
v = ver("MATLAB");
fprintf("FRESH start %s MATLAB %s %s\n", string(datetime("now"), "yyyy-MM-dd HH:mm:ss"), version, v.Release);
pauses("앞");
here = pwd; cd(fullfile("sw", "host", "matlab-sg")); back = onCleanup(@() cd(here));
suite = testsuite("tests", "ProcedureName", name);
assert(isscalar(suite), "시험을 하나로 고르지 못함: %d개", numel(suite));
for k = 1:n
    r = run(suite);
    fprintf("FRESH result %s %d번째 passed=%d failed=%d incomplete=%d duration=%.2f\n", suite.Name, k, r.Passed, r.Failed, r.Incomplete, r.Duration);
end
pauses("뒤");
fprintf("FRESH end %s\n", string(datetime("now"), "yyyy-MM-dd HH:mm:ss"));
end

function pauses(where)
t = zeros(1, 41);
for i = 1:41, a = tic; pause(0.002); t(i) = toc(a) * 1000; end
t = sort(t(2:end));
fprintf("FRESH pause %s 중앙값 %.2f ms, 95번째 %.2f ms\n", where, median(t), t(38));
end
