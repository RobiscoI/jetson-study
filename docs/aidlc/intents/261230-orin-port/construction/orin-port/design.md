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

- [ ] `sw/jetson/iq-viewer/iqviewer/window.py`: pyqtgraph 0.12.4에서 실패하는 부분만. 실패가 없으면 머리의 버전 설명만 고침
- [ ] `sw/jetson/iq-viewer/tests/`: 두 버전에서 도는 데 필요한 만큼만
- [ ] `sw/jetson/iq-viewer/README.md`: Orin에서 설치하고 실행하는 방법(VNC에서는 `DISPLAY=:1`)
- [ ] `.claude/skills/jetson-preflight/SKILL.md`: 모델과 L4T 판정에 Orin(R36)을 더함
- [ ] `docs/aidlc/rules.md` 66행: Orin의 버전을 더함
- [ ] `docs/environment.md`: 설치한 패키지와 유선 연결
- [x] `sw/host/qemu-7020/`: 가짜 보드, 빌드·실행 스크립트, README (Q1 A)

### 시험 방법

- [ ] PC: Python 3.6 문법 검사, 단위 시험(창 시험은 PC에 PyQt5가 없어 건너뜀)
- [ ] Orin: 표시기와 공통 모듈 단위 시험 전체. 앞서 한 번 실패한 `test_t8_second_client_while_streaming`은 원인을 따로 적음
- [ ] Orin: 합성 신호를 받아 톤의 주파수와 빠진 샘플 확인(USB, 유선)
- [ ] Nano: 이번에는 하지 않음. "Nano 미확인"으로 적음

### 되돌리는 방법

- 패키지: 새로 깐 21개의 이름을 적어 두고 `sudo apt-get remove`로 지운다(사용자 실행)
- 유선: `sudo nmcli connection delete sdr-static`(사용자 실행), PC 방화벽 규칙 삭제(사용자 실행)
- 코드: 커밋 단위로 되돌린다

### 승인

- **승인한 사람**: 사용자
- **승인일**: 2026-12-30 (01:08 무렵, "승인해주고". 가정 A-01, A-02 포함)
