# 시험 결과: Orin에서 CUDA로 모든 프레임 FFT, 결과는 PC 화면으로

3.5 빌드·시험. 다섯 순서의 결과를 요구사항마다 모으고, 새로 받은 저장소에서 빌드와 시험을 처음부터 다시 했다.
입력은 모두 **합성**이다(모의 보드 `fw_board.py`의 톤, 시험이 만든 톤과 잡음, `sw/shared/test-vectors`의 파형). 실제 보드와 실제 전파는 쓰지 않았다. Jetson Nano 2GB는 **Nano 미확인**이다.

## 시험 환경

- **소스 버전**: 이번에 다시 돌린 것은 커밋 `8c8ad85`(이 PC의 저장소를 새로 clone). 앞서 잰 값의 커밋은 각 단위의 기록에 있다. `8839f53`(순서 5의 측정)과 `8c8ad85` 사이에서 프로그램은 도움말과 머리말의 글만 바뀌었다
- **도구와 버전**: Orin은 L4T R36.4.4, CUDA 12.6, cuFFT 11.2.6, Python 3.10.12, numpy 1.21.5. 작업용 PC는 Windows 11, Python 3.12.10, numpy 2.5.2, PyQt5 5.15.13, pyqtgraph 0.14.0
- **장비와 설정**: Jetson Orin Nano Super(전원 모드 25W), 작업용 PC, 둘 사이는 USB 네트워크. 다시 돌린 뒤 Orin의 온도 42.5–43.7 °C
- **시험일**: 2026-12-30–2027-01-01. 다시 돌린 것은 2027-01-01 00:20–00:24
- **시험한 사람**: AI 도우미. 사람이 손으로 따라 한 확인은 하지 않았다

## 새로 받은 저장소에서 다시 하기

Orin에서 지금 쓰는 폴더를 덮지 않으려고 홈 폴더만 새 폴더로 바꾸고, `sw/jetson/spec-gpu/README.md`의 "젯슨으로 옮기고 빌드하기" 명령을 그대로 썼다. 로그는 `output/run-149`(커밋하지 않음).

| 시험 | 조건 | 예상 | 관찰 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| 옮기기와 빌드 | Orin, `build.sh` 하나 | 라이브러리와 실행 파일이 만들어짐 | `libspecgpu.so`, `specgpu_bench`가 만들어짐. 끝나는 값 0 | 통과 | |
| GPU 쪽 단위 시험 | Orin, `sw/jetson/spec-gpu/tests` | 모두 통과 | 63개 통과 | 통과 | |
| 형식·기준 계산·보내는 프로그램의 단위 시험 | Orin, `sw/shared/spec/tests` | 모두 통과 | 첫 실행은 `test_allframes`를 불러오지 못해 실패(45개만 돎). `sw/jetson/iq-viewer`를 함께 옮긴 뒤 63개 통과 | 통과 | 표시기의 계산과 견주는 시험이라 그 폴더가 있어야 함(`sw/shared/spec/README.md`에 적혀 있음). 젯슨으로 옮기는 명령에는 들어 있지 않고, 그 README가 시키는 시험도 아님 |
| 짧은 실행 | Orin 안, 25.6 MS/s, 4096점, 50 %, 10초 두 번 | 버린 샘플 0, 초당 20 ± 1장 | 두 번 모두 스크립트 판정 PASS, 20.00장 | 통과 | 되는지만 봄. 정식 값은 순서 5의 T6 |
| 단위 시험 | 작업용 PC | 모두 통과 | `sw/shared/spec` 61개 통과·2개 건너뜀, `spec-gpu` 19개 통과·GPU가 필요한 44개 건너뜀, `sw/shared/sdrp` 59개 통과, `spectrum-ui` 96개 통과 | 통과 | |

## 결과

근거의 T 번호는 각 단위의 `measurements.md`에 있는 절이다.

