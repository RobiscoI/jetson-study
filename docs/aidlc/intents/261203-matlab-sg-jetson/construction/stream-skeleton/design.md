# 작업 단위 설계: stream-skeleton

<!-- construction/<unit>/design.md로 복사해 사용합니다. -->

- 개정: 2026-12-04. IQ 전송을 팀 SDR ICD v1.0에 맞췄다. 이전 판(2026-12-04 승인)은 `archive/2026-12-04-before-icd/construction/stream-skeleton/design.md`에 있다.
- 묶음: B1
- 관련 요구사항: FR-01(기본), FR-05, FR-07, FR-20, FR-21, FR-23, FR-30, FR-31(기본), NFR-07, NFR-08
- 관련 결정: ADR-01, ADR-02, ADR-03, ADR-05, ADR-06, ADR-07
- 목적: 입력부터 출력까지 이어지는 가장 작은 경로를 만들고, 설계에서 확인하지 못한 세 가지를 측정한다.

## 3.1 기능 설계

### 동작

```text
PC                                                젯슨
run_skeleton_board.m                              python3 -m iqviewer
  CwToneSource ─► VirtualBoard ◄── CONFIG·START ── IcdClient(스레드) ─► 버퍼 ─► 스펙트럼 창
  (블록 단위 생성)  (tcpserver, 5000) ── ACK·DATA ─►  (검사, 손실 계산)        (화면 타이머)
```

**PC (MATLAB)**

1. `VirtualBoard`가 포트를 열고 접속을 기다린다.
2. `timer`가 일정한 주기로 `VirtualBoard.step()`을 부른다. 한 번의 `step()`은 다음 순서로 일한다.
   1. 들어온 바이트를 읽어 완성된 명령(CONFIG, START, STOP)을 모두 처리하고 ACK를 보낸다. 덜 온 명령은 다음 주기로 넘긴다.
   2. 전송 중이면, START부터 지금까지 보냈어야 할 샘플 수에서 이미 보낸 수를 뺀 만큼을 `pkt_samples` 단위로 끊어 `CwToneSource`로 만들고, DATA 메시지 여러 개를 한 번의 쓰기로 보낸다. `pkt_samples`에 못 미치는 나머지는 다음 주기로 넘긴다.
   3. 한 주기에 만들 수 있는 양에는 상한이 있다. 상한에 걸리면 샘플을 버리지 않고 다음 주기로 넘기며, 밀린 시간을 기록한다.
   4. `n_blocks`가 1 이상이면 그 개수를 보낸 뒤 ACK(STOP)을 보내고 전송을 끝낸다.
3. 스크립트를 멈추면 연결을 닫고 결과(보낸 샘플 수, 실제 속도, 가장 크게 밀린 시간)를 출력한다.

이 단위에는 SG 화면이 없다. 스크립트에 톤의 RF 주파수와 크기, 접속을 받을 주소와 포트를 적어 실행한다. 샘플률과 중심 주파수는 표시기가 정한다.

**젯슨 (Python)**

1. 수신 스레드가 가상 보드에 접속해 CONFIG를 보내고 ACK를 확인한 뒤 START를 보낸다.
2. DATA를 받을 때마다 길이, `seq`, `first_sample`을 검사하고 선택한 채널의 샘플을 버퍼에 넣는다.
3. 화면 타이머가 버퍼의 최신 구간으로 스펙트럼을 계산해 그리고, 상태 줄(연결 상태, 수신 설정, 받은 샘플률, 손실 수, `seq` 오류 수, 초당 그리기 횟수)을 갱신한다.
4. 창을 닫으면 STOP을 보내고 ACK(STOP)을 받을 때까지 남은 DATA를 읽어 버린 뒤 연결을 닫는다.
5. 접속할 수 없거나 연결이 끊기면 상태를 표시하고 2초마다 다시 접속한다.
6. `--no-gui` 옵션을 주면 창 없이 받기만 하고 통계를 1초마다 출력한다(처리량 측정용).

이 단위의 표시기에는 수신 설정 화면이 없다. 실행 옵션으로 정한다. 화면은 `viewer-core` 단위에서 만든다.

**참조 구현 (Python, 가져옴)**

