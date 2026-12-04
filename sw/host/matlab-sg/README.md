# MATLAB SG (가상 보드)

팀 SDR ICD v1.0의 보드처럼 동작하는 MATLAB 프로그램입니다. 접속을 받고, 접속한 쪽이 정한 수신 설정대로 IQ를 만들어 보냅니다.
지금은 SG 화면이 없는 뼈대(`stream-skeleton` 단위)이고, 신호는 CW 톤 하나입니다.

- 통신 형식과 이 저장소가 정한 처리: [`docs/interface.md`](../../../docs/interface.md)
- 설계: [`docs/aidlc/intents/261203-matlab-sg-jetson/construction/stream-skeleton/design.md`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/stream-skeleton/design.md)
- 시험과 측정 결과: 같은 폴더의 `measurements.md`

## 필요한 것

- MATLAB R2026b (기본 제품의 `tcpserver`, `timer`만 씁니다. 추가 툴박스는 필요하지 않습니다)
- 젯슨에서 접속하려면 Windows 방화벽 규칙(아래)

## 파일

| 파일 | 내용 |
| --- | --- |
| `+sdrp/` | ICD 메시지를 만들고 읽는 함수, 수신 설정의 범위 검사 |
| `CwToneSource.m` | 블록 사이가 끊기지 않는 CW 톤 생성(int16 I/Q) |
| `VirtualBoard.m` | 접속, 상태, 명령 처리, DATA 전송, 통계 |
| `run_skeleton_board.m` | `timer`로 가상 보드를 돌리는 실행 함수 |
| `tests/` | 단위 시험 |

## 실행

MATLAB에서 이 폴더로 이동한 뒤 실행합니다.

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
# 저장소 최상위에서. 단위 시험 35개
matlab -batch "cd sw/host/matlab-sg; r = runtests('tests'); disp(table(r)); assertSuccess(r)"
```

ICD 적합성(참조 클라이언트가 가상 보드를 검사):

```bash
# 1) MATLAB에서: run_skeleton_board(BindAddress="127.0.0.1")
# 2) 다른 창에서:
python sw/shared/sdrp/pc_client.py --host 127.0.0.1 --fc 915000000 --fs 1000000 --bw 1000000 --blocks 100 --output output/sdrp
```

`PASS: sequence, continuity, size`가 나오면 통과입니다. `--expect-sim`은 쓰지 않습니다(참조 모의 보드의 톤을 기대하는 검사).

## 알려진 제한

- 실행 중에 `RfHz`를 바꾸면 그 지점에서 톤의 위상이 이어지지 않습니다. 신호 생성 단위(`sg-signals`)에서 다룹니다.
- 받는 쪽이 느려 쓰기가 5초 넘게 막히면 연결을 닫고 다시 접속을 기다립니다. 이 경로는 단위 시험이 없습니다(관측 못 함).
- MATLAB이 다른 일로 바쁘면 `timer`가 늦어집니다. 늦어진 만큼은 버리지 않고 이어서 보내며, 가장 크게 밀린 시간을 통계에 남깁니다.
