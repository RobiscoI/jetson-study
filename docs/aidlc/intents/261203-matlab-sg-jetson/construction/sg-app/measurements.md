# 시험과 측정 기록: sg-app

- 기록일: 2026-12-04
- 상태: **1차(PC 안) 끝, 주 세션의 검토 전.** 확인 P1, P2를 마쳤고, 그 결과로 생긴 구현 질문 Q1([`implementation-questions.md`](implementation-questions.md))의 답은 A(.NET 소켓, 2026-12-04 21:35 무렵)다. Q1과 관계없는 부분(SG 화면 `SgApp`, 글자 함수 `+sgapp/`, `VirtualBoard.NoteFcn`)을 먼저 구현했고(아래 "1차 구현"), 답을 받은 뒤 1차의 나머지(가상 보드의 연결·송수신을 .NET 소켓으로, 무응답 10초 닫기, 화면의 밀림 줄과 접속한 쪽, 남은 단위 시험, 송신 버퍼 크기 측정)를 구현하고 PC에서 단위 시험했다(아래 "1차 나머지"). 2차(통합 시험과 측정 A1–A3, 젯슨)는 하지 않았다.
- 설계: [`design.md`](design.md) (3.1–3.3 승인 2026-12-04)
- 이 기록은 보조 작업(1차 담당)이 썼다. 모두 PC에서 했고 젯슨은 쓰지 않았다.

## 구현 진행

| 항목 | 상태 |
| --- | --- |
| 확인 P1: 받는 쪽이 읽지 않을 때 `tcpserver.write` | 끝. 쓰기가 막히지 않아 설계의 전제와 다르다. 질문 Q1 |
| 확인 P2: 접속 결함의 원인 | 끝. 원인 (2)는 `tcpserver` 안의 동작이다. 원인 (1)은 일어날 수 있는 구조임을 확인했지만 재현하지는 못했다. 질문 Q1, Q2 |
| 대안 확인: .NET 소켓 | 끝. 질문에 근거를 붙이려고 한 확인이고, 저장소 코드가 아니다 |
| 기존 단위 시험(기준선) | 95개 통과 |
| Q1과 관계없는 부분: `SgApp.m`, `+sgapp/`(함수 13개), `VirtualBoard.NoteFcn`, `tSgApp`, `tSgAppText`, `tVirtualBoard`의 `notesGoToNoteFcn`, `tests/helpers/FailingSignalSource.m`, `README.md` | 끝. 단위 시험 전체 143개 통과(아래 "1차 구현") |
| 일부러 틀리게 고친 사본으로 시험 확인 | 끝. 1차 구현 부분 17가지(`pc-run-app06`)와 송수신 부분 13가지(`pc-run-app12`. 살아남은 1가지는 시험을 더한 뒤 `pc-run-app14`, `pc-run-app16`에서 실패 확인) |
| 질문 Q1의 답 | A(.NET 소켓). Q2는 해당 없음 |
| 확인: 두 번째 접속, 읽지 않는 `tcpclient`, 포트 겹침, 운영체제가 받아 주는 양(`pc-run-app08`) | 끝. 저장소 코드가 아니다(아래 "1차 나머지") |
| 1차 나머지: `VirtualBoard`를 .NET 소켓으로(연결, 비차단 쓰기, 무응답 10초 닫기, `Stats.lagSeconds`·`lastProgress`, 접속 결함), `SgApp`의 밀림 줄과 접속한 쪽, `tVirtualBoard` 시험 6개, `tSgApp` 시험 3개와 기존 시험 2개 보강, 시험용 `RawClient`·`holdPort`, `README.md` | 끝. 단위 시험 전체 152개 통과(`pc-run-app15`) |
| 송신 버퍼 크기(`SendBufferSize`) 측정(`pc-run-app10`) | 끝. 샘플률에 비례해 0.25초 분량(`SendBufferSeconds = 0.25`)으로 정했다. AI 도우미가 정함, 승인 때 확인 |
| 통합 시험, 측정 A1–A3 | 2차에서 한다 |
| `docs/interface.md` | 고치지 않음. 넣을 문안은 아래 "`docs/interface.md`에 넣을 문안(제안)" |

## 시험 대상과 환경

| 항목 | 값 |
| --- | --- |
| 소스 | P1, P2, 대안 확인, 기준선: 커밋 `f7a7eb5` 그대로(`VirtualBoard.m` `9dcf29d1d840`, `CwToneSource.m` `d15ed7f4611b`, `sw/shared/sdrp/sdrp.py` `890fe0bc83d3`). 탐침 스크립트는 결과 폴더에만 있고 해시는 아래 표에 있다. 1차 구현과 1차 나머지: 커밋 `f7a7eb5`에 작업 폴더의 변경(커밋 안 됨)을 더한 것. 파일 해시는 "1차 구현"과 "1차 나머지"의 표, 결과 폴더의 `sources.sha256` |
| PC | Windows 11 Pro (10.0.26200), 논리 프로세서 16개(`nproc`) |
| MATLAB | R2026b Update 1 (26.2.0.3433840). `tcpserver`는 Instrument Control Toolbox의 함수다(설치 폴더 `toolbox/instrument/interface/tcpserver`, 도움말 "R2021a에 Instrument Control Toolbox에서 개발됨") |
| Python | 3.12.10, numpy 2.5.2 (P1, P2의 읽는 쪽과 클라이언트, 일부러 틀리게 고친 사본을 돌린 `mutate.py`, 1차 나머지의 두 번째 접속 클라이언트 `second_conn.py`와 송신 버퍼 측정의 `reader.py`·`analyze.py`) |
| .NET | MATLAB의 `NET.addAssembly("System")`이 System 4.0.0.0을 불러옴, `NET.isNETSupported` 1. Java는 `usejava("jvm")` 0(`matlab -batch`) |
| 연결 | 모두 PC 안 127.0.0.1. P1, P2는 포트 5101–5122. `tSgApp`과 개발 확인은 5100–5199에서 고름. `tVirtualBoard`는 기존 시험대로 49152 이상의 임의 포트(새 시험도 같은 준비 절차를 씀). 1차 나머지의 탐침은 5150–5167, 송신 버퍼 측정은 5120–5139, 개발 확인의 측정 스크립트 시험은 5141. 5000은 쓰지 않았다 |
| 다른 MATLAB | 회차의 시작과 끝에 `tasklist`로 확인했고 없었다(`pc-run-app01`의 1–3회차, `pc-run-app02`의 보드 시험, `pc-run-app03`, `pc-run-app05`–`07`). `pc-run-app04`는 `probe`, `dev_app1`, `dev_check4`의 시작에만 확인했고(없음) 나머지 개발 확인은 확인하지 않았다. `tcpserver`만 띄운 시험과 버퍼 확인(`pc-run-app02`의 `bare-*`, `race`)도 확인하지 않았다. `pc-run-app06`을 돌리던 19:39 무렵 다른 작업(`viewer-mod`)의 Python 시험이 이 PC에서 돌고 있었다(`python.exe`의 명령 줄로 확인). 이번 차례에서는 시간 측정값으로 합격을 판정하지 않았다. 1차 나머지의 회차(`pc-run-app08`의 두 번, `pc-run-app10`–`16`)는 시작과 끝에 `tasklist`로 MATLAB과 Python을 확인했다(`tasklist-*.txt`). MATLAB은 모두 없었다. `pc-run-app12`의 끝, `pc-run-app13`의 끝, `pc-run-app14`의 시작과 끝에는 `python.exe` 1개(약 10 MB)가 있었는데, 그 시각에 이 작업이 결과를 기다리려고 1초마다 띄우던 `python -c "import time; time.sleep(1)"`로 본다(명령 줄은 확인 못 함, 시험의 프로세스가 아님). `pc-run-app09`(개발 확인)는 회차마다 시작과 끝에 MATLAB만 확인했다(없음) |
| 결과 파일 | `output/pc-run-app01`(P1, 대안 확인), `pc-run-app02`(P2), `pc-run-app03`(기준선), `pc-run-app04`(화면 시험 탐침, 개발 확인), `pc-run-app05`(단위 시험 1회째), `pc-run-app06`(일부러 틀리게 고친 사본), `pc-run-app07`(단위 시험 최종), 1차 나머지의 `pc-run-app08`(연결 탐침), `pc-run-app09`(개발 확인), `pc-run-app10`(송신 버퍼 측정), `pc-run-app11`(단위 시험 1회째), `pc-run-app12`(일부러 틀리게 고친 사본), `pc-run-app13`(단위 시험 2회째), `pc-run-app14`(시험을 더한 뒤 사본 다시), `pc-run-app15`(단위 시험 최종), `pc-run-app16`(시험을 고친 뒤 사본 다시). 커밋하지 않는다. 1회차에 받은 바이트 파일(경우마다 180 MB)은 분석한 뒤 지웠다(`run1-capture-analysis.txt`) |

| 회차 | 시각(2026-12-04) | 내용 |
| --- | --- | --- |
| `pc-run-app01` 준비 | 18:20, 18:26(기록 파일의 수정 시각 18:20:30, 18:26:38) | `tcpserver`의 속성·메서드·도움말(`inspect_tcpserver.m`, `inspect.utf8.log`), 공개 API 밖의 구조(`inspect_internal.m`, `inspect_internal.log`). 이 두 번은 시작·끝 시각과 `tasklist`를 따로 남기지 않았다. `inspect_internal.m`은 필요한 구조를 출력한 뒤 마지막 메타클래스 출력에서 오류로 끝났다(종료 코드 1) |
| `pc-run-app01` 1회차 | 18:22:53–18:23:21 | P1: `Timeout` 0.1, 0.5, 5초(경우 A, B, C) |
| `pc-run-app01` 2회차 | 18:27:27–18:28:01 | P1: 4 MB 블록(E), 64 KB 블록(F), 내부 값 |
| `pc-run-app02` | 18:30:16–18:31:14, 18:32:09–18:36:57 | P2: 보드 두 판, `tcpserver`만(쉼, 바쁨), 버퍼와 사건 |
| `pc-run-app01` 3회차 | 18:38:59–18:40:24 | 대안 확인: .NET 소켓(N1–N3) |
| `pc-run-app03` | 18:42:08–18:42:36 | 기존 단위 시험(기준선) |
| `pc-run-app04` 탐침 | 18:59:40–18:59:57(`probe-times.txt`), 19:06:38–19:06:55, 19:07:20–19:07:52(뒤의 둘은 파일 수정 시각) | `matlab.uitest`가 `-batch`에서 도는지, 숫자 칸 입력의 정밀도, 없는 주소와 사용 중인 포트에서 `tcpserver`가 실패하는 모양(`tUiProbe*.m`) |
| `pc-run-app04` 개발 확인 | 19:10–19:32(파일 수정 시각), 그중 `dev_app1` 19:28:07–19:30:15, 그리고 `dev_check4` 19:48:43–19:48:58 | 구현 중 동작 확인: 글자 함수, 화면 띄우기와 그림(`dev_check2.png`, `dev_check3.png`), `tSgApp` 단독 실행(26개 통과), 코드 분석기(`dev_lint`), `clear app` 뒤에 남는 것(`dev_check4`). 합격 판정에 쓰지 않음 |
| `pc-run-app05` | 19:32:57–19:35:12 | 단위 시험 전체 1회째 |
| `pc-run-app06` | 19:39:58–19:48:31 | 일부러 틀리게 고친 사본 17가지와 대조 |
| `pc-run-app07` | 19:49:03–19:51:18 | 단위 시험 전체(최종) |
| `pc-run-app08` | 21:45:16–21:46:03, 21:48:05–21:48:51 | 1차 나머지의 연결 탐침: 두 번째 접속(`tcpserver`와 .NET), 읽지 않는 `tcpclient`(C), 포트 겹침(D), 보드가 먼저 닫은 연결 뒤 다시 바인드(E), 운영체제가 받아 주는 양(F). F는 뒤의 회차(`run2`)에서 다시 했다. `run2`의 앞 세 시도(21:46:49–21:47:54)는 명령의 큰따옴표가 빠지거나 탐침의 출력 오류로 F 결과가 없었다(`times.txt`) |
| `pc-run-app09` | 21:52:21–21:52:44, 21:55:07–21:55:33, 22:03:45–22:05:27, 22:06:27–22:07:21, 22:22:17–22:22:33 | 개발 확인(합격 판정에 쓰지 않음): 다시 쓴 `VirtualBoard`로 기존 `tVirtualBoard` 19개(`vb1`, 통과), 측정 스크립트 시험(`sweepdev`), 새 시험과 영향받는 시험 34개(`new1`, 1개 실패. 아래 "계획과 달라진 것"), 고친 시험 2개(`new2`, 통과), 더한 시험 1개(`new3`, 통과) |
| `pc-run-app10` | 21:55:38–22:03:15 | 송신 버퍼 크기 측정 20가지 |
| `pc-run-app11` | 22:08:40–22:11:30 | 단위 시험 전체(1차 나머지 1회째, 151개) |
| `pc-run-app12` | 22:12:02–22:20:30 | 일부러 틀리게 고친 사본(송수신 부분) 13가지와 대조 |
| `pc-run-app13` | 22:22:49–22:25:50 | 단위 시험 전체(2회째, 152개). `pc-run-app12`에서 살아남은 사본 때문에 시험 1개를 더한 뒤 |
| `pc-run-app14` | 22:25:50–22:28:08 | 대조와 살아남았던 사본(`n08`)을 더한 시험과 함께 다시. 대조에서 `tSgApp/lagLineAppearsAndClears`가 시험의 경쟁으로 실패해 시험을 고쳤다(아래) |
| `pc-run-app15` | 22:28:29–22:31:26 | 단위 시험 전체(1차 나머지 최종, 152개). 위 시험을 고친 뒤 |
| `pc-run-app16` | 22:31:26–22:35:06 | 대조, `n05`, `n06`, `n08`을 고친 시험과 함께 다시 |

