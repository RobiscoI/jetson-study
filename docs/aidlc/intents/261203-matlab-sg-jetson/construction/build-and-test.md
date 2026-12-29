# 시험 결과: MATLAB SG와 젯슨 표시기 (3.5 빌드·시험)

- 기록일: 2026-12-30
- 상태: **작성 중.** 작업용 PC에서 할 수 있는 시험만 했다. Jetson Nano 2GB가 있어야 판정할 수 있는 요구사항 6개는 보류다(지금 있는 젯슨은 Orin Nano Super뿐이다). 3.5의 승인은 아직 요청하지 않는다.
- 실행 위치와 입력: 오늘 한 것은 모두 **PC**(작업용 PC) 안에서 **합성** 입력으로 했다(시험 안의 값, MATLAB SG가 만든 신호, 참조 모의 보드). 젯슨과 실제 SDR 보드는 쓰지 않았다. 이 기록의 오늘 결과는 젯슨 결과가 아니고 "보드에서 됨"도 아니다.
- 표의 "앞 근거"는 전에 잰 값을 가리킬 뿐이고 오늘 다시 재지 않았다. Nano 2GB로 잰 값은 그 장비의 값이며 Orin Nano Super의 값으로 쓰지 않는다.

## 시험 환경

| 항목 | 값 |
| --- | --- |
| 소스 | `31f252b`. 그 뒤 3.4 때와 견주어 바뀐 `sw/`는 없다(`git status --short sw`가 빈 줄). "새로 받은 저장소" 시험만 `f14fa0d`(도는 사이에 다른 작업의 문서 커밋이 들어옴. `git diff --stat 31f252b f14fa0d -- sw`는 빈 줄) |
| PC | 작업용 PC. AMD Ryzen 7 8845HS(논리 프로세서 16), Windows 11 Pro (10.0.26300), 전원 연결, 전원 구성표 "균형 조정" |
| 도구 | MATLAB 26.2.0.3433840 (R2026b) Update 1, Python 3.12.10, numpy 2.5.2. PyQt5와 pyqtgraph 없음 |
| 포트 (모두 127.0.0.1) | SG 데이터 5100–5199, 원격 명령 5025와 5031–5035, 모의 보드 5001, 시험이 고르는 20001–40000과 49153–65152. 팀 ICD의 5000은 쓰지 않음 |
| 함께 돈 것 | 같은 PC의 다른 세션이 Vitis 빌드(00:52–00:54)와 QEMU(00:56:55–00:58:55)를 돌렸다. 겹친 것은 아래 표에 적었다. 시간을 재는 시험은 QEMU가 끝난 것을 확인하고 시작했다 |
| 결과 파일 | `output/run-119/pc/`(단위 시험), `output/run-120/pc/`(원격 명령 점검과 참조 클라이언트), `output/run-121/`(측정 S1–S4와 S2a), `output/run-122/pc/`(새로 받은 저장소), `output/run-123/pc/`(표시기 → 모의 보드), `output/run-124/pc/`(31분 긴 실행. 소스 `6dc0eab`, 01:21–01:52). 커밋하지 않음 |

Python 단위 시험은 같은 날 같은 PC에서 먼저 했다(`output/run-118/pc/`, 커밋 `b6258b9`): `sw/shared/sdrp` 59개 통과, `sw/jetson/iq-viewer` 249개 중 213개 통과·36개 건너뜀(PyQt5나 pyqtgraph가 없어서)·실패 0. 기록은 `261205-board-rx/construction/build-and-test.md`의 "2026-12-30에 덧붙임"에 있다.

## 단위 시험 (`sw/host/matlab-sg`, 286개)

`matlab -batch`로 시험 파일을 묶어 돌렸다(`runtests`, 묶음마다 새 MATLAB). 계산만 하는 묶음 셋은 함께, 나머지는 포트와 시간 측정 때문에 나눠 돌렸다.

