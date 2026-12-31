"""끝에서 끝까지 이어 재는 스크립트: 모의 보드 -> 보내는 프로그램 -> PC 화면 프로그램(창 없이).

  fw_board.py --ICD--> ref_server.py --SPF1--> python -m specui --no-gui

프로그램이 각각 다른 프로세스로, 한 기기 안(127.0.0.1)의 빈 포트에서 돈다. 입력은 모의 보드의 합성 톤이다. 젯슨도
실제 보드도 아니다. 봉우리는 같은 모의 보드를 젯슨 표시기(python -m iqviewer --no-gui)로 받은 값과 견준다.
단위 시험이 아니라서 unittest가 고르지 않는다(이름이 test_로 시작하지 않음).

  python sw/host/spectrum-ui/tests/e2e_ui.py --seconds 20 --runs 4 --output output/spectrum-ui/e2e.json

한 번마다 "E2E n/N PASS|FAIL ..." 한 줄을 낸다. 첫 번째는 준비 실행이다. 모두 통과하면 0, 아니면 1.
"""
import argparse
import json
import os
import platform
import subprocess
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
SPEC_DIR = os.path.join(REPO, "sw", "shared", "spec")
VIEWER_DIR = os.path.join(REPO, "sw", "jetson", "iq-viewer")
USED = [os.path.join(HERE, ".."), SPEC_DIR, os.path.join(REPO, "sw", "shared", "sdrp"), VIEWER_DIR]
sys.path.insert(0, os.path.join(SPEC_DIR, "tests"))
from e2e_check import FW_BOARD, LOOPBACK, port_of, spawn, summary_of  # noqa: E402

LEVEL_TOLERANCE_DB = 0.05      # 표시기는 최근 8프레임, 이 길은 50 ms의 모든 프레임을 평균한다. 요약은 0.01 dB로 반올림


def viewer_tone(args):
    """같은 신호를 젯슨 표시기로 4초 받아 봉우리를 읽는다. -> {"offset_hz", "level_dbfs"}"""
    board = spawn(FW_BOARD, "--bind", LOOPBACK, "--port", "0", "--once")
    viewer = spawn("-m", "iqviewer", "--no-gui", "--preset", "board", "--host", LOOPBACK, "--port",
                   port_of(board, "ICD_LISTEN"), "--fc", str(args.fc), "--fs", str(args.fs), "--nfft", str(args.nfft),
                   "--duration", "4")
    tone = summary_of(viewer, "SUMMARY")["tones"][0]
    board.communicate(timeout=30)
    return {"offset_hz": tone["offset_hz"], "level_dbfs": tone["level_dbfs"]}


def run_once(args, reference):
    board = spawn(FW_BOARD, "--bind", LOOPBACK, "--port", "0", "--once")
    server = spawn(os.path.join(SPEC_DIR, "ref_server.py"), "--board-port", port_of(board, "ICD_LISTEN"),
                   "--pc-port", "0", "--fc", str(args.fc), "--fs", str(args.fs), "--nfft", str(args.nfft),
                   "--overlap", str(args.overlap), "--period-ms", str(args.period_ms),
                   "--duration", str(args.seconds + 5.0))
    ui = spawn("-m", "specui", "--no-gui", "--host", LOOPBACK, "--port", port_of(server, "SPEC_LISTEN"),
               "--duration", str(args.seconds))
    result = summary_of_ui(ui, args.seconds)
    sent = summary_of(server, "SPECREF")
    from_board = summary_of(board, "FWBOARD")
    result.update(server=sent, server_exit=server.returncode, ui_exit=ui.returncode,
                  board_max_backlog_bytes=from_board["max_backlog_bytes"])
    want = 1000.0 / args.period_ms
    checks = {
        "초당 장 수가 {:g} ± 1".format(want): abs(result["results_per_s"] - want) <= 1.0,
        "못 받은 결과, 다시 접속, 형식 오류 없음":
            (result["missed"], result["restarts"], result["connects"], result["format_errors"]) == (0, 0, 1, 0),
        "빠진 샘플 0": (sent["samples_lost"], sent["samples_dropped"], sent["seq_errors"]) == (0, 0, 0),
        "보드에 밀린 양이 링(64 MiB)보다 작음": not from_board["ring_would_overflow"],
        "모든 결과에서 계산한 프레임 = 받은 샘플로 셈한 수": result["frames_match"],
        "봉우리가 표시기의 값과 맞음(같은 칸, ± {} dB)".format(LEVEL_TOLERANCE_DB):
            all(result[name]["offset_hz"] == reference["offset_hz"]
                and abs(result[name]["level_dbfs"] - reference["level_dbfs"]) <= LEVEL_TOLERANCE_DB
                for name in ("avg_peak", "max_peak")),
        "끝나는 값 0": (ui.returncode, server.returncode) == (0, 0),
    }
    if args.nfft <= 4096:
        checks["1 MB/s 미만"] = result["bytes_per_s"] < 1e6
    result["failed"] = [name for name, passed in checks.items() if not passed]
    result["checks"] = len(checks)
    return result


