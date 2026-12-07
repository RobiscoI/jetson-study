# 시험 결과: DATA를 UDP로도 받기 (3.5 빌드·시험)

- 기록일: 2026-12-07
- 상태: **작성 중.** PC의 Python 단위 시험은 끝났고, MATLAB은 `sg-udp`의 마지막 실행을 옮겨 적었다(코드가 같음, 아래). 젯슨 단위 시험도 끝났다(두 번째 실행에서 모두 통과. 첫 실행은 시험 벡터 폴더를 옮기지 않은 준비 실수로 12개가 오류). FR-26 문서 검토와 3.5의 통신 코드 검토(`icd-checker`)는 끝났고 지적을 문서에 반영했다(아래 "검토"). 질문 Q1–Q4는 모두 A로 답을 받았다(10:12). 남은 것은 젯슨을 가져오는 날 4.1 전에 할 실제 연결 확인(Q1 A, 조건은 Q2 A)과 3.5 승인이다. 그날 쓸 도구를 [`tools/`](tools/README.md)에 두고 PC 안에서 도구만 확인했다(질문 Q5, Q6. 사전 지시로 A 적용, 13:02 사용자가 확인. 아래 "실제 연결 확인"). 요구사항별 결과는 세 단위의 `measurements.md`에서 옮겼다.
- 대상: 작업 단위 세 개(`sdrp-udp` B1, `viewer-udp` B2, `sg-udp` B3)의 3.4가 끝난 코드. 소스 커밋 `b01e139`
- 실행 위치와 입력: **PC**(MATLAB R2026b, Python 3.12.10)와 **젯슨**(Python 3.6.9). 입력은 모두 **합성**(손으로 정한 바이트열과 값, 시험 안의 신호원)이다. 실제 SDR은 쓰지 않았다.
- 이 단계는 단위 시험 전체를 한 커밋에서 다시 돌리고, 요구사항마다 어디서 확인했는지 모은다. 젯슨 실측(NFR-01–NFR-07, NFR-09, NFR-11)은 4.2에서 한다.
- 3.4 승인: B1 2026-12-05 22:16(사용자), B2 2026-12-06 21:27(사용자), B3 2026-12-07 10:16(사용자. 02:58에 사전 지시로 넘긴 것을 확인)

## 시험 환경

| 항목 | 값 |
| --- | --- |
| 소스 | 커밋 `b01e139`. 시험 폴더는 저장소 밖 임시 폴더에 `git archive b01e139 sw`를 푼 것이다(다른 세션의 커밋하지 않은 변경은 들어가지 않음) |
| PC | Windows 11 Pro (10.0.26300), AMD Ryzen 7 8845HS. MATLAB 26.2.0.3433840 (R2026b) Update 1. Python 3.12.10, numpy 2.5.2. PyQt5와 pyqtgraph는 없다(표시기 창 시험은 건너뜀) |
| 젯슨 | NVIDIA Jetson Nano 2GB Developer Kit, L4T R32.7.1, 커널 4.9.253-tegra, Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1, pyqtgraph 0.10.0(사용자 폴더). 전원 모드 MAXN(`run-090/nvpmodel.txt`) |
| 젯슨 사전 확인 | 2026-12-07 02:54:59(읽기만): 연결, 모델, PC와 시각 차 1초 이내·NTP 동기, available 1,214 MB, 표시기 프로세스 없음 |
| 다른 세션 | 261205-board-rx가 05:42–05:53 무렵 젯슨과 PC 포트 5000으로 측정했다. PC Python 시험(05:41:47–05:42:43)이 그 시작과 약 1분 겹쳤다. 젯슨 시험은 그 측정이 끝난 뒤 돌렸다 |
| 결과 파일 | `output/`(커밋하지 않음): `pc-run-udp35`(PC), `run-090`(젯슨), MATLAB은 `pc-run-sgudp04`의 `batch-q3.*`, `desktop-q3.*` |

## 단위 시험 전체

