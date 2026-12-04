# MATLAB SG (가상 보드)

팀 SDR ICD v1.0의 보드처럼 동작하는 MATLAB 프로그램입니다. 접속을 받고, 접속한 쪽이 정한 수신 설정대로 IQ를 만들어 보냅니다.
아직 SG 화면은 없습니다(`sg-app` 단위에서 만듦). 신호는 설정 객체(`SgSettings`)와 신호 생성기(`SignalSource`)가 만들고, 화면 없이 `run_signal_board`로 실행합니다.
신호 종류: CW 톤, 디지털 변조(BPSK, QPSK, 8PSK, 16QAM, 64QAM, RRC 펄스 성형), AM, FM, 잡음만, 신호 + 잡음(SNR).

- 통신 형식과 이 저장소가 정한 처리(가상 보드의 신호 약속 포함): [`docs/interface.md`](../../../docs/interface.md)
- 설계: [`stream-skeleton`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/stream-skeleton/design.md)(가상 보드, CW 톤), [`sg-signals`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-signals/design.md)(신호 생성)
- 시험과 측정 결과: 각 설계 문서와 같은 폴더의 `measurements.md`

## 필요한 것

- MATLAB R2026b
- `SignalSource`(`run_signal_board`)에 필요한 툴박스: Communications Toolbox(`pskmod`, `qammod`), Signal Processing Toolbox(`rcosdesign`, `upfirdn`). 가상 보드와 CW 톤만 쓰는 `run_skeleton_board`는 기본 제품(`tcpserver`, `timer`)만 씁니다
- 젯슨에서 접속하려면 Windows 방화벽 규칙(아래)

## 파일

| 파일 | 내용 |
| --- | --- |
| `+sdrp/` | ICD 메시지를 만들고 읽는 함수, 수신 설정의 범위 검사 |
| `SgSettings.m` | SG 설정 객체(범위 검사, `Changed` 이벤트). 화면과 원격 명령이 함께 쓸 것 |
| `SignalSource.m` | 설정대로 int16 I/Q를 만드는 신호 생성기(가상 보드의 신호원) |
| `DigitalModulator.m` | RRC 펄스 성형 디지털 변조, 심볼 시점 약속 |
| `+sgsig/` | 성상점 표(`constellation`), 정수 위상 계산(`turns`) |
| `run_signal_board.m` | `SignalSource`로 가상 보드를 `timer`로 돌리는 실행 함수 |
| `CwToneSource.m` | 블록 사이가 끊기지 않는 CW 톤 생성(int16 I/Q). `stream-skeleton`의 시험과 측정에 씀 |
| `VirtualBoard.m` | 접속, 상태, 명령 처리, DATA 전송, 통계 |
| `run_skeleton_board.m` | CW 톤 하나로 가상 보드를 돌리는 실행 함수(`stream-skeleton`) |
| `tests/` | 단위 시험 |

## 실행

MATLAB에서 이 폴더로 이동한 뒤 실행합니다.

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
- 한 번에 클라이언트 하나만 받습니다. 접속한 클라이언트가 있으면 다른 접속 시도는 응답을 받지 못합니다.

### Windows 방화벽 (젯슨에서 접속할 때, 한 번)

관리자 PowerShell에서 실행합니다. 젯슨의 USB 주소에서 오는 포트 5000 접속만 허용합니다.

```powershell
New-NetFirewallRule -DisplayName "SDRP 5000 (Jetson USB)" -Direction Inbound -Protocol TCP -LocalPort 5000 -RemoteAddress 192.168.55.1 -Action Allow
```

지울 때: `Remove-NetFirewallRule -DisplayName "SDRP 5000 (Jetson USB)"`

규칙이 없으면 젯슨의 접속 시도가 응답 없이 시간 초과됩니다(2026-12-04 확인).

## 시험

```bash
# 저장소 최상위에서. 단위 시험 95개
matlab -batch "cd sw/host/matlab-sg; r = runtests('tests'); disp(table(r)); assertSuccess(r)"
```

`tSignalSource`는 측정값(전력, EVM, 이득 위상, 최대 차이 등)을 `log`로 남깁니다. 함께 보려면 `runtests('tests', LoggingLevel="Detailed")`로 돌립니다.

ICD 적합성(참조 클라이언트가 가상 보드를 검사):

```bash
# 1) MATLAB에서: run_skeleton_board(BindAddress="127.0.0.1")
# 2) 다른 창에서:
python sw/shared/sdrp/pc_client.py --host 127.0.0.1 --fc 915000000 --fs 1000000 --bw 1000000 --blocks 100 --output output/sdrp
```

`PASS: sequence, continuity, size`가 나오면 통과입니다. `--expect-sim`은 쓰지 않습니다(참조 모의 보드의 톤을 기대하는 검사).

다른 신호로 검사하려면 `run_signal_board(BindAddress="127.0.0.1", Port=5100, Waveform="digital", Modulation="16qam", SymbolRate=250000)`처럼 띄우고 `pc_client.py`에 `--port 5100`을 붙입니다. 2 MS/s에서 16QAM, 64QAM, 잡음만으로 30초씩 검사한 결과는 `sg-signals`의 `measurements.md`(S2)에 있습니다.

## 알려진 제한

- 실행 중에 RF 주파수를 바꾸면 그 지점에서 위상이 튈 수 있습니다. 위상은 샘플 번호에서 계산하므로(ADR-03) 샘플 `n`에서의 회전 각은 항상 `2π·(RF − fc)·n/fs`입니다.
- 실행 중에 변조 방식, 심볼률, 롤오프를 바꾸면 디지털 변조를 새로 시작합니다. 심볼 시점은 계속 `n mod sps = 0`이고, 바뀐 지점 앞뒤 약 10심볼은 과도 구간입니다.
- 받는 쪽이 느려 쓰기가 5초 넘게 막히면 연결을 닫고 다시 접속을 기다립니다. 이 경로는 단위 시험이 없습니다(관측 못 함).
- MATLAB이 다른 일로 바쁘면 `timer`가 늦어집니다. 늦어진 만큼은 버리지 않고 이어서 보내며, 가장 크게 밀린 시간을 통계에 남깁니다.
