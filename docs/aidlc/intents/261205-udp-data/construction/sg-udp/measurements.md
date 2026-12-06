# 시험과 측정 기록: sg-udp

- 기록일: 2026-12-06–07
- 상태: **Q3 뒤 판에서 이 단위의 새 단위 시험 38개(처음 28개와 Q3 A의 `skip…` 10개)가 `-batch`에서 모두 통과했고(U14 포함), 데스크톱 MATLAB에서도 모두 통과했다.** 기존 시험 중 밀림 시험 두 개는 MATLAB `timer`가 거칠게 도는 동안 실패했다. UDP를 더하기 전의 코드에서도 같게 실패해 이 단위의 회귀는 아니지만, FR-11의 기준(기존 시험이 모두 통과)은 채우지 못했다(아래 "요구사항과 완료 조건"). 고장 낸 사본 35개(M01–M35)를 모두 시험이 잡았다. 젯슨 표시기와의 G1–G3은 구현 질문 Q2로 고친 뒤(Q3 전 판) SG 건너뜀 0으로 마쳤다.
- 설계: [`design.md`](design.md) (3.1–3.3 승인 2026-12-06 21:51)
- 구현 질문: [`implementation-questions.md`](implementation-questions.md)
  - Q1: 2026-12-06 22:08 답 A
  - Q2: 사용자의 답은 아직 없다. 사용자의 사전 지시(감사 기록 2026-12-06 23:17)에 따라 권장안 A를 가정으로 적용했고(2026-12-07 01:08, 감사 기록 시각), 3.4 승인 때 확인받는다.
  - Q3: 통신 코드 검토의 지적에서 나왔다. Q2와 같이 권장안 A를 가정으로 적용했고(2026-12-07 02:14), 3.4 승인 때 확인받는다.
- 실행 위치:
  - **PC**의 **MATLAB** R2026b: 단위 시험, 고장 낸 사본, P7, E1, FR-11 비교, `-batch` 송신. 받는 쪽은 모두 PC 안(127.0.0.1)이다.
    - 단위 시험과 고장 낸 사본: 시험 안의 `UdpReceiver`(.NET)
    - P7, E1, `-batch` 송신: Python `udp_rx_probe.py`
    - FR-11: `pc_client.py`
  - **PC**의 Python만: E2(ICMP 알림).
  - PC의 **MATLAB** SG → **젯슨** 표시기(USB 네트워크): G1–G3과 비교 회차.
  - 입력은 모두 **합성**이다(SG의 CW 톤, 시험 안의 `CwToneSource`). 실제 SDR은 쓰지 않았다.
- 이 기록은 4.2의 측정(NFR-01 30분, NFR-03 조건표, NFR-04 멈춤, NFR-09 케이블)을 대신하지 않는다.

## 구현 진행

| 항목 | 상태 |
| --- | --- |
| `VirtualBoard.m` | 끝. 내용은 아래 목록 |
| `SgApp.m` | 끝. 인수 `UdpAllowed`·`UdpPeriod`, "연결" 칸의 "UDP 허용"·"전송 방식", "상태" 칸의 "UDP 송신", 두 번째 timer `SgAppUdp`(5 ms), UDP로 보내는 동안 상태 칸을 1초마다 다시 씀(Q2 A) |
| `+sgapp/transportText.m` (새로) | 끝 |
| `run_signal_board.m` | 끝. 인수 `UdpAllowed`·`UdpPeriod`, 두 번째 timer, UDP 통계 출력 |
| `tests/tVirtualBoardUdp.m`, `tests/helpers/UdpReceiver.m`·`UdpFaultBoard.m` (새로) | 끝. U1–U19 20개(U15는 a, b 두 시험) |
| `tests/tSgApp.m`, `tests/tSgAppText.m` | 끝. A1–A5, X1–X3을 더하기만 했고 기존 시험은 고치지 않음 |
| `SignalSource.m`, `CwToneSource.m`, `DigitalModulator.m` (계획에 없던 파일) | 끝. `skip(n)`을 더함(구현 질문 Q3 A). `SignalSource.step()`의 변조기 만들기를 `modulatorFor`로 옮김(동작은 같음) |
| `tests/tSignalSource.m`, `tests/tCwToneSource.m` | 끝. `skip…` 시험 10개를 더함(Q3 A). 기존 시험은 고치지 않음 |
| README(SG), `docs/architecture.md`, `docs/interface.md`, `docs/environment.md` | 끝 |
| 단위 시험, 고장 낸 사본, P7, `-batch` 송신, FR-11, G1–G3 | 끝(아래) |

`VirtualBoard.m`에 더한 것:

- TRANSPORT 처리
- UDP 소켓: 서버 포트 번호에 묶음, 비차단, 송신 버퍼 1 MiB
- `pump()`
- 한 번에 보내는 양의 상한: 10 ms 분량. 지난 시간이 더 길면 그만큼, 최대 20 ms 분량(Q1 A)
- 묶음을 .NET 안에서 보내는 반복 `udpSendLoop`(Q1 A의 송신 경로)
- 0.2초 넘게 밀리면 건너뜀. 건너뛴 만큼 신호원의 샘플 번호도 옮김(`source.skip`, Q3 A)
- keepalive 2·1·3
- 끊긴 까닭의 소켓 오류 번호
- 통계 키

## 시험 대상과 환경

| 항목 | 값 |
| --- | --- |
| 소스 | 커밋 `dfc0b5b` 위의 **커밋하지 않은 변경**(위 파일). 측정하는 동안 다른 세션이 board-rx 등을 커밋했다(`117a55c`, `dce7b04`, `d7c7dea`, `8cf92ea`, `97c3b60`(병합), `1885e3e`, `d6bd5d8`). `git diff --stat dfc0b5b d6bd5d8 -- sw/host`는 비어 있어 SG의 시험 대상은 같다 |
| 시험 폴더(PC) | 저장소 밖 임시 폴더. `git archive`를 풀고 이 단위의 파일을 덮어썼다. 판이 둘이다(아래 "두 판"). FR-11 비교용 `sgudp-t0`는 `dfc0b5b` 그대로다 |
| 시험한 파일의 해시 | Q3 전 판 `output/pc-run-sgudp04/files-final.sha`, Q3 뒤 판 `files-t4.sha`(둘 다 `sw/host/matlab-sg`의 모든 파일 62개, SHA-256) |
| PC | Windows 11 Pro 10.0.26300, AMD Ryzen 7 8845HS. MATLAB 26.2.0.3433840 (R2026b) Update 1, .NET Framework 4.8(3.2와 같음). 받는 도구와 `pc_client.py`는 Python 3.12.10 |
| 젯슨 | 아래 목록 |
| 연결 | USB 네트워크(PC 192.168.55.100, 젯슨 192.168.55.1). SG 포트 5000 |
| 결과 파일 | `output/`(커밋하지 않음). 아래 목록 |

젯슨:

- NVIDIA Jetson Nano 2GB Developer Kit, L4T R32.7.1, 커널 4.9.253-tegra, Python 3.6.9, numpy 1.13.3.
- 전원 모드 MAXN(`run-069` 시작 때 `nvpmodel -q`). `rmem_max` 212,992(바꾸지 않음).
- 표시기와 `sw/shared/sdrp`는 다른 세션의 커밋 `dce7b04`와 같다. 29개 파일의 해시를 그 커밋의 내용과 비교했다(`run-069/files-jetson.sha`).
- 젯슨 화면에서 화면 보호기와 `compton`이 돌았다.
  - 화면 보호기는 12-06 22:32:05부터 켜져 있었다(다른 세션이 `xscreensaver-command -time`으로 확인).
  - 01:11 `top`: `compton` 77.8 %, `Xorg` 22.2 %, load 2.44.
- `run-069`: available 1,232–1,233 MB(회차 앞뒤). 회차 끝의 온도 최대 56.5–57.0 °C(온도는 회차 끝에만 남김). 표시기 RSS 31.0–35.5 MB(최소화 비교 회차 30.8–35.5 MB).
- `run-064`(고치기 전): 전원 모드 MAXN, available 1,255–1,256 MB, 회차 끝의 온도 최대 55.0–56.0 °C.
  - 표시기 판: PC에서 옮긴 사본의 해시(`files-viewer-pc.sha`)만 남았고 젯슨 쪽 해시는 없다. `run-069`와 비교하면 `__main__.py`, `report.py`, README가 다르고 수신 경로 `client.py`는 같다.
- 측정 전 점검: `run-064`, `run-069` 앞에 `/jetson-preflight`를 했다는 기록이 없다. 회차마다 남긴 것은 젯슨의 시각, available, 온도와 `run-069`의 전원 모드다.
  - 표시기의 늦은 정도는 젯슨의 `time.monotonic`만 쓴다(기준은 ACK(START)를 받은 때). 그래서 PC와 젯슨의 시각 차이에 영향받지 않는다.

결과 폴더:

- `pc-run-sgudp04`: 단위 시험, 고장 낸 사본, P7, E1, FR-11, `-batch` 송신, ICMP, 스크립트.
- `run-064`: G 첫 시도(`attempt1/`)와 고치기 전 재실행.
- `run-069`: 고친 뒤 G1–G3과 창 최소화 비교.

두 판:

- **Q3 전 판**(`sgudp-t3`, `files-final.sha`): 12-07 01:21에 `diff -rq`로 그때의 작업 폴더와 같음을 확인했다.
  - 커밋하지 않은 판이라 이 판의 파일을 `output/pc-run-sgudp04/src-final/`에 복사해 두었다(12-07 02:43, 해시가 `files-final.sha`와 같음).
  - G1–G3(01:12)과 P7(01:18)은 해시를 남기기(01:21) 전에 돌았다. 그 회차마다 SG 해시를 남기지 않아, 같은 코드였다는 것은 대화의 순서로만 안다.
- **Q3 뒤 판**(`sgudp-t4`, `files-t4.sha`): Q3 A와 통신 코드 검토의 지적을 반영한 판이다. 12-07 02:23 전에 작업 폴더와 해시가 같음을 확인했다.
- 둘 사이에 바뀐 파일은 9개다: `VirtualBoard.m`, `SignalSource.m`, `CwToneSource.m`, `DigitalModulator.m`, README, `tests/helpers/UdpReceiver.m`, `tests/tVirtualBoardUdp.m`, `tests/tSignalSource.m`, `tests/tCwToneSource.m`.
  - 실행 코드에서 바뀐 것은 셋이다: `VirtualBoard.m`의 한 줄(`obj.Source.skip(skip)`, 건너뛸 때만 지남. 그 파일의 나머지 바뀐 줄은 주석), 신호원의 `skip`, `SignalSource.step()`의 디지털 변조 갈래를 `modulatorFor`로 옮긴 것.
  - P7, G1–G3, G1m, FR-11(CW, TCP), `-batch` 송신은 건너뜀이 0이어서 바뀐 코드를 지나지 않았다. 건너뜀이 있던 G2m r1–r3은 지금 판이라면 `skip`을 부른다(CW라서 샘플 번호만 옮김). 그래서 이 결과들은 다시 돌리지 않았다.