| 요구사항 | 작업 단위 | 시험 종류 | 결과 | 근거 |
| --- | --- | --- | --- | --- |
| FR-01 데이터시트 목록 | `chain-budget` | 문서 확인 | 통과. 예외 하나: ADC 속도의 한계(25–640 MHz)는 두 문서에 없어 웹 문서와 드라이버 상수로 적음 | `docs/references/datasheets/README.md`. PDF는 `git status`에 나오지 않음 |
| FR-02 속도 계산 문서 | `chain-budget` | 문서 확인 | 통과. 확인 못 한 값은 문서의 "아직 모르는 것"에 있음 | `docs/chain-budget.md` |
| FR-03 계산의 정의와 기준 구현 | `spec-link` | 단위 시험(작업용 PC, Orin) | 통과. 표시기와 최대 0.00036 dB 차이 | `spec-link` T2 |
| FR-04 FFT 크기 3 × 겹침 3 | `spec-link`, `gpu-fft` | 단위 시험 | 통과 | `spec-link` T1·T7, `gpu-fft` T1 |
| FR-05 GPU 라이브러리 | `gpu-fft` | 단위 시험(Orin) | 통과. 정확도는 NFR-01의 예외를 포함 | `gpu-fft` T1, T5 |
| FR-06 계수기 | `gpu-fft`, `spec-link` | 60초 실행(Orin) | 통과 | `spec-link` T6 |
| FR-07 속도 재는 프로그램 | `gpu-fft` | 실행(Orin) | 통과 | `gpu-fft` T2 |
| FR-08 보드에서 받아 GPU로 계산 | `spec-link` | 60초 실행(Orin), PC의 모의 보드와 이음 | 통과. C++가 아니라 Python 프로그램(사용자 확인 전) | `spec-link` T6, T9 |
| FR-09 결과 형식 | `spec-link` | 단위 시험, Orin → PC | 통과 | `spec-link` T1, T5, T8 |
| FR-10 PC가 없거나 느려도 계속 | `spec-link` | Orin → PC | 통과. 화면을 다섯 번 켰다 껐고 빠진 샘플 0 | `spec-link` T8 |
| FR-11 PC 화면 | `pc-ui` | 작업용 PC, Orin → PC | 통과. 표시기와 두 창을 나란히 놓고 본 것은 아님 | `pc-ui` 기록, `spec-link` T8·T9 |
| FR-12 README | 전체 | 명령을 따라 함 | **일부 통과.** 옮기기, 빌드, 띄우기, 끝내기, PC 화면은 함. 전원을 뺐다 켠 뒤의 절차는 미수행 | 위 표, `spec-link` T10 |
| FR-13 폴더와 빌드 | `gpu-fft` | 새로 받은 저장소에서 빌드(Orin) | 통과 | 위 표 |
| NFR-01 정확도 | `gpu-fft` | 단위 시험(Orin) | 통과(2026-12-31에 사용자가 받아들인 예외를 포함) | `gpu-fft` T1 |
| NFR-02 실시간 비율 | `gpu-fft` | 측정(Orin) | 통과. 중앙값 0.24–0.27, 95번째 백분위수 0.40–0.51 | `gpu-fft` T2 |
| NFR-03 60초 연속 | `spec-link` | 측정(Orin), 3번 | 통과 | `spec-link` T6 |
| NFR-04 초당 20 ± 1장, 1 MB/s 미만 | `spec-link` | 측정(Orin → PC), 3번 | 통과. 19.95–20.00장, 0.656–0.657 MB/s | `spec-link` T8 |
| NFR-05 늦음 중앙값 100 ms 이하 | `spec-link` | 측정(Orin), 3번 | 통과. 52.6–52.7 ms | `spec-link` T6 |
| NFR-06 메모리 | `gpu-fft`, `spec-link` | 측정(Orin) | 통과. available이 62–85 MB 줄어듦 | `spec-link` T6 |
| NFR-07 문법과 도구 | 전체 | 단위 시험(WSL의 Python 3.6.9), 빌드(Orin) | 통과. Orin에 설치한 것 없음 | `spec-link` T5, `gpu-fft` T5 |
| NFR-08 GPU 없는 PC에서의 시험 | `spec-link`, `pc-ui` | 단위 시험(작업용 PC) | 통과 | 위 표 |
| NFR-09 기록 | 전체 | `result-reviewer` | 단위마다 검토를 받아 고침. 순서 5의 기록은 20곳을 고친 뒤 다시 검토받지는 않음 | 각 단위의 기록 |

## 실패와 남은 문제

- **미수행 (사람이 해야 함)**: Orin의 전원을 뺐다 켠 뒤 README만 보고 다시 띄우기, USB 케이블을 뽑았을 때 끊기고 다시 이어지는 것
- **미수행 (장비가 없음)**: 실제 보드, 유선 랜으로 25.6 MS/s 받기, Jetson Nano 2GB
- DATA를 기본값(65,536샘플)보다 작게 요청하면 25.6 MS/s를 못 따라간다(4,096샘플에서 70 %를 버림. `spec-link` T7)
- 두 채널을 받으며 한 채널만 계산하는 것은 단위 시험으로만 봤다
- 125초보다 긴 연속 실행은 하지 않았다
