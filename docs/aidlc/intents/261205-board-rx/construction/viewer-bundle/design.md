# 작업 단위 설계: viewer-bundle

- 상태: 3.1–3.3은 2026-12-07 01:22에 사용자의 사전 지시("오전 6시까지는 자동으로 권장 내용으로 진행해줘", 2026-12-06)에 따라 권장안으로 넘어감. **사용자가 보고 승인한 것이 아니다. 아침에 확인 필요**(아래 "승인 때 확인할 것"). 질문 파일은 없다(정할 것은 모두 권장안을 적고 아래에 모음). 3.4도 02:06에 같은 지시로 넘어감(사용자 확인 대기, [`measurements.md`](measurements.md))
- 묶음: B3. 관련 요구사항: FR-08, NFR-05. 결정: ADR-04
- 기대는 것: `viewer-preset`(`--preset board`). 표시기 코드(`iqviewer/`)는 이 단위에서 고치지 않는다.

## 3.1 기능 설계

### 동작

PC에서 스크립트 하나로 표시기 묶음(tar.gz)을 만들고, 젯슨의 빈 폴더에 풀어 주소 하나로 실행한다.

```text
PC:    python sw/jetson/iq-viewer/tools/make_bundle.py --deb <pyqtgraph .deb>
         →  build/iq-viewer-<커밋>.tar.gz   (커밋하지 않음)
젯슨:  tar xzf iq-viewer-<커밋>.tar.gz
       cd iq-viewer-<커밋>
       ./iq-viewer <주소>                    (= python3 -m iqviewer --preset board --host <주소> --start)
```

묶음 안의 파일(맨 위 폴더 `iq-viewer-<커밋>/`):

| 파일 | 내용 | 어디서 오는가 |
| --- | --- | --- |
| `iq-viewer` | 실행 스크립트(sh) | `sw/jetson/iq-viewer/bundle/iq-viewer` |
| `add-desktop-icon.sh` | 바탕화면 아이콘을 만든다(선택, `sudo` 없음) | `bundle/add-desktop-icon.sh` |
| `README.md` | 사용법, 지우는 방법, 들어 있는 것 | `bundle/README.md` |
| `iqviewer/*.py` | 표시기 | `sw/jetson/iq-viewer/iqviewer/` (시험과 `__pycache__`는 넣지 않음) |
| `sdrp/sdrp.py`, `sdrp/sdrp_udp.py` | 공통 모듈 | `sw/shared/sdrp/` (시험, 모의 보드는 넣지 않음) |
| `vendor/pyqtgraph/…` | pyqtgraph 0.10.0 (324개 파일, 고치지 않고 그대로. 예제 폴더 포함) | `.deb`의 `usr/lib/python3/dist-packages/pyqtgraph/` |
| `LICENSES/pyqtgraph-copyright.txt` | `.deb`에 든 저작권·라이선스 파일 그대로 | `.deb`의 `usr/share/doc/python3-pyqtgraph/copyright` |
| `LICENSES/README.md` | 출처(내려받은 주소), 버전, `.deb`의 SHA-256, 라이선스 이름 | 스크립트가 씀 |
| `VERSION` | 만든 커밋, 커밋하지 않은 변경이 있었는지, 만든 시각, 만든 도구 | 스크립트가 씀 |
| `MANIFEST.sha256` | 위 파일 전부(자기 자신 제외)의 SHA-256 목록 | 스크립트가 씀 |

실행 스크립트 `iq-viewer`:

| 실행 | 하는 일 |
| --- | --- |
| `./iq-viewer <주소>` | `python3 -m iqviewer --preset board --host <주소> --start` |
| `./iq-viewer <주소> <옵션…>` | 위에 옵션을 그대로 덧붙임(예: `--port 5001`, `--fs 5000000`, `--no-gui --duration 60`) |
| `./iq-viewer -<옵션>…` (첫 인수가 `-`로 시작) | 프리셋을 정하지 않고 표시기에 그대로 넘김(예: `./iq-viewer --start`는 SG용 기본값, `./iq-viewer --help`) |
| `./iq-viewer --verify` | `MANIFEST.sha256`으로 묶음의 파일을 검사하고 결과를 출력(`sha256sum -c`) |
| `./iq-viewer --version` | `VERSION`을 출력 |
| `./iq-viewer` (인수 없음) | 사용법을 출력하고 2로 끝남 |

