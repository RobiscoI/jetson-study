# 젯슨 IQ 표시기

팀 SDR ICD v1.0의 PC 역할로 보드(또는 MATLAB 가상 보드)에 접속해 IQ를 받고, 젯슨의 모니터에 그립니다.
창에서 수신 설정을 정해 시작·정지하고, 스펙트럼·히스토그램·시간 파형과 측정값을 봅니다(`viewer-core` 단위).
워터폴, 성상도, 눈 다이어그램과 신호 정보 입력은 `viewer-mod` 단위에서 더했습니다.
DATA를 UDP로 받는 기능(실험 기능, 기본은 TCP)은 작업 `261205-udp-data`의 `viewer-udp` 단위에서 더했습니다(아래 "UDP 모드").

- 통신 형식과 검사 규칙: [`docs/interface.md`](../../../docs/interface.md)
- 설계: [`viewer-core/design.md`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/viewer-core/design.md), [`viewer-mod/design.md`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/viewer-mod/design.md) (뼈대는 [`stream-skeleton/design.md`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/stream-skeleton/design.md)), UDP 모드는 [`viewer-udp/design.md`](../../../docs/aidlc/intents/261205-udp-data/construction/viewer-udp/design.md)
- 시험과 측정 결과: 각 설계와 같은 폴더의 `measurements.md`

## 필요한 것

| 항목 | 젯슨에서 확인한 버전 | 비고 |
| --- | --- | --- |
| Python | 3.6.9 | 3.6 문법만 씁니다 |
| numpy | 1.13.3 | 시스템 패키지 |
| PyQt5 | 5.10.1 | 시스템 패키지. 창을 쓸 때만 필요 |
| pyqtgraph | 0.10.0 | 창을 쓸 때만 필요. 아래 "pyqtgraph 준비" |
| 공통 모듈 | `sw/shared/sdrp/` | 이 폴더와 같은 상대 위치에 함께 옮깁니다 |
| 시험 벡터 | `sw/shared/test-vectors/sg-signals/` | 단위 시험에만 필요. 같은 상대 위치에 옮깁니다([README](../../shared/test-vectors/sg-signals/README.md)) |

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

## Jetson Orin Nano Super에서 (JetPack 6.2.1)

JetPack 6.2.1에는 PyQt5와 pyqtgraph가 들어 있지 않습니다. Ubuntu 22.04의 PyQt5 5.15.6과 pyqtgraph 0.12.4를 씁니다(Nano 2GB의 pyqtgraph 0.10.0은 Python 3.10에서 돌지 않습니다).
Orin에는 평소 인터넷이 없으므로 패키지 21개를 PC에서 받아 옮깁니다. 주소와 해시는 Orin이 알려 주는 값을 씁니다.

```bash
# Orin에서: 받을 파일의 주소, 크기, MD5를 얻는다(설치하지 않음)
apt-get install --print-uris -y --no-install-recommends --no-upgrade python3-pyqt5 python3-pyqtgraph
# PC에서: 그 21개를 받아 해시를 확인하고 옮긴다 (.deb는 저장소에 넣지 않는다)
scp *.deb <젯슨>:~/jetson-study/packages/pyqt5-jammy/
# Orin에서: 사용자가 직접 실행한다(sudo). 다른 패키지를 올리거나 지우지 않는지(-s), 인터넷에서 받으려는 파일이 0인지(--print-uris) 먼저 본다
cd ~/jetson-study/packages/pyqt5-jammy
O="-o Dir::Etc::sourcelist=/dev/null -o Dir::Etc::sourceparts=/dev/null --no-install-recommends --no-upgrade"
apt-get $O -s install ./*.deb | grep -E "newly|^Remv"
apt-get $O --print-uris -y install ./*.deb | grep -c "http://"
sudo apt-get $O install ./*.deb
```

- `-o Dir::Etc::...` 둘은 그 명령에서만 인터넷 저장소 목록을 쓰지 않게 합니다. 빼면 apt가 옮겨 둔 파일 대신 인터넷에서 받으려다 멈춥니다(2026-12-31 확인).

- 화면은 VNC입니다(`docs/environment.md`의 "Jetson Orin Nano Super"). 실행할 때 `DISPLAY=:1`을 줍니다: `DISPLAY=:1 sh run_viewer.sh --preset board --host <PC 주소> --fc 2437000000 --start`
- 설치하지 않고 먼저 보려면 패키지를 사용자 폴더에 풀고(`dpkg -x`) `PYTHONPATH`, `LD_LIBRARY_PATH`, `QT_PLUGIN_PATH`로 그 위치를 가리킵니다. 2026-12-30의 확인은 이 방법으로 했습니다(시험 250개 통과, 화면에 표시). 2027-01-01에 시스템에 설치한 뒤에는 환경 변수 없이 돌렸습니다(커밋 `08ba94d30276`, 시험 250개 중 실패 0, 건너뜀 2. PC의 SG가 만든 합성 신호를 USB로 1 MS/s, 창을 켜고 60초씩 두 번 받아 빠진 샘플 0).
- 판마다 폴더를 두고 적용하고 되돌리는 절차는 [`operation/deployment.md`](../../../docs/aidlc/intents/261203-matlab-sg-jetson/operation/deployment.md)에 있습니다.
- pyqtgraph 0.12.4는 `stepMode=True`가 폐기 예정이라고 경고합니다. 동작은 합니다.