개인 교재 저장소의 ICD 실습 코드 세 파일을 고치지 않고 가져온다.

| 파일 | 쓰는 곳 |
| --- | --- |
| `sdrp.py` | 표시기의 패킷 처리. 시험 벡터를 만드는 기준 |
| `board_sim.py` | MATLAB 없이 표시기를 시험하는 모의 보드(RX1에 +fs/16, RX2에 −fs/8 톤) |
| `pc_client.py` | 표시기 없이 가상 보드를 시험하는 클라이언트(순서, 연속성, 크기 검사) |

### 입출력

| 신호·레지스터·함수 | 방향 | 폭·형식 | 설명 |
| --- | --- | --- | --- |
| IQ 스트림 | 명령: 젯슨 → PC, 데이터: PC → 젯슨 | 팀 SDR ICD v1.0 | TCP 5000. `docs/interface.md` |
| `sdrp.packHeader(type, seq, payloadLen)` | MATLAB 함수 | 출력: `uint8` 16개 | 공통 헤더 만들기 |
| `sdrp.unpackHeader(bytes)` | MATLAB 함수 | 입력: `uint8` 16개, 출력: 구조체 | 헤더 읽기. `magic`, `version`이 다르면 오류 |
| `sdrp.unpackConfig(bytes)`, `sdrp.unpackStart(bytes)` | MATLAB 함수 | 입력: `uint8` 24개, 4개 | 명령의 Payload 읽기 |
| `sdrp.packAck(cmdType, status)` | MATLAB 함수 | 출력: `uint8` 8개 | ACK의 Payload |
| `sdrp.packData(firstSample, numCh, iq)` | MATLAB 함수 | `iq`: `int16`, 출력: `uint8` | DATA의 Payload(머리 16바이트 + 샘플) |
| `sdrp.checkConfig(cfg)` | MATLAB 함수 | 출력: 0 또는 −22 | 수신 설정의 범위 검사(ADR-02) |
| `CwToneSource(rfHz, levelDbfs)` / `reset(fcHz, fsHz)` / `step(n)` | MATLAB 클래스 | 출력: `int16` n×2 (I, Q) | 샘플 번호를 이어가며 n개 생성. 대역 밖이면 0 |
| `VirtualBoard(source, bindAddress, port)` / `step()` / `close()` / `Stats` | MATLAB 클래스 | | 접속, 상태 기계, 명령 처리, DATA 전송, 통계 |
| `iqviewer.client.IcdClient(host, port, config)` | Python 클래스 | | 수신 스레드. `latest(n)`으로 최신 샘플, `stats()`로 통계를 돌려줌 |
| `iqviewer.dsp.spectrum_dbfs(iq, full_scale, nfft, navg)` | Python 함수 | 입력: `int16` 배열, 출력: dBFS 배열 | 창 함수와 평균을 적용한 전력 스펙트럼 |
| `iqviewer.dsp.tone_level_dbfs(spectrum, peak_bin)` | Python 함수 | | 피크 주변 칸의 전력을 합한 톤의 크기 |
| `python3 -m iqviewer [--host] [--port] [--fc] [--fs] [--bw] [--ch-mask] [--show-ch] [--gain-mode] [--gain-db] [--pkt-samples] [--full-scale] [--no-gui]` | 명령 | | 표시기 실행. 기본값: 192.168.55.100, 5000, 915 MHz, 1 MS/s, 1 MHz, 1, 1, 0, 0, 4096, 32767 |

### 상태와 제어

**가상 보드 (`VirtualBoard`)**

| 상태 | 들어오는 조건 | 받는 명령과 동작 |
| --- | --- | --- |
| 대기 | 처음, 연결이 끊긴 뒤 | 접속을 기다린다. 접속되면 "설정 전"으로 가고 보내는 쪽 `seq`를 0으로 한다 |
| 설정 전 | 접속됨 | CONFIG: 검사 후 ACK(성공이면 "준비"). START, STOP: ACK(EINVAL) |
| 준비 | CONFIG 성공, 전송 종료 | CONFIG: 다시 설정. START: ACK(성공) 후 "전송 중". 이때 `first_sample`을 0으로, 톤 생성기를 처음으로 되돌린다. STOP: ACK(EINVAL) |
| 전송 중 | START 성공 | STOP: 전송을 끝내고 ACK(STOP, 성공) 후 "준비". CONFIG, START: ACK(EINVAL), 전송 계속. `n_blocks`를 다 보내면 ACK(STOP, 성공) 후 "준비" |

