# 시험과 측정 기록: sdrp-udp

- 기록일: 2026-12-05
- 상태: **계획한 시험이 PC(MATLAB R2026b, Python 3.12.10)와 젯슨(Python 3.6.9)에서 모두 통과했다.** `docs/interface.md`만 쓰지 못했다(다른 세션의 `sg-scpi` 커밋이 아직 없음, 아래 "구현하면서 계획과 달라진 것" 1).
- 설계: [`design.md`](design.md) (3.1–3.3 승인 2026-12-05 20:19)
- 3.4 승인: 2026-12-05 22:16. 아래 10개 파일은 이 승인과 함께 커밋했다(내용은 아래 해시 그대로)
- 실행 위치: 단위 시험은 **PC**(MATLAB, Python)와 **젯슨**(Python), 참고 측정 U1은 **젯슨**과 **PC**(값을 따로 적음). 입력은 모두 **합성**(손으로 계산한 바이트열과 값)이다. 소켓, SG, 표시기, 실제 SDR은 쓰지 않았다.
- 이 단위는 형식과 계산만 만든다. UDP로 실제로 보내고 받는 동작은 `sg-udp`, `viewer-udp`에서 만들고 시험한다.

## 구현 진행

| 항목 | 상태 |
| --- | --- |
| `+sdrp/Type.m`: `Transport`(19), `TransportSize`(8), `TransportTcp`(0), `TransportUdp`(1), `UdpMaxDatagram`(1472) | 끝. 지금의 상수는 그대로 두고 블록을 하나 더함 |
| `+sdrp/packTransport.m`, `unpackTransport.m`, `checkTransport.m`, `udpMaxPktSamples.m` (새로) | 끝. PC MATLAB 단위 시험 통과 |
| `sw/shared/sdrp/sdrp_udp.py` (새로): `pack_transport`, `unpack_transport`, `check_transport`, `max_pkt_samples`, `data_message_size`, `judge_seq` | 끝. PC와 젯슨 단위 시험 통과 |
| `vectors/packet_vectors.json`: `headers` 1개(type 19), `acks` 4개(cmd_type 19), `transports` 18개, `transport_messages` 2개 | 끝. 계획(설계 "동작" 8)의 11개와 1개에 검토 뒤 7개와 1개를 더함 |
| `tests/tSdrpPacket.m`: `transportConstants`, `transports`, `transportMessages`, `transportErrors`, `udpLimits` | 끝. 16개(지금 11개 + 새 5개) 통과 |
| `sw/shared/sdrp/tests/test_udp.py` (새로) | 끝. 15개. `test_vectors.py`(7개, 고치지 않음)와 합쳐 22개 통과 |
| `sw/shared/sdrp/README.md` | 끝. "UDP 확장 (실험 기능)" 절, 파일 표 2행. 가져온 세 파일의 해시 설명을 고침(아래 "구현하면서 계획과 달라진 것" 2) |
| `docs/interface.md` | **미룸.** 넣을 문안은 아래 "`docs/interface.md`에 넣을 문안 (제안)" |
| 젯슨 단위 시험 | 끝. 22개 통과(`run-052`) |
| 검토(`icd-checker`) | 끝(1차 판 기준 틀림 0개). 그 뒤 보강한 벡터 7개와 메시지 1개는 작성자가 필드 정의에서 다시 계산했고 검토 에이전트는 다시 보지 않았다(3.5에서 전체를 다시 검토). 아래 "검토" |
| 참고 측정 U1 | 끝(`run-052`, 젯슨). PC 값은 따로 |

## 시험 대상과 환경

| 항목 | 값 |
| --- | --- |
| 소스 | 커밋 `43e136c` 위의 **커밋하지 않은 변경** 10개 파일(아래 표). 승인 뒤 그대로 커밋했다 |
| 시험 폴더 | 저장소 밖 임시 폴더. `git archive HEAD`(`43e136c`)를 풀고 아래 10개 파일만 덮어썼다. 작업 폴더에 있는 다른 세션(`sg-scpi`)의 커밋하지 않은 변경은 들어 있지 않다. 덮어쓴 뒤 임시 폴더에서 저장소의 `.git`을 가리켜 HEAD의 인덱스와 비교했다(`git --git-dir=<저장소>/.git --work-tree=. status --short -- sw/ docs/interface.md docs/architecture.md`). 나온 것은 이 10개와 가져온 세 파일뿐이었다. 세 파일은 내용이 HEAD와 같다(임시 폴더 파일의 `sha256sum`이 `git cat-file -p HEAD:<파일> \| sha256sum`과 같음, 아래 "가져온 세 파일"). 바뀐 것으로 표시된 까닭은 인덱스가 작업 폴더의 CRLF 파일 크기를 기억하고 있어서로 본다(추정) |
| PC | Windows 11 Pro (10.0.26300), AMD Ryzen 7 8845HS. Python 3.12.10. MATLAB 26.2.0.3433840 (R2026b) Update 1. PyQt5와 pyqtgraph는 없다(표시기의 창 시험 17개는 건너뜀) |
| 젯슨 | NVIDIA Jetson Nano 2GB Developer Kit, L4T R32.7.1, 커널 4.9.253-tegra, Python 3.6.9. 전원 모드 MAXN(`nvpmodel -q`, 측정이 끝난 뒤에 두 번 읽어 두 번 모두 MAXN: 20:40:24(대화의 출력에서 옮김)와 20:53:38(`output/run-052/power-mode.txt`). 20:28의 사전 확인은 출력의 첫 줄만 읽어 모드를 놓쳤다. 측정 중(20:29:44–20:30:05, 20:39:05–20:39:28)의 모드는 직접 관측하지 못했고, 그 사이에 모드를 바꾼 일이 없다는 전제다). CPU 0–3 켜짐, 거버너 `schedutil`, 최대 1,479 MHz. PC와는 USB 네트워크로 연결 |
| 시각 | PC 시계(`date`, +09:00). 젯슨 시계와의 차이는 1초 이내였다(20:28:35–36에 비교, 젯슨 NTP 동기 "yes") |
| 젯슨 사전 확인 | `/jetson-preflight` 20:28. 모델·L4T·Python은 위와 같고, 메모리 available 1,192 MB(전체 1,971), 스왑 사용 0, 디스크 여유 41 GB. 이 단위는 포트와 추가 패키지를 쓰지 않는다. 사전 확인의 출력은 파일로 남기지 않았다(대화의 출력에서 옮김). `run-051`의 `free-before.txt`(available 1,193 MB)와 어긋나지 않는다 |
| 결과 파일 | `output/`(커밋하지 않음). `pc-run-udp01`(1차, PC), `run-051`(1차, 젯슨), `pc-run-udp02`(최종, PC), `run-052`(최종, 젯슨) |

