"""젯슨 IQ 표시기. 팀 SDR ICD v1.0의 PC 역할로 보드(가상 보드 포함)에 접속해 IQ를 받아 그린다.

Python 3.6.9, numpy 1.13.3에서 동작해야 한다(젯슨 나노 2GB, Ubuntu 18.04).
패킷 처리는 공통 모듈 sw/shared/sdrp/sdrp.py를 쓴다.
"""
import os
import sys


def _find_sdrp():
    """공통 모듈 폴더를 찾아 import 경로에 넣는다. 환경 변수 SDRP_PATH가 있으면 그 폴더를 먼저 본다."""
    here = os.path.dirname(os.path.abspath(__file__))
    candidates = [os.environ.get("SDRP_PATH", ""),
                  os.path.join(here, "..", "..", "..", "shared", "sdrp")]
    for folder in candidates:
        if folder and os.path.isfile(os.path.join(folder, "sdrp.py")):
            folder = os.path.abspath(folder)
            if folder not in sys.path:
                sys.path.insert(0, folder)
            return folder
    raise ImportError("sdrp.py를 찾을 수 없습니다. sw/shared/sdrp 폴더를 함께 옮겼는지 확인하거나 "
                      "환경 변수 SDRP_PATH에 그 폴더를 적으세요.")


SDRP_DIR = _find_sdrp()
