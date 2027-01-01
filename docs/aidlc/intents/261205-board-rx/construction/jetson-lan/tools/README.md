# jetson-lan 측정 도구

`jetson-lan` 3.4의 "가"(USB 네트워크, 2026-12-07 새벽, `output/run-073`)에서 쓴 스크립트의 사본입니다. "나"(유선)에서 같은 스크립트를 주소만 바꿔 씁니다(설계: 길마다 같은 스크립트, 같은 묶음, 같은 서버).
**제품 코드가 아니고** SDR 저장소로 옮기지 않습니다. 다른 PC에서도 받아 쓸 수 있게 여기에 둡니다(`output/`은 커밋하지 않으므로).

- 젯슨에서 도는 것은 bash와 Python 3.6.9, 젯슨에 있는 것만 씁니다(`tegrastats`, `top`, `xscreensaver-command`. `sudo` 없음).
- SSH 대상 이름과 계정은 적지 않고 `<젯슨>`으로 씁니다. 주소는 `<PC 주소>`로 씁니다(USB 네트워크면 192.168.55.100, 유선이면 PC의 유선 주소).
- 파일은 `run-073`에서 쓴 그대로입니다. 여기에 넣은 뒤에는 다시 실행해 보지 않았습니다.

| 파일 | 어디서 | 하는 일 |
| --- | --- | --- |
| `env.sh` | 젯슨 | 다른 스크립트가 읽는 위치: 묶음 `~/iq-viewer-test/d/iq-viewer-1885e3e`, 저장소 사본 `~/iq-viewer-test/src`, 결과 폴더(이 스크립트들이 있는 폴더). **묶음을 다시 만들었으면 여기와 `header.sh`의 묶음 이름을 고칩니다** |
| `header.sh <PC 주소>` | 젯슨 | 환경 기록: 시스템, Python과 패키지 판, 전원 모드, 묶음의 해시와 `--verify`, `rx_rate.py`의 해시, 소켓 버퍼, `ip route get`, 화면 보호기, 화면, 메모리 |
| `rx.sh <이름> <초> <PC 주소> [rx_rate 옵션…]` | 젯슨 | 받기만 한 번(`rx_rate.py`). U1, L1 |
| `measure.sh <이름> <초> gui\|nogui <PC 주소> [표시기 옵션…]` | 젯슨 | 묶음의 표시기를 한 번 돌리고 자원을 기록(메모리, 스왑, 온도, `tegrastats`, `procmon.tsv`, `top` 한 번, 창 그림). 시작 전에 화면 보호기를 깨움. U2n, U3, L2n, L3 |
| `seq_u2.sh <PC 주소> <초> <fs> [fs…]` | 젯슨 | 한 샘플률을 4번(첫 번은 통계에서 뺌) 창으로. U2, L2 |
| `procmon.py <pid> <간격 초> <출력 파일>` | 젯슨 | 프로세스의 CPU 시간과 RSS를 1초마다 적음(`measure.sh`, `rx.sh`가 부름) |
| `jstats2.py <젯슨 결과 폴더>` | PC | 가져온 결과로 U2·U2n·U3의 표를 냄(받은 샘플률, 늦은 정도, CPU, 메모리, 온도) |
| `clock_pair.py --target <젯슨> --duration <초> [--every <초>]` | PC | (2026-12-07 더함, D1) 젯슨 `time.monotonic()` − PC `time.perf_counter()`와 두 `time.time()`의 차이를 SSH 통로 하나로 잼(40번 중 왕복이 짧은 5번의 중앙값). 처음·끝(과 `--every`마다) 한 줄씩, 끝에 두 시계의 빠르기 차이(ppm) |
| `recvq.sh <초> <PC 주소> [포트]` | 젯슨 | (2026-12-07 더함, D2) 표시기 연결의 Recv-Q·Send-Q를 1초마다 적음(`ss -tn`, `sudo` 없음) |
| `dstats.py <run 폴더> <이름>…` | PC | (2026-12-08 더함) D4–D6 결과 표: 실행마다 분별 "늦음 최대"의 중앙값, 서버에 밀린 양(D3), 보내기 대기열, 젯슨 Recv-Q(D2), 시계 변화(D1). 결과 폴더는 `jetson/<이름>/`, `jetson/<이름>-recvq.tsv`, `pc/<이름>-fw.log`, `pc/<이름>-clock.txt` 꼴 |
| `lan_driver.sh <단계…>` | PC | (2026-12-24 더함) 유선 "나"의 순서를 한 번에 돌리는 묶음: `header`(환경), `l1`(최대 처리량), `l2`(표시기 4단계), `l2n`(밀린 단계만 창 없이), `l3`(10분 창 3번과 창 없이 1번, D1–D3 함께), `fetch`(결과 가져오기). 서버를 띄우고 젯슨 쪽 스크립트를 SSH로 부릅니다. `HOST=<PC의 유선 주소>`를 환경 변수로 줍니다. 전체는 약 65분(2026-12-24 21:44–22:47에 `header l1`, 이어서 `l2 l3 fetch`로 실행함. 결과 `output/run-101`, 기록 `../measurements.md` "유선 측정"). 그 측정 때의 판은 `header`와 `l1`이 젯슨 화면 보호기를 깨우지 않았습니다(표시기 실행만 `measure.sh`가 깨움). 2026-12-23에 유선용으로 젯슨에 옮겨 둔 `env.sh`와 `header.sh`는 묶음 이름을 `iq-viewer-f9696d6`으로, 묶음과 저장소 사본의 위치를 결과 폴더 안(`d/`, `src/`)으로 고친 것이었습니다(아래 "쓰는 순서" 2의 안내대로 고쳐 씁니다). 같은 밤 23:07–23:40에 USB 쪽 다시 재기(`HOST=<PC의 USB 쪽 주소> RUN=run-115 L3_RUNS="l3-1:gui"`)와 유선 받기만 다시 재기(`RUN=run-116`, `header l1 fetch`)에도 썼다. 그 앞에 두 가지를 더했다: `l1`이 시작 전에 화면 보호기를 깨움, `L3_RUNS="이름:gui\|nogui …"`로 10분 실행 목록을 고름(기본은 창 3번과 창 없이 1번). 새 결과 폴더는 젯슨의 앞선 결과 폴더에서 젯슨 쪽 스크립트를 복사하고 묶음 폴더 `d`와 `src`를 가리키게 해서 준비했다. 2027-01-02에 `L3_SECS=<초>`(10분 실행의 길이, 기본 600)와 `VOPT="<표시기 옵션>"`을 환경 변수로 줄 수 있게 했다(주지 않으면 전과 같다. 준비 실행과 Orin 측정에 씀) |
| `lan_stats.py <run 폴더>` | PC | (2026-12-24 더함) `lan_driver.sh` 결과에서 유선 절의 값을 냄: L1의 중앙값과 범위, L2 단계별 값(온도는 `tegrastats`의 실행 중 최댓값), L3의 자원 값과 "늦음 최대"에서 그 시각의 시계 차이(D1)를 줄마다 뺀 분별 중앙값. `PYTHONIOENCODING=utf-8`을 주고 실행. 2027-01-02에 L3의 상태 줄 시각을 PC 시각으로 바꿀 때 첫 시계 읽기의 "젯슨 time − PC time"을 빼게 했다(Orin의 벽시계가 PC와 몇 초 달라서. 그전에는 같다고 보았다) |
| `orin/env.sh`, `orin/header.sh`, `orin/measure.sh` | Jetson Orin Nano Super | (2027-01-02 더함) 위의 같은 이름 스크립트를 Orin에서 쓰는 꼴. 묶음 대신 적용한 판(`~/jetson-study/releases/iq-viewer/current`)의 `run_viewer.sh`를 `--preset board --start`로 돌리고, 화면은 VNC(`:1`), 화면이 꺼지지 않게 `xset s reset`을 2분마다 한다(설정은 바꾸지 않음). 남기는 파일의 이름이 같아 `lan_stats.py`와 `dstats.py`를 그대로 쓴다 |
| `pcmon.ps1 -Out <파일> -Stop <멈춤 파일>` | PC | (2026-12-24 더함) 10초마다 PC의 CPU 전체 %와 MATLAB 프로세스 수를 적음(`lan_driver.sh`가 부름) |

