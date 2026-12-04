# 시험과 측정 기록: viewer-mod

- 기록일: 2026-12-04
- 상태: **1차(PC 안의 구현과 단위 시험)와 2차의 젯슨 단위 시험(`run-019`)을 했다.** 통합 시험(PC ↔ 젯슨)과 측정 M1–M3은 아직이다. 3.4 승인 요청 전이다. 1차 뒤 구현 질문 Q1(A)에 따른 고침과 젯슨 단위 시험은 주 세션이 했다.
- 설계: [`design.md`](design.md) (3.1–3.3 승인 2026-12-04)
- 이 기록은 병렬로 진행한 작업(`viewer-mod` 보조 작업자)이 썼다. 같은 시각에 `sg-app` 작업이 MATLAB과 127.0.0.1의 5100–5199 포트를 썼다. 이 단위의 시험은 OS가 고른 포트(포트 0)만 썼고 5000과 5100–5199는 쓰지 않았다.
- `docs/interface.md`는 고치지 않았다. 넣을 문안은 아래 "`docs/interface.md`에 넣을 문안(제안)"에 있다.
- 이 기록의 결과는 모두 **PC**에서 얻었고 입력은 모두 **합성**이다. 젯슨에서 실행한 것은 없다.

## 구현 진행

| 항목 | 상태 |
| --- | --- |
| `dsp.py`: `rrc_taps`, `matched_symbols`, `eye_traces`, `decimate_max`(묶음 크기 `max_group`) | 끝. PC 단위 시험 통과. 젯슨(Python 3.6.9, numpy 1.13.3)에서 확인 전 |
| `view.py`: 그래프 3개(워터폴, 성상도, 눈 다이어그램) 등록, `Waterfall`, `SignalInfo`, 배치 규칙, 결과 다시 쓰기(`Tick`), 보드가 받아들인 설정(`ShownConfig`, (1)), 측정값 글자, 기본 그래프, 입력 해석 | 끝. PC 단위 시험 통과. 젯슨에서 확인 전 |
| `window.py`: 신호 정보 칸, 워터폴 색 범위 칸, 그래프 3개 그리기, Qt 신호로 버튼 갱신((2)), 거부 때 축과 글자를 받아들인 설정으로 둠((1)) | 구현 끝. **PC의 공식 단위 시험에서는 건너뜀**(PyQt5 없음). 판이 다른 보조 환경에서만 창 시험 11개가 통과했다. 젯슨(PyQt5 5.10.1, pyqtgraph 0.10.0)에서 확인 전 |
| `client.py`: `notice`와 `reason` 나누기, 정지 요청 직후의 끝 이유((3)), `on_state` | 끝. PC 단위 시험 통과. 젯슨에서 확인 전 |
| `__main__.py`: `--symbol-rate`, `--rolloff`, `--timing`, `--wf-min`, `--wf-max`, `--graphs` 기본값 | 끝 |
| 단위 시험: `test_client` 51개(7개 더함), `test_dsp` 34개(14개 더함), `test_view` 35개(21개 더함), `test_window` 11개(7개 더함) | 끝. PC에서 120개 통과, 11개 건너뜀(`pc-run-mod06`). 구현 질문 Q1 뒤 `test_view` 36개, PC에서 121개 통과, 11개 건너뜀(`pc-run-mod08`, 아래 "구현 질문 Q1에 따른 고침") |
| 시험이 실패할 수 있는지(일부러 고장 낸 사본 23개) | 끝. 1회차(`pc-run-mod04`)에서 시험의 약점 2개를 찾아 고쳤고, 고친 시험으로 다시 했다(`pc-run-mod07`) |
| `README.md`(표시기) | 끝 |
| 시험 벡터: `sw/host/matlab-sg/tests/make_viewer_vectors.m`, `sw/shared/test-vectors/sg-signals/` | 끝(PC, MATLAB). 다시 만들면 9개 파일이 바이트까지 같다 |
| `docs/interface.md` | 고치지 않음(주 세션이 고침). 문안은 아래 |
| 젯슨 단위 시험 | 끝. 132개 통과(`run-019`) |
| 통합 시험 (PC ↔ 젯슨) | 다음 차례(2차)에서 함 |
| 측정 M1–M3 | 다음 차례(2차)에서 함 |

## 시험 대상과 환경

| 항목 | 값 |
| --- | --- |
| 소스 | 커밋 `f7a7eb5` 위의 **커밋하지 않은 변경**. 파일마다의 해시는 아래 표에 있다. 최종 판의 공식 단위 시험(`pc-run-mod06`, 19:31:43–19:32:15)과 고장 낸 사본 2회차(`pc-run-mod07`)를 이 판으로 했다. 시험 벡터 만들기(`pc-run-mod01`, `pc-run-mod02`)는 표시기 코드와 관계없다. `pc-run-mod03`–`pc-run-mod05`는 `test_view.py`의 시험 2개를 고치기 전 판(`d5d1f4bf4006`)으로 했고, 나머지 파일은 최종 판과 같다(아래 "시험으로 찾아 고친 것") |
| PC | Windows 11 Pro (10.0.26200), Python 3.12.10, numpy 2.5.2. PyQt5와 pyqtgraph는 없다. 시험 벡터는 MATLAB 26.2.0.3433840 (R2026b) Update 1로 만들었다 |
| 보조 환경 (PC, 젯슨과 판이 다름) | 저장소 밖에 만든 Python 가상 환경: Python 3.12.10, PyQt5 5.15.11 (Qt 5.15.2), pyqtgraph 0.14.0, numpy 2.5.5, pyflakes 4.1.0. 창 시험, 그리기 점검, 정적 검사, 창 코드의 고장 낸 사본에만 썼다. 젯슨 판(PyQt5 5.10.1, Qt 5.9.5, pyqtgraph 0.10.0, numpy 1.13.3)의 결과로 쓰지 않는다 |
| pyqtgraph 0.10.0 소스 | Ubuntu 18.04 패키지 `python3-pyqtgraph_0.10.0-1_all.deb`(453,398바이트, SHA-256 앞 12자리 `e1552298cc4a`)를 PC에 풀어 소스를 읽었다(실행하지 않음). 젯슨에 풀어 둔 패키지와 이름이 같고, 크기가 `stream-skeleton/implementation-questions.md`에 적힌 패키지 목록의 크기와 같다. 젯슨의 파일과 바이트로 비교하지는 않았다 |
| 젯슨 | 쓰지 않았다(2차) |
| 시각 | PC 시계(`date`, +09:00) |
| 결과 파일 | `output/`(커밋하지 않음). `pc-run-mod01`(시험 벡터 만들기), `pc-run-mod02`(다른 폴더에 다시 만들어 비교), `pc-run-mod03`(고치기 전 판의 PC 단위 시험), `pc-run-mod04`(고장 낸 사본 1회차), `pc-run-mod05`(고치기 전 판의 호환 점검과 보조 점검), `pc-run-mod06`(최종 판: PC 공식 단위 시험, 젯슨 호환 점검, 보조 환경의 창 시험과 그리기 점검, 단위 시험이 확인한 값의 숫자), `pc-run-mod07`(최종 판으로 고장 낸 사본 2회차). 폴더마다 명령, 시작·끝 시각, 로그, 종료 코드를 남겼다. 소스 해시는 `source.sha256`에 있다(`pc-run-mod04`에는 없음. 아래 "시험이 실패할 수 있는지") |