| 탐침 스크립트(결과 폴더) | SHA-256 앞 12자리 |
| --- | --- |
| `pc-run-app01/inspect_tcpserver.m`, `inspect_internal.m` | `34fcc5eeba72`, `d3adccceb739` |
| `pc-run-app01/p1_probe.m`, `p1_main.m`, `run1.sh` | `fe872dd9e638`, `ba2da0c7ef1d`, `830210bb840d` |
| `pc-run-app01/p1_reader.py` | 1회차 `d9dc2893427b`, 2·3회차 `298cdc733339`(연결이 RST로 끊기면 거기까지 받은 것으로 끝내고, 기대한 양을 다 받으면 스스로 닫게 고침) |
| `pc-run-app01/p1_probe2.m`, `p1_main2.m`, `run2.sh` | `7f6408ec45c9`, `560d13e7d6d3`, `44a6e6ea0011` |
| `pc-run-app01/p1_net.m`, `Pending.m`, `run3.sh` | `13fb525a57d2`, `94e088e035d7`, `b543759fa183` |
| `pc-run-app01/summarize.py`(통계, `summary.txt`) | `4f91ae5e431f` |
| `pc-run-app02/p2_board.m`, `p2_client.py`, `run.sh` | `51c80d1f16a9`, `cf8261b5dcbb`, `a477cf3e39dc` |
| `pc-run-app02/noflush/VirtualBoard.m`(저장소 판에서 `flush`를 부르는 조건만 `false &&`로 막음) | `5268d817167f` |
| `pc-run-app02/p2_bare.m`, `p2_bare_client.py`, `run_bare.sh` | `0729d245c0f7`, `4afac38fb8ee`, `06821438b195` |
| `pc-run-app02/p2_race.m`, `p2_race_client.py` | `e5e79f435b15`, `baacb8eaf459` |
| `pc-run-app08/probe_conn.m`, `second_conn.py`, `run.sh` | `6368a04877ac`, `10b9601e57c7`, `e861005e184e` |
| `pc-run-app08/probe_local.m` | 1회차 `c5c75a19a6fd`(그때의 사본 `probe_local_run1.m`), `run2` `b019d17c47d3`(F의 오류 판단과 출력 고침). `run2.sh` `f474a7ba477d` |
| `pc-run-app09/dev.sh` | `1a245fe46185` |
| `pc-run-app10/sweep.m`, `reader.py`, `cases.json`, `run.sh`, `analyze.py` | `dd99e5cb9a71`, `696822ffb8cc`, `0a7f600addff`, `d61eabf2fb4e`, `733771e138e8` |
| `pc-run-app11/run.sh`, `pc-run-app13/run.sh`(결과 폴더 이름만 다름) | `45578b38cfe4`, `b93e99bb0acd` |
| `pc-run-app12/mutate.py`, `run.sh` | `affe669fecea`, `9fb3374587a6` |
| `pc-run-app14/mutate.py`(`pc-run-app12`의 것에 더한 시험과 폴더 이름만 바꿈), `run.sh` | `d3fd3177c2f3`, `4e5d2fbfda3b` |
| `pc-run-app15/run.sh`(`pc-run-app11`의 것과 결과 폴더 이름만 다름) | `3a942c332f6b` |
| `pc-run-app16/mutate.py`(`pc-run-app14`의 것과 주석·폴더 이름만 다름), `run.sh` | `51329f45e238`, `275a91011467` |

### 입력의 종류

모두 합성이다. 실제 보드, 실제 전파, 젯슨은 쓰지 않았다.

| 표기 | 뜻 |
| --- | --- |
| 카운터 바이트 | 블록 k가 uint32 값 `k·W … k·W + W − 1`(W = 블록 바이트 / 4)의 리틀 엔디언 바이트. 받은 쪽은 1씩 늘어나는 줄기를 찾아 빠짐과 겹침을 가린다 |
| CW 톤 | `CwToneSource`(RF 915.1 MHz, −10 dBFS). P2의 보드 시험 |
| 짧은 글자 | P2의 버퍼 확인에서 클라이언트가 보낸 `A`×10, `B`×5, `bbb`, `C`×5 |
| 화면 시험의 신호와 명령 | `SignalSource`(설정은 `SgSettings` 기본값과 시험이 바꾼 값. 예: 디지털 변조 16QAM, 0 dBFS, 심볼률 50 ksym/s). 같은 MATLAB의 `tcpclient`가 보낸 CONFIG(fc 915 MHz, fs 250 kS/s, RF 대역폭 200 kHz, RX1, manual 0 dB, 패킷 1000 샘플)와 START(n_blocks 0). 클라이언트는 DATA를 읽지 않는다. "오류가 나도 계속" 시험은 일부러 오류를 내는 `FailingSignalSource`. 1차 나머지의 화면 시험 3개는 `tcpclient` 대신 `RawClient`(같은 CONFIG·START)로 접속하고, RF 켜기/끄기 시험은 CW(RF 915.025 MHz, `SgSettings` 기본 크기) |
| 1차 나머지의 `tVirtualBoard` 시험 | `CwToneSource`(fc + 25 kHz, −10 dBFS, 기존 시험과 같음). 같은 MATLAB의 `RawClient`가 보낸 CONFIG(fc는 기존 시험 값, fs 1 MS/s 또는 기존 시험 값, 패킷 4096 또는 기존 시험 값)와 START(n_blocks 0) |
| 송신 버퍼 측정(`pc-run-app10`) | `SgApp`(창 숨김)의 `SignalSource` CW, RF 915.1 MHz, −10 dBFS, RF 켬. 표시기처럼 접속하는 Python `reader.py`(TCP_NODELAY, 수신 버퍼 기본값 65,536 B)가 CONFIG(fc 915 MHz, fs 250 k·1 M·2 MS/s, RF 대역폭 0.8·fs, RX1 또는 RX1+RX2, gain_mode 0, gain_db 0, 패킷 4096 샘플)와 START(n_blocks 0) |
| 연결 탐침(`pc-run-app08`) | 짧은 글자 명령(`HELLO1a` 등, 보드는 "ECHO:"를 붙여 돌려줌), 카운터가 아닌 0 바이트 블록(C, F). F는 받은 쪽에서 보낸 바이트와 일치하는지 확인 |

## 확인 P1: 받는 쪽이 읽지 않을 때 `tcpserver.write`

### 방법

- MATLAB이 `tcpserver("127.0.0.1", 포트, "Timeout", T)`를 열고, Python 클라이언트가 접속한 뒤 신호 파일이 생길 때까지 읽지 않는다(`SO_RCVBUF` 65536).
- MATLAB은 블록을 차례로 쓰고 `write` 시간, 오류, `NumBytesWritten`, MATLAB 메모리(`memory`의 `MemUsedMATLAB`)를 적는다. 그 뒤 1초 기다리고, 신호 파일을 만들어 클라이언트가 읽기 시작하게 하고, 2초 동안 0.05초마다 기록한 뒤 블록 3개를 더 쓴다.
- 클라이언트는 받은 바이트를 모두 모아 카운터 줄기로 나눈다.
- 1회차(A, B, C): `Timeout` 0.1, 0.5, 5초. 4 MB 블록을 오류가 3번 날 때까지 또는 40번까지 쓴다. 마지막 쓰기 1초 뒤 서버를 지운다.
- 2회차(E, F): `Timeout` 0.1초. E는 4 MB 블록 10개, F는 64 KB 블록 640개(설계의 "작게 나눠 씀"). 공개 API 밖의 출력 스트림 남은 양(`DataToSend`, `struct()`로 내부를 열어 읽음)도 적는다. 끝에서는 클라이언트가 기대한 양을 다 받고 닫은 뒤, 끊긴 상태에서 한 번 더 쓴다.

### 결과

`write` 시간은 경우마다 첫 번을 따로 적고, 나머지의 횟수, 중앙값, 95번째 백분위수(최근접 순위), 최댓값을 적었다(`summary.txt`). 이 기록에서 블록과 쌓인 양의 MB는 2^20 바이트(4 MB = 4,194,304 B), MATLAB 메모리와 처리량의 MB는 10^6 바이트다.

| 경우 | 조건 | `write` | `NumBytesWritten`(읽지 않는 동안) | MATLAB 메모리 | 받은 쪽 | 판정 |
| --- | --- | --- | --- | --- | --- | --- |
| A | `Timeout` 0.1 s, 4 MB × 40, 읽은 뒤 × 3 | 43번 모두 성공(오류 0). 첫 번 16.7 ms. 나머지 42번 중앙값 0.35 ms, 95번째 4.44 ms, 최대 14.4 ms | 40번 쓴 뒤 167,772,160. 읽지 않는 1초 동안 그대로 | 접속 때 1946.4 MB → 40번 뒤 2117.0 MB. 읽기 시작하고 0.13초 뒤 1950.1 MB | 180,355,072 B가 한 줄기(블록 0–42). 서버를 지울 때 클라이언트는 RST를 받았지만(`WinError 10054`) 그 전에 모두 받았다 | 막히지 않음. 빠짐·겹침 없음 |
| B | `Timeout` 0.5 s, 나머지 A와 같음 | 43번 성공. 첫 번 0.4 ms, 나머지 중앙값 0.37 ms, 95번째 0.55 ms, 최대 0.83 ms | A와 같음 | 1951.3 → 2119.3 → 1950.6 MB | A와 같음 | 같음 |
| C | `Timeout` 5 s | 43번 성공. 첫 번 0.4 ms, 나머지 중앙값 0.37 ms, 95번째 0.44 ms, 최대 0.55 ms | A와 같음 | 1951.5 → 2119.5 → 1951.6 MB | A와 같음 | 같음 |
| E | `Timeout` 0.1 s, 4 MB × 10, 읽은 뒤 × 3 | 13번 성공. 첫 번 23.2 ms, 나머지 12번 중앙값 0.48 ms, 95번째 13.4 ms(최대와 같음). 끊긴 뒤의 쓰기는 23.3 ms 만에 `instrument:interface:tcpserver:NotConnectedWrite` | 41,943,040. 내부 `DataToSend`는 블록 9, 12를 쓴 직후(4,194,304)를 빼면 0 | 1954.7 → 1999.8 → 1958.9 MB | 54,525,952 B가 한 줄기. 쌓인 42 MB는 읽기 시작하고 50 ms 안에 다 받았다 | 같음. 내부 값은 쌓인 양을 나타내지 않음 |
| F | `Timeout` 0.1 s, 64 KB × 640, 읽은 뒤 × 3 | 643번 성공. 첫 번 0.4 ms, 나머지 642번 중앙값 0.31 ms, 95번째 0.45 ms, 최대 1.37 ms. 끊긴 뒤의 쓰기는 같은 오류(1.7 ms) | 41,943,040. 내부 `DataToSend`는 41,025,536(쓴 양보다 917,504 적음)이고 읽기 시작하자 0.97초에 걸쳐 0이 됨 | 1962.0 → 1989.7 MB(읽은 뒤에도 1989.7) | 42,139,648 B가 한 줄기. 쌓인 양은 약 0.9초에 걸쳐 받았다 | 같음 |

`Timeout`은 `write`에 영향이 없었다. MATLAB 소스에서 이유를 확인했다(`.p` 파일이 아닌 부분만).

- `tcpserver`는 AsyncIO 채널을 만들 때 버퍼 크기를 정하지 않는다. `ChannelClient.createChannel`이 `StreamLimits = [InputBufferSize, OutputBufferSize]`를 쓰고, `ChannelProperties`의 기본값은 둘 다 `inf`다.
- `OutputStream.write`는 `SpaceAvailable`이 0일 때만 `Timeout`까지 기다린다. 크기가 무한이면 0이 되지 않으므로 기다리지 않는다.
- `NumBytesWritten`의 소스 설명은 "Number of bytes written to the output buffer"다(`+tcpserver/+internal/TCPServer.m`, 한국어 도움말은 "쓰여진 총 바이트 수"). 위 결과처럼 받는 쪽이 읽지 않아도 쓴 만큼 바로 늘어난다.
- 공개 API에는 아직 보내지 못한 양을 알려 주는 속성이 없다(`inspect.utf8.log`의 속성 목록). 내부 `Client` 객체를 `struct()`로 열면 옛 `tcpip`의 `BytesToOutput` 같은 이름이 보이지만 "이 인터페이스에 유효한 속성이 아닙니다" 경고가 난다(`inspect_internal.log`).

### 정해야 했던 쓰기 처리의 기준에 비춘 판단

| 기준 | `tcpserver`의 지금 쓰기(그대로 `write`) | 근거 |
| --- | --- | --- |
| (a) 한 번의 `TimerFcn`에서 쓰기로 막히는 시간 0.2초 이하 | 만족. 가장 긴 것이 23.3 ms(E의 끊긴 뒤의 쓰기. E의 첫 번은 23.2 ms) | 위 표 |
| (b) 바이트가 빠지거나 겹치지 않음 | 만족. 다섯 경우 모두 한 줄기 | 위 표 |
| (c) 보낸 양이 10초 동안 늘지 않으면 연결을 닫음 | **만들 수 없다.** 보낸 양을 공개 API로 알 수 없고, 보드가 세는 양(`write` 성공)은 받는 쪽이 멈춰도 늘어난다 | 위 표, `NumBytesWritten`, 내부 `DataToSend`(E에서 0) |

설계의 두 갈래(짧은 `Timeout` 뒤 같은 블록을 다시 보냄, 작게 나눠 씀)는 `write`가 시간 초과로 실패하는 경우를 전제로 한다. `tcpserver`의 `write`는 시간 초과로 실패하지 않으므로 어느 쪽도 해당하지 않는다. 출력 버퍼의 값을 보고 쓸지 정하는 방법도 쓸 값이 없다. 그래서 `WriteTimeoutSeconds`를 정하지 않았다.

(a)와 (b)는 함께 만족하므로 보조 작업이 받은 "멈춤" 조건에는 해당하지 않는다. 그러나 (c)를 만들 수 없고, 같은 이유로 설계의 밀림 표시(FR-12 "표시기 일시 정지", FR-22 "SG 화면에 밀림 표시")와 "밀린 양은 메모리를 쓰지 않는다"(3.1)도 성립하지 않는다. 표시기가 멈춘 동안 보낼 데이터가 MATLAB 메모리에 쌓인다(1 MS/s 한 채널이면 초당 약 4 MB, 2 MS/s 두 채널이면 초당 약 16 MB, 계산값). 설계를 바꿔야 하므로 설계 3.1 "확인할 것"에 따라 멈췄다.

## 확인 P2: 접속 결함의 원인

### 보드로 한 시험 (설계의 방법)

- 보드: `p2_board`가 `VirtualBoard`를 `timer`(50 ms, `fixedRate`, `BusyMode` drop)로 돌린다. 신호원은 CW 톤. 저장소 판(포트 5110)과 `flush`를 부르지 않는 판(5111).
- 클라이언트: `p2_client.py`가 표시기처럼 접속 → CONFIG(1 MS/s, RX1, 블록 4096) → ACK → START → ACK → DATA 0.3초 → STOP → ACK(STOP) → 닫기를 한 뒤, **닫자마자** 다시 접속한다. 21번 중 첫 번(보드가 떴는지 본 접속을 1초 전에 닫아, 바로 앞에 끊긴 연결이 없음)은 준비 실행으로 뺐다. 접속 제한 2초, ACK 대기 5초는 표시기와 같다.

| 판 | 접속에 걸린 시간 (n = 20) | 닫은 때부터 ACK(CONFIG)까지 (n = 20) | 1초 안에 ACK(CONFIG) | 그 밖 |
| --- | --- | --- | --- | --- |
| 저장소 판 | 중앙값 0.522 s, 95번째 0.528 s (0.501–0.529 s) | 중앙값 0.555 s, 95번째 0.559 s (0.550–0.560 s) | 20 / 20 | ACK(START), DATA, ACK(STOP) 모두 20번. 접속 오류 0 |
| `flush`를 뺀 판 | 중앙값 0.519 s, 95번째 0.526 s (0.500–0.532 s) | 중앙값 0.556 s, 95번째 0.559 s (0.508–0.560 s) | 20 / 20 | 같음 |

