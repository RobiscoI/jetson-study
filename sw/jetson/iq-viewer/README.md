# 젯슨 IQ 표시기

팀 SDR ICD v1.0의 PC 역할로 보드(또는 MATLAB 가상 보드)에 접속해 IQ를 받고, 스펙트럼을 젯슨의 모니터에 그립니다.
지금은 뼈대(`stream-skeleton` 단위)라서 그래프는 스펙트럼 하나이고, 수신 설정은 실행 옵션으로 정합니다.

- 통신 형식과 검사 규칙: [`docs/interface.md`](../../../docs/interface.md)
- 설계: [`docs/aidlc/intents/261203-matlab-sg-jetson/construction/stream-skeleton/design.md`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/stream-skeleton/design.md)
- 시험과 측정 결과: 같은 폴더의 `measurements.md`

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
sh run_viewer.sh                                   # 192.168.55.100:5000, 915 MHz, 1 MS/s
sh run_viewer.sh --fs 2000000 --fc 915000000       # 수신 설정 바꾸기
sh run_viewer.sh --ch-mask 3 --show-ch 2           # 두 채널을 받고 RX2를 그림
sh run_viewer.sh --no-gui --duration 30            # 창 없이 30초 받고 요약을 출력 (측정용)
sh run_viewer.sh --duration 30 --screenshot out.png   # 30초 뒤 창을 닫으며 화면을 저장
```

| 옵션 | 기본값 | 내용 |
| --- | --- | --- |
| `--host`, `--port` | 192.168.55.100, 5000 | 보드의 주소 |
| `--fc`, `--fs`, `--bw` | 915000000, 1000000, 1000000 | 중심 주파수, 샘플률, 대역폭(Hz) |
| `--ch-mask`, `--show-ch` | 1, 받는 첫 채널 | 받을 채널(1, 2, 3)과 그릴 채널(1, 2) |
| `--gain-mode`, `--gain-db` | 0, 0 | 보드에 그대로 전달 |
| `--pkt-samples` | 4096 | DATA 하나의 채널당 샘플 수 |
| `--full-scale` | 32767 | 0 dBFS로 볼 int16 값 |
| `--nfft`, `--navg` | 4096, 8 | FFT 크기와 평균 횟수 |
| `--no-gui`, `--duration`, `--screenshot` | 끔, 0, 없음 | 측정과 기록용 |

끝날 때 `SUMMARY {…}` 한 줄(JSON)을 출력합니다. 받은 샘플 수, 손실, 순서 오류, 형식 오류, 톤의 위치와 크기, CPU 시간, 가장 컸던 메모리가 들어 있습니다.
종료 코드는 0(정상), 2(보드가 설정을 거부), 3(샘플을 하나도 받지 못함)입니다.

### 상태 줄

`수신 중 | 998,989 샘플/s | 손실 0 | 순서 오류 0 | 형식 오류 0 | 접속 1회 | 초당 20.0회 그림 | 피크 +62,500 Hz, -30.3 dBFS`

| 상태 | 뜻 |
| --- | --- |
| 연결 안 됨 | 접속하지 못했거나 끊겼다. 2초마다 다시 접속한다 |
| 설정 중 | CONFIG, START를 보내고 ACK를 기다린다 |
| 수신 중 | DATA를 받고 있다 |
| 설정 거부 | 보드가 CONFIG나 START를 거부했다. 다시 시도하지 않는다 |
| 정지 | 보드가 전송을 끝냈다 |

- 손실: `first_sample`이 건너뛴 샘플 수의 합. 순서 오류: `seq`가 이어지지 않았거나 `first_sample`이 뒤로 간 횟수.
- 피크의 크기는 피크와 양옆 두 칸의 전력을 합한 값입니다(톤이 FFT 칸 사이에 있어도 같은 값이 나오도록).

## 시험

저장소 최상위에서 실행합니다. PC(Python 3.12)와 젯슨(Python 3.6.9) 양쪽에서 돌립니다.

```bash
python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v     # 44개
```

MATLAB 없이 동작을 확인하려면 참조 모의 보드를 씁니다.

```bash
python3 sw/shared/sdrp/board_sim.py --bind 127.0.0.1 --port 5001 &
(cd sw/jetson/iq-viewer && python3 -m iqviewer --host 127.0.0.1 --port 5001 --no-gui --ch-mask 3 --duration 5)
# RX1의 톤이 +fs/16, RX2의 톤이 -fs/8에 나오면 정상
```

## 알려진 제한

- 수신 설정을 실행 중에 바꿀 수 없습니다(`viewer-core` 단위에서 화면으로 만듭니다).
- 실제 보드로는 시험하지 않았습니다.
- 수신 중 10초 동안 아무것도 오지 않으면 연결을 끊고 다시 접속합니다. 이 경로는 단위 시험이 없습니다(관측 못 함).
