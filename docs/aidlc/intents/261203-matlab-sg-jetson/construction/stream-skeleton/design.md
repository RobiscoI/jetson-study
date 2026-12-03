# 작업 단위 설계: stream-skeleton

<!-- construction/<unit>/design.md로 복사해 사용합니다. -->

- 묶음: B1 (`feature/iq-stream-skeleton`)
- 관련 요구사항: FR-05, FR-07, FR-20, FR-21, FR-30, FR-31(기본), NFR-07, NFR-08
- 관련 결정: ADR-01, ADR-02, ADR-03, ADR-05, ADR-06, ADR-07
- 목적: 입력부터 출력까지 이어지는 가장 작은 경로를 만들고, 설계에서 확인하지 못한 세 가지를 측정한다.

## 3.1 기능 설계

### 동작

```text
PC                                              젯슨
run_skeleton_tone.m                             python3 -m iqviewer
  CwToneSource ─► IqStreamSender ── TCP 30100 ─► Receiver(스레드) ─► 버퍼 ─► 스펙트럼 창
  (블록 단위 생성)  (헤더 + 본문)                  (헤더 검사, 손실 계산)       (화면 타이머)
```

**PC (MATLAB)**

1. `IqStreamSender`가 젯슨에 접속하고 설정 패킷을 보낸다.
2. `timer`가 일정한 주기로 돌면서, 지금까지 보냈어야 할 샘플 수에서 이미 보낸 수를 뺀 만큼을 `CwToneSource`로 만들어 데이터 패킷으로 보낸다.
3. 한 번에 만들 수 있는 양에는 상한이 있다. 상한에 걸리면 샘플을 버리지 않고 다음 주기로 넘기며, 밀린 시간을 기록한다.
4. 정해진 시간이 지나거나 사용자가 멈추면 연결을 닫고 결과(보낸 샘플 수, 실제 속도, 가장 크게 밀린 시간)를 출력한다.

이 단위에는 SG 화면이 없다. 스크립트에 샘플률, 톤의 주파수 오프셋, 크기, 실행 시간을 적어 실행한다.

**젯슨 (Python)**

1. 수신 스레드가 포트를 열고 송신기 하나를 받는다.
2. 헤더 32바이트를 읽어 검사하고 본문을 읽는다. 설정 패킷이면 설정을 갱신하고, 데이터 패킷이면 샘플 번호가 이어지는지 확인한 뒤 버퍼에 넣는다.
3. 화면 타이머가 버퍼의 최신 구간으로 스펙트럼을 계산해 그리고, 상태 줄(연결 상태, 샘플률, 받은 샘플률, 손실 수, 순서 오류 수, 초당 그리기 횟수)을 갱신한다.
4. 연결이 끊기면 상태를 표시하고 다시 접속을 기다린다.
5. `--no-gui` 옵션을 주면 창 없이 받기만 하고 통계를 1초마다 출력한다(처리량 측정용).

**시험용 송신기 (Python)**

PC나 젯슨에서 도는 `test_sender.py`가 같은 형식으로 톤을 보낸다. 최대 속도로 보내기, 샘플 번호 건너뛰기, 잘못된 헤더 보내기를 옵션으로 고를 수 있다. MATLAB 없이 표시기를 시험하고, 손실 검사(FR-30)를 확인하는 데 쓴다.

### 입출력

| 신호·레지스터·함수 | 방향 | 폭·형식 | 설명 |
| --- | --- | --- | --- |
| IQ 스트림 | PC → 젯슨 | `docs/interface.md`의 패킷 | TCP 30100 |
| `sdrq.packHeader(type, streamId, seq, sampleIndex, payloadLen)` | MATLAB 함수 | 출력: `uint8` 32개 | 헤더 만들기 |
| `sdrq.unpackHeader(bytes)` | MATLAB 함수 | 입력: `uint8` 32개, 출력: 구조체 | 헤더 읽기(시험용) |
| `sdrq.configPayload(cfg)` | MATLAB 함수 | 출력: UTF-8 JSON `uint8` | 설정 패킷 본문 |
| `CwToneSource(fs, freqOffset, levelDbfs)` / `step(n)` | MATLAB 클래스 | 출력: `int16` n×2 (I, Q) | 샘플 번호를 이어가며 n개 생성 |
| `IqStreamSender(host, port)` / `sendConfig(cfg)` / `sendSamples(iq)` / `close()` | MATLAB 클래스 | | 접속, 패킷 번호와 샘플 번호 관리, 전송. 오류는 식별자가 있는 예외로 알림 |
| `iqviewer.packet.parse_header(buf)` / `build_header(...)` | Python 함수 | `bytes` 32개 ↔ 이름 있는 튜플 | 헤더 읽기와 만들기 |
| `iqviewer.receiver.Receiver(bind, port)` | Python 클래스 | | 수신 스레드. `latest(n)`으로 최신 샘플, `stats()`로 통계를 돌려줌 |
| `iqviewer.dsp.spectrum_dbfs(iq, full_scale, nfft, navg)` | Python 함수 | 입력: `int16` 배열, 출력: dBFS 배열 | 창 함수와 평균을 적용한 전력 스펙트럼 |
| `python3 -m iqviewer [--bind 주소] [--port 번호] [--no-gui]` | 명령 | | 표시기 실행 |
| `test_sender.py [--host] [--port] [--rate] [--freq] [--level] [--seconds] [--max-speed] [--skip N] [--bad-magic]` | 명령 | | 시험용 송신기 |

