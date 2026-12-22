# SDR ICD v1.0 공통 모듈과 참조 구현 (SDRP)

PC와 젯슨이 함께 쓰는 Python 코드와 시험 벡터입니다. 통신 형식은 팀 SDR ICD v1.0([옮겨 적은 내용](../../../docs/references/sdr-icd-v1.0.md))입니다.

| 파일 | 내용 | 쓰는 곳 |
| --- | --- | --- |
| `sdrp.py` | ICD 메시지를 만들고 읽는 공통 모듈 | 젯슨 표시기(`sw/jetson/iq-viewer/`), 시험 |
| `board_sim.py` | 모의 보드. 합성 톤(RX1 +fs/16 진폭 1000, RX2 −fs/8 진폭 500)을 보냄 | MATLAB 없이 표시기를 시험 |
| `pc_client.py` | 클라이언트. CONFIG → START → DATA 수신 → 순서·연속성·크기 검사 | 표시기 없이 MATLAB 가상 보드를 시험 |
| `vectors/packet_vectors.json` | 패킷 시험 벡터 | MATLAB과 Python의 단위 시험 |
| `tests/test_vectors.py` | 시험 벡터와 `sdrp.py`의 일치 확인 | - |
| `sdrp_udp.py` | 실험 기능. DATA를 UDP로도 보내는 ICD 확장 제안의 형식과 계산(아래 "UDP 확장") | 젯슨 표시기의 UDP 수신(`sw/jetson/iq-viewer/`)과 그 시험 상대 `udp_board.py`, 시험 |
| `tests/test_udp.py` | 시험 벡터의 TRANSPORT 항목과 `sdrp_udp.py`의 일치, 크기 한도, `seq` 판정 확인 | - |
| `fw_board.py` | 보드 흉내 서버. 팀 bare-metal 펌웨어의 ICD 서버가 받는 범위와 응답을 본뜨고 12비트 범위의 톤을 보냄(아래 "보드 흉내 서버") | 보드 없이 표시기를 보드 조건으로 시험, 전송 길의 속도 비교 |
| `rx_rate.py` | 받기만 하고 바이트와 끊김을 세는 수신 스크립트 | 표시기 없이 전송 길의 처리량을 잼 |
| `tests/test_fw_board.py` | `fw_board.py`와 `rx_rate.py`의 단위 시험(루프백) | - |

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

## 보드 흉내 서버

`fw_board.py`, `rx_rate.py`, `tests/test_fw_board.py`는 **이 저장소에서 만든 파일**입니다(작업 261205-board-rx). `sdrp.py`를 불러 쓰고 고치지 않습니다. Python 3.6 문법과 표준 라이브러리만 써서 PC와 젯슨에서 같은 파일이 돕니다.

- 본뜬 것: 팀 SDR 저장소 `origin/main` `aa2e848`(2026-12-06)의 `vivado_project/sdr/vitis/sdr/src/icd_server.c`, `rx_config.h`, `rx_config.c`, `icd_protocol.h`. **소스를 읽고 동작과 콘솔 줄의 이름을 옮긴 것이고(코드를 복사하지 않음) 보드에서 확인한 것이 아닙니다.** 팀 저장소(공개, 2026-12-23 확인)의 최상위에 LICENSE 파일은 없습니다. 이 서버로 통과한 결과를 "보드에서 됨"으로 적지 않습니다. 팀 소스가 바뀌면 이 파일도 맞춥니다.
- 통신 형식은 SDR ICD v1.0 그대로입니다. 새 메시지나 필드는 없습니다.

```bash
python fw_board.py --bind 127.0.0.1 --port 5000              # 보드 조건(기본)
python fw_board.py --limits icd --no-pace --once             # 참조 모의 보드의 범위, 최대 속도, 첫 접속 뒤 끝냄
python rx_rate.py --host 127.0.0.1 --fs 2560000 --duration 10
python -m unittest discover -s sw/shared/sdrp/tests -v       # 저장소 최상위에서
```

| 옵션 (`fw_board.py`) | 기본 | 뜻 |
| --- | --- | --- |
| `--bind`, `--port` | 127.0.0.1, 5000 | 접속을 받을 주소와 포트 |
| `--no-pace` | 끔 | 샘플률에 맞춰 기다리지 않고 최대 속도로 보냄 |
| `--block-bytes` | 262144 | 내보내는 단위(펌웨어의 DMA 블록 256 KiB) |
| `--amp` | 1024 | RX1 진폭(RX2는 절반). 1–2047 |
| `--limits` | `fw` | `fw`: 팀 펌웨어의 범위. `icd`: 참조 모의 보드(`board_sim.py`)의 범위(샘플률 1 S/s–61.44 MS/s). 이름과 달리 ICD가 정한 값이 아님. `icd`로 잰 것은 보드 조건이 아님 |
| `--fail-start N` | 0 | 처음 N번의 START에 −5로 답함 |
| `--fault-after N` | 0 | DATA를 N개 보낸 뒤 ACK(STOP, −5)로 끝냄 |
| `--once` | 끔 | 첫 접속이 끝나면 프로그램을 끝냄 |
| `--backlog-log 초` | 0(끔) | 전송 중 그 간격마다 표준 오류에 `FW_BACKLOG` 한 줄: 시작부터 지난 시간 `t_s`, 이 프로세스의 `perf_s`(`time.perf_counter()`)와 `time_s`(`time.time()`), 샘플률대로 흐른 양 `produced_bytes`, DATA로 만든 양 `sent_bytes`(헤더 제외), 그 차이 `backlog_bytes`(요약의 `max_backlog_bytes`와 같은 기준), 아직 소켓에 넘기지 못한 양 `outq_bytes`, `data_messages`. `--no-pace`면 `produced_bytes`와 `backlog_bytes`는 `-`. 간격은 0.01초 이상. 펌웨어 콘솔에는 없는 줄이다(작업 261205-board-rx `jetson-lan`의 D3) |

