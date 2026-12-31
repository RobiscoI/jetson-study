# 스펙트럼 결과: 형식, 기준 계산, 보내는 프로그램

보드에서 받은 IQ의 **모든 프레임**을 FFT하고, 합친 결과만 PC로 보내는 길의 Python 쪽입니다.
보내는 프로그램 `ref_server.py`는 계산을 CPU(numpy)와 젯슨의 GPU 가운데 고릅니다. CPU 쪽 계산은 GPU 결과가 맞는지 견주는 기준이기도 합니다.

```text
보드(모의 보드) ──IQ, 팀 ICD(TCP 5000)──► ref_server.py ──결과 SPF1(TCP 5300)──► PC 화면
                                      받기 → 모든 프레임 FFT → 50 ms분을 합침 → 보내기
```

- 설계: [`spec-link`](../../../docs/aidlc/intents/261230-orin-cuda-fft/construction/spec-link/design.md)
- 잰 결과: [`spec-link/measurements.md`](../../../docs/aidlc/intents/261230-orin-cuda-fft/construction/spec-link/measurements.md)
- 형식 SPF1의 표와 규칙: [`docs/interface.md`의 "스펙트럼 결과 (젯슨 → PC)"](../../../docs/interface.md#스펙트럼-결과-젯슨--pc)

| 파일 | 역할 |
| --- | --- |
| `specframe.py` | 결과 형식 SPF1을 만들고(`pack`) 읽습니다(`unpack`, 소켓에서 온 조각을 잇는 `Parser`) |
| `allframes.py` | 기준 계산 `AllFrames`. 블록을 넣으면(`push`) 만들 수 있는 프레임을 모두 FFT해 쌓고, 꺼내면(`take`) 평균과 최대 유지를 dBFS로 줍니다. numpy, 배정밀도 |
| `ref_server.py` | 보내는 프로그램. 보드에 접속해 받고, 모든 프레임을 계산해 PC로 보냅니다. `--compute cpu`는 위의 `allframes.py`, `--compute gpu`는 젯슨의 GPU 라이브러리([`sw/jetson/spec-gpu`](../../jetson/spec-gpu/README.md))로 계산합니다 |
| `tests/test_*.py` | 단위 시험 |
| `tests/e2e_check.py` | 모의 보드, 보내는 프로그램, PC 자리를 이어 초당 장 수와 데이터량을 재는 스크립트 |

Python 3.6 문법과 표준 라이브러리, numpy만 씁니다. ICD 쪽은 [`../sdrp/sdrp.py`](../sdrp/README.md)를 씁니다. 젯슨으로 옮길 때는 `sw/shared/` 아래의 상대 위치를 그대로 둡니다.

## 한 번에 확인하기

저장소 최상위에서 실행합니다(작업용 PC).

```bash
python -m unittest discover -s sw/shared/spec/tests -v
python sw/shared/spec/tests/e2e_check.py --seconds 20 --runs 2
```

- 첫 줄은 마지막에 `OK`가 나오면 통과입니다. 16초쯤 걸립니다. 표시기의 계산(`sw/jetson/iq-viewer`)과도 견주므로 저장소 전체가 있어야 합니다.
- 둘째 줄은 실행마다 `E2E 1/2 PASS …`를 냅니다. `FAIL`이면 뒤에 어긋난 항목이 나옵니다. 첫 번째는 준비 실행이라 모은 값에서 뺍니다.

## 하나씩 띄우기

터미널 둘을 엽니다. 순서는 상관없습니다(보드가 없으면 2–4초마다 다시 접속합니다).

```bash
# 1) 모의 보드: 톤 하나(중심에서 +fs/16, -6.02 dBFS)를 팀 ICD로 보냅니다
python sw/shared/sdrp/fw_board.py --bind 127.0.0.1 --port 5000

# 2) 보내는 프로그램: 2437 MHz, 2.56 MS/s, 4096점, 50 % 겹침. 끝낼 때는 Ctrl+C
python sw/shared/spec/ref_server.py --board-host 127.0.0.1 --fc 2437000000 --fs 2560000 --nfft 4096 --overlap 50
```

2)의 창에 나오는 줄:

```text
SPEC_LISTEN ip=127.0.0.1 port=5300 format=SPF1          <- PC의 접속을 기다림
SPEC_BOARD_START host=127.0.0.1 port=5000 fc_hz=...     <- 보드가 설정을 받아들였고 IQ가 오기 시작함
SPEC_PC_CONNECT ip=127.0.0.1 port=...                   <- PC가 접속함
SPEC_BOARD_STOP requested status=0 (OK)                 <- Ctrl+C 뒤: STOP을 보냈고 보드가 답함
SPEC_PC_CLOSE reason=server_closed                      <- PC가 붙어 있었으면 그 접속을 닫음
SPECREF {"frames_done": ..., "samples_dropped": 0, "samples_lost": 0, ...}
```

