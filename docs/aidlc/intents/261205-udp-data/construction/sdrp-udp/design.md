# 작업 단위 설계: sdrp-udp

- 묶음: B1 (이 작업의 첫 단위, `inception/units.md`)
- 관련 요구사항: FR-24(TRANSPORT 시험 벡터), FR-26 중 통신 형식 문서. FR-01, FR-04(SG)와 FR-13, FR-16, FR-19(표시기)가 이 단위의 함수를 쓴다. 그 요구사항의 동작은 `sg-udp`와 `viewer-udp`가 만든다
- 관련 결정: ADR-01(명령은 TCP, DATA만 UDP), ADR-02(Python 쪽 UDP 코드는 새 파일 `sw/shared/sdrp/sdrp_udp.py`. 가져온 세 파일은 고치지 않음)
- 기준 문서: 제안 원고 [`docs/proposals/sdr-icd-udp-draft.md`](../../../../../proposals/sdr-icd-udp-draft.md)의 6절(TRANSPORT 형식과 예), 8.1(TRANSPORT 처리), 8.2(데이터그램 크기), 8.3(`seq`)
- 질문: 없음. AI 도우미가 정한 것은 맨 아래 "승인 때 확인할 것"에 모았다
- 목적: SG(MATLAB)와 표시기(Python)가 같은 TRANSPORT 형식과 같은 크기 한도를 쓰도록, 형식 코드와 공유 시험 벡터를 먼저 만든다. 뒤의 두 단위는 이 함수를 불러 쓴다.

## 3.1 기능 설계

### 동작

**1. 메시지 종류와 값.** 제안 원고의 값을 MATLAB `sdrp.Type`과 Python `sdrp_udp`에 상수로 둔다.

- TRANSPORT는 0x13(19)이고 Payload는 8바이트다(`<BBHI>`: `data_transport`, `reserved0`, `udp_port`, `reserved1`).
- `data_transport`는 0 = TCP, 1 = UDP다.
- UDP 데이터그램은 1,472바이트까지다. 이더넷 MTU 1,500 − IPv4 헤더 20 − UDP 헤더 8이다.
- ACK(0x13)는 지금의 `packAck`, `sdrp.pack_ack`로 만든다. 두 함수는 종류 번호를 가리지 않는다.

**2. TRANSPORT 만들기.** `packTransport(dataTransport, udpPort)`(MATLAB), `pack_transport(data_transport, udp_port)`(Python)는 Payload 8바이트를 만든다.

- `reserved0`, `reserved1`은 늘 0으로 채운다.
- 필드의 범위(0–255, 0–65535)만 보고, 값의 뜻(UDP인데 포트 0 등)은 보지 않는다. 시험에서 잘못된 TRANSPORT를 만들 수 있게 하려는 것이다. 예약 칸이 0이 아닌 TRANSPORT는 시험이 바이트를 바꿔 만든다.
- 메시지 전체는 지금의 헤더 함수와 이어 붙인다: MATLAB `[sdrp.packHeader(sdrp.Type.Transport, seq, 8), sdrp.packTransport(...)]`, Python `sdrp.pack_msg(sdrp_udp.T_TRANSPORT, seq, sdrp_udp.pack_transport(...))`.

**3. TRANSPORT 읽기.** `unpackTransport(bytes)`, `unpack_transport(payload)`는 네 칸을 그대로 읽는다(검사하지 않음).

- 길이가 8바이트가 아니면 오류를 낸다: MATLAB `sdrp:badLength`(지금의 `unpackConfig`와 같음), Python `sdrp.ProtocolError`.
- 가상 보드는 길이가 틀린 TRANSPORT에 연결을 닫지 않고 −22로 답해야 한다(제안 8.1, A-11). 그래서 가상 보드가 길이를 먼저 보고 이 함수를 부른다. 이 처리는 `sg-udp`에서 만든다.

**4. TRANSPORT 값 검사.** `checkTransport(t)`, `check_transport(fields)`는 읽은 네 칸을 보고 `(status, reason)`을 돌려준다. 제안 8.1 표의 둘째 행이다.

| 순서 | 조건 | status | 이유(예) |
| --- | --- | --- | --- |
| 1 | `data_transport`가 0, 1이 아님 | −22 | `data_transport는 0(TCP) 또는 1(UDP)` |
| 2 | `reserved0`이나 `reserved1`이 0이 아님 | −22 | `reserved0, reserved1은 0` |
| 3 | UDP인데 `udp_port`가 0 | −22 | `UDP는 udp_port 1–65535` |
| 4 | TCP인데 `udp_port`가 0이 아님 | −22 | `TCP는 udp_port 0` |
| - | 그 밖 | 0 | 빈 글자 |

