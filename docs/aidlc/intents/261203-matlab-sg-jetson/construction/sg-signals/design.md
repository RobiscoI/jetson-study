# 작업 단위 설계: sg-signals

- 묶음: B2 (사용자 요청으로 `viewer-core`와 함께 진행, 2026-12-04)
- 관련 요구사항: FR-01–FR-06, FR-13. 함께 정하는 가정: A-01, A-03, A-04, A-05, A-12(이 단위에서 해소), A-15, A-17, A-21
- 관련 결정: ADR-03(RF 주파수, 출력 끄기, 가상 보드의 약속), ADR-05(화면 없는 클래스, 툴박스 함수)
- 질문과 답: [`design-questions.md`](design-questions.md) (Q1–Q3 모두 A, 2026-12-04)
- 목적: SG 화면(`sg-app`)과 원격 명령(`sg-scpi`)이 쓸 화면 없는 신호 생성기를 만든다. 가상 보드(`VirtualBoard`)에 지금의 `CwToneSource` 대신 끼울 수 있게 한다.

## 3.1 기능 설계

### 동작

```text
SgSettings (설정 객체: 화면·원격 명령이 바꿈)
      │ step()마다 읽음
      ▼
SignalSource.step(n)
  1. 기저대역 b[n] 만들기 (평균 전력 1)        CW | 디지털 변조(RRC) | AM | FM | 잡음만
  2. 잡음 더하기 (NoiseOn이고 잡음만이 아닐 때)  b + 10^(−SNR/20)·w
  3. 위치 옮기기                                × exp(j·2π·Δf·n/fs),  Δf = RF 주파수 − fc_hz
  4. 크기 맞추기, 반올림, ±32767로 자르기         A = 32767·10^(크기/20)
  5. 내보낼지 정하기                            RF 꺼짐 | 대역 밖 | 심볼률 불일치 → 0
      │
      ▼
int16 n×2 (I, Q) ─► VirtualBoard (DATA로 보냄. 두 채널이면 같은 값을 두 번, A-17)
```

`n`은 START 뒤의 샘플 번호(`first_sample` 기준, 0부터)다. 모든 단계가 `n`에서 직접 값을 계산하거나 순서대로 이어지는 상태만 쓰므로, 블록을 어떻게 나눠 불러도 결과가 같다(FR-05).

**신호 종류별 기저대역 `b[n]`** (평균 전력을 1로 맞춘다. 출력 크기는 평균 전력 기준, A-04)

| 종류 | 식 | 비고 |
| --- | --- | --- |
| CW | `b = 1` | 위치는 3단계의 이동으로 정해진다 |
| 디지털 변조 | `b[n] = √sps · Σ_k a_k · h[n − k·sps]` | `a_k`: 성상점(아래 표), `h`: 에너지 1인 RRC, `sps = fs / 심볼률` |
| AM | `b[n] = (1 + m·cos(2π·fm·n/fs)) / √(1 + m²/2)` | `m`: 변조도(0–1). 반송파는 크기보다 `10·log10(1 + m²/2)` dB 낮다(m = 1에서 1.76 dB) |
| FM | `b[n] = exp(j·β·sin(2π·fm·n/fs))`, `β = 편이 / fm` | 순시 주파수 편이의 최댓값이 설정한 편이다 |
| 잡음만 | `b[n] = w[n]` | `w`: 평균 전력 1인 복소 가우스 잡음. I와 Q의 표준편차는 각각 `A/√2` |

- 2단계의 잡음: 출력 크기는 **신호의 전력**이다(Q2 A). 잡음 전력은 신호보다 SNR만큼 낮고, 전체 전력은 `크기 + 10·log10(1 + 10^(−SNR/10))` dBFS다. SNR은 신호 평균 전력을 샘플률 전체 대역의 잡음 전력으로 나눈 값이다(A-05).
- 3단계의 위상: `2π · mod(Δf · mod(n, fs), fs) / fs`를 정수 연산으로 구한다(`CwToneSource`와 같은 방법). AM·FM의 `fm·n/fs`도 같은 방법으로 구한다. 그래서 RF 주파수, 변조 주파수, 심볼률은 정수 Hz만 받는다.
- 4단계의 클리핑: I와 Q를 따로 반올림해 ±32767을 넘는 값을 자르고, 자른 샘플 수를 센다(FR-06). −32768은 쓰지 않는다(양쪽 대칭).
- 5단계: RF 출력이 꺼져 있거나(A-01), `Δf`가 `−fs/2 ≤ Δf < fs/2`를 벗어나거나(FR-13, A-21), 디지털 변조에서 `fs / 심볼률`이 2 이상의 정수가 아니면(A-03) 0을 낸다. 잡음만 내보낼 때도 대역 밖이면 0이다(SG의 출력이 RF 주파수에 있다고 보고 같은 규칙을 쓴다).
- RF 출력이 꺼져 있거나 대역 밖이어도 1–3단계는 계속 계산한다. 다시 켜면 계속 켜 두었을 때와 같은 신호가 이어진다. 심볼률이 맞지 않을 때는 디지털 변조를 계산하지 않고, 맞게 되면 아래 "설정 변경"의 규칙으로 새로 시작한다.