- 알 수 없는 종류에는 ACK(ENOSYS)로 답한다. `magic`·`version`이 다르거나 명령의 길이가 맞지 않으면 응답 없이 연결을 닫고 "대기"로 간다.
- 쓰기가 5초 넘게 끝나지 않거나 상대가 연결을 끊으면 "대기"로 가고, 그 사실을 통계와 출력에 남긴다. 오류를 삼키지 않는다.

**표시기의 수신 스레드 (`IcdClient`)**

| 상태 | 들어오는 조건 | 동작 |
| --- | --- | --- |
| 연결 안 됨 | 처음, 접속 실패, 연결 끊김, 형식 오류 | 2초마다 접속을 시도한다 |
| 설정 중 | 접속됨 | CONFIG를 보내고 ACK를 기다린다. `status`가 0이 아니면 "설정 거부"로 가서 오류 이름을 표시하고 다시 시도하지 않는다 |
| 수신 중 | ACK(START) 성공 | DATA를 받아 검사하고 버퍼에 넣는다. ACK(STOP)이 오면(자동 종료) "정지"로 간다 |
| 정지 중 | 사용자가 닫음 | STOP을 보내고 ACK(STOP)까지 DATA를 읽어 버린다. 3초 안에 오지 않으면 연결을 닫는다 |

- `first_sample`이 기대값보다 크면 차이만큼 손실로 센다. `seq`가 기대값과 다르면 순서 오류로 센다. 그 뒤로는 받은 값을 기준으로 이어간다.
- 다시 접속하면 손실 계산의 기준을 새로 잡는다. 누적 통계는 지우지 않는다.

## 3.2 비기능 설계

<!-- FPGA 기준 항목입니다. 펌웨어나 PC 프로그램은 메모리, CPU 사용률, 버퍼 크기 등으로 바꿉니다. 정하지 않은 값은 "미정"으로 둡니다. -->

| 항목 | 목표 | 설계 방법 |
| --- | --- | --- |
| 처리율 (샘플/초) | 1채널 0.25, 0.5, 1, 2 MS/s. 2 MS/s는 초당 약 8 MB. 되는지는 측정으로 확인 | 표시기의 `pkt_samples` 기본값은 4096(DATA 하나에 16416바이트). 2 MS/s에서 초당 약 488개다. 한 주기의 DATA를 이어 붙여 한 번에 쓴다. 측정 결과로 기본값을 조정한다 |
| 전송 주기 | `timer` 주기 50 ms(고정 간격) | 주기마다 밀린 만큼을 한꺼번에 만들어 보낸다. 한 주기에 만드는 양은 0.5초 분량까지로 제한한다 |
| 명령 반응 | STOP을 받은 뒤 ACK(STOP)까지 0.2초 이내(밀림이 없을 때) | 주기마다 명령을 먼저 처리한다. ICD는 즉시 정지를 요구하지 않는다 |
| 지연 | 생성부터 화면까지 1초 이내(NFR-02의 일부) | 송신 쪽은 주기 50 ms, 수신 쪽은 화면 타이머 100 ms에 최신 구간만 쓴다 |
| 샘플 형식 | 16비트 부호 있는 정수, I 다음 Q, 채널 교차, 리틀 엔디언 | MATLAB은 배정밀도 실수로 계산해 반올림하고 ±32767로 자른 뒤 `typecast`로 바이트를 만든다(PC는 리틀 엔디언). Python은 `numpy`의 `<i2`로 읽는다 |
| 톤의 연속성 | 블록을 나눠 만든 결과가 한 번에 만든 결과와 1 이하로 차이 남(FR-05) | 위상을 누적하지 않고 샘플 번호에서 직접 계산한다. `mod(f × n, fs) / fs`를 정수 연산으로 구해 블록 경계와 긴 실행에서도 오차가 쌓이지 않는다 |
| 스펙트럼 | −10 dBFS CW 톤의 크기가 −10 ± 0.5 dBFS로 표시됨 | FFT 4096점, 한(Hann) 창, 8회 평균. 톤의 크기는 피크와 양옆 칸의 전력을 합해 구한다(한 창에서는 톤이 칸 사이에 있으면 피크 한 칸의 값이 최대 약 1.4 dB 낮게 나오기 때문). 팀 요구사항 SW-02의 FFT 1024/2048은 `viewer-core`에서 선택 항목으로 넣는다 |
| 메모리 (젯슨) | 표시기 버퍼 고정 크기 | 최신 샘플 약 100만 개(4 MB)를 담는 원형 버퍼 하나. 연결이 길어져도 늘지 않는다 |
| 스레드 (젯슨) | 수신과 화면을 분리 | 수신 스레드 하나와 화면 스레드. 버퍼와 통계는 잠금 하나로 보호하고, 잠근 채로 계산하지 않는다(복사 후 계산) |
| 수신 상한 (젯슨) | 잘못된 길이로 메모리를 잡지 않음 | `payload_len`이 `16 + pkt_samples × 채널 수 × 4`를 넘으면 형식 오류로 처리한다 |
| 실행 환경 | PC: MATLAB R2026b. 젯슨: Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1, pyqtgraph 0.10.0(사용자 폴더에 풀어서 씀. 개정 2026-12-04) | Python 코드는 3.6 문법만 쓴다(저장할 때 훅이 확인). 시험은 표준 `unittest`로 작성한다 |

