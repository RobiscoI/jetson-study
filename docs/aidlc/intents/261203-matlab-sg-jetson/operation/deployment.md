# 보드 적용 (4.1): 표시기를 Jetson Orin Nano Super에 두고 되돌리기

- 상태: **Orin Nano Super에 적용하고 되돌리기까지 확인함(2027-01-01 03:10). 승인됨(사용자, 2027-01-01T07:41+09:00).** 지금 쓰는 판은 `08ba94d30276`이다. → 2027-01-02부터 쓰는 판은 `83104d66955f`이다(작업 261230-orin-port의 [`deployment.md`](../../261230-orin-port/operation/deployment.md)). 아래는 이 작업에서 적용할 때의 기록 그대로다.
- 대상: Jetson Orin Nano Super(JetPack 6.2.1, L4T R36.4.4). 사용자가 2026-12-30에 4. 운영을 이 장비 기준으로 하기로 정했다. Jetson Nano 2GB는 사용자가 다시 요청할 때 따로 확인한다(**Nano 미확인**).
- 정한 것(사용자, 2026-12-31): [`deployment-questions.md`](deployment-questions.md)의 Q1 A(판마다 폴더), Q2 A(PyQt5·pyqtgraph를 시스템에 설치. 사용자가 실행).
- `<젯슨>`은 사용자의 SSH 설정에 있는 Orin의 별칭이다. 계정 이름은 적지 않는다.

## 무엇을 적용하나

| 쪽 | 프로그램 | 두는 곳 | 적용하는 방법 |
| --- | --- | --- | --- |
| 젯슨 | 표시기 `sw/jetson/iq-viewer`, 통신 형식 모듈 `sw/shared/sdrp`, 시험 벡터 `sw/shared/test-vectors`(단위 시험용) | `~/jetson-study/releases/iq-viewer/<커밋>/` 아래에 저장소와 같은 상대경로 | 이 문서의 1–5 |
| PC | MATLAB SG `sw/host/matlab-sg` | 저장소 폴더 그대로 | 따로 옮기지 않는다. 같은 커밋의 저장소에서 `SgApp()`을 실행한다 |

- **버전은 커밋 앞 12자리로 적는다.** 젯슨에는 git이 있어도 사본은 git 저장소가 아니므로, 폴더 이름이 곧 버전이다.
- 적용하기 전부터 Orin의 `~/jetson-study/sw/`에 있던 표시기는 `6dc0eab`에 `fa41c4a`의 `window.py`와 `test_window.py`를 덮은 것이다(3.5의 측정에 쓴 것). `fa41c4a`부터 `08ba94d30276`까지 `sw/jetson/iq-viewer`, `sw/shared/sdrp`, `sw/shared/test-vectors`에서 바뀐 파일은 표시기 `README.md` 하나다(`git diff --stat`). 적용한 판의 `README.md`에는 아래 0절에서 고치기 전의 설치 명령이 들어 있다(설치는 끝났으므로 다시 옮기지 않았다). 그래서 이번 적용으로 표시기의 동작이 바뀌지는 않고, 어느 커밋인지 알 수 있는 자리에 다시 두는 것이다.
- PC의 SG는 `380196e`(작업 `261230-sg-matlab-crash`)에서 바뀌었다. `build/sg-exe/sg.exe`는 2026-12-07에 만든 것이라 이 수정이 들어 있지 않다. **이 절차는 MATLAB의 `SgApp()`을 쓴다.** 실행 파일을 쓰려면 다시 빌드해야 한다.
- 실제 SDR 보드(7020)의 비트스트림과 펌웨어는 이 작업의 범위가 아니다.

## 왜 판마다 폴더를 따로 두나

`~/jetson-study/sw/`는 다른 작업(`261230-orin-cuda-fft`의 `spec-gpu`)도 쓴다. 그 폴더를 통째로 바꾸면 다른 작업이 쓰던 파일이 함께 바뀔 수 있다.
판마다 폴더를 두고 `current` 링크만 바꾸면 되돌릴 때 파일을 옮기지 않고, 전에 쓰던 판이 그대로 남는다. 한 판은 1 MB보다 작다(파일 46개).

