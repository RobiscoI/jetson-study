# SDR ICD v1.0 공통 모듈과 참조 구현 (SDRP)

PC와 젯슨이 함께 쓰는 Python 코드와 시험 벡터입니다. 통신 형식은 팀 SDR ICD v1.0([옮겨 적은 내용](../../../docs/references/sdr-icd-v1.0.md))입니다.

| 파일 | 내용 | 쓰는 곳 |
| --- | --- | --- |
| `sdrp.py` | ICD 메시지를 만들고 읽는 공통 모듈 | 젯슨 표시기(`sw/jetson/iq-viewer/`), 시험 |
| `board_sim.py` | 모의 보드. 합성 톤(RX1 +fs/16 진폭 1000, RX2 −fs/8 진폭 500)을 보냄 | MATLAB 없이 표시기를 시험 |
| `pc_client.py` | 클라이언트. CONFIG → START → DATA 수신 → 순서·연속성·크기 검사 | 표시기 없이 MATLAB 가상 보드를 시험 |
| `vectors/packet_vectors.json` | 패킷 시험 벡터 | MATLAB과 Python의 단위 시험 |
| `tests/test_vectors.py` | 시험 벡터와 `sdrp.py`의 일치 확인 | - |

## 출처

`sdrp.py`, `board_sim.py`, `pc_client.py`는 개인 교재 저장소 `wireless-dsp-learning-hub`의 `jetson/labs/sdrp/python/`에서 **고치지 않고** 가져왔습니다.

| 항목 | 값 |
| --- | --- |
| 가져온 커밋 | `ae5216b5f33d76c1b1614ac4b7832665904fb9f1` (2026-12-01) |
| 가져온 날 | 2026-12-04 |
| 라이선스 | 그 저장소에 LICENSE 파일이 없다. 저장소 주인이 이 저장소의 주인과 같다 |
| 원본의 검증 범위 | Windows Python 3.12.10과 WSL Ubuntu 18.04 Python 3.6.9에서 통합시험 통과(2026-12-01, 원본 README 기준). 젯슨과 실제 보드는 미확인 |

| 파일 | SHA-256 |
| --- | --- |
| `sdrp.py` | `890fe0bc83d3b22549490906f00c7aaec26959d4b09923a2707374b17b2a7702` |
| `board_sim.py` | `d719b7d449d7ac50861c325f5e8007c7c7dac345868d971d7ded023ea2fa4d0d` |
| `pc_client.py` | `ca0df5f59ea824e6779f36a500187e5a26498505b3ba60f86e01822ecaa5c96c` |

이 세 파일은 여기서 고치지 않습니다. 고칠 일이 생기면 원본 저장소에서 고치고 다시 가져옵니다.
해시는 줄바꿈이 LF인 원본 기준입니다(이 저장소는 `.gitattributes`로 LF를 유지합니다).

## 실행

저장소 최상위에서 실행합니다. Python 3.6 이상의 표준 라이브러리만 씁니다.

```bash
python -m unittest discover -s sw/shared/sdrp/tests -v      # 시험 벡터 확인
python sw/shared/sdrp/board_sim.py --bind 127.0.0.1         # 모의 보드
python sw/shared/sdrp/pc_client.py --host 127.0.0.1 --blocks 4 --expect-sim --output output/sdrp
```

- `pc_client.py`는 받은 I/Q를 `--output` 폴더의 `capture.cs16`에 저장합니다. `output/`은 커밋하지 않습니다.
- `--expect-sim`은 모의 보드의 톤을 기대하는 검사입니다. MATLAB 가상 보드를 시험할 때는 빼고 씁니다.

## ICD에서 확인이 필요한 것

`magic`의 전송 바이트와 ICD가 정하지 않은 상황의 처리는 [`docs/interface.md`](../../../docs/interface.md)와 ICD 요약 문서에 적었습니다. 실제 보드에 연결하기 전에 ICD 작성자에게 확인합니다.
