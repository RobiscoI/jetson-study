# 시험과 측정 기록: sg-scpi

- 기록일: 2026-12-05
- 상태: **3.4 구현 끝, 승인됨(2026-12-05 22:19, 구현 질문 Q3 A).** 구현 질문 Q1(A: 기존 `statusSnapshot()`·`timer` 겹침을 이 단위에서 고침)과 Q2(A: 겹침 시험이 재현한 MATLAB 쪽 결함은 따로 다룸)의 답을 반영했다. 기록 검토(`result-reviewer`)의 1차(20:05) 지적 14가지, 2차(20:55 무렵) 12가지, 3차(21:2x, 바뀐 부분만) 7가지를 반영했다. 최종 코드로 단위 시험 전체, 측정 S1–S4, Python 시험 스크립트를 다시 했고(20:21–20:31), 단위 시험 전체는 커밋할 내용 그대로의 트리로 한 번 더 했다(`pc-run-scpi21`, 20:59–21:03). FR-14 (3)의 판정은 구현 질문 Q3로 물어 A로 답을 받았다(설계 3.3의 방법인 데스크톱 측정으로 판정, 통과). 승인 무렵 HEAD가 UDP DATA 작업의 커밋 `9c25bff`(22:17:39)로 바뀌어, 그 커밋을 바탕으로 한 커밋할 트리로 단위 시험 전체를 한 번 더 했다(`pc-run-scpi22`, 22:19–22:23, 215개 모두 통과).
- 설계: [`design.md`](design.md) (3.1–3.3 승인 2026-12-05 16:40)
- 구현 중 질문: [`implementation-questions.md`](implementation-questions.md) (Q1 A 18:10, Q2 A 19:55, Q3 A 22:19)
- 모두 PC에서 했다(젯슨은 쓰지 않음). 입력은 모두 합성(명령 줄, 설정 값, 가상 보드가 만든 신호)이고, 연결은 모두 PC 안(127.0.0.1)이다. 회차의 원자료는 `output/pc-run-scpiNN/`(커밋하지 않음)에 있다. 대화형 MATLAB에서 한 확인은 17:06 뒤의 호출 19개(17:06:39–21:04:05)를 입력 코드와 출력째 대화 기록에서 `output/pc-run-scpi-mcp/calls.txt`로 옮겼다(16:48–17:01의 개발 중 확인은 뺌. 처음에는 9개만 옮겼다가 2차 검토 뒤 모두 옮김).

## 요구사항과 완료 조건의 판정

| 기준 | 근거 (최종 코드) | 판정 |
| --- | --- | --- |
| FR-14 (1): 명령 목록의 모든 설정 명령에 대해 "설정한 뒤 질의한 값이 설정값과 같다"를 시험 스크립트로 확인 | `scpi_check.py`의 설정 항목 65개(설정 명령 13개 모두. `pc-run-scpi20`), MATLAB `settingThenQuery`(13개) | 통과 |
| FR-14 (2): 잘못된 명령과 범위 밖 값에는 오류로 응답 | `scpi_check.py`의 오류 항목 121개 중 120개 통과, 1개는 해당 없음(−200, 아래), 오류 설명 3개(`pc-run-scpi20`). MATLAB `errorCodes`(11가지), `errorDescriptions`, `unexpectedErrorIsMinus200` | 통과 |
| FR-14 (3): 원격으로 바꾼 값이 1초 안에 SG 화면에 보임 | 설계 3.3이 결과 전에 정한 방법("화면을 볼 수 있는 MATLAB 측정(S2)"): 데스크톱 MATLAB에서 창을 띄우고 2초 뒤부터 21번, 준비 실행을 포함해 최대 0.069 s(`pc-run-scpi19`). 그 방법이 보지 않는 창을 띄운 직후의 첫 변경: 데스크톱 S2a 5번 최대 0.545 s, 대화형 MATLAB 2번 0.776 s와 0.290 s(첫 판 코드, 소스 해시 없음), batch 단위 시험 8번 0.105–1.205 s(2번 1초 넘음. 8번째는 승인 무렵의 `pc-run-scpi22` 0.873 s). S2는 다른 세션의 batch MATLAB 실행과 겹친 때 쟀다(아래 "함께 돈 것"). 발견한 것 4 | 통과: 구현 질문 Q3 A(22:19). 설계 3.3의 방법(데스크톱 측정)으로 판정하고, batch의 첫 변경은 시험 환경의 값으로 기록에 둔다 |
| B4 완료 조건: 명령 목록의 모든 명령이 시험 스크립트로 확인됨 | `scpi_check.py` 252개 중 통과 251, 실패 0, 해당 없음 1(`pc-run-scpi20`). 해당 없음 1개는 −200(예상하지 못한 오류)이다. 소켓으로는 일으킬 수 없어 MATLAB 시험 `unexpectedErrorIsMinus200`으로 확인했다 | 통과(해당 없음 1개는 MATLAB 시험으로) |

## 구현 진행

| 항목 | 상태 |
| --- | --- |
| 코드: `ScpiServer.m`, `+sgscpi/Interpreter.m`, `+sgscpi/commandTable.m`, `+sgapp/scpiText.m`(새로), `SgApp.m`(원격 명령, Q1의 고침) | 끝 |
| MATLAB 시험 58개: `tScpiInterpreter` 37, `tScpiServer` 14, `tSgApp` 6, `tSgAppText` 1 | 끝. 최종 실행(`pc-run-scpi14`, `18`, 커밋할 트리의 `21`, `22`)에서 모두 통과. `pc-run-scpi01`에서는 `remoteCommandFaultKeepsStreaming`이 실패해 판정을 고쳤다(아래 "앞 회차의 실패와 처리") |
| 일부러 틀리게 고친 사본 17가지 (`pc-run-scpi06`) | 16가지에서 해당 시험이 실패. 처리 순서 하나(`s14`)가 살아남음 |
| Python 시험 스크립트 `tests/scpi_check.py` | 최종 코드 `pc-run-scpi20`: 252개 중 통과 251, 실패 0, 해당 없음 1. 고치기 전 코드 `pc-run-scpi05`: 252개 중 통과 251, 실패 0, 해당 없음 1 |
| 측정 S1–S4와 S2a | 최종 코드 `pc-run-scpi19`: S1–S3 기준 안(S1 95번째 백분위수 52.0 ms, S2 최대 66.4 ms, S3 `TimerFcn` 95번째 10.56 ms·빈틈 0), S2a 최대 0.545 s, S4 0.16–0.21 s. 고치기 전 코드 `pc-run-scpi03`도 S1–S3 기준 안 |
| README 예 (`pc-run-scpi09`) | Python `socket`, MATLAB `tcpclient` 확인. PyVISA는 이 PC에 없어 확인 못 함 |
| 문서: `docs/interface.md`, SG `README.md`, `docs/architecture.md` | 끝 |
| 구현 질문 Q1: 기존 `sg-app` 코드의 `statusSnapshot()`·`timer` 겹침 | 답 A. `SgApp.updateRates`·`updateLag`를 고침. 겹침 시험에서 고치기 전에는 끝까지 돈 4번 모두 길이 어긋남 오류, 고친 뒤에는 끝까지 돈 22번 모두 0번(1번은 비정상 종료로 관측 못 함. 발견한 것 1) |
| 구현 질문 Q2: 겹침 시험이 재현한 MATLAB 쪽 결함 | 답 A. 겹침 시험은 커밋하지 않고, 결함은 따로 다룬다(발견한 것 2) |
| 단위 시험 전체의 최종 실행 | `pc-run-scpi14`(19:56–19:59) 210개 모두 통과. 1차 기록 검토 뒤 시험 주석과 README의 포트 범위를 고쳐 `pc-run-scpi18`(20:21–20:25)로 다시: 210개 모두 통과. `18` 도중 같은 작업 폴더에서 UDP DATA 작업이 `+sdrp/` 파일을 바꿔(아래 "다른 작업의 커밋 안 된 파일"), 커밋할 내용 그대로의 트리로 `pc-run-scpi21`(20:59–21:03)을 다시: 210개 모두 통과. 승인 무렵 HEAD가 UDP DATA 작업의 커밋 `9c25bff`로 바뀌어 그 커밋을 바탕으로 한 트리로 `pc-run-scpi22`(22:19–22:23)를 다시: 215개 모두 통과(그 커밋이 더한 `tSdrpPacket` 시험 5개 포함) |

## 시험 대상과 환경