**디지털 변조와 가상 보드의 약속** (ADR-03, Q3 A)

| 항목 | 내용 |
| --- | --- |
| 심볼 시점 | `n mod sps = 0`인 샘플. 송신 RRC의 지연을 미리 빼서 심볼 k의 펄스 중심이 `n = k × sps`에 온다 |
| 받는 쪽이 할 일 | 같은 롤오프의 RRC 정합 필터를 지연을 보상해 통과시키고 `n = k × sps`의 값을 고르면 성상점이 된다. 샘플률, 심볼률, 롤오프, 샘플 번호만 알면 된다 |
| 위상 기준 | RF 주파수와 수신 중심 주파수가 같으면 성상점이 아래 표의 자리에 고정된다. 다르면 성상도가 `Δf`로 돈다(샘플 `n`에서의 회전 각은 `2π·Δf·n/fs`, `n = 0`에서 0) |
| 데이터 | 균일한 무작위 심볼 번호(0–M−1). `RandStream("mt19937ar", "Seed", Seed)`의 `randi` 순서로 뽑는다. START마다 같은 씨앗으로 처음부터 다시 뽑아 같은 데이터가 나온다(A-15). `Seed` 기본값 1 |
| RRC 필터 | 루트 레이즈드 코사인, 길이 20심볼(3.2의 근거) |
| 시작 | 첫 심볼 앞의 10심볼(필터 길이의 절반)도 무작위로 뽑아 두어, `n = 0`부터 평균 전력이 일정하다 |

성상점 (평균 전력 1, 심볼 번호 순서는 Gray 부호)

| 방식 | M | 성상점 | MATLAB 함수 |
| --- | --- | --- | --- |
| BPSK | 2 | +1, −1 | `pskmod(k, 2, 0, "gray")` |
| QPSK | 4 | 45°, 135°, 225°, 315° (크기 1) | `pskmod(k, 4, pi/4, "gray")` |
| 8PSK | 8 | 0°, 45°, …, 315° (크기 1) | `pskmod(k, 8, 0, "gray")` |
| 16QAM | 16 | I, Q ∈ {±1, ±3} / √10 | `qammod(k, 16, "gray", UnitAveragePower=true)` |
| 64QAM | 64 | I, Q ∈ {±1, ±3, ±5, ±7} / √42 | `qammod(k, 64, "gray", UnitAveragePower=true)` |

**설정 변경** (스트림 도중)

- 설정은 `step()`을 시작할 때 한 번 읽는다. 바뀐 값은 그 블록의 첫 샘플부터 적용된다. `VirtualBoard`의 `timer` 주기가 50 ms이므로 보통 50 ms 안에 반영된다(NFR-02의 1초 안).
- RF 주파수, 크기, RF 출력, 잡음, SNR, AM·FM 값: 다음 블록부터 바로 적용한다. 위상은 샘플 번호에서 계산하므로(ADR-03) 주파수를 바꾼 지점에서 위상이 튈 수 있다. 위상 기준(`n`에서의 회전 각)은 항상 같다.
- 신호 종류, 변조 방식, 심볼률, 롤오프: 디지털 변조를 새로 시작한다. 새 심볼 번호는 `k0 = ceil(n0 / sps)`(n0은 바뀐 블록의 첫 샘플)부터이고, 그 앞 10심볼을 무작위로 채워 둔다. 심볼 시점은 계속 `n mod sps = 0`이다. 바뀐 지점 앞뒤 약 10심볼은 과도 구간이라 성상점이 흩어질 수 있다.
- 수신 설정(`fc_hz`, `fs_hz`)은 START 때 `reset()`으로만 바뀐다. 이때 샘플 번호, 난수, 디지털 변조를 모두 처음으로 되돌린다(ADR-03).

### 입출력

