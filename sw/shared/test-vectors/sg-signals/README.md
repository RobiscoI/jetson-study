# 시험 벡터: MATLAB 신호원의 디지털 변조 파형

젯슨 표시기(`sw/jetson/iq-viewer/`)의 심볼 계산(RRC 정합 필터, 심볼 시점 고르기, 눈 다이어그램)을 신호원과 같은 파형으로 시험하기 위한 파일입니다.
PC의 MATLAB 신호원 `SignalSource`(`sg-signals` 단위)로 만들었고, 젯슨 쪽 단위 시험(`tests/test_dsp.py`, `test_view.py`, `test_window.py`)이 읽습니다.
젯슨으로 옮길 때는 이 폴더를 저장소와 같은 상대 위치(`sw/shared/test-vectors/sg-signals/`)에 옮깁니다.

- 설계: [`viewer-mod/design.md`](../../../../docs/aidlc/intents/261203-matlab-sg-jetson/construction/viewer-mod/design.md) 3.3
- 만든 프로그램: [`sw/host/matlab-sg/tests/make_viewer_vectors.m`](../../../host/matlab-sg/tests/make_viewer_vectors.m) (함수 파일. `runtests`가 고르지 않는다)

## 파일

| 파일 | 변조 | sps | 롤오프 | 심볼 | 샘플 | 크기(바이트) | 확인하려는 것 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `qpsk-sps4-r035` | QPSK | 4 | 0.35 | 1024 | 4096 | 16,384 | 기본 경우 |
| `16qam-sps8-r010` | 16QAM | 8 | 0.10 | 1000 | 8000 | 32,000 | 가장 긴 꼬리(잘림 EVM이 가장 큼) |
| `64qam-sps10-r035` | 64QAM | 10 | 0.35 | 800 | 8000 | 32,000 | 통합 시험과 같은 sps |
| `8psk-sps2-r100` | 8PSK | 2 | 1.00 | 1024 | 2048 | 8,192 | 가장 작은 sps |

- 벡터마다 `<이름>.iq16`(IQ)과 `<이름>.json`(설정과 심볼 번호) 두 파일이 있습니다. 크기는 `.iq16`의 크기입니다.
- `rrc-taps.json`: MATLAB `rcosdesign(롤오프, 20, sps, "sqrt")`의 값. 롤오프 0.1, 0.25, 0.35, 1.0 × sps 2, 4, 8 (12가지). 특이점 `t = ±1/(4 × 롤오프)` 심볼이 샘플에 걸리는 경우(롤오프 0.1·0.25의 모든 sps, 1.0의 sps 4·8)를 포함합니다.
- 파일 하나는 32,000바이트 이하입니다(설계의 32 KB). 만들 때 넘으면 오류로 멈춥니다.
- 공통 설정: 샘플률 1 MS/s, 중심 주파수 = RF 주파수 = 915 MHz(성상도가 돌지 않음), 레벨 −10 dBFS, 잡음 끔, 씨앗 1, RRC 길이 20심볼.
- 심볼 수 16QAM 1000, 64QAM 800은 파일 크기 한도(32,000바이트)에 맞춰 정했습니다.

## 형식

**`<이름>.iq16`**: int16 리틀 엔디언, 샘플마다 I, Q 순서(샘플당 4바이트). 풀스케일 32767. 첫 샘플의 번호는 0입니다(START 직후의 `first_sample` 0과 같음).

```python
iq = np.fromfile("qpsk-sps4-r035.iq16", dtype="<i2").reshape(-1, 2)   # (샘플 수, 2): I, Q
```

**`<이름>.json`** (UTF-8, 실수는 17자리 유효숫자라 배정밀도 값을 그대로 되살린다)

| 필드 | 뜻 |
| --- | --- |
| `name`, `iq_file` | 벡터 이름, IQ 파일 이름 |
| `format`, `full_scale`, `samples`, `first_sample` | IQ 형식, 풀스케일(32767), 샘플 수, 첫 샘플의 번호(0) |
| `fc_hz`, `fs_hz`, `rf_hz`, `level_dbfs` | 수신 중심, 샘플률, 신호의 RF 주파수, 레벨 |
| `modulation`, `m`, `symbol_rate`, `sps`, `rolloff`, `rrc_span` | 변조 방식, 성상점 수, 심볼률(sym/s), 심볼당 샘플 수, 롤오프, RRC 길이(심볼) |
| `seed`, `noise` | 신호원의 씨앗(1), 잡음(false) |
| `first_symbol`, `symbols` | `symbols[j]`는 심볼 `k = j + first_symbol`의 성상점 번호(0..m−1). `first_symbol`은 −10이고, 심볼 −10..−1은 신호원이 처음에 미리 뽑는 심볼이다 |
| `points` | 성상점 `[I, Q]` 목록(평균 전력 1, 그레이 부호). `symbols`의 번호가 이 목록의 위치다 |
| `matlab_release`, `reference_evm` | 만든 MATLAB 판, 아래 기준 수신기의 EVM(비율) |

심볼 `k`의 펄스 중심은 샘플 `n = k × sps`입니다(ADR-03, 가상 보드의 약속). 심볼 번호는 `randi(RandStream("mt19937ar", "Seed", 1), m, …)`를 심볼 순서대로 뽑은 값으로, 신호원(`DigitalModulator`)이 쓰는 것과 같습니다.

