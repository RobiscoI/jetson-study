# 젯슨 IQ 표시기

팀 SDR ICD v1.0의 PC 역할로 보드(또는 MATLAB 가상 보드)에 접속해 IQ를 받고, 젯슨의 모니터에 그립니다.
창에서 수신 설정을 정해 시작·정지하고, 스펙트럼·히스토그램·시간 파형과 측정값을 봅니다(`viewer-core` 단위).

- 통신 형식과 검사 규칙: [`docs/interface.md`](../../../docs/interface.md)
- 설계: [`viewer-core/design.md`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/viewer-core/design.md) (뼈대는 [`stream-skeleton/design.md`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/stream-skeleton/design.md))
- 시험과 측정 결과: 각 설계와 같은 폴더의 `measurements.md`

## 필요한 것

| 항목 | 젯슨에서 확인한 버전 | 비고 |
| --- | --- | --- |
| Python | 3.6.9 | 3.6 문법만 씁니다 |
| numpy | 1.13.3 | 시스템 패키지 |
| PyQt5 | 5.10.1 | 시스템 패키지. 창을 쓸 때만 필요 |
| pyqtgraph | 0.10.0 | 창을 쓸 때만 필요. 아래 "pyqtgraph 준비" |
| 공통 모듈 | `sw/shared/sdrp/` | 이 폴더와 같은 상대 위치에 함께 옮깁니다 |

`--no-gui`로 실행하면 PyQt5와 pyqtgraph 없이 동작합니다.

## pyqtgraph 준비

Ubuntu 18.04의 `python3-pyqtgraph_0.10.0-1_all.deb`는 의존 패키지로 `python3-pyqt4 | python3-pyside`를 요구합니다. 젯슨에는 PyQt5만 있어서 `dpkg -i`로는 설치가 끝나지 않습니다.
pyqtgraph 0.10.0 자체는 PyQt5에서 동작하고 순수 Python이므로, 패키지를 **설치하지 않고 사용자 폴더에 풀어서** 씁니다. `sudo`가 필요 없고 시스템 패키지를 건드리지 않습니다.

```bash
# PC에서: 받아서 해시를 확인하고 젯슨으로 옮긴다 (.deb는 저장소에 넣지 않는다)
curl -O http://ports.ubuntu.com/ubuntu-ports/pool/universe/p/python-pyqtgraph/python3-pyqtgraph_0.10.0-1_all.deb
sha256sum python3-pyqtgraph_0.10.0-1_all.deb   # e1552298cc4a3b727c93ea8c30f37a043911e4ef94655cd606be9d57c4498626
scp python3-pyqtgraph_0.10.0-1_all.deb <젯슨>:~/jetson-study/vendor/

# 젯슨에서: 풀기
cd ~/jetson-study/vendor && dpkg-deb -x python3-pyqtgraph_0.10.0-1_all.deb python3-pyqtgraph
```

- `run_viewer.sh`가 `~/jetson-study/vendor/python3-pyqtgraph/` 아래를 찾아 `PYTHONPATH`에 넣습니다. 다른 위치에 풀었으면 환경 변수 `IQVIEWER_VENDOR`에 `…/usr/lib/python3/dist-packages` 경로를 적습니다.
- 지울 때: `rm -rf ~/jetson-study/vendor/python3-pyqtgraph`
- 이 방법은 2026-12-04에 정했습니다(ADR-06의 개정).

## 실행

젯슨에서 실행합니다. SSH로 접속해 실행해도 창은 젯슨에 연결된 모니터에 뜹니다.

```bash
cd ~/jetson-study/sw/jetson/iq-viewer
sh run_viewer.sh                                   # 창이 뜨고 [시작]을 기다린다. 처음 값: 192.168.55.100:5000, 915 MHz, 1 MS/s
sh run_viewer.sh --start                           # 창이 뜨자마자 시작
sh run_viewer.sh --start --ch-mask 3 --show-ch 2   # 두 채널을 받고 RX2를 그림
sh run_viewer.sh --start --graphs spectrum         # 스펙트럼만 켬
sh run_viewer.sh --start --duration 30 --screenshot out.png   # 30초 뒤 창을 닫으며 화면을 저장 (측정용)
sh run_viewer.sh --no-gui --duration 30            # 창 없이 바로 받기 시작해 30초 뒤 요약을 출력 (측정용)
```

### 화면