설정 패킷의 JSON은 필수 항목만 보낸다(`sample_rate_hz`, `center_freq_hz`, `sample_format`, `full_scale`, `output_on`). `signal` 항목은 `sg-signals` 단위에서 정한다.

### 상태와 제어

**송신기 (`IqStreamSender`)**

| 상태 | 들어오는 조건 | 동작 |
| --- | --- | --- |
| 끊김 | 처음, `close()`, 전송 오류 | 전송 요청을 받으면 오류를 낸다 |
| 연결됨 | 접속 성공 | 스트림 번호를 1 늘리고 패킷 번호와 샘플 번호를 0으로 되돌린다. 설정 패킷을 먼저 보내야 데이터를 보낼 수 있다 |

- 접속 실패, 쓰기 시간 초과, 상대가 끊은 경우를 서로 다른 오류 식별자로 구분해 알린다. 오류를 삼키지 않는다.

**수신기 (`Receiver`)**

| 상태 | 들어오는 조건 | 동작 |
| --- | --- | --- |
| 대기 | 처음, 연결이 끊긴 뒤 | 접속을 기다린다 |
| 설정 대기 | 송신기 접속 | 설정 패킷이 올 때까지 기다린다. 데이터 패킷이 먼저 오면 오류로 세고 끊는다 |
| 수신 중 | 설정 패킷 수신 | 데이터를 받아 샘플 번호를 검사하고 버퍼에 넣는다 |

- 식별자나 버전이 다르거나, 본문 길이가 4의 배수가 아니거나 상한을 넘으면 오류로 세고 연결을 끊은 뒤 대기로 돌아간다.
- 샘플 번호가 기대값보다 크면 차이만큼 손실로, 작으면 순서 오류로 센다. 그 뒤로는 받은 번호를 기준으로 이어간다.
- 새 스트림(스트림 번호가 바뀜)이 시작되면 손실 계산의 기준을 새로 잡는다. 누적 통계는 지우지 않는다.

## 3.2 비기능 설계

<!-- FPGA 기준 항목입니다. 펌웨어나 PC 프로그램은 메모리, CPU 사용률, 버퍼 크기 등으로 바꿉니다. 정하지 않은 값은 "미정"으로 둡니다. -->