- 스크립트는 자기 위치를 기준으로 `PYTHONPATH`(묶음 폴더와 `vendor/`), `SDRP_PATH`(`sdrp/`), `PYTHONIOENCODING=utf-8`을 정하고, `DISPLAY`가 없으면 `:0`으로 둔다(SSH에서 실행해도 젯슨 모니터에 뜸). 어느 폴더에서 불러도 된다.
- `add-desktop-icon.sh <주소>`: `~/Desktop/iq-viewer.desktop`을 만든다(이름 "IQ 표시기", `Exec=<묶음>/iq-viewer <주소>`). 지울 때는 그 파일을 지운다. 묶음 폴더를 옮기면 다시 실행한다.

`make_bundle.py`:

- 표준 라이브러리만 쓴다. `.deb`(ar 묶음)에서 `data.tar.xz`를 꺼내 필요한 파일만 읽는다. 풀기 전에 `.deb`의 SHA-256이 정해 둔 값(`e1552298…8626`, 작업 261203 ADR-06에서 승인한 파일)과 같은지 확인하고 다르면 만들지 않는다.
- `.deb`는 저장소에 없다(커밋하지 않음). `--deb`로 위치를 준다. 기본 위치는 `vendor/python3-pyqtgraph_0.10.0-1_all.deb`(저장소 최상위 기준, `.gitignore`에 있음).
- tar 안의 파일은 이름순, 소유자 0, 수정 시각은 커밋 시각, 실행 스크립트 두 개만 실행 권한(0755)이고 나머지는 0644다. gzip 머리의 시각을 0으로 둔다. 같은 커밋과 같은 `.deb`로 만들면 같은 파일이 나온다(`VERSION`의 만든 시각은 커밋 시각을 씀).
- 저장소의 파일은 작업 폴더에서 읽고, 텍스트 파일(`.py`, `.sh`, `.md`, 실행 스크립트)의 줄바꿈은 LF로 맞춰 넣는다. 이 저장소는 커밋에 LF로 들어가지만 Windows 작업 폴더에는 CRLF인 파일이 있다(확인함: `sw/shared/sdrp/sdrp.py`). 그래서 커밋한 내용과 묶음에 든 내용이 같아진다. 묶음을 만든 뒤 스크립트 두 개에 CR이 없는지 한 번 더 검사한다.
- 커밋하지 않은 변경이 묶음에 들어가는 파일에 있으면 이름에 `-dirty`를 붙이고 `VERSION`에 적는다.
- 끝나면 묶음의 경로, 크기, SHA-256, 파일 수를 출력한다.

### 입출력

| 신호·레지스터·함수 | 방향 | 폭·형식 | 설명 |
| --- | --- | --- | --- |
| `make_bundle.py --deb <파일> [--out <폴더>]` | 입력 | 명령줄 | 기본 출력 폴더 `build/` |
| `make_bundle.build(repo, deb, out)` | 함수 | → 묶음 경로 | 시험이 직접 부름 |
| `iq-viewer-<커밋>[-dirty].tar.gz` | 출력 | tar.gz | 묶음 |
| `./iq-viewer <주소> [옵션…]` | 입력 | 명령줄(젯슨) | 위 표 |

### 상태와 제어

- 통신 형식과 표시기 코드는 바꾸지 않는다. 영향받는 다른 프로그램은 없다.
- 기존 실행 방법(`run_viewer.sh`, `/jetson-run`으로 폴더를 옮김)은 그대로 둔다. 측정 절차는 계속 그 길을 쓴다.

