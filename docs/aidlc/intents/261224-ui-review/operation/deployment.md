# 젯슨 적용: 고친 표시기 (4.1)

- 기록일: 2026-12-25
- 상태: **적용함(2026-12-25 09:52–09:56). 사용자 지시 "승인. 젯슨에도 지금 옮겨줘"(09:5x)로 진행했다.**
- 절차의 바탕: 작업 261205-udp-data의 [`operation/deployment.md`](../../261205-udp-data/operation/deployment.md)(2026-12-23)와 같은 순서다.
- SG(MATLAB)는 PC의 저장소 폴더에서 그대로 실행하므로 따로 적용하지 않는다. `sg.exe`는 다시 빌드하지 않았다(창 크기 고침 `7608b4f`는 실행 파일에 아직 없다).

## 무엇을 옮겼나

| 항목 | 내용 |
| --- | --- |
| 옮긴 커밋 | `1d3456a`(2026-12-25). `git archive HEAD sw/jetson/iq-viewer sw/shared/sdrp sw/shared/test-vectors`로 PC에 푼 것(파일 46개). 표시기 파일은 3.5에서 시험한 `5043ebe`와 같고(`git diff 5043ebe 1d3456a -- sw/jetson sw/shared`가 비어 있음), `sw/shared`는 젯슨에 있던 `7b00edf`와 같아 옮기지 않고 해시만 비교했다 |
| 옮긴 곳 | 젯슨 `~/jetson-study/sw/jetson/iq-viewer` |
| 전에 있던 것 | `7b00edf`의 표시기(2026-12-23에 옮긴 것). `~/jetson-study/backup/261225-iq-viewer`로 옮겨 두었다 |
| 묶음 | PC에서 `python sw/jetson/iq-viewer/tools/make_bundle.py`로 만든 `iq-viewer-1d3456a.tar.gz`(637,629바이트, 파일 342개, SHA-256 `703829f1…02ddda`, 작업 폴더에 커밋 안 된 변경 없음). 젯슨의 `~/jetson-study/output/run-117/d/`에 두고 풀었다. 앞선 묶음 `iq-viewer-f9696d6`(`output/run-101/d/`, board-rx 작업의 것)은 그대로 두었다 |
| 설치한 패키지 | 없음. 젯슨의 Python 3.6.9, numpy, PyQt5와 사용자 폴더의 pyqtgraph 0.10.0(`~/jetson-study/vendor/python3-pyqtgraph`)을 그대로 쓴다 |
| 젯슨 시스템 설정 | 바꾸지 않음. `rmem_max` 212,992(09:52, 09:56에 읽음). 관리자 권한 명령은 쓰지 않았다 |

## 수행 절차

실행 위치: PC(RTX 노트북, Git Bash)에서 SSH로 젯슨(Jetson Nano 2GB, L4T R32.7.1)에.

1. 젯슨 상태 확인(09:52:15, `/jetson-preflight`의 항목): PC와 시각 차이 1초, NTP 동기, available 1,075 MB, 전원 모드 MAXN, 표시기 프로세스 0, 포트 5000 LISTEN 0.
2. PC: 위 `git archive`를 풀고 해시 목록을 만들었다(`output/run-117/deploy/pc.sha`). 묶음을 만들었다.
3. 젯슨(09:52:38): `sw/jetson/iq-viewer`를 `backup/261225-iq-viewer`로 옮기고, 새 폴더를 `tar`로 묶어 SSH로 보내 같은 자리에 풀었다.
4. 해시 비교: 젯슨의 `sw/` 아래 파일 46개의 목록(`jetson.sha`)이 PC의 목록과 모두 같다.
5. 묶음: `scp`로 옮겨 풀고 `./iq-viewer --verify`(파일 341개 확인, 모두 맞음), `./iq-viewer --version`(commit `1d3456a`, dirty: no).
6. 젯슨에서 단위 시험 전체(09:52:48–09:54:22). 끝난 뒤 시험이 만든 `__pycache__`를 지웠다.
7. PC에서 SG를 띄우고(09:55:01 준비) 젯슨 화면에 설치된 표시기와 묶음을 20초씩 띄워 실제로 받았다. SG를 `quit`으로 끝냈다(09:56).

## 시험 결과