두 판 모두 첫 CONFIG를 놓친 적이 없었다. 대신 다시 접속이 매번 약 0.5초 걸렸다. 보드 기록(`board-repo.log`, `board-noflush.log`)과 클라이언트 시각을 맞춰 보면, 보드는 클라이언트가 닫은 뒤 0.037–0.050초에 "클라이언트가 연결을 끊음"을(타이머 주기 0.05초 안), 0.505–0.555초에 "접속"을 적었다.

### `tcpserver`만 띄운 시험

보드 코드를 빼고 `tcpserver`만 띄웠다(`p2_bare.m`). 클라이언트(`p2_bare_client.py`)는 접속 → 0.1초 → 닫기 → d ms 기다림 → 다시 접속을 d마다 5번 했다(d = 0, 2, 5, 10, 20, 30, 50, 75, 100, 150, 200, 300, 400). MATLAB은 "쉼"(`pause(0.01)` 되풀이)과 "바쁨"(1초 동안 계산만 하고 0.01초 쉼, 그동안 사건을 처리하지 않음) 두 가지로 했다.

| MATLAB | d ≤ 75 ms | d = 100 ms | d ≥ 150 ms |
| --- | --- | --- | --- |
| 쉼 | 40번 모두 0.501–0.530 s | 5번 중 1번 0.511 s, 4번 0.026 s 안 | 20번 모두 0.026 s 안 |
| 바쁨 | 40번 모두 0.501–0.532 s | 5번 중 1번 0.514 s, 4번 0.022 s 안 | 20번 모두 0.024 s 안 |

- 끊김 사건(`ConnectionChangedFcn`, `Connected` = 0)은 MATLAB이 쉴 때 클라이언트가 닫은 뒤 1–4 ms에 처리됐다(65번, `bare-idle.log`. 바쁠 때는 0.031–0.997 s). 그런데도 다시 접속을 받기까지 75–100 ms가 걸렸다.
- MATLAB 스레드가 바빠도 같은 결과였다. 그러니 이 지연은 MATLAB이 사건을 처리하는 것과 관계없이 `tcpserver` 안(장치 플러그인)에서 생긴다. 보드 코드로는 고칠 수 없다.
- 0.5초는 첫 접속 시도가 받아들여지지 않아 Windows 클라이언트가 다시 시도한 시간으로 본다(패킷은 보지 않음, 추정). 젯슨(Linux)에서 본 1.02–1.07초 지연(`viewer-core` "발견한 것" 1)은, 이 동안 온 접속 요청에 PC가 응답하지 않아 Linux가 1초 뒤 다시 보낸 것으로 본다(`viewer-core` "발견한 것" 2와 같은 이유, 추정).
- 접속을 받을 수 있을 때도 이 PC의 Python 클라이언트는 접속에 최대 26 ms가 걸렸다(1 ms 안에 붙은 것도 있음. .NET 서버에서도 같음). 원인은 보지 않았다.

### 버퍼와 사건의 순서

`p2_race.m`과 `p2_race_client.py`로 신호 파일을 주고받으며 순서를 맞췄다(`race.log`, `race-client.log`).

| 단계 | 관찰 |
| --- | --- |
| A가 10바이트를 보내고 닫음(MATLAB은 읽지 않음). 0.3초 뒤 | `Connected` 0, `NumBytesAvailable` 10. 앞 연결의 바이트가 남아 있다 |
| B가 접속해 5바이트를 보냄. 0.3초 뒤 읽음 | 15바이트 `AAAAAAAAAABBBBB`. **앞 연결의 바이트가 새 연결의 입력 앞에 붙는다** |
| MATLAB이 1초 동안 바쁨. 그동안 B가 `bbb`를 보내고 닫고, 0.15초 뒤 C가 접속해 5바이트를 보냄 | 바쁜 1초 직후(사건 처리 전): `Connected` 1, `ClientPort`는 B의 포트, `NumBytesAvailable` 8. `drawnow` 뒤에 끊김 사건과 접속 사건이 차례로 처리되고 `ClientPort`가 C의 포트로 바뀜. 읽으면 `bbbCCCCC` |

- `NumBytesAvailable`은 바로 바뀌지만 `Connected`와 `ClientPort`는 MATLAB이 사건을 처리해야 바뀐다.
- MATLAB이 바쁜 동안 끊김과 새 접속이 겹치면, 앞 연결의 마지막 바이트와 새 연결의 첫 바이트가 한 버퍼에 경계 없이 이어진다. 사건을 처리하는 시점에는 이미 둘이 섞여 있어 사건 순서로는 나눌 수 없다.

### 판단

| 추정 원인 | 결과 |
| --- | --- |
| (2) `tcpserver`가 앞 연결을 정리하는 동안 새 접속에 응답하지 않음 | **맞다.** 클라이언트가 닫은 뒤 약 75–100 ms 동안 새 접속을 받지 않는다. MATLAB의 바쁨과 관계없는 `tcpserver` 안의 동작이라 보드 코드로 고칠 수 없다 |
| (1) 끊김을 처리할 때 `flush`가 새 연결의 CONFIG를 지움 | **일어날 수 있는 구조다(재현은 못 함).** 위 순서처럼 새 연결의 바이트가 들어온 뒤에도 `Connected`가 아직 0이면 `toIdle()`의 `flush`가 그 바이트를 지운다. PC 안의 40번에서는 다시 접속이 항상 0.5초 뒤라 보드가 끊김을 먼저 처리해 재현되지 않았다 |
| 설계의 고치는 방법("`flush`를 빼고 사건 순서로 구분") | 그대로는 안 된다. `flush`를 빼면 앞 연결이 읽히지 않은 바이트를 남긴 경우 그 바이트가 새 연결의 첫 명령 앞에 붙고, 사건 순서로는 두 연결의 바이트를 나눌 수 없다 |
| 설계의 단위 시험 기준("매번 1초 안에 ACK(CONFIG)") | PC에서는 이 결함이 약 0.5초로 나타나 1초 기준으로는 결함이 남았는지 가려지지 않는다(저장소 판도 20 / 20 통과) |

## 대안 확인: .NET 소켓 (결정용)

`tcpserver` 없이 MATLAB의 .NET 인터페이스로 `System.Net.Sockets.Socket`을 직접 쓰면 위 문제가 없어지는지 확인했다(`p1_net.m`, `Pending.m`). 접속을 받는 소켓은 대기열 4로 늘 열어 두고, 연결된 소켓은 비차단으로 썼다. 4 MB 블록은 `NET.convertArray`로 .NET 바이트 배열로 바꿨다. 저장소 코드가 아니고 질문의 근거로만 쓴다.

| 경우 | 조건 | 결과 |
| --- | --- | --- |
| N1 비차단 쓰기 | 받는 쪽이 읽지 않는 동안 50 ms마다 한 번씩 "지금 받아 주는 만큼" 보냄(4 MB 블록 10개), 20번. 읽기 시작한 뒤 블록 3개 더 | 첫 번에 8,388,608 B를 받아 주고 그 뒤 19번은 0. 한 번에 걸린 시간은 첫 번 8.8 ms, 나머지 19번 0.3–1.7 ms. 읽기 시작한 뒤 네 번(약 0.2초, 한 번에 최대 12 MB, 걸린 시간 3.4–7.2 ms)에 남은 32 MB와 더한 블록 3개를 다 보냄. 받은 쪽 54,525,952 B 한 줄기 |
| N2 처리량 | 받는 쪽이 계속 읽음. 4 MB 블록 100개 | MATLAB이 419,430,400 B를 0.49초에 넘김(856 MB/s). 받은 쪽은 0.70초에 다 받았고 한 줄기. 4 MB를 .NET 배열로 바꾸는 시간: 첫 번을 뺀 99번 중앙값 3.6 ms, 95번째 5.9 ms |
| N3 바로 다시 접속 | P2의 `p2_bare_client.py`를 그대로 씀. MATLAB은 50 ms마다 접속을 받고 끊김을 정리 | 65번 모두 0.026초 안(중앙값 0.017 s, 95번째 0.026 s). d = 0 ms에서도 바로 붙음 |

- 비차단 쓰기는 운영체제가 받아 준 양을 돌려주므로 넘긴 양을 정확히 셀 수 있다. 받는 쪽이 멈추면 받아 주는 양이 0이 되어, 밀림 계산과 무응답 닫기에 쓸 수 있다.
- PC 안에서 받는 쪽이 멈췄을 때 운영체제가 받아 준 양은 8 MB였다. USB 연결(젯슨)에서의 양은 관측 못 함. 1 MS/s 한 채널(초당 약 4 MB)에서 8 MB면 약 2초 분량이라, 밀림 표시가 그만큼 늦게 시작할 수 있다(계산값). 블록을 작게 나눠 넘기면 줄일 수 있는지는 확인하지 않았다.

## 기존 단위 시험 (기준선)

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| `runtests('tests')` | PC, MATLAB R2026b, 커밋 `f7a7eb5`의 파일 그대로, `pc-run-app03`(18:42:08–18:42:36, `baseline.log`, 해시 `sources.sha256`) | 95개 통과 | 95개 통과, 0개 실패, 0개 미완료 | 통과 | 다른 작업이 만든 `tests/make_viewer_vectors.m`(커밋 안 됨)이 이때 있었지만 시험으로 잡히지 않았다(개수가 기존과 같음) |

## 1차 구현: Q1과 관계없는 부분

주 세션의 지시(2026-12-04, Q1의 답을 기다리는 동안)로 한 범위다.

- `SgApp`은 가상 보드를 지금의 공개 약속(생성 인수, `step()`, `State`, `Config`, `Stats`, `close`)과 새 `NoteFcn`으로만 쓴다. Q1의 답에 따라 보드의 송수신을 바꿔도 화면 코드는 그대로 남게 하려는 것이다.
- 밀림 표시는 글자 함수(`sgapp.lagIndicator`: 0.2초 문턱, 0.1초 아래 1초 유지 뒤 지움)까지만 만들었다. 화면에는 밀림 줄이 없고, 무응답 표시도 없다. 보드 쪽 값(`lagSeconds`, `lastProgress`)은 Q1의 답 뒤에 잇는다.
- `VirtualBoard.m`은 `NoteFcn`만 더했다(속성, 값 검사, `note()`에서 부름). 송수신, `WriteTimeoutSeconds`, 끊김 처리(`flush`)와 기존 `tVirtualBoard` 시험은 그대로다.

### 바꾼 파일

경로는 `sw/host/matlab-sg/` 아래. 해시는 SHA-256 앞 12자리이고 최종 실행(`pc-run-app07`)의 `sources.sha256`과 같다.

| 파일 | 새로/고침 | 내용 | SHA-256 앞 12자리 |
| --- | --- | --- | --- |
| `SgApp.m` | 새로 | SG 화면: 설정 칸과 값 적용·되돌리기, `Changed` 듣기, RF 버튼, 신호 종류별 흐리게, 수신 설정(읽기 전용), 연결 상태와 상태 칸, 주소·포트와 [다시 열기], 알림 20줄, `timer`(50 ms)와 오류 처리(같은 오류 10번에 멈춤), 닫기 | `fcf4648782fa` |
| `+sgapp/statusText.m` | 새로 | 연결 상태 글자 | `9f56e3a20489` |
| `+sgapp/rfText.m` | 새로 | RF 출력 글자 | `a6f7c3d87689` |
| `+sgapp/warningText.m` | 새로 | 수신 대역 밖, 심볼률 불일치 글자 | `aef79a9a4ec9` |
| `+sgapp/clipIndicator.m` | 새로 | 클리핑 1초 유지 판단 | `bd6d1b8502af` |
| `+sgapp/lagIndicator.m` | 새로 | 밀림 표시 판단(화면에는 아직 쓰지 않음) | `3280e1b15e75` |
| `+sgapp/windowRate.m`, `rateText.m`, `formatCount.m` | 새로 | 전송 속도(최근 1초, 10초 평균)와 숫자 글자 | `2bdb3cb2fb16`, `25a98e6ba1e9`, `231ffb3e4d21` |
| `+sgapp/configText.m` | 새로 | 수신 설정 6칸의 글자 | `dd856b9d93c3` |
| `+sgapp/addNote.m` | 새로 | 알림 줄(시각, 여러 줄은 한 줄로, 20줄) | `f078464d0dba` |
| `+sgapp/mhzToHz.m`, `hzToMhzText.m` | 새로 | RF 주파수 칸의 MHz 글자와 Hz | `12a788af9fa4`, `fcee1152b225` |
| `+sgapp/enabledFields.m` | 새로 | 신호 종류마다 쓰는 칸 | `fb58ea0621ab` |
| `VirtualBoard.m` | 고침 | `NoteFcn` 속성(함수 핸들이나 []만 받음, 아니면 `VirtualBoard:noteFcn`)과 `note()`에서 부르기. 받는 쪽이 오류를 내면 명령 창(stderr)에 "NoteFcn 오류"로 알리고 처리를 이어 간다 | `447e0c174896`(앞 판 `9dcf29d1d840`) |
| `tests/tSgAppText.m` | 새로 | 글자 함수 시험 21개 | `19bf83b9bd81` |
| `tests/tSgApp.m` | 새로 | 화면 시험 26개(`matlab.uitest`) | `2192b829af90` |
| `tests/tVirtualBoard.m` | 고침 | `notesGoToNoteFcn` 1개와 그 보조(속성 `Notes`, `keepNote`, `assign`)만 더함 | `b22bf51ee0cb` |
| `tests/helpers/FailingSignalSource.m` | 새로 | 시험용 신호원(`FailCount`번 `step()`이 오류) | `f3da39a4b079` |
| `README.md` | 고침 | SG 화면 실행과 동작, 파일 표, 시험 개수(143), 사실과 다른 두 문장(툴박스, 5초 쓰기 막힘)을 짧게 고침 | `982310b0b75e` |

### 화면 시험을 `matlab -batch`에서 돌리는 방법

`pc-run-app04`의 탐침(`tUiProbe.m`, `tUiProbe2.m`, `tUiProbe3.m`, 저장소 코드 아님)으로 확인했다.

- `matlab.uitest`는 `matlab -batch`에서 그대로 돈다. 창이 실제로 화면에 뜬다(`probe.log`).
- 숨긴 창(`Visible` off)에서는 조작이 `MATLAB:uiautomation:Driver:VisibleHierarchy` 오류로 실패한다. 그래서 `tSgApp`은 창을 보이게 띄운다.
- 숫자 칸에 `type`으로 숫자를 넣으면 유효 숫자가 줄어든다(69.999999 → 70, 915.0000005 → 915, 6000.000001 → 6000). −90.1, 0.354, 1000001, −10.04는 그대로 들어갔다(`probe2.log`). 숫자 칸에 글자로 넣으면 `MATLAB:invalidType` 오류다(`probe3.log`). 글자 칸은 "915.0000005"가 그대로 들어갔다.
- 그래서 RF 주파수 칸은 글자 칸으로 만들고, 넣은 MHz 글자를 십진 글자 그대로 Hz로 바꾼다(`sgapp.mhzToHz`). 아래 "계획과 달라진 것".

