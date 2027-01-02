# 261205-udp-data 시험 도구

3.5(실제 연결 확인)와 4.2(젯슨 실측)에서 쓰는 도구입니다. **제품 코드가 아니고** SDR 저장소로 옮기지 않습니다. 다른 PC에서도 받아 쓸 수 있게 이 기록 폴더에 둡니다(3.5 질문 Q5, Q6 A, 2026-12-07 사전 지시로 적용).

- 젯슨에서 도는 것은 Python 3.6.9와 bash, 젯슨에 있는 패키지만 씁니다. MATLAB 쪽은 R2026b입니다.
- 주소는 `docs/environment.md`의 USB 네트워크 주소(PC 192.168.55.100, 젯슨 192.168.55.1)만 씁니다. SSH 대상 이름과 계정은 적지 않고 `<젯슨>`으로 씁니다.
- 결과는 `output/`(커밋하지 않음)에 남기고, 기록(`build-and-test.md`, 4.2 문서)에는 요약과 위치, 커밋 해시를 적습니다.

| 파일 | 어디서 | 하는 일 |
| --- | --- | --- |
| `probe_sg.py` | 젯슨(또는 PC) | SG에 명령을 직접 보내 제안 원고 12절 T1–T3, T7, T8을 본다. 항목마다 기대와 관측을 찍고, 틀린 것이 있으면 끝 코드 1 |
| `check35.sh` | 젯슨 | 3.5 실제 연결 확인의 단계(`off`, `on`, `t4`, `tcp`)를 하나씩 돌리고 환경과 UDP 커널 셈을 남긴다 |
| `sg_window_shot.ps1` | PC(PowerShell) | SG 창을 MATLAB 밖에서 PNG로 찍는다(FR-03). MATLAB의 `exportapp`는 MATLAB을 약 0.5초 멈춰, UDP로 보내던 SG가 건너뛰었다(PC 안 도구 확인) |
| `sg_remote.m` | PC MATLAB(데스크톱) | 사용자가 명령 창에 칠 수 없을 때 `SgApp(UdpAllowed=true)`을 띄우고(RF 켬) 명령 파일(`udp on\|off`, `snapshot <stem>`, `close`, `quit`)로 조작한다. 1초 `timer`가 파일을 보고 결과를 `<파일>.done`에 남긴다(2026-12-07 사전 지시 동안 더함) |
| `sg_snapshot.m` | PC MATLAB | SG 상태 칸의 값(`statusSnapshot()`)을 JSON으로 남긴다. 상태 칸을 한 번 다시 쓰므로 건너뜀을 보는 회차에서는 전송이 끝난 뒤에 부른다 |
| `jrun.sh` | 젯슨 | 4.2: 표시기를 한 번 돌리고 UDP 커널 셈을 앞뒤로 남긴다(sg-udp 3.4의 G1–G3에서 쓴 것) |
| `nfr01.sh` | 젯슨 | 4.2 NFR-01·02·11: 1 MS/s 1채널 UDP 30분, 창을 켠 채. 10초마다 메모리·CPU, 60초마다 화면 보호기를 깨움 |
| `nfr03.sh` | 젯슨 | 4.2 NFR-03·05·06: 한 조건(샘플률, 채널, TCP·UDP, 시간)을 창을 켠 채 한 번 잰다. `nfr01.sh`와 같은 기록(10초마다 메모리·CPU, 60초마다 화면 보호기를 깨움)을 회차 이름을 붙여 남긴다(2026-12-23 사전 지시 동안 더함) |
| `nfr04.sh` | 젯슨 | 4.2 NFR-04: 표시기를 창을 켠 채 돌리다가 시작 20초 뒤 5초 멈췄다 푼다(SIGSTOP → SIGCONT). 신호를 보낸 시각을 `<이름>.sig`에 남긴다(2026-12-23 사전 지시 동안 더함) |
| `nfr05.sh` | 젯슨 | 4.2 NFR-05: 한 조건에서 수신 스레드가 DATA 하나를 처리하는 시간을 잰다. 표시기를 `nfr05_probe.py`로 감싸 창을 켠 채 돌리고, 결과를 `<이름>.proc.json`에 남긴다. 그 밖의 기록은 `nfr03.sh`와 같다(2026-12-23 사전 지시 동안 더함) |
| `nfr05_probe.py` | 젯슨 | 표시기 코드를 고치지 않고, 실행할 때 `IcdClient`의 `_on_datagram`(UDP)과 `_on_data`(TCP)를 시간 재는 함수로 감싼 뒤 표시기를 그대로 돌린다. 소켓에서 받는 시간은 빼고, 횟수·중앙값·95·99번째 백분위수·최대·평균과 시간 재는 비용의 어림을 남긴다. 감싸는 비용이 더해지므로 손실과 늦은 정도는 `nfr03.sh`의 회차에서 읽는다 |
| `nfr09.sh` | 젯슨 | 4.2 NFR-09: 표시기를 창을 켠 채 UDP로 돌리면서 `nfr09_watch.py`를 함께 돌린다. 도는 동안 사용자가 USB 케이블을 뽑거나 `nfr09-block.sh`를 실행한다. 케이블이 뽑혀도 돌게 PC에서는 SSH와 떼어 부른다(2026-12-23 사용자가 NFR-09를 하자고 한 뒤 더함) |
| `nfr09_watch.py` | 젯슨 | 0.05초마다 젯슨 시계의 시각, 커널의 UDP 수신 수(`InDatagrams`, `RcvbufErrors`), USB 네트워크 장치(`rndis0`, `usb0`)의 carrier를 한 줄로 남긴다. UDP가 언제 끊겼는지를 젯슨 쪽에서 보는 기록이다. 표준 라이브러리만 쓴다 |
| `nfr09-block.sh` | 젯슨(사용자가 관리자 권한으로 실행) | 4.2 NFR-09 (2): PC의 SG 포트(5000)에서 온 TCP·UDP 패킷만 20초 동안 버리게 하는 `iptables` 규칙 두 줄을 넣었다가 지운다. 넣은 시각과 지운 시각, 앞뒤의 `INPUT` 목록을 기록 파일에 남긴다. 터미널이 끊기거나 Ctrl-C를 눌러도 규칙을 지운다. AI 도우미는 실행하지 않는다 |
| `clock_offset.py` | PC | PC와 젯슨의 시계 차이(FR-21, `docs/environment.md`의 "긴 측정 중의 시각") |
| `p7_setup.m`, `p7_dump.m`, `nfr_save.m` | PC MATLAB | 4.2: 띄운 `SgApp`에 측정 고리를 달아 스트림마다 SG 통계와 UDP 송신 `timer` 간격을 모으고 JSON으로 남긴다 |
| `timer_probe.m` | PC MATLAB | `pause(0.005)`의 실제 간격(창이 가려지면 약 16 ms로 늘어남, `docs/environment.md`) |