- 처음 걸린 조건 하나만 돌려준다. 이유 글은 SG 알림과 시험 기록에 쓰며, MATLAB과 Python의 글이 같을 필요는 없다.
- 연결 상태에 따라 달라지는 검사(길이, 전송 중, 크기 한도, UDP 송신 준비)는 가상 보드(`sg-udp`)가 한다. 크기 한도는 아래 5의 함수를 쓴다.
- Python 쪽은 표시기가 보낸 TRANSPORT가 맞는지 UDP 시험 상대(`viewer-udp`)가 확인할 때 쓴다.

**5. 데이터그램 크기 한도.** 채널 수 C(1 또는 2)를 받아 `pkt_samples`의 상한을 돌려준다(제안 8.2).

- `udpMaxPktSamples(numCh)`(MATLAB), `max_pkt_samples(num_ch)`(Python) = (1,472 − 32) ÷ (4 × C)의 몫. 1채널 360, 2채널 180이다.
- Python에는 DATA 메시지 크기 `data_message_size(pkt_samples, num_ch)` = 32 + `pkt_samples` × C × 4도 둔다. 표시기가 한도를 넘는 값을 알릴 때 쓴다(FR-19).
- C는 `ch_mask`의 채널 수다(1, 2 → 1, 3 → 2). 가상 보드는 이미 `numCh = 1 + (cfg.chMask == 3)`로 세고, 표시기는 `sdrp.channels_of(ch_mask)`가 돌려주는 채널 목록의 길이로 센다.
- 채널 수가 1, 2가 아니면 오류다(MATLAB 인수 검사, Python `ValueError`).
- IPv4만 다룬다. IPv6(1,452바이트)와 점보 프레임은 제안 원고도 정하지 않아 다루지 않는다(제안 8.2, 13절 3).

**6. UDP `seq` 판정 (Python만).** `judge_seq(seq, expected)`는 `(accept, lost, next_expected)`를 돌려준다(제안 8.3, FR-16).

| d = (`seq` − `expected`) mod 2^32 | accept | lost | next_expected |
| --- | --- | --- | --- |
| 0 | 참 | 0 | (`seq` + 1) mod 2^32 |
| 1 ≤ d < 2^31 | 참 | d | (`seq` + 1) mod 2^32 |
| d ≥ 2^31 (늦게 옴·중복) | 거짓 | 0 | `expected` 그대로 |

- 표시기는 `lost`를 잃은 데이터그램에 더하고, accept가 거짓이면 늦게 옴·중복을 하나 세고 그 데이터그램을 버린다. 셈과 기대값은 표시기(`viewer-udp`)가 갖는다. 첫 기대값은 0이다(START마다 0부터).
- MATLAB에는 두지 않는다. SG는 보내는 쪽이고, UDP `seq`의 2^32 넘김은 지금의 `packHeader`가 한다(`tSdrpPacket`의 `seqWraps` 시험).

**7. 이름.** Python `sdrp_udp.TYPE_NAME`은 `sdrp.TYPE_NAME`을 복사하고 0x13 "TRANSPORT"를 더한 사전이다. 표시기의 기록에 쓴다. `sdrp.TYPE_NAME`은 바꾸지 않는다.

**8. 공유 시험 벡터.** `sw/shared/sdrp/vectors/packet_vectors.json`에 더한다(FR-24). 값은 지금 벡터처럼 필드 정의(오프셋, 크기, 리틀 엔디언)에서 손으로 계산한다.

| 키 | 더할 것 |
| --- | --- |
| `headers` | TRANSPORT 헤더 하나(`seq` 0, `payload_len` 8). 제안 6절 예의 헤더와 같다 |
| `acks` | `cmd_type` 0x13의 0, −5, −22, −38 |
| `transports` (새 키) | 맞는 것 4개: UDP 포트 50000(제안 6절의 예), UDP 포트 1, UDP 포트 65535, TCP(포트 0). 틀린 것 7개: `data_transport` 2, `data_transport` 255(포트 있음), `reserved0` 1, `reserved1` 1, `reserved1` 0x80000000(부호 없는 32비트로 읽는지), UDP인데 포트 0, TCP인데 포트 50000. 항목마다 네 칸의 값, 기대 status(0 또는 −22), 바이트열 |
| `transport_messages` (새 키) | 제안 6절의 예: 연결 직후 첫 명령(`seq` 0), UDP, 포트 50000. 헤더와 Payload를 이은 24바이트 |
| `about` | TRANSPORT 항목은 팀 ICD 확장 제안(실험)에서 왔다는 문장을 더한다 |