| 파일 | SHA-256 앞 12자리 | `f7a7eb5`와 비교 |
| --- | --- | --- |
| `sw/jetson/iq-viewer/iqviewer/__init__.py` | `5fa585bf918c` | 같음 |
| `iqviewer/__main__.py` | `2fa9e7dc95e9` | 고침 |
| `iqviewer/client.py` | `d961303c505f` | 고침 |
| `iqviewer/dsp.py` | `a06351630baa` | 고침 |
| `iqviewer/report.py` | `2b71806aebdd` | 같음 |
| `iqviewer/view.py` | `9490f479404e`(Q1 뒤 `feaabe99d44e`) | 고침 |
| `iqviewer/window.py` | `fe8c14a2bc64` | 고침 |
| `tests/test_client.py` | `76ab8695c6b9` | 고침 |
| `tests/test_dsp.py` | `ef8193ad8c03` | 고침 |
| `tests/test_view.py` | `ed34b0ebc2aa`(고치기 전 `d5d1f4bf4006`, Q1 뒤 `761416fcc615`) | 고침 |
| `tests/test_window.py` | `99ce12e0cdc6` | 고침 |
| `run_viewer.sh` | `3ee2ee992f32` | 같음 |
| `README.md` | `1b4e59dfd3c4`(Q1 뒤 `62b5a63cf01d`) | 고침 |
| `sw/shared/sdrp/sdrp.py`, `board_sim.py` | `890fe0bc83d3`, `d719b7d449d7` | 같음(`git status`에 나오지 않음). 작업 폴더의 파일이 CRLF 줄바꿈이라 커밋의 blob(LF)과 해시가 다르다. `viewer-core` 기록의 해시와 같다 |
| `sw/host/matlab-sg/tests/make_viewer_vectors.m` | `1c190c7ce15c` | 새로 |
| `sw/shared/test-vectors/sg-signals/README.md` | `5127b33defbb` | 새로 |
| `sw/shared/test-vectors/sg-signals/.gitattributes` | `d11c5e100a00` | 새로 |
| 시험 벡터 9개 | 아래 "시험 벡터" 표 | 새로 |

### 입력의 종류

| 표기 | 뜻 |
| --- | --- |
| 시험 벡터 | MATLAB 신호원(`sg-signals`의 `SignalSource`)으로 만든 디지털 변조 파형 4개와 RRC 계수(`rrc-taps.json`). 시험은 파일에서 읽는다 |
| 계산한 톤 | 시험 코드가 numpy로 만든 CW 톤(int16로 반올림) |
| 시험용 모의 보드 | `test_client.py` 안의 `FakeBoard`. 127.0.0.1에서 OS가 고른 포트로 접속을 받고, 연결 끊기, 응답 순서 바꾸기, 형식이 틀린 메시지를 일부러 만든다 |
| 가짜 클라이언트 | `test_view.py`, `test_window.py` 안의 코드. 가진 IQ를 `snapshot()`으로 돌려준다. 창 시험의 것은 설정 거부(샘플률 2 MS/s)와 다른 스레드에서의 끝남도 흉내 낸다 |

모든 신호는 계산으로 만들었다(합성). 가상 보드, 파일 재생(녹화), 실제 보드로 한 시험은 없다.

## 시험 벡터 (PC, MATLAB, 합성)

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| 만들기 | `pc-run-mod01`, MATLAB 18:34:42–18:34:57. 저장소 최상위에서 `matlab -batch "disp(version); cd sw/host/matlab-sg/tests; make_viewer_vectors()"` (`matlab-command.txt`, `matlab.log`) | 9개 파일, 파일마다 32,000바이트 이하. 만들 때 기준 수신기로 되돌린 심볼이 씨앗의 심볼 번호와 모두 같고 EVM 1 % 이하 | 9개. 가장 큰 파일은 16QAM, 64QAM의 `.iq16`(32,000바이트). 기준 수신기 EVM: QPSK 0.2868 %(1004심볼), 16QAM 0.5948 %(980), 64QAM 0.2977 %(780), 8PSK 0.0668 %(1004). 판정이 모두 맞음. 클리핑 0 | 통과 | 첫 시도는 `make_viewer_vectors.m`의 `compose` 사용 오류로 파일을 쓰기 전에 멈췄다(`matlab-try1-failed.log`). 고친 판(`1c190c7ce15c`)으로 만들었다 |
| 다시 만들기 | `pc-run-mod02`, 18:35:53–18:36:08. 같은 MATLAB으로 `output/pc-run-mod02/regen`에 다시 씀 | 9개 파일이 바이트까지 같음(씨앗 고정) | 같음(`compare.txt`, `regen.sha256`) | 통과 | 첫 시도는 명령의 따옴표 오류로 MATLAB이 실행하지 않았다(`matlab-try1-quote-error.log`) |
| 신호원의 판 | 신호원 파일 5개(`SignalSource.m`, `DigitalModulator.m`, `SgSettings.m`, `+sgsig/constellation.m`, `+sgsig/turns.m`)의 SHA-256(`pc-run-mod01/signal-source-hashes.txt`) | 커밋 `0a83075`(`sg-signals` 구현)의 파일과 같음 | 같음 | 통과 | `sg-app` 작업이 같은 시각에 `sw/host/matlab-sg/`의 다른 파일을 고치고 있었으나 이 5개는 바뀌지 않았다 |

| 파일 | 크기(바이트) | 심볼 | SHA-256 앞 12자리 |
| --- | --- | --- | --- |
| `qpsk-sps4-r035.iq16`, `.json` | 16,384, 2,842 | 1024 | `45953e08bb70`, `ecdf94a48bfe` |
| `16qam-sps8-r010.iq16`, `.json` | 32,000, 3,691 | 1000 | `51edff6a7d40`, `d2e3c6fa1fb9` |
| `64qam-sps10-r035.iq16`, `.json` | 32,000, 5,642 | 800 | `c2d241bf8e9a`, `9ec530aa273f` |
| `8psk-sps2-r100.iq16`, `.json` | 8,192, 2,914 | 1024 | `5e7ec6286fce`, `7df8de56ca8a` |
| `rrc-taps.json` | 24,402 | 롤오프 4가지 × sps 3가지 | `be5b7a0beab5` |

모든 파일이 `.gitignore`에 걸리지 않는다(`git check-ignore`). 만든 방법, 형식, 전체 해시는 [`sw/shared/test-vectors/sg-signals/README.md`](../../../../../../sw/shared/test-vectors/sg-signals/README.md)에 있다.