| 묶음 | 시험 파일 | 수 | 결과 | 시각 (2026-12-30) | 시험 시간의 합 | 함께 돈 것 |
| --- | --- | --- | --- | --- | --- | --- |
| `calc-a` | `tSignalSource`, `tCwToneSource` | 58 | 58 통과 | 00:55:56–00:56:09 | 5.6 s | `calc-b`, `calc-c` |
| `calc-b` | `tSdrpPacket`, `tSgSettings`, `tSgMainArgs` | 61 | 61 통과 | 00:55:57–00:56:07 | 2.7 s | `calc-a`, `calc-c` |
| `calc-c` | `tScpiInterpreter`, `tSgAppText` | 63 | 63 통과 | 00:55:58–00:56:11 | 7.4 s | `calc-a`, `calc-b` |
| `net-scpi` | `tScpiServer` | 14 | 14 통과 | 00:56:55–00:57:07 | 8.1 s | `win-main`, 다른 세션의 QEMU |
| `win-main` | `tSgMain` | 4 | 4 통과 | 00:56:54–00:57:08 | 10.7 s | `net-scpi`, 다른 세션의 QEMU |
| `tVirtualBoard` | `tVirtualBoard` | 25 | 25 통과 | 00:59:41–01:00:19 | 34.9 s | 없음 |
| `tVirtualBoardUdp` | `tVirtualBoardUdp` | 20 | 20 통과 | 01:00:29–01:00:49 | 17.6 s | 없음 |
| `tSgApp` | `tSgApp` | 41 | 41 통과 | 01:01:00–01:03:56 | 171.9 s | 없음 |
| 합계 | 10개 파일 | 286 | **286 통과, 실패 0, 미완료 0** | | | |

- 종료 코드는 여덟 묶음 모두 0이다(`exit.txt`). 시각은 로그의 `start`·`end` 줄이고, 시험 시간의 합은 묶음마다의 CSV(`Duration`)를 더한 값이라 MATLAB이 뜨는 시간은 들어 있지 않다.
- 맨 처음 시도(00:54 무렵)는 시험이 하나도 시작되지 않고 끝났다. 시험 파일 이름을 MATLAB 문자열 배열로 넘기다 셸에서 따옴표가 빠진 탓이다(AI 도우미의 실수). 쉼표로 이은 글자 하나로 넘기도록 고쳐 다시 돌렸고, 위 표는 다시 돌린 결과다. 실패한 시도의 로그는 지웠다.
- `tSgApp`은 한 번 돌려 한 번 끝까지 갔다. RTX 노트북에서 8번 중 3번 있었던 MATLAB 비정상 종료(접근 위반, `261224-ui-review/construction/build-and-test.md`)는 이번 한 번에서는 나타나지 않았다. 한 번으로는 없어졌다고 말할 수 없다.
- `tVirtualBoard/noLossAfterLag`(7.65 s)와 `tSgApp/lagLineAppearsAndClears`(16.09 s)는 2026-12-24에 시험을 고친 뒤 작업용 PC에서 처음 돌린 것이고 둘 다 통과했다.
- `tVirtualBoardUdp/receiverPortClosed`는 Windows의 ICMP 제한으로 미완료가 될 수 있는 시험인데 이번에는 통과했다.
- `tSgApp/remoteCommandsShowOnScreen`이 남긴 값: 창을 띄운 직후의 첫 변경(준비 실행으로 빼는 값) 1.017 s, 그 뒤 `FREQ` 0.059 s, `FUNC` 0.053 s, `*RST` 0.076 s. 준비 실행이 1초를 넘은 것은 `-batch`에서 전에도 본 일이다(`sg-scpi/measurements.md` "발견한 것" 4, 판정은 구현 질문 Q3 A). 데스크톱 MATLAB의 값은 아래 S2a다.

시간을 재는 세 묶음 앞에서, 같은 MATLAB 안에서 `pause(0.002)`의 실제 간격을 60번 쟀다(첫 번을 빼지 않은 60번).

| 묶음 | 중앙값 | 95번째 백분위수 |
| --- | --- | --- |
| `tVirtualBoard` | 15.87 ms | 16.60 ms |
| `tVirtualBoardUdp` | 15.83 ms | 16.31 ms |
| `tSgApp` | 15.91 ms | 16.47 ms |

