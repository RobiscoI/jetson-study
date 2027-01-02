# 환경

직접 확인한 내용과 확인한 날짜, 방법을 적습니다. 확인하지 않은 것은 "미확인"으로 둡니다.
주소와 계정 이름은 장비마다 다르므로 `<젯슨 계정>`, `<젯슨 주소>`처럼 적고, 실제 값은 각자의 SSH 설정에 둡니다.

## PC 구성

PC는 세 대입니다. NVIDIA GPU(CUDA)는 RTX 노트북에만 있고, Vivado·Vitis 2022.2는 RTX 노트북에는 없고 다른 두 PC에 있습니다.

| PC | NVIDIA GPU | Vivado·Vitis | 확인 |
| --- | --- | --- | --- |
| RTX 노트북(MSI Thin GF63 12VE) | 있음(RTX 4050 Laptop) | 없음 | 2026-12-06, 이 PC에서 직접 확인(아래 "RTX 노트북") |
| 작업용 PC | 없음(내장 Radeon 780M) | 2022.2 있음 | 2026-12-06, 사용자. 설치 폴더는 보지 않음 |
| 세 번째 PC | 없음 | 2022.2 있음 | 2026-12-06, 사용자. 나머지 사양은 미확인(2026-12-07에 받을 예정) |

## RTX 노트북

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 모델 | MSI Thin GF63 12VE | 2026-12-06, `Get-CimInstance Win32_ComputerSystem` |
| 운영체제 | Windows 11 Pro (빌드 26300) | 2026-12-06, `Get-CimInstance Win32_OperatingSystem` |
| CPU, 메모리 | Intel Core i7-12650H, 16 GB | 2026-12-06, `Get-CimInstance` |
| GPU | NVIDIA GeForce RTX 4050 Laptop GPU 6 GB(드라이버 621.47), Intel UHD Graphics | 2026-12-06, `nvidia-smi`, `Win32_VideoController` |
| MATLAB | R2026b Update 3 (26.2.0.3476561), R2025b도 설치됨 | 2026-12-06, `ver`(사용자가 실행) |
| MATLAB 툴박스 (50개) | 작업용 PC의 39개 중 Radar, Sensor Fusion and Tracking을 뺀 37개. 작업용 PC에 없는 것(2026-12-06 기준. MATLAB Compiler는 12-07에 작업용 PC에도 있음): MATLAB Compiler, Simulink Compiler, Stateflow, Symbolic Math, Robust Control, Model-Based Calibration, Wireless Network, Simulink Check, Coverage, Design Optimization, Design Verifier, Desktop Real-Time, Fault Analyzer, Real-Time | 2026-12-06, `ver`(사용자가 실행) |
| MATLAB 지원 패키지 | 없음(`C:\ProgramData\MATLAB\SupportPackages\R2026b` 폴더 없음) | 2026-12-06, `Test-Path` |
| C/C++ 컴파일러, CUDA Toolkit | Visual Studio Community 2022 있음. CUDA Toolkit은 없음(`CUDA_PATH` 없음) | 2026-12-06, `vswhere`, 환경 변수 |
| Vivado·Vitis | 없음(`C:\Xilinx`, `C:\AMD` 없음) | 2026-12-06, `Test-Path` |
| Python | 3.14.4, numpy 2.5.5(2026-12-07 23:05에 `python -m pip install --user numpy`로 설치. 작업 261205-board-rx `viewer-fault` 질문 Q1 A). PyQt5·pyqtgraph 없음. 설치 전(2026-12-06)에는 numpy 없음 | 2026-12-07, `python --version`, `import numpy` |
| WSL | Ubuntu 18.04 배포판에 Python 3.6.9, docker-desktop | 2026-12-06, `wsl -l`, `wsl -d Ubuntu-18.04 -- python3 --version` |
| 젯슨 연결 | USB 네트워크로 SSH 키 로그인이 된다(별칭은 이 PC의 SSH 설정에). RNDIS 어댑터를 192.168.55.100/24로 고정했다(사용자가 관리자 PowerShell에서 실행). 고정 전에는 젯슨의 DHCP가 이 주소를 기한 약 13초로 주었고, 다시 받는 사이에 주소가 169.254.x로 바뀌어 SSH 포트 접속이 30번 중 21번만 됐다. 고정 뒤 30번 중 30번. 연결 직후 젯슨 시각은 PC보다 약 13시간 15분 늦었다(켠 지 59분). 시간 서버를 켜고(아래 "다른 PC에서 작업할 때"의 "젯슨 시각") 사용자가 젯슨에서 `systemd-timesyncd`를 다시 시작하자 22:00:20에 192.168.55.100에 동기화됐다. 그때 이 PC의 w32time은 원본을 "Local CMOS Clock"(LOCL)으로 보고했다. 방화벽 규칙 "SDRP 5000 (Jetson USB)"(들어오는 TCP 5000, 원격 주소 192.168.55.1만 허용, 모든 프로필)을 사용자가 추가했다. 이 PC의 USB 네트워크는 공용(Public) 프로필이다. 확인: PC의 Python이 192.168.55.100:5000에서 기다리고 젯슨의 Python이 접속해 PC가 보낸 줄을 받았다(방화벽 확인 창은 뜨지 않음). MATLAB·`sg.exe`로는 아직 시험하지 않았다 | 2026-12-06 `Get-NetFirewallRule`, 2026-12-07 `Get-NetIPAddress`, `ipconfig /all`, `ssh`, `timedatectl`, `w32tm /query /status`, `Get-NetConnectionProfile` |

## 작업용 PC