## 단위 시험

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| 표시기 131개, 최종 판 (`test_client` 51, `test_dsp` 34, `test_view` 35, `test_window` 11) | PC, Python 3.12.10, numpy 2.5.2, PyQt5 없음. `pc-run-mod06`(19:31:43–19:32:12, `unittest.log`, `source.sha256`, `versions.txt`). 저장소 최상위에서 `python -m unittest discover -s sw/jetson/iq-viewer/tests -v` | 120개 통과, `test_window` 11개 건너뜀 | 120개 통과, 11개 건너뜀(27.7초) | 통과 | `test_window`는 PyQt5와 pyqtgraph가 있을 때만 돈다. 고치기 전 판은 `pc-run-mod03`(19:17:27–19:17:56)에서 120개 통과, 11개 건너뜀(28.0초). 로그는 콘솔 인코딩(CP949)이라 UTF-8 사본(`unittest.utf8.log`)을 함께 두었다 |
| 표시기 132개, 구현 질문 Q1 뒤 판 (`test_view` 36) | PC, Python 3.12.10, numpy 2.5.2, PyQt5 없음. `pc-run-mod08`(22:12:36–22:13:04, `test.log`, `source.sha256`, `versions.txt`, `command.txt`). 명령은 위와 같음 | 121개 통과, `test_window` 11개 건너뜀 | 121개 통과, 11개 건너뜀(27.6초), 종료 코드 0 | 통과 | 주 세션이 실행. 아래 "구현 질문 Q1에 따른 고침" |
| 표시기 132개, 구현 질문 Q1 뒤 판 | 젯슨(Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1, pyqtgraph 0.10.0은 사용자 폴더에 푼 것), L4T R32.7.1, MAXN, 온도 37–50 °C, available 1198 MB. `output/run-019`(22:39:32–22:40:05, 커밋 `68081a3`(`f7a7eb5`에 `docs/environment.md` 한 줄) 위의 커밋하지 않은 변경, 옮긴 세 폴더의 파일 해시가 PC와 같음: `sw/jetson/iq-viewer` 13개, `sw/shared/sdrp` 6개, `sw/shared/test-vectors` 11개). 명령은 `command.txt`: `QT_QPA_PLATFORM=offscreen`, pyqtgraph 폴더를 `PYTHONPATH`에 | 132개 통과(창 시험 11개 포함) | 132개 통과, 0개 건너뜀(30.8초), 종료 코드 0 | 통과 | 주 세션이 실행. `test_paint_all_graphs`에서 Qt offscreen 플러그인의 "This plugin does not support propagateSizeHints()"가 한 줄 나왔고 시험은 통과했다 |
| `test_window` 11개, 보조 | PC 보조 환경(위), `QT_QPA_PLATFORM=offscreen`, `-W ignore::DeprecationWarning`. `pc-run-mod06`(`window-venv.log`) | 11개 통과 | 11개 통과(0.7초) | 참고. 판이 젯슨과 달라 판정에 쓰지 않는다 | 경고를 숨긴 것은 pyqtgraph 0.14가 히스토그램의 `stepMode=True`(`viewer-core`부터 있던 코드)를 바꿀 것이라 알리기 때문이다. 0.10에서는 맞는 값이다 |

| 계획한 단위 시험 (설계 3.3) | 해당 시험 | 결과 (PC, `pc-run-mod06`. 숫자는 `values.log`) |
| --- | --- | --- |
| RRC 계수 | `RrcTest` 3개: `test_matches_matlab_rcosdesign`(12가지, 계수마다 1e-12, 에너지 1, 좌우 대칭), `test_singular_points_are_finite`, `test_bad_arguments` | 통과. MATLAB과의 최대 차이 2.9e-16(롤오프 0.1, sps 8), 에너지 − 1의 최대 2.2e-16, 좌우 차이 0 |
| 심볼 계산 (FR-32 바탕) | `test_vectors_give_seed_symbols`(벡터 4개. 양 끝 10심볼을 뺀 모든 심볼을 차례대로 고르고, 판정이 모두 맞고, EVM 1 % 이하, 평균 전력 1), `test_snapshot_not_on_symbol_boundary`(3샘플 뒤에서 잘라 `first_index`를 맞춰 주면 같은 심볼 시점의 값이 1e-9 안), `test_vector_through_graph_set`(`GraphSet`을 거쳐, 심볼 계산 구간이 스냅숏보다 짧을 때) | 통과. EVM: QPSK 0.2868 %(1004심볼), 16QAM 0.5905 %(980), 64QAM 0.2937 %(780), 8PSK 0.0668 %(1004). 3샘플 뒤에서 자르면 1003, 979, 779, 1002심볼에서 0.2868, 0.5904, 0.2933, 0.0668 % |
| 시험이 실패할 수 있는지 | `test_wrong_timing_or_index_fails` | 통과. 16QAM sps 8에서 타이밍 2: EVM 41.75 %, `first_index` + 1: 20.80 %(둘 다 10 % 초과, 판정도 틀림) |
| 받은 IQ 성상도 | `test_received_iq_cw_radius`(CW −10 dBFS, 2048점, 반지름 ± 0.5 %, 표준편차 / 평균 1 % 이하) | 통과. 반지름 평균 0.316237(기대 0.316228), 최대 상대 오차 0.0034 %, 표준편차 / 평균 0.0007 % |
| 심볼률 검사 (A-03) | `MatchedSymbolsTest.test_rate_must_give_integer_sps`(300,000, 1,000,000, 2,000,000, 0은 "rate_mismatch", 500,000(sps 2)은 계산), `ConstellationTest.test_rate_must_give_integer_sps`(성상도와 눈에 "심볼률이 샘플률과 맞지 않음: sps = 3.33" 등, 점 없음), `test_received_iq_cw_radius`(빈칸이면 받은 IQ, 눈은 "심볼률 입력 필요"), `SignalInfoTest` 3개(심볼률: 글자, 음수, 0, 지수 표기, 소수, 전각 숫자. 롤오프: 1.2, 0.09, 0.01 간격이 아닌 0.355, nan, inf, 음수. 타이밍: sps 이상, 음수, 소수, 글자를 거절. 틀린 칸은 이유를 내고 이전 값) | 통과 |
| 눈 다이어그램 (FR-36 바탕) | `EyeTest` 3개 | 통과. QPSK 심볼 시점의 \|I\| 평균 0.7068(1/√2 = 0.7071), 표준편차 / 평균 0.258 %(기준 5 % 이하). ± 0.5심볼에서는 74.6 %, 74.5 %. 구간 200개, 구간마다 끝에 NaN. sps 100에서 4샘플 간격(2심볼에 51점) |
| 워터폴 (FR-35 바탕) | `WaterfallTest` 6개, `DecimateTest` 2개 | 통과. 맨 위가 최근 줄이고 256줄을 넘으면 가장 오래된 줄이 빠짐. 4096칸을 1024칸으로 줄여도 한 칸짜리 톤이 남음. +100 kHz 톤은 맨 위 줄의 최댓값 칸 614(칸 가운데 99,975.6 Hz), +200 kHz는 716(199,585.0 Hz): 옮겨 간 양 99,609.4 Hz(100 kHz와 −390.6 Hz, 한 칸 976.6 Hz 안). 중심·샘플률·FFT 크기·스트림·클라이언트가 바뀌면, 그리고 워터폴을 다시 켜면 비움. 색 범위는 최소 ≥ 최대, −150–+10 dBFS 밖, 숫자 아님(빈칸, nan, inf 포함)을 거절 |
| 배치 | `LayoutTest` 2개 | 통과(63가지) |
| 켜진 것만 계산 (FR-38) | `test_symbols_once_per_tick`(성상도와 눈이 함께 켜져도 갱신마다 1번, 둘 다 꺼지거나 심볼률이 없으면 0번), `test_spectrum_computed_once`(스펙트럼만, 워터폴만, 둘 다: 갱신마다 1번. 히스토그램만: 0번), 전부터 있던 `test_disabled_graph_is_not_computed` | 통과 |
| (1) 거부된 설정 | `ShownConfigTest.test_rejected_config_is_not_shown`(PC), `test_rejected_config_keeps_axis_and_text`(창) | PC 통과. 창 시험은 보조 환경에서만 통과(젯슨에서 확인 전) |
| (2) [시작] 풀림 | `test_on_state_from_receive_thread`(PC: 상태가 바뀔 때마다 수신 스레드에서 한 번씩 알리고, 마지막 알림 때 `running()`이 이미 거짓), `test_start_released_by_state_signal`(창: 화면 타이머를 멈추고 다른 스레드에서 끝내면 사건 처리만으로 [시작]이 풀림) | PC 통과. 창 시험은 보조 환경에서만 통과(젯슨에서 확인 전) |
| (3) 끝난 이유 | P10 `test_stop_unsent_keeps_reason`, P11 `test_board_finishes_as_stop_is_requested`, P12 `test_board_closes_as_stop_is_requested`, 더한 것 `test_format_error_as_stop_is_requested` | 통과. 아래 표 |
| 계획 표에 없던 시험 | `test_board_finishes_without_stop_request`, `test_notice_and_reason`, `OptionsTest` 3개(실행 옵션), `test_measurement_lines_new_rows`, `test_signal_text`, `test_states`, `test_needed_samples`, `test_too_short`, `test_zeros_give_zero_scale`. 창: `test_signal_info_fields`, `test_waterfall_range_field`, `test_all_graphs_draw`(FR-25 바탕), `test_paint_all_graphs`(그리기까지 예외 없음), `test_new_graphs_toggle`(FR-38) | PC 통과. 창 시험 5개는 보조 환경에서만 통과(젯슨에서 확인 전) |

