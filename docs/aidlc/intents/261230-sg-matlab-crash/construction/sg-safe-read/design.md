# 작업 단위 설계: sg-safe-read

프로필 `bugfix`라 3.1, 3.2는 하지 않는다. 원인은 [`reverse-engineering.md`](../../inception/reverse-engineering.md), 요구사항은 [`requirements.md`](../../inception/requirements.md)에 있다.

## 3.3 구현 계획

### 한눈에

전송 중에 앞쪽 코드가 `statusSnapshot()`을 부르면, 앞쪽이 직접 읽지 않고 **SG의 `timer`에 부탁해 받아 온다.** `timer`는 다음 주기의 끝에서 상태를 계산해 상자에 한 번 담고 표시를 켠다. 앞쪽은 표시가 켜진 뒤에만 상자를 연다. 그때는 `timer`가 그 상자를 더 만지지 않으므로 겹칠 일이 없다.

부르는 쪽에서 달라지는 것은 하나다. 지금은 바로 돌아오지만, 고친 뒤에는 `timer` 한 주기(0.05초) 안팎을 기다린다.

### 피하는 방법 고르기 (A-04)

작업용 PC, MATLAB R2026b Update 1 `-batch`, SG 코드 없음, 신호 입력 없음, 2026-12-30 19:26–19:46, 결과 폴더 `output/run-134`(커밋하지 않음). 회차마다 새 MATLAB을 띄워 8초씩, 다섯 개까지 나란히 돌렸다. 1 ms `timer`가 구조체 속성을 읽어 고친 뒤 다시 넣는 동안 앞쪽이 쉬지 않고 읽는다. 읽는 법은 묶음마다 돌리기 전에 스크립트에 적었다.

| 방법 | 접근 위반 | 오류 | 판단 |
| --- | --- | --- | --- |
| 피하지 않음(대조) | 12번 중 11번 | 그중 3번은 끝나기 전에 `nonExistentField`도 남 | 거르기가 유효함 |
| 값이 바뀌지 않는 객체를 만들어 통째로 바꿔 끼움 | 6번 중 5번 | 0 | 버림 |
| `timer`를 멈추고 읽은 뒤 다시 켬 | 6번 중 0번 | 0 | 남음 |
| `timer`에 부탁해 상자로 받음 | 6번 중 0번 | 0 | 남음 |
| 같은 방법의 센 시험(`pause(0)`으로 기다림) | 6번 중 0번 | 0 | 남음 |

남은 둘 가운데 돌리기 전에 정한 순서로 골랐다.

1. 어디서 불러도 돌아오는가: 둘 다 된다. 부탁하는 방법은 다른 `timer`의 콜백 안에서 부르면 답이 오지 않아(콜백끼리는 겹치지 않음) 그때는 바로 계산하는 길이 따로 있어야 한다.
2. 전송을 멈추거나 흔들지 않는가: `timer`를 멈추는 방법은 읽을 때마다 전송이 끊기고 다시 켤 때 주기가 새로 시작된다. **부탁하는 방법은 그렇지 않아 이것을 고른다.**

**센 시험 하나는 시험이 되지 못했다.** 처음 만든 센 시험(쉬지 않고 표시만 읽으며 기다림)은 접근 위반이 없었지만 기다리는 동안 `timer`가 돌지 못해(8초에 3–10번) 1초 시간 초과만 났다. 읽는 법에는 "센 시험에서 나면 버린다"고 적었으나, 겹침을 시험하지 못한 것이라 근거에서 빼고 `pause(0)`으로 기다리게 고쳐 다시 돌렸다(위 표의 마지막 줄. `timer`가 회차마다 5,207–5,991번 돎). 왜 돌지 못했는지는 확인하지 못했다(같은 모양의 반복이 따로 떼면 막히지 않았고, `try` 안이어서도 아니었다). 설계에는 "기다릴 때 반드시 `pause`로 쉰다"로 반영한다.

**처음 정한 모양도 한 번 고쳤다.** 요청을 한 칸에 두고 0.5초를 한도로 두었더니, 기다리는 동안 다른 콜백이 또 상태를 부르는 경우에 안쪽 요청 89번 중 40번이 `timer`가 도는데도 한도로 빠졌다(기준 0). 그래서 요청을 사슬로 이어 `timer`가 모두 채우고, 한도는 지난 시간이 아니라 쉰 횟수로 센다. 같은 기준으로 다시 돌린 결과는 다음과 같다.