`-batch`의 MATLAB에서는 짧은 `pause`가 약 16 ms 단위로 늘어난다는 뜻이다. 3.5 계획 초안이 권한 `timer` 간격 측정(`probe.m`, 시험 앞뒤로)은 하지 않았고 이 값으로 대신했다. `timer`를 직접 잰 것이 아니다.

세 묶음이 도는 동안의 PC 전체 CPU 사용률(5초마다, 52번): 평균 16.5 %, 최대 36.5 %(`cpu.csv`).

## 원격 명령 점검과 참조 클라이언트 (`output/run-120/pc/`, 01:04:43–01:05:19)

데스크톱 MATLAB(`matlab -r`)으로 `SgApp`을 127.0.0.1:5100에 띄우고 같은 PC의 Python으로 확인했다.

| 확인 | 결과 |
| --- | --- |
| `tests/scpi_check.py` | 합계 252: **통과 251, 실패 0, 해당 없음 1**(해당 없음은 MATLAB 시험에서 확인하는 항목). 종료 코드 0. 2026-12-05의 `pc-run-scpi20`과 같은 수 |
| `pc_client.py`, 1 MS/s, `ch_mask` 1, 100블록 | `PASS: sequence, continuity, size`. `first_sample` 빈틈 0, 순서 오류 0, 204,800샘플 |
| `pc_client.py`, 1 MS/s, `ch_mask` 3, 100블록 | `PASS: sequence, continuity, size`. 빈틈 0, 순서 오류 0, 채널당 204,800샘플 |
| `pc_client.py`, 300 kS/s(지원하지 않는 샘플률) | CONFIG에 `ACK status=-22 (EINVAL)`. 거부되어 클라이언트가 종료 코드 1로 끝났고, 이것이 기대한 결과다 |

- 두 수신에서 받은 IQ는 모두 0이었다(첫 블록의 평균 전력 0). `scpi_check.py`가 끝에 `*RST`로 RF 출력을 꺼 둔 채였기 때문이다. 이 두 줄은 헤더, 순서, 이어짐, 크기만 확인한 것이고 신호의 내용은 확인하지 않았다. 신호가 실린 수신은 아래 "새로 받은 저장소" 회차에 있다.
- 127.0.0.1에서 받은 것이므로 수신 속도(채널당 약 0.81–0.86 MS/s, 100블록 0.24–0.25 s)는 판정에 쓰지 않는다.

## 측정 S1–S4와 S2a (`output/run-121/`, 01:05:21–01:08:27)

방법은 `sg-scpi/measurements.md` "측정 S1–S4와 S2a"와 같다(`pc-run-scpi19`의 스크립트에서 결과 폴더 이름만 바꿈): 데스크톱 MATLAB이 `SgApp`을 띄우고(창 보임, `timer` 50 ms, 원격 명령 5025), 같은 PC의 Python이 원격 명령으로 재고, 참조 클라이언트가 2 MS/s 한 채널을 받는다. 원격 명령 점검부터 새로 받은 저장소 회차까지(01:04:41–01:09:15)의 PC 전체 CPU 사용률(5초마다 53번): 평균 11.7 %, 최대 34.6 %.