```text
~/jetson-study/releases/iq-viewer/
  08ba94d30276/sw/...           한 판(저장소와 같은 상대경로)
  08ba94d30276.files.sha256     그 판의 파일 해시 목록
  iq-viewer-08ba94d30276.tar.gz 옮긴 묶음(.sha256과 함께)
  current -> 08ba94d30276       지금 쓰는 판
  previous                      바로 전에 쓰던 판의 이름(글자 한 줄)
```

## 0. 시작하기 전에

1. 다른 작업이 Orin을 쓰고 있지 않은지 확인한다. 빌드나 속도 측정 중이면 기다린다.
2. `/jetson-preflight`를 한다. Orin은 시간 서버가 없어 전원이 빠지면 시각이 틀어진다(2026-12-30에 37,826초 늦은 적이 있다). PC와 2초 넘게 다르면 사용자가 맞춘 뒤 이어간다.
3. PC의 방화벽에 "SDRP 5000 (Jetson USB)" 규칙이 있는지 본다(`sw/host/matlab-sg/README.md`).

PyQt5와 pyqtgraph가 시스템에 없으면(Q2 A) **사용자가** 한 번 설치한다. AI 도우미는 `sudo` 명령을 실행하지 않는다. 받아 둔 패키지 21개는 Orin의 `~/jetson-study/packages/pyqt5-jammy/`에 있다.

```bash
# [사용자] Orin에 접속해서(ssh <젯슨>) 한 줄씩. 먼저 설치 없이 본다. 기대: 새로 설치 21, 올림 0, 지움 0, 인터넷에서 받으려는 파일 0
cd ~/jetson-study/packages/pyqt5-jammy && sha256sum -c --quiet SHA256SUMS
O="-o Dir::Etc::sourcelist=/dev/null -o Dir::Etc::sourceparts=/dev/null --no-install-recommends --no-upgrade"
apt-get $O -s install ./*.deb | grep -E "newly|^Remv"
apt-get $O --print-uris -y install ./*.deb | grep -c "http://"
# [사용자] 위 결과가 기대와 같을 때만
sudo apt-get $O install ./*.deb
```

`-o Dir::Etc::...` 둘은 이 명령에서만 인터넷 저장소 목록을 쓰지 않게 한다. 빼면 apt가 같은 버전을 저장소 목록에서도 찾아, 옮겨 둔 파일 대신 인터넷에서 받으려다 멈춘다(2026-12-31, Orin에서 겪음). `-s`의 결과에는 이 차이가 나오지 않아서 `--print-uris`로 따로 본다.

## 1. PC에서 묶기

저장소 맨 위에서 Git Bash로 실행한다. `git archive`는 커밋된 내용만 넣으므로 커밋하지 않은 변경이나 `__pycache__`가 섞이지 않는다.

```bash
# [PC]
V=$(git rev-parse --short=12 HEAD)
mkdir -p output/deploy
git archive --format=tar.gz --prefix="$V/" -o "output/deploy/iq-viewer-$V.tar.gz" "$V" sw/jetson/iq-viewer sw/shared/sdrp sw/shared/test-vectors
(cd output/deploy && sha256sum "iq-viewer-$V.tar.gz" | sed 's/ [ *]/  /' > "iq-viewer-$V.tar.gz.sha256")
echo "$V"
```

## 2. 옮기기

```bash
# [PC]
ssh <젯슨> 'mkdir -p ~/jetson-study/releases/iq-viewer'
scp "output/deploy/iq-viewer-$V.tar.gz" "output/deploy/iq-viewer-$V.tar.gz.sha256" <젯슨>:jetson-study/releases/iq-viewer/
```

## 3. 풀고 확인하기

젯슨에서 실행한다. `V`에는 1에서 나온 12자리를 넣는다. 아직 `current`를 바꾸지 않으므로 쓰던 판에는 영향이 없다.

```bash
# [젯슨]
cd ~/jetson-study/releases/iq-viewer
if [ -e "$V" ]; then
    echo "이미 있는 판: 풀지 않음"
elif sha256sum -c "iq-viewer-$V.tar.gz.sha256" && tar xzf "iq-viewer-$V.tar.gz"; then
    (cd "$V" && find . -type f | LC_ALL=C sort | xargs sha256sum) > "$V.files.sha256"
    echo "파일 $(wc -l < "$V.files.sha256")개"
fi
```