### 회차

| 회차 | 시각 | 코드 | 결과 폴더 |
| --- | --- | --- | --- |
| `-batch` 시험 전체 | 12-06 22:58:12–23:02:08 | Q2와 오류 번호 고치기 전 | `pc-run-sgudp04/batch-suite.*` |
| G 첫 시도 | 12-06 23:23–23:26 | 같음 | `run-064/attempt1`(방화벽 때문에 G1이 끊기고 G2 준비와 r1이 연결 못 함, 아래) |
| G 재실행(고치기 전) | 12-06 23:29:46–23:32:03 | 같음 | `run-064` |
| E1a–E1c | 12-07 01:02:55–01:04:49 | Q2 전 | `pc-run-sgudp04/e1*` |
| G1–G3 | 01:12:05–01:15:04 | Q3 전 | `run-069` |
| 창 최소화 비교 | 01:16:23–01:17:52 | Q3 전 | `run-069` |
| P7 | 01:18:51–01:20:56 | Q3 전 | `pc-run-sgudp04/p7-*` |
| `-batch` 시험 전체 | 01:21:43–01:27:29 | Q3 전 | `batch-final.*` |
| FR-11 | 01:30:48–01:32:26 | Q3 전과 `dfc0b5b` | `fr11-*` |
| `-batch` 송신 | 01:32:39–01:33:18 | Q3 전 | `rsb-final-*` |
| 밀림 시험 다시 돌리기 | 01:33:27–01:38:16 | Q3 전과 `dfc0b5b` | `batch-lag3*`, `batch-lagline-t0.*` |
| 데스크톱 시험 전체 | 01:38:39–01:42:42 | Q3 전 | `desktop-final.csv`(시각과 `pause` 값은 대화 출력만) |
| `timer` 정밀도 확인 | 01:43:15–01:43:39 | (MATLAB만) | 이 기록(원본 파일 없음, 대화 출력만) |
| 고장 낸 사본 M00–M28 | 01:43:50–02:00:40 | Q3 전 | `mutants.log`, 사본별 로그 `mut-logs/` |
| ICMP 알림 E2 | 02:00:45–02:05:02 | (Python만) | `e2.log` |
| `-batch` 시험 전체 | 02:42:55–02:47:46 | Q3 뒤 | `batch-q3.*` |
| 고장 낸 사본 M00, M29–M35 | 02:47:47–02:51:14 | Q3 뒤 | `mutants-q3.log`, 사본별 로그 `mut-q3-logs/` |
| 데스크톱 시험 전체 | 02:51:39–02:55:46 | Q3 뒤 | `desktop-q3.csv`, 명령 창 출력 `desktop-q3.txt` |

## 단위 시험

| 실행 | 시각(걸린 시간) | 결과 | 실패·미완료 |
| --- | --- | --- | --- |
| `-batch`, Q3 뒤 | 12-07 02:42:55–02:47:46 (시험 273.5 s) | 253개: 통과 251, 실패 2, 미완료 0 | 실패 `tSgApp/lagLineAppearsAndClears`, `tVirtualBoard/noLossAfterLag`(아래). U14 통과 |
| 데스크톱(MCP), Q3 뒤 | 02:51:39–02:55:46 (시험 241.3 s) | 253개: 통과 251, 실패 2, 미완료 0 | 실패 `tSgApp/lagLineAppearsAndClears`, `tVirtualBoard/noLossAfterLag`. 시작 때 `pause(0.005)` 59번(첫 번 제외) 중앙값 16.17 ms, 95번째 17.04 ms |
| `-batch`, Q3 전 | 12-07 01:21:43–01:27:29 (시험 327.5 s) | 243개: 로그 합계 "통과 240 실패 2 미완료 2" | 아래 목록 |
| 데스크톱(MCP), Q3 전 | 01:38:39–01:42:42 (시험 237.6 s) | 243개: 통과 241, 실패 1, 미완료 1 | 실패 `tVirtualBoard/noLossAfterLag`, 미완료 U14. 시작 때 `pause(0.005)` 59번(첫 번 제외) 중앙값 15.97 ms, 95번째 16.59 ms(대화 출력만) |
| `-batch`, 고치기 전 | 12-06 22:58:12–23:02:08 (219.5 s) | 242개 모두 통과 | 없음(U14 통과) |
| 데스크톱, 고치기 전 | 12-06 23:03 시작 | 242개: 통과 241, 미완료 1 | 미완료 U14 |

`-batch` Q3 뒤 실행의 실패(`batch-q3.utf8.log`):

- `tSgApp/lagLineAppearsAndClears`: 검증 실패 셋. 밀림 줄은 멈춘 뒤 0.53 s에 나타났지만, 다시 읽은 뒤 따라잡지 못해 "따라잡은 뒤 지워짐", "0.1초 아래 1초 유지 뒤 지움", "따라잡은 뒤 2초 안에 지움"이 실패했다.
- `tVirtualBoard/noLossAfterLag`: 15초 안에 따라잡지 못했다(밀림 최대 4.75 s).
- 두 시험 모두 Q3 전 판, UDP 전(`dfc0b5b`)과 같은 모양이다(아래 "기존 밀림 시험 두 개의 실패"). Q3 뒤 판에서 바뀐 실행 코드는 TCP 경로를 지나지 않는다.

`-batch` Q3 전 실행의 실패와 미완료:

- 실패 `tSgApp/lagLineAppearsAndClears`(오류로 끝나 미완료로도 세임): `MATLAB:nonExistentField`. `SgApp.computeStatus`가 `stats = obj.Board.Stats` 바로 다음 줄에서 늘 있는 `streamSamples` 필드를 찾지 못했다.
- 실패 `tVirtualBoard/noLossAfterLag`: 15초 안에 따라잡지 못했다.
- 미완료: U14.

243개 = 기존 215개 + 이 단위의 새 시험 28개(`tVirtualBoardUdp` 20, `tSgApp` 5, `tSgAppText` 3). Q3 뒤 판은 253개다(Q3 A의 `skip…` 시험 10개: `tSignalSource` 9, `tCwToneSource` 1).

- 셈: MATLAB은 오류로 끝난 시험을 실패와 미완료에 함께 센다. 표의 수는 로그의 합계 줄 그대로다.
- 실행 명령
  - `-batch`: 시험 폴더의 `sw/host/matlab-sg`에서 `matlab -batch "disp(version); r = runtests('tests'); disp(table(r)); fprintf(합계 줄); assertSuccess(r)"`. 출력은 `batch-*.log`(cp949)와 `batch-*.utf8.log`다. Q3 뒤 판은 `rerun_q3.sh`로 돌렸다.
  - 데스크톱: MCP로 데스크톱 MATLAB에서 시험 폴더로 옮겨 `clear classes; rehash`, `pause(0.005)` 60번(첫 번을 빼고 중앙값과 95번째), `r = runtests('tests')`, `table(r)`의 이름·통과·실패·미완료·시간을 CSV로 쓴다.

### 기존 밀림 시험 두 개의 실패

- 이 단위에서 바꾸지 않은 TCP 경로의 시험이다.
- Q3 전 판으로 `-batch`에서 두 시험을 3번씩 다시 돌렸다(01:33:27–01:35:54). 6번 모두 실패했다. `noLossAfterLag`는 받는 쪽이 다시 읽은 뒤 따라잡지 못했고, `lagLineAppearsAndClears`는 읽는 동안에도 밀림이 보이는 것을 비롯해 검사 넷이 실패했다.
- UDP를 더하기 전의 코드(`sgudp-t0`, `dfc0b5b`)로도 `-batch`에서 돌렸다.
  - 01:36:05–01:37:10: `noLossAfterLag`가 1번 같게 실패했다. 이어 돈 `lagLineAppearsAndClears`가 첫 검사("읽는 동안에는 밀림 없음")에서 실패한 뒤 MATLAB이 접근 위반(0xC0000005, 셸 종료 코드 139)으로 끝났다. 시작 때 `pause(0.005)` 중앙값은 15.72 ms, 95번째 16.19 ms였다(횟수는 로그에 없어 관측 못 함).
  - 01:37:20–01:38:16: `lagLineAppearsAndClears`를 2번 다시 돌렸다. 2번 모두 Q3 전 판과 같은 검사 넷이 실패했다.
  - 그래서 이 단위의 변경 때문이 아니라고 본다.
- 실패한 모양은 작업 261203의 [`sg-scpi/measurements.md`](../../../261203-matlab-sg-jetson/construction/sg-scpi/measurements.md) "발견한 것" 2, 3과 같다. 2는 `nonExistentField`와 비정상 종료, 3은 `-batch`의 시간 간격과 밀림 시험이다.
- 이번에 새로 안 것은 데스크톱 MATLAB도 창이 보이지 않으면 `timer`가 약 16 ms 단위로 돈다는 것이다(아래 "발견한 것" 2).
  - Q3 전 데스크톱 실행에서 창을 띄우지 않는 `noLossAfterLag`만 실패하고, 창을 띄우는 `lagLineAppearsAndClears`는 통과했다. 이 관측과 맞는다.
  - Q3 뒤 데스크톱 실행(02:51)에서는 `lagLineAppearsAndClears`도 실패했다. "0.1초 아래 1초 유지 뒤 지움"에서 0.87초가 기준 0.95초에 못 미쳤다. 이 실행의 시작 때 `pause(0.005)` 중앙값은 16.17 ms였다(창이 보이지 않을 때의 값).
  - 12-06 22:58의 `-batch`에서 둘 다 통과한 까닭은 확인하지 못했다.

### 시험이 확인한 것 (설계의 시험 표와 대응)

판정은 Q3 뒤 판의 두 실행(`-batch` 02:42, 데스크톱 02:51:39)의 결과다. Q3 전 판의 결과는 위 표에 있다.