| 파일 | SHA-256 앞 12자리(최종) | `43e136c`와 비교 |
| --- | --- | --- |
| `sw/host/matlab-sg/+sdrp/Type.m` | `a5d0c421508b` | 고침(끝에 10줄 더함) |
| `+sdrp/packTransport.m` | `3069f5fb9fc8` | 새로 |
| `+sdrp/unpackTransport.m` | `3445ad34bfab` | 새로 |
| `+sdrp/checkTransport.m` | `9fc18e83af83` | 새로 |
| `+sdrp/udpMaxPktSamples.m` | `59e19227170b` | 새로 |
| `sw/host/matlab-sg/tests/tSdrpPacket.m` | `e2f1660e6789` | 고침(시험 5개 더함) |
| `sw/shared/sdrp/sdrp_udp.py` | `8613c3857edb` | 새로 |
| `sw/shared/sdrp/tests/test_udp.py` | `82ac27501998` | 새로 |
| `sw/shared/sdrp/vectors/packet_vectors.json` | `bec24fcad149` | 고침(항목을 더하고 `about`에 문장을 덧붙임. 지금 항목의 값은 그대로) |
| `sw/shared/sdrp/README.md` | `3a46727dae47` | 고침 |

젯슨에 옮긴 `sw/shared/sdrp/`의 8개 파일은 PC 임시 폴더의 것과 SHA-256이 모두 같았다(`output/run-052/files-pc.sha`, `files-jetson.sha`).

### 회차

| 회차 | 시각 | 판 | 한 것 |
| --- | --- | --- | --- |
| 1차 | 20:27 직전–20:40 | 시험을 보강하기 전(벡터 `transports` 11개, `transport_messages` 1개, Python 20개) | PC Python, MATLAB `tSdrpPacket`, 젯슨(`run-051`), MATLAB 전체, 검토, 고장 낸 사본. 끝의 20:35–20:40은 MATLAB 고장 낸 사본이고, 그것이 도는 동안 최종 판의 Python과 젯슨 실행을 먼저 시작해 최종 회차와 시각이 겹친다 |
| 최종 | 20:38–20:47 | 위 표의 해시 | 1차의 시험을 모두 다시 함. 아래 결과는 따로 적지 않으면 최종 회차의 값이다 |

1차와 최종 사이에 바꾼 것은 검토의 제안에 따른 시험 보강과 설명글뿐이다(아래 "검토"). 실행되는 코드는 `sdrp_udp.py`의 설명글 한 곳만 바뀌었고(`unpack_transport`. SHA-256 앞 12자리 `64c6c51a2ce4` → `8613c3857edb`) MATLAB 함수 네 개와 `Type.m`은 그대로다. 1차 판의 파일은 따로 남기지 않았다(1차에 젯슨으로 옮긴 파일의 해시는 `output/run-051/files-pc.sha`).

## 단위 시험

명령은 설계 "시험 방법"의 것 그대로이고, 모두 임시 폴더의 최상위에서 실행했다.

