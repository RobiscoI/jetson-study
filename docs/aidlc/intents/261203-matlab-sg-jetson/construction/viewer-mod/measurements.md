# 시험과 측정 기록: viewer-mod

- 기록일: 2026-12-04(2차의 이어서 한 것과 3차는 12-05)
- 상태: **1차(PC 안의 구현과 단위 시험)와 2차(젯슨 단위 시험 `run-019`, 통합 시험 `run-022`, 측정 `run-023`)를 했다. 통합 시험 9개 항목은 모두 통과했다. 측정은 23:44 무렵 PC–젯슨 USB가 빠져 중단되어 일부만 끝났고, 끝난 것 중 M1(NFR-01)은 불합격이다**(아래 "2차"). 12-05 00:13에 재부팅된 젯슨에서 `run-023`을 가져와 M2의 `/proc` CPU, 조건마다의 온도·스왑을 채웠다(M3 스왑은 끝난 조건 10개의 범위에서 통과). 이어서 갱신률이 낮은 원인을 재고(`run-024`–`run-027`) 분석했다(아래 "갱신률이 낮은 원인 찾기", 12-05 01:20). 무엇을 고칠지는 Q1로 사용자에게 묻는다. 측정 사이에 툴박스 설치(다른 세션, 사용자 요청, 00:47 무렵–01:09)가 있어 그동안 일시 정지했고, 설치 뒤 중단된 조건을 다시 쟀다(`run-029`, Q2 (가), 아래 "중단된 조건 다시 재기"). 3.4 승인 요청 전이다. 1차 뒤 구현 질문 Q1(A)에 따른 고침과 젯슨 단위 시험은 주 세션이 했다. **3차(12-05): 구현 질문 Q2 A(그리는 방법만 고침)로 고친 판(`bee4d5e`)에서 젯슨 단위 시험 141개 통과, M1 통과(측정값 묶음이 보이게 스크롤한 상태로 다시 재어 중앙값 13.53회/s, `run-048`. 묶음이 화면 밖이던 `run-038`의 14.13회/s는 참고), 통합 시험 9개 항목 모두 통과(`run-039`).** M2에서 6개 모두(9.37회/s)와 sps 1000 목표 조합(7.37회/s)은 10 아래다(기록만). 아래 "3차". **3.4 승인(2026-12-05 12:23 무렵, `sg-app`과 함께).** 승인 때 확인할 것은 기록대로 승인되었고, 고칠지를 묻는 것(가로축 끝 눈금 잘림, 측정값 묶음의 배치, M2의 10회 아래 두 조건)은 고치지 않은 지금 상태로 두고 정하지 않은 채 남긴다.
- 설계: [`design.md`](design.md) (3.1–3.3 승인 2026-12-04)
- 이 기록은 병렬로 진행한 작업(`viewer-mod` 보조 작업자)이 썼다. 1차 때 같은 시각에 `sg-app` 작업이 MATLAB과 127.0.0.1의 5100–5199 포트를 썼다. 1차의 시험은 OS가 고른 포트(포트 0)만 썼고 5000과 5100–5199는 쓰지 않았다. 2차는 PC의 192.168.55.100:5000(가상 보드)과, SG 타이머 확인에 127.0.0.1:5199를 썼다. 3차 절은 주 세션이 보조 작업의 결과 파일을 읽어 썼다(보조 작업은 기록 전에 끊김).
- `docs/interface.md`는 고치지 않았다. 넣을 문안은 아래 "`docs/interface.md`에 넣을 문안(제안)"에 있다.
- 1차의 결과는 모두 **PC**에서 얻었다. 젯슨 단위 시험(`run-019`)은 **젯슨**에서, 2차의 통합 시험과 측정은 **젯슨**(표시기)과 **PC**(SG, MATLAB)에서 했다. 입력은 모두 **합성**이다. 3차는 **PC**(단위 시험, 고장 낸 사본 4개, SG)와 **젯슨**(단위 시험, 고장 낸 사본 7개, 화면 점검, 측정과 통합 시험의 표시기)에서 했다.

## 구현 진행

| 항목 | 상태 |
| --- | --- |
| `dsp.py`: `rrc_taps`, `matched_symbols`, `eye_traces`, `decimate_max`(묶음 크기 `max_group`) | 끝. PC 단위 시험 통과. 젯슨(Python 3.6.9, numpy 1.13.3) 단위 시험 통과(`run-019`), 2차 통합 시험에서 씀 |
| `view.py`: 그래프 3개(워터폴, 성상도, 눈 다이어그램) 등록, `Waterfall`, `SignalInfo`, 배치 규칙, 결과 다시 쓰기(`Tick`), 보드가 받아들인 설정(`ShownConfig`, (1)), 측정값 글자, 기본 그래프, 입력 해석 | 끝. PC 단위 시험 통과. 젯슨 단위 시험 통과(`run-019`), 2차 통합 시험에서 씀 |
| `window.py`: 신호 정보 칸, 워터폴 색 범위 칸, 그래프 3개 그리기, Qt 신호로 버튼 갱신((2)), 거부 때 축과 글자를 받아들인 설정으로 둠((1)) | 구현 끝. **PC의 공식 단위 시험에서는 건너뜀**(PyQt5 없음). 판이 다른 보조 환경에서만 창 시험 11개가 통과했다. 젯슨(PyQt5 5.10.1, pyqtgraph 0.10.0)에서 창 시험 11개 포함 통과(`run-019`), 2차 통합 시험에서 씀 |
| `client.py`: `notice`와 `reason` 나누기, 정지 요청 직후의 끝 이유((3)), `on_state` | 끝. PC 단위 시험 통과. 젯슨 단위 시험 통과(`run-019`), 2차 통합 시험에서 씀 |
| `__main__.py`: `--symbol-rate`, `--rolloff`, `--timing`, `--wf-min`, `--wf-max`, `--graphs` 기본값 | 끝 |
| 단위 시험: `test_client` 51개(7개 더함), `test_dsp` 34개(14개 더함), `test_view` 35개(21개 더함), `test_window` 11개(7개 더함) | 끝. (3차) `test_view` 39개, `test_window` 17개, 모두 141개: PC 124개 통과·17개 건너뜀(`pc-run-mod15`), 젯슨 141개 통과(`run-036`, `run-037`). 아래는 1차. PC에서 120개 통과, 11개 건너뜀(`pc-run-mod06`). 구현 질문 Q1 뒤 `test_view` 36개, PC에서 121개 통과, 11개 건너뜀(`pc-run-mod08`, 아래 "구현 질문 Q1에 따른 고침") |
| 시험이 실패할 수 있는지(일부러 고장 낸 사본 23개) | 끝. 1회차(`pc-run-mod04`)에서 시험의 약점 2개를 찾아 고쳤고, 고친 시험으로 다시 했다(`pc-run-mod07`) |
| `README.md`(표시기) | 끝 |
| 시험 벡터: `sw/host/matlab-sg/tests/make_viewer_vectors.m`, `sw/shared/test-vectors/sg-signals/` | 끝(PC, MATLAB). 다시 만들면 9개 파일이 바이트까지 같다 |
| `docs/interface.md` | 고치지 않음(주 세션이 고침). 문안은 아래 |
| 젯슨 단위 시험 | 끝. 132개 통과(`run-019`). (3차) 141개 통과(`run-036`, `run-037`) |
| 통합 시험 (PC ↔ 젯슨) | 끝(`run-022`). FR-02 (2), FR-32(디지털 변조, CW), FR-35, FR-36, FR-25, FR-38, (1)–(3) 모두 통과. 아래 "2차". (3차) 고친 판에서 다시 해 모두 통과(`run-039`) |
| 측정 M1–M3 | 끝(3차: M1 통과(`run-048`, 측정값 묶음이 보이는 상태, 13.53회/s. 묶음이 화면 밖이던 `run-038`의 14.13회/s는 참고), M3 통과(`run-038`)). 아래는 2차. 2차는 **일부만 끝남**(`run-023`, 23:44:11 무렵 USB 분리로 중단). M1 불합격(중앙값 5.67회/s), M2 조건 10개 중 9개 기록(1개 중단), M3 최대 RSS 통과, M3 스왑은 끝난 조건 10개의 범위에서 통과(측정 전체 끝의 기록은 없음). 젯슨 쪽 파일은 재부팅 뒤 12-05 00:13에 가져옴. 아래 "2차". (3차) 고친 판에서 다시 잼(`run-038`, 조건 11개 모두 끝남): M1 중앙값 14.13회/s(측정값 묶음이 화면 밖이라 참고), M3 통과. M1은 묶음이 보이는 상태로 다시 재어 **통과**(`run-048`, 13.53회/s). 아래 "3차" |
| 구현 질문 Q2 A에 따른 고침(3차) | 끝(커밋 `bee4d5e`). 성상도 점을 경로 하나로, 히스토그램 한 번 그리기, 제목 1초에 한 번, 창 높이(결함 8), 상태 칸 셋째 줄, 2 MS/s 이상 RF 눈금. 단위 시험 PC 124개 통과·17개 건너뜀(`pc-run-mod15`), 젯슨 141개 통과. 고장 낸 사본 11개 모두 잡힘. 아래 "3차" |

## 시험 대상과 환경

| 항목 | 값 |
| --- | --- |
| 소스 | 커밋 `f7a7eb5` 위의 **커밋하지 않은 변경**. 파일마다의 해시는 아래 표에 있다. 최종 판의 공식 단위 시험(`pc-run-mod06`, 19:31:43–19:32:15)과 고장 낸 사본 2회차(`pc-run-mod07`)를 이 판으로 했다. 시험 벡터 만들기(`pc-run-mod01`, `pc-run-mod02`)는 표시기 코드와 관계없다. `pc-run-mod03`–`pc-run-mod05`는 `test_view.py`의 시험 2개를 고치기 전 판(`d5d1f4bf4006`)으로 했고, 나머지 파일은 최종 판과 같다(아래 "시험으로 찾아 고친 것") |
| PC | Windows 11 Pro (10.0.26200), Python 3.12.10, numpy 2.5.2. PyQt5와 pyqtgraph는 없다. 시험 벡터는 MATLAB 26.2.0.3433840 (R2026b) Update 1로 만들었다 |
| 보조 환경 (PC, 젯슨과 판이 다름) | 저장소 밖에 만든 Python 가상 환경: Python 3.12.10, PyQt5 5.15.11 (Qt 5.15.2), pyqtgraph 0.14.0, numpy 2.5.5, pyflakes 4.1.0. 창 시험, 그리기 점검, 정적 검사, 창 코드의 고장 낸 사본에만 썼다. 젯슨 판(PyQt5 5.10.1, Qt 5.9.5, pyqtgraph 0.10.0, numpy 1.13.3)의 결과로 쓰지 않는다 |
| pyqtgraph 0.10.0 소스 | Ubuntu 18.04 패키지 `python3-pyqtgraph_0.10.0-1_all.deb`(453,398바이트, SHA-256 앞 12자리 `e1552298cc4a`)를 PC에 풀어 소스를 읽었다(실행하지 않음). 젯슨에 풀어 둔 패키지와 이름이 같고, 크기가 `stream-skeleton/implementation-questions.md`에 적힌 패키지 목록의 크기와 같다. 젯슨의 파일과 바이트로 비교하지는 않았다 |
| 젯슨 | 1차에서는 쓰지 않았다. 2차는 아래 "2차" 절 |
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

## 2차: 통합 시험과 측정 M1–M3 (PC ↔ 젯슨)

이 절은 2차 보조 작업자가 2026-12-04 23:20부터 12-05 00:05 무렵까지 시험하고 썼다. 시각은 PC 시계(+09:00)다. 젯슨 시계와의 차이는 아래 "시계"에 있다(수 ms라 젯슨에서 남긴 시각도 그대로 적었다). 실행 위치는 **젯슨**(표시기)과 **PC**(SG, MATLAB)이고, 입력은 모두 **합성**(가상 보드 `SgApp`의 신호)이다.

**측정(`run-023`)은 23:44:11 무렵 PC–젯슨 USB 연결이 빠져 중단됐다**(사용자가 실수로 뺐다고 주 세션이 알림). 끊기기 전에 끝난 조건 10개의 결과는 표시기가 끝날 때 낸 요약(PC의 진행 기록에 남음)으로 적었다. 그때 돌던 조건 1개는 결과로 쓰지 않는다. 젯슨에만 있던 파일(조건마다의 `/proc` CPU, 온도, `free -m`, 그림)은 젯슨이 재부팅된 뒤(00:01 무렵) 12-05 00:13에 가져와 아래 표에 채웠다(아래 "측정 중단").

### 대상, 환경, 방법

| 항목 | 값 |
| --- | --- |
| 소스 | 커밋 `c1a5de0`. 시험 전(23:20)에 젯슨의 `sw/jetson/iq-viewer`(13개), `sw/shared/sdrp`(6개), `sw/shared/test-vectors`(11개)를 `git archive c1a5de0`으로 푼 파일과 SHA-256으로 비교했다. `sdrp`의 `board_sim.py`, `pc_client.py`, `sdrp.py`가 CRLF 줄바꿈이라 달랐다(CR을 빼면 같음). `sdrp` 폴더를 지우고 커밋의 파일(LF)로 다시 옮긴 뒤 세 폴더가 모두 같았다. 회차마다 실행 직전에 젯슨에서 만든 해시 목록(`source.sha256`, 30개)이 `run-020`–`run-023`에서 `c1a5de0`과 같다(`run-023`의 목록은 12-05 00:13에 가져와 비교). PC의 SG(`sw/host/matlab-sg`)는 작업 폴더의 파일을 썼고, 그때 `git status`의 변경은 `docs/environment.md`(다른 세션의 것)뿐이었다(`pc-run-mod10/source-*.txt`). 그 변경은 뒤에 `762ed2f`(`AGENTS.md`, `docs/environment.md`만 바꿈)로 커밋됐다 |
| 젯슨 | Jetson Nano 2GB, L4T R32.7.1, Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1 (Qt 5.9.5), pyqtgraph 0.10.0(사용자 폴더에 푼 것). 표시기 창은 HDMI 화면(`:0`). 전원 모드 MAXN(회차마다 `nvpmodel -q`) |
| PC | Windows 11 Pro (10.0.26200), MATLAB 26.2.0.3433840 (R2026b) Update 1, 진행·분석 스크립트 Python 3.12.10, OpenSSH 10.3p1 |
| 연결 | USB 네트워크. 가상 보드(`SgApp`)는 PC의 192.168.55.100:5000. 젯슨의 계정과 주소는 기록과 결과 파일에 적지 않았다(`<대상>`으로 바꿈) |
| 입력 | **합성**: 가상 보드(`SgApp`)의 신호. 시험해 보기(`run-020`)만 젯슨 안 모의 보드(`board_sim.py`, 127.0.0.1:5001)의 톤 |
| 통합 시험의 조작 | 젯슨의 조작 스크립트(`scenario.py`, 명령을 기다리는 방식)가 표시기 창을 띄우고, PC의 진행 스크립트(`driver.py`)가 ssh로 보낸 명령대로 버튼과 체크 상자의 `click()`을 부른다(사람이 누를 때와 같은 처리 함수). 신호 정보 칸은 글을 넣고 `editingFinished`를 보내 Enter와 같은 처리 함수를 부른다. 측정값 칸은 줄 이름(`view.measurement_lines`)으로 읽는다. SG는 `sg_control.m`이 `SgApp`을 띄우고 명령 파일의 값을 `app.Settings`에 넣는다(화면의 칸이 바꾸는 것과 같은 설정 객체) |
| 통합 시험의 계측 | 표시기 코드는 바꾸지 않았다. 조작 스크립트가 (1) `client_factory`로 수신 스레드의 상태 알림 시각, (2) `state_changed`에 대기열 연결로 이은 슬롯 하나로 창의 슬롯이 끝난 시각과 [시작] 풀림, (3) 그래프 계산 함수를 감싸 부른 횟수, (4) `refresh`의 시작·끝 시각, (5) `sys.excepthook`으로 슬롯 안 예외를 남긴다. 조건은 같은 Qt 이벤트 루프에서 5 ms마다 본다. 그림은 보조 작업자가 보고 판정했다 |
| 측정의 방법 | 조작 스크립트 없이 `measure.sh`가 조건마다 `python3 -m iqviewer --start --duration <초> --screenshot window.png <옵션>`을 띄운다. 갱신률은 표시기가 끝날 때 내는 요약(SUMMARY)의 값이다: 수신 중이던 1초 구간마다 그린 횟수, 첫 구간(접속과 첫 그리기) 제외, 백분위수는 가장 가까운 순위 방식(`view.FpsMeter.summary`). 같은 동안 `procmon.py`가 표시기의 `/proc/<pid>/stat`(CPU 시간)과 `status`(VmRSS, VmHWM)를, `tegrastats`가 1초마다 기록하고, 조건 앞뒤로 `free -m`, `/proc/vmstat`의 스왑 입출력, 온도를 남긴다(`output/run-023/<조건>/`). 조건 사이는 2초 |
| 시계 | 한 ssh 세션에서 12번 주고받아 왕복이 가장 짧은 것으로 쟀다(젯슨 − PC). `run-022` 앞 +0.0014 s(왕복 1.1 ms), 뒤 +0.0058 s(11.8 ms), 평균 +0.0036 s로 보정. `run-023` 앞 +0.0049 s(9.8 ms), 뒤는 USB 분리로 못 잼. 재부팅 뒤 00:13:11에 젯슨 `date`와 PC 시계가 같은 초였고 `timedatectl`은 "System clock synchronized: yes" |
| 스크립트(저장소 밖) | `output/pc-run-mod10/`의 `driver.py`(`fe3e2631f3e1`), `sg_control.m`(`9652d9a72e8e`), `analyze.py`(`5f9f724fdc2e`, 분석만), `jetson/`의 8개(`scenario.py` `03a8eb6301e1`, `measure.sh` `aac6aa01c5b5`, `procmon.py` `42d98e203759`, `env.sh` `7b54037c6c61`, `header.sh` `ac5d85a948dd`, `snap.sh` `899251188c64`, `serve.sh` `9570c2d9d882`, `dry.sh` `5425e6a3798e`). 젯슨 결과 폴더마다 이 8개의 사본이 있고 `run-020`–`run-022`의 것은 해시가 같다. `run-020`, `run-021`은 `driver.py`, `sg_control.m`을 고치기 전 판으로 했다(아래 "회차") |
| 결과 폴더 | `output/`(커밋하지 않음). 젯슨: `run-020`, `run-021`, `run-022`, `run-023`(모두 가져옴. `run-023`은 12-05 00:13, 계정 이름을 지운 파일은 `system.txt` 1개). `run-023`의 정리는 `pc-run-mod11/analyze_run023.py`(`pc-run-mod10/analyze.py`의 `measure`를 고친 것. 원본은 `m*`에 `measure-before.txt`도 걸려 멈춤)와 그 결과 `pc-run-mod11/analysis-run023.txt`. PC: `pc-run-mod10`(진행 기록 `driver-<단계>.log`, 자료 `data-<단계>.jsonl`, SG 기록 `sg-log-<단계>.tsv`·`matlab-<단계>.log`·`sg-commands-<단계>.txt`, 콘솔 `console-<단계>.txt`, 분석 `analysis-integ.txt`, SG 타이머 확인 `tick-test/`, 첫 통합 시도 `attempt-1-integ/`). 그림(PNG)은 결과 폴더에만 둔다 |

### 회차

| 회차 | 시각(PC) | 내용 | 결과 |
| --- | --- | --- | --- |
| `run-020` | 23:28:21–23:29:05 | 시험해 보기. 젯슨 안 모의 보드로 조작 스크립트의 명령을 한 번씩 | 판정에 쓰지 않음. 표시기 최대 RSS 134.9 MB |
| `run-021`(`pc-run-mod10/attempt-1-integ/`) | 23:29:59–23:30:19 | 통합 시험 첫 시도 | 진행 스크립트의 결함(`record()`의 인수 이름 `kind`가 기록 내용의 키와 겹쳐 `TypeError`)으로 첫 시험 전에 멈춤. 결과 없음(`run-021/README-attempt.txt`). 고친 뒤 다시 함 |
| `run-022` | 23:33:45–23:36:05(젯슨 조작 23:33:59–23:36:00) | 통합 시험 | 아래 "통합 시험" |
| `run-023` | 23:37:16–23:44:11 | 측정 M1–M3 | 조건 11개 중 10개 끝남. 11번째가 도는 중 USB 분리로 중단. 끝의 상태 기록과 시계 확인은 못 함. 젯슨 쪽 파일은 재부팅 뒤 12-05 00:13에 가져옴(아래 "측정 중단") |
| `run-024`–`run-027` | 12-05 00:27–00:52 | 갱신률이 낮은 원인 찾기 | 아래 "갱신률이 낮은 원인 찾기" |
| `run-028` | 12-05 01:23:42–01:25:03 | 중단된 조건(`m2-constellation-sps1000`)만 다시(Q2 (가), 툴박스 설치 뒤) | 끝. 측정 구간에 다른 세션의 MATLAB이 PC에 떠 있었을 수 있어 참고로만 둠(아래 "중단된 조건 다시 재기") |
| `run-029` | 12-05 01:25:46–01:27:02 | 같은 조건을 다시(다른 MATLAB이 없는 것을 확인한 뒤) | 결과로 씀. 측정 끝의 상태 기록과 시계 확인 포함 |

### 통합 시험 (`run-022`, 젯슨 표시기 + PC SG, 합성)

