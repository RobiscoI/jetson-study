# 구현 중 질문: stream-skeleton

<!-- 답은 각 질문의 [Answer]: 뒤에 적습니다. 대화에서 답해도 됩니다. -->

## 배경

승인된 계획(ADR-06, `design.md` 3.3)은 젯슨에 `python3-pyqtgraph`를 `sudo dpkg -i`로 설치하는 것이었다.
구현 중에 Ubuntu 18.04 저장소의 패키지 목록을 확인하니 이 방법으로는 설치가 끝나지 않는다.

| 확인한 것 | 값 | 근거 |
| --- | --- | --- |
| 패키지 | `python3-pyqtgraph_0.10.0-1_all.deb`, 453,398바이트 | `ports.ubuntu.com`의 bionic universe arm64 `Packages` 목록 |
| 의존 패키지 | `python3-pyqt4 \| python3-pyside`, `python3-scipy`, `python3-numpy` | 같은 목록의 `Depends` |
| 젯슨의 상태 | `python3-pyqt4`, `python3-pyside` 없음. `python3-scipy`, `python3-numpy`, `python3-pyqt5` 있음 | 2026-12-04, `dpkg-query` |
| 풀어서 쓰기 | `dpkg-deb -x`로 사용자 폴더에 풀면 PyQt5 5.10.1에서 불러와지고, 스펙트럼 창이 초당 20회 갱신됨 | 2026-12-04, `measurements.md` M3 |

`dpkg -i`는 실행해 보지 않았다(`sudo`는 사용자가 실행한다). 의존 패키지가 없으면 `dpkg`는 패키지를 "설정 안 됨" 상태로 남기고 오류를 낸다.

지금 젯슨의 `~/jetson-study/vendor/`에 받은 `.deb`와 풀어 놓은 폴더(3.2 MB)가 있다. 가능성을 확인하려고 둔 것이며, 지우려면 `rm -rf ~/jetson-study/vendor`를 실행하면 된다.

## Q1. 젯슨에서 pyqtgraph를 어떻게 쓸까요?

- A. 설치하지 않고 사용자 폴더에 풀어서 쓴다(지금 확인한 방법). `sudo`가 필요 없고 시스템 패키지를 바꾸지 않는다. 지울 때는 폴더만 지우면 된다. 대신 `apt`가 이 패키지를 알지 못하고, 표시기는 `run_viewer.sh`로 실행해야 경로가 잡힌다 (권장)
- B. `sudo dpkg -i --force-depends`로 설치한다. 시스템에 설치되지만 `apt`가 의존 관계가 깨졌다고 보고, 이후 `apt` 명령이 이 패키지를 지우거나 고치라고 요구할 수 있다
- C. `python3-pyqt4`와 그 의존 패키지(Qt4 라이브러리 여러 개)도 함께 받아 설치한다. 쓰지 않는 Qt4가 젯슨에 들어가고, 받아야 할 파일 수는 아직 세지 않았다
- X. 기타 (직접 작성)

[Answer]: A (2026-12-04, 대화에서 "A")
