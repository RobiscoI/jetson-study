# 시스템 구성

이 저장소에서 만드는 프로그램의 구성과 데이터 흐름을 적습니다.

- 상태(2027-01-01): 작업 단위 여섯 개를 구현했습니다. B1 `stream-skeleton`(가상 보드, CW 톤, 스펙트럼 창), B2 `sg-signals`(신호 생성)와 `sg-app`(SG 화면), B3 `viewer-core`와 `viewer-mod`(젯슨 표시기), B4 `sg-scpi`(SG 원격 명령). 시험한 범위는 단위마다 다릅니다(PC 안, 젯슨 안, PC ↔ 젯슨 USB 구간. 원격 명령은 PC 안에서만). 전체 빌드·시험(3.5)은 2026-12-30에 PC와 Jetson Orin Nano Super에서 마쳤고(요구사항 일부는 앞서 Jetson Nano 2GB에서 잰 결과를 근거로 둠), 운영 단계(4)는 2027-01-01에 Jetson Orin Nano Super에서 마쳤습니다(USB 네트워크, 합성 신호). 운영 단계의 30분 무손실 시험은 0.25, 0.5, 1 MS/s가 통과이고, 2 MS/s는 27분 8초에 USB 연결이 끊겨 실패로 남겼습니다. 결과는 단위마다 `aidlc/intents/261203-matlab-sg-jetson/construction/<단위>/measurements.md`에, 운영 단계는 같은 작업의 `operation/`에 있습니다.
- UDP DATA(실험 기능, 팀에 제안한 ICD 확장): 작업 `261205-udp-data`에서 형식(`sdrp-udp`), 표시기의 UDP 수신(`viewer-udp`), SG의 UDP 송신(`sg-udp`)을 만들었습니다(2026-12-05–07). 기본은 TCP이고 아래 그림은 TCP 모드입니다. 결과는 `aidlc/intents/261205-udp-data/construction/<단위>/measurements.md`에 있고, 젯슨 실측(2026-12-23–24. 손실, 수신 버퍼, 멈춤, 연결 감시)은 [`aidlc/intents/261205-udp-data/operation/validation.md`](aidlc/intents/261205-udp-data/operation/validation.md)에 있습니다(1 MS/s 1채널 30분 손실 0의 기준은 채우지 못했습니다).
- 실제 보드 수신 준비: 작업 `261205-board-rx`에서 보드 흉내 서버(`fw-board`), 표시기의 보드 프리셋(`viewer-preset`)과 묶음(`viewer-bundle`), SG 실행 파일(`sg-exe`), 보드 연결 절차서를 만들었습니다(2026-12-05–2027-01-02. 보드와 SG 계측기를 받을 때까지 멈춤). 보드로는 아직 시험하지 않았습니다. 유선 랜 쪽은 2026-12-24에 보드 흉내 서버로 쟀습니다(RTX 노트북, 합성 신호). SG 실행 파일은 2026-12-08에 Jetson Nano 2GB의 표시기에, 2027-01-02에 다시 만들어 Jetson Orin Nano Super의 표시기에 붙여 확인했습니다(USB 네트워크, 합성 신호). 결과는 `aidlc/intents/261205-board-rx/construction/<단위>/measurements.md`에 있습니다. 아래 "실제 보드와의 관계"를 봅니다.
- 근거: [`aidlc/intents/261203-matlab-sg-jetson/inception/decisions.md`](aidlc/intents/261203-matlab-sg-jetson/inception/decisions.md), UDP 모드는 [`aidlc/intents/261205-udp-data/inception/decisions.md`](aidlc/intents/261205-udp-data/inception/decisions.md)
- 데이터 형식: [`interface.md`](interface.md)

## 가상 SG와 젯슨 표시기