| 묶음 | 실행 위치 | 시각(걸린 시간) | 결과 |
| --- | --- | --- | --- |
| MATLAB `sw/host/matlab-sg/tests` 전체 | PC, `matlab -batch` | 12-07 02:42:55–02:47:46 (시험 273.5 s) | 253개: 통과 251, 실패 2, 미완료 0 |
| MATLAB 같은 것 | PC, 데스크톱 MATLAB(MCP) | 02:51:39–02:55:46 (시험 241.3 s) | 253개: 통과 251, 실패 2, 미완료 0 |
| Python `sw/shared/sdrp/tests` | PC | 05:41:47–(9.4 s) | 55개 통과 |
| Python `sw/jetson/iq-viewer/tests` | PC | –05:42:43 (45.8 s) | 213개 통과(건너뜀 24: PyQt5·pyqtgraph가 없어 창 시험) |
| Python `sw/shared/sdrp/tests` | 젯슨 | 05:53:47–(8.1 s) | 55개 통과 |
| Python `sw/jetson/iq-viewer/tests` | 젯슨(창 시험은 `QT_QPA_PLATFORM=offscreen`) | –05:54:54 (56.2 s) | 213개 통과(건너뜀 2: B3 "git 저장소가 아님", B8 "실제 pyqtgraph .deb가 vendor/에 없음". 다른 작업의 묶음 만들기 시험으로, 젯슨 사본에서는 건너뛰게 돼 있다) |

- MATLAB: 3.5에서 다시 돌리지 않았다. 두 실행은 `sg-udp` 3.4의 Q3 뒤 판(`output/pc-run-sgudp04/files-t4.sha`)으로 돌았고, 커밋 `b01e139`의 `sw/host/matlab-sg` 62개 파일과 해시가 README 하나 말고 모두 같다(`output/pc-run-udp35/files-matlab-sg.sha`). README는 시험 수 한 줄(243 → 253)만 다르다. 다른 세션의 측정 중이라 PC에 MATLAB 부하를 주지 않으려고 이렇게 했다.
- MATLAB 실패 2개는 기존 밀림 시험(`tSgApp/lagLineAppearsAndClears`, `tVirtualBoard/noLossAfterLag`)이다. `timer`가 거친(약 16 ms) 실행에서 실패하고, UDP를 더하기 전의 코드(`dfc0b5b`)에서도 같게 실패한다(`construction/sg-udp/measurements.md` "기존 밀림 시험 두 개의 실패"). FR-11의 기준은 채우지 못했고 3.4 승인 때 확인받는다.
- Python 시험 수: 3.4 때(`sdrp-udp` 22개, `viewer-udp` 175개)보다 많다. 다른 작업(261205-board-rx)이 같은 폴더에 시험을 더했기 때문이다(그 작업의 커밋).

## 요구사항별 결과

판정의 근거는 각 단위의 `measurements.md`와 위 단위 시험 전체다. "통과(PC)"는 PC에서만 확인한 것이다.

