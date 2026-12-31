"""끝에서 끝까지 이어 재는 스크립트: 모의 보드 -> ref_server.py -> PC 자리(이 스크립트).

  fw_board.py --ICD--> ref_server.py --SPF1--> e2e_check.py

프로그램 셋이 각각 다른 프로세스로, 한 기기 안(127.0.0.1)의 빈 포트에서 돈다. 입력은 모의 보드의 합성 톤이다.
실제 보드도, 기기 사이의 랜선도 아니다. 단위 시험이 아니라서 unittest가 고르지 않는다(이름이 test_로 시작하지 않음).

  python sw/shared/spec/tests/e2e_check.py --seconds 20 --runs 4 --output output/spec-link/e2e.json
  python3 sw/shared/spec/tests/e2e_check.py --compute gpu --fs 25600000 --seconds 60 --runs 4      # 젯슨

한 번마다 "E2E n/N PASS|FAIL ..." 한 줄을 내고, 첫 번째(준비 실행)를 뺀 값을 끝에 모아 적는다. 모두 통과하면 0, 아니면 1.
"""
import argparse
import json
import os
import platform
import socket
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC_DIR = os.path.abspath(os.path.join(HERE, ".."))
GPU_DIR = os.path.abspath(os.path.join(SPEC_DIR, "..", "..", "jetson", "spec-gpu"))
FW_BOARD = os.path.join(SPEC_DIR, "..", "sdrp", "fw_board.py")
sys.path.insert(0, SPEC_DIR)
import specframe  # noqa: E402

LOOPBACK = "127.0.0.1"
TONE_DBFS = 20.0 * np.log10(1024.0 / 2048.0)      # 모의 보드의 RX1: 진폭 1024, 주파수 +fs/16