공통 조건: 표시기는 192.168.55.100:5000에 접속, 수신 915 MHz, 1 MS/s, 대역폭 1 MHz, RX1, 블록 4096, FFT 4096 × 평균 8, 갱신 간격 50 ms. 한 표시기 세션에서 아래 표의 차례로 했다. 그림은 `output/run-022/integ/`에 창 전체(`<이름>.png`)와 그 그래프만 잘라 낸 것(`<이름>-<그래프>.png`)이 있다.

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| FR-02 (2), FR-32 (디지털 변조) | SG 디지털 변조, RF 915 MHz, −10 dBFS, 100 ksym/s, 롤오프 0.35, 잡음 끔. 표시기 기본 그래프(스펙트럼, 성상도, 히스토그램), 심볼률 100,000, 롤오프 0.35, 타이밍 0(sps 10). 변조 방식마다 SG를 바꾸고 2초 뒤 갱신 3번의 심볼 값(갱신마다 2048개)과 그림 | 그림에서 점 무리가 2, 4, 8, 16, 64개로 구분됨. EVM은 기록 | 그림(`fr02-<변조>-constellation.png`)에서 점 무리가 BPSK 2, QPSK 4, 8PSK 8, 16QAM 16, 64QAM 64개로 떨어져 보였다. 심볼 값을 가장 가까운 기준점으로 나누면 모든 기준점에 점이 있었고(64QAM은 기준점마다 14–52개), 가장 큰 오차는 가장 가까운 두 기준점 사이 거리의 절반에 대해 0.7 %(BPSK)–12.4 %(64QAM)였다. EVM(3번): BPSK 0.285, 0.299, 0.291 %, QPSK 0.292, 0.290, 0.296 %, 8PSK 0.284, 0.305, 0.297 %, 16QAM 0.289, 0.289, 0.296 %, 64QAM 0.292, 0.288, 0.291 %. 측정값 칸 성상도 "2,048점(심볼)", 손실 0 | 통과 | EVM은 판정 기준이 아니다(설계 3.3 "기록"). 설계 3.2 "수치 정밀도"의 목표(1 % 이하) 안이다. EVM은 받은 값과 기준점 열을 각각 평균 전력 1로 맞춘 값(단위 시험과 같은 방법)이고, 최소제곱 복소 이득으로 맞춘 값도 소수 셋째 자리까지 같았다(이득 0.995–1.008, 회전 0.000°). 기준점은 보낸 심볼이 아니라 가장 가까운 기준점이다(가정 5) |
| FR-32 (CW) | 심볼률 칸을 비움. SG CW 915.1 MHz(+100 kHz), −10 dBFS. 그래프 스펙트럼, 성상도, 히스토그램. 갱신 3번의 받은 IQ(2048점) | 점이 원 위: 반지름의 표준편차 / 평균 1 % 이하 | 3번 모두 반지름 평균 0.31624(−10 dBFS의 기대 0.31623, +0.003 %), 표준편차 / 평균 0.0007 %. 그림(`fr32-cw-constellation.png`)에서 점이 원 위의 10곳에 모임 | 통과 | 10곳인 것은 1 MS/s에서 +100 kHz면 10샘플마다 같은 위상으로 돌아오기 때문이다(fs / Δf = 10) |
| FR-35 (NFR-02와 함께 기록) | 그래프 스펙트럼, 워터폴, 성상도, 히스토그램. SG CW −10 dBFS를 915.1 → 915.2 MHz로 바꾸고, 이어서 915.1 ↔ 915.2 MHz를 10번 더 번갈아 바꿈(약 2.4초 간격). 조작 스크립트가 워터폴 맨 위 줄의 최댓값 칸을 5 ms마다 봄. 시간은 SG가 값을 넣기 직전(PC)부터 젯슨에서 칸이 바뀐 것을 본 때까지(시계 차이 보정) | 선이 +100 kHz 옮겨 가는 것이 보임. 바꾼 뒤 1초 안에 맨 위 줄의 최댓값 칸이 옮겨 감 | 그림 `fr35-before-waterfall.png`의 915.1 MHz 선이 `fr35-moved-waterfall.png`에서 915.2 MHz로 옮겨 감. 최댓값 칸 614(칸 가운데 99,975.6 Hz) → 716(199,585.0 Hz). 첫 번째 바꿈은 0.281초. 준비 실행(첫 번째)을 뺀 10번: 중앙값 0.292 s, 95번째 백분위수 0.314 s(최소 0.276 s). 그 줄을 넣은 갱신이 끝난 때로 재면 0.189–0.220 s | 통과 | NFR-02는 판정하지 않았다(기록만). 칸 번호와 옮겨 간 양(99,609.4 Hz, 한 칸 976.6 Hz 안)은 단위 시험과 같다. 판정은 첫 번째 바꿈으로 했다(가정 4) |
| FR-36 | 그래프 스펙트럼, 성상도, 눈, 히스토그램. SG QPSK(위 설정), 표시기 심볼률 100,000, 롤오프 0.35. 그 뒤 심볼률 칸을 비움 | 눈이 열린 모양(가운데에서 두 갈래로 모임)이 보임. 심볼률을 지우면 "심볼률 입력 필요"가 보임 | 그림 `fr36-eye-eye.png`에서 I·Q 모두 심볼 시점에서 두 갈래로 모임. 값: 구간 200개(구간마다 21점), 심볼 시점의 \|I\| 평균 0.7071(1/√2), 표준편차 / 평균 0.28 %(Q 0.32 %), ±0.5심볼에서는 77 %(Q 90 %). 심볼률을 지우자 눈의 두 칸 모두 "심볼률 입력 필요"(`fr36-need-rate-eye.png`), 성상도는 받은 IQ 2048점 | 통과 | |
| FR-25 | 심볼률 빈칸, SG QPSK, 6개 그래프를 모두 켬 | 모든 그래프가 오류 없이 그려지거나 안내 글을 보임 | 스펙트럼 4096점, 워터폴 256 × 1024, 성상도 받은 IQ 2048점, 히스토그램 258점, 시간 파형 4096점이 그려졌고, 눈은 두 칸 모두 "심볼률 입력 필요". 슬롯 안 예외 0, 표준 오류 출력 0바이트. 그림 `fr25-all.png`. 측정값 칸 그리기 5.4회/s | 통과 | |
| FR-38 | 그래프 스펙트럼, 워터폴, 성상도, 눈, 히스토그램, 심볼률 100,000. 워터폴, 성상도, 눈을 차례로 1초 끄고 다시 켬 | 끄면 계산하지 않고, 다시 켜면 1초 안에 그려짐 | 끈 동안(1.07–1.15초, 그동안 갱신 4–8번) 세 그래프 모두 계산 함수 호출 0번, 칸 숨김. 다시 켠 뒤 그 그래프를 넣은 갱신이 0.152–0.158초에 끝났고, 조작 스크립트가 그려진 것을 본 때는 0.488–0.508초. 그림 `fr38-<그래프>-off.png`, `fr38-<그래프>-on.png` | 통과 | 워터폴은 다시 켜면 비운 뒤 다시 쌓는다(설계에 없던 동작, 위 "계획과 달라진 것". 승인 때 확인) |
| (1) 거부되는 샘플률 | [정지] 뒤 샘플률 칸에 300000(가상 보드가 거부하는 값)을 넣고 [시작]. 그 뒤 1 MS/s로 되돌려 [시작] | 거부된 설정이 축과 글자에 남지 않음 | 0.040초 뒤 상태 "설정 거부 \| 보드가 설정을 거부함: EINVAL (-22) \| 거부된 설정: 중심 915.000000 MHz, 0.3 MS/s, …". 스펙트럼·워터폴 가로축은 ±500 kHz(1 MS/s) 그대로, 측정값 칸 "수신 설정"은 1 MS/s 그대로, 창 제목은 설정 부분이 빠짐. 1 MS/s로 다시 [시작]하자 수신 중(`p1-rejected.png`, `p1-restarted.png`) | 통과 | 상태 칸 셋째 줄의 아래 절반이 잘려 보인다(아래 "발견한 것" 5) |
| (2) 정지 직후 [시작] | 수신 중 [정지]를 누르고 조작 스크립트가 "정지"를 보자마자 [시작]을 누름. 11번(첫 번째는 준비 실행). SG는 `c1a5de0`의 `SgApp` | [시작]이 무시되지 않음 | 11번 모두 누를 때 [시작]이 풀려 있었고 받아들여짐(무시 0, 다시 누름 0). 정지는 0.137–0.169초에 "ACK(STOP) 받음"으로 끝남. 수신 스레드의 알림부터 창의 슬롯이 끝나기까지 55–75 ms, 그 사이 화면 갱신 0번(버튼은 상태 신호의 슬롯이 풂). 누름부터 새 스트림 수신까지: 준비 실행을 뺀 10번 중앙값 0.188 s, 95번째 백분위수 0.220 s(최소 0.161 s) | 통과 | |
| (3) 끝난 이유 | 통합 시험 중 [정지] 13번 | 상태 칸에 끝난 이유가 보임 | 13번 모두 상태 "정지", 이유 "ACK(STOP) 받음" | 통과(보통 경로만) | "정지 요청 중 …" 경로(STOP을 보내기 전에 보드가 끝내거나 닫거나 끊음)는 가상 보드가 만들지 않아 통합 시험으로는 지나가지 않는다. 단위 시험과 ICD 검토자의 PC 탐침으로만 확인됐다 |

세션 전체: 클라이언트 14개(정상 13개는 접속 중 → 설정 중 → 수신 중 → 정지 중 → 정지, 거부 1개는 접속 중 → 설정 중 → 설정 거부). 기록한 통계(정지 2번, 거부, 새 클라이언트 13개의 수신 시작 직후, 끝의 요약)에서 손실, 순서 오류, 미확인 구간, 형식 오류, 연결 오류가 모두 0이었다. 슬롯 안 예외 0, 표준 오류 출력 0바이트, 표시기 최대 RSS 135.8 MB(`getrusage`). 측정값 칸의 "그리기"는 값을 읽은 두 때에 초당 5.8회(그래프 4개, FR-36), 5.4회(6개, FR-25)였다(갱신률은 아래 M1, M2).

### 측정 M1–M3 (`run-023`, 젯슨 표시기 + PC SG, 합성)

공통 조건: SG 디지털 QPSK(가정 1), RF 915 MHz, −10 dBFS, 100 ksym/s(마지막 두 조건은 1 ksym/s), 롤오프 0.35, 잡음 끔. 표시기 수신 915 MHz, 1 MS/s(2 MS/s 조건만 2 MS/s, 대역폭 2 MHz), FFT 4096 × 8, 갱신 간격 50 ms(초당 최대 20회), 롤오프 0.35, 타이밍 0. 끝난 조건 10개 모두 종료 코드 0, 정상 정지, 접속 1번, 손실·순서 오류·미확인 구간·형식 오류·연결 오류 0.

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| M1 갱신률 (NFR-01) | `m1-target-1m`, 60초. 스펙트럼·성상도(심볼률 100,000, sps 10)·히스토그램·측정값(기본 그래프) | 초당 그린 횟수의 중앙값과 5번째 백분위수가 모두 10 이상(첫 1초 제외) | n = 55, 중앙값 5.67, 5번째 백분위수 5.44, 최솟값 5.38회/s(95번째 백분위수 5.84). 표시기 CPU(`/proc`) 평균 96.4 %(1초 구간 n = 59, 중앙값 96.8 %, 95번째 99.9 %). 전원 모드 MAXN, CPU 47.5–49.5 °C(`tegrastats`) | **불합격** | 기준의 57 %다. 그래프 하나만 켜도 성상도 9.84, 히스토그램 9.60회/s로 10에 못 미친다(아래 표). 설계 3.2 "CPU 여유"는 목표를 못 맞추면 그래프마다의 CPU를 재고 가장 큰 것부터 줄인다고 정했다(질문 Q1). 원인은 아래 "갱신률이 낮은 원인 찾기"에서 쟀다 |
| M2 그래프별 부담 | 1 MS/s에서 6개를 하나씩, 6개 모두, 2 MS/s 목표 조합, sps 1000(목표 조합, 성상도만). 각 30초 | 기록만. 모두 켠 상태가 초당 10회 아래면 기록하고 알림 | 아래 두 표. **6개 모두 켠 상태는 중앙값 4.64회/s(5번째 백분위수 4.49)로 10 아래**. 표시기 CPU(`/proc/<pid>/stat`)는 성상도만 99.8 %, 눈만 93.1 %로 한 코어를 거의 다 쓰고, 히스토그램만은 61.7 %인데도 9.60회/s다 | 기록(10 아래를 알림). `m2-constellation-sps1000`은 중단됐고, 툴박스 설치 뒤 `run-029`에서 다시 쟀다(8.12회/s) | |
| M3 최대 RSS (NFR-06) | M1과 M2의 끝난 조건 10개(12-05에 다시 잰 1개를 더해 11개) | 표시기 RSS 200 MB 이하 | 116.6–127.4 MB(가장 큰 것은 6개 모두). 다시 잰 `m2-constellation-sps1000`(`run-029`)은 122.4 MB. 표시기 요약의 최대 RSS(`getrusage`의 `ru_maxrss`). `/proc`의 VmHWM(1초 표본)의 최대도 127.4 MB | 통과 | 통합 시험 세션(`run-022`, 약 2분, 그래프 3–6개)은 135.8 MB(가정 6) |
| M3 스왑 (NFR-06) | `free -m`과 `/proc/vmstat`를 측정 시작 전과 끝에. 조건마다 앞뒤에도 | 스왑이 늘지 않음 | 시작 전(23:37:18): 사용 715 MB, available 1173 MB, 스왑 사용 0 / 5081 MB, pswpin 0, pswpout 0. 끝난 조건 10개의 앞뒤(23:37:31–23:43:51, 젯슨 시계)에서 스왑 사용은 모두 0 → 0 MB, pswpin·pswpout(부팅 뒤 누적)은 마지막 끝난 조건 뒤에도 0, 0. **측정 전체 끝의 기록은 관측 못 함**(USB 분리). (12-05) 다시 잰 조건(`run-029`)의 앞뒤와 그 측정 끝(`measure-after`, 젯슨 01:27:01): 스왑 사용 0 → 0 MB, pswpin 0, pswpout 0, available 1253 MB. 젯슨이 00:01 무렵 재부팅돼 누적값은 `run-023`과 이어지지 않는다 | 통과(끝난 조건 10개의 범위. 12-05에 다시 잰 1개도 스왑이 늘지 않음) | 측정 전체 끝(`measure-after`)의 기록이 없어 중단된 조건을 포함한 측정 전체로는 판정하지 않았다. pswpin·pswpout이 부팅 뒤 누적이라 첫 조건 앞부터 마지막 끝난 조건 뒤까지 스왑 입출력이 한 번도 없었다 |

| 조건 | 진행 시각(PC) | 켠 그래프 | 샘플률, 심볼률(sps) | n | 중앙값 (회/s) | 5번째 | 95번째 | 최솟값 | 표시기 CPU(`/proc`): 평균, 1초 구간 n·중앙값·95번째 | 네 코어 평균(`tegrastats`) 중앙값 | 최대 RSS (MB), VmHWM (MB) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `m1-target-1m`(M1) | 23:37:27–23:38:33 | 스펙트럼, 성상도, 히스토그램 | 1 MS/s, 100,000(10) | 55 | 5.67 | 5.44 | 5.84 | 5.38 | 96.4 %; 59, 96.8 %, 99.9 % | 57.5 % | 123.3, 123.3 |
| `m2-spectrum` | 23:38:35–23:39:08 | 스펙트럼 | 1 MS/s, 100,000(10) | 28 | 20.00 | 19.64 | 20.42 | 19.58 | 58.4 %; 29, 57.9 %, 60.9 % | 49.5 % | 117.4, 108.6 |
| `m2-waterfall` | 23:39:10–23:39:44 | 워터폴 | 1 MS/s, 100,000(10) | 29 | 20.00 | 19.98 | 20.01 | 19.46 | 63.7 %; 30, 62.9 %, 65.0 % | 52.1 % | 122.2, 122.2 |
| `m2-constellation` | 23:39:46–23:40:18 | 성상도 | 1 MS/s, 100,000(10) | 28 | 9.84 | 9.52 | 10.07 | 9.27 | 99.8 %; 29, 99.9 %, 101.9 % | 56.5 % | 121.7, 121.4 |
| `m2-eye` | 23:40:20–23:40:54 | 눈 | 1 MS/s, 100,000(10) | 28 | 17.09 | 16.78 | 17.55 | 16.70 | 93.1 %; 30, 92.9 %, 97.0 % | 56.9 % | 121.6, 121.6 |
| `m2-histogram` | 23:40:56–23:41:29 | 히스토그램 | 1 MS/s, 100,000(10) | 28 | 9.60 | 9.33 | 9.99 | 9.10 | 61.7 %; 30, 61.9 %, 64.9 % | 49.6 % | 119.1, 119.1 |
| `m2-time` | 23:41:31–23:42:04 | 시간 파형 | 1 MS/s, 100,000(10) | 28 | 20.00 | 19.96 | 20.01 | 19.76 | 56.5 %; 29, 56.0 %, 58.9 % | 49.2 % | 116.6, 107.4 |
| `m2-all` | 23:42:06–23:42:40 | 6개 모두 | 1 MS/s, 100,000(10) | 27 | 4.64 | 4.49 | 4.85 | 4.41 | 96.4 %; 30, 95.9 %, 98.9 % | 58.2 % | 127.4, 127.4 |
| `m2-target-2m` | 23:42:42–23:43:14 | 스펙트럼, 성상도, 히스토그램 | 2 MS/s, 100,000(20) | 26 | 5.00 | 4.77 | 5.10 | 4.77 | 100.8 %; 29, 100.9 %, 102.9 % | 59.8 % | 122.2, 122.2 |
| `m2-target-sps1000` | 23:43:16–23:43:51 | 스펙트럼, 성상도, 히스토그램 | 1 MS/s, 1,000(1000) | 26 | 5.02 | 4.89 | 5.13 | 4.89 | 97.6 %; 30, 97.9 %, 99.9 % | 57.8 % | 125.7, 125.7 |
| `m2-constellation-sps1000` | 23:43:53–(23:44:11 끊김) | 성상도 | 1 MS/s, 1,000(1000) | **중단(USB 분리)**. 결과로 쓰지 않음 | | | | | | | |
| `m2-constellation-sps1000`(**툴박스 설치 뒤 다시 잼**, `run-029`) | 12-05 01:25:58–01:26:35 | 성상도 | 1 MS/s, 1,000(1000) | 27 | 8.12 | 7.48 | 8.38 | 7.42 | 99.2 %; 30, 99.4 %, 102.9 % | 57.2 % | 122.4, 122.4 |
| (참고) 같은 조건 `run-028`(다른 세션의 MATLAB이 겹쳤을 수 있음) | 12-05 01:24:00–01:24:36 | 성상도 | 1 MS/s, 1,000(1000) | 27 | 8.29 | 7.77 | 8.83 | 7.71 | 95.9 %; 29, 97.9 %, 100.9 % | 57.2 % | 122.2, 122.2 |

- n은 첫 구간을 뺀 1초 구간 수다. 스펙트럼, 워터폴, 시간 파형은 갱신 간격(50 ms)이 정한 상한(20회/s)에 닿았다.
- **표시기 CPU(`/proc`)**: `procmon.py`가 1초마다 읽은 `/proc/<pid>/stat`의 utime + stime(모든 스레드)에서 처음 2초(시작과 접속)를 뺀 구간. 평균은 (마지막 표본 − 셋째 표본) ÷ 그 시간, 1초 구간은 이웃한 표본 사이의 값(첫 2개 뺌, 가장 가까운 순위 백분위수). 100 %가 한 코어다(젯슨은 4코어). 처음에 적었던 "참고 CPU"(요약의 `getrusage` ÷ 창이 떠 있던 시간, 모듈 불러오기와 창 만들기 포함)는 이 값보다 1.2–4.3 %포인트 컸다(요약의 `cpu_s`, `elapsed_s`도 `analysis-run023.txt`에 있음).
- **네 코어 평균**: `tegrastats`(1초)의 `CPU [..]` 네 값의 평균(첫 줄 뺌). 젯슨 전체의 부하다(표시기, Xorg, 화면 합성기 등).
- 최대 RSS는 표시기 요약(`getrusage`), VmHWM은 `procmon.tsv`(1초 표본)의 최대다.
- 2 MS/s 조건에서 SG는 보드 설정대로 2 MS/s로 보냈다(SG 기록: 30.179초에 60,252,160 샘플).

조건마다의 온도와 메모리(젯슨, `output/run-023/<조건>/`의 앞뒤 기록과 `tegrastats`):

| 조건 | CPU-therm 앞 → 뒤 (°C) | GPU-therm 앞 → 뒤 (°C) | `tegrastats` CPU 온도 범위 (°C) | `free -m` available 앞 → 뒤 (MB) | 스왑 사용 앞 → 뒤 (MB) | pswpin, pswpout 앞 → 뒤 |
| --- | --- | --- | --- | --- | --- | --- |
| `m1-target-1m` | 47.5 → 48.0 | 45.0 → 45.5 | 47.5–49.5 | 1173 → 1172 | 0 → 0 | 0 → 0, 0 → 0 |
| `m2-spectrum` | 47.5 → 48.5 | 45.5 → 45.5 | 47.5–49.0 | 1173 → 1173 | 0 → 0 | 0 → 0, 0 → 0 |
| `m2-waterfall` | 48.5 → 47.5 | 45.5 → 46.0 | 48.0–49.5 | 1173 → 1173 | 0 → 0 | 0 → 0, 0 → 0 |
| `m2-constellation` | 48.0 → 48.5 | 45.5 → 46.5 | 48.0–50.0 | 1173 → 1173 | 0 → 0 | 0 → 0, 0 → 0 |
| `m2-eye` | 49.0 → 49.0 | 46.5 → 46.5 | 48.5–50.0 | 1173 → 1172 | 0 → 0 | 0 → 0, 0 → 0 |
| `m2-histogram` | 49.0 → 49.0 | 46.5 → 47.0 | 48.5–51.0 | 1173 → 1172 | 0 → 0 | 0 → 0, 0 → 0 |
| `m2-time` | 49.5 → 49.0 | 47.0 → 47.0 | 49.0–50.0 | 1173 → 1172 | 0 → 0 | 0 → 0, 0 → 0 |
| `m2-all` | 49.5 → 49.0 | 47.0 → 47.0 | 48.5–50.5 | 1172 → 1172 | 0 → 0 | 0 → 0, 0 → 0 |
| `m2-target-2m` | 49.5 → 50.5 | 47.0 → 47.5 | 49.5–51.0 | 1173 → 1173 | 0 → 0 | 0 → 0, 0 → 0 |
| `m2-target-sps1000` | 50.5 → 49.0 | 47.5 → 47.5 | 49.0–51.5 | 1173 → 1172 | 0 → 0 | 0 → 0, 0 → 0 |
| `m2-constellation-sps1000`(`run-029`, 설치·재부팅 뒤) | 48.0 → 47.5 | 45.0 → 45.0 | 47.5–49.5 | 1253 → 1253 | 0 → 0 | 0 → 0, 0 → 0 |

전원 모드는 측정 시작 전(23:37:18) MAXN이다(조건마다 다시 묻지는 않았다). 온도는 `/sys/devices/virtual/thermal/thermal_zone*`의 값, `tegrastats`의 CPU 온도는 `CPU@` 값이다.

