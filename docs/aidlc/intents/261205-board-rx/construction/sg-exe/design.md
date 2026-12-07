# 작업 단위 설계: sg-exe

- 상태: 3.1–3.3 **승인**(2026-12-07 09:37, 사용자가 질문에 "승인"을 고름: 설계 그대로, 주소 하나만 주는 꼴 포함). 설계는 2026-12-07 새벽에 미리 써 두었고 사전 지시로 넘기지 않았다. 기준이 되는 SG는 커밋 `b01e139`(다른 작업의 `sg-udp` 3.4)
- 묶음: B2. 관련 요구사항: FR-06, FR-07, NFR-04. 결정: ADR-03
- 이 설계가 기대는 SG의 모습(2026-12-07 03시쯤 작업 폴더에서 읽음. 커밋되지 않은 다른 작업의 변경이 들어 있다): `SgApp(BindAddress=, Port=, ScpiAddress=, ScpiPort=, …)`가 창을 띄우고, 창은 `app.Figure`(uifigure)이며, 창을 닫으면 `app.close()`가 불려 `timer`와 두 서버(가상 보드, 원격 명령)를 닫는다. 포트를 열지 못해도 창은 뜨고 "포트 열기 실패"가 보인다. 이 넷이 바뀌면 설계를 고친다.

## 3.1 기능 설계

### 동작

만드는 것은 셋이다: 시작 함수, 실행 인수를 읽는 함수, 빌드 스크립트. `SgApp`과 그 아래 파일은 고치지 않는다(ADR-03).

**실행 파일 `sg.exe`**

```text
sg.exe                                   지금 SgApp의 기본값(USB 네트워크 주소 192.168.55.100:5000, 원격 명령 127.0.0.1:5025)
sg.exe 192.168.55.100                    주소 하나만 줌(--bind와 같음)
sg.exe --bind 127.0.0.1 --port 5100      PC 안에서 시험
sg.exe --scpi-bind 127.0.0.1 --scpi-port 5026
sg.exe --scpi-port 0                     원격 명령을 열지 않음
sg.exe --help                            사용법을 창으로 보임
```

1. 인수를 읽는다. 잘못된 인수(모르는 옵션, 값이 빠짐, 숫자가 아닌 포트, 범위 밖 포트, 주소를 두 번 줌)면 SG를 띄우지 않고 "무엇이 잘못됐는지 + 사용법"을 알림 창으로 보인 뒤 끝낸다. 콘솔이 없는 Windows 프로그램으로 만들기 때문에 글자를 창으로 보인다.
2. `SgApp(BindAddress=…, Port=…, ScpiAddress=…, ScpiPort=…)`을 띄운다. 주지 않은 값은 `SgApp`의 기본값 그대로다(시작 함수가 기본값을 따로 갖지 않는다).
3. 창이 닫힐 때까지 기다린다(`waitfor(app.Figure)`). 닫히면 `delete(app)`으로 한 번 더 정리하고 끝낸다.
4. PC에 없는 주소를 주면 지금의 `SgApp`처럼 창이 뜨고 "포트 열기 실패"와 이유가 보인다. 창의 "접속을 받을 주소" 칸과 [다시 열기]로 고칠 수 있다(FR-07).

**빌드 스크립트 `build_sg_exe.m`**

- `compiler.build.standaloneWindowsApplication`으로 `sg_main.m`을 빌드한다. 결과는 저장소의 `build/sg-exe/`(커밋하지 않음)에 둔다. 실행 파일 이름은 `sg.exe`.
- 빌드한 소스의 판을 `build/sg-exe/BUILD-INFO.txt`에 적는다: 커밋, 커밋하지 않은 변경이 있는지와 그 파일 이름, MATLAB과 MATLAB Compiler의 판, 만든 시각, 실행 파일의 크기와 SHA-256.
- `sw/host/matlab-sg/`에 커밋하지 않은 변경이 있으면 경고를 출력하고 `BUILD-INFO.txt`에 `dirty`로 적는다(빌드는 한다. 표시기 묶음과 같은 방식).
- MATLAB에서 `build_sg_exe`를 부르거나 `matlab -batch build_sg_exe`로 돌린다.

### 입출력

| 신호·레지스터·함수 | 방향 | 폭·형식 | 설명 |
| --- | --- | --- | --- |
| `sg_main(varargin)` | 입력 | 실행 인수(글자) | 실행 파일의 시작 함수. MATLAB에서 `sg_main("--bind", "127.0.0.1")`처럼 불러도 같다 |
| `sgapp.mainArgs(args)` | 입력 → 출력 | 글자 배열 → 구조체 | 인수를 읽어 `SgApp`에 넘길 이름-값(준 것만)과 `Help` 여부를 돌려준다. 잘못되면 `sgmain:usage` 오류. 화면도 소켓도 건드리지 않아 단위 시험이 쉽다 |
| `build_sg_exe(OutputDir=)` | 출력 | 폴더 | `sg.exe`, `BUILD-INFO.txt`, MATLAB Compiler가 만드는 `requiredMCRProducts.txt` 등 |
| TCP 5000(가상 보드), TCP 5025(원격 명령) | 출력 | SDR ICD v1.0, SG 원격 명령 | `SgApp`의 것 그대로. 통신 형식은 바꾸지 않는다 |