- PC Python: `python -B -m unittest discover -s sw/shared/sdrp/tests -v`, `python -B -m unittest discover -s sw/jetson/iq-viewer/tests -v`
- MATLAB: `matlab -batch "cd sw/host/matlab-sg; r = runtests('tests'); ...; assertSuccess(r)"`. `tSdrpPacket`만 돌릴 때는 `runtests('tests/tSdrpPacket.m')`
- 젯슨: `/jetson-run`의 절차. 임시 폴더의 `sw/shared/sdrp/`를 `scp`로 옮기고(옮기기 전에 젯슨의 그 폴더를 지움) 양쪽 해시를 비교한 뒤 `python3 -m unittest discover -s sw/shared/sdrp/tests -v`, 이어서 `python3 u1_judge_seq.py sw/shared/sdrp`

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| Python 공유 형식 시험 `sw/shared/sdrp/tests` | PC, Python 3.12.10, 임시 폴더, 합성. 20:40:59 (`pc-run-udp02`) | 22개 통과 | 22개 통과, 실패 0 | 통과 | - |
| 같은 시험 | **젯슨**, Python 3.6.9, 합성. 20:39:05–20:39:28 (`run-052`) | 22개 통과 | 22개 통과, 실패 0, 종료 코드 0 | 통과 | - |
| MATLAB `tSdrpPacket` | PC, MATLAB R2026b, 임시 폴더, 합성 (20:40:10–20:43:04, 전체 `runtests('tests')`의 일부로 돎, `pc-run-udp02`) | 16개 통과 | 16개 통과, 실패 0 | 통과 | - |
| MATLAB 전체 `runtests('tests')` (바뀐 것이 없는지) | 위와 같음 | 157개 통과(HEAD의 152개 + `tSdrpPacket`의 새 5개. 152는 작업 261203의 `sg-app` 1차 기록(`pc-run-app15`)과 같은 수이고, 이번에 HEAD만으로 따로 돌리지는 않았다) | 157개 통과, 실패 0, 미완료 0(시험 시간 162.0 s) | 통과 | - |
| 표시기 시험 `sw/jetson/iq-viewer/tests` (바뀐 것이 없는지) | PC, Python 3.12.10, 임시 폴더, 합성. 20:40:59–20:41:26 (`pc-run-udp02`) | 141개 가운데 124개 통과, 17개 건너뜀(PyQt5 없음. `viewer-mod` 3차와 같은 수) | 124개 통과, 17개 건너뜀, 실패 0 | 실행한 124개 통과 | 건너뛴 17개(창 시험)는 PC에서 확인하지 못했다. 이 단위는 표시기 코드를 고치지 않았고 표시기는 아직 `sdrp_udp.py`를 부르지 않는다. 젯슨에서 표시기 시험을 다시 돌리지는 않았다 |
| 1차: Python 공유 형식 시험 | PC 20:27 직전(시각과 로그를 남기지 않음), 젯슨 20:29:44–20:30:05 (`run-051`) | 20개 통과 | PC 20개, 젯슨 20개 통과 | 통과 | 보강 전의 판 |
| 1차: MATLAB `tSdrpPacket`, 전체 | PC 20:27:24–20:27:40(단독 실행, 로그를 남기지 않음), 20:31:02–20:34:07(전체, `pc-run-udp01`) | 16개, 157개 통과 | 16개, 157개 통과(시험 시간 171.3 s) | 통과 | 보강 전의 판 |

MATLAB 전체 157개의 내역(최종): `tCwToneSource` 7, `tSdrpPacket` 16, `tSgApp` 29, `tSgAppText` 21, `tSgSettings` 18, `tSignalSource` 41, `tVirtualBoard` 25. 모두 통과. `tSgApp` 등은 HEAD(`43e136c`)의 판이고 다른 세션의 커밋하지 않은 `sg-scpi` 변경은 들어 있지 않다.

### 시험이 확인한 것 (설계의 시험 표와 대응)

| 설계의 시험 | 시험 이름 | 결과 |
| --- | --- | --- |
| 상수 | MATLAB `transportConstants`, Python `test_constants` | 통과 |
| TRANSPORT 벡터 18개: 읽은 네 칸, 값 검사의 status(0이 5개, −22가 13개), −22의 이유가 비어 있지 않음, status 0은 만든 바이트열이 같음 | MATLAB `transports`, Python `test_vectors` | 통과 |
| 제안 6절의 예(FR-24): 헤더와 Payload를 이은 24바이트 | MATLAB `transportMessages`, Python `test_messages`, `test_example_bytes`(벡터 파일을 거치지 않고 한 번 더 적은 것) | 통과 |
| 헤더와 ACK의 새 항목(type 19, cmd_type 19 네 개) | 지금의 MATLAB `headers`, `acks`와 Python `test_headers`, `test_acks`가 새 항목을 함께 돈다 | 통과 |
| 길이 오류: 0, 7, 9바이트, (MATLAB) uint8이 아닌 값 | MATLAB `transportErrors`, Python `test_bad_length` | 통과 |
| 값 범위: 256, −1, 65536, (MATLAB) 0.5 | MATLAB `transportErrors`, Python `test_pack_range` | 통과 |
| 크기 한도: 360, 180. 한도에서 만든 DATA가 정확히 1,472바이트, 하나 더하면 넘음. 채널 수 0, 3은 오류 | MATLAB `udpLimits`, Python `test_max_pkt_samples`, `test_message_size`, `test_size_matches_packed_data`, `test_limit_from_ch_mask` | 통과 |
| `seq` 판정 표 13행(같음, 3개 건너뜀, 늦게 옴, 중복, 2^32 넘김, d = 2^31 − 1과 2^31의 경계 양쪽) | Python `test_table` | 통과 |
| `seq` 판정의 이어짐: 2^32 − 3부터 6개, 하나 늦고 하나 중복 → 받음 5, 잃은 1, 늦게 옴·중복 2 | Python `test_stream`, `test_no_loss_stream`, `test_far_ahead_first` | 통과 |
| 이름 | Python `test_type_name` | 통과 |