측정 그림(`window.png`, 끝난 조건 10장)은 보조 작업자가 열어 봤다. 10장 모두 상태 "수신 중", 손실·오류 0이고, 켠 그래프만 그려졌으며 칸 이름·눈금·안내 글이 보인다. QPSK(잡음 끔)라 성상도는 네 점에 모였고(2,048점, sps 1000은 111점), 6개 모두 켠 조건의 워터폴은 30초 동안 쌓인 약 140줄(256줄 중)만 채워졌다. **`m2-target-2m`(2 MS/s)의 스펙트럼 가로축 눈금이 "914.000000"처럼 소수 여섯째 자리까지 나오고 축 이름에 "(x1e+06)"이 붙었다**(아래 "발견한 것" 7). 모든 스펙트럼·워터폴 그림에서 가로축 오른쪽 끝 눈금 글자("915.5")가 창 끝에서 잘린다.

### 측정 중단 (USB 분리)

| 항목 | 내용 |
| --- | --- |
| 중단된 조건 | `m2-constellation-sps1000`(성상도만, 1 MS/s, 심볼률 1,000). 23:43:53 시작, 가상 보드가 23:43:55부터 보냄. 결과로 쓰지 않는다 |
| 끊긴 시각(추정) | **23:44:11 무렵**(PC 시계). SG 기록: 23:44:11.645에 보드가 보내는 중(이 스트림 16,240,640 샘플), 같은 23:44:11에 "클라이언트가 연결을 끊음 (상태 streaming)", 그 뒤 SG 상태(23:44:11.81)의 보낸 샘플은 16,343,040개(16.4초)에서 멈춤. 진행 기록: 23:44:11.783에 ssh가 "Connection reset by peer"로 끊김, 23:44:16에 시작한 끝의 상태 기록 ssh가 23:44:58.920에 "Connection timed out". 주 세션이 23:45:09에 PC에 192.168.55.100 어댑터가 없고 ping 응답이 없음을 확인했고, 23:49:24에도 어댑터가 없었다. 뒤에 가져온 젯슨 쪽 표시기 기록(`run-023/m2-constellation-sps1000/viewer.log`, 젯슨 시계)도 맞는다: 23:44:11.552까지 1초마다 약 100만 샘플을 받다가 23:44:12.641의 1초에는 275,384개, 23:44:13.688부터 0개, 23:44:14.768에 "응답 없음 3초", 23:44:21.809에 "연결 끊김(10초 동안 아무것도 오지 않음)" |
| 끊긴 뒤 | 진행 스크립트가 SG를 닫음(23:44:13 quit, 23:44:16 MATLAB 종료 코드 0, 포트 5000 닫힘). 끝의 상태 기록(`measure-after`), 끝의 시계 확인, 젯슨 결과 가져오기(`scp`)는 모두 연결 실패. 진행 스크립트는 종료 코드 1로 끝남(`console-measure.txt`). 주 세션의 지시로 젯슨에 다시 접속하지 않았다 |
| PC에 남은 것 | 23:45:41과 23:49:24에 확인: 이 작업이 띄운 MATLAB(진행 스크립트가 띄운 pid 17980), Python, ssh, scp 프로세스는 없고, 포트 5000을 듣는 프로세스도 없다. 23:47:17에 새로 뜬 MATLAB 2개는 이 작업이 띄운 것이 아니라 건드리지 않았다 |
| 젯슨에 남았을 수 있는 것 | **재부팅으로 없어짐(00:06 확인)**. 젯슨은 00:01 무렵 재부팅됐다(주 세션: 00:01:24에 ping 응답. 보조 작업자: 00:13:11에 uptime 12분). 주 세션이 00:06:31에 표시기·`procmon.py`·`tegrastats` 프로세스가 없음을 확인했고, 보조 작업자도 00:13:11에 다시 확인했다(같은 결과). 가져온 파일로 보면 재부팅 전에도 끝나 있었다: 중단된 조건의 표시기는 정해진 30초 뒤 스스로 끝났고(종료 코드 0, `finished.txt` 23:44:27), `measure.sh`가 그 뒤의 기록(`free-after.txt` 등)을 남겼다 |
| 젯슨 쪽 결과 | `~/jetson-study/output/run-023/`(2.8 MB)을 12-05 00:13에 `output/run-023`으로 가져왔다(계정 이름을 지운 파일은 `system.txt` 1개). 조건마다 `procmon.tsv`, `tegrastats.log`, `free-*.txt`, `vmstat-*.txt`, `temp-*.txt`, `viewer.log`, `viewer-stderr.log`, `window.png`, `pid.txt`, `exit.txt`와 머리 파일(`system.txt`, `versions.txt`, `power-mode.txt`, `source.sha256`), 스크립트 사본. 중단된 조건(`m2-constellation-sps1000`)의 파일도 있으나 결과로 쓰지 않는다(갱신률 요약에 끊긴 뒤 10초가 섞임) |

### 중단된 조건 다시 재기 (`run-028`, `run-029`, 툴박스 설치 뒤)

Q2는 주 세션이 (가)로 정했다(12-05). 고칠 방법(Q1)이 정해지면 M1–M3을 어차피 다시 재므로, 지금은 빠진 것(중단된 조건 하나, 측정 끝의 상태 기록, 시계 확인)만 채운다. 실행 위치는 **젯슨**(표시기, 실제 HDMI 화면)과 **PC**(SG)이고, 입력은 **합성**이다.

| 항목 | 내용 |
| --- | --- |
| 측정 사이에 툴박스 설치(다른 세션, 사용자 요청) | 12-05 00:47 무렵 시작, 01:09 끝(주 세션 알림). 설치한 세션이 알려 온 것: 업데이트 수준은 그대로 26.2.0.3433840 (R2026b) Update 1이다. 툴박스 8개(Embedded Coder, Wavelet, Sensor Fusion and Tracking, Text Analytics, Mapping, Control System, WLAN, Deep Learning HDL)와 지원 패키지 9개를 새로 설치했고, `ver` 목록이 31개에서 39개가 됐으며, 기존 툴박스의 판은 바뀌지 않았다. 설치 마지막 단계가 실패해 그 세션이 01:08에 `restoredefaultpath`에 지원 패키지 폴더를 더하고 `savepath`로 `toolbox/local/pathdef.m`을 다시 만들었다. **MATLAB 경로 파일이 01:08에 다시 만들어짐** |
| 첫 MATLAB 실행(`ver`) | 01:23:03–01:23:24, `matlab -batch`(`pc-run-mod12/matlab-ver.log`, 라이선스 번호는 가림). MATLAB 26.2.0.3433840 (R2026b) Update 1, `ver` 39개(새 8개가 모두 있음). 우리 방식(`cd('sw/host/matlab-sg')`, `addpath`)으로 `SgApp`(클래스), `sg_control`(파일), `+sgapp`(폴더)를 찾았다. 이어서 SG도 두 번 모두 준비됐다(13.7초, 8.1초 뒤). 경로 파일을 다시 만든 것의 영향은 보이지 않았다 |
| 사전 확인(`/jetson-preflight`, 01:22:40) | Nano 2GB, L4T R32.7.1, Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1, pyqtgraph 0.10.0. 젯슨과 PC의 `date`가 초까지 같고 NTP 동기. available 1252 MB, 스왑 0. CPU 47.5 °C. 표시기 프로세스 0. 켜진 지 4889초(00:01 무렵 재부팅) |
| 대상(판) | `run-023`과 같은 판이다. 젯슨 소스 해시(`source.sha256`)가 `run-023`과 같다(`c1a5de0`). PC의 SG는 작업 폴더의 `sw/host/matlab-sg`(HEAD `762ed2f`. `c1a5de0` 뒤로 `sw/`는 바뀌지 않음) |
| 설정 | `run-023`과 같다. SG: QPSK, 915 MHz, −10 dBFS, 심볼률 1,000, 롤오프 0.35, 잡음 끔(`run-023`에서 이 조건까지 쌓인 설정을 한 번에 줌). 표시기: `--graphs constellation --symbol-rate 1000`, 1 MS/s, 30초 |
| 진행 스크립트 | `pc-run-mod12/driver.py`(SHA-256 앞 12자리 `67f2b0925f8d`): `pc-run-mod10/driver.py`의 사본에 조건 고르기(환경 변수 `ONLY`)만 더했다. 조건 목록은 같다. 젯슨 스크립트는 `pc-run-mod10/jetson/`을 그대로 복사했다(`run-023`의 사본과 해시가 같음). 분석은 `pc-run-mod10/analyze.py measure`로 했다(끝에서 `measure-*.txt`를 조건 폴더로 읽으려다 멈추지만, 조건 값은 그 전에 모두 나온다. `analysis-measure-run-028.txt`, `analysis-measure-run-029.txt`에 옮김). `run-028`의 PC 쪽 기록은 이름 끝에 `-run028`을 붙여 따로 두었다 |
| PC의 다른 MATLAB | 01:22:50 무렵 확인 때 없었다. `run-028`이 SG를 띄운 뒤(01:23:46) 01:23:52에 다른 세션의 MATLAB(`matlab-mcp-server`가 띄운 `MATLAB.exe`, 이 작업이 띄우지 않음)이 떴고, 01:24:08에도 떠 있었다. 01:25:16에는 없었다(끝난 시각은 관측 못 함). 그래서 `run-028`의 측정 구간(01:24:03–01:24:36)과 겹쳤을 수 있다. 다른 MATLAB이 없는 것을 01:25:35와 01:25:46에 확인하고 같은 조건을 `run-029`로 다시 쟀다. `run-029` 동안에는 확인하지 않았고, 끝난 뒤(01:27:10)에는 없었다 |
| 시계(젯슨 − PC) | `run-028` 시작 −0.115 s(왕복 10.5 ms), 끝 −0.134 s(10.3 ms). `run-029` 시작 −0.149 s(4.3 ms), 끝 −0.166 s(4.8 ms). 2초 안이다 |

결과(젯슨, 합성 QPSK 잡음 끔, 1 MS/s, 심볼률 1,000(sps 1000), 성상도만, 30초. 열의 뜻은 위 M2 표와 같다):

| 회차 | 진행 시각(PC) | n | 중앙값 (회/s) | 5번째 | 95번째 | 최솟값 | 표시기 CPU(`/proc`): 평균, 1초 구간 n·중앙값·95번째 | 네 코어 평균(`tegrastats`) 중앙값 | 최대 RSS, VmHWM (MB) | 받은 샘플, 손실·오류 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `run-029`(결과로 씀) | 01:25:58–01:26:35 | 27 | 8.12 | 7.48 | 8.38 | 7.42 | 99.2 %; 30, 99.4 %, 102.9 % | 57.2 % | 122.4, 122.4 | 30,285,824(31.19 s, 평균 970,886/s), 모두 0 |
| `run-028`(참고) | 01:24:00–01:24:36 | 27 | 8.29 | 7.77 | 8.83 | 7.71 | 95.9 %; 29, 97.9 %, 100.9 % | 57.2 % | 122.2, 122.2 | 29,429,760(30.79 s, 평균 955,822/s), 모두 0 |

- 두 회차의 차이는 약 2 %(8.29 대 8.12)다. `run-028`에 겹쳤을 수 있는 다른 MATLAB의 영향은 보이지 않았다. 설치 전 같은 조건(`run-023`)은 중단돼 결과가 없으므로 설치 전후 A/B는 없다.
- 측정 끝의 상태 기록(`run-029`의 `measure-after`, 젯슨 01:27:01): used 616 MB, available 1253 MB, 스왑 사용 0 / 5081 MB, pswpin 0, pswpout 0, CPU-therm 48.5 °C, 표시기 프로세스 0. `run-028`의 끝(01:25:02)도 available 1253 MB, 스왑 0, pswpin·pswpout 0이었다.
- 그림(`run-029/m2-constellation-sps1000/window.png`)을 봤다: 상태 "수신 중", 손실·오류 0, 성상도 "111점(심볼)"(설계 117줄: sps 1000이면 약 111심볼), 잡음이 없어 네 점에 모인다.
- 성상도만에서 sps 1000(8.12회/s)이 sps 10(`m2-constellation`, 9.84회/s)보다 느리다. 그리는 점은 111개로 적지만, 계산 구간이 2^17 샘플로 길다(설계 117줄). 정합 필터 계산 몫이 큰 것으로 보지만 재지 않았다(추정).

### 전원 모드, 온도, 메모리 (젯슨)

| 시점(젯슨 시계) | 전원 모드 | 온도 °C: CPU, GPU, AO, PLL, PMIC, thermal-fan-est | `free -m`(MB, 전체 1971): 사용, 남음, buff/cache, available | 스왑 사용(전체 5081 MB), pswpin, pswpout | 표시기 프로세스 |
| --- | --- | --- | --- | --- | --- |
| `run-020` 앞 23:28:23 | MAXN | 45.0, 43.0, 53.5, 45.5, 50.0, 44.0 | 712, 234, 1025, 1179 | 0, 0, 0 | 0 |
| `run-020` 뒤 23:29:05 | MAXN | 47.0, 43.5, 54.0, 46.0, 50.0, 45.0 | 711, 229, 1030, 1177 | 0, 0, 0 | 0 |
| `run-022` 앞 23:33:47 | MAXN | 46.0, 43.5, 54.0, 46.0, 50.0, 44.75 | 713, 228, 1030, 1176 | 0, 0, 0 | 0 |
| `run-022` 뒤 23:36:05 | MAXN | 48.0, 46.0, 56.0, 47.5, 50.0, 46.25 | 715, 220, 1035, 1173 | 0, 0, 0 | 0 |
| `run-023` 앞 23:37:18 | MAXN | 48.0, 45.0, 55.5, 47.0, 50.0, 46.75 | 715, 219, 1036, 1173 | 0, 0, 0 | 0 |
| `run-023` 뒤 | 관측 못 함(USB 분리) | 관측 못 함 | 관측 못 함 | 관측 못 함 | 관측 못 함 |

온도는 `/sys/devices/virtual/thermal/thermal_zone*`의 값(1/1000 °C)을 옮긴 것이다. 측정 조건마다의 앞뒤 값은 위 "측정 M1–M3"의 둘째 표, 1초마다의 `tegrastats`는 `output/run-023/<조건>/tegrastats.log`에 있다. 측정이 중단된 뒤 젯슨은 00:01 무렵 재부팅됐고, 주 세션의 00:06:31 확인에서 MAXN, available 1296 MB, 스왑 0이었다. 그 뒤의 원인 찾기(`run-024`–`run-026`)의 앞뒤 기록은 아래 "갱신률이 낮은 원인 찾기"에 있다.

### 2차의 가정과 질문

가정(승인 때 확인. 2026-12-05 12:23 무렵 3.4 승인과 함께 기록대로 승인됨):

1. M1·M2의 신호는 QPSK로 했다. 설계는 심볼률(100 ksym/s, sps 10)만 정했다.
2. M2의 "2 MS/s 목표 조합"은 심볼률 100,000(sps 20), 대역폭 2 MHz로 했다.
3. M2의 "성상도 sps 1000(1 ksym/s)"은 목표 조합(스펙트럼·성상도·히스토그램)과 성상도만의 두 가지로 쟀다. 목표 조합은 끝났고 성상도만은 중단됐다.
4. FR-35는 첫 번째 바꿈(915.1 → 915.2 MHz)으로 판정하고, 이어서 번갈아 바꾼 10번으로 시간 통계를 냈다(첫 번째는 준비 실행으로 뺌).
5. FR-02 (2)의 EVM 기준점은 가장 가까운 기준점이다(보낸 심볼 열은 쓰지 않음). 오차가 결정 경계까지 거리의 12.4 % 이하라 잘못 고른 점은 없다고 봤다.
6. M3의 최대 RSS는 표시기 요약의 `getrusage` 값으로 판정했다(설계는 재는 방법을 정하지 않음).

질문:

- Q1. M1(NFR-01) 불합격을 어떻게 할지. 설계 3.2 "CPU 여유"는 "목표를 못 맞추면 먼저 그래프마다의 CPU를 재고 가장 큰 것부터 줄인다(예: 시간 파형의 그리는 점 수, 워터폴 칸 수)"고 정했다. 그래프 하나씩 켠 갱신률로는 성상도(9.84회/s)와 히스토그램(9.60회/s)이 혼자서도 10에 못 미친다. 그래프마다의 `/proc` CPU는 `run-023`을 가져온 뒤 채운다. 무엇을 줄일지는 설계 결정이라 정하지 않았다. (12-05, 원인 찾기 뒤) 선택지는 아래 "갱신률이 낮은 원인 찾기"의 "줄이는 후보" 표와 묶음을 근거로 한다. (가) 설계가 정한 값은 그대로 두고 코드만 고친다(묶음 A: 성상도 그리는 방법 1(a), 히스토그램 한 번 그리기 3(ㄱ), 제목 1초에 한 번 4, 창 높이 5. 결함 8도 함께 고쳐진다). 추정 약 10.8–13.2회/s. 점 모양(원 → 3화소 네모)과 제목 주기는 사용자 확인이 필요하다. (나) (가)에 설계 값 변경을 더한다: 정합 필터를 심볼 시점에서만 계산(2, 추정 +1회/s 안팎), 점 수 줄이기(1(b)), 밀도 그림(1(d)) 중에서. (다) NFR-01의 해석이나 요구를 바꾼다: 성상도만 덜 자주 갱신(1(c), 그래프마다 다른 갱신률), 또는 목표 조합의 기준을 바꾼다. (라) 젯슨 환경을 바꾼다: compton 끄기(6, 재지 않음. `sudo`가 필요한지는 compton을 띄우는 곳에 따라 다름). 어느 것이든 고친 뒤 젯슨에서 M1–M3을 다시 잰다. 예상은 모두 젯슨에서 재지 않은 추정이다. **사용자에게 물음.**
- Q2. 중단된 측정을 어떻게 이어갈지. (가) 중단된 조건 하나와 측정 끝의 상태 기록, 시계 확인만 새 폴더에서 한다. (나) 측정 전체(약 8분)를 새 폴더에서 다시 한다. 진행 스크립트는 지금 조건 11개를 모두 돌리므로 (가)에는 조건을 고르는 옵션을 더해야 한다. (12-05) `run-023`은 00:13에 가져왔고, `run-024`–`run-027`은 원인 찾기에 썼으므로 새 폴더는 `run-028` 이후다. 주 세션의 지시로 아직 다시 재지 않았다. 툴박스 설치(다른 세션) 뒤에 한다. **결정(12-05, 주 세션): (가).** 이유: 고칠 방법(Q1)이 정해지면 M1–M3을 어차피 다시 재므로, 지금은 빠진 것(중단된 조건 하나, 측정 끝의 상태 기록, 시계 확인)만 채운다. 결과는 위 "중단된 조건 다시 재기 (`run-028`, `run-029`, 툴박스 설치 뒤)": `run-029`에서 8.12회/s, 측정 끝에 스왑 0, 시계 차이 −0.15 – −0.17 s.

## 갱신률이 낮은 원인 찾기 (설계 3.2 "CPU 여유"의 첫 단계, `run-024`–`run-027`)

이 절은 주 세션의 지시(12-05)로 보조 작업자가 12-05 00:20–00:53에 재고, 00:55–01:20에 측정 없이 결과 파일로 분석해 썼다. 원인과 줄일 후보만 찾았고, **저장소 코드(`sw/`)는 고치지 않았으며 후보도 구현하지 않았다**. 실행 위치는 **젯슨**(표시기, 실제 HDMI 화면 `:0`)과 **PC**(SG)이고, 입력은 **합성**이다. PC에서 잰 값은 아래 "그리는 방법 확인"(`pc-run-mod12`, pyqtgraph 0.10.0이지만 Qt·Python 판이 젯슨과 다름) 하나뿐이고, 젯슨 결과로 쓰지 않는다. 중단된 조건(`m2-constellation-sps1000`)은 이 절에서 재지 않았다(Q2, 위 "중단된 조건 다시 재기").

**진행 상황(12-05 01:20): 분석 끝.** 12-05 00:55–01:09에는 툴박스 설치 때문에 일시 정지했고, 그동안 측정 없이 결과 파일만 분석했다. 설치는 01:09에 끝났다(주 세션 알림). 아래는 일시 정지 때 적은 것이다.

**진행 상황(12-05 00:55): 일시 정지(MATLAB 없음).** 측정은 `run-027`까지 끝났고 결과를 모두 가져왔다. 다른 세션이 사용자 요청으로 MATLAB R2026b에 툴박스를 설치하므로(주 세션 알림, 00:47 무렵), `run-027` 뒤에는 새 `matlab -batch`, SG를 쓰는 측정, 젯슨 측정을 시작하지 않았다(설치의 디스크·CPU 부하가 섞이지 않게). **측정 사이에 툴박스 설치(다른 세션, 사용자 요청)**: 다시 시작하면 첫 MATLAB 실행에서 `ver`(MATLAB 판과 툴박스 목록)를 남기고, 서로 견줄 측정 쌍(A/B)은 설치 전과 후로 나누지 않고 같은 쪽에서 잰다. 이 절의 측정(`run-024`–`run-027`, 00:27–00:53) 동안 PC에는 이 작업이 띄우지 않은 MATLAB 창 2개(애드온 관리자, `MATLAB.exe` 두 프로세스, 00:24:15부터)가 떠 있었다(건드리지 않음). SG는 그와 별개로 이 작업이 `matlab -batch`로 띄웠다.

| 할 일 | 상태 |
| --- | --- |
| `run-023` 정리(M2의 `/proc` CPU, 조건마다의 온도·스왑, M3 스왑 판정, 그림 10장, 소스 해시) | 끝(위 "측정 M1–M3") |
| (1) 히스토그램만의 A/B(퇴행인지 조건 차이인지) | 측정 끝(`run-025` A/B, `run-027` 창 크기 시험). 아래 |
| (2) 성상도만의 갱신 한 번 나누기(계산과 그리기) | 끝(`run-027`의 `c-const`, `p-const`, `cp-const`). 아래 "(2)·(3)의 세부" |
| (3) 목표 조합의 그래프마다 나누기(화면 그리기 포함) | 끝(`run-027`의 `c-target`, `p-target`, `cp-target`, `p-spectrum`). 히스토그램 칸을 두 번 그리는 까닭은 아래 |
| 원인마다 줄일 후보, 기대 효과, 설계가 정한 것을 바꾸는지 | 끝(아래 "줄이는 후보". 측정이 아닌 추정이고, 그리는 방법만 PC에서 짧게 확인함) |
| 남은 측정 | 원인 찾기에 정한 측정은 없다. 2차 측정의 남은 것(중단된 `m2-constellation-sps1000`, 측정 끝의 상태 기록과 시계 확인)은 툴박스 설치 뒤 `run-028`, `run-029`에서 했다(위 "중단된 조건 다시 재기") |