### 단위 시험 결과

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| `runtests('tests')` 최종 | PC, MATLAB R2026b Update 1, 합성 입력. `pc-run-app07`(19:49:03–19:51:18, 명령 `command.txt`, 기록 `test.log`, 해시 `sources.sha256`, 종료 코드 0) | 모두 통과 | 143개 통과, 0개 실패, 0개 미완료. 클래스별 `tCwToneSource` 7, `tSdrpPacket` 11, `tSgApp` 26, `tSgAppText` 21, `tSgSettings` 18, `tSignalSource` 41, `tVirtualBoard` 19 | 통과 | `tests/make_viewer_vectors.m`(다른 작업의 파일)은 시험으로 잡히지 않았다. 기록의 "NoteFcn 오류: 시험용으로 일부러 낸 오류" 한 줄은 `notesGoToNoteFcn`이 일부러 낸 것이다 |
| `runtests('tests')` 1회째 | 같은 PC. `pc-run-app05`(19:32:57–19:35:12, 종료 코드 0). 보조 클래스가 `tests/`에 있을 때 | 모두 통과 | 143개 통과. `tests/FailingSignalSource.m`을 시험인지 읽으려다 경고를 내고 뺐다 | 통과(경고) | 보조 클래스를 `tests/helpers/`로 옮기고 최종 실행을 다시 했다 |

시험에 걸린 시간은 합격 판정에 쓰지 않았다. 참고로 최종 실행에서 `table(r)`의 `Duration` 합은 `tSgApp` 112.2 s, 나머지 클래스 10.8 s였다(첫 실행을 빼지 않은 값).

### 설계 3.3 "단위 시험" 표와의 대응

| 3.3의 항목 | 1차에서 한 시험 | 남은 것 |
| --- | --- | --- |
| 칸 입력 (FR-10) | 12칸 모두. 숫자 칸 7개는 경계값 2개와 바로 바깥 값 2개(`numberFieldLimits`, 7가지). RF 주파수는 70, 6000 MHz를 받고 69.999999, 6000.000001, 915.0000005, "915,1"은 되돌림(`rfFrequencyField`). 목록 2개와 버튼 2개(`choicesAndSwitches`). 되돌릴 때 알림 칸에 항목·범위·넣은 값을 빨간 글자로 보이고, 다음에 받아들인 값에서 지우는지도 봄. 반올림한 값을 칸에 다시 씀(`acceptedValuesAreWrittenBackRounded`) | 없음 |
| 원격 변경 반영 | `app.Settings`를 명령 창처럼 바꾸면 칸이 따라옴(`remoteChangesShowOnScreen`) | 없음 |
| 흐리게 | 신호 종류 5가지마다 12칸의 `Enable`(`unusedFieldsAreDimmed`), 글자 함수(`dimmedFields`) | 없음 |
| RF 켜기/끄기 (FR-11) | 버튼이 `RfOn`을 바꾸고 글자·색이 바뀜(`choicesAndSwitches`), 전송 중 "켜짐(출력 0: …)" 글자(`statusFollowsConnection`) | 1차 나머지에서 함: DATA가 0으로 바뀌었다가 돌아옴(`rfSwitchZeroesDataAndKeepsCounting`) |
| 상태 글자 (FR-12) | 연결 상태 4가지, "포트 열기 실패", "멈춤: 오류", 경고 3가지(대역 밖, 심볼률 불일치, 클리핑)와 START 전의 "수신 설정 없음", 수신 설정 6칸(`statusWithoutConnection`, `statusFollowsConnection`, `connectionStates`, `warnings*`, `receiverConfig`). 밀림 문턱 0.19 s 없음, 0.21 s 있음, 0.09 s가 1초 이어지면 지움(`lag*`). 클리핑 0.99초 유지, 1.01초 지움(`clippingHoldsOneSecond`) | 1차 나머지에서 함: 보드의 밀림이 화면에 나타났다가 지워짐(`lagLineAppearsAndClears`), 접속한 쪽과 밀림 칸(`statusFollowsConnection`, `statusWithoutConnection`) |
| 주소·포트 (FR-23, Q2) | 연결 중 잠금과 `SgApp:busy`, 대기 중 새 포트로 다시 열기, 사용 중인 포트와 192.0.2.1에서 이전 주소로 돌아감, 처음 열기 실패에도 창이 뜨고 "포트 열기 실패"(`statusFollowsConnection`, `reopen*`, `firstOpenFailureStillShowsWindow`) | 없음 |
| 무응답 닫기 (FR-24 (4)) | 없음 | 1차 나머지에서 함(`tVirtualBoard/idleCloseAfterTenSeconds`, `tSgApp/idleClientIsClosedAfterTenSeconds`) |
| 밀림 뒤 무손실 (FR-22 바탕) | 없음 | 1차 나머지에서 함(`tVirtualBoard/noLossAfterLag`, `tSgApp/lagLineAppearsAndClears`). 보낸 샘플 수가 넘긴 양인지도 봄(`tVirtualBoard/sentSamplesAreWhatTheSystemTook`) |
| 바로 다시 접속 (Q4) | 없음 | 1차 나머지에서 함(`tVirtualBoard/reconnectRightAway`). 연결 시험 2개를 더함(`secondClientWaitsUntilFirstLeaves`, `boardClosesSocketWhenClientLeaves`) |
| 오류가 나도 계속 | 시험용 신호원(`FailingSignalSource`)이 3번 오류를 낸 뒤 timer가 계속 돌아 샘플을 만듦. 같은 오류 10번에 "멈춤: 오류", 알림 10줄, 그 뒤 더 쌓이지 않고 창은 남음(`timerContinuesAfterErrors`, `sameErrorTenTimesHaltsTimer`) | 없음 |
| (설계 표에 없음) 알림, 닫기, `NoteFcn` | 알림 20줄(새 것이 위), 창을 닫거나 `close()`하면 timer가 없어지고 포트가 빔, 닫은 뒤 `SgApp:closed`, `NoteFcn`이 알림을 받고 받는 쪽 오류에도 명령 처리가 이어짐(`notesKeepNewestTwenty`, `closing*`, `closeMethod*`, `tVirtualBoard/notesGoToNoteFcn`) | 없음 |

### 일부러 틀리게 고친 사본

`pc-run-app06`(19:39:58–19:48:31). `mutate.py`(`5576eb567678`)가 `sw/host/matlab-sg`를 사본으로 옮겨 한 곳만 고치고, 관련 시험만 골라 돌렸다(사본마다 `matlab -batch` 한 번, 기록은 사본 폴더의 `test.log`, 요약은 `summary.tsv`). 저장소 파일은 바꾸지 않았다. 대조 사본(고치지 않음)의 파일 해시는 최종 실행과 같았다(`control-sources.sha256`). 첫 시도는 만든 MATLAB 명령의 큰따옴표가 Windows 명령 줄에서 빠져 모든 사본이 명령 오류로 끝났다(시험 결과 없음. 그 기록은 지우고 고쳐서 다시 돌렸다).

| 사본 | 고친 것 | 돌린 시험 | 결과 | 실패한 시험 |
| --- | --- | --- | --- | --- |
| `m00-control` | 고치지 않음(대조) | `tSgApp` 26개, `tSgAppText` 13개, `notesGoToNoteFcn` | 40개 모두 통과 | 없음 |
| `m01-no-revert` | 입력을 거절할 때 칸을 되돌리지 않음 | 숫자 칸 7가지, `rfFrequencyField` | 8개 모두 실패 | 8개 모두 |
| `m02-lag-threshold` | 밀림 문턱 0.2 → 0.25 s | `lag*` 3개 | 1개 실패 | `lagThreshold` |
| `m03-lag-clear` | 밀림을 지우는 시간 1 → 0.5 s | `lag*` 3개 | 1개 실패 | `lagClearsAfterOneSecondBelow` |
| `m04-clip-hold` | 클리핑 유지 1 → 0.5 s | `clippingHoldsOneSecond` | 실패 | 같음 |
| `m05-dimming` | 잡음만일 때 잡음 더하기를 흐리게 하지 않음 | `dimmedFields` 5, `unusedFieldsAreDimmed` 5 | 2개 실패 | 두 시험의 `noise` |
| `m06-mhz-naive` | MHz 칸을 `str2double(글자) * 1e6`으로 읽음 | `megahertz*` 3개, `rfFrequencyField` | 3개 실패 | `rfFrequencyField`, `megahertzField`, `megahertzRoundTrip` |
| `m07-error-limit` | 같은 오류 10 → 11번에 멈춤 | 오류 시험 2개 | 1개 실패 | `sameErrorTenTimesHaltsTimer` |
| `m08-notefcn` | `note()`가 `NoteFcn`을 부르지 않음 | `notesGoToNoteFcn`, `statusFollowsConnection` | 2개 실패 | 둘 다 |
| `m09-no-listener` | `Changed`를 듣지 않음 | `remoteChangesShowOnScreen` | 실패 | 같음 |
| `m10-no-busy` | 연결 중 `reopen`을 막지 않음 | `statusFollowsConnection` | 실패(`SgApp:busy`가 나지 않았고, 서버를 다시 열어 연결이 끊겨 미완료) | 같음 |
| `m11-no-lock` | 연결 중에도 주소·포트 칸을 잠그지 않음 | `statusFollowsConnection` | 실패 | 같음 |
| `m12-config-early` | START 전(연결됨)에도 수신 설정을 보임 | `statusFollowsConnection` | 실패 | 같음 |
| `m13-no-fallback` | 다시 열기에 실패하면 이전 주소로 돌아가지 않음 | `reopenFailureGoesBackToPreviousAddress` | 실패(검증 실패 뒤 다음 단계가 멈춰 미완료) | 같음 |
| `m14-notes-order` | 알림 칸을 오래된 것부터 보임 | `notesKeepNewestTwenty` | 실패 | 같음 |
| `m15-no-writeback` | 받아들인 값을 칸에 다시 쓰지 않음(값이 같아 `Changed`가 없을 때) | `acceptedValuesAreWrittenBackRounded` | 실패 | 같음 |
| `m16-timer-left` | 닫을 때 timer를 지우지 않음 | 닫기 시험 2개 | 2개 실패 | 둘 다 |
| `m17-state-text` | `ready`를 "연결됨(설정 전)"으로 보임 | `connectionStates`, `statusFollowsConnection` | 2개 실패 | 둘 다 |

17가지 모두 관련 시험이 실패했다. 송수신 부분의 사본은 아래 "1차 나머지"(`pc-run-app12`)에 있다.

## 1차 나머지: 연결과 송수신 (Q1 = A)

Q1의 답(A) 뒤 주 세션의 지시(2026-12-04)로 한 범위다. 설계(개정)대로 `VirtualBoard`의 연결과 송수신을 MATLAB의 .NET 인터페이스(`System.Net.Sockets.Socket`)로 다시 썼다. 생성 인수, `step()`, `State`, 기존 `Stats` 필드, ICD 바이트는 그대로다(기존 `tVirtualBoard` 시험 19개가 고치지 않고 통과).

### 연결과 쓰기의 동작

- 접속을 받는 소켓: 열어 둔 동안 늘 듣는다(`Bind`, `Listen(4)`). 연결마다 따로 소켓을 쓴다(`Accept`). 연결이 있는 동안에는 `Accept`하지 않으므로 다른 접속은 운영체제의 대기열에서 기다린다(TCP 접속은 이뤄지지만 응답 없음). 앞 연결이 끝나면 다음 `step()`에서 받는다.
- 끊김: 상대가 닫으면(읽을 수 있다고 나오는데 받을 바이트가 0) 그 소켓을 닫고 대기로 돌아간다(`flush` 없음). 읽지 않은 입력과 넘기지 못한 것도 그 소켓과 함께 버려져 다음 연결에 섞이지 않는다. 보드가 닫을 때(무응답, 명령 형식 오류, 쓰기 오류, `close()`)는 RST로 닫는다(`LingerState` 0). 접속을 받는 소켓은 그대로 둔다.
- 쓰기: 비차단(`Blocking` false). 한 번의 `Send`에 64 KB(`SendChunkBytes`)까지 넘기고, 운영체제가 받지 않으면(`WSAEWOULDBLOCK`, 10035) 거기서 멈춰 나머지를 보관한다(`Stats.pendingBytes`). 다음 `step()`에서 보관한 것을 먼저 넘긴다. 보관한 것이 있는 동안에는 새 블록을 만들지 않는다. ACK도 같은 줄에 선다(앞에 만든 DATA 뒤).
- 보낸 양: `bytesSent`, `dataMessages`, `streamSamples`는 운영체제에 넘긴 양이다. DATA는 메시지 하나를 다 넘겼을 때 센다.
- 밀림: `step()`마다 블록을 만들기 전에 (보냈어야 할 샘플 수 − `streamSamples`) / fs를 `Stats.lagSeconds`에 둔다. 가장 큰 값은 기존의 `maxLagSeconds`.
- 무응답: 전송 중 `toc − Stats.lastProgress`가 `IdleCloseSeconds`(10) 이상이면 연결을 닫는다. 알림 "무응답 10초: 연결을 닫음", `lastError` "무응답 10초", `closedByBoard` + 1. `lastProgress`는 DATA 메시지 하나를 다 넘긴 마지막 시각이고, START 때 그 시각으로 둔다.
- 송신 버퍼: START 때 `SendBufferSize`를 `SendBufferSeconds`(기본 0.25) × 초당 바이트(DATA 머리 포함)로 둔다(4096 B 이상). NaN이면 운영체제 기본값(보고 131,072 B, 아래 F).
- 명령 읽기: 같은 소켓에서 받은 만큼(`Available`) 읽어 버퍼에 붙이고, 완전한 명령만 처리한다. 나눠 온 명령과 한꺼번에 온 여러 명령의 처리는 앞 판과 같다.
- `SgApp`: 상태 칸에 "밀림" 줄(`sgapp.lagIndicator`에 0.25초마다 `Stats.lagSeconds`를 넣음, 문턱 0.2초, 0.1초 아래 1초 유지 뒤 지움, 주황 글자. 옆에 "가장 크게 밀린 값 n.n s"는 `Stats.maxLagSeconds`)과 연결 칸에 "접속한 쪽"(`Board.Peer`). `statusSnapshot`에 `Peer`, `Lag`, `LagSeconds`, `LagMaxText`를 더했다. 전송 중이 아니면 밀림 칸은 "-". 시험과 측정용으로 `TickDurations`(`TimerFcn` 한 번의 시간, 최근 2000번)를 더했다.

### 확인: 연결의 세부 (`pc-run-app08`, 저장소 코드 아님)