(3)의 세 경우는 `viewer-core`의 탐침(`output/pc-run-014/probe.py`)의 P10–P12를 시험으로 옮긴 것이다. 끝난 상태와 세는 수는 탐침 결과와 같고 이유만 남는다.

| 경우 | 탐침 결과(`viewer-core`, 고치기 전) | 이번 시험(상태, 이유, 연결 오류, 미확인 구간, 형식 오류, 접속) |
| --- | --- | --- |
| P10 [정지] 뒤 STOP을 보내지 못함(보내기에서 `BrokenPipeError`) | 정지, 이유 빈칸, 연결 오류 1, 미확인 구간 1 | 정지, "정지 요청 중 STOP을 보내지 못함: BrokenPipeError: [Errno 32] Broken pipe (시험)", 1, 1, 0, 1회 |
| P11 [정지] 뒤 STOP을 보내기 전에 ACK(STOP, 0)이 옴 | 정지, 빈칸, 0, 0 | 정지, "정지 요청 중 보드가 전송을 끝냄", 0, 0, 0, 1회 |
| P12 [정지] 뒤 STOP을 보내기 전에 보드가 연결을 닫음 | 정지, 빈칸, 1, 1 | 정지, "정지 요청 중 보드가 연결을 닫음", 1, 1, 0, 1회 |
| [정지] 뒤 STOP을 보내기 전에 형식 오류(더함) | 탐침 없음 | 정지, "정지 요청 중 형식 오류: magic …", 0, 1, 1, 1회 |

P11, P12와 형식 오류 시험은 표시기의 폴링 간격(`POLL_S`)을 3초로 늘려, 보드가 보낸 것이 정지 요청을 알아채는 폴링보다 먼저 닿게 했다(매번 같은 순서를 만들기 위해. 코드 경로는 같다).

## 시험이 실패할 수 있는지 (일부러 고장 낸 사본)

방법: 저장소 파일은 건드리지 않고, 고장마다 `sw/jetson/iq-viewer`, `sw/shared/sdrp`, `sw/shared/test-vectors`를 `output/pc-run-mod0N/<번호>/`에 같은 상대 위치로 복사한 뒤 한 곳만 바꿔(바꿀 글이 정확히 한 번 있는지 확인) 시험을 돌렸다. `m`은 PC의 Python(PyQt5 없음)으로 표시기 시험 전체(131개, 그중 창 시험 11개는 건너뜀)를, `w`는 보조 환경(판이 젯슨과 다름)으로 `test_window.py` 11개를 돌렸다. 둘 다 `-W ignore::DeprecationWarning`, `QT_QPA_PLATFORM=offscreen`으로 돌렸다. "잡힘"은 종료 코드가 0이 아니고, 그 고장을 겨눈 시험이 모두 실패한 것이다. 스크립트는 `mutants.py`, 결과는 `summary.txt`와 사본마다의 `unittest.log`다.

| 회차 | 폴더 | 시각(PC) | 소스 | 결과 |
| --- | --- | --- | --- | --- |
| 1회차 | `pc-run-mod04` | 19:21:07–19:30:08 | `test_view.py`를 고치기 전 판(`d5d1f4bf4006`). 나머지는 최종 판과 같다. 이 폴더에는 해시 파일을 남기지 않아, 사본 안의 파일 27개(`iq-viewer`, `sdrp`, 시험 벡터)가 `pc-run-mod03`의 `source.sha256`과 같음을 나중에 확인했다 | 23개 중 21개 잡힘. `m03`, `m10`은 안 잡힘 |
| 2회차 | `pc-run-mod07` | 19:32:30–19:41:31 | 최종 판(`source.sha256`이 `pc-run-mod06`과 같고, 사본 안의 파일 27개도 같다) | 23개 모두 잡힘 |

1회차의 첫 시도(19:19:37–19:20:09)는 첫 사본의 결과 줄을 콘솔(CP949)에 쓰다가 "–" 글자에서 `UnicodeEncodeError`로 멈췄다(`driver-try1-print-encoding-error.log`, `try1-*.txt`). 출력 인코딩을 UTF-8(`PYTHONIOENCODING=utf-8`)로 정하고 처음부터 다시 했다.