| 요구사항 | 작업 단위 | 시험 종류 | 결과 | 근거 |
| --- | --- | --- | --- | --- |
| FR-01 TRANSPORT 처리 | sg-udp | MATLAB 단위 시험(PC) | 통과(PC) | U2, U3, U5, U8 |
| FR-02 "UDP 허용" | sg-udp | MATLAB 단위 시험(PC), 젯슨과의 연결 | 통과(PC, 젯슨) | U1, U16, A1, A4, G3 |
| FR-03 SG 화면 | sg-udp | MATLAB 화면 시험(PC) | 통과(PC) | A2, X1–X3 |
| FR-04 크기 한도 | sg-udp | MATLAB 단위 시험(PC) | 통과(PC) | U4 |
| FR-05 UDP 송신 | sg-udp | MATLAB 단위 시험(PC), 젯슨과의 연결 | 통과(PC, 젯슨) | U6(헤더 검사 포함), G1–G2, 체크섬 코드 검토 |
| FR-06 `seq`, `first_sample` | sg-udp | MATLAB 단위 시험(PC), 젯슨과의 연결 | 통과(PC, 젯슨) | U6, U7, U17, G1–G2 |
| FR-07 건너뛰기 | sg-udp | MATLAB 단위 시험(PC), 젯슨과의 연결 | 통과(PC, 젯슨). Q3 A로 더한 문장은 3.4 승인(10:16) 때 확인받음 | U9(신호원 번호 포함), U10, U15 (b), S1–S3, G의 셈. 3.5 `icd-checker`의 산술 모의(아래 "검토") |
| FR-08 정지 순서 | sg-udp | MATLAB 단위 시험(PC) | 통과(PC) | U11 |
| FR-09 연결 감시 | sg-udp | MATLAB 단위 시험(PC). 끊김을 알아채는 시간은 4.2(NFR-09) | 통과(PC). 4.2 남음 | U12, U13 |
| FR-10 송신 오류 | sg-udp | MATLAB 단위 시험(PC) | 통과(PC). U14는 Windows의 ICMP 알림 수 제한에 따라 미완료가 될 수 있음 | U14, U15 (a)·(b), U19 |
| FR-11 SG의 TCP 모드 그대로 | sg-udp | 기존 MATLAB 시험, 참조 클라이언트 비교(PC) | **기준 미충족(기존 결함)**. 기존 결함으로 받아들임(3.4 승인 10:16) | 기존 시험(밀림 시험 2개 실패, `dfc0b5b`에서도 같음), FR-11 비교(바이트까지 같음) |
| FR-12 전송 방식 선택 | viewer-udp | Python 단위 시험(PC, 젯슨), 젯슨 창 | 충족(창은 젯슨에서만) | C1, W1–W3 |
| FR-13 UDP 수신 절차 | viewer-udp | 같음 | 충족 | C2–C5, J2–J3 |
| FR-14 거부·무응답 | viewer-udp | 같음, 실제 SG | 충족 | C6–C10, J1, G3 |
| FR-15 데이터그램 검사 | viewer-udp | Python 단위 시험 | 충족(합성만) | C11 |
| FR-16 `seq` 판정 | viewer-udp | Python 단위 시험, 젯슨 연결 | 충족 | C12, C13 |
| FR-17 정지 절차 | viewer-udp | 같음 | 충족 | C14, C15, K1–K2 |
| FR-18 무응답 | viewer-udp | Python 단위 시험 | 충족(합성만) | C16, C17 |
| FR-19 블록 크기 | viewer-udp | Python 단위 시험 | 충족 | C18, W2–W3 |
| FR-20 수신 버퍼 | viewer-udp | Python 단위 시험, 젯슨 | 충족 | C19, J1–J3 |
| FR-21 늦은 정도 | viewer-udp | Python 단위 시험 | 충족 | L1–L4, C20 |
| FR-22 통계와 화면 | viewer-udp | Python 단위 시험, 젯슨 창 | 부분: 창의 "손실·오류" 칸에 UDP 셈이 보이는 것은 관측 못 함. 4.2 사진 | V1–V3, W1–W3 |
| FR-23 표시기의 TCP 모드 그대로 | viewer-udp | 기존 Python 시험 | 충족 | 기존 시험 |
| FR-24 TRANSPORT 시험 벡터 | sdrp-udp | MATLAB, Python 단위 시험(PC, 젯슨) | 통과(PC MATLAB, PC Python, 젯슨 Python은 3.4 때) | `tSdrpPacket`, `test_udp.py`, `test_vectors.py`, 검토의 독립 계산 |
| FR-25 UDP 시험 상대 | viewer-udp | Python 단위 시험 | 충족 | `udp_board.py`를 쓰는 시험 |
| FR-26 문서 | 모두 | 문서 검토, `icd-checker` | 충족: 3.5 문서 검토의 지적 19개와 3.5 `icd-checker`의 모호 2·제안 2를 반영(아래 "검토"). 단위의 `icd-checker` 지적은 단위마다 반영했고, `sdrp-udp`의 사소한 의견 셋은 고치지 않기로 B1 3.4 승인(12-05 22:16) 때 확인받음. 제안 4(시험 보드 코드)는 README에 동작을 적었고 코드는 고치지 않음(질문 Q3 A, 나중에) | `docs/interface.md`, `docs/architecture.md`, `docs/environment.md`, README 셋 |
| FR-27 결과 요약 | - | 4.2 뒤 | 미수행 | |
| NFR-08 SG 버스트 | sg-udp | PC 안 측정 P7 | 통과(PC) | P7, U10, U18 |
| NFR-10 실행 환경 | 모두 | 젯슨·MATLAB 실행 | 표시기 충족. SG는 기준과 다름(`System.Linq.Expressions`, 새 설치 없음). 3.4 승인(10:16) 때 받아들임 | 새 설치 없음 |
| NFR-01–NFR-07, NFR-09, NFR-11 | - | 젯슨 실측 | 4.2 | |