def summary_of_ui(ui, seconds):
    out, err = ui.communicate(timeout=seconds + 30.0)
    text = out.decode("utf-8", "replace")
    if "SPECUI " not in text:
        raise RuntimeError("specui의 요약이 없음: " + text + err.decode("utf-8", "replace"))
    return json.loads(text.split("SPECUI ", 1)[1].splitlines()[0])


def source_version():
    """저장소의 커밋. 쓰는 폴더에 커밋하지 않은 것이 있으면 "+수정됨"을 붙인다."""
    def git(*command):
        return subprocess.check_output(("git", "-C", REPO) + command).decode("utf-8").strip()
    return git("rev-parse", "--short", "HEAD") + ("+수정됨" if git("status", "--porcelain", "--", *USED) else "")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fc", type=int, default=2437000000)
    p.add_argument("--fs", type=int, default=2560000)
    p.add_argument("--nfft", type=int, default=4096)
    p.add_argument("--overlap", type=int, default=50)
    p.add_argument("--period-ms", type=float, default=50.0)
    p.add_argument("--seconds", type=float, default=20.0)
    p.add_argument("--runs", type=int, default=4, help="첫 번째는 준비 실행")
    p.add_argument("--output", default="", help="JSON을 저장할 파일")
    args = p.parse_args(argv)
    os.environ["PYTHONIOENCODING"] = "utf-8"
    os.environ["PYTHONPATH"] = os.pathsep.join((os.path.join(HERE, ".."), VIEWER_DIR))
    reference = viewer_tone(args)
    print("표시기의 봉우리: {}".format(reference))
    record = {"command": vars(args), "commit": source_version(), "started": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "python": platform.python_version(), "numpy": np.__version__, "system": platform.platform(),
              "machine": platform.machine(), "input": "fw_board.py 합성 톤, 한 기기 안(127.0.0.1)",
              "viewer_tone": reference, "runs": []}
    for index in range(args.runs):
        result = run_once(args, reference)
        record["runs"].append(result)
        print("E2E {}/{} {} {:.2f}장/s {:.3f} MB/s 간격 {}ms 늦음 {}ms 평균 {} 순간 최대 {} 보드에 밀린 양 {:.2f} MB{}".format(
            index + 1, args.runs, "FAIL" if result["failed"] else "PASS", result["results_per_s"],
            result["bytes_per_s"] / 1e6, result["interval_ms"], result["lateness_ms"], result["avg_peak"],
            result["max_peak"], result["board_max_backlog_bytes"] / 1e6,
            " 실패: " + "; ".join(result["failed"]) if result["failed"] else ""))
        sys.stdout.flush()
    if args.output:
        os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            json.dump(record, f, ensure_ascii=False, indent=1)
    print("커밋 {}".format(record["commit"]))
    return 1 if any(r["failed"] for r in record["runs"]) else 0


if __name__ == "__main__":
    sys.exit(main())
