# SDR ICD v1.0 공통 모듈과 참조 구현 (SDRP)

PC와 젯슨이 함께 쓰는 Python 코드와 시험 벡터입니다. 통신 형식은 팀 SDR ICD v1.0([옮겨 적은 내용](../../../docs/references/sdr-icd-v1.0.md))입니다.

| 파일 | 내용 | 쓰는 곳 |
| --- | --- | --- |
| `sdrp.py` | ICD 메시지를 만들고 읽는 공통 모듈 | 젯슨 표시기(`sw/jetson/iq-viewer/`), 시험 |
| `board_sim.py` | 모의 보드. 합성 톤(RX1 +fs/16 진폭 1000, RX2 −fs/8 진폭 500)을 보냄 | MATLAB 없이 표시기를 시험 |
| `pc_client.py` | 클라이언트. CONFIG → START → DATA 수신 → 순서·연속성·크기 검사 | 표시기 없이 MATLAB 가상 보드를 시험 |
| `vectors/packet_vectors.json` | 패킷 시험 벡터 | MATLAB과 Python의 단위 시험 |
| `tests/test_vectors.py` | 시험 벡터와 `sdrp.py`의 일치 확인 | - |
| `sdrp_udp.py` | 실험 기능. DATA를 UDP로도 보내는 ICD 확장 제안의 형식과 계산(아래 "UDP 확장") | 젯슨 표시기의 UDP 수신(만드는 중), 시험 |
| `tests/test_udp.py` | 시험 벡터의 TRANSPORT 항목과 `sdrp_udp.py`의 일치, 크기 한도, `seq` 판정 확인 | - |

## UDP 확장 (실험 기능)

`sdrp_udp.py`와 `tests/test_udp.py`는 **이 저장소에서 만든 파일**입니다. 아래 "출처"의 가져온 세 파일과 달리 여기서 고칩니다.

- 내용: 팀에 제안한 ICD 확장([`docs/proposals/sdr-icd-udp-draft.md`](../../../docs/proposals/sdr-icd-udp-draft.md))의 실험 구현입니다. 명령은 TCP로 두고 DATA만 UDP로도 보냅니다. 기본 전송은 TCP이고, 팀이 확장을 다르게 정하면 그에 맞춥니다.
- `sdrp_udp.py`는 `sdrp.py`를 불러 쓰고 고치지 않습니다.

| 함수·값 | 내용 | 제안 원고 |
| --- | --- | --- |
| `T_TRANSPORT`, `pack_transport`, `unpack_transport` | 명령 TRANSPORT(0x13, Payload 8바이트)를 만들고 읽음 | 6절 |
| `check_transport` | TRANSPORT의 값 오류 검사(−22). 연결 상태에 따른 검사는 하지 않음 | 8.1 |
| `UDP_MAX_DATAGRAM`, `max_pkt_samples`, `data_message_size` | 데이터그램 크기 한도 1,472바이트. `pkt_samples` 상한은 1채널 360, 2채널 180 | 8.2 |
| `judge_seq` | UDP로 받은 DATA의 `seq` 판정(정상, 앞의 것을 잃음, 늦게 옴·중복) | 8.3 |

- 시험 벡터의 TRANSPORT 항목(`headers`의 type 19, `acks`의 cmd_type 19, `transports`, `transport_messages`)은 제안 원고의 필드 정의에서 손으로 계산했습니다. `transport_messages`는 제안 6절의 예와 같은 바이트열입니다.
- MATLAB 쪽의 같은 기능은 `sw/host/matlab-sg/+sdrp/`의 `packTransport`, `unpackTransport`, `checkTransport`, `udpMaxPktSamples`이고, 같은 벡터로 시험합니다(`tSdrpPacket`).
- 가져온 `board_sim.py`는 TRANSPORT를 모릅니다(전송 중이 아닐 때 ACK −38로 답함. 전송 중에 온 STOP 아닌 명령에는 −22). TRANSPORT를 모르는 보드를 시험할 때 그대로 씁니다.

## 출처