| 항목 | 내용 |
| --- | --- |
| 소스 | 회차 때의 HEAD: `pc-run-scpi01`–`16`은 커밋 `6382206`(`14`는 19:56:09에 시작했고 도중 19:57:36에 `88e2dbc`가 됨), `17`(20:00)은 `88e2dbc`, `18`–`21`은 `43e136c`(20:19:39), `22`(22:19)는 `9c25bff`(22:17:39, UDP DATA 작업의 구현 커밋. `sw/`에서는 `+sdrp/`의 `Type.m`과 새 함수 4개, `tests/tSdrpPacket.m`, `sw/shared/sdrp/`의 파일 4개만 바꿈). `88e2dbc`와 `43e136c`는 UDP DATA 작업의 기록(`docs/aidlc/intents/261205-udp-data/`)만 바꿨고, `sw/`는 세 커밋이 같다(`git diff --stat 6382206 43e136c -- sw`가 비어 있음). `01`–`20`은 대부분 그 HEAD에 작업 폴더의 커밋 안 된 변경을 더한 것으로 돌렸다. 예외: `02c`는 커밋 `6382206`의 `sw/host/matlab-sg`만(git archive), `06`, `13`, `15`는 작업 폴더를 복사해 고친 사본, `08`, `16`, `17`은 저장소의 SG 코드를 쓰지 않는 스크립트(`probe.m`, `ReproBox.m`). `21`, `22`는 커밋할 내용만 담은 트리로 돌렸다(`21`은 `43e136c`, `22`는 `9c25bff` 바탕). 회차마다 `sw/host/matlab-sg` 전체의 해시를 `sources.sha256`에 남겼다(대화형 확인은 `output/pc-run-scpi-mcp/README.txt`) |
| PC | Windows 11 Pro 10.0.26300.9974(회차의 `os.txt`. 12-04 기록의 10.0.26200에서 바뀜). AMD Ryzen 7 8845HS(논리 프로세서 16개), 전원 구성표 "균형 조정", AC 전원(배터리 98 %): `pc-run-scpi18`–`21`의 `pc.txt`. `22`는 배터리로 돌았다(`BatteryStatus` 1, 87 %, `pc-run-scpi22/pc.txt`). 그 앞 회차의 프로세서·전원 상태는 남기지 않았다(관측 못 함) |
| MATLAB | R2026b Update 1 (26.2.0.3433840). 이 단위의 새 파일(`ScpiServer.m`, `+sgscpi/`, `+sgapp/scpiText.m`)이 요구하는 제품은 MATLAB뿐이고, `SgApp.m`은 신호 생성(`SignalSource`)을 거쳐 Signal Processing Toolbox 26.2와 Communications Toolbox 26.2를 요구한다(`matlab.codetools.requiredFilesAndProducts`, `output/pc-run-scpi21/products.txt`. batch의 `suite21.m`에서는 시험이 끝난 뒤의 이 단계가 `compose` 오류로 끝나(`test.log`. try/catch로 잡혀 시험 결과와 종료 코드에는 영향 없음) 21:04:05에 대화형 MATLAB에서 같은 트리의 파일로 다시 씀. `pc-run-scpi22`에서는 반복문으로 고친 `suite22.m`이 batch에서 같은 제품 목록을 씀). 두 툴박스의 설치 버전은 `output/pc-run-scpi21/ver.txt`(`22`도 같음)와 대화형 확인 20:24:45(`calls.txt`). 띄운 방법 세 가지: `matlab -batch`(단위 시험, 사본, 겹침 시험), 데스크톱 `matlab -r`(측정 S1–S4, S2a), MCP로 연결한 대화형 MATLAB(Python 시험 스크립트와 README 예의 SG, 몇 가지 확인) |
| Python | 3.12.10, 표준 라이브러리만(`scpi_check.py`, 측정과 사본 회차의 진행 스크립트). 전송을 받는 쪽은 참조 클라이언트 `sw/shared/sdrp/pc_client.py` |
| 포트 (모두 127.0.0.1) | 원격 명령 5025(기본값: `scpi_check.py`, S1–S4, README 예, 시험 `defaultRemotePortIs5025`), S2a 5031–5035. 그 밖의 원격 명령 시험은 49153–65152(`49152 + randi(16000)`). SG 데이터 5100–5199(시험), 5100–5105(측정), 5150·5250(대화형 SG) |
| 함께 돈 것 | 다른 MATLAB 프로세스(대화형 MCP 세션 등). `tasklist-before.txt`는 `pc-run-scpi01`, `02`, `03`, `06`, `07`, `08`, `13`, `14`, `18`, `19`, `20`, `21`, `22`에만 남겼고, 나머지 회차는 관측 못 함. 같은 PC의 UDP DATA 작업 세션이 돌린 시험과 겹친 때(그 작업의 `construction/sdrp-udp/measurements.md`): 그 세션의 batch MATLAB `tSdrpPacket` 단독 실행(20:27:24–20:27:40)이 `pc-run-scpi19`의 S2(20:27:20–20:27:35)와 S1 전송 없음(20:27:34–20:27:44 중 앞 6초)에 겹쳤다. 그 세션의 PC Python 시험("20:27 직전", 시각 기록 없음)이 S2a(20:27:19에 끝남)와 겹쳤는지는 확인 못 함. 그 세션의 단위 시험 전체(`pc-run-udp01`, 20:31:02–20:34:07, batch)는 `pc-run-scpi20` 전체와 겹쳤다(`20`의 `tasklist-before.txt`에 그 MATLAB 프로세스 22220, 27404). `21` 동안은 그 세션이 MATLAB 시험을 돌리지 않기로 했다(`pc-run-scpi21/peer-messages.txt`). `22` 동안은 그 세션이 표시기 설계 문서만 쓰고 MATLAB과 소켓 시험을 돌리지 않는다고 알려 왔다(22:19:50, `pc-run-scpi22/peer-messages.txt`). `18`, `19`, `21`, `22`의 `tasklist-before.txt`, `tasklist-after.txt`에는 대화형 MATLAB의 프로세스 2개(25960, 26336. `output/pc-run-scpi-mcp/matlab-processes.txt`)만 있다 |

### 소스 (SHA-256 앞 12자리)

| 파일 (`sw/host/matlab-sg/`) | 최종 실행 `pc-run-scpi18`, `21`, `22` | 앞 회차와의 차이 |
| --- | --- | --- |
| `ScpiServer.m` | `be21ca1de98d` | `pc-run-scpi01`부터 같음 |
| `+sgscpi/Interpreter.m` | `c68193d8666a` | 같음 |
| `+sgscpi/commandTable.m` | `7886e9b2f866` | 같음 |
| `+sgapp/scpiText.m` | `8bb70c93e99f` | 같음 |
| `SgApp.m` | `862223a4a8df` | Q1의 고침. `pc-run-scpi01`–`11`(측정 `03`, Python `05`, 사본 `06`, README 예 `09` 포함)은 고치기 전 `a513bbd4bf5f` |
| `tests/tScpiInterpreter.m` | `69096c63fb30` | `pc-run-scpi01`부터 같음 |
| `tests/tScpiServer.m` | `e96ec67fed23` | 포트 범위 주석만 고침(`pc-run-scpi14`까지 `3eb66366e9f4`. 지금 판의 포트 범위를 옛 값으로 되돌리면 이 해시와 같다) |
| `tests/tSgApp.m` | `9f93243982d8` | 주석 네 곳만 고침(포트 범위 두 곳, 준비 실행 설명, 오류 시험 설명. `pc-run-scpi14`는 `c3df5d16991b`이고, 해시가 같은 사본 `output/pc-run-scpi06/s00-control/matlab-sg/tests/tSgApp.m`과 비교). 겹침 시험은 넣었다가 Q2 A로 뺐다 |
| `tests/tSgAppText.m` | `9e8b1534e9c1` | 같음 |
| `tests/helpers/ScpiClient.m` | `8dde6d56165e` | 같음 |
| `tests/scpi_check.py` | `b8e565258e2c` | `pc-run-scpi02`부터 같음 |
| `README.md` | `b8b0e3818d1d` | 포트 범위만 고침(`pc-run-scpi14`는 `422ce7a1a39d`. 지금 판의 포트 범위를 옛 값으로 되돌리면 이 해시와 같다) |

#### 다른 작업의 커밋 안 된 파일 (UDP DATA 작업, 같은 작업 폴더)

원자료: `output/pc-run-scpi21/peer-impact.txt`, `tree-check.txt`, `output/pc-run-scpi22/tree-check.txt`, `peer-messages.txt`, 회차의 `sources.sha256`·`status.txt`.

- 20:22:31–32(`pc-run-scpi18` 도중): `+sdrp/Type.m`을 고침(`44cdf21da09f` → `a5d0c421508b`), `+sdrp/`에 `checkTransport.m`, `packTransport.m`, `udpMaxPktSamples.m`, `unpackTransport.m`을 새로 만듦. `18`의 `sources.sha256`은 시작 때 잰 것이라 이 변경이 없고, `19`, `20`에는 있다.
- `18` 시작 뒤 `19` 전: `tests/tSdrpPacket.m`(`c906f5da699b` → `f5f3f53d709a`), `sw/shared/sdrp/README.md`, `vectors/packet_vectors.json`이 바뀜(`19`의 `status.txt`, `sources.sha256`). 20:38(파일 시각 20:38:02–03)에 `tSdrpPacket.m`, `packet_vectors.json` 등을 한 번 더 고침(`20` 뒤).
- 영향: `Type.m`에 더한 것은 `properties (Constant)` 묶음 하나(UDP 확장 제안의 값 5개)뿐이다. 새 함수와 새 값은 `+sdrp/` 안과 `tests/tSdrpPacket.m`에서만 부르고, `SgApp.m`, `ScpiServer.m`, `+sgscpi/`, `+sgapp/`, `VirtualBoard.m`은 부르지 않는다(grep). 그래서 `19`, `20`의 SG 동작에는 영향이 없다고 본다. `18`의 `tSdrpPacket`이 어느 판의 시험 파일과 벡터로 돌았는지는 확인 못 함.
- 그래서 단위 시험 전체를 커밋할 내용 그대로의 트리(커밋 `43e136c`의 `sw/`에 이 단위의 파일 12개를 작업 폴더에서 복사)를 `output/pc-run-scpi21/tree/`에 만들어 다시 돌렸다(`pc-run-scpi21`). `tree-check.txt`: 이 단위의 파일 12개는 작업 폴더와 같은 바이트, 나머지 42개는 `43e136c`의 blob과 같음, 끝날 때 트리의 해시가 시작과 같음. 다른 작업의 새 함수 4개는 트리에 없다.
- 22:17:39에 UDP DATA 작업이 위 파일들을 커밋했다(`9c25bff`, 그 세션의 메시지 22:17:50). 이 단위의 커밋은 그 위에 놓이므로 같은 방법으로 트리(`9c25bff`의 `sw/` + 이 단위의 파일 12개)를 `output/pc-run-scpi22/tree/`에 만들어 다시 돌렸다(`pc-run-scpi22`). `tree-check.txt`: 이 단위의 파일 12개는 작업 폴더와 같은 바이트, 나머지 46개는 `9c25bff`의 blob과 같음, 작업 폴더에만 있고 트리에 없는 `sw/host/matlab-sg` 파일 없음, 끝날 때 트리의 해시가 시작과 같음. 이번에는 다른 작업의 새 함수와 시험이 트리에 있다.