- 지금의 Python 시험(`test_vectors.py`)과 MATLAB 시험(`tSdrpPacket`)은 `headers`, `acks`를 모두 돌므로 새 항목도 지금의 헤더·ACK 함수로 확인된다. 모르는 키는 읽지 않으므로 새 키가 있어도 그대로 통과한다.
- `seq` 판정은 바이트열이 아니고 Python만 쓰므로 공유 벡터에 넣지 않고 Python 시험에 표로 둔다.

**9. 문서.**

- `sw/shared/sdrp/README.md`: 파일 표에 `sdrp_udp.py`, `tests/test_udp.py`를 더한다. 가져온 세 파일과 나눠 "이 저장소에서 만든 파일(팀 ICD 확장 제안의 실험 구현)"로 적는다. 벡터의 TRANSPORT 항목 출처와 시험 실행 방법도 적는다.
- `docs/interface.md`: "IQ 스트림" 절에 "UDP 모드 (실험 기능, 팀 ICD 확장 제안)" 소절을 더한다.
  - 상태: 실험 기능, 기본은 TCP, 팀이 정하면 그에 맞춤(규칙 예외).
  - 명령은 TCP, DATA만 UDP(ADR-01).
  - TRANSPORT Payload 표와 ACK(0x13) status의 뜻.
  - 크기 한도(1,472바이트, 1채널 360, 2채널 180).
  - UDP `seq`(START마다 0부터, TCP와 따로)와 `first_sample`(건너뛴 샘플도 셈).
  - 구현 상태: 형식 코드와 벡터(이 단위), 표시기(`viewer-udp`), SG(`sg-udp`). 두 프로그램의 동작은 각 단위에서 이 소절에 더한다.
  - "영향받는 프로그램"에 `+sdrp/`와 `sdrp_udp.py`의 UDP 형식 코드를 적는다.

### 입출력

| 함수·값 | 방향 | 형식 | 설명 |
| --- | --- | --- | --- |
| `sdrp.Type.Transport`, `TransportSize` | 상수 | uint8 19, 8 | 종류 번호와 Payload 길이 |
| `sdrp.Type.TransportTcp`, `TransportUdp` | 상수 | uint8 0, 1 | `data_transport` 값 |
| `sdrp.Type.UdpMaxDatagram` | 상수 | 1472 | UDP 데이터그램 상한(바이트) |
| `sdrp.packTransport(dataTransport, udpPort)` | 입력 → 출력 | 정수 0–255, 0–65535 → uint8 1×8 | 범위를 벗어나면 인수 검사 오류 |
| `sdrp.unpackTransport(bytes)` | 입력 → 출력 | uint8 8개 → 구조체 `dataTransport`, `reserved0`, `udpPort`, `reserved1`(double) | 길이나 형이 다르면 `sdrp:badLength` |
| `sdrp.checkTransport(t)` | 입력 → 출력 | 위 구조체 → `[status, reason]`(int32, string) | 위 4의 표 |
| `sdrp.udpMaxPktSamples(numCh)` | 입력 → 출력 | 1 또는 2 → double 360, 180 | |
| `sdrp_udp.T_TRANSPORT`, `TRANSPORT`, `DT_TCP`, `DT_UDP`, `UDP_MAX_DATAGRAM` | 상수 | 0x13, `struct.Struct("<BBHI")`, 0, 1, 1472 | |
| `sdrp_udp.pack_transport(data_transport, udp_port)` | 입력 → 출력 | int, int → bytes 8 | 범위를 벗어나면 `struct.error` |
| `sdrp_udp.unpack_transport(payload)` | 입력 → 출력 | bytes 8 → dict(`data_transport`, `reserved0`, `udp_port`, `reserved1`) | 길이가 다르면 `sdrp.ProtocolError` |
| `sdrp_udp.check_transport(fields)` | 입력 → 출력 | 위 dict → `(status, reason)` | `sdrp.ST_OK` 또는 `sdrp.ST_EINVAL` |
| `sdrp_udp.max_pkt_samples(num_ch)` | 입력 → 출력 | 1 또는 2 → 360, 180 | 그 밖은 `ValueError` |
| `sdrp_udp.data_message_size(pkt_samples, num_ch)` | 입력 → 출력 | int, int → int | 32 + `pkt_samples` × C × 4 |
| `sdrp_udp.judge_seq(seq, expected)` | 입력 → 출력 | 0–2^32−1 정수 둘 → `(bool, int, int)` | 위 6의 표 |
| `sdrp_udp.TYPE_NAME` | 상수 | dict | `sdrp.TYPE_NAME` + 0x13 |

