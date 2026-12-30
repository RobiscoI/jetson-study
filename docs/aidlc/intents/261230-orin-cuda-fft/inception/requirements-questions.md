# 2.2 요구사항 분석 질문

<!--
각 질문의 [Answer]: 뒤에 선택지 문자를 적거나 답을 직접 씁니다.
맞는 선택지가 없으면 X를 고르고 내용을 적습니다.
AI는 답이 빈 질문을 추측으로 채우지 않습니다.
-->

## Q1. 작업용 PC에 PyQt5와 pyqtgraph를 설치해도 되나

작업용 PC의 Python(3.12)에는 PyQt5와 pyqtgraph가 없다(2026-12-30 확인). PC 화면(FR-11)을 지금 표시기의 그래프 코드로 만들려면 둘이 필요하다. 2026-12-07에 numpy를 같은 방법으로 설치한 적이 있다.

- A. AI 도우미가 `python -m pip install --user PyQt5 pyqtgraph`를 실행한다. 설치한 판을 `docs/environment.md`에 적는다. 판은 `pc-ui`의 3.3에서 Orin의 것(PyQt5 5.15.6, pyqtgraph 0.12.4)에 가깝고 이 PC의 Python·numpy에서 도는 조합으로 정한다 (권장)
- B. 사용자가 직접 설치한다(AI 도우미는 명령만 안내)
- C. 설치하지 않는다. PC 화면을 다른 방법(MATLAB 앱 등)으로 만든다(Q2를 다시 정함)
- X. 기타 (직접 작성)

[Answer]: A (2026-12-30 사용자: "승인". 승인을 물은 문단에 "Q1은 A로, 제가 작업용 PC에 PyQt5와 pyqtgraph를 pip로 설치해도 될지"가 함께 있었고 그 답으로 읽음)