### `timer`와 `pause`의 실제 간격

`probe.m`(`pc-run-scpi08`, `17`)은 `pause`를 41번 재어 첫 번을 뺀 40번, `timer`는 간격 59개의 중앙값·최소·최대만 남긴다(개별 값을 남기지 않아 95번째 백분위수는 계산 안 함). 대화형 MATLAB(17:26)은 40번 모두(첫 번을 빼지 않음). 단위 ms, 중앙값(최소–최대).

| 때 | MATLAB | 창 | `pause(0.005)` | `pause(0.020)` | `timer` Period 50 ms(fixedRate)의 간격 |
| --- | --- | --- | --- | --- | --- |
| 17:26 | 대화형(MCP) | 데스크톱 | 5.1 (5.0–6.3) | 20.1 (20.0–21.3) | (Period 10 ms 100번에 1.045 s) |
| 17:42 | `-batch` | 없음 | 15.7 (15.0–16.6) | 31.4 (30.7–32.6) | 62.6 (59.1–64.7) |
| 17:42 | `-batch` | uifigure 띄움 | 15.7 (14.9–16.5) | 31.3 (30.4–32.8) | 62.7 (60.4–64.2) |
| 17:42 | `-batch` | uifigure 닫은 뒤 | 15.7 (15.2–16.3) | 31.5 (30.4–33.5) | 63.0 (60.6–64.5) |
| 17:43 | 데스크톱 `-r` | 데스크톱 창만 | 15.7 (6.6–48.7) | 30.4 (20.0–44.9) | 50.4 (47.0–52.8) |
| 17:43 | 데스크톱 `-r` | uifigure 띄움 | 5.1 (5.0–6.2) | 20.1 (20.0–21.5) | 50.5 (49.5–51.5) |
| 17:43 | 데스크톱 `-r` | uifigure 닫은 뒤 | 15.5 (14.9–16.8) | 31.3 (30.0–32.9) | 62.7 (61.2–64.6) |
| 20:00 | `-batch` (`pc-run-scpi17`) | 없음 | 15.8 (15.1–17.0) | 32.1 (31.1–32.9) | 50.5 (47.7–52.9) |
| 20:00 | `-batch` | uifigure 띄움 | 5.1 (5.0–6.4) | 20.2 (20.0–21.6) | 50.6 (49.5–51.5) |
| 20:00 | `-batch` | uifigure 닫은 뒤 | 5.1 (5.0–6.1) | 20.2 (20.0–21.3) | 50.4 (49.8–52.1) |

17:42의 `-batch`에서는 시간이 15.6 ms 단위로 늘어나 설계의 주기 50 ms가 62.6 ms가 됐다. 같은 `probe.m`을 20:00에 다시 돌리자 `-batch`에서도 `timer`가 50.5 ms였다. 같은 PC에서도 때에 따라 다르고, 왜 달라지는지(운영체제나 다른 프로그램)는 확인하지 못했다. 한편 아래 겹침 시험의 `-batch` 회차에서는 Period 1 ms `timer`가 4초에 797–1501번 돌았다(평균 간격 2.7–5.0 ms). 왜 이 경우에는 15.6 ms보다 자주 돌았는지도 확인하지 못했다.

## 회차

| 회차 | 시각 | MATLAB | 무엇 | 결과 |
| --- | --- | --- | --- | --- |
| (대화형) | 17:06:39–17:08:13 | MCP | 이 단위 시험의 첫 판(`pc-run-scpi01` 앞, 소스 해시 없음) | 새 창의 원격 변경 `FREQ` 0.776 s, `FUNC` 0.745 s(첫 판은 준비 실행을 빼지 않음). 17:07:24에 새 창을 띄워 접속 직후 보낸 첫 변경은 0.290 s(발견한 것 4) |
| `pc-run-scpi01` | 17:08:32–17:12:54 | batch | 단위 시험 전체 210개 | 207 통과. 실패 3: `remoteCommandFaultKeepsStreaming`(이 단위. 판정을 고침), `lagLineAppearsAndClears`, `noLossAfterLag`(발견한 것 3) |
| `pc-run-scpi02` | 17:15:00–17:18:13 | batch | 전체 210개 | 209 통과. `lagLineAppearsAndClears`가 `MATLAB:nonExistentField`(`stats.streams`)로 끝남(발견한 것 2) |
| `pc-run-scpi02b` | 17:19:32–17:21:55 | batch, 한 MATLAB에서 3번 | 밀림 시험 두 개 | `noLossAfterLag` 3번 모두 다시 읽은 뒤 따라잡지 못해 실패. `lagLineAppearsAndClears` 2번 같은 까닭으로 실패, 1번 `SgApp:history`(발견한 것 1) |
| `pc-run-scpi02c` | 17:23:58–17:25:14 | batch, 한 MATLAB에서 3번, 커밋 `6382206`의 코드(`git archive`) | 밀림 시험 두 개 | 1번째는 두 시험 모두 따라잡지 못해 실패, 2번째 도중 MATLAB 비정상 종료(17:25:07) |
| (대화형) | 17:26:14–17:26:16 | MCP | `pause`, `timer` 간격 | 위 표 |
| `pc-run-scpi05` | 17:29:37–17:29:52 | 대화형 SG + Python | `scpi_check.py`(고치기 전 코드) | 252개 중 251 통과, 해당 없음 1 |
| (대화형) | 17:30:06–17:30:28 | MCP | 밀림 시험 두 개 | `noLossAfterLag` 통과(1.34 s에 따라잡음). `lagLineAppearsAndClears`는 읽는 동안 "밀림 0.1 s"가 보여 실패하고 `SgApp:history`로 끝남 |
| (대화형) | 17:31:44–17:31:45 | MCP | `timer` 콜백이 계산만 하는 반복문에 끼어드는가 | 0.5초 동안 Period 10 ms `timer`의 콜백이 47번 돎 |
| `pc-run-scpi06` | 17:35:24–17:42:23 | batch, 사본 18개 | 일부러 틀리게 고친 사본 | 아래 |
| `pc-run-scpi08` | 17:42:36–17:43:04(batch), 17:43:36–17:44:03(데스크톱) | batch, 데스크톱 | `pause`, `timer` 간격 | 위 표 |
| `pc-run-scpi03` | 17:44:53–17:47:40 | 데스크톱 + Python | 측정 S1–S4(고치기 전 코드) | 아래 |
| `pc-run-scpi09` | 17:49:20–17:49:53 | 대화형 SG, batch, Python | README 예 | 아래 |
| `pc-run-scpi07` | 17:50:06–17:52:49 | batch | 전체 210개(최종으로 계획) | `statusFollowsConnection`이 `MATLAB:badsubscript`(발견한 것 1)로 끝나고, 몇 시험 뒤 MATLAB 비정상 종료(17:52:41). 끝나지 못함 |
| `pc-run-scpi10` | 18:11:23–18:11:56 | batch, 한 MATLAB에서 3번 | 겹침 시험의 첫 판(앞쪽 반복만), 고치기 전 | 3번 통과(겹침을 만들지 못함) |
| `pc-run-scpi11` | 18:16:51–18:17:07 | batch, 한 MATLAB에서 3번으로 계획 | 겹침 시험(시험 쪽 `timer`를 더함), 고치기 전 | 1번째 도중 MATLAB 비정상 종료 |
| `pc-run-scpi12` | 18:19:14–18:19:49 | batch, 한 MATLAB에서 3번 | 같은 시험, 고친 뒤 | 3번 통과, 오류 0 |
| `pc-run-scpi13` | 18:20:32–18:24:12 | batch, 사본, 실행마다 새 MATLAB | 같은 시험, 고치기 전·뒤 5번씩 번갈아 | 발견한 것 1, 2 |
| `pc-run-scpi15` | 18:25:53–18:31:13 | batch, 사본, 실행마다 새 MATLAB | 고친 코드의 사본 세 가지를 5번씩 | 발견한 것 2 |
| `pc-run-scpi16` | 18:32:08–18:34:17 | batch, 실행마다 새 MATLAB | `SgApp` 없는 재현 8번 | 발견한 것 2. 18:31:15의 첫 시도는 명령 줄의 따옴표가 빠져 MATLAB이 인수를 찾지 못하고 끝났고, 그 기록은 지웠다(원자료 없음) |
| `pc-run-scpi14` | 19:56:09–19:59:28 | batch | 전체 210개(최종) | 210개 모두 통과 |
| `pc-run-scpi17` | 20:00:10–20:00:34 | batch | `pause`, `timer` 간격(`pc-run-scpi08`의 `probe.m`) | 위 표. 17:42와 달리 `timer`가 50.5 ms |
| `pc-run-scpi18` | 20:21:12–20:25:44 | batch | 전체 210개(주석을 고친 뒤 다시) | 210개 모두 통과. 도중 20:22에 다른 작업이 `+sdrp/`를 바꿈(위 "다른 작업의 커밋 안 된 파일") |
| `pc-run-scpi19` | 20:26:43–20:29:56 | 데스크톱 + Python | 측정 S1–S4와 S2a(최종 코드) | 아래 |
| `pc-run-scpi20` | 20:31:21–20:31:39 | 대화형 SG + Python | `scpi_check.py`(최종 코드) | 252개 중 통과 251, 실패 0, 해당 없음 1 |
| `pc-run-scpi21` | 20:59:37–21:03:15 | batch | 전체 210개(커밋할 트리 `tree/`, `43e136c` 바탕) | 210개 모두 통과 |
| `pc-run-scpi22` | 22:19:07–22:23:00 | batch | 전체 215개(최종, 커밋할 트리 `tree/`, `9c25bff` 바탕. 배터리 전원) | 215개 모두 통과 |

