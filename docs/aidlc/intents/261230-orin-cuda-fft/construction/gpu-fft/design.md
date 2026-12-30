# 작업 단위 설계: gpu-fft (cuFFT 라이브러리와 속도 재는 실행 파일)

- 작성: 2026-12-30T13:42+09:00 (AI 도우미). 순서 4. Orin에서 빌드하고 시험한다
- 연결되는 요구사항: FR-04, FR-05, FR-06, FR-07, FR-13, NFR-01, NFR-02, NFR-06, NFR-07, NFR-09
- 앞 단위와의 관계: 계산의 정의와 기준 구현(`AllFrames`, numpy)은 `spec-link` 앞부분(순서 2)이 만든다. 이 단위의 정확도 시험은 그 기준 구현과 견주므로 순서 2가 먼저 끝나야 한다

## 계획을 쓰기 전에 Orin에서 본 것 (2026-12-30 13:38–13:42)

가정 A-03을 직접 확인했다. 아래는 계획을 세우려고 본 것이며 요구사항의 판정 근거가 아니다. 판정은 3.4에서 저장소에 든 코드로 다시 잰다.

| 본 것 | 결과 | 방법 |
| --- | --- | --- |
| cuFFT 개발 파일 | `libcufft-12-6`, `libcufft-dev-12-6` 11.2.6.59-1 설치됨. `/usr/local/cuda-12.6/include/cufft.h`(`CUFFT_VERSION 11206`), `lib64/libcufft.so.11.2.6.59` | `dpkg -l`, `ls`, `grep` |
| 컴파일러 | `nvcc` 12.6.68(`/usr/local/cuda/bin`, PATH에는 없음), g++ 11.4.0, cmake 3.22.1 | 버전 명령 |
| GPU 속성 | 이름 "Orin", compute capability 8.7, `integrated = 1`, `canMapHostMemory = 1` | `cudaGetDeviceProperties` |
| `nvcc`로 직접 빌드 | 됨(약 7초). `libcufft.so.11`에 연결됨 | 저장소에 넣지 않은 시험용 소스 한 개 |
| CMake로 빌드 | PATH에 `/usr/local/cuda/bin`을 더하면 됨(`project(... LANGUAGES CXX CUDA)`, `find_package(CUDAToolkit)`, `CUDA::cufft`). 더하지 않으면 CUDA 컴파일러를 못 찾아 실패 | 같은 소스 |
| 계산이 맞는지 | 진폭 16384인 톤(칸 가운데)의 평균과 최대 유지가 −6.0207 dBFS(셈한 값 −6.0206), 봉우리 칸이 기대와 같음. 1024 / 4096 / 16384점 | 같은 소스 |
| 대략의 속도 | 4096점, 50% 겹침, 25.6 MS/s 기준. 한 번에 32장(블록 하나 분량. 꼬리가 붙은 뒤의 장 수)이면 계산 시간 ÷ 들어오는 시간이 약 0.12–0.21, 625장(50 ms 분량)이면 약 0.04. 같은 조건에서 CPU(numpy 한 프로세스)는 2.03이었다(01:44 측정) | 같은 소스. 합성 톤, 조합마다 50번(앞 3번 제외), 한 차례만 돌림 |
| 메모리 | 실행 전 available 6,316 MB, 실행 뒤 6,195 MB | `free -m` |

- 실행 위치: Jetson Orin Nano Super(전원 모드 25W, 43–44 °C), 입력: 합성. 시험용 소스는 Orin의 임시 폴더에만 있고 저장소에 없다. 그래서 위 속도는 "될 것 같다"는 근거일 뿐이고 NFR-02의 값으로 쓰지 않는다
- 호스트 메모리를 GPU가 바로 읽는 방식(mapped)과 복사하는 방식의 차이는 이 한 차례에서 0.8–1.3배 사이로 뒤섞여 나와 어느 쪽이 빠르다고 말할 수 없다. 3.4에서 둘 다 잰다

