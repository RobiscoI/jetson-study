"""sg.exe 실행 파일 확인(sg-exe 설계 3.3의 E2-E4, E6, E7과 인수 오류, 사용법). PC 안(127.0.0.1)에서만 쓴다.

  python sgexe_check.py <sg.exe> <결과 폴더> <저장소 폴더> <단계...>
  단계: startup, rate, badbind, args

실행 파일은 새 터미널과 같은 PATH(레지스트리의 시스템 PATH + 사용자 PATH)로 띄운다.
결과는 표준 출력의 "CHECK {json}" 줄들이다. Windows 전용(ctypes, PowerShell).
"""
import ctypes
import ctypes.wintypes as wt
import json
import os
import socket
import statistics
import subprocess
import sys
import time
import winreg

BOARD, SCPI = 5100, 5125
TITLE = "MATLAB SG (가상 보드)"
user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
HERE = os.path.dirname(os.path.abspath(__file__))


def out(kind, **values):
    values["kind"] = kind
    print("CHECK " + json.dumps(values, ensure_ascii=False, sort_keys=True), flush=True)


def fresh_env():
    """새 터미널이 받는 PATH: 시스템 + 사용자(레지스트리)."""
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                        r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment") as key:
        machine = winreg.QueryValueEx(key, "Path")[0]
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
        user = winreg.QueryValueEx(key, "Path")[0]
    env = dict(os.environ)
    env["PATH"] = os.path.expandvars(machine + ";" + user)
    return env


class PROCESSENTRY32(ctypes.Structure):
    _fields_ = [("dwSize", wt.DWORD), ("cntUsage", wt.DWORD), ("th32ProcessID", wt.DWORD),
                ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)), ("th32ModuleID", wt.DWORD),
                ("cntThreads", wt.DWORD), ("th32ParentProcessID", wt.DWORD), ("pcPriClassBase", ctypes.c_long),
                ("dwFlags", wt.DWORD), ("szExeFile", ctypes.c_wchar * 260)]


def process_table():
    snap = kernel32.CreateToolhelp32Snapshot(2, 0)
    entry = PROCESSENTRY32()
    entry.dwSize = ctypes.sizeof(entry)
    table = {}
    ok = kernel32.Process32FirstW(snap, ctypes.byref(entry))
    while ok:
        table[entry.th32ProcessID] = (entry.th32ParentProcessID, entry.szExeFile)
        ok = kernel32.Process32NextW(snap, ctypes.byref(entry))
    kernel32.CloseHandle(snap)
    return table


def family(pid):
    """pid와 그 자식, 손자 프로세스: {pid: 이름}"""
    table = process_table()
    found = {pid: table.get(pid, (0, "?"))[1]}
    grew = True
    while grew:
        grew = False
        for child, (parent, name) in table.items():
            if parent in found and child not in found:
                found[child] = name
                grew = True
    return found


def windows(pids):
    """보이는 최상위 창: [(핸들, pid, 제목)]"""
    result = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)
    def each(hwnd, _):
        if user32.IsWindowVisible(hwnd):
            pid = wt.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if pid.value in pids:
                text = ctypes.create_unicode_buffer(300)
                user32.GetWindowTextW(hwnd, text, 300)
                if text.value:
                    result.append((hwnd, pid.value, text.value))
        return True

    user32.EnumWindows(each, 0)
    return result


def close_window(hwnd):
    user32.PostMessageW(hwnd, 0x0010, 0, 0)     # WM_CLOSE: 닫기 단추와 같은 요청


def screenshot(hwnd, path):
    done = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                           os.path.join(HERE, "shot.ps1"), "-Handle", str(hwnd), "-Out", path],
                          capture_output=True, text=True)
    return done.stdout.strip()


def can_connect(port, host="127.0.0.1", timeout=0.2):
    try:
        socket.create_connection((host, port), timeout=timeout).close()
        return True
    except OSError:
        return False


