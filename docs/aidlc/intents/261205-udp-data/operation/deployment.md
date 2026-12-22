# 젯슨 적용: DATA를 UDP로도 받기 (4.1)

- 기록일: 2026-12-23
- 상태: **적용함(2026-12-23 01:20–01:22). 사용자의 사전 지시("새벽 6시까지 권장안으로 알아서 진행해줘")로 진행했고 사용자 확인 전이다.**
- 절차의 바탕: [`../construction/tools/README.md`](../construction/tools/README.md)의 "4.1 젯슨 적용 (초안)". 이 문서가 그 초안을 확정한 기록이다.
- SG(MATLAB)는 PC의 저장소 폴더에서 그대로 실행하므로 따로 적용하지 않는다.

## 무엇을 옮겼나

| 항목 | 내용 |
| --- | --- |
| 옮긴 커밋 | `7b00edf`(2026-12-23). `git archive 7b00edf sw/jetson/iq-viewer sw/shared/sdrp sw/shared/test-vectors`로 PC의 임시 폴더에 푼 것(파일 46개: 표시기 24, `sdrp` 11, 시험 벡터 11. `__pycache__` 없음) |
| 옮긴 곳 | 젯슨 `~/jetson-study/sw/jetson/iq-viewer`, `~/jetson-study/sw/shared/sdrp`, `~/jetson-study/sw/shared/test-vectors` |
| 전에 있던 것 | 표시기 18개 파일(가장 새 파일 2026-12-07 01:05), `sdrp` 11개(2026-12-07 01:05), 시험 벡터 11개(2026-12-05 23:24). 어느 커밋의 것인지는 젯슨에 남아 있지 않아 확인하지 못했다(젯슨의 사본은 git 저장소가 아님) |
| 설치한 패키지 | 없음. 젯슨의 Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1과 사용자 폴더의 pyqtgraph 0.10.0(`~/jetson-study/vendor/python3-pyqtgraph`)을 그대로 쓴다 |
| 젯슨 시스템 설정 | 바꾸지 않음. `rmem_max` 212,992(01:20:26, 01:22:30에 읽음), `eth0`에 IPv4 주소 없음 |

3.5에서 시험한 코드(`b01e139`, 실제 연결 확인은 `0ef749b`)와 다른 점: 그 뒤 작업 261205-board-rx가 표시기와 `sdrp`를 고쳤다(`viewer-fault`: 보드가 장애로 전송을 끝낼 때의 표시와 START 거절 글자, `viewer-axis`: 워터폴을 끈 화면의 스펙트럼 가로축, `fw_board.py`의 `--backlog-log`와 주석. `git diff --stat 0ef749b 7b00edf -- sw/jetson/iq-viewer sw/shared/sdrp sw/shared/test-vectors`로 12개 파일, 469줄 더하고 62줄 뺌). 이 작업의 UDP 수신 경로(`client.py`)도 그 변경에 들어 있다. 4.2는 이 판으로 잰다.

## 수행 절차

실행 위치: PC(RTX 노트북, Git Bash)에서 SSH로 젯슨(Jetson Nano 2GB, L4T R32.7.1)에. 젯슨과 포트 5000은 같은 PC의 다른 세션(board-rx)과 번갈아 쓰며, 그 세션이 비웠다고 알린 뒤(01:19) 시작했다.