### 상태와 제어

이 단위의 함수는 상태를 갖지 않는다. 연결마다의 전송 방식(TCP 모드, UDP 모드), 기대 `seq`, 셈은 쓰는 쪽(`sg-udp`의 가상 보드, `viewer-udp`의 표시기)이 갖는다.

## 3.2 비기능 설계

<!-- FPGA 기준 항목을 공유 형식 코드에 맞게 바꿨습니다. -->

| 항목 | 목표 | 설계 방법 |
| --- | --- | --- |
| 실행 환경 (NFR-10) | 같은 시험이 MATLAB R2026b(추가 툴박스 없음), PC Python 3.12, 젯슨 Python 3.6.9에서 통과한다 | Python은 표준 라이브러리 `struct`와 `sdrp.py`만 쓴다. 3.7 이후에 생긴 문법과 모듈(`dataclasses`, `:=` 등)을 쓰지 않는다. 글자 만들기는 지금 코드처럼 `str.format`을 쓴다 |
| 데이터그램마다 드는 시간 | 목표는 `viewer-udp`의 3.2에서 수신 경로 전체로 정한다(2 MS/s 2채널은 초당 11,111개) | 데이터그램마다 불리는 것은 `judge_seq` 하나다. 반복문과 객체 생성 없이 정수 연산 몇 번으로 만든다. 젯슨 시험 실행 때 한 번 재어 참고값으로 남긴다(U1, 합격 기준 아님) |
| 메모리 | 상수와 작은 함수뿐 | - |
| 지금 동작 (FR-11, FR-23) | TCP 동작과 기존 시험 결과가 바뀌지 않는다. 가져온 세 파일의 SHA-256이 README와 같다 | 새 파일, 새 상수, 새 벡터 항목만 더한다. `sdrp.py`, `board_sim.py`, `pc_client.py`, `test_vectors.py`, 지금의 `+sdrp/` 함수는 고치지 않는다(`Type.m`에는 상수만 더함) |
| 크기 한도의 근거 | IPv4, MTU 1,500 | 한도를 상수 하나(1,472)에서 계산한다 |

## 3.3 구현 계획

<!-- 이 절이 승인되기 전에는 코드를 작성하지 않습니다. -->

### 바꿀 파일

**공유 통신 형식 (PC의 MATLAB, PC와 젯슨의 Python)**

- [ ] `sw/host/matlab-sg/+sdrp/Type.m`: `Transport`, `TransportSize`, `TransportTcp`, `TransportUdp`, `UdpMaxDatagram` 상수. 주석에 "팀 ICD 확장 제안(실험)"
- [ ] `sw/host/matlab-sg/+sdrp/packTransport.m` (새로)
- [ ] `sw/host/matlab-sg/+sdrp/unpackTransport.m` (새로)
- [ ] `sw/host/matlab-sg/+sdrp/checkTransport.m` (새로)
- [ ] `sw/host/matlab-sg/+sdrp/udpMaxPktSamples.m` (새로)
- [ ] `sw/shared/sdrp/sdrp_udp.py` (새로): 머리 주석에 "이 저장소에서 만든 파일, 팀 ICD 확장 제안(실험)의 형식, `sdrp.py`를 불러 씀"과 기준 문서의 절
- [ ] `sw/shared/sdrp/vectors/packet_vectors.json`: 위 "동작" 8
- [ ] `sw/host/matlab-sg/tests/tSdrpPacket.m`: TRANSPORT 시험(아래 표)
- [ ] `sw/shared/sdrp/tests/test_udp.py` (새로): Python 시험(아래 표)
- [ ] `sw/shared/sdrp/README.md`: 위 "동작" 9

**문서**