def listening():
    """netstat의 듣는 TCP 포트 가운데 이 확인이 쓰는 것: ['127.0.0.1:5100 pid', ...]"""
    text = subprocess.run(["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True).stdout
    rows = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 5 and parts[3] == "LISTENING" and parts[1].rsplit(":", 1)[-1] in (str(BOARD), str(SCPI)):
            rows.append("%s pid %s" % (parts[1], parts[4]))
    return sorted(rows)


def scpi(lines, port=SCPI):
    answers = []
    with socket.create_connection(("127.0.0.1", port), timeout=5) as sock:
        for line in lines:
            sock.sendall((line + "\n").encode())
            if "?" in line:
                answers.append(sock.recv(600).decode("utf-8", "replace").strip())
    return answers


def process_stats(pids):
    """Get-Process로 읽은 프로세스들의 CPU 시간(초) 합과 작업 집합(MiB) 합"""
    script = ("Get-Process -Id %s -ErrorAction SilentlyContinue | ForEach-Object { '{0} {1} {2} {3}' -f $_.Id, "
              "$_.ProcessName, $_.TotalProcessorTime.TotalSeconds, $_.WorkingSet64 }" % ",".join(str(p) for p in pids))
    text = subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True).stdout
    rows = {}
    for line in text.splitlines():
        pid, name, cpu, ws = line.split()
        rows[name + ":" + pid] = {"cpu_s": round(float(cpu), 2), "ws_mib": round(int(ws) / 2**20, 1)}
    return rows


class Sg:
    def __init__(self, exe, args):
        self.args = args
        self.t0 = time.perf_counter()
        self.proc = subprocess.Popen([exe] + args, env=fresh_env(), cwd=os.path.dirname(exe))

    def wait_port(self, port, limit=90.0):
        while time.perf_counter() - self.t0 < limit:
            if self.proc.poll() is not None:
                return None
            if can_connect(port):
                return round(time.perf_counter() - self.t0, 2)
            time.sleep(0.1)
        return None

    def wait_window(self, title_part, limit=60.0):
        end = time.perf_counter() + limit
        while time.perf_counter() < end:
            hits = [w for w in windows(family(self.proc.pid)) if title_part in w[2]]
            if hits:
                return hits[0]
            if self.proc.poll() is not None:
                return None
            time.sleep(0.2)
        return None

    def titles(self):
        names = family(self.proc.pid)
        return ["%s: %s" % (names[pid], title) for _, pid, title in windows(names)]

    def close(self, hwnd, limit=40.0):
        """창에 닫기 요청을 보내고 프로세스가 끝나기를 기다린다. (걸린 초, 끝낸 값). 안 끝나면 강제로 끝내고 None"""
        start = time.perf_counter()
        close_window(hwnd)
        try:
            code = self.proc.wait(timeout=limit)
            return round(time.perf_counter() - start, 2), code
        except subprocess.TimeoutExpired:
            self.kill()
            return None, None

    def kill(self):
        for pid in family(self.proc.pid):
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)


def step_startup(exe, outdir, repo):
    """E2, E7: 6번 띄워 가상 보드의 포트에 접속이 될 때까지의 시간, 창, 닫기"""
    times = []
    for k in range(6):
        before = listening()
        sg = Sg(exe, ["--bind", "127.0.0.1", "--port", str(BOARD), "--scpi-port", str(SCPI)])
        t_board = sg.wait_port(BOARD)
        scpi_ok = can_connect(SCPI, timeout=1.0)
        window = sg.wait_window(TITLE, limit=30)
        titles = sg.titles()
        heard = listening()
        idn = scpi(["*IDN?"])[0] if scpi_ok else ""
        closed = sg.close(window[0]) if window else (None, None)
        time.sleep(0.5)
        after = listening()
        times.append(t_board)
        out("startup", run=k, before=before, board_port_s=t_board, scpi_port=scpi_ok, idn=idn, windows=titles,
            listening=heard, close_s=closed[0], exit_code=closed[1], listening_after=after)
        time.sleep(1.0)
    rest = [t for t in times[1:] if t is not None]
    out("startup_summary", first_s=times[0], n=len(rest), median_s=round(statistics.median(rest), 2),
        min_s=min(rest), max_s=max(rest), all_s=times)


def step_rate(exe, outdir, repo):
    """E3, E4: 1 MS/s 60초 수신, 전송 중의 CPU와 메모리, scpi_check.py"""
    sg = Sg(exe, ["--bind", "127.0.0.1", "--port", str(BOARD), "--scpi-port", str(SCPI)])
    t_board = sg.wait_port(BOARD)
    window = sg.wait_window(TITLE, limit=30)
    time.sleep(2.0)
    answers = scpi(["OUTP ON", "OUTP?", "FUNC?", "SYST:ERR?"])
    pids = list(family(sg.proc.pid))
    out("rate_setup", board_port_s=t_board, scpi=answers, processes=family(sg.proc.pid))
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    rx = subprocess.Popen([sys.executable, os.path.join(repo, "sw", "shared", "sdrp", "rx_rate.py"), "--host", "127.0.0.1",
                           "--port", str(BOARD), "--fs", "1000000", "--duration", "60", "--quiet"],
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env)
    time.sleep(10.0)
    first = process_stats(pids)
    t_first = time.perf_counter()
    time.sleep(40.0)
    second = process_stats(pids)
    span = time.perf_counter() - t_first
    text = rx.communicate(timeout=60)[0].decode("utf-8", "replace")
    with open(os.path.join(outdir, "e3-rx_rate.log"), "w", encoding="utf-8") as f:
        f.write(text)
    total = [json.loads(line[7:]) for line in text.splitlines() if line.startswith("RXRATE ") and '"total"' in line]
    cpu = {name: round(100 * (second[name]["cpu_s"] - first[name]["cpu_s"]) / span, 1) for name in first if name in second}
    out("rate", rx_exit=rx.returncode, total=total[-1] if total else None, cpu_percent_of_one_core=cpu,
        span_s=round(span, 1), ws_mib={name: second[name]["ws_mib"] for name in second},
        err_after=scpi(["SYST:ERR?"]), windows=sg.titles())
    done = subprocess.run([sys.executable, os.path.join(repo, "sw", "host", "matlab-sg", "tests", "scpi_check.py"),
                           "--host", "127.0.0.1", "--port", str(SCPI), "--output", os.path.join(outdir, "e4-exe")],
                          capture_output=True, env=env)
    with open(os.path.join(outdir, "e4-exe-stdout.log"), "wb") as f:
        f.write(done.stdout + done.stderr)
    out("scpi_check_exe", exit=done.returncode, windows=sg.titles())
    closed = sg.close(window[0])
    time.sleep(0.5)
    out("rate_close", close_s=closed[0], exit_code=closed[1], listening_after=listening())