## 실행

젯슨에서 실행합니다. SSH로 접속해 실행해도 창은 젯슨에 연결된 모니터에 뜹니다.

```bash
cd ~/jetson-study/sw/jetson/iq-viewer
sh run_viewer.sh                                   # 창이 뜨고 [시작]을 기다린다. 처음 값: 192.168.55.100:5000, 915 MHz, 1 MS/s
sh run_viewer.sh --start                           # 창이 뜨자마자 시작
sh run_viewer.sh --start --ch-mask 3 --show-ch 2   # 두 채널을 받고 RX2를 그림
sh run_viewer.sh --start --graphs spectrum         # 스펙트럼만 켬
sh run_viewer.sh --start --symbol-rate 100000 --rolloff 0.35   # 성상도를 심볼 시점의 점으로(1 MS/s면 sps 10)
sh run_viewer.sh --start --graphs spectrum,waterfall,constellation,eye,histogram,time   # 6개 모두
sh run_viewer.sh --start --duration 30 --screenshot out.png   # 30초 뒤 창을 닫으며 화면을 저장 (측정용)
sh run_viewer.sh --no-gui --duration 30            # 창 없이 바로 받기 시작해 30초 뒤 요약을 출력 (측정용)
sh run_viewer.sh --start --transport udp           # DATA를 UDP로 받음(실험 기능). 블록은 한도 360(2채널 180)
sh run_viewer.sh --preset board --start            # 7020-SDR 보드의 조건으로 시작(아래 "보드에 붙이기")
```

### 화면