## 시험이 실패할 수 있는지 (일부러 고장 낸 사본)

계획에는 없던 확인이다. 코드 한 곳을 틀리게 바꾼 사본마다 시험을 돌려 실패하는지 봤다. PC, 합성, 최종 판. 예상은 "사본마다 시험이 하나 이상 실패한다"이다. 사본을 만들고 Python 시험을 돌리는 스크립트는 `b1_mutants.py`, MATLAB 사본을 하나씩 `matlab -batch`로 돌린 명령은 `run-matlab-mutants.sh`, 결과는 `mutants-python.log`, `mutants-matlab.log`이고 모두 `output/pc-run-udp02/`에만 있다(커밋하지 않음).

| 대상 | 사본 수 | 잡은 수 | 못 잡은 것 |
| --- | --- | --- | --- |
| `sdrp_udp.py` (PC, Python 3.12.10, 20:39:52 시작. 시각은 로그에 없고 실행할 때 `date`로 봄) | 20 | 20 | 없음 |
| `+sdrp/`의 MATLAB 함수와 `Type.m` (PC, MATLAB R2026b, 20:43:04–20:47:22) | 17 | 17 | 없음 |

- Python 사본: `seq` 경계(`>=`를 `>`로), 다음 기대값이 2^32에서 돌아가지 않음, 손실 수 0, 버릴 때 기대값을 바꿈, `reserved0`·`reserved1` 검사 빠짐(각각), UDP 포트 0 검사 빠짐, TCP 포트 검사 빠짐, `data_transport` 2 받아들임, 빅 엔디언, `reserved1`을 부호 있는 수로, 한도 1500, type 0x14, 긴 Payload 받아들임, 채널 수 3 받아들임, 크기 계산에서 머리 16바이트 빠짐, `reserved0`에 1을 채워 보냄, 예약 칸을 UDP일 때만 검사, 포트를 아래 바이트만 봄, `reserved1`을 양 끝 바이트만 봄.
- MATLAB 사본: 포트 바이트 순서 뒤집음, `reserved1`·`reserved0` 검사 빠짐(각각), UDP 포트 0 검사 빠짐, TCP 포트 검사 빠짐, `data_transport` 2를 TCP로 봄, 한도 1500, type 20, 긴 Payload 받아들임, `reserved1`을 부호 있는 수로, uint8이 아닌 입력 받아들임, 채널 수 3 받아들임, `reserved0`에 1을 채워 보냄, 포트 범위 검사 빠짐, 예약 칸을 UDP일 때만 검사, 포트를 아래 바이트만 봄, `data_transport` 범위 검사 빠짐.
- 1차(보강 전의 시험, `pc-run-udp01`)에서도 그때 만든 Python 17개와 MATLAB 14개를 모두 잡았다. 1차에 없던 사본은 Python 세 개(예약 칸을 UDP일 때만 검사, 포트를 아래 바이트만 봄, `reserved1`을 양 끝 바이트만 봄. 보강한 벡터가 잡음)와 MATLAB 세 개(예약 칸을 UDP일 때만 검사, 포트를 아래 바이트만 봄: 보강한 벡터가 잡음. `data_transport` 범위 검사 빠짐: `transportErrors`가 잡음)이다. 이 여섯은 보강 전의 시험으로 돌려 보지 않았다.
- 젯슨에서는 하지 않았다.

## 가져온 세 파일 (SHA-256)

| 파일 | 작업 폴더의 파일(CRLF) | 커밋 `43e136c`의 내용(LF) = 임시 폴더 = 젯슨에 옮긴 것 | README의 표 |
| --- | --- | --- | --- |
| `sdrp.py` | `890fe0bc83d3…` | `1381f0b2840d…` | 두 값 모두 있음(고친 뒤) |
| `board_sim.py` | `d719b7d449d7…` | `0db03ca72447…` | 두 값 모두 있음 |
| `pc_client.py` | `ca0df5f59ea8…` | `e58381ec89f9…` | 두 값 모두 있음 |

- 세 파일의 내용은 바뀌지 않았다. `git status`에 나오지 않고, 이 저장소에 들여온 커밋(`72c0e44`) 뒤로 이 세 파일을 고친 커밋이 없다.
- 완료 조건 "SHA-256이 README와 같다"는 **통과**다: 작업 폴더의 세 파일의 값이 `43e136c`의 README 표(이 단위에서 고치기 전)와 같다(PC, `sha256sum`). README를 고치지 않아도 성립한다.
- 이와 별도로, 그 표의 값은 README가 적은 "LF 기준"이 아니라 CRLF 파일의 값이었다. 커밋된 내용(LF)의 값은 원본 저장소의 커밋(`ae5216b`)에 든 내용의 값과 같다(PC에 있는 원본 저장소에서 `git cat-file`로 확인). README에는 원래 표를 그대로 두고 LF 값 표를 더했으며 틀린 설명을 고쳤다(계획에 없음, 승인 때 확인).
- 이번 시험(임시 폴더, 젯슨)은 LF 사본으로 돌았다. 이전 작업의 젯슨 사본이 어느 쪽이었는지는 확인하지 않았다.

## 검토 (`icd-checker`, 1차 판, 20:30–20:36)