아래 값은 2026-12-04–05에 확인한 것입니다. 당시 기록에는 "PC"로만 적었고, 2026-12-06에 사용자가 작업용 PC의 값이라고 확인했습니다. MATLAB 줄들은 2026-12-05에 툴박스와 지원 패키지를 더 설치한 뒤의 값입니다.

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 하드웨어 | Ryzen 7 8845HS, 메모리 28 GB, 내장 Radeon 780M(NVIDIA GPU 없음) | 2026-12-04 |
| Vivado·Vitis | 2022.2 | 2026-12-06, 사용자 |
| 운영체제 | Windows 11 Pro (빌드 26300. 2026-12-04에는 26200) | 2026-12-07, `ver` |
| MATLAB | R2026b Update 1 (26.2.0.3433840). 라이선스로는 모든 툴박스를 쓸 수 있다(사용자). 다른 것을 설치하면 `ver`로 확인하고 이 줄을 고친다 | 2026-12-05, `version` |
| MATLAB 툴박스 (39개) | Simulink. 통신·신호: Communications, DSP System, Signal Processing, Wavelet, 5G, LTE, WLAN, Satellite Communications, Phased Array System, Radar, Sensor Fusion and Tracking, Wireless Testbench. RF: RF Toolbox, RF Blockset, RF PCB, Antenna, Mapping. 코드 생성: MATLAB Coder, Simulink Coder, Embedded Coder, GPU Coder, Fixed-Point Designer. FPGA: HDL Coder, HDL Verifier, DSP HDL, Wireless HDL, SoC Blockset, Deep Learning HDL. 학습·분석: Deep Learning, Statistics and Machine Learning, Text Analytics, Control System, Optimization, Parallel Computing. 그 밖: Instrument Control, MATLAB Copilot, Simulink Copilot | 2026-12-05, `ver` |
| MATLAB 지원 패키지 (9개) | ADALM-Pluto(Communications Toolbox용) 26.2.3, NVIDIA Jetson and NVIDIA DRIVE(MATLAB Coder용), GPU Coder Interface for Deep Learning, MATLAB Coder Interface for Deep Learning, Deep Learning Toolbox Converter for ONNX, Converter for PyTorch, SoC Blockset의 AMD FPGA and SoC 26.2.4, Text Analytics 모델 BERT-Base, all-MiniLM-L6-v2 26.2.3. 위치는 `C:\ProgramData\MATLAB\SupportPackages\R2026b`. Pluto·Jetson의 Hardware Setup(보드 펌웨어, 젯슨 쪽 설치)은 실행하지 않았다 | 2026-12-05, `matlabshared.supportpkg.getInstalled` |
| MATLAB Compiler | 26.2가 설치돼 있다(2026-12-05의 확인 때는 없었다). SG 실행 파일을 만드는 데 쓴다(`sw/host/matlab-sg/build_sg_exe.m`). 오래 켜 둔 MATLAB 창에서 빌드하면 필요한 런타임 구성이 빠진 실행 파일이 만들어진 적이 있어 `matlab -batch`로 빌드한다(작업 261205-board-rx `sg-exe`의 기록) | 2026-12-07, `ver`, 빌드 |
| MATLAB에 없는 것 | ADI Transceiver Toolbox v25.2.1(R2025b용 `.mltbx`)은 R2026b의 설치에서 실패했다("Package installation failed", 패키지 안의 `.git`을 찾지 못함) | 2026-12-05, `matlab.addons.install` |
| MATLAB 설치 방법 | 툴박스와 지원 패키지는 `mpm install`로 넣을 수 있고 관리자 권한 없이 파일은 설치된다. 다만 마지막 단계(`registerWithOS.exe`)가 관리자 권한을 요구해 실패하고 MATLAB 경로가 갱신되지 않는다. 그때는 MATLAB에서 `restoredefaultpath`에 지원 패키지 루트의 `toolbox/local/path/*.phl`에 적힌 폴더를 더한 뒤 `savepath`로 저장한다(2026-12-05에 이렇게 함). 관리자 PowerShell에서 `mpm`을 실행하면 이 문제가 없을 것으로 보이나 시험하지 않았다 | 2026-12-05, `mpm` 설치 기록 |
| MATLAB MCP 서버 | v0.16.2 (MathWorks, GitHub `matlab/matlab-mcp-server`). Claude Code에 서버 이름 `matlab`으로 등록했다. 로컬 설정이라 이 프로젝트에서 이 사용자만 쓴다. 실행 파일은 `%LOCALAPPDATA%\Programs\matlab-mcp-server-v0.16.2\`. 옵션은 `--matlab-root`(R2026b), `--matlab-session-mode=new`(다른 세션의 MATLAB에 붙지 않고 새로 띄움), `--disable-telemetry=true`. MATLAB은 첫 도구 호출 때 뜬다. 다른 세션이 MATLAB으로 측정 중이면 쓰기 전에 그 세션에 알린다. 등록 명령은 사용자가 실행했다(AI 도우미가 Claude Code 설정을 바꾸는 것은 권한 검사에서 막혔다). 지우려면 `claude mcp remove matlab -s local` | 2026-12-05, `claude mcp get matlab`(Connected) |
| Python | 3.12.10, numpy 2.5.2 | 2026-12-04, `python --version` |
| PyQt5, pyqtgraph | PyQt5 5.15.13(Qt 5.15.2, PyQt5-sip 12.20.2), pyqtgraph 0.14.0, colorama 0.4.6(pyqtgraph가 함께 설치). `python -m pip install --user PyQt5 pyqtgraph`로 설치했다(작업 261230-orin-cuda-fft `pc-ui`. PC 화면 `sw/host/spectrum-ui`에 필요). 이 조합에서 젯슨 표시기의 단위 시험 250개가 건너뜀 없이 통과했다(표시기 코드는 커밋 `a64aea6`의 것. 설치 전에는 37개를 건너뜀). 다만 표시기의 히스토그램이 쓰는 `stepMode=True`를 앞으로 없애겠다는 경고가 나온다 | 2026-12-31, `pip`, `python -m unittest` |
| WSL | Ubuntu 18.04 배포판에 Python 3.6.9 (젯슨과 같은 문법 확인용) | 2026-12-04, `wsl -d Ubuntu-18.04 -- python3 --version` |
| MATLAB `timer` 간격 | `fixedRate`, 주기 5 ms: 데스크톱 MATLAB에서 중앙값 5.25 ms(95번째 6.14 ms), `matlab -batch`에서는 주기 5·10 ms 모두 약 15.8 ms. `pause(0.005)`도 데스크톱 5.05–5.31 ms, `-batch` 15.76–15.84 ms. 같은 MATLAB 안의 두 `timer`는 콜백이 겹치지 않아, 한 콜백이 오래 돌면 다른 `timer`가 그만큼 늦는다. 데스크톱 MATLAB도 창이 보일 때만 촘촘하다: 2026-12-07 `pause(0.005)` 60번(첫 번 제외)의 중앙값이 창 없음 15.98 ms, `uifigure`가 보임 5.10–5.20 ms, 최소화 15.92–16.08 ms, 최소화했다 되살리기만 함 16.10 ms, 되살려 `figure()`로 앞으로 가져옴 5.05 ms. Windows 11은 창이 있는 프로세스가 최소화되거나 완전히 가려지면 기본 정밀도(약 15.6 ms)보다 높은 정밀도를 보장하지 않는다([`timeBeginPeriod` 문서](https://learn.microsoft.com/en-us/windows/win32/api/timeapi/nf-timeapi-timebeginperiod)) | 2026-12-06–07, 작업 `261205-udp-data` `sg-udp` 설계 3.2 P1과 3.4 |
| Windows의 UDP 제외 포트 범위 | 50000–50059(관리자가 정한 것)와 51377–65174 사이의 100개 단위 범위 여러 개. 이 범위의 UDP 포트는 묶지 못한다(10013). 범위는 `netsh int ipv4 show excludedportrange protocol=udp`로 본다(바뀔 수 있음) | 2026-12-07 |
| 루프백 ICMP 알림 | 닫힌 127.0.0.1 UDP 포트로 보내면 보통 보낸 소켓의 다음 `Receive`가 10054로 알려 준다. 다만 Windows가 이 알림(ICMP "대상에 연결할 수 없음")을 보내는 수를 제한한다. 초당 700개를 2초씩 보내면 한 번에 431–569개만 나갔고, 약 1분 동안 합계 3,000개가 나간 뒤에는 1–2분 동안 하나도 나가지 않았다. 제한 값과 다시 차는 시간은 정하지 않았다. 데스크톱 MATLAB에서 `tSgApp` 시험을 돌린 다음에 수십 초 동안 알림이 오지 않고 ICMP 통계(`netstat -s -p icmp`)도 늘지 않았던 것(12-06)도 이 제한으로 본다(확인하지 않음). UDP 송신 시험이 이 알림에 기대면 앞 시험이 알림을 다 쓴 뒤 받지 못할 수 있다 | 2026-12-06–07, `sg-udp` 3.4(측정 E2: PC, Python 3.12, 12-07 02:00–02:05) |

## 젯슨

Jetson Nano 2GB의 값입니다. Orin Nano Super는 아래 "Jetson Orin Nano Super"에 따로 적습니다.

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 모델 | Jetson Nano 2GB Developer Kit | 2026-12-03, `/proc/device-tree/model` |
| 시스템 | L4T R32.7.1, Ubuntu 18.04.6, 커널 4.9.253-tegra, aarch64 | 2026-12-03, `/etc/nv_tegra_release`, `uname` |
| 자원 | 메모리 1.9GB(CPU와 GPU가 함께 씀), CPU 4코어 | 2026-12-03, `free`, `nproc` |
| Python | 3.6.9, numpy 1.13.3, scipy 0.19.1, matplotlib 2.1.1, PyQt5 5.10.1(QtOpenGL 없음) | 2026-12-03, SSH로 `import` 시험 |
| 없는 것 | `pip3`, pyzmq, `/usr/bin/time`, `python3-pyqt4`, `python3-pyside`, 블루투스. 인터넷은 평소에는 없음(아래 "연결"의 유선 랜) | 2026-12-03, 2026-12-04 |
| pyqtgraph | 시스템에는 없음. 0.10.0을 `~/jetson-study/vendor/python3-pyqtgraph/`에 풀어 둠(설치 아님). PyQt5 5.10.1에서 동작 확인. 이 방법으로 쓰기로 정함(ADR-06의 개정) | 2026-12-04 |
| 포트(사양) | USB 3.0 Type-A 1개, USB 2.0 Type-A 2개, USB 2.0 Micro-B 1개(장치 모드. PC와의 USB 네트워크가 이 포트라 USB 2.0, 480 Mb/s가 상한), 전원은 USB-C, 유선 랜은 기가비트. 젯슨에서 읽은 값(2026-12-07 23:25, RTX 노트북과 USB로 이은 상태): 장치 포트(`/sys/class/udc/700d0000.xudc`)의 `current_speed` high-speed(USB 2.0), `maximum_speed` super-speed(컨트롤러가 내세우는 값. 지금 연결은 USB 2.0으로 잡혀 있다). `lsusb -t`의 호스트 쪽은 Bus 02 루트 허브 5000M, Bus 01 루트 허브 480M(그 아래 허브에 HID 장치 하나, 12M). `ethtool eth0`: 1000Mb/s Full, Link detected yes(그때 RTX 노트북의 USB 유선 랜 어댑터도 1 Gbps로 연결돼 있었다. 젯슨 `eth0`에 IPv4 주소는 없음). 잰 값: USB 네트워크로 받기만 했을 때 약 33 MB/s(작업 261205-board-rx `jetson-lan`의 U1), 유선 링크는 공용망에 꽂았을 때 100 Mb/s(2026-12-04, 아래 "연결"의 유선 랜), PC의 USB 유선 랜 어댑터(기가비트)에 꽂았을 때 1000 Mb/s(2026-12-06, 작업 261205-board-rx `inception/reverse-engineering.md`). 상대 장비에 따라 달라지므로 보드와 이었을 때 다시 본다 | 2026-12-07, NVIDIA Jetson Nano 2GB Developer Kit 사용자 안내서와 판매처 사양. 젯슨에서 읽은 값은 2026-12-07 23:25 `cat /sys/class/udc/*/current_speed`, `lsusb -t`, `ethtool eth0`(작업 261205-board-rx `output/run-094/jetson-pre/`) |
| 수신 처리량 | 젯슨 안(127.0.0.1)에서 Python 수신 스레드가 초당 176 MB를 받음. USB 연결을 거친 값이 아님 | 2026-12-04, `stream-skeleton`의 `measurements.md` |
| 설치된 도구 | `iperf3`, `iperf`, `nc` | 2026-12-03 |
| 화면 | HDMI 데스크톱 세션(`:0`)에 로그인돼 있음. 5분 뒤 화면이 꺼지는 설정. 2026-12-23에 젯슨을 다시 켠 뒤의 X 세션은 1920x1080, DPI 162×105, `HDMI-0 connected`다. 2026-12-07 20:56에 시작한 앞 세션은 모니터 정보를 읽지 못한 채 1280x720으로 시작해 DPI가 36이었고 화면 전체의 글씨가 작았다(해상도는 22:42–22:46쯤 사용자가 화면 설정에서 1920으로 바꿨고 DPI는 36 그대로였다). 다시 작아지면 모니터를 켠 채 로그아웃 후 다시 로그인한다(사용자 결정 2026-12-07 23:04) | 2026-12-03, `who`, `gsettings`. 지금 세션의 값은 2026-12-23 00:2x–00:37 작업 261205-udp-data의 창이 `xdpyinfo`, `xrandr`로 읽음. 앞 세션의 DPI는 2026-12-07 22:50 `xdpyinfo`, `/var/log/Xorg.0.log`·`.old`. 해상도 변경은 사용자 답(2026-12-08) |
| 화면 보호기 | `xscreensaver`가 돈다(설정 `timeout 0:30:00`, `mode one`, DPMS 꺼짐. 바꾸지 않음). 켜져 있는 동안 화면 보호기 그림이 CPU를 쓴다: 2.56 MS/s 표시기 실행에서 네 코어 합이 켜짐 233–250 %, 깨운 뒤 183 %였고 표시기의 값(늦음, 초당 그린 횟수)은 거의 같았다(판과 시각이 다른 두 측정이라 엄밀한 비교가 아님). 표시기 실행 중 `top` 한 번: 표시기 78.9 %, Xorg 42.1 %, 화면 합성 프로그램 compton 10.5 %. 측정 전에 `xscreensaver-command -deactivate`로 깨운다(권한 필요 없음. 측정 도구 `measure.sh`가 실행마다 함) | 2026-12-07, 작업 261205-board-rx `jetson-lan` 측정 기록(U2), `xscreensaver-command -time` |
| CUDA, 컴파일러 | CUDA 10.2(`nvcc`), g++ 7.5.0, cmake 3.10.2, cuFFT(`libcufft-10-2` 10.1.2.300, 개발 파일 포함), cuDNN 8.2.1, TensorRT 8.2.1(Python 바인딩 `python3-libnvinfer` 포함). Python의 pycuda, CuPy, PyTorch, onnx, onnxruntime은 없음 | 2026-12-04, `nvcc --version`, `dpkg-query`, Python `import` |

## Jetson Orin Nano Super

위 "젯슨"과 아래 "연결", "제약"은 Jetson Nano 2GB에서 확인한 것입니다. 이 절은 Orin Nano Super 개발 키트에서 2026-12-29–30에 작업용 PC와 USB로 이어 확인한 것입니다. 뒤에 확인한 것은 줄마다 날짜를 적었습니다. Nano 2GB에서 잰 수치를 이 장비의 결과로 쓰지 않습니다.

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 모델 | Jetson Orin Nano Super Developer Kit(보드가 알리는 이름은 "NVIDIA Jetson Orin Nano Engineering Reference Developer Kit Super") | 2026-12-30, `/proc/device-tree/model` |
| 시스템 | JetPack 6.2.1(L4T R36.4.4), Ubuntu 22.04.5, 커널 5.15.148-tegra, aarch64 | 2026-12-30, `/etc/nv_tegra_release`, `/etc/os-release`, `uname` |
| 자원 | 메모리 7,619 MB(CPU와 GPU가 함께 씀), 스왑 3,809 MB, CPU 6코어(Cortex-A78AE), 전원 모드 25W | 2026-12-30, `free -m`, `lscpu`, `nvpmodel -q` |
| 저장 장치 | microSD 128 GB. 루트 116 GB 중 92 GB 남음 | 2026-12-30, `lsblk`, `df -h` |
| Python | 3.10.12, numpy 1.21.5, scipy 1.8.0, matplotlib 3.5.1, OpenCV 4.8.0, TensorRT 10.3.0 | 2026-12-30, SSH로 `import` 시험 |
| CUDA, 컴파일러 | CUDA 12.6(`nvcc` 12.6.68), cuDNN 9.3.0, TensorRT 10.3.0, g++ 11.4.0, cmake 3.22.1 | 2026-12-30, `nvcc --version`(`/usr/local/cuda/bin`에 있고 PATH에는 없음), `dpkg-query` |
| cuFFT와 GPU 빌드 | `libcufft-12-6`, `libcufft-dev-12-6` 11.2.6.59-1(`CUFFT_VERSION 11206`)이 설치돼 있어 새 패키지 없이 cuFFT를 쓴다. CMake로 빌드할 때는 PATH에 `/usr/local/cuda/bin`을 더해야 CUDA 컴파일러를 찾는다. GPU는 이름 "Orin", compute capability 8.7, CPU와 메모리를 함께 쓰고(`integrated = 1`) 고정 호스트 메모리를 바로 읽는다(`canMapHostMemory = 1`). GPU 클럭은 306–918 MHz로 저절로 바뀐다(`/sys/class/devfreq/17000000.gpu`의 `cur_freq`로 `sudo` 없이 읽음. 전원 모드 25W) | 2026-12-30–31, `dpkg -l`, `cudaGetDeviceProperties`, `sw/jetson/spec-gpu/build.sh`, `/sys/class/devfreq` |
| 설치된 도구 | `git`, `curl`, `iperf3`, `nc`, Docker 28.2.2, nvidia-container-toolkit 1.16.2 | 2026-12-30 |
| 화면 패키지 | PyQt5 5.15.6(Qt 5.15.3)과 pyqtgraph 0.12.4. JetPack에는 없어서 Ubuntu 22.04의 패키지 21개를 사용자가 시스템에 설치했다(새로 21, 올림 0, 지움 0). 이 패키지로 표시기(`08ba94d30276`) 시험 250개 중 실패 0(건너뜀 2), 창으로 PC의 SG 신호(합성, USB, 1 MS/s)를 60초씩 두 번 받아 빠진 샘플 0. 아래 "표시기(설치 전 확인)"은 설치하기 전의 기록이다 | 2027-01-01 03:03(설치), 작업 261203-matlab-sg-jetson의 `operation/deployment.md` |
| 없는 것 | `pip`, pyzmq, PyTorch, CuPy, onnxruntime, `iperf`. Nano 2GB에서 쓰는 pyqtgraph 0.10.0은 Python 3.10에서 없어진 `collections.Sequence`를 써서 그대로는 쓸 수 없을 것으로 보인다(소스로 읽음, 실행하지 않음) | 2026-12-30, `import` 시험, `apt-cache policy`, 패키지 소스 |
| 단위 시험 | 소스 `d72a755`를 고치지 않고 임시 폴더에서 돌렸다. 표시기(`sw/jetson/iq-viewer/tests`) 249개 통과(그중 38개 건너뜀. PyQt5와 pyqtgraph가 없어 창 시험은 돌지 않음). 공통 모듈(`sw/shared/sdrp/tests`) 59개 중 58개 통과, 1개(`test_t8_second_client_while_streaming`) 오류(`ConnectionResetError`). 이 시험만 20번 되풀이했을 때는 모두 통과했다. 원인은 2027-01-01에 찾아 시험을 고쳤다: 모의 보드가 둘째 접속을 바로 끊을 때 `connect()` 도중에 끊기는 경우를 시험이 다루지 않았다(작업 261230-orin-port `measurements.md` "발견한 것" 4). 설치된 패키지로 다시 돌린 결과(소스 `c6c150d`에 고친 시험과 `window.py` 머리말을 더한 것)는 표시기 250개 실패 0(건너뜀 2), 공통 모듈 59개 통과 | 2026-12-30 00:28–00:31, 2027-01-01 08:16, 젯슨(Python 3.10.12), 합성 입력 |
| 표시기(설치 전 확인) | 받아 둔 PyQt5 5.15.6과 pyqtgraph 0.12.4(Qt 5.15.3) 패키지를 시스템에 설치하지 않고 사용자 폴더(`~/jetson-study/packages/pyqt5-root/`)에 풀어 환경 변수로 가리켜 돌렸다. 표시기 시험 250개 통과(건너뜀 2), 공통 모듈 시험 59개 통과. VNC 화면(:1)에 표시기가 떴다(같은 Orin 안의 모의 보드, 2437 MHz, 2.56 MS/s, 25초 한 번에 손실 0). 설치한 뒤의 것은 위 "화면 패키지". 이 폴더는 2027-01-01 23:19에 지웠다 | 2026-12-30 01:24–01:41, 젯슨(Orin), 합성 입력, 소스 `6dc0eab`에 `window.py` 수정을 더한 것 |
| USB 네트워크로 받기 | 받기만 할 때 중앙값 34.53 MB/s(1채널로 8.62 MS/s. 10초씩 6번, 첫 번 제외). 표시기는 2.56 MS/s와 5.12 MS/s를 60초씩 3번 받아 빠진 샘플 0. 12.8 MS/s부터는 USB 처리량을 넘으므로 유선이 필요하다. 보낸 쪽은 작업용 PC의 `fw_board.py`(합성), 이때 패키지는 설치 전. 2027-01-01에 시스템에 설치한 패키지로 표시기를 다시 재어, 같은 두 샘플률에서 60초씩 3번 모두 빠진 샘플 0(늦음 중앙값 28.3 ms와 23.1 ms) | 2026-12-30, 2027-01-01, 작업 261230-orin-port의 `measurements.md` |
| 유선 랜으로 받기 | 받기만 할 때 중앙값 117.59 MB/s(1채널로 29.34 MS/s. 10초씩 6번, 첫 번 제외). 창을 켠 표시기는 2.56, 5.12, 12.8 MS/s를 60초씩 3번 받아 빠진 샘플 0이고(12.8 MS/s는 VNC 뷰어가 붙지 않은 채로 잼), 서버에 밀린 양은 최대 2.6 MB로 팀 펌웨어의 링(64 MiB) 안이었다. 25.6 MS/s는 창을 켜면 따라가지 못하고(16 MS/s쯤 받음), 창 없이(`--no-gui`) 받으면 따라간다. 2027-01-02에 적용한 판(`83104d66955f`)으로 2.56과 12.8 MS/s를 다시 재어, VNC 뷰어 하나가 붙은 채로도 60초씩 네 번 모두 빠진 샘플 0이었다(밀린 양 최대 8.5 MB. 화면이 거의 변하지 않는 톤). 보낸 쪽은 작업용 PC의 `fw_board.py`(합성)이고 실제 보드가 아니다 | 2027-01-01, 2027-01-02, 작업 261230-orin-port의 `measurements.md` "W. 유선"과 `operation/validation.md` |
| 펌웨어(QSPI) | 버전은 미확인. 업데이트하지 않고 JetPack 6.2.1 카드로 바로 부팅됐다. NVIDIA 문서는 36.0 이상을 요구한다. 보려면 사용자가 `sudo nvbootctrl dump-slots-info`를 실행한다 | 2026-12-29 |
| 시각 | `Asia/Seoul`. 유선 인터넷에 연결했을 때 자동으로 맞춰졌다. Nano 2GB와 달리 PC의 시간 서버에 맞추는 설정은 없다. 인터넷 없이 다시 켜면 시각이 틀어진다. 전원이 갑자기 빠졌다가 다시 켜진 뒤(USB만 연결) 젯슨이 PC보다 37,826초(약 10시간 30분) 늦었고 `System clock synchronized: no`였다. 그때 젯슨에서 PC(192.168.55.100:123)에 직접 물으면 응답이 없었다(3초 시간 초과, 한 번). 맞추려면 사용자가 `sudo`로 시각을 정한다. 2027-01-02 02:39–03:35에는 PC보다 3.4–3.5초 늦어 `/jetson-preflight`의 기준(2초)을 벗어났고, 11:05:56에는 0.56초 늦어 기준 안이었다. 2026-12-30에 다시 켠 뒤 `~/jetson-study/sw`의 파일 120개와 받아 둔 패키지 21개의 SHA-256은 꺼지기 전과 같았다 | 2026-12-30(다시 켠 뒤는 10:56–10:58), `timedatectl`, `timesyncd.conf`, Python으로 NTP 질의, `sha256sum`. 2027-01-02, SSH로 시각을 주고받아 잼(작업 261230-orin-port) |
| 두 시계의 빠르기 차이 (작업용 PC ↔ Orin) | 표시기가 USB로 2.56 MS/s(PC의 `fw_board.py`, 합성)를 받는 20분 동안 Orin `time.monotonic()` − PC `time.perf_counter()`가 30.5 ms 커졌다(25.45 ppm, 한 번). Orin의 시계가 PC보다 그만큼 빠르게 간다(어느 쪽이 맞는지는 모름). 같은 동안 표시기의 "늦음"도 30.3 ms 커졌고, 시계 차이를 빼면 그대로였다(분마다의 중앙값 44.1–45.1 ms). 그 앞에 3시간 켜 둔 표시기에서는 "늦음"이 한 시간에 90 ms쯤 커졌다(직선으로 맞춰 25.05 ppm). 그때는 시계를 재지 않았지만 기울기가 거의 같아 같은 까닭으로 보인다. 오래 켜 둔 표시기의 "늦음"이 천천히 한쪽으로만 가면 먼저 이것을 의심한다. 값은 날에 따라 달라질 수 있다(Nano 2GB의 "두 시계의 빠르기 차이" 줄). 2027-01-02에 3,217초 동안 읽은 53개 가운데 왕복이 짧은 45개를 한 직선에 맞추면 24.7 ppm이다. 약 640초짜리 실행마다 처음과 끝으로 셈하면 24.8, 24.3 ppm(두 번)과 15.3, 15.1 ppm(두 번. 첫 시계 읽기가 약 6 ms 어긋난 실행이라 믿을 만하지 않음)이다(작업 261205-board-rx `jetson-lan`) | 2027-01-01 14:35–14:55(시계), 11:32–14:32(3시간), `clock_pair.py`와 표시기의 상태 줄, 작업 261230-orin-port의 `measurements.md` |
| 화면 출력 | DisplayPort 하나(HDMI 없음). 모니터는 아직 연결하지 않았다. 지금은 아래 "원격 화면"으로 본다 | 2026-12-30, `/sys/class/drm` |
| Wi-Fi | 카드는 인식된다(`wlP1p1s0`). 안테나를 떼어 둔 상태이고 연결은 시험하지 않았다 | 2026-12-30, `nmcli`, 안테나는 사용자 |

### 처음 설치 (모니터 없이)

| 항목 | 내용 | 확인 |
| --- | --- | --- |
| SD 카드 | NVIDIA의 JetPack 6.2.1 Orin Nano SD 카드 이미지(zip 11,725,610,175바이트)를 PC에서 balenaEtcher 2.1.12로 구웠다. 구운 뒤 카드의 파티션 15개가 이미지와 같았다(GUID, 시작 위치, 크기) | 2026-12-29, `unzip -t`, `Get-Partition` |
| 첫 설정 | 모니터 없이 USB-C를 PC에 잇고 켜면 PC에 직렬 포트(`USB 직렬 장치(COMx)`)가 생긴다. Tera Term으로 115200에 열면 첫 설정 화면(약관, 언어, 시간대, 계정, 컴퓨터 이름, APP 파티션 크기)이 나온다. 네트워크는 건너뛰어도 된다. NVIDIA 문서는 USB-TTL 케이블만 안내하지만 USB-C로 됐다 | 2026-12-29, 사용자가 설정함 |
| 계정 | 로그인하는 계정 이름과 컴퓨터 이름(`orin`)은 다르다. SSH에는 계정 이름을 쓴다 | 2026-12-30 |

### PC와의 연결 (작업용 PC)

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 방식 | USB-C의 장치 모드. high-speed(USB 2.0, 480 Mb/s)로 잡힌다. 받기만 할 때의 처리량은 위 "USB 네트워크로 받기"(34.53 MB/s) | 2026-12-30, `/sys/class/udc/*/current_speed` |
| 주소 | PC 192.168.55.100(고정), 젯슨 192.168.55.1. **Nano 2GB와 같은 주소라 두 보드를 한 PC에 함께 꽂지 않는다** | 2026-12-30, `Get-NetIPAddress` |
| PC 주소 고정 | 고정하기 전에는 SSH가 10번 중 6번만 됐다. 젯슨의 DHCP 기한이 15초(`/opt/nvidia/l4t-usb-device-mode/dhcpd.conf`)이고, 기한이 끝난 뒤 다시 받기까지 PC의 주소가 사라졌다. RTX 노트북과 Nano 2GB에서 본 것과 같은 원인이다. 같은 때 IPv6 링크 로컬(`fe80::1`)로는 끊기지 않았다. 고정한 뒤 30번 중 30번 됐다. 사용자가 관리자 PowerShell에서 `netsh interface ipv4 set address name="<NCM 어댑터 이름>" static 192.168.55.100 255.255.255.0`을 실행했다 | 2026-12-30, `ssh`, `Get-NetIPAddress`, 젯슨의 dhcpd 기록 |
| 어댑터 | 젯슨이 PC에 RNDIS와 NCM 어댑터를 하나씩 만든다. NCM("UsbNcm Host Device")을 쓰고 RNDIS는 사용자가 껐다. 끄는 것만으로는 끊김이 없어지지 않았다 | 2026-12-30, `Get-NetAdapter` |
| SSH | 키 로그인. SSH 설정에 별칭을 두고 `HostKeyAlias`를 따로 준다. Nano 2GB와 주소가 같아, 주지 않으면 호스트 키가 바뀌었다는 경고로 접속이 막힌다 | 2026-12-30 |
| 유선 랜 | 공용망에 꽂으면 DHCP로 **공인 IP**를 받아 인터넷이 된다(링크 1000 Mb/s). 그동안 SSH(22)가 모든 주소에서 열려 있고 비밀번호 로그인이 허용되며 `ufw`는 꺼져 있다. 인터넷이 필요할 때만 꽂는다. 공인 IP 주소는 기록하지 않는다. 2027-01-01에 사용자가 젯슨 쪽(`enP8p1s0`)에 고정 주소 설정 `sdr-static`을 만들었다: 192.168.10.10/24(보드와 이을 때)와 작업용 PC 대역의 주소 하나(적지 않음). 명령은 [`board-hookup.md`](board-hookup.md) 1절에서 `eth0`을 `enP8p1s0`으로 바꾼 것이다. 작업용 PC에는 그 주소에서 오는 TCP 5000만 받는 방화벽 규칙(`SDRP 5000 (Jetson LAN)`)이 있다. 작업용 PC의 USB 유선 랜 어댑터와 1 Gb/s로 이어지고 ping 손실 0이었다. `sdr-static`이 먼저 잡히므로 인터넷용 랜을 꽂을 때는 사용자가 `sudo nmcli connection up "Wired connection 1"`을, 다시 돌아올 때는 `sudo nmcli connection up sdr-static`을 실행한다(Orin에서 해 보지는 않음) | 2026-12-30, 2027-01-01, `ip addr`, `nmcli`, `ping`, `ss -ltn`, `systemctl is-active ufw`, `/sys/class/net/enP8p1s0/speed`, `Get-NetAdapter`, `Get-NetFirewallRule` |

### 원격 화면 (VNC)

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 구성 | 젯슨의 TigerVNC 1.12.0이 모니터와 상관없는 가상 화면 `:1`(1600x900)을 만들고 그 안에서 XFCE 4.16을 돌린다. PC는 TigerVNC 뷰어 1.16.2로 SSH 터널을 지나 접속한다. 사용자가 뷰어로 화면을 열었다. 화면 크기는 처음 값과 달라진다. 뷰어 창의 크기를 따라가는 것으로 보인다(2026-12-30 1536x793, 2027-01-01 1134x683. 창 크기와 견주지는 않음). 2027-01-02에는 10분 측정 도중에(01:25:57 무렵) 1134x683에서 1536x793으로 바뀌었고, 표시기 창이 함께 커지면서 표시기 CPU가 70–71 %에서 78–79 %로(분별 중앙값), "늦음"이 약 3 ms 올랐다(작업 261205-board-rx `jetson-lan`). 잴 때는 뷰어 창 크기를 바꾸지 말고 화면 크기를 앞뒤로 적는다 | 2026-12-30, 화면 캡처, 사용자. 2027-01-02, `xdpyinfo`, 저장한 창 그림(바뀐 때는 VNC 서버가 통계를 남긴 시각과 표시기의 그리기 횟수로 짐작) |
| 설치 | 사용자가 `sudo apt-get install --no-install-recommends --no-upgrade tigervnc-standalone-server tigervnc-tools xfce4-session xfwm4 xfce4-panel xfdesktop4 xfce4-settings xfce4-terminal thunar`를 실행했다. 모의 실행에서 새로 설치 29개, 올림 0개, 지움 0개 | 2026-12-30, `apt-get -s` |
| 켜고 끄기 | 젯슨의 `~/bin/orin-vnc start`, `stop`, `status`. 안에서 `tigervncserver :1 -localhost yes -SecurityTypes None`을 실행한다. 젯슨을 다시 켜면 자동으로 뜨지 않는다. 작업용 PC에서는 바탕화면의 `Orin VNC.cmd`가 켜기, 터널, 뷰어를 한 번에 한다(이 파일들은 저장소에 없음) | 2026-12-30 |
| 접속 범위 | VNC 비밀번호는 없다. 대신 젯슨 안(127.0.0.1, ::1)의 5901에서만 받으므로 밖에서는 SSH로 로그인해야 쓸 수 있다 | 2026-12-30, `ss -ltn` |
| 자원 | 켜기 전 available 6,766 MB, 켠 뒤 6,255 MB. 측정할 때는 끈다 | 2026-12-30, `free -m` |
| 한계 | 모니터에 나오는 기본 데스크톱(`:0`)과는 다른 화면이다. 이 화면의 OpenGL이 GPU로 가속되는지는 미확인 | 2026-12-30 |

## 연결

Jetson Nano 2GB의 연결입니다. Orin Nano Super는 위 "PC와의 연결"을 봅니다.

아래 값은 2026-12-03–04에 작업용 PC와 젯슨을 연결해 확인한 것입니다. RTX 노트북은 2026-12-07에 주소 고정, SSH 키, 시간 서버, 방화벽 규칙(TCP 5000)을 설정했습니다(위 "RTX 노트북"의 "젯슨 연결").

| 항목 | 값 | 확인 |
| --- | --- | --- |
| 방식 | USB 네트워크(젯슨의 USB 장치 모드) | 2026-12-03 |
| 주소 | PC 192.168.55.100(고정으로 설정), 젯슨 192.168.55.1 | 2026-12-03, `Get-NetIPAddress`, SSH |
| SSH | 키 로그인. 비밀번호 없이 접속됨 | 2026-12-03 |
| 시각 | 젯슨이 PC의 시간 서버(NTP)에 맞춤. 다시 켠 직후에는 PC보다 약 2시간 늦었고, 켠 지 약 7–14분 사이에 맞춰졌다(한 번 관찰). 2026-12-05에 다시 켰을 때는 직후 약 20분 늦었고, 켠 지 5분 안에 사용자 명령 없이 맞춰졌다. 다시 켠 직후의 젯슨 기록 시각은 믿지 않는다 | 2026-12-03, 2026-12-04, 2026-12-05 |
| 다시 켠 뒤 | PC에 USB 네트워크(192.168.55.1)가 보이기까지 몇 분 걸렸다(정확한 시간은 재지 않음) | 2026-12-04 |
| USB를 다시 연결한 뒤의 시각 | 젯슨이 켜진 채 USB 연결이 끊겼다가 다시 연결됐을 때, 켠 지 54분이 지나도 시각이 맞춰지지 않았다. 젯슨은 PC보다 약 8시간 50분 늦었고(22:29 PC 기준), `systemd-timesyncd`는 "Idle" 상태였다. 같은 때 젯슨에서 PC 시간 서버(192.168.55.100:123)에 직접 물으면 응답이 왔다. 사용자가 `sudo systemctl restart systemd-timesyncd`를 실행하자 1분 안에 동기화됐다(22:33). 한 번 관찰. USB를 다시 연결했으면 측정 전에 `/jetson-preflight`로 시각을 확인하고, 맞지 않으면 이 명령을 사용자가 실행한다 | 2026-12-04, `timedatectl`, `systemctl status systemd-timesyncd`, 젯슨에서 Python으로 NTP 질의 |
| 긴 측정 중의 시각 | 1 MS/s로 1시간 보내는 측정(`sg-app` 2차 A3, 09:55–10:56) 동안 젯슨 시계가 PC보다 약 0.40초 늦어졌다(젯슨 − PC: 앞 +0.0175 s, 끝 −0.3852 s). 그 뒤 10:57:25 무렵(젯슨 시각) 젯슨 시계가 한 번에 약 0.40초 앞으로 맞춰졌다(젯슨에서 1초마다 쓴 기록 하나의 간격이 1.402초. 같은 때 PC의 시스템 로그에는 시각 변경 이벤트가 없음). 그 앞 09:21–09:54(약 30분)에는 +0.015 – +0.023 s 안이었다(08:39–08:50의 `viewer-mod` 3차 회차에서는 +0.030 – +0.061 s). 까닭은 가리지 않았다(한 번 관찰). 두 시계를 맞대는 측정은 바로 앞에 잰 시계 차이를 쓰고, 긴 회차는 중간에도 잰다 | 2026-12-05, `sg-app` 2차와 `viewer-mod` 3차 기록 |
| USB를 뺐다 꽂은 뒤의 PC 어댑터 | 젯슨이 켜진 채 전송 중에 USB가 빠졌다가 다시 꽂혔을 때, PC의 RNDIS 어댑터(192.168.55.100을 고정으로 둔 "Remote NDIS Compatible Device")가 시작하지 못했다(장치 관리자 코드 10, 상태 0xC0000001). 같은 USB 장치의 NCM 어댑터("UsbNcm Host Device")는 켜졌으나 자동 주소(169.254.x)만 받아 젯슨과 통신하지 못했고, 직렬(COM5)·저장 장치 기능은 정상이었다. 10초 기다렸다 다시 꽂아도 같았다(그때 RNDIS가 잠깐 시작했다가 7초 뒤 장치가 한 번 더 연결되며 다시 실패). 젯슨을 다시 켜자 RNDIS가 시작하고 연결됐다. 한 번 관찰. 이렇게 되면 PowerShell의 `Get-PnpDevice -FriendlyName 'Remote NDIS Compatible Device'`로 상태를 보고, 다시 꽂아도 안 되면 젯슨을 다시 켠다. 관리자 권한으로 RNDIS 장치만 다시 시작하는 방법은 시험하지 않았다 | 2026-12-04 23:44–2026-12-05 00:01, `Get-PnpDevice`, `Get-PnpDeviceProperty`, `Get-NetIPAddress` |
| 처리량 | PC → 젯슨 TCP로 초당 32.6 MB(30초 평균. 1초 구간 29.8–33.2 MB, n = 30). PC의 Python 모의 보드가 보내고 젯슨의 Python 수신 스레드가 받은 값이며, 어느 쪽이 한계인지는 가리지 않았다 | 2026-12-04, `stream-skeleton`의 `measurements.md` M1 |
| 젯슨의 UDP 수신 | 설정: `net.core.rmem_default` = `rmem_max` = 212,992, `netdev_max_backlog` 1000, `udp_rmem_min` 4096, `udp_mem` 46167 61557 92334(페이지), MTU 1500(`l4tbr0`, `usb0`, `rndis0`, `eth0`). 프로그램이 `SO_RCVBUF`를 `rmem_max`로 요청하면 425,984바이트가 잡히고 1,472바이트 데이터그램이 98개 쌓였다(요청하지 않으면 212,992바이트에 49개). 데이터그램 하나가 버퍼에서 약 4,347바이트를 차지한다(계산). PC(192.168.55.100)에서 보낸 UDP는 Windows 방화벽에 막히지 않고 젯슨에 도착했다. 젯슨 방화벽은 `ufw`가 꺼져 있었다(`systemctl is-active ufw` = inactive). `iptables` 규칙은 `sudo`가 필요해 보지 않았다. 설정은 바꾸지 않았다 | 2026-12-05, `/proc/sys/net/*` 읽기, 작업 `261205-udp-data` 2.1과 `viewer-udp` 3.2 V1(`run-053`) |
| PC로 들어오는 접속 | 방화벽 규칙 "SDRP 5000 (Jetson USB)"가 있다(사용자가 추가). 젯슨(192.168.55.1)에서 오는 TCP 5000만 허용한다. 규칙이 없을 때는 젯슨의 접속이 응답 없이 4초 뒤 시간 초과됐다. 2026-12-06 23:23:53에 MATLAB이 처음으로 192.168.55.100에 UDP 소켓을 묶자 Windows가 허용 여부를 묻는 창을 띄우고, 답하기 전까지 MATLAB으로 들어오는 TCP·UDP를 막는 규칙(이름 "MATLAB R2026b", 공용 프로필)을 만들었다. 그동안 TCP 5000 허용 규칙이 있어도 젯슨의 접속이 되지 않았고, 연결돼 있던 것도 끊겼다. 23:25:26에 창에서 허용해 그 규칙이 "허용"으로 바뀌었다(방화벽 기록 2097·2099). 지금은 MATLAB의 모든 포트를 공용 프로필에서 받는 허용 규칙(TCP·UDP)이 있다 | 2026-12-04, 2026-12-06 |
| 유선 랜 | 평소에는 쓰지 않는다. 인터넷이 필요할 때 사용자가 젯슨의 유선 포트를 공용망에 연결하면 DHCP로 공인 IP를 받아 인터넷이 된다(2026-12-04 관찰: ping·DNS 됨, 링크 100 Mb/s, PC와 다른 망이라 PC ↔ 젯슨 통신은 그대로 USB). 연결해 둔 동안에는 SSH(22)가 모든 주소에서 열려 있고, 비밀번호 로그인이 기본값(허용)이다. 공인 IP 주소는 기록하지 않는다 | 2026-12-04, `ip addr`, `ethtool eth0`, `/etc/ssh/sshd_config` |
| 유선 랜으로 PC와 잇기 (RTX 노트북) | 젯슨의 NetworkManager 연결 `sdr-static`(`eth0`, 자동 연결, 고정 주소 둘: 보드 대역의 192.168.10.10/24와 PC 유선 어댑터 대역의 주소 하나, 게이트웨이 없음, `never-default`)을 사용자가 `ssh -t`로 들어가 만들었다(명령은 [`board-hookup.md`](board-hookup.md) 1절. PC 대역의 주소는 적지 않는다). 노트북 쪽은 USB 방식 기가비트 어댑터에 고정 주소를 넣고, 방화벽 규칙 "SDRP 5000 (Jetson LAN)"(들어오는 TCP 5000 허용, 원격 주소는 젯슨의 그 주소 하나, 모든 프로필)을 사용자가 추가했다. 이 어댑터의 네트워크는 공용(Public) 프로필이다. 확인: 젯슨 `eth0` 1000 Mb/s Full, MTU 1500, `ip route get <PC 유선 주소>` → `dev eth0`, ping 5번 손실 0(왕복 평균 1.16 ms), PC의 보드 흉내 서버에 젯슨이 유선으로 붙어 받기만 약 117 MB/s. 명령(SSH)은 그대로 USB 네트워크로 한다. 랜선 사이에 다른 장비가 있는지는 확인하지 않았다. `sdr-static`이 자동 연결이라 인터넷용 랜을 꽂을 때는 `board-hookup.md` 1절의 전환 명령을 쓴다(해 보지 않음) | 2026-12-24, `nmcli connection show`, `ethtool eth0`, `ip route get`, `ping`, `Get-NetFirewallRule`, `Get-NetAdapter`, `Get-NetConnectionProfile`, 작업 261205-board-rx `jetson-lan` 측정 기록 |
| 두 시계의 빠르기 차이 (RTX 노트북 ↔ 젯슨) | 640초 동안(12-08의 한 번은 720초) 젯슨 `time.monotonic()` − PC `time.perf_counter()`가 2026-12-08에는 1 ms 아래(−0.5 ~ −1.6 ppm, 4번), 2026-12-24 22시대에는 −27 ~ −48 ms(640초 평균 −43 ~ −76 ppm, 4번. 60초 구간별로는 −33 ~ −99 ppm으로 한 실행 안에서도 변함), 같은 밤 23:27에는 −4.0 ms(−6.3 ppm, 1번) 변했다. 12-24에는 젯슨을 켠 지 약 32분 뒤에 첫 10분 실행을 시작했고(12-08에는 여러 시간 뒤), 젯슨이 그 약 24분 전(21:39:50)에 약 14시간 어긋난 시각을 맞춘 뒤였고, 측정 뒤 젯슨 커널의 빠르기 보정값은 −15.9 ppm, PC의 마지막 동기는 21:30:11이었다. 무엇 때문에 달랐는지는 가르지 못했다. 표시기의 "늦음"은 이 차이만큼 늘거나 줄어 보이므로 긴 측정은 `clock_pair.py`로 시계를 함께 잰다 | 2026-12-08, 2026-12-24, 작업 261205-board-rx `jetson-lan` 측정 기록(D4–D6, 유선 측정) |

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

## 다른 PC에서 작업할 때

위 "작업용 PC"와 "연결" 표는 작업용 PC 한 대에서 확인한 값이다. RTX 노트북에서 확인한 값은 위 "RTX 노트북" 표에 있다. 다른 PC에서 이어 갈 때 git으로 옮겨지지 않는 것과 그 PC에서 준비할 것을 적는다(2026-12-06 정리. 다른 PC에서는 아직 확인하지 않음).

| 항목 | 내용 |
| --- | --- |
| 저장소 | `git clone` 뒤 `main`. 진행 중인 작업은 `docs/aidlc/intents/*/aidlc-state.md`의 "현재 상태"와 "이어서 할 일"부터 읽는다 |
| 실행 결과 `output/` | git에 없다(`.gitignore`). 기록(`measurements.md`)에는 요약과 위치(`output/run-NNN`)만 있으므로, 원본이 필요하면 작업 PC의 `output/` 폴더를 따로 복사한다(2026-12-06 약 142 MB). 젯슨 측정에 쓴 임시 스크립트의 사본도 그 안에 있다. 다른 PC에서 이어 쓸 스크립트는 작업 기록의 `construction/<단위>/tools/`나 `construction/tools/`에 따로 커밋해 둔다(2026-12-07부터: 작업 261205-board-rx의 `jetson-lan/tools/`, `sg-exe/tools/`, 작업 261205-udp-data의 `construction/tools/`) |
| Claude Code | 프로젝트 설정(`.claude/`)은 저장소에 있다. MATLAB MCP 서버 등록과 Claude Code의 자동 기억은 PC마다 따로라 옮겨지지 않는다 |
| MATLAB, Python | 위 "작업용 PC" 표와 같은 판(R2026b Update 1, Python 3.12와 numpy). 표시기의 UDP 시험 보드(`sw/jetson/iq-viewer/tests/udp_board.py`)도 numpy를 쓴다 |
| 젯슨 연결 | USB 네트워크 어댑터(RNDIS)의 주소를 192.168.55.100/24로 고정하고(관리자 PowerShell: `Set-NetIPInterface -InterfaceAlias "<어댑터 이름>" -Dhcp Disabled`, `New-NetIPAddress -InterfaceAlias "<어댑터 이름>" -IPAddress 192.168.55.100 -PrefixLength 24`. 젯슨이 DHCP로 주는 주소는 기한이 짧아 연결이 끊긴다, 2026-12-07 RTX 노트북), 그 PC의 SSH 키로 젯슨에 로그인되게 한다(계정·주소는 각자의 SSH 설정에). 젯슨에서 PC의 SG(TCP 5000)에 접속하려면 그 PC에도 방화벽 규칙이 필요하다(관리자 권한, 사용자가 추가) |
| 젯슨 시각 | 젯슨은 PC(192.168.55.100)의 시간 서버에 맞춘다(위 "시각"). 젯슨 쪽 설정(`/etc/systemd/timesyncd.conf.d/50-pc-usb.conf`의 `NTP=192.168.55.100`)은 이미 있어 PC에서 시간 서버만 켜면 된다. RTX 노트북에서 켠 방법(2026-12-07, 관리자 PowerShell에서 사용자가 실행): `HKLM:\SYSTEM\CurrentControlSet\Services\W32Time\TimeProviders\NtpServer`의 `Enabled`를 1로, `HKLM:\SYSTEM\CurrentControlSet\Services\W32Time\Config`의 `AnnounceFlags`를 5로(원래 10) 바꾸고 `Restart-Service w32time`, 방화벽 규칙 "NTP (Jetson USB)"(들어오는 UDP 123, 원격 주소 192.168.55.1만 허용). 그 뒤 사용자가 `ssh -t <젯슨> "sudo systemctl restart systemd-timesyncd"`를 실행했다. 작업용 PC에서 켠 방법은 기록이 없다. 켜지 않으면 `/jetson-preflight`의 시각 확인을 통과하지 못할 수 있다 |
| 젯슨의 파일 | 젯슨의 `~/jetson-study/`(옮긴 코드, 젯슨 쪽 `output/`, pyqtgraph)는 PC를 바꿔도 젯슨에 남는다. 코드를 고쳤으면 `/jetson-run`으로 다시 옮기고 해시로 확인한다 |
| 팀 SDR 저장소 | 이 저장소 밖에 따로 clone한다 |
| MATLAB Runtime | SG 실행 파일(`sg.exe`) 등을 돌리려고 MATLAB Runtime이 필요하면 R2026b 판을 MathWorks에서 받아 설치한다. D 드라이브에 설치할 수 있으면 D 드라이브에 둔다(2026-12-07 사용자 지시). 관리자 권한이 필요한 설치 단계는 사용자가 한다 |