## 실제 연결 확인 (SG ↔ 젯슨 표시기)

- **미수행.** `inception/units.md`의 3.5 계획은 PC의 MATLAB SG와 젯슨 표시기를 이어 제안 T1–T3, T7, T8, T4에 해당하는 UDP 정상 수신, SG 화면(FR-03)과 표시기 창(FR-22)의 글자, 지금의 TCP 동작(FR-11, FR-23)을 보는 것이다.
- 12-07 09:36 사용자가 젯슨을 두고 왔다고 알려, 언제·어떤 조건으로 할지 [`build-and-test-questions.md`](build-and-test-questions.md) Q1·Q2로 물었다. 답(10:12): Q1 A, 젯슨을 가져오는 날 4.1 적용 전에 커밋한 판의 표시기를 젯슨의 `~/jetson-study/output/` 아래에 따로 풀어 하고, 끝나면 3.5 승인을 받는다. Q2 A, 정상 수신(T4에 해당)은 1 MS/s 1채널 60초를 표시기 창을 켠 채(기본 그래프) 보고, 창 글자(FR-22)도 이 회차에서 본다.
- 지금까지의 근거: `sg-udp` 3.4의 G1–G3(12-07 01:12–01:15, `run-069`, 구현 질문 Q3 A로 고치기 전 판). G1(1 MS/s 1채널 60초, 창 없음)은 잃음 0, 건너뜀 0, 형식 오류 0이었고, G3("UDP 허용" 끔)은 −38을 받고 TCP로 받았다. G1–G3에서는 건너뜀이 0이어서 Q3 A로 바뀐 코드를 지나지 않았다.
- 준비(12-07 10:46–11:17, 질문 Q5·Q6 A. 사용자의 사전 지시로 적용, 13:02 사용자가 확인): 그날 쓸 도구를 [`tools/`](tools/README.md)에 두었다(제품 코드가 아니고 SDR로 옮기지 않음).
  - 표시기는 올바른 TRANSPORT만 보내므로, 거절과 끊김(T1–T3, T7, T8)은 SG에 명령을 직접 보내는 `probe_sg.py`로 본다. 항목마다 기대와 관측을 찍는다.
  - 순서는 `check35.sh`(젯슨 쪽 단계 `warm`, `off`, `on`, `t4`, `tcp`)와 `tools/README.md`의 "3.5 실제 연결 확인"을 따른다.
  - SG 화면(FR-03)은 MATLAB 밖에서 찍는다(`sg_window_shot.ps1`). 이유는 아래 갈무리 시험.
  - 판정하지 않는 준비 회차 `warm`(UDP 5초)을 맨 앞에 두었다(11:26). 사용자가 젯슨을 RTX 노트북에 연결해 이어 가기로 해서, 새 PC에서 뜰 수 있는 Windows 방화벽 확인 창(`sg-udp/measurements.md`의 "G 첫 시도": 창이 열린 동안 MATLAB 차단 규칙이 TCP 5000 허용 규칙보다 앞서 연결이 끊김)과 새로 띄운 `SgApp`의 첫 UDP 스트림(아래 갈무리 시험)을 판정하는 단계 전에 겪게 하려는 것이다.