- [ ] `docs/interface.md`: 위 "동작" 9. 다른 세션의 `sg-scpi` 3.4가 이 파일을 고치는 중이므로 그 커밋 뒤에 고친다(`units.md` "순서와 이유" 4). 이 단위의 3.4가 끝날 때까지 커밋되지 않으면 이 파일만 미루고 3.4 승인 때 알린다
- [ ] `docs/aidlc/intents/261205-udp-data/construction/sdrp-udp/measurements.md` (새로): 시험 결과와 참고 측정

고치지 않는 것: `sdrp.py`, `board_sim.py`, `pc_client.py`, `tests/test_vectors.py`, 지금의 `+sdrp/` 함수, SG와 표시기 코드.

### 시험 방법

FPGA용 항목(시뮬레이션, 합성)은 해당하지 않아 MATLAB과 Python 단위 시험으로 바꿨다. 입력은 모두 합성(손으로 계산한 바이트열과 값)이다.

**시험 폴더 나누기.** 작업 폴더에는 다른 세션이 커밋하지 않은 변경(`SgApp.m`, `tSgApp.m` 등)이 있다. 그 변경이 결과에 섞이지 않게, HEAD를 저장소 밖 임시 폴더에 풀고(`git archive`) 이 단위에서 바꾼 파일만 덮어써 시험을 돌린다. 기록에는 HEAD 커밋과 덮어쓴 파일을 적는다. 포트를 여는 MATLAB 시험은 임의의 높은 포트를 쓰므로 다른 세션의 실행과 겹칠 일은 적다. 겹쳐서 실패하면 그 세션이 무엇을 실행 중이었는지 확인하고 다시 돌린다.

**MATLAB 단위 시험** (`tSdrpPacket`, PC, MATLAB R2026b)

| 시험 | 확인하는 것 | 허용 오차와 근거 |
| --- | --- | --- |
| 상수 | `Transport` 19, `TransportSize` 8, `TransportTcp` 0, `TransportUdp` 1, `UdpMaxDatagram` 1472 | 정확히 일치 |
| TRANSPORT 벡터 | `transports`마다 `unpackTransport`의 네 칸이 벡터와 같다. `checkTransport`의 status가 벡터와 같고, −22이면 이유가 비어 있지 않다. status 0인 항목은 `packTransport`가 같은 바이트열을 만든다 | 정확히 일치 |
| 제안 6절의 예 (FR-24) | `packHeader`와 `packTransport`를 이은 것이 `transport_messages`의 바이트열과 같다 | 정확히 일치 |
| 헤더와 ACK | 지금의 `headers`, `acks` 시험이 새 항목(TRANSPORT 헤더, ACK 0x13 네 개)에서도 통과한다 | 정확히 일치 |
| 길이 오류 | `unpackTransport`에 7바이트, 9바이트, uint8이 아닌 값 → `sdrp:badLength` | 정확히 일치 |
| 값 범위 | `packTransport(256, 0)`, `packTransport(1, 65536)`, `packTransport(1, -1)` → 오류 | 정확히 일치 |
| 크기 한도 | `udpMaxPktSamples(1)` 360, `(2)` 180. 360과 180은 DATA가 1,472바이트, 361과 181은 1,472바이트를 넘는다. `udpMaxPktSamples(3)` → 오류 | 정확히 일치 |

**Python 단위 시험** (`tests/test_udp.py`, PC Python 3.12와 젯슨 Python 3.6.9에서 같은 시험)

| 시험 | 확인하는 것 | 허용 오차와 근거 |
| --- | --- | --- |
| TRANSPORT 벡터 | MATLAB과 같은 벡터로 `unpack_transport`, `check_transport`, `pack_transport` | 정확히 일치 |
| 제안 6절의 예 (FR-24) | `sdrp.pack_msg(T_TRANSPORT, 0, pack_transport(DT_UDP, 50000))`가 `transport_messages`의 바이트열과 같다 | 정확히 일치 |
| 길이 오류 | 7바이트, 9바이트 → `sdrp.ProtocolError` | 정확히 일치 |
| 크기 한도 | `max_pkt_samples(1)` 360, `(2)` 180. `data_message_size`가 (360, 1) 1,472, (361, 1) 1,476, (180, 2) 1,472, (181, 2) 1,480. `max_pkt_samples(3)` → `ValueError` | 정확히 일치 |
| `seq` 판정 | (기대값, 받은 `seq`) → (accept, lost, next_expected) 표: 같음, 3개 건너뜀, 늦게 옴, 중복, 2^32 넘김(기대 2^32 − 1에 0 → 잃은 1), d = 2^31 − 1(받음)과 d = 2^31(버림)의 경계 | 정확히 일치 |
| `seq` 판정의 이어짐 | `seq` 2^32 − 3부터 6개를 보내며 하나를 늦게 보내고 하나를 두 번 보낸 순서를 넣으면, 받음 5, 잃은 1, 늦게 옴·중복 2이다(FR-16의 T5와 같은 모양) | 정확히 일치 |
| 이름 | `TYPE_NAME[0x13]`이 "TRANSPORT"이고 `sdrp.TYPE_NAME`은 그대로다 | 정확히 일치 |