1. 젯슨 상태 읽기(01:20:26): available 1,223 MB, `rmem_max` 212,992, 표시기·시험 프로세스 없음, `~/jetson-study/backup` 없음. 00:35의 `/jetson-preflight`(시각 차 1초 안, NTP 동기) 뒤 다시 켜지 않았다.
2. PC: 위 `git archive`를 임시 폴더에 풀고 해시 목록을 만들었다(`output/run-103/pc.sha`).
3. 젯슨(01:20:36): 지금 폴더를 옮겨 두었다. `~/jetson-study/backup/261223-iq-viewer`, `261223-sdrp`, `261223-test-vectors`.
4. PC → 젯슨: 세 폴더를 `tar`로 묶어 SSH로 보내 `~/jetson-study/`의 같은 상대경로에 풀었다(초안의 `scp -r` 대신. 옮긴 파일은 같다).
5. 해시 비교: 젯슨에서 뜬 목록(`output/run-103/jetson.sha`)과 PC의 목록이 46개 모두 같다. PC의 `sha256sum`이 해시와 이름 사이에 `*`를 넣어, 그 글자만 고쳐 비교했다.
6. 젯슨에서 단위 시험 전체(01:20:52–01:22:21, `output/run-103/`). 끝난 뒤 시험이 만든 `__pycache__`를 지웠다.

## 시험 결과

- 실행 위치: **젯슨**(Python 3.6.9, numpy 1.13.3, 전원 모드 MAXN). 입력은 **합성**(시험 안의 바이트열과 신호, 시험 벡터). 실제 SDR은 쓰지 않았다.
- 소스: `7b00edf`(해시 46개 같음).
- 젯슨: available 1,223 MB(시작 전)·1,223 MB(끝), 끝난 뒤 온도 AO-therm 49.5 °C, CPU-therm 41.5 °C(`temp.txt`. PMIC-Die 고정값은 뺌).

| 시험 | 조건 | 예상(기준) | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| 공유 통신 형식 | `python3 -m unittest discover -s sw/shared/sdrp/tests -v` | 모두 통과 | 59개 실행, 59개 통과, 12.7 s(`sdrp-tests.log`) | 통과 | |
| 표시기 | `QT_QPA_PLATFORM=offscreen PYTHONPATH=<사용자 폴더의 pyqtgraph> python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v` | 모두 통과(환경 때문에 건너뛰는 것은 이유를 적음) | 230개 실행, 229개 통과, 1개 건너뜀, 74.0 s(`viewer-tests.log`) | 통과 | 건너뛴 것은 `test_preset`의 B3("git이 있는 저장소에서는 커밋과 시각을 git에서 읽는다"). 젯슨의 사본이 git 저장소가 아니라서다 |

참고: board-rx 세션이 같은 커밋을 젯슨의 다른 폴더(`output/run-101` 아래)에서 01:19 무렵 돌린 결과는 표시기 230개 중 228 통과·2 건너뜀, `sdrp` 59개 통과라고 알려 왔다(그 세션의 기록). 건너뜀이 하나 더 많은 것은 그 폴더에 `.deb`가 없어서라고 한다.

## 되돌리는 방법

젯슨에서 새 폴더를 치우고 옮겨 둔 폴더를 제자리로 되돌린다.

```bash
cd ~/jetson-study
mv sw/jetson/iq-viewer backup/261223-iq-viewer-new && mv backup/261223-iq-viewer sw/jetson/iq-viewer
mv sw/shared/sdrp backup/261223-sdrp-new && mv backup/261223-sdrp sw/shared/sdrp
mv sw/shared/test-vectors backup/261223-test-vectors-new && mv backup/261223-test-vectors sw/shared/test-vectors
```

UDP 모드는 실험 기능이고 기본값은 TCP다. 표시기를 `--transport` 없이 실행하면 지금까지와 같이 TCP로 받는다(FR-23).

## 남은 것과 알아 둘 것

- PC의 `tar`로 옮겨 젯슨의 `run_viewer.sh`에 실행 권한이 붙었다(저장소에서는 일반 파일). `sh run_viewer.sh`로 부르므로 동작은 같다.
- 젯슨의 `~/jetson-study/sw`는 이 작업과 board-rx 작업이 함께 쓴다. board-rx 세션은 이 폴더를 바꾸지 않고 `output/run-101`, `run-102` 아래의 묶음만 쓴다고 알려 왔다(01:16–01:19 사이의 메시지).
- 실제 연결(SG ↔ 표시기)은 이 단계에서 다시 보지 않았다. 4.2에서 이 판으로 잰다.