보드가 아직 없으면 `SPEC_BOARD_LOST TimeoutError: timed out` 같은 줄이 나옵니다. 보드를 띄우면 스스로 이어집니다.

## 젯슨에서 GPU로 띄우기

먼저 [`sw/jetson/spec-gpu/README.md`](../../jetson/spec-gpu/README.md)의 "젯슨으로 옮기고 빌드하기"를 한 번 합니다. 그다음 PC에서:

```bash
ssh -t <대상> 'cd ~/jetson-study && python3 sw/shared/spec/ref_server.py --compute gpu --board-host <보드 주소> --fc 2437000000 --fs 25600000 --pc-bind 192.168.55.1 --status-s 1'
```

- `--pc-bind 192.168.55.1`은 USB로 이은 PC만 접속하게 합니다. 유선 랜의 PC에서 보려면 젯슨의 그 랜 주소나 `0.0.0.0`을 줍니다. 그때는 같은 망의 누구나 결과를 볼 수 있습니다.
- `ssh`에 **`-t`를 꼭 줍니다.** 그래야 Ctrl+C가 전해지고, PC의 `ssh`가 갑자기 끝나도 보드에 STOP을 보내고 끝납니다. USB 케이블이 뽑힌 경우는 확인하지 않았습니다. `-t` 없이 띄웠다가 끊기면 젯슨에서 계속 돌며 보드와 포트 5300을 잡고 있습니다. 그때는 `ssh <대상> 'pkill -f ref_server.py'`로 끝냅니다(보드에 STOP을 보내고 끝남).
- SSH가 끊겨도 계속 돌게 하려면 젯슨에서 `nohup python3 … > spec.log 2>&1 &`로 띄웁니다.

`--status-s 1`이면 1초마다 이런 줄이 나옵니다.

```text
SPEC_STATUS state=receiving pc=yes rx_msps=25.56 frames_per_s=12480 results_per_s=20.0 late_ms_max=53.2 queue_max=2/64 lost=0 dropped=0 seq_errors=0 results_dropped=0
```

`rx_msps`가 `--fs`와 비슷하고 `lost`와 `dropped`가 늘지 않으면 됩니다. `late_ms_max`는 결과의 첫 샘플이 도착한 뒤 보낼 때까지의 시간이라 결과 하나의 길이(50 ms)보다 큽니다. 25.6 MS/s에서 밀리지 않으면 53 ms 안팎이고, 샘플 속도가 낮으면 더 큽니다(2.56 MS/s에서 66–70 ms). 갑자기 커지면 계산이 밀린 것입니다. `rx_msps`, `frames_per_s`, `results_per_s`, `late_ms_max`, `queue_max`는 앞 줄 뒤로의 값이고 나머지는 시작한 뒤로의 누적입니다. 터미널에서 Ctrl+S로 화면을 멈춰 두지 않습니다. 오래 두면 이 줄을 적지 못해 계산이 밀립니다.

받아서 그리는 PC 화면은 [`sw/host/spectrum-ui`](../../host/spectrum-ui/README.md)입니다: `sw\host\spectrum-ui\run_specui.cmd --host 127.0.0.1`

## 자주 쓰는 옵션

| 옵션 | 뜻 | 기본 |
| --- | --- | --- |
| `--board-host`, `--board-port` | 보드(모의 보드)의 주소와 포트 | 127.0.0.1, 5000 |
| `--fc`, `--fs`, `--bw` | 중심 주파수, 샘플 속도, RF 대역폭(Hz). `--bw`를 주지 않으면 fs ÷ 1.28(팀 기준) | 2437 MHz, 2.56 MS/s |
| `--compute` | `cpu`(numpy) 또는 `gpu`(젯슨의 GPU 라이브러리) | cpu |
| `--nfft`, `--overlap` | FFT 크기(1024, 4096, 16384)와 겹침(0, 50, 75 %) | 4096, 50 |
| `--period-ms` | 결과 하나에 합치는 신호의 길이 | 50 |
| `--ch-mask`, `--channel` | 받을 채널(1, 2, 3 = 둘 다)과 계산할 채널 하나 | 1, 받는 첫 채널 |
| `--full-scale` | 0 dBFS로 볼 값. 보드 2048, MATLAB SG 32767 | 2048 |
| `--pc-bind`, `--pc-port` | PC의 접속을 받을 주소와 포트. 다른 기기에서 접속하려면 이 기기의 주소(USB로 이은 PC면 192.168.55.1)를 줌. 0.0.0.0이면 모든 망 | 127.0.0.1, 5300 |
| `--duration` | 이 시간(초) 뒤에 스스로 끝냄. 0이면 Ctrl+C까지 | 0 |
| `--status-s` | 이 간격(초)마다 지금 상태를 한 줄 적음. 0이면 적지 않음 | 0 |

