"""창을 닫은 뒤 sg.exe가 끝날 때까지의 시간을 되풀이해 잰다(-h 알림 창 8번, SG 창 4번. 한도 180초).
가설(재기 전에 적음, 2027-01-02): 약 21초 무리와 40초 넘는 것은 끝나는 길에서 답 없는 주소에 TCP 접속을 시도하다 시간이 다 되는 것이다
(Windows의 기본 접속 시도는 3+6+12 = 21초). 맞으면 늦게 끝나는 번에만 그 프로세스들에 SYN_SENT 연결이 보인다. 안 보이면 이 가설은 버린다.
닫은 뒤 2, 8, 15, 30, 60초에 아직 남아 있으면 그때의 프로세스, 네트워크 연결, 스레드가 기다리는 까닭을 적는다.
  python output/run-154/closerep.py   (저장소 최상위에서)"""
import collections, os, subprocess, sys, time
sys.path.insert(0, os.path.abspath("docs/aidlc/intents/261205-board-rx/construction/sg-exe/tools"))
import sgexe_check as c

exe = os.path.abspath("build/sg-exe/sg.exe")
def peek(pid, t):
    fam = c.family(pid); ids = {str(p) for p in fam}
    net = [" ".join(l.split()[0:4]) + " " + fam[int(l.split()[-1])] for l in subprocess.run(["netstat", "-ano"], capture_output=True, text=True, errors="replace").stdout.splitlines()
           if l.split() and l.split()[-1] in ids and "LISTENING" not in l]
    return dict(t=round(t, 1), processes=sorted(fam.values()), net=[n for n in net if "127.0.0.1" not in n and "[::1]" not in n][:12], local=sum("127.0.0.1" in n or "[::1]" in n for n in net))
for k, (args, title) in enumerate([(["-h"], "MATLAB SG: 사용법")] * 8 + [(["--bind", "127.0.0.1", "--port", "5100", "--scpi-port", "5125"], c.TITLE)] * 4):
    sg = c.Sg(exe, args); window = sg.wait_window(title, 60); time.sleep(1)
    if not window: c.out("close", run=k, args=args, window=False); sg.kill(); continue
    t0 = time.perf_counter(); c.close_window(window[0]); gone = None; seen = []; marks = [2, 8, 15, 30, 60]
    while sg.proc.poll() is None and time.perf_counter() - t0 < 180:
        now = time.perf_counter() - t0
        if gone is None and not [w for w in c.windows({window[1]}) if w[0] == window[0]]: gone = round(now, 2)
        if marks and now > marks[0]: marks.pop(0); seen.append(peek(sg.proc.pid, now))
        time.sleep(0.05)
    code = sg.proc.poll(); took = round(time.perf_counter() - t0, 2)
    if code is None: sg.kill()
    c.out("close", run=k, args=args, window_gone_s=gone, exit_s=took if code is not None else None, exit_code=code, seen=seen)
    time.sleep(1)
c.out("end")