### 대상, 환경, 방법
| 항목 | 값 |
| --- | --- |
| 소스 | 지금 판: 커밋 `c1a5de0`(젯슨의 `~/jetson-study/sw`, 회차마다의 `source.sha256` 30개가 `c1a5de0`과 같음). 옛 판: `viewer-core` 판, 커밋 `833cb14`의 `sw/jetson/iq-viewer`와 `sw/shared/sdrp`(19개)를 회차마다 `git -c core.autocrlf=false archive`로 만들어 젯슨 결과 폴더의 `old/`(`~/jetson-study/output/run-025/old/` 등)에 풀었다. 푼 뒤 젯슨에서 만든 해시가 PC의 것(`pc-run-mod11/old-833cb14.sha256`)과 같았다(`run-024`–`run-027` 모두). 조건마다 불러온 `iqviewer`의 위치와 파일 해시를 `source-path.txt`에 남겼다. PC의 작업 폴더에서 `git status`의 변경은 이 기록, `audit.md`, `docs/environment.md`(다른 세션의 것)뿐이었다(`pc-run-mod11/source-<단계>.txt`) |
| 젯슨 | Jetson Nano 2GB, L4T R32.7.1, Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1 (Qt 5.9.5), pyqtgraph 0.10.0(사용자 폴더). 전원 모드 MAXN. HDMI 1920×1080, 데스크톱 LXDE(openbox, lxpanel)와 화면 합성기 `compton --backend glx`가 떠 있다(`display.txt`). 재부팅(00:01 무렵) 뒤 데스크톱에 로그인된 상태. DPMS 꺼짐(`xset q`) |
| PC | Windows 11 Pro, MATLAB R2026b Update 1(SG), Python 3.12.10(진행·분석), OpenSSH 10.3p1 |
| 입력 | **합성**. PC SG(`SgApp`, 192.168.55.100:5000, `sg_control.m`)가 QPSK(100 ksym/s, 롤오프 0.35, −10 dBFS, 915 MHz, 잡음 끔) 또는 CW(915.1 MHz = +100 kHz, −10 dBFS, 잡음 끔, `viewer-core` V1의 톤과 같은 오프셋과 레벨). 표시기는 1 MS/s, 대역폭 1 MHz, RX1, 블록 4096, FFT 4096 × 평균 8, 갱신 간격 50 ms(모두 기본값). 시험해 보기(`run-024`, `run-026`)만 젯슨 안 모의 보드(`board_sim.py`, 127.0.0.1:5001, 톤) |
| 한 조건 | `measure2.sh`가 표시기를 30초(`--start --duration 30`) 띄운다. 갱신률은 표시기 요약(SUMMARY, 첫 1초 구간 뺌, 가장 가까운 순위 백분위수). 같은 동안 `procmon2.py`가 1초마다 `/proc`에서 표시기 전체·스레드마다·Xorg·compton의 CPU 시간과 VmRSS·VmHWM을, `tegrastats`가 1초마다 기록하고, 조건 앞뒤로 `free -m`, 스왑 입출력, 온도를 남긴다. CPU는 처음 2초를 뺀 구간의 평균(한 코어 = 100 %). 갱신 한 번의 CPU = 표시기 CPU ÷ 갱신률. 시작 8초 뒤 `xwininfo`로 X 서버가 본 창의 크기와 위치를 남긴다(`run-026`부터). 조건 사이 2초 |
| 방식 | `plain`: `python3 -m iqviewer` 그대로. `prof`: `prof_viewer.py`가 표시기를 그대로 띄우고, 창을 만들기 전에 함수를 감싸(앞뒤 시각만 잼) 갱신 한 번(refresh 시작부터 다음 refresh 시작까지)의 시간을 계산·값 넣기·그리기로 나눈다. Qt 이벤트도 `QApplication.notify`로 잰다(어느 이벤트 안에서 그렸는지 포함). `cprof`: 화면 스레드의 cProfile(수신 시작 2초 뒤부터). `rz`: 재지 않고 창을 만든 직후 창 크기만 1800×1489(지금 판 창의 크기)로 바꾼다(`setMinimumSize`, `resize`). `prz`: `prof`에 `rz`의 창 크기 바꾸기를 더함. 시간 나누기는 그래프를 계산한 갱신만, 수신 시작 뒤 2초를 준비로 빼고 쓴다 |
| 계측의 영향 | 같은 조건의 `plain`과 `prof`를 견줘 적었다(아래) |
| 시계 | 한 ssh 세션에서 12번 주고받아 왕복이 가장 짧은 것(젯슨 − PC): A/B 앞 +0.0073 s(왕복 2.3 ms), 뒤 +0.0105 s(4.6 ms), 시간 나누기 앞 +0.0097 s(5.5 ms), 뒤 +0.0095 s(9.4 ms). 시험해 보기 두 번은 PC SG를 쓰지 않아 재지 않았다 |
| 스크립트(저장소 밖) | `output/pc-run-mod11/`: `driver.py`(`8c78e3cb4b19`), `sg_control.m`(`9652d9a72e8e`, `pc-run-mod10`의 것과 같음), `analyze_run023.py`(`41ce91a8ef7c`), `analyze_ab.py`(`3bb539023d31`), `analyze_prof.py`(`377a70879113`), `jetson/`의 `measure2.sh`(`e211a220983d`), `prof_viewer.py`(`b6fcd0c3ee14`), `procmon2.py`(`18d8ae34aa22`), `env.sh`(`751b8e9b3c74`), `header.sh`(`a05a8135dbeb`), `procs.sh`(`acfc58953257`), `snap.sh`(`899251188c64`), `smoke.sh`(`861a1023fc7a`), `smoke2.sh`(`a69d7a2858e4`). 젯슨 결과 폴더마다 그때의 사본이 있다. `driver.py`는 `run-024`, `run-025` 뒤에 시험해 보기 2와 시간 나누기의 조건을 더했다(A/B 단계의 코드는 그대로, 고치기 전 해시는 남기지 않음). `run-024`, `run-025`의 `prof_viewer.py`(`269ab82a2c11`)와 `measure2.sh`(`94bd020dd008`)는 이벤트 사슬, `rz`·`prz`, `xwininfo`를 더하기 전 판이고, `run-024`의 `procmon2.py`(`2cfe44b2026a`)는 compton을 재기 전 판이다 |
| 결과 폴더 | 젯슨: `run-024`(시험해 보기), `run-025`(A/B), `run-026`(시험해 보기 2), `run-027`(시간 나누기와 창 크기). 모두 `output/`으로 가져왔고 계정·주소를 지웠다. PC: `pc-run-mod11`(진행 기록 `driver-<단계>.log`, 자료 `data-<단계>.jsonl`, SG 기록, 콘솔 `console-<단계>.txt`, 분석 `analysis-ab-run-025.txt`, `analysis-prof-run-027.txt` 등) |

### (1) 히스토그램만: 퇴행인가 조건 차이인가 (`run-025` A/B, `run-027`)

`viewer-core` V1의 "히스토그램만 20.0회/s, CPU 63.6 %"는 **톤**(+100,097.7 Hz, −10.0 dBFS, `viewer-core/measurements.md` V1)으로, CPU는 요약의 `cpu_s ÷ 실행 시간`(창 만들기 포함)으로 잰 값이다. M2의 "히스토그램만 9.60회/s"는 **QPSK**(SG, 100 ksym/s)로 쟀다. 신호와 CPU 재는 방법이 달랐다.

A/B(`run-025`, 00:29:51–00:37:01): 히스토그램만(`--graphs histogram`), 신호 2가지 × 판 2가지 × 반복 3번. 반복마다 판의 차례를 바꿨다(1·3번째: 옛 판 → 지금 판, 2번째: 지금 판 → 옛 판). 조건마다 30초, 1초 구간 n = 27–28. 값은 반복 3번의 중앙값 [최소–최대]:

| 신호 | 판 | 창 (히스토그램 칸) | 갱신률 (회/s) | 표시기 CPU | 화면 스레드 | 수신 스레드 | Xorg | compton | 갱신 한 번의 CPU |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| QPSK | 옛 판 `833cb14` | 1800×1055 (1330×1025) | 12.05 [12.03–12.41] | 67.2 [66.9–68.4] % | 61.7 % | 5.4 % | 58.7 % | 40.2 % | 55.5 [55.1–55.8] ms |
| QPSK | 지금 판 `c1a5de0` | 1800×1489 (1324×1459) | 9.59 [9.53–9.83] | 61.6 [61.1–62.0] % | 56.1 % | 5.5 % | 61.1 % | 39.9 % | 63.7 [63.1–64.6] ms |
| CW | 옛 판 | 1800×1055 | 20.00 [20.00–20.00] | 60.3 [60.0–60.5] % | 54.6 % | 5.5 % | 53.7 % | 48.8 [36.1–49.4] % | 30.1 [30.0–30.2] ms |
| CW | 지금 판 | 1800×1489 | 19.42 [19.21–19.44] | 71.0 [70.9–71.0] % | 65.4 % | 5.6 % | 60.7 % | 41.0 % | 36.6 [36.5–36.9] ms |

- 12개 조건 모두 손실·순서 오류·미확인 구간·형식 오류·연결 오류 0, 종료 코드 0. CPU-therm 47.0–50.5 °C, MAXN. 조건마다의 5번째·95번째 백분위수와 최솟값은 `pc-run-mod11/analysis-ab-run-025.txt`.
- 창 크기는 `window.png`의 크기, 히스토그램 칸의 크기는 같은 판을 `prof`로 띄운 기록(`run-024/smoke-prof`, `run-026/smoke2-old-prof`)의 값이다.
- 두 판의 그림은 같았다(같은 신호에서 제목의 σ가 0.1 % 안, 세로축 0–1800 무렵, `run-025/ab1-qpsk-*/window.png`).

창 크기 시험(`run-027`, 00:45:27–00:52:01, QPSK와 CW, 히스토그램만, 조건마다 30초 한 번): 옛 판을 창 크기만 지금 판과 같은 1800×1489로 키워(`rz`, 표시기 코드는 그대로) 띄웠다. 같은 회차에 옛 판과 지금 판을 그대로도 다시 쟀다.

| 조건 | 판, 창 | 히스토그램 칸 | 갱신률 중앙값 [5번째–95번째] (회/s), n | 표시기 CPU | Xorg | compton | 갱신 한 번의 CPU |
| --- | --- | --- | --- | --- | --- | --- | --- |
| QPSK `c-hist-qpsk-old` | 옛 판, 그대로(1800×1055) | 1330×1025 | 11.96 [11.80–12.37], 28 | 67.3 % | 58.7 % | 39.5 % | 56.3 ms |
| QPSK `rz1-hist-qpsk-old` | 옛 판, 창만 1800×1489 | 1330×1459 | 9.68 [9.32–9.96], 28 | 62.2 % | 62.0 % | 38.7 % | 64.3 ms |
| QPSK `rz2-hist-qpsk-old` | 옛 판, 창만 1800×1489 | 1330×1459 | 9.65 [9.18–9.95], 28 | 61.8 % | 61.8 % | 39.2 % | 64.0 ms |
| QPSK `c-hist-qpsk-new` | 지금 판, 그대로(1800×1489) | 1324×1459 | 9.67 [9.16–9.94], 27 | 62.2 % | 61.3 % | 39.8 % | 64.4 ms |
| CW `c-hist-cw-old` | 옛 판, 그대로(1800×1055) | 1330×1025 | 20.00 [19.99–20.02], 28 | 60.5 % | 54.6 % | 44.7 % | 30.2 ms |
| CW `rz-hist-cw-old` | 옛 판, 창만 1800×1489 | 1330×1459 | 19.69 [18.91–19.99], 28 | 71.5 % | 61.3 % | 44.3 % | 36.3 ms |

- 모든 조건에서 손실·오류 0, 종료 코드 0, CPU-therm 51.0–52.5 °C, MAXN. X 서버가 본 창은 옛 판 그대로 `1800x1055+2+29`, 지금 판과 `rz`는 `1800x1489+2+29`(`xwininfo.txt`). 창의 최소 크기(`minimumSizeHint`)는 옛 판 582×1055, 지금 판 582×1489(그래프 3개를 켜면 704×1489)였다(`prof.json`의 meta).
- `run-025`의 지금 판 QPSK 9.59 [9.53–9.83] (3번)과 CW 19.42, 갱신 한 번의 CPU 63.7 ms, 36.6 ms와 맞는다.

**판단(1)**: 히스토그램을 계산하고 그리는 코드의 퇴행은 아니다. M2의 9.60회/s와 `viewer-core` V1의 20회/s의 차이는 두 가지 조건 차이로 설명된다. (가) **신호**: V1은 톤, M2는 QPSK였다. 같은 옛 판에서도 QPSK는 12.0회/s(갱신 한 번 CPU 55–56 ms), CW는 20회/s(30 ms)다. (나) **창 크기**: 지금 판은 왼쪽 칸이 길어져(신호 정보 칸, 그래프 6개의 켜기, 측정값 10줄) 창의 최소 높이가 1055에서 1489가 됐고, 그래프 칸이 1.42배 넓어졌다. 옛 판의 창만 같은 크기로 키우면 지금 판과 같아진다(QPSK 9.65–9.68 대 9.67회/s, 갱신 한 번 CPU 64.0–64.3 대 64.4 ms). (나)는 지금 판의 화면 배치가 바뀐 결과이고, 창이 젯슨 화면보다 높아지는 결함이기도 하다(아래 "발견한 것" 8).

### (2), (3) 성상도만과 목표 조합의 갱신 한 번 (`run-027`, 지금 판, QPSK)

계측 없는 판(`plain`)과 계측한 판(`prof`)의 갱신률: 성상도만 9.34 → 9.46회/s, 목표 조합 5.63 → 5.46회/s, 히스토그램만 9.67 → 9.37회/s(−3 % 안팎). 아래는 `prof`의 값이다. 고른 갱신은 성상도만 262개, 목표 조합 146개(수신 시작 2초 뒤부터, 마지막 뺌). 단위 ms, 중앙값 / 95번째 백분위수.

| 나눈 것 | 성상도만 (칸 1324×1459) | 목표 조합 (스펙트럼 1324×725, 성상도·히스토그램 657×724) |
| --- | --- | --- |
| 갱신 간격(period) | 104.1 / 120.3 | 183.6 / 197.6 |
| 화면 스레드 CPU | 99.4 / 107.8 | 165.1 / 171.0 |
| 이벤트를 처리하지 않은 시간 | 0.4 / 1.2 | 1.5 / 2.2 |
| 계산: 스펙트럼(`spectrum_dbfs`) | – | 8.1 / 11.1 |
| 계산: 성상도(`_compute_constellation`, 거의 전부 `matched_symbols`) | 14.7 / 18.2 | 15.2 / 19.1 |
| 계산: 히스토그램(`histogram_iq`) | – | 4.0 / 5.9 |
| 계산: 수신 전력(`power_dbfs`) | 1.6 / 2.1 | 1.8 / 2.6 |
| 값 넣기: 성상도(`_draw_constellation`, 그중 2048점의 `ScatterPlotItem.setData`) | 53.8 / 59.4 (52.9 / 58.7) | 58.3 / 66.1 (57.5 / 65.4) |
| 값 넣기: 스펙트럼, 히스토그램(곡선 1.1 + 제목 1.4) | – | 0.7 / 0.9, 2.5 |
| 화면 그리기: 성상도 칸(`paintEvent`, 그중 점 `ScatterPlotItem.paint`) | 28.7 / 33.8 (23.8 / 28.6) | 29.1 / 35.2 (24.5 / 31.1) |
| 화면 그리기: 히스토그램 칸(갱신마다 2번 그림) | – | 27.3 / 32.8 |
| 화면 그리기: 스펙트럼 칸 | – | 7.3 / 7.9 |
| 장면 처리 이벤트(그리기와 창 내보내기, 벽시계) | 31.1 / 36.2 | 스펙트럼 11.1 / 14.0, 성상도 30.9 / 37.2, 히스토그램 39.4 / 45.8(두 번) |
| 표시기 CPU(화면 스레드), Xorg, compton(`/proc`, 계측 없는 판) | 99.7 % (94.4 %), 30.0 %, 73.0 % | 96.2 % (90.9 %), 36.1 %, 69.5 % |

- 성상도만은 표시기가 한 코어를 다 쓴다. 쉬는 시간이 거의 없어(0.4 ms) 갱신 간격 50 ms가 아니라 계산과 그리기가 갱신률을 정한다. 가장 큰 것은 점 2048개를 넣는 `ScatterPlotItem.setData`(53 ms)와 점을 그리는 `ScatterPlotItem.paint`(24 ms)로, 갱신 한 번 104 ms의 약 3/4이다. 정합 필터(`matched_symbols`)는 15 ms다.
- 목표 조합의 183.6 ms 중 성상도(계산 15 + 값 넣기 58 + 그리기 31)가 약 104 ms, 히스토그램(4 + 2.5 + 39)이 약 46 ms, 스펙트럼(8 + 0.7 + 11)이 약 20 ms다. 히스토그램 칸은 갱신마다 두 번 그려진다(까닭은 아래 "히스토그램 칸을 갱신마다 두 번 그리는 까닭").
- 원인마다의 줄일 후보와 예상 효과는 아래 "줄이는 후보"에 있다.

### (2)·(3)의 세부: 성상도 점 2048개가 비싼 까닭 (cProfile, 젯슨)

`cp-const`(젯슨, 합성 QPSK, 성상도만, 화면 스레드를 수신 시작 2초 뒤부터 cProfile로 잼): 갱신 260번, 27.43초(갱신 한 번 약 105.5 ms, 계측 없는 판의 107 ms와 비슷). 아래는 함수마다의 시간을 260으로 나눈 값(ms, 평균)이다. cProfile의 부하가 섞여 있어 절대값보다 나눔을 본다. 끝의 화면 저장(`save`, 한 번 0.338 s)은 셈에서 뺐다. 줄 번호는 pyqtgraph 0.10.0(젯슨의 `vendor/python3-pyqtgraph`, PC에 푼 같은 패키지 소스)의 `graphicsItems/ScatterPlotItem.py`다.

| 함수 | 자체 | 누적 | 하는 일 |
| --- | --- | --- | --- |
| `setData`(267줄) → `addPoints`(310줄) | – | 49.4 | 점 2048개의 레코드(물체 칸이 있는 구조 배열)를 만들고 아래 둘을 부른다 |
| `updateSpots`(549줄) | 7.0 | 39.3 | 점마다 도는 Python 반복(537줄 `for i, rec in enumerate(data)`)으로 크기와 스타일을 채운다 |
| `getSymbolCoords`(121줄) | 28.4 | 30.1 | 점마다 도는 Python 반복(128–129줄)으로 `(기호, 크기, id(pen), id(brush))` 열쇠를 만들어 그림 모음(아틀라스)의 칸을 찾는다. `id()` 호출이 1,064,960번(= 2048점 × 2 × 260) |
| `numpy.empty`(물체 칸이 있는 구조 배열) | 약 5.0 | – | 갱신마다 4번(1040번 / 260) |
| `GraphicsView.paintEvent`(성상도 칸 그리기 전체) | 1.3 | 30.3 | |
| `paint`(732줄, 731줄 `@debug.warnOnException`으로 감쌈) | 18.4 | 20.1 | 점마다 화면 좌표 `QRectF`를 만들고 `drawPixmap`을 2048번 부른다(`list(imap(p.drawPixmap, …))`). C에서 부르는 호출이라 그 시간이 `paint` 자체로 잡힌다 |
| `debug.py` 89줄 `w`(`paint`를 감싼 함수) | 5.0 | 25.1 | `paint`가 끝난 뒤 지역 변수(2048행 구조 배열 사본 등)를 버리는 시간이 여기에 잡힌 것으로 본다(추정) |
| 축 그림 재생(`QPicture.play`) | – | 2.7 | |
| 정합 필터(`matched_symbols`) | – | 12.8 | 그중 FFT(`cfftf` + `cfftb`) 약 9.6 |
| 수신 전력(`power_dbfs`) | – | 1.55 | |

- 표시기의 `_draw_constellation` 자체가 6.9 ms로 잡혔으나, 계측한 판(`p-const`)에서는 `setData` 밖이 약 0.9 ms였다. cProfile이 C에서 부른 호출의 시간을 부른 쪽에 붙인 것으로 본다.
- 결론: 점 2048개를 넣고 그리는 비용은 거의 다 pyqtgraph 0.10.0의 `ScatterPlotItem`이 점을 하나씩 다루는 Python 반복이다. 표시기는 설계대로 점 모양·색·크기를 하나로 고정했지만(`window.py` 310줄), 0.10.0은 그래도 점마다 열쇠를 만들고 그림을 따로 그린다. 그래서 값 넣기(53–58 ms)와 그리기(24–31 ms)는 점 수에 비례하고, 칸 크기와는 거의 상관없다(성상도만 1324×1459와 목표 조합 657×724의 값이 비슷함). 줄이려면 점 수를 줄이거나, 점을 하나씩 다루지 않는 그리기로 바꿔야 한다.

### 히스토그램 칸을 갱신마다 두 번 그리는 까닭

관찰(젯슨, 합성, `run-027`, 갱신 한 번당 횟수와 시간):

| 조건 | 장면 처리 이벤트(벽시계) | 칸 그리기 `paintEvent` | 축 그리기 `AxisItem.paint` | 축 눈금 계산 `generateDrawSpecs` | 자동 범위 `updateAutoRange` / 변환 `updateMatrix` |
| --- | --- | --- | --- | --- | --- |
| `p-hist-qpsk`(QPSK, 지금 판, 창 1489) | 2번, 92.8 ms | 2번, 44.6 ms | 4번, 21.9 ms | 1번, 3.6 ms | 2번, 4.9 ms / – |
| `cp-hist-qpsk`(같은 조건, cProfile, 갱신 262번) | – | 523번(2.0번) | 1046번(4.0번) | 262번(1.0번) | 523번(2.0번) / 262번(1.0번) |
| `p-hist-cw`(CW, 지금 판, 창 1489) | 1번, 36.4 ms | 1번, 20.7 ms | 2번, 10.2 ms | 0번 | 1번, 1.6 ms / – |
| `p-hist-qpsk-old`(QPSK, 옛 판 `833cb14`, 창 1055) | 2번, 70.2 ms | 2번, 37.4 ms | – | – | – |

까닭(코드의 줄):

