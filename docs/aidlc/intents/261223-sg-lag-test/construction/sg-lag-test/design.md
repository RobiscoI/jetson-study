# 작업 단위 설계: sg-lag-test

프로필 `bugfix`라 3.1, 3.2는 하지 않는다. 요구사항은 `inception/requirements.md`, 원인은 `inception/reverse-engineering.md`에 있다.

## 3.3 구현 계획

### 바꿀 파일

- [x] `sw/host/matlab-sg/tests/tVirtualBoard.m`의 `readRawFor`(FR-01): `poll()` 앞뒤의 `raw.ReceivedBytes`를 견주어, 받은 바이트가 있으면 쉬지 않고 다시 읽고 없을 때만 `pause(0.002)`로 쉰다. 머리 주석도 그에 맞게 고친다. 다른 함수는 바꾸지 않는다

  ```matlab
  while toc(began) - before < 0.05
      had = raw.ReceivedBytes;
      st = tVirtualBoard.absorb(st, raw.poll());
      if raw.ReceivedBytes == had
          pause(0.002);
      end
  end
  ```

  - 받은 메시지 수가 아니라 받은 바이트로 가른다. `sentSamplesAreWhatTheSystemTook`처럼 DATA 하나가 약 1 MB이면 `poll()`이 바이트를 읽고도 완전한 메시지를 돌려주지 않는 때가 많기 때문이다
  - `step()`을 50 ms마다 부르는 바깥 틀은 그대로다. 안쪽 반복은 지금처럼 50 ms가 지나면 끝난다
  - 진단(`reverse-engineering.md` 5절의 D-drain)에서 같은 가름으로 읽었다
- [x] `sw/host/matlab-sg/README.md` "시험" 절의 알려진 실패 문단(FR-04): 3.5의 결과가 나온 뒤에 고쳐 씀
- 바꾸지 않는 것(NFR-01): `VirtualBoard.m`, `SgApp`, `tests/helpers/RawClient.m`, `tests/tSgApp.m`

### 시험 방법

실행 위치는 PC(RTX 노트북), MATLAB `-batch`, 입력은 합성, 주소는 127.0.0.1이다. 실행 묶음과 로그는 `output/run-111/`에 두고 커밋하지 않는다. 다른 창이 MATLAB을 쓰는 동안에는 돌리지 않고, 시작 전에 다른 창에 알리고 PC의 남은 메모리와 CPU를 본다.

- [x] 빨강(3.4, 고치기 전 코드): 한 번의 MATLAB 실행에서 `pause(0.002)` 40번(첫 번 제외)을 재고 → `noLossAfterLag` 3번 → `pause(0.002)` 다시 잼. 기대: `pause`가 거친 실행이면 3번 모두 "15초 안에 따라잡음"만 실패. `pause`가 고와서 통과하면 그대로 적는다(그때는 고친 뒤의 결과가 거친 조건을 확인하지 못한다, 가정 A-03)
- [x] 초록(3.4, 고친 코드): 같은 방법으로 `noLossAfterLag` 5번. 기대: 5번 모두 통과. 시험이 남기는 "따라잡는 데 n s"를 모아 횟수, 중앙값, 95번째 백분위수를 적는다(FR-01, NFR-02)
- [x] 초록(3.4): `tVirtualBoard` 전체 한 번(FR-02의 앞부분). `sentSamplesAreWhatTheSystemTook`의 결과를 따로 적는다
- [x] 3.5: 단위 시험 전체 284개 한 번(FR-02). `tSgApp/lagLineAppearsAndClears`만 5번(FR-03, 기록만)
- [x] 3.5: `git diff --stat`으로 바뀐 파일을 확인(NFR-01)
- [x] 3.5: README 문단을 고쳐 쓰고(FR-04) `result-reviewer`로 기록을 검토

### 요구사항 연결

| 요구사항 | 바꿀 곳 | 시험 |
| --- | --- | --- |
| FR-01 | `readRawFor` | 빨강 3번, 초록 5번 |
| FR-02 | 같음 | `tVirtualBoard` 전체, 단위 시험 전체 |
| FR-03 | 없음 | `lagLineAppearsAndClears` 5번(기록만) |
| FR-04 | README 문단 | 문서 검토 |
| NFR-01 | — | `git diff --stat` |
| NFR-02 | — | 초록 5번의 따라잡는 시간 |

### 승인

- **승인한 사람**: 사전 지시로 적용(사용자, 2026-12-23 23:48 무렵 "권장안으로 새벽 3시까지 진행할 부분 진행해줘"). 2027-01-02에 사용자가 고침을 받아들임
- **승인일**: 2027-01-02(사전 지시로 적용한 날은 2026-12-23)

### 결과

계획대로 했다(2026-12-24 00:41–00:54). 결과는 `../build-and-test.md`에 있다. 계획과 달라진 것은 둘이다: `lagLineAppearsAndClears`를 6번씩 두 번 돌렸고(첫 실행의 첫 번 실패가 되풀이되는지 보려고), 초록의 6번은 첫 번을 준비 실행으로 두었다.