## 3.1 기능 설계

### 라이브러리 `libspecgpu.so`

C에서 부르는 함수만 내보낸다(`extern "C"`). 모든 함수는 정수 오류 번호를 돌려준다(0 = 성공).

| 함수 | 하는 일 |
| --- | --- |
| `sg_create(nfft, hop, max_push_samples, full_scale, flags, &h)` | 계획과 버퍼를 만든다. `nfft`는 1024 / 4096 / 16384, `hop`은 `nfft`, `nfft/2`, `nfft/4`. `flags`로 입력을 넘기는 방식(바로 읽기 / 복사)을 고른다 |
| `sg_push(h, iq, n_samples)` | int16 IQ(I, Q 번갈아) `n_samples`개를 넣는다. 앞에서 남은 꼬리와 이어 만들 수 있는 프레임을 모두 계산해 누적한다. 남는 샘플은 꼬리로 둔다 |
| `sg_gap(h)` | 샘플이 빠졌을 때 부른다. 꼬리를 버린다(끊긴 자리를 넘는 프레임을 만들지 않음) |
| `sg_take(h, avg_db, max_db, &frames)` | 누적한 결과를 꺼내고 비운다. 평균과 최대 유지를 dBFS로, 0 Hz가 가운데 오게(기준 구현과 같은 차례) |
| `sg_counters(h, &c)` | 들어온 샘플, 계산한 프레임, 버린 샘플(꼬리를 버린 것), `sg_push`에 걸린 시간의 합 |
| `sg_destroy(h)` | 계획과 버퍼를 없앤다 |
| `sg_strerror(code)`, `sg_version()` | 오류 글, 라이브러리와 cuFFT 판 |

- 핸들 하나는 한 스레드에서만 부른다(잠금 없음). 젯슨 실행 파일의 계산 스레드가 부른다
- 계산 정의는 `construction/spec-link/design.md`의 "스펙트럼 계산의 정의"를 그대로 따른다

### GPU 안에서의 차례

```text
sg_push:  호스트 버퍼(꼬리 + 새 샘플, int16)
            │  (1) 커널: int16 → 복소 float, 프레임마다 hop만큼 밀어 읽고 Hann 창을 곱함
            ▼
          FFT 입력 [묶음 크기 × nfft]
            │  (2) cuFFT: cufftPlanMany로 만든 1차원 C2C 묶음 계획, cufftExecC2C
            ▼
          FFT 출력
            │  (3) 커널: 칸마다 |X|²을 합(배정밀도)과 최댓값(float)에 누적
            ▼
          GPU에 남는 누적 버퍼 2개 [nfft]
sg_take:  누적 버퍼를 호스트로 복사 → CPU에서 나누기, 0 Hz 가운데로 돌리기, dBFS, 바닥 −200 → 누적 버퍼를 0으로
```

- 묶음 크기는 `sg_create` 때 정한다: `max_push_samples`와 꼬리로 만들 수 있는 가장 많은 프레임 수. cuFFT 계획은 묶음 크기가 고정이므로, 한 번에 만든 프레임이 그보다 적으면 남는 자리를 0으로 채운다. 0인 프레임은 전력이 0이라 합과 최댓값을 바꾸지 않는다. 프레임 수는 따로 센다
- 겹침은 (1)에서 같은 샘플을 여러 프레임이 읽는 것으로 처리한다. CPU에서 프레임을 복사해 늘어놓지 않는다
- 입력 버퍼: Orin은 CPU와 GPU가 같은 메모리를 쓰고 `canMapHostMemory = 1`이므로, 기본은 고정(pinned) 호스트 메모리를 GPU가 바로 읽게 한다(`cudaHostAlloc`의 mapped, `cudaHostGetDevicePointer`). 견주기 위해 `cudaMemcpy`로 복사하는 방식도 `flags`로 고를 수 있게 둔다
- 합을 배정밀도로 두는 까닭: 25.6 MS/s에서 50 ms에 더하는 장 수는 4096점·50% 겹침이면 625장, 1024점·75% 겹침이면 5,000장이고, 주기를 늘리면 수만 장이 된다. float로 더하면 장 수가 늘수록 오차가 쌓인다. FFT 자체는 단정밀도(C2C)다
- cuFFT 함수의 인자는 Orin에 설치된 `cufft.h`(11.2.6)의 선언과 NVIDIA 문서를 보고 쓴다