1. 표시기(`sw/jetson/iq-viewer/iqviewer/window.py`, 커밋 `c1a5de0`): 335줄 `hist = pg.PlotWidget()`은 두 축이 자동 범위로 시작한다. 362줄(`_apply_scale`) `setXRange(-fs * 1.05, fs * 1.05, padding=0)`이 가로축만 고정해, **세로축(개수)은 자동 범위로 남는다**. 554–555줄 `self.c_hist_i.setData(...)`, `self.c_hist_q.setData(...)`가 갱신마다 곡선을 바꾼다. 옛 판(`833cb14`)도 같다(208줄, 235줄, 379–380줄).
2. pyqtgraph 0.10.0은 자동 범위를 그리기 직전으로 미룬다. `setData`가 부르는 `ViewBox.itemBoundsChanged`(`ViewBox.py` 1060–1064줄)는 `_autoRangeNeedsUpdate = True`로 표시하고 `update()`만 부른다.
3. 그리기 이벤트에서 `GraphicsView.paintEvent`(`widgets/GraphicsView.py` 152–154줄)가 먼저 `scene().prepareForPaint()`(`GraphicsScene.py` 112–117줄)를 부르고, `ViewBox.prepareForPaint`(`ViewBox.py` 294–300줄)가 `updateAutoRange()`(851–917줄)를 부른다. 개수의 최댓값이 바뀌었으면 `setRange`(914줄 → 473줄) → `updateViewRange`가 `sigYRangeChanged`를 내고 `self.update()`를 부르며 변환을 다시 하라고 표시한다(1581–1590줄). 세로축은 `AxisItem.linkedViewChanged`(484줄) → `AxisItem.setRange`(449–458줄)에서 `self.picture = None`, `self.update()`로 축 그림을 버린다. 이어서 `updateMatrix`(1600줄)가 변환을 바꾼다.
4. 이 `update()`들이 **그리기 이벤트 안에서** 불리므로, Qt는 지금 그리기를 마친 뒤 장면 처리 이벤트를 하나 더 받아 칸을 다시 그린다. 첫 그리기는 이미 새 범위로 그려지고(축 눈금 계산이 갱신마다 한 번뿐인 것이 근거), 두 번째 그리기에서 자동 범위를 다시 계산해도 범위가 같아 더 바뀌지 않는다(그래서 세 번째는 없다). 두 번째 그리기는 같은 그림을 다시 그린다.
5. CW(톤)는 갱신마다 개수가 같아 범위가 바뀌지 않으므로 한 번만 그린다. QPSK는 갱신마다 최댓값이 조금씩 달라 거의 매번 두 번 그린다. `viewer-core`의 V1(히스토그램만 초당 20회)은 톤이라 이 일이 드러나지 않았다(위 (1)).
6. 554–557줄의 제목 바꾸기(`setTitle`, 양 끝 비율)는 두 번 그리기와 상관없다. 갱신마다 1.2–1.4 ms와 배치 다시 계산(0.17 ms)이 든다.

판단: **의도한 동작이 아니다.** 설계는 그리기 횟수를 정하지 않았고 보이는 결과는 맞으므로(같은 데이터, 같은 범위) 기능 결함은 아니다. 갱신마다 히스토그램 칸을 한 번 더 헛되이 그리는 **성능 결함**이다. 표시기가 세로축을 자동 범위로 둔 것(335, 362줄)과 pyqtgraph 0.10.0이 자동 범위를 그리기 안에서 푸는 방식이 겹쳐 생긴다. 히스토그램만(QPSK, 창 1489)에서 갱신 한 번의 화면 스레드 CPU 60.6 ms 중 두 번의 그리기가 44.6 ms다. 고치는 방법은 아래 "줄이는 후보" 6이다.

### 그리는 방법 확인 (PC, pyqtgraph 0.10.0, 판이 젯슨과 다름, `pc-run-mod12`)

후보 (a)가 pyqtgraph 0.10.0으로 되는지 짧게 확인했다. **실행 위치는 PC, 입력은 합성**(난수 QPSK 2048점, σ 0.05, 갱신마다 새 점), 화면 없이(`QT_QPA_PLATFORM=offscreen`) 그렸다. **젯슨 결과가 아니다.** 같은 실행 안의 비율과 그림이 맞는지만 본다.

- 판: pyqtgraph 0.10.0(젯슨과 같은 `python3-pyqtgraph_0.10.0-1_all.deb`를 PC에 푼 소스, 위 "시험 대상과 환경"의 것, SHA-256 앞 12자리 `e1552298cc4a`), PyQt5 5.15.11, Qt 5.15.2, Python 3.12.10, numpy 2.5.5(PC 보조 환경). 젯슨은 PyQt5 5.10.1, Qt 5.9.5, Python 3.6.9, numpy 1.13.3이다.
- 0.10.0을 Python 3.12에서 돌리려고 스크립트 안에서만 다섯 가지를 메웠다: `time.clock`, `collections`의 ABC 이름, 맨 위 이름 `sip`, 그리고 실수를 받지 않는 `QColor.setAlpha`(0.10.0 `AxisItem.generateDrawSpecs` 885줄)와 `QAbstractSlider.setValue`(`PlotItem.showGrid`)에 정수로 바꿔 넘기기. 메우기 전에는 축을 그리다 난 예외로 PyQt5 5.15가 `qFatal`로 끝냈다(`probe_grab.py`, `probe_grab.log`). 젯슨의 Python 3.6은 실수를 받으므로 이 차이는 PC에만 있다.
- 스크립트 `check_pg010_dots.py`(SHA-256 앞 12자리 `75580fe169e1`), `probe_grab.py`(`9c006fb855d0`). 결과 `check_pg010_dots.json`, `check_pg010_dots.raw.txt`, 그림 `<방법>-<칸>.png`. 12-05 01:10–01:11에 돌렸고, 툴박스 설치 끝(01:09)과 가까워 PC 부하가 섞였을 수 있다. 바로 앞 실행(변형을 더하기 전, 결과는 덮어씀)에서는 657×724의 S 값 넣기 5.18 ms, 그리기 3.15 ms, 빈 칸 그리기 0.73 ms로 이번보다 10–30 % 짧았다(PC 부하에 따른 흔들림).
- 칸 설정은 표시기와 같다(축 이름 I·Q, 격자 alpha 0.3, 가로세로 같은 비율, ±1.5). 갱신 한 번은 값 넣기 한 번과 `QWidget.grab()`(칸 전체 그리기) 한 번이다. 준비 5번을 빼고 50번, 중앙값 / 95번째 백분위수(ms). "점 몫" = 값 넣기 + (그리기 − 빈 칸 그리기)의 중앙값. "청록 화소"는 마지막 그림에서 G > 100, B > 100, R < 80인 화소 수다.

| 방법 | 657×724 값 넣기 | 그리기 | 점 몫 | 청록 화소 | 1324×1459 값 넣기 | 그리기 | 점 몫 | 청록 화소 | 그림 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| E 빈 칸(축과 격자) | 0.000 / 0.001 | 1.10 / 1.25 | – | 0 | 0.002 / 0.002 | 4.91 / 6.86 | – | 0 | – |
| S 지금 방식(`ScatterPlotItem`, 크기 3, alpha 160) | 5.76 / 7.23 | 3.77 / 4.93 | 8.43 | 5,077 | 8.89 / 9.94 | 9.05 / 11.70 | 13.03 | 9,000 | 맞음 |
| Zr `PlotCurveItem` 하나, 점마다 길이 0인 선(`connect='pairs'`), 굵기 3, 둥근 끝 | 0.07 / 0.09 | 1.66 / 2.14 | – | 0 | 0.12 / 0.16 | 4.95 / 6.61 | – | 0 | 안 그려짐 |
| Zs 같음, 네모 끝 | 0.07 / 0.12 | 2.51 / 2.95 | – | 64,474 | 0.13 / 0.19 | 7.44 / 10.67 | – | 288,673 | 틀림(칸을 가로지르는 띠) |
| Er 둘째 점의 x를 1e-4(데이터 단위, 화면에서 0.1화소 미만) 옮긴 아주 짧은 선, 둥근 끝 | 0.14 / 0.21 | 4.66 / 6.36 | 3.70 | 5,200 | 0.16 / 0.22 | 10.62 / 13.87 | 5.87 | 10,051 | 맞음 |
| Es 같음, 네모 끝 | 0.10 / 0.14 | 2.08 / 2.81 | 1.08 | 5,934 | 0.15 / 0.18 | 6.64 / 8.55 | 1.88 | 12,944 | 맞음(3화소 네모) |
| P 새 항목(`GraphicsObject`)에서 `QPainter.drawPoints` 한 번, 둥근 끝, alpha 160 | 0.04 / 0.06 | 3.94 / 5.59 | 2.88 | 7,087 | 0.04 / 0.06 | 8.55 / 11.47 | 3.69 | 23,144 | 가로로 늘어난 점 |
| Po 같음, 불투명 | 0.03 / 0.06 | 3.22 / 5.42 | 2.15 | 7,087 | 0.05 / 0.06 | 7.63 / 10.81 | 2.77 | 23,144 | 가로로 늘어난 점 |
| D 밀도 그림(128×128 칸 개수를 `ImageItem`으로, 0은 투명) | 0.11 / 0.17 | 2.16 / 2.67 | 1.17 | 5,572 | 0.13 / 0.22 | 6.21 / 9.06 | 1.44 | 26,969 | 맞음(칸 무늬) |

- 0.10.0의 `PlotCurveItem`은 `connect='pairs'`를 받는다(`functions.arrayToQPath` 1324줄, 1383–1385줄). 점마다 선 하나를 만들어 경로 하나로 한 번에 그리는 방법은 0.10.0 API로 된다.
- **길이 0인 선은 PC의 Qt 5.15.2에서 틀리게 그려진다**(Zr는 아무것도 안 보이고, Zs는 칸을 가로지르는 띠). 둘째 점을 아주 조금 옮기면 맞게 그려진다(Er, Es). Qt의 `drawPoints`도 점을 사용자 좌표에서 1/63 길이의 선으로 그린다. 그래서 데이터 좌표에서 그린 P, Po는 점이 가로로 3–4화소 늘어났다. 화면 좌표로 바꿔 그려야 둥근 점이 된다. 젯슨의 Qt 5.9.5에서 같은지는 확인하지 않았다.
- 점 몫은 Es가 지금 방식의 약 13–14 %(657×724에서 1.08 대 8.43 ms, 1324×1459에서 1.88 대 13.03 ms)이고, D가 약 11–14 %, Er이 약 44–45 %, P·Po가 약 21–34 %다.
- ~~한 경로로 그리므로 겹친 점이 더 밝아지지 않는다(지금은 alpha 160인 점이 겹치면 밝아진다).~~ (3차) 틀렸다. 젯슨에서 같은 좌표를 두 번 그리면 밝아졌다(`run-031`, 아래 "발견한 것" 12). 이 PC 확인에서는 겹침을 보지 않았다. Es는 점이 원이 아니라 3화소 네모다.
- 젯슨 값으로 옮길 때의 비: 젯슨 `p-target`의 `ScatterPlotItem.setData` 57.5 ms와 `ScatterPlotItem.paint` 24.5 ms는 PC의 같은 방법(S, 657×724) 5.76 ms와 2.67 ms(그리기 − 빈 칸)의 약 10배, 9배다. 아래 표에서는 젯슨/PC 비를 7–12배로 잡았다(추정).

### 줄이는 후보 (추정, 젯슨에서 재지 않음)

기준(젯슨, 합성 QPSK, `run-027`): 목표 조합은 계측 없는 판(`c-target`) 5.63회/s, 계측한 판(`p-target`) 갱신 간격 183.6 ms(5.45회/s), 화면 스레드 CPU 165.1 ms, 간격 − CPU 약 18.5 ms(X를 기다리는 시간 등)다. 예상 회/s는 "줄인 ms만큼 `p-target`의 갱신 간격이 준다"고 보고 계산한 뒤 계측 부하(약 3 %, 5.63 / 5.45)를 더한 **단순 추정**이다. 화면 타이머(50 ms)보다 짧아질 수는 없다. 설계 줄 번호는 `viewer-mod/design.md`다.

| 원인 | 후보 | 예상 효과 | 설계가 정한 것을 바꾸는지 | 위험·부작용 |
| --- | --- | --- | --- | --- |
| 1. 성상도 값 넣기와 그리기: `ScatterPlotItem`이 점마다 도는 Python 반복. 값 넣기 57.5 ms, 점 그리기 24.5 ms(`p-target`), 성상도만 52.9, 23.8 ms(`p-const`) | (a) 2048점 그대로, 그리는 방법만 바꿈: `PlotCurveItem` 하나에 점마다 아주 짧은 선(둘째 점 x + 1e-4, `connect='pairs'`, 굵기 3, 네모 끝)을 넣고 경로 하나로 그림(위 Es) | 점 몫 82.0 → 약 8–13 ms(PC 점 몫 1.08 ms × 7–12). 목표 조합 약 9.0–9.4회/s. 성상도만은 갱신 한 번이 약 40–50 ms로 줄어 초당 20회(타이머 상한) 가까이 갈 것으로 봄 | 바꾸지 않음. 126줄 "성상도 점(2048개)은 갱신마다 `setData` 한 번으로 넣고 점 모양·색·크기를 하나로 고정"을 그대로 지킨다. 다만 점 모양이 원에서 3화소 네모로 바뀐다(사용자 확인) | 젯슨 Qt 5.9.5에서 그림이 맞는지 먼저 봐야 한다(길이 0인 선은 PC에서 틀림). ~~겹친 점이 더 밝아지지 않아 몰린 정도가 덜 보인다.~~ (3차: 틀림. 젯슨에서 겹친 점은 밝아졌다, "발견한 것" 12) 대안: 화면 좌표로 바꿔 `drawPoints` 한 번(P, PC 점 몫 2.2–2.9 ms, 새 클래스 약 30줄), 둥근 끝(Er, 3.7 ms) |
| 〃 | (b) 점 수를 줄임 | 점 몫이 점 수에 비례한다고 보면 1024점 −41 ms → 약 7.2회/s, 512점 −62 ms → 약 8.5회/s. 정합 필터 구간도 따라 줄이면 약 7.6, 9.3회/s | 바꿈(43–44줄 "최근 최대 2048심볼", 126줄 "성상도 점(2048개)") | 점 무리의 모양(잡음 퍼짐)을 덜 보여 준다. 혼자로는 10회/s에 못 미친다 |
| 〃 | (c) 성상도만 덜 자주 갱신(예: 4번에 1번, 그때만 계산) | 평균 −73 ms → 평균 약 9.3회/s. 성상도 자체는 약 2.3회/s. 갱신 간격이 86 ms 세 번, 184 ms 한 번으로 고르지 않다 | 바꿈(NFR-01을 그래프마다 다른 갱신률로 읽어야 한다. 126줄은 목표 조합 전체의 초당 10회다) | 끊겨 보인다. 조작 반영(1초 안)은 지킨다 |
| 〃 | (d) 밀도 그림(128×128 칸 개수를 `ImageItem`으로) | 점 몫 약 8–17 ms(PC 1.17–1.44 ms × 7–12, 칸 세기 약 0.5 ms 더함) → 약 8.7–9.4회/s. 젯슨에서 `ImageItem`은 싸다(M2 워터폴만 초당 20회, 63.7 %) | 바꿈(43–44줄 "(I, Q)를 점으로", 보이는 모양이 바뀐다) | 외딴 점이 덜 보인다. 칸 수, 색 범위처럼 새로 정할 값이 생긴다 |
| 2. 성상도 계산: 정합 필터 15.2 ms(그중 FFT 약 9.6 ms, `cp-const`) | 심볼 시점에서만 거름(200탭 × 2048심볼의 곱) | −약 10 ms(추정) → 지금 약 5.9회/s. 아래 묶음 A 뒤라면 +1회/s 안팎 | 바꿈(126줄 "정합 필터는 FFT로 한 번에 거른다 … 눈 다이어그램이 같은 결과를 쓴다") | 눈 다이어그램을 켜면 전체 출력이 여전히 필요해 계산 경로가 둘이 된다. FFT 판과 같은 값인지 시험해야 한다 |
| 3. 히스토그램 칸 두 번 그리기(위 "까닭"). 두 번 몫이 장면 이벤트 39.4 ms(CPU 31.3), 그리기 27.3 ms(`p-target`). 히스토그램만은 92.8 ms, 44.6 ms(`p-hist-qpsk`) | (ㄱ) `draw()`에서 `setData` 뒤에 자동 범위와 변환을 직접 푼다(`ViewBox.updateAutoRange()`, `updateMatrix()`). 또는 (ㄴ) 세로축 범위를 표시기가 정한다(늘 때만 넓히고 가끔 줄임) | 한 번 몫 −13–20 ms → 목표 조합 약 6.1–6.3회/s(혼자). 히스토그램만(QPSK, 창 1489)은 약 13–17회/s | (ㄱ) 바꾸지 않음(보이는 것이 같다). (ㄴ) 설계에 없는 표시 동작(세로축)을 새로 정한다(사용자 확인) | (ㄱ)은 pyqtgraph 내부 순서에 기대므로 정말 한 번만 그려지는지 젯슨에서 재야 한다. (ㄴ)은 세로축이 덜 흔들리는 대신 분포가 작을 때 납작해질 수 있다 |
| 4. 히스토그램 제목: 갱신마다 `setTitle` 1.2–1.4 ms와 배치 다시 계산 0.17 ms | 제목은 1초에 한 번만 바꿈 | −약 1.5 ms → +0.05회/s 안팎 | 바꾸지 않는 것으로 봄(`viewer-core/design.md` 92줄은 양 끝 비율을 보이라고만 하고 주기는 정하지 않음. 사용자 확인) | 양 끝 비율이 최대 1초 늦게 보인다 |
| 5. 창 높이(결함 8): 왼쪽 패널의 최소 높이 때문에 창이 1800×1489다. 화면은 1920×1080(`display.txt`, HDMI-0 60 Hz), 창은 `+2+29`에 놓여 아래 438줄이 화면 밖이다(`xwininfo.txt`). `viewer-core` 판은 1800×1055였다 | 왼쪽 패널의 최소 높이를 화면에 맞춘다(예: 측정값 묶음을 스크롤 영역에 넣거나 묶음을 접게 함). 창 높이를 약 1051(= 1080 − 29) 이하로. 아래 패널의 높이는 관측 못 함 | 히스토그램만은 측정값이 있다: 같은 옛 판이 1055에서 11.96회/s, 1489에서 9.65–9.68회/s(`run-027`, 갱신 한 번의 CPU 56.3 대 64.3 ms). 목표 조합은 −5–10 ms(추정) → 약 5.8–6.0회/s, 묶음 A의 다른 것과 함께면 +0.6–1.2회/s | 바꾸지 않음(`viewer-core/design.md` 26줄 "젯슨 HDMI 1920×1080 기준"에 맞추는 고침) | 스크롤해야 보이는 칸이 생길 수 있다. `viewer-core` 판(1055)도 `+2+29`에서는 아래 4줄이 화면 밖이다 |
| 6. Xorg·compton 부하: 목표 조합에서 Xorg 36.1 %, compton 69.5 %, 성상도만 30.0 %, 73.0 %(`c-target`, `c-const`의 `/proc`). 둘 다 다른 코어에서 돌고, 화면 스레드가 막는 쪽이다 | compton(합성 관리자, `compton --backend glx -b`) 끄기. **젯슨 환경 변경이라 후보로만 적는다** | 화면 스레드가 기다리는 몫(간격 − CPU: 목표 조합 18.5 ms, 성상도만 4.7 ms)이 상한 → 지금 약 5.6–6.2회/s. 재지 않음 | 설계 밖(환경). `~/jetson-study/` 밖을 바꾸므로 사용자 승인이 필요하다 | 이번 로그인에서만 끄기(프로세스 종료)는 compton이 ssh 계정과 같은 사용자로 돌면 `sudo`가 필요 없다(프로세스 주인은 관측 못 함). 다시 켠 뒤에도 꺼 두려면 띄우는 곳을 바꿔야 하는데, 시스템 자동 시작 파일(`/etc/xdg/` 아래)을 고치면 `sudo`가 필요하고 사용자 자동 시작(`~/.config/` 아래)으로 덮으면 필요 없다(어디서 띄우는지 확인 못 함). 화면 찢김 같은 표시 변화가 있을 수 있다 |

묶음(목표 조합, 계측 없는 판으로 고친 추정):

| 묶음 | 후보 | 예상 | 설계가 정한 것을 바꾸는지 |
| --- | --- | --- | --- |
| A | 1(a) + 3(ㄱ) + 4 + 5 | 약 10.8–13.2회/s(줄이는 몫 88–105 ms) | 바꾸지 않음(점 모양, 제목 주기만 사용자 확인) |
| B | A + 2 | 약 12–15회/s | 바꿈(정합 필터 계산 방법) |
| 혼자 쓰는 (b), (c), (d) | 1(b) 또는 1(c) 또는 1(d) | 7.2–9.4회/s | 바꿈 |

- 어느 묶음이든 추정은 줄인 몫이 그대로 간격에서 빠진다고 본 계산이다. X를 기다리는 시간(약 18.5 ms)이 그대로 남으면 위쪽 끝에는 못 미칠 수 있다. 고친 뒤 젯슨에서 M1–M3을 다시 재야 판정할 수 있다.
- 어느 것을 할지는 설계 결정이다. "2차의 가정과 질문" Q1에 선택지로 적었다(사용자에게 물음).

## 3차: 구현 질문 Q2 A에 따른 고침과 다시 재기 (12-05)

구현 질문 Q2에 사용자가 A(그리는 방법만 고침)를 골랐다(12-05 01:33). 고침, 단위 시험, 고장 낸 사본, 젯슨 화면 점검(`run-030`–`run-036`, `pc-run-mod13`–`pc-run-mod15`)은 보조 작업이 01:35–02:27에 했고, 이 기록에 옮기기 전에 세션이 끊겼다. 주 세션이 08:35부터 그 결과 파일을 읽어 이 절을 썼다. 주 세션은 고친 코드로 젯슨 단위 시험(`run-037`, 08:37–08:38)을 한 뒤 그 코드를 커밋(`bee4d5e`, 08:38:49)하고 측정 M1–M3(`run-038`), 통합 시험(`run-039`)을 다시 했다. `run-037`과 보조 작업의 회차(`run-030`–`run-036`, `pc-run-mod14`, `pc-run-mod15`)는 커밋 `4af951d` 위의 커밋하지 않은 변경에서 돌았다. 쓴 파일이 `bee4d5e`와 같다는 것은 해시로 보였다(`run-036`, `pc-run-mod15`, `run-038`은 `bee4d5e`와 같고, `run-032`는 README만 다르다. `run-037`은 아래 "단위 시험"). 실행 위치는 회차마다 적었다. 입력은 모두 **합성**이다.

