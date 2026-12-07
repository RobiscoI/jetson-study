"""sg.exe 더 본 것(기록 검토 뒤): 디지털 변조 등 신호 종류별 전송, --scpi-bind, 인수 없이 실행, 나머지 인수 오류,
끝난 뒤 자식 프로세스, 창 전체 그림.  python extra_check.py <sg.exe> <결과 폴더> <저장소 폴더>"""
import json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sgexe_check as c

exe, outdir, repo = [os.path.abspath(x) for x in sys.argv[1:4]]
env = dict(os.environ, PYTHONIOENCODING="utf-8")


def all_listening(pids):
    text = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 5 and parts[3] == "LISTENING" and int(parts[4]) in pids:
            rows.append(parts[1])
    return sorted(rows)


def alive(pids):
    table = c.process_table()
    return sorted("%s:%d" % (table[p][1], p) for p in pids if p in table)


def rx(seconds):
    done = subprocess.run([sys.executable, os.path.join(repo, "sw", "shared", "sdrp", "rx_rate.py"), "--host", "127.0.0.1",
                           "--port", str(c.BOARD), "--fs", "1000000", "--duration", str(seconds), "--quiet"],
                          capture_output=True, env=env)
    lines = [l for l in done.stdout.decode("utf-8", "replace").splitlines() if l.startswith("RXRATE ") and '"total"' in l]
    t = json.loads(lines[-1][7:]) if lines else {}
    return {k: t.get(k) for k in ("samples_per_channel", "samples_per_s", "gaps", "seq_errors", "n_samples_mismatch", "error", "stop_status")}, done.returncode


# 1. 신호 종류별 전송과 창 전체 그림, 끝난 뒤 자식 프로세스
sg = c.Sg(exe, ["--bind", "127.0.0.1", "--port", str(c.BOARD), "--scpi-port", str(c.SCPI)])
sg.wait_port(c.BOARD); window = sg.wait_window(c.TITLE, 30); time.sleep(2)
fam = c.family(sg.proc.pid)
c.out("x_family", processes=sorted(fam.values()), n=len(fam), listening=all_listening({sg.proc.pid}))
for name, setup in (("DM QPSK", ["FUNC DM", "DM:FORM QPSK"]), ("DM QAM16", ["FUNC DM", "DM:FORM QAM16"]), ("DM QAM64", ["FUNC DM", "DM:FORM QAM64"]),
                    ("AM", ["FUNC AM"]), ("FM", ["FUNC FM"]), ("NOIS", ["FUNC NOIS"]), ("CW+AWGN", ["FUNC CW", "AWGN:STAT ON"])):
    ans = c.scpi(["*RST"] + setup + ["OUTP ON", "FUNC?", "DM:FORM?", "OUTP?", "SYST:ERR?"])
    total, code = rx(8)
    c.out("x_waveform", name=name, scpi=ans, rx=total, rx_exit=code, err_after=c.scpi(["SYST:ERR?"]), windows=sg.titles())
c.scpi(["*RST"])
c.out("x_shot_main", shot=c.screenshot(window[0], os.path.join(outdir, "x-main-full.png")))
closed = sg.close(window[0]); time.sleep(1.0)
c.out("x_children_after_exit", close_s=closed[0], exit_code=closed[1], still_alive=alive(set(fam)))
time.sleep(1)

# 2. 없는 주소: 창 전체 그림(이유가 보이는지)
sg = c.Sg(exe, ["--bind", "10.255.255.1", "--port", str(c.BOARD), "--scpi-port", str(c.SCPI)])
sg.wait_port(c.SCPI); window = sg.wait_window(c.TITLE, 30); time.sleep(3)
c.out("x_badbind_shot", shot=c.screenshot(window[0], os.path.join(outdir, "x-badbind-full.png")), listening=all_listening({sg.proc.pid}))
fam = c.family(sg.proc.pid); closed = sg.close(window[0]); time.sleep(1)
c.out("x_badbind_close", close_s=closed[0], exit_code=closed[1], still_alive=alive(set(fam)))
time.sleep(1)

# 3. --scpi-bind, 인수 없이 실행
for name, args, wait in (("scpi_bind", ["--bind", "127.0.0.1", "--port", str(c.BOARD), "--scpi-bind", "127.0.0.2", "--scpi-port", str(c.SCPI)], ("127.0.0.2", c.SCPI)),
                         ("no_arguments", [], ("127.0.0.1", 5025))):
    sg = c.Sg(exe, args)
    t = None
    while time.perf_counter() - sg.t0 < 90 and t is None and sg.proc.poll() is None:
        if c.can_connect(wait[1], host=wait[0]): t = round(time.perf_counter() - sg.t0, 2)
        else: time.sleep(0.1)
    window = sg.wait_window(c.TITLE, 30); time.sleep(2)
    shot = c.screenshot(window[0], os.path.join(outdir, "x-%s-full.png" % name)) if window else "창 없음"
    fam = c.family(sg.proc.pid)
    c.out("x_" + name, args=args, port_s=t, listening=all_listening({sg.proc.pid}), windows=sg.titles(), shot=shot)
    closed = sg.close(window[0]) if window else (None, None); time.sleep(1)
    c.out("x_%s_close" % name, close_s=closed[0], exit_code=closed[1], still_alive=alive(set(fam)))
    time.sleep(1)

# 4. 나머지 인수 오류와 사용법의 창 전체 그림
for name, args, title in (("missing_value", ["--port"], "MATLAB SG: 인수 오류"), ("port_out_of_range", ["--port", "70000"], "MATLAB SG: 인수 오류"),
                          ("help", ["--help"], "MATLAB SG: 사용법"), ("short_help", ["-h"], "MATLAB SG: 사용법")):
    sg = c.Sg(exe, args)
    dialog = sg.wait_window(title, 60); time.sleep(1)
    titles = sg.titles(); fam = c.family(sg.proc.pid)
    shot = c.screenshot(dialog[0], os.path.join(outdir, "x-args-%s-full.png" % name)) if dialog else "알림 창 없음"
    closed = sg.close(dialog[0]) if dialog else (None, None)
    if not dialog: sg.kill()
    time.sleep(1)
    c.out("x_args_" + name, args=args, dialog=bool(dialog), windows=titles, listening=all_listening({sg.proc.pid}), close_s=closed[0],
          exit_code=closed[1], still_alive=alive(set(fam)), shot=shot)
    time.sleep(1)
c.out("x_end")