### Python에서 부르기 (FR-05)

- `specgpu.py`: `ctypes`로 위 함수를 감싼 얇은 클래스 `SpecGpu`(넣기, 꺼내기, 계수기). Python 3.6 문법. 시험이 이것으로 GPU 결과를 numpy 기준 구현과 견준다

### 속도 재는 실행 파일 `specgpu_bench` (FR-07)

- 인자: FFT 크기, 겹침, 샘플 속도, 블록 크기(기본 256 KiB), 블록 수, 입력(합성 톤+잡음 / IQ 파일), 입력을 넘기는 방식
- 하는 일: 블록을 차례로 `sg_push`하고 블록마다 걸린 시간을 잰다. 합치는 주기(기본 50 ms 분량)마다 `sg_take`하고 그 시간도 잰다
- 출력(JSON): 조건, 장치 이름과 cuFFT 판, 블록 수, 앞에서 뺀 수, 블록마다 걸린 시간의 중앙값·95번째 백분위수·최댓값, 실시간 비율(걸린 시간 ÷ 그 블록의 샘플이 들어오는 시간)의 중앙값·95번째 백분위수, 계수기
- CPU와 견주기: 같은 블록 크기와 조합으로 numpy 기준 구현을 재는 Python 스크립트를 함께 둔다(NFR-02의 "같은 조건의 CPU 값")

## 3.2 비기능 설계

- 메모리(NFR-06): GPU 버퍼는 묶음 크기 × nfft × 8바이트가 가장 크다. 4096점·50% 겹침이고 블록 하나(65,536샘플)씩 넣으면 한 번에 많아야 32장(첫 블록은 31장)이라 약 1.0 MB, 50 ms 분량(625장)을 한 번에 넣어도 약 20 MB다. available(약 6.3 GB)의 절반보다 훨씬 작다. 실제 값은 `free -m` 앞뒤 차이와 프로세스 RSS로 잰다
- 오류: CUDA와 cuFFT 호출의 결과를 모두 검사해 오류 번호로 돌려준다. 예외를 라이브러리 밖으로 내보내지 않는다
- 빌드(FR-13, NFR-07): CMake 한 벌. `build.sh`가 PATH에 `/usr/local/cuda/bin`을 더하고 구성·빌드한다(명령 하나). 새 패키지를 설치하지 않는다. 빌드 폴더는 `.gitignore`에 넣는다
- GPU가 없는 PC에서는 이 단위의 라이브러리를 빌드하지 않는다. PC에서 도는 시험은 기준 구현과 형식(순서 2)의 것이다(NFR-08)

## 3.3 구현 계획

### 바꿀 파일

| 파일 | 내용 |
| --- | --- |
| `sw/jetson/spec-gpu/include/specgpu.h` (새 파일) | C 함수 선언, 오류 번호, 계수기 구조체 |
| `sw/jetson/spec-gpu/src/specgpu.cu` (새 파일) | 라이브러리 본체(커널 2개, cuFFT 계획, 꼬리 처리, 누적) |
| `sw/jetson/spec-gpu/src/bench_main.cpp` (새 파일) | `specgpu_bench` |
| `sw/jetson/spec-gpu/python/specgpu.py` (새 파일) | `ctypes` 감싸개 |
| `sw/jetson/spec-gpu/python/bench_cpu.py` (새 파일) | 같은 조건의 numpy 측정 |
| `sw/jetson/spec-gpu/tests/` (새 폴더) | Orin에서 도는 단위 시험(Python `unittest`) |
| `sw/jetson/spec-gpu/CMakeLists.txt`, `build.sh` (새 파일) | 빌드 |
| `sw/jetson/spec-gpu/README.md` (새 파일) | 빌드와 쓰는 법, 함수 설명, 손으로 할 절차(FR-12의 이 단위 몫) |
| `.gitignore` | `sw/jetson/spec-gpu/build/` |
| `docs/environment.md` | Orin의 CUDA·cuFFT·컴파일러 판과 PATH 주의 |