**`rrc-taps.json`**: `span`(20), `matlab_release`, `taps`(항목마다 `rolloff`, `sps`, `values`: 길이 20 × sps + 1의 계수, 에너지 1).

## 만들 때 확인한 것

`make_viewer_vectors`는 파일을 쓰기 전에 다음을 확인하고, 하나라도 어긋나면 오류로 멈춥니다.

- 신호원 상태: 클리핑 0, sps가 설정과 같음, 디지털 변조가 켜져 있음.
- 기준 수신기(`tSignalSource`와 같은 방법: `rcosdesign`과 `conv`로 정합 필터, 지연 보상, `n = k × sps`의 값, 양 끝 10심볼 제외, 최소제곱 복소 이득)로 되돌린 심볼이 `symbols`와 모두 같고 EVM이 1 % 이하.

| 벡터 | 기준 수신기 EVM | 비교한 심볼 |
| --- | --- | --- |
| `qpsk-sps4-r035` | 0.2868 % | 1004개 |
| `16qam-sps8-r010` | 0.5948 % | 980개 |
| `64qam-sps10-r035` | 0.2977 % | 780개 |
| `8psk-sps2-r100` | 0.0668 % | 1004개 |

EVM은 RRC 길이 20심볼의 잘림과 int16 반올림에서 옵니다(`sg-signals` 3.2의 잘림 EVM 최대 0.59 %와 맞음).

## 만든 기록 (PC, MATLAB, 합성)

| 항목 | 값 |
| --- | --- |
| 만든 날 | 2026-12-04 (PC, Windows 11) |
| MATLAB | 26.2.0.3433840 (R2026b) Update 1 |
| `make_viewer_vectors.m` | SHA-256 `1c190c7ce15ceb3b3a05c5352f19d8f8548224c2ec1b9744c3b6323ca5a04f19` |
| 신호원 파일 | 아래 5개가 커밋 `0a83075`(sg-signals 구현)의 파일과 같음(SHA-256 비교) |

| 신호원 파일 | SHA-256 |
| --- | --- |
| `sw/host/matlab-sg/SignalSource.m` | `ee33683b72d16898f6bed03c7224b406b53fd1d0155ddf4183d39d5bde8c8636` |
| `sw/host/matlab-sg/DigitalModulator.m` | `aab26ad69824fe82899628f26e6cc64b00999a5766970b47a07c1f0ec64859a6` |
| `sw/host/matlab-sg/SgSettings.m` | `a753930059e0dbaefc80434324560f80a14d8913facf841bd36baf4abc88b9a3` |
| `sw/host/matlab-sg/+sgsig/constellation.m` | `c0fb0f58c313cb53d171b46975ee01b9487dd011cc1a45409a8e184109d922ef` |
| `sw/host/matlab-sg/+sgsig/turns.m` | `059d39972bbd095d41a0d0a84258498c7f0a299f8fa3fabf6216be15686fa4f1` |

| 만든 파일 | SHA-256 |
| --- | --- |
| `qpsk-sps4-r035.iq16` | `45953e08bb70076382333f046260dfde9d43a9f5798bb31f3c66e9527980c518` |
| `qpsk-sps4-r035.json` | `ecdf94a48bfedba681b5487980f5f52551e4697543ce6e53a1527d3a5986dd39` |
| `16qam-sps8-r010.iq16` | `51edff6a7d40c21fd20fc984378c9c41c7b47012daebd048ada86228721fd303` |
| `16qam-sps8-r010.json` | `d2e3c6fa1fb967ee6bb8c4b7fc9bad4cc2d3768c5181423cfc6627b07486d4e0` |
| `64qam-sps10-r035.iq16` | `c2d241bf8e9a7bd855a2009e57da86c2ea73200aa77dcb4c0bea8fbf22a1ec54` |
| `64qam-sps10-r035.json` | `9ec530aa273ff42f0f0623037d3490c5d616be9b73f3b7acafc96cdd728eeab3` |
| `8psk-sps2-r100.iq16` | `5e7ec6286fce4bb27bd6ac0106b615d6831686ecc1c15321cfd74ae700abaf5a` |
| `8psk-sps2-r100.json` | `7df8de56ca8a38ec737bae2c1878402d015e7b2a8713e3cb19a4eca30d7eb2c9` |
| `rrc-taps.json` | `be5b7a0beab5bb5720c2fc13aa3b8b56e6568bc947aa06fd729376b6a3213cfc` |

다시 만들기 확인: 같은 날 같은 MATLAB으로 다른 폴더에 다시 만들어 9개 파일이 모두 바이트까지 같았습니다(씨앗 고정).

## 다시 만들기

저장소 최상위에서(MATLAB이 `PATH`에 있어야 함):

```bash
matlab -batch "cd sw/host/matlab-sg/tests; make_viewer_vectors()"                  # 이 폴더에 다시 쓴다
matlab -batch "cd sw/host/matlab-sg/tests; make_viewer_vectors('<비교할 폴더>')"     # 다른 폴더에 써서 비교
```

신호원 파일을 고친 뒤 다시 만들면 파일이 바뀔 수 있습니다. 그때는 위 해시 표와 젯슨 단위 시험을 함께 고칩니다.
`.gitattributes`는 `.iq16`을 바이너리로 표시해 줄바꿈 변환을 막습니다.