- 왼쪽 위 **수신 설정**: 주소, 포트, 중심 주파수(MHz, 1 Hz 단위까지), 샘플률(목록 0.25·0.5·1·2 MS/s, 직접 입력 가능), 대역폭, 채널(RX1, RX2, RX1+RX2), 이득, 블록 크기, 풀스케일. [시작]을 누르면 CONFIG와 START를 보냅니다. 동작 중에는 칸이 잠기고 [정지]만 누를 수 있습니다. 설정을 바꾸려면 [정지] 뒤 바꾸고 [시작]을 누릅니다.
- 입력 형식이 틀리면(예: 1 Hz보다 작은 단위, 지원 범위 밖의 값) 버튼 아래에 빨간 글자로 이유를 적고 접속하지 않습니다. 보드가 거부하면 상태가 "설정 거부"가 되고 오류 이름이 나옵니다.
- 왼쪽 가운데 **표시**: 그릴 채널(받는 채널만 고를 수 있음), 그래프 켜고 끄기, FFT 크기(1024·2048·4096)와 평균 횟수(1–32), 시간 파형의 샘플 수(256–16384). 동작 중에도 바꿀 수 있고 다음 갱신(50 ms)부터 반영됩니다. 끈 그래프는 계산하지 않습니다.
- 왼쪽 아래 **측정값**: 상태, 수신 설정, 수신 전력(dBFS. 모두 0이면 "신호 없음"), 피크(RF MHz, 중심과의 차이, 크기), 받은 샘플률, 손실·오류, 초당 그린 횟수.
- 오른쪽: 켜진 그래프만 격자로 놓습니다. 스펙트럼은 첫 줄 전체, 나머지는 둘째 줄에 나란히 놓습니다.
  - 스펙트럼: 가로축 눈금은 RF 주파수(MHz)입니다.
  - 히스토그램: I와 Q를 128칸으로 따로 그리고, ±풀스케일에 빨간 점선을 긋습니다. 제목에 I·Q 표준편차와 양 끝 칸에 들어간 비율(클리핑의 표시)을 적습니다.
  - 시간 파형: 최신 N개 샘플의 I와 Q, 가로축 ms.

창이 떠 있는 동안 1초마다, 그리고 상태가 바뀔 때 시각이 붙은 상태 줄을 출력합니다(`--quiet`로 끔). 창을 닫으면 `SUMMARY {…}` 한 줄(JSON)을 출력합니다.

| 옵션 | 기본값 | 내용 |
| --- | --- | --- |
| `--host`, `--port` | 192.168.55.100, 5000 | 보드의 주소(창에서는 처음 값) |
| `--fc`, `--fs`, `--bw` | 915000000, 1000000, 1000000 | 중심 주파수, 샘플률, 대역폭(Hz) |
| `--ch-mask`, `--show-ch` | 1, 받는 첫 채널 | 받을 채널(1, 2, 3)과 그릴 채널(1, 2) |
| `--gain-mode`, `--gain-db` | 0, 0 | 보드에 그대로 전달 |
| `--pkt-samples` | 4096 | DATA 하나의 채널당 샘플 수 |
| `--full-scale` | 32767 | 0 dBFS로 볼 int16 값 |
| `--nfft`(`--fft`), `--navg` | 4096, 8 | FFT 크기와 평균 횟수(1–32) |
| `--time-samples` | 2048 | 시간 파형의 샘플 수(256–16384) |
| `--graphs` | spectrum,histogram,time | 처음에 켤 그래프(쉼표로 구분) |
| `--start` | 끔 | 창이 뜨자마자 시작 |
| `--quiet` | 끔 | 창에서 상태 줄을 출력하지 않음 |
| `--no-gui`, `--duration`, `--screenshot` | 끔, 0, 없음 | 측정과 기록용. `--no-gui`는 옵션의 설정으로 바로 시작 |

`SUMMARY`에는 받은 샘플 수, 손실, 순서 오류, 미확인 구간, 형식 오류, 톤의 위치와 크기, CPU 시간, 가장 컸던 메모리, 창에서는 초당 그린 횟수(첫 1초를 뺀 1초 구간들의 중앙값, 5·95번째 백분위수, 최솟값)가 들어 있습니다. 수신 설정은 마지막으로 보낸 값입니다.
종료 코드는 0(정상), 2(보드가 설정을 거부), 3(샘플을 하나도 받지 못함)입니다.