| 신호·레지스터·함수 | 방향 | 폭·형식 | 설명 |
| --- | --- | --- | --- |
| `SgSettings` | MATLAB 클래스(handle) | | 화면, 원격 명령, 신호 생성기가 함께 쓰는 설정 객체(ADR-04). 값을 바꾸면 `Changed` 이벤트를 낸다 |
| `SgSettings.RfOn` | 속성 | logical | 기본 `false`(계측기 SG처럼 꺼진 채 시작) |
| `SgSettings.Waveform` | 속성 | `"cw"`, `"digital"`, `"am"`, `"fm"`, `"noise"` | 기본 `"cw"` |
| `SgSettings.RfHz` | 속성 | 정수 Hz, 70e6–6e9 | 기본 915,100,000 |
| `SgSettings.LevelDbfs` | 속성 | −90–0, 0.1 dB 간격 | 기본 −10. 신호의 평균 전력(Q2 A) |
| `SgSettings.Modulation` | 속성 | `"bpsk"`, `"qpsk"`, `"8psk"`, `"16qam"`, `"64qam"` | 기본 `"qpsk"` |
| `SgSettings.SymbolRate` | 속성 | 정수 sym/s, 1e3–1e6 | 기본 100,000 |
| `SgSettings.Rolloff` | 속성 | 0.1–1.0, 0.01 간격 | 기본 0.35 |
| `SgSettings.ModFreqHz` | 속성 | 정수 Hz, 1–1e5 | 기본 1,000. AM과 FM이 함께 씀 |
| `SgSettings.AmDepthPercent` | 속성 | 0–100, 1 간격 | 기본 50 |
| `SgSettings.FmDeviationHz` | 속성 | 정수 Hz, 1–1e5 | 기본 5,000 |
| `SgSettings.NoiseOn`, `SnrDb` | 속성 | logical, −20–60(0.1 dB 간격) | 기본 `false`, 20. 잡음만 내보낼 때는 쓰지 않음 |
| `SignalSource(settings, Seed=1)` | MATLAB 클래스(handle) | | `VirtualBoard`의 신호원 약속(`reset`, `step`)을 따른다 |
| `SignalSource.reset(fcHz, fsHz, firstSample=0)` | 메서드 | | 수신 설정을 받고 샘플 번호, 난수, 디지털 변조를 처음으로 되돌린다. `firstSample`은 시험용 |
| `SignalSource.step(n)` | 메서드 | 출력: `int16` n×2 (I, Q) | 다음 n개 샘플 |
| `SignalSource.Status` | 읽기 전용 속성 | 구조체 | `Active`(0이 아닌 신호를 내는 중), `OutOfBand`, `RateMismatch`, `Sps`, `OffsetHz`(Δf), `ClippedLast`(마지막 `step()`에서 자른 샘플 수), `ClippedTotal`, `LastClipSample`(마지막으로 자른 샘플 번호), `NextSample` |
| `sgsig.constellation(modulation)` | MATLAB 함수 | 출력: complex M×1 | 위 성상점 표. 심볼 번호 순서 |
| `sgsig.turns(f, n, fs)` | MATLAB 함수 | 입력: 정수, 출력: double [0, 1) | `mod(f·n, fs) / fs`를 오차 없이 계산(2^53을 넘지 않게 `n`을 먼저 `fs`로 나눈 나머지를 씀) |
| `run_signal_board(Name=Value…)` | MATLAB 함수 | | 화면 없이 `SignalSource`로 가상 보드를 돌리는 실행 스크립트. `sg-app`이 생기기 전에 젯슨 표시기(`viewer-core`)를 변조 신호로 시험하는 데 쓴다 |

설정 범위를 벗어나거나 정수여야 하는 값이 정수가 아니면 `SgSettings`가 오류(`SgSettings:range`)를 내고 값을 바꾸지 않는다. 오류 메시지에 항목, 범위, 넣은 값을 적는다(FR-10이 이 메시지를 화면에 보여 준다). 0.1 dB, 0.01, 1 % 간격 항목은 가장 가까운 간격 값으로 반올림해 저장한다.

### 상태와 제어

`SignalSource`의 출력 상태 (`Status.Active`와 출력)

| 조건 (위에서부터 확인) | 출력 | 표시용 상태 |
| --- | --- | --- |
| 디지털 변조이고 `fs / 심볼률`이 2 이상의 정수가 아님 | 0 | `RateMismatch` = true |
| `Δf`가 `[−fs/2, fs/2)` 밖 | 0 | `OutOfBand` = true |
| RF 출력 꺼짐 | 0 | `Active` = false |
| 그 밖 | 신호 | `Active` = true. 자른 샘플이 있으면 `ClippedLast` > 0 |