- 표의 batch 회차는 회차마다 MATLAB을 새로 띄웠다. "한 MATLAB에서 3번"은 그 MATLAB 안의 되풀이(`for`)다.
- `pc-run-scpi04`는 없다(밀림 시험을 되풀이할 회차의 이름으로 정했다가 `pc-run-scpi02b`로 했다).
- 원자료의 명령 원문: `pc-run-scpi09`, `17`의 `command.txt`는 20:3x에 대화 기록에서 옮겼다. `pc-run-scpi02c`의 `command.txt`는 처음에 명령을 줄여 적었던 것을 21:0x에 대화 기록(17:23:58)의 명령 전체로 바꿨다(임시 폴더 경로만 `<임시 폴더>`로 적음).

## 단위 시험 (MATLAB)

### 최종 실행 (`pc-run-scpi22`, 커밋할 트리)

- 명령: 트리의 `sw/host/matlab-sg`에서 SG `README.md`의 "시험"과 같은 `runtests('tests')`(`output/pc-run-scpi22/suite22.m`, `command.txt`). 소스는 위 "소스" 표와 "다른 작업의 커밋 안 된 파일"의 트리(`9c25bff` 바탕).
- 결과: 합계 215, 통과 215, 실패 0, 미완 0(시간 합 193.8 s). MATLAB 종료 코드 0. 이 단위의 시험 58개 모두 통과. 215개는 `21`의 210개에 UDP DATA 작업이 `9c25bff`에서 더한 `tSdrpPacket` 시험 5개를 더한 것이다(`results.csv`의 파일별 개수에서 `tSdrpPacket`만 11 → 16). 배터리 전원(87 %)으로 돌았다. `ver.txt`와 `products.txt`는 batch에서 썼다.
- 같은 코드의 앞 회차: 커밋할 트리(`43e136c` 바탕)의 `pc-run-scpi21` 210개 모두 통과(시간 합 185.4 s, AC 전원. 시험 뒤의 제품 확인은 `compose` 오류로 못 써 대화형에서 다시 함, 위 "MATLAB" 줄), 작업 폴더의 `pc-run-scpi18` 210개 모두 통과(시간 합 236.3 s. 도중에 다른 작업의 파일이 바뀜), 주석을 고치기 전의 `pc-run-scpi14` 210개 모두 통과(시간 합 183.7 s).
- 시험이 남긴 값(`log`). 각 시험은 아래 값 하나씩만 남긴다(되풀이한 시험은 최대값).

| 시험 | `pc-run-scpi22` | `pc-run-scpi21` | `pc-run-scpi18` | `pc-run-scpi14` | 설계의 기준 |
| --- | --- | --- | --- | --- | --- |
| `remoteCommandsShowOnScreen` | 보낸 때부터 칸이 바뀌고 `drawnow`가 끝나기까지 `FREQ` 0.055 s, `FUNC` 0.052 s, `*RST` 0.073 s. 뺀 준비 실행(창을 띄운 직후의 첫 변경) 0.873 s | 0.059, 0.054, 0.062 s. 준비 실행 0.105 s | 0.057, 0.052, 0.067 s. 준비 실행 0.898 s | 0.081, 0.052, 0.068 s. 준비 실행 0.751 s | 1초 안(준비 실행은 발견한 것 4) |
| `remoteOutputSwitchesSignal` | DATA 465개: 켬 161, 끔 152, 다시 켬 152 | DATA 465개: 161, 152, 152 | DATA 464개: 148, 164, 152 | DATA 452개: 149, 151, 152 | 켬–끔–켬, seq와 `first_sample`이 이어짐 |
| `reconnectRightAway` | 20번 다시 접속한 접속 시간의 최대 0.0012 s(시험은 최대만 남기고, 20번 모두 0.2초 안인지 확인) | 최대 0.0010 s | 최대 0.0010 s | 최대 0.0004 s | 0.2초 안 |
| `clientThatDoesNotReadIsClosed` | 닫을 때까지 0.34 s, 처리한 줄 36, 보낸 답(`Stats.bytesSent`) 87,000바이트. 닫은 까닭이 보낼 답의 한도라는 것은 `Stats.lastError`로 확인 | 0.31 s, 36줄, 87,000바이트 | 0.33 s, 36줄, 87,000바이트 | 0.26 s, 36줄, 87,000바이트 | 보낼 답이 64 KB를 넘으면 닫음 |
| `lagLineAppearsAndClears`(기존) | 멈춘 뒤 0.55 s에 나타나고, 다시 읽어 3.63 s에 따라잡은 뒤 4.65 s에 지워짐(1.02 s 뒤) | 0.58 s, 2.82 s, 3.90 s(1.08 s 뒤) | 0.59 s, 3.34 s, 4.35 s(1.01 s 뒤) | 0.63 s, 3.54 s, 4.55 s | 따라잡은 뒤 0.95–2.0 s에 지움 |
| `noLossAfterLag`(기존) | 밀림 최대 4.76 s, 따라잡는 데 1.93 s, DATA 1943개 | 4.76 s, 1.39 s, 1807개 | 4.76 s, 1.35 s, 1796개 | 4.76 s, 1.34 s, 1796개 | 빈틈·겹침 없음 |

### 앞 회차의 실패와 처리

- `remoteCommandFaultKeepsStreaming`(이 단위, `pc-run-scpi01`): 원격 명령 처리의 오류 뒤 보내는 속도까지 봤는데, 0.9초에 140,000 샘플(기준 180,000, 250 kS/s의 약 62 %)이라 실패했다. 느려진 까닭은 확인하지 못했다. 설계가 요구한 것은 "가상 보드의 전송이 이어진다"이므로, seq와 `first_sample`이 이어지고 오류 뒤에도 DATA가 오는 것만 보게 고쳤다(AI 도우미가 정함).
- `remoteCommandsShowOnScreen`(이 단위): `pc-run-scpi01`에서 통과했지만 새 창의 첫 변경이 0.860 s로 1초 기준에 가까웠다. 그 뒤 새 창의 첫 변경은 준비 실행으로 빼고 잰다(AI 도우미가 정함). 뺀 값은 발견한 것 4에 모았고, FR-14 (3)의 판정은 구현 질문 Q3로 묻는다.
- 밀림 시험 두 개: 발견한 것 3.
- `SgApp:history`, `MATLAB:badsubscript`: 발견한 것 1. `MATLAB:nonExistentField`와 비정상 종료: 발견한 것 2.

### 설계 3.3 시험 표와의 대응

해석기 (`tScpiInterpreter`, 37개):

| 설계의 시험 | 시험 |
| --- | --- |
| 설정 뒤 질의 | `settingThenQuery`(설정 명령 13개), `amAndFmShareModulationFrequency` |
| 이름 규칙 | `headerForms`, `whitespaceAndTabs` |
| 단위 | `suffixes`, `suffixExponentIsExact` |
| 반올림과 −0 | `roundingAndNegativeZero` |
| 오류 번호 | `errorCodes`(−101, −102, −104, −108, −109, −113, −131, −138, −141, −222, −224의 11가지), `unexpectedErrorIsMinus200`(−200), `errorDescriptions` |
| 대기열 | `queueOverflow`(−350) |
| 여러 명령 | `severalCommandsOnOneLine` |
| 공통 명령 | `commonCommands` |
| 답의 문자 | `repliesAreAscii` |
| (설계 밖) | `countsAreKept`(명령 수와 오류 수) |

소켓 (`tScpiServer`, 14개):

| 설계의 시험 | 시험 |
| --- | --- |
| 접속과 답 | `connectAndQuery` |
| 줄 나눔 | `linesAreSplitAndKeptInOrder` |
| 긴 줄과 다른 바이트 | `longLineAndInvalidByte` |
| 한 주기의 상한 | `manyLinesAreSpreadOverSteps` |
| 끊김과 다시 접속 | `reconnectRightAway` |
| 두 번째 접속 | `secondClientWaitsUntilFirstLeaves` |
| 포트 사용 중 | `portInUse` |
| 답을 읽지 않는 클라이언트 | `clientThatDoesNotReadIsClosed` |
| 짧은 주기 | "접속과 답", "줄 나눔", "한 주기의 상한"을 `step()` 주기 50 ms와 10 ms로 두 번씩(시험 매개변수 `Period`) |
| (설계 밖) | `lastLineWithoutLfIsDropped`, `closeReleasesPort`, `disconnectKeepsListening` |

