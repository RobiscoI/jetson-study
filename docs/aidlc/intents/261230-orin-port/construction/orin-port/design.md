# 작업 단위 설계: orin-port

프로필 `express`라 3.1과 3.2는 만들지 않고 구현 계획만 쓴다.

## 3.3 구현 계획

### 순서

| 순서 | 할 일 | 하는 사람 | 요구사항 |
| --- | --- | --- | --- |
| 1 | Orin의 `apt-get --print-uris`로 21개 파일의 주소와 해시를 얻고, PC에서 받아 해시를 확인한 뒤 옮긴다. 설치 없이 결과만 보는 모의 실행(`apt-get -s`)을 다시 한다 | AI 도우미 | FR-01 |
| 2 | 설치 명령(`sudo apt-get install --no-install-recommends --no-upgrade ./*.deb`) 실행 | **사용자** | FR-01 |
| 3 | 저장소의 `sw/`를 Orin의 `~/jetson-study/`로 옮기고 단위 시험 전체를 돌린다 | AI 도우미 | FR-02 |
| 4 | 실패한 것만 고친다. pyqtgraph 0.10에서도 되는 방법으로만 고치고, 버전에 따라 갈라야 하면 한곳에 모은다 | AI 도우미 | FR-02 |
| 5 | USB 연결로 `fw_board.py`의 신호를 받아 VNC 화면에 띄운다 | AI 도우미, 화면 확인은 **사용자** | FR-04 |
| 6 | Orin 유선 주소(`nmcli`, `enP8p1s0`)와 PC 방화벽 규칙(TCP 5000, 원격은 Orin 유선 주소만) 설정 | **사용자**(명령은 안내) | FR-03 |
| 7 | USB와 유선의 받기 속도, 표시기 60초 수신을 잰다 | AI 도우미 | FR-05, NFR-01–03 |
| 8 | 문서를 고친다 | AI 도우미 | FR-06 |
| 9 | QEMU 도구를 `sw/host/qemu-7020/`에 넣는다(Q1 A). 다른 순서와 얽히지 않아 먼저 함 | AI 도우미 | FR-07 |
| 10 | MATLAB SG의 파형을 가짜 보드에 넣는 통로(Q1 B). 순서 5가 끝난 뒤 이 문서에 계획을 더해 다시 승인받는다 | AI 도우미 | FR-08 |

### 바꿀 파일

- [x] `sw/jetson/iq-viewer/iqviewer/window.py`: pyqtgraph 0.12.4에서 실패한 시험은 없었음. Orin 화면에서 왼쪽 칸이 잘리는 결함을 고침(`fa41c4a`). 머리의 버전 설명은 설치된 패키지로 확인한 뒤 고침
- [x] `sw/jetson/iq-viewer/tests/`: 잘림을 잡는 시험 하나를 더함(250개)
- [x] `sw/jetson/iq-viewer/README.md`: Orin에서 설치하고 실행하는 방법(VNC에서는 `DISPLAY=:1`) (`587b6a9`)
- [x] `.claude/skills/jetson-preflight/SKILL.md`: 모델과 L4T 판정에 Orin(R36)을 더함 (`587b6a9`)
- [x] `docs/aidlc/rules.md` 66행: Orin의 버전을 더함 (`587b6a9`)
- [ ] `docs/environment.md`: 설치한 패키지와 유선 연결
- [x] `sw/host/qemu-7020/`: 가짜 보드, 빌드·실행 스크립트, README (Q1 A)

### 시험 방법

- [ ] PC: Python 3.6 문법 검사, 단위 시험(창 시험은 PC에 PyQt5가 없어 건너뜀)
- [x] Orin: 표시기와 공통 모듈 단위 시험 전체(설치 전, 풀어 둔 패키지로: 250개와 59개 통과. 설치 뒤 다시 돌림). 앞서 한 번 실패한 `test_t8_second_client_while_streaming`은 원인을 따로 적음
- [-] Orin: 합성 신호를 받아 톤의 주파수와 빠진 샘플 확인(USB, 유선) — USB는 함([`measurements.md`](measurements.md)), 유선은 남음
- [ ] Nano: 이번에는 하지 않음. "Nano 미확인"으로 적음

### 되돌리는 방법

- 패키지: 새로 깐 21개의 이름을 적어 두고 `sudo apt-get remove`로 지운다(사용자 실행)
- 유선: `sudo nmcli connection delete sdr-static`(사용자 실행), PC 방화벽 규칙 삭제(사용자 실행)
- 코드: 커밋 단위로 되돌린다

### 승인

- **승인한 사람**: 사용자
- **승인일**: 2026-12-30 (01:08 무렵, "승인해주고". 가정 A-01, A-02 포함)

## 순서 10 계획 (초안, 승인 전)