| 측정 | 기준 | 오늘 (`run-121`, 코드 `31f252b`) | 앞 값 (`pc-run-scpi19`, 2026-12-05) | 판정 |
| --- | --- | --- | --- | --- |
| S1 `*OPC?` 왕복, 전송 없이 | 95번째 백분위수 0.1 s 이하 | 첫 번(0.0617 s)을 뺀 199번: 중앙값 50.5 ms, 95번째 51.7 ms, 최대 54.4 ms | 95번째 52.0 ms | 통과 |
| S1 전송 중(2 MS/s) | 기록 | 첫 번(0.0198 s)을 뺀 199번: 중앙값 50.4 ms, 95번째 51.5 ms, 최대 52.0 ms | - | 기록 |
| S2 원격 변경의 화면 반영 (FR-14 (3)) | 모두 1 s 안 | 준비 1번(칸 0.056 s, `drawnow` 0.067 s)을 뺀 20번. 칸의 값: 중앙값 43.1 ms, 95번째 47.7 ms, 최대 47.9 ms. `drawnow` 끝: 중앙값 54.0 ms, 95번째 58.1 ms, 최대 58.7 ms | `drawnow` 끝 최대 66.4 ms | 통과 |
| S2a 창을 띄운 직후의 첫 화면 반영 | 모두 1 s 안 | 새 창 5번, `drawnow` 끝까지 0.830, 0.291, 0.295, 0.247, 0.289 s(5번: 중앙값 0.291 s, 최대 0.830 s. 첫 번을 뺀 4번: 중앙값 0.290 s, 최대 0.295 s) | 0.545, 0.345, 0.281, 0.276, 0.334 s | 통과(첫 창은 기준까지 0.17 s 남음) |
| S3 명령이 전송에 주는 영향 | `TimerFcn` 95번째 40 ms 이하, 손실 0, 밀림 표시 없음 | 59.9 s 동안 `TimerFcn` 1,186번(평균 주기 50.5 ms): 중앙값 9.53 ms, 95번째 13.09 ms, 최대 22.45 ms, 40 ms 넘음 0번. 질의 599번의 답이 모두 설정과 같음. S3 동안 밀림 표시 0번. 받은 쪽(전송 전체 125.1 s): 블록 122,073개, `first_sample` 빈틈 0, 순서 오류 0 | 95번째 10.56 ms, 빈틈 0 | 통과 |
| S4 몰아 보낸 명령(`POW` 100줄 + `*OPC?`, 5번) | 기록 | `*OPC?`의 답까지 0.195, 0.198, 0.177, 0.252, 0.244 s(첫 번을 뺀 4번: 중앙값 0.221 s, 최대 0.252 s). 그동안 `TimerFcn` 최대 169.2, 178.7, 152.8, 220.3, 220.2 ms | 0.162–0.208 s, `TimerFcn` 최대 137.4–178.0 ms | 기록 |

- S4의 네 번째 묶음 끝에서 SG 화면의 밀림 칸에 "밀림 0.2 s"가 약 1.3초 동안 보였다가 사라졌다(`lag.tsv`). 명령 100줄을 처리하는 동안 `TimerFcn`이 220 ms 걸린 때다. S4에는 합격 기준이 없고 받은 쪽 손실은 0이다. 2026-12-05의 기록에 S4 동안의 밀림 표시는 적혀 있지 않아 견줄 값이 없다.
- 전송이 끝났을 때 SG가 적은 "가장 크게 밀린 시간"은 0.240 s다(`matlab-status.txt`). S3 동안의 보드 밀림은 최대 0.058 s였다.
- S2a의 첫 창은 여는 데 2.30 s가 걸렸고(그 뒤 0.18–0.35 s) 화면 반영도 가장 늦었다. 그날 MATLAB에서 처음 띄우는 창이라 그런 것으로 보이나 원인을 따로 재지는 않았다.
- 끝의 `SYST:ERR?`는 `0,"No error"`, 원격 명령 통계의 오류는 0이다.

## 새로 받은 저장소에서 SG 실행 (`output/run-122/pc/`, 01:08:29–01:09:15)

`git clone`으로 새 폴더에 받은 저장소(`f14fa0d`)에서 `matlab -batch`로 `run_signal_board(BindAddress='127.0.0.1', Port=5100, Duration=30)`을 부르고, 같은 폴더의 `pc_client.py`로 받았다.

- `which('run_signal_board')`가 새로 받은 폴더 안의 파일을 가리켰다.
- 가상 보드가 뜨고(신호 CW, RF 915.1 MHz, −10.0 dBFS, RF 출력 켬), 참조 클라이언트가 1 MS/s 한 채널 100블록을 받아 `PASS: sequence, continuity, size`. 첫 블록의 봉우리는 +100,097.7 Hz(주파수 칸 488.3 Hz), 크기 9,693.7로 설정(915.1 MHz, 중심 915 MHz)과 맞는다.
- `matlab.codetools.requiredFilesAndProducts('SgApp.m')`이 알려 준 제품: MATLAB, Signal Processing Toolbox, Communications Toolbox.
- MATLAB과 클라이언트의 종료 코드는 모두 0이다.
- 새 PC에 처음부터 설치해 본 것은 아니다. 이미 MATLAB과 Python이 깔린 같은 PC에서, 작업 폴더에 남아 있던 파일 없이 커밋된 것만으로 도는지를 본 것이다.