참조 모의 보드(`board_sim.py`)와 다른 점:

| 항목 | `board_sim.py` | `fw_board.py` (펌웨어 소스를 따름) |
| --- | --- | --- |
| 샘플률 범위 | 1 S/s–61.44 MS/s | 2,560,000–25,600,000 S/s. RX1 단독(`ch_mask` 1)이 아니면 12,800,000까지 |
| 대역폭 범위 | 1 Hz–56 MHz | 200 kHz–샘플률 |
| 톤 진폭 | RX1 1000, RX2 500 (16비트 기준) | RX1 1024, RX2 512 (12비트 기준 2048에서 −6.02, −12.04 dBFS) |
| 쉬는 중의 STOP | ACK −22 | ACK 0 |
| 전송 중에 STOP 둘이 한 묶음으로 옴 | - | ACK(STOP) 하나. 멈추는 중의 STOP에는 답하지 않음 |
| 모르는 종류 | 쉬는 중 −38, 전송 중 −22 | 언제나 −38 |
| 헤더 오류 | 식별자, 버전, `payload_len` > 64이면 접속을 닫음. `seq`가 틀리면 기록만 하고 계속함. 예약 칸은 보지 않음 | 식별자, 버전, 예약 칸, `seq`, `payload_len` > 64 중 하나라도 틀리면 ACK 없이 접속을 끊음(RST) |
| 실패한 CONFIG | 앞서 성공한 설정이 남음 | 앞서 성공한 설정도 지워져 다음 START가 −22 |
| `pkt_samples` 상한 | 262,144 | 65,536 |
| 보내는 박자 | DATA 하나마다 `pkt_samples`/`fs_hz`초 간격 | 256 KiB가 찰 때마다 몰아서(2.56 MS/s 1채널, `pkt_samples` 4096이면 25.6 ms마다 DATA 16개) |
| 접속 | 하나씩 차례로. 둘째 접속은 첫째가 끝날 때까지 기다림 | 하나. 전송 중에 온 둘째 접속은 끊고, 쉬는 접속은 새 접속으로 바꿈 |

흉내 내지 않는 것:

- RF, 이득, 잡음. `fc_hz`, `bw_hz`는 범위만 검사합니다.
- `gain_db`의 범위. 펌웨어 소스로는 수동 이득(`gain_mode` 0)에서 라디오 드라이버의 이득 표보다 높으면 −22, 낮으면 되읽은 값이 달라 −5입니다. 이 서버는 어떤 값에도 0으로 답합니다.
- CONFIG의 −5(펌웨어: 라디오 적용이나 되읽기 실패, 포트 5002가 수신 중).
- 64 MiB 링이 차서 멈추는 것(펌웨어 소스로는 ACK(STOP, −5)로 끝냄). 이 서버는 받는 쪽이 느리면 기다렸다가 몰아 보내고, 가장 많이 밀린 양을 요약 줄의 `max_backlog_bytes`에 적습니다. 64 MiB를 넘었으면 `ring_would_overflow`가 참입니다(참고 표시). 받는 쪽이 30초 동안 아무것도 받지 않으면 접속을 끊습니다(이 서버만의 동작).
- 라디오가 실제로 적용한 샘플률과 요청값의 차이, 수신 시작 때 버리는 블록, 포트 5001·5002. START의 −5와 수신 장애는 `--fail-start`, `--fault-after`로만 납니다. `--fail-start`는 설정을 남깁니다(펌웨어에서 포트 5001이 설정을 바꾼 경우는 설정도 지워져 다음 START가 −22인데, 이 경우는 흉내 내지 않습니다). `--fault-after`가 내는 줄의 장애 값 `0x00000008`은 정해 둔 값입니다.
- 블록이 나가는 시각의 흔들림. 이 서버는 운영체제의 타이머에 맞춰 깨어나므로 실제 보드와 다릅니다.

출력:

- 표준 오류: 펌웨어 콘솔과 같은 이름의 줄(`ICD_LISTEN`, `ICD_CONNECT`, `ICD_CONFIG … status=`, `ICD_START`, `ICD_STOP`, `ICD_FAULT`, `ICD_PROTOCOL_ERROR`, `ICD_REPLACE_IDLE_CLIENT`). `FW_BOARD`, `FW_BACKLOG`로 시작하는 줄은 이 서버만의 것입니다.
- 표준 출력: 전송이 끝날 때마다 `FWBOARD {…}`(JSON) 한 줄. `rx_rate.py`는 1초마다와 끝날 때 `RXRATE {…}` 한 줄.
- `rx_rate.py`가 끝나는 값: 0 정상, 2 보드가 거절함(옵션이 ICD의 칸에 들어가지 않을 때도 2이고 접속하지 않음), 3 접속이나 형식 오류(`--idle-timeout` 동안 아무것도 오지 않은 것 포함), 4 보드가 장애로 끝냄.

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