그다음 새 판의 단위 시험을 돌린다. 두 시험 모두 실패가 없어야 다음으로 간다.

```bash
# [젯슨, 시험]
cd ~/jetson-study/releases/iq-viewer/$V
export PYTHONDONTWRITEBYTECODE=1 PYTHONIOENCODING=utf-8
python3 -m unittest discover -s sw/shared/sdrp/tests
QT_QPA_PLATFORM=offscreen python3 -m unittest discover -s sw/jetson/iq-viewer/tests
```

## 4. 쓰는 판 바꾸기

실행 중인 표시기 창을 먼저 닫는다. 이미 떠 있는 창은 링크를 바꿔도 전의 판으로 계속 돈다.

```bash
# [젯슨]
cd ~/jetson-study/releases/iq-viewer
if [ -d "$V/sw/jetson/iq-viewer" ] && [ "$(readlink current)" != "$V" ]; then
    if [ -L current ]; then readlink current > previous; fi
    ln -sfn "$V" current
else
    echo "바꾸지 않음: $V 는 없는 판이거나 이미 쓰는 판"
fi
echo "current: $(readlink current), previous: $(cat previous 2>/dev/null || echo 없음)"
```

## 5. 실행하고 확인하기

PC의 MATLAB에서 SG를 띄우고, 톤이 표시기의 수신 대역 안에 들어오게 RF 주파수를 정한 뒤 RF 출력을 켠다(창의 칸으로 해도 같다). 전송은 표시기가 접속해 시작한다.

```matlab
cd sw/host/matlab-sg            % 저장소 맨 위에서
app = SgApp();                  % 192.168.55.100:5000에서 접속을 받는다
app.Settings.RfHz = 2437.1e6;   % 중심 2437 MHz에서 +100 kHz
app.Settings.RfOn = true;       % RF 출력은 꺼진 채 시작한다
```

젯슨에서는 다음을 실행한다. 화면은 VNC(`:1`)다. 새로 띄운 MATLAB의 첫 접속은 전송이 시작되기까지 몇 초 걸릴 수 있다(PC 안에서 약 3초).

```bash
# [젯슨, 화면]
cd ~/jetson-study/releases/iq-viewer/current/sw/jetson/iq-viewer
DISPLAY=:1 sh run_viewer.sh --host 192.168.55.100 --fc 2437000000 --start
```

패키지를 시스템에 설치하지 않은 Orin이면 그 앞에 다음을 준다. 3.5의 측정에 쓴 값과 같다.

```bash
# [젯슨, 설치하지 않을 때만]
R=$HOME/jetson-study/packages/pyqt5-root
export LD_LIBRARY_PATH=$R/usr/lib/aarch64-linux-gnu
export PYTHONPATH=$R/usr/lib/python3/dist-packages
export QT_PLUGIN_PATH=$R/usr/lib/aarch64-linux-gnu/qt5/plugins
```

(2027-01-02 덧붙임: 지금의 Orin에는 이 폴더 `packages/pyqt5-root`가 없다. 패키지를 시스템에 설치한 뒤 2027-01-01 23:19에 작업 261230-orin-port가 사용자 승인을 받아 지웠다. 그래서 위 환경 변수는 쓰지 않는다.)

지금 어느 판인지, 파일이 옮긴 그대로인지는 언제든 이렇게 본다.

```bash
# [젯슨]
cd ~/jetson-study/releases/iq-viewer
readlink current
(cd current && sha256sum -c --quiet "../$(readlink ../current).files.sha256") && echo "파일이 옮긴 그대로임"
```

## 되돌리기

### 표시기

바로 전에 쓰던 판으로 돌아간다. 한 번 더 실행하면 다시 새 판이 된다.

```bash
# [젯슨, 되돌리기]
cd ~/jetson-study/releases/iq-viewer
P=$(cat previous) && [ -d "$P" ] && readlink current > previous && ln -sfn "$P" current
echo "current: $(readlink current), previous: $(cat previous)"
```

