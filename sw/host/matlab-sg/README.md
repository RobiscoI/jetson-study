# MATLAB SG (가상 보드)

팀 SDR ICD v1.0의 보드처럼 동작하는 MATLAB 프로그램입니다. 접속을 받고, 접속한 쪽이 정한 수신 설정대로 IQ를 만들어 보냅니다.
신호는 설정 객체(`SgSettings`)와 신호 생성기(`SignalSource`)가 만듭니다. SG 화면(`SgApp`)에서 설정을 바꾸고 상태를 보거나, 화면 없이 `run_signal_board`로 실행합니다.
SG 화면을 띄우면 다른 프로그램도 원격 명령(SCPI 형태의 텍스트 줄, TCP 5025)으로 같은 설정을 바꾸고 물어볼 수 있습니다.
신호 종류: CW 톤, 디지털 변조(BPSK, QPSK, 8PSK, 16QAM, 64QAM, RRC 펄스 성형), AM, FM, 잡음만, 신호 + 잡음(SNR).

- 통신 형식과 이 저장소가 정한 처리(가상 보드의 신호 약속 포함): [`docs/interface.md`](../../../docs/interface.md)
- 원격 명령의 명령 목록, 오류, 처리 규칙: [`docs/interface.md`의 "SG 원격 명령"](../../../docs/interface.md#sg-원격-명령)
- 설계: [`stream-skeleton`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/stream-skeleton/design.md)(가상 보드, CW 톤), [`sg-signals`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-signals/design.md)(신호 생성), [`sg-app`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-app/design.md)(SG 화면), [`sg-scpi`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-scpi/design.md)(원격 명령)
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
| `+sgapp/` | SG 화면의 글자 함수(연결 상태, 경고, 전송 속도, 밀림·클리핑 표시 판단, 원격 명령 줄, MHz 칸 읽기) |
| `ScpiServer.m` | 원격 명령 서버(TCP 접속 하나, 줄 나누기, 한 주기의 상한, 답 보내기, 알림) |
| `+sgscpi/` | 원격 명령 해석기(`Interpreter`: 머리·값·단위 해석, 오류 대기열, 공통 명령)와 명령 표(`commandTable`) |
| `+sdrp/` | ICD 메시지를 만들고 읽는 함수, 수신 설정의 범위 검사 |
| `SgSettings.m` | SG 설정 객체(범위 검사, `Changed` 이벤트). 화면과 원격 명령이 함께 쓴다 |
| `SignalSource.m` | 설정대로 int16 I/Q를 만드는 신호 생성기(가상 보드의 신호원) |
| `DigitalModulator.m` | RRC 펄스 성형 디지털 변조, 심볼 시점 약속 |
| `+sgsig/` | 성상점 표(`constellation`), 정수 위상 계산(`turns`) |
| `run_signal_board.m` | `SignalSource`로 가상 보드를 `timer`로 돌리는 실행 함수 |
| `CwToneSource.m` | 블록 사이가 끊기지 않는 CW 톤 생성(int16 I/Q). `stream-skeleton`의 시험과 측정에 씀 |
| `VirtualBoard.m` | 접속, 상태, 명령 처리, DATA 전송, 통계 |
| `run_skeleton_board.m` | CW 톤 하나로 가상 보드를 돌리는 실행 함수(`stream-skeleton`) |
| `tests/` | 단위 시험. `tests/helpers/`는 시험이 쓰는 보조 클래스(`runtests('tests')`가 시험으로 읽지 않는 곳). `tests/scpi_check.py`는 띄운 SG에 접속하는 원격 명령 시험 스크립트(Python) |

## 실행

MATLAB에서 이 폴더로 이동한 뒤 실행합니다.

### SG 화면

```matlab
app = SgApp();                                        % USB 네트워크 주소(192.168.55.100:5000)에서 접속을 받는다
app = SgApp(BindAddress="127.0.0.1", Port=5100);      % PC 안에서 시험
app.Settings.RfHz = 916e6;                            % 명령 창에서 바꿔도 화면이 따라온다
s = app.statusSnapshot();                             % 상태 칸과 같은 값(구조체)
app.close();                                          % 창을 닫아도 같다
```

- RF 출력은 꺼진 채 시작합니다. 칸에서 값을 확정하면(Enter, 다른 칸으로 이동, 목록 선택, 버튼) 바로 적용됩니다. 범위 밖이면 칸이 이전 값으로 돌아가고 알림 칸에 이유가 빨간 글자로 나옵니다. RF 주파수 칸은 MHz입니다.
- 지금 신호 종류에 쓰지 않는 칸은 흐리게 보입니다.
- 주소와 포트는 연결이 없을 때만 바꿀 수 있습니다. [다시 열기]가 실패하면 이전 주소로 다시 엽니다. 처음 열기에 실패해도 창이 뜨고 연결 상태가 "포트 열기 실패"입니다.
- 수신 설정과 경고(수신 대역 밖, 심볼률 불일치, 클리핑)는 표시기가 START를 보낸 뒤 전송 중에 보입니다.
- 변수만 지우면(`clear app`) 창과 `timer`가 남습니다. 창을 닫거나 `app.close()`를 부릅니다.
- 연결 칸의 "접속한 쪽"에 표시기의 주소:포트가 보입니다.
- 받는 쪽이 따라오지 못해 보낼 몫이 0.2초 넘게 밀리면 상태 칸의 "밀림" 줄에 주황 글자 "밀림 n.n s"가 나오고, 0.1초 아래로 1초가 지나면 지워집니다. 옆에 그 전송에서 가장 크게 밀린 값이 보입니다.
- 받는 쪽이 10초 동안 받지 않으면(보낸 샘플 수가 늘지 않으면) 연결을 닫고 "대기"로 돌아갑니다. 알림 칸에 "무응답 10초: 연결을 닫음"이 남습니다.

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

### Windows 방화벽 (젯슨에서 접속할 때, 한 번)

관리자 PowerShell에서 실행합니다. 젯슨의 USB 주소에서 오는 포트 5000 접속만 허용합니다.

```powershell
New-NetFirewallRule -DisplayName "SDRP 5000 (Jetson USB)" -Direction Inbound -Protocol TCP -LocalPort 5000 -RemoteAddress 192.168.55.1 -Action Allow
```

지울 때: `Remove-NetFirewallRule -DisplayName "SDRP 5000 (Jetson USB)"`

규칙이 없으면 젯슨의 접속 시도가 응답 없이 시간 초과됩니다(2026-12-04 확인).

## 시험

```bash
# 저장소 최상위에서. 단위 시험 210개
matlab -batch "cd sw/host/matlab-sg; r = runtests('tests'); disp(table(r)); assertSuccess(r)"
```

`tSgApp`은 창을 띄워(`matlab.uitest`) 칸에 입력하고 버튼을 누릅니다. `-batch`에서도 돌고, 도는 동안 창이 잠깐씩 보입니다. 포트 5100–5199를 씁니다. 원격 명령 시험(`tScpiServer`, `tSgApp`의 원격 명령 시험)은 49153–65152에서 고른 포트를 쓰고, 기본 포트를 보는 시험 하나는 5025를 씁니다(5025를 다른 프로그램이 쓰고 있으면 그 시험은 미완료로 끝납니다).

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
- 보낼 때 막히지 않습니다. 운영체제가 받아 주는 만큼만 넘기고, 넘기지 못한 나머지는 보관했다가 다음 `step()`에 이어 넘깁니다. 보관한 것이 있는 동안에는 새 DATA를 만들지 않으므로 보관은 한 번의 `step()`에서 만든 DATA 묶음 하나(0.5초 분량까지. DATA 하나가 0.5초보다 길면 DATA 하나)까지이고, 받는 쪽이 멈춘 동안의 몫은 밀림으로 남았다가 다시 읽으면 빈틈 없이 따라잡습니다. "보낸 샘플 수"(`Stats.streamSamples`)는 운영체제에 넘긴 양입니다.
- 운영체제의 송신 버퍼는 샘플률과 채널 수에 비례해 0.25초 분량으로 잡습니다(`SendBufferSeconds`, PC 안에서 정한 값. 근거는 `construction/sg-app/measurements.md`). 받는 쪽(젯슨)의 수신 버퍼가 더하는 지연은 아직 재지 않았습니다.
- MATLAB이 다른 일로 바쁘면 `timer`가 늦어집니다. 늦어진 만큼은 버리지 않고 이어서 보내며, 가장 크게 밀린 시간을 통계에 남깁니다.
- 받는 쪽이 멈춘 뒤에도 그쪽 운영체제가 받아 두는 동안은 보낼 몫이 밀리지 않으므로, "밀림" 표시는 받아 둔 양만큼 늦게 나옵니다. 받아 두는 양은 바이트 단위라 샘플률이 낮을수록 늦습니다. 젯슨 표시기로 잰 값(2026-12-05, PC의 MATLAB SG → 젯슨, 합성 신호, 5초 멈춤): 1 MS/s 0.90–1.64초, 2 MS/s 0.83–1.04초, 0.25 MS/s 0.86–4.80초(같은 연결에서 멈춤을 되풀이할수록 늦음). 그래서 밀림 표시의 "2초 안"(요구사항 FR-12)은 1 MS/s 이상에서만 지킵니다. 근거는 `construction/sg-app/measurements.md`의 2차입니다.
- 같은 까닭으로 무응답 10초 닫기도 멈춘 때부터 10초보다 받아 둔 양만큼 늦게 닫습니다. 0.25 MS/s에서는 약 10.7–14.5초로 계산했습니다(젯슨과는 재지 않음).
- 2026-12-05 젯슨과의 시험 중 SG를 띄운 MATLAB(`matlab -batch`)이 한 번 접근 위반으로 끝났습니다(0.25 MS/s에서 표시기를 되풀이해 멈추던 중). 같은 진행을 두 번 되풀이했을 때와 1시간 전송에서는 다시 나지 않았고, 원인은 가리지 못했습니다(같은 기록의 "MATLAB 비정상 종료"). 같은 서명(`libut.dll`)의 비정상 종료가 같은 날 PC 안의 시험에서도 났습니다(아래 항목).
- 원격 명령에는 인증이 없습니다(위 "원격 명령").
- 원격 명령의 답은 `timer` 주기와 MATLAB이 바쁜 정도에 따라 늦어집니다. 한 주기에 100줄까지 실행하고 나머지는 다음 주기로 넘깁니다.
- 전송 중에 명령 창이나 스크립트가 SG의 상태(`statusSnapshot()`, `app.Board.Stats` 같은 속성)를 자주 읽으면 MATLAB 쪽 결함을 겪을 수 있습니다. MATLAB의 `timer` 콜백은 실행 중인 코드의 문장 사이에도 끼어드는데, 읽는 사이 콜백이 같은 속성에 새 값을 넣으면 읽은 구조체에 있어야 할 필드가 없다는 오류(`MATLAB:nonExistentField`)가 납니다. 이 PC의 R2026b Update 1에서 SG 없이 handle 객체 하나와 `timer`로도 재현했습니다. 같은 조건의 시험에서 MATLAB이 접근 위반으로 끝나기도 했습니다(같은 결함인지는 확인 못 함). 화면만 쓸 때는 이런 읽기가 없습니다. 원인과 피하는 방법은 따로 찾습니다(2026-12-05, `construction/sg-scpi/measurements.md`).