- 상태 값은 `step()`이 끝날 때마다 갱신한다. 경고를 얼마 동안 보여 줄지(예: 클리핑 경고를 1초 유지)는 `sg-app`이 정한다.
- `VirtualBoard`는 바꾸지 않는다. 신호원 약속(`reset(fcHz, fsHz)`, `step(n)`)이 같으므로 `CwToneSource` 자리에 `SignalSource`를 넣으면 된다. `CwToneSource`와 `run_skeleton_board.m`은 B1의 시험과 측정에 쓰였으므로 그대로 두고, `sg-app`이 끝날 때 지울지 정한다.

## 3.2 비기능 설계

<!-- FPGA 기준 항목을 PC 프로그램에 맞게 바꿨습니다. 정하지 않은 값은 "미정"으로 둡니다. -->

| 항목 | 목표 | 설계 방법 |
| --- | --- | --- |
| 생성 시간 (PC) | 2 MS/s의 한 주기 분량(`step(100000)`)이 95번째 백분위수 20 ms 이하(주기 50 ms의 40 %). 신호 종류마다 확인 | 샘플 단위 반복문 없이 벡터 연산으로 계산한다. RRC는 `upfirdn`(다위상)으로 거른다: 출력 샘플 하나에 곱셈 20번(필터 길이 20심볼)이라 `sps`와 무관하다. 블록마다 앞뒤 10심볼을 겹쳐 계산하고 필요한 구간만 잘라 쓴다 |
| 최대 블록 | `step(1000000)`(2 MS/s에서 `VirtualBoard`의 한 번 상한 0.5초)이 오류 없이 끝남 | 임시 배열은 complex double 100만 개(16 MB) 몇 개. PC 메모리에 문제없음 |
| RRC 길이 | 롤오프 0.1–1.0 전체에서 송수신 RRC를 거친 EVM 1 % 이하(FR-02 (1)) | 길이 20심볼. PC Python(numpy)으로 계산한 송수신 같은 길이의 잘림 EVM(16QAM, sps 8): 길이 10에서 롤오프 0.1이 7.72 %, 0.2가 0.66 %. 길이 20에서 0.1이 0.59 %, 0.2가 0.13 %, 0.35가 0.29 %, 0.5가 0.03 %, 1.0이 0.02 %. 길이 16은 0.1에서 2.37 %라 쓰지 않는다. MATLAB의 `rcosdesign`으로 3.4에서 다시 확인한다 |
| 수치 정밀도 | 반올림 전 값의 오차가 0.5 LSB보다 충분히 작음 | 배정밀도 실수로 계산한다. 위상은 정수 연산으로 구해 오차가 쌓이지 않는다. 출력 오차는 반올림(최대 0.5 LSB)과 클리핑뿐이다 |
| 블록 연속성 | 나눠 만든 결과와 한 번에 만든 결과의 차이 1 이하(FR-05) | 위의 "샘플 번호에서 계산"과 순서대로 이어지는 난수. 잡음은 `randn(stream, 2, n)`처럼 샘플마다 I, Q 순서로 뽑아 블록 크기와 무관하게 같은 순서가 되게 한다. 다위상 필터의 덧셈 순서 차이로 반올림 경계에서 1이 차이 날 수 있어 기준을 1 이하로 둔다 |
| 설정 반영 | 다음 `step()`부터(보통 50 ms 안) | 위 "설정 변경" |
| 재현성 | 같은 설정, 같은 `Seed`면 START마다 같은 출력 | START마다 난수를 같은 씨앗으로 다시 만든다 |
| 실행 환경 | MATLAB R2026b, Communications Toolbox(`pskmod`, `qammod`), Signal Processing Toolbox(`rcosdesign`, `upfirdn`). 둘 다 PC에 설치돼 있음(`docs/environment.md`) | ADR-05대로 툴박스 함수를 쓴다. `sw/host/matlab-sg/README.md`의 "추가 툴박스 필요 없음"을 고친다 |

## 3.3 구현 계획

<!-- 이 절이 승인되기 전에는 코드를 작성하지 않습니다. -->

### 바꿀 파일

**PC (MATLAB)**