| ID | 시험 | 요구사항 | 판정 |
| --- | --- | --- | --- |
| U1 | `udpOffRepliesEnosys` | FR-02, FR-11 | 통과 |
| U2 | `badTransportGetsEinval` | FR-01 | 통과 |
| U3 | `transportWhileStreamingRejected` | FR-01 | 통과 |
| U4 | `datagramSizeLimit` | FR-04 | 통과 |
| U5 | `udpPortBusyGivesEio` | FR-01 | 통과 |
| U6 | `normalUdpStream`(헤더 검사는 Q3 뒤 판에서 더함) | FR-05, FR-06 | 통과 |
| U7 | `newPortEachStream` | FR-06, FR-08 | 통과 |
| U8 | `backToTcpClosesUdp` | FR-01, FR-11 | 통과 |
| U9 | `skipAfterStall`(신호원 번호 확인은 Q3 뒤 판에서 더함) | FR-07 | 통과 |
| U10 | `burstCapAndSkipAccounting` | NFR-08, FR-07 | 통과 |
| U11 | `stopOrder` | FR-08 | 통과 |
| U12 | `clientLeavingStopsUdp` | FR-09 | 통과 |
| U13 | `keepAliveFollowsTransport` | FR-09 | 통과 |
| U14 | `receiverPortClosed` | FR-10 | 통과(두 실행 모두) |
| U15 (a) | `sendFailureClosesConnection` | FR-10 | 통과 |
| U15 (b) | `wouldBlockCountsAsSkip` | FR-10, FR-07 | 통과 |
| U16 | `udpAllowedLockedWhileConnected` | FR-02 | 통과 |
| U17 | `seqWrapsAround` | FR-06 | 통과 |
| U18 | `burstFollowsInterval` (더함) | NFR-08 | 통과 |
| U19 | `sendLoopReportsFailures` (더함) | FR-10 | 통과 |
| A1 | `udpAllowedButtonLocksWhileConnected` | FR-02 | 통과 |
| A2 | `transportAndUdpRows` | FR-03 | 통과 |
| A3 | `udpTimerRunsOnlyWhileUdp` | ADR-04 | 통과 |
| A4 | `udpAllowedSurvivesReopen` | FR-02 | 통과 |
| A5 | `statusEveryFollowsDataPath` (더함) | Q2 | 통과 |
| X1–X3 | `tSgAppText`의 `transport…` 3개 | FR-03 | 통과 |
| S1 | `tSignalSource/skipMatchesContinuous` 8개(cw, bpsk, qpsk, 8psk, 16qam, 64qam, am, fm) | FR-07(Q3 A) | 통과 |
| S2 | `tSignalSource/skipManySymbols` | FR-07(Q3 A) | 통과 |
| S3 | `tCwToneSource/skipMatchesContinuous` | FR-07(Q3 A) | 통과 |
| 기존 215개 | 고치지 않음 | FR-11 | 위 밀림 시험 두 개 말고 통과 |

시험별로 덧붙일 것:

- U6: Q3 뒤 판에서 데이터그램마다 magic, version, reserved(0), DATA의 fmt(1)를 본다(`UdpReceiver`의 `headerOk`). 고장 낸 사본 M34, M35가 이 검사로 잡혔다.
- U9: Q3 뒤 판에서 톤을 25,001 Hz로 바꿨다. 25 kHz는 Fs 250 kHz에서 주기가 10샘플이라 건너뛰는 양(360샘플 단위)의 약수여서, 신호원을 옮기지 않아도 같은 값이 나와 고장을 숨긴다.
  - 건너뛴 뒤의 IQ(int16)를 같은 번호에서 시작한 `CwToneSource`의 출력과 허용 오차 0으로 비교한다. 위상을 샘플 번호로 계산하므로 같은 번호면 같은 값이어야 한다. 고장 낸 사본 M29가 이 검사로 잡혔다.
- `skip…` 시험(S1–S3): 건너뛴 경로와 건너뛰지 않고 만든 경로의 int16 값 차이를 1까지 허용한다. 디지털 변조는 블록마다 다른 심볼 구간으로 필터를 돌려 부동소수점 합의 순서가 달라지고 반올림이 1 다를 수 있기 때문이다. 건너뛰는 양은 심볼 주기와 톤 주기의 배수가 아니게 골랐다(1,237, 3, 5,003 등).
- Q3 뒤 진단: U10은 `-batch` 조건 1 4,512개, 최대 55(상한 55), 건너뜀 369,000 샘플 2번, 조건 2 8,622개, 최대 222(상한 222), 건너뜀 2,266,020 샘플 6번. 데스크톱은 조건 1는 4,478개, 최대 55(상한 55), 건너뜀 372,960 샘플 2번; 조건 2는 8,634개, 최대 222(상한 222), 건너뜀 2,299,500 샘플 6번. U18은 `-batch` 기다린 24.5–28.1 ms 뒤 55개, 데스크톱 기다린 27.4–31.2 ms 뒤 55개(`desktop-q3.txt`).
- U10: `-batch`와 데스크톱 모두에서 건너뜀이 생겼다. 받은 수와 건너뛴 양이 통계와 맞았다.
  - Q3 전 데스크톱 진단(대화 출력만): 조건 1은 데이터그램 4,347개, 한 번에 최대 55(상한 55), 건너뜀 376,560 샘플 2번. 조건 2는 8,591개, 최대 222(상한 222), 건너뜀 2,275,740 샘플 6번.
  - Q3 전 `-batch` 진단(`batch-final.utf8.log`): 조건 1은 4,244개, 건너뜀 366,840 샘플. 조건 2는 6,818개, 건너뜀 2,383,020 샘플.
- U12: RST로 끊으면 `lastError`가 "…(소켓 오류 10054)"이고, FIN이면 "소켓 오류"가 없다.
- U14: 미완료는 시험이 PC의 ICMP 알림을 직접 확인한 뒤 낸 것이다.
  - 통과: 12-06 22:58의 `-batch`(Q2 전 코드), 고장 낸 사본의 대조군(M00, 12-07 01:43:50, `-batch`, Q3 전 판).
  - 검증 실패: 12-06 22:48의 `-batch`(`batch-suite-t2`, 그 전 판). 알림을 받지 못했다. 이 뒤에 미완료로 끝내게 바꿨다(아래 "달라진 것" 3).
  - Q3 뒤 판: `-batch`(02:42–02:47) 통과, 고장 낸 사본 대조군 M00(02:47:47) 통과, 데스크톱(02:51:39) 통과. 고장 낸 사본 M34, M35(02:49–02:51)에서는 미완료였다.
- U15 (a): START의 ACK를 읽은 뒤 실패하게, 100번째 데이터그램에서 10051을 낸다.
- U18: 진단은 "기다린 26.5–30.1 ms 뒤 55개(10 ms 27, 20 ms 55)"다(Q3 전 데스크톱, 대화 출력만). Q3 전 `-batch` 로그에서는 기다린 시간이 27.3–34.6 ms였다.
- U19: 정상, 소켓 예외(10013), 소켓 예외가 아닌 .NET 예외(−1), 다시 정상을 본다.
- A5: 3초 동안 "스트림 시간" 칸이 바뀐 횟수다. UDP 2–3번, TCP 10–12번(Q3 전 `-batch`, 데스크톱. 데스크톱 값은 대화 출력만). 기준은 UDP 1–5번, TCP 6번 이상이다.

## 시험이 실패할 수 있는지 (일부러 고장 낸 사본)

- 방법: `mutants.py`(저장소 코드 아님).
  - 사본마다 시험 폴더의 `sw`를 복사하고 코드 한 곳을 틀리게 바꿨다. 바꿀 글이 정확히 한 번 나오는지 스크립트가 확인한다.
  - M00–M28은 Q3 전 판(`sgudp-t3`)과 그때의 시험으로 돌렸다. Q3 뒤에는 M29–M35와 대조군 M00을 Q3 뒤 판(`sgudp-t4`)으로 돌렸다(아래).
  - 그 뒤 `matlab -batch`로 정한 시험만 돌렸다: `tVirtualBoardUdp` 20개, `tSgApp`의 `udp…`·`transport…`·`statusEvery…` 5개, `tSgAppText`의 `transport…` 3개.
  - M00은 바꾸지 않은 대조군이다.
- 시각: 12-07 01:43:50–01:59:35(M00–M28). M28만 01:59:58–02:00:40에 다시 돌렸다. 사본별 로그(`M00.log`–`M28.log`)는 임시 폴더에서 `mut-logs/`로 옮겼다.
  - M28의 첫 실행은 MATLAB이 접근 위반(종료 코드 0xC0000005)으로 끝나 결과 줄이 없었다. 첫 실행의 기록은 `mutants-run1.log`다.
- 결과: 대조군 M00은 28개 모두 통과했다(U14 포함). M01–M28 28개는 모두 시험이 잡았다.
  - 잡았다는 것은 적어도 한 시험이 **실패**했다는 뜻이다(미완료만으로 잡은 사본은 없음).
  - 표의 미완료 17개 중 13개(M12 1, M13 1, M15 7, M16 1, M17 1, M23 2)는 시험이 오류로 끝나 실패와 미완료에 함께 센 것이다.
  - U14가 ICMP 알림을 받지 못해 미완료로 끝난 것은 M08, M09, M10, M21의 4개다. 앞 시험들이 알림을 다 써서 생긴 것으로 본다(아래 "ICMP 알림", 확인하지 않음).