- 왼쪽 위 **수신 설정**: 주소, 포트, 전송(TCP, UDP (실험)), 중심 주파수(MHz, 1 Hz 단위까지), 샘플률(목록 0.25·0.5·1·2 MS/s, 직접 입력 가능), 대역폭, 채널(RX1, RX2, RX1+RX2), 이득, 블록 크기, 풀스케일. [시작]을 누르면 CONFIG와 START를 보냅니다. 동작 중에는 칸이 잠기고 [정지]만 누를 수 있습니다. 설정을 바꾸려면 [정지] 뒤 바꾸고 [시작]을 누릅니다.
- 입력 형식이 틀리면(예: 1 Hz보다 작은 단위, 지원 범위 밖의 값) 버튼 아래에 빨간 글자로 이유를 적고 접속하지 않습니다. 보드가 거부하면 상태가 "설정 거부"가 되고 오류 이름과 거부된 설정이 나옵니다. 스펙트럼·워터폴의 가로축과 측정값의 "수신 설정"은 보드가 받아들인 설정으로만 바뀌므로, 거부되면 마지막으로 받아들인 설정(없으면 실행 옵션의 값)이 남습니다.
- 수신이 끝나면(정지, 거부, 보드가 끝냄) 화면 갱신을 기다리지 않고 바로 [시작]이 풀립니다.
- 왼쪽 **신호 정보**: 심볼률(정수 sym/s, 비우면 없음), 롤오프(0.1–1.0, 0.01 간격), 타이밍 오프셋(샘플, 0–sps−1). 수신 설정이 아니라 그리는 방법이라 동작 중에도 바꿀 수 있고, Enter나 다른 칸으로 옮기면 다음 갱신부터 씁니다. 형식이 틀리면 칸 아래에 이유를 보이고 이전 값을 씁니다. sps(샘플률 / 심볼률)는 2 이상의 정수여야 합니다. 가상 보드의 신호는 타이밍 0이면 맞습니다(심볼 k의 펄스 중심이 샘플 k × sps).
- 왼쪽 **표시**: 그릴 채널(받는 채널만 고를 수 있음), 그래프 켜고 끄기, FFT 크기(1024·2048·4096)와 평균 횟수(1–32), 워터폴 색 범위(dBFS, −150–+10, 최소 < 최대), 시간 파형의 샘플 수(256–16384). 동작 중에도 바꿀 수 있고 다음 갱신(50 ms)부터 반영됩니다. 끈 그래프는 계산하지 않습니다.
- 왼쪽 아래 **측정값**: 상태, 수신 설정(끝에 전송 방식), 수신 전력(dBFS. 모두 0이면 "신호 없음"), 피크(RF MHz, 중심과의 차이, 크기), 신호 정보, 성상도에 그린 점 수, 워터폴이 보이는 시간 폭, 받은 샘플률(끝에 최근 1초의 "늦음 최대"), 손실·오류(UDP일 때는 다음 줄에 UDP의 셈), 초당 그린 횟수.
- 왼쪽 칸 전체는 세로 스크롤 영역입니다. 창은 처음 1800×1000이고(화면의 사용 영역이 더 작으면 그에 맞춤), 높이를 줄여도 왼쪽 칸 때문에 화면보다 커지지 않습니다. 창 높이 1000에서는 측정값 묶음이 아래에 있어 스크롤해야 보입니다(상태, 받은 샘플률, 손실은 오른쪽 위의 상태 줄에 늘 보입니다).
- 오른쪽 위 **상태 줄**: 상태, 전송 방식, 받은 샘플률, 손실, 초당 그린 횟수를 한 줄로 늘 보입니다. 색으로 구분합니다: 회색(정지), 초록(정상 수신), 노랑(접속·설정·정지 중, 응답 없음, 손실이 있었음, UDP를 골랐는데 TCP로 받음, 보드가 전송을 끝냄), 빨강(연결 안 됨, 연결 끊김, 설정 거부, 보드가 장애로 끝냄, 지난 1초에 손실이 늚: 글자 앞에 "늘고 있음:"). 접속에 실패하거나 끊긴 뒤 다시 접속하는 동안에는 `접속 중 · … · 앞선 시도: 연결 안 됨, …`으로 앞선 실패를 남기고 빨강으로 둡니다. 접속 실패의 이유가 시간 초과, 접속 거부, 길 없음이면 한국어 설명을 앞에 붙이고 원래 글자는 대괄호에 남깁니다(예: `연결 안 됨 · 응답 없음(시간 초과) [timeout: timed out]`). 왼쪽 측정값 칸과 표준 출력의 글자는 그대로입니다.
- 수신 중이 아닌데 그래프에 이전에 받은 그림이 남아 있으면(정지한 뒤, 다시 접속하는 중, 틀린 주소로 다시 시작한 뒤) 스펙트럼, 워터폴, 히스토그램, 시간 파형의 그림을 흐리게 하고 그래프 위에 `정지 · 마지막으로 받은 그림`처럼 상태를 띄웁니다. 다시 받기 시작하면 되돌립니다. 성상도와 눈 다이어그램은 수신 중이 아니면 지웁니다.
- 오른쪽: 켜진 그래프만 격자로 놓습니다. 스펙트럼과 워터폴은 각각 한 줄을 다 쓰고(가로축이 같아 위아래로 맞춤), 나머지는 성상도, 눈 다이어그램, 히스토그램, 시간 파형 순서로 한 줄에 둘씩 놓습니다. 한 줄에 하나만 남으면 줄을 다 씁니다. 처음에는 스펙트럼, 성상도, 히스토그램을 켭니다. 두 열의 폭은 같고, 줄 높이는 스펙트럼·워터폴 줄 3, 나머지 줄 4의 비율입니다. 창이 작아 가장 낮은 줄이 140화소보다 낮아지게 되면 그래프 영역을 세로로 스크롤합니다(여섯 개를 모두 켜면 그래프 영역 높이 672화소부터 스크롤 없이 보입니다).
  - 스펙트럼: 가로축 눈금은 RF 주파수(MHz)입니다.
  - 워터폴: 갱신마다 스펙트럼 한 줄을 맨 위에 넣고 아래로 밉니다(256줄. 초당 약 20회면 약 13초). 1024칸보다 많으면 이웃 칸의 최댓값으로 묶습니다. 색은 어두운 파랑 → 파랑 → 청록 → 노랑 → 빨강이고 범위 밖은 양 끝 색입니다. 수신 설정이 바뀌거나 새 스트림이 시작되거나 FFT 크기를 바꾸거나 껐다 켜면 지웁니다.
  - 성상도: 심볼률이 없으면 최근 2048개 샘플(풀스케일 기준 ±1). 있으면 RRC 정합 필터(길이 20심볼)를 거친 심볼 시점의 값 최근 최대 2048개를 평균 전력 1로 맞춰(±1.5) 그립니다. RF 주파수와 수신 중심이 다르면 돕니다(표시기는 돌림을 없애지 않음). 점은 3×3화소 네모(청록, 반투명)이고 겹친 곳은 더 밝습니다. 빠르게 그리려고 점마다 아주 짧은 선을 그려 경로 하나로 한 번에 그립니다.
  - 눈 다이어그램: 심볼률이 있으면 정합 필터 출력의 2심볼 구간(−1 ~ +1 심볼) 최근 200개를 I와 Q 두 칸에 겹쳐 그립니다(심볼당 최대 32점). 없으면 "심볼률 입력 필요".
  - 성상도와 눈 다이어그램의 안내 글: "심볼률이 샘플률과 맞지 않음: sps = …"(sps가 2 이상의 정수가 아님), "이어지지 않은 구간: 건너뜀"(스냅숏에 끊김이 있음. 이전 그림을 남김), "샘플 모으는 중"(필터 길이 + 2심볼보다 적음), "심볼률이 너무 낮음: sps = …(5957 이하에서 그림)"(아래 "알려진 제한"). 수신 중이 아니면 비웁니다.
  - 히스토그램: I와 Q를 128칸으로 따로 그리고, ±풀스케일에 빨간 점선을 긋습니다. 제목에 I·Q 표준편차와 양 끝 칸에 들어간 비율(클리핑의 표시)을 적습니다. 제목은 1초에 한 번 바꿉니다(곡선은 갱신마다).
  - 시간 파형: 최신 N개 샘플의 I와 Q, 가로축 ms.

창이 떠 있는 동안 1초마다, 그리고 상태가 바뀔 때 시각이 붙은 상태 줄을 출력합니다(`--quiet`로 끔). 창을 닫으면 `SUMMARY {…}` 한 줄(JSON)을 출력합니다.