| 확인 | 방법 | 결과 |
| --- | --- | --- |
| 두 번째 접속 | `probe_conn.m`(MATLAB, 50 ms마다 처리, 받은 글자에 "ECHO:"를 붙여 돌려줌)과 `second_conn.py`: c1 접속·명령 → c2 접속 시도(시간 제한 2초)·명령 → c1 두 번째 명령 뒤 닫기 → c3 접속. `tcpserver` 판(포트 5150)과 .NET 판(대기열 4, 연결 중에는 받지 않음, 5151) | `tcpserver`: c2의 접속이 2.01초 뒤 시간 초과(응답 없음). c1이 끝난 뒤 c3은 0.022초에 붙음. .NET: c2의 TCP 접속은 0.011초에 이뤄졌지만 c1이 있는 동안(1.5초) 응답이 없었고, c1이 닫힌 뒤 0.003초(MATLAB 기록)에 c2를 받아 c2가 보낸 명령에 답함. c3은 0.020초에 붙음 |
| C 읽지 않는 `tcpclient` | 같은 MATLAB의 .NET 소켓이 보내고 `tcpclient`(기본 제품, `toolbox/matlab/networklib`)는 읽지 않음 | 3.04초 동안 98,566,144 B를 받아 `NumBytesAvailable`에 쌓았다. 받는 쪽이 멈추지 않으므로 "표시기가 받지 못함"을 흉내 낼 수 없다 |
| D 포트 겹침 | .NET 기본 바인드, `ExclusiveAddressUse`, `tcpserver`를 같은 포트에 차례로 | 어느 짝이든 둘째가 실패("각 소켓 주소…는 하나만 사용할 수 있습니다"). `tcpserver`를 지운 뒤에는 .NET 바인드가 성공 |
| E 보드가 먼저 닫은 뒤 다시 바인드 | 보드 쪽이 먼저 닫음(보통, RST) × 바인드 설정 2가지, 그 뒤 같은 포트에 다시 바인드 | 보통 닫기는 TIME_WAIT이 남았지만 네 경우 모두 다시 바인드 성공 |
| F 운영체제가 받아 주는 양 | 받는 쪽(.NET, 기본 설정, 수신 버퍼 65,536 B)이 읽지 않을 때 비차단 `Send`를 되풀이. 송신 버퍼 기본·64 KB·256 KB·1 MB·4 MB × 한 번에 넘기는 양 64 KB·800 KB·8 MB | 64 KB씩 넘기면 송신 버퍼 + 약 200 KB에서 멈췄다(기본 327,680, 64 KB 327,680, 256 KB 458,752, 1 MB 1,245,184, 4 MB 4,390,912 B). 800 KB나 8 MB씩 넘기면 송신 버퍼와 관계없이 두 번을 통째로 받아 두었다(1.6 MB, 16 MB. 4 MB 버퍼에서 800 KB는 6번 4.8 MB). 0.1초 뒤와 2초 뒤의 양이 같았다. 한 번의 `Send`는 최대 12.2 ms. 받은 쪽 바이트 일치 |

### 송신 버퍼 크기 (`pc-run-app10`)

설계 3.2 "쓰기가 막히는 시간"에 따라 기본값과 몇 가지 크기에서 받아 주는 양과 처리량을 쟀다. PC 안(127.0.0.1), 합성 입력(위 "입력의 종류"). `sweep.m`이 경우마다 `SgApp`(창 숨김)을 띄우고, 보드의 `Stats`를 0.02초마다, `statusSnapshot`의 밀림 글자를 0.25초마다, `TickDurations`를 끝에 기록했다. `reader.py`가 표시기처럼 접속해 받은 양을 0.1초마다 기록하고 `seq`와 `first_sample`이 이어지는지 셌다. `analyze.py`가 정리했다(`summary.tsv`). 송신 버퍼는 기본(운영체제), 256 KB, 1 MB, 4 MB(바이트로 고정), 0.25초 분량(샘플률·채널 수에 비례) 다섯 가지. 패킷 4096 샘플.

처리량(T: 2 MS/s 두 채널, 초당 16,015,625 B. 32초 동안 계속 읽음)

| 송신 버퍼 | `SendBufferSize`(B) | 10초 평균의 오차(1–11, 11–21, 21–31초) | 밀림(1초 뒤부터) 95번째 / 최대 | 가장 크게 밀린 값(시작 포함) | `TimerFcn`(첫 번을 뺀 횟수, 중앙값, 95번째, 최대) | `seq`·`first_sample` 오류 |
| --- | --- | --- | --- | --- | --- | --- |
| 기본 | 운영체제 기본(보고 131,072) | +0.012, +0.068, +0.168 % | 0.053 / 0.060 s | 0.239 s(시작 직후) | 631번, 7.50, 10.45, 194.43 ms | 0, 0 |
| 256 KB | 262,144 | +0.157, −0.232, +0.160 % | 0.053 / 0.054 s | 0.181 s | 633번, 7.44, 10.22, 65.02 ms | 0, 0 |
| 1 MB | 1,048,575 | −0.040, +0.209, −0.249 % | 0.053 / 0.054 s | 0.055 s | 637번, 7.13, 9.65, 16.31 ms | 0, 0 |
| 4 MB | 4,194,300 | −0.051, +0.206, −0.170 % | 0.053 / 0.061 s | 0.139 s | 633번, 7.31, 10.00, 70.04 ms | 0, 0 |
| 0.25초 분량 | 4,003,906 | −0.149, +0.195, −0.276 % | 0.053 / 0.057 s | 0.057 s | 635번, 7.14, 9.41, 11.79 ms | 0, 0 |

- 다섯 가지 모두 NFR-04(10초 평균 ± 1 %) 안이었고, 밀림 줄은 한 번도 나타나지 않았다. 오차는 받는 쪽 기록(0.1초 간격)을 직선으로 이어 10초 구간의 양을 구한 값이다.
- 기본 송신 버퍼의 `TimerFcn` 최대 194 ms와 가장 크게 밀린 값 0.239 s는 이 회차의 첫 경우가 시작한 직후(2–4번째, 194, 93, 95 ms)였다. MATLAB이 처음 도는 코드를 준비하는 시간으로 본다(추정). 256 KB의 최대 65 ms도 시작 직후(1번째)였다. 256 KB의 0.181 s는 시작 0.77초 뒤였다.
- 1 MB에서 `SendBufferSize`가 1 B 적은 것은 바이트를 초로 바꿔 넣었다가 되돌린 반올림이다.

5초 멈춤(받는 쪽이 3초 읽고, 5초 읽지 않고, 10초 다시 읽음). 시간은 멈춘 때(또는 다시 읽은 때)부터. "넘긴 양"은 멈춘 동안 보드가 운영체제에 더 넘긴 바이트(괄호는 초 분량)

| 경우 | 송신 버퍼 | 멈춘 동안 넘긴 양 | 밀림 0.2초 넘음(보드) | 화면에 "밀림" | 멈춤 끝의 밀림 | 보관 최대 | 다시 읽고 따라잡음(0.1초 아래) | 따라잡은 뒤 화면에서 지워짐 | `TimerFcn` 최대 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2 MS/s 두 채널 | 기본 | 262,144 B (0.016 s) | 0.234 s | 0.255 s | 5.002 s | 525,056 B | 0.821 s | 1.262 s | 71.8 ms |
| | 256 KB | 393,216 B (0.025 s) | 0.227 s | 0.356 s | 4.990 s | 426,784 B | 0.798 s | 1.283 s | 74.1 ms |
| | 1 MB | 1,213,216 B (0.076 s) | 0.263 s | 0.263 s | 4.938 s | 426,784 B | 0.774 s | 1.023 s | 73.8 ms |
| | 4 MB | 4,394,880 B (0.274 s) | 0.509 s | 0.510 s | 4.689 s | 459,520 B | 0.793 s | 1.034 s | 74.2 ms |
| | 0.25초 분량 | 4,198,272 B (0.262 s) | 0.483 s | 0.672 s | 4.708 s | 656,128 B | 0.733 s | 1.296 s | 69.9 ms |
| 1 MS/s 한 채널 | 기본 | 196,992 B (0.049 s) | 0.221 s | 0.284 s | 4.962 s | 213,408 B | 0.591 s | 1.078 s | 27.3 ms |
| | 256 KB | 393,600 B (0.098 s) | 0.281 s | 0.388 s | 4.917 s | 384 B | 0.592 s | 1.184 s | 26.9 ms |
| | 1 MB | 1,214,400 B (0.303 s) | 0.491 s | 0.554 s | 4.719 s | 16,800 B | 0.604 s | 1.066 s | 23.8 ms |
| | 4 MB | 4,333,696 B (1.081 s) | 1.302 s | 1.408 s | 3.884 s | 131,456 B | 0.515 s | 1.272 s | 25.9 ms |
| | 0.25초 분량 | 1,148,864 B (0.287 s) | 0.458 s | 0.606 s | 4.729 s | 82,336 B | 0.572 s | 1.150 s | 28.0 ms |
| 250 kS/s 한 채널 | 기본 | 213,408 B (0.213 s) | 0.395 s | 0.501 s | 4.764 s | 49,248 B | 0.612 s | 1.255 s | 36.9 ms |
| | 256 KB | 410,400 B (0.410 s) | 0.581 s | 0.581 s | 4.619 s | 49,248 B | 0.601 s | 1.119 s | 11.8 ms |
| | 1 MB | 1,181,824 B (1.180 s) | 1.352 s | 1.518 s | 3.869 s | 128 B | 0.520 s | 1.125 s | 7.7 ms |
| | 4 MB | 4,366,656 B (4.358 s) | 4.549 s | **4.674 s** | 0.670 s | 49,248 B | 0.145 s | 1.063 s | 6.8 ms |
| | 0.25초 분량 | 410,400 B (0.410 s) | 0.586 s | 0.817 s | 4.615 s | 49,248 B | 0.603 s | 1.077 s | 10.3 ms |

- 15가지 모두 `seq`·`first_sample` 오류 0, ACK(STOP) 받음(status 0). `TimerFcn`은 첫 번을 뺀 353–360번이고, 최대가 0.2초를 넘은 경우는 없었다. 2 MS/s 두 채널의 약 70 ms는 다섯 경우 모두 기록 순서 159–172번째(50 ms 주기로 세면 창을 띄운 뒤 약 8–8.6초, 다시 읽기 시작한 무렵)로, 따라잡느라 한 번에 0.5초 분량까지 만든 때로 본다.
- 화면의 "밀림"은 0.25초마다 기록했으므로 그만큼 늦게 잡힐 수 있다. "지워짐 − 따라잡음"(1.02–1.30 s)은 0.1초 아래 1초 유지와 상태 칸 갱신 간격을 더한 값과 맞다.
- "멈춘 동안 넘긴 양"은 보드가 멈춤 끝까지 넘긴 양에서 받는 쪽이 멈춘 때까지 받은 양을 뺀 것이라, 멈춘 때 이미 운영체제에 있던 양도 들어간다. 송신 버퍼(기본은 보고값 131,072 B)보다 약 66–201 KB 많았다(받는 쪽 수신 버퍼 65,536 B와 그 밖의 운영체제 버퍼로 본다. 추정).

판단: 송신 버퍼를 샘플률·채널 수에 비례해 **0.25초 분량**(`SendBufferSeconds = 0.25`)으로 정했다. **AI 도우미가 정함, 승인 때 확인.**

- 바이트로 고정하면 샘플률이 낮을 때 밀림 표시가 늦다. 4 MB는 250 kS/s 한 채널에서 4.67초 뒤에야 나타나 기준(5초 멈춤에서 2초 안)을 넘었다. 1 MB는 1.52초로 기준 안이지만 여유가 0.48초다.
- 기본값과 256 KB는 모든 경우 0.6초 안에 나타났지만, 2 MS/s 두 채널에서 한 주기(50 ms)에 넘길 양(약 0.8 MB)보다 송신 버퍼가 작다. PC 안에서는 처리량 기준을 만족했으나, 링크 속도가 정해진 USB(젯슨)에서는 주기마다 운영체제에 넘길 수 있는 양이 송신 버퍼로 묶여 밀림이 생길 수 있다(추정, 확인 안 함). 0.25초 분량은 어느 샘플률에서나 약 다섯 주기 분량이다.
- 0.25초 분량은 PC 안에서 모든 기준을 만족했다: 밀림 표시 0.61–0.82초, 따라잡은 뒤 1.08–1.30초에 지움, 2 MS/s 두 채널 32초에서 10초 평균 오차 ±0.28 % 안·가장 크게 밀린 값 0.057 s, `TimerFcn` 최대 70 ms.
- 젯슨으로 보낼 때는 젯슨의 수신 버퍼(리눅스의 자동 조정)와 USB 구간이 더 받아 두므로, 밀림 표시가 이 표보다 늦게 시작한다. 그 양은 관측 못 함. 2차(통합 시험 FR-12, FR-22와 측정)에서 잰다.

### 바꾼 파일

경로는 `sw/host/matlab-sg/` 아래. 해시는 SHA-256 앞 12자리이고 최종 실행(`pc-run-app15`)의 `sources.sha256`과 같다.

| 파일 | 새로/고침 | 내용 | SHA-256 앞 12자리 |
| --- | --- | --- | --- |
| `VirtualBoard.m` | 고침(연결·송수신을 다시 씀) | 위 "연결과 쓰기의 동작". 새 공개 요소: 속성 `Peer`(읽기 전용), `SendBufferSeconds`, 상수 `IdleCloseSeconds`(10), `SendChunkBytes`(65536), `ListenBacklog`(4), `Stats.lagSeconds`·`lastProgress`·`pendingBytes`. `WriteTimeoutSeconds`를 뺌 | `b60d64b1af95`(1차 `447e0c174896`. 송신 버퍼 측정 때 `9da61561d583`, 그 뒤 주석만 고침) |
| `SgApp.m` | 고침 | 상태 칸의 밀림 줄, 연결 칸의 접속한 쪽, `statusSnapshot`의 `Peer`·`Lag`·`LagSeconds`·`LagMaxText`, `TickDurations` | `79951598a8aa`(1차 `fcf4648782fa`) |
| `+sgapp/lagIndicator.m` | 고침(주석만) | 보드의 값을 잇는 방법 | `470af1092321`(1차 `3280e1b15e75`) |
| `tests/tVirtualBoard.m` | 고침 | 시험 6개(`idleCloseAfterTenSeconds`, `noLossAfterLag`, `sentSamplesAreWhatTheSystemTook`, `reconnectRightAway`, `secondClientWaitsUntilFirstLeaves`, `boardClosesSocketWhenClientLeaves`)와 보조. `tests/helpers`를 경로에 더함 | `dc10d2e9370a`(`pc-run-app11` 때 `1fda89434dce`, 그 뒤 `sentSamplesAreWhatTheSystemTook`을 더함) |
| `tests/tSgApp.m` | 고침 | 시험 3개(`rfSwitchZeroesDataAndKeepsCounting`, `idleClientIsClosedAfterTenSeconds`, `lagLineAppearsAndClears`)와 보조. `statusFollowsConnection`·`statusWithoutConnection`에 접속한 쪽과 밀림 칸 확인을 더함. 포트 확인(빈 포트 찾기, 사용 중인 포트 만들기, 닫은 뒤 포트가 비었는지)을 `tcpserver`에서 `holdPort`로 | `920893a42ef4`(`pc-run-app11`·`13` 때 `7712ac47bd5f`, 그 뒤 `lagLineAppearsAndClears`의 확인 한 줄을 고침) |
| `tests/helpers/RawClient.m` | 새로 | 시험용 TCP 클라이언트(.NET 소켓). 읽지 않으면 운영체제 버퍼가 차서 보드의 쓰기가 멈춘다. 명령 보내기, 메시지 읽기(막히지 않음), 보내는 쪽만 닫기, RST로 끊기 | `d7b85fadead8` |
| `tests/helpers/holdPort.m` | 새로 | 시험용: 포트를 .NET 소켓으로 차지(열 수 없으면 오류) | `fac4d16580c7` |
| `README.md` | 고침 | 필요한 것(.NET, Windows에서만 확인, Instrument Control Toolbox 필요 없음), "아직 없는 것"을 밀림·접속한 쪽·무응답 닫기 설명으로, 두 번째 접속과 끊김, 시험 개수(152)와 `RawClient`, 알려진 제한의 쓰기 설명(비차단, 보관, 송신 버퍼 0.25초, 젯슨 수신 버퍼는 아직 안 잼) | `6f41f91d6476`(`pc-run-app11` 때 `40c75b6b4522`, 시험 개수만 다름) |