| 항목 | 목표 | 설계 방법 |
| --- | --- | --- |
| 처리율 (샘플/초) | 0.25, 0.5, 1, 2 MS/s. 2 MS/s는 초당 8 MB. 되는지는 측정으로 확인 | 데이터 패킷 하나에 샘플 16384개(본문 65536바이트)를 기본으로 담는다. 2 MS/s에서 초당 약 122개다. 수신기는 본문 1 MiB를 상한으로 검사한다. 측정 결과로 크기를 조정하고 `docs/interface.md`에 확정해 적는다 |
| 전송 주기 | `timer` 주기 50 ms(고정 간격) | 주기마다 밀린 만큼을 한꺼번에 만들어 보낸다. 한 주기에 만드는 양은 0.5초 분량까지로 제한한다 |
| 지연 | 생성부터 화면까지 1초 이내(NFR-02의 일부) | 송신 쪽은 주기 50 ms, 수신 쪽은 화면 타이머 100 ms에 최신 구간만 쓴다. 쌓아 두는 구간이 없다 |
| 샘플 형식 | 16비트 부호 있는 정수, I 다음 Q, 리틀 엔디언 | MATLAB은 배정밀도 실수로 계산해 반올림하고 ±32767로 자른다. Python은 `numpy`의 `<i2`로 읽는다 |
| 톤의 연속성 | 블록을 나눠 만든 결과가 한 번에 만든 결과와 1 이하로 차이 남(FR-05) | 위상을 누적하지 않고 샘플 번호에서 직접 계산한다. `mod(f × n, fs) / fs`를 정수 연산으로 구해 블록 경계와 긴 실행에서도 오차가 쌓이지 않는다 |
| 스펙트럼 | 풀스케일 CW 톤이 0 dBFS로 표시됨 | FFT 4096점, 한(Hann) 창, 8회 평균. 창의 이득과 `full_scale`로 나눠 dBFS로 맞춘다 |
| 메모리 (젯슨) | 표시기 버퍼 고정 크기 | 최신 샘플 약 100만 개(4 MB)를 담는 원형 버퍼 하나. 연결이 길어져도 늘지 않는다 |
| 스레드 (젯슨) | 수신과 화면을 분리 | 수신 스레드 하나와 화면 스레드. 버퍼와 통계는 잠금 하나로 보호하고, 잠근 채로 계산하지 않는다(복사 후 계산) |
| 쓰기 시간 초과 (PC) | 5초 | `tcpclient`의 `Timeout`. 넘으면 오류로 알리고 멈춘다. 기다렸다 이어 보내는 동작(FR-22)은 `sg-app` 단위에서 완성한다 |
| 실행 환경 | PC: MATLAB R2026b. 젯슨: Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1, pyqtgraph(설치 예정) | Python 코드는 3.6 문법만 쓴다. 시험은 표준 `unittest`로 작성한다(젯슨에 pytest 없음) |

## 3.3 구현 계획

<!-- 이 절이 승인되기 전에는 코드를 작성하지 않습니다. -->

### 바꿀 파일

모두 새로 만든다. 기존 소스는 없다.

**PC (MATLAB)**

- [ ] `sw/host/matlab-sg/README.md`: 필요한 MATLAB 제품, 실행 방법, 시험 방법
- [ ] `sw/host/matlab-sg/+sdrq/packHeader.m`, `unpackHeader.m`, `configPayload.m`: 패킷 만들기와 읽기
- [ ] `sw/host/matlab-sg/CwToneSource.m`: 블록 사이가 이어지는 CW 톤 생성
- [ ] `sw/host/matlab-sg/IqStreamSender.m`: 접속, 설정·데이터 패킷 전송, 오류 보고
- [ ] `sw/host/matlab-sg/run_skeleton_tone.m`: `timer`로 톤을 보내는 실행 스크립트
- [ ] `sw/host/matlab-sg/tests/tPacket.m`, `tCwToneSource.m`, `tIqStreamSender.m`: 단위 시험

**젯슨 (Python)**

- [ ] `sw/jetson/iq-viewer/README.md`: 필요한 패키지, pyqtgraph 설치와 제거 방법, 실행 방법, 시험 방법
- [ ] `sw/jetson/iq-viewer/iqviewer/__init__.py`, `__main__.py`: 실행 진입점과 옵션
- [ ] `sw/jetson/iq-viewer/iqviewer/packet.py`: 헤더 읽기와 만들기
- [ ] `sw/jetson/iq-viewer/iqviewer/receiver.py`: 수신 스레드, 손실 검사, 버퍼, 통계
- [ ] `sw/jetson/iq-viewer/iqviewer/dsp.py`: 스펙트럼 계산
- [ ] `sw/jetson/iq-viewer/iqviewer/window.py`: 스펙트럼 창과 상태 줄
- [ ] `sw/jetson/iq-viewer/tools/test_sender.py`: 시험용 송신기
- [ ] `sw/jetson/iq-viewer/tests/test_packet.py`, `test_receiver.py`, `test_dsp.py`: 단위 시험

**공통과 문서**

- [ ] `sw/shared/sdrq-vectors/packet_vectors.json`: 양쪽 단위 시험이 함께 읽는 헤더 시험 벡터
- [ ] `sw/README.md`: `jetson/`과 `shared/` 폴더 설명 추가
- [ ] `docs/interface.md`: 한 패킷의 최대 샘플 수 확정(측정 뒤)
- [ ] `docs/aidlc/intents/261203-matlab-sg-jetson/construction/stream-skeleton/measurements.md`: 아래 측정 M1–M3의 결과

