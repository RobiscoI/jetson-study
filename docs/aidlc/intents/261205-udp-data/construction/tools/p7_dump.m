function rows = p7_dump(skipFirst)
% sg-udp 3.4 P7 측정용(제품 코드 아님, 3.5 질문 Q6 A로 이 폴더에 둠). p7_setup이 모은 스트림마다의 값을 출력한다.
% 시간 값은 그 스트림의 첫 pump() 하나를 빼고 횟수, 중앙값, 95번째 백분위수, 최대를 적는다(ms). 값이 없으면 NaN.
% skipFirst가 true이면 첫 스트림(준비 실행)을 돌려주는 표에서 뺀다(출력은 함).
global P7 %#ok<GVMIS>
rows = struct([]);
for k = 1:numel(P7.streams)
    s = P7.streams(k);
    d = tail1(s.pumpDur) * 1e3;
    g = tail1(s.pumpGap) * 1e3;
    st = s.stats;
    r = struct("k", k, "at", s.at, "fs", s.fs, "chMask", s.chMask, "pkt", s.pkt, ...
        "datagrams", st.udpDatagrams, "skipped", st.udpSkippedSamples, "skipEvents", st.udpSkipEvents, ...
        "maxBurst", st.udpMaxBurst, "wouldBlock", st.udpWouldBlock, "portClosed", st.udpPortClosed, ...
        "maxLag", st.maxLagSeconds, "seconds", st.streamSeconds, "samples", st.streamSamples, ...
        "pumpN", numel(d), "pumpMed", q(d, 50), "pumpP95", q(d, 95), "pumpMax", mx(d), ...
        "gapN", numel(g), "gapMed", q(g, 50), "gapP95", q(g, 95), "gapMax", mx(g), ...
        "mainN", numel(s.mainDur), "mainMed", q(s.mainDur * 1e3, 50), "mainP95", q(s.mainDur * 1e3, 95));
    fprintf(['%d) %s | fs %d ch_mask %d pkt %d | 데이터그램 %d, 채널당 %d 샘플, 건너뜀 %d 샘플(%d번), 한 번 최대 %d, ' ...
        '막힘 %d, 포트 닫힘 %d, 최대 밀림 %.1f ms, %.2f s\n   pump n %d 중앙 %.2f ms 95번째 %.2f ms 최대 %.2f ms | ' ...
        'pump 간격 n %d 중앙 %.2f ms 95번째 %.2f ms 최대 %.2f ms | 50 ms timer 실행(최근 %d) 중앙 %.2f ms 95번째 %.2f ms\n'], ...
        k, s.at, r.fs, r.chMask, r.pkt, r.datagrams, r.samples, r.skipped, r.skipEvents, r.maxBurst, r.wouldBlock, ...
        r.portClosed, r.maxLag * 1e3, r.seconds, r.pumpN, r.pumpMed, r.pumpP95, r.pumpMax, r.gapN, r.gapMed, ...
        r.gapP95, r.gapMax, r.mainN, r.mainMed, r.mainP95);
    if k == 1 && nargin > 0 && skipFirst
        continue
    end
    if isempty(rows)
        rows = r;
    else
        rows(end + 1) = r; %#ok<AGROW>
    end
end
end

function x = tail1(x)
% 첫 값(준비)을 뺀다.
if numel(x) > 1
    x = x(2:end);
else
    x = zeros(1, 0);
end
end

function v = q(x, p)
if isempty(x)
    v = NaN;
else
    v = prctile(x, p);
end
end

function v = mx(x)
if isempty(x)
    v = NaN;
else
    v = max(x);
end
end