- 처음 적용할 때는 `previous`가 없다. 그때는 `~/jetson-study/sw/jetson/iq-viewer`에 있는 지금까지의 사본을 그대로 쓴다. 이 절차는 그 폴더를 바꾸거나 지우지 않는다.
- 더 오래된 판으로 가려면 `V`에 그 판의 이름을 넣고 4를 다시 한다. 폴더가 없으면 그 커밋으로 1–3을 다시 한다(1에서 `V=$(git rev-parse --short=12 <커밋>)`).
- 판을 지울 때는 `current`와 `previous`가 가리키지 않는 것만 이름을 적어 지운다.

### PC의 SG

`git worktree add ../jetson-study-sg <커밋>`으로 전의 커밋을 다른 폴더에 꺼내 그 폴더의 `sw/host/matlab-sg`에서 실행한다. 쓰던 저장소 폴더의 커밋은 옮기지 않는다. `380196e`보다 전으로 돌아가면 전송 중에 상태를 자주 읽을 때 MATLAB이 비정상 종료할 수 있는 문제도 함께 돌아온다.

### 패키지

사용자가 실행한다. 먼저 `-s`로 지워질 것이 그 21개뿐인지 본다.

```bash
# [사용자]
ssh <젯슨> 'cd ~/jetson-study/packages/pyqt5-jammy && apt-get -s remove $(for f in *.deb; do dpkg-deb -f "$f" Package; done) | grep -c "^Remv"'
ssh -t <젯슨> 'cd ~/jetson-study/packages/pyqt5-jammy && sudo apt-get remove $(for f in *.deb; do dpkg-deb -f "$f" Package; done)'
```

## Orin에서 확인한 것

- 실행 위치: **Jetson Orin Nano Super**(L4T R36.4.4, 커널 5.15.148-tegra, Python 3.10.12, numpy 1.21.5, 시스템에 설치한 PyQt5 5.15.6(Qt 5.15.3)과 pyqtgraph 0.12.4, 전원 모드 25W, 화면은 VNC `:1`). 보내는 쪽은 작업용 PC의 MATLAB R2026b SG(`SgApp`, 저장소 커밋 `4e7abe6`. 그때 커밋하지 않은 변경은 문서뿐이고 SG 코드는 커밋 그대로), 연결은 USB 네트워크, TCP 5000. 입력은 **합성**(CW 2437.1 MHz, −10 dBFS)이다. 실제 SDR 보드와 전파는 없다.
- 적용한 판: `08ba94d30276`. 되돌리기 확인에는 `fa41c4aa2a31`을 썼다. 두 판의 표시기 코드는 같고 README만 다르므로, 되돌리기 시험이 보인 것은 **절차가 되는지**이고 다른 코드로 돌아가는지는 아니다.
- 시각: D1과 D3은 2026-12-31 21:27–21:28, 설치는 2027-01-01 03:03:10–03:03:28(Orin의 apt 기록), D4–D8은 03:04–03:10.
- 메모리와 온도: D6 앞의 available 4,618–4,630 MB, 온도(`thermal_zone0`) 43.2–43.6 °C. Ubuntu 오류 보고 창 두 개(다른 작업의 시험이 남긴 것)가 떠 있는 채였다.
- 결과 파일: `output/run-139/`(커밋하지 않음). 스크립트(`unit.sh`, `rx.sh`, `sg_usb.m`)와 이 문서에서 꺼낸 블록도 그 안에 있다.

