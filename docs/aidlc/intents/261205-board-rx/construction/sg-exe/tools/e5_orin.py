"""E5를 다시(작업용 PC의 새 sg.exe → Jetson Orin Nano Super의 적용한 표시기, USB, 합성 CW).
  python output/run-154/e5_orin.py   (저장소 최상위에서)
준비 실행 10초(창 없이, 판정 안 함) → 창 60초 → 출력 끄기 → 창에 닫기 요청. 결과 줄은 "CHECK {json}"."""
import os, subprocess, sys, time
sys.path.insert(0, os.path.abspath("docs/aidlc/intents/261205-board-rx/construction/sg-exe/tools"))
import sgexe_check as c

c.SCPI = 5025
exe, P = os.path.abspath("build/sg-exe/sg.exe"), os.path.abspath("output/run-154/pc")
sg = c.Sg(exe, ["192.168.55.100"])
t = sg.wait_port(5025); window = sg.wait_window(c.TITLE, 30); time.sleep(2)
def scpi(lines): return c.scpi(lines, port=5025)
text = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
own = sorted(p[1] for p in (l.split() for l in text.splitlines()) if len(p) == 5 and p[3] == "LISTENING" and p[4] == str(sg.proc.pid))
c.out("e5_start", args=sg.args, scpi_port_s=t, listening=own, idn=scpi(["*IDN?"]))
c.out("e5_set", scpi=scpi(["FREQ 2437.1 MHZ", "OUTP ON", "FUNC?", "FREQ?", "POW?", "OUTP?", "SYST:ERR?"]))
done = subprocess.run(["ssh", "-o", "BatchMode=yes", "orin", "bash jetson-study/output/run-154/e5.sh"], capture_output=True)
print(done.stdout.decode("utf-8", "replace"), done.stderr.decode("utf-8", "replace"), flush=True)
c.out("e5_orin_exit", exit=done.returncode)
time.sleep(1)
c.out("e5_shot", shot=c.screenshot(window[0], os.path.join(P, "e5-sg-window.png")))
c.out("e5_off", scpi=scpi(["OUTP OFF", "OUTP?", "SYST:ERR?"]))
fam = c.family(sg.proc.pid)
closed = sg.close(window[0], 180.0); time.sleep(1)
table = c.process_table()
c.out("e5_close", close_s=closed[0], exit_code=closed[1], still_alive=[table[p][1] for p in fam if p in table])