SG 화면 (`tSgApp` 6개, `tSgAppText` 1개):

| 설계의 시험 | 시험 |
| --- | --- |
| 원격 변경의 화면 반영 (FR-14) | `remoteCommandsShowOnScreen` |
| 원격 명령 줄 | `remoteCommandLine`, `remoteCommandOffOrPortInUse`, `tSgAppText/remoteCommandLine` |
| 신호 반영 | `remoteOutputSwitchesSignal` |
| 원격 명령의 오류가 전송을 멈추지 않음 | `remoteCommandFaultKeepsStreaming` |
| 기본값(원격 명령 켬)으로 띄우는 시험 하나(3.3 "바꿀 파일") | `defaultRemotePortIs5025`(포트 5025가 쓰이고 있으면 미완으로 끝남) |

## 일부러 틀리게 고친 사본 (`pc-run-scpi06`, 17:35:24–17:42:23)

저장소 파일은 그대로 두고 `sw/host/matlab-sg`를 사본마다 복사해 한 곳만 고친 뒤 관련 시험만 batch로 돌렸다(`mutate.py`). 고치지 않은 대조 사본은 관련 시험 59개(이 단위의 58개와, 고르는 정규식에 함께 걸린 기존 `tSgApp/remoteChangesShowOnScreen`)가 모두 통과했고, 파일 해시가 저장소와 같았다(`control-sources.sha256`).

| 사본 | 고친 것 | 실패한 시험 | 판정 |
| --- | --- | --- | --- |
| `s01` | 오류 대기열 10 → 11칸 | `queueOverflow` | 잡음 |
| `s02` | 대기열이 가득 차면 새 오류를 버림(−350으로 바꾸지 않음) | `queueOverflow` | 잡음 |
| `s03` | 범위 밖 값을 −222 대신 −224로 | `errorCodes`, `errorDescriptions` | 잡음 |
| `s04` | `POW?`의 답을 소수 둘째 자리까지 | `settingThenQuery(POW)` | 잡음 |
| `s05` | 단위를 지수에 더하지 않고 곱함 | `suffixes`, `suffixExponentIsExact` | 잡음 |
| `s06` | 한 줄의 명령에서 오류가 나도 뒤 명령을 실행 | `severalCommandsOnOneLine` | 잡음 |
| `s07` | `*RST`가 설정을 되돌리지 않음 | `commonCommands`, `remoteCommandsShowOnScreen` | 잡음 |
| `s08` | 줄 끝의 CR을 버리지 않음 | `linesAreSplitAndKeptInOrder`(두 주기), `longLineAndInvalidByte` | 잡음 |
| `s09` | 1024바이트 줄도 너무 길다고 함(`>=` 비교) | `longLineAndInvalidByte` | 잡음 |
| `s10` | `step()` 한 번에 실행하는 줄 100 → 1000 | `manyLinesAreSpreadOverSteps`(두 주기) | 잡음 |
| `s11` | 새 연결에서 오류 대기열을 비우지 않음 | `reconnectRightAway` | 잡음 |
| `s12` | 답을 읽지 않는 상대의 연결을 닫지 않음(보관 한도 없음) | `clientThatDoesNotReadIsClosed` | 잡음 |
| `s13` | 예상하지 못한 오류 뒤에 원격 연결을 닫지 않음 | `remoteCommandFaultKeepsStreaming` | 잡음 |
| `s14` | 원격 명령을 가상 보드 다음에 처리 | 없음 | 살아남음 |
| `s15` | ASCII 밖 글자를 거르지 않음(−101 없음) | `errorCodes(e101)`, `longLineAndInvalidByte` | 잡음 |
| `s16` | 원격 명령 줄의 명령 수를 연결마다가 아니라 누적으로 | `remoteCommandLine` | 잡음 |
| `s17` | `ScpiPort` 0을 끔으로 보지 않음(열기를 시도) | `remoteCommandOffOrPortInUse` | 잡음 |

`s14`: `remoteOutputSwitchesSignal`은 `OUTP OFF`·`OUTP ON` 뒤 0.6초씩 모은 DATA가 켬–끔–켬으로 바뀌는지를 본다. 처리 순서를 바꾸면 바뀌는 때가 한 주기(약 50 ms) 늦을 뿐이라 이 시험으로는 가리지 못한다. 블록을 어느 주기에 만들었는지는 SG 밖에서 알 수 없으므로, 설계 3.2의 "같은 주기에 만드는 블록부터"는 코드(`onTick`에서 `stepScpi`가 `Board.step`보다 먼저)로만 확인했다. 시험을 더하지 않고 알려진 빈틈으로 둔다(AI 도우미가 정함, 승인 때 확인).

## Python 시험 스크립트

| 회차 | SG 코드 | 결과 |
| --- | --- | --- |
| `pc-run-scpi20` (20:31:21–20:31:39) | 최종(`SgApp.m` `862223a4a8df`) | 252개 중 통과 251, 실패 0, 해당 없음 1, 종료 코드 0 |
| `pc-run-scpi05` (17:29:37–17:29:52) | 고치기 전(`a513bbd4bf5f`) | 합계 252, 통과 251, 실패 0, 해당 없음 1, 종료 코드 0 |

- SG: 대화형 MATLAB(MCP)에서 `clear classes` 뒤 `SgApp(BindAddress="127.0.0.1", Port=5150)`(`pc-run-scpi20`은 `Port=5250`. 같은 때 돌던 UDP DATA 작업의 시험 포트 5100–5199와 겹치지 않게). 원격 명령은 기본값 127.0.0.1:5025, 창 보임. `pc-run-scpi05`는 같은 SG로 임시 폴더에 한 번 미리 돌린 뒤 기록 실행을 했다(미리 돌린 결과는 남기지 않았고 `README.txt`에 같은 결과였다는 메모만 있음). `pc-run-scpi20`은 미리 돌리지 않았다.
- 실행: 같은 PC의 Python 3.12.10에서 `python -X utf8 sw/host/matlab-sg/tests/scpi_check.py --output <회차 폴더>`(결과 표 `scpi_check.tsv`, 출력 `check.log`).
- 항목(252개): 설정 65(설정 명령 13개 모두), 오류 121, 공통 명령 18, 이름 15, 대기열 12, 여러 명령 7, 줄 6, 오류 설명 3, 연결 2, 시작·끝·답의 글자 1씩.
- 해당 없음 1개는 −200(예상하지 못한 오류)이다. 소켓으로는 일으킬 수 없어 MATLAB 시험 `unexpectedErrorIsMinus200`으로 확인한다. 설계의 "모든 항목 통과"는 이 한 항목을 MATLAB 시험으로 대신해 판정했다.
- SG의 원격 명령 통계: `pc-run-scpi20` 연결 3, 줄 427, 명령 440, 질의 293, 오류 62(시험이 일부러 보낸 잘못된 명령), 서버가 닫은 연결 0. `pc-run-scpi05`(미리 돌린 것과 기록 실행의 합) 연결 6, 줄 854, 명령 880, 질의 586, 오류 124(시험이 일부러 보낸 잘못된 명령), 서버가 닫은 연결 0.

## 측정 S1–S4와 S2a

- 방법: 데스크톱 MATLAB(`matlab -r`, `measure.m`)이 `SgApp`을 띄우고(창 보임, `timer` 50 ms, 원격 명령 5025), 같은 PC의 Python(`measure.py`)이 원격 명령으로 재고, 참조 클라이언트(`pc_client.py`)가 2 MS/s 한 채널을 받았다. 분석은 `analyze.py`(`analysis.txt`). 시간은 첫 실행을 빼고, 중앙값은 가운데 두 값의 평균, 95번째 백분위수는 가장 가까운 순위로 셌다(S2a는 창을 띄운 직후를 보는 것이라 5번 모두와 첫 번을 뺀 4번을 함께 적음).
- 데스크톱에서 잰 까닭: 17:42의 batch에서는 `timer` 간격이 62.6 ms가 되어(위 표) 설계의 주기와 달라졌다(계획과 달라진 것).
- S2와 S2a는 `measure.m`이 같은 MATLAB 안에서 .NET 클라이언트로 명령을 보내고 칸의 값과 `drawnow`를 확인했다(설계의 방법). S2a는 설계에 없던 것으로, batch 단위 시험에서 창을 띄운 직후의 첫 변경이 1초를 넘은 것(발견한 것 4)을 본 뒤 데스크톱 MATLAB에서 보려고 더했다. 새 창을 5번 띄워(가상 보드 5101–5105, 원격 명령 5031–5035) 접속하고 `drawnow` 뒤, 단위 시험의 준비 실행과 같은 `FUNC FM;FREQ 915.2 MHZ;FUNC CW`를 보냈다.
- 최종 코드(`pc-run-scpi19`, 20:26:43–20:29:56)로 쟀다. 고치기 전 코드의 측정(`pc-run-scpi03`)은 아래 둘째 표.