`sdrp.py`, `board_sim.py`, `pc_client.py`는 개인 교재 저장소 `wireless-dsp-learning-hub`의 `jetson/labs/sdrp/python/`에서 **고치지 않고** 가져왔습니다.

| 항목 | 값 |
| --- | --- |
| 가져온 커밋 | `ae5216b5f33d76c1b1614ac4b7832665904fb9f1` (2026-12-01) |
| 가져온 날 | 2026-12-04 |
| 라이선스 | 그 저장소에 LICENSE 파일이 없다. 저장소 주인이 이 저장소의 주인과 같다 |
| 원본의 검증 범위 | Windows Python 3.12.10과 WSL Ubuntu 18.04 Python 3.6.9에서 통합시험 통과(2026-12-01, 원본 README 기준). 젯슨과 실제 보드는 미확인 |

| 파일 | SHA-256 (Windows 작업 폴더의 파일, 줄바꿈 CRLF) |
| --- | --- |
| `sdrp.py` | `890fe0bc83d3b22549490906f00c7aaec26959d4b09923a2707374b17b2a7702` |
| `board_sim.py` | `d719b7d449d7ac50861c325f5e8007c7c7dac345868d971d7ded023ea2fa4d0d` |
| `pc_client.py` | `ca0df5f59ea824e6779f36a500187e5a26498505b3ba60f86e01822ecaa5c96c` |

| 파일 | SHA-256 (커밋된 내용, 줄바꿈 LF) |
| --- | --- |
| `sdrp.py` | `1381f0b2840d32ded861babaceb186b3bfee4b5d3c3d5ed833ca5baf867a9a03` |
| `board_sim.py` | `0db03ca72447a5f673acfe1f7953c65f0c490a31657cd1edde96887000aa3dbe` |
| `pc_client.py` | `e58381ec89f9c2b51bf9afeffbd12655baafca886b9949865df55c46fcfa3fc1` |

이 세 파일은 여기서 고치지 않습니다. 고칠 일이 생기면 원본 저장소에서 고치고 다시 가져옵니다.

해시가 두 벌인 까닭: 같은 내용이 줄바꿈에 따라 다른 값을 냅니다(2026-12-05에 확인해 고쳐 적음. 그전에는 첫 표의 값을 "LF 기준"이라고 잘못 적었습니다).

- 이 저장소는 `.gitattributes`로 커밋된 내용을 LF로 유지합니다. 둘째 표는 그 내용의 값이고(`git cat-file -p HEAD:sw/shared/sdrp/<파일> | sha256sum`), 원본 저장소의 가져온 커밋에 든 내용의 값과 같습니다.
- 가져온 PC의 작업 폴더에는 이 세 파일이 CRLF로 놓여 있고, 첫 표는 그 파일의 값입니다(`sha256sum sw/shared/sdrp/<파일>`). 이전 작업 기록(`viewer-core`, `viewer-mod`의 `measurements.md`)이 이 값을 씁니다.
- 새로 받은 사본(`git clone`, `git archive`)의 파일은 LF라서 둘째 표와 맞습니다.

## 실행

저장소 최상위에서 실행합니다. Python 3.6 이상의 표준 라이브러리만 씁니다.

```bash
python -m unittest discover -s sw/shared/sdrp/tests -v      # 시험 벡터와 UDP 확장 확인
python sw/shared/sdrp/board_sim.py --bind 127.0.0.1         # 모의 보드
python sw/shared/sdrp/pc_client.py --host 127.0.0.1 --blocks 4 --expect-sim --output output/sdrp
```

- `pc_client.py`는 받은 I/Q를 `--output` 폴더의 `capture.cs16`에 저장합니다. `output/`은 커밋하지 않습니다.
- `--expect-sim`은 모의 보드의 톤을 기대하는 검사입니다. MATLAB 가상 보드를 시험할 때는 빼고 씁니다.

## ICD에서 확인이 필요한 것

`magic`의 전송 바이트와 ICD가 정하지 않은 상황의 처리는 [`docs/interface.md`](../../../docs/interface.md)와 ICD 요약 문서에 적었습니다. 실제 보드에 연결하기 전에 ICD 작성자에게 확인합니다.
