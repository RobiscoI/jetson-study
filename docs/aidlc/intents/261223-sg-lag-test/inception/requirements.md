# 요구사항: MATLAB 밀림 시험 noLossAfterLag 실패

## 배경과 목표

SG의 단위 시험 `tVirtualBoard/noLossAfterLag`가 "15초 안에 따라잡음"에서 실패한다. 원인은 시험의 읽는 쪽이다(`reverse-engineering.md` 5–6절): `readRawFor`가 `poll()` 한 번에 수신 버퍼 하나(65,536 B)만 읽고 `pause(0.002)`로 쉬는데, 이 `pause`가 약 15 ms 걸리면 받는 속도가 보드가 새로 만드는 속도와 거의 같아진다.

목표는 이 시험이 `pause`가 거친 실행에서도 통과하게 시험의 읽는 방법을 고치는 것이다. 제품 코드는 바꾸지 않는다.

고칠 방법과 범위는 `requirements-questions.md`의 답(Q1 A, Q2 A, Q3 A)을 따른다.

## 기능 요구사항

| ID | 요구사항 | 합격 기준 | 출처 |
| --- | --- | --- | --- |
| FR-01 | 시험의 읽는 함수 `readRawFor`가 읽은 것이 있으면 쉬지 않고 다시 읽고, 읽을 것이 없을 때만 `pause(0.002)`로 쉰다 | PC의 MATLAB `-batch`에서 `noLossAfterLag`를 5번 되풀이해 5번 모두 통과. 같은 MATLAB 실행의 앞뒤에서 `pause(0.002)`를 재어 함께 적는다. 고치기 전 코드가 같은 날 같은 방법으로 실패하는 것도 3번 본다 | Q1 A |
| FR-02 | 같은 함수를 쓰는 시험과 나머지 시험이 고친 뒤에도 통과한다 | `tVirtualBoard` 전체 통과(`sentSamplesAreWhatTheSystemTook` 포함). 단위 시험 전체 284개에서 고치기 전(2026-12-23 새벽: `noLossAfterLag` 1개 실패)보다 실패가 늘지 않음 | Q1 A |
| FR-03 | `tSgApp/lagLineAppearsAndClears`는 고치지 않고 돌려 보기만 한다 | 3.5에서 이 시험만 5번 돌려 통과·실패와 시험이 남기는 값(따라잡은 시간)을 기록. 합격·불합격을 매기지 않는다. 실패가 나오면 원인 분석을 더할지 사용자에게 묻는다 | Q2 A |
| FR-04 | `sw/host/matlab-sg/README.md`의 알려진 실패 문단을 고쳐 쓴다 | `noLossAfterLag`: 원인(시험의 읽는 방법), 고친 것, 3.5에서 확인한 범위. `lagLineAppearsAndClears`: 원인을 확인하지 못했고 실패할 수 있다는 것. 2026-12-07의 실패 기록(날짜, PC, 커밋)은 남김 | Q3 A |

## 성능·비기능 요구사항

| ID | 항목 | 목표 | 확인 방법 | 출처 |
| --- | --- | --- | --- | --- |
| NFR-01 | 바꾸는 범위 | `sw/host/matlab-sg/tests/tVirtualBoard.m`의 `readRawFor`와 `sw/host/matlab-sg/README.md`만. 제품 코드와 `tests/helpers/RawClient.m`은 그대로 | `git diff --stat` | Q1 A |
| NFR-02 | 따라잡는 시간 | 목표 값 없음(기록만). 시험의 기준은 지금처럼 15초 | `noLossAfterLag`가 남기는 "따라잡는 데 n s"를 횟수, 중앙값, 95번째 백분위수로 적음 | 가정 A-02 |

## 인터페이스

통신 형식은 바뀌지 않는다. `docs/interface.md`를 고칠 것이 없다.

## 범위에서 제외

- 제품 코드(`VirtualBoard.m`, `SgApp`)와 시험 도우미 `RawClient`
- `tSgApp/lagLineAppearsAndClears`의 원인 분석과 수정(FR-03은 돌려 보기만)
- `pause`가 어떤 조건에서 거칠어지는지 밝히는 것
- 작업용 PC에서의 확인(이 작업은 RTX 노트북에서만 잰다)
- 보드·젯슨에 올릴 것이 없어 4.1, 4.2는 하지 않는다

## 가정과 미해결 질문

| ID | 내용 | 상태 |
| --- | --- | --- |
| A-01 | FR-01의 되풀이 횟수를 고친 뒤 5번, 고치기 전 3번으로 한다(한 번이 통과하면 약 10초, 실패하면 약 25초) | 가정 (사전 지시로 적용, 사용자 확인 전) |
| A-02 | 따라잡는 시간에 목표 값을 두지 않는다. 진단에서는 같은 읽는 방법으로 0.49–0.55초였다 | 가정 (같음) |
| A-03 | FR-01의 `pause(0.002)` 중앙값이 10 ms를 넘는 실행에서 통과하면 "거친 조건에서 고쳐짐"으로 적는다. 잰 실행이 모두 고우면(10 ms 이하) "거친 조건에서는 확인하지 못함"으로 적는다 | 가정 (같음) |
| A-04 | FR-02의 "늘지 않음"은 같은 날 고친 뒤 한 번 돌린 결과를 2026-12-23 새벽의 결과와 견준다. `lagLineAppearsAndClears`가 전체 실행에서 실패하면 FR-03의 기록으로 넘긴다 | 가정 (같음) |
