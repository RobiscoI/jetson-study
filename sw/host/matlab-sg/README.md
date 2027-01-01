# MATLAB SG (가상 보드)

팀 SDR ICD v1.0의 보드처럼 동작하는 MATLAB 프로그램입니다. 접속을 받고, 접속한 쪽이 정한 수신 설정대로 IQ를 만들어 보냅니다.
신호는 설정 객체(`SgSettings`)와 신호 생성기(`SignalSource`)가 만듭니다. SG 화면(`SgApp`)에서 설정을 바꾸고 상태를 보거나, 화면 없이 `run_signal_board`로 실행합니다.
SG 화면을 띄우면 다른 프로그램도 원격 명령(SCPI 형태의 텍스트 줄, TCP 5025)으로 같은 설정을 바꾸고 물어볼 수 있습니다.
신호 종류: CW 톤, 디지털 변조(BPSK, QPSK, 8PSK, 16QAM, 64QAM, RRC 펄스 성형), AM, FM, 잡음만, 신호 + 잡음(SNR).

- 통신 형식과 이 저장소가 정한 처리(가상 보드의 신호 약속 포함): [`docs/interface.md`](../../../docs/interface.md)
- 원격 명령의 명령 목록, 오류, 처리 규칙: [`docs/interface.md`의 "SG 원격 명령"](../../../docs/interface.md#sg-원격-명령)
- 설계: [`stream-skeleton`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/stream-skeleton/design.md)(가상 보드, CW 톤), [`sg-signals`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-signals/design.md)(신호 생성), [`sg-app`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-app/design.md)(SG 화면), [`sg-scpi`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-scpi/design.md)(원격 명령), [`sg-udp`](../../../docs/aidlc/intents/261205-udp-data/construction/sg-udp/design.md)(UDP DATA, 실험 기능)
- 시험과 측정 결과: 각 설계 문서와 같은 폴더의 `measurements.md`

## 필요한 것

- MATLAB R2026b
- `SignalSource`(`SgApp`, `run_signal_board`)에 필요한 툴박스: Communications Toolbox(`pskmod`, `qammod`), Signal Processing Toolbox(`rcosdesign`, `upfirdn`)
- 가상 보드(`VirtualBoard`)는 MATLAB의 .NET 인터페이스(`System.Net.Sockets.Socket`)로 접속을 받고 보냅니다. Instrument Control Toolbox는 필요 없습니다. 확인한 환경은 Windows 11의 MATLAB R2026b뿐입니다(다른 OS의 MATLAB은 확인 못 함)
- 젯슨에서 접속하려면 Windows 방화벽 규칙(아래)

## 파일

| 파일 | 내용 |
| --- | --- |
| `SgApp.m` | SG 화면(설정 칸, 연결, 수신 설정, 상태, 알림). `timer`로 원격 명령 서버와 가상 보드를 돌린다 |
| `+sgapp/` | SG 화면의 글자 함수(연결 상태, 경고, 전송 속도, 밀림·클리핑 표시 판단, 원격 명령 줄, 전송 방식·UDP 송신 줄, MHz 칸 읽기)와, `statusSnapshot()`이 `timer`에 상태를 부탁하는 상자(`StatusRequest`) |
| `ScpiServer.m` | 원격 명령 서버(TCP 접속 하나, 줄 나누기, 한 주기의 상한, 답 보내기, 알림) |
| `+sgscpi/` | 원격 명령 해석기(`Interpreter`: 머리·값·단위 해석, 오류 대기열, 공통 명령)와 명령 표(`commandTable`) |
| `+sdrp/` | ICD 메시지를 만들고 읽는 함수, 수신 설정의 범위 검사 |
| `SgSettings.m` | SG 설정 객체(범위 검사, `Changed` 이벤트). 화면과 원격 명령이 함께 쓴다 |
| `SignalSource.m` | 설정대로 int16 I/Q를 만드는 신호 생성기(가상 보드의 신호원) |
| `DigitalModulator.m` | RRC 펄스 성형 디지털 변조, 심볼 시점 약속 |
| `+sgsig/` | 성상점 표(`constellation`), 정수 위상 계산(`turns`) |
| `run_signal_board.m` | `SignalSource`로 가상 보드를 `timer`로 돌리는 실행 함수 |
| `sg_main.m`, `build_sg_exe.m` | SG를 Windows 실행 파일(`sg.exe`)로 쓸 때의 시작 함수와 빌드 스크립트. 실행 인수는 `+sgapp/mainArgs.m`이 읽는다(아래 "실행 파일로 쓰기") |
| `CwToneSource.m` | 블록 사이가 끊기지 않는 CW 톤 생성(int16 I/Q). `stream-skeleton`의 시험과 측정에 씀 |
| `VirtualBoard.m` | 접속, 상태, 명령 처리, DATA 전송(TCP. 실험 기능으로 UDP), 통계 |
| `run_skeleton_board.m` | CW 톤 하나로 가상 보드를 돌리는 실행 함수(`stream-skeleton`) |
| `tests/` | 단위 시험. `tests/helpers/`는 시험이 쓰는 보조 클래스(`runtests('tests')`가 시험으로 읽지 않는 곳. UDP 시험의 받는 쪽 `UdpReceiver`와 송신 오류를 넣는 보드 `UdpFaultBoard`도 여기). `tests/scpi_check.py`는 띄운 SG에 접속하는 원격 명령 시험 스크립트(Python) |

## 실행

MATLAB에서 이 폴더로 이동한 뒤 실행합니다.

### SG 화면

```matlab
app = SgApp();                                        % USB 네트워크 주소(192.168.55.100:5000)에서 접속을 받는다
app = SgApp(BindAddress="127.0.0.1", Port=5100);      % PC 안에서 시험
app.Settings.RfHz = 916e6;                            % 명령 창에서 바꿔도 화면이 따라온다
s = app.statusSnapshot();                             % 상태 칸과 같은 값(구조체). timer 한 주기(약 0.05초)쯤 기다린다
app.close();                                          % 창을 닫아도 같다
```

- RF 출력은 꺼진 채 시작합니다. 칸에서 값을 확정하면(Enter, 다른 칸으로 이동, 목록 선택, 버튼) 바로 적용됩니다. 범위 밖이면 칸이 이전 값으로 돌아가고 알림 칸에 이유가 빨간 글자로 나옵니다. RF 주파수 칸은 MHz입니다.
- 지금 신호 종류에 쓰지 않는 칸은 흐리게 보입니다.
- 주소와 포트는 연결이 없을 때만 바꿀 수 있습니다. [다시 열기]가 실패하면 이전 주소로 다시 엽니다. 처음 열기에 실패해도 창이 뜨고 연결 상태가 "포트 열기 실패"입니다.
- 수신 설정과 경고(수신 대역 밖, 심볼률 불일치, 클리핑)는 표시기가 START를 보낸 뒤 전송 중에 보입니다.
- 전송 중에 명령 창이나 스크립트에서 상태를 읽을 때는 `app.statusSnapshot()`을 씁니다. `app.Board.Stats`나 `app.TickDurations`처럼 `timer`가 바꾸는 속성을 바로 읽으면 MATLAB이 비정상 종료할 수 있습니다(아래 "MATLAB 비정상 종료와 상태 읽기").
- 변수만 지우면(`clear app`) 창과 `timer`가 남습니다. 창을 닫거나 `app.close()`를 부릅니다.
- 창은 900×900(MATLAB 단위)으로 뜨고, 주 화면이 작으면 화면 안에 들어오게 줄여서 띄웁니다(`sgapp.fitWindow`: 아래 50은 작업 표시줄, 위 40은 제목 줄 몫으로 남김). 줄였을 때는 창 안을 세로로 스크롤하고 알림 칸은 높이 150입니다. 1920×1080 화면에 배율 125 %면 MATLAB이 보는 화면이 1536×864라 높이 774로 뜹니다. 작업 표시줄이 옆이나 위에 있는 화면과 둘째 화면은 다루지 않습니다. 실행 파일(`sg.exe`)은 다시 빌드해야 이 동작이 들어갑니다.
- 연결 칸의 "접속한 쪽"에 표시기의 주소:포트가 보입니다.
- 보낼 몫이 0.2초 넘게 밀리면 상태 칸의 "밀림" 줄에 주황 글자 "밀림 n.n s"가 나오고, 0.1초 아래로 1초가 지나면 지워집니다. 옆에 그 전송에서 가장 크게 밀린 값이 보입니다. TCP 모드(기본)에서는 받는 쪽이 따라오지 못해 밀리고, UDP 모드에서는 MATLAB이 늦은 만큼 밀리며 0.2초를 넘으면 건너뜁니다(아래 "UDP DATA").
- TCP 모드(기본): 받는 쪽이 10초 동안 받지 않으면(보낸 샘플 수가 늘지 않으면) 연결을 닫고 "대기"로 돌아갑니다. 알림 칸에 "무응답 10초: 연결을 닫음"이 남습니다. UDP 모드에서는 받는 쪽이 받지 않아도 SG의 송신이 막히지 않아 이것으로 닫히지 않고, 응답 없이 사라진 상대는 TCP keepalive로 알아챕니다(아래 "UDP DATA").

### 원격 명령

SG 화면(`SgApp`)을 띄우면 `127.0.0.1:5025`에서 원격 명령을 받습니다. 한 줄에 명령을 하나 이상(`;`로 나눔) 적고 LF로 끝내 보내면, 질의(`?`로 끝남)의 답이 한 줄로 옵니다. 명령 목록과 오류는 [`docs/interface.md`](../../../docs/interface.md#sg-원격-명령)에 있습니다.

```matlab
app = SgApp(ScpiPort=5026);             % 다른 포트
app = SgApp(ScpiPort=0);                % 원격 명령을 열지 않음(원격 명령 줄 "꺼짐")
```

Python(표준 라이브러리만):

```python
import socket
with socket.create_connection(("127.0.0.1", 5025), timeout=2) as s:
    f = s.makefile("rw", encoding="ascii", newline="\n")
    f.write("FREQ 915.2 MHZ;POW -20;OUTP ON\n")
    f.write("FREQ?;POW?;SYST:ERR?\n")
    f.flush()
    print(f.readline().strip())         # 915200000;-20.0;0,"No error"
```

MATLAB(다른 MATLAB이나, SG를 띄운 같은 MATLAB의 명령 창에서. `readline`이 기다리는 동안에도 SG의 `timer`가 돈다):

```matlab
t = tcpclient("127.0.0.1", 5025);
configureTerminator(t, "LF");
writeline(t, "FUNC DM;DM:FORM QAM16;DM:SRAT 250 KHZ");
writeline(t, "FUNC?;DM:FORM?;SYST:ERR?");
readline(t)                             % "DM;QAM16;0,"No error""
clear t                                 % 연결을 닫음
```

PyVISA(이 PC에 설치하지 않아 확인 못 함):

```python
import pyvisa
rm = pyvisa.ResourceManager("@py")      # pyvisa-py
sg = rm.open_resource("TCPIP::127.0.0.1::5025::SOCKET", read_termination="\n", write_termination="\n")
print(sg.query("*IDN?"))                # jetson-study,MATLAB SG,0,1.0
```

- 원격으로 바꾼 값은 화면 칸에도 보입니다(1초 안). 화면과 원격 명령은 같은 `SgSettings`를 바꾸므로 마지막에 바꾼 값이 남습니다.
- 명령은 SG 화면의 `timer` 주기마다 처리하므로, 답은 보낸 뒤 다음 주기까지 늦을 수 있습니다.
- 한 번에 클라이언트 하나만 받습니다. 연결 중에 온 다른 접속은 앞 연결이 끝날 때까지 답을 받지 못합니다. 새 연결은 빈 오류 대기열로 시작합니다.
- 연결 영역의 "원격 명령" 줄에 받는 주소, 접속한 쪽, 그 연결에서 받은 명령 수와 오류 수가 보입니다. 명령의 오류는 알림 칸에도 남습니다.
- 인증이 없습니다. 기본 주소 127.0.0.1에는 같은 PC의 프로그램만 접속할 수 있습니다. `ScpiAddress`를 다른 주소(예: USB 주소 192.168.55.100)로 바꾸면 그 망의 누구나 SG 설정을 바꿀 수 있으므로, 방화벽 규칙으로 상대 주소를 제한합니다(관리자 PowerShell. 젯슨에서 접속해 보지는 않았습니다).

```powershell
New-NetFirewallRule -DisplayName "SG SCPI 5025 (Jetson USB)" -Direction Inbound -Protocol TCP -LocalPort 5025 -RemoteAddress 192.168.55.1 -Action Allow
```

### 화면 없이

```matlab
run_signal_board()                                                       % CW 톤, USB 네트워크 주소(192.168.55.100:5000)에서 Ctrl+C까지
run_signal_board(BindAddress="127.0.0.1", Port=5100)                     % PC 안에서 시험
run_signal_board(Waveform="digital", Modulation="16qam", SymbolRate=100000, Rolloff=0.35)
run_signal_board(Waveform="noise", LevelDbfs=-20)                        % 잡음만
run_signal_board(Waveform="am", ModFreqHz=1000, AmDepthPercent=50)
run_signal_board(Waveform="fm", ModFreqHz=1000, FmDeviationHz=5000)
run_signal_board(Waveform="digital", NoiseOn=true, SnrDb=15)             % 신호 + 잡음
[stats, settings] = run_signal_board(Duration=60);                       % 60초 뒤 끝내고 통계를 돌려줌
run_signal_board(UdpAllowed=true)                                        % 표시기가 고르면 DATA를 UDP로(아래 "UDP DATA")
```

- 설정 이름과 범위는 `SgSettings`와 같습니다(`SgSettings.Limits`). 범위를 벗어나면 시작하기 전에 `SgSettings:range` 오류가 납니다.
- 디지털 변조의 심볼률은 샘플률을 2 이상의 정수로 나눈 값이어야 합니다. 맞지 않으면 0을 보내고 5초마다 "신호 경고"를 출력합니다. RF 주파수가 수신 대역 밖일 때와 클리핑이 생길 때도 같습니다.
- 출력 크기는 신호의 평균 전력(dBFS)입니다. 잡음을 더해도 신호 기준이고, 잡음은 신호보다 SNR만큼 낮습니다.
- `run_signal_board`는 RF 출력을 켠 채 시작합니다(`SgSettings`의 기본값은 꺼짐).

CW 톤 하나만 쓰는 `stream-skeleton`의 실행 함수:

```matlab
run_skeleton_board()                                  % USB 네트워크 주소(192.168.55.100:5000)에서 Ctrl+C까지
run_skeleton_board(BindAddress="127.0.0.1")           % PC 안에서 시험
run_skeleton_board(RfHz=915.1e6, LevelDbfs=-10)       % 톤의 RF 주파수와 크기
stats = run_skeleton_board(Duration=60);              % 60초 뒤 끝내고 통계를 돌려줌
```

- 샘플률과 중심 주파수는 접속한 쪽(표시기)이 정합니다. 톤은 기저대역에서 `RfHz − 중심 주파수`에 보이고, 수신 대역 밖이면 0이 나갑니다.
- 받는 샘플률은 250, 500, 1000, 2000 kS/s입니다(`+sdrp/supportedSampleRates.m`). 네 값 모두 PC ↔ 젯슨(USB) 구간에서 60초씩 손실 없이 보냈습니다(2026-12-04, `measurements.md` M2).
- 한 번에 클라이언트 하나만 받습니다. 접속한 클라이언트가 있는 동안 온 다른 접속은 운영체제의 대기열에서 기다립니다(TCP 접속은 이뤄지지만 보드가 응답하지 않음). 앞 연결이 끝나면 다음 `step()`에서 그 접속을 받고, 그동안 온 명령에 답합니다.
- 연결이 끊기면 그 소켓을 닫고, 접속을 받는 소켓은 열어 둔 채 대기로 돌아갑니다. 끊고 바로 다시 접속해도 됩니다.

### UDP DATA (실험 기능)

팀에 제안한 ICD 확장([`docs/proposals/sdr-icd-udp-draft.md`](../../../docs/proposals/sdr-icd-udp-draft.md))을 시험하는 기능입니다. 팀 ICD v1.0에는 없고, 팀이 정하면 그에 맞춥니다. 기본은 꺼져 있고, 끄면 지금처럼 TCP로만 보냅니다. 형식은 [`docs/interface.md`](../../../docs/interface.md#udp-모드-실험-기능-팀-icd-확장-제안)에 있습니다.

```matlab
app = SgApp(UdpAllowed=true);                 % 또는 "연결" 칸의 [UDP 허용] 단추(연결이 없을 때만 바꿀 수 있음)
app.UdpAllowed = false;                       % 연결이 있으면 SgApp:busy 오류
run_signal_board(UdpAllowed=true)             % 화면 없이
```

- "UDP 허용"을 켜면 표시기가 TRANSPORT(0x13)로 고른 대로 DATA를 UDP로 보냅니다(표시기의 `--transport udp`나 "전송" 칸). 명령과 ACK는 TCP 그대로입니다. 끈 SG는 TRANSPORT에 −38로 답하고, 표시기는 TCP로 받습니다. "UDP 허용"은 신호 설정이 아니라서 원격 명령으로는 바꾸지 않습니다.
- UDP 소켓은 연결마다 하나이고 (TCP 연결의 SG 쪽 주소, SG의 포트)에 묶습니다. 그래서 데이터그램의 출발 포트가 SG의 포트(기본 5000)입니다. 목적지는 TCP 연결 상대의 IP와 TRANSPORT에 적힌 포트뿐입니다.
- 데이터그램 하나에 DATA 하나를 담습니다. `pkt_samples`는 1채널 360, 2채널 180까지이고, 넘으면 CONFIG나 TRANSPORT를 −22로 거절합니다.
- UDP로 보내는 동안만 두 번째 `timer`(`SgApp`은 이름 `SgAppUdp`, `run_signal_board`는 `run_signal_board_udp`, 주기 5 ms, 인수 `UdpPeriod`)가 `VirtualBoard.pump()`를 불러 시간에 맞춰 보냅니다. `timer`가 돌 때마다 그때까지 보낼 때가 된 만큼 보냅니다(5 ms마다 돌면 약 5 ms 분량). 한 번에 보내는 양의 상한은 10 ms 분량(밀린 것을 따라잡을 때)이고, `timer`가 늦게 돈 때는 그 사이에 보낼 때가 된 만큼(최대 20 ms 분량)입니다. `matlab -batch`의 `run_signal_board`에서는 `timer`가 약 16 ms마다 돌아(창이 없어서로 봄, 확인하지 않음) 한 번에 약 15 ms 분량씩 보냅니다(2026-12-07 작업용 PC 안, 1 MS/s 1채널 10초: 건너뜀 0, 한 번에 중앙값 43개·최대 55개).
- 두 `timer`의 콜백은 겹치지 않아서, SG 화면의 상태 칸을 다시 쓰는 동안에는 UDP 송신 `timer`가 돌지 못합니다. 그래서 UDP로 보내는 동안에는 상태 칸을 1초마다 다시 씁니다(TCP 모드와 전송하지 않을 때는 0.25초마다). 다시 쓰기 한 번이 가끔 0.07–0.18초 걸렸습니다(2 MS/s 2채널, 구현 질문 Q2). 1초마다로 바꾼 뒤 젯슨 표시기와의 시험(2026-12-07, 1 MS/s 1채널 60초, 2 MS/s 2채널 20초 3번)에서 SG가 건너뛴 것은 0이었습니다. 보내는 동안 SG 창을 최소화하거나 다른 창 뒤에 두지 않습니다. Windows 11은 창이 있는 프로그램이 최소화되거나 완전히 가려지면 `timer`를 기본 정밀도(약 15.6 ms)보다 촘촘하게 돌리지 않습니다([`timeBeginPeriod` 문서](https://learn.microsoft.com/en-us/windows/win32/api/timeapi/nf-timeapi-timebeginperiod)). 작업용 PC에서 `pause(0.005)`(60번 중 첫 번을 뺀 중앙값)는 창이 보일 때 5.1–5.2 ms, 최소화하면 15.9–16.1 ms, 되살리기만 하고 앞으로 가져오지 않으면 16.1 ms, 앞으로 가져오면 다시 5.05 ms였습니다(2026-12-07, 데스크톱 MATLAB. `docs/environment.md`의 "MATLAB `timer` 간격"). 최소화한 채로 보낸 젯슨 시험에서는 2 MS/s 2채널에서 SG가 0.9–4.7 %를 건너뛰고 젯슨이 약 17 %를 잃었습니다(창을 띄운 채로는 0 %와 3–4 %).
- MATLAB이 바빠 0.2초 넘게 밀리면 몰아 보내지 않고 한 번 분량(이때는 늘 20 ms 분량)만 남기고 건너뜁니다. DATA의 `first_sample`이 그만큼 뛰어 표시기가 "SG 건너뜀"으로 셉니다. 건너뛴 샘플은 만들지 않지만 신호원의 샘플 번호는 그만큼 나아갑니다(실제 보드에서 샘플을 잃은 것과 같음). 그래서 `first_sample`이 n인 샘플은 건너뛰지 않았을 때의 n번 샘플과 같고, 받는 쪽은 그 뒤에도 위치(위상)와 디지털 변조의 심볼 시점을 `first_sample`로 맞출 수 있습니다. 잡음의 난수는 건너뛰지 않습니다. 운영체제가 지금 보낼 수 없다고 하면(10035) 그 차례의 나머지도 건너뜁니다(이때는 만든 샘플을 버림).
- 화면: "연결" 칸의 "전송 방식"(`-`, `TCP`, `UDP → 주소:포트`), "상태" 칸의 "UDP 송신"(이 스트림에서 보낸 데이터그램 수, 건너뛴 샘플 수. 건너뛰었으면 주황). `statusSnapshot()`으로도 읽습니다(`DataPath`는 `""`, `"tcp"`, `"udp"`이고, 칸의 글자는 `DataPathText`, `UdpText`, `UdpSkipText`, 수는 `UdpDatagrams`, `UdpSkipped`). `run_signal_board`는 통계를 찍을 때마다(`ReportEvery`마다와 끝날 때) UDP로 보내는 연결이면 UDP 줄도 찍습니다.
- 받는 쪽 UDP 포트가 닫혔다는 Windows의 알림(ICMP)은 세기만 하고 계속 보냅니다(알림 칸에는 스트림마다 한 번). 그 밖의 송신 실패는 TCP의 쓰기 실패처럼 연결을 닫습니다.
- UDP 모드의 연결에는 TCP keepalive(쉬는 시간 2초, 간격 1초, 3번)를 켭니다. 응답 없이 사라진 상대를 이것으로 알아채 연결을 닫습니다(값으로 계산하면 3–5초. 일부러 잰 적은 없고, 2026-12-06 젯슨과 시험하던 중 Windows 방화벽이 MATLAB으로 들어오는 것을 막았을 때 4.8초 뒤에 닫았습니다). 이때 알림에 소켓 오류 번호를 붙입니다.
- ACK(STOP)은 그 스트림의 마지막 DATA를 보낸 뒤에 보내고, 그 뒤로는 보내지 않습니다. ACK(STOP, −5)로 스트림을 끝내는 일은 없습니다.
- 받는 쪽은 젯슨 표시기(`sw/jetson/iq-viewer`, `--transport udp`)입니다. SG를 띄운 MATLAB 안에서 받으면(차단 읽기) 받는 동안 SG의 `timer`가 돌지 못해 건너뛰므로, 받는 쪽은 다른 프로세스에서 돌립니다.

### 실행 파일로 쓰기

MATLAB 창을 열지 않고 SG를 띄우는 Windows 실행 파일입니다. 만든 날 확인한 것은 이 PC 안(127.0.0.1)에서 받는 것까지이고, 젯슨 표시기는 2026-12-08에 RTX 노트북에서 만든 빌드로 붙여 확인했습니다(Jetson Nano 2GB). 2027-01-02에 작업용 PC에서 커밋 `a2b9e79`의 소스로 다시 만들어 같은 확인을 했고, 표시기는 Jetson Orin Nano Super로 보았습니다(두 번 모두 USB 네트워크, 합성 신호, 1 MS/s 60초 한 번, 끊김 0. 작업 261205-board-rx `sg-exe`).

만들기(MATLAB Compiler 필요, 이 PC에서 14–21초). 결과는 저장소의 `build/sg-exe/`(커밋하지 않음)에 `sg.exe`와 `BUILD-INFO.txt`(빌드한 커밋, 크기, SHA-256)로 생깁니다.

```bash
# 저장소 최상위에서
matlab -batch "cd sw/host/matlab-sg; build_sg_exe"
```

**새로 띄운 MATLAB(`-batch`)에서 빌드합니다.** 오래 켜 둔 MATLAB 창에서 빌드했을 때 "필요한 런타임 구성"에서 Signal Processing Toolbox와 Communications Toolbox 등이 빠진 실행 파일이 만들어진 적이 있고(원인 모름), 그런 실행 파일 하나는 디지털 변조를 켰을 때 전송이 오지 않고 "Error" 창이 떴습니다(한 번 본 것이고, 빠진 구성이 원인인지는 확인하지 않았습니다). `build_sg_exe`는 그 목록에 두 툴박스가 없으면 `sg.exe`를 지우고 오류를 냅니다.

실행(터미널에서. 탐색기나 바로 가기로 띄우는 것은 해 보지 않았습니다):

```text
build\sg-exe\sg.exe                                 SgApp()과 같음: 192.168.55.100:5000, 원격 명령 127.0.0.1:5025
build\sg-exe\sg.exe 192.168.55.100                  접속을 받을 주소 하나만 줌(--bind와 같음)
build\sg-exe\sg.exe --bind 127.0.0.1 --port 5100    PC 안에서 시험
build\sg-exe\sg.exe --scpi-bind 127.0.0.1 --scpi-port 5026
build\sg-exe\sg.exe --scpi-port 0                   원격 명령을 열지 않음
build\sg-exe\sg.exe --help                          사용법(알림 창)
```

- 뜰 때까지 약 5–7초 걸립니다(작업용 PC에서 실행부터 포트에 접속될 때까지, 첫 번을 뺀 5번의 중앙값: 2026-12-07 빌드 5.6초, 2027-01-02 빌드 6.4초). 막 만든 뒤 첫 번은 5.7초와 8.9초였습니다.
- 잘못된 인수면 SG 창 없이 "무엇이 잘못됐는지 + 사용법"을 알림 창으로 보이고 끝납니다(끝낸 값 2). 콘솔이 없는 프로그램이라 터미널에는 아무것도 찍히지 않습니다.
- PC에 없는 주소를 주면 창은 뜨고 연결 상태가 "포트 열기 실패"입니다. 창의 "접속을 받을 주소"를 고쳐 [다시 열기]를 누르거나 주소를 바꿔 다시 실행합니다.
- "UDP 허용"은 실행 인수가 아닙니다. 창의 단추로 켭니다.
- 창을 닫으면 창과 듣는 포트는 바로 없어지고(포트는 3번 본 것) 프로세스는 약 1–22초 뒤에 끝납니다(늦는 이유는 모릅니다). 2027-01-02 빌드에서는 SG 창 19번이 모두 1.3–5.2초였고, 알림 창(인수 오류와 사용법) 16번은 12번이 3.5–4.2초, 3번이 약 21초였으며 한 번은 40초 안에 끝나지 않아 강제로 끝냈습니다. 2026-12-07 빌드에서는 SG 창 14번 가운데 7번이 21.4–21.7초, 나머지가 1.9–5.1초였습니다. 프로세스가 남아 있는 동안 같은 포트로 다시 띄우는 것은 해 보지 않았습니다.
- 가상 보드의 알림 줄(명령 창에 찍히던 것)은 창의 알림 칸에서만 봅니다. `timer` 오류 같은 오류 출력은 "Error" 창으로 떴습니다.
- MATLAB에서도 같은 인수로 띄울 수 있습니다: `sg_main("--bind", "127.0.0.1", "--port", "5100")`. 창을 닫으면 돌아옵니다.

필요한 것과 확인하지 않은 것:

- 이 PC에 설치된 MATLAB R2026b의 런타임을 씁니다. MATLAB의 `runtime\win64` 폴더가 PATH에 있어야 합니다(작업용 PC에서는 시스템 PATH에 들어 있었습니다. 그 폴더가 PATH에 없는 셸에서 띄웠을 때는 "Error" 창만 떴습니다).
- MATLAB이 없는 PC에서는 MATLAB Runtime R2026b(`build/sg-exe/requiredMCRProducts.txt`의 구성)가 필요합니다. **그런 PC에서 실행해 보지 않았습니다.**
- 젯슨에서 접속받으려면 아래 방화벽 규칙이 필요합니다. 규칙은 포트와 상대 주소로 정한 것이라 2026-12-08 RTX 노트북에서 이 꼴의 USB용 규칙이 있는 상태로 젯슨이 `sg.exe`에 접속해 받았습니다. 다른 PC에서는 확인하지 않았습니다. Windows가 "sg.exe의 네트워크 접근을 허용할지" 묻는 창을 띄우면 답해야 합니다.
- 전송 중 메모리를 약 1.7 GiB 씁니다(`sg.exe`와 그 창 프로세스들의 합, 1 MS/s 한 채널, 이 PC에서 한 번 잰 값).

### Windows 방화벽 (젯슨에서 접속할 때, 한 번)

관리자 PowerShell에서 실행합니다. 젯슨의 USB 주소에서 오는 포트 5000 접속만 허용합니다.

```powershell
New-NetFirewallRule -DisplayName "SDRP 5000 (Jetson USB)" -Direction Inbound -Protocol TCP -LocalPort 5000 -RemoteAddress 192.168.55.1 -Action Allow
```

지울 때: `Remove-NetFirewallRule -DisplayName "SDRP 5000 (Jetson USB)"`

규칙이 없으면 젯슨의 접속 시도가 응답 없이 시간 초과됩니다(2026-12-04 확인).

UDP 모드(실험 기능)에서 SG가 USB 주소에 처음으로 UDP 소켓을 묶으면, Windows가 "MATLAB의 네트워크 접근을 허용할지" 묻는 창을 띄우고 답하기 전까지 MATLAB으로 들어오는 TCP·UDP를 모두 막는 규칙(이름 "MATLAB R2026b", 공용 프로필, 차단)을 만듭니다. 위의 포트 5000 허용 규칙보다 이 차단이 앞서므로, 그동안 표시기의 연결이 끊기고(SG의 keepalive가 약 5초 만에 끊음) 새 접속도 되지 않습니다. 창에서 "허용"을 누르면 그 규칙이 허용으로 바뀌어 풀립니다(2026-12-06 23:23:53–23:25:26에 이렇게 막혔다가 풀림, 방화벽 기록 2097·2099). 허용 규칙은 MATLAB의 모든 포트에 대한 것이라 위의 포트 규칙보다 넓습니다. 처음 쓰기 전에 아래처럼 UDP 5000 규칙을 만들어 두면 창이 뜨지 않을 것으로 보지만(TCP 5000은 포트 규칙이 있어 창이 뜨지 않았음) 확인하지 못했습니다.

```powershell
New-NetFirewallRule -DisplayName "SDRP 5000 UDP (Jetson USB)" -Direction Inbound -Protocol UDP -LocalPort 5000 -RemoteAddress 192.168.55.1 -Action Allow
```

## 시험

```bash
# 저장소 최상위에서. 단위 시험 294개
matlab -batch "cd sw/host/matlab-sg; r = runtests('tests'); disp(table(r)); assertSuccess(r)"
```

UDP 시험 중 `tVirtualBoardUdp`는 20001–40000에서 고른 포트로 보드를 열고, 같은 번호의 UDP 포트를 묶을 수 있는지 먼저 봅니다(Windows가 막아 둔 UDP 포트 범위를 피하려는 것). `tSgApp`의 UDP 시험(`udp…`, `transport…`, `statusEveryFollowsDataPath`)은 다른 `tSgApp` 시험처럼 5100–5199를 쓰고, SG가 같은 번호의 UDP 포트도 묶습니다. 받는 포트 닫힘 시험(U14, `receiverPortClosed`)은 Windows가 주는 ICMP 알림에 기대므로, 3초 안에 알림이 없으면 같은 PC가 지금 알림을 주는지 따로 보고, 주지 않으면 실패가 아니라 미완료로 끝납니다(아래 "알려진 제한").

`tSgApp`은 창을 띄워(`matlab.uitest`) 칸에 입력하고 버튼을 누릅니다. `-batch`에서도 돌고, 도는 동안 창이 잠깐씩 보입니다. 포트 5100–5199를 씁니다. 원격 명령 시험(`tScpiServer`, `tSgApp`의 원격 명령 시험)은 49153–65152에서 고른 포트를 쓰고, 기본 포트를 보는 시험 하나는 5025를 씁니다(5025를 다른 프로그램이 쓰고 있으면 그 시험은 미완료로 끝납니다).

`tSgMain`(실행 파일의 시작 함수 `sg_main`)도 SG 창을 실제로 띄웠다 닫습니다(포트 5190–5193). 실행 파일에서만 타는 길(알림 창, 끝낸 값)은 단위 시험이 보지 못하고, 빌드한 뒤의 확인(작업 261205-board-rx `sg-exe`의 기록)에서 봅니다.

밀림 시험 두 개(`tVirtualBoard/noLossAfterLag`, `tSgApp/lagLineAppearsAndClears`)는 2026-12-24에 고치기 전까지 실행한 때마다 결과가 달랐습니다(같은 PC의 같은 실행 방법에서도 통과와 실패가 섞였습니다). 고친 뒤에는 작업용 PC의 `-batch`에서 단위 시험 전체를 24번 돌리는 동안(2026-12-30–31, 합성 입력, 127.0.0.1) 둘 다 한 번도 실패하지 않았습니다. 2027-01-02에 같은 PC에서 새로 띄운 MATLAB 다섯 번에 `lagLineAppearsAndClears`를 2번씩, 한 번에 `noLossAfterLag`를 3번 돌린 것도 모두 통과했습니다(`pause(0.002)` 중앙값 14.9–16.0 ms).

- `tVirtualBoard/noLossAfterLag`: 2026-12-24에 시험을 고쳤습니다(작업 261223-sg-lag-test). 2026-12-23–24에 RTX 노트북의 `-batch`에서 본 실패의 원인은 시험의 읽는 방법이었습니다. 시험이 `poll()` 한 번에 수신 버퍼 하나(65,536 B)만 읽고 `pause(0.002)`로 쉬었는데, 이 `pause`가 약 15 ms 걸리는 실행에서는 받는 속도가 약 4 MB/s에 묶여(2026-12-23에 잼) SG가 1 MS/s 1채널로 새로 만드는 양(약 4.0 MB/s)과 거의 같아졌고, 그래서 밀린 양이 줄지 않았습니다. 지금은 받은 바이트가 있으면 쉬지 않고 다시 읽습니다. 고친 날 확인한 범위는 RTX 노트북의 `-batch`(합성 입력, 127.0.0.1)였습니다: `pause(0.002)`의 중앙값이 15.1–15.4 ms인 실행에서 고치기 전에는 3번 모두 실패했고, 고친 뒤에는 6번 모두 통과했습니다(따라잡는 데 1.15–1.21초). 데스크톱 MATLAB에서는 고친 뒤에 돌려 보지 않았습니다.
- `tSgApp/lagLineAppearsAndClears`: 2026-12-24에 시험을 고쳤습니다(같은 작업). 고치기 전에는 RTX 노트북의 `-batch`(합성 입력, 127.0.0.1)에서 새로 띄운 MATLAB의 첫 번이 5번 중 4번 "읽는 동안에는 밀림 없음"에서 실패했고(나머지 1번은 그 앞의 접속 확인 3초를 넘김), 같은 MATLAB에서 이어 돌린 13번 중 2번도 같은 검증에서 실패했습니다. 시험은 전송을 시작하고 1초 뒤에 밀림 줄이 비어 있는지 보았는데, 새 MATLAB의 첫 전송에서는 읽기 시작 0.3초 안에 밀림 줄이 떠서 약 2.3–2.4초까지 떠 있었습니다(5번 모두. 까닭은 확인하지 못함). 또 시험 안에서 전송을 시작하면 시험의 읽는 고리가 한 번 0.4–0.8초 멈췄습니다(18번 모두). 이 밀림이 SG 때문인지, 같은 MATLAB 안에 있는 시험의 받는 쪽이 멈춰서인지는 가려내지 못했고, 시험 밖에서 같은 순서를 돌린 2번에서는 보이지 않았습니다. 지금은 4초를 읽은 뒤에 보고, 접속 확인은 10초까지 기다립니다. 고친 뒤 새 MATLAB을 5번 띄워 2번씩 돌린 10번은 모두 통과했습니다(드문 실패가 없다는 확인은 아닙니다). 이 시험은 전송 중에 SG의 상태를 자주 읽어서 MATLAB 쪽 결함(늘 있는 필드가 없다는 오류, 비정상 종료)으로 드물게 통과하지 못했습니다(2026-12-24의 고치기 전 12번 중 1번이 그 오류였습니다). 2026-12-30부터는 `statusSnapshot()`으로만 읽습니다(아래 "MATLAB 비정상 종료와 상태 읽기").
- 앞선 기록: 2026-12-07 작업용 PC의 `-batch`에서는 둘 다 실패했고, UDP를 더하기 전의 코드(`dfc0b5b`)로도 같게 실패했습니다. 데스크톱 MATLAB에서는 Q3 전 판(01:38)에서 창을 띄우지 않는 `noLossAfterLag`만 실패했고, 커밋한 판(02:51, 시작 때 `pause(0.005)` 중앙값 16.17 ms)에서는 둘 다 실패했습니다(작업 261205-udp-data `construction/sg-udp/measurements.md`). 그때는 MATLAB `timer`가 약 16 ms 단위로 거칠게 도는 탓으로 적었으나, `noLossAfterLag`는 `timer`가 아니라 `pause`로 돕니다. 그때의 실패가 위와 같은 원인이었는지는 확인하지 못했습니다(그때 시험 안의 읽는 간격을 재지 않음).

받는 쪽이 멈추는 시험(무응답 10초 닫기, 밀림)과 연결 시험은 `tests/helpers/RawClient`(.NET 소켓)로 접속합니다. `tcpclient`는 읽지 않아도 MATLAB 안에 계속 받아 두어 TCP가 멈추지 않기 때문입니다. 무응답 닫기 시험은 각각 10초 넘게 걸립니다.

`tSignalSource`는 측정값(전력, EVM, 이득 위상, 최대 차이 등)을 `log`로 남깁니다. 함께 보려면 `runtests('tests', LoggingLevel="Detailed")`로 돌립니다.

ICD 적합성(참조 클라이언트가 가상 보드를 검사):

```bash
# 1) MATLAB에서: run_skeleton_board(BindAddress="127.0.0.1")
# 2) 다른 창에서:
python sw/shared/sdrp/pc_client.py --host 127.0.0.1 --fc 915000000 --fs 1000000 --bw 1000000 --blocks 100 --output output/sdrp
```

`PASS: sequence, continuity, size`가 나오면 통과입니다. `--expect-sim`은 쓰지 않습니다(참조 모의 보드의 톤을 기대하는 검사).

다른 신호로 검사하려면 `run_signal_board(BindAddress="127.0.0.1", Port=5100, Waveform="digital", Modulation="16qam", SymbolRate=250000)`처럼 띄우고 `pc_client.py`에 `--port 5100`을 붙입니다. 2 MS/s에서 16QAM, 64QAM, 잡음만으로 30초씩 검사한 결과는 `sg-signals`의 `measurements.md`(S2)에 있습니다.

원격 명령 시험 스크립트(띄운 SG에 접속해 명령마다 설정, 질의, 오류 번호를 확인. Python 3.6 이상, 표준 라이브러리만):

```bash
# 1) MATLAB에서: app = SgApp(BindAddress="127.0.0.1", Port=5100)
# 2) 다른 창에서(저장소 최상위):
python sw/host/matlab-sg/tests/scpi_check.py                         # 끝 줄: 합계 252: 통과 251, 실패 0, 해당 없음 1
python sw/host/matlab-sg/tests/scpi_check.py --output output/scpi    # 결과 표를 output/scpi/scpi_check.tsv로도 남김
python sw/host/matlab-sg/tests/scpi_check.py --opc 200               # *OPC? 왕복 시간(첫 번을 빼고 중앙값, 95번째 백분위수)
```

실패가 있으면 종료 코드가 1입니다. 설정을 바꾸고 끝에 `*RST`(기본값, RF 꺼짐)로 돌리므로 전송 중인 신호도 바뀝니다. "해당 없음" 하나는 −200(예상하지 못한 오류)입니다. 소켓으로는 일으킬 수 없어 MATLAB 시험(`tScpiInterpreter`)에서 확인합니다.

## 알려진 제한

- 실행 중에 RF 주파수를 바꾸면 그 지점에서 위상이 튈 수 있습니다. 위상은 샘플 번호에서 계산하므로(ADR-03) 샘플 `n`에서의 회전 각은 항상 `2π·(RF − fc)·n/fs`입니다.
- 실행 중에 변조 방식, 심볼률, 롤오프를 바꾸면 디지털 변조를 새로 시작합니다. 심볼 시점은 계속 `n mod sps = 0`이고, 바뀐 지점 앞뒤 약 10심볼은 과도 구간입니다.
- TCP 모드(기본): 보낼 때 막히지 않습니다. 운영체제가 받아 주는 만큼만 넘기고, 넘기지 못한 나머지는 보관했다가 다음 `step()`에 이어 넘깁니다. 보관한 것이 있는 동안에는 새 DATA를 만들지 않으므로 보관은 한 번의 `step()`에서 만든 DATA 묶음 하나(0.5초 분량까지. DATA 하나가 0.5초보다 길면 DATA 하나)까지이고, 받는 쪽이 멈춘 동안의 몫은 밀림으로 남았다가 다시 읽으면 빈틈 없이 따라잡습니다. "보낸 샘플 수"(`Stats.streamSamples`)는 운영체제에 넘긴 양입니다.
- TCP 모드(기본): 운영체제의 송신 버퍼는 샘플률과 채널 수에 비례해 0.25초 분량으로 잡습니다(`SendBufferSeconds`, PC 안에서 정한 값. 근거는 `construction/sg-app/measurements.md`). 받는 쪽(젯슨)의 수신 버퍼가 더하는 지연은 아직 재지 않았습니다.
- TCP 모드(기본): MATLAB이 다른 일로 바쁘면 `timer`가 늦어집니다. 늦어진 만큼은 버리지 않고 이어서 보내며, 가장 크게 밀린 시간을 통계에 남깁니다. UDP 모드에서는 0.2초 넘게 밀리면 건너뜁니다(위 "UDP DATA").
- TCP 모드(기본): 받는 쪽이 멈춘 뒤에도 그쪽 운영체제가 받아 두는 동안은 보낼 몫이 밀리지 않으므로, "밀림" 표시는 받아 둔 양만큼 늦게 나옵니다. 받아 두는 양은 바이트 단위라 샘플률이 낮을수록 늦습니다. 젯슨 표시기로 잰 값(2026-12-05, PC의 MATLAB SG → 젯슨, 합성 신호, 5초 멈춤): 1 MS/s 0.90–1.64초, 2 MS/s 0.83–1.04초, 0.25 MS/s 0.86–4.80초(같은 연결에서 멈춤을 되풀이할수록 늦음). 그래서 밀림 표시의 "2초 안"(요구사항 FR-12)은 1 MS/s 이상에서만 지킵니다. 근거는 `construction/sg-app/measurements.md`의 2차입니다.
- TCP 모드(기본): 같은 까닭으로 무응답 10초 닫기도 멈춘 때부터 10초보다 받아 둔 양만큼 늦게 닫습니다. 0.25 MS/s에서는 약 10.7–14.5초로 계산했습니다(젯슨과는 재지 않음).
- UDP 모드(실험 기능): 받는 쪽 포트 닫힘은 Windows가 ICMP 알림(보낸 소켓의 10054)을 줄 때만 셉니다(`Stats.udpPortClosed`, `run_signal_board`의 UDP 줄 "받는 포트 닫힘 N번"). Windows는 이 알림을 보내는 수를 제한합니다. 작업용 PC에서 닫힌 루프백 포트로 초당 700개를 2초씩 보내면 한 번에 431–569개만 나갔고, 약 1분 동안 합계 3,000개가 나간 뒤에는 1–2분 동안 하나도 나가지 않았습니다(2026-12-07, Python으로 잼. `docs/environment.md`의 "루프백 ICMP 알림"). 2026-12-06 데스크톱 MATLAB에서 `tSgApp`을 돌린 다음 수십 초 동안 알림이 나가지 않은 일(Windows의 ICMP 통계도 늘지 않음)도 이 제한으로 봅니다(확인하지 않음). 그동안은 받는 쪽이 사라져도 이 수가 늘지 않고, 단위 시험 U14가 미완료로 끝날 수 있습니다. 전송은 알림과 상관없이 이어집니다.
- UDP 모드(실험 기능): SG의 포트가 Windows가 막아 둔 UDP 포트 범위(`netsh int ipv4 show excludedportrange protocol=udp`)에 들어가면 UDP 소켓을 묶지 못해(10013) TRANSPORT(UDP)에 −5로 답합니다(DATA 경로는 TCP 그대로). 젯슨 표시기는 −5를 "설정 거부"로 보고 시작하지 않습니다. 작업용 PC에서는 50000 이상에만 그런 범위가 있어(2026-12-06·07 확인, `docs/environment.md`의 "Windows의 UDP 제외 포트 범위") 기본 포트 5000은 해당하지 않습니다. 범위는 바뀔 수 있고 다른 PC에서는 보지 않았으므로, 포트를 바꾸거나 다른 PC에서 띄울 때는 이 명령으로 범위를 보고 피합니다.
- UDP 모드(실험 기능): 전송 중 SG의 최대 밀림이 건너뛰는 기준(0.2초)에 가깝습니다(2026-12-07, 작업용 PC 안 P7에서 최대 176.1 ms, 젯슨 표시기와의 G1–G2에서 SG가 잰 최대 171.0 ms). 오래 보내면 건너뜀이 생깁니다. 젯슨 실측(2026-12-23, RTX 노트북의 SG → 젯슨 USB, 1 MS/s 1채널, 합성 신호)의 30분 전송 한 번에서 8번에 걸쳐 3,860,280 샘플(약 3.86초 분량)을 건너뛰었고(PC에 Windows 백그라운드 작업이 돌던 때), PC가 한가해진 것을 보고 시작한 UDP 5분 회차 8개 가운데 4개에서도 건너뜀이 있었습니다. 거의 모두 PC 전체 CPU가 튄 때와 겹쳤지만 원인은 가리지 못했습니다(작업 261205-udp-data의 4.2, `docs/aidlc/intents/261205-udp-data/operation/validation.md`).
- 원격 명령에는 인증이 없습니다(위 "원격 명령").
- 원격 명령의 답은 `timer` 주기와 MATLAB이 바쁜 정도에 따라 늦어집니다. 한 주기에 100줄까지 실행하고 나머지는 다음 주기로 넘깁니다.
- 전송 중에 MATLAB이 비정상 종료한 적이 있습니다. 상태를 읽는 방법과 관계가 있어 아래에 따로 적습니다.

### MATLAB 비정상 종료와 상태 읽기

전송 중에 MATLAB이 접근 위반(0xC0000005)으로 끝나거나, 읽은 구조체에 늘 있는 필드가 없다는 오류(`MATLAB:nonExistentField`)가 난 적이 있습니다. MATLAB의 `timer` 콜백은 실행 중인 코드의 문장 사이에도 끼어드는데, 명령 창이나 스크립트가 객체의 구조체 속성을 읽는 사이 콜백이 같은 속성을 바꾸면 두 증상이 납니다. SG 코드 없이 객체 하나와 `timer`만으로도 나서(2026-12-30, 작업용 PC, R2026b Update 1 `-batch`, 8초씩. 접근 위반은 콜백이 그 속성을 읽어 고친 뒤 다시 넣는 판에서 18번 중 12번, 새 구조체로 바꾸기만 하는 판에서 10번 중 1번, 다른 속성만 바꾸는 대조에서 10번 중 0번) MATLAB 쪽의 결함으로 봅니다. SG는 이 겹침을 피하는 읽기 길을 둡니다.

SG에서도 확인했습니다. 부른 쪽이 바로 계산하던 고치기 전 코드와 `timer`에서 받는 지금 코드를 견준 것입니다(2026-12-31, 작업용 PC, R2026b Update 1 `-batch`, 합성 신호, 127.0.0.1, 회차마다 새 MATLAB).

| 전송 중에 `statusSnapshot()`을 되풀이해 부름 | 지금 코드 | 고치기 전 코드 |
| --- | --- | --- |
| TCP 250 kS/s, 4초 동안 쉬지 않고(단위 시험 `statusSnapshotDuringStreaming`) | 30번 중 접근 위반과 읽기 오류 0번 | 10번 중 접근 위반 2번, `nonExistentField` 1번 |
| UDP 1 MS/s, 10초 동안 0.2초마다 또는 쉬지 않고 | 30번 중 접근 위반과 읽기 오류 0번 | 10번 중 접근 위반 3번 |

지금 코드로 상태를 읽지 않고 1 MS/s를 30분씩 보낸 네 번(데스크톱 MATLAB, TCP)도 비정상 종료 없이 손실 0으로 끝났습니다. 횟수를 정해 확인한 것이라 앞으로도 나지 않는다는 뜻은 아닙니다.

| 전송 중에 읽는 것 | 써도 되는가 |
| --- | --- |
| `app.statusSnapshot()` | 씁니다. SG의 `timer`가 다음 주기의 끝에 계산해 준 값을 받으므로 한 주기(약 0.05초)쯤 기다립니다(1 MS/s TCP 전송 중 0.25초마다 200번: 중앙값 0.036초, 95번째 백분위수 0.055초). UDP로 보낼 때는 0.1–0.2초가 걸리기도 하고(MATLAB 네 개를 나란히 돌린 시험에서는 한 번에 0.7초까지), SG를 띄운 직후의 첫 번째는 0.4–2.5초 걸립니다(그동안 창을 만드는 것으로 보입니다). `timer` 콜백 안에서 부르거나 SG의 `timer`가 멈춰 있으면 바로 계산합니다. `timer`가 도는데도 400번(약 2–6초)을 쉬도록 답이 없으면 그때도 바로 계산하는데, 이때는 다시 겹칠 수 있으므로 `app.SnapshotTimeouts`에 횟수를 남깁니다(0이 정상) |
| 화면 칸의 글자(`app.Controls.State.Text` 등), 숫자 하나(`app.Settings.LevelDbfs` 등) | 써도 되는 것으로 봅니다. SG 없는 시험(글자와 숫자를 8초씩 6번씩)에서는 이상이 없었습니다. 논리값 하나는 따로 재지 않았습니다. 다만 12-25의 비정상 종료 하나는 시험 순서로 미루어 보면 화면 글자만 읽던 때였습니다 |
| `app.Board.Stats`, `app.Board.State`, `app.Board.Config`, `app.TickDurations`, `app.UdpTickDurations` | 바로 읽지 않습니다. 앞의 셋은 `statusSnapshot()`의 `SentSamples`, `LagSeconds`, `BoardState`, `Config`로 봅니다. `TickDurations`는 `app.close()` 뒤에 읽습니다 |
| `run_signal_board`, `run_skeleton_board` | 도는 동안 통계를 찍을 때(`ReportEvery`, 기본 5초마다) `Stats`를 바로 읽습니다(고치지 않았습니다). `ReportEvery=0`이면 `timer`를 멈춘 뒤에만 읽습니다 |

지난 비정상 종료는 14번 적혀 있습니다(위의 재현에서 일부러 낸 것은 빼고): 12-05 6번, 12-07 3번, 12-30 1번(작업용 PC, Update 1), 12-24 1번, 12-25 3번(RTX 노트북, Update 3). 그 가운데 12번은 명령 창 쪽 코드가 SG의 상태를 읽던 때이고(2번은 시험 순서로 추정), 2번은 가리지 못했습니다.

아직 모르는 것:

- 12-30 11:34의 비정상 종료(데스크톱 MATLAB, 젯슨으로 0.5 MS/s 전송 중)가 이 겹침 때문인지. 오류가 난 자리가 SG 없는 시험의 것과 달랐습니다.
- 화면만 쓸 때(칸에 값을 넣거나 단추를 누르는 콜백이 `timer`와 겹칠 때)도 나는지.

`timer` 콜백이 MATLAB의 시간을 거의 다 쓰면 명령 창 쪽 코드는 `statusSnapshot()`이 아니어도 거의 나아가지 못합니다(작업용 PC, SG 없는 시험, 1 ms 주기 `timer`가 한 번에 3 ms씩 일하게 함: 2026-12-30에 MATLAB 네 개를 나란히 돌렸을 때는 띄우는 시간까지 넣은 60초 안에 반복문 한 바퀴를 끝내지 못했고, 12-31에 혼자 돌렸을 때는 첫 바퀴에 9.7초가 걸림). SG의 `timer`만으로는 그 정도가 되지 않지만, 같은 MATLAB에서 다른 `timer`를 촘촘히 돌리면 `statusSnapshot()`이 늦게 돌아옵니다(1 ms 주기 `timer`를 함께 돌린 시험에서 한 번에 가장 오래 걸린 값: 하나씩 돌리면 0.4–2.0초, 두 개를 나란히 돌리면 10.9초까지. 고치기 전 코드는 나란히 돌려 1.4초까지였습니다. 가장 오래 걸린 때에는 전송도 끊겼습니다).

근거와 횟수: 작업 261230-sg-matlab-crash의 [시험 결과](../../../docs/aidlc/intents/261230-sg-matlab-crash/construction/build-and-test.md)와 [구현 기록](../../../docs/aidlc/intents/261230-sg-matlab-crash/construction/sg-safe-read/design.md)