**지금 시험** (바뀐 것이 없는지)

- MATLAB: `runtests('tests')` 전체(임시 폴더에서).
- PC Python 3.12: `python -m unittest discover -s sw/shared/sdrp/tests -v`(지금의 `test_vectors.py` 포함)와 표시기 시험(`sw/jetson/iq-viewer/tests`).
- 젯슨 Python 3.6.9: `/jetson-preflight` 뒤 `sw/shared/sdrp/`(가져온 세 파일, `sdrp_udp.py`, `tests/`, `vectors/`)를 옮겨 `python3 -m unittest discover -s sw/shared/sdrp/tests -v`를 돌린다. 결과는 `/jetson-run`대로 `output/run-NNN/`에 모은다.
- SHA-256: 가져온 세 파일의 값이 README와 같다(PC).

**검토.** `icd-checker`(보조 에이전트)로 새 형식 코드, 벡터, `docs/interface.md`의 새 소절이 제안 원고 6절과 8.1–8.3에 맞는지, 지금의 ICD v1.0 형식을 바꾸지 않았는지 본다. 지적은 3.4에서 고치고 기록한다. 전체는 3.5에서 다시 본다.

**참고 측정** (결과를 `measurements.md`에 기록. 합격 기준 아님)

| 번호 | 무엇을 재는가 | 방법 |
| --- | --- | --- |
| U1 | `judge_seq` 한 번의 시간 | 젯슨에서 Python 3.6.9의 `timeit`으로 받는 경우와 버리는 경우를 잰다. PC 값도 적되 젯슨 값과 섞지 않는다. `viewer-udp` 3.2의 데이터그램당 시간 계산에 참고한다 |

**완료 조건** (`units.md`의 B1): 위 MATLAB·Python 시험이 MATLAB, PC, 젯슨에서 통과한다. TRANSPORT(UDP, 포트 50000)가 제안 6절의 예와 같다. 가져온 세 파일의 SHA-256이 README와 같다. 지금 시험이 모두 통과한다.

### 승인 때 확인할 것 (AI 도우미가 정한 것)

1. TRANSPORT 값 검사(`checkTransport`, `check_transport`, 제안 8.1의 둘째 행)를 이 단위에 둔다. 연결 상태에 따른 검사(길이, 전송 중, 크기 한도, UDP 송신 준비)는 `sg-udp`의 가상 보드가 한다.
2. TRANSPORT를 만드는 함수는 필드 범위만 보고 값의 뜻은 보지 않는다. 시험에서 잘못된 TRANSPORT를 만들기 위해서다.
3. 크기 한도는 채널 수를 받는 함수 하나로 하고 IPv4(1,472바이트)만 다룬다.
4. `seq` 판정은 Python에만 두고 `judge_seq(seq, expected)` → `(accept, lost, next_expected)` 꼴로 한다. 셈은 표시기가 갖는다. 판정 시험은 공유 벡터가 아니라 Python 시험에 표로 둔다.
5. 새 벡터는 기존 파일(`packet_vectors.json`)에 더하고, 지금의 `test_vectors.py`는 고치지 않는다. TRANSPORT 시험은 새 파일 `test_udp.py`에 둔다.
6. 시험은 다른 세션의 커밋하지 않은 변경이 섞이지 않게 HEAD를 푼 임시 폴더에서 돌린다.
7. `docs/interface.md`는 `sg-scpi` 커밋 뒤에 고치고, 그때까지 커밋되지 않으면 그 파일만 미룬다.
8. 결과는 `construction/sdrp-udp/measurements.md`에 적는다(작업 261203과 같은 이름).

### 승인

- **승인한 사람**: 사용자
- **승인일**: 2026-12-05 20:19 무렵 (3.1–3.3 함께. "승인 때 확인할 것" 8가지 포함)