## 표시기 → 참조 모의 보드 (`output/run-123/pc/`, 01:04:41–01:04:57)

표시기의 수신부(`iqviewer`의 `IcdClient`)를 창 없이 띄워 `board_sim.py`(127.0.0.1:5001, 1 MS/s, `ch_mask` 3, `pkt_samples` 4096)에 접속했다. 스크립트는 `pc-run-012`의 것에서 결과 폴더 이름만 바꿨다. 원격 명령 점검과 같은 때에 돌았다(포트가 다름).

- CONFIG와 START의 ACK 0, 약 12초 수신 뒤 STOP의 ACK 0.
- RX1 봉우리 915.0625 MHz(+62.5 kHz), RX2 914.875 MHz(−125 kHz)로 모의 보드가 내는 톤(+fs/16, −fs/8)과 맞는다.
- 통계: 12,066,816샘플, 손실 0, 순서 오류 0, 미확인 구간 0, 형식 오류 0, 접속 1회. 종료 코드 0.
- 창은 띄우지 않았다(이 PC에 PyQt5가 없음). 창까지 본 근거는 Jetson Nano 2GB의 `run-018`이다.

## PC 안 31분 긴 실행 (`output/run-124/pc/`, 01:21:27–01:52:48)

사전 지시(2026-12-30 01:19, 03:00까지 권장안 적용)에 따라 사용자 확인 전에 돌렸다. **PC**(작업용 PC) 안, **합성** 입력이다. MATLAB 비정상 종료(접근 위반)가 다시 나오는지와 메모리를 보려는 실행이고, **NFR-03·NFR-05(젯슨 수신)의 근거가 아니다.** 요구사항의 판정은 이 실행으로 바뀌지 않는다.

| 항목 | 값 |
| --- | --- |
| 소스 | `6dc0eab`. 시작할 때(01:21:27) `git status --short sw`는 빈 줄. 도는 동안 다른 세션이 `sw/jetson/iq-viewer/iqviewer/window.py`와 `tests/test_window.py`를 고쳐 01:42에 `fa41c4a`로 커밋했으나, `--no-gui`는 `window.py`를 불러오지 않고 `sw/host/matlab-sg`와 `sw/shared`는 바뀌지 않았다 |
| 구성 | 데스크톱 MATLAB(`matlab -wait -nosplash -r … -logfile`, 창 있음. 실행 스크립트는 `output/run-124/run.sh`)의 `SgApp(BindAddress='127.0.0.1', Port=5100)`, `Verbose=false` → TCP(127.0.0.1) → 표시기 수신부 `python -X utf8 -m iqviewer --no-gui --host 127.0.0.1 --port 5100 --fs 1000000 --bw 1000000 --duration 1860`(Python 3.12.10, 창 없음). 그래프는 그리지 않았다 |
| 신호 | 원격 명령(포트 5025) `FUNC DM;DM:FORM QPSK;DM:SRAT 250 KHZ;OUTP ON;*OPC?` → `1`, `SYST:ERR?` → `0,"No error"`. 1 MS/s, 1채널, `pkt_samples` 4096. RF 주파수와 크기는 SG의 기본값이고 따로 읽지 않았다. MATLAB과 numpy의 판은 위 "시험 환경" 표와 같은 설치다(이 실행에서 따로 적지는 않음) |
| 함께 돈 것 | 같은 PC에서 AI 도우미가 그림을 만드는 Python 스크립트(matplotlib)와 node 확인을 01:22–01:33 무렵 여러 번 돌렸고, 다른 세션이 SSH와 문서 작업을 했고, 이 PC에서 표시기 단위 시험(127.0.0.1의 소켓을 씀)을 돌렸다(`261230-orin-port/audit.md`에 "작업용 PC에서 통과"로 적힘. 시각은 그 기록에 없고 01:27–01:43 사이로 본다). 다른 세션의 Vitis·QEMU는 이 시간에 돌지 않았다(그 세션이 알려 준 것) |