### 단위 시험 결과

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| `runtests('tests')` 최종 | PC, MATLAB R2026b Update 1, 합성 입력, 127.0.0.1. `pc-run-app15`(22:28:29–22:31:26, 명령 `command.txt`, 기록 `test.log`, 결과 `results.csv`, 해시 `sources.sha256`, 종료 코드 0, 시작과 끝에 MATLAB·Python 없음) | 모두 통과 | 152개 통과, 0개 실패, 0개 미완료. 클래스별 `tCwToneSource` 7, `tSdrpPacket` 11, `tSgApp` 29, `tSgAppText` 21, `tSgSettings` 18, `tSignalSource` 41, `tVirtualBoard` 25 | 통과 | 기록의 "NoteFcn 오류: 시험용으로 일부러 낸 오류" 한 줄은 `notesGoToNoteFcn`이 일부러 낸 것이다 |
| `runtests('tests')` 2회째 | 같은 조건. `pc-run-app13`(22:22:49–22:25:50, 종료 코드 0). `sentSamplesAreWhatTheSystemTook`을 더한 뒤, `lagLineAppearsAndClears`를 고치기 전 | 모두 통과 | 152개 통과, 0개 실패, 0개 미완료 | 통과 | 이 판의 `lagLineAppearsAndClears`는 `pc-run-app14`의 대조 사본에서 시험의 경쟁으로 한 번 실패해(아래) 고치고 최종 실행을 다시 했다 |
| `runtests('tests')` 1회째 | 같은 조건. `pc-run-app11`(22:08:40–22:11:30, 종료 코드 0). `sentSamplesAreWhatTheSystemTook`을 더하기 전 | 모두 통과 | 151개 통과, 0개 실패, 0개 미완료 | 통과 | 일부러 틀리게 고친 사본 하나가 살아남아(아래) 시험을 더했다 |

새 시험이 남긴 값(`pc-run-app15/test.log`, 한 번씩 돈 값. `pc-run-app11`, `pc-run-app13`과 대조 사본들의 값도 같은 기준 안이었다. 다만 `pc-run-app14`의 대조 사본에서 `lagLineAppearsAndClears`가 시험의 경쟁으로 한 번 실패했다):

| 시험 | 기준(설계 3.3) | 측정 |
| --- | --- | --- |
| `tVirtualBoard/idleCloseAfterTenSeconds`(1 MS/s, 패킷 4096, `step()` 50 ms마다) | 보낸 샘플 수가 마지막으로 늘어난 뒤 10.0–10.3초에 닫음 | 10.024 s(마지막으로 늘어난 `step()`의 시작부터 닫은 `step()`의 끝까지. 실제 간격보다 길게 잼). 채널당 270,336 샘플을 넘긴 뒤 멈춤. 알림, `lastError`, `closedByBoard` 1, `Peer` "", 클라이언트가 닫힘을 앎 |
| `tSgApp/idleClientIsClosedAfterTenSeconds`(250 kS/s, 창 숨김, 0.01초마다 살핌) | 10.0–10.3초에 "대기", 그동안 `TimerFcn` 한 번 0.2초 이하 | 실제 간격은 10.012–10.039 s 사이(살핀 간격 최대 0.023 s). `TimerFcn` 206번, 최대 0.0083 s. 알림 "무응답 10초: 연결을 닫음" |
| `tVirtualBoard/noLossAfterLag`(1 MS/s, 패킷 4096: 1초 읽고 5초 멈추고 다시 읽음) | `seq`·`first_sample` 빈틈과 겹침 없음. 따라잡는 시간은 기록(1 MS/s에서 10초 안) | 오류 0, DATA 1,809개, 채널당 7,409,664 샘플 = `streamSamples`, ACK(STOP) `seq` 이어짐. 밀림 최대 4.76 s, 보관 최대 65,920 B(블록 하나 2,002,752 B 이하), 따라잡는 데 1.39 s |
| `tVirtualBoard/sentSamplesAreWhatTheSystemTook`(1 MS/s, 패킷 262144 = DATA 하나 1,048,608 B, `SendBufferSeconds` 0.01, 1.5초 읽지 않음) | (설계 3.1 개정) 보낸 샘플 수는 운영체제에 넘긴 양 | 운영체제가 첫 DATA의 262,144 B만 받아 두었고 786,464 B를 보관. 그동안 보낸 샘플 수 0, 매 `step()`에서 "다 넘긴 DATA 수 × 패킷"과 같음. 다시 읽자 `seq`·`first_sample`이 이어지고 받은 샘플 = `streamSamples` |
| `tSgApp/lagLineAppearsAndClears`(250 kS/s, 패킷 1000: 1초 읽고 5초 멈추고 다시 읽음) | 5초 멈춤에서 2초 안에 나타나고, 따라잡은 뒤 2초 안에 지워짐 | 멈춘 뒤 0.59 s에 "밀림" 나타남(멈춘 끝에 칸에 주황으로 보임). 다시 읽고 3.10 s에 따라잡고(같은 MATLAB 안의 클라이언트가 0.02초마다 읽음) 4.12 s에 지워짐(따라잡은 뒤 1.02 s). 가장 크게 밀린 값 4.7 s. `seq`·`first_sample` 이어짐 |
| `tVirtualBoard/reconnectRightAway`(20번: 홀수 STOP → ACK(STOP) → 닫기, 짝수 전송 중 RST. 그 사이 `step()` 없이 바로 접속) | 매번 접속 0.2초 안, 끊은 때부터 1초 안에 ACK(CONFIG) | 20번 모두 통과. 접속 최대 0.0008 s, ACK(CONFIG)까지 최대 0.010 s, 중앙값 0.006 s(20번 모두 셈. 기준이 "매번"이라 첫 번을 빼지 않았고 95번째 백분위수는 기록하지 않음). 새 연결의 `seq`·`first_sample` 0부터 |
| `tVirtualBoard/secondClientWaitsUntilFirstLeaves` | (설계 표에 없음) ADR-02 한 번에 연결 하나 | 첫 연결이 있는 동안 0.5초 응답 없음, `Peer`·`connections` 그대로. 첫 연결이 끝나자 그동안 보낸 CONFIG에 ACK, `Peer`가 두 번째 클라이언트 |
| `tVirtualBoard/boardClosesSocketWhenClientLeaves` | (설계 표에 없음) 끊기면 소켓을 닫음 | 상대가 보내는 쪽을 닫자 대기로, 2초 안에 상대가 연결의 끝을 받음. 그 뒤 새 접속에 ACK(CONFIG) |
| `tSgApp/rfSwitchZeroesDataAndKeepsCounting`(250 kS/s, RF 915.025 MHz, 0.6초씩 켬·끔·켬) | DATA가 0이 됐다가 돌아오고 `first_sample`이 이어짐 | DATA 642개: 켬 238, 끔(0) 240, 다시 켬 164. `seq`·`first_sample` 이어짐. 0이 아닌 DATA는 계속 켜 두었을 때의 샘플과 같음 |

시험에 걸린 시간은 합격 판정에 쓰지 않았다. 참고로 최종 실행에서 `table(r)`의 `Duration` 합은 `tSgApp` 127.0 s, `tVirtualBoard` 30.0 s, 나머지 클래스 4.6 s였다(첫 실행을 빼지 않은 값).

### 일부러 틀리게 고친 사본 (송수신 부분)

`pc-run-app12`(22:12:02–22:20:30). 1차 구현 때와 같은 방법이다: `mutate.py`가 `sw/host/matlab-sg`를 사본으로 옮겨 한 곳만 고치고, 관련 시험만 골라 돌렸다(사본마다 `matlab -batch` 한 번, 기록은 사본 폴더의 `test.log`와 `command.txt`, 요약은 `summary.tsv`). 저장소 파일은 바꾸지 않았다. 대조 사본의 파일 해시(`control-sources.sha256`)는 그때의 최종 실행 `pc-run-app11`과 같았다. 시작과 끝에 MATLAB·Python 없음.

| 사본 | 고친 것 | 돌린 시험 | 결과 | 실패한 시험(이유) |
| --- | --- | --- | --- | --- |
| `n00-control` | 고치지 않음(대조) | 새 시험 8개와 보강한 `statusFollowsConnection`, `statusWithoutConnection` | 10개 모두 통과 | 없음 |
| `n01-drop-remainder` | 넘기지 못한 나머지를 보관하지 않고 버림 | `noLossAfterLag`, `lagLineAppearsAndClears` | 2개 실패 | 둘 다(받은 바이트에서 메시지 경계가 어긋나 `RawClient:magic` 오류) |
| `n02-idle-11s` | 무응답 시간 10 → 11초 | 무응답 시험 2개 | 2개 실패 | 둘 다(간격 11.042 s, 화면 시험 10.996–11.111 s) |
| `n03-idle-9.8s` | 무응답 시간 10 → 9.8초 | 무응답 시험 2개 | 2개 실패 | 둘 다(간격 9.837 s, 화면 시험 9.807–9.854 s) |
| `n04-keep-socket` | 상대가 끊었을 때 그 소켓을 닫지 않음 | `boardClosesSocketWhenClientLeaves`, `clientLeavingWhileStreaming`, `reconnectRightAway` | 1개 실패 | `boardClosesSocketWhenClientLeaves`(상대가 연결의 끝을 받지 못함). 다른 둘은 통과: 닫지 않은 소켓이 남아도 새 접속은 받는다 |
| `n05-lag-uses-max` | 밀림 줄에 지금 밀림 대신 가장 큰 밀림을 넣음 | `lagLineAppearsAndClears`, `statusFollowsConnection` | 1개 실패 | `lagLineAppearsAndClears`(따라잡은 뒤에도 지워지지 않음) |
| `n06-lag-threshold` | 밀림 문턱 0.2 → 6초 | `lagLineAppearsAndClears` | 실패 | 같음(5초 멈춤에서 나타나지 않음) |
| `n07-new-block-while-held` | 보관한 것이 있어도 새 블록을 만듦 | `noLossAfterLag` | 실패 | 같음(보관 최대 19,190,432 B, 15초 안에 따라잡지 못함) |
| `n08-count-generated` | 보낸 샘플 수와 `lastProgress`를 블록을 만든 때 셈 | `idleCloseAfterTenSeconds`, `noLossAfterLag`, `idleClientIsClosedAfterTenSeconds`, `lagLineAppearsAndClears` | **4개 모두 통과(살아남음)** | 없음. 아래 |
| `n09-take-second` | 연결이 있어도 새 접속을 받음(앞 연결을 끊음) | `secondClientWaitsUntilFirstLeaves` | 실패 | 같음(첫 연결이 있는 동안 응답함) |
| `n10-reopen-listener` | 끊김을 처리할 때 접속을 받는 소켓을 닫았다가 다시 엶 | `reconnectRightAway`, `secondClientWaitsUntilFirstLeaves` | 2개 실패 | 둘 다(대기열에 있던 접속이 버려져 보드의 응답이 없음) |
| `n11-rf-ignored` | 신호원이 RF 끔을 무시함 | `rfSwitchZeroesDataAndKeepsCounting` | 실패 | 같음(0인 DATA가 없음) |
| `n12-peer-kept` | 끊긴 뒤에도 접속한 쪽 주소를 남김 | `statusFollowsConnection`, `idleCloseAfterTenSeconds`, `boardClosesSocketWhenClientLeaves` | 3개 실패 | 셋 다(`Peer`가 비지 않음) |
| `n13-blocking-wait` | 운영체제가 받지 않으면 0.25초 기다림(막히는 쓰기 흉내) | `idleClientIsClosedAfterTenSeconds` | 실패 | 같음(`TimerFcn` 최대 0.273 s) |

`n08`이 살아남은 이유: 고친 판도 DATA를 다 넘길 때마다 `streamSamples`와 `lastProgress`를 바른 값으로 다시 쓰므로, 만든 블록 하나를 운영체제가 전혀 받지 않은 동안에만 값이 다르다(블록 하나, 보통 한 주기 분량). 패킷 4096·1000 샘플의 시험에서는 그런 때가 드물거나 짧아 드러나지 않았다. 그래서 `tVirtualBoard/sentSamplesAreWhatTheSystemTook`을 더했다(DATA 하나 약 1 MB를 운영체제가 받아 두는 양보다 크게 하고 읽지 않으면, 보낸 샘플 수가 0에 머무는지와 "다 넘긴 DATA 수 × 패킷"과 같은지 봄). 더한 뒤 단위 시험 전체를 다시 돌리고(`pc-run-app13`, 152개 통과), 대조와 `n08`만 다시 돌렸다(`pc-run-app14`). 다른 사본이 돌린 시험과 고친 곳은 이 추가와 관계없어 다시 돌리지 않았다.

| 회차 | 사본 | 돌린 시험 | 결과 | 실패한 시험(이유) |
| --- | --- | --- | --- | --- |
| `pc-run-app14`(22:25:50–22:28:08) | `n00-control` | 위 대조의 10개와 더한 시험 | 11개 중 10개 통과, **1개 실패** | `tSgApp/lagLineAppearsAndClears`(고치지 않은 사본인데 실패. 시험의 경쟁: 칸 글자 "밀림 0.2 s"를 읽은 뒤 `statusSnapshot()`을 다시 불러 새로 계산한 "밀림 0.3 s"와 맞댐) |
| | `n08-count-generated` | 위 `n08`의 4개와 더한 시험 | 1개 실패 | `sentSamplesAreWhatTheSystemTook`("보낸 샘플 수 = 다 넘긴 DATA 수 × 패킷", "첫 DATA를 다 넘기지 못함") |
| `pc-run-app16`(22:31:26–22:35:06) | `n00-control` | 위와 같은 11개(고친 `lagLineAppearsAndClears`) | 11개 모두 통과 | 없음. 파일 해시(`control-sources.sha256`)는 최종 실행 `pc-run-app15`와 같음 |
| | `n05-lag-uses-max` | `lagLineAppearsAndClears`, `statusFollowsConnection` | 1개 실패 | `lagLineAppearsAndClears`(따라잡은 뒤에도 지워지지 않음) |
| | `n06-lag-threshold` | `lagLineAppearsAndClears` | 실패 | 같음(5초 멈춤에서 나타나지 않고 칸이 비어 있음) |
| | `n08-count-generated` | 위와 같은 5개 | 1개 실패 | `sentSamplesAreWhatTheSystemTook`(같은 두 확인) |