- [ ] `sw/host/matlab-sg/SgSettings.m` (새로): 설정 객체, 범위 검사, `Changed` 이벤트
- [ ] `sw/host/matlab-sg/SignalSource.m` (새로): 신호 종류별 기저대역, 잡음, 위치 이동, 크기·클리핑, 출력 상태
- [ ] `sw/host/matlab-sg/DigitalModulator.m` (새로): 심볼 뽑기, 성상점, RRC, 심볼 시점 약속, 다시 시작
- [ ] `sw/host/matlab-sg/+sgsig/constellation.m`, `+sgsig/turns.m` (새로)
- [ ] `sw/host/matlab-sg/run_signal_board.m` (새로): 화면 없이 `SignalSource`로 가상 보드를 돌린다. 이름-값 인수로 `SgSettings`의 모든 항목을 받는다. `run_skeleton_board.m`과 같은 구조(timer, 통계 출력, Ctrl+C 처리)
- [ ] `sw/host/matlab-sg/tests/tSgSettings.m`, `tSignalSource.m` (새로)
- [ ] `sw/host/matlab-sg/tests/tVirtualBoard.m`: `SignalSource`를 끼운 가상 보드가 보낸 DATA가 `SignalSource`를 직접 부른 결과와 같은지 확인하는 시험 하나 추가
- [ ] `sw/host/matlab-sg/README.md`: 필요한 툴박스, `run_signal_board` 사용법

`VirtualBoard.m`, `CwToneSource.m`, `run_skeleton_board.m`, `+sdrp/`는 바꾸지 않는다.

**문서**

- [ ] `docs/interface.md`: "가상 보드의 신호" 표의 "디지털 변조의 심볼 경계와 위상 기준"(지금 미정)을 위 약속으로 채우고, 신호 종류별 크기 기준과 잡음의 정의를 더한다
- [ ] `docs/aidlc/intents/261203-matlab-sg-jetson/inception/requirements.md`: A-12를 "해소(이 단위의 Q1)"로 표시
- [ ] `docs/aidlc/intents/261203-matlab-sg-jetson/construction/sg-signals/measurements.md` (새로): 시험 결과와 생성 시간 측정

### 시험 방법

FPGA용 항목(시뮬레이션, 합성)은 해당하지 않아 MATLAB 단위 시험과 PC 측정으로 바꿨다. 모두 PC의 MATLAB R2026b에서 실행하고, 입력은 합성 신호다.

**단위 시험** (정상 경로와 오류·경계 상황)