| ID | 바꾼 것 | 요구사항 | 시험 수: 실패, 미완료 | 실패하거나 미완료로 끝난 시험 |
| --- | --- | --- | --- | --- |
| M00 | 대조군 | 바꾸지 않음 | 28개: 실패 0, 미완료 0 | - |
| M01 | UDP 허용을 꺼도 TRANSPORT를 받아들임 | FR-02 | 20개: 실패 1, 미완료 0 | `udpOffRepliesEnosys` |
| M02 | 전송 중 TRANSPORT를 받아들임 | FR-01 | 20개: 실패 1, 미완료 0 | `transportWhileStreamingRejected` |
| M03 | UDP 연결의 CONFIG에서 크기 한도를 보지 않음 | FR-04 | 20개: 실패 1, 미완료 0 | `datagramSizeLimit` |
| M04 | TRANSPORT(UDP)에서 받아 둔 CONFIG의 크기 한도를 보지 않음 | FR-04 | 20개: 실패 1, 미완료 0 | `datagramSizeLimit` |
| M05 | START에서 UDP seq를 처음 값으로 되돌리지 않음 | FR-06 | 20개: 실패 5, 미완료 0 | `normalUdpStream`, `newPortEachStream`, `burstCapAndSkipAccounting`, `stopOrder`, `seqWrapsAround` |
| M06 | UDP DATA도 TCP seq(TxSeq)를 늘림 | FR-06 | 20개: 실패 8, 미완료 0 | `transportWhileStreamingRejected`, `normalUdpStream`, `newPortEachStream`, `burstCapAndSkipAccounting`, `stopOrder`, `receiverPortClosed`, `wouldBlockCountsAsSkip`, `seqWrapsAround` |
| M07 | 건너뛸 때 first_sample을 옮기지 않음 | FR-07 | 20개: 실패 2, 미완료 0 | `skipAfterStall`, `burstCapAndSkipAccounting` |
| M08 | 한 번에 보내는 양의 상한 없음 | NFR-08 | 20개: 실패 2, 미완료 1 | `burstCapAndSkipAccounting`, `burstFollowsInterval`, `receiverPortClosed` |
| M09 | n_blocks 자동 종료에서 ACK(STOP)을 마지막 묶음보다 먼저 보냄 | FR-08 | 20개: 실패 1, 미완료 1 | `stopOrder`, `receiverPortClosed` |
| M10 | STOP의 ACK 뒤에 같은 호출에서 한 번 더 보냄 | FR-08 | 20개: 실패 1, 미완료 1 | `stopOrder`, `receiverPortClosed` |
| M11 | TRANSPORT(UDP)에서 keepalive를 켜지 않음 | FR-09 | 20개: 실패 3, 미완료 0 | `clientLeavingStopsUdp`, `keepAliveFollowsTransport`, `receiverPortClosed` |
| M12 | 연결이 끝나도 UDP 소켓을 닫지 않음 | FR-09 | 20개: 실패 1, 미완료 1 | `clientLeavingStopsUdp`(오류로 실패이자 미완료) |
| M13 | 받는 포트 닫힘 알림(10054)에 MATLAB 오류를 냄 | FR-10 | 20개: 실패 1, 미완료 1 | `receiverPortClosed`(오류로 실패이자 미완료) |
| M14 | 보내다 막힌(10035) 나머지를 건너뜀으로 세지 않음 | FR-07, FR-10 | 20개: 실패 1, 미완료 0 | `wouldBlockCountsAsSkip` |
| M15 | 목적지를 TCP 상대의 IP가 아닌 곳(127.0.0.2)으로 | FR-05 | 20개: 실패 9, 미완료 7 | `transportWhileStreamingRejected`, `normalUdpStream`, `newPortEachStream`, `skipAfterStall`, `burstCapAndSkipAccounting`, `stopOrder`, `sendFailureClosesConnection`, `wouldBlockCountsAsSkip`, `seqWrapsAround` |
| M16 | TRANSPORT(TCP)가 UDP 소켓을 닫지 않음 | FR-01, FR-11 | 20개: 실패 2, 미완료 1 | `backToTcpClosesUdp`, `keepAliveFollowsTransport` |
| M17 | UDP 소켓을 서버 포트가 아닌 임시 포트에 묶음 | FR-05 | 20개: 실패 2, 미완료 1 | `udpPortBusyGivesEio`, `normalUdpStream` |
| M18 | 상한이 지난 시간을 따르지 않음(늘 10 ms 분량) | NFR-08, Q1 A | 20개: 실패 3, 미완료 0 | `normalUdpStream`, `skipAfterStall`, `burstFollowsInterval` |
| M19 | 상한의 최대(20 ms 분량)가 없음 | NFR-08, Q1 A | 20개: 실패 3, 미완료 0 | `skipAfterStall`, `burstCapAndSkipAccounting`, `burstFollowsInterval` |
| M20 | 송신 반복문이 소켓 예외의 번호 대신 0을 남김 | FR-10 | 20개: 실패 1, 미완료 0 | `sendLoopReportsFailures` |
| M21 | 송신 반복문이 시작할 때 오류 번호를 0으로 되돌리지 않음 | FR-10 | 20개: 실패 1, 미완료 1 | `receiverPortClosed`, `sendLoopReportsFailures` |
| M22 | SG 화면: 두 번째 timer를 멈추지 않음 | ADR-04 | 5개: 실패 1, 미완료 0 | `udpTimerRunsOnlyWhileUdp` |
| M23 | SG 화면: 새 보드에 UDP 허용을 넘기지 않음 | FR-02 | 5개: 실패 4, 미완료 2 | `udpTimerRunsOnlyWhileUdp`, `udpAllowedSurvivesReopen`, `transportAndUdpRows`, `statusEveryFollowsDataPath` |
| M24 | SG 화면: 연결 중에도 UDP 허용을 바꾸려 함 | FR-02, A-02 | 5개: 실패 1, 미완료 0 | `udpAllowedButtonLocksWhileConnected` |
| M25 | SG 화면 글자: 건너뜀 칸에 데이터그램 수를 보임 | FR-03 | 3개: 실패 1, 미완료 0 | `transportUdpAndSkips` |
| M26 | 끊긴 연결의 소켓 오류 번호를 읽지 않음(늘 0) | FR-09 | 20개: 실패 1, 미완료 0 | `clientLeavingStopsUdp` |
| M27 | SG 화면: UDP 전송 중에도 상태 칸을 0.25초마다 다시 씀 | Q2 A | 5개: 실패 1, 미완료 0 | `statusEveryFollowsDataPath` |
| M28 | SG 화면: TCP일 때도 상태 칸을 1초마다 다시 씀 | Q2 A, FR-11 | 5개: 실패 1, 미완료 0 | `statusEveryFollowsDataPath` |

설계가 예로 든 사본 중 "두 번째 timer를 멈추지 않음"은 M22다. 나머지도 위 표에 모두 있다.

## FR-11: 참조 클라이언트로 본 TCP 모드

- 방법: 같은 PC에서 두 판의 `run_signal_board`를 `matlab -batch`로 차례로 띄우고, 같은 `pc_client.py`로 받았다.
  - 두 판은 Q3 전 판(`sgudp-t3`)과 UDP를 더하기 전(`sgudp-t0`, `dfc0b5b`)이다. Q3 뒤 판의 바뀐 실행 코드는 UDP 모드에서 건너뛸 때만 지나므로 이 비교에 닿지 않는다.
  - `run_signal_board`는 127.0.0.1:5137, "UDP 허용" 기본값(끔), CW 기본 설정이다.
  - `pc_client.py`의 두 회차는 1 MS/s, `ch_mask` 3, `pkt_samples` 4096이다.
    - 200블록 회차
    - 4초 동안 받은 뒤 STOP을 보내는 회차
  - 스크립트는 `fr11_run.sh`, `fr11_client.sh`다(`fr11_client.sh`는 임시 폴더에서 결과 폴더로 옮김).
- 결과:

| 회차 | `dfc0b5b` | Q3 전 판 | 비교 |
| --- | --- | --- | --- |
| 200블록 | 6,553,600 B, PASS(sequence, continuity, size) | 같음 | 캡처 파일이 바이트까지 같음(`cmp`) |
| 4초 | 980블록, 32,112,640 B, PASS | 984블록, 32,243,712 B, PASS | 앞 32,112,640 B가 바이트까지 같음 |

- 판정: 참조 클라이언트로 본 결과는 같다. 4초 회차의 블록 수 차이는 STOP을 보낸 시각의 차이다. FR-11 전체의 판정은 아래 "요구사항과 완료 조건"이다(기존 시험 두 개가 실패).

## P7: NFR-08 측정 (PC 안)

- 방법
  - SG: 데스크톱 MATLAB의 `SgApp`. 127.0.0.1:5137, "UDP 허용" 켬, RF 켬, CW, 창을 띄운 채(최소화하지 않음).
  - 받는 쪽: PC의 Python 도구 `udp_rx_probe.py`.
  - 회차: 준비 실행 1번(1 MS/s 1채널) 뒤 조건 8개를 10초씩 1번 했다.
  - 측정 고리: `p7_setup.m`, `p7_dump.m`(저장소 코드 아님). 기록한 것은 아래 셋이다.
    - SG 통계
    - 두 번째 timer가 부른 `pump()`의 실행 시간(`SgApp.UdpTickDurations`의 그 스트림 몫)
    - `pump()`를 부른 시각의 간격(첫 간격 제외)
- 결과: 받는 쪽은 모든 조건에서 잃음 0, 늦게 옴·중복 0, 형식 오류 0, 건너뜀 0이다.

| 조건 | 데이터그램 | 건너뜀 | 한 번 최대(상한 20 ms 분량) | 최대 밀림 | `pump()` 실행: n, 중앙값, 95번째, 최대 | `pump()` 간격: 중앙값, 95번째, 최대 |
| --- | --- | --- | --- | --- | --- | --- |
| 0.25 MS/s 1채널 | 6,947 | 0 | 9 (13) | 13.4 ms | 1,862, 0.61, 1.00, 2.56 ms | 5.23, 6.66, 13.11 ms |
| 0.25 MS/s 2채널 | 13,898 | 0 | 16 (27) | 11.7 ms | 1,862, 0.62, 0.97, 2.45 ms | 5.19, 6.57, 11.45 ms |
| 0.5 MS/s 1채널 | 13,921 | 0 | 27 (27) | 116.8 ms | 1,768, 0.74, 1.32, 27.26 ms | 5.28, 6.85, 71.37 ms |
| 0.5 MS/s 2채널 | 27,737 | 0 | 55 (55) | 176.1 ms | 1,664, 0.81, 1.47, 33.76 ms | 5.31, 7.00, 125.94 ms |
| 1 MS/s 1채널 | 27,798 | 0 | 55 (55) | 63.2 ms | 1,827, 0.83, 1.34, 36.73 ms | 5.25, 6.79, 73.73 ms |
| 1 MS/s 2채널 | 55,641 | 0 | 111 (111) | 59.6 ms | 1,823, 0.96, 1.51, 15.57 ms | 5.30, 6.80, 63.18 ms |
| 2 MS/s 1채널 | 55,643 | 0 | 111 (111) | 130.0 ms | 1,747, 1.06, 1.75, 36.97 ms | 5.32, 6.97, 94.23 ms |
| 2 MS/s 2채널 | 111,084 | 0 | 222 (222) | 78.8 ms | 1,745, 1.25, 2.05, 39.24 ms | 5.37, 7.35, 84.49 ms |

- `pump()` 간격의 수는 조건마다 실행 수보다 1 작다(1,744–1,861개).
- 판정: NFR-08 통과.
  - 한 번에 보낸 수가 모든 조건에서 20 ms 분량 이하다.
  - 0.5 MS/s부터는 그 상한에 닿았다. 직전 차례 뒤 10 ms 넘게 지난 때다(`pump()` 간격 최대 63–126 ms).
  - "10 ms 분량, 지난 시간이 길면 그만큼"이라는 규칙 자체는 U18이 본다.
- 덧붙임: 최대 밀림이 건너뛰는 기준 0.2초에 가까웠다(최대 176.1 ms). 아래 "발견한 것" 6을 본다.

## `-batch`의 `run_signal_board` (PC 안)

- 방법: `matlab -batch`의 `run_signal_board`에서 1 MS/s 1채널을 10초 받았다(`rsb_batch.sh`).
  - 설정: "UDP 허용" 켬, 127.0.0.1:5137, `Duration` 30, `ReportEvery` 5.
- 결과:
  - 받는 쪽: 데이터그램 27,813, 잃음 0, 건너뜀 0.
  - 도착 묶음(1 ms보다 짧은 간격으로 이어 온 것) 778개: 중앙값 43, 95번째 48, 최대 55.
  - 묶음 사이 간격 774개: 중앙값 15.4 ms, 95번째 17.5 ms.
  - SG 통계: `udpDatagrams` 27,813, `udpSkippedSamples` 0, `udpMaxBurst` 55.
- 판정: 3.2의 계산과 다르다.
  - 3.2는 "상한 10 ms로는 `-batch`의 15.8 ms 간격을 따라잡지 못해 건너뛴다"고 계산했다.
  - Q1 A로 바꾼 상한(지난 시간 분량, 최대 20 ms)으로는 건너뛰지 않았다.
  - 대신 한 번에 15.4 ms 분량(43개)씩, 많게는 20 ms 분량(55개)씩 보낸다.