| 시험 | 조건 | 예상 | 측정 (`pc-run-scpi19`) | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| S1 질의 응답 (전송 없음) | `*OPC?` 200번, 첫 1번 뺌 | 95번째 백분위수 0.1 s 이하 | n=199, 중앙값 50.5 ms, 95번째 52.0 ms, 최대 52.8 ms, 최소 42.7 ms(뺀 첫 번 57.8 ms) | 통과 | 답은 보통 다음 `timer` 주기에 온다. 20:27:34–20:27:44 중 앞 6초는 다른 세션의 batch MATLAB과 겹침(위 "함께 돈 것") |
| S1 질의 응답 (2 MS/s 전송 중) | 같음, `pc_client.py`가 받는 중 | 기록 | n=199, 중앙값 50.5 ms, 95번째 51.8 ms, 최대 52.6 ms, 최소 39.8 ms(뺀 첫 번 59.5 ms) | 기록 | - |
| S2 원격 변경의 화면 반영 (FR-14) | 창을 띄우고 2초 뒤부터 `POW` 20번(준비 1번 뒤), 보낸 때부터 | 모두 1 s 안 | 칸의 값이 바뀌기까지: 중앙값 44.2 ms, 95번째 49.3 ms, 최대 54.7 ms. `drawnow`가 끝나기까지: 중앙값 55.1 ms, 95번째 65.0 ms, 최대 66.4 ms(뺀 준비 실행: 칸 0.057 s, `drawnow` 0.069 s) | 통과 | S2 동안 다른 세션의 batch MATLAB(20:27:24–20:27:40)이 함께 돎(위 "함께 돈 것"). 값은 `03`과 비슷 |
| S2a 창을 띄운 직후의 첫 화면 반영 (FR-14, 더한 것) | 새 창 5번. 띄우고 접속해 `drawnow` 뒤 `FUNC FM;FREQ 915.2 MHZ;FUNC CW` 한 번 | 모두 1 s 안 | `drawnow`가 끝나기까지 0.545, 0.345, 0.281, 0.276, 0.334 s(5번: 중앙값 0.334 s, 최대 0.545 s. 첫 번을 뺀 4번: 중앙값 0.308 s, 95번째 0.345 s). 칸의 값까지 0.245, 0.078, 0.053, 0.050, 0.069 s(5번 중앙값 0.069 s). 창을 띄우는 데 2.094, 0.441, 0.199, 0.166, 0.215 s | 통과 | 1번이 이 MATLAB의 첫 창으로 가장 느렸다. 창을 띄운 직후를 보는 것이라 5번 모두와 첫 번을 뺀 4번을 함께 적었다. 설계에 없던 것으로 batch 결과를 본 뒤 더했다 |
| S3 명령이 전송에 주는 영향 | 2 MS/s 한 채널 전송 중 초당 20개(설정·질의 반반), 59.9 s | `TimerFcn` 95번째 40 ms 이하, 손실 0, 밀림 표시 없음 | `TimerFcn` n=1185(평균 주기 50.6 ms): 중앙값 7.66 ms, 95번째 10.56 ms, 최대 16.81 ms, 40 ms 넘음 0번. 받은 쪽(S1 전송 중부터 S4 뒤까지의 전송 전체 125.1 s): 블록 122,060개, `first_sample` 빈틈 0, seq 오류 0(PASS). 밀림 표시 0번(S3 동안 보드 `Stats.lagSeconds` 최대 0.058 s). 질의 600번의 답이 모두 설정과 같았고(시간 통계는 첫 번을 뺀 599번), 끝의 `SYST:ERR?`는 `0,"No error"` | 통과 | 비교: 명령 없이 전송만 할 때 `TimerFcn` n=60, 중앙값 6.77 ms, 95번째 9.23 ms |
| S4 몰아 보낸 명령 | `POW` 100줄 + `*OPC?`를 5번 | 기록 | `*OPC?`의 답까지 0.162, 0.166, 0.169, 0.208, 0.189 s(첫 번을 뺀 4번: 중앙값 0.179 s, 95번째 0.208 s). 그동안 `TimerFcn` 최대 142.3, 137.4, 140.1, 178.0, 159.2 ms(첫 번을 뺀 4번: 중앙값 149.7 ms, 95번째 178.0 ms) | 기록 | 원인은 재지 않았다(100줄 한 가지만 잼). 설정을 바꿀 때마다 화면 칸을 다시 쓰기 때문으로 추정 |

S3의 질의 왕복은 n=599, 중앙값 27.8 ms, 95번째 51.2 ms였다(참고). 원격 명령 통계(끝): 연결 5, 줄 2138, 명령 2146, 오류 0, 서버가 닫은 연결 0. 끝의 SG 상태(`matlab-status.txt`): 대기, 멈춤 없음.

고치기 전 코드의 측정(`pc-run-scpi03`, 17:44:53–17:47:40, 같은 방법. S2a는 없음):

| 시험 | 측정 |
| --- | --- |
| S1 (전송 없음) | n=199, 중앙값 50.5 ms, 95번째 51.8 ms, 최대 54.5 ms(뺀 첫 번 42.4 ms) |
| S1 (2 MS/s 전송 중) | n=199, 중앙값 50.6 ms, 95번째 51.7 ms, 최대 52.6 ms(뺀 첫 번 25.4 ms) |
| S2 | n=20, 칸의 값: 중앙값 44.9 ms, 95번째 54.1 ms, 최대 57.6 ms. `drawnow`까지: 중앙값 55.5 ms, 95번째 64.7 ms, 최대 67.1 ms(뺀 준비 실행 0.154 s) |
| S3 | `TimerFcn` n=1185, 중앙값 7.86 ms, 95번째 10.65 ms, 최대 19.5 ms, 40 ms 넘음 0번. 받은 쪽(전송 전체 125 s): 블록 122,082개, `first_sample` 빈틈 0. 밀림 표시 0번. 질의 600번의 답이 모두 설정과 같았다 |
| S4 | `*OPC?`의 답까지 0.160, 0.189, 0.241, 0.209, 0.243 s(첫 번을 뺀 4번: 중앙값 0.225 s, 95번째 0.243 s). 그동안 `TimerFcn` 최대 136.7, 158.3, 213.4, 182.1, 217.7 ms(첫 번을 뺀 4번: 중앙값 197.8 ms, 95번째 217.7 ms) |
| 끝 | `measure.m`이 마지막 상태 파일을 쓰다가 오류(행 결합의 크기 불일치)로 끝나 `matlab-status.txt`가 없다. 측정값은 그 앞에 모두 썼다. `pc-run-scpi19`에서 고침 |

## README 예 (`pc-run-scpi09`, 17:49:20–17:49:53)

SG는 대화형 MATLAB(MCP)에서 `SgApp(BindAddress="127.0.0.1", Port=5150)`(원격 명령 기본값)으로 띄웠다(17:49:20). 예는 `extract.py`가 README의 "원격 명령" 절에서 그대로 꺼냈다. 실행 명령은 `command.txt`, 대화형 확인은 `output/pc-run-scpi-mcp/calls.txt`. 소스는 `SgApp.m`을 고치기 전이다. 그때 README(`fdcf6684b54f`)에서 꺼낸 코드 블록 5개는 지금 README에서 다시 꺼낸 것과 같다(21:0x에 `extract.py`로 비교). MATLAB 예의 설명 줄은 그 뒤 바뀌었다(그때 "MATLAB(SG를 띄우지 않은 다른 MATLAB에서):", 지금 "MATLAB(다른 MATLAB이나, SG를 띄운 같은 MATLAB의 명령 창에서. …)").

| 예 | 결과 |
| --- | --- |
| Python `socket` | README의 주석과 같은 답 `915200000;-20.0;0,"No error"` |
| MATLAB `tcpclient`(다른 MATLAB, `matlab -batch`) | `"DM;QAM16;0,"No error""` |
| MATLAB `tcpclient`(SG와 같은 대화형 MATLAB, 17:49:52) | `tcpclient`를 만든 때부터 `readline`이 같은 답을 받기까지 0.476 s(기다리는 동안 SG의 `timer`가 돎). `same-matlab.txt`의 0.526 s는 연결을 닫은 뒤에 잰 값이다 |
| PyVISA | 이 PC에 `pyvisa`가 없어 확인 못 함(설치하지 않음) |
| SG를 띄우는 줄, 방화벽 규칙 | 실행하지 않음(SG는 위 인수로 띄웠고, 방화벽 규칙은 관리자 권한으로 시스템 설정을 바꿈) |

## 발견한 것

### 1. `statusSnapshot()`과 `timer`의 겹침 (구현 질문 Q1, 고침)

- 무엇: MATLAB의 `timer` 콜백은 실행 중인 코드의 문장 사이에도 끼어든다(대화형 확인 17:31: 계산만 하는 0.5초 반복문 사이 47번). 기존 `SgApp.updateRates`는 전송 속도 기록(시각 `HistT`, 보낸 수 `HistN`)을 문장 다섯 개로 고쳤다. 전송 중에 `timer` 밖에서 `statusSnapshot()`을 부르면, 그 계산 중간에 `timer`의 상태 갱신이 같은 기록을 고쳐 두 배열의 길이가 어긋났다. 오류: `SgApp:history`(`pc-run-scpi02b`, 대화형 17:30), `MATLAB:badsubscript`(`pc-run-scpi07`의 `statusFollowsConnection`). 이 단위가 만든 코드가 아니다(커밋 `6382206`과 같은 부분).
- 고침: 기록을 구조체 속성 하나(`Rates`: `Stream`, `T`, `N`)로 묶어, 지역 변수로 읽어 고친 뒤 한 문장으로 쓴다. 겹치면 한쪽이 더한 기록 하나가 빠질 뿐이다. 늦게 쓰는 쪽의 시각이 앞서면 덧붙이지 않는다. 밀림 표시 상태(`Lag`: `Stream`, `State`)도 같은 방법으로 고쳤다. 답 A에 적은 방법(`deal`로 두 배열을 한 문장에)과 달리 구조체 하나로 한 것은 스트림 번호까지 함께 쓰기 위해서다(AI 도우미가 정함, 승인 때 확인).
- 확인: 겹침 시험 `statusSnapshotDuringStreaming`. 전송 중에 SG `timer`를 10 ms로 돌리고, 시험의 앞쪽 반복과 시험 쪽 `timer`(Period 1 ms, 콜백에서 `statusSnapshot()`)가 4초 동안 함께 `statusSnapshot()`을 부르며, 오류와 SG 알림 칸의 `timer` 오류를 센다. 앞쪽 반복만 있던 첫 판은 고치기 전 코드에서 3번 모두 통과해 겹침을 만들지 못했다(`pc-run-scpi10`).