- PC 안 도구 확인(질문 Q5 A. **3.5의 근거가 아니다**):
  - 환경: PC(Windows 11, Python 3.12.10). SG는 MATLAB R2026b Update 1의 `matlab -batch` `run_signal_board` 둘이다(127.0.0.1:5200 "UDP 허용" 켬, 5201 끔). 입력은 합성(CW).
  - 네 회차 모두 이 작업이 시험하는 코드(SG의 `VirtualBoard.m`, `SgApp.m`, `run_signal_board.m`, `+sdrp`, `sw/shared/sdrp`의 `sdrp.py`·`sdrp_udp.py`, 표시기)가 `b01e139`과 같다. 그 뒤 `sw/`에서 바뀐 것은 다른 작업(261205-board-rx)의 실행 파일용 SG 파일(`+sgapp/mainArgs.m`, `sg_main.m`, `build_sg_exe.m`과 그 시험), `fw_board.py`, README들이다(`git diff --stat b01e139 a1bc1e9`).

  | 회차 | 커밋 | 도구 | 결과 |
  | --- | --- | --- | --- |
  | `output/pc-run-udp36` (11:07) | `124c352` | 첫 판 | 끔 11개, 켬 67개 항목이 모두 맞음. 표시기(창 없음, 1 MS/s 1채널): 끈 SG에 UDP를 요청하면 −38 뒤 TCP로 10초 받음(빠진 샘플 0). 켠 SG에서는 UDP로 20초 받음(잃음 0, SG 건너뜀 0, 형식 오류 0, STOP을 보낸 뒤 받은 데이터그램 46개) |
  | `output/pc-run-udp37` (11:12) | `cb65eff` | T8을 고친 판 | 끔 11개, 켬 77개 항목이 모두 맞음. T8 세 번: 끊은 뒤 0.031, 0.016, 0.016 s에 멈춤(그 사이 데이터그램 16, 7, 8개) |
  | `output/pc-run-udp38` (11:22–11:25) | `d2ea08a` | 커밋한 판을 `git archive`로 묶어 푼 `check35.sh`(젯슨에서와 같은 폴더 배치) | `off`, `on` 단계: 끔 11개, 켬 77개 항목이 모두 맞음. `off`의 표시기는 −38을 받고 TCP로 20초 받음(빠진 샘플 0). 첫 시도(11:19)는 PC에 `python3`이 없어 돌지 않았고, `python`을 부르는 대리 파일을 PATH 앞에 두고 다시 돌렸다. 젯슨에만 있는 파일(`/etc/nv_tegra_release`, `/proc/net/snmp`, `free`)은 PC에서 오류를 내고 빈 파일로 남았다 |
  | `output/pc-run-udp39` (11:25) | `d2ea08a`의 표시기 + `warm`을 더한 `check35.sh`(커밋 전) | 준비 회차 `warm` | 끝 코드 0(11:25:30–11:25:36). 표시기(창 없음) UDP 1 MS/s 1채널 5초: 받은 샘플 3,910,320, 잃음 0, SG 건너뜀 0, 형식 오류 0. 상대가 창 없는 `run_signal_board`라 `SgApp`의 첫 스트림 건너뜀은 이 회차로 볼 수 없다 |

  - 도구 확인에서 고친 것: 첫 판의 T8은 START 뒤 정확히 1.0초에 끊었다. SG는 명령과 끊김을 50 ms 주기로 보므로 ACK(START)도 그 주기에 맞물린다. 그래서 끊는 때가 SG의 확인 시각과 겹쳐, 멈추기까지가 0.000–0.016 s로만 나왔다(11:10에 T8만 6번 되풀이: 5번은 끊은 뒤 0개, 1번은 33개. 화면 출력만 보고 파일로 남기지 않음). 끊는 때를 1.00–1.05 s 사이에서 무작위로 고르고 세 번 보게 고쳤다.