def spawn(*command):
    return subprocess.Popen([sys.executable] + list(command), stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def port_of(process, word):
    """프로그램이 포트를 열었다고 적는 줄에서 포트 번호를 읽는다."""
    line = process.stderr.readline().decode("utf-8", "replace")
    if not line.startswith(word):
        raise RuntimeError("{}로 시작하는 줄이 아님: {}".format(word, line + process.stderr.read().decode("utf-8", "replace")))
    return line.split("port=")[1].split()[0]


def summary_of(process, word):
    out = process.communicate(timeout=30)[0].decode("utf-8", "replace")
    return json.loads(out.split(word + " ", 1)[1].splitlines()[0])


def kilobytes(path, name):
    """/proc의 표에서 name의 값(kB). 그런 파일이 없으면(Windows) None."""
    try:
        with open(path) as f:
            return next(int(line.split()[1]) for line in f if line.startswith(name + ":"))
    except (OSError, StopIteration):
        return None


def stats(values, digits=3):
    """중앙값, 95번째 백분위수, 최댓값."""
    return {"median": round(float(np.median(values)), digits),
            "p95": round(float(np.percentile(values, 95)), digits), "max": round(float(np.max(values)), digits)}


def run_once(args):
    available = [kilobytes("/proc/meminfo", "MemAvailable")]      # 앞의 것이 프로그램들을 띄우기 전
    peak_memory = None
    board = spawn(FW_BOARD, "--bind", LOOPBACK, "--port", "0", "--once")
    server = spawn(os.path.join(SPEC_DIR, "ref_server.py"), "--board-port", port_of(board, "ICD_LISTEN"),
                   "--pc-port", "0", "--compute", args.compute, "--fc", str(args.fc), "--fs", str(args.fs), "--nfft", str(args.nfft),
                   "--overlap", str(args.overlap), "--period-ms", str(args.period_ms), "--pkt-samples", str(args.pkt_samples),
                   "--duration", str(args.seconds + 2.0))
    sock = socket.create_connection((LOOPBACK, int(port_of(server, "SPEC_LISTEN"))), 5.0)
    parser, got = specframe.Parser(), []              # got: (받은 시각, Header, 봉우리 칸 둘, 봉우리 크기 둘)
    try:
        while True:
            data = sock.recv(1 << 16)
            if not data:
                break
            now = time.perf_counter()
            for header, avg, peak in parser.feed(data):
                if header.n_traces:
                    bins = (int(np.argmax(avg)), int(np.argmax(peak)))
                    got.append((now, header, bins, (float(avg[bins[0]]), float(peak[bins[1]]))))
                    if len(got) % 20 == 0:
                        available.append(kilobytes("/proc/meminfo", "MemAvailable"))
                        peak_memory = kilobytes("/proc/{}/status".format(server.pid), "VmHWM") or peak_memory
    finally:
        sock.close()
    sent = summary_of(server, "SPECREF")
    from_board = summary_of(board, "FWBOARD")

    # 첫 결과를 받은 때부터 seconds초. 받은 장 수와 바이트를 이 시간으로 나눈다.
    window = [m for m in got if 0.0 < m[0] - got[0][0] <= args.seconds]
    headers = [m[1] for m in got]
    message_bytes = specframe.HEADER.size + specframe.body_len(headers[0])
    want_bin = args.nfft // 2 + args.nfft // 16
    levels = [level for m in got for level in m[3]]
    result = {
        "results": len(window), "results_per_s": round(len(window) / args.seconds, 3),
        "bytes_per_s": round(len(window) * message_bytes / args.seconds, 1), "message_bytes": message_bytes,
        "interval_ms": stats(1000.0 * np.diff([m[0] for m in window])),
        "lateness_ms": stats([m[1].lateness_us / 1000.0 for m in window]),
        "frames_per_s": round(sum(m[1].frames for m in window) / args.seconds, 1),
        "peak_hz": args.fc + (got[0][2][0] - args.nfft // 2) * args.fs / float(args.nfft),
        "peak_dbfs": [round(min(levels), 4), round(max(levels), 4)],
        "server": sent, "server_exit": server.returncode,
        "server_cpu_cores": round(sent["cpu_s"] / sent["elapsed_s"], 3), "server_peak_rss_kb": peak_memory,
        "available_kb": {"before": available[0], "min": None if available[0] is None else min(available)},
        "board_max_backlog_bytes": from_board["max_backlog_bytes"], "board_end": from_board["end"],
    }
    checks = {
        "초당 장 수가 {:g} ± 1".format(1000.0 / args.period_ms):
            abs(result["results_per_s"] - 1000.0 / args.period_ms) <= 1.0,
        "빠진 샘플, 버린 샘플, 순서 오류 0":
            (sent["samples_lost"], sent["samples_dropped"], sent["seq_errors"]) == (0, 0, 0),
        # 모의 보드는 받는 쪽이 느려도 샘플을 버리지 않고 기다렸다 몰아 보낸다. 그래서 "빠진 샘플 0"만으로는 받기가
        # 따라갔다고 할 수 없고, 실제 보드의 링(64 MiB)이 넘칠 만큼 밀렸는지를 함께 본다.
        "보드에 밀린 양이 링(64 MiB)보다 작음": not from_board["ring_would_overflow"],
        "받은 결과의 순번이 이어짐": all(b.seq == a.seq + 1 for a, b in zip(headers, headers[1:])),
        "모든 결과에서 계산한 프레임 = 받은 샘플로 셈한 수":
            all(h.frames_done == (h.samples_in - h.nfft) // h.hop + 1 for h in headers),
        "봉우리가 +fs/16, -6.02 dBFS (± 0.05 dB)":
            all(m[2] == (want_bin, want_bin) for m in got) and max(abs(v - TONE_DBFS) for v in levels) <= 0.05,
        "끝낼 때 STOP을 보내고 0으로 끝남": from_board["end"] == "stop" and server.returncode == 0,
        "요청한 장치로 계산함": all(bool(h.flags & specframe.FLAG_GPU) == (args.compute == "gpu") for h in headers),
    }
    if args.nfft <= 4096:
        checks["1 MB/s 미만"] = result["bytes_per_s"] < 1e6
    result["failed"] = [name for name, passed in checks.items() if not passed]
    result["checks"] = len(checks)
    return result


def source_version():
    """이 파일이 든 저장소의 커밋. 고친 채로 재면 "+수정됨"을 붙인다."""
    def git(*command):
        return subprocess.check_output(("git", "-C", HERE) + command, stderr=subprocess.DEVNULL).decode("utf-8").strip()
    try:
        dirty = git("status", "--porcelain", "--", SPEC_DIR, GPU_DIR, os.path.dirname(os.path.abspath(FW_BOARD)))
        return git("rev-parse", "--short", "HEAD") + ("+수정됨" if dirty else "")
    except (OSError, subprocess.CalledProcessError):
        return "모름"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--compute", default="cpu", choices=("cpu", "gpu"), help="ref_server.py의 --compute")
    p.add_argument("--fc", type=int, default=2437000000)
    p.add_argument("--fs", type=int, default=2560000)
    p.add_argument("--nfft", type=int, default=4096)
    p.add_argument("--overlap", type=int, default=50)
    p.add_argument("--period-ms", type=float, default=50.0)
    p.add_argument("--pkt-samples", type=int, default=65536, help="DATA 하나의 샘플 수")
    p.add_argument("--seconds", type=float, default=20.0)
    p.add_argument("--runs", type=int, default=4, help="첫 번째는 준비 실행이라 모은 값에서 뺀다")
    p.add_argument("--output", default="", help="JSON을 저장할 파일")
    p.add_argument("--commit", default="", help="소스의 커밋. git 저장소가 없는 젯슨에서 적어 준다")
    args = p.parse_args(argv)
    record = {"command": vars(args), "commit": args.commit or source_version(), "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "python": platform.python_version(), "numpy": np.__version__, "system": platform.platform(),
              "machine": platform.machine(), "input": "fw_board.py 합성 톤, 한 기기 안(127.0.0.1)", "runs": []}
    for index in range(args.runs):
        result = run_once(args)
        record["runs"].append(result)
        print("E2E {}/{} {} {:.2f}장/s {:.3f} MB/s 간격 {}ms 늦음 {}ms 봉우리 {:.3f} MHz {} dBFS 보드에 밀린 양 {:.2f} MB "
              "대기열 {}/{} CPU 코어 {:.2f}개{}".format(
            index + 1, args.runs, "FAIL" if result["failed"] else "PASS", result["results_per_s"],
            result["bytes_per_s"] / 1e6, result["interval_ms"], result["lateness_ms"], result["peak_hz"] / 1e6,
            result["peak_dbfs"], result["board_max_backlog_bytes"] / 1e6, result["server"]["queue_max"],
            result["server"]["queue_blocks"], result["server_cpu_cores"],
            " 실패: " + "; ".join(result["failed"]) if result["failed"] else ""))
        sys.stdout.flush()
    if args.output:
        folder = os.path.dirname(os.path.abspath(args.output))
        if not os.path.isdir(folder):
            os.makedirs(folder)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=1)
    measured = record["runs"][1:]
    if measured:
        print("준비 실행을 뺀 {}번: 초당 장 수 {}, 버린 샘플 {}, 커밋 {}".format(
            len(measured), [r["results_per_s"] for r in measured],
            sum(r["server"]["samples_dropped"] for r in measured), record["commit"]))
    return 1 if any(r["failed"] for r in record["runs"]) else 0


if __name__ == "__main__":
    sys.exit(main())
