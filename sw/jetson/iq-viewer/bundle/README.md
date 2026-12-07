# IQ 표시기 묶음

젯슨 나노(Ubuntu 18.04, Python 3.6.9, numpy, PyQt5)에서 SDR ICD v1.0 보드의 IQ를 받아 그래프로 보이는 프로그램입니다.
인터넷, `sudo`, `pip` 없이 이 폴더만으로 실행합니다. 만든 커밋과 든 것은 `VERSION`에 있습니다.

## 쓰기

```bash
tar xzf iq-viewer-<커밋>.tar.gz
cd iq-viewer-<커밋>
./iq-viewer <보드 주소>              # 예: ./iq-viewer 192.168.10.2
```

- `./iq-viewer <주소>`는 보드 조건(샘플률 2.56 MS/s, 대역폭 2 MHz, 0 dBFS 기준 2048, TCP 5000, RX1)으로 창을 띄우고 바로 받습니다. 표시기의 `--preset board --host <주소> --start`와 같습니다.
- 뒤에 표시기 옵션을 더 줄 수 있습니다: `./iq-viewer <주소> --fc 2400000000 --gain-mode 1 --graphs spectrum,waterfall`
- 첫 인수가 `-`로 시작하면 프리셋 없이 표시기에 그대로 넘깁니다: `./iq-viewer --start`(PC의 SG용 기본값), `./iq-viewer --help`(옵션 전체).
- SSH로 접속해 실행해도 창은 젯슨에 연결된 모니터에 뜹니다(데스크톱에 로그인돼 있어야 합니다).
- `./iq-viewer --verify`: 파일이 묶음을 만들 때와 같은지 검사합니다. `./iq-viewer --version`: `VERSION`을 보입니다.
- 보드 조건의 값은 팀 문서와 펌웨어 소스에서 읽은 것이고 보드에서 확인한 값이 아닙니다.

바탕화면 아이콘(선택): `./add-desktop-icon.sh <주소>`가 `~/Desktop/iq-viewer.desktop`을 만듭니다. 묶음 폴더를 옮기면 다시 실행합니다.

## 지우기

이 폴더를 지웁니다. 아이콘을 만들었으면 `~/Desktop/iq-viewer.desktop`도 지웁니다.
묶음은 이 폴더 밖에 아무것도 설치하지 않습니다. 실행하면 이 폴더 안에 `__pycache__` 폴더가 생깁니다.

## 든 것

| 파일 | 내용 |
| --- | --- |
| `iq-viewer`, `run_iqviewer.py` | 실행 스크립트 |
| `iqviewer/` | 표시기 |
| `sdrp/` | 통신 형식 모듈(`sdrp.py`, `sdrp_udp.py`) |
| `vendor/pyqtgraph/` | 그래프 라이브러리 pyqtgraph 0.10.0 (다른 사람이 만든 코드, 고치지 않음) |
| `LICENSES/` | pyqtgraph의 출처, 버전, 라이선스 |
| `add-desktop-icon.sh` | 바탕화면 아이콘 만들기(선택) |
| `VERSION`, `MANIFEST.sha256` | 만든 커밋, 파일 해시 목록 |

상태 줄과 화면의 뜻, 옵션 전체는 저장소의 `sw/jetson/iq-viewer/README.md`에 있습니다.