## 실제 연결 확인 G1–G3 (젯슨 표시기, `run-069`)

- 방법
  - SG: PC의 `SgApp`(데스크톱 MATLAB). 192.168.55.100:5000, "UDP 허용" 켬, RF 켬, CW. 창을 띄운 채이고, 측정 고리 `p7_setup`을 달았다.
  - 젯슨: 표시기를 `python3 -m iqviewer --transport udp --no-gui`로 실행했다(`jrun.sh`, `gseq.sh`, `gseq3.sh`, 최소화 비교는 `gseqmin.sh`). 회차마다 앞뒤의 `/proc/net/snmp`와 회차 끝의 온도를 남겼다.
  - 블록 크기는 표시기의 UDP 기본값이다(1채널 360, 2채널 180).
- G1과 G3은 준비 실행 없이 1번씩 잰 참고값이다. G2는 준비 실행(5초) 1번 뒤 20초씩 3번 쟀고, 준비 실행은 비교에서 뺐다.

| 회차 | 조건 | 표시기: 받음, 잃음(비율), SG 건너뜀(계산), 형식 오류 | 표시기: 늦은 정도 중앙값/95번째/최대, CPU | 커널 버림(`RcvbufErrors`) | SG: 데이터그램, 건너뜀, 한 번 최대, 최대 밀림 | SG `pump()` 간격 중앙값/95번째/최대 |
| --- | --- | --- | --- | --- | --- | --- |
| G1 | 1 MS/s 1채널 60초 | 166,291, 0, 0, 0 | 12.6/37.3/171.3 ms, 26.3 % | 0 | 166,501, 0, 55, 161.6 ms | 5.36/6.59/169.22 ms |
| G2 준비 | 2 MS/s 2채널 5초 | 52,021, 1,888 (3.5 %), 0, 0 | 12.1/22.2/79.3 ms, 93.8 % | 1,947 | 54,644, 0, 222, 67.5 ms | 5.39/6.61/85.63 ms |
| G2 r1 | 2 MS/s 2채널 20초 | 214,046, 7,074 (3.2 %), 0, 0 | 11.8/21.4/84.8 ms, 88.6 % | 7,109 | 221,976, 0, 222, 73.9 ms | 5.41/6.62/73.13 ms |
| G2 r2 | 같음 | 211,800, 9,239 (4.2 %), 0, 0 | 15.1/25.7/183.6 ms, 88.9 % | 9,291 | 221,775, 0, 222, 171.0 ms | 5.42/6.66/133.17 ms |
| G2 r3 | 같음 | 213,626, 7,487 (3.4 %), 0, 0 | 20.5/28.2/143.0 ms, 88.8 % | 7,546 | 222,212, 0, 222, 126.6 ms | 5.40/6.62/81.20 ms |
| G3 | "UDP 허용" 끔, 1 MS/s 1채널 30초 | `transport` "TCP", `transport_note` "보드가 UDP를 받지 않음(−38)", 받음 82,822, 잃음 0 | 55.2/70.9/101.4 ms, 30.9 % | 0 | (TCP) 채널당 29,866,680 샘플, 29.919 s, 최대 밀림 0.076 s | 해당 없음 |

- SG `pump()` 실행 시간은 회차마다 `UdpTickDurations`의 최근 2,000개에서 첫 값을 뺀 1,999개다(G2 준비는 871개). `pump()` 간격의 수는 G1 10,580개, G2 r1–r3 3,528·3,512·3,549개다.
  - G1: 중앙값 0.90 ms, 95번째 1.51 ms, 최대 39.29 ms.
  - G2 r1–r3: 중앙값 1.24–1.48 ms, 95번째 1.96–2.12 ms, 최대 25.5–36.5 ms.
- 판정
  - G1: 통과(잃음 0, 건너뜀 0, 형식 오류 0).
  - G3: 통과(−38을 받고 TCP로 받음).
  - G2: 손실과 SG 부담을 기록했다. 기록만 하는 조건이다(NFR-03).
- G2의 손실은 표시기의 커널 버림과 거의 같다. 받는 쪽(젯슨)이 따라가지 못한 몫이다. SG는 건너뛰지 않았다.
  - `viewer-udp`에서 Python 시험 보드(`udp_board.py`)로 같은 조건(2 MS/s 2채널, 20초)을 받았을 때의 손실: J3 3회차 981, 9, 0개(약 222,900개 중, 표시기 CPU 91.7–92.5 %), K2 0.47 %(1,052/222,375).
  - 이번(3.2–4.2 %)은 K2의 약 7–9배다. 아래 "발견한 것" 5를 본다.
- 표시기가 센 수가 SG가 보낸 수보다 조금 적다.
  - G1: 받음 166,291 + 정지 뒤 128 = 166,419 < SG 166,501.
  - 젯슨 커널이 받은 UDP 데이터그램(`InDatagrams` 차이 166,522, 다른 UDP 포함)은 SG가 보낸 수보다 많았다.
  - 표시기가 ACK(STOP) 뒤 100 ms 안에 소켓 버퍼에서 다 읽지 못한 것으로 추정한다(확인하지 않음).
- SG가 건너뛴 샘플의 두 셈이 같았다(아래 두 비교, 건너뜀이 있던 8개 회차 모두).
  - 표시기가 `first_sample`로 계산한 "SG 건너뜀"
  - SG 통계 `udpSkippedSamples`

### 고치기 전 (G 재실행, `run-064`, 12-06 23:29:46–23:32:03)

같은 방법이고, 상태 칸을 0.25초마다 다시 쓰던 코드다.

| 회차 | SG 건너뜀(보낸 것 + 건너뜀 중 비율) | 표시기 잃음(비율) | SG 최대 밀림 | `pump()` 간격 95번째 |
| --- | --- | --- | --- | --- |
| G1 1 MS/s 1채널 60초 | 7,518,240 샘플 (12.5 %) | 117 (0.08 %) | 273.1 ms | 57.5 ms |
| G2 r1 | 6,133,320 (15.4 %) | 59,461 (32.0 %) | 252.4 ms | 76.1 ms |
| G2 r2 | 7,274,520 (18.3 %) | 66,955 (37.4 %) | 273.4 ms | 88.9 ms |
| G2 r3 | 6,134,760 (15.5 %) | 62,703 (34.0 %) | 256.9 ms | 81.1 ms |

- 원인 조사(E1)와 고친 방법은 아래 "발견한 것" 1이다.
- 고친 뒤(위 표)에는 같은 조건에서 SG 건너뜀이 0이다.
- 표시기 손실도 2 MS/s 2채널에서 고치기 전 7.2–37.4 %(아래 G 첫 시도의 끝난 두 회차 포함)에서 3.2–4.2 %로 줄었다. SG가 밀린 뒤 상한(222개)만큼 몰아 보내는 일이 줄어서로 본다(확인하지 않음).

### 창을 최소화한 비교 (`run-069`, 01:16:23–01:17:52)

- 같은 연결이고, SG 창만 최소화했다.
- G1m·G2m은 준비 실행 없이 1번씩 잰 참고값이다(`gseqmin.sh`).
- 구현 질문 Q2의 답 A는 "보내는 동안 창을 최소화하라"고 README에 적기로 했다. 그 근거는 E1c(PC 안에서 최소화하면 길게 멈추지 않음)였다. 이 비교는 그 안내를 확인하려는 것이다.

| 회차 | SG 건너뜀(비율) | 표시기 잃음(비율) | 표시기 CPU | SG `pump()` 간격 중앙값/95번째 |
| --- | --- | --- | --- | --- |
| G1m 1 MS/s 1채널 20초 | 0 | 0 | 25.1 % | 16.07/48.92 ms |
| G2m r1 2 MS/s 2채널 20초 | 366,300 (0.9 %) | 37,234 (17.1 %) | 76.1 % | 15.82/50.31 ms |
| G2m r2 | 1,590,840 (4.0 %) | 37,438 (17.8 %) | 72.8 % | 15.92/53.84 ms |
| G2m r3 | 1,869,840 (4.7 %) | 36,947 (17.7 %) | 71.9 % | 15.91/52.86 ms |

- 판정: 최소화하면 나빠진다.
  - `pump()`가 약 16 ms마다만 불려 한 번에 많이 몰아 보낸다.
  - 건너뜀이 생기고, 젯슨 손실이 약 5배가 됐다.
  - README의 안내를 "최소화하거나 다른 창 뒤에 두지 않음"으로 바꿨다(구현 질문 Q2에 덧붙임).
- 까닭은 아래 "발견한 것" 2(창이 보이지 않으면 `timer`가 거칠어짐)다.
- E1c와 결과가 다른 까닭은 확인하지 못했다.
  - E1c(PC 안, 20초)에서는 SG 쪽 `pump()` 간격 95번째가 23.5 ms였다(구현 질문 Q2 표, 원본 파일 없음). 받는 쪽 묶음 간격 95번째는 18.3 ms였다.
  - 여기서는 SG 쪽 `pump()` 간격 95번째가 49–54 ms였다.

## E1: 상태 칸 다시 쓰기 조사 (Q2 전 코드)

- 공통 조건
  - 위상 분석의 자료는 고치기 전 G 재실행(`run-064`, PC SG → 젯슨)의 4번째 스트림(G2 r2)의 SG 쪽 기록이다. 50 ms timer 실행 시간을 다섯 위상으로 나눴다(위상마다 40개: 최근 200주기). 이 timer는 5주기마다 상태 칸을 다시 쓴다.
  - 상태 칸을 다시 쓰는 위상만 길었다: 중앙값 88.7 ms, 95번째 128.8 ms, 최대 180.1 ms(대화 출력만).
  - 그동안 UDP 송신 `timer`가 돌지 못했다(같은 MATLAB 안의 두 `timer`는 콜백이 겹치지 않음).
- 아래 셋은 데스크톱 MATLAB의 `SgApp`과 PC 안 받는 도구로 2 MS/s 2채널을 잰 것이다(PC 안). 받는 쪽 값은 `e1*-rx.log`에 있고, SG 쪽 값(다시 쓰는 주기, 건너뜀, 최대 밀림, timer 실행)은 대화 출력만 있다.

| 회차 | 조건 | 결과 |
| --- | --- | --- |
| E1a | 창 띄움, profiler 15초(`e1_profile.m`) | 아래 목록 |
| E1b | 창 띄움, profiler 없음, 20초 | 다시 쓰는 주기 최대 69.4 ms. 건너뜀 0, 최대 밀림 127.5 ms. 받는 쪽 묶음 사이 간격 중앙값 5.09 ms, 95번째 6.51 ms |
| E1c | 창 최소화, 20초 | 50 ms timer 실행이 모두 8.7 ms 이하. 건너뜀 0, 최대 밀림 23 ms, SG `pump()` 간격 95번째 23.5 ms. 받는 쪽 묶음 사이 간격 중앙값 15.16 ms, 95번째 18.31 ms(`timer`가 거칠어짐) |