| 번호 | 시험 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| D1 | `/jetson-preflight` | 모델·시스템·시각·메모리·포트가 기준 안 | 모델, 시스템, 메모리, 포트는 기준 안. 패키지(PyQt5, pyqtgraph)는 이때 없었고 D2에서 채움. 시각은 처음에 PC보다 4.01–4.14초 늦었고(3번), 사용자가 맞춘 뒤 0.34–0.35초 빠름(3번) | 통과(시각은 맞춘 뒤) | 기준의 "NTP 동기"는 Orin에 시간 서버가 없어 채우지 못한다. 전원이 빠지면 다시 틀어진다 |
| D2 | 패키지 모의 설치와 설치(사용자) | 새로 21, 올림 0, 지움 0. `import PyQt5, pyqtgraph`가 환경 변수 없이 됨 | apt 기록에 새로 설치 21개만 있고 올림·지움 줄이 없음. 21개 모두 받아 둔 파일과 같은 버전(`d2-versions.txt`). 환경 변수 없이 `import` 됨 | 통과 | 바로 되지 않았다. 한 번은 붙여 넣은 명령 끝에 `~`가 붙어 멈췄고, 한 번은 초안의 명령이 인터넷에서 받으려다 멈춰 0절의 명령을 고쳤다. 맨 처음 실행했다고 한 때에 왜 설치되지 않았는지는 모른다. 사용자가 실행한 것은 0절의 명령에서 `./*.deb`를 그 폴더의 전체 경로로 적은 것이다(같은 파일의 `Commandline`). 0절의 `./*.deb` 꼴은 설치 없이만 봤고(새로 21, 인터넷에서 받으려는 파일 0. 출력은 저장하지 않음) 그 꼴로 설치하지는 않았다 |
| D3 | 1–3으로 `fa41c4aa2a31`과 `08ba94d30276`을 둠 | 묶음의 해시가 맞고 파일 46개 | 두 판 모두 묶음 해시 맞음, 파일 46개. `08ba94d30276`은 46개의 해시를 PC에서 푼 것과 견줘 모두 같음 | 통과 |  |
| D4 | `08ba94d30276`의 단위 시험 | 공통 모듈 59개, 표시기 250개에서 실패 0 | 공통 모듈 59개 통과(11.6초), 표시기 250개 실패 0(건너뜀 2, 67.9초) | 통과 | 건너뛴 둘은 git 저장소가 있어야 하는 묶음 시험(B3)과 Nano용 pyqtgraph 0.10.0 `.deb`가 있어야 하는 묶음 시험(B8). 두 시험을 동시에 돌렸다. 설치 전에 한 번 돌린 것(건너뜀 39)은 치지 않는다 |
| D5 | 4로 `fa41c4aa2a31` → `08ba94d30276` | `current`와 `previous`가 맞음 | `current` 08ba94d30276, `previous` fa41c4aa2a31, "파일이 옮긴 그대로임" | 통과 | 그 뒤 4절의 명령에 바꾸지 않았을 때의 알림(`else`)을 더했다. 더한 명령으로 Orin에서 이미 쓰는 판과 없는 판을 줘 보니 둘 다 알리고 판은 그대로였다(03:16, `d5-noop.txt`) |
| D6 | 5로 PC의 SG 신호를 60초씩 두 번(1 MS/s, 중심 2437 MHz, 창 켬). 준비 실행(10초) 한 번은 뺌 | 빠진 샘플 0, 순서 오류 0, 형식 오류 0, 접속 1회. 톤 +100 kHz ± FFT 한 칸(244 Hz) | 두 번 모두 0 / 0 / 0 / 1회. 받은 샘플 59,674,624와 59,764,736. 톤 +100,097.7 Hz, −10.0 dBFS. 초당 그림(1초 구간 57개씩) 중앙값 20.0, 5번째 백분위수 19.99와 19.98, 95번째 20.01. 표시기의 최대 메모리 155.4와 155.7 MB | 통과 | SG가 보냈다고 센 수(59,867,136과 59,924,480)가 조금 더 많다. 받은 구간에는 빠진 곳이 없어, 정지할 때 보내던 것으로 보이나 가르지 않았다. 실행이 두 번이라 백분위수는 한 실행 안의 값에만 썼다. 5절과 다르게 한 것: SG는 원격 명령 포트를 열지 않고(`ScpiPort=0`) 스크립트로 띄웠고, 표시기에는 `--duration`과 `--screenshot`을 더했다. `SgApp()`을 인수 없이 띄운 실행은 하지 않았다 |
| D7 | 되돌리기 → 20초 받기 → 다시 새 판 | 되돌린 판이 실행되고 받음. 링크가 처음 상태로 돌아옴 | `fa41c4aa2a31`로 바뀌어 20초 받음(빠진 샘플 0, 접속 1회, 톤 같음). 다시 바꾼 뒤 `current` 08ba94d30276, `previous` fa41c4aa2a31 | 통과 |  |
| D8 | 끝난 뒤 파일 확인, 남은 프로세스 | "파일이 옮긴 그대로임", 표시기 프로세스 0 | 파일 그대로, 표시기 프로세스 0. PC의 SG도 닫힘(MATLAB 종료 코드 0) | 통과 | 처음 센 값 1은 세는 명령 자신이 잡힌 것이라 다시 셌다 |