### 대상, 환경, 방법

| 항목 | 내용 |
| --- | --- |
| 소스 | 커밋 `bee4d5e`(12-05 08:39, 측정 전에 커밋. `jetson-run` 절차. 3.4 승인 전이다). `c1a5de0` 뒤로 `sw/`에서 바뀐 파일은 `sw/jetson/iq-viewer`의 5개(`README.md`, `view.py`, `window.py`, `test_view.py`, `test_window.py`)뿐이다. 측정 전(08:39)에 젯슨의 `sw/jetson/iq-viewer`(13개), `sw/shared/sdrp`(6개), `sw/shared/test-vectors`(11개)가 `git archive bee4d5e`의 파일과 SHA-256으로 같았다(30개). 회차마다 젯슨에서 만든 목록(`run-038/source.sha256`)도 `bee4d5e`와 같다 |
| 젯슨 | Jetson Nano 2GB, L4T R32.7.1, Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1(Qt 5.9.5), pyqtgraph 0.10.0(사용자 폴더에 푼 것), MAXN. 사전 확인(08:37): available 1240 MB, 스왑 0, 시각은 PC와 1초 안(젯슨 08:37:15, PC 08:37:16, NTP 동기). 콘솔에서 봤고 결과 파일은 없다(`run-037/free-before.txt`(08:37:38)는 available 1241 MB, 스왑 0) |
| PC | Python 3.12.10(numpy 2.5.2, PyQt5 없음), MATLAB R2026b Update 1(SG). 측정과 통합 시험 전에 다른 MATLAB 프로세스가 없음을 PowerShell `Get-Process`로 확인했다(08:38:40, 08:48:15. 콘솔에서 봤고 결과 파일은 없다) |
| 측정의 방법 | 2차(`run-023`)와 같다. 진행 스크립트, SG 조작, 조건 11개, 분석(`pc-run-mod10/analyze.py`)이 같다. 분석 스크립트는 2차 때처럼 끝의 `measure-*.txt`를 조건 폴더로 읽으려다 멈추지만, 조건 값은 그 전에 모두 나온다(`pc-run-mod13/analysis-measure-run-038.txt`) |
| 스크립트(저장소 밖) | 측정: `output/pc-run-mod13/`의 `driver.py`(`67f2b0925f8d`), `sg_control.m`, `jetson/`(08:39에 `pc-run-mod12`에서 복사, 해시 같음). 통합 시험: `output/pc-run-mod16/`(같은 복사에서 `jetson/scenario.py`의 한 줄만 고침, `567dd75cf59b`. 원본 `03a8eb6301e1`). 고친 줄은 그린 성상도 점 수를 읽는 곳이다: 예전 `len(win.c_const.data)`(`ScatterPlotItem`의 점 배열)를 `len(xData) // 2`로 바꿨다(새 방식은 점마다 좌표 2개). 심볼 값은 계산 결과에서 읽으므로 고치지 않았다 |
| 시계(젯슨 − PC) | `run-038` 앞 +0.061 s(왕복 7.5 ms), 뒤 +0.033 s(3.2 ms). `run-039` 앞 +0.0306 s(8.1 ms), 뒤 +0.0304 s(7.1 ms), 평균 +0.0305 s로 보정 |

`pc-run-mod13`은 보조 작업이 점검 스크립트(`check_dots.py` 등)를 둔 폴더였다. 주 세션이 측정 스크립트를 이 폴더에 복사할 때 같은 이름의 파일(`driver.py`, `sg_control.m`, `jetson/`의 8개)이 그 전에 있었는지는 확인하지 못했다. 파일 날짜로 보면 보조 작업은 이 이름의 파일을 만들지 않았다. 이 복사로 `jetson/`에 있던 점검 스크립트 3개(`check_dots.py`, `check_window.py`, `panel_height.py`)도 `run-038`로 옮겨졌다(11개). 측정에서 실행되지는 않았다.

### 회차

| 회차 | 시각(젯슨) | 한 사람 | 내용 |
| --- | --- | --- | --- |
| `run-030`, `run-031` | 01:52–01:53, 02:00 | 보조 작업 | 성상도 점이 젯슨 화면에서 맞게 그려지는지(아래) |
| `run-032` | 02:12–02:13 | 보조 작업 | 젯슨 단위 시험(README를 고치기 전 판) |
| `run-033` | 02:16–02:18 | 보조 작업 | 고장 낸 사본 7개(창 시험) |
| `run-034`, `run-035` | 02:21–02:23 | 보조 작업 | 예전 판과 새 판의 창 점검, 왼쪽 칸 높이 |
| `run-036` | 02:25 | 보조 작업 | 젯슨 단위 시험(`bee4d5e`와 같은 파일) |
| `pc-run-mod14`, `pc-run-mod15` | 02:14–02:16, 02:24(PC 시계) | 보조 작업 | PC의 고장 낸 사본 4개, PC 단위 시험 |
| `run-037` | 08:37–08:38 | 주 세션 | 젯슨 단위 시험 |
| `run-038` | 08:39:35–08:46:55 | 주 세션 | 측정 M1–M3(조건 11개 모두 끝남) |
| `run-039` | 08:48:34–08:50:14 | 주 세션 | 통합 시험(2차와 같은 9개 항목) |
| `run-048` | 10:56:43–10:58:51 | 주 세션 | M1 다시: 측정값 묶음이 보이게 스크롤한 상태(판정)와 스크롤하지 않은 상태(견줌). 아래 "M1 다시" |

### 고친 것

| 고친 것 | 코드 | 새 시험 |
| --- | --- | --- |
| 1. 성상도 점을 경로 하나로 | `view.constellation_pairs`: 점마다 I를 `CONSTELLATION_STUB`(1e-8, 데이터 단위)만큼 옮긴 아주 짧은 선. float32에 더하면 길이가 0이 될 수 있어 float64로 바꾼 뒤 더한다. `window`: `PlotCurveItem(connect="pairs", antialias=False)`, 펜 굵기 3, 네모 끝, 색 (0, 255, 255, 160). 지울 때는 빈 자료를 넣는다(0.10의 `clear()`는 다시 그리기를 요청하지 않음) | `test_constellation_pairs`(PC), `test_constellation_dots_are_small_squares`(창) |
| 2. 히스토그램을 갱신마다 한 번 그리기 | 값을 넣은 뒤 `ViewBox.prepareForPaint()`로 자동 범위와 좌표 변환을 그리기 전에 푼다 | `test_histogram_paints_once_per_refresh`(창) |
| 3. 히스토그램 제목은 1초에 한 번 | `view.Every`, `HIST_TITLE_S` = 1.0. [시작] 때 처음부터 | `test_every`(PC), `test_histogram_title_once_per_second`(창) |
| 4. 창 높이를 화면에 맞춤(결함 8) | 왼쪽 칸을 `QScrollArea`에 넣음(가로 막대 없음, 세로 막대 폭만큼 넓게). 처음 크기는 `view.fit_window_size((1800, 1000), 화면의 사용 영역, 창 테두리 (4, 31))` | `test_fit_window_size`(PC), `test_window_fits_jetson_screen`(창) |
| 5. 상태 칸 셋째 줄 잘림(아래 "발견한 것" 5) | 4의 스크롤 영역이 칸 폭에 맞는 높이를 준다 | `test_status_label_not_clipped`(창) |
| 6. 2 MS/s 이상의 RF 눈금(아래 "발견한 것" 7) | `RfAxis`에서 축 이름을 붙이기 전에 `enableAutoSIPrefix(False)` | `test_rf_axis_ticks_each_rate`(창) |

시험 수는 `test_view` 36 → 39개, `test_window` 11 → 17개, 모두 132 → 141개다. 표시기 `README.md`의 시험 수와 창 설명도 고쳤다.

### 단위 시험

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| 표시기 141개, PC | PC(Python 3.12.10, numpy 2.5.2, PyQt5 없음). `pc-run-mod15`(02:24, 보조 작업). 파일 13개의 해시가 `bee4d5e`와 같다 | 창 시험 17개 말고 모두 통과 | 124개 통과, 17개 건너뜀(27.9초), 종료 코드 0 | 통과 | 창 시험은 PyQt5가 없어 건너뛴다. 주 세션이 08:36 무렵 같은 명령으로 다시 돌려 같았다(콘솔만, 결과 폴더 없음). 판정에는 `pc-run-mod15`만 쓴다 |
| 표시기 141개, 젯슨 | 젯슨(위 환경), `QT_QPA_PLATFORM=offscreen`, pyqtgraph 폴더를 `PYTHONPATH`에. `run-036`(02:25, 파일 13개가 `bee4d5e`와 같음), `run-037`(08:37–08:38, 커밋 전. `run-037/commit.txt`는 `4af951d`이고 `uncommitted.txt`에 표시기 파일 5개의 변경이 있다. 옮긴 24개(표시기 13개, 시험 벡터 11개)가 PC와 같았다는 것은 콘솔에서만 봤고, 결과 폴더에 실행 명령과 해시 목록이 없다. 이 파일이 `bee4d5e`와 같다는 것은, 그 뒤 젯슨의 코드를 다시 옮기지 않고 만든 `run-038/source.sha256`(08:39:35, 30개)으로 확인했다) | 141개 통과(창 시험 17개 포함) | 두 회차 모두 141개 통과, 0개 건너뜀(33.4초), 종료 코드 0 | 통과 | `run-032`(02:12, README를 고치기 전 판. 나머지 12개 파일은 같음)도 141개 통과 |

### 시험이 실패할 수 있는지 (고장 낸 사본 11개)

방법은 위 "시험이 실패할 수 있는지"와 같다. 고친 곳마다 사본을 만들어 한 줄만 바꿨다(`pc-run-mod13/mutants_q2.py`, 보조 작업). 주 세션이 08:55 무렵 사본마다 `bee4d5e`와 비교해 `README.md`를 빼면 꼭 한 줄만 다름을 확인했다.

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| `m25-pairs-zero-length` | 짧은 선의 길이를 0으로. PC(`pc-run-mod14`, 141개 중) | `test_constellation_pairs` 실패, 그 밖의 시험은 통과 | `test_constellation_pairs`만 실패 | 잡힘 | |
| `m26-pairs-float32` | float64로 바꾸지 않음. PC | `test_constellation_pairs` 실패, 그 밖의 시험은 통과 | `test_constellation_pairs`만 실패 | 잡힘 | |
| `m27-fit-ignores-frame` | 창 테두리를 빼지 않음. PC | `test_fit_window_size` 실패, 그 밖의 시험은 통과 | `test_fit_window_size`만 실패 | 잡힘 | |
| `m28-every-always-due` | 늘 참. PC | `test_every` 실패, 그 밖의 시험은 통과 | `test_every`만 실패 | 잡힘 | |
| `w05-const-connect-all` | `connect="all"`(점을 모두 이음). 젯슨(`run-033`, 창 시험 17개 중) | `test_constellation_dots_are_small_squares` 실패, 그 밖의 시험은 통과 | `test_constellation_dots_are_small_squares`만 실패 | 잡힘 | |
| `w06-const-zero-length` | 성상도에 길이 0을 넘김. 젯슨 | `test_constellation_dots_are_small_squares` 실패, 그 밖의 시험은 통과 | `test_constellation_dots_are_small_squares`만 실패 | 잡힘 | |
| `w07-hist-range-at-paint` | `prepareForPaint()`를 뺌. 젯슨 | `test_histogram_paints_once_per_refresh` 실패, 그 밖의 시험은 통과 | `test_histogram_paints_once_per_refresh`만 실패 | 잡힘 | |
| `w08-hist-title-every-refresh` | 제목을 갱신마다. 젯슨 | `test_histogram_title_once_per_second` 실패, 그 밖의 시험은 통과 | `test_histogram_title_once_per_second`만 실패 | 잡힘 | |
| `w09-rf-axis-si-prefix-on` | 자동 SI 배율을 켜 둠. 젯슨 | `test_rf_axis_ticks_each_rate` 실패, 그 밖의 시험은 통과 | `test_rf_axis_ticks_each_rate`만 실패 | 잡힘 | |
| `w10-panel-no-scroll` | 스크롤 영역 없이. 젯슨 | `test_status_label_not_clipped`, `test_window_fits_jetson_screen` 실패, 그 밖의 시험은 통과 | `test_status_label_not_clipped`, `test_window_fits_jetson_screen`만 실패 | 잡힘 | |
| `w11-initial-size-fixed` | 처음 크기를 1800×1000으로 고정. 젯슨 | `test_window_fits_jetson_screen` 실패, 그 밖의 시험은 통과 | `test_window_fits_jetson_screen`만 실패 | 잡힘 | |

11개 모두 기대한 시험이 실패했고, 기대하지 않은 시험은 실패하지 않았다(`pc-run-mod14/summary-pc.txt`, `summary-jetson.txt`).

### 성상도 점이 젯슨에서 맞게 그려지는지 (`run-030`, `run-031`, 젯슨 화면)

위 "그리는 방법 확인"(PC, Qt 5.15.2)에서 확인하지 못한 것을 젯슨의 Qt 5.9.5에서 봤다. 실행 위치는 **젯슨**(`DISPLAY=:0`, 실제 화면), 입력은 합성(격자 13 × 13 = 169점, ±1.2를 0.2 간격. 그림만 보는 QPSK 2048점)이다. 스크립트는 `check_dots.py`(결과 폴더에 사본)다. 칸 설정은 표시기의 성상도와 같다. 판정: 점마다 예상 위치 둘레 13 × 13화소에서 청록 화소(G > 100, B > 100, R < 80)가 9–16개, 가로·세로 3–4칸이고, 점 둘레 밖에 청록이 없으면 맞음. 축소 보기는 점들이 놓일 사각형 밖에 청록이 없는지만 본다. 그리기 시간은 재지 않았다.

| 방법 | ±1.5(657×724, 1000×1000) | 10배 축소 | 확대 100, 1000, 1만, 10만 배(1000×1000) | 축소 1000, 1만, 10만 배 | 같은 좌표 두 번(dup) |
| --- | --- | --- | --- | --- | --- |
| S 예전 방식(`ScatterPlotItem`, 크기 3, 원) | 점마다 2 × 2(4화소) | 맞음 | 2 × 2 | – | 4 × 4, 겹친 곳이 밝아짐 |
| Z 길이 0인 선, 네모 끝 | **틀림**: 13 × 3 띠, 점 둘레 밖 청록 16,731화소(657×724) | 틀림 | 틀림 | 1000, 1만 배 맞음, 10만 배 아무것도 안 보임 | 틀림 |
| E 1e-4 | 맞음(3 × 3) | 맞음 | 모두 틀림(6–9칸으로 가로로 늘어남) | – | – |
| E 1e-6 | 맞음 | 맞음 | 100, 1000배 맞음. 1만, 10만 배 늘어남(6, 9칸) | – | – |
| E 1e-7 | 맞음 | 맞음 | 1만 배까지 맞음. 10만 배 6칸 | – | – |
| **E 1e-8(코드가 쓰는 값)** | 맞음(3 × 3) | 맞음 | 모두 맞음(10만 배 4 × 3) | 모두 맞음 | 3 × 3, 겹친 곳이 밝아짐 |
| E 1e-9 | 맞음 | 맞음 | 모두 맞음(3 × 3) | 모두 맞음 | 3 × 3, 겹친 곳이 밝아짐 |

- 젯슨의 Qt 5.9.5도 PC(Qt 5.15.2)처럼 길이 0인 선을 틀리게 그린다(Z). 둘째 점을 1e-8, 1e-9 옮기면 모든 보기에서 맞다. 코드는 1e-8을 쓴다. 1e-9 대신 1e-8을 고른 까닭은 보조 작업의 기록에 없다.
- S의 2 × 2는 이 판정 기준(3–4칸)에 맞지 않지만 예전 방식이 실제로 그린 모양이다.
- **겹친 점은 밝아진다.** 위 "그리는 방법 확인"과 구현 질문 Q2의 선택지 A에는 "한 경로로 그리므로 겹친 점이 더 밝아지지 않는다"고 적었다. 젯슨에서 같은 좌표를 두 번 그리면(dup) 청록 값이 한 번일 때 160에서 220으로 밝아졌다. alpha 160을 두 번 겹친 값(약 220)과 맞다. 표시기 창에서 QPSK 2048점을 그린 그림(`run-034`)에도 160, 220, 242, 255가 나왔다. 예전 방식과 같은 성질이고, 코드 주석도 "겹치면 밝아짐"이다. PC에서는 dup을 보지 않았다.

판정에 쓴 것만 여섯 칸으로 다시 적는다. 위 표의 "–"는 하지 않은 것이다.

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| 점 모양(코드가 쓰는 E 1e-8) | 젯슨 화면, 격자 169점. ±1.5(657×724, 1000×1000), 10배 축소, 확대 100–10만 배, 축소 1000–10만 배 | 점마다 가로·세로 3–4칸(청록 9–16화소), 점 둘레 밖에 청록 없음 | 모든 보기에서 맞음(±1.5에서 3 × 3, 10만 배 확대에서 4 × 3) | 통과 | 길이 0인 선(Z)은 틀리게 그려져 코드는 길이 0을 쓰지 않는다(고장 낸 사본 `w06`이 잡음) |
| 겹친 점 | 같은 좌표에 두 번(dup) | 구현 질문 Q2 선택지 A에 적은 대로 밝아지지 않음 | 청록 160 → 220(밝아짐) | 예상과 다름 | 선택지 A의 기술이 틀렸다("발견한 것" 12). 예전 방식(S)도 밝아졌다. 점 모양은 승인 때 확인 |

### 창 점검 (`run-034`, `run-035`, 젯슨 화면, 예전 판과 견줌)

실행 위치는 **젯슨**(`DISPLAY=:0`), 입력은 합성(가짜 보드가 스냅숏마다 다른 잡음의 QPSK를 돌려줌)이다. 같은 스크립트(`check_window.py`)로 예전 판(`c1a5de0`, 결과 폴더의 `old/`)과 새 판(그때 젯슨의 `~/jetson-study/sw/jetson/iq-viewer`. 앞뒤 회차 `run-032`, `run-036`의 해시 목록에서 코드 파일 12개가 `bee4d5e`와 같음)을 차례로 띄웠다. 갱신률은 첫 1.5초를 뺀 6초 동안의 짧은 동작 확인이라 측정이 아니다(측정은 아래 `run-038`).

| 항목 | 예전 판(`c1a5de0`) | 새 판 |
| --- | --- | --- |
| 히스토그램만: 갱신, 히스토그램 칸 그리기, 갱신당 그리기, 회/s | 62, 124, 2.0, 9.78 | 126, 126, 1.0, 20.0 |
| 목표 조합(스펙트럼, 성상도, 히스토그램): 같은 값 | 42, 84, 2.0, 6.54 | 110, 110, 1.0, 18.86 |
| 창(기본 그래프 3개): X 서버가 본 크기와 위치, 최소 크기 | 1800×1489+2+29, 최소 704×1489. 작업 영역(1920×1054) 밖으로 나감 | 1800×1000+60+40, 최소 733×264. 테두리 포함 작업 영역 안 |
| 창(그래프 6개) | 같음(밖으로 나감) | 1800×1000, 최소 733×508. 작업 영역 안 |
| 상태 칸(설정 거부로 세 줄): 칸 높이, 필요한 높이 | 55, 60(3.16줄) → 셋째 줄이 잘림 | 60, 60. 그림(`new-status-group.png`)에서 셋째 줄이 다 보임 |
| 스펙트럼 가로축, 2 MS/s | 눈금 "915.000000", "914.000000", 축 이름에 "(x1e+06)" | "915", "914", "916", 축 이름 그대로. 0.25, 0.5, 1 MS/s는 두 판이 같음 |
| 성상도(목표 조합, 받은 IQ 2048점) | 청록 7,245화소 | 6,393화소. 많이 나온 색 160, 220, 242, 255 |

- 새 판의 왼쪽 칸(`run-035`): 칸 436 × 1459, 보이는 부분 436 × 970, 측정값 묶음 y 1074–1444, 상태 칸 y 1118, 세로 막대 최대 489. **측정값 묶음(상태, 그리기 횟수 등)은 왼쪽 칸을 스크롤해야 보인다**(아래 "발견한 것" 10).
- 히스토그램을 갱신마다 두 번 그리던 것(위 "히스토그램 칸을 갱신마다 두 번 그리는 까닭")이 젯슨에서 한 번이 됐다. 아래 "확인하지 못한 것"의 (원인 찾기) 히스토그램 항목(고치는 방법 (ㄱ))에 대한 답이다.

판정에 쓴 것만 여섯 칸으로 다시 적는다. 갱신률은 6초 동안의 짧은 동작 확인이라 판정에 쓰지 않는다.

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| 히스토그램 한 번 그리기(고친 것 2) | 히스토그램만, 그다음 목표 조합. 젯슨 화면 | 갱신당 히스토그램 칸 그리기 1번 | 두 조건 모두 1.0번(예전 판 2.0번) | 통과 | |
| 창이 화면 안(고친 것 4, 결함 8) | 기본 그래프 3개, 그래프 6개 | 테두리를 포함해 작업 영역(1920×1054) 안 | 1800×1000+60+40, 최소 733×264(6개는 733×508) | 통과 | 예전 판은 1800×1489로 화면 밖으로 나감 |
| 상태 칸 셋째 줄(고친 것 5) | 설정 거부로 세 줄 | 셋째 줄이 잘리지 않음 | 칸 높이 60, 필요한 높이 60. 그림에서 셋째 줄이 다 보임 | 통과 | 예전 판은 55 / 60 |
| RF 눈금(고친 것 6) | 2 MS/s | 눈금이 "915"처럼 나오고 축 이름에 배율이 붙지 않음 | "915", "914", "916", 축 이름 그대로 | 통과 | 0.25, 0.5, 1 MS/s는 두 판이 같음 |
| 측정값 묶음의 위치 | 새 판의 왼쪽 칸(`run-035`) | 기준 없음(기록) | 보이는 높이 970, 묶음 y 1074–1444. 스크롤해야 보임 | 기록 | "발견한 것" 10 |

### 측정 M1–M3 다시 재기 (`run-038`, 젯슨 표시기 + PC SG, 합성)