| 고친 모양의 시험 | 결과 |
| --- | --- |
| 쉬지 않고 되풀이해 부탁(10번) | 접근 위반 0, 오류 0, 한도로 빠짐 0(합계 14,020번 부탁) |
| 기다리는 동안 다른 콜백도 부탁(2번) | 바깥 282번, 안쪽 282번 모두 답을 받음 |
| 다른 `timer`의 콜백이 1초마다 0.6초씩 붙잡음(1번) | 100번 모두 답을 받음 |
| 콜백 안인 줄 모르고 기다림(1번) | 12번 모두 한도로 빠져 돌아옴. 첫 번을 뺀 11번의 중앙값 204 ms, 최대 206 ms |

콜백 안인지는 호출 순서(`dbstack`)에 MATLAB의 `timercb`가 있는지로 안다. 앞쪽, 단추 콜백, `afterEach` 콜백에서는 없었고 `timer`의 콜백과 `StopFcn`에서는 늘 있었다. `timer`의 콜백 안에서는 계산, `pause`, `drawnow` 어느 것으로 기다려도 다른 `timer`가 한 번도 돌지 않았으므로 그 안에서 바로 계산해도 겹치지 않는다.

### 바꿀 파일

- [ ] `sw/host/matlab-sg/+sgapp/StatusRequest.m`(새 파일): 요청 하나를 담는 상자. `Value`, `Error`, `Done`, `Next`(먼저 기다리던 요청)
- [ ] `sw/host/matlab-sg/SgApp.m`
  - `statusSnapshot()`: 아래 모양으로 바꾼다. 필드 설명은 그대로 두고 언제 계산한 값인지만 고쳐 쓴다

    ```matlab
    obj.mustBeOpen();
    if ~SgApp.inTimerCallback()
        r = sgapp.StatusRequest();
        r.Next = obj.Request;                   % 앞쪽만 쓰는 속성. timer는 읽기만 한다
        obj.Request = r;
        left = 쉴 횟수;                          % 40번(5 ms씩). 주기를 길게 준 때는 네 주기만큼
        while ~r.Done && left > 0 && SgApp.isRunning(ticker)
            pause(0.005);
            left = left - 1;
        end
        obj.Request = r.Next;
        if ~isempty(r.Error), rethrow(r.Error); end
        if r.Done, s = r.Value; return, end
        obj.mustBeOpen();                       % 기다리는 동안 창이 닫혔을 수 있다
    end
    obj.refreshStatus();                        % 콜백 안이거나 timer가 돌지 않는다. 겹칠 일이 없다
    s = obj.Last;
    ```
  - `onTick()`: 오류 처리 뒤, 실행 시간을 적기 앞에서 `serveRequests()`를 부른다(실행 시간에 들어가게)
  - `serveRequests()`(새 함수): 기다리는 요청이 있으면 상태를 한 번 계산해 모두 채운다. 계산이 오류를 내면 오류를 담는다(지금처럼 부른 쪽이 오류를 받음)
  - `inTimerCallback()`, `isRunning()`(새 정적 함수), 속성 `Request`
- [ ] `sw/host/matlab-sg/tests/tSgApp.m`: 아래 두 절
- [ ] `sw/host/matlab-sg/README.md`(FR-05): 읽기 예시(50행), 시험 수(230행), 2026-12-05 비정상 종료(283행), 전송 중 읽기 제한(289행)을 고친다. 읽어도 되는 길(`statusSnapshot()`, 화면 칸)과 안 되는 길(`app.Board.Stats` 같은 속성을 바로 읽기, `run_signal_board`·`run_skeleton_board`의 앞쪽 반복), 확인한 범위, 모르는 것, 12-05 뒤의 기록(12-07, 12-24, 12-25, 12-30)을 적는다
- [ ] 이 폴더의 `mathworks/`(FR-06): 알릴 글 `report.md`(영문), 줄인 재현 코드(`.m` 두 개: 속성 하나짜리 클래스와 실행 함수)
- 바꾸지 않는 것: `VirtualBoard.m`, `SignalSource.m`, `ScpiServer.m`, `run_signal_board.m`, `run_skeleton_board.m`(A-01), 통신 형식, 젯슨 프로그램

### 시험이 SG를 바로 읽는 자리 (FR-04)

`tests/tSgApp.m`의 줄 번호는 커밋 `eab3c15` 기준이다. `statusSnapshot()`을 부르는 자리는 고치지 않아도 새 길을 탄다.

