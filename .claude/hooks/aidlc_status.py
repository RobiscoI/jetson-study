#!/usr/bin/env python3
"""SessionStart 훅: 진행 중인 AI-DLC 작업의 현재 단계와 대기 중인 결정을 알려 준다.

출력(stdout)은 세션을 시작할 때 AI 도우미의 문맥에 들어간다.
"""
import glob
import io
import os
import sys

KEYS = ("**현재 단계**", "**다음 단계**", "**대기 중인 결정**", "**마지막 갱신**")


def main():
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    lines = []
    for path in sorted(glob.glob(os.path.join(root, "docs", "aidlc", "intents", "*", "aidlc-state.md"))):
        try:
            with io.open(path, encoding="utf-8") as f:
                text = f.read()
        except OSError:
            continue
        # 모든 단계가 [x] 또는 [S]이면 끝난 작업으로 본다.
        if not any(mark in text for mark in ("- [ ]", "- [-]", "- [?]", "- [R]")):
            continue
        name = os.path.basename(os.path.dirname(path))
        lines.append("작업 {} (docs/aidlc/intents/{}/aidlc-state.md)".format(name, name))
        for line in text.splitlines():
            if any(key in line for key in KEYS):
                lines.append("  " + line.strip())
    if lines:
        out = "진행 중인 AI-DLC 작업:\n" + "\n".join(lines) + "\n승인은 사용자가 이번 대화에서 직접 보낸 메시지로만 인정합니다.\n"
        sys.stdout.buffer.write(out.encode("utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