| 본 것 | 결과 | 출처 |
| --- | --- | --- |
| 끝난 모양 | 표시기 종료 코드 0, MATLAB 종료 코드 0. `%TEMP%`의 `matlab_crash_dump.*`에 이 시간의 새 파일 없음(가장 새것 2026-12-05). **비정상 종료는 나타나지 않았다(1회)** | `exit.txt`, 파일 날짜 |
| 받은 양 | 1,860,694,016샘플, DATA 454,271개, 7,457,312,736바이트, 1860.844 s. 평균 1,000,001.2 샘플/s(SUMMARY의 값. 첫 1초를 뺀 1859.844 s 구간의 평균이다. 전체 시간으로 나누면 999,919.4) | 표시기의 SUMMARY |
| 끊김 | 손실 0, 순서 오류 0, 미확인 구간 0, 형식 오류 0, 연결 오류 0, 접속 1회, 정상 정지(`stopped_cleanly` true) | 표시기의 SUMMARY |
| 1초마다의 받은 속도 | 접속 직후 한 줄을 뺀 1859줄: 중앙값 1,007,616, 5번째 백분위수 958,464, 95번째 백분위수 1,011,712, 최소 942,080, 최대 1,048,576 샘플/s | 상태 줄(`viewer.log`) |
| 늦음(DATA마다) | 454,271개: 중앙값 42.6 ms, 95번째 백분위수 66.6 ms, 최대 280.8 ms. 세 값 모두 접속 직후의 DATA를 빼지 않은 전체의 값이다(SUMMARY에는 빼는 방법이 없음). 최대 280.8 ms는 접속 뒤 2초 안의 값이고, 3번째 상태 줄부터의 최대는 104.3 ms다(284·285번째 상태 줄 두 줄에 같은 값. 한 번의 일로 본다, 추정) | SUMMARY, 상태 줄 |
| SG가 적은 것 | "전송 끝(STOP): 채널당 1860743168 샘플, 1860.800 s, 가장 크게 밀린 시간 0.251 s". 언제 0.251 s였는지는 기록에 없다 | SG의 기록 칸(`notes.txt`) |
| MATLAB 메모리(작업 집합, 60초마다 31번) | 가장 큰 프로세스: 처음 1648 MiB(01:21:41, 전송 시작 1초 전) → 둘째 표본 1696 MiB(01:22:43) → 마지막 1701 MiB(01:52:16), 최대 1724 MiB(01:34:57). MATLAB 프로세스 셋의 합: 처음 2013 → 마지막 2082, 최대 2107 MiB | `tasklist`(`matlab-mem.txt`) |
| PC 전체 CPU(10초마다 185번) | 중앙값 7.7 %, 95번째 백분위수 13.4 %, 최대 24.7 %(논리 프로세서 16개 전체 기준) | `typeperf`(`cpu.csv`) |

- SG가 보냈다고 적은 수(1,860,743,168)와 표시기가 센 수(1,860,694,016)는 49,152샘플(DATA 12개) 다르다. 표시기가 STOP을 보낸 뒤 도착한 DATA를 세지 않아서라고 본다(추정. 따로 확인하지 않았다).
- 메모리: 가장 큰 프로세스는 첫 표본(전송 시작 1초 전)보다 끝에서 53 MiB 크지만, 그 가운데 48 MiB는 전송을 시작한 첫 1분에 는 것이다. 전송 중 첫 표본(1696 MiB)과 견주면 끝은 +5 MiB다. 한쪽으로만 늘지도 않았다: 01:22:43–01:34:57에 +28 MiB, 01:35:58에 1666 MiB로 58 MiB 줄었다가 01:52:16까지 +35 MiB. 한 번의 31분으로는 계속 느는 것인지 알 수 없다. `sg-app` 2차의 "1시간 +134 MiB"는 MATLAB이 알려 주는 사용량과 전용 메모리로 잰 값이고 이번은 `tasklist`의 작업 집합이라 바로 견줄 수 없다. `tasklist`는 이미지 이름으로만 걸렀다(31번 모두 같은 프로세스 셋). 표시기(Python) 프로세스의 메모리는 적지 않았다.
- `matlab.log`에는 "인식할 수 없는 명령줄 옵션임: nosplash" 경고 한 줄만 있다(실행 명령의 `-nosplash`가 이 판에서 쓰이지 않음. 실행은 정상으로 끝났다).
- 요약은 `output/run-124/analyze.py`로 냈다. `output/` 아래라 저장소에 남지 않는다.