읽기 전용 보조 에이전트가 제안 원고 6절, 8.1–8.3과 ICD v1.0의 표에서 바이트열을 따로 계산해 견줬다. PC에서 Python만 실행했고 MATLAB 코드는 읽기만 했다. 검토 대상은 1차 판이다. 검토 보고는 대화에만 있고 파일로 남기지 않았다.

| 항목 | 결과 |
| --- | --- |
| 벡터의 바이트열(헤더 1, ACK 4, `transports` 11, 메시지 1) | 17개 모두 직접 계산한 값과 같음 |
| 제안 6절의 예와 `transport_messages` | 24바이트가 같음 |
| 값 검사와 제안 8.1 | 조건 네 개가 원고와 같고, 두 구현의 조건과 순서가 같음. 네 조건이 모두 −22라 순서로 status가 달라지는 입력은 없음 |
| 크기 한도와 8.2 | 1,472, 32, 360, 180이 맞고 두 구현의 식이 같음 |
| `judge_seq`와 8.3 | 표 13행의 기대값에 틀린 것 없음. 경계와 2^32 넘김이 맞음 |
| 지금의 형식(ICD v1.0)을 바꿨는지 | 바꾸지 않음. 가져온 세 파일, `test_vectors.py`, `Type.m`을 뺀 `+sdrp/` 파일 10개, 지금의 벡터 값이 그대로 |
| 틀림 | 0개 |

검토의 지적과 처리:

| 지적 | 처리 |
| --- | --- |
| 포트의 위 바이트, `reserved1`의 가운데 바이트, TCP일 때의 예약 칸, `reserved0` 255를 보는 벡터가 없음 | 벡터 7개를 더함(검토가 계산한 바이트열을 필드 정의에서 다시 계산해 확인) |
| `seq` ≠ 0인 TRANSPORT 메시지가 없음 | `transport_messages`에 `seq` 3, TCP를 더함 |
| 인수가 `ch_mask`가 아니라 채널 수라서 `ch_mask` 2를 그대로 넘기면 오류 없이 180이 나옴 | `test_limit_from_ch_mask`를 더함(`ch_mask` 1, 2, 3 → 360, 360, 180). 다음 단위의 시험에 "UDP, `ch_mask` 2, `pkt_samples` 360 → 받아들임"을 넣는다 |
| 멀리 앞선 `seq` 하나를 받으면 뒤따르는 스트림이 따라잡을 때까지 모두 버려짐(8.3에 다시 맞추는 규칙이 없음) | 코드는 원고대로 둠. `test_far_ahead_first`로 지금의 동작을 적어 둠(기대값 0에 7, 이어 0–9 → 받음 3, 손실 7, 늦게 옴 8). 아래 "발견한 것" 3 |
| MATLAB에 빈 입력, `packTransport(-1, 0)`, status의 형(int32) 확인이 없음 | `transportErrors`, `transports`에 더함 |
| `unpack_transport`의 설명글에 "길이는 부르기 전에 본다"가 없음(MATLAB에는 있음) | 설명글에 더함 |
| README의 "`board_sim.py`는 −38로 답함"은 전송 중이 아닐 때만 맞음 | README에 "(전송 중이 아닐 때. 전송 중에는 −22)"를 더함 |
| README의 해시 표가 "LF 기준"이라는 설명과 다름 | 위 "가져온 세 파일" |
| `max_pkt_samples(1.0)`이 실수 360.0을 돌려줌, `data_message_size`가 인수를 검사하지 않음, 이유 글의 문장 부호가 MATLAB(–)과 Python(-)에서 다름 | **고치지 않음.** 사소하고 설계가 요구하지 않는다고 본 것은 작성자(AI 도우미)의 판단이다(승인 때 확인) |

`docs/interface.md`의 새 소절은 아직 없어서 검토하지 못했다.

## 참고 측정 U1: `judge_seq` 한 번의 시간

합격 기준이 아니다. `viewer-udp` 3.2의 데이터그램당 시간 계산에 참고한다.

- 방법: `timeit.repeat`으로 `judge_seq(seq, expected)`를 100,000번 부르는 묶음을 31번 재고 첫 묶음(준비 실행)을 뺐다. 아래 값은 **묶음 30개의 호출당 평균**에 대한 중앙값과 95번째 백분위수(가장 가까운 순위, 30개 가운데 29번째)이다. 호출 하나하나의 분포가 아니다.
- 잰 값에는 `timeit`이 부르는 `lambda` 한 겹의 시간이 들어 있다. 같은 방법으로 빈 함수를 잰 값(baseline)을 함께 적는다.
- 스크립트: `output/run-052/u1_judge_seq.py`(커밋하지 않음). 명령은 `python3 u1_judge_seq.py sw/shared/sdrp`. 입력은 합성(정해 둔 `seq`, 기대값 쌍).

**젯슨** (Python 3.6.9, MAXN, `run-052`, 20:39:05–20:39:28, 단위 ns/호출, 묶음 30개)