| 줄 | 시험 | 지금 읽는 것 | 바꿀 것 |
| --- | --- | --- | --- |
| 391 | `timerContinuesAfterErrors` | `Board.Stats.streamSamples` | `statusSnapshot().SentSamples` |
| 497 | `idleClientIsClosedAfterTenSeconds` | `Board.Stats`, `Board.State`를 10 ms마다 | 같은 스냅숏의 `SentSamples`, `BoardState`. **살피는 간격이 10 ms에서 `timer` 한 주기로 거칠어진다**(아래) |
| 492, 509 | 같음 | `TickDurations` | 시험 끝에 `app.close()`를 부른 뒤, 마지막 150번(주기 50–62.5 ms로 7.5–9.4초. 받는 쪽이 멈춘 10초와 닫은 직후에 듦)을 읽음 |
| 553 | `lagLineAppearsAndClears` | `Board.Stats.lagSeconds` | 같은 스냅숏의 `LagSeconds` |
| 688, 700 | `remoteCommandFaultKeepsStreaming` | `Board.Stats.streamSamples` | `statusSnapshot().SentSamples` |
| 832 | `udpTimerRunsOnlyWhileUdp` | UDP 전송 중의 `UdpTickDurations` | 0.3초 보낸 뒤 STOP으로 그 `timer`가 멈춘 다음에 셈 |
| 845, 1093, 1136 | 같음, `startRaw`, `startStreaming` | `Board.State` | `statusSnapshot().BoardState` |
| 269 | `statusFollowsConnection` | `Board.Config` | 보낸 CONFIG를 `sdrp.unpackConfig`로 푼 값과 견줌(SG가 아니라 보낸 값이 기준이 되어 더 센 시험) |

남기는 자리와 까닭:

- 836, 838행 `UdpTickDurations`: 그 `timer`가 멈춘 뒤에 읽어 쓰는 쪽이 없다
- 247행 `Board.Peer`: CONFIG 앞이라 전송 중이 아니고, 접속과 끊김 때만 바뀐다
- 671, 674행 `Settings.RfOn`: 논리값 하나이고 원격 명령이 왔을 때만 바뀐다. 숫자 하나를 읽는 판은 6번(앞쪽 4,866만 번 읽음)에서 이상이 없었다
- 화면 칸의 글자(`c.State.Text` 등)와 `timer`의 `Running`: 각각 6번, 4번에서 이상이 없었다
- 연결만 하고 전송하지 않을 때의 `Board.UdpAllowed`, `Board.Port`

`idleClientIsClosedAfterTenSeconds`는 살피는 간격이 거칠어져 10.0–10.3초를 재는 오차가 한 주기쯤 는다. 정밀한 확인은 `timer` 없이 도는 `tVirtualBoard/idleCloseAfterTenSeconds`가 이미 한다. 이 시험은 화면이 반응하는지(한 번 0.2초 이하)와 알림을 보는 몫으로 둔다.

### 더할 시험 (`tests/tSgApp.m`)

| 시험 | 보는 것 | 고치기 전 코드에서 |
| --- | --- | --- |
| `snapshotIsTakenByTimer` | 주기 0.2초로 띄우고 6번 부르면 5주기(1.0초) 넘게 걸린다: 앞쪽이 아니라 `timer`가 계산한다(FR-01) | 실패해야 함(바로 돌아옴) |
| `statusSnapshotDuringStreaming` | 12-05의 겹침 시험 그대로. 앞쪽이 4초 동안 쉬지 않고 부르고 시험 쪽 1 ms `timer`도 부른다(FR-01) | 가끔 실패하거나 MATLAB이 끝남 |
| `snapshotReturnsWhereverCalled` | 앞쪽(전송 중), 다른 `timer`의 콜백, SG의 `timer`가 멈춘 뒤, 포트를 못 연 때 각각 1초 안에 맞는 값(FR-03) | 통과 |
| `snapshotInsideAnotherCallback` | 기다리는 동안 다른 콜백(`afterEach`)이 또 불러도 둘 다 값을 받는다(FR-03) | 통과 |
| `snapshotErrorGoesToCaller` | 상태 계산이 오류를 내면 부른 쪽이 받고 SG의 `timer`는 계속 돈다 | 통과 |
| `snapshotFieldsAreKept` | 필드 이름 목록이 고치기 전과 같다: 전송 전, TCP 전송 중, 포트를 못 연 때(FR-02) | 통과 |

겹침 시험을 기본 묶음에 넣을지(A-05): **30번에서 0번이면 넣고, 한 번이라도 나면 넣지 않는다.** 넣으면 시험이 여섯 개 늘어 286개에서 292개가 된다.

### 시험 방법

실행 위치는 작업용 PC, 입력은 합성, 주소는 127.0.0.1이다. 젯슨은 쓰지 않는다. 결과 폴더는 `output/run-135`(3.4)와 `output/run-136`(3.5)이고 커밋하지 않는다. 고치기 전 코드는 결과 폴더에 따로 풀어 둔 사본(커밋 `eab3c15`)으로 돌린다.

3.4 구현:

- [ ] 빨강: 더할 시험을 먼저 쓰고 고치기 전 코드로 돌려 `snapshotIsTakenByTimer`가 실패하는 것을 본다
- [ ] 초록: 고친 뒤 더한 시험과 고친 시험이 통과하는 것을 본다
- [ ] 단위 시험 전체 한 번

3.5 빌드·시험. 서로 영향을 주지 않는 것은 나란히 돌린다. 시간을 재는 것(NFR-02, NFR-03)은 혼자 돌린다.

| 확인 | 하는 일 | 나란히 | 걸리는 시간(어림) |
| --- | --- | --- | --- |
| FR-01 (1) | SG 없는 재현: 고른 방법 20번, 대조 10번을 섞어서 | 다섯 개 | 2분 |
| FR-01 (2) | 겹침 시험: 고친 코드 30번, 고치기 전 코드 10번을 섞어서 | 네 개 | 5분 |
| FR-04, NFR-04 | 단위 시험 전체 10번. 한 번은 시험 파일을 여덟 묶음으로 나눠 돌린 것 | 두 번씩 | 20분 |
| NFR-02 | 데스크톱 MATLAB, 1 MS/s TCP 전송 중 0.25초마다 200번 | 혼자 | 2분 |
| NFR-03 | 작업 261203의 S3 방법으로 전, 뒤, 뒤, 전 순서로 한 번씩 | 혼자 | 6분 |
| NFR-01 | 읽지 않는 30분 전송 4번(데스크톱 MATLAB, 1 MS/s, 표시기 수신부) | 두 개씩 | 62분 |
| FR-06 | 줄인 재현 코드 10번 | 다섯 개 | 1분 |
| FR-07 | 데스크톱 MATLAB에서 대조 6번, 바꾸지 않는 판 6번 | 세 개 | 3분 |

- 나란히 돌려 생긴 부하 때문으로 보이는 실패(시간 기준, 손실)가 나오면 그것만 혼자 다시 돌려 두 결과를 모두 적는다. 접근 위반과 `nonExistentField`는 다시 돌려 지우지 않는다. 한 번이라도 나면 그 요구사항은 불합격이다.
- NFR-02의 새로움은 돌려준 `StreamSeconds`와 START를 보낸 시각으로 값이 계산된 때를 구해 부른 때와 견준다.
- NFR-02와 겹침 시험은 `rules.md`의 교정(전송 중에 `statusSnapshot()`을 되풀이해 읽지 않는다)에 걸리는 일이지만, 요구사항이 그것을 재라고 정한 시험이다. 30분 전송에서는 읽지 않는다.
- 마지막에 `result-reviewer`로 기록을 검토한다.

### 요구사항 연결

| 요구사항 | 바꿀 곳 | 시험 |
| --- | --- | --- |
| FR-01 | `statusSnapshot`, `serveRequests`, `StatusRequest` | `snapshotIsTakenByTimer`, SG 없는 재현 20번, 겹침 시험 30번 |
| FR-02 | 같음(계산은 그대로 `computeStatus`) | `snapshotFieldsAreKept`, 값을 보는 기존 시험 |
| FR-03 | `inTimerCallback`, `isRunning`, 쉰 횟수의 한도 | `snapshotReturnsWhereverCalled`, `snapshotInsideAnotherCallback` |
| FR-04 | `tests/tSgApp.m` | 위 자리 목록, 단위 시험 전체 10번 |
| FR-05 | SG `README.md` | 문서 검토 |
| FR-06 | `mathworks/` | 줄인 코드 10번 |
| FR-07 | 없음 | 데스크톱 재현 12번(기록만) |
| NFR-01 | 없음(읽지 않는 전송) | 30분 전송 4번 |
| NFR-02 | `statusSnapshot`의 기다림 | 200번 |
| NFR-03 | `onTick`에 더한 일 | S3 방법, 전과 뒤 |
| NFR-04 | 전체 | 단위 시험 전체 10번 |

### 남는 것과 모르는 것

- 이 계획은 앞쪽의 **읽기**를 옮기는 것이다. 화면 칸에 값을 넣을 때의 콜백이 `timer`와 겹치는 것(`apply`, "UDP 허용" 단추 등)은 범위 밖이고 조사하지 않았다.
- `app.Board.Stats`를 바로 읽는 길은 막지 않는다. README로만 알린다.
- `timercb`는 MATLAB 안쪽의 이름이라 판이 바뀌면 달라질 수 있다. 그러면 콜백 안에서 부를 때마다 약 0.2초씩 쉬었다가 돌아온다. 멈춰 서지는 않는다.
- 이 방법이 막는 것은 확인한 겹침(구조체 속성을 앞쪽에서 읽기)이다. 2026-12-30 11:34의 종료가 이 겹침 때문인지는 여전히 모른다.

### 승인

- **승인한 사람**: 
- **승인일**: 