### 상태

`수신 중 | 998,586 샘플/s | 손실 0 | 순서 오류 0 | 미확인 구간 0 | 형식 오류 0 | 접속 1회 | 초당 20.0회 그림 | 전력 -30.31 dBFS | 피크 915.062500 MHz (+62.500 kHz), -30.3 dBFS`

| 상태 | 뜻 |
| --- | --- |
| 정지 | 시작 전, 또는 [정지]로 ACK(STOP)을 받고 끝남(ACK(STOP)의 status가 0이 아니면 이유에 오류를 적는다). 보드가 스스로 전송을 끝낸 경우도 같다 |
| 접속 중 | 보드에 접속하는 중(제한 2초) |
| 연결 안 됨 | 시작한 뒤 한 번도 받지 못한 채 접속하지 못했다. 실패하고 2초 뒤 다시 접속한다 |
| 설정 중 | CONFIG, START를 보내고 ACK를 기다린다(각 5초) |
| 수신 중 | DATA를 받고 있다. 2초 넘게 DATA가 없으면 "(응답 없음 N초)"를 붙이고, 10초가 되면 끊고 다시 접속한다 |
| 연결 끊김 | 받던 중에 연결이 끊겼다. 2초 뒤 다시 접속한다 |
| 설정 거부 | 보드가 CONFIG나 START를 거부했다. 다시 시도하지 않는다 |
| 정지 중 | STOP을 보내고 ACK(STOP)을 기다린다(3초) |
| 정지(ACK 없음) | [정지]로 STOP을 보냈으나 ACK(STOP)을 받지 못하고 끝났다. 3초가 지났거나, 보드가 ACK 없이 연결을 닫거나 끊었거나, STOP 뒤에 형식 오류가 났다. 이유를 함께 보이고, 다시 접속하지 않는다 |

- 손실: `first_sample`이 건너뛴 샘플 수의 합. 순서 오류: `seq`가 이어지지 않았거나 `first_sample`이 뒤로 간 횟수.
- 미확인 구간: 받던 중(수신 중) 연결이 끊긴 횟수. 끊긴 사이에 보드가 보낸 양은 알 수 없으므로 손실과 따로 셉니다. 다시 접속하면 `first_sample`이 0부터 새로 시작합니다. [정지]로 STOP을 보낸 뒤의 끝은 세지 않습니다.
- 피크의 크기는 피크와 양옆 두 칸의 전력을 합한 값입니다(톤이 FFT 칸 사이에 있어도 같은 값이 나오도록).

## 시험

저장소 최상위에서 실행합니다. PC(Python 3.12)와 젯슨(Python 3.6.9) 양쪽에서 돌립니다.

```bash
python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v     # 80개
```

`test_window.py`(4개)는 PyQt5와 pyqtgraph가 있을 때만 돌고, 없으면 건너뜁니다(PC). 젯슨에서는 창을 띄우지 않도록 `QT_QPA_PLATFORM=offscreen`으로 돌립니다.

```bash
QT_QPA_PLATFORM=offscreen PYTHONPATH=~/jetson-study/vendor/python3-pyqtgraph/usr/lib/python3/dist-packages \
  python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v
```

MATLAB 없이 동작을 확인하려면 참조 모의 보드를 씁니다.

```bash
python3 sw/shared/sdrp/board_sim.py --bind 127.0.0.1 --port 5001 &
(cd sw/jetson/iq-viewer && python3 -m iqviewer --host 127.0.0.1 --port 5001 --no-gui --ch-mask 3 --duration 5)
(cd sw/jetson/iq-viewer && sh run_viewer.sh --host 127.0.0.1 --port 5001 --ch-mask 3 --start)   # 창에서 확인
# RX1의 피크가 fc + fs/16(915.0625 MHz), RX2의 피크가 fc - fs/8(914.875 MHz)에 나오면 정상
```

## 알려진 제한

- 동작 중에 수신 설정을 바꾸려면 [정지] 뒤 다시 [시작]해야 합니다.
- 실제 보드로는 시험하지 않았습니다(MATLAB 가상 보드와 참조 모의 보드로만 시험).
- 케이블이 빠지는 것처럼 아무 알림 없이 끊기면 10초 무응답 뒤에야 "연결 끊김"이 됩니다(보드 프로그램이 끝나면 바로).