D3(서버에 밀린 양을 시간별로)은 도구가 아니라 흉내 서버의 옵션이다: `fw_board.py --backlog-log 1`(`sw/shared/sdrp/README.md`). 이 세 가지는 2026-12-07에 더했고, 위의 "`run-073`에서 쓴 그대로"에 들지 않는다.

## 쓰는 순서

1. `/jetson-preflight`. 젯슨 데스크톱에 로그인돼 있어야 창이 뜹니다.
2. 젯슨의 준비(`run-073` 때 만든 것이 남아 있으면 그대로 씁니다):
   - `~/iq-viewer-test/d/iq-viewer-1885e3e.tar.gz`: 표시기 묶음(`sw/jetson/iq-viewer/README.md`의 "묶음으로 쓰기"로 만듦).
   - `~/iq-viewer-test/src/`: 저장소의 `sw/shared/sdrp`가 들어 있는 사본(`rx_rate.py`를 씀).
   - 결과 폴더 `~/jetson-study/output/run-NNN/`에 이 폴더의 스크립트를 `scp`로 옮깁니다(번호는 상태 파일의 "다음 단계").
3. PC에서 보드 흉내 서버를 띄웁니다(받는 주소는 젯슨이 접속할 PC의 주소):

   ```bash
   python -u sw/shared/sdrp/fw_board.py --bind <PC 주소> --port 5000                 # 2.56·5·10 MS/s, 창 없는 실행, 10분
   python -u sw/shared/sdrp/fw_board.py --bind <PC 주소> --port 5000 --limits icd    # 1 MS/s 단계(펌웨어 범위는 2.56 MS/s 미만을 거절)
   python -u sw/shared/sdrp/fw_board.py --bind <PC 주소> --port 5000 --no-pace       # 최대 처리량(받기만)
   ```