순서 5(`spec-link` 뒷부분)의 젯슨 실행 파일은 같은 폴더에 소스를 더해 이 라이브러리를 쓴다. 고치지 않는 것: `sw/jetson/iq-viewer/`, `sw/shared/sdrp/`.

### 구현 차례

1. `specgpu.h`와 Python 감싸개의 뼈대, 시험을 먼저 쓴다(라이브러리가 없어 실패하는 것을 확인)
2. 라이브러리: 만들기·없애기 → 넣기(겹침 0) → 꺼내기 → 꼬리와 겹침 → 끊김 → 계수기
3. Orin으로 옮겨 빌드하고 단위 시험
4. `specgpu_bench`와 `bench_cpu.py`, 측정
5. README, `docs/environment.md`
6. `result-reviewer` 검토 뒤 승인 요청

### 시험 방법 (모두 Orin, `/jetson-preflight` 뒤)

| 시험 | 내용 | 연결 |
| --- | --- | --- |
| 정확도 | 합성 톤, 잡음, 톤+잡음, `sw/shared/test-vectors`의 파형을 넣어 기준 구현과 견줌. −100 dBFS 이상인 칸에서 차이 0.01 dB 이하. 1024 / 4096 / 16384점 × 겹침 0 / 50 / 75% | NFR-01, FR-04 |
| 쪼개 넣기 | 같은 입력을 여러 크기로 쪼개 넣어도 프레임 수와 결과가 같다 | FR-06 |
| 최대 유지 | 한 프레임에만 있는 짧은 톤이 평균에서는 낮고 최대 유지에서는 제 크기 | FR-05 |
| 끊김 | `sg_gap` 뒤에는 끊긴 자리를 넘는 프레임이 없고 버린 샘플 수가 맞다 | FR-06 |
| 계수기 | 넣은 샘플 수로 셈한 프레임 수와 계산한 프레임 수가 같다 | FR-06 |
| 잘못된 인자 | 지원하지 않는 크기, 너무 큰 넣기, 없앤 핸들에 오류 번호 | FR-05 |
| 빌드 | 새로 받은 소스에서 `build.sh` 한 번으로 라이브러리와 실행 파일이 만들어진다 | FR-13 |
| 속도 | 25.6 MS/s, 256 KiB 블록, 조합 9개. 조합마다 블록 2,000개 이상, 앞 10개 제외. 횟수·중앙값·95번째 백분위수. 입력을 넘기는 방식 둘, numpy 값을 함께. 전원 모드와 온도를 적음 | NFR-02 |
| 메모리 | 속도 측정 앞뒤의 `free -m`과 프로세스 RSS | NFR-06 |

결과는 `construction/gpu-fft/measurements.md`에 실행 위치, 입력 종류, 커밋과 함께 적는다.

## 가정과 남은 것

- 블록 하나씩 넣는 것(늦음이 작음)과 50 ms 분량을 모아 넣는 것(계산이 더 효율적) 가운데 무엇을 젯슨 실행 파일의 기본으로 할지는 이 단위의 측정을 보고 순서 5의 계획에서 정한다
- Jetson Nano 2GB: Nano 미확인(CUDA 10.2라 빌드 설정이 다를 수 있음. 범위 밖)