| 회차 | 코드 | 돌린 수 | 끝까지 돈 수 | 길이 어긋남 오류가 난 회차 | 비정상 종료 | `nonExistentField`가 난 회차(오류 수) |
| --- | --- | --- | --- | --- | --- | --- |
| `pc-run-scpi11` | 고치기 전 | 1 | 0 | 관측 못 함 | 1 | 관측 못 함 |
| `pc-run-scpi13` | 고치기 전 | 5 | 4 | 4(4초에 145, 7, 277, 729번) | 1 | 0 |
| `pc-run-scpi12` | 고친 뒤 | 3 | 3 | 0 | 0 | 0 |
| `pc-run-scpi13` | 고친 뒤 | 5 | 4 | 0 | 1(진단이 나오기 전) | 1(1) |
| `pc-run-scpi15` | 고친 뒤(사본 세 가지) | 15 | 15 | 0 | 0 | 4(5) |

고치기 전은 끝까지 돈 4번 모두 길이 어긋남 오류를 냈고, 고친 뒤는 끝까지 돈 22번 모두 내지 않았다(비정상 종료한 1번은 관측 못 함). 남은 비정상 종료와 `nonExistentField`는 발견한 것 2다. 겹침 시험은 이 결함 때문에 기본 시험 묶음에 둘 수 없어 커밋하지 않았다(Q2 A). 그래서 이 고침을 지키는 시험은 기본 묶음에 없다. 겹침 시험의 코드는 `output/pc-run-scpi13/fixed/matlab-sg/tests/tSgApp.m`에 있다.

### 2. MATLAB 쪽 결함: 읽은 값의 필드가 사라지고, MATLAB이 비정상 종료함 (구현 질문 Q2, 따로 다룸)

- 있을 수 없는 오류: 고친 코드에서 속성을 지역 변수로 읽은 바로 다음 줄이 그 구조체에 늘 있는 필드가 없다고 했다. 세 곳에서 났다: `SgApp.updateRates`(`h = obj.Rates;` 다음 줄의 `Stream`), `SgApp.updateLag`(`lag = obj.Lag;` 다음 줄의 `Stream`), `sgapp.clipIndicator`(`obj.ClipState`를 넘긴 값의 `LastTotal`). 끝까지 돈 22번 중 5번, 오류 6개였다. 두 속성에는 그 필드가 있는 구조체만 넣으므로 MATLAB이 바르게 돌면 날 수 없다. 고치기 전 코드의 `pc-run-scpi02`에서 난 `stats.streams`(`stats = obj.Board.Stats` 다음 줄)도 같은 꼴이다.
- 조건 좁히기(`pc-run-scpi15`, 고친 코드의 사본, 5번씩): 그대로 1번(오류 1개), 앞쪽 반복에서 `raw.poll()`(.NET 수신)을 뺀 사본 2번(오류 3개), 화면 칸을 쓰지 않는 사본 1번(오류 1개) 이 오류가 났다. 화면 쓰기나 앞쪽의 .NET 수신이 조건은 아니다.
- `SgApp` 없는 재현(`pc-run-scpi16`, `ReproBox.m`, `repro.m`): handle 객체 하나에 구조체 속성 `S`를 두고, Period 1 ms `timer`의 콜백이 `S`를 지역 변수로 읽어 고친 뒤 다시 넣는 동안 8초 동안 앞쪽 반복이 `S`를 읽기만 했다. 4번 중 3번에서 앞쪽이 읽은 값에 늘 있는 필드 `T`가 없다는 오류가 났다(한 번에 1–4번, 앞쪽 읽기 약 400만–600만 번 중). 앞쪽도 읽고 고쳐 다시 넣는 판(앞쪽 약 8만 번)은 4번 모두 오류가 없었다. 비정상 종료는 없었다.
- 비정상 종료(모두 PC, `matlab -batch`, 접근 위반 0xC0000005). 이벤트 원문은 회차 폴더의 `crash-eventlog.txt`(20:2x에 Windows 응용 프로그램 로그에서 옮김):

| 시각 | 회차 | 코드 | 하던 일 | 오류 모듈 |
| --- | --- | --- | --- | --- |
| 17:25:07 | `pc-run-scpi02c` | 커밋 `6382206` | 밀림 시험 두 개 되풀이 | `libut.dll` 오프셋 0x4dfdb(`sg-app`의 `run-045`와 같음) |
| 17:52:41 | `pc-run-scpi07` | 고치기 전 | 단위 시험 전체(`tSgApp` 도중) | unknown(오프셋 0x000001a353c56e7d) |
| 18:17:07 무렵 | `pc-run-scpi11` | 고치기 전 | 겹침 시험 | 응용 프로그램 로그에 이벤트 없음. MATLAB이 남긴 보고(`matlab_crash_dump.17588-1`, `test.log`): 해석기 스레드, 프레임 [0] `libmwmathcore.dll`(가장 가까운 기호 `singleton_module::get_lock`), [1] `mathcore::numelVariant` |
| 18:23:20 | `pc-run-scpi13` | 고친 뒤 | 겹침 시험 | `libut.dll` 오프셋 0x4dfdb |
| 18:23:44 | `pc-run-scpi13` | 고치기 전 | 겹침 시험 | `libmx.dll` 오프셋 0x38dd1 |

- 판단: 앞쪽 코드가 handle 객체의 속성 값을 읽는 사이 `timer` 콜백이 끼어들어 같은 속성에 새 값을 넣으면, 앞쪽이 쥔 값이 망가질 수 있다. SG 코드 없이 재현되므로 MATLAB(R2026b Update 1, 이 PC) 쪽의 결함으로 본다. 비정상 종료도 같은 결함에서 오는 것으로 보이지만, `SgApp` 없는 재현에서는 나지 않아 확인하지 못했다.
- 영향: 전송 중에 앞쪽 코드(시험, 측정 스크립트, 명령 창)가 SG 상태를 자주 읽을수록 잘 난다. 기본 시험 묶음에도 그런 시험이 있어(`statusFollowsConnection`, `lagLineAppearsAndClears` 등) 드물게 실패하거나 MATLAB이 끝날 수 있다. 화면만 쓸 때는 앞쪽 코드가 없다(사용자가 칸에 입력하는 동안은 예외). SG `README.md`의 알려진 제한에 적었다.
- 다음: `sg-app` 구현 질문 Q4 A("다시 나면 원인을 찾는 `bugfix` 작업으로 다룬다")에 따라 따로 다룬다. 이번 재현 방법(`pc-run-scpi13`, `15`, `16`)으로 피하는 방법을 찾고, MathWorks에 알릴지 정한다.

### 3. batch의 시간 간격과 밀림 시험

- 17:42의 `matlab -batch`에서는 `pause`와 `timer`가 15.6 ms 단위로 늦어져 Period 50 ms가 62.6 ms가 됐다. 20:00에는 batch에서도 50.5 ms였다(위 표). 12-04의 `sg-app` 기록(Windows 10.0.26200)에서는 batch의 단위 시험 전체가 통과했고, 오늘 Windows 빌드는 10.0.26300이다. 달라지는 까닭은 확인하지 못했다.
- 기존 밀림 시험 두 개(`tVirtualBoard/noLossAfterLag`, `tSgApp/lagLineAppearsAndClears`)가 17:08–17:25의 batch 회차에서 받는 쪽이 다시 읽은 뒤 시험이 기다리는 시간(`lagLineAppearsAndClears` 10초, `noLossAfterLag` 15초) 안에 따라잡지 못해 실패했다(`pc-run-scpi01`, `02b` 3번, `02c`). 커밋 `6382206`의 코드에서도 같아 이 단위의 변경 때문이 아니다. 같은 때에도 `pc-run-scpi02`에서는 `noLossAfterLag`가 통과했다. 대화형 MATLAB(17:30, 1.34 s)과 최종 실행(`pc-run-scpi14` 1.34 s, `18` 1.35 s, `21` 1.39 s, batch)에서는 통과했다. 실패한 회차에서 `timer` 간격을 함께 재지는 않아, 간격이 원인이라고 확인하지는 못했다.
- 3.5에서는 단위 시험 전체를 돌리기 전에 `probe.m`으로 간격을 재서 함께 기록하는 것을 제안한다.

### 4. 창을 띄운 직후의 첫 화면 반영