4. 젯슨에서(결과 폴더 안):

   ```bash
   bash header.sh <PC 주소>
   for i in 0 1 2 3 4 5; do bash rx.sh l1-rx-$i 10 <PC 주소> --fs 2560000 --quiet; sleep 3; done   # L1 (서버 --no-pace)
   bash seq_u2.sh <PC 주소> 60 1000000                                                              # L2 1 MS/s (서버 --limits icd)
   bash seq_u2.sh <PC 주소> 60 2560000 5000000 10000000                                             # L2 나머지
   bash measure.sh l2n-10000000 60 nogui <PC 주소> --fs 10000000 --bw 2000000                       # L2n (밀린 단계만)
   bash measure.sh l3 600 gui <PC 주소> --fs 2560000 --bw 2000000 --graphs spectrum,waterfall       # L3 (10분)
   ```

   - 유선이면 그 앞에 `ip route get <PC 주소>`가 `eth0`을 가리키는지 봅니다(`header.sh`가 `net.txt`에 남깁니다).
   - 실행 이름은 `run-073`에서 `u1-rx-N`, `u2-<fs>-gui-N`이었습니다. `seq_u2.sh`는 이름을 `u2-…`로 붙이므로 유선 결과는 폴더(실행 번호)로 구분합니다.
5. 결과를 PC로 가져와(`scp -r`) `python jstats2.py output/run-NNN/jetson`으로 표를 냅니다. `output/run-NNN/commit.txt`에 커밋을 남깁니다.

Jetson Orin Nano Super로 10분 실행만 잴 때(2027-01-02에 이렇게 씀, 결과 `output/run-153`):

1. Orin의 결과 폴더 `~/jetson-study/output/run-NNN/`에 `orin/`의 세 파일과 `procmon.py`, `recvq.sh`를 옮깁니다. 묶음과 저장소 사본은 필요 없습니다. PC에는 `output/run-NNN/pc/` 폴더를 만들어 둡니다(드라이버가 만들지 않습니다).
2. 재기 전에 `/jetson-preflight`를 하고, VNC 뷰어 창의 크기를 정해 둡니다. Orin의 화면 크기는 뷰어 창을 따라 바뀌고, 창이 커지면 표시기 CPU와 늦은 정도가 오릅니다(2027-01-02에 약 3 ms). 재는 동안 바꾸지 말고 `DISPLAY=:1 xdpyinfo | grep dimensions`를 앞뒤로 적습니다. Xvnc에서는 `xset q`가 화면이 켜졌는지를 알려 주지 않아 `screensaver-*.txt`에는 설정값만 남습니다.
3. PC의 저장소 최상위에서(`J`는 SSH 대상 이름. 값은 적지 않음):

   ```bash
   export HOST=192.168.55.100 J=<젯슨> RUN=run-NNN VOPT="--fs 2560000 --bw 2000000 --fc 2437000000 --graphs spectrum,waterfall"
   D=docs/aidlc/intents/261205-board-rx/construction/jetson-lan/tools/lan_driver.sh
   L3_SECS=60 L3_RUNS="warm:gui" bash $D l3                                  # 준비 실행 60초
   L3_RUNS="l3-1:gui l3-2:gui l3-3:gui" bash $D header l3 fetch              # 10분 세 번(약 35분)
   ```

4. `python lan_stats.py output/run-NNN`(이름이 `l3`로 시작하는 실행을 모두 봄)과 `python dstats.py output/run-NNN l3-1 l3-2 l3-3`으로 표를 냅니다.

## 알아 둘 것

- 값은 3번의 중앙값(최소–최대)으로 적었습니다(첫 번 제외). 표의 뜻과 판정 기준은 `../design.md`와 `../measurements.md`에 있습니다.
- USB 쪽 10분 실행의 "늦은 정도가 늘어남"(작업용 PC의 첫 실행)은 원인을 가르지 못했습니다(`../measurements.md` "발견한 것" 1). 유선 측정(2026-12-24)에서는 "늦음"이 10분에 22–41 ms 줄어 보였고 그 양이 같은 동안 PC와 젯슨의 시계가 벌어진 양과 1.5 ms 안에서 같았습니다(RTX 노트북, 네 번). 10분 실행을 읽을 때는 `clock_pair.py`의 기록으로 시계 차이를 빼고 봅니다(`lan_stats.py`).
- 사용자가 먼저 해야 하는 일(젯슨 `sudo nmcli`, PC 방화벽 규칙, 랜선)은 `../design.md`와 `docs/board-hookup.md`에 있습니다.