## 3.5 실제 연결 확인 (젯슨을 가져오는 날, 4.1 전에)

질문 Q1 A, Q2 A. 커밋한 판을 젯슨의 `~/jetson-study/output/run-092/src`에 따로 풀어 쓰고 `~/jetson-study/sw`는 건드리지 않습니다. 약 30–40분.

1. `/jetson-preflight`. 젯슨 데스크톱에 로그인돼 있어야 창을 띄울 수 있습니다.
2. PC(저장소 최상위, Git Bash): 커밋한 판을 묶어 옮기고 해시를 비교합니다.

   ```bash
   R=run-092
   mkdir -p output/$R      # 다른 PC에서 막 clone했으면 output/이 없다
   git archive --format=tar -o output/$R/src.tar HEAD sw/shared/sdrp sw/shared/test-vectors sw/jetson/iq-viewer \
       docs/aidlc/intents/261205-udp-data/construction/tools
   git rev-parse HEAD > output/$R/commit.txt
   ssh <젯슨> "mkdir -p ~/jetson-study/output/$R/src"
   scp -q output/$R/src.tar <젯슨>:~/jetson-study/output/$R/
   ssh <젯슨> "cd ~/jetson-study/output/$R/src && tar -xf ../src.tar"
   ```

   해시 비교는 `/jetson-run`의 3번과 같습니다(PC는 같은 묶음을 임시 폴더에 풀어 비교).
3. PC MATLAB(창이 보이는 MATLAB, 현재 폴더는 저장소 최상위): SG를 "UDP 허용" 켠 채 띄웁니다. SG 창은 보내는 동안 최소화하거나 가리지 않습니다(`timer`가 약 16 ms로 늘어남).

   ```matlab
   cd sw/host/matlab-sg
   addpath("../../../docs/aidlc/intents/261205-udp-data/construction/tools")
   app = SgApp(UdpAllowed=true);
   app.Settings.RfOn = true;      % 꺼진 채 시작하면 0을 보낸다. 915.1 MHz CW, 표시기 중심 915 MHz에서 +100 kHz
   ```

   SG는 끝까지 이 `app` 하나로 씁니다. 새로 띄운 `SgApp`의 첫 UDP 스트림에서 START 뒤 1–2초에 0.2초 넘게 밀려 건너뛴 적이 있어(PC 안 도구 확인, 새로 켠 MATLAB), 판정하지 않는 준비 회차(4번)를 먼저 돌립니다.