## 요구사항별 결과

"시험 종류"는 모두 합성이다. "오늘"은 2026-12-30 작업용 PC, "앞 근거"는 전에 남긴 기록(대부분 Jetson Nano 2GB 표시기 + PC의 MATLAB SG)이다. 앞 근거의 자세한 값과 위치는 각 단위의 `measurements.md`에 있다.

### 오늘 PC에서 다시 본 것 (8개)

| 요구사항 | 작업 단위 | 결과 | 근거 |
| --- | --- | --- | --- |
| FR-05 블록 이어짐 | sg-signals | 통과 | `calc-a`의 `blocksJoinWithoutGap` 11개(파형 10가지와 `tCwToneSource`) |
| FR-10 SG 조작 | sg-app | 통과 | `tSgApp` 41개 |
| FR-14 원격 명령 | sg-scpi | 통과 | (1)(2) `scpi_check.py` 251/252(해당 없음 1), `tScpiInterpreter`·`tScpiServer` (3) S2 최대 58.7 ms, S2a 최대 0.830 s |
| FR-21 ICD | stream-skeleton | 통과 | (1) `tSdrpPacket`, Python `sdrp` 59개 (2) 참조 클라이언트 → SG, `ch_mask` 1과 3, 거부 −22 (3) 표시기 수신부 → 모의 보드 |
| FR-23 주소·포트 | stream-skeleton, sg-app | 127.0.0.1 쪽만 통과 | `tSgApp`의 `reopenOnAnotherPort`, `reopenFailureGoesBackToPreviousAddress`, 참조 클라이언트(127.0.0.1:5100). 기본값(USB 주소)은 오늘 보지 않음(앞 근거: Nano 2GB 회차) |
| FR-30 손실·순서 오류 | stream-skeleton, viewer-core | 통과 | Python 단위 시험(`run-118`) |
| NFR-07 실행 환경 | stream-skeleton | SG 쪽 통과 | 새로 받은 저장소에서 SG 실행(위). 표시기 쪽은 앞 근거(Nano 2GB에 묶음을 옮겨 실행) |
| NFR-08 시험 가능성 | 모두 | 통과 | MATLAB 286개, Python 59개와 249개(213 통과, 36 건너뜀) |

### 앞 근거를 그대로 두는 것 (22개)

FR-01, 02, 04, 07, 11, 12, 22, 24, 25, 26, 31, 32, 33, 34, 35, 36, 38, NFR-01, 02, 04, 05, 06.

- 합격 기준을 채운 근거가 이미 있고(대부분 Jetson Nano 2GB), 그 뒤 바뀐 코드는 오늘의 단위 시험으로 다시 봤다. 젯슨에서 다시 잰 것은 아니다.
- NFR-05(장시간 동작)는 표시기 창 코드가 바뀐 뒤의 TCP 장시간 회차가 없다. Nano 2GB에서 NFR-03을 잴 때 함께 다시 본다.

### 보류: Jetson Nano 2GB가 있어야 하는 것 (6개, 미수행)

| 요구사항 | 없는 근거 | 할 것 |
| --- | --- | --- |
| FR-03 AM·FM | 젯슨 스펙트럼의 측파대(MATLAB 쪽 계산은 통과) | AM, FM을 켜고 ± 변조 주파수의 선을 본다 |
| FR-06 크기, 클리핑 | 크기를 훑어 잰 젯슨 수신 전력(−10, −20 dBFS만 간접으로 봄) | 크기를 여러 값으로 바꾸며 수신 전력을 읽는다 |
| FR-13 대역 밖 | 젯슨에서 신호가 사라지고 다시 보이는지(SG 화면 쪽만 판정함) | RF를 916 MHz로 바꿨다가 되돌린다 |
| FR-20 무손실 전송 | 0.25, 0.5, 2 MS/s의 10분 연속(가장 긴 것이 5분. 1 MS/s는 61분 손실 0) | 샘플률마다 30분 |
| FR-37 측정값 | FR-20 부분 | FR-20과 함께 |
| NFR-03 30분 무손실 | 0.25, 0.5, 2 MS/s의 30분 | 위와 같은 회차 |