공통 조건은 2차(`run-023`)와 같고, 판정은 위 "2차의 가정과 질문"의 가정 1–3, 6에 기댄다. 조건 11개 모두 종료 코드 0, 정상 정지, 접속 1번, 손실·순서 오류·미확인 구간·형식 오류·연결 오류 0. 전원 모드 MAXN.

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| M1 갱신률 (NFR-01) | `m1-target-1m`, 60초. 스펙트럼·성상도(심볼률 100,000, sps 10)·히스토그램·측정값(기본 그래프). **측정값 묶음은 왼쪽 칸의 스크롤 아래에 있어 화면에 보이지 않았다**(측정 명령은 스크롤하지 않음. `run-035`: 보이는 높이 970, 묶음 y 1074–1444. `window.png`에도 없음) | 초당 그린 횟수의 중앙값과 5번째 백분위수가 모두 10 이상(첫 1초 제외) | n = 56, 중앙값 14.13, 5번째 백분위수 13.37, 최솟값 12.71회/s(95번째 14.34). 표시기 CPU(`/proc`) 평균 92.8 %(1초 구간 n = 59, 중앙값 92.9 %, 95번째 94.9 %). CPU 43.5–46.0 °C(`tegrastats`) | 기록(측정값 묶음이 화면 밖이라 설계 조건과 다름. M1 판정은 `run-048`) | 고치기 전 5.67 / 5.44(`run-023`). 갱신 한 번의 표시기 CPU는 약 170 ms에서 약 66 ms가 됐다. Q2의 추정(10.8–13.2회/s)보다 높다. 고친 네 가지가 함께 들어가 몫을 나누지 않았다. 코드를 고치지 않은 눈 다이어그램도 17.09에서 상한 20회/s가 됐으므로 창이 작아진 몫이 있는 것으로 본다(추정. 두 회차 사이에 재부팅이 있었고 온도와 available도 달라 나누어 재지 않음). 설계의 조건(측정값을 켠 상태)에 맞춰 측정값 묶음이 보이게 스크롤한 상태로 다시 쟀고 통과했다(13.53회/s, 아래 "M1 다시", `run-048`) |
| M2 그래프별 부담 | 2차와 같은 조건 10개. 각 30초 | 기록만. 모두 켠 상태가 초당 10회 아래면 기록하고 알림 | 아래 표. 하나씩 켠 6개는 모두 갱신 간격의 상한(20회/s)에 닿았다. **6개 모두 켠 상태는 중앙값 9.37회/s(5번째 백분위수 9.17)로 10 아래**. sps 1000 목표 조합은 7.37회/s | 기록(10 아래를 알림) | 6개 모두는 고치기 전 4.64. sps 1000은 아래 표 밑 |
| M3 최대 RSS (NFR-06) | M1과 M2의 조건 11개 | 표시기 RSS 200 MB 이하 | 107.2–120.9 MB(가장 큰 것은 sps 1000 성상도만). 표시기 요약의 최대 RSS(`getrusage`). `/proc`의 VmHWM(1초 표본)의 최대도 120.9 MB | 통과 | 고치기 전 116.6–127.4 MB. 통합 시험 세션(`run-039`, 약 1분 40초)은 125.7 MB |
| M3 스왑 (NFR-06) | `free -m`과 `/proc/vmstat`를 측정 시작 전과 끝에. 조건마다 앞뒤에도 | 스왑이 늘지 않음 | 시작 전(08:39:35): 사용 810 MB, available 1242 MB, 스왑 사용 0 / 5081 MB, pswpin 0, pswpout 0. 끝(08:46:55): 사용 810 MB, available 1241 MB, 스왑 0, pswpin 0, pswpout 0. 조건마다 앞뒤도 모두 스왑 0 → 0 MB, pswpin·pswpout 0 → 0 | 통과 | 2차와 달리 측정 전체 끝의 기록이 있다. pswpin·pswpout은 부팅(00:01 무렵) 뒤 누적이라 그동안 스왑 입출력이 한 번도 없었다 |

| 조건 | 켠 그래프 | 샘플률, 심볼률(sps) | n | 중앙값 (회/s) | 5번째 | 95번째 | 최솟값 | 표시기 CPU(`/proc`) 평균 | 네 코어 평균(`tegrastats`) 중앙값 | 최대 RSS (MB), VmHWM (MB) | 고치기 전 중앙값 / 표시기 CPU |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `m1-target-1m`(M1) | 스펙트럼, 성상도, 히스토그램 | 1 MS/s, 100,000(10) | 56 | 14.13 | 13.37 | 14.34 | 12.71 | 92.8 % | 42.2 % | 112.7, 112.7 | 5.67 / 96.4 % |
| `m2-spectrum` | 스펙트럼 | 1 MS/s, 100,000(10) | 28 | 20.00 | 19.90 | 20.10 | 19.89 | 52.2 % | 26.8 % | 107.9, 102.4 | 20.00 / 58.4 % |
| `m2-waterfall` | 워터폴 | 1 MS/s, 100,000(10) | 28 | 20.00 | 19.97 | 20.01 | 19.83 | 56.9 % | 30.5 % | 113.0, 113.0 | 20.00 / 63.7 % |
| `m2-constellation` | 성상도 | 1 MS/s, 100,000(10) | 28 | 20.00 | 19.99 | 20.01 | 19.98 | 56.7 % | 23.8 % | 110.5, 110.5 | 9.84 / 99.8 % |
| `m2-eye` | 눈 | 1 MS/s, 100,000(10) | 28 | 20.00 | 19.93 | 20.06 | 19.93 | 94.0 % | 37.5 % | 112.4, 107.4 | 17.09 / 93.1 % |
| `m2-histogram` | 히스토그램 | 1 MS/s, 100,000(10) | 29 | 20.00 | 19.98 | 20.02 | 19.67 | 70.4 % | 33.8 % | 110.1, 110.1 | 9.60 / 61.7 % |
| `m2-time` | 시간 파형 | 1 MS/s, 100,000(10) | 28 | 20.00 | 19.99 | 20.01 | 19.99 | 46.0 % | 28.0 % | 107.2, 107.2 | 20.00 / 56.5 % |
| `m2-all` | 6개 모두 | 1 MS/s, 100,000(10) | 27 | 9.37 | 9.17 | 9.59 | 9.08 | 99.9 % | 47.8 % | 120.2, 113.3 | 4.64 / 96.4 % |
| `m2-target-2m` | 스펙트럼, 성상도, 히스토그램 | 2 MS/s, 100,000(20) | 28 | 10.13 | 9.85 | 10.42 | 9.80 | 106.0 % | 42.1 % | 112.6, 112.6 | 5.00 / 100.8 % |
| `m2-target-sps1000` | 스펙트럼, 성상도, 히스토그램 | 1 MS/s, 1,000(1000) | 26 | 7.37 | 6.95 | 7.50 | 6.85 | 102.5 % | 34.5 % | 119.2, 119.2 | 5.02 / 97.6 % |
| `m2-constellation-sps1000` | 성상도 | 1 MS/s, 1,000(1000) | 27 | 10.36 | 9.32 | 10.56 | 9.30 | 104.2 % | 33.0 % | 120.9, 120.9 | 8.12 / 99.2 %(`run-029`) |

- n은 첫 구간을 뺀 1초 구간 수다. 표시기 CPU, 네 코어 평균, 최대 RSS, VmHWM을 구하는 방법은 2차와 같다. 조건마다의 1초 구간 CPU 중앙값·95번째 백분위수, 온도, `free -m`은 `pc-run-mod13/analysis-measure-run-038.txt`에 있다. 조건마다의 CPU 온도는 `tegrastats`의 CPU 43.5–47.0 °C, 열 영역 CPU-therm(조건 앞뒤) 43.5–46.0 °C였다.
- 갱신 한 번의 표시기 CPU(= 표시기 CPU ÷ 갱신률, 추정): 성상도만 약 101 ms → 28 ms, 히스토그램만 약 64 ms → 35 ms, 6개 모두 약 208 ms → 107 ms.
- **sps 1000에서는 계산이 남은 부담으로 보인다(추정).** 성상도만 켜도 표시기 CPU가 한 코어를 넘고(104.2 %) 10.36회/s에 머문다. sps 10의 성상도만(56.7 %, 20회/s)과 비교하면, sps 1000에서는 심볼 계산(약 111심볼에 2^17 샘플의 정합 필터)이 갱신 한 번에 수십 ms를 더 쓰는 것으로 보인다(나누어 재지 않음). 이번 고침(A)은 그리는 방법만 바꿨고 계산은 그대로다. NFR-01의 대상은 M1 조건(sps 10)이라 판정에는 영향이 없다.
- 2 MS/s 목표 조합은 중앙값 10.13이지만 5번째 백분위수가 9.85다(M2는 기록만).

### M1 다시: 측정값 묶음이 보이는 상태 (`run-048`, 젯슨 표시기 + PC SG, 합성)

3차 기록 검토에서 `run-038`의 M1은 측정값 묶음이 화면 밖(왼쪽 칸의 스크롤 아래)인 상태로 쟀다는 지적이 있었다. 설계의 M1 조건은 측정값을 켠 상태이므로, 묶음이 보이게 스크롤한 상태로 다시 쟀다. 판정 조건(`m1-bottom`)은 재기 전에 정했고(`pc-run-mod17/driver.py` 머리말, 파일 시각 10:24. `audit.md` 12-05 10:30에도 스크롤한 상태로 다시 잰다고 적음), 같은 세션에서 스크롤하지 않은 상태(`m1-top`)를 견줌으로 쟀다. 주 세션이 했다.

| 항목 | 내용 |
| --- | --- |
| 소스 | 커밋 `36b5a3e`(`sw/`는 `bee4d5e`와 같음). 젯슨의 30개 파일(`run-048/source.sha256`)이 커밋 내용과 SHA-256으로 같다. PC 작업 폴더에는 기록 문서 6개만 바뀌어 있었다(`pc-run-mod17/source-m1scroll.txt`) |
| 젯슨 | 3차와 같음(Jetson Nano 2GB, L4T R32.7.1, Python 3.6.9, PyQt5 5.10.1 / Qt 5.9.5, pyqtgraph 0.10.0), MAXN. 측정 전(10:56:30) available 1223 MB, 스왑 0, CPU-therm 52.0 °C. 끝(10:58:57) available 1222 MB, 스왑 0, pswpin·pswpout 0 → 0, CPU-therm 51.5 °C. 바로 앞에 `sg-app`의 A3(1시간)이 끝났다 |
| PC | MATLAB R2026b Update 1(SG, 창 보임), Python 3.12.10. 시작 때 MATLAB 프로세스 0개(`tasklist`. 콘솔에서 봤고 결과 파일은 없다) |
| 조건 | `m1-target-1m`과 같은 SG 설정과 표시기 옵션: QPSK 100,000 sym/s, 롤오프 0.35, RF 915 MHz −10 dBFS, 1 MS/s, 스펙트럼·성상도·히스토그램·측정값, 60초 |
| 방법 | `output/pc-run-mod17/`: `pc-run-mod13`의 `driver.py`에 `m1scroll` 단계만 더한 사본(`df83d041b61b`), `sg_control.m`(`9652d9a72e8e`, `pc-run-mod13`과 같음), 분석 `analyze.py`(`fd81c311e731`, `pc-run-mod10`의 것에서 결과 폴더만 고르게 고침). 젯슨 쪽 `m1wrap.py`(`45f6066798a0`)는 표시기 창을 띄우는 함수와 닫는 함수를 감싸, 측정값 묶음(`QGroupBox`)과 그 안의 글자 칸 10개, 상태 칸의 그리기 사건(`QEvent.Paint`) 수를 센다. `bottom`이면 왼쪽 칸의 세로 스크롤을 끝까지 내리고(범위가 바뀌면 다시 내림), 1.5초 뒤 스크롤 위치와 묶음의 위치, 보이는지를 적는다. `measure_wrap.sh`(`67baf2c35625`)는 측정 스크립트에서 표시기 대신 `m1wrap.py`를 부르는 것만 다르다. 실행 `python output/pc-run-mod17/driver.py pc-run-mod17 run-048 m1scroll`, 분석 `python output/pc-run-mod17/analyze.py measure pc-run-mod17 run-048`(`analysis-measure-run-048.txt`) |
| 시계(젯슨 − PC) | 앞 −0.3922 s(왕복 2.2 ms), 뒤 −0.0067 s(2.8 ms). `m1-bottom` 도중 10:57:25 무렵(젯슨 시각) 젯슨 시계가 한 번에 약 0.40초 앞으로 맞춰졌다(`procmon.tsv`의 1초 간격 하나가 1.402초). 갱신률은 표시기가 `time.monotonic()`으로 세므로 영향이 없다. 그 1초 구간의 표시기 CPU(`/proc`)만 67.8 %로 낮게 나왔다(CPU 시간 0.95초 ÷ 1.402초. 앞뒤 구간은 91.9–95.9 %) |

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| M1 갱신률 (NFR-01) | `m1-bottom`: 위 조건, 왼쪽 칸 스크롤 끝(529/529). 보이는 높이 970에서 측정값 묶음이 y 545–955(높이 410)로 보임. 60초 동안 묶음의 그리기 사건 1619번, 글자 칸 10개 합 1867번, 상태 칸 5번 | 초당 그린 횟수의 중앙값과 5번째 백분위수가 모두 10 이상(첫 1초 제외) | n = 57, 중앙값 13.53, 5번째 백분위수 13.12, 최솟값 12.84회/s(95번째 13.79). 표시기 CPU(`/proc`) 평균 93.3 %(1초 구간 n = 60, 중앙값 93.9 %, 95번째 95.9 %). 네 코어 평균(`tegrastats`) 중앙값 58.0 %. CPU 51.0–53.0 °C(`tegrastats`). 최대 RSS 113.5 MB(표시기 요약), VmHWM 113.5 MB | **통과** | 화면 그림(`run-048/m1-bottom/window.png`)에 측정값 묶음이 보이고 그리기 칸은 "13.4 회/s"다 |
| (견줌) 스크롤하지 않음 | `m1-top`: 같은 조건, 스크롤 0/529. 묶음 y 1074로 보이는 높이 970 밖. 묶음과 글자 칸의 그리기 사건 0번 | 기록 | n = 57, 중앙값 14.61, 5번째 14.17, 최솟값 14.0회/s(95번째 14.92). 표시기 CPU 평균 98.2 %(중앙값 98.8 %, 95번째 99.9 %). 네 코어 평균 중앙값 59.0 %. CPU 50.5–53.5 °C. 최대 RSS 110.9 MB, VmHWM 110.9 MB | 기록 | `run-038`(같은 상태) 14.13회/s보다 0.48 높다. 두 회차는 시각과 온도(`run-038`의 M1 조건 43.5–46.0 °C)가 다르다 |

- 측정값 묶음이 보이면 초당 약 1.1회(14.61 → 13.53, 약 7 %) 덜 그렸다. 보이는 묶음은 60초 동안 1619번(초당 약 27번), 그리기 한 번에 약 2번 다시 그려졌다.
- 묶음이 보일 때 표시기 CPU(`/proc`)가 더 낮았다(중앙값 93.9 % 대 98.8 %). 까닭은 가리지 않았다.
- 두 조건 모두 종료 코드 0, 정상 정지, 접속 1번, 손실·순서 오류·미확인 구간·형식 오류·연결 오류 0, 스왑 0.
- M1의 판정은 이 `m1-bottom`으로 한다(설계의 조건). `run-038`의 M1은 묶음이 화면 밖인 상태의 값으로 남긴다(`sg-app` 2차의 두 번째 기록 검토 뒤 `run-038` 행의 판정을 "통과"에서 "기록"으로 바꿈).

### 통합 시험 다시 (`run-039`, 젯슨 표시기 + PC SG, 합성)

점 그리는 방법과 창 배치가 바뀌었으므로 2차의 통합 시험 9개 항목을 같은 진행 스크립트로 다시 했다(조작 스크립트는 위의 한 줄만 고침). 공통 조건은 2차와 같고, 판정은 위 "2차의 가정과 질문"의 가정 4, 5에 기댄다. 그림은 `output/run-039/integ/`에 있다.

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| FR-02 (2), FR-32 (디지털 변조) | 2차와 같음(BPSK, QPSK, 8PSK, 16QAM, 64QAM, 100 ksym/s, sps 10). 갱신 3번의 심볼 값과 그림 | 그림에서 점 무리가 2, 4, 8, 16, 64개로 구분됨. EVM은 기록 | 그림(`fr02-<변조>-constellation.png`)에서 점 무리가 2, 4, 8, 16, 64개로 떨어져 보였고, 점은 작은 네모였다. 모든 기준점에 점이 있었다(64QAM은 기준점마다 17–52개). 가장 큰 오차는 가장 가까운 두 기준점 사이 거리의 절반에 대해 0.7 %(BPSK)–10.6 %(64QAM). EVM(3번): BPSK 0.293, 0.283, 0.301 %, QPSK 0.295, 0.292, 0.296 %, 8PSK 0.284, 0.296, 0.289 %, 16QAM 0.285, 0.300, 0.292 %, 64QAM 0.296, 0.292, 0.298 %. 측정값 칸 성상도 "2,048점(심볼)", 손실 0 | 통과 | 2차와 같은 범위다. 심볼 계산은 바꾸지 않았다 |
| FR-32 (CW) | 2차와 같음(심볼률 빈칸, CW 915.1 MHz, −10 dBFS) | 점이 원 위: 반지름의 표준편차 / 평균 1 % 이하 | 3번 모두 반지름 평균 0.31624(기대 0.31623, +0.003 %), 표준편차 / 평균 0.0007 %. 그림(`fr32-cw-constellation.png`)에서 점이 원 위의 10곳에 모임 | 통과 | 2차와 같다 |
| FR-35 (NFR-02와 함께 기록) | 2차와 같음 | 선이 +100 kHz 옮겨 감. 바꾼 뒤 1초 안에 맨 위 줄의 최댓값 칸이 옮겨 감 | 최댓값 칸 614 ↔ 716(99,975.6 ↔ 199,585.0 Hz). 첫 번째 바꿈 0.098초. 준비 실행을 뺀 10번: 중앙값 0.132 s, 95번째 백분위수 0.155 s(최소 0.090 s) | 통과 | 2차는 중앙값 0.292 s. NFR-02는 판정하지 않았다(기록만) |
| FR-36 | 2차와 같음 | 눈이 열린 모양. 심볼률을 지우면 "심볼률 입력 필요" | 구간 200개(구간마다 21점), 심볼 시점의 \|I\| 평균 0.7076, 표준편차 / 평균 0.32 %(Q 0.29 %), ±0.5심볼에서는 80 %(Q 79 %). 심볼률을 지우자 눈의 두 칸 모두 "심볼률 입력 필요", 성상도는 받은 IQ 2048점 | 통과 | |
| FR-25 | 2차와 같음 | 모든 그래프가 그려지거나 안내 글 | 스펙트럼 4096점, 워터폴 256 × 1024, 성상도 받은 IQ 2048점, 히스토그램 258점, 시간 파형 4096점, 눈은 "심볼률 입력 필요". 슬롯 안 예외 0, 표준 오류 출력 0바이트 | 통과 | 성상도 점 수는 고친 조작 스크립트로 읽었다(좌표 4096개 ÷ 2) |
| FR-38 | 2차와 같음 | 끄면 계산하지 않고, 다시 켜면 1초 안에 그려짐 | 끈 동안(1.05–1.08초, 그동안 갱신 10–11번) 세 그래프 모두 계산 0번, 칸 숨김. 다시 켠 뒤 조작 스크립트가 그려진 것을 본 때 0.316–0.334초(그래프 3개를 한 번씩, n = 3. 준비 실행 없음) | 통과 | 2차는 0.488–0.508초 |
| (1) 거부되는 샘플률 | 2차와 같음 | 거부된 설정이 축과 글자에 남지 않음 | 0.037초 뒤(1번) 상태 "설정 거부 \| 보드가 설정을 거부함: EINVAL (-22) \| 거부된 설정: …". 가로축 ±500 kHz, 측정값 칸 "수신 설정" 1 MS/s 그대로, 창 제목은 설정 부분이 빠짐. 1 MS/s로 다시 [시작]하자 수신 중 | 통과 | 창 그림(`p1-rejected.png`)에는 상태 칸이 보이지 않는다. 측정값 묶음이 왼쪽 칸의 스크롤 아래에 있기 때문이다("발견한 것" 10). 셋째 줄이 잘리지 않는 것은 `run-034`의 상태 칸 그림과 창 시험으로 확인했다 |
| (2) 정지 직후 [시작] | 2차와 같음(11번, 첫 번째는 준비 실행) | [시작]이 무시되지 않음 | 11번 모두 받아들여짐(무시 0), 그 사이 화면 갱신 0번. 준비 실행을 뺀 10번: 정지 중앙값 0.074 s, 95번째 백분위수 0.104 s(최소 0.055 s). 수신 스레드의 알림부터 창의 슬롯이 끝나기까지 중앙값 4.9 ms, 95번째 백분위수 27.3 ms(최소 0.45 ms). 누름부터 새 스트림 수신까지 중앙값 0.167 s, 95번째 백분위수 0.216 s(최소 0.144 s) | 통과 | 2차(`run-022`, 같은 방법으로 준비 실행을 뺀 10번)는 정지 중앙값 0.1505 s, 95번째 백분위수 0.169 s, 알림부터 슬롯까지 67.9 / 75.3 ms, 누름부터 수신까지 0.188 / 0.220 s. 같은 지표(`notify_to_slot_s` 등)다 |
| (3) 끝난 이유 | 통합 시험 중 [정지] 13번 | 상태 칸에 끝난 이유 | 13번 모두 "정지", 이유 "ACK(STOP) 받음" | 통과(보통 경로만) | 2차와 같다 |

세션 전체: 클라이언트 14개(창의 상태 기록 `slots.tsv`에서 "접속 중" 14번, "정지" 13번. 설정 거부는 (1)의 한 번). 손실, 순서 오류, 미확인 구간, 형식 오류, 연결 오류 0. 표준 오류 출력 0바이트. 표시기 최대 RSS 125.7 MB(`getrusage`). 젯슨 상태(`run-039/integ-before.txt` 08:48:21 → `integ-after.txt` 08:50:19): 전원 모드 MAXN, CPU-therm 43.0 → 45.0 °C, `free -m` 사용 810 → 811 MB, available 1241 → 1233 MB, 스왑 0 → 0 MB, pswpin·pswpout 0 → 0. 분석은 `pc-run-mod16/analysis-integ-run-039.txt`.