E1a:

- `refreshStatus` 한 번 평균은 4.6 ms였다. `sendDueUdp` 3,001번은 1회 1.45 ms, `udpSendBatch`는 1회 0.55 ms였다.
- `profile('info')`가 0.9초 멈춰 건너뜀 1,812,600 샘플이 생겼다. 그래서 함수 비용만 쓴다.

이 조사로 구현 질문 Q2를 만들었다. 답 A는 UDP로 보내는 동안 상태 칸을 1초마다 다시 쓰는 것이다.

## G 첫 시도: Windows 방화벽 (`run-064/attempt1`, 12-06 23:23–23:26)

- 무엇이 있었나
  - SG가 192.168.55.100에 UDP 소켓을 처음 묶을 때 Windows 방화벽 확인 창이 떴다.
  - 그 사이 Windows가 "MATLAB R2026b" 인바운드 차단 규칙(TCP, UDP, 공용)을 만들었다(23:23:53.78).
  - 이 규칙은 TCP 5000 포트 허용 규칙보다 앞선다.
  - SG의 keepalive가 4.8초 뒤(23:23:58.606) G1의 연결을 닫았다.
- 이때 `SO_ERROR`는 0이었다. 그래서 끊긴 까닭의 오류 번호를 읽는 방법을 바꿨다(아래 "구현하면서 계획과 달라진 것" 4).
- 확인 창에서 허용을 고른 뒤(23:25:26.27–.41, Windows 이벤트 2097·2099) 규칙이 허용으로 바뀌었다.
- 방화벽을 허용한 뒤 G2 r2(23:25:28–23:25:49)와 r3(23:25:51–23:26:12)은 끝까지 돌았다. G2 준비와 r1은 차단 중이라 연결하지 못했다.
  - 고치기 전 코드인데 SG 건너뜀이 0이었다. SG 최대 밀림 198.1·160.8 ms, 50 ms timer 실행 95번째 40.0·50.7 ms.
  - 표시기 잃음 20,405개(9.2 %)·15,902개(7.2 %), 커널 버림 20,520·15,943.
  - SG 쪽 값은 `sg-streams.json`의 2 MS/s 스트림 두 개다. `gsum.py`는 회차 이름을 순서로 붙여 이 둘에 g1, g2-warm이라는 잘못된 이름을 붙인다.
  - 약 3분 뒤 같은 코드로 다시 한 "고치기 전" 회차는 15.4–18.3 %를 건너뛰었다. 같은 코드에서 이렇게 달라진 까닭은 확인하지 못했다.
  - G1은 연결이 끊기기 전 4.8초 동안 표시기가 계산한 SG 건너뜀이 237,600 샘플이었다.
- 이 첫 시도의 회차는 위 표의 비교에서 뺐다. 처음부터 다시 한 것이 위 "고치기 전"이다.
- README(SG)의 방화벽 절에 적었다. 이 PC에서 1번 본 것이며, 미리 규칙을 만들어 두는 명령은 확인하지 않았다.

## ICMP 알림 (U14 미완료)

- 받는 쪽 포트가 닫힌 것은 Windows가 주는 ICMP "포트 닫힘" 알림(보낸 소켓의 10054)으로만 안다(A-09).
- 12-06 데스크톱 MATLAB에서 `tSgApp`을 돌린 다음에는 다음이 관측됐다.
  - 수십 초 동안 루프백 알림이 하나도 오지 않았다.
  - Windows의 ICMP 통계(`netstat -s -p icmp`의 "대상에 연결할 수 없음" 보냄)도 늘지 않았다.
- 23:09:41–23:38:02의 감시(`icmp-watch.log`)
  - 보냄 누계는 대부분 1씩 늘었다.
  - 23:10:03에 300, 23:19:06에 349가 한꺼번에 늘었다.
  - Windows가 ICMP 오류를 보내는 수를 시간당 제한한다는 가설을 세웠다(확인하지 않음).
- U14 결과(같은 코드)
  - 통과: `-batch` 12-06 22:58, `-batch` 대조군 12-07 01:43:50.
  - 미완료: 데스크톱 12-06 23:03, `-batch` 01:21, 데스크톱 01:38.
  - 검증 실패: `-batch` 12-06 22:48(`batch-suite-t2`, 미완료로 끝내게 바꾸기 전 판).
  - Q3 뒤 판: 통과 `-batch` 02:42–02:47, 대조군 M00 02:47:47. 데스크톱(02:51:39) 통과. 미완료 M34, M35(02:49–02:51).
- 가설 확인(E2, `e2_icmp_budget.py`, PC, 12-07 02:00:45–02:05:02, `e2.log`)
  - 방법: 회차마다 새로 묶었다 닫은 127.0.0.1 UDP 포트로 초당 700개를 2초 보냈다(1,399–1,400개). 그 앞뒤의 `netstat -s -p icmp` "대상에 연결할 수 없음" 보냄 누계 차이와, 보낸 소켓이 받은 10054의 수를 셌다.

| 회차 시작 | 앞 회차 뒤 쉰 시간 | ICMP 보냄(= 받은 10054) |
| --- | --- | --- |
| 02:00:45.871 | - | 491 |
| 02:00:49.095 | 1초 | 509 |
| 02:00:52.327 | 1초 | 459 |
| 02:00:59.558 | 5초 | 541 |
| 02:01:11.790 | 10초 | 431 |
| 02:01:44.029 | 30초 | 569 |
| 02:02:46.267 | 60초 | **0** |
| 02:03:03.720 | 약 15초(스크립트를 다시 실행) | **0** |
| 02:03:35.969 | 30초 | **0** |
| 02:04:08.208 | 30초 | 500 |
| 02:05:00.450 | 50초 | 500 |

  - 관측
    - 한 회차(2초, 1,400개)에 ICMP는 431–569개만 나갔다.
    - 처음 여섯 회차에서 합계 정확히 3,000개가 나갔다(02:00:45–02:01:46). 그 뒤 02:02:46–02:03:37 사이 세 회차에는 하나도 나가지 않았다. 02:04:08에는 다시 나갔다.
    - 이 PC의 Windows가 ICMP 오류를 보내는 수를 짧은 시간과 긴 시간 두 단위로 제한하는 것으로 보인다. 제한 값과 다시 차는 시간은 이 측정만으로 정하지 않는다.
  - U14가 미완료로 끝나는 것과 맞는다. 시험 전체에서는 U14 앞의 시험들이 받는 쪽을 닫은 채 보내 알림을 많이 일으킨다.
  - 12-06의 감시에서 늘지 않던 때도 같은 것으로 본다(확인하지 않음).
  - U14의 주석과 미완료 메시지를 이 결과에 맞춰 고쳤다("원인 미확인" → "Windows의 알림 수 제한으로 봄"). `docs/environment.md`에도 적었다.

## 요구사항과 완료 조건

| 요구사항 | 완료 조건(요약) | 확인한 것 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- |
| FR-01 TRANSPORT 처리 | MATLAB 시험 | U2, U3, U5, U8 | 통과(PC) | |
| FR-02 "UDP 허용" | 시험, 기본 끔, 연결 중 잠금 | U1, U16, A1, A4. 젯슨 G3(−38을 받고 TCP) | 통과(PC, 젯슨) | |
| FR-03 화면 | 화면 시험 | A2, X1–X3 | 통과(PC) | |
| FR-04 크기 한도 | MATLAB 시험 | U4 | 통과(PC) | |
| FR-05 UDP 송신 | 받는 시험 도구: 헤더, 길이, 출발 주소. 체크섬은 코드 검토 | U6(헤더 검사는 Q3 뒤 판에서 더함, 고장 낸 사본 M34·M35를 잡음). 젯슨 G1–G2(형식 오류 0, Q3 전 판). 체크섬: `VirtualBoard.m`에 UDP 체크섬을 끄는 소켓 옵션이 없다(코드 검토, 12-07) | 통과(PC, 젯슨) | 선로 위의 체크섬 값은 패킷 캡처를 하지 않아 관측 못 함 |
| FR-06 `seq`, `first_sample` | 두 스트림, 넘침 | U6, U7, U17. 젯슨 G1–G2(순서 오류 0) | 통과(PC, 젯슨) | |
| FR-07 건너뛰기 | 건너뛴 양과 통계가 같음 | U9, U10, U15 (b), S1–S3. 고장 낸 사본 M29–M33을 잡음. 아래 "젯슨 셈"(Q3 전 판) | 통과(PC, 젯슨) | Q3 A로 더한 문장("`first_sample`이 n인 샘플은 n번 샘플")은 합격 기준 칸에 없다. U9와 S1–S3로 확인했고, 기준 칸에 넣을지 3.4 승인 때 확인받는다. 젯슨 쪽은 셈만 봤다 |
| FR-08 정지 순서 | ACK(STOP) 뒤 0.5초 동안 없음 | U11 | 통과(PC) | |
| FR-09 연결 감시 | FIN·RST, keepalive | U12, U13 | 통과(PC) | 응답 없는 상대를 알아채는 시간은 4.2(NFR-09) |
| FR-10 송신 오류 | MATLAB 오류 없이 셈, 새 연결 정상 | U14, U15 (a)·(b), U19 | 통과(PC) | U14는 PC가 ICMP 알림을 줄 때만 판정된다(Windows의 알림 수 제한, 위 "ICMP 알림"). Q3 뒤 판: `-batch`와 대조군 M00 통과, 데스크톱(02:51:39) 통과 |
| FR-11 TCP 그대로 | 기존 시험이 모두 통과, 참조 클라이언트 결과가 같음 | 기존 215개, FR-11 비교(바이트까지 같음, Q3 전 판), G3 | **기준 미충족(기존 결함)** | 기존 밀림 시험 두 개가 `timer`가 거친 실행에서 실패한다(Q3 뒤 `-batch` 2개, 데스크톱 2개(`tSgApp/lagLineAppearsAndClears`, `tVirtualBoard/noLossAfterLag`)). UDP 전(`dfc0b5b`)에서도 같게 실패해 이 단위의 회귀는 아니다. 기존 결함으로 받아들일지 3.4 승인 때 확인받는다 |
| FR-26 문서 | `icd-checker`와 문서 검토의 지적을 모두 반영 | `icd-checker` A–G 반영. 결과 기록 검토(`result-reviewer`)의 틀림·빠짐 반영(아래 "검토") | 통과(이 단위가 고친 문서) | README(SG), `docs/architecture.md`, `docs/environment.md`만 따로 본 문서 검토는 하지 않았다. 3.5에서 세 단위의 문서를 함께 본다 |
| NFR-08 버스트 | 10 ms 분량, 지난 시간 분량, 최대 20 ms 분량 | U10, U18, P7 | 통과(PC) | |
| NFR-10 실행 환경 | MATLAB R2026b와 .NET 소켓(`System.Net.Sockets`)만 | 새 설치 없음. .NET Framework 4.8의 `System.Linq.Expressions`도 씀(아래) | **기준과 다름** | 새로 설치한 것은 없지만 기준 문구 밖의 .NET을 쓴다. 받아들일지, NFR-10 문구를 고칠지 3.4 승인 때 확인받는다 |