| 번호 | 고장 낸 곳 | 바꾼 것 | 2회차(`pc-run-mod07`, 최종 판): 실패한 시험 | 1회차(`pc-run-mod04`)와 다른 점 |
| --- | --- | --- | --- | --- |
| `m01-rrc-edge` | `dsp.rrc_taps` | 특이점(t = ±1/(4β)) 처리를 없앰 | 4개: `test_matches_matlab_rcosdesign`, `test_singular_points_are_finite`, `test_vectors_give_seed_symbols`, `test_wrong_timing_or_index_fails` | 같음 |
| `m02-symbol-index-plus1` | `dsp.matched_symbols` | 필터 출력 첫 샘플의 스트림 번호에 1을 더함 | 4개: `test_qpsk_eye_opens_at_symbol_time`, `test_snapshot_not_on_symbol_boundary`, `test_vector_through_graph_set`, `test_vectors_give_seed_symbols` | 같음 |
| `m03-tick-first-not-adjusted` | `view.Tick._compute_symbols` | 심볼 계산 구간의 첫 번호를 맞추지 않음(스냅숏의 첫 번호를 그대로 씀) | 1개: `test_vector_through_graph_set` | **안 잡힘**: 131개가 모두 통과(종료 코드 0) |
| `m04-dsp-allows-sps1` | `dsp.matched_symbols` | sps 1을 허용(A-03) | 1개: `test_rate_must_give_integer_sps` | 같음 |
| `m05-view-allows-sps1` | `view.sps_of` | sps 1을 허용(A-03) | 1개: `test_rate_must_give_integer_sps` | 같음 |
| `m06-eye-no-nan` | `dsp.eye_traces` | 구간 사이의 NaN을 뺌 | 4개: `test_count_and_short_input`, `test_points_per_symbol_limit`, `test_qpsk_eye_opens_at_symbol_time`, `test_vector_through_graph_set` | 같음 |
| `m07-waterfall-not-rotated` | `view.Waterfall.image` | 원형 버퍼를 최근 줄이 맨 위가 되게 돌리지 않고 그대로 돌려줌 | 2개: `test_rows_push_down_and_drop_oldest`, `test_tone_moves_by_100khz` | 같음 |
| `m08-decimate-mean` | `dsp.decimate_max` | 최댓값 대신 평균으로 묶음 | 2개: `test_keeps_one_bin_tone`, `test_short_and_uneven_rows` | 같음 |
| `m09-waterfall-key-no-fc` | `view.GraphSet.tick` | 워터폴을 비우는 조건에서 중심 주파수를 뺌 | 1개: `test_cleared_when_receiving_settings_change` | 같음 |
| `m10-layout-waterfall-not-full-row` | `view.FULL_ROW` | 워터폴을 한 줄을 다 쓰는 그래프에서 뺌 | 2개: `test_all_combinations`, `test_positions` | **`test_positions`만 실패**하고 겨눈 시험 `test_all_combinations`는 통과 |
| `m11-symbols-not-shared` | `view.Tick.symbols` | 심볼 계산을 다시 쓰지 않음(부를 때마다 계산) | 1개: `test_symbols_once_per_tick` | 같음 |
| `m12-spectrum-not-shared` | `view.Tick.spectrum` | 스펙트럼 계산을 다시 쓰지 않음 | 1개: `test_spectrum_computed_once` | 같음 |
| `m13-cw-scale-1pct` | `view._compute_constellation` | 받은 IQ를 풀스케일 × 1.01로 나눔(크기 약 1 % 작게) | 1개: `test_received_iq_cw_radius` | 같음 |
| `m14-rolloff-no-range` | `view.parse_rolloff` | 0.1–1.0 범위 검사를 뺌 | 3개: `test_bad_options`, `test_parse_fields`, `test_update_keeps_previous_value_on_error` | 같음 |
| `m15-wf-range-allows-equal` | `view.parse_wf_range` | 최소 = 최대를 허용 | 1개: `test_color_range_input` | 같음 |
| `m16-rejected-config-not-shown` | `view.state_text` | 상태 칸에 거부된 설정을 붙이지 않음((1)) | 1개: `test_rejected_config_is_not_shown` | 같음 |
| `m17-stop-reason-not-kept` | `IcdClient._lost_link`, `IcdClient._session` | "정지 요청 중 …" 이유를 남기지 않음((3) 고치기 전으로) | 4개: `test_board_closes_as_stop_is_requested`, `test_board_finishes_as_stop_is_requested`, `test_format_error_as_stop_is_requested`, `test_stop_unsent_keeps_reason` | 같음 |
| `m18-running-ignores-finished` | `IcdClient.running` | 끝남 표시(`_finished`)를 보지 않음((2)) | 1개: `test_on_state_from_receive_thread` | 같음 |
| `m19-detail-notice-only` | `IcdClient.stats` | `detail`을 `notice`로만 채움 | 15개: `test_board_finishes_without_stop_request`, `test_config_rejected`, `test_drop_counts_unverified_gap_and_new_stream`, `test_no_board_shows_disconnected_within_3s`, `test_no_board_then_board_appears`, `test_normal_stream_and_stop`, `test_notice_and_reason`, `test_start_rejected`, `test_stop_ack_with_error_status`, `test_stop_board_closes_without_ack`, `test_stop_board_resets_connection`, `test_stop_ends_with_format_error`, `test_stop_ends_with_unexpected_ack`, `test_stop_unsent_keeps_reason`, `test_stop_without_ack_times_out` | 같음 |
| `w01-axis-from-sent-config` | `MainWindow.on_start` | 보낸 설정으로 바로 축을 바꿈((1) 고치기 전으로) | 1개: `test_rejected_config_keeps_axis_and_text` | 같음 |
| `w02-no-state-signal` | `MainWindow.on_start` | `on_state`를 넘기지 않음((2) 고치기 전으로) | 1개: `test_start_released_by_state_signal` | 같음 |
| `w03-axis-tick-error-at-paint` | `RfAxis.tickStrings` | 눈금 글자 계산에 중심 주파수 대신 None을 넘김(그릴 때 예외) | 3개: `test_paint_all_graphs`, `test_rejected_config_keeps_axis_and_text`, `test_rf_axis_labels` | 같음 |
| `w04-symbol-graphs-not-cleared` | `MainWindow.refresh` | 수신 중이 아닐 때 성상도와 눈을 비우지 않음 | 1개: `test_all_graphs_draw` | 같음 |

잡힘: 1회차 21/23, 2회차 23/23.

2회차에서 `m03`은 `test_vector_through_graph_set`의 EVM 검사에서 실패했다(EVM 118 %, 기준 1 % 이하. 심볼 시점이 1샘플 어긋남). `m10`은 `test_all_combinations`에서 워터폴의 (시작 열, 열 수)가 (0, 2)가 아니라 (0, 1)이어서 실패했다.

고장 낼 곳 23개는 설계가 정한 동작(심볼 계산, 눈 다이어그램, 워터폴, 배치, 켜진 것만 계산, 입력 검사)과 이번에 고친 (1)–(3)에서 골랐다. 모두 잡혔다고 해서 모든 코드가 시험으로 덮였다는 뜻은 아니다.

## 젯슨 호환 점검 (PC에서 한 것)

젯슨에서 실행하기 전에 PC에서 할 수 있는 점검만 했다. 실제로 도는지는 **젯슨에서 확인 전**이다.

| 점검 | 방법 (`pc-run-mod06`) | 결과 | 남은 것 |
| --- | --- | --- | --- |
| Python 3.6 문법 | `ast.parse(feature_version=(3, 6))`(Python 3.12.10)로 `iqviewer`와 `tests`의 11개 파일(`py36_check.py`, `py36-check.log`) | 모두 통과 | 3.12의 `feature_version`은 최선 노력이다. `:=`, 위치 전용 인수, `match`는 잡지만 f-string의 `=`, `return a, *b`, 괄호로 묶은 `with`는 잡지 못함을 PC에서 확인했다. 그래서 아래 문자열 검사를 더했다 |
| 3.7 이후 문법과 표준 라이브러리 | 문자열 검사 2가지(`py36_check.py`, `py36_extra.py`): f-string, `:=`, dataclass, `from __future__ import annotations`, `math.prod`, `capture_output`, `socket.create_server`, 내장형 첨자 주석, `namedtuple(defaults=)` 등 | f-string은 하나도 없다. 걸린 7곳은 모두 3.6에서 되는 것이다: 시험 도우미의 설명 문자열(docstring) 안의 `return_indices` 1곳(쓰지 않는 까닭을 적은 글), 글자 안의 `\|` 5곳, 집합 합 `set(…) \| {…}` 1곳 | 젯슨 Python 3.6.9에서 불러오고 시험을 돌리는 것(2차) |
| numpy 1.13.3 | 쓰는 numpy 이름 58개(`py36-check.log`)를 1.13의 API와 대조 | 1.14 이후에 생긴 것은 쓰지 않는다(`np.quantile`, 축 없는 `np.flip`, `intersect1d(return_indices=)`, `np.isin`, `default_rng` 등). 공통 심볼을 찾는 시험 도우미는 `return_indices` 대신 집합과 `searchsorted`로 만들었다 | numpy 1.13의 FFT(fftpack)로도 허용 오차 안인지는 젯슨 시험으로(2차) |
| pyqtgraph 0.10.0 API | `window.py`가 새로 쓰는 것을 0.10.0 소스(위 "pyqtgraph 0.10.0 소스")와 대조: `ImageItem(axisOrder="row-major")`, `setImage(levels=, autoLevels=False)`, `ColorMap.getLookupTable`, `ViewBox.invertY`, `setXLink`, `PlotDataItem(connect="finite")`, `PlotDataItem.clear`(`xData`가 None이 됨), `ScatterPlotItem.clear`, `TextItem.textItem` | 모두 0.10.0에 있다. `pg.colormap.get` 같은 0.11 이후 API는 쓰지 않는다 | 그리기는 젯슨(PyQt5 5.10.1)에서(2차) |
| 정적 검사 | pyflakes 4.1.0(보조 환경, `pyflakes.log`) | 2곳. 둘 다 전부터 있던 것으로 일부러 부르는 import다(`client.py`의 `SDRP_DIR`, `test_window.py`의 `pyqtgraph`. `noqa: F401` 표시가 있음) | |

## 보조 환경의 그리기 점검 (PC, 판이 젯슨과 다름)

