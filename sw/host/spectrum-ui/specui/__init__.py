"""PC 스펙트럼 화면. 젯슨이 계산해 보낸 결과(SPF1)를 받아 그린다. 젯슨에는 아무것도 보내지 않는다.

형식은 docs/interface.md "스펙트럼 결과 (젯슨 → PC)". PC(Python 3.12, PyQt5, pyqtgraph)에서 돈다.
형식을 읽는 코드(sw/shared/spec/specframe.py)와 그리는 코드(sw/jetson/iq-viewer/iqviewer)는 저장소에 있는 것을
그대로 가져다 쓴다. 그래서 저장소의 폴더 구성이 그대로 있어야 한다.
"""
import os
import sys

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))


def _use(folder, probe):
    """저장소 안의 폴더를 import 경로에 넣는다. probe가 없으면 무엇이 없는지 알 수 있는 오류를 낸다."""
    path = os.path.join(REPO, *folder.split("/"))
    if not os.path.isfile(os.path.join(path, *probe.split("/"))):
        raise ImportError("{}/{}를 찾을 수 없습니다. 저장소 전체가 있는 곳에서 실행하세요.".format(folder, probe))
    if path not in sys.path:
        sys.path.insert(0, path)


_use("sw/shared/spec", "specframe.py")
_use("sw/jetson/iq-viewer", "iqviewer/view.py")