FR-07 "젯슨 셈": 건너뜀이 있던 젯슨 8개 회차에서, 표시기가 계산한 SG 건너뜀과 SG의 `udpSkippedSamples`가 같았다.

NFR-10에 대해:

- 송신 반복을 .NET 안에서 돌리려고 .NET Framework 4.8의 `System.Linq.Expressions`를 썼다.
- `System.Net.Sockets` 밖의 .NET이므로 승인 때 확인받는다.

## 구현하면서 계획과 달라진 것

1. **한 번 분량의 상한(Q1 A).**
   - 설계("승인 때 확인할 것" 2, 3): 10 ms 분량 고정. `-batch`에서는 `UdpBurst`를 올려 쓴다.
   - 구현: "10 ms 분량, 직전 송신 뒤 지난 시간이 길면 그 분량, 최대 20 ms 분량"이다(`VirtualBoard.udpBurstCap`, 상수 `UdpBurstMaxSeconds` 0.020).
   - `SgApp`과 `run_signal_board`에 `UdpBurst` 인수는 두지 않았다. `VirtualBoard.UdpBurstSeconds`(0.010)는 공개 속성으로 남겼다.
   - 그래서 `-batch`에서도 1 MS/s 1채널을 건너뛰지 않았다. 설계 3.2 "판단"의 `-batch` 계산(상한 10 ms면 건너뜀)은 Q1 A 전의 것이다.
   - README에는 `-batch`에서 한 번에 약 15 ms 분량씩 보낸다고 적었다.
   - NFR-08 문구는 Q1 A에 맞춰 이미 고쳤다.
2. **송신 경로(Q1 A "제일 최적화").**
   - 설계: MATLAB에서 `SendTo`를 하나씩 부른다.
   - 구현: .NET 식 트리(`System.Linq.Expressions`)로 만든 반복 `VirtualBoard.udpSendLoop`(정적, 숨김)이 묶음을 .NET 안에서 보낸다.
   - 시험에서 예외를 넣는 보호 메서드는 설계의 `udpSendTo` 대신 묶음 단위의 `udpSendBatch`다. 오류 번호 글자를 만드는 `winsockText`도 숨김 정적 메서드다.
3. **시험을 더하고 바꿨다.**
   - U18(상한이 지난 시간을 따름)과 U19(송신 반복의 오류 번호)를 더했다.
   - U11에 `UdpFaultBoard.SentAfterEnd`(전송이 끝난 뒤 보내려 한 수 0)를 더했다.
   - U15 (a)는 100번째 데이터그램에서 실패한다. Windows에서 RST가 클라이언트가 아직 읽지 않은 ACK까지 버리기 때문이다.
   - U14는 알림을 3초까지 기다린다. 그래도 없으면 PC가 지금 ICMP 알림을 주는지 .NET 소켓만으로 보고, 주지 않으면 미완료로 끝낸다. 12-06 22:48의 `-batch`(`batch-suite-t2`)에서 알림을 받지 못해 검증 실패한 뒤 이렇게 바꿨다.
   - U12에 끊긴 까닭의 소켓 오류 번호 확인을 더했다.
   - A5(상태 칸을 다시 쓰는 주기)를 더했다.
   - 통신 코드 검토 뒤(Q3 A와 지적 G): U9에 건너뛴 뒤의 IQ가 신호원의 같은 번호 샘플인지를 더했다(톤 25,001 Hz).
     U6에 헤더의 magic, version, reserved, fmt 검사를 더했다(`UdpReceiver`의 `headerOk`).
4. **끊긴 까닭의 오류 번호.**
   - 설계("승인 때 확인할 것" 6): `SO_ERROR`를 읽는다.
   - 바꾼 까닭: Windows에서 keepalive로 끊긴 뒤에도 0이었다(G 첫 시도).
   - 구현: 1바이트를 받아 보고 그 예외의 Winsock 번호를 쓴다(`VirtualBoard.pendingSocketError`). 상대가 정상으로 닫았으면 0이다.
5. **상태 칸을 다시 쓰는 주기(Q2 A).**
   - UDP로 보내는 동안은 1초(`SgApp.UdpStatusEvery` 20)이고, 그 밖에는 0.25초 그대로다.
   - README 안내는 답 A의 "최소화"와 반대로 적었다. 위 "창을 최소화한 비교"를 본 뒤다.
6. **SG 화면 쪽**
   - 두 번째 timer의 오류는 50 ms timer와 따로 센다(`UdpErrorText`, `UdpErrorRun`).
   - `statusSnapshot`에 `UdpSkipText`가 더 있다.
7. **건너뛸 때 신호원도 앞으로(Q3 A). 계획(3.3)에 없던 파일을 고쳤다.**
   - 설계 3.1 "UDP 송신"은 건너뛴 샘플을 만들지 않는다고만 했고, 신호원의 샘플 번호는 정하지 않았다. 그래서 건너뛴 뒤 `first_sample`과 신호원의 번호가 어긋났다(통신 코드 검토의 지적 B).
   - 고친 파일: `SignalSource.m`, `CwToneSource.m`, `DigitalModulator.m`. 다른 작업(261203)의 단위 `sg-signals`, `stream-skeleton`이 만든 파일이다. `VirtualBoard`의 신호원 약속에 `skip(n)`이 더해졌다.
   - 비용: 샘플은 만들지 않는다. 디지털 변조는 건너뛴 심볼 수만큼 `randi`를 부른다(2^20개씩 나눠 뽑음).
   - 잡음의 난수는 건너뛰지 않는다. 그래서 같은 씨앗이어도 건너뛴 뒤의 잡음은 건너뛰지 않았을 때와 다르다.
   - 요구사항 FR-07에 문장을 더했다(`inception/requirements.md`): "건너뛴 샘플도 신호원의 샘플 번호는 나아가, `first_sample`이 n인 샘플은 건너뛰지 않았을 때의 n번 샘플이다". 합격 기준 칸은 그대로 두었다. 이 문장을 확인하는 시험은 U9(건너뛴 뒤의 IQ가 신호원의 같은 번호 샘플과 같음)와 `skip…` 시험 10개다.

## 발견한 것과 확인하지 못한 것

### 발견한 것

1. **상태 칸 다시 쓰기가 UDP 송신을 막았다(구현 질문 Q2, 고침).**
   - 무엇: 같은 MATLAB 안의 두 `timer`는 콜백이 겹치지 않는다. 50 ms timer가 상태 칸을 다시 쓰는 동안(창이 보일 때 가끔 0.07–0.18초) UDP 송신 `timer`가 돌지 못했다.
   - 영향: 밀림이 0.2초를 넘어 건너뛰었다. 고치기 전 젯슨 회차에서 12.5–18.3 %였다.
   - 고침: UDP로 보내는 동안 상태 칸을 1초마다 다시 쓴다.
   - 결과: 고친 뒤 G1–G2와 P7에서 건너뜀 0이다.