## 발견한 것과 확인하지 못한 것

### 발견한 것

1. (구현 질문 Q1 A로 글을 고침. 아래 "구현 질문 Q1에 따른 고침") **sps가 5958 이상이면 성상도와 눈이 늘 "샘플 모으는 중"이다.** 심볼 계산 구간은 설계대로 `min((2048 + 20) × sps, 2^17)`개이고, 계산하려면 필터 길이 + 2심볼(`22 × sps + 1`)개가 있어야 한다. sps ≥ 5958(1 MS/s에서 심볼률 167 sym/s 이하)이면 2^17 = 131,072개로는 모자라 기다려도 그리지 않는다. 설계의 M2 조건(sps 1000)은 약 111심볼로 그린다. 문구를 바꿀지(예: "심볼률이 너무 낮음"), 상한을 바꿀지는 정하지 않았다(설계와 다른 동작이라 사용자가 정함).
2. **offscreen 그림에는 글자가 없다(Windows, 보조 환경).** 위 "보조 환경의 그리기 점검". 2차에서 젯슨 HDMI 화면의 캡처로 글자를 본다. (2차) 젯슨 화면의 캡처(`run-022/integ/*.png`)에는 칸 이름, 눈금, 안내 글이 그려졌다.
3. **고장 낸 사본이 시험의 약점 2개를 찾았다.** 위 "시험으로 찾아 고친 것"의 `m03`, `m10`.
4. (2차) **목표 조합의 갱신률이 초당 5.67회로 NFR-01(10회 이상)에 못 미친다(M1, 젯슨).** 그래프 하나만 켜도 성상도 9.84, 히스토그램 9.60회/s다. 스펙트럼, 워터폴, 시간 파형은 갱신 간격의 상한(20회/s), 눈은 17.09회/s다. 히스토그램만 켰을 때 표시기 CPU(참고값)는 65 %로 한 코어를 다 쓰지 않았는데 9.60회/s였으므로, 표시기 프로세스의 계산 말고 다른 곳(화면 그리기 등)에 시간이 들 수 있다. 재지 않았다. 위 "2차의 가정과 질문" Q1. (3차) 구현 질문 Q2 A로 그리는 방법을 고친 뒤 M1은 측정값 묶음이 보이는 상태에서 중앙값 13.53, 5번째 백분위수 13.12회/s로 통과했다(`run-048`. 묶음이 화면 밖이던 `run-038`은 14.13 / 13.37회/s, 위 "3차"). 그래프 하나만 켜면 모두 20회/s다.
5. (2차) **상태 칸에 거부된 설정이 붙으면 셋째 줄의 아래 절반이 잘린다(젯슨 화면).** `run-022/integ/p1-rejected.png`에서 "설정 거부 \| 보드가 설정을 거부함: EINVAL (-22) \| 거부된 설정: …"이 세 줄로 접히고 셋째 줄("1,000,000 Hz, RX1, 이득 0/0 dB, 블록 4096")이 칸 아래에서 잘렸다. 재현: 1 MS/s로 수신하다 [정지] → 샘플률 300000 → [시작](가상 보드가 EINVAL로 거부). 창 객체의 글자는 끝까지 맞았다. (1)의 판정에는 영향이 없고 표시기 코드는 고치지 않았다. 고칠지는 사용자가 정한다. (3차) 구현 질문 Q2 A로 고침(왼쪽 칸을 스크롤 영역에 넣음). `run-034`의 상태 칸 그림에서 셋째 줄이 다 보이고, 창 시험 `test_status_label_not_clipped`가 확인한다. 상태 칸은 이제 스크롤해야 보인다(아래 10).
6. (2차, 시험 도구에서 본 것) **`SgApp`을 띄운 MATLAB에서 다른 코드가 `pause(0.01)`로 계속 돌면 `SgApp` 타이머가 덜 돈다.** PC MATLAB R2026b, 127.0.0.1:5199에서 4초 동안의 타이머 주기 수: `pause(0.01)` 고리 31, `pause(0.02)` 고리 68, `pause(0.05)` 고리 69, `pause(4)` 한 번 67, `drawnow` + `pause(0.01)` 고리 65(`pc-run-mod10/tick-test/result.txt`). 시험의 `sg_control.m`은 `pause(0.02)`를 썼다. 결함인지는 판단하지 않았다(`sg-app` 작업이 참고할 것).
7. (2차, 12-05 그림에서 찾음) **샘플률 2 MS/s 이상에서 스펙트럼·워터폴의 RF 가로축 눈금이 소수 여섯째 자리까지 나오고 축 이름에 "(x1e+06)"이 붙는다(젯슨 화면).** `run-023/m2-target-2m/window.png`: 눈금 "914.000000, 914.200000, …", 축 이름 "RF 주파수 (MHz) (x1e+06)". 1 MS/s 그림은 "914.5, 914.6, …"로 맞다. 재현: `python3 -m iqviewer --start --fs 2000000 --bw 2000000`(또는 창에서 샘플률 2 MS/s로 [시작]). 원인(코드를 읽어 추정, 고치지 않음): pyqtgraph 0.10의 `AxisItem`은 축 범위의 절댓값이 10^6 이상이면(±1 MHz, 즉 2 MS/s 이상) 자동 SI 배율을 1e-6으로 잡고, 단위가 없는 축 이름에 "(x1e+06)"을 붙인다. `window.RfAxis.tickStrings`는 눈금 간격에 그 배율을 곱해(`spacing * scale`) `view.rf_tick_strings`에 넘기므로 간격 200 kHz가 0.2 Hz로 계산되어 자릿수가 6이 된다(눈금의 값 자체는 배율을 곱하지 않은 값이라 맞다). `viewer-core` 판(`833cb14`)에도 같은 코드가 있다. 기능(FR-31, RF 주파수로 읽기)의 판정에 쓴 1 MS/s 시험에는 영향이 없었다. 고칠지(예: 그 축의 자동 SI 배율 끄기)는 사용자가 정한다. (3차) 구현 질문 Q2 A로 고침(`enableAutoSIPrefix(False)`). `run-034`에서 2 MS/s 눈금이 "914", "915", "916"이고 축 이름에 배율이 붙지 않았다. 창 시험 `test_rf_axis_ticks_each_rate`가 0.25–2 MS/s를 확인한다.
8. (12-05, 원인 찾기에서 찾음) **지금 판의 창은 젯슨 화면(1920×1080)보다 높아, 측정값 칸 전체와 그래프 아래쪽이 화면 밖에 있다(젯슨 화면).** 창의 최소 크기가 왼쪽 칸(수신 설정, 신호 정보, 표시, 측정값)의 높이로 정해져 582×1489(그래프 3개를 켜면 704×1489, `run-027/*/prof.json`)이고, 코드의 `resize(1800, 1000)`은 그보다 작아 창은 1800×1489가 된다. X 서버가 본 창은 `1800x1489+2+29`(`run-027/*/xwininfo.txt`)라 창의 아래 438줄(창 안의 y ≥ 1051)이 화면 아래로 나간다. `run-023/m1-target-1m/window.png`(창을 그대로 그린 것이라 화면 밖도 보임)에서 그 선 아래에 측정값 칸(상태, 수신 설정, 수신 전력, 피크, 신호 정보, 성상도, 워터폴, 받은 샘플률, 손실·오류, 그리기)이 모두 있고, 성상도와 히스토그램은 아래 절반쯤이 걸린다. 창을 그 높이보다 작게 줄일 수 없다. 옛 판(`833cb14`)의 창은 1800×1055(최소 높이 1055)라 아래 4줄만 나갔다. 재현: 젯슨 데스크톱에서 `python3 -m iqviewer`를 띄우고 `xwininfo -root -tree | grep "IQ"`로 크기와 위치를 본다. 통합 시험의 그림 판정은 창을 그대로 그린 그림(`--screenshot`, 화면 밖 포함)으로 해서 이것을 잡지 못했다. 같은 창 크기 때문에 그리는 넓이도 늘어 갱신률이 떨어진다(아래 "갱신률이 낮은 원인 찾기"). 고치지 않았다. 고칠지(예: 왼쪽 칸에 스크롤, 측정값 칸을 접기, 칸 배치 바꾸기)는 사용자가 정한다. 설계의 화면 구성은 "젯슨 HDMI 1920×1080 기준, 창 크기는 바꿀 수 있음"이다(`viewer-core` 설계). (3차) 구현 질문 Q2 A로 고침. 창은 1800×1000(테두리 포함 작업 영역 1920×1054 안)이고 최소 크기는 733×264(그래프 6개면 733×508)다(`run-034`). 창 시험 `test_window_fits_jetson_screen`이 확인한다.
9. (2차의 그림 설명(위 "측정 M1–M3")에 적었으나 "발견한 것"에 올리지 않았던 것을 3차에 올림) **스펙트럼·워터폴 가로축의 오른쪽 끝 눈금 글자가 잘린다(젯슨 화면).** 1 MS/s에서 "915.5"가 칸 오른쪽 끝에서 "91"까지만 보인다(`run-038/m1-target-1m/window.png`). 고치기 전 판(`run-023/m1-target-1m/window.png`)도 같아서 이번 고침에서 생긴 것이 아니다. 고치지 않았다. 고칠지는 사용자가 정한다.
10. (3차) **측정값 묶음(상태, 수신 설정, 손실·오류, 그리기 횟수 등)이 왼쪽 칸의 스크롤 아래에 있어, 스크롤하지 않으면 보이지 않는다(젯슨 화면).** 창 높이를 화면에 맞추려고 왼쪽 칸을 스크롤 영역에 넣은 결과다(Q2 A의 4). 왼쪽 칸 높이 1459 중 보이는 것은 970이고, 측정값 묶음은 y 1074부터다(`run-035`). 고치기 전에는 같은 묶음이 화면 밖에 있었다(결함 8). 배치를 바꿀지(예: 상태 칸을 위로, 측정값 묶음을 오른쪽으로)는 사용자가 정한다. 묶음이 보이게 스크롤한 상태의 M1은 13.53회/s로 통과했다(`run-048`. 스크롤하지 않은 상태 14.61회/s).
11. (3차) **6개를 모두 켠 상태(9.37회/s)와 sps 1000 목표 조합(7.37회/s)은 초당 10회 아래다(M2, 젯슨).** M2는 기록만 하는 시험이고 NFR-01(M1, sps 10)은 통과했다. sps 1000에서는 성상도만 켜도 표시기 CPU가 104 %로, 심볼 계산(정합 필터)이 남은 부담으로 보인다(나누어 재지 않음). 구현 질문 Q2의 선택지 B(정합 필터를 심볼 시점에서만 계산)가 이 부분에 해당한다.
12. (3차) **성상도에서 겹친 점은 밝아진다.** 구현 질문 Q2의 선택지 A와 위 "그리는 방법 확인"에는 "겹친 점이 더 밝아지지 않는다"고 적었으나, 젯슨에서는 같은 좌표 두 번이 160 → 220으로 밝아졌다(`run-031`, 위 "성상도 점이 젯슨에서 맞게 그려지는지"). 예전 방식과 같은 성질이다. 점 모양은 원에서 3화소 네모로 바뀌었다(승인 때 확인받을 것).

### 확인하지 못한 것

- ~~젯슨에서의 단위 시험 132개(Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1, pyqtgraph 0.10.0). 특히 `test_window` 11개는 PC의 공식 시험에서 건너뛰었고, 판이 다른 보조 환경에서만 돌렸다. **젯슨에서 확인 전**이다.~~ 2차에서 132개 통과(`run-019`, 창 시험 11개 포함).
- ~~Python 3.6과 numpy 1.13, pyqtgraph 0.10 호환: 문법 검사, 이름 대조, 소스 대조만 했다. **젯슨에서 확인 전**이다.~~ 2차에서 젯슨 단위 시험(`run-019`), 통합 시험(`run-022`), 측정(`run-023`)으로 돌렸다. 시험이 지나간 경로만 확인한 것이다.
- (3)의 "[정지] 뒤 STOP을 보내기 전에 RST 같은 끊김"("정지 요청 중 연결이 끊김: …")은 시험이 없다. P12와 같은 처리(`_lost_link`)를 지나는 것을 코드로만 확인했다. (2차) "정지 요청 중 …" 경로는 가상 보드가 만들지 않아 통합 시험으로도 지나가지 않았다.
- ~~(2)의 반응 시간(정지가 끝난 뒤 [시작]이 풀리기까지)은 재지 않았다. 창 시험은 풀리는지만 본다.~~ 2차 통합 시험에서 쟀다(`run-022`): 알림부터 슬롯이 끝나기까지 55–75 ms, 누름부터 새 스트림 수신까지 중앙값 0.188 s.
- ~~통합 시험(FR-02 (2), FR-32, FR-35, FR-36, FR-25, FR-38, (1)–(3))과 측정 M1–M3(NFR-01, CPU, NFR-06): 다음 차례(2차)에서 함.~~ 통합 시험은 2차에서 했다(`run-022`, 모두 통과). 측정 M1–M3은 일부만 했다(아래 세 항목).
- ~~(2차) M2의 표시기 CPU(`/proc/<pid>/stat`), 측정 조건마다의 온도·`tegrastats`·`free -m`·스왑 입출력, 측정 그림(`window.png` 10장), `run-023`의 소스 해시 목록: 젯슨의 `run-023`에 있고 USB 분리로 가져오지 못했다. M2의 CPU 기록과 M3의 스왑 판정이 이것에 달려 있다.~~ 12-05 00:13에 가져와 M2·M3의 표를 채웠고 그림 10장을 봤다. 소스 해시 목록은 `c1a5de0`과 같다.
- ~~(2차) M2의 `m2-constellation-sps1000`(성상도만, sps 1000): 중단(USB 분리), 결과 없음. 측정 끝의 상태 기록과 시계 확인도 못 했다. 그래서 M3 스왑은 끝난 조건 10개의 범위에서만 판정했다.~~ 툴박스 설치 뒤 `run-029`에서 다시 쟀다(8.12회/s). 측정 끝의 상태 기록과 시계 확인도 했다. `run-023` 측정 전체의 끝 기록은 끝내 관측 못 함(재부팅).
- ~~(2차) USB 분리 뒤 젯슨에 이 작업의 프로세스(표시기, `procmon.py`, `tegrastats`)가 남았는지 관측 못 함.~~ 재부팅으로 없어짐(주 세션 00:06 확인, 보조 작업자 00:13 확인). 가져온 파일로는 재부팅 전 23:44:27에 이미 끝나 있었다.
- NFR-02는 판정하지 않았다(FR-35와 함께 기록만).
- ~~(원인 찾기) 줄이는 후보의 효과는 젯슨에서 재지 않았다("줄이는 후보"의 값은 모두 추정). 그리는 방법은 PC(Qt 5.15.2, Python 3.12)에서만 확인했고, 아주 짧은 선으로 점을 그리는 방법(Es)이 젯슨의 Qt 5.9.5에서 맞게 그려지는지는 확인하지 않았다.~~ (3차) 고른 A는 젯슨에서 쟀다(`run-038`, M1 14.13회/s. 측정값 묶음이 보이는 상태로는 13.53회/s, `run-048`). 아주 짧은 선(1e-8)은 젯슨의 Qt 5.9.5에서도 맞게 그려진다(`run-030`, `run-031`). 고르지 않은 후보(B, D 등)의 효과는 재지 않았다.
- ~~(원인 찾기) 히스토그램의 두 번째 그리기에서 자동 범위를 다시 계산하게 만드는 곳(첫 그리기 중에 `_autoRangeNeedsUpdate`를 다시 켜는 항목)은 찾지 않았다. 고치는 방법 (ㄱ)이 정말 한 번만 그리게 하는지는 젯슨에서 재야 한다.~~ (3차) 젯슨에서 갱신당 히스토그램 칸 그리기가 2.0번에서 1.0번이 됐다(`run-034`). 창 시험 `test_histogram_paints_once_per_refresh`가 확인한다. 자동 범위를 다시 켜는 곳 자체는 여전히 찾지 않았다.
- (원인 찾기) compton의 프로세스 주인과 띄우는 곳(시스템 또는 사용자 자동 시작)은 관측 못 함. ~~아래 패널(lxpanel)의 높이는 관측 못 함.~~ (3차) 작업 영역이 1920×1054라 아래 26줄을 패널이 차지한다(`run-030`의 Qt 사용 영역, `run-034`의 `_NET_WORKAREA`). compton을 끈 효과는 재지 않았다.
- (3차) sps 1000에서 갱신 한 번을 계산과 그리기로 나누어 재지 않았다(위 "발견한 것" 11은 CPU 값으로 본 추정이다).
- (3차) 사람이 젯슨 화면에서 왼쪽 칸을 스크롤해 측정값 묶음을 보는 사용은 해 보지 않았다. 창 시험과 그림(`run-034`, `run-035`)으로 위치와 높이만 확인했다.
- (3차) 성상도 점의 짧은 선 길이로 1e-9 대신 1e-8을 고른 까닭은 보조 작업의 기록에 없다. 둘 다 젯슨에서 모든 보기가 맞았다.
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
- 사용자에게 확인받을 것(2026-12-05 12:23 무렵 3.4 승인과 함께 기록대로 승인됨. 고칠지를 묻는 것은 고치지 않은 지금 상태로 둠):
  - 워터폴을 다시 켤 때 비우는 동작(위 "계획과 달라진 것"). 설계에 없던 것이다. 2차 통합 시험(FR-38)에서도 그렇게 동작했다.
  - ~~sps ≥ 5958에서 "샘플 모으는 중"이 끝나지 않는 것(위 "발견한 것" 1). 문구나 상한을 바꿀지.~~ 구현 질문 Q1 A로 정하고 고침(2026-12-04).
  - (2차) M1(NFR-01) 불합격의 처리(위 "2차의 가정과 질문" Q1), 중단된 측정을 잇는 방법(Q2, 주 세션이 (가)로 정함, `run-029`로 채움), 2차의 가정 1–6, 상태 칸 셋째 줄이 잘리는 것을 고칠지(위 "발견한 것" 5). (3차) M1의 처리는 구현 질문 Q2 A로 정하고 고쳐 통과(`run-038`). 상태 칸 셋째 줄도 Q2 A로 고침.
  - (3차) 위 "발견한 것" 9–12: 가로축 오른쪽 끝 눈금 잘림(원래 있던 것)을 고칠지, 측정값 묶음이 스크롤 아래에 있는 배치를 바꿀지, M2의 10회 아래 두 조건(6개 모두 9.37, sps 1000 목표 조합 7.37회/s)을 둘지, 성상도 점 모양(3화소 네모, 겹치면 밝아짐). M1을 측정값 묶음이 보이는 상태(`run-048`)로 판정한 것.
- 다음 차례(2차)에서 함:
  - ~~젯슨 단위 시험 132개. 옮길 것: `sw/jetson/iq-viewer`, `sw/shared/sdrp`, `sw/shared/test-vectors/sg-signals/`(새로)를 같은 상대 위치에. 명령은 표시기 `README.md`의 "시험"(`QT_QPA_PLATFORM=offscreen`, pyqtgraph 폴더를 `PYTHONPATH`에).~~ 끝(`run-019`, 132개 통과).
  - ~~통합 시험 FR-02 (2), FR-32(CW), FR-35, FR-36, FR-25, FR-38, (1)–(3)과 측정 M1–M3(설계 3.3). 정지 직후 [시작] 10번은 `sg-app`이 가상 보드의 접속 문제를 고친 판으로 한다.~~ 통합 시험 끝(`run-022`, 모두 통과). 측정은 일부만 끝남(`run-023`, 아래).
  - ~~조작 스크립트를 `viewer-core`의 것에서 가져다 쓰면 측정값 칸의 줄 번호가 바뀐 것에 주의한다: 0 상태, 1 수신 설정, 2 수신 전력, 3 피크, 4 신호 정보, 5 성상도, 6 워터폴, 7 받은 샘플률, 8 손실·오류, 9 그리기(`viewer-core`에서 받은 샘플률은 4번이었다).~~ 2차 조작 스크립트는 줄 이름(`view.measurement_lines`)으로 읽어 영향이 없었다.
- 측정 이어서 하기(USB를 다시 연결하고 젯슨 시각을 확인한 뒤, 주 세션이 다시 시작을 알림):
  1. ~~젯슨에 이 작업의 프로세스가 남았는지 보고 남았으면 끝낸다(표시기 `python3 -m iqviewer`, `procmon.py`, `tegrastats`. 모두 사용자 권한이라 `sudo`가 필요 없다).~~ 재부팅으로 없어짐(00:06, 00:13 확인).
  2. ~~`~/jetson-study/output/run-023`을 `output/run-023`으로 가져와 계정·주소를 지우고, `python output/pc-run-mod10/analyze.py measure pc-run-mod10 run-023`으로 M2의 표시기 CPU(`/proc`), 조건마다의 온도·`tegrastats`·`free -m`·스왑, VmHWM을 채운다. `window.png` 10장을 보고, `source.sha256`을 `c1a5de0`과 비교한다.~~ 끝(12-05 00:13 가져옴. 원래 `analyze.py`는 `measure-before.txt`에서 멈춰 고친 사본 `pc-run-mod11/analyze_run023.py`로 정리).
  3. ~~중단된 `m2-constellation-sps1000`(30초)과 측정 끝의 상태 기록(`free -m`, 스왑), 끝의 시계 확인을 새 폴더(`run-028` 이후)에서, 툴박스 설치가 끝난 뒤 한다(Q2에 따라 전체를 다시 할 수도 있음). 다시 시작한 뒤 첫 MATLAB 실행에서 `ver`를 남긴다. 그 전에 젯슨 소스의 해시를 다시 확인하고, 포트 5000이 비었는지 본다.~~ 끝(`run-028`, `run-029`, 12-05 01:23–01:27. 결과는 `run-029`).
  4. ~~위 결과로 M2, M3의 표와 "확인하지 못한 것"을 고친다(`run-023`으로 채울 수 있는 것은 채웠음).~~ 끝(12-05).
- 갱신률이 낮은 원인 찾기: 측정(`run-024`–`run-027`)과 분석(12-05 01:20)이 끝났다(위 "갱신률이 낮은 원인 찾기"). 남은 것은 무엇을 고칠지("2차의 가정과 질문" Q1, 사용자에게 물음)의 결정이다. 고친 뒤 젯슨에서 M1–M3을 다시 잰다. (3차) 구현 질문 Q2 A로 정했고(12-05 01:33), 고친 뒤 젯슨에서 M1–M3(`run-038`)과 통합 시험(`run-039`)을 다시 했다. M1 통과. 위 "3차".