- 단위 시험 `remoteCommandsShowOnScreen`은 새 창을 띄우고 접속해 `drawnow`한 뒤 명령을 보낸다. 그 첫 변경이 화면에 보이기까지 걸린 시간이 환경과 회차에 따라 크게 달랐다. 아래 표의 시간은 모두 보낸 때부터 칸의 값이 바뀌고 `drawnow`가 끝나기까지다.

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| 창을 띄운 직후의 첫 변경 (batch) | `matlab -batch`(MATLAB 데스크톱 없이 돌지만 창은 뜬다: SG `README.md`, 위 간격 표). `remoteCommandsShowOnScreen`의 첫 변경(`01`은 `FREQ`, 그 뒤는 준비 실행 `FUNC FM;FREQ 915.2 MHZ;FUNC CW`), 8번 | 1 s 안 (FR-14) | 0.860 s(`pc-run-scpi01`), 0.765 s(`02`), 1.205 s(`06` 대조 사본), 1.205 s(`06` 사본 `s07`), 0.751 s(`14`), 0.898 s(`18`), 0.105 s(`21`), 0.873 s(`22`, 배터리 전원) | 8번 중 2번 넘음 | 까닭은 확인 못 함. 같은 코드(`18`, `21`, `22`)에서도 0.898 s, 0.105 s, 0.873 s로 달랐다 |
| 같은 창의 그다음 변경 (batch) | 위 회차의 `FREQ`, `FUNC`, `*RST`(`01`은 첫 변경이 `FREQ`라 `FUNC`, `*RST`만) | 1 s 안 | 0.052–0.160 s | 통과 | 사본 `s07`의 `*RST` 3.003 s는 뺐다. `*RST`가 설정을 되돌리지 않게 일부러 고친 사본이라 칸이 바뀌지 않아, 시험이 기다리는 한도(3 s)까지 간 값이다 |
| 창을 띄운 직후의 첫 변경 (대화형) | MCP로 연결한 데스크톱 MATLAB. 17:06:39는 시험의 첫 판, 17:07:24는 새 창을 띄워 접속 직후 `drawnow` 없이 보냄. 둘 다 `pc-run-scpi01` 앞의 첫 판 코드(Q1 고치기 전)이고 소스 해시 없음 | 1 s 안 | 17:06:39: 첫 변경 `FREQ` 0.776 s, 둘째 `FUNC` 0.745 s, `*RST` 0.055 s. 17:07:24: 첫 변경 0.290 s, 그 뒤 7번 0.050–0.274 s | 통과 | 17:06:39는 둘째 변경도 느렸다 |
| 창을 띄운 직후의 첫 변경 (데스크톱, S2a) | `matlab -r`, 새 창 5번(위 S2a) | 1 s 안 | 0.545, 0.345, 0.281, 0.276, 0.334 s(중앙값 0.334 s) | 통과 | - |

- 판단: 정하지 않았다. FR-14 (3)의 합격 기준("원격으로 바꾼 값이 1초 안에 SG 화면에 보인다")에는 환경 조건이 없다. 설계 3.3은 결과를 보기 전에 FR-14의 화면 반영을 "화면을 볼 수 있는 MATLAB 측정(S2)"으로 확인하기로 했고, S2는 그 방법대로 통과했다. 그러나 S2는 창을 띄우고 2초 뒤부터 재서 창을 띄운 직후는 보지 않고, S2a는 batch 결과를 본 뒤 더한 것이다. 판정은 구현 질문 Q3로 승인 때 묻는다. 그때까지 단위 시험은 첫 변경을 준비 실행으로 빼고 값만 남긴다.
- 판정(구현 질문 Q3 A, 22:19): 설계 3.3의 방법(데스크톱 MATLAB의 측정 S2)으로 판정해 FR-14 (3)을 통과로 본다. batch의 첫 변경은 시험 환경의 값으로 이 표에 두고, 단위 시험은 지금처럼 첫 변경을 준비 실행으로 빼고 값을 남긴다. 3.5의 PC 시험에서 S2a를 다시 잰다. SG `README.md`의 "원격으로 바꾼 값은 화면 칸에도 보입니다(1초 안)."는 그대로 둔다.

## 계획과 달라진 것

- 측정 S1–S4는 데스크톱 MATLAB(`matlab -r`, 창 보임)에서 했다. 17:42의 batch에서는 `timer` 간격이 62.6 ms였기 때문이다.
- 설계에 없던 S2a(창을 띄운 직후의 첫 화면 반영)를 더했다(발견한 것 4).
- 단위 시험 전체의 최종 실행을 다섯 번 했다. 처음(`pc-run-scpi07`)은 발견한 것 1의 오류 뒤 MATLAB 비정상 종료로 끝나지 못했다. Q1·Q2의 답에 따라 고친 뒤 다시 했고(`pc-run-scpi14`), 1차 기록 검토 뒤 시험 주석과 README의 포트 범위를 고쳐 한 번 더 했다(`pc-run-scpi18`). `18` 도중 다른 작업이 같은 작업 폴더의 파일을 바꿔, 커밋할 내용만 담은 트리로 했다(`pc-run-scpi21`). 승인 무렵 HEAD가 UDP DATA 작업의 커밋 `9c25bff`로 바뀌어, 그 커밋을 바탕으로 한 트리로 마지막을 했다(`pc-run-scpi22`).
- Q1의 고침 뒤 측정 S1–S4와 Python 시험 스크립트를 최종 코드로 다시 했다(`pc-run-scpi19`, `20`).
- 구현 계획에 없던 `sg-app` 부분(`SgApp.updateRates`, `updateLag`)을 Q1 A로 고쳤다.
- 구현 질문 Q1의 답에 있던 "겹침을 일부러 만드는 시험"은 만들었지만 Q2 A로 커밋하지 않았다.

## AI 도우미가 정한 것 (승인 때 확인. 22:19 승인과 함께 기록대로 승인됨)

- `ScpiServer`의 공개 `disconnect(reason)`과 `Session`(시험과 `SgApp`이 씀).
- 오류 번호의 세부: 빈 명령(예: `;;`)은 −102, 따옴표 글·블록·16진수 값과 잘못된 ON/OFF·고르는 값은 −104, 오류 설명에 넣는 받은 명령은 40자까지(넘으면 앞 37자와 "...". 서버는 긴 줄의 앞 41자를 넘겨 잘렸음이 보이게 함), −101의 설명 형식.
- 연결이 없을 때 `statusSnapshot()`의 `ScpiCommands`·`ScpiErrors`는 NaN.
- 끊길 때 LF로 끝나지 않은 마지막 줄은 실행하지 않고 버린다(`lastLineWithoutLfIsDropped`).
- 접속을 받다가 난 오류는 알림에 적고 다음 주기에 다시 받는다.
- 알림 줄의 글 형식(원격 명령 오류, 연결, 끊김).
- 시험: `remoteCommandsShowOnScreen`에서 창을 띄운 직후의 첫 변경을 준비 실행으로 뺌(값은 남김. FR-14 (3)의 판정은 Q3 A), `remoteCommandFaultKeepsStreaming`의 판정(속도는 보지 않음).
- 단위 시험 전체의 마지막 실행을 커밋할 내용만 담은 트리(`pc-run-scpi21/tree/`, HEAD가 바뀐 뒤 `pc-run-scpi22/tree/`)에서 함.
- `docs/interface.md`의 구성(명령 표의 "기본값" 칸, "처리 시점"의 응답 시간과 멈춤 줄).
- `scpi_check.py`의 `--opc` 선택 사항(측정 S1이 씀). 측정 진행 스크립트는 `output/`에만 둠.
- S1의 횟수: `*OPC?` 200번에서 첫 1번을 빼고 199번으로 셈.
- PyVISA는 설치하지 않고 확인 못 함으로 둠.
- 측정 S1–S4를 데스크톱 MATLAB에서 함, S2a를 더함.
- 사본 `s14`가 살아남은 것을 알려진 빈틈으로 둠(시험을 더하지 않음).
- Q1의 고침 방법(`deal` 대신 구조체 하나).
- SG `README.md`의 알려진 제한 세 줄(인증 없음, 답의 지연, MATLAB 쪽 결함)과 `docs/interface.md` "처리 시점"의 멈춤 줄(코드로 확인, 시험하지 않음).

## 남은 질문과 가정

- 발견한 것 2(MATLAB 쪽 결함)는 따로 `bugfix` 작업으로 다룬다(Q2 A). 언제 시작할지는 정하지 않았다.
- 발견한 것 3: 3.5에서 단위 시험 전체를 돌리기 전에 `timer` 간격을 재서 함께 기록할지(제안).
- ~~구현 질문 Q3: FR-14 (3)의 판정(발견한 것 4).~~ A로 답함(22:19): 설계 3.3의 방법으로 통과. SG `README.md`의 "원격으로 바꾼 값은 화면 칸에도 보입니다(1초 안)."는 그대로 둔다. 3.5의 PC 시험에서 S2a(창을 띄운 직후의 첫 변경)를 다시 잰다.
- 시험하지 않은 것: 설계 3.2의 "같은 주기에 만드는 블록부터"(코드로만 확인, 사본 `s14`), `timer`가 멈췄을 때 원격 명령이 답하지 않는 것(코드로만 확인), Q1의 고침을 지키는 시험(기본 묶음에 없음, Q2 A), PyVISA와 다른 기기에서의 접속(방화벽. FR-14 합격 기준 밖). 젯슨은 이 단위가 PC 전용이라 해당 없음.
- `docs/environment.md`의 PC 운영체제가 "빌드 26200(2026-12-04)"으로 남아 있다. 오늘 확인한 값은 10.0.26300.9974다. 고칠지 물었으나(21:25 승인 요청) 답을 받지 않아 고치지 않았다.
