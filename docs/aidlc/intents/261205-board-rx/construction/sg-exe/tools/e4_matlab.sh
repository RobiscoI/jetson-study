#!/usr/bin/env bash
# E4의 나머지 반쪽: MATLAB에서 띄운 SG에 scpi_check.py를 돌려, 같은 소스의 sg.exe 결과 표와 견준다.
#   저장소 최상위에서: bash output/run-154/e4_matlab.sh
set -u
o=output/run-154/pc/e4-matlab; root="$(cygpath -m "$PWD")"; mkdir -p $o; rm -f $o/ready $o/done $o/exit.txt
{ echo "시작 $(date -Is)"; echo "HEAD $(git rev-parse HEAD)"; echo "sw/host/matlab-sg에서 a2b9e79와 다른 파일: $(git diff --name-only a2b9e79 -- sw/host/matlab-sg | tr '\n' ' ')"; python --version; } > $o/env.txt
matlab -batch "cd('$root/sw/host/matlab-sg'); disp(version); app = SgApp(BindAddress='127.0.0.1', Port=5100, ScpiPort=5125); app.Verbose = false; writelines('ok', '$root/$o/ready'); t0 = tic; while ~isfile('$root/$o/done') && toc(t0) < 240, pause(0.2); end; app.close();" > $o/matlab.log 2>&1 &
m=$!
for i in $(seq 1 120); do [ -f $o/ready ] && break; kill -0 $m 2>/dev/null || break; sleep 1; done
if [ -f $o/ready ]; then python -X utf8 sw/host/matlab-sg/tests/scpi_check.py --host 127.0.0.1 --port 5125 --output $o > $o/stdout.log 2>&1; echo "scpi_check 종료 $?" >> $o/exit.txt; else echo "SG가 뜨지 않음" >> $o/exit.txt; fi
touch $o/done; wait $m; echo "matlab 종료 $?" >> $o/exit.txt; echo "끝 $(date -Is)" >> $o/env.txt
cat $o/env.txt $o/exit.txt; tail -2 $o/stdout.log; sha256sum $o/scpi_check.tsv output/run-154/pc/e4-exe/scpi_check.tsv; cmp $o/scpi_check.tsv output/run-154/pc/e4-exe/scpi_check.tsv && echo "두 표가 같음"
awk -F'\t' 'NR>1{c[$NF]++} END{for(k in c) print k, c[k]}' $o/scpi_check.tsv | head; head -2 $o/scpi_check.tsv