def step_badbind(exe, outdir, repo):
    """E6: PC에 없는 주소, 주소를 바꿔 실행, 주소 하나만 주는 꼴"""
    sg = Sg(exe, ["--bind", "10.255.255.1", "--port", str(BOARD), "--scpi-port", str(SCPI)])
    t_scpi = sg.wait_port(SCPI)
    window = sg.wait_window(TITLE, limit=30)
    time.sleep(3.0)
    shot = screenshot(window[0], os.path.join(outdir, "e6-badbind.png")) if window else "창 없음"
    out("badbind", scpi_port_s=t_scpi, alive=sg.proc.poll() is None, windows=sg.titles(), listening=listening(),
        board_connect=can_connect(BOARD), screenshot=shot)
    closed = sg.close(window[0]) if window else (None, None)
    out("badbind_close", close_s=closed[0], exit_code=closed[1], listening_after=listening())
    time.sleep(1.0)
    for name, args in (("bind_other", ["--bind", "127.0.0.2", "--port", str(BOARD), "--scpi-port", str(SCPI)]),
                       ("address_only", ["127.0.0.1", "--port", str(BOARD), "--scpi-port", "0"])):
        sg = Sg(exe, args)
        host = "127.0.0.2" if name == "bind_other" else "127.0.0.1"
        t_board = None
        while time.perf_counter() - sg.t0 < 90 and t_board is None and sg.proc.poll() is None:
            if can_connect(BOARD, host=host):
                t_board = round(time.perf_counter() - sg.t0, 2)
            else:
                time.sleep(0.1)
        window = sg.wait_window(TITLE, limit=30)
        time.sleep(1.0)
        heard = listening()
        own = [row for row in heard if row.endswith("pid %d" % sg.proc.pid)]
        closed = sg.close(window[0]) if window else (None, None)
        time.sleep(0.5)
        out(name, args=args, board_port_s=t_board, listening=heard, owned_by_sg=own, close_s=closed[0],
            exit_code=closed[1], listening_after=listening())
        time.sleep(1.0)


def step_args(exe, outdir, repo):
    """인수 오류와 사용법: 알림 창, SG 창이 없음, 끝낸 값"""
    cases = (("bad_port", ["--port", "abc"], "MATLAB SG: 인수 오류"),
             ("unknown_option", ["--bind", "127.0.0.1", "--nope"], "MATLAB SG: 인수 오류"),
             ("two_addresses", ["192.168.55.100", "--bind", "127.0.0.1"], "MATLAB SG: 인수 오류"),
             ("help", ["--help"], "MATLAB SG: 사용법"))
    for name, args, title in cases:
        sg = Sg(exe, args)
        dialog = sg.wait_window(title, limit=60)
        time.sleep(1.0)
        titles = sg.titles()
        shot = screenshot(dialog[0], os.path.join(outdir, "args-%s.png" % name)) if dialog else "알림 창 없음"
        heard = listening()
        appeared = round(time.perf_counter() - sg.t0, 2)
        closed = sg.close(dialog[0]) if dialog else (None, None)
        if not dialog:
            sg.kill()
        out("args_" + name, args=args, dialog=bool(dialog), windows=titles, sg_window=any(TITLE in t for t in titles),
            listening=heard, checked_at_s=appeared, close_s=closed[0], exit_code=closed[1], screenshot=shot)
        time.sleep(1.0)


def main():
    exe, outdir, repo = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]), os.path.abspath(sys.argv[3])
    os.makedirs(outdir, exist_ok=True)
    out("start", exe_bytes=os.path.getsize(exe), steps=sys.argv[4:], listening=listening(),
        runtime_on_fresh_path=[p for p in fresh_env()["PATH"].split(";") if "runtime" in p.lower() and "matlab" in p.lower()] != [],
        runtime_on_this_shell_path=[p for p in os.environ["PATH"].split(";") if "runtime" in p.lower() and "matlab" in p.lower()] != [])
    steps = {"startup": step_startup, "rate": step_rate, "badbind": step_badbind, "args": step_args}
    for name in sys.argv[4:]:
        steps[name](exe, outdir, repo)
    out("end", listening=listening())


if __name__ == "__main__":
    main()