| 경우 | 중앙값 | 95번째 백분위수 | 최소 | 최대 |
| --- | --- | --- | --- | --- |
| baseline(빈 함수) | 816.8 | 825.9 | 810.5 | 829.4 |
| 받음, d = 0(정상) | 1,518.9 | 1,523.2 | 1,509.0 | 1,524.1 |
| 받음, d = 3(손실 3) | 1,540.1 | 1,545.2 | 1,535.5 | 1,546.2 |
| 받음, 2^32 넘김(기대 2^32 − 1, 받은 0) | 1,735.2 | 1,740.0 | 1,729.7 | 1,741.2 |
| 버림(늦게 옴) | 1,509.2 | 1,531.5 | 1,496.2 | 1,535.7 |

- 온도(°C, AO, CPU, GPU, PLL, PMIC-Die, thermal-fan-est): 앞 43.0, 36.0, 34.5, 36.0, 50.0, 34.5 / 뒤 44.5, 39.0, 35.0, 36.0, 50.0, 36.75. 메모리 available 앞 1,220, 뒤 1,220 MB(앞뒤의 순간값. 실행 중의 사용량은 재지 않았다). 단위 시험과 U1을 이어서 돌린 앞뒤의 값이다.
- 1차(`run-051`, 20:29:44–20:30:05. `judge_seq`는 최종 판과 같은 코드)의 중앙값은 baseline 758.1, 정상 1,411.4, 손실 3 1,385.6, 2^32 넘김 1,646.7, 버림 1,382.5 ns였다(95번째 백분위수 761.7, 1,429.1, 1,409.4, 1,674.4, 1,415.3). `run-051`의 온도는 앞 43.5, 36.0, 38.0, 36.0, 50.0, 36.5 / 뒤 44.0, 37.0, 35.0, 36.5, 50.0, 38.0, available은 앞 1,193, 뒤 1,194 MB였다. 두 회차의 중앙값 차이(경우에 따라 5.4–11.2 %, 최종이 더 느림)의 원인은 찾지 않았다. 젯슨 데스크톱이 켜져 있었고 CPU를 고정하거나 다른 프로세스를 멈추지 않았다.

**PC** (Python 3.12.10, Ryzen 7 8845HS, 20:40:00, 단위 ns/호출, 묶음 30개. 젯슨의 값으로 쓰지 않는다)

| 경우 | 중앙값 | 95번째 백분위수 | 최소 | 최대 |
| --- | --- | --- | --- | --- |
| baseline(빈 함수) | 64.2 | 77.3 | 61.3 | 81.5 |
| 받음, d = 0(정상) | 113.5 | 123.7 | 112.4 | 131.4 |
| 받음, d = 3(손실 3) | 114.8 | 124.5 | 112.3 | 126.0 |
| 받음, 2^32 넘김 | 135.6 | 146.1 | 133.0 | 146.9 |
| 버림(늦게 옴) | 105.8 | 116.3 | 102.7 | 117.1 |

- PC 1차(20:30:20)의 중앙값은 62.0, 110.0, 110.0, 132.9, 102.7 ns였다.

**계산 (실측 아님).** 젯슨에서 `judge_seq` 호출 한 번을 `run-052`의 가장 큰 중앙값 1.74 µs(한 겹의 호출 시간 포함)로 보면, 데이터그램마다 한 번 부를 때 초당 드는 시간은 다음과 같다.

| 조건 | 초당 데이터그램 | `judge_seq`에 드는 시간 |
| --- | --- | --- |
| 1 MS/s, 1채널, `pkt_samples` 360 | 2,778 | 약 4.8 ms/s (코어 하나의 0.5 %) |
| 2 MS/s, 2채널, `pkt_samples` 180 | 11,111 | 약 19 ms/s (코어 하나의 1.9 %) |

데이터그램 하나를 받는 데 드는 전체 시간(소켓 읽기, 헤더 검사, 복사)은 재지 않았다. `viewer-udp` 3.2에서 젯슨에서 잰다.

## 요구사항과 완료 조건

| 항목 | 확인 | 결과 |
| --- | --- | --- |
| FR-24: 공유 벡터에 TRANSPORT(UDP, TCP)와 ACK(0x13)를 더하고 MATLAB과 Python이 같은 벡터로 시험 | MATLAB `tSdrpPacket`(PC), Python `test_udp.py`·`test_vectors.py`(PC, 젯슨) | 통과(PC MATLAB, PC Python, 젯슨 Python) |
| FR-24: TRANSPORT(UDP, 포트 50000)가 제안 6절의 예와 같음 | `transportMessages`, `test_messages`, `test_example_bytes`, 검토의 독립 계산 | 통과 |
| FR-26 가운데 통신 형식 문서 | `sw/shared/sdrp/README.md`는 씀. `docs/interface.md`는 미룸. FR-26의 합격 기준은 "ICD 검토와 문서 검토의 지적을 모두 반영"인데, ICD 검토의 사소한 지적 세 가지는 반영하지 않았다(위 "검토"의 표 마지막 행) | **일부만 끝남** |
| B1 완료 조건: MATLAB, PC, 젯슨에서 시험 통과 | 위 "단위 시험" | 통과 |
| B1 완료 조건: 가져온 세 파일의 SHA-256이 README와 같음 | 위 "가져온 세 파일" | 통과(작업 폴더의 세 파일 = `43e136c`의 README 표, PC). 별도로 README의 "LF 기준" 설명이 틀려 LF 값 표를 더하고 설명을 고침(계획에 없음, 승인 때 확인) |
| B1 완료 조건: 지금 시험이 모두 통과 | MATLAB 전체, Python 공유 형식, 표시기(PC) | 실행한 것은 모두 통과(MATLAB 157, Python 공유 형식 22, 표시기 124). 표시기의 창 시험 17개는 이 단위에서 실행하지 않았다(확인 못 함) |

