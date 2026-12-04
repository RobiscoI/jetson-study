#!/usr/bin/env python3
"""PostToolUse 훅 (Write|Edit): 방금 고친 파일을 검사한다.

1. sw/jetson/ 아래의 .py 파일: 젯슨과 같은 Python 3.6.9(WSL Ubuntu-18.04)로 문법을 확인한다.
   WSL을 쓸 수 없으면 PC Python의 ast.parse(feature_version=(3, 6))로 대신 확인한다.
2. 모든 텍스트 파일: 개인 PC의 절대경로가 들어갔는지 확인한다.

문제가 있으면 stderr에 이유를 적고 종료 코드 2로 끝낸다(AI 도우미에게 전달됨).
"""
import ast
import json
import os
import re
import subprocess
import sys

WSL_DISTRO = "Ubuntu-18.04"
WSL_CHECKER = (
    "import ast, sys\n"
    "path = sys.argv[1]\n"
    "try:\n"
    "    ast.parse(open(path, 'rb').read(), path)\n"
    "except SyntaxError as e:\n"
    "    print('SYNTAX:%s:%s' % (e.lineno, e.msg))\n"
    "    sys.exit(1)\n"
    "print('OK:%d.%d.%d' % sys.version_info[:3])\n"
)
# 개인 PC의 절대경로로 보이는 문자열. 문서의 설명용 표기(<...>)는 제외한다.
ABS_PATH = re.compile(r"(?i)(?:[a-z]:[\\/]+users[\\/]+[^<\s\\/]+|/(?:mnt/)?[a-z]/users/[^<\s/]+|/home/[a-z_][a-z0-9_-]*/)")
TEXT_EXT = {".py", ".m", ".md", ".json", ".txt", ".sh", ".ps1", ".cpp", ".h", ".yml", ".yaml", ".tcl"}


def to_wsl_path(path):
    path = os.path.abspath(path).replace("\\", "/")
    m = re.match(r"^([A-Za-z]):/(.*)$", path)
    return "/mnt/{}/{}".format(m.group(1).lower(), m.group(2)) if m else None


def check_py36(path):
    """문제가 있으면 설명 문자열을, 없으면 None을 돌려준다."""
    wsl_path = to_wsl_path(path)
    if wsl_path:
        try:
            run = subprocess.run(
                ["wsl", "-d", WSL_DISTRO, "-e", "python3", "-", wsl_path],
                input=WSL_CHECKER.encode("utf-8"), stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, timeout=25)
            out = run.stdout.decode("utf-8", "replace").strip()
            if run.returncode == 0 and out.startswith("OK:3.6"):
                return None
            if run.returncode == 1 and out.startswith("SYNTAX:"):
                _, line, msg = out.split(":", 2)
                return "Python 3.6.9(WSL)에서 문법 오류: {} 줄 {}: {}".format(path, line, msg)
        except (OSError, subprocess.TimeoutExpired):
            pass
    # WSL을 쓸 수 없을 때: PC Python으로 3.6 문법만 대략 확인한다.
    try:
        with open(path, "rb") as f:
            ast.parse(f.read(), path, feature_version=(3, 6))
    except SyntaxError as e:
        return "Python 3.6 문법 오류(PC에서 대략 확인): {} 줄 {}: {}".format(path, e.lineno, e.msg)
    return None


def check_abs_path(path):
    try:
        with open(path, encoding="utf-8") as f:
            for number, line in enumerate(f, 1):
                m = ABS_PATH.search(line)
                if m:
                    return "개인 PC의 절대경로로 보이는 내용: {} 줄 {}: {}".format(path, number, m.group(0))
    except (OSError, UnicodeDecodeError):
        return None
    return None


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    tool_input = event.get("tool_input") or {}
    response = event.get("tool_response") or {}
    path = tool_input.get("file_path") or (response.get("filePath") if isinstance(response, dict) else None)
    if not path or not os.path.isfile(path):
        return 0
    norm = os.path.abspath(path).replace("\\", "/")
    ext = os.path.splitext(norm)[1].lower()
    problems = []
    if ext == ".py" and "/sw/jetson/" in norm:
        problems.append(check_py36(path))
    if ext in TEXT_EXT and "/.claude/hooks/" not in norm and "/archive/" not in norm:
        problems.append(check_abs_path(path))
    problems = [p for p in problems if p]
    if problems:
        sys.stderr.buffer.write(("\n".join(problems) + "\n").encode("utf-8"))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