| 점검 | 방법 | 결과 | 차이 설명 |
| --- | --- | --- | --- |
| 그리기까지 예외가 없는지 | `paint_check.py`(`pc-run-mod06`, `paint-check.log`, PNG 5개). `QT_QPA_PLATFORM=offscreen`에서 창을 1600 × 1000으로 요청해 띄우고(최소 높이 때문에 그림은 1600 × 1195) 가짜 클라이언트로 갱신한 뒤 `grab()`. 그리는 중의 예외는 `sys.excepthook`으로 모음. 차례: 6개 모두 켜고 심볼률 없음 → 가짜 보드의 IQ를 QPSK 벡터로 바꾸고 심볼률 250,000(sps 4) → 300,000(sps 3.33) → [정지] → 기본 그래프만 | 예외 0. 그림(사람이 봄): sps 4에서 성상도 점 무리 4개, 눈이 I·Q 모두 가운데에서 두 갈래로 모임, 워터폴 맨 위 줄의 띠가 스펙트럼의 띠와 같은 가로 위치(`all-graphs-qpsk-sps4.png`). [정지] 뒤 성상도와 눈은 비워지고 나머지 그래프는 마지막 그림이 남음(`stopped.png`). 기본 그래프의 측정값 칸 "성상도"는 "2,048점(받은 IQ)" | **그림에 글자가 하나도 없다**(칸 이름, 눈금, 안내 글). Windows의 offscreen 플랫폼에서 글자가 그려지지 않은 것으로 보이며 원인은 확인하지 않았다. 글자는 창 객체의 값으로만 확인했다(창 시험) |

## 구현하면서 계획과 달라진 것

| 항목 | 계획 | 실제 | 이유 |
| --- | --- | --- | --- |
| 시험 벡터의 심볼 수 | 설계 표에는 QPSK만 1024심볼 | QPSK 1024, 16QAM 1000, 64QAM 800, 8PSK 1024 | 파일 하나 32 KB 이하(설계)를 32,000바이트로 읽고 맞췄다. 16QAM sps 8의 1024심볼은 32,768바이트다 |
| 시험 벡터 폴더의 `.gitattributes` | 계획에 없음 | `*.iq16 binary` | 저장소 전체의 `* text=auto eol=lf`가 IQ 파일을 글로 다뤄 바이트를 바꾸는 것을 막기 위해 |
| `dsp.max_group` | `decimate_max`만 | 묶음 크기를 따로 계산하는 함수를 더함 | 워터폴의 가로축(칸 간격)을 `decimate_max`와 같은 묶음 크기로 계산하기 위해 |
| 워터폴을 비우는 때 | 수신 설정이 바뀌거나 새 스트림이 시작될 때 | 그에 더해 [시작]을 다시 눌렀을 때(새 클라이언트), FFT 크기를 바꿀 때, 워터폴을 다시 켤 때 비운다 | FFT 크기가 바뀌면 칸 간격(가로축의 뜻)이 바뀐다. 다시 켤 때 비우는 것은, 꺼져 있던 동안의 빈 시간이 세로축("최근 갱신 횟수")에 이어 보이지 않게 하기 위해서다. **설계에 없던 동작이라 승인 때 확인이 필요하다** |
| 눈 다이어그램 구간의 끝 | −1 ~ +1 심볼 | sps가 간격(`ceil(sps / 32)`)의 배수가 아니면 구간 끝이 ±1심볼보다 최대 간격 − 1샘플 짧다(예: sps 33, 간격 2이면 ±32샘플) | 심볼 시점(가운데) 점이 늘 들어가게 간격을 가운데에서부터 잡았다 |
| 측정값 칸의 줄 순서 | 더할 줄만 정함 | "피크" 다음에 "신호 정보", "성상도", "워터폴"을 넣었다. "받은 샘플률", "손실·오류", "그리기"는 3칸씩 뒤로 갔다(0부터 세어 7–9번) | 앞의 수신 결과 네 줄(상태, 수신 설정, 수신 전력, 피크)은 그대로 두고 그래프에 관한 줄을 그 뒤에 모았다. 조작 스크립트가 줄 번호로 읽으면 바꿔야 한다(아래 "남은 일") |
| 타이밍 오프셋이 sps 이상일 때 | 0–(sps − 1) | 입력 때는 sps를 알면 범위를 보고(모르면 0 이상의 정수만 봄), 계산 때는 `타이밍 mod sps`를 쓴다 | 심볼률 없이 넣은 값이나, 샘플률이 바뀌어 sps가 작아진 뒤에도 계산이 멈추지 않게 하기 위해 |
| (2)의 버튼 갱신 | Qt 대기열 연결 신호 | 그대로 하고, 수신 스레드가 끝나기 직전에 끝남 표시(`_finished`)를 세워 마지막 알림 때 `running()`이 이미 거짓이 되게 했다 | 알림을 받은 창이 버튼을 정할 때 스레드가 아직 살아 있어 [시작]이 잠긴 채 남는 것을 막기 위해 |
| 통계의 `detail` | `notice`와 `reason`으로 나눔 | 둘로 나누고, 화면과 요약이 쓰던 `detail`은 "`reason`, 없으면 `notice`"로 남겼다 | 측정값 칸, 상태 줄, 요약(`report.py`, 바꾸지 않음)이 그대로 쓰게 하기 위해 |
| 정합 필터 계수의 FFT | 계획에 없음 | 같은 (롤오프, sps, FFT 크기)이면 계수의 FFT를 다시 쓴다(최대 8개) | 갱신마다 같은 계수를 다시 계산하지 않기 위해(설계 3.2 "미리 잡은 배열을 다시 쓴다") |
| 시험의 EVM | "정규화한 뒤 기준점과의 EVM" | 받은 값은 `matched_symbols`의 배율로 평균 전력 1, 기준점 열도 같은 심볼들의 평균 전력이 1이 되게 나눈다 | 1000개 안팎이면 QAM 기준점의 표본 평균 전력이 1에서 1–2 % 벗어나 EVM에 섞이므로. MATLAB 기준 수신기(최소제곱 복소 이득)와 방법이 달라 16QAM 0.5905 % 대 0.5948 %처럼 조금 다르다 |
| 경쟁 시험의 폴링 간격 | 계획에 없음 | P11, P12, 정지 요청 중 형식 오류 시험에서만 `POLL_S`를 0.2초에서 3초로 늘렸다 | 위 (3) 표 아래 설명 |
| 더한 시험 | 계획 표에 없음 | 위 "계획 표에 없던 시험" | 설계 3.1 "상태와 제어" 표, 실행 옵션, 그리기까지의 예외를 시험으로 덮기 위해 |

## 시험으로 찾아 고친 것

| 찾은 곳 | 문제 | 고친 것 |
| --- | --- | --- |
| PC 단위 시험(작성 중) | `test_vector_through_graph_set`이 눈 다이어그램 구간을 99개로 기대했다. 첫 심볼 시점은 −1심볼이, 마지막은 +1심볼이 필터 출력 밖이라 98개가 맞다 | 시험의 기대값(98)과 주석 |
| 보조 환경의 창 시험(작성 중) | `test_new_graphs_toggle`가 워터폴을 다시 켠 뒤 3줄을 기대했다. 다시 켜면 비우게 만들었으므로 맞지 않다 | 다시 켠 직후의 갱신에서 1줄인지 본다 |
| 고장 낸 사본 `m03`(`pc-run-mod04`) | `Tick`이 심볼 계산 구간의 첫 번호를 맞추지 않게 고장 내도 131개가 모두 통과했다. `test_vector_through_graph_set`이 성상도와 눈만 켜서 스냅숏과 심볼 계산 구간이 같은 480개였고, 시험이 겨눈 경우(구간이 스냅숏보다 짧음)가 만들어지지 않았다 | 히스토그램을 함께 켜고 평균 횟수를 8로 해 스냅숏을 벡터 전체(4093개)로 만들고, 요청한 스냅숏 크기와 "구간 앞 샘플 수(3613) mod sps = 1"을 확인한다. 고친 뒤 `m03`은 이 시험에서 잡힌다 |
| 고장 낸 사본 `m10`(`pc-run-mod04`) | 워터폴을 한 줄 규칙에서 빼도 `test_all_combinations`가 통과했다(`test_positions`는 잡음). 기대를 모듈의 상수 `view.FULL_ROW`에서 가져왔기 때문이다 | 설계의 규칙(스펙트럼, 워터폴)을 시험에 직접 적었다 |