- SG 창 갈무리 시험(MCP에 연결된 MATLAB, 데스크톱 없음. `SgApp` 127.0.0.1:5202. 받는 쪽은 PC 표시기, 창 없음, 1 MS/s 1채널 8초):
  - `exportapp`로 찍은 회차: SG가 949,320 샘플을 건너뛰었다(가장 크게 밀린 시간 0.536 s). 표시기도 같은 수를 SG 건너뜀으로 셌다(잃음 0). 찍는 동안 MATLAB이 멈춘 것으로 본다. 그래서 `sg_snapshot.m`에서 `exportapp`를 빼고, 창 그림은 `sg_window_shot.ps1`(MATLAB 밖, PrintWindow)로 찍게 바꿨다.
  - `sg_window_shot.ps1`로 찍은 회차: 그림이 찍혔다(1372×1406, "전송 방식"과 "UDP 송신" 줄이 보임). 이 회차에도 SG가 184,680 샘플을 건너뛰었다(가장 크게 밀린 시간 0.205 s). 표시기의 초별 기록으로는 START 뒤 1–2초의 일이라 찍은 때(START 뒤 약 4초)와 다르다. 새로 띄운 `SgApp`의 첫 스트림에서 상태 칸을 처음 그릴 때로 보지만 확인하지 않았다. 그래서 젯슨을 가져오는 날에는 `SgApp` 하나를 끝까지 쓰고, 판정하지 않는 준비 회차(`warm`)를 먼저 돌린다(`tools/README.md`).

## 검토

두 검토 모두 읽기 전용 보조 에이전트가 했다(12-07 09:37–10:00 무렵). 대상은 커밋 `b01e139`의 코드와 문서다(그 뒤의 HEAD `e34e479`는 다른 작업의 기록만 바꿈). 반영한 문서: `sw/host/matlab-sg/README.md`(14곳), `sw/jetson/iq-viewer/README.md`(6곳), `sw/shared/sdrp/README.md`(1곳), `docs/architecture.md`(4곳), `docs/environment.md`(1곳), `docs/interface.md`(3곳). 코드는 바꾸지 않았다.

### FR-26 문서 검토

- 결과: 틀림 8, 빠짐 4, 어긋남 3, 다듬기 4. 모두 반영했다. 반영 전에 지적마다 근거(코드 줄, 기록 줄)를 작성자가 다시 열어 맞는지 확인했다.
- 주된 내용
  - `sg-udp` 뒤 사실이 아니게 된 문장: 표시기 README의 "지금 MATLAB SG는 TRANSPORT를 모름", "실제 SG가 UDP를 보내기 전까지의 상대", 공유 형식 README의 "만드는 중", `docs/interface.md` 상태 칸의 "`udp_board.py`와만 시험함", `docs/architecture.md`의 날짜와 "위 그림"(그림은 아래), SG README의 데스크톱 MATLAB 실패 수(Q3 전 판의 값이었음).
  - UDP 모드가 생기면서 "TCP 모드"로 한정해야 하는 SG README 문장: 밀림 표시, 무응답 10초 닫기, 알려진 제한 다섯 줄(다른 작업 261203이 쓴 줄. 코드 읽기로 판단).
  - 빠진 알려진 제한: 표시기의 IPv6 제한(`viewer-udp` 3.4 검토에서 "알려진 제한으로 둔다"고 한 것인데 README에 없었음. FR-26 합격 기준에 바로 걸림), SG의 최대 밀림이 건너뛰는 기준(0.2초)에 가까운 것(`sg-udp` "발견한 것" 6), MATLAB SG에서 받은 2 MS/s 2채널의 손실(G2), 젯슨 `ufw`가 꺼져 있던 것(2.1).
  - 어긋남: ICMP 알림이 나가지 않은 일의 원인("찾지 못함" ↔ `docs/environment.md`의 "수 제한으로 봄"), −5의 결과(SG는 TCP 경로 그대로지만 표시기는 "설정 거부"로 시작하지 않음), 표시기가 UDP를 그만두는 경우("맞지 않는 답"이 빠짐).
