# 환경

직접 확인한 내용과 확인한 날짜, 방법을 적습니다. 확인하지 않은 것은 "미확인"으로 둡니다.
주소와 계정 이름은 장비마다 다르므로 `<젯슨 계정>`, `<젯슨 주소>`처럼 적고, 실제 값은 각자의 SSH 설정에 둡니다.

## PC 구성

PC는 세 대입니다. NVIDIA GPU(CUDA)는 RTX 노트북에만 있고, Vivado·Vitis 2022.2는 RTX 노트북에는 없고 다른 두 PC에 있습니다.

| PC | NVIDIA GPU | Vivado·Vitis | 확인 |
| --- | --- | --- | --- |
| RTX 노트북(MSI Thin GF63 12VE) | 있음(RTX 4050 Laptop) | 없음 | 2026-12-06, 이 PC에서 직접 확인(아래 "RTX 노트북") |
| 작업용 PC(RMS_Digital) | 없음(내장 Radeon 780M) | 2022.2 있음 | 2026-12-06, 사용자. 설치 폴더는 보지 않음 |
| 세 번째 PC | 없음 | 2022.2 있음 | 2026-12-06, 사용자. 나머지 사양은 미확인(2026-12-07에 받을 예정) |

## RTX 노트북

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 모델 | MSI Thin GF63 12VE | 2026-12-06, `Get-CimInstance Win32_ComputerSystem` |
| 운영체제 | Windows 11 Pro (빌드 26300) | 2026-12-06, `Get-CimInstance Win32_OperatingSystem` |
| CPU, 메모리 | Intel Core i7-12650H, 16 GB | 2026-12-06, `Get-CimInstance` |
| GPU | NVIDIA GeForce RTX 4050 Laptop GPU 6 GB(드라이버 621.47), Intel UHD Graphics | 2026-12-06, `nvidia-smi`, `Win32_VideoController` |
| MATLAB | R2026b Update 3 (26.2.0.3476561), R2025b도 설치됨. 설치 폴더의 `toolbox`에 nnet(Deep Learning), gpucoder, parallel, hdlcoder, soc, wavelet, textanalytics 등이 있음. `ver`는 실행하지 않음 | 2026-12-06, `VersionInfo.xml`, `toolbox` 폴더 목록 |
| Vivado·Vitis | 없음(`C:\Xilinx`, `C:\AMD` 없음) | 2026-12-06, `Test-Path` |
| Python | 3.14.4 | 2026-12-06, `python --version` |
| WSL | Ubuntu 18.04 배포판에 Python 3.6.9, docker-desktop | 2026-12-06, `wsl -l`, `wsl -d Ubuntu-18.04 -- python3 --version` |
| 젯슨 연결 | 192.168.55.100 주소와 방화벽 규칙("SDRP 5000 (Jetson USB)", NTP)이 없음. 젯슨을 이 PC에 연결하려면 아래 "연결"의 설정을 다시 해야 한다 | 2026-12-06, `Get-NetIPAddress`, `Get-NetFirewallRule` |

## 작업용 PC(RMS_Digital)

아래 값은 2026-12-04에 확인한 것입니다. 당시 기록에는 "PC"로만 적었고, 2026-12-06에 사용자가 작업용 PC(RMS_Digital)의 값이라고 확인했습니다. 2026-12-05에 이 PC에 MATLAB 툴박스와 지원 패키지를 더 설치했으므로(Deep Learning, Embedded Coder, ADALM-Pluto·NVIDIA Jetson 지원 패키지 등), 아래 툴박스 두 줄은 12-04 기준입니다.

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 하드웨어 | Ryzen 7 8845HS, 메모리 28 GB, 내장 Radeon 780M(NVIDIA GPU 없음) | 2026-12-04 |
| Vivado·Vitis | 2022.2 | 2026-12-06, 사용자 |
| 운영체제 | Windows 11 Pro (빌드 26200) | 2026-12-04, `ver` |
| MATLAB | R2026b Update 1 (26.2.0.3433840). 라이선스로는 모든 툴박스를 쓸 수 있다(사용자). 다른 것을 설치하면 `ver`로 확인하고 이 줄을 고친다 | 2026-12-04, `ver`(사용자가 실행) |
| MATLAB 툴박스 | Simulink. 통신·신호: Communications, DSP System, Signal Processing, 5G, LTE, Satellite Communications, Phased Array System, Radar, Wireless Testbench. RF: RF Toolbox, RF Blockset, RF PCB, Antenna. 코드 생성: MATLAB Coder, GPU Coder, Fixed-Point Designer. FPGA: HDL Coder, HDL Verifier, DSP HDL, Wireless HDL, SoC Blockset. 그 밖: Parallel Computing, Optimization, Statistics and Machine Learning, Instrument Control, MATLAB Copilot, Simulink Copilot | 2026-12-04, `ver`(사용자가 실행) |
| MATLAB에 없는 것 | MATLAB Compiler, Deep Learning Toolbox, Embedded Coder. 하드웨어 지원 패키지(ADALM-Pluto, NVIDIA Jetson 등)도 `ver` 목록에 없다 | 2026-12-04, `ver`(사용자가 실행) |
| Python | 3.12.10, numpy 2.5.2 | 2026-12-04, `python --version` |
| WSL | Ubuntu 18.04 배포판에 Python 3.6.9 (젯슨과 같은 문법 확인용) | 2026-12-04, `wsl -d Ubuntu-18.04 -- python3 --version` |