## 3.3 구현 계획

<!-- 이 절이 승인되기 전에는 코드를 작성하지 않습니다. -->

### 바꿀 파일

모두 새로 만든다. 기존 소스는 없다.

구현하면서 추가한 파일과 계획과 달라진 점은 [`measurements.md`](measurements.md)의 "구현하면서 계획과 달라진 것"에 적었다.

**공통 (참조 구현과 시험 벡터)**

- [x] `sw/shared/sdrp/sdrp.py`, `board_sim.py`, `pc_client.py`: `wireless-dsp-learning-hub`의 `jetson/labs/sdrp/python/`에서 고치지 않고 복사(커밋 `ae5216b`)
- [x] `sw/shared/sdrp/README.md`: 출처, 가져온 커밋, 라이선스 상태, 쓰는 방법
- [x] `sw/shared/sdrp/vectors/packet_vectors.json`: 양쪽 단위 시험이 함께 읽는 시험 벡터(헤더, CONFIG, START, ACK, DATA 머리). 값은 ICD의 표에서 손으로 계산해 적고, `sdrp.py`로 만든 결과와 같은지 시험한다
- [x] `sw/shared/sdrp/tests/test_vectors.py`: 시험 벡터와 `sdrp.py`의 일치 확인

**PC (MATLAB)**

- [x] `sw/host/matlab-sg/README.md`: 필요한 MATLAB 제품, 방화벽 규칙, 실행 방법, 시험 방법
- [x] `sw/host/matlab-sg/+sdrp/`: `packHeader.m`, `unpackHeader.m`, `unpackConfig.m`, `unpackStart.m`, `packAck.m`, `packData.m`, `checkConfig.m`, `Type.m`(메시지 코드), `Status.m`(오류 코드)
- [x] `sw/host/matlab-sg/CwToneSource.m`: 블록 사이가 이어지는 CW 톤 생성
- [x] `sw/host/matlab-sg/VirtualBoard.m`: 접속, 상태 기계, 명령 처리, DATA 전송, 통계
- [x] `sw/host/matlab-sg/run_skeleton_board.m`: `timer`로 가상 보드를 돌리는 실행 스크립트
- [x] `sw/host/matlab-sg/tests/tSdrpPacket.m`, `tCwToneSource.m`, `tVirtualBoard.m`: 단위 시험

**젯슨 (Python)**