두 시험을 고친 판으로 PC 단위 시험(`pc-run-mod06`)과 고장 낸 사본 23개(`pc-run-mod07`)를 다시 했다. 표시기 코드(`iqviewer/`)는 고치지 않았다.

## 구현 질문 Q1에 따른 고침 (주 세션, PC)

1차가 끝난 뒤 "발견한 것" 1을 [`implementation-questions.md`](implementation-questions.md) Q1로 물었고, 사용자가 A(동작은 그대로, 글만 바꿈)를 골랐다(2026-12-04 22:11 무렵). 주 세션이 고치고 PC에서 시험했다. 입력은 합성이다.

| 파일 | 바꾼 것 | SHA-256 앞 12자리 (고치기 전 → 뒤) |
| --- | --- | --- |
| `iqviewer/view.py` | 상수 `SPS_DRAW_MAX = (2^17 − 1) // (RRC_SPAN + 2)` = 5957, 함수 `rate_too_low_text`. `Tick._compute_symbols`가 sps를 안 뒤 sps > 5957이면 상태 `rate_too_low`, 글 "심볼률이 너무 낮음: sps = N(5957 이하에서 그림)"을 돌려주고 정합 필터를 부르지 않는다. 끊김(`gap`)보다 먼저 본다. 스냅숏 크기(`symbol_samples`)는 바꾸지 않았다 | `9490f479404e` → `feaabe99d44e` |
| `tests/test_view.py` | `test_rate_too_low`: 상수가 5957이고 22 × 5957 + 1 ≤ 2^17 < 22 × 5958 + 1인지, 샘플률 595,800 S/s·심볼률 100(sps 5958)에서 성상도와 눈의 상태와 글, 정합 필터를 부르지 않는지, 595,700 S/s(sps 5957)에서 2^17개로 그리는지(`ok`) | `ed34b0ebc2aa` → `761416fcc615` |
| `README.md`(표시기) | 안내 글 목록, "알려진 제한"의 문장, 시험 개수(132개) | `1b4e59dfd3c4` → `62b5a63cf01d` |

창(`window.py`)은 바꾸지 않았다. 상태가 `ok`도 `gap`도 아니면 그림을 지우고 글을 보이므로 새 상태도 같은 길을 간다(코드로 확인, 창 시험은 이 경우를 따로 보지 않음).

| 시험 | 조건 | 예상 | 측정 | 판정 |
| --- | --- | --- | --- | --- |
| PC 단위 시험 | 위 "단위 시험" 표의 `pc-run-mod08` 행 | 121개 통과, 11개 건너뜀 | 121개 통과, 11개 건너뜀 | 통과 |
| 고장 낸 사본 `m24-no-rate-too-low` | `output/pc-run-mod08/m24-no-rate-too-low/`(위 "시험이 실패할 수 있는지"와 같은 방법). `_compute_symbols`의 sps > 5957 검사를 끔 | `test_rate_too_low`가 실패 | `test_rate_too_low` 1개 실패, 종료 코드 1(`test.log`, `exit.txt`) | 시험이 고장을 잡음 |

## 주 세션의 검토 (ICD 검토, 2026-12-04)

`icd-checker`의 결론: 표시기의 바이트와 순서는 ICD와 맞고, `client.py`의 이번 변경은 바이트와 순서를 바꾸지 않았다. `docs/interface.md`의 정지 절차 결과 표 13행 중 12행이 코드와 같았고, "수신 전에 [정지]" 행(D3)만 달랐다(위 "`docs/interface.md`에 넣을 문안" 아래 문단). 검토자가 PC(Python 3.12.10)에서 표시기 시험 132개를 돌려 121개 통과·11개 건너뜀이었고(이 기록의 `pc-run-mod08`과 같은 결과), 저장소에 파일을 남기지 않았다. 표시기 코드는 고치지 않았다.

## 발견한 것과 확인하지 못한 것

### 발견한 것

1. (구현 질문 Q1 A로 글을 고침. 아래 "구현 질문 Q1에 따른 고침") **sps가 5958 이상이면 성상도와 눈이 늘 "샘플 모으는 중"이다.** 심볼 계산 구간은 설계대로 `min((2048 + 20) × sps, 2^17)`개이고, 계산하려면 필터 길이 + 2심볼(`22 × sps + 1`)개가 있어야 한다. sps ≥ 5958(1 MS/s에서 심볼률 167 sym/s 이하)이면 2^17 = 131,072개로는 모자라 기다려도 그리지 않는다. 설계의 M2 조건(sps 1000)은 약 111심볼로 그린다. 문구를 바꿀지(예: "심볼률이 너무 낮음"), 상한을 바꿀지는 정하지 않았다(설계와 다른 동작이라 사용자가 정함).
2. **offscreen 그림에는 글자가 없다(Windows, 보조 환경).** 위 "보조 환경의 그리기 점검". 2차에서 젯슨 HDMI 화면의 캡처로 글자를 본다.
3. **고장 낸 사본이 시험의 약점 2개를 찾았다.** 위 "시험으로 찾아 고친 것"의 `m03`, `m10`.

### 확인하지 못한 것

- ~~젯슨에서의 단위 시험 132개(Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1, pyqtgraph 0.10.0). 특히 `test_window` 11개는 PC의 공식 시험에서 건너뛰었고, 판이 다른 보조 환경에서만 돌렸다. **젯슨에서 확인 전**이다.~~ 2차에서 132개 통과(`run-019`, 창 시험 11개 포함).
- Python 3.6과 numpy 1.13, pyqtgraph 0.10 호환: 문법 검사, 이름 대조, 소스 대조만 했다. **젯슨에서 확인 전**이다.
- (3)의 "[정지] 뒤 STOP을 보내기 전에 RST 같은 끊김"("정지 요청 중 연결이 끊김: …")은 시험이 없다. P12와 같은 처리(`_lost_link`)를 지나는 것을 코드로만 확인했다.
- (2)의 반응 시간(정지가 끝난 뒤 [시작]이 풀리기까지)은 재지 않았다. 창 시험은 풀리는지만 본다.
- 통합 시험(FR-02 (2), FR-32, FR-35, FR-36, FR-25, FR-38, (1)–(3))과 측정 M1–M3(NFR-01, CPU, NFR-06): 다음 차례(2차)에서 함.
- 실제 보드, 파일 재생 입력으로 한 시험은 없다.

## `docs/interface.md`에 넣을 문안 (제안)

설계 3.3이 정한 두 가지((3)의 정지 절차 결과 표, 시험 벡터 위치)와, 이번 고침으로 설명을 더할 "표시기의 검사" 표의 네 행이다. 통신 형식(바이트 배치)은 바뀌지 않는다. 영향받는 프로그램은 젯슨 표시기뿐이고 바뀌는 것은 상태 칸의 글자다. PC SG는 바뀌지 않는다. 팀 ICD와 달라지는 것은 없다.