```text
PC (Windows, MATLAB R2026b)                        젯슨 (Jetson Nano 2GB)
┌──────────────────────────────────┐              ┌──────────────────────────────────┐
│ SG 화면 (uifigure)               │              │ 표시기 (Python 3.6, PyQt5)       │
│   │ 신호 설정                    │   명령       │                                  │
│   ▼                              │ CONFIG·START │  수신 설정 ─► ICD 클라이언트     │
│ 신호 생성기 ─► 가상 보드 ◄───────┼──────────────┤  (화면)       (수신 스레드)      │
│   ▲           (ICD 서버,         │   ·STOP      │                   │              │
│   │ 설정       TCP 5000) ────────┼─────────────►│                 버퍼 ─► 그래프   │
│ 원격 명령 서버 (SCPI, TCP 5025)  │  ACK, DATA   │               (화면 타이머)      │
└───▲──────────────────────────────┘              └──────────────────────────────────┘
    │ SCPI 텍스트
  다른 프로그램 (시험 스크립트 등)
```

| 구성 요소 | 실행 위치 | 역할 | 코드 위치 |
| --- | --- | --- | --- |
| MATLAB SG | PC | 기저대역 IQ(CW 톤, 디지털 변조, AM·FM, 잡음)를 끊김 없이 만든다. 화면과 원격 명령으로 제어한다. MATLAB 창에서 띄우거나 실행 파일(`sg.exe`, `build_sg_exe.m`으로 만듦. 같은 PC의 MATLAB R2026b 런타임을 씀)로 띄운다 | `sw/host/matlab-sg/` |
| 가상 보드 | PC (SG 안) | 팀 SDR ICD v1.0의 보드처럼 접속을 받고, 수신 설정대로 IQ를 보낸다. "UDP 허용"을 켜면 표시기가 고른 대로 DATA를 UDP로 보낸다(실험 기능, 아래 "데이터 흐름") | `sw/host/matlab-sg/` |
| 표시기 | 젯슨 | ICD의 PC처럼 접속해 수신 설정을 보내고, 받은 IQ의 손실을 검사해 HDMI 모니터에 그래프로 그린다. UDP 모드(실험 기능)를 고르면 DATA를 UDP로 받는다 | `sw/jetson/iq-viewer/` |
| ICD 공통 모듈과 참조 구현 | PC, 젯슨 | 패킷을 만들고 읽는 Python 모듈, 시험 상대로 쓰는 모의 보드와 클라이언트, 시험 벡터 | `sw/shared/sdrp/` |
| 보드 흉내 서버 | PC (젯슨에서도 돈다) | 팀 bare-metal 펌웨어의 ICD 서버가 받는 범위와 응답을 소스를 읽어 본뜬 시험 서버. 보드가 없을 때 표시기를 보드와 같은 조건으로 시험한다. RF는 흉내 내지 않는다 | `sw/shared/sdrp/fw_board.py` |
| 표시기 묶음 | 젯슨 | 표시기와 통신 모듈, pyqtgraph를 파일 하나(tar.gz)로 묶은 것. 풀어서 `./iq-viewer <주소>`로 보드 조건(`--preset board`)의 표시기를 띄운다 | `sw/jetson/iq-viewer/tools/make_bundle.py` |

## 데이터 흐름

1. 가상 보드가 포트를 열고 기다린다.
2. 표시기가 접속해 수신 설정(중심 주파수, 샘플률, 채널, 블록 크기 등)을 CONFIG로 보내고, ACK를 받으면 START를 보낸다. UDP 모드(실험 기능)를 고르면 CONFIG 뒤에 TRANSPORT로 DATA를 받을 UDP 포트를 알린다.
3. 가상 보드가 그 샘플률로 IQ를 만들어 DATA로 보낸다(UDP 모드면 DATA만 UDP로). 신호의 위치는 SG의 RF 주파수와 수신 중심 주파수의 차이로 정해진다. SG의 설정을 바꾸면 이어지는 샘플부터 바뀐다.
4. 표시기의 수신 스레드가 DATA를 받아 `first_sample`과 `seq`를 검사하고 버퍼에 쌓는다.
5. 표시기의 화면 타이머가 버퍼의 최신 구간으로 켜져 있는 그래프만 계산해 그린다.
6. 표시기에서 정지하거나 수신 설정을 바꾸면 STOP을 보내고, ACK를 받은 뒤 다시 CONFIG와 START를 보낸다.

