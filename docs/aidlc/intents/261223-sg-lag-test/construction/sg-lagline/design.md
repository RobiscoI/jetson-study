# 작업 단위 설계: sg-lagline

2026-12-24에 더한 단위다. 프로필 `bugfix`라 3.1, 3.2는 하지 않는다. 요구사항은 `inception/requirements.md`의 FR-05–07, 원인은 `inception/reverse-engineering.md` 7절에 있다.

## 3.3 구현 계획

### 바꿀 파일

- [x] `sw/host/matlab-sg/tests/tSgApp.m`의 `lagLineAppearsAndClears`(FR-05): 처음 읽는 시간을 `tc.collect(raw, 1.0)`에서 `tc.collect(raw, 4.0)`으로 바꾸고 까닭을 주석으로 적는다. 판정 문장과 그 뒤의 순서는 그대로다
- [x] 같은 파일의 `connectRaw`와 `connect`(FR-06): 접속을 기다리는 시간을 3초에서 10초로. `waitUntil`은 조건이 맞으면 바로 지나가므로 평소의 시험 시간은 늘지 않는다
- [x] `sw/host/matlab-sg/README.md`(FR-07): "알려진 제한"에 전송 시작 때의 빈틈 한 항목, "시험" 절의 밀림 시험 문단을 고친 내용으로
- 바꾸지 않는 것: 제품 코드(`SgApp.m`, `VirtualBoard.m`, `+sgapp/`), `tests/helpers/`

### 시험 방법

실행 위치는 PC(RTX 노트북), MATLAB `-batch`, 입력은 합성, 주소는 127.0.0.1이다. 도구와 로그는 `output/run-112/`(커밋하지 않음). 새 MATLAB 하나에서 시험을 2번씩 돌린다(`frun.sh`).

- [x] 빨강(고치기 전): 새 MATLAB 3번(`red-1`–`-3`, 01:21–01:24에 함). 3.5의 두 번(`output/run-111/lagline-1.log`, `-2.log`)도 같은 원래 시험이다
- [x] 초록(고친 뒤): 새 MATLAB 5번, 2번씩. 기대: 10번 모두 "읽는 동안에는 밀림 없음"과 "접속을 받지 못함"이 없음. `nonExistentField` 오류나 MATLAB의 비정상 종료가 나오면 따로 세고 그 번은 판정에서 뺀다(앞 작업이 따로 다루기로 한 MATLAB 쪽 결함)
- [x] `tSgApp` 40개 전체 한 번(FR-06)
- [x] `git diff --stat -- sw/`으로 바뀐 파일 확인, `result-reviewer`로 기록 검토

### 요구사항 연결

| 요구사항 | 바꿀 곳 | 시험 |
| --- | --- | --- |
| FR-05 | `lagLineAppearsAndClears`의 처음 읽는 시간 | 빨강 3번(새 MATLAB), 초록 5번(새 MATLAB) |
| FR-06 | `connectRaw`, `connect`의 기다리는 시간 | 초록 10번, `tSgApp` 전체 |
| FR-07 | README | 문서 검토 |

### 승인

- **승인한 사람**: 사전 지시로 적용(사용자, 2026-12-24 00:40 무렵 "새벽 5시까지 권장안으로 진행해"). 2027-01-02에 사용자가 FR-05의 고침(4초 뒤에 봄)을 받아들이고, 같은 날 4.3 승인에서 FR-06의 10초를 확인함
- **승인일**: 2027-01-02(사전 지시로 적용한 날은 2026-12-24)

### 결과

계획대로 했다(2026-12-24 01:21–01:35). 결과는 `../build-and-test.md`의 "덧붙임: 단위 `sg-lagline`"에 있다. 빨강은 계획을 쓰기 직전에 돌렸다(고치기 전 코드, 01:21–01:24).