4. 젯슨(준비 회차, 판정에 쓰지 않음): `bash ~/jetson-study/output/run-092/src/docs/aidlc/intents/261205-udp-data/construction/tools/check35.sh ~/jetson-study/output/run-092 warm` (UDP 5초, 창 없음)
   - 이 PC에서 처음이면 Windows 방화벽 확인 창이 뜰 수 있습니다. 작업용 PC에서는 SG가 192.168.55.100에 UDP 소켓을 처음 묶을 때 떴고, 창이 열린 동안 Windows가 만든 MATLAB 차단 규칙이 TCP 5000 허용 규칙보다 앞서 연결이 끊겼습니다(`../sg-udp/measurements.md`의 "G 첫 시도"). 창이 뜨면 허용을 고르고(관리자 권한이 필요할 수 있음), 창이 뜬 것을 기록에 적은 뒤 `warm`을 다시 돌립니다.
   - `warm.log` 요약의 `transport`가 `UDP`이고 받은 샘플이 있으면 다음으로 갑니다.
5. PC MATLAB: `app.UdpAllowed = false;` (연결이 없을 때만 바뀜)
6. 젯슨: 같은 스크립트를 `off`로.
7. PC MATLAB: `app.UdpAllowed = true;`
8. 젯슨: `on`.
9. 젯슨: `t4`(60초). 시작하고 약 30초 뒤 PC(Git Bash, 저장소 최상위)에서 SG 창을 찍습니다. MATLAB은 건드리지 않습니다.

   ```bash
   powershell -NoProfile -ExecutionPolicy Bypass -File docs/aidlc/intents/261205-udp-data/construction/tools/sg_window_shot.ps1 -Out output/run-092/sg-t4.png
   ```

   끝나면 PC MATLAB에서 `sg_snapshot(app, "../../../output/run-092/sg-t4")`(알림 칸의 "전송 끝" 줄에 데이터그램 수와 건너뜀이 남음).
10. 젯슨: `tcp`(30초). 약 15초 뒤 같은 방법으로 `-Out output/run-092/sg-tcp.png`, 끝나면 `sg_snapshot(app, "../../../output/run-092/sg-tcp")`.
11. PC MATLAB: `app.close()`. 결과를 가져옵니다: `scp -r -q <젯슨>:~/jetson-study/output/run-092 output/`
12. 봅니다(`warm`은 판정하지 않음).
    - `probe-off.log`, `probe-on.log`: 마지막 줄의 "틀림 0".
    - `t1-viewer.log`: −38을 받고 TCP로 받았는지.
    - `t4.log`: 잃음 0, 보드 건너뜀 0, 형식 오류 0.
    - `tcp.log`: 빠진 샘플 0.
    - `t4.png`, `tcp.png`: 표시기 창 글자(FR-22).
    - `sg-t4.png`, `sg-tcp.png`, `.json`: SG 화면 글자(FR-03). "전송 방식", "UDP 송신" 줄과 알림 칸.
13. `build-and-test.md`의 "실제 연결 확인"에 적고 `result-reviewer`로 검토받은 뒤 3.5 승인을 요청합니다.

`check35.sh`가 표시기 창을 띄울 때 쓰는 pyqtgraph 위치는 `IQVIEWER_VENDOR`(기본 `~/jetson-study/vendor/python3-pyqtgraph/usr/lib/python3/dist-packages`)입니다. SG 주소와 포트는 `SG_HOST`, `SG_PORT`로 바꿀 수 있습니다.

## PC 안에서 도구만 확인하기

질문 Q5 A. `matlab -batch`의 `run_signal_board` 둘을 다른 포트에 띄우고(UDP 허용 켬·끔) PC Python으로 `probe_sg.py`를 돌립니다. 결과는 3.5의 근거가 아닙니다("PC 안, 도구 확인").

