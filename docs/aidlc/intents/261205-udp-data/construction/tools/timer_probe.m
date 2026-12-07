function r = timer_probe(n)
% 261205-udp-data 4.2 측정용(제품 코드 아님, 3.5 질문 Q6 A로 이 폴더에 둠). pause(0.005)를 n번 재어 간격(ms)의 중앙값과 95번째를 돌려준다.
% 첫 번(준비)은 뺀다. Windows 11에서 창이 보이지 않으면 약 16 ms가 된다(sg-udp 3.4 "발견한 것" 2).
if nargin < 1
    n = 201;
end
d = zeros(1, n);
for k = 1:n
    a = tic;
    pause(0.005);
    d(k) = toc(a) * 1e3;
end
d = d(2:end);
r = struct("n", numel(d), "median_ms", median(d), "p95_ms", prctile(d, 95), ...
    "at", string(datetime("now", "Format", "HH:mm:ss")));
fprintf("pause(0.005) %d번: 중앙값 %.2f ms, 95번째 %.2f ms (%s)\n", r.n, r.median_ms, r.p95_ms, r.at);
end