### 상태와 제어

- 상태는 `SgApp`이 가진 것뿐이다. 시작 함수는 "창이 열려 있다 / 닫혔다"만 본다.
- 끝낸 값: 정상 0. 인수가 잘못되면 창으로 알리고 끝낸다(Windows 프로그램의 끝낸 값을 정할 수 있는지는 빌드해서 확인한다. 안 되면 "알림 창이 뜸"만 기준으로 한다).

## 3.2 비기능 설계

| 항목 | 목표 | 설계 방법 |
| --- | --- | --- |
| 시작 시간 (NFR-04) | 목표 미정. 실행해서 가상 보드의 포트에 접속이 될 때까지의 시간을 재어 기록(6번, 첫 번 제외, 중앙값과 최소–최대) | PC에서 `sg.exe --bind 127.0.0.1 --port <빈 포트>`를 띄우고 0.1초마다 접속을 시도 |
| 크기 (NFR-04) | 목표 미정. `sg.exe`와 `build/sg-exe/` 전체의 크기를 기록 | — |
| 전송 속도 (NFR-04) | 1 MS/s에서 요청의 ± 1%, 끊김 0(60초, PC 안) | `rx_rate.py`로 받음. MATLAB에서 띄운 SG의 값(작업 261203의 기록)과 나란히 적음 |
| 메모리, CPU | 목표 없음. 전송 중의 값을 한 번 적음 | 작업 관리자의 값이 아니라 `Get-Process`로 읽음 |
| 실행에 필요한 것 | 이 PC에 설치된 MATLAB R2026b의 런타임. MATLAB이 없는 PC에서의 확인은 하지 않음(2.2 Q3 A) | README에 "MATLAB이 없는 PC에서는 MATLAB Runtime R2026b가 필요하고 확인하지 않았다"고 적음 |

## 3.3 구현 계획

이 절이 승인되기 전에는 코드를 쓰지 않는다. 그리고 다른 작업의 SG 변경이 커밋된 뒤에 시작한다(빌드한 커밋을 적어야 하므로).

### 바꿀 파일

- [x] `sw/host/matlab-sg/sg_main.m` (새 파일)
- [x] `sw/host/matlab-sg/+sgapp/mainArgs.m` (새 파일)
- [x] `sw/host/matlab-sg/build_sg_exe.m` (새 파일)
- [x] `sw/host/matlab-sg/tests/tSgMainArgs.m`, `tests/tSgMain.m` (새 파일)
- [x] `sw/host/matlab-sg/README.md`: "실행 파일로 쓰기" 절(만들기, 실행, 인수, 방화벽, 알려진 제한)
- [x] `docs/aidlc/intents/261205-board-rx/construction/sg-exe/measurements.md` (E5는 2026-12-08 RTX 노트북의 빌드로 더함)

있는 SG 파일은 고치지 않는다. README만 다른 작업과 겹치므로 그 작업의 변경이 커밋된 뒤에 고친다.

### 구현 순서

1. **가장 작은 빌드부터**(2.5의 위험 D-01): `sg_main.m`을 "인수 없이 `SgApp`을 띄우고 기다림"까지만 써서 빌드하고, 실행 파일에서 창, `timer`, .NET 소켓(가상 보드, 원격 명령), 두 툴박스의 함수(디지털 변조 신호를 한 번 냄)가 도는지 본다. 안 되는 것이 있으면 멈추고 무엇이 안 되는지와 대안을 알린다.
2. `sgapp.mainArgs`와 단위 시험.
3. `sg_main`을 완성하고 MATLAB 안의 시험(`tSgMain`).
4. `build_sg_exe.m`과 `BUILD-INFO.txt`.
5. 실행 파일 확인(아래 E1–E7)과 측정, README.

### 시험 방법

단위 시험(MATLAB R2026b, PC):