```bash
(cd sw/host/matlab-sg && matlab -batch "run_signal_board(BindAddress='127.0.0.1', Port=5200, Duration=300, UdpAllowed=true, ReportEvery=0)") &
(cd sw/host/matlab-sg && matlab -batch "run_signal_board(BindAddress='127.0.0.1', Port=5201, Duration=300, UdpAllowed=false, ReportEvery=0)") &
# 두 포트가 열리면
python docs/aidlc/intents/261205-udp-data/construction/tools/probe_sg.py --sdrp sw/shared/sdrp --host 127.0.0.1 --port 5201 --udp off
python docs/aidlc/intents/261205-udp-data/construction/tools/probe_sg.py --sdrp sw/shared/sdrp --host 127.0.0.1 --port 5200 --udp on
```

`check35.sh`까지 PC(Git Bash)에서 돌려 보려면 젯슨과 같은 폴더 배치(`<RUN>/src`에 `git archive`로 푼 판)를 만들고, PC에는 `python3`이라는 이름이 없으므로 `python`을 부르는 대리 파일을 PATH 앞에 둡니다. 젯슨에만 있는 파일(`/etc/nv_tegra_release`, `/proc/net/snmp`, `free`)은 PC에서 오류를 내고 빈 파일로 남습니다(`pc-run-udp38`).

```bash
mkdir -p <RUN>/shim && printf '#!/bin/bash\nexec python "$@"\n' > <RUN>/shim/python3 && chmod +x <RUN>/shim/python3
PATH="<RUN>/shim:$PATH" SG_HOST=127.0.0.1 SG_PORT=5201 bash <RUN>/src/docs/aidlc/intents/261205-udp-data/construction/tools/check35.sh <RUN> off
```

## 4.1 젯슨 적용 (초안, 3.5 승인 뒤)

4.1을 시작할 때 이 초안을 그 단계의 기록으로 옮겨 확정합니다. SG(MATLAB)는 PC의 저장소 폴더에서 그대로 실행하므로 따로 적용하지 않습니다.

1. `/jetson-preflight`.
2. PC: 적용할 커밋을 임시 폴더에 풉니다. `git archive <커밋> sw/jetson/iq-viewer sw/shared/sdrp sw/shared/test-vectors | tar -x -C <임시 폴더>`. `__pycache__`가 없게 합니다.
3. 젯슨: 지금 폴더를 옮겨 둡니다(되돌리기용). `mkdir -p ~/jetson-study/backup && mv ~/jetson-study/sw/jetson/iq-viewer ~/jetson-study/backup/<날짜>-iq-viewer`. `sdrp`, `test-vectors`도 같게 합니다. `test-vectors`를 빠뜨리면 표시기 시험 12개가 오류입니다(3.5의 첫 젯슨 실행).
4. `scp -r -q`로 세 폴더를 `~/jetson-study/`의 같은 상대경로에 옮깁니다.
5. 양쪽에서 같은 목록의 해시를 비교합니다(`/jetson-run`의 3번). 다르면 멈춥니다.
6. 젯슨에서 단위 시험 전체를 돌립니다(3.5와 같은 명령: `sw/shared/sdrp/tests`, 표시기 시험은 `QT_QPA_PLATFORM=offscreen`과 사용자 폴더의 pyqtgraph).

되돌리기: 3번에서 옮겨 둔 폴더를 제자리로 되돌립니다. UDP 모드는 실험 기능이고 기본값은 TCP라서, 표시기를 `--transport` 없이 실행하면 지금까지와 같습니다(FR-23).

## 4.2

측정 조건은 [`inception/units.md`](../../inception/units.md)의 "측정 조건 (2.5)"에 있고, 자세한 절차는 4.2에서 정합니다. 위 표의 4.2 도구는 그때 쓰려고 준비해 둔 것입니다. 4.2는 3.5 승인과 4.1(젯슨 적용) 뒤에 합니다.

### PC 쪽 진행 스크립트 (`pc/`)

4.2의 회차를 PC에서 이어서 돌리는 스크립트입니다(2026-12-23 측정에 쓴 것. 처음에는 세션의 임시 폴더에 두고 썼고, 다시 해 볼 수 있게 여기에 넣었습니다). 저장소 최상위에서 Git Bash로 부르고, 젯슨은 SSH 설정의 `jetson`이라는 이름으로 접속합니다(다른 이름이면 스크립트의 `jetson`을 바꿉니다). 젯슨의 `~/jetson-study/output/<run-NNN>/tools`에 이 도구 폴더의 사본이 있어야 합니다.

