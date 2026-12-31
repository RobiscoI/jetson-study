# specgpu: 모든 프레임을 GPU로 FFT하는 라이브러리

보드에서 받은 IQ의 **모든 프레임**을 Jetson Orin의 GPU(CUDA의 cuFFT)로 FFT하고, 평균과 최대 유지로 합치는 라이브러리 `libspecgpu.so`와
그 속도를 재는 프로그램입니다. 받기와 보내기는 들어 있지 않습니다. 이 라이브러리로 보드에서 받아 PC로 보내려면 [`sw/shared/spec/ref_server.py --compute gpu`](../../shared/spec/README.md#젯슨에서-gpu로-띄우기)를 씁니다.

```text
int16 IQ 블록 ─sg_push─► [꼬리 | 새 샘플] ─► 창 곱하기 ─► cuFFT 묶음 ─► 칸마다 합·최댓값 ─sg_take─► 평균, 최대 유지(dBFS)
                          호스트 메모리       └───────────── GPU ─────────────┘
```

- 설계: [`gpu-fft`](../../../docs/aidlc/intents/261230-orin-cuda-fft/construction/gpu-fft/design.md)
- 잰 결과: [`gpu-fft/measurements.md`](../../../docs/aidlc/intents/261230-orin-cuda-fft/construction/gpu-fft/measurements.md)
- 계산의 정의와 견줄 기준: [`sw/shared/spec/allframes.py`](../../shared/spec/README.md)

| 파일 | 역할 |
| --- | --- |
| `include/specgpu.h` | 함수 선언과 설명, 오류 번호. C와 C++에서 씁니다 |
| `src/specgpu.cu` | 라이브러리 본체 |
| `src/bench_main.cpp` | 속도 재는 프로그램 `specgpu_bench` |
| `python/specgpu.py` | Python에서 부르는 감싸개(`ctypes`) |
| `python/gpuframes.py` | 샘플 번호와 끊김까지 세어 기준 구현 `AllFrames`와 같은 모양으로 쓰게 한 것. `ref_server.py`가 씁니다 |
| `python/bench_cpu.py` | 같은 블록, 주기, 입력으로 CPU의 numpy 기준 구현을 재는 프로그램. 배정밀도이고 빠르게 만든 것이 아니므로 CPU의 한계를 뜻하지 않습니다 |
| `tests/` | 단위 시험. `compare.py`는 혼자 돌리면 기준 구현과의 차이를 표로 낼 JSON 줄을 냅니다 |
| `build.sh`, `CMakeLists.txt` | 빌드 |

확인한 장비는 Jetson Orin Nano Super(JetPack 6.2.1, CUDA 12.6) 하나입니다. Jetson Nano 2GB는 Nano 미확인입니다(CUDA 10.2라 빌드 설정이 다를 수 있습니다).

## 젯슨으로 옮기고 빌드하기

젯슨에는 저장소를 두지 않고 PC에서 파일만 옮깁니다. 저장소와 같은 상대 위치를 지킵니다(시험이 `sw/shared/`의 기준 구현과 시험 파형을 씁니다).
`<대상>`은 SSH 설정에 있는 젯슨의 별칭입니다. PC의 저장소 최상위에서, Git Bash로 실행합니다.

```bash
tar -cf - sw/jetson/spec-gpu sw/shared/spec sw/shared/sdrp sw/shared/test-vectors | ssh <대상> 'mkdir -p ~/jetson-study && tar -xmf - -C ~/jetson-study'
ssh <대상> 'bash ~/jetson-study/sw/jetson/spec-gpu/build.sh'
```

마지막에 두 파일의 크기가 나오면 된 것입니다. 처음에는 15초쯤 걸립니다. 설치하는 것은 없고 `sudo`도 필요 없습니다.

```text
... build/libspecgpu.so
... build/specgpu_bench
```

- 명령 하나(`build.sh`)로 라이브러리와 실행 파일이 함께 만들어집니다. `build/`는 커밋하지 않습니다.
- `nvcc`는 `/usr/local/cuda/bin`에 있고 PATH에는 없습니다. `build.sh`가 PATH에 더해 줍니다. `cmake`를 직접 부르면 "CUDA 컴파일러를 찾을 수 없음"으로 실패합니다.

## 맞는지 확인하기

젯슨에서, `~/jetson-study`에서 실행합니다.

```bash
python3 -m unittest discover -s sw/jetson/spec-gpu/tests -v
```

마지막에 `OK`가 나오면 통과입니다. 40초쯤 걸립니다. 도중에 나오는 `NvMapMemAllocInternalTagged … error 12`는 메모리가 모자랄 때를 일부러 만드는 시험의 것이라 괜찮습니다. 라이브러리를 빌드하지 않는 PC에서는 GPU가 필요한 시험을 건너뛰고, `gpuframes.py`와 `ref_server.py --compute gpu`의 시험은 GPU 자리에 numpy 흉내를 넣어 돕니다.

## 속도 재기

```bash
sw/jetson/spec-gpu/build/specgpu_bench --nfft 4096 --overlap 50 --fs 25600000
python3 sw/jetson/spec-gpu/python/bench_cpu.py --nfft 4096 --overlap 50 --fs 25600000 --blocks 200
```

두 프로그램 모두 JSON 한 줄을 냅니다. 먼저 볼 칸은 `ratio`(실시간 비율)입니다. 블록 하나를 계산하는 데 걸린 시간을 그 블록의 샘플이 들어오는 시간으로
나눈 값이고, **1보다 작아야 들어오는 속도를 따라갑니다.**

| 칸 | 뜻 |
| --- | --- |
| `push_us`, `take_us` | 블록을 넣는 시간, 결과를 꺼내는 시간(µs). 횟수, 중앙값, 95번째 백분위수, 최댓값 |
| `block_us` | 블록마다 넣기와 (그 블록에서 꺼냈으면) 꺼내기를 더한 시간. `ratio`는 이것으로 구합니다 |
| `ratio_with_take` | 결과를 꺼낸 블록만의 비율. 이런 블록은 20개 가운데 하나(5 %)라 `ratio`의 95번째 백분위수에 잘 드러나지 않습니다 |
| `ratio_total` | 걸린 시간을 모두 더해 샘플이 들어온 시간으로 나눈 값. 계산에 쓰는 시간의 몫입니다 |
| `skipped_max_us` | 앞에서 뺀 준비 블록 가운데 가장 오래 걸린 시간. 받는 프로그램은 시작할 때 이만큼 밀릴 수 있습니다 |
| `rss_peak_kb` | 프로세스가 쓴 메모리의 최댓값. 재려고 만든 입력(16 MB)이 들어 있고, GPU 메모리는 들어 있지 않을 수 있습니다. `free -m`과 함께 봅니다 |
| `frames_done`, `frames_expected` | 계산한 프레임 수와, 넣은 샘플 수로 셈한 기대값. 같아야 합니다 |
| `peak_hz`, `peak_dbfs` | 마지막 결과의 봉우리. 합성 입력이면 +fs/16, −6.02 dBFS 근처여야 합니다 |

| 옵션 | 뜻 | 기본 |
| --- | --- | --- |
| `--nfft`, `--overlap` | FFT 크기(1024, 4096, 16384)와 겹침(0, 50, 75 %) | 4096, 50 |
| `--fs`, `--block-bytes` | 샘플 속도와 블록 크기 | 25600000, 262144 |
| `--blocks`, `--skip` | 재는 블록 수와 앞에서 빼는 수 | 2000, 10 |
| `--period-ms` | 결과를 꺼내는 주기 | 50 |
| `--input` | int16 IQ 파일. 주지 않으면 합성 톤과 잡음 | 합성 |
| `--copy` | 입력을 GPU 메모리로 복사해 읽음(`specgpu_bench`만). 주지 않으면 호스트 메모리를 바로 읽음 | 바로 읽음 |
| `--pace` | 블록을 실제로 들어오는 간격으로 넣음. 주지 않으면 쉬지 않고 넣음 | 쉬지 않음 |

`--pace`를 준 값이 실제로 받을 때에 가깝습니다. 블록 하나에 걸리는 시간이 쉬지 않고 넣을 때보다 깁니다(4096점, 50 %에서 1.7–1.9배). 0.2초마다 본 GPU 클럭의 중앙값은 두 경우 모두 306 MHz였고, 길어지는 까닭은 가르지 못했습니다.

## 프로그램에서 쓰기

```c
sg_handle h;
int error = sg_create(4096, 2048, 65536, 2048.0, SG_INPUT_MAPPED, &h);   /* 4096점, 50 %, 한 번에 65,536샘플까지, 0 dBFS = 2048 */
if (error) { fprintf(stderr, "%s\n", sg_strerror(error)); return 1; }

sg_push(h, iq, n_samples);            /* 블록마다. 만들 수 있는 프레임을 모두 계산하고 돌아온다 */
sg_gap(h);                            /* 샘플이 빠졌을 때만, 다음 sg_push 앞에 */
sg_take(h, avg_db, max_db, &frames);  /* 50 ms마다. float 4096개씩. frames가 0이면 배열은 그대로 */
sg_destroy(h);
```

모든 함수가 오류 번호를 돌려주므로(0이 성공) 실제 코드에서는 부를 때마다 봅니다. Python에서는 이렇게 씁니다.

```python
from specgpu import SpecGpu               # sw/jetson/spec-gpu/python을 sys.path에 넣은 뒤
with SpecGpu(4096, 2048, full_scale=2048.0, max_push_samples=65536) as gpu:
    gpu.push(iq)                          # int16 (n, 2) 배열
    result = gpu.take()                   # result.avg, result.peak, result.frames. 아직 프레임이 없으면 None
```

알아둘 것:

- 핸들 하나는 한 번에 한 스레드에서만 씁니다. 핸들이 다르면 스레드가 달라도 됩니다.
- FFT는 단정밀도(float32)입니다. 가장 큰 신호보다 85 dB 넘게 작은 칸은 최대 유지가 기준 구현과 0.01 dB 넘게 다를 수 있습니다(잰 가장 큰 차이 0.04 dB). 평균도 한 결과에 합친 프레임이 8장 이하면 그럴 수 있고, 16장부터는 0.01 dB 안이었습니다. Orin의 CPU에서 scipy로 단정밀도 FFT를 해도 비슷한 크기의 차이가 납니다.
- 1000 이상의 오류(CUDA, cuFFT)가 나면 그 핸들은 `sg_destroy`로 없애고 새로 만듭니다.
- `sg_counters`도 그 핸들을 쓰는 스레드에서 부릅니다. 다른 스레드에 알리려면 `sg_take` 바로 뒤에 읽어 결과와 함께 넘깁니다.
- 처음 한 번의 `sg_push`는 준비 때문에 오래 걸립니다(`skipped_max_us`). 받기를 시작하기 전에 0을 한 블록 넣고 `sg_take`, `sg_gap`을 불러 두면 됩니다. 이때 넣은 샘플과 프레임도 계수기에 들어가므로, 그 값을 적어 두었다가 뺍니다.
- 결과에 든 첫 샘플의 번호는 주지 않습니다. 부르는 쪽이 계수기로 셉니다(`tests/test_specgpu.py`의 `test_first_sample_from_counters`).
  1. 스트림이 시작하거나 끊길 때마다 그 구간의 첫 샘플 번호 S와 그때의 `frames_done` F를 적어 둡니다.
  2. 결과를 꺼낸 뒤 처음으로 프레임이 생긴 `sg_push`에서, 첫 샘플 번호 = S + (그 `sg_push` 앞의 `frames_done` − F) × `hop`입니다.

## 전원을 뺐다 켠 뒤

`build/`는 저장 장치에 남으므로 다시 빌드하지 않아도 됩니다. 띄워 둘 프로그램도 없습니다. 위 "맞는지 확인하기"를 한 번 돌리면 됩니다.