| 옵션 | 기본값 | 내용 |
| --- | --- | --- |
| `--preset` | sg | 주소, 샘플률, 대역폭, 0 dBFS 기준의 기본값 묶음. `sg`(PC의 SG)와 `board`(7020-SDR 보드). 아래 "보드에 붙이기" |
| `--host`, `--port` | 192.168.55.100(`board`: 192.168.10.2), 5000 | 보드의 주소(창에서는 처음 값) |
| `--transport` | tcp | DATA를 받는 방법(tcp, udp). udp는 실험 기능이고 명령과 ACK는 늘 TCP(아래 "UDP 모드") |
| `--fc`, `--fs`, `--bw` | 915000000, 1000000, 1000000 (`board`: 샘플률 2560000, 대역폭 2000000) | 중심 주파수, 샘플률, 대역폭(Hz) |
| `--ch-mask`, `--show-ch` | 1, 받는 첫 채널 | 받을 채널(1, 2, 3)과 그릴 채널(1, 2) |
| `--gain-mode`, `--gain-db` | 0, 0 | 보드에 그대로 전달 |
| `--pkt-samples` | TCP 4096, UDP 한도 | DATA 하나의 채널당 샘플 수. UDP에서는 1채널 360, 2채널 180 이하(넘으면 옵션 오류) |
| `--full-scale` | 32767 (`board`: 2048) | 0 dBFS로 볼 int16 값 |
| `--nfft`(`--fft`), `--navg` | 4096, 8 | FFT 크기와 평균 횟수(1–32) |
| `--time-samples` | 2048 | 시간 파형의 샘플 수(256–16384) |
| `--graphs` | spectrum,constellation,histogram | 처음에 켤 그래프(쉼표로 구분): spectrum, waterfall, constellation, eye, histogram, time. 빈 값이면 모두 끔 |
| `--symbol-rate`, `--rolloff`, `--timing` | 없음, 0.35, 0 | 신호 정보의 처음 값(창의 칸과 같은 검사) |
| `--wf-min`, `--wf-max` | -100, 0 | 워터폴 색 범위(dBFS) |
| `--start` | 끔 | 창이 뜨자마자 시작 |
| `--quiet` | 끔 | 창에서 상태 줄을 출력하지 않음 |
| `--no-gui`, `--duration`, `--screenshot` | 끔, 0, 없음 | 측정과 기록용. `--no-gui`는 옵션의 설정으로 바로 시작 |

`SUMMARY`에는 실행 조건(`preset`, `bw_hz`, 톤 크기를 계산한 0 dBFS 기준 `full_scale`), 받은 샘플 수, 손실, 순서 오류, 미확인 구간, 형식 오류, 톤의 위치와 크기, CPU 시간, 가장 컸던 메모리, 창에서는 초당 그린 횟수(첫 1초를 뺀 1초 구간들의 중앙값, 5·95번째 백분위수, 최솟값), 켜진 그래프, 신호 정보, 워터폴 색 범위, 전송 방식과 UDP의 셈(`transport_req`, `transport`, `transport_note`, `udp_port`, `udp_rcvbuf_req`, `udp_rcvbuf`, `udp_lost`, `udp_late`, `udp_skipped`, `udp_after_stop`, `udp_last_error`), 실시간보다 늦은 정도(`late_count`, `late_median_ms`, `late_p95_ms`, `late_max_ms`, `late_below`, `late_above`)가 들어 있습니다. 수신 설정은 마지막으로 보낸 값입니다. 셈은 정지하기 바로 전의 값이고, `final_state`, `stopped_cleanly`, `udp_after_stop`만 정지한 뒤의 값입니다.
종료 코드는 0(정상), 2(보드가 설정을 거부), 3(샘플을 하나도 받지 못함), 4(보드가 장애로 전송을 끝냄)입니다. 2, 4, 3, 0의 차례로 보므로 샘플을 받기 전에 장애로 끝나도 4입니다. `SUMMARY`의 `board_fault_status`는 표시기가 STOP을 보내기 전에 보드가 `ACK(STOP, status ≠ 0)`으로 끝냈을 때의 `status`이고 그런 일이 없으면 0입니다. STOP을 보낸 뒤에 온 `ACK(STOP, −5)`는 STOP의 답으로 보므로 0이고, 명령줄 실행은 `--duration`이 끝나 정지하기 전에 요약을 만들므로 그 정지 중에 온 장애도 0입니다. 창 실행은 마지막 [시작]의 값입니다.

### 상태

`수신 중 | 998,586 샘플/s | 손실 0 | 순서 오류 0 | 미확인 구간 0 | 형식 오류 0 | 접속 1회 | 초당 20.0회 그림 | 전력 -30.31 dBFS | 피크 915.062500 MHz (+62.500 kHz), -30.3 dBFS`

| 상태 | 뜻 |
| --- | --- |
| 정지 | 시작 전, 또는 [정지]로 ACK(STOP)을 받고 끝남(ACK(STOP)의 status가 0이 아니면 이유에 오류를 적는다). 보드가 스스로 전송을 끝낸 경우도 같다(이유 "보드가 전송을 끝냄". 보드가 오류와 함께 끝냈으면 "보드가 장애로 전송을 끝냄: EIO (-5)"이고 다시 접속하지 않는다). [정지]를 누른 직후 STOP을 보내기 전에 끝나면(STOP 전송 실패, 보드가 닫음, ACK(STOP)이 먼저 옴) 이유에 "정지 요청 중 …"을 적는다 |
| 접속 중 | 보드에 접속하는 중(제한 2초) |
| 연결 안 됨 | 시작한 뒤 한 번도 받지 못한 채 접속하지 못했다. 실패하고 2초 뒤 다시 접속한다 |
| 설정 중 | CONFIG, START를 보내고 ACK를 기다린다(각 5초) |
| 수신 중 | DATA를 받고 있다. 2초 넘게 DATA가 없으면 "(응답 없음 N초)"를 붙이고, 10초가 되면 끊고 다시 접속한다 |
| 연결 끊김 | 받던 중에 연결이 끊겼다. 2초 뒤 다시 접속한다 |
| 설정 거부 | 보드가 CONFIG, TRANSPORT(UDP 모드), START를 거부했다. 다시 시도하지 않는다 |
| 정지 중 | STOP을 보내고 ACK(STOP)을 기다린다(3초) |
| 정지(ACK 없음) | [정지]로 STOP을 보냈으나 ACK(STOP)을 받지 못하고 끝났다. 3초가 지났거나, 보드가 ACK 없이 연결을 닫거나 끊었거나, STOP 뒤에 형식 오류가 났다. 이유를 함께 보이고, 다시 접속하지 않는다 |