- 실행 위치: **젯슨**(Jetson Nano 2GB, Python 3.6.9, 전원 모드 MAXN). 단위 시험의 입력은 **합성**(시험 안의 바이트열과 신호, 시험 벡터), 받아 보기의 입력은 PC의 SG가 만든 **합성** 신호(CW, RF 915.1 MHz, −10 dBFS, 1 MS/s 1채널 TCP, USB 네트워크). 실제 SDR은 쓰지 않았다.
- 소스: `1d3456a`(해시 46개 같음).
- 젯슨: available 1,075 MB(시작 전), 1,078 MB(단위 시험 뒤), 1,095 MB(끝). CPU 온도(`CPU-therm`) 단위 시험 뒤 44.0 °C, 끝 42.5 °C. 시작 전 온도는 읽지 않았다(관측 못 함).

| 시험 | 조건 | 예상(기준) | 결과 | 판정 |
| --- | --- | --- | --- | --- |
| 공유 통신 형식 | `python3 -m unittest discover -s sw/shared/sdrp/tests -v` | 모두 통과 | 59개 실행, 59개 통과, 12.6 s(`sdrp-tests.log`) | 통과 |
| 표시기 | `QT_QPA_PLATFORM=offscreen PYTHONPATH=<사용자 폴더의 pyqtgraph> python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v` | 모두 통과(환경 때문에 건너뛰는 것은 이유를 적음) | 249개 실행, 248개 통과, 1개 건너뜀, 78.9 s(`viewer-tests.log`). 건너뛴 것은 `test_preset`의 B3(젯슨의 사본이 git 저장소가 아님). 3.5에서 건너뛴 "실제 pyqtgraph `.deb`" 시험은 여기서는 통과했다 | 통과 |
| 설치된 표시기로 받기 | `sh ~/jetson-study/sw/jetson/iq-viewer/run_viewer.sh --start --duration 20`(09:55:11–09:55:31) | 받고 스스로 끝남, 손실 0 | 끝난 상태 "정지", 접속 1회, 받은 샘플 19,951,616, 빠진 샘플 0, 초당 그리기 중앙값 20.0회, 표준 오류 출력 0바이트(`installed.out`, `installed.png`) | 통과 |
| 묶음으로 받기 | `./iq-viewer --start --duration 20`(09:55:36–09:55:55) | 같음 | 끝난 상태 "정지", 접속 1회, 받은 샘플 19,406,848, 빠진 샘플 0, 초당 그리기 중앙값 20.0회, 표준 오류 출력 0바이트(`bundle.out`). 화면 사진 `bundle.png`에 초록 상태 줄 `수신 중 · TCP · 1,006,723 샘플/s · 손실 0 · 그리기 20.0회/s` | 통과 |

받아 보기는 20초씩 한 번이고 동작 확인이다. 그리기 횟수의 비교 측정은 `construction/build-and-test.md`에 있다. 결과 파일은 PC의 `output/run-117/deploy/`와 젯슨의 `~/jetson-study/output/run-117/d/`에 있고 커밋하지 않았다.

## 되돌리는 방법

젯슨에서 새 폴더를 치우고 옮겨 둔 폴더를 제자리로 되돌린다.

```bash
cd ~/jetson-study
mv sw/jetson/iq-viewer backup/261225-iq-viewer-new && mv backup/261225-iq-viewer sw/jetson/iq-viewer
```

묶음은 `output/run-117/d/iq-viewer-1d3456a` 폴더를 지우면 된다. 앞선 묶음(`output/run-101/d/iq-viewer-f9696d6`)은 그대로 있다.

## 남은 것과 알아 둘 것

- 받아 보기 뒤 젯슨의 `sw/jetson/iq-viewer` 아래에 `__pycache__` 폴더가 다시 생겼다(실행하면 생기는 것. 지우지 않았다).
- 바탕화면 아이콘은 만들지 않았다(전에도 없었다. 묶음의 `add-desktop-icon.sh <주소>`로 만들 수 있다).
- board-rx 작업의 문서(`docs/board-hookup.md`, `jetson-lan/measurements.md`)는 묶음 `iq-viewer-f9696d6`으로 잰 기록이라 그대로 맞다. 새 묶음으로 다시 재지 않았다.
- 사람이 젯슨 화면 앞에서 본 확인은 아직 없다. Jetson Orin Nano Super에는 옮기지 않았다.