2. **Windows 11에서 창이 보이지 않으면 MATLAB `timer`가 약 16 ms 단위로 돈다.**
   - 관측: 데스크톱 MATLAB(MCP)에서 `pause(0.005)` 60번(첫 번 제외)의 중앙값(01:43:15–01:43:39). 95번째는 적지 않았고 원본 파일이 없다(대화 출력만).

     | 상태 | 중앙값 |
     | --- | --- |
     | 창 없음 | 15.98 ms |
     | `uifigure`가 보임 | 5.10–5.20 ms |
     | 최소화 | 15.92–16.08 ms |
     | 최소화했다 되살리기만 함 | 16.10 ms |
     | 되살려 `figure()`로 앞으로 가져옴 | 5.05 ms |

   - Microsoft 문서([`timeBeginPeriod`](https://learn.microsoft.com/en-us/windows/win32/api/timeapi/nf-timeapi-timebeginperiod))의 설명과 맞는다: Windows 11은 창이 있는 프로세스가 최소화되거나 완전히 가려지면 기본 정밀도(약 15.6 ms)보다 높은 정밀도를 보장하지 않는다.
   - 창이 없는 경우(`-batch`, 창을 띄우지 않은 데스크톱 MATLAB)도 같은 까닭으로 묶은 것은 추정이다. 문서는 창이 있는 프로세스가 최소화되거나 가려진 경우만 적었다.
   - 이것으로 설명되는 관측
     - 창 최소화 비교의 `pump()` 간격 약 16 ms.
     - `-batch`의 15.8 ms(3.2 P1). `-batch`에는 창이 없다.
     - 창이 없는 기존 밀림 시험의 실패.
   - 일부만 가려진 창은 확인하지 않았다.
   - README와 `docs/environment.md`에 적었다.
3. **Windows 방화벽 확인 창이 차단 규칙을 만든다.** 위 "G 첫 시도"를 본다.
4. **Windows에서 keepalive로 끊긴 뒤 `SO_ERROR`가 0이다.** 고쳤다(달라진 것 4).
5. **젯슨 손실이 Python 시험 보드보다 많다(2 MS/s 2채널).**
   - 같은 표시기·조건에서 SG는 3.2–4.2 %, `viewer-udp`의 시험 보드는 J3 0–0.44 %(981, 9, 0개), K2 0.47 %다.
   - 평소 한 번에 보내는 수는 SG(약 5.4 ms마다 약 60개)가 시험 보드(J3 평균 111개)보다 적다. 그래서 "SG가 더 몰아 보낸다"는 평소에는 맞지 않는다.
   - 가설(확인하지 않음): SG가 밀린 뒤 보내는 묶음(최대 222개)이 시험 보드의 최대(J3 130–158개)보다 크고, 표시기 소켓 버퍼(약 98개, A-06)를 넘친다.
   - 기록만 하는 조건(NFR-03)이다. 4.2의 조건표에서 TCP와 함께 잰다.
6. **최대 밀림이 건너뛰는 기준(0.2초)에 가깝다.**
   - P7 최대 176.1 ms, 젯슨과의 G1–G2에서 SG(PC)가 잰 최대 171.0 ms.
   - `pump()` 간격 최대가 P7의 0.5 MS/s 이상과 G1–G2에서 63–169 ms였다(P7의 0.25 MS/s는 11–13 ms). 1초마다 상태 칸을 다시 쓰는 때나 다른 MATLAB 일로 보인다(확인하지 않음).
   - NFR-01(30분, 창을 켠 표시기)에서 건너뜀이 날 수 있다. 4.2에서 확인하고, 나면 줄이는 방법을 그때 묻는다.
   - 줄이는 방법의 예: 다시 쓰는 칸을 나눠 여러 주기에 쓰기, 기준을 0.3초로.
7. **UDP 제외 포트 범위.**
   - 이 PC에는 UDP를 묶지 못하는 범위가 있다: 50000–50059와 51377–65174 사이의 100개 단위 범위 여러 개. 묶으면 10013이다.
   - 시험은 20001–40000에서 포트를 고르고, SG는 −5로 답한다. README와 `docs/environment.md`에 적었다.

### 확인하지 못한 것

- U14가 미완료로 끝나는 까닭(위 "ICMP 알림").
- 12-06 22:58의 `-batch`에서 기존 밀림 시험 두 개가 통과한 까닭.
- 창 최소화 비교와 E1c의 SG `pump()` 간격 95번째가 다른 까닭(49–54 ms와 23.5 ms).
- G 첫 시도의 끝난 두 회차(고치기 전 코드)는 SG 건너뜀이 0이었는데, 약 3분 뒤 같은 코드의 회차는 15–18 %를 건너뛴 까닭.
- 1초마다의 다시 쓰기가 여전히 수십–100여 ms 걸리는 때가 있는 까닭.
- 표시기가 센 수가 SG가 보낸 수보다 조금 적은 까닭(정지 직후로 추정).

## 검토

### 통신 코드 검토(`icd-checker`, 2026-12-07 02:05–02:10 사이에 받음)

- 대상: 작업 트리(HEAD `d7c7dea`와 커밋하지 않은 이 단위의 변경). 파일은 고치지 않았다.
- 방법: 코드 읽기와 Python 계산(PC, Python 3.12.10). MATLAB은 실행하지 않았다.
  - `sendDueUdp`, `udpBurstCap`의 산술만 Python으로 옮겨 계산했다.
  - 공유 시험 벡터(`packet_vectors.json`) 41개를 ICD v1.0 표와 제안 6절로 따로 계산해 맞춰 봤다.
  - `sw/shared/sdrp`의 시험 22개가 통과했다.
- 결론: SG가 주고받는 바이트, 절차, 상태 코드는 ICD v1.0, 제안 원고, 설계 3.1 표와 맞다. 어긋난 곳은 셋(틀림 2, 모호 1)이고, 제안이 넷이다.

| 지적 | 내용 | 한 일 |
| --- | --- | --- |
| A 틀림 | README "0.2초 넘게 밀리면 10 ms 분량만 남기고 건너뜀". 실제로는 그 차례의 상한만 남기고, 0.2초 넘게 밀린 차례의 상한은 늘 20 ms 분량이다(U9도 20 ms 분량을 기대). | README를 고쳤다. 설계 문서의 Q1 A 전 서술(상한 식, "승인 때 확인할 것" 2, `UdpBurst` 인수)은 승인된 문서라 고치지 않았다. 위 "달라진 것" 1에 적었다. |
| B 틀림(UDP 모드) | 건너뛴 샘플을 신호원이 만들지 않아 `first_sample`과 신호원의 번호가 어긋난다. 그래서 `docs/interface.md`의 "위치", "손실", "디지털 변조의 심볼 시점"이 UDP 모드에서 깨진다. | 구현 질문 Q3을 적고 권장안 A(신호원도 앞으로)로 고쳤다(위 "달라진 것" 7). `docs/interface.md`의 "손실" 줄과 UDP 구현 상태 문단, README도 고쳤다. |
| C 모호 | `docs/interface.md` "송신 실패는 연결을 닫는 것으로 다룸". 10035와 ICMP 알림에는 닫지 않는다. | 세 경우로 나눠 적었다. |
| D 제안 | `docs/interface.md`의 UDP 부분에 SG가 한 번에 보내는 양(10–20 ms 분량)이 없다. 제안 8.5의 제안값(10 ms 이하)과 다르다. | UDP 구현 상태 문단에 적었다. |
| E 제안 | `pump()` 주석과 설계 3.1은 `pump()`가 TCP로 보내지 않는다고 했다. 실제로는 `n_blocks` 자동 종료의 ACK(STOP)을 `pump()` 안에서 TCP로 보낸다. | 주석을 고쳤다. 동작은 FR-08대로라 설계 문서는 고치지 않았다. |
| F 제안 | `dropConnection` 주석은 "UDP를 고른 적이 있는 연결"이라고 했다. 코드는 지금 keepalive가 켜진 연결에만 오류 번호를 붙인다. | 주석을 코드에 맞췄다. |
| G 제안 | U6이 데이터그램의 magic, version, reserved, fmt를 보지 않는다(FR-05 "헤더가 맞고"). | `UdpReceiver`에 `headerOk`를 더하고 U6에서 확인한다. 고장 낸 사본 M34, M35로 잡는지 본다. |

- 검토가 확인하지 못했다고 한 것
  - MATLAB 시험: 기록으로만 알았다.
  - FR-11 비교: 다시 돌리지 않았다.
  - 선로 위의 값(UDP 체크섬, USB에서의 출발 IP·포트, IP 조각): 패킷 캡처를 하지 않았다.
  - ICMP 알림 뒤 `SendTo`가 10054로 실패하지 않는다는 전제(A-09)
  - keepalive가 실제로 끊는 시간(NFR-09)
- 제안 원고가 모호해 팀에 물을 것(검토가 찾음). 원고는 고치지 않았고, 원고에 더할지는 사용자와 정한다("남은 일").
  1. 8.7 "바로 멈춘다"의 시간 기준. 원고에는 T8의 "1초 안에"뿐이다. SG는 끊김을 다음 `step()`(50 ms 주기)에서 알아챈다.
  2. 8.5의 버스트 제안값(10 ms)과 SG의 최대 20 ms 분량. 13절 11과 함께 결과로 알릴 일이다.
  3. 10035가 아닌 UDP 송신 실패 때 보드가 할 일. SG는 ACK 없이 RST로 닫는다. 8.5의 ACK(STOP, −5)와 다른 길이다.
  4. 8.1 표의 판정 순서. 조건이 겹치면 보드마다 `status`가 달라질 수 있다. SG는 전송 중이면서 "UDP 허용" 끔이면 −38, 한도 초과이면서 송신 준비 실패면 −22로 답한다.
  5. 8.3과 13절 9의 "건너뛴 샘플도 센다"가 "`first_sample` n의 IQ는 START 뒤 n/fs 시점의 샘플"까지 뜻하는지. SG는 Q3 A로 그렇게 맞췄다.

### 기록 검토(`result-reviewer`, 2026-12-07 02:24–02:42 사이에 받음)

- 대상: 이 기록과 [`implementation-questions.md`](implementation-questions.md). 결과 폴더(`pc-run-sgudp02`–`04`, `run-064`, `run-069`)와 임시 폴더의 시험 폴더·사본 로그를 원본으로 대조했다. 검토자는 파일을 고치지 않았다(읽기, `git diff`, `cmp`, `sha256sum`만).
- 결론: 고칠 곳 36개(틀림 7, 빠짐 13, 다듬기 16)와 다시 돌린 뒤 고칠 것 9개.
- 원본과 같다고 확인한 것: 커밋과 시험 폴더의 해시(`sgudp-t0` = `dfc0b5b`, `sgudp-t3` = `files-final.sha`, 젯슨 29개 = `dce7b04`), 단위 시험의 시각과 합계, 밀림 시험 재실행, P7, `-batch` 송신, FR-11(직접 `cmp`), G1–G3, 고치기 전, 최소화 비교, 젯슨 셈, K2, E1의 받는 쪽 값, E2, 고장 낸 사본 M00–M28의 표, 젯슨 환경 값. 개인 경로, 계정, 비밀정보는 없었다.
- 반영한 것
  - 틀림 7: 고장 낸 사본의 미완료 셈, G의 준비 실행 표기, 18.3 ms와 23.5 ms의 뜻, FR-11과 NFR-10의 판정(위 표), Q3 전 결과의 코드 표기(위 "두 판"), Q2 답의 시각(감사 기록의 01:08로 맞춤).
  - 빠짐 13: Q3 전 판의 보관(`src-final/`), G 첫 시도의 끝난 두 회차, J3 비교, 측정 전 점검이 없었음, 젯슨 메모리와 `run-064`의 조건, 시간 측정의 횟수와 95번째, 결과 폴더 밖의 원본(사본별 로그와 `fr11_client.sh`를 옮기고 옮길 수 없는 값은 "대화 출력만"으로 표시), 체크섬 코드 검토, FR-26 행, FR-07 문구 변경, 최소화 비교의 준비 실행, 22:48의 U14 검증 실패, 실행 명령.
  - 다듬기 16: 모두 반영했다. 표 칸 나누기는 요구사항 표에 "차이 설명" 칸을 더해 반영했다.
  - 다시 돌린 뒤 고칠 것 9: Q3 뒤 판의 실행 결과로 고쳤다.
- 근거를 확인하지 못했다고 한 것(틀렸다는 뜻 아님): 데스크톱 실행의 진단값, `timer` 정밀도 표, E1의 SG 쪽 값, 화면 보호기와 `top`, 방화벽 이벤트 시각, G1–G3·P7 때의 SG 해시, `icd-checker`의 계산. 원본이 대화 출력뿐인 값은 위에 그렇게 표시했다. Q3 뒤 데스크톱 실행부터는 명령 창 출력을 파일(`desktop-q3.txt`)로 남겼다.
- 범위 밖에서 본 것: `aidlc-state.md`가 Q1 직후에 멈춰 있었음(다시 씀), 감사 기록에 Q2 답의 README 부분을 01:18에 뒤집은 일이 없었음(더함), 23:17 "결정"의 "승인으로 본다"는 표현(이 단위의 승인 기록은 "사전 지시로 넘김, 사용자 확인 전"으로 적음), keepalive가 끊은 시점의 5.1초와 4.8초(상태 기록을 4.8초로 맞춤).

## 남은 일

- 4.2(젯슨):
  - NFR-01, NFR-02, NFR-11: 30분, 창을 켠 표시기, 1 MS/s 1채널.
  - NFR-03: 조건표, TCP와 UDP.
  - NFR-04: 멈춤.
  - NFR-05, NFR-06.
  - FR-09: 응답 없는 상대를 알아채는 시간(NFR-09와 함께).
- 4.2(사용자가 해야 함):
  - NFR-07: `rmem_max`를 임시로 올리기(`sudo`).
  - NFR-09: 케이블 뽑기, 젯슨에서 SG 포트만 막기.
- 3.4 승인 때 확인받을 것(사전 지시로 넘김):
  - 구현 질문 Q2, Q3의 답(사용자의 답 없이 권장안 A를 가정으로 적용).
  - 위 "구현하면서 계획과 달라진 것" 1–7. 7은 다른 작업이 만든 신호원 파일을 고친 것이고, FR-07에 문장을 더한 것을 포함한다.
  - FR-11: 기존 밀림 시험 두 개의 실패를 기존 결함으로 받아들일지.
  - NFR-10: `System.Linq.Expressions`를 받아들일지, NFR-10 문구를 고칠지.
- 제안 원고에 더할 질문 다섯(위 "검토")을 원고 13절에 넣을지 사용자와 정한다. 팀 Issue 번호도 아직 받지 못했다.