화면: `DISPLAY=:1`(VNC)로 띄웠고, 표시기가 스스로 저장한 창 그림에 톤이 2437.1 MHz, "수신 중 · TCP · 손실 0 · 그리기 20.0회/s"로 보인다(`rx/new-2.png`). 사용자가 화면을 직접 본 것은 아니다.

해 보지 않은 것: 패키지 지우기("되돌리기"의 명령), PC의 SG를 전의 커밋으로 되돌리기, 전원을 껐다 켠 뒤의 실행, 유선 랜, 실제 SDR 보드. 긴 시간의 처리율과 끊김은 4.2에서 잰다.

## PC에서 미리 해 본 것

아래는 절차의 명령이 맞는지 본 것이고 **젯슨의 결과가 아니다.**

- 실행 위치: 작업용 PC(Windows 11, Git Bash, Python 3.12.10, numpy 2.5.2, PyQt5 5.15.13, pyqtgraph 0.14.0, MATLAB R2026b)와 그 안의 WSL(Ubuntu 18.04, Python 3.6.9). WSL이 젯슨 자리를 대신했고 `ssh`와 `scp`는 폴더 복사로 바꿨다. 2026-12-31 17:58–18:06.
- 소스: `fa41c4aa2a31`과 `08ba94d30276`. 입력은 합성.
- 스크립트와 로그: `output/deploy/pc-check/`(커밋하지 않음). 이 문서의 `[PC]`, `[젯슨]`, `[젯슨, 되돌리기]` 블록을 꺼내 돌렸다. 바꾼 것은 1의 `HEAD`를 시험할 커밋으로 준 것과 위의 `ssh`·`scp` 대역뿐이다. 4의 알림을 더한 뒤 2027-01-01 03:16에 다시 돌렸고 로그는 그때의 것이다.

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| 묶기 | 두 커밋을 1의 명령으로 | 커밋된 내용과 같음 | 두 판 모두 파일 46개, `git archive`로 푼 파일이 커밋된 내용과 바이트까지 같음 | 통과 | 바이트 비교는 묶음 파일이 아니라 같은 세 폴더를 `git archive`로 바로 푼 것으로 했다 |
| 풀기, 바꾸기, 되돌리기 | WSL에서 3(단위 시험 빼고), 4, 되돌리기 두 번 | 링크와 `previous`가 맞바뀌고 파일이 그대로 | `fa41c4aa2a31` → `08ba94d30276` → 되돌림 → 다시 새 판. 확인마다 "파일이 옮긴 그대로임" | 통과 | |
| 잘못 쓴 경우 | 같은 판을 다시 바꿈, 있는 판을 다시 풂, 없는 판, 고친 파일, 깨진 묶음 | 쓰던 판이 바뀌지 않고 알림이 나옴 | 다섯 경우 모두 예상대로 | 통과 | 첫 초안은 앞의 두 경우에 `previous`와 해시 목록을 덮어쓰게 돼 있어 명령을 고쳤다. 같은 판과 없는 판의 알림은 기록 검토 뒤에 더했다 |
| 단위 시험 | `08ba94d30276` 묶음을 푼 폴더, PC | 실패 0 | 표시기 250개 실패 0(건너뜀 2), 공통 모듈 59개 통과 | 통과 | 건너뛴 둘의 이유는 이번에 출력하지 않아 적지 않는다 |
| SG → 표시기 | MATLAB `SgApp`(127.0.0.1) → 푼 폴더의 표시기(`--no-gui`), CW 2437.1 MHz −10 dBFS, 중심 2437 MHz, 1 MS/s, 20초 한 번 | 빠진 샘플 0, 톤 +100 kHz | 빠진 샘플 0, 순서 오류 0, 형식 오류 0, 접속 1회, 톤 +100,097.7 Hz, −10.0 dBFS | 통과 | 앞의 준비 실행(5초)은 뺐다. 새 MATLAB의 첫 접속이라 전송 시작까지 약 3초 걸렸고 빠진 샘플은 0이었다 |

여기서 해 보지 않은 것: `ssh`·`scp`로 실제로 옮기기, aarch64와 Python 3.10에서의 실행, 표시기 창, `apt-get` 명령, USB 네트워크. WSL에는 numpy가 없어 표시기를 돌리지 못했다.