FR-01, FR-04, FR-13, FR-16, FR-19는 이 단위의 함수를 쓰지만 동작은 `sg-udp`와 `viewer-udp`가 만들고 거기서 시험한다. 이 단위에서는 확인하지 않았다.

## 구현하면서 계획과 달라진 것

1. **`docs/interface.md`를 쓰지 못했다.** 다른 세션의 `sg-scpi` 3.4가 이 파일을 고치는 중이고 커밋되지 않았다(20:30에 그 세션이 "승인을 받으면 커밋하고 해시를 알리겠다"고 알림). 설계(3.3 "바꿀 파일")에 정한 대로 이 파일만 미룬다. 넣을 문안은 아래에 있다. 가정: 그 커밋이 나오면 바로 이 문안을 넣고 `icd-checker`로 검토한 뒤 그때 진행 중인 단계의 커밋에 넣는다(승인 때 확인).
2. **README의 해시 표를 고쳤다(계획에 없음).** 위 "가져온 세 파일". 기록된 값은 지우지 않고, 커밋된 내용(LF)의 값을 더하고 틀린 설명("LF 기준")을 고쳤다. 가져온 세 파일은 고치지 않았다.
3. **시험을 더했다(계획에 없음).** 검토의 제안에 따라 벡터 7개, 메시지 1개, Python 시험 2개(`test_limit_from_ch_mask`, `test_far_ahead_first`), MATLAB 확인 3개(빈 입력, `packTransport(-1, 0)`, status의 형)를 더했고, 고장 낸 사본으로 시험이 실패하는지 확인했다.
4. FR-24의 문장은 Python 시험을 `tests/test_vectors.py`라고 적었지만, 가져온 모듈의 시험 파일을 고치지 않으려고 새 파일 `tests/test_udp.py`에 썼다(설계에서 정함). `test_vectors.py`는 고치지 않았고, 그 안의 `test_headers`, `test_acks`가 새 헤더·ACK 항목을 함께 돈다.

## 발견한 것과 확인하지 못한 것

### 발견한 것

1. **길이가 틀린 TRANSPORT의 처리가 다른 명령과 다르다.** `docs/interface.md`는 "`payload_len`이 정해진 길이와 다른 명령은 응답 없이 연결을 닫음"이고, 제안 8.1은 TRANSPORT의 길이 오류에 −22로 답한다(요구사항 FR-01에 이미 적힌 차이). `unpackTransport`와 `unpack_transport`는 길이가 틀리면 오류를 내므로, `sg-udp`의 가상 보드는 이 함수를 부르기 전에 길이를 보고 −22로 답해야 한다. 그러지 않으면 지금의 "연결 닫기" 경로로 흘러간다. 두 함수의 설명글에 적어 두었다.
2. **제안 8.1은 −22 조건과 −5 조건(UDP 송신 준비 실패)이 겹칠 때의 순서를 정하지 않았다.** `sg-udp` 3.1에서 정한다.
3. **제안 8.3에는 `seq`를 다시 맞추는 규칙이 없다.** 멀리 앞선 `seq` 하나(1 ≤ d < 2^31)를 받으면 그 뒤의 스트림은 따라잡을 때까지 모두 "늦게 옴"으로 버려진다. 앞 스트림의 데이터그램이 섞이는 경우가 그렇고, 제안 8.6은 START마다 새 포트를 권한다. 받는 쪽이 이를 막는 방법(새 포트, 출발 주소 거르기, `n_blocks` ≥ 1일 때 `seq` ≥ `n_blocks`의 처리)은 `viewer-udp` 3.1에서 정한다.
4. **한도 함수의 인수는 채널 수다.** `ch_mask` 2(RX2만)는 1채널이므로 360이다. `ch_mask`를 그대로 넘기면 오류 없이 180이 나온다. 부르는 쪽은 MATLAB `1 + (chMask == 3)`, Python `len(sdrp.channels_of(ch_mask))`로 바꿔 넘긴다.
5. 팀 SDR 저장소로 옮길 때 `Type.m`의 실험 상수 블록과 벡터의 type 19 항목을 떼어 낼지는 정하지 않았다. 지금은 주석과 `about` 문장으로만 구분된다(`/port-to-sdr` 때 정함).

### 확인하지 못한 것

- `docs/interface.md`의 UDP 소절(쓰지 않음, 검토하지 않음).
- UDP로 실제로 보내고 받는 동작, 소켓, 손실과 순서 바뀜이 있는 망에서의 `judge_seq`의 쓰임. 이 단위에는 그 코드가 없다.
- 표시기의 창 시험 17개(PC에 PyQt5가 없어 건너뜀)와 젯슨에서의 표시기 시험. 이 단위는 표시기 코드를 고치지 않았다.
- MATLAB 함수에 대한 검토는 코드 읽기였다(검토 에이전트는 MATLAB을 실행하지 않음). MATLAB 쪽의 근거는 단위 시험과 고장 낸 사본이다.
- 고장 낸 사본은 PC에서만 했다.
- IPv6(한도 1,452바이트)은 만들지 않았다(설계에서 IPv4만으로 정함).
- 실제 보드와 실제 SDR은 쓰지 않았다.