## 3.2 비기능 설계

| 항목 | 목표 | 설계 방법 |
| --- | --- | --- |
| 풀고 실행하기 (NFR-05) | 명령 세 줄 이하: `tar xzf`, `cd`, `./iq-viewer <주소>` | 실행 스크립트가 경로를 스스로 정함 |
| 젯슨에 필요한 것 (NFR-05) | Python 3.6.9, numpy, PyQt5(이미 있음)와 `sh`, `tar`, `sha256sum`뿐. 인터넷, `sudo`, `pip` 없음 | pyqtgraph를 묶음에 넣음 |
| 지우기 (FR-08 (3)) | 묶음 폴더 삭제 하나. 묶음은 폴더 밖에 아무것도 쓰지 않는다(아이콘 스크립트를 쓴 경우 그 파일 하나만 예외) | — |
| 크기 | 목표 없음. 측정해 기록 | — |
| 외부 코드 표기 (FR-08 (4)) | pyqtgraph의 출처, 버전, 라이선스(MIT. 안에 든 `util/colorama`는 BSD-3-clause. `.deb`의 `copyright` 파일을 읽음), `.deb`의 해시를 묶음의 `LICENSES/`와 묶음 README, 저장소의 표시기 README에 적음 | `.deb`의 `copyright` 파일을 그대로 넣음 |
| 재현 | 같은 커밋 + 같은 `.deb` → 같은 SHA-256 | 위 "make_bundle.py" |

## 3.3 구현 계획

<!-- 이 절이 승인되기 전에는 코드를 작성하지 않습니다. -->

### 바꿀 파일

- [x] `sw/jetson/iq-viewer/tools/make_bundle.py` (새 파일)
- [x] `sw/jetson/iq-viewer/bundle/iq-viewer`, `bundle/add-desktop-icon.sh`, `bundle/README.md` (새 파일. 구현에서 `bundle/run_iqviewer.py`를 더함)
- [x] `sw/jetson/iq-viewer/tests/test_bundle.py` (새 파일)
- [x] `sw/jetson/iq-viewer/README.md`: "묶음으로 쓰기" 절
- [x] (고치지 않음: 이미 `* text=auto eol=lf`가 있음) `.gitattributes`: `sw/jetson/iq-viewer/bundle/*`와 `*.sh`를 LF로 고정(지금 설정을 보고 필요할 때만)
- [x] `docs/aidlc/intents/261205-board-rx/construction/viewer-bundle/measurements.md`
- 고치지 않는 것: `iqviewer/`, `run_viewer.sh`, `sw/shared/sdrp/`.

### 구현 순서

1. `.deb`를 PC에 둔다: 젯슨의 `~/jetson-study/vendor/`에 있는 파일을 `scp`로 가져와 해시를 확인한다(인터넷을 쓰지 않음). 2026-12-07 01:19에 가져왔고 SHA-256이 `e1552298…8626`으로 같다(453,398바이트, PC의 `vendor/`, 커밋하지 않음). 안에 pyqtgraph 파일 324개(2.4 MB, 예제 포함)와 `copyright` 파일이 있다.
2. `make_bundle.py`와 묶음에 넣을 파일 세 개, 단위 시험(B1–B7).
3. PC에서 묶음을 만들고 내용을 확인한다(B8).
4. 젯슨의 빈 폴더(`~/iq-viewer-test/`)에 풀어 확인한다(B9–B12). 화면 확인에는 PC의 흉내 서버를 쓴다(USB 네트워크, 포트 5000. 시작 전에 다른 세션에 알림).
5. `result-reviewer`로 기록을 검토하고 README를 쓴다.

### 시험 방법

단위 시험(PC와 젯슨, `python -m unittest discover -s sw/jetson/iq-viewer/tests`). `.deb`가 없으면 `.deb`가 필요한 시험은 건너뛰고 그 사실을 출력한다. 가짜 `.deb`(시험이 만든 작은 ar 묶음)로 도는 시험은 늘 돈다.