- [x] `sw/jetson/iq-viewer/README.md`: 필요한 패키지, pyqtgraph 설치와 제거 방법, 실행 방법, 시험 방법
- [x] `sw/jetson/iq-viewer/iqviewer/__init__.py`, `__main__.py`: 실행 진입점과 옵션. `sw/shared/sdrp/`를 찾아 불러온다
- [x] `sw/jetson/iq-viewer/iqviewer/client.py`: 수신 스레드, 검사, 손실 계산, 버퍼, 통계
- [x] `sw/jetson/iq-viewer/iqviewer/dsp.py`: 스펙트럼과 톤의 크기 계산
- [x] `sw/jetson/iq-viewer/iqviewer/window.py`: 스펙트럼 창과 상태 줄
- [x] `sw/jetson/iq-viewer/tests/test_client.py`, `test_dsp.py`: 단위 시험. `test_client.py` 안에 손실과 형식 오류를 일부러 만드는 시험용 모의 보드를 둔다

**문서**

- [x] `docs/interface.md`: 측정 뒤 지원 샘플률 확정
- [x] `docs/environment.md`: 측정한 처리량, 설치한 패키지
- [x] `docs/aidlc/intents/261203-matlab-sg-jetson/construction/stream-skeleton/measurements.md`: 아래 측정 M1–M3의 결과

### 사용자가 직접 할 일

1. **Windows 방화벽 규칙 추가** (관리자 PowerShell, 한 번). 젯슨의 USB 주소에서 오는 포트 5000 접속만 허용한다.

   ```powershell
   New-NetFirewallRule -DisplayName "SDRP 5000 (Jetson USB)" -Direction Inbound -Protocol TCP -LocalPort 5000 -RemoteAddress 192.168.55.1 -Action Allow
   ```

   지울 때: `Remove-NetFirewallRule -DisplayName "SDRP 5000 (Jetson USB)"`

2. **젯슨에 `python3-pyqtgraph` 준비.** (개정 2026-12-04, `implementation-questions.md` Q1의 답 A) AI 도우미가 파일을 받아 젯슨으로 옮기고 `dpkg-deb -x`로 사용자 폴더에 푼다. 사용자가 실행할 명령은 없다. `.deb` 파일은 저장소에 넣지 않는다.
   - 처음 계획은 사용자가 `sudo dpkg -i`를 실행하는 것이었다. 패키지의 의존 관계(`python3-pyqt4 | python3-pyside`) 때문에 쓸 수 없었다.

### 시험 방법

FPGA용 항목(시뮬레이션, 합성)은 해당하지 않아 PC와 젯슨 프로그램의 시험으로 바꿨다.

**단위 시험** (정상 경로와 오류·경계 상황)

- [x] 패킷: MATLAB과 Python이 같은 시험 벡터 파일의 값과 일치하는 바이트를 만들고, 읽은 값이 원래 값과 같다. 경계값(`seq` 2^32 − 1, `first_sample` 2^32 이상, `gain_db` 음수, `status` 음수)을 포함한다. `magic`·`version`이 틀리거나 길이가 맞지 않는 입력은 오류가 난다
- [x] 수신 설정 검사: ADR-02 표의 각 필드에 대해 경계 안쪽 값은 통과하고 바깥 값은 EINVAL이다
- [x] 톤 생성: 여러 블록(크기가 서로 다른 블록 포함)으로 나눠 만든 결과가 한 번에 만든 결과와 1 이하로 차이 난다. 샘플 번호가 2^32를 넘는 위치에서도 같다. RF 주파수가 수신 대역 밖이면 0이 나온다. 크기 0 dBFS에서 최댓값이 32767을 넘지 않는다
- [x] 가상 보드(MATLAB): PC 안에서 `tcpclient`로 접속해 상태 표의 모든 줄을 확인한다. 정상 절차, CONFIG 전의 START, 전송 중의 CONFIG, 전송 중이 아닐 때의 STOP, 알 수 없는 종류, 틀린 `magic`(연결이 닫히고 다시 접속 가능), `n_blocks` = 3의 자동 종료, 명령이 여러 조각으로 나뉘어 도착하는 경우, 두 채널 요청. DATA의 `seq`와 `first_sample`이 이어진다
- [x] 수신 스레드(Python): 시험용 모의 보드로 정상 스트림을 받으면 손실 0. `first_sample`을 N개 건너뛰면 손실 N, `seq`를 건너뛰면 순서 오류 1. `magic`이 틀리면 오류로 세고 다시 접속한다. DATA가 여러 조각으로 나뉘거나 붙어서 도착해도 올바로 읽는다. 모의 보드가 중간에 끊어도 스레드가 죽지 않는다. ACK(EINVAL)을 받으면 "설정 거부"가 된다. STOP 뒤에 오는 DATA를 버리고 ACK(STOP)을 받는다
- [x] 스펙트럼: −10 dBFS 톤을 칸의 가운데와 칸 사이(반 칸 어긋난 위치)에 넣었을 때 모두 피크가 해당 칸에 있고 톤의 크기가 −10 ± 0.5 dBFS다
- [x] Python 시험은 PC(Python 3.12)와 젯슨(Python 3.6.9) 양쪽에서 돌린다