끝나는 값:

| 값 | 뜻 |
| --- | --- |
| 0 | 끝내라고 해서 끝냄, 또는 보드가 스스로 정상으로 끝냄. 보드와 끊긴 채였어도 샘플을 받은 적이 있으면 0이므로, 끊겼는지는 `SPEC_BOARD_LOST` 줄로 봅니다 |
| 1 | 이 프로그램의 오류. 포트를 열지 못했을 때, GPU 라이브러리를 열지 못했거나(`SPEC_GPU_FAILED` 줄) 계산하다 GPU 오류가 났을 때도 1 |
| 2 | 보드가 CONFIG나 START를 거절함. 틀린 옵션도 2 |
| 3 | 샘플을 하나도 받지 못함 |
| 4 | 보드가 장애로 끝냄(ACK(STOP)의 `status`가 0이 아님) |

보드가 메시지를 보내다 만 채 멈췄으면 끝나기까지 10초쯤 걸릴 수 있습니다.

MATLAB SG를 보드 대신 쓰려면 `--fs 2000000 --full-scale 32767`을 줍니다. SG는 250 kS/s, 500 kS/s, 1 MS/s, 2 MS/s만 받아 기본값(2.56 MS/s)은 거절합니다(끝나는 값 2). SG와 이어서 돌려 본 적은 아직 없습니다.

## 숫자 읽는 법

끝날 때 나오는 `SPECREF {…}` 줄의 값입니다. 앞의 넷은 결과의 머리에도 들어 있습니다.

| 이름 | 뜻 | 정상 |
| --- | --- | --- |
| `samples_lost` | 보드에서 오지 않은 샘플. 모의 보드는 샘플을 버리지 않으므로 늘 0. 받기가 따라갔는지는 모의 보드의 `FWBOARD` 줄에서 `max_backlog_bytes`(보드에 밀린 양)가 64 MiB보다 작은지로 봄 | 0 |
| `samples_dropped` | 받았지만 계산이 밀려 버린 샘플. 0이 아니면 이 기기가 그 샘플 속도를 못 따라감 | 0 |
| `results_dropped` | PC가 없거나 느려서 버린 결과. 이 값이 늘어도 IQ를 놓친 것은 아님 | PC가 붙어 있는 동안 늘지 않음 |
| `frames_done` | 계산한 프레임. 끊김이 없으면 `(samples_in − nfft) ÷ hop`의 몫 + 1 | 셈과 같음 |
| `seq_errors` | ICD의 순번(`seq`)이 이어지지 않거나 샘플 번호(`first_sample`)가 뒤로 간 횟수 | 0 |
| `samples_unused` | 끊긴 자리에서 프레임을 못 채우고 버린 샘플 | 0 |
| `queue_max`, `queue_blocks` | 계산을 기다린 DATA가 가장 많았을 때의 수와, 대기열에 넣을 수 있는 수 | `queue_max`가 훨씬 작음 |
| `cpu_s`, `elapsed_s` | 쓴 CPU 시간과 걸린 시간. 나누면 코어 하나를 얼마나 썼는지 나옴 | |

## 한계

- `--compute cpu`는 numpy라 25.6 MS/s를 따라가는 것이 목표가 아닙니다. 2.56, 5.12 MS/s에서 씁니다. 25.6 MS/s는 `--compute gpu`로 합니다.
- `--compute gpu`로 25.6 MS/s를 받는 것은 **DATA 하나가 65,536샘플일 때** 확인했습니다(Jetson Orin Nano Super, 합성, 60초). DATA의 크기는 이 프로그램이 `--pkt-samples`로 요청하고 기본이 65,536입니다. 줄이면 처리할 개수가 늘어 못 따라갑니다. 25.6 MS/s에서 4,096샘플씩이면 받은 것의 70 %를 버렸습니다. 16,384샘플은 버린 것이 없었지만 CPU 코어를 0.94개 쓰고 대기열이 35/64까지 찼습니다(둘 다 20초 한 번).
- 실제 보드와 이어 보지 않았습니다. `fw_board.py`로 통과한 결과는 "보드에서 됨"이 아닙니다.
- Jetson Nano 2GB: Nano 미확인.