- 손실: `first_sample`이 건너뛴 샘플 수의 합. 순서 오류: `seq`가 이어지지 않았거나 `first_sample`이 뒤로 간 횟수.
- 미확인 구간: 받던 중(수신 중) 연결이 끊긴 횟수. 끊긴 사이에 보드가 보낸 양은 알 수 없으므로 손실과 따로 셉니다. 다시 접속하면 `first_sample`이 0부터 새로 시작합니다. [정지]로 STOP을 보낸 뒤의 끝은 세지 않습니다.
- 피크의 크기는 피크와 양옆 두 칸의 전력을 합한 값입니다(톤이 FFT 칸 사이에 있어도 같은 값이 나오도록).
- 늦음 최대: 실시간보다 늦은 정도(받은 시각 − (ACK(START)를 받은 시각 + `first_sample` ÷ 샘플률))의 최근 1초 최댓값. TCP와 UDP 모두 계산합니다. 처음 몇 블록은 음수일 수 있습니다.

## 보드에 붙이기 (`--preset board`)

팀 7020-SDR 보드(펌웨어의 ICD 서버, TCP 5000, RX 1채널)에 맞는 값으로 한 번에 시작합니다.

```bash
sh run_viewer.sh --preset board --start                    # 보드 주소 192.168.10.2로 접속
sh run_viewer.sh --preset board --host <주소> --start      # 주소만 바꿈(보드 흉내 서버를 띄운 PC 등)
sh run_viewer.sh --preset board --fc 2400000000 --start    # 따로 준 옵션은 그 값이 쓰임
```

| 값 | `sg` (기본) | `board` | `board` 값의 근거 |
| --- | --- | --- | --- |
| 주소 | 192.168.55.100 | 192.168.10.2 | 팀 문서의 보드 주소 |
| 샘플률 | 1,000,000 | 2,560,000 | 팀 펌웨어 소스가 받는 가장 낮은 값(그보다 낮으면 보드가 −22로 거부) |
| 대역폭 | 1,000,000 | 2,000,000 | 정한 값(샘플률의 78%). 펌웨어 소스가 받는 범위는 200,000부터 샘플률까지 |
| 0 dBFS 기준 | 32767 | 2048 | 12비트 샘플(−2048…2047)이라는 가정. 팀 PC 도구도 2048로 나눈다 |

- 프리셋은 위 네 옵션의 기본값만 정합니다. `--host`, `--fs`, `--bw`, `--full-scale`을 따로 주면 그 값이 쓰이고, 창에서는 칸의 처음 값이 됩니다. 창의 샘플률 목록에는 2.56 MS/s가 없지만 칸에 처음 글자로 들어가고 직접 써넣을 수 있습니다.
- `board`의 값은 팀 문서와 펌웨어 소스에서 읽은 것이고 **보드에서 확인한 값이 아닙니다**. 시험은 보드 흉내 서버(`sw/shared/sdrp/fw_board.py`)로만 했습니다. 보드에서 실제 샘플 범위가 다르면 0 dBFS 기준을 고칩니다.
- 보드가 CONFIG나 START를 거부하면 상태가 "설정 거부"가 되고 이유에 거부된 명령과 코드가 붙습니다(CONFIG는 "보드가 설정을 거부함: EINVAL (-22)", START는 "보드가 START를 거부함: EIO (-5)"). 거부된 설정(보낸 값)이 함께 보이고 다시 접속하지 않습니다.
  - `EINVAL (-22)`: 값이 보드가 받는 범위 밖(샘플률, 대역폭, 중심 주파수, 채널, 블록 크기, 표보다 높은 이득), 또는 설정 없이 START. 값을 고쳐 [시작]을 다시 누릅니다.
  - `EIO (-5)`: 보드가 RF 설정을 적용하지 못했거나 되읽은 값이 다름(표보다 낮은 이득 포함), 또는 보드의 다른 포트(5002)가 수신부를 쓰는 중이거나, 설정한 뒤에 포트 5001의 명령이 라디오 설정을 바꿈(이때는 보드가 설정을 지워 그다음 START가 −22). 값을 고쳐도 풀리지 않을 수 있으니 보드 콘솔의 출력을 봅니다.
  - 위 구분은 팀 펌웨어 소스를 읽은 것이고 보드에서 본 것이 아닙니다.
