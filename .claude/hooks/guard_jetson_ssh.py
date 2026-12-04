#!/usr/bin/env python3
"""PreToolUse 훅 (Bash|PowerShell): 젯슨에 보내는 위험한 원격 명령을 막는다.

막는 것: ssh로 보내는 sudo, apt upgrade 계열, 시스템 pip install.
- sudo는 비밀번호가 필요해 사용자가 직접 실행한다.
- apt upgrade는 젯슨의 부트로더(QSPI)를 바꿀 수 있다.
- 시스템 pip install은 NVIDIA가 설치한 Python 패키지를 깨뜨릴 수 있다.
"""
import json
import re
import sys

REMOTE = re.compile(r"\b(ssh|ssh\.exe|plink)\b")
RULES = [
    (re.compile(r"\bsudo\b"), "젯슨의 sudo 명령은 사용자가 `ssh -t`로 접속해 직접 실행합니다. 실행할 명령을 안내하세요."),
    (re.compile(r"\bapt(-get)?\s+(-\S+\s+)*(upgrade|full-upgrade|dist-upgrade)\b"), "젯슨에서 apt upgrade 계열은 실행하지 않습니다(부트로더가 바뀔 수 있음)."),
    (re.compile(r"\bpip3?\s+install\b"), "젯슨의 시스템 Python에 pip install을 하지 않습니다. 승인된 패키지만 .deb로 옮겨 설치합니다."),
]


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return 0
    command = (event.get("tool_input") or {}).get("command") or ""
    if not REMOTE.search(command):
        return 0
    for pattern, reason in RULES:
        if pattern.search(command):
            json.dump({"hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                "permissionDecisionReason": reason,
            }}, sys.stdout, ensure_ascii=True)
            return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