| 번호 | 시험 | 합격 기준 |
| --- | --- | --- |
| B1 | 가짜 `.deb`로 묶음을 만듦 | 위 표의 파일이 모두 있고 시험·`__pycache__`·모의 보드는 없다 |
| B2 | `MANIFEST.sha256` | 묶음의 모든 파일(자기 자신 제외)이 한 줄씩 있고 해시가 맞다 |
| B3 | `VERSION` | 커밋, 변경 여부, 시각이 있다. 변경이 있으면 이름과 `VERSION`에 `dirty` |
| B4 | 두 번 만듦 | 두 파일의 SHA-256이 같다 |
| B5 | 해시가 다른 `.deb` | 만들지 않고 이유를 출력, 0이 아닌 값으로 끝남 |
| B6 | 권한과 줄바꿈 | 실행 스크립트 두 개가 0755, 나머지 0644. 스크립트에 CR 없음 |
| B7 | 실행 스크립트의 인수 해석(`sh`가 있을 때. `python3` 자리에 인수를 적는 가짜를 둠) | 위 "실행 스크립트" 표의 여섯 경우. `PYTHONPATH`, `SDRP_PATH`가 묶음 안을 가리킴 |
| B8 | 실제 `.deb`로 PC에서 만듦 | 만들어지고 크기, 파일 수, SHA-256을 기록. `vendor/pyqtgraph/__init__.py`의 버전이 0.10.0 |

젯슨 확인(젯슨, 합성 입력, USB 네트워크):

| 번호 | 내용 | 합격 기준 |
| --- | --- | --- |
| B9 | 빈 폴더에 `tar xzf` 뒤 `./iq-viewer --verify` | 모든 파일 OK. 실행 권한이 있다 |
| B10 | `./iq-viewer <PC 주소> --duration 30 --screenshot …` (서버: PC의 `fw_board.py`) | 명령 세 줄로 창이 뜨고 수신. 끊김 0, 톤 +160 kHz, −6.0 dBFS ± 0.5 dB. `~/jetson-study/`의 파일을 쓰지 않았음을 불러온 모듈의 경로로 확인(`PYTHONPATH`를 비운 새 접속에서 실행) |
| B11 | `./iq-viewer <PC 주소> --no-gui --duration 10` | 받은 샘플률이 2.56 MS/s ± 1%, 끝낸 값 0 |
| B12 | `add-desktop-icon.sh <주소>` 뒤 파일 내용 확인, 묶음 폴더 삭제 | `.desktop` 파일의 `Exec`가 묶음을 가리킴. 폴더를 지운 뒤 남는 것은 그 파일 하나(지움) |

### 가정

| ID | 내용 |
| --- | --- |
| U-01 | 젯슨의 바탕화면 폴더는 `~/Desktop`이고 LXDE가 `.desktop` 파일을 아이콘으로 보인다. 아이콘을 눌러 실행되는지는 사람이 눌러 봐야 한다(이 단위에서는 파일 내용까지만 확인하고, 누르는 확인은 사용자에게 남김) |
| U-02 | 묶음은 젯슨(Ubuntu 18.04, Python 3.6.9, PyQt5 5.10.1, numpy 1.13.3)에서만 확인한다. 다른 장비에서의 동작은 보지 않는다 |

### 승인 때 확인할 것 (AI 도우미가 정한 것)

- 묶음에 넣을 파일의 원본을 `sw/jetson/iq-viewer/bundle/`에 두는 것.
- 첫 인수가 `-`로 시작하면 프리셋 없이 그대로 넘기는 것(SG용으로도 같은 묶음을 쓰기 위해).
- `--verify`, `--version`을 실행 스크립트에 넣는 것.
- 바탕화면 아이콘은 파일을 만드는 데까지만 확인하고, 눌러 보는 확인은 사용자에게 남기는 것.
