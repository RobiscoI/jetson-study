# 환경

직접 확인한 내용과 확인한 날짜, 방법을 적습니다. 확인하지 않은 것은 "미확인"으로 둡니다.
주소와 계정 이름은 장비마다 다르므로 `<젯슨 계정>`, `<젯슨 주소>`처럼 적고, 실제 값은 각자의 SSH 설정에 둡니다.

## PC

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 운영체제 | Windows 11 | 2026-12-03 |
| MATLAB | R2026b (26.2). Communications, DSP System, Signal Processing, Instrument Control Toolbox 설치. MATLAB Compiler 없음 | 2026-12-03, `ver` |
| Python | 3.12.10, numpy 2.5.2 | 2026-12-04, `python --version` |
| WSL | Ubuntu 18.04 배포판에 Python 3.6.9 (젯슨과 같은 문법 확인용) | 2026-12-04, `wsl -d Ubuntu-18.04 -- python3 --version` |

## 젯슨

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 모델 | Jetson Nano 2GB Developer Kit | 2026-12-03, `/proc/device-tree/model` |
| 시스템 | L4T R32.7.1, Ubuntu 18.04.6, 커널 4.9.253-tegra, aarch64 | 2026-12-03, `/etc/nv_tegra_release`, `uname` |
| 자원 | 메모리 1.9GB(CPU와 GPU가 함께 씀), CPU 4코어 | 2026-12-03, `free`, `nproc` |
| Python | 3.6.9, numpy 1.13.3, scipy 0.19.1, matplotlib 2.1.1, PyQt5 5.10.1(QtOpenGL 없음) | 2026-12-03, SSH로 `import` 시험 |
| 없는 것 | `pip3`, pyzmq, `/usr/bin/time`, `python3-pyqt4`, `python3-pyside`, 인터넷 연결, 블루투스 | 2026-12-03, 2026-12-04 |
| pyqtgraph | 시스템에는 없음. 0.10.0을 `~/jetson-study/vendor/python3-pyqtgraph/`에 풀어 둠(설치 아님). PyQt5 5.10.1에서 동작 확인. 이 방법으로 쓰기로 정함(ADR-06의 개정) | 2026-12-04 |
| 수신 처리량 | 젯슨 안(127.0.0.1)에서 Python 수신 스레드가 초당 176 MB를 받음. USB 연결을 거친 값이 아님 | 2026-12-04, `stream-skeleton`의 `measurements.md` |
| 설치된 도구 | `iperf3`, `iperf`, `nc` | 2026-12-03 |
| 화면 | HDMI 데스크톱 세션(`:0`)에 로그인돼 있음. 5분 뒤 화면이 꺼지는 설정 | 2026-12-03, `who`, `gsettings` |
| CUDA, 컴파일러 | 미확인 (학습 노트에는 CUDA 10.2, g++ 7.5로 적혀 있음) | - |