| 파일 | 하는 일 |
| --- | --- |
| `pc/batch-pc.sh` | 회차를 하나씩 돌린다. 회차마다 PC가 한가한지 최대 5분 기다리고(`pc-idle-wait.ps1`), 남은 메모리가 4,000 MB보다 적으면 그 회차 전에 멈춘다. 사용: `batch-pc.sh <nfr03\|nfr04\|nfr05> <run-NNN> <초> <이름:fs_hz:ch_mask:tcp\|udp> ...` |
| `pc/nfr03-pc.sh`, `pc/nfr04-pc.sh`, `pc/nfr05-pc.sh` | 회차 하나: 젯슨 상태 읽기(`eth0`에 IPv4가 있거나 MATLAB이 남아 있으면 멈춤) → MATLAB을 새로 띄움 → SG 창을 맨 위에 둠 → 시계 차이 → 준비 실행 5초(창 없이) → 본 회차(젯슨의 `nfr03.sh`, `nfr04.sh`, `nfr05.sh`) → 시계 차이 → SG 통계(`snapshot`) → MATLAB 끝냄(`quit`) → 젯슨의 기록을 가져옴 → 요약 한 줄 |
| `pc/nfr01-pc.sh` | NFR-01·02·11의 30분 회차 하나(`nfr01.sh`). 사용: `nfr01-pc.sh <run-NNN> [초]` |
| `pc/start-sg.ps1` | 데스크톱 MATLAB을 새로 띄워 `sg_remote.m`으로 `SgApp`(UDP 허용 켬, RF 켬)을 열고 준비 파일을 최대 420초 기다린다. `-LogFile`을 주면 명령 창의 글(가상 보드의 알림, 밀리초 시각)을 파일로 남긴다. 새로 뜬 MATLAB의 프로세스 번호를 `pids` 줄로 알린다 |
| `pc/nfr09-pc.sh` | NFR-09의 한 번을 두 걸음으로 돌린다. `start <run-NNN> <이름> [초]`: 젯슨 상태 읽기 → MATLAB을 새로 띄움(로그 남김) → 시계 차이 → `netwatch.ps1`과 `pccpu.ps1`을 따로 띄움 → 젯슨의 `nfr09.sh`를 떼어 띄움. `finish <run-NNN> <이름>`: 젯슨 회차가 끝나기를 기다림 → 시계 차이 → SG 통계 → 이 회차가 띄운 MATLAB만 끝냄 → 기록을 가져옴. 시작할 때와 끝낼 때 남은 명령 파일(`sgcmd.txt`)을 지운다 |
| `pc/netwatch.ps1` | 약 0.03초마다 PC 시계의 시각, PC 전체의 UDP 송신 데이터그램 수, USB 네트워크 어댑터의 상태와 보낸 바이트를 남긴다. SG가 UDP를 언제까지 보냈는지 MATLAB 밖에서 보는 기록이다. 어댑터 목록은 10줄에 한 번만 읽는다(줄마다 읽으면 PC가 눈에 띄게 바빠졌다) |
| `pc/topmost.ps1` | SG 창("MATLAB SG")을 맨 위에 두거나(`-Off`로) 푼다. 창이 아직 안 보이면 최대 20초 기다린다 |
| `pc/pccpu.ps1` | PC 전체 CPU와 남은 메모리를 1초마다 남긴다 |
| `pc/pc-idle-wait.ps1` | CPU 30초 평균이 20 % 이하이고 남은 메모리가 기준 이상이며 다른 프로젝트의 프로세스가 없는 것이 두 번 이어질 때까지 기다린다 |
| `pc/rxprocs.ps1` | 같은 PC에서 도는 다른 프로젝트의 프로세스 수를 센다(이름은 이 PC에 맞춘 것이라 다른 PC에서는 고쳐야 한다) |
| `pc/one-line.py` | 회차 하나의 요약 한 줄(진행 확인용. 기록에 넣는 값은 원본에서 다시 센다) |

NFR-09(2026-12-23 밤 – 12-24)의 도구는 측정하는 자리에서 썼고 도중에 두 번 고쳤습니다: `netwatch.ps1`이 어댑터 목록을 10줄에 한 번만 읽게(`block-2` 뒤), `nfr09-pc.sh`가 남은 명령 파일을 지우게(`cable-3`의 첫 시도 뒤). 자세한 것은 [`operation/validation.md`](../../operation/validation.md)의 "NFR-09"와 "수행 절차".

2026-12-23 측정 도중 바뀐 점: `start-sg.ps1`의 대기는 `run-105`의 둘째 회차 뒤 150초에서 420초로, `topmost.ps1`의 창 기다리기는 `run-106`의 둘째 회차부터, `batch-pc.sh`(회차마다 한가함·메모리 확인)는 `run-106`부터 썼습니다.