## `docs/interface.md`에 넣을 문안 (제안)

"IQ 스트림" 절의 "영향받는 프로그램" 앞에 소절로 넣는다. 맨 위 표의 "IQ 스트림" 행에도 "UDP 모드는 실험 기능(형식 코드만 있음)"을 덧붙인다. `sg-udp`, `viewer-udp`가 끝날 때마다 "구현 상태"를 고친다.

```markdown
### UDP 모드 (실험 기능, 팀 ICD 확장 제안)

**팀 SDR ICD v1.0에 없는 기능입니다.** 팀에 제안한 확장([`proposals/sdr-icd-udp-draft.md`](proposals/sdr-icd-udp-draft.md))을 이 저장소에서 먼저 만들어 보는 것이고, 기본 전송은 TCP입니다. 팀이 확장을 다르게 정하면 그에 맞춥니다. 아래는 요약이고 기준은 제안 원고입니다.

| 항목 | 내용 | 제안 원고 |
| --- | --- | --- |
| 무엇이 UDP로 가는가 | DATA만. CONFIG, START, STOP, TRANSPORT와 ACK는 TCP로 간다 | 4절, 7절 |
| 고르는 방법 | 표시기가 START 전에 TRANSPORT(0x13)를 보낸다(CONFIG 앞이든 뒤든 됨). 보내지 않으면 TCP(ICD v1.0과 같음). 그 TCP 연결 하나에만 적용된다 | 7절, 8.1, 8.6, 8.8 |
| TRANSPORT의 Payload(8바이트, 리틀 엔디언) | 오프셋 0 uint8 `data_transport`(0 = TCP, 1 = UDP), 1 uint8 `reserved0`(0), 2 uint16 `udp_port`(UDP일 때 표시기가 받을 포트 1–65535, TCP일 때 0), 4 uint32 `reserved1`(0) | 6절 |
| 예 | `seq` 0, UDP, 포트 50000: 헤더 `53 44 52 50 01 13 00 00 00 00 00 00 08 00 00 00`, Payload `01 00 50 C3 00 00 00 00` | 6절 |
| ACK(0x13)의 `status` | 0: 다음 START부터 적용. −22: 값 오류(`data_transport`가 0, 1이 아님, 예약 칸이 0이 아님, UDP인데 포트 0, TCP인데 포트가 0이 아님), `payload_len`이 8이 아님, 전송 중, 지금 설정의 DATA가 한도를 넘음. −5: 보드가 UDP 송신을 준비하지 못함. −38: TRANSPORT를 모르는 보드(표시기는 TCP로 계속) | 8.1, 8.8 |
| 데이터그램 | 하나 = DATA 메시지 하나. 32 + `pkt_samples` × 채널 수 × 4 ≤ 1,472바이트(IPv4). `pkt_samples`는 1채널 360, 2채널 180까지 | 8.2 |
| UDP로 보내는 DATA의 `seq` | TCP의 `seq`와 따로, START마다 0부터 센다. 받는 쪽은 d = (`seq` − 기대값) mod 2^32로 판정한다: 0은 정상, 1 ≤ d < 2^31은 d개를 손실로 세고 받음, d ≥ 2^31은 늦게 왔거나 중복이라 버림 | 8.3 |
| `first_sample` | 보드가 보내지 않고 건너뛴 샘플도 센다. 빠진 샘플 수 = 받은 값 − 기대값 | 8.3 |

다른 명령과 다른 점: 길이가 틀린 명령에 가상 보드는 응답 없이 연결을 닫지만(위 "ICD가 정하지 않은 상황의 처리"), 길이가 틀린 TRANSPORT에는 제안 8.1대로 ACK(−22)로 답하고 연결을 둔다. 팀이 길이 오류의 처리를 정하면(위 "팀에 확인할 것" 2) 둘 다 그에 맞춘다.

구현 상태(2026-12-05): 형식과 계산만 있다. MATLAB `+sdrp/`의 `packTransport`, `unpackTransport`, `checkTransport`, `udpMaxPktSamples`와 Python `sw/shared/sdrp/sdrp_udp.py`이고, 공유 시험 벡터(`packet_vectors.json`의 TRANSPORT 항목)로 PC(MATLAB R2026b, Python 3.12)와 젯슨(Python 3.6.9)에서 단위 시험만 했다. SG와 표시기는 아직 TRANSPORT를 쓰지 않으며, UDP로 보내고 받는 동작은 만들지 않았다.

영향받는 프로그램: PC 프로그램(MATLAB SG)과 젯슨 프로그램(표시기)은 뒤의 작업 단위(`sg-udp`, `viewer-udp`)에서 바뀐다. 지금은 두 프로그램의 동작이 바뀌지 않았다. 팀 SDR 프로젝트의 보드 펌웨어와 PC 프로그램은 바뀌는 것이 없다.
```

## 남은 일

- `docs/interface.md`에 위 문안을 넣고 검토한다(`sg-scpi` 커밋 뒤).
- 다음 단위에 넘기는 것: 위 "발견한 것" 1–4.