- TCP 모드(기본): 젯슨이 느리면 TCP가 가상 보드의 전송을 멈추게 하고, 가상 보드는 샘플을 버리지 않고 기다린다.
- UDP 모드(실험 기능. SG에서 "UDP 허용"을 켜고 표시기가 TRANSPORT로 고를 때): 명령과 ACK는 TCP, DATA만 UDP로 간다. 가상 보드는 기다리지 않는다. UDP로 보내는 동안만 도는 두 번째 `timer`(5 ms)가 시간에 맞춰 그때까지 보낼 때가 된 만큼(한 번에 10 ms 분량까지, `timer`가 늦게 돈 때는 최대 20 ms 분량) 보낸다. 젯슨이 느리면 젯슨의 소켓 버퍼가 넘쳐 데이터그램을 잃고, MATLAB이 바빠 0.2초 넘게 밀리면 가상 보드가 한 번 분량(20 ms 분량)만 남기고 건너뛴다. 어느 쪽이든 표시기가 `seq`와 `first_sample`로 센다([UDP 모드](interface.md#udp-모드-실험-기능-팀-icd-확장-제안))
- SG의 RF 출력을 끄면 값이 0인 샘플이 간다. 전송은 이어진다.

## 실제 보드와의 관계

- 표시기는 ICD를 따르므로, 팀의 보드가 ICD대로 동작하면 접속할 주소만 바꿔 쓸 수 있다. 실제 보드로는 시험하지 않았다.
- 보드에 붙일 때의 길: 신호원(SG 계측기) → 보드 RX1 → 보드의 ICD 서버(TCP 5000) → **랜선** → 젯슨 표시기. 표시기는 `--preset board`(주소 192.168.10.2, 2.56 MS/s, 0 dBFS 기준 2048)로 띄운다. 값의 근거와 펌웨어 소스가 받는 범위는 [`interface.md`](interface.md)의 "7020-SDR 보드에 붙일 때", 따라 할 순서는 [`board-hookup.md`](board-hookup.md)에 있다. 모두 팀 문서와 소스를 읽은 것이고 보드에서 확인한 것이 아니다.
- 보드가 없는 지금은 PC의 SG(MATLAB 또는 `sg.exe`)나 보드 흉내 서버가 보드 자리에 서고, PC와 젯슨은 USB 네트워크로 잇는다. USB 네트워크는 받기만 했을 때 작업용 PC에서 약 33 MB/s(1채널 약 8.3 MS/s), RTX 노트북에서 약 26 MB/s(약 6.5 MS/s)까지였다(젯슨, 합성 신호, `jetson-lan`의 기록). 보드 ↔ 젯슨은 USB가 아니라 랜선이라 이 한계가 그대로 적용되지 않는다. PC와 젯슨을 랜선(1000 Mb/s)으로 이어 잰 값은 받기만 했을 때 약 117 MB/s(1채널 약 29.3 MS/s)였고 표시기는 10 MS/s 1채널을 60초 동안 끊김 없이 받았다(2026-12-24, 젯슨, 합성 신호, RTX 노트북의 흉내 서버. 보드에서 본 것이 아니다).
- 보드에서 젯슨 그래프까지 샘플이 지나는 곳과 기다리는 곳(보드의 DDR 링, 랜선, 젯슨 커널의 소켓 수신 버퍼, 표시기의 원형 버퍼)을 한 장에 그린 그림은 [`diagrams/iq-rx-path.drawio`](diagrams/iq-rx-path.drawio)에 있다(draw.io로 연다). 보드 쪽 칸은 팀 소스를 읽은 것이고 보드에서 본 것이 아니다.
- 실제 구성(SG 계측기 → PlutoSky 7020-SDR 보드 → Jetson Orin Nano Super)과 현재 구성(작업용 PC의 MATLAB SG와 QEMU의 팀 펌웨어가 계측기와 보드를 대신함)을 위아래로 견준 그림은 [`diagrams/setup-real-vs-current.drawio`](diagrams/setup-real-vs-current.drawio)에 있다(draw.io로 연다). 실제 구성은 이어 보지 않았고, MATLAB SG의 파형을 QEMU의 보드에 넣는 길은 아직 없다(미정).
- 가상 보드는 보드 없이 팀의 PC 프로그램을 시험하는 상대로 쓸 수 있다.
- 보드의 지원 범위, int16 값의 크기 기준, ICD가 정하지 않은 상황의 실제 동작은 미정이다([확인이 필요한 것](references/sdr-icd-v1.0.md#원본에서-확인이-필요한-것)).