대조의 실패는 시험 쪽 문제라 그 확인 한 줄을 고치고(멈춘 끝에 칸에 "밀림"이 보이는지와 주황인지만 봄) 단위 시험 전체를 다시 돌렸다(`pc-run-app15`, 최종). 고친 시험을 쓰는 사본(대조, `n05`, `n06`)과 `n08`을 다시 돌렸다(`pc-run-app16`). 송수신 부분 13가지가 모두 관련 시험에서 실패했다.

## 주 세션의 검토와 고침 (ICD 검토, 2026-12-04)

1차가 끝난 뒤 주 세션이 `icd-checker`로 ICD 적합성을 검토했다(22:40 무렵–22:57 무렵, 읽기 전용. 검토자가 PC에서 돌린 탐침의 사본은 `output/pc-run-icd01`). 결론: 바이트, 메시지 순서, 상태 전이에서 ICD와 어긋난 곳은 없다. 문서가 코드와 다른 곳 4개(모두 문서만), 팀에 확인할 새 항목 2개, 참고 5개가 나왔고 주 세션이 아래처럼 처리했다.

| 검토 항목 | 내용 | 처리 |
| --- | --- | --- |
| D1 | `docs/interface.md`의 "앞 연결의 남은 명령은 버림"과 `VirtualBoard.m` 주석이 코드와 다름. 상대가 FIN으로 닫았어도 읽을 바이트가 남아 있으면 그 `step()`에서 남은 명령을 처리하고 ACK를 보낸 뒤 다음 `step()`에서 닫는다. 버리는 것은 RST나 받기 실패 때뿐 | 문서와 주석을 코드에 맞춤(동작은 바꾸지 않음) |
| D2 | "보관은 블록 하나, 최대 0.5초 분량"은 `pkt_samples`가 fs/2보다 크면 맞지 않음(예: 250 kS/s, 262144이면 DATA 하나 약 1.05초) | `docs/interface.md`와 `README.md`를 "한 번에 만든 DATA 묶음 하나(0.5초 분량까지, DATA 하나가 더 길면 DATA 하나)"로 고침 |
| D3 | (`viewer-mod`) 정지 절차 결과 표의 "수신 전에 [정지]" 행이 접속 중·설정 중에는 맞지 않음 | `viewer-mod` 기록에 적음 |
| D4 | `docs/interface.md`의 "PC ↔ 젯슨에서 통합 시험과 측정을 함", 지원 샘플률의 "PC ↔ 젯슨에서 60초씩 손실 0"은 `tcpserver`로 만든 앞 가상 보드의 결과인데 판 구분이 없음 | 앞 가상 보드의 결과라고 밝히고, 지금 보드는 PC 안에서만 시험했다고 적음. 2차 뒤 다시 고침 |
| N1, N2 | 팀에 확인할 것: 송신이 밀릴 때 실제 보드의 동작, 연결이 있는 동안 온 두 번째 접속의 처리 | `docs/interface.md` "팀에 확인할 것" 10, 11로 더함 |
| R1 | 바로 다시 접속의 0.010 s는 단위 시험이 CONFIG 직후 `step()`을 바로 부른 값 | `docs/interface.md`에 조건을 적음 |
| R2 | 대기열이 찼을 때의 동작은 확인하지 않음. 포기한 접속도 나중에 받아 처리해 알림이 남음 | `docs/interface.md`에 적음 |
| R3 | 무응답 닫기는 전송 중에만 하므로, 설정 전·준비 상태에서 연결이 반쯤 열린 채 남으면 보드가 알아채지 못하고 새 접속이 대기열에서 기다림(keepalive 없음) | 알려진 제한으로 `docs/interface.md`에 적음. 고칠지는 승인 때 확인 |
| R4 | `onConnect`가 상대 주소를 읽은 뒤에 seq를 0으로 두어, 그 사이 예외가 나면 앞 연결의 seq가 이어질 수 있음(가능성 낮음) | `VirtualBoard.resetConnection`(연결이 끝날 때마다 부름)에서도 `TxSeq`, `RxSeq`를 0으로 두게 고침 |
| R5 | 상대가 보내는 쪽만 닫아도(half-close) 끊김으로 보고 남은 DATA·ACK(STOP)을 버림. 표시기는 half-close를 하지 않음 | `docs/interface.md`에 적음 |

바꾼 파일과 다시 한 시험 (PC, MATLAB R2026b Update 1, 합성 입력, 127.0.0.1):

| 파일 | 바꾼 것 | SHA-256 앞 12자리 (앞 → 뒤) |
| --- | --- | --- |
| `VirtualBoard.m` | D1 주석 2곳, R4 `resetConnection`에서 seq를 0으로 | `b60d64b1af95` → `cc0386d3d840` |
| `README.md` | D2 문장 | `6f41f91d6476` → `6dcd34b5a173` |

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| `runtests('tests')` 고친 뒤 | `pc-run-app17`(22:58:51–23:01:50, 명령 `command.txt`, 기록 `test.log`, 해시 `sources.sha256` 46개가 작업 폴더와 같음, 종료 코드 0, 끝에 MATLAB 없음). 커밋 `68081a3`(`f7a7eb5`에 `docs/environment.md` 한 줄) 위의 커밋하지 않은 변경 | 152개 통과 | 152개 통과, 0개 실패, 0개 미완료 | 통과 | 주 세션이 실행. R4 고침을 직접 겨눈 시험은 없다(예외를 일으키는 방법이 없음) |

## 계획과 달라진 것

| 항목 | 계획 | 실제 | 이유 |
| --- | --- | --- | --- |
| P1의 방법 | `Timeout` 0.1, 0.5, 5초에서 4 MB `write` 되풀이, 오류 뒤 다시 읽을 때 빠짐·겹침 확인 | 계획대로 했고, 64 KB 블록, `NumBytesWritten`과 MATLAB 메모리, 공개 API 밖의 `DataToSend`, 끊긴 뒤의 `write` 오류를 더 봤다 | 오류가 나지 않아 "오류 뒤"가 없었다. 쓴 데이터가 어디에 있는지와 보낸 양을 알 방법이 있는지 가리기 위해서다 |
| P1 결과에 따른 쓰기 처리 | 설계 표의 두 갈래 중 하나, 또는 출력 버퍼 값을 보고 정함 | 정하지 않고 멈췄다. `WriteTimeoutSeconds`도 정하지 않았다 | 어느 갈래의 전제(`write`가 시간 초과로 실패)도 성립하지 않고, (c)를 만들 수 없다 |
| P2의 방법 | 저장소 판과 `flush`를 뺀 판으로 20번씩 | 계획대로 했고, `tcpserver`만 띄운 지연 시험(65번 × 2)과 버퍼·사건 순서 확인을 더했다 | 두 판 모두 결함이 재현되지 않아, 원인 (2)가 보드 코드와 관계없는지와 원인 (1)이 일어날 수 있는지를 따로 가리기 위해서다 |
| 대안 확인 | 계획에 없음 | .NET 소켓으로 N1–N3을 했다 | 질문의 선택지가 실제로 되는지 근거를 붙이기 위해서다 |
| 구현(3.3 "바꿀 파일")과 단위 시험 | 1차에서 모두 함 | Q1과 관계없는 부분만 했다(위 "1차 구현"). 나머지는 Q1의 답 뒤 | 주 세션의 지시. P1, P2의 결과로 송수신 부분은 답에 따라 달라진다 |
| RF 주파수 칸 | 숫자 칸(MHz)을 Hz로 바꿔 넣음 | 글자 칸. 넣은 글자가 "부호, 숫자, 소수점, 숫자" 꼴이면 십진 글자 그대로 Hz로 바꾸고(`sgapp.mhzToHz`), 아니면 NaN을 넣어 `SgSettings`가 "실수 하나여야 합니다(넣은 값: NaN)"로 거절한다. 칸에는 받아들인 값을 끝의 0 없이 다시 쓴다(915.1) | `matlab.uitest`로 숫자 칸에 1 Hz 단위의 MHz 값을 넣을 수 없었고(위 탐침), `915.1 * 1e6` 같은 2진 소수의 오차를 피하려는 것이다. 숫자 칸과 달리 글자를 넣어도 칸이 막지 않고 알림으로 거절한다(동작 차이) |
| 수신 설정 칸 | "표시기가 정한 값. START 전이면 '없음'" | 전송 중에만 값을 보이고, 그 밖(연결됨, STOP 뒤의 연결됨 포함)에는 "없음" | 설계 문장을 경고 세 칸("START 전에는 수신 설정 없음")과 같은 때로 읽었다. 보드는 CONFIG를 받을 때 이미 값을 알고 있어, CONFIG 뒤부터 보이는 것도 가능하다. 승인 때 확인이 필요하다 |
| 상태 칸의 밀림, 연결 칸의 접속한 쪽 주소 | 화면에 보임 | 1차에서는 넣지 않았고, 1차 나머지에서 넣었다(상태 칸 "밀림" 줄, 연결 칸 "접속한 쪽"). 접속한 쪽은 `VirtualBoard`의 새 공개 속성 `Peer`("주소:포트")를 쓴다 | 보드 쪽 값이 Q1의 답에 따라 달라졌다(주 세션 지시) |
| `SgApp`의 공개 요소 | 생성 인수 BindAddress, Port, Period, Seed, Visible. `Settings`, `Board`, `Source`, `statusSnapshot`, `reopen`, `close` | 더함: 생성 인수 `Source`(시험용 신호원), 속성 `Verbose`(보드의 알림과 timer 오류를 명령 창에도), 읽기 전용 `BindAddress`, `Port`, `Figure`, `Controls`(화면 부품. 시험과 2차의 조작 스크립트용) | 화면 시험과 "오류가 나도 계속" 시험에 필요했다 |
| `reopen` | 서버를 닫고 새 주소로 연다 | `VirtualBoard`를 새로 만든다(`Board`가 새 객체). 새 주소로 열면 알림 "포트를 열었습니다: 주소:포트"를 더 남긴다 | `VirtualBoard`에는 주소를 바꾸는 공개 메서드가 없다 |
| 알림 칸 | 최근 알림 20줄 | 20줄, 새 알림이 위. 범위 밖 입력은 알림 목록에 "범위 밖 입력: …"으로 남고, 그 이유는 목록 위의 따로 줄에 빨간 글자로 보였다가 다음에 받아들인 값에서 지운다. timer 오류는 첫 줄만 알림에 쓰고, 전체 보고는 `Verbose`일 때 명령 창(stderr)에 쓴다 | 설계 문장("알림 칸에 오류 메시지를 빨간 글자로 … 다음에 받아들여진 값이 있으면 지운다")과 "최근 20줄"을 함께 만족시키기 위해서다 |
| 화면 배치 | 위에서 아래로 RF 출력, 신호별 설정, 연결, 수신 설정, 상태, 알림 | 연결과 수신 설정을 한 줄에 나란히 둠. 창 900 × 900 | 창 높이를 화면(1920 × 1200)에 맞추려는 것이다 |
| 시험용 보조 클래스 | `tests/`에 둠 | `tests/helpers/FailingSignalSource.m` | `tests/`에 두면 `runtests('tests')`가 시험인지 읽으려다 경고를 낸다(`pc-run-app05`) |
| `WriteTimeoutSeconds` (1차 나머지) | 설계(개정): 빼거나 남길지 구현에서 정하고 기록 | 뺐다 | 비차단 쓰기라 쓰는 곳이 없다. 기준 커밋에서도 `VirtualBoard` 안(`tcpserver`의 `Timeout`)에서만 썼다 |
| 연결이 있는 동안 온 다른 접속 (1차 나머지) | 지금 동작(응답 없음)처럼. 설계(개정): 접속을 받는 소켓을 늘 열어 두고 대기열을 둠 | 운영체제 대기열에서 기다리게 했다. TCP 접속은 이뤄지고 보드는 응답하지 않으며, 앞 연결이 끝나면 다음 `step()`에서 받아 그동안 온 명령에 답한다 | 늘 열어 둔 대기열의 결과다. 앞 판(`tcpserver`)은 접속 자체가 시간 초과였다(`pc-run-app08`). 접속하는 쪽이 보기에 "응답 없음"은 같지만, 앞 연결이 끝난 뒤 기다리던 쪽이 붙는 것은 다르다. 받자마자 닫는 방법도 있으나 설계에 없는 동작이라 하지 않았다. 승인 때 확인 |
| 보드가 닫는 방법 (1차 나머지) | 설계에 없음 | 보드가 닫을 때(무응답, 명령 형식 오류, 쓰기 오류, `close()`)는 RST, 상대가 끊었을 때는 보통 닫기 | 앞 판에서 서버를 지울 때도 RST였다("발견한 것" 6). 무응답으로 닫을 때 보관한 것과 운영체제에 남은 것을 기다리지 않으려는 것이다 |
| 송신 버퍼 (1차 나머지) | `SendBufferSize`를 재어 정함 | 공개 속성 `SendBufferSeconds`(기본 0.25초 분량, NaN이면 운영체제 기본값)로 샘플률·채널 수에 비례하게 정했다 | 고정 크기는 샘플률에 따라 기준을 못 맞추거나 여유가 작았다(위 "송신 버퍼 크기"). 측정과 2차에서 바꿔 볼 수 있게 공개했다 |
| 한 번에 넘기는 양 (1차 나머지) | 설계에 없음 | 64 KB(`SendChunkBytes`)씩 넘김 | Windows는 큰 `Send` 한 번을 송신 버퍼와 관계없이 통째로 받아 둔다(F). 그러면 받는 쪽이 멈춰도 블록 하나(최대 0.5초 분량)가 더 넘어가 밀림 표시가 늦다 |
| 새 공개 요소 (1차 나머지) | 설계 3.1: `Stats.lagSeconds`, `Stats.lastProgress`, `IdleCloseSeconds` | 더함: `VirtualBoard.Peer`(접속한 쪽 주소:포트), `SendBufferSeconds`, `SendChunkBytes`, `ListenBacklog`, `Stats.pendingBytes`(보관한 바이트), `SgApp.TickDurations`, `statusSnapshot`의 `Peer`·`Lag`·`LagSeconds`·`LagMaxText` | 화면의 접속한 쪽 표시와 시험·측정에 필요했다 |
| `lastProgress`의 뜻 (1차 나머지) | "보낸 샘플 수가 마지막으로 늘어난 시각" | DATA 메시지 하나를 다 넘긴 마지막 시각. START 때 그 시각으로 둠 | `streamSamples`가 늘어나는 때와 같다. 메시지의 일부만 넘긴 것은 세지 않는다 |
| 가장 크게 밀린 값 (1차 나머지) | 화면에 보임(`sgapp.lagIndicator`의 `Max`) | 보드의 `Stats.maxLagSeconds`(`step()`마다 셈)를 보임 | 0.25초마다 넣는 값보다 정확하다. 전송이 바뀌면 새로 센다 |
| RF 켜기/끄기 시험의 클라이언트 (1차 나머지) | 설계 3.3: PC 안 `tcpclient` | `RawClient` | 다른 새 시험과 같은 메시지 읽기를 쓰려는 것이다. `tcpclient`로도 할 수 있다 |
| 받는 쪽이 멈추는 시험의 클라이언트 (1차 나머지) | 설계에 없음(기존 시험은 `tcpclient`) | `tests/helpers/RawClient`(.NET 소켓) | `tcpclient`는 읽지 않아도 MATLAB 안에 계속 받아 두어 TCP가 멈추지 않는다(C) |
| `tSgApp`의 포트 확인 (1차 나머지) | `tcpserver`로 포트를 열어 봄 | `tests/helpers/holdPort`(.NET 소켓) | Instrument Control Toolbox 없이 돌게 하려는 것이다. 바인드는 `tcpserver`와 .NET이 서로 막으므로(D) 확인하는 뜻은 같다 |
| `tSgApp/idleClientIsClosedAfterTenSeconds`의 창 (1차 나머지) | `tSgApp`은 창을 보이게 띄움 | 이 시험만 창을 숨김 | 보이는 창은 `pause` 동안 그리느라 살피는 간격이 벌어졌다(개발 확인 `new1`에서 간격 범위 9.742–10.087 s, 폭 0.35 s). 화면 조작이 없는 시험이다 |
| `noLossAfterLag`의 읽기 (1차 나머지) | 설계에 없음 | 시험 클라이언트가 `step()` 사이(50 ms)에도 2 ms마다 읽음 | 개발 확인 `new1`에서 50 ms에 한 번만 읽게 했더니 1 MS/s를 따라가지 못해 15초 안에 따라잡지 못했다(시험 1개 실패). 시험 쪽 읽기의 문제라 시험을 고쳤다 |
| 시험 추가와 고침, 최종 실행 다시 (1차 나머지) | 단위 시험 전체를 한 번 돌리고 사본 확인 | 단위 시험 전체를 세 번 돌렸다(`pc-run-app11` 151개, `pc-run-app13`·`15` 152개). `pc-run-app12`에서 `n08`이 살아남아 `sentSamplesAreWhatTheSystemTook`을 더했고, `pc-run-app14`의 대조 사본에서 `lagLineAppearsAndClears`가 실패해 그 시험의 확인 한 줄을 고쳤다 | 앞의 것은 시험이 "보낸 샘플 수 = 넘긴 양"을 가려내지 못한 빈틈이고, 뒤의 것은 시험의 경쟁이다(칸 글자를 읽은 뒤 `statusSnapshot()`을 한 번 더 불러 그때 새로 계산한 글자와 맞댔는데, 그 사이 밀림이 늘어 "밀림 0.2 s"와 "밀림 0.3 s"로 달랐다). 고친 뒤에는 멈춘 끝에 칸에 "밀림"이 보이는지와 주황인지만 본다 |