- 이득의 기본값은 `--gain-mode 0 --gain-db 0`(수동 0 dB)이고 프리셋이 바꾸지 않습니다. 펌웨어 소스로는 받아들여지는 값이지만 거의 가장 낮은 이득이라 약한 신호는 작게 보일 수 있습니다. 보드에서 쓸 이득은 아직 정하지 않았습니다(`--gain-mode`, `--gain-db`로 줍니다).
- `--transport udp`로 보드에 붙으면 보드가 TRANSPORT 명령을 모른다고 답하고(`−38`), 표시기는 거부로 보지 않고 TCP로 받으면서 "보드가 UDP를 받지 않음(−38)"을 보입니다.
- 보드가 수신 장애로 전송을 스스로 끝내면(`ACK(STOP, −5)`) 표시기는 받기를 멈추고 "정지 | 보드가 장애로 전송을 끝냄: EIO (-5)"를 보입니다. 형식 오류로 세지 않고 다시 접속하지 않으며, 받아 둔 그래프는 그대로 둡니다. [시작]을 누르면 새 연결로 다시 받습니다(장애 뒤 다시 시작하는 것은 따로 시험하지 않았고, 보드가 그 연결을 어떻게 다루는지는 확인하지 못했습니다). 펌웨어 소스에서 이 종료가 나오는 경우는 수집 경로 넘침, DMA 보충 늦음, 0.5초 무진행, 64 MiB 링 가득(받는 쪽이 느림)입니다. 되풀이되면 샘플률을 낮추고 보드 콘솔의 출력을 봅니다(2026-12-07에 고침. 그 전에는 형식 오류로 보고 다시 접속하기를 되풀이했습니다. 흉내 서버로만 시험했고 보드에서 본 것이 아닙니다).

PC에서 보드 흉내 서버를 띄워 젯슨에서 받아 보는 방법:

```bash
# PC (저장소 최상위). <PC 주소>는 젯슨에서 보이는 PC의 주소(USB 네트워크면 192.168.55.100)
python sw/shared/sdrp/fw_board.py --bind <PC 주소> --port 5000
# 젯슨
sh run_viewer.sh --preset board --host <PC 주소> --start
# 스펙트럼의 봉우리가 중심 +160 kHz(fs/16), 약 −6 dBFS(진폭 1024, 기준 2048)에 나오면 정상
```

## 묶음으로 쓰기 (주소 하나로 실행)

저장소 폴더를 옮기지 않고 **파일 하나(tar.gz)** 를 젯슨의 아무 폴더에 풀어 쓰는 방법입니다(작업 `261205-board-rx`의 `viewer-bundle` 단위).
묶음에는 표시기(`iqviewer/`), 통신 형식 모듈(`sdrp.py`, `sdrp_udp.py`), pyqtgraph 0.10.0이 들어 있어 젯슨에는 원래 있는 Python 3.6.9, numpy, PyQt5만 있으면 됩니다(인터넷, `sudo`, `pip` 없음).

```bash
# PC (저장소 최상위). pyqtgraph 패키지 파일은 위 "pyqtgraph 준비"의 것을 vendor/에 둡니다(커밋하지 않는 폴더).
python sw/jetson/iq-viewer/tools/make_bundle.py            # → build/iq-viewer-<커밋>.tar.gz (커밋하지 않음)
scp build/iq-viewer-<커밋>.tar.gz <젯슨>:~/

# 젯슨
tar xzf iq-viewer-<커밋>.tar.gz
cd iq-viewer-<커밋>
./iq-viewer 192.168.10.2                                    # 보드 주소. 창이 뜨고 바로 받습니다
```

| 실행 | 하는 일 |
| --- | --- |
| `./iq-viewer <주소> [옵션…]` | `--preset board --host <주소> --start [옵션…]`으로 표시기를 띄웁니다. 옵션은 위 "실행"의 표와 같습니다 |
| `./iq-viewer -<옵션>…` | 첫 인수가 `-`로 시작하면 프리셋을 정하지 않고 그대로 넘깁니다(`./iq-viewer --start`는 PC의 SG용 기본값, `./iq-viewer --help`) |
| `./iq-viewer --verify` | 묶음의 파일이 만들 때와 같은지 `MANIFEST.sha256`으로 검사합니다 |
| `./iq-viewer --version` | 만든 커밋, 커밋하지 않은 변경이 있었는지, pyqtgraph 패키지 파일의 해시를 보입니다 |
| `./add-desktop-icon.sh <주소>` | `~/Desktop/iq-viewer.desktop`을 만듭니다(선택. 묶음 폴더를 옮기면 다시 실행) |

- 어느 폴더에서 불러도 묶음 안의 표시기를 씁니다. SSH로 실행해도 창은 젯슨의 모니터(`DISPLAY=:0`)에 뜹니다.
- 지울 때는 묶음 폴더를 지웁니다. 아이콘을 만들었으면 `~/Desktop/iq-viewer.desktop`도 지웁니다.
- 묶음의 이름에는 커밋의 앞 7자리가 들어갑니다. 묶음에 들어가는 파일에 커밋하지 않은 변경이 있으면 이름에 `-dirty`가 붙고 `VERSION`에 그 파일이 적힙니다. 같은 커밋과 같은 패키지 파일로 같은 PC에서 다시 만들면 같은 파일(같은 SHA-256)이 나옵니다.
- `make_bundle.py`는 pyqtgraph 패키지 파일의 SHA-256이 위 "pyqtgraph 준비"의 값과 다르면 만들지 않습니다.
- pyqtgraph(다른 사람이 만든 코드): 0.10.0, Ubuntu 18.04 패키지 `python3-pyqtgraph_0.10.0-1_all.deb`(주소와 해시는 위 "pyqtgraph 준비")에서 `pyqtgraph/` 폴더를 고치지 않고 그대로 넣습니다. 라이선스는 MIT이고 안에 든 `util/colorama`는 BSD-3-clause입니다. 패키지의 `copyright` 파일을 묶음의 `LICENSES/`에 그대로 넣습니다. 저장소에는 pyqtgraph를 넣지 않습니다.
- 측정 절차(`/jetson-run`)와 `run_viewer.sh`는 그대로입니다. 묶음은 쓰는 사람을 위한 다른 길입니다.