2026-12-30 02:10에 AI 도우미가 쓴 초안이다. 사용자가 승인하기 전에는 코드를 쓰지 않는다. 순서 5는 설치 전에 풀어 둔 패키지로 한 것이라, 설치된 패키지로 다시 확인한 뒤에 시작하는 것을 권장한다.

### 목표 (FR-08)

MATLAB에서 만든 파형(변조 신호, Wi-Fi, 블루투스)을 QEMU 안의 가짜 보드가 톤 대신 내보내고, 팀 펌웨어가 그것을 ICD 형식으로 보내 Orin의 표시기가 그린다. 확인하는 것은 **형식과 내용이 끝까지 그대로 가는지**이고 속도가 아니다(QEMU는 샘플을 느리게 낸다).

### 방법 (권장안)

| 부분 | 방법 | 이유 |
| --- | --- | --- |
| 파형을 넣는 길 | MATLAB이 파형을 파일(`.iq16`, int16 IQ, 256 KiB 블록의 정수배)로 쓰고, QEMU를 띄울 때 `-device loader`로 그 파일을 게스트 메모리의 정한 주소에 올린다. 가짜 보드는 그 자리에 표식이 있으면 톤 대신 그 내용을 돌려 가며 낸다 | 파형을 바꿀 때 펌웨어를 다시 빌드하지 않는다. 팀 코드는 건드리지 않는다. MATLAB과 QEMU가 동시에 돌 필요가 없다 |
| 파형을 만드는 곳 | `sw/host/qemu-7020/`에 MATLAB 함수 하나(파형 → 파일)와 Python 확인 도구. 첫 파형은 저장소에 이미 있는 SG의 변조 파형(`SignalSource`)으로, 다음에 WLAN Toolbox의 20 MHz 파형과 블루투스처럼 도약하는 버스트 | 원본을 알고 있는 파형으로 먼저 길을 확인한 다음 Wi-Fi와 블루투스로 넘어감(사용자 요청: 2.4 GHz 위주) |
| 샘플률 | 보드의 값에 맞춘다(Wi-Fi 20 MHz 파형은 20 MS/s에서 25.6 MS/s로 다시 표본화). QEMU에서는 느리게 나오게 하는 옵션(`-Slow`)을 그대로 씀 | 펌웨어가 받는 샘플률만 쓰기 위해 |
| Orin까지 | PC의 QEMU 포트(15000대)를 Orin에서 보이게 한다: `run_qemu.ps1 -Listen <PC의 USB 쪽 주소>`. PC 방화벽 규칙이 필요하면 사용자가 더한다 | 지금 규칙은 TCP 5000만 연다 |

검토했으나 권장하지 않는 것: MATLAB SG가 QEMU 안으로 실시간으로 보내는 방식(QEMU의 네트워크가 느리고, 가짜 보드에 수신 서버를 더해야 해서 팀 코드 밖의 것이 커짐).

### 바꿀 파일 (예정)

- `sw/host/qemu-7020/qemu_board.c`: 정한 주소의 파형 영역을 읽어 재생(없으면 지금처럼 톤)
- `sw/host/qemu-7020/run_qemu.ps1`: `-Waveform <파일>` 옵션
- `sw/host/qemu-7020/`에 파형을 파일로 쓰는 MATLAB 함수와 시험, README
- 통신 형식은 바꾸지 않는다(ICD 그대로). `docs/interface.md`는 고치지 않는다

### 시험 방법 (예정)

- PC: 파일로 쓴 파형과 QEMU를 거쳐 받은 IQ가 샘플 단위로 같은지(블록 경계 포함), 끊김 0
- Orin: 표시기 화면에서 파형의 대역폭과 모양이 원본과 맞는지(사용자가 화면 확인)
- 실행 위치와 입력 종류를 "PC의 QEMU, MATLAB이 만든 합성 파형"으로 적는다. 실제 보드의 결과가 아니다

### 정할 것

| 번호 | 질문 | 권장안 |
| --- | --- | --- |
| Q10-1 | 첫 파형 | SG의 QPSK(원본과 비교하기 쉬움) → Wi-Fi 20 MHz → 블루투스 도약 버스트 순서 |
| Q10-2 | MATLAB 쪽 파일을 두는 곳 | `sw/host/qemu-7020/`(SG 본체는 고치지 않음. 다른 작업 261203과 겹치지 않게) |
| Q10-3 | 블루투스 파형 | `docs/environment.md`의 툴박스 목록(2026-12-05)에 WLAN Toolbox는 있고 Bluetooth Toolbox는 없다. GFSK 버스트를 Communications Toolbox로 직접 만들어 도약시킴 |
| Q10-4 | 시작 시기 | 패키지 설치와 설치 뒤 재확인이 끝난 다음 |