젯슨에 옮겨 설치할 `python3-pyqtgraph`의 `.deb` 파일은 저장소에 넣지 않는다. 받은 주소와 버전만 README에 적는다. 설치(`sudo dpkg -i`)는 관리자 권한이 필요해서 사용자가 직접 실행한다.

### 시험 방법

FPGA용 항목(시뮬레이션, 합성)은 해당하지 않아 PC와 젯슨 프로그램의 시험으로 바꿨다.

**단위 시험** (정상 경로와 오류·경계 상황)

- [ ] 헤더: MATLAB과 Python이 같은 시험 벡터 파일로 만든 32바이트가 벡터와 일치하고, 읽은 값이 원래 값과 같다. 경계값(샘플 번호 2^32 이상, 본문 길이 0)을 포함한다. 식별자·버전이 틀리거나 길이가 32바이트가 아닌 입력은 오류가 난다
- [ ] 톤 생성: 여러 블록(크기가 서로 다른 블록 포함)으로 나눠 만든 결과가 한 번에 만든 결과와 1 이하로 차이 난다. 샘플 번호가 2^32를 넘는 위치에서도 같다. 주파수 오프셋이 ±fs/2 이상이면 오류가 난다. 크기 0 dBFS에서 최댓값이 32767을 넘지 않는다
- [ ] 송신기(MATLAB): PC 안에서 `tcpserver`로 받아 본 바이트열이 설정 패킷 다음에 데이터 패킷 순서이고 번호가 이어진다. 받는 쪽이 없을 때 접속하면 접속 오류가 나고, 설정 패킷 전에 데이터를 보내려 하면 오류가 난다
- [ ] 수신기(Python): 자기 자신에게 접속한 소켓으로 정상 스트림을 보내면 손실 0. 샘플 번호를 N개 건너뛰면 손실 N, 되돌리면 순서 오류 1. 식별자가 틀리면 오류로 세고 끊은 뒤 다시 접속을 받는다. 패킷이 여러 조각으로 나뉘어 도착해도 올바로 읽는다. 송신기가 중간에 끊어도 스레드가 죽지 않는다
- [ ] 스펙트럼: 풀스케일의 −10 dBFS 톤을 넣으면 피크가 해당 칸에 있고 값이 −10 ± 0.5 dBFS다
- [ ] Python 시험은 PC(Python 3.12)와 젯슨(Python 3.6.9) 양쪽에서 돌린다

**통합 시험** (PC ↔ 젯슨, USB 연결)

- [ ] MATLAB에서 1 MS/s, 오프셋 +100 kHz, −10 dBFS 톤을 보내면 젯슨 스펙트럼의 피크가 +100 kHz 칸에 있고 −10 ± 0.5 dBFS다. 손실 0, 순서 오류 0
- [ ] 시험용 송신기로 샘플 번호를 건너뛰면 표시기의 손실 수가 그만큼 늘어난다(FR-30)
- [ ] 전송 중 표시기를 끄면 MATLAB 스크립트가 오류를 알리고 멈춘다. 표시기 없이 실행하면 접속 오류를 알린다

**측정** (결과를 `measurements.md`에 기록. 소스 버전, 도구 버전, 장비와 설정, 절차, 관찰 결과 포함)

| 번호 | 무엇을 재는가 | 방법 | 판단 |
| --- | --- | --- | --- |
| M1 | USB 연결과 수신기의 처리량 | PC에서 시험용 송신기를 최대 속도로 30초, 젯슨은 `--no-gui` | 초당 10 MB 이상이면 2 MS/s 전송이 가능하다고 본다(8 MB에 여유 25%). 못 미치면 A-08에 따라 2 MS/s 제외 또는 유선 랜을 사용자와 정한다 |
| M2 | MATLAB `timer` 방식의 전송 | 0.25, 0.5, 1, 2 MS/s를 각 60초. 받은 샘플률, 가장 크게 밀린 시간, 손실 수 기록 | 받은 샘플률이 설정의 ± 1% 이내이고 손실 0이면 그 샘플률은 통과. 통과하지 못한 샘플률이 있으면 ADR-05를 다시 결정한다 |
| M3 | pyqtgraph 설치와 갱신률 | `.deb` 설치 결과, 1 MS/s에서 스펙트럼의 초당 그리기 횟수, CPU·메모리 사용량 | 설치되고 초당 10회 이상이면 ADR-06 유지. 아니면 다시 결정한다 |

### 승인

- **승인한 사람**: 사용자
- **승인일**: 2026-12-04