## UDP 모드 (실험 기능)

팀에 제안한 ICD 확장([`docs/proposals/sdr-icd-udp-draft.md`](../../../docs/proposals/sdr-icd-udp-draft.md))을 먼저 만들어 본 것입니다. 팀 ICD v1.0에는 없고, 기본은 TCP입니다. 형식은 [`docs/interface.md`](../../../docs/interface.md)의 "UDP 모드"에 있습니다.

- 접속마다 CONFIG 뒤에 TRANSPORT(UDP, 포트)를 보내고 START를 보냅니다. UDP 소켓은 TCP 연결의 내 주소에 묶고, 접속마다 앞 접속과 다른 포트를 엽니다. 명령과 ACK는 TCP, DATA만 UDP입니다.
- 보드가 TRANSPORT를 모르면(−38) 그 접속은 TCP로 받고 "전송 TCP (보드가 UDP를 받지 않음(−38))"를 보입니다. 다음 접속에서 다시 TRANSPORT를 보냅니다. MATLAB SG는 "UDP 허용"을 끈 동안(처음 띄울 때 꺼져 있음) −38로 답하므로 TCP로 받고, 켜면 UDP로 받습니다(SG README의 "UDP DATA").
- TRANSPORT에 답이 없거나, 그사이 끊기거나, 맞지 않는 답이 오면 다시 접속하고, 그 실행이 끝날 때까지 TRANSPORT 없이 TCP로 받습니다. −22, −5면 "설정 거부"입니다.
- 받은 데이터그램은 출발지(TCP 상대의 IP), 길이, 헤더, DATA 머리를 검사하고, 틀리면 그것만 버리고 형식 오류로 셉니다(TCP 연결은 끊지 않음). [정지] 뒤에는 ACK(STOP)을 받고 100 ms 더 받은 뒤 닫습니다.
- 수신 버퍼(`SO_RCVBUF`)는 리눅스의 상한(`/proc/sys/net/core/rmem_max`)을 요청합니다(젯슨 설정은 바꾸지 않음). 그 값을 읽지 못하면(Windows 등) 4 MiB를 요청합니다. 요청값과 실제 값은 요약의 `udp_rcvbuf_req`, `udp_rcvbuf`입니다.

UDP일 때 상태 줄에 붙는 칸: `… | 접속 1회 | 전송 UDP:40123 | 잃은 데이터그램 0 | 늦게 옴·중복 0 | SG 건너뜀 0 | 늦음 최대 3.2 ms`

| 셈 | 뜻 |
| --- | --- |
| 잃은 데이터그램 (`udp_lost`) | UDP `seq`가 앞으로 뛴 수의 합. 스트림 끝에서 잃은 것은 뒤에 오는 것이 없어 세지 못합니다 |
| 늦게 옴·중복 (`udp_late`) | 기대보다 앞의 `seq`라 버린 데이터그램. 이미 잃은 것으로 센 것입니다 |
| SG 건너뜀 (`udp_skipped`) | 보드가 보내지 않고 건너뛴 샘플(계산값): `first_sample`이 뛴 양 − 잃은 데이터그램 × 블록. 모든 DATA가 블록만큼 들어 있을 때만 정확합니다 |
| 손실 (`lost_samples`) | TCP와 같이 `first_sample`이 뛴 양. UDP에서는 잃은 데이터그램의 샘플과 SG 건너뜀을 합친 값입니다 |
| 형식 오류 (`format_errors`) | UDP에서는 검사에서 버린 데이터그램 수. 마지막 까닭은 `udp_last_error` |
| `udp_after_stop` | STOP을 보낸 뒤 받아 검사만 하고 버린 데이터그램 |

시험용 UDP 보드(단위 시험의 시험 상대이고, MATLAB 없이 UDP 수신을 볼 때도 씁니다. 고정 톤, 10 ms 분량씩 보내고 늦으면 SG와 달리 건너뛰지 않고 몰아 보냄. 간격은 `--tick`. 보낼 양은 `time.perf_counter`로 계산합니다. Windows의 `time.monotonic`은 15.6 ms 단위라 그것으로 계산하면 몰아 보내게 됩니다. SG와 달리 보내지 못한 데이터그램에도 `seq`를 써서, 표시기는 그것을 SG 건너뜀이 아니라 잃은 데이터그램으로 셉니다. 송신 실패 수는 시험 보드 요약의 `send_errors`):

```bash
python3 sw/jetson/iq-viewer/tests/udp_board.py --bind 0.0.0.0 --port 5002 --once &   # PC나 젯슨에서
(cd sw/jetson/iq-viewer && python3 -m iqviewer --host <보드 주소> --port 5002 --transport udp --no-gui --duration 10)
```

