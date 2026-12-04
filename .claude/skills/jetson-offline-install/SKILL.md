---
name: jetson-offline-install
description: 인터넷이 없는 젯슨(Ubuntu 18.04, arm64)에 패키지를 PC에서 받아 옮겨 설치하는 절차입니다. 젯슨에 없는 Python 패키지나 도구가 필요할 때 사용합니다.
---

# 젯슨에 패키지 옮겨 설치하기

젯슨에는 인터넷과 pip가 없습니다. Ubuntu 18.04(bionic)의 `.deb` 파일을 PC에서 받아 `scp`로 옮기고, 사용자가 `dpkg`로 설치합니다.

## 먼저 확인할 것

- **승인된 패키지인가.** 젯슨에 새로 설치하는 패키지는 설계 결정(ADR)으로 승인받은 것만 설치합니다. 승인이 없으면 멈추고 사용자에게 묻습니다.
- **이미 있는가.** `ssh <대상> "dpkg -s <패키지> 2>/dev/null | grep -E '^(Status|Version)'"`
- **apt로 받을 수 있는 것인가.** pip 전용 패키지는 이 절차로 설치하지 않습니다. 시스템 Python에 `pip install`을 하지 않습니다.

## 절차

1. 패키지와 의존 패키지를 찾습니다. `ports.ubuntu.com`은 arm64용 Ubuntu 저장소입니다.

   - 아키텍처와 무관한 패키지(`_all.deb`, 순수 Python)는 `archive.ubuntu.com`과 `ports.ubuntu.com`에 같은 파일이 있습니다.
   - arm64용(`_arm64.deb`)은 반드시 `ports.ubuntu.com`에서 받습니다. PC용(`_amd64.deb`)은 젯슨에서 돌지 않습니다.
   - 버전과 의존 패키지는 `packages.ubuntu.com/bionic/<패키지>` 또는 저장소의 `Packages.gz`에서 확인합니다. 기억에 의존하지 않습니다.

2. 의존 패키지가 젯슨에 있는지 확인합니다.

   ```bash
   ssh <대상> "dpkg -s <의존 패키지 1> <의존 패키지 2> 2>&1 | grep -E '^(Package|Status|Version)|not installed'"
   ```

   의존 관계에 `A | B`처럼 고를 수 있는 것이 있으면 그중 하나가 있어야 합니다. 젯슨에 있는 다른 패키지(예: PyQt5)로 실제로는 동작하더라도 목록에 없으면 `dpkg -i`는 끝나지 않습니다(`python3-pyqtgraph` 0.10.0이 그렇습니다, 2026-12-04).
   이럴 때는 `--force-depends`를 쓰지 말고 멈춰서 사용자에게 묻습니다. 순수 Python 패키지(`_all.deb`)라면 `dpkg-deb -x <파일> ~/jetson-study/vendor/<이름>`으로 사용자 폴더에 풀어 `PYTHONPATH`로 쓰는 방법이 있습니다(`sudo` 없음, 시스템 패키지를 바꾸지 않음).

   없는 것이 있으면 그것도 함께 받습니다. 의존 패키지가 다섯 개를 넘거나 시스템 라이브러리(libc, Qt, NVIDIA 패키지)를 바꾸게 되면 멈추고 사용자와 상의합니다.

3. PC에서 받아 해시를 확인합니다. 받은 파일은 저장소 밖이나 `output/`(커밋하지 않음)에 둡니다.

   ```bash
   mkdir -p output/deb && cd output/deb
   curl -fLO <.deb 주소>
   sha256sum *.deb        # 저장소의 Packages 파일에 적힌 SHA256과 비교
   ```

4. 젯슨으로 옮깁니다.

   ```bash
   ssh <대상> 'mkdir -p ~/jetson-study/deb' && scp output/deb/*.deb <대상>:~/jetson-study/deb/
   ```

5. 설치는 사용자가 직접 합니다. 아래 명령을 안내합니다(AI 도우미는 실행하지 않음).

   ```powershell
   ssh -t <대상> "sudo dpkg -i ~/jetson-study/deb/<파일>.deb"
   ```

   `dpkg`는 빠진 의존 패키지를 스스로 받지 않습니다. 오류가 나면 출력에 나온 패키지를 2번부터 다시 진행합니다. `sudo apt -f install`은 인터넷이 없어 쓸 수 없습니다.

6. 설치를 확인합니다.

   ```bash
   ssh <대상> "dpkg -s <패키지> | grep -E '^(Status|Version)'; python3 -c 'import <모듈>; print(<모듈>.__version__)'"
   ```

## 기록

작업 기록(`operation/deployment.md` 또는 해당 단위의 `measurements.md`)에 아래를 적습니다.

- 패키지 이름, 버전, 받은 주소, SHA256
- 함께 설치한 의존 패키지
- 설치한 날짜와 설치 후 확인한 출력
- 되돌리는 방법: `sudo dpkg -r <패키지>` (사용자가 실행)

`.deb` 파일은 커밋하지 않습니다(`.gitignore`에 있음).

## 하지 않는 것

- 젯슨에서 `apt upgrade`, `apt full-upgrade`를 실행하지 않습니다. 부트로더(QSPI)가 바뀔 수 있습니다.
- 다른 Ubuntu 버전(20.04 이상)의 `.deb`를 설치하지 않습니다.