| 시험 | 확인하는 것 | 허용 오차와 근거 |
| --- | --- | --- |
| 설정 범위 (A-12, FR-10의 바탕) | 항목마다 경계값(예: −90, 0 dBFS)은 받고 바로 바깥 값(−90.1, 0.1 dBFS)과 정수가 아닌 주파수는 `SgSettings:range` 오류이며 값이 그대로다. 간격 반올림(−10.04 → −10.0). 값을 바꾸면 `Changed`가 한 번 난다 | 정확히 일치 |
| CW 위치와 크기 (FR-01) | fc 915 MHz, fs 1 MS/s, RF 915.1 MHz, −10 dBFS에서 2^16점 FFT의 피크가 +100 kHz 칸이고 평균 전력이 −10 dBFS | ± 0.05 dB. int16 반올림 잡음은 신호보다 약 90 dB 낮아 영향이 0.001 dB 미만 |
| 디지털 변조 (FR-02 (1), Q3) | 5가지 방식 × (sps 2, 롤오프 0.1), (sps 8, 0.35), (sps 100, 1.0). 잡음 없이 RF = fc로 만든 파형을 시험 코드의 기준 수신기(`rcosdesign`과 `conv`로 만든 정합 필터, 지연 보상, `n = k × sps`에서 고름)로 되돌리면 같은 씨앗으로 뽑은 심볼과 모두 일치(처음과 끝 10심볼 제외)하고 EVM이 1 % 이하 | EVM 1 %는 요구사항의 기준. 길이 20심볼에서 계산한 잘림 EVM은 최대 0.59 % |
| 심볼 약속의 유지 (Q3) | 스트림 도중 심볼률을 바꾸면(예: sps 8 → 5) 바뀐 블록부터 10심볼 뒤로는 `n mod 5 = 0`에서 고른 값의 EVM이 1 % 이하 | 위와 같음 |
| AM, FM (FR-03) | AM: 포락선의 (최대 − 최소) / (최대 + 최소)가 변조도의 ± 1 %. FM: 순시 주파수(위상 차분)의 최대 편이가 설정의 ± 1 %. 둘 다 스펙트럼에서 반송파 ± fm에 측파대 | ± 1 %는 요구사항의 기준. 측파대는 피크 칸의 위치만 확인 |
| 잡음 (FR-04) | CW + SNR 20 dB에서 측정한 SNR(톤 성분을 빼고 남은 전력과의 비)이 20 ± 0.5 dB. 잡음만 −20 dBFS에서 I, Q의 표준편차가 `32767·10^(−1)/√2`의 ± 5 %이고 I, Q의 평균이 0에 가깝다. 신호 + 잡음의 전체 전력이 `크기 + 10·log10(1 + 10^(−SNR/10))` | SNR·표준편차는 요구사항의 기준. 샘플 2^20개에서 전력 추정의 흔들림은 약 0.1 %(0.004 dB) |
| 블록 연속성 (FR-05) | 모든 신호 종류(CW, 5가지 변조, AM, FM, 잡음만, QPSK + 잡음)에서 블록 크기 [1, 7, 4096, 99991, 나머지]로 나눠 만든 결과와 한 번에 만든 결과의 차이 | 1 이하(요구사항). 샘플 번호 2^32 근처에서 시작해도 같은 결과 |
| 크기와 클리핑 (FR-06) | 크기를 −30, −10, −3 dBFS로 바꾸면 평균 전력이 따라간다. CW 0 dBFS의 최댓값이 32767이고 `ClippedLast` = 0. 16QAM(롤오프 0.35) 0 dBFS에서 `ClippedLast` > 0이고 어떤 값도 ±32767을 넘지 않는다 | CW ± 0.05 dB(위와 같은 근거). 변조 신호 ± 0.1 dB(무작위 데이터 10^5심볼에서 전력 추정의 흔들림이 0.02 dB 미만) |
| 대역 밖 (FR-13, A-21) | 위 FR-01 설정에서 RF 916 MHz면 출력이 모두 0이고 `OutOfBand` = true. 경계 Δf = −fs/2는 대역 안, +fs/2는 대역 밖. 915.1 MHz로 되돌리면 다시 신호 | 정확히 일치 |
| RF 끄기 (A-01) | 켬 → 끔 → 켬으로 만든 출력이 계속 켠 출력과 같고 끈 구간만 0이다. 끈 동안에도 `NextSample`이 늘어난다 | 정확히 일치 |
| 심볼률 불일치 (A-03) | fs 1 MS/s에서 심볼률 300,000(정수 아님), 1,000,000(sps 1)이면 0이고 `RateMismatch` = true. 맞는 값으로 바꾸면 다음 블록부터 신호 | 정확히 일치 |
| 가상 보드와 함께 (ADR-05) | `SignalSource`(QPSK)를 끼운 `VirtualBoard`에 PC 안에서 `tcpclient`로 접속해 받은 DATA의 샘플이, 같은 설정의 `SignalSource`를 직접 부른 결과와 같다. 두 채널이면 두 채널이 같다 | 정확히 일치 |

**측정** (결과를 `measurements.md`에 기록. 소스 버전, MATLAB 버전, PC 사양, 절차, 관찰 결과 포함)

| 번호 | 무엇을 재는가 | 방법 | 판단 |
| --- | --- | --- | --- |
| S1 | 생성 시간 | PC의 MATLAB에서 fs 2 MS/s로 신호 종류마다(CW, 5가지 변조를 sps 2와 sps 2000에서, AM, FM, 잡음만, QPSK + 잡음) `step(100000)`을 51번 부르고 첫 번째를 뺀 50번의 중앙값과 95번째 백분위수 | 95번째 백분위수 20 ms 이하. 넘는 종류가 있으면 구현을 고치거나, 그 종류의 2 MS/s 사용을 사용자와 정한다 |
| S2 | 실제 전송 (PC 안) | `run_signal_board`(BindAddress 127.0.0.1)에 참조 클라이언트 `pc_client.py --fs 2000000 --blocks 0 --duration 30`으로 접속. 16QAM, 64QAM, 잡음만에서 각 30초 | 순서, 연속성, 크기 검사 통과. 가장 크게 밀린 시간 기록 |

젯슨 화면에서 확인하는 합격 기준(FR-02 (2) 성상도, FR-03 측파대, FR-04 히스토그램)은 `viewer-core`·`viewer-mod`의 통합 시험과 빌드·시험(3.5)에서 `run_signal_board`로 확인한다.

### 승인

- **승인한 사람**: 사용자
- **승인일**: 2026-12-04 (3.1–3.3 함께. 두 단위를 함께 진행한다는 해석과 승인 요청에 적은 확인 항목 포함)