| 바꿀 곳 | 제안한 문안 |
| --- | --- |
| "가상 보드의 신호" 표 아래 문단의 끝에 덧붙임 | "이 약속대로 만든 시험 벡터(QPSK, 16QAM, 64QAM, 8PSK의 IQ와 심볼 번호, RRC 계수)가 `sw/shared/test-vectors/sg-signals/`에 있다. 만든 방법, 형식, 해시는 그 폴더의 `README.md`에 있다. 표시기의 단위 시험이 이 벡터로 심볼 계산을 확인한다." |
| "표시기의 검사" 표의 "정지 절차([정지]로 STOP을 보낸 뒤)" 행의 처리 끝에 덧붙임 | "끝난 상태, 이유, 세는 수는 아래 '표시기의 정지 절차 결과' 표" |
| 같은 표의 "STOP을 보내기 전에 온 ACK(STOP)" 행의 처리 끝에 덧붙임 | "[정지]를 누른 뒤 STOP을 보내기 전이었으면 이유는 '정지 요청 중 보드가 전송을 끝냄'" |
| 같은 표의 "ACK(CONFIG), ACK(START)의 `status`가 0이 아님" 행의 처리 끝에 덧붙임 | "가로축과 측정값 칸의 '수신 설정'은 마지막으로 받아들인 설정(없으면 시작할 때의 기본)을 그대로 보이고, 상태 칸에 거부된 설정을 붙임" |
| 같은 표의 "화면 계산에 쓰는 샘플" 행에서 "`viewer-mod`는 이 번호로 심볼 시점(`n mod sps = 0`)을 찾음"을 바꿈 | "`viewer-mod`는 이 번호로 심볼 시점(`(n − 타이밍 오프셋) mod sps = 0`, 오프셋 기본 0)을 찾고, 이어짐이 거짓이면 그 갱신의 심볼 계산을 건너뜀" |
| "표시기의 검사" 다음에 새 절 "표시기의 정지 절차 결과" | 아래 표와 그 아래 "문장"의 글 |

| 끝난 경우 | 끝난 상태 | 이유(상태 칸) | 늘어나는 수: 연결 오류, 미확인 구간, 형식 오류 | 다시 접속 |
| --- | --- | --- | --- | --- |
| STOP을 보내고 ACK(STOP), status 0 | 정지 | ACK(STOP) 받음 | 0, 0, 0 | 안 함 |
| STOP을 보내고 ACK(STOP), status ≠ 0 | 정지 | ACK(STOP) 받음, status 오류 이름 (값) | 0, 0, 0 | 안 함 |
| STOP 뒤 3초 안에 ACK(STOP)이 오지 않음 | 정지(ACK 없음) | 3초 안에 ACK(STOP)이 오지 않아 연결을 닫음 | 0, 0, 0 | 안 함 |
| STOP 뒤 보드가 ACK 없이 연결을 닫음 | 정지(ACK 없음) | ACK(STOP) 없이 보드가 연결을 닫음 | 0, 0, 0 | 안 함 |
| STOP 뒤 RST 같은 끊김 | 정지(ACK 없음) | ACK(STOP)을 받기 전에 연결이 끊김: 오류 | 0, 0, 0 | 안 함 |
| STOP 뒤 형식 오류(예상하지 않은 ACK 포함) | 정지(ACK 없음) | STOP 뒤 형식 오류: 내용 | 0, 0, 1 | 안 함 |
| [정지] 뒤 STOP을 보내지 못함 | 정지 | 정지 요청 중 STOP을 보내지 못함: 오류 | 1, 1, 0 | 안 함 |
| [정지] 뒤 STOP을 보내기 전에 보드가 연결을 닫음 | 정지 | 정지 요청 중 보드가 연결을 닫음 | 1, 1, 0 | 안 함 |
| [정지] 뒤 STOP을 보내기 전에 RST 같은 끊김 | 정지 | 정지 요청 중 연결이 끊김: 오류 | 1, 1, 0 | 안 함 |
| [정지] 뒤 STOP을 보내기 전에 ACK(STOP), status 0 | 정지 | 정지 요청 중 보드가 전송을 끝냄 | 0, 0, 0 | 안 함 |
| [정지] 뒤 STOP을 보내기 전에 형식 오류(status ≠ 0인 ACK(STOP) 포함) | 정지 | 정지 요청 중 형식 오류: 내용 | 0, 1, 1 | 안 함 |
| 수신 전(접속 중, 설정 중, 다시 접속 대기)에 [정지] | 정지 | 없음(STOP을 보낼 스트림이 없음) | 0, 0, 0(그 전의 실패는 그때 셈) | 안 함 |
| [정지]를 누르지 않았는데 ACK(STOP), status 0 | 정지 | 보드가 전송을 끝냄 | 0, 0, 0 | 안 함 |

문장: "'정지 요청 중 …'은 [정지]를 누른 뒤 STOP을 보내기 전에 수신이 끝난 경우다. 연결이 끊기거나 형식 오류로 끝났으면 연결 오류, 미확인 구간, 형식 오류는 '수신 중 연결이 끊김'과 같이 세고, 끝난 상태만 '정지'로 하며 다시 접속하지 않는다. 그 사이 상태 칸에 잠시 '연결 끊김'이 보일 수 있다."

위 표의 "[정지] 뒤 STOP을 보내기 전에 RST 같은 끊김" 행은 시험이 없다(위 "확인하지 못한 것"). 나머지 행은 단위 시험(`test_client.py`, 시험용 모의 보드)으로 확인했다. (주 세션, 2026-12-04 ICD 검토 뒤) 이 문장은 맞지 않았다: "수신 전(접속 중, 설정 중, 다시 접속 대기)에 [정지]" 행은 "다시 접속 대기"만 시험했고(`test_stop_while_disconnected`), 접속 중·설정 중에는 표와 다르게 동작한다. 보드가 0.2초 안에 응답하면 설정을 마치고 STOP을 보내 "ACK(STOP) 받음"으로 끝나고, 설정이 거부되면 "설정 거부"다. 그래서 `docs/interface.md`에는 그 행을 다섯 행으로 나눠 실제 동작을 적었다(코드는 바꾸지 않음). RST 행과 설정 중 [정지]의 두 경우는 ICD 검토자가 PC 탐침으로 확인했다(`output/pc-run-icd01`). 가상 보드는 이런 응답을 보내지 않으므로 통합 시험으로는 지나가지 않는다.

## 남은 일

- 주 세션: 위 문안으로 `docs/interface.md`를 고침(2026-12-04 22:14에 반영. 정지 절차 결과 표 아래에 시험하지 않은 행을 밝힌 문장을 더함), ICD 검토(`icd-checker`), 기록 검토(`result-reviewer`), 커밋.
- 사용자에게 확인받을 것:
  - 워터폴을 다시 켤 때 비우는 동작(위 "계획과 달라진 것"). 설계에 없던 것이다.
  - ~~sps ≥ 5958에서 "샘플 모으는 중"이 끝나지 않는 것(위 "발견한 것" 1). 문구나 상한을 바꿀지.~~ 구현 질문 Q1 A로 정하고 고침(2026-12-04).
- 다음 차례(2차)에서 함:
  - ~~젯슨 단위 시험 132개. 옮길 것: `sw/jetson/iq-viewer`, `sw/shared/sdrp`, `sw/shared/test-vectors/sg-signals/`(새로)를 같은 상대 위치에. 명령은 표시기 `README.md`의 "시험"(`QT_QPA_PLATFORM=offscreen`, pyqtgraph 폴더를 `PYTHONPATH`에).~~ 끝(`run-019`, 132개 통과).
  - 통합 시험 FR-02 (2), FR-32(CW), FR-35, FR-36, FR-25, FR-38, (1)–(3)과 측정 M1–M3(설계 3.3). 정지 직후 [시작] 10번은 `sg-app`이 가상 보드의 접속 문제를 고친 판으로 한다.
  - 조작 스크립트를 `viewer-core`의 것에서 가져다 쓰면 측정값 칸의 줄 번호가 바뀐 것에 주의한다: 0 상태, 1 수신 설정, 2 수신 전력, 3 피크, 4 신호 정보, 5 성상도, 6 워터폴, 7 받은 샘플률, 8 손실·오류, 9 그리기(`viewer-core`에서 받은 샘플률은 4번이었다).