## 젯슨

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 모델 | Jetson Nano 2GB Developer Kit | 2026-12-03, `/proc/device-tree/model` |
| 시스템 | L4T R32.7.1, Ubuntu 18.04.6, 커널 4.9.253-tegra, aarch64 | 2026-12-03, `/etc/nv_tegra_release`, `uname` |
| 자원 | 메모리 1.9GB(CPU와 GPU가 함께 씀), CPU 4코어 | 2026-12-03, `free`, `nproc` |
| Python | 3.6.9, numpy 1.13.3, scipy 0.19.1, matplotlib 2.1.1, PyQt5 5.10.1(QtOpenGL 없음) | 2026-12-03, SSH로 `import` 시험 |
| 없는 것 | `pip3`, pyzmq, `/usr/bin/time`, `python3-pyqt4`, `python3-pyside`, 블루투스. 인터넷은 평소에는 없음(아래 "연결"의 유선 랜) | 2026-12-03, 2026-12-04 |
| pyqtgraph | 시스템에는 없음. 0.10.0을 `~/jetson-study/vendor/python3-pyqtgraph/`에 풀어 둠(설치 아님). PyQt5 5.10.1에서 동작 확인. 이 방법으로 쓰기로 정함(ADR-06의 개정) | 2026-12-04 |
| 수신 처리량 | 젯슨 안(127.0.0.1)에서 Python 수신 스레드가 초당 176 MB를 받음. USB 연결을 거친 값이 아님 | 2026-12-04, `stream-skeleton`의 `measurements.md` |
| 설치된 도구 | `iperf3`, `iperf`, `nc` | 2026-12-03 |
| 화면 | HDMI 데스크톱 세션(`:0`)에 로그인돼 있음. 5분 뒤 화면이 꺼지는 설정 | 2026-12-03, `who`, `gsettings` |
| CUDA, 컴파일러 | CUDA 10.2(`nvcc`), g++ 7.5.0, cmake 3.10.2, cuFFT(`libcufft-10-2` 10.1.2.300, 개발 파일 포함), cuDNN 8.2.1, TensorRT 8.2.1(Python 바인딩 `python3-libnvinfer` 포함). Python의 pycuda, CuPy, PyTorch, onnx, onnxruntime은 없음 | 2026-12-04, `nvcc --version`, `dpkg-query`, Python `import` |

## 연결

아래 값은 2026-12-03–04에 작업용 PC(RMS_Digital)와 젯슨을 연결해 확인한 것입니다. RTX 노트북에는 아직 이 설정이 없습니다(위 "RTX 노트북"의 "젯슨 연결").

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
| 유선 랜 | 평소에는 쓰지 않는다. 인터넷이 필요할 때 사용자가 젯슨의 유선 포트를 공용망에 연결하면 DHCP로 공인 IP를 받아 인터넷이 된다(2026-12-04 관찰: ping·DNS 됨, 링크 100 Mb/s, PC와 다른 망이라 PC ↔ 젯슨 통신은 그대로 USB). 연결해 둔 동안에는 SSH(22)가 모든 주소에서 열려 있고, 비밀번호 로그인이 기본값(허용)이다. 공인 IP 주소는 기록하지 않는다 | 2026-12-04, `ip addr`, `ethtool eth0`, `/etc/ssh/sshd_config` |

## 제약

- 젯슨에서 `sudo`는 비밀번호가 필요하다. 사용자가 `ssh -t <젯슨 계정>@<젯슨 주소>`로 접속해 직접 실행한다.
- 젯슨에는 평소 인터넷이 없다고 보고, 파일은 PC에서 `scp`로 옮긴다. 인터넷이 필요하면(예: 승인된 패키지를 `apt`로 받기) AI 도우미가 사용자에게 유선 랜 연결을 요청하고, 사용자가 연결한다. 연결돼 있다고 가정하지 않는다.
- 인터넷이 연결돼 있어도 `apt upgrade`, `apt full-upgrade`, 시스템 `pip install`은 하지 않고, 패키지 추가는 설계 결정으로 승인받는다(`AGENTS.md`). PC ↔ 젯슨 데이터 전송과 측정은 USB 경로로 한다.
- PC가 접속을 받는 프로그램(예: 포트 5000)을 젯슨에서 쓰려면 Windows 방화벽에 들어오는 연결 규칙이 필요하다. 관리자 권한이 필요해 사용자가 직접 추가한다.
- PowerShell에서 여러 줄 명령을 `ssh`에 넘기면 따옴표가 깨지고, 파이프로 보낸 파일 앞에 BOM이 붙는다. 스크립트 파일을 `scp`로 옮기거나 Git Bash의 heredoc을 쓴다.
- VS Code Remote-SSH는 Ubuntu 18.04를 지원하지 않는다. PC에서 고치고 옮긴다.
- 젯슨에서 한글을 출력하는 Python 스크립트는 `PYTHONIOENCODING=utf-8`이 없으면 `UnicodeEncodeError`가 날 수 있다(학습 노트 기준, 미확인). 이 저장소의 실행 절차는 항상 이 변수를 넣는다.
- Ubuntu 18.04의 `python3-pyqtgraph`는 `python3-pyqt4 | python3-pyside`를 요구해 PyQt5만 있는 젯슨에는 `dpkg -i`로 설치되지 않는다(2026-12-04, 패키지 목록으로 확인).
- PC(Git Bash)의 `sha256sum`은 파일 이름 앞에 `*`를 붙이고 정렬 순서도 젯슨과 달라, 해시 목록을 그대로 `diff`하면 내용이 같아도 다르다고 나온다. 형식을 맞춘 뒤 비교한다(`/jetson-run`).
- Git Bash에서 `( … ) &`로 띄운 프로그램은 `kill`로 꺼지지 않을 수 있다(셸만 꺼지고 Python은 남음, 2026-12-04). 프로세스를 끄는 시험은 Python의 `subprocess`로 한다.