| 번호 | 시험 | 합격 기준 |
| --- | --- | --- |
| M1 | `mainArgs`: 인수 없음 | 빈 이름-값, `Help` 거짓 |
| M2 | `mainArgs`: `--bind`, `--port`, `--scpi-bind`, `--scpi-port` 각각과 모두 | 준 것만 `BindAddress`, `Port`, `ScpiAddress`, `ScpiPort`로 나옴. 포트는 숫자 |
| M3 | `mainArgs`: 주소 하나만(`192.168.55.100`) | `BindAddress`로 나옴. `--bind`와 함께 주면 `sgmain:usage` |
| M4 | `mainArgs`: 모르는 옵션, 값이 빠짐, 포트가 숫자가 아님, 0 이하나 65536 이상(`--scpi-port 0`은 됨) | `sgmain:usage`와 무엇이 잘못됐는지 |
| M5 | `mainArgs`: `--help` | `Help` 참 |
| M6 | `sg_main`을 MATLAB에서 부름(127.0.0.1의 빈 포트, 원격 명령 0). 1초 뒤 `timer`가 창을 닫음 | 창이 떴다가 `sg_main`이 돌아오고, 포트가 다시 열 수 있게 풀려 있고, 남은 `timer`가 없음 |
| M7 | `sg_main`에 잘못된 인수(MATLAB에서) | SG 창이 뜨지 않고 `sgmain:usage` 오류 |
| M8 | 있던 SG 시험 전체 | 그대로 통과(이 단위는 있는 파일을 고치지 않는다) |

실행 파일 확인(PC. E5만 젯슨도). MATLAB 창에서가 아니라 터미널에서 실행한다:

| 번호 | 확인 | 합격 기준 | 요구사항 |
| --- | --- | --- | --- |
| E1 | `build_sg_exe`로 빌드 | 오류 없이 `sg.exe`와 `BUILD-INFO.txt`가 생김. 크기를 기록 | FR-06 (3), NFR-04 |
| E2 | `sg.exe --bind 127.0.0.1 --port <빈 포트> --scpi-port <빈 포트>` | 창이 뜸(프로세스의 창 제목으로 확인), 두 포트에 접속이 됨. 시작 시간을 6번 잼 | FR-06 (1), NFR-04 |
| E3 | E2의 SG에서 `rx_rate.py`로 1 MS/s 60초 | 요청의 ± 1%, 끊김 0, `seq` 오류 0 | NFR-04 |
| E4 | E2의 SG에 `scpi_check.py` | MATLAB에서 띄운 SG와 같은 결과(같은 커밋에서 둘 다 돌려 결과 표를 견줌) | FR-06 (2) |
| E5 | `sg.exe`(USB 네트워크 주소) + 젯슨 표시기 | 표시기 스펙트럼에 CW 톤이 보임(저장한 화면), 끊김 0 | FR-06 (1) |
| E6 | `sg.exe --bind <PC에 없는 주소>` | 창이 뜨고 "포트 열기 실패"가 보이며 프로세스가 살아 있음. `--bind`를 바꿔 실행하면 그 주소에서 듣는 것을 `netstat`으로 확인 | FR-07 |
| E7 | 창을 닫음(프로그램으로 닫기 요청을 보냄) | 프로세스가 끝나고 두 포트가 풀림 | — |

- E3, E5의 수신은 합성 신호다. "보드에서 됨"이 아니다.
- 창의 칸을 사람이 눌러 보는 일([다시 열기] 등)은 자동으로 하지 못한다. 사용자가 한 번 해 보는 것으로 남긴다.
- 빌드와 실행 파일 확인은 MATLAB과 PC의 CPU를 쓰고 E5는 젯슨과 PC 포트 5000을 쓴다. 다른 세션에 미리 알리고 그 세션의 측정 중에는 하지 않는다.
- 기록은 `result-reviewer`로 검토한다.

### 가정

| ID | 내용 |
| --- | --- |
| S-01 | 컴파일한 프로그램에서 .NET 소켓, `timer`, `uifigure`, 두 툴박스의 함수가 MATLAB에서처럼 돈다(ADR-03의 "확인이 필요한 것". 구현의 첫 일로 확인) |
| S-02 | Windows 방화벽의 지금 규칙(TCP 5000, 상대 주소)이 새 프로그램에도 통한다. 통하지 않거나 Windows가 "이 프로그램의 네트워크 접근을 허용할지" 묻는 창을 띄우면 사용자가 답해야 한다(AI 도우미는 방화벽을 바꾸지 않는다) |
| S-03 | 실행 파일은 UDP 허용을 실행 인수로 받지 않는다. 필요하면 창의 "UDP 허용"으로 켠다(다른 작업의 실험 기능이고 ADR-03의 인수 목록에 없다) |

### 승인 때 확인할 것 (AI 도우미가 정한 것)

- 주소 하나만 주는 꼴(`sg.exe 192.168.55.100`)을 더한 것(ADR-03의 인수 목록에는 없다. 표시기 묶음의 `./iq-viewer <주소>`와 맞춤).
- 콘솔이 없는 Windows 프로그램으로 만들고, 사용법과 인수 오류를 알림 창으로 보이는 것.
- 실행 파일의 이름 `sg.exe`, 결과 위치 `build/sg-exe/`.
- UDP 허용을 실행 인수로 넣지 않는 것(S-03).
- 설계를 다른 작업의 구현이 끝나기 전에 미리 쓴 것(코드는 그 뒤에).