**ICD 적합성 시험** (FR-21, PC 안에서)

- [x] 참조 클라이언트 → 가상 보드: MATLAB에서 가상 보드를 127.0.0.1에 띄우고 `pc_client.py --fs 1000000 --bw 1000000 --ch-mask 1 --blocks 100`을 실행하면 순서, 연속성, 크기 검사를 통과한다. `--ch-mask 3`과 `--blocks 0 --duration 3`(STOP으로 끝냄)도 통과한다
- [x] 표시기 → 참조 모의 보드: `board_sim.py`를 띄우고 표시기를 `--no-gui --ch-mask 3`으로 접속하면 손실 0, 순서 오류 0이고 RX1의 피크가 +fs/16, RX2의 피크가 −fs/8이다

**통합 시험** (PC ↔ 젯슨, USB 연결)

- [x] 표시기를 중심 주파수 915 MHz, 1 MS/s로 실행하고 가상 보드의 톤을 RF 915.1 MHz, −10 dBFS로 두면 젯슨 스펙트럼의 피크가 +100 kHz 칸에 있고 톤의 크기가 −10 ± 0.5 dBFS다. 손실 0, 순서 오류 0
- [x] 지원하지 않는 샘플률(`--fs 300000`)로 실행하면 표시기가 "설정 거부(EINVAL)"를 표시하고 죽지 않는다
- [x] 전송 중 표시기를 끄면 가상 보드가 "대기"로 돌아가고 다시 실행한 표시기가 접속된다. 가상 보드 없이 표시기를 실행하면 "연결 안 됨"을 표시하고, 가상 보드를 켜면 10초 안에 수신을 시작한다

**측정** (결과를 `measurements.md`에 기록. 소스 버전, 도구 버전, 장비와 설정, 절차, 관찰 결과 포함)

| 번호 | 무엇을 재는가 | 방법 | 판단 |
| --- | --- | --- | --- |
| M1 | USB 연결과 수신 스레드의 처리량 | PC에서 `board_sim.py --no-pace`, 젯슨은 표시기 `--no-gui`로 30초 | 초당 10 MB 이상이면 2 MS/s 전송이 가능하다고 본다(8 MB에 여유 25%). 못 미치면 A-08에 따라 2 MS/s 제외 또는 유선 랜을 사용자와 정한다. 초당 25 MB 이상이면 5 MS/s도 M2에서 시도한다 |
| M2 | MATLAB `timer` 방식의 전송 | 0.25, 0.5, 1, 2 MS/s를 각 60초. 받은 샘플률, 가장 크게 밀린 시간, 손실 수 기록 | 받은 샘플률이 설정의 ± 1% 이내이고 손실 0이면 그 샘플률은 통과. 통과하지 못한 샘플률이 있으면 ADR-05를 다시 결정한다 |
| M3 | pyqtgraph 준비와 갱신률 | pyqtgraph를 쓸 수 있는지(개정 2026-12-04: 설치가 아니라 사용자 폴더에 풀기), 1 MS/s에서 스펙트럼의 초당 그리기 횟수, CPU·메모리 사용량 | 쓸 수 있고 초당 10회 이상이면 ADR-06 유지. 아니면 다시 결정한다 |

### 승인

- **승인한 사람**: 사용자
- **승인일**: 2026-12-04 (ICD 개정판)