## 연결

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 방식 | USB 네트워크(젯슨의 USB 장치 모드) | 2026-12-03 |
| 주소 | PC 192.168.55.100(고정으로 설정), 젯슨 192.168.55.1 | 2026-12-03, `Get-NetIPAddress`, SSH |
| SSH | 키 로그인. 비밀번호 없이 접속됨 | 2026-12-03 |
| 시각 | 젯슨이 PC의 시간 서버(NTP)에 맞춤. 다시 켠 직후에는 PC보다 약 2시간 늦었고, 켠 지 약 7–14분 사이에 맞춰졌다(한 번 관찰). 다시 켠 직후의 젯슨 기록 시각은 믿지 않는다 | 2026-12-03, 2026-12-04 |
| 다시 켠 뒤 | PC에 USB 네트워크(192.168.55.1)가 보이기까지 몇 분 걸렸다(정확한 시간은 재지 않음) | 2026-12-04 |
| USB를 다시 연결한 뒤의 시각 | 젯슨이 켜진 채 USB 연결이 끊겼다가 다시 연결됐을 때, 켠 지 54분이 지나도 시각이 맞춰지지 않았다. 젯슨은 PC보다 약 8시간 50분 늦었고(22:29 PC 기준), `systemd-timesyncd`는 "Idle" 상태였다. 같은 때 젯슨에서 PC 시간 서버(192.168.55.100:123)에 직접 물으면 응답이 왔다. 사용자가 `sudo systemctl restart systemd-timesyncd`를 실행하자 1분 안에 동기화됐다(22:33). 한 번 관찰. USB를 다시 연결했으면 측정 전에 `/jetson-preflight`로 시각을 확인하고, 맞지 않으면 이 명령을 사용자가 실행한다 | 2026-12-04, `timedatectl`, `systemctl status systemd-timesyncd`, 젯슨에서 Python으로 NTP 질의 |
| 처리량 | PC → 젯슨 TCP로 초당 32.6 MB(30초 평균. 1초 구간 29.8–33.2 MB, n = 30). PC의 Python 모의 보드가 보내고 젯슨의 Python 수신 스레드가 받은 값이며, 어느 쪽이 한계인지는 가리지 않았다 | 2026-12-04, `stream-skeleton`의 `measurements.md` M1 |
| PC로 들어오는 접속 | 방화벽 규칙 "SDRP 5000 (Jetson USB)"가 있다(사용자가 추가). 젯슨(192.168.55.1)에서 오는 TCP 5000만 허용한다. 규칙이 없을 때는 젯슨의 접속이 응답 없이 4초 뒤 시간 초과됐다 | 2026-12-04 |
| 유선 랜 | 쓰지 않음. 젯슨에 기가비트 포트가 하나 있다 | - |

## 제약

- 젯슨에서 `sudo`는 비밀번호가 필요하다. 사용자가 `ssh -t <젯슨 계정>@<젯슨 주소>`로 접속해 직접 실행한다.
- 젯슨에 인터넷이 없어서 `apt install`, `git clone`을 쓸 수 없다. 파일은 PC에서 `scp`로 옮긴다.
- PC가 접속을 받는 프로그램(예: 포트 5000)을 젯슨에서 쓰려면 Windows 방화벽에 들어오는 연결 규칙이 필요하다. 관리자 권한이 필요해 사용자가 직접 추가한다.
- PowerShell에서 여러 줄 명령을 `ssh`에 넘기면 따옴표가 깨지고, 파이프로 보낸 파일 앞에 BOM이 붙는다. 스크립트 파일을 `scp`로 옮기거나 Git Bash의 heredoc을 쓴다.
- VS Code Remote-SSH는 Ubuntu 18.04를 지원하지 않는다. PC에서 고치고 옮긴다.
- 젯슨에서 한글을 출력하는 Python 스크립트는 `PYTHONIOENCODING=utf-8`이 없으면 `UnicodeEncodeError`가 날 수 있다(학습 노트 기준, 미확인). 이 저장소의 실행 절차는 항상 이 변수를 넣는다.
- Ubuntu 18.04의 `python3-pyqtgraph`는 `python3-pyqt4 | python3-pyside`를 요구해 PyQt5만 있는 젯슨에는 `dpkg -i`로 설치되지 않는다(2026-12-04, 패키지 목록으로 확인).
- PC(Git Bash)의 `sha256sum`은 파일 이름 앞에 `*`를 붙이고 정렬 순서도 젯슨과 달라, 해시 목록을 그대로 `diff`하면 내용이 같아도 다르다고 나온다. 형식을 맞춘 뒤 비교한다(`/jetson-run`).
- Git Bash에서 `( … ) &`로 띄운 프로그램은 `kill`로 꺼지지 않을 수 있다(셸만 꺼지고 Python은 남음, 2026-12-04). 프로세스를 끄는 시험은 Python의 `subprocess`로 한다.