- 참고 의견 여섯 가운데 넷을 반영했다: `docs/architecture.md`의 근거에 이 작업의 `decisions.md`, 표시기 행의 UDP, 건너뛰는 양의 표현, 표시기 README의 `rmem_max`를 읽지 못할 때 4 MiB. 반영하지 않은 둘:
  - `tests/udp_board.py` 10줄 머리 주석의 낡은 문구: 코드 파일이라 시험한 커밋을 바꾸지 않으려고 두었다(질문 Q3 A, 다음에 시험 보드를 손볼 때 고침).
  - `docs/environment.md`의 PC 이름 표기: 다른 작업이 12-06에 쓴 PC 세 대 기록이라 이 작업에서 고치지 않고 사용자에게 알렸다. 12-07 10:14 사용자의 요청으로 계정 이름을 지웠다(`422daf1`).

### 3.5 `icd-checker` (통신 코드 최종 검토)

- 결과: 틀림 0, 모호 2, 제안 2. 세 구현(MATLAB SG, Python 공유 형식, 표시기)과 시험 보드는 TRANSPORT와 ACK의 상태 코드, `seq`, `first_sample`과 "SG 건너뜀", 크기 한도(1채널 360, 2채널 180), 정지 순서를 서로 같게 다룬다. 구현 질문 Q3 A(건너뛸 때 신호원도 `skip`)는 TCP 경로를 지나지 않는다(`skip`을 부르는 곳은 `sendDueUdp` 한 곳이고, 그 함수는 `DataPath`가 `"udp"`일 때만 불림. 코드 읽기). TCP 기본 동작은 ICD v1.0 그대로다.
- 반영
  - 모호 1: "한 번에 10 ms 분량을 보냄"은 상한이다. 코드는 그때까지 보낼 때가 된 만큼 보낸다(5 ms마다 돌면 약 5 ms 분량, 밀린 것을 따라잡을 때 10 ms 분량까지, `timer`가 늦게 돈 때 최대 20 ms 분량). `docs/interface.md`, SG README, `docs/architecture.md`의 표현을 고쳤다.
  - 모호 2: `docs/interface.md` 상태 칸(문서 검토의 지적 19와 같음).
  - 제안 3: `docs/interface.md` "가상 보드의 신호" 표의 "손실" 행에 운영체제가 보낼 수 없다고 할 때(10035) 그 차례의 나머지를 건너뛰는 경우를 더했다.
  - 제안 4: 시험 보드(`udp_board.py`)는 `sendto`가 실패해도 `seq`를 늘려, 표시기가 그것을 SG 건너뜀이 아니라 잃은 데이터그램으로 센다(SG는 보내지 못한 것에 `seq`를 쓰지 않음). 표시기 README의 시험 보드 설명에 적었다. 검토자가 본 `output/`의 시험 보드 요약 30개는 모두 `send_errors` 0이라 지금까지의 측정에는 영향이 없다. 코드는 3.5에서 고치지 않는다(질문 Q3 A). 다음에 시험 보드를 손볼 때 고친다.
- 검토자의 계산(PC, Python 3.12.10, 저장소 밖 임시 폴더, 합성 입력. MATLAB 실행이 아니라 산술을 옮긴 모의다)
  - 제안 6절의 TRANSPORT 예시 24바이트, ACK(0x13)의 상태 넷, `judge_seq` 8경우, 시험 벡터의 TRANSPORT 항목 20개를 따로 계산해 모두 같았다. `test_udp.py`와 `test_vectors.py` 22개를 `b01e139` 사본에서 돌려 통과했다.
  - SG의 송신(`sendDueUdp`, `udpBurstCap`)과 표시기의 셈(`_on_datagram`, `_store_data`)을 옮긴 모의 276회(무작위 `timer` 간격과 0.15–0.9초 멈춤, 10035 부분 송신, 망 버림, 순서 바뀜, `seq` 넘침, `n_blocks`): 표시기의 SG 건너뜀 = SG `udpSkippedSamples`, 잃음 − 늦게 옴 = 망에서 버린 수, 만들 때마다 신호원 번호 = `first_sample`, 건너뛴 4,939번 모두 20 ms 분량만 남김. 검토자의 첫 검사식이 틀려 36회가 어긋났고, 제안 8.3("늦게 온 것은 이미 손실로 셈")대로 고친 뒤 0회였다.
  - `DigitalModulator.skip` 모의 3,000회: 심볼 k가 늘 k번째 난수를 썼다.