Orin Nano Super로 재면 그 장비의 값으로 따로 적는다. 이 작업의 요구사항은 Jetson Nano 2GB를 기준으로 정했으므로, Orin의 값으로 이 여섯을 판정할지는 사용자가 정한다(미정).

## 수행 절차

저장소 최상위의 Git Bash에서 했다. `<결과>`는 위 결과 폴더다.

1. 단위 시험: `sw/host/matlab-sg`에서 묶음마다 `matlab -batch "addpath(<결과>); run_group('<묶음>', '<시험 파일을 쉼표로 이음>')"`. `run_group.m`은 `runtests("tests/<파일>.m")`의 결과를 CSV로 쓰고 실패가 있으면 종료 코드 1로 끝낸다. 시간을 재는 세 묶음은 `run_timed.m`(`pause` 간격을 먼저 잼)으로 하나씩 차례로 돌렸다.
2. 원격 명령 점검: `matlab -wait -nosplash -r`로 `SgApp(BindAddress='127.0.0.1', Port=5100)`을 띄우고 `python -X utf8 sw/host/matlab-sg/tests/scpi_check.py --output <결과>`, 이어서 `python -X utf8 sw/shared/sdrp/pc_client.py --host 127.0.0.1 --port 5100 --fc 915000000 --fs 1000000 --bw 1000000 --ch-mask <1|3> --blocks 100`, 같은 명령을 `--fs 300000 --bw 300000 --blocks 4`로 한 번.
3. S1–S4와 S2a: `output/pc-run-scpi19/`의 `run.sh`, `measure.m`, `measure.py`, `analyze.py`, `pcinfo.ps1`을 새 폴더에 복사해 폴더 이름만 바꾸고 `bash output/run-121/run.sh`.
4. 새로 받은 저장소: `git clone --quiet . <결과>/repo` 뒤 그 안의 `sw/host/matlab-sg`에서 `matlab -batch`로 `run_signal_board`를 부르고, 포트가 열리면 그 안의 `pc_client.py`로 받는다.
5. 표시기 → 모의 보드: `python -X utf8 output/run-123/fr21_pc.py`.
6. 31분 긴 실행: `bash output/run-124/run.sh`(MATLAB을 띄우고, 원격 명령으로 QPSK 출력을 켜고, 60초마다 `tasklist`, 10초마다 `typeperf`를 남기며 표시기 수신부를 1860초 붙인 뒤 MATLAB을 닫는다). 끝난 뒤 `python -X utf8 output/run-124/analyze.py`로 요약.

측정 스크립트(2–6의 `run.sh`, `measure.*`, `analyze.py`)는 `output/` 아래에만 있어 저장소에 남지 않는다. 저장소로 옮길지는 정하지 않았다.

## 실패와 남은 문제

- 오늘 돌린 시험에서 실패는 없다.
- 보류 6개(위 표)는 미수행이다. 그래서 3.5는 끝나지 않았다.
- 사람이 직접 누르거나 모니터를 본 확인은 오늘도 없다.
- MATLAB 비정상 종료(접근 위반)의 원인은 여전히 모른다. 오늘은 `tSgApp` 한 번, 데스크톱 MATLAB 두 번(원격 명령 점검, S1–S4)에서 나타나지 않았다. PC 안 31분 긴 실행(01:21–01:52, 위 절)에서도 나타나지 않았다. 네 번 모두 한 번씩이라 없어졌다고 볼 근거는 아니다.
- `sw/host/matlab-sg/README.md`가 단위 시험을 284개로 적고 있었다(`7608b4f`가 `tSgApp`과 `tSgAppText`에 하나씩 더함). 286개로 고쳤다(따로 커밋).
- 팀 SDR 저장소로 옮길 부분은 아직 정하지 않았다.