## 시험

저장소 최상위에서 실행합니다. PC(Python 3.12)와 젯슨(Python 3.6.9) 양쪽에서 돌립니다.

```bash
python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v     # 250개
```

UDP 모드의 시험은 `test_client_udp.py`(시험 상대 `udp_board.py`), `test_lateness.py`와 `test_view.py`, `test_window.py`에 더한 것입니다.
`test_preset.py`(20개)는 `--preset`, 보드가 거절하거나 장애로 끝낼 때의 표시, 종료 코드를 보드 흉내 서버(`sw/shared/sdrp/fw_board.py`)에 붙여 시험합니다.
`test_bundle.py`(21개)는 묶음 만들기와 실행 스크립트를 시험합니다. 시험이 만든 작은 가짜 패키지 파일을 쓰고, 실제 pyqtgraph 패키지 파일이 `vendor/`에 있으면 그것으로도 만들어 봅니다(없으면 1개 건너뜀). 실행 스크립트 시험 8개는 `sh`가 있을 때만 돕니다. git 저장소가 아닌 사본(젯슨)에서는 1개를 건너뜁니다.
`test_window.py`(34개)와 `test_preset.py`의 창 시험(2개)은 PyQt5와 pyqtgraph가 있을 때만 돌고, 없으면 건너뜁니다(PC). 젯슨에서는 창을 띄우지 않도록 `QT_QPA_PLATFORM=offscreen`으로 돌립니다.
심볼 계산 시험은 MATLAB 신호원으로 만든 시험 벡터(`sw/shared/test-vectors/sg-signals/`)를 씁니다. 젯슨으로 옮길 때 이 폴더도 같은 상대 위치에 옮깁니다.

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
- 표시기는 반송파·심볼 동기를 맞추지 않습니다. 성상도는 가상 보드의 약속(타이밍 0, RF = 수신 중심)을 쓰고, 실제 보드 신호는 타이밍 칸으로 손으로 맞춥니다.
- 심볼 계산에 쓰는 샘플은 최대 2^17개입니다. sps가 64보다 크면 2048심볼보다 적게 그리고(sps 1000에서 약 111심볼), sps가 5958 이상(1 MS/s에서 심볼률 167 sym/s 이하)이면 필터 길이 + 2심볼을 채우지 못해 그리지 않고 "심볼률이 너무 낮음"을 보입니다. SG의 심볼률(1,000 sym/s 이상)로는 생기지 않습니다.
- 실제 보드로는 시험하지 않았습니다(MATLAB 가상 보드, 참조 모의 보드, 보드 흉내 서버로만 시험). `--preset board`의 값도 보드에서 확인한 것이 아닙니다.
- 케이블이 빠지는 것처럼 아무 알림 없이 끊기면 10초 무응답 뒤에야 "연결 끊김"이 됩니다(보드 프로그램이 끝나면 바로).
- UDP 모드는 실험 기능입니다. 젯슨의 기본 설정에서는 수신 버퍼에 1,472바이트 데이터그램이 98개만 들어가(1 MS/s 1채널 약 35 ms, 2 MS/s 2채널 약 8.8 ms 분량) 받는 쪽이 잠깐 멈추거나 보드가 몰아 보내면 잃습니다. 화면 없이 잰 측정에서 2 MS/s 2채널은 잃었습니다(`viewer-udp` 3.2, 3.4의 측정 기록). MATLAB SG에서 받은 2 MS/s 2채널(화면 없음, 20초 3번)에서도 3.2–4.2 %를 잃었습니다(2026-12-07, PC의 SG → 젯슨 USB, 합성 신호. SG는 건너뛰지 않았고 잃은 수는 젯슨 커널이 버린 수와 거의 같음. `sg-udp` 3.4의 G2). 창을 `--start`로 띄우면 수신을 시작한 첫 1초 안에 1 MS/s 1채널에서도 잃을 수 있습니다(3.4에서 데이터그램 78개. 무엇이 수신을 막았는지는 아직 재지 않음). `--screenshot`을 쓰면 창을 닫으며 사진을 저장하는 동안에도 밀려, 끝에 잃을 수 있습니다(요약을 그 뒤에 만듦). 창을 켠 채 오래 받으면 기본 수신 버퍼로는 1 MS/s 1채널에서도 잃습니다(2026-12-23 젯슨 실측, RTX 노트북의 SG → 젯슨 USB, 합성 신호, 조건마다 한 번): 30분에 0.32 %, 5분 회차에서 초당 데이터그램 2,778개인 조건은 약 0.3 %, 5,556개는 약 17 %, 11,111개는 약 60 %. 초당 5,556개 이상에서는 받은 수가 초당 약 4,400–4,600개에서 늘지 않았고, 수신 버퍼 상한(`rmem_max`)을 4 MiB로 올려도 2 MS/s의 손실은 거의 그대로였습니다(작업 261205-udp-data의 4.2, `docs/aidlc/intents/261205-udp-data/operation/validation.md`).
- UDP 모드는 IPv4만 됩니다. TCP 연결이 IPv6 주소이면 UDP 소켓을 묶지 못해 다시 접속을 되풀이합니다(`viewer-udp` 3.4 검토 때 PC에서 탐침으로 확인. IPv6은 이 작업의 범위 밖).