## 발견한 것

1. **`tcpserver.write`는 받는 쪽이 멈춰도 막히지 않고, 보낼 데이터를 MATLAB 메모리에 쌓는다.** `Timeout`은 쓰기에 영향이 없다. 1차 때의 `VirtualBoard`의 `WriteTimeoutSeconds = 5`와 `sw/host/matlab-sg/README.md`의 "받는 쪽이 느려 쓰기가 5초 넘게 막히면 연결을 닫고"는 실제로 일어나지 않는 동작이었다(1차 나머지에서 .NET 소켓으로 바꿔 해당 없음). 이번 확인에서 난 `write` 오류는 연결이 끊긴 뒤의 `NotConnectedWrite`뿐이었다(E, F).
2. **`NumBytesWritten`은 버퍼에 넣은 양이다.** 받는 쪽이 읽지 않아도 쓴 만큼 바로 늘어난다.
3. **`tcpserver`는 클라이언트가 닫은 뒤 약 75–100 ms 동안 새 접속을 받지 않는다.** MATLAB이 쉬든 바쁘든 같다.
4. **`tcpserver`의 입력 버퍼는 연결이 바뀌어도 비워지지 않는다.** `Connected`와 `ClientPort`는 사건 처리 뒤에 바뀌고 `NumBytesAvailable`은 바로 바뀐다.
5. **PC 안에서는 바로 다시 접속의 지연이 약 0.5초로 나타난다**(젯슨에서는 약 1초로 추정). 설계의 "1초 안에 ACK(CONFIG)" 기준으로는 PC에서 결함을 가려내지 못한다.
6. **서버를 지우면 연결된 클라이언트는 RST를 받는다**(1회차, `WinError 10054`). 표시기는 보드의 RST를 처리한다(`viewer-core`의 `test_stop_board_resets_connection`). 받기 전에 지워진 데이터가 있으면 잃을 수 있지만, 1회차에서는 그 전에 모두 받았다.
7. **`tcpserver`는 Instrument Control Toolbox의 함수다.** `README.md`의 "가상 보드와 CW 톤만 쓰는 `run_skeleton_board`는 기본 제품(`tcpserver`, `timer`)만 씁니다"는 맞지 않았다. 1차 나머지에서 가상 보드와 시험(`tSgApp`의 포트 확인)이 .NET 소켓을 쓰게 되어, 이제 Instrument Control Toolbox는 필요 없다(`README.md` 고침). 다만 .NET은 Windows의 MATLAB에서만 확인했다.
8. **이 PC의 MATLAB은 Java를 쓸 수 없고 .NET은 쓸 수 있다**(`usejava("jvm")` 0, `NET.isNETSupported` 1, `matlab -batch`).
9. **`matlab.uitest`는 `matlab -batch`에서 돈다.** 창은 보이게 띄워야 하고, 숫자 칸에 `type`으로 넣는 숫자는 유효 숫자가 줄어든다(위 "화면 시험을 `matlab -batch`에서 돌리는 방법").
10. **`runtests('tests')`는 시험 폴더의 보조 클래스를 시험인지 읽으려다, 상위 클래스를 경로에서 찾지 못하면 경고를 내고 뺀다**(`pc-run-app05/test.log`). 시험 결과에는 영향이 없었고, 보조 클래스를 `tests/helpers/`로 옮겼다.
11. **가상 보드는 거부한 명령을 알림으로 남기지 않는다.** 알림이 있는 것은 CONFIG 거절뿐이고, EINVAL(설정 전 START, 전송 중 CONFIG·START, 전송 중이 아닐 때 STOP)과 ENOSYS(모르는 종류)는 ACK만 보낸다(`VirtualBoard`의 `handleCommand`). 설계 3.1의 알림 항목 "명령 거부"를 다 채우려면 명령 처리에 알림을 더해야 한다. 이번 범위(송수신을 건드리지 않음) 밖이라 고치지 않았다.
12. **변수만 지우면(`clear app`) 창과 `timer`가 남고 포트도 열린 채다**(`pc-run-app04/dev_check4`: timer 1개가 돌고 창 1개, 같은 포트를 열 수 없음). timer의 콜백이 `SgApp` 객체를 잡고 있기 때문으로 본다(추정). 창을 닫자 timer와 창이 없어지고 포트가 비었다. `README.md`에 적었다.
13. **Windows의 비차단 `Send`는 송신 버퍼가 다 차지 않았으면 한 번에 넘긴 양을 통째로 받아 둔다**(`pc-run-app08`의 F. 송신 버퍼 64 KB에서도 8 MB를 두 번 받음). 64 KB씩 넘기면 송신 버퍼 + 약 200 KB에서 멈췄다. 그래서 `VirtualBoard`는 64 KB씩 넘긴다. 설계의 "운영체제 버퍼(PC 안에서 8 MB를 관측)"는 4 MB 블록 두 번을 통째로 받은 것이었다(대안 확인 N1).
14. **`tcpclient`(기본 제품)는 읽지 않아도 MATLAB 안에 계속 받아 둔다**(C: 3초에 약 99 MB). 받는 쪽이 멈추는 시험에는 쓸 수 없다.
15. **`tcpserver`는 연결이 있는 동안 온 접속을 TCP 단계에서 받지 않는다**(접속하는 쪽이 시간 초과). .NET 소켓은 대기열에서 TCP 접속을 받아 둔다. 표시기는 접속 시간 초과(2초)와 응답 대기(ACK 5초)를 따로 세므로, 두 번째 표시기가 보는 실패의 종류가 바뀐다(접속 시간 초과 → ACK 대기 시간 초과). 표시기 코드는 바뀌지 않는다.
16. **MATLAB에서는 `System.Net.Sockets.SocketError` 열거형을 쓸 수 없다**(열거형에 같은 이름의 멤버 `SocketError`가 있어 "메서드 겸 멤버로 사용할 수 없습니다" 오류, `pc-run-app08/local.log`). 그래서 `SocketException`의 `ErrorCode`(10035 = WSAEWOULDBLOCK)로 가린다.
17. **보드가 먼저 닫아 TIME_WAIT이 남아도 같은 포트에 다시 바인드된다**(E). `tcpserver`와 .NET 소켓은 같은 포트에 서로 바인드하지 못한다(D).
18. **같은 MATLAB 안의 시험 클라이언트가 50 ms에 한 번만 읽으면 1 MS/s(초당 약 4 MB)를 따라가지 못했다**(개발 확인 `new1`). 수신 버퍼(65,536 B)와 그 밖의 운영체제 버퍼가 50 ms 분량(약 200 KB)보다 작기 때문으로 본다(추정). 표시기는 따로 도는 수신 스레드(`sw/jetson/iq-viewer/iqviewer/client.py`의 `icd-rx`)가 읽으므로 이 경우와 다르다. 젯슨에서 1 MS/s 이상을 받을 때의 밀림은 2차에서 본다.
19. **`statusSnapshot()`은 부를 때마다 상태를 새로 계산하고 화면 칸도 다시 쓴다.** 그래서 두 번 부르면 밀림처럼 시간에 따라 바뀌는 값은 다를 수 있다(`pc-run-app14`). 또 부를 때마다 밀림 표시 판단(`sgapp.lagIndicator`)에 그때의 값을 넣으므로, 자주 부르면 판단에 쓰는 값이 늘어난다(지우는 조건 "0.1초 아래 1초"의 시간 기준은 그대로). 2차의 조작 스크립트와 `sg-scpi`의 질의가 `statusSnapshot()`을 쓸 때 알아 둘 것이다.

## `docs/interface.md`에 넣을 문안 (제안)

설계가 넣기로 한 세 가지(무응답 닫기, 접속 결함을 고친 결과, 쓰기 처리)를 Q1 = A로 구현한 결과에 맞춰 고쳤다. 통신 형식(바이트 배치)은 바뀌지 않는다. 영향받는 프로그램은 PC의 가상 보드(`VirtualBoard`와 이를 쓰는 `SgApp`, `run_signal_board`, `run_skeleton_board`)다. 젯슨 표시기는 코드가 바뀌지 않지만, 보드가 무응답으로 닫을 때 RST를 받고 두 번째 표시기는 접속 시간 초과 대신 ACK 대기 시간 초과를 보게 된다("발견한 것" 15). 수치는 모두 PC 안(127.0.0.1)에서 잰 값이고 젯슨 쪽은 2차에서 잰다.

| 바꿀 곳 | 제안한 문안 |
| --- | --- |
| "역할과 연결" 표의 "동시 접속" 행 | "클라이언트 하나. 연결이 있는 동안 온 다른 접속은 운영체제의 대기열(4)에서 기다림: TCP 접속은 이뤄지지만 가상 보드는 응답하지 않고, 앞 연결이 끝나면 받아 그동안 온 명령에 답함" |
| "가상 보드의 신호" 표의 "손실" 행 | "샘플을 버리지 않음. 받는 쪽이 느리면 운영체제가 받아 주는 만큼만 넘기고, 넘기지 못한 나머지(블록 하나, 최대 0.5초 분량까지)는 보관했다가 이어 보냄. 그동안 보낼 몫은 밀림으로 남았다가 다시 받기 시작하면 빈틈 없이 따라잡음. 가상 보드의 송신 버퍼는 0.25초 분량(PC 안에서 정함)" |
| "ICD가 정하지 않은 상황의 처리" 표에 새 행: 전송 중 받는 쪽이 받지 않음 | "보낸 샘플 수(운영체제에 넘긴 양)가 10초 동안 늘지 않으면 연결을 닫음(RST). SG 화면 알림 '무응답 10초: 연결을 닫음'. 받는 쪽이 멈춘 뒤 운영체제 버퍼가 찰 때까지는 계속 넘어가므로 닫는 때는 멈춘 때부터 10초보다 그만큼 늦음(PC 안에서 0.02–4.4초 분량, 송신 버퍼 0.25초 분량이면 0.26–0.41초 분량)" |
| 같은 표에 새 행: 연결이 끊긴 직후의 새 접속 | "바로 받음(접속을 받는 소켓은 늘 열려 있음). PC 안에서 끊고 바로 다시 접속하기 20번: 접속 최대 0.0008 s, 끊은 때부터 ACK(CONFIG)까지 최대 0.010 s" |
| 같은 표에 새 행: 앞 연결이 읽히지 않은 명령을 남기고 끊김 | "버림(연결마다 따로 받으므로 다음 연결에 섞이지 않음)" |
| 같은 표에 새 행: 가상 보드가 연결을 닫는 방법 | "가상 보드가 닫을 때(무응답 10초, 명령 형식 오류, 프로그램 종료)는 RST로 닫음. 받는 쪽이 끊었을 때는 그 연결만 닫고 대기로 돌아감" |

"멈춘 때부터 10초보다 늦음"의 0.02–4.4초 분량은 위 "송신 버퍼 크기"의 "멈춘 동안 넘긴 양"(다섯 가지 송신 버퍼 × 세 경우)이고, 0.26–0.41초 분량은 0.25초 분량일 때(0.262, 0.287, 0.410 s)다. 보드는 실제 속도로 보내므로 그 양을 넘기는 데 그만큼 걸린다고 보았다(추정, 닫는 때를 이 경우들에서 재지는 않음).

## 남은 일

- 주 세션: ~~이 기록과 바뀐 코드의 검토(`icd-checker`, `result-reviewer`), `docs/interface.md`에 위 문안 넣기.~~ ICD 검토와 `docs/interface.md` 반영은 끝(위 "주 세션의 검토와 고침"). 기록 검토(`result-reviewer`)는 2차 뒤.
- 확인받을 것: 반쯤 열린 연결을 설정 전·준비 상태에서 알아채지 못하는 것(R3, 고칠지), 송신 버퍼 0.25초 분량(AI 도우미가 정함), 연결이 있는 동안 온 다른 접속을 대기열에 두는 것("계획과 달라진 것"), 보드가 닫을 때 RST, `WriteTimeoutSeconds`를 뺀 것, 1차 때부터 남은 두 가지(수신 설정을 전송 중에만 보이는 것, 거부한 명령의 알림, "발견한 것" 11).
- 2차: 통합 시험(FR-11, FR-12, FR-22, FR-24 (4), NFR-02, NFR-04)과 측정 A1–A3. 젯슨으로 보낼 때 받는 쪽(젯슨 수신 버퍼, USB)이 더 받아 두는 양과 그만큼 늦어지는 밀림 표시, 2 MS/s 두 채널에서 송신 버퍼 0.25초 분량의 처리량을 함께 잰다.
- .NET 소켓은 Windows의 MATLAB에서만 확인했다. 다른 OS에서 SG를 돌릴 계획이 생기면 다시 확인해야 한다.