- 확인하지 못한 것: MATLAB 실행, 젯슨, 선로 위의 값(체크섬, 조각내기), `SendTo`가 10054를 내는 경우(A-09의 전제), MATLAB `randi`를 나눠 불러도 같은지(이전 확인에 기댐).
- 작성자에게 물을 것: `sg-udp` 검토의 팀 질문 다섯이 아직 제안 원고 13절에 없다(사용자 결정 대기). 검토자가 덧붙인 것: START 직후 첫 차례가 0.2초 넘게 늦으면 첫 DATA의 `first_sample`이 0이 아닐 수 있다(코드 읽기, 드묾). 표시기는 이것을 SG 건너뜀으로 센다. 다섯째 질문에 함께 넣을 거리다.

## 수행 절차

1. `git archive b01e139 sw`를 임시 폴더에 풀고 `__pycache__`를 지웠다.
2. PC: 그 폴더에서 `python -m unittest discover -s sw/shared/sdrp/tests`, `python -m unittest discover -s sw/jetson/iq-viewer/tests`(`output/pc-run-udp35/*-pc.log`).
3. PC MATLAB: 위 "단위 시험 전체"의 설명대로 `sg-udp` 3.4의 마지막 두 실행을 옮겼다. 커밋과 시험한 판의 해시를 비교했다.
4. 젯슨: 같은 폴더의 `sw/shared/sdrp`, `sw/jetson/iq-viewer`를 묶어 `~/jetson-study/output/run-090/src`에 풀고 해시를 비교한 뒤 `j35b.sh`로 두 묶음을 돌렸다. `~/jetson-study/sw`는 건드리지 않았다(4.1에서 바꿈).
   - 첫 실행(05:52:15–05:53:21, `run-090/try1/`)은 `sw/shared/sdrp`와 `sw/jetson/iq-viewer`만 옮겨, 표시기 시험 12개가 `sw/shared/test-vectors/sg-signals/*.json`을 찾지 못해 오류로 끝났다(`FileNotFoundError`, `test_dsp` 7, `test_view` 3, `test_window` 2). 공유 형식 55개는 통과했다.
   - `sw/shared/test-vectors`를 더해(파일 46개, 해시 같음) 다시 돌렸다(05:53:47–05:54:54). 두 묶음 모두 통과했다.
   - 젯슨 환경(두 번째 실행): available 1,205 MB(시작 전)·1,206 MB(끝), 끝난 뒤 온도 최대 53.5 °C. 첫 실행은 1,204 MB, 55.0 °C(`try1/`).

## 실패와 남은 문제

- MATLAB 기존 밀림 시험 2개의 실패(FR-11). 이 작업의 회귀는 아니다. 기존 결함으로 받아들였다(3.4 승인 10:16). 고치는 일은 이 작업의 범위 밖이다.
- 시험 보드(`udp_board.py`)가 보내지 못한 데이터그램에도 `seq`를 쓰는 것과 낡은 머리 주석: 3.5에서는 고치지 않음(질문 Q3 A). 다음에 시험 보드를 손볼 때 고친다.
- `docs/environment.md`의 PC 이름 표기(위 "검토"): 사용자의 요청으로 계정 이름을 지움(12-07 10:14, `422daf1`). 해결.
- 실제 연결 확인(위)이 남았다. 젯슨이 있어야 한다. 도구와 순서는 준비했다(`tools/README.md`).
- PC 안 갈무리 시험에서 새로 띄운 `SgApp`의 첫 UDP 스트림이 0.205 s 밀려 건너뛰었다. SG README의 알려진 제한(가장 크게 밀린 값이 0.2초 문턱에 가까움)과 같은 종류다. 실제 연결 확인의 `t4`에서 건너뜀이 0이 아니면 그 원인을 기록한다.
- 젯슨 첫 실행의 오류 12개는 준비 실수(시험 벡터 폴더를 옮기지 않음)였고, 고친 뒤 모두 통과했다. 4.1 적용 때는 `sw/shared/test-vectors`도 함께 옮긴다.
