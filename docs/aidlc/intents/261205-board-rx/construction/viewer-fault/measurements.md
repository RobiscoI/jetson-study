# 시험 기록: viewer-fault

- 기록일: 2026-12-07
- 상태: **계획한 단위 시험(F1–F8)이 RTX 노트북(Python 3.14.4)과 젯슨(Python 3.6.9)에서 모두 통과했고, 젯슨 화면 확인 1번을 했다.** 새 시험이 고치기 전 코드에서 실패하는 것을 확인했다(아래 "고치기 전 코드에서"). 검토 두 가지(`icd-checker`, `result-reviewer`)를 반영한 뒤 양쪽에서 다시 돌려 통과했다(`run-096`).
- 설계: [`design.md`](design.md) (3.1–3.3 승인 2026-12-07 23:04, 질문 Q1 A)
- 3.4: 2026-12-07 23:33에 사용자가 "새벽 6시까지 권장안으로 자동진행해줘"라고 지시했다. 이 기록의 승인 요청은 그 지시에 따라 권장안으로 넘긴다. **사용자가 결과를 보고 승인한 것이 아니다.** 2026-12-08 07:20 무렵 사용자가 확인했다(아래 "사용자 확인").
- 실행 위치: 단위 시험은 **PC(RTX 노트북)**와 **젯슨**, 화면 확인은 **젯슨**(표시기, 창)과 **PC**(보드 흉내 서버). 입력은 모두 **합성**(시험 안의 가짜 보드, 흉내 서버 `fw_board.py`가 만든 톤). 실제 보드와 SDR은 쓰지 않았다.
- 이 기록의 어떤 결과도 "보드에서 됨"이 아니다. 보드가 장애로 끝낼 때 `ACK(STOP, −5)`를 보낸다는 것은 팀 펌웨어 소스(`aa2e848`. 이 저장소의 커밋이 아님)를 읽은 내용이고(가정 VF-01), `fw_board.py`는 그 소스를 읽고 만든 흉내다.

## 구현 진행

| 항목 | 상태 |
| --- | --- |
| `sw/jetson/iq-viewer/iqviewer/client.py` (`_board_ended` 도우미, TCP·UDP 받기 반복의 ACK 분기, START 거절 글자, `stats()`의 `board_fault_status`) | 끝 |
| `sw/jetson/iq-viewer/iqviewer/report.py` (요약에 `board_fault_status`), `__main__.py` (`exit_code`, 종료 코드 4) | 끝 |
| `sw/jetson/iq-viewer/tests/test_client.py`, `test_client_udp.py`, `test_preset.py` | 끝. 새 시험 11개(검토 뒤 UDP 1개를 더함), 기대를 고친 기존 시험 4개, 확인을 더한 기존 시험 1개 |
| `sw/jetson/iq-viewer/README.md` (종료 코드와 `board_fault_status`의 범위, 상태 표, START 거절 글자, 장애 종료 문단, 시험 개수) | 끝 |
| `docs/interface.md` ("표시기의 검사" 두 행, "표시기의 정지 절차 결과" 표의 새 두 행과 고친 두 행, 표 아래 설명, "7020-SDR 보드에 붙일 때", "UDP 모드" 구현 상태의 한 문장) | 끝. "UDP 모드" 문장은 다른 창(261205-udp-data)에 고칠 글을 보내 2026-12-07 23:3x에 동의를 받은 뒤 고침 |
| `docs/board-hookup.md` (3절의 "연결 끊김이 되풀이되면" 문장 → 새 표시와 볼 것) | 끝 |
| `docs/proposals/sdr-icd-udp-draft.md` 13절 14번 | 이 단위에서 고치지 않음. 커밋 해시를 받은 뒤 다른 창이 고치기로 함(설계대로) |
| PC 단위 시험 | 끝. 검토 뒤 224개 중 202개 통과, 22개 건너뜀(`output/run-096/pc`). 검토 전 223개(`run-094/pc`) |
| 젯슨 단위 시험 | 끝. 검토 뒤 224개 중 222개 통과, 2개 건너뜀(`output/run-096/jetson`). 검토 전 223개(`run-094/jetson`) |
| 젯슨 화면 확인 | 끝. 1번 (`output/run-094/screen`) |
| 검토(`icd-checker`, `result-reviewer`) | 끝. 아래 "검토" |

## 시험 대상과 환경

| 항목 | 값 |
| --- | --- |
| 소스 | 처음 시험(`run-094`): 커밋 `79a09d2` 위의 커밋하지 않은 변경. 검토 뒤 시험(`run-096`): 커밋 `5f4eeea`(다른 창이 23:42에 만든 커밋. 시험한 파일은 건드리지 않음) 위의 커밋하지 않은 변경. 이 기록과 함께 커밋한다("커밋과 견줌") |
| 시험 폴더 | PC: 저장소 작업 폴더(`sw/jetson/iq-viewer`에서 `python -m unittest discover -s tests -v`). 젯슨: 작업 폴더의 변경을 담은 스냅숏(`git stash create`. `run-094`는 객체 `df16df6`, `run-096`은 `output/run-096/snapshot.txt`)에서 `git archive`로 `sw/jetson/iq-viewer`, `sw/shared`를 묶어 젯슨의 새 폴더 `~/jetson-study/output/run-NNN/src/`에 풀었다(줄바꿈 LF). 파일 46개의 SHA-256 목록이 PC와 젯슨에서 같았다(`output/run-NNN/files.sha`. 비교 결과는 화면으로 봄) |
| PC | RTX 노트북. Windows 11 Pro (10.0.26300). Python 3.14.4, numpy 2.5.5(2026-12-07 23:05에 `python -m pip install --user numpy`로 설치. 질문 Q1 A). PyQt5·pyqtgraph 없음. **규칙의 PC 판(Python 3.12)과 다르다.** `run-094` 때 `python.exe` 프로세스 21개(23:23:52 셈), MATLAB 프로세스 6개가 돌고 있었고 그 대부분은 다른 프로젝트의 작업이었다(프로세스 명령줄 `labs/dsp-orfanidis/mrun.py …`을 22:59–23:18 시작분에서 봄). `run-096` 때 `python.exe` 18개(23:55:09). 시간을 재는 시험이 아니므로 판정에는 쓰지 않았다 |
| 젯슨 | NVIDIA Jetson Nano 2GB Developer Kit, L4T R32.7.1, 커널 4.9.253-tegra, Python 3.6.9, numpy 1.13.3, PyQt5 5.10.1(Qt 5.9.5)(`output/run-094/jetson/system.txt`, `python.txt`). pyqtgraph 0.10.0은 시스템에 없고 사용자 폴더에 풀어 둔 것을 `PYTHONPATH=~/jetson-study/vendor/python3-pyqtgraph/usr/lib/python3/dist-packages`로 썼다(판은 `docs/environment.md`의 2026-12-04 기록. 이번에 `import`로 판을 다시 읽지 않음). 전원 모드 MAXN. 창 시험은 `QT_QPA_PLATFORM=offscreen` |
| 젯슨 명령 | `~/jetson-study/output/run-NNN/src`에서 `PYTHONIOENCODING=utf-8 QT_QPA_PLATFORM=offscreen PYTHONPATH=<위> python3 -m unittest discover -s sw/jetson/iq-viewer/tests -v`. `run-096`은 이어서 `python3 -m unittest discover -s sw/shared/sdrp/tests -v` |
| 젯슨 사전 확인 | `/jetson-preflight` 2026-12-07 23:25. 모델·L4T·Python은 위와 같음. PC와 시각 차이 1초 이내(PC 23:25:20, 젯슨 23:25:21), NTP 동기 "yes", 메모리 available 1,257 MB(전체 1,978), 스왑 사용 0, 디스크 여유 41 G, 데스크톱 `:0`에 로그인돼 있음. 사전 확인 스크립트는 `PYTHONPATH` 없이 돌아 pyqtgraph를 "없음"으로 보였다 |
| 연결 | 화면 확인만 네트워크를 씀: USB 네트워크(PC `192.168.55.100`, 젯슨 `192.168.55.1`). 단위 시험은 각 장비 안의 루프백 |
| 결과 파일 | `output/`(커밋하지 않음). `run-094/`: `commit.txt`, `snapshot.txt`, `uncommitted.txt`, `files.sha`, `pc/`(환경 `env.txt`, 고친 뒤 전체 `unittest-viewer.log`, 고치기 전 `before-fix.log`), `jetson-pre/`(사전 확인과 포트 속도), `jetson/`(전체 시험. 첫 시도는 `try1/`), `screen/`(서버 기록 `fw_board.log`, 젯슨 쪽 `jetson/stdout.log`, `jetson/window.png`). `run-096/`: 같은 꼴(`pc/unittest-viewer.log`, `pc/unittest-sdrp.log`, `jetson/viewer-stderr.log`, `jetson/sdrp-stderr.log`) |

| 파일 | SHA-256 앞 12자리: `run-094`(검토 전) | `run-096`(검토 뒤, 커밋할 판) | `79a09d2`와 비교 |
| --- | --- | --- | --- |
| `sw/jetson/iq-viewer/iqviewer/client.py` | `6b490572b014` | `e9ea65f4db5b`(주석 두 곳만 고침) | 고침 |
| `sw/jetson/iq-viewer/iqviewer/report.py` | `cf7ba7f96be4` | `0c2848ae81ce`(주석만 고침) | 고침 |
| `sw/jetson/iq-viewer/iqviewer/__main__.py` | `c1b178af6da1` | 같음 | 고침 |
| `sw/jetson/iq-viewer/tests/test_client.py` | `72dbd609914f` | 같음 | 고침 |
| `sw/jetson/iq-viewer/tests/test_client_udp.py` | `07d27944bb73` | `effbd12b9be7`(시험 1개 더함) | 고침 |
| `sw/jetson/iq-viewer/tests/test_preset.py` | `25175d3f37e0` | 같음 | 고침 |
| `sw/jetson/iq-viewer/README.md` | `e9ac9ddcca3b` | `2d7746433e0e` | 고침 |

- `view.py`, `window.py`는 고치지 않았다(설계대로).
- `sw/shared/sdrp/`의 `fw_board.py`, `README.md`, `tests/test_fw_board.py`는 이 단위의 시험 뒤(23:39–23:40부터) 다른 단위(`jetson-lan` D3, `--backlog-log`)에서 고쳤다. 그래서 `run-094/files.sha`의 그 세 파일은 지금 작업 폴더와 다르다. `run-094`의 시험과 화면 확인에 쓴 흉내 서버는 `79a09d2`판(`fw_board.py` `f369cf9651ba`)이다. `run-096`의 표시기 시험은 D3를 고친 흉내 서버(`d2eab63da8db`)로 돌았다(보내는 바이트는 같음. `icd-checker` 확인). 이 세 파일은 이 단위의 커밋에 넣지 않고 `jetson-lan`의 커밋에 넣는다.

## 고치기 전 코드에서 (시험을 먼저 씀)

1. 처음 실행(시작 시각은 기록 없음)은 끝나지 않았다. `test_f6_exit_code_and_summary_on_fault`가 `--duration` 없이 명령줄을 돌렸는데, 고치기 전 코드는 장애 ACK 뒤 다시 접속을 되풀이해 끝나지 않는다. 600초 제한에 걸려 뒤로 돌던 것을 23:18 무렵 멈췄다(바로 뒤 `test_preset.py`를 고친 시각이 23:18:52).
2. 그 시험에 `--duration 10`을 넣고(10초에 멈추면 종료 코드가 4가 아니어서 실패로 잡힘), 고치지 않은 `client.py`로 `python -m unittest tests.test_client tests.test_client_udp tests.test_preset`를 다시 돌려 100개 중 실패 9, 오류 4, 건너뜀 2를 화면으로 확인했다(23:19–23:20. 출력을 파일로 남기지 않음). 그 뒤 23:20:47에 `client.py`를 고쳤다.
3. 그 확인을 파일로 남기려고 23:31:41에 같은 것을 다시 만들었다: `git archive HEAD`(`79a09d2`)의 표시기와 `sw/shared`를 임시 폴더에 풀고 새 시험 파일 3개(`run-094`판)만 덮어써 돌렸다(`output/run-094/pc/before-fix.log`). 결과: 100개 중 실패 9, 오류 4, 건너뜀 2. 실패·오류 13개는 모두 이 단위가 바꾸려는 동작을 보는 시험이다: F1(`test_f1_board_ends_with_fault`, `test_v10_board_ends_with_fault`), F2, F3 둘, F4, F5(`test_start_rejected`, `test_v8_start_rejected`), F6 셋(`exit_code`가 없음 1, `board_fault_status` 칸이 없음 1, 종료 코드가 4가 아님 1), `test_f7_fault_status_is_zero_otherwise`와 `test_board_finishes_without_stop_request`(둘 다 `board_fault_status` 칸이 없어 `KeyError`).

## 시험 결과

"측정" 칸의 "맞음"은 그 함수들이 PC 로그(`run-094/pc/unittest-viewer.log`, `run-096/pc/unittest-viewer.log`)와 젯슨 로그(`run-094/jetson/stderr.log`, `run-096/jetson/viewer-stderr.log`)에서 모두 `ok`라는 뜻이다(시험의 확인문이 다 통과함).

| 번호 | 시험 (함수) | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- | --- |
| F1 | `test_client.py`의 `test_f1_board_ends_with_fault`(가짜 보드, DATA 2개 뒤 `ACK(STOP, −5)`), `test_preset.py`의 `test_v10_board_ends_with_fault`(`fw_board.py`의 `fault_after=5`) | TCP, 루프백, 합성 | 상태 "정지", 이유 "보드가 장애로 전송을 끝냄: EIO (-5)", 접속 1회(0.5초·1초 기다려도), 서버의 `ICD_CONNECT`·`ICD_START`·`ICD_FAULT` 1줄씩, 형식 오류·연결 오류·미확인 구간·손실 0, DATA 개수 그대로, `board_fault_status` −5, 받아 둔 샘플 그대로(가짜 보드 쪽), 수신 스레드 끝남. 창의 상태 글자 `view.state_text` = "정지 \| 보드가 장애로 전송을 끝냄: EIO (-5)" | 맞음 | 통과 (PC, 젯슨) | — |
| F2 | `test_f2_board_fault_as_stop_is_requested` | 시험이 클라이언트의 폴링 간격(`POLL_S`)을 3초로 늘려(`race_client`), [정지] 요청 뒤 STOP을 보내기 전에 가짜 보드의 `ACK(STOP, −5)`가 먼저 도착하게 함 | 상태 "정지", 이유 "정지 요청 중 보드가 장애로 전송을 끝냄: EIO (-5)", 형식 오류·연결 오류·미확인 구간 0, 접속 1회, `board_fault_status` −5, 보드가 받은 명령은 CONFIG, START뿐 | 맞음 | 통과 (PC, 젯슨) | — |
| F3 | `test_f3_board_ends_with_unknown_status`, `test_f3_board_ends_with_other_known_status` | `status` −7, −22 | "알 수 없는 오류 (-7)", "EINVAL (-22)". 다른 셈은 F1과 같음 | 맞음 | 통과 (PC, 젯슨) | −22는 설계의 "값에 따라 글자를 가르지 않는다"를 보려고 더한 것 |
| F4 | `test_client_udp.py`의 `test_f4_board_ends_with_fault` | UDP 모드의 가짜 보드가 데이터그램 2개, TCP로 `ACK(STOP, −5)`, 0.05초 뒤 데이터그램 1개 | F1과 같은 상태·이유·셈. ACK 앞뒤의 데이터그램 3개가 모두 샘플로 쌓임(`udp_after_stop` 0, `udp_lost` 0) | 맞음 | 통과 (PC, 젯슨) | — |
| F5 | `test_preset.py`의 `test_v8_start_rejected`(`fail_start`), `test_client.py`의 `test_start_rejected` | START에 −5 | 상태 "설정 거부", 이유 "보드가 START를 거부함: EIO (-5)", `board_fault_status` 0. CONFIG 거절(V7)은 "보드가 설정을 거부함: …" 그대로 | 맞음. V7은 고치지 않은 채 통과 | 통과 (PC, 젯슨) | — |
| F6 | `test_preset.py`의 `test_f6_exit_code_and_summary_on_fault`(`--no-gui --duration 10`, `fault_after=5`), `test_f6_exit_codes`(`exit_code` 표), `test_f6_normal_run_has_zero_fault_status`(`--duration 2`, 정상) | 명령줄, 루프백 | 장애: 종료 코드 4, `SUMMARY`의 `board_fault_status` −5, 샘플 5×4,096, 형식 오류 0, 접속 1회. 표: 0, 샘플 0이면 3, 장애면 4, 장애이고 샘플 0이어도 4, 설정 거부 2, `board_fault_status` 칸이 없고 샘플 0(창에서 시작하지 않고 닫음)이면 3. 정상: 0, 칸 0 | 맞음 | 통과 (PC, 젯슨) | 설계는 F6을 `test_client.py`·`test_client_udp.py`에 둔다고 했다(아래 "설계와 달라진 것" 3) |
| F7 | `test_unexpected_ack`(수신 중 `ACK(CONFIG, 0)`), `test_unexpected_ack_with_error_status`(수신 중 `ACK(START, −5)`), `test_client_udp.py`의 `test_f7_other_ack_while_receiving_is_format_error`(UDP 수신 중 `ACK(START, −5)`. 검토 뒤 더함), `test_board_finishes_without_stop_request`(STOP 전 `ACK(STOP, 0)`), `test_f7_fault_status_is_zero_otherwise`(STOP 뒤 `ACK(STOP, −5)`) | TCP·UDP, 루프백 | 앞의 셋은 형식 오류 1, 다시 접속(접속 2회). 넷째는 "보드가 전송을 끝냄", 다섯째는 "ACK(STOP) 받음, status EIO (-5)". UDP 시험, 넷째, 다섯째는 `board_fault_status` 0도 확인 | 맞음(UDP 시험은 `run-096`에서만) | 통과 (PC, 젯슨) | `test_unexpected_ack`의 입력을 바꿨다. 아래 "설계와 달라진 것" 1 |
| F8 | 표시기 시험 전체 | PC: `python -m unittest discover -s tests -v`. 젯슨: 위 "젯슨 명령" | 아래 "설계와 달라진 것" 1, 2의 기존 시험 다섯(V8, V10, `test_unexpected_ack`, `test_start_rejected`, `test_board_finishes_without_stop_request`) 말고는 고치지 않은 채 통과 | `run-094`: PC 223개, 54.97초(23:23:52 뒤 시작, 로그 파일 시각 23:24:50), OK(건너뜀 23). 젯슨 223개, 63.65초(23:27:30–23:28:35), OK(건너뜀 2). `run-096`: PC 224개, 62.21초(23:55:22–23:56:28), OK(건너뜀 22). 젯슨 224개, 64.60초(23:57:25–23:58:32), OK(건너뜀 2) | 통과 (PC, 젯슨) | 젯슨 `run-094`의 첫 시도는 오류 12. 아래 "젯슨 첫 시도". PC의 건너뜀이 23 → 22로 준 것은 B8(실제 pyqtgraph `.deb`로 묶음 만들기)이 돌았기 때문이다. 23:42에 젯슨의 `.deb`(SHA-256 `e1552298…`, README의 값과 같음)를 노트북의 `vendor/`에 복사했다(묶음을 다시 만들려고) |

- 건너뛴 것: PC `run-094`의 23개는 창 시험 22개(`test_window.py` 20, `test_preset.py`의 창 시험 2. PyQt5·pyqtgraph 없음)와 B8 1개. `run-096`의 22개는 창 시험 22개. 창 시험은 젯슨에서만 돌았다. 젯슨에서 건너뛴 2개는 B3(git 저장소가 아님), B8(젯슨 사본의 `vendor/`에 `.deb`가 없음)이다.
- 시간을 재는 시험이 아니므로 시험 시간은 참고로만 적는다(첫 실행을 빼고 여러 번 잰 값이 아님).
- 젯슨 상태: `run-094` 전체 시험 전후 메모리 available 1,257 → 1,256 MB, 스왑 사용 0, 열 영역 6개 36.0–50.0 °C → 36.5–50.0 °C. `run-096` 전후 available 1,221 → 1,222 MB, 스왑 사용 0, 열 영역 35.0–50.0 °C → 34.5–50.0 °C. 전원 모드 MAXN.
- `run-096`에서 흉내 서버 시험(59개)도 함께 돌았다: PC 15.15초, 젯슨 12.89초, 모두 OK(`jetson-lan` 기록의 D3).

### 젯슨 첫 시도 (`run-094`, 23:26:00–23:27:05)

옮길 때 `sw/shared/sdrp`만 묶고 시험 벡터 폴더(`sw/shared/test-vectors`)를 빠뜨려 `test_dsp`(7), `test_view`(3), `test_window`(2)의 12개가 파일이 없다는 오류(`FileNotFoundError`, `sg-signals/*.json`)로 끝났다. 이 단위가 고친 것과 관계없는 시험이다. `sw/shared` 전체를 다시 옮기고 모든 시험을 다시 돌린 것이 위의 결과다. 첫 시도의 기록은 `output/run-094/jetson/try1/`에 있다.

## 젯슨 화면 확인 (`run-094`, 23:30:46–23:31:00)

- 서버(PC, `79a09d2`판 `fw_board.py`): `python -u sw/shared/sdrp/fw_board.py --bind 192.168.55.100 --port 5000 --fault-after 1875 --once`(2.56 MS/s로 약 3초 보낸 뒤 `ACK(STOP, −5)`).
- 표시기(젯슨, `~/jetson-study/output/run-094/src/sw/jetson/iq-viewer`에서): `PYTHONIOENCODING=utf-8 DISPLAY=:0 PYTHONPATH=<위의 pyqtgraph 폴더> python3 -m iqviewer --start --duration 12 --screenshot ~/jetson-study/output/run-094/screen/window.png --preset board --host 192.168.55.100 --graphs spectrum,waterfall`. 한 번 돌림.
- 다른 창(261205-udp-data)에 알리고 답을 받은 뒤 했다. 그 창은 그때 사용자 답을 기다리는 중이라 젯슨·포트 5000을 쓰지 않는다고 알려 왔다(그 창의 다음 측정은 23:35부터).

| 시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명 |
| --- | --- | --- | --- | --- | --- |
| 끝난 상태와 이유 | 위 서버와 표시기, USB 네트워크, 합성(톤 +160 kHz). 1초마다 찍는 상태 줄(`screen/jetson/stdout.log`) | 장애 ACK 뒤 "정지 \| … \| 보드가 장애로 전송을 끝냄: EIO (-5)", 접속 1회에서 늘지 않음 | 23:30:51.363부터 끝(23:31:00)까지 그 글자, 접속 1회, 형식 오류 0, 미확인 구간 0 | 맞음 | — |
| 끝낸 값과 요약 | 같음 | 종료 코드 4, `board_fault_status` −5 | 종료 코드 4. `SUMMARY`: `board_fault_status` −5, `data_msgs` 1,875, `samples_per_ch` 7,680,000, `connects` 1, `format_errors` 0, `link_errors` 0, `unverified_gaps` 0, `lost_samples` 0, `final_state` "정지" | 맞음 | — |
| 서버 기록 | 같음(`screen/fw_board.log`) | 접속 1번, START 1번, 장애로 끝남 | `ICD_CONNECT` 1줄, `ICD_START` 1줄, `ICD_FAULT reason=0x00000008 sent_blocks=1875`, `ICD_STOP status=-5 … samples_per_channel=7680000`, 서버 종료 코드 0(`--once`) | 맞음 | — |
| 창 | 같음. 화면 저장 `screen/jetson/window.png`(1800×1000) | 측정값 칸의 상태에 같은 글자, 그래프는 받아 둔 것 그대로 | 상태 칸(그림을 5배로 키워 읽음)에 "정지 \| 보드가 장애로 전송을 끝냄: EIO (-5)". 스펙트럼의 봉우리 915.16 MHz 근처, 워터폴은 받는 동안의 줄이 남고 멈춤 | 맞음 | 지금 젯슨의 X 세션은 DPI 36으로 잡혀 있어(작업 전체의 "젯슨 화면 글씨" 건, 사용자 결정 "화면 A" 대기) 창의 글씨가 작다. 판정에는 글자의 내용만 썼다 |

- 젯슨 자원(표시기 요약): `max_rss_mb` 114.6, `cpu_s` 4.72(12.9초 실행). 온도는 이 실행에서 재지 않았다(관측 못 함). 전원 모드 MAXN.
- 수신 값(받은 샘플률 약 2.53 MS/s, 늦음 최대 61.4 ms(요약의 `late_max_ms`. 상태 줄의 마지막 값은 43.5 ms), 중앙값 29.9 ms, 톤 +160 kHz −6.02 dBFS)은 이 확인의 판정 대상이 아니다. 이 단위는 DATA를 받는 길을 고치지 않았다(3.2: 코드 검토로 확인. 고친 곳은 ACK를 받았을 때만 타는 분기와 거절 글자, 요약 칸, 종료 코드. `icd-checker`도 같은 결론).

## 요구사항과 시험의 연결

| 요구사항 | 합격 기준 | 시험 | 결과 |
| --- | --- | --- | --- |
| FR-13 (1) | 흉내 서버가 DATA 뒤 `ACK(STOP, −5)` → "정지", 이유에 "보드가 장애로 전송을 끝냄"과 EIO, −5, 다시 접속하지 않음, 형식 오류·연결 오류·미확인 구간 0 (단위 시험, PC와 젯슨) | F1(V10), F2, F3, F4, 화면 확인 | 채움 (PC, 젯슨, 합성) |
| FR-13 (2) | START에 −5 → 이유에 "START를 거부함" (단위 시험) | F5 | 채움 (PC, 젯슨, 합성) |
| FR-13 (3) | 보내고 받는 형식(ICD v1.0)은 바꾸지 않음 | 코드 검토(`sdrp.py`와 보내는 곳을 고치지 않음), F8(형식 시험 그대로 통과), `icd-checker`(어긋난 곳 0) | 채움 (PC, 젯슨, 합성. 검토는 코드 읽기) |
| FR-02 (1) 중 START 거절 | 흉내 서버가 START에 −5로 답할 때 상태 "설정 거부", 코드와 이름(EIO) (단위 시험) | F5(V8) | 채움 (PC, 젯슨, 합성). CONFIG −22(V7)와 FR-02 (2)·(3)(V9a·V9b)은 이 단위에서 고치지 않았고 F8에서 그대로 통과 |

## 설계와 달라진 것

1. **기대를 고친 기존 시험이 설계에 적은 V8·V10 말고 둘 더 있다.** `test_client.py`의 `test_unexpected_ack`는 수신 중 `ACK(STOP, −5)`를 "형식 오류"로 보는 시험이었다. 이 단위가 바꾸는 바로 그 경우라, 입력을 `ACK(CONFIG, 0)`(여전히 형식 오류인 경우)으로 바꿨다. `test_start_rejected`는 "EIO"가 들어 있는지만 보던 것을 F5의 글자 전체("보드가 START를 거부함: EIO (-5)")로 바꿨다. 설계 3.2의 "V8·V10만 새 기대로 고침"을 쓸 때 클라이언트 단의 이 두 시험을 빠뜨렸다.
2. 기존 시험 `test_board_finishes_without_stop_request`에 `board_fault_status` 0 확인을 더했다(기대를 바꾼 것은 아님).
3. F6 시험 셋을 `test_preset.py`에 두었다(흉내 서버와 명령줄 실행을 쓰는 시험이 거기에 있어서). 설계 3.3은 새 시험 F1–F6을 `test_client.py`, `test_client_udp.py`에 두고 `test_preset.py`는 V8·V10만 고친다고 적었다.
4. 설계의 F 목록에 없던 시험을 더했다: `test_unexpected_ack_with_error_status`(TCP 수신 중 `ACK(START, −5)`는 여전히 형식 오류), 검토 뒤 UDP의 같은 경우(`test_f7_other_ack_while_receiving_is_format_error`), F3의 −22, F6의 `exit_code` 표와 정상 실행. F1은 흉내 서버(V10) 말고 가짜 보드로도 하나 더 만들었다(받아 둔 샘플이 그대로인지까지 봄).
5. F6의 명령줄 시험에 `--duration 10`을 넣었다(위 "고치기 전 코드에서"). 설계의 "`--no-gui --duration`"과 같은 뜻이다.
6. 고치기 전 실패 확인의 출력을 그때 파일로 남기지 않고, 고친 뒤 커밋된 판으로 다시 만들어 남겼다(위 "고치기 전 코드에서" 2, 3. 순서는 설계대로 확인 → 고침이었다).
7. 검토 뒤 `client.py`·`report.py`의 주석과 표시기 README를 고쳤다(동작은 그대로). 그래서 화면 확인(`run-094`)의 `client.py`(`6b490572b014`)와 커밋할 판(`e9ea65f4db5b`)이 다르다. 차이는 주석 두 곳이다.

## 하지 않은 것

- 실제 보드에서의 장애 종료(VF-01). 보드를 받은 뒤 `docs/board-hookup.md`의 절차로 본다.
- 작업용 PC(Python 3.12)에서의 시험. 3.5에서 한다(Q1 A).
- 장애 뒤 [시작]으로 다시 받는 것(창). 이 단위에서 따로 시험하지 않았다. `[시작]`마다 새 `IcdClient`를 만들므로(`window.py`) `board_fault_status`가 0에서 다시 시작하는 것은 구조로만 확인했다(설계 "입출력"의 "새 시작 때 0").

## 승인 때 확인할 것 (AI 도우미가 정한 것)

- 위 "설계와 달라진 것" 1–4(기대를 고친 시험 둘, 확인을 더한 시험, F6의 자리, 더한 시험).
- PC 쪽 시험을 RTX 노트북의 Python 3.14.4로 한 것(질문 Q1 A). 작업용 PC(Python 3.12)에서는 3.5 때 다시 돌린다.
- 화면 확인을 DPI 36의 지금 X 세션에서 한 것.
- `docs/interface.md` "UDP 모드" 문장을 다른 창의 동의를 받아 이 단위에서 고친 것(설계는 "그 세션과 맞춘 뒤 고친다").
- 검토 뒤 `board_fault_status`의 범위를 README에 좁혀 적은 것(STOP을 보낸 뒤의 ACK, `--duration`이 끝나 정지하는 중의 장애는 0. 창은 마지막 [시작]의 값).

## 사용자 확인 (2026-12-08 07:20 무렵, RTX 노트북의 세션)

사용자 메시지 "Q1 B, 나머지 권장안으로 승인". 위 "승인 때 확인할 것"을 모두 그대로 두는 것으로 확인했다(설계와 달라진 것 1–4, PC 쪽 시험을 RTX 노트북의 Python 3.14.4로 한 것, DPI 36 화면에서의 확인, `docs/interface.md` "UDP 모드" 문장, `board_fault_status` 범위의 README 설명). 작업용 PC(Python 3.12)에서 다시 돌리는 일은 3.5에 남는다.

## 검토

### `icd-checker` (2026-12-07 23:4x–23:5x)

읽기 전용 검토 에이전트가 커밋하지 않은 변경(표시기 코드와 시험, `docs/interface.md`, `docs/board-hookup.md`, 표시기 README, `fw_board.py`의 `--backlog-log`)을 ICD v1.0 참고 문서, 설계, 이 기록과 견줬다. 시험을 실행하지 않았고 젯슨에 접속하지 않았으며, 팀 소스(`aa2e848`)는 이 PC에 없어 보지 못했다.

- **ICD와 어긋난 곳 0개.** 보내고 받는 바이트, 순서, 필드 해석이 그대로이고(`sdrp.py`와 보내는 곳은 바뀌지 않음), 설계 3.1의 표의 모든 행이 코드와 맞으며, `--backlog-log`가 보내는 바이트를 바꾸지 않는다고 했다.
- 꼭 고칠 것 2개(ICD와 관계없는 문서의 사실 오류)를 고쳤다: `sw/shared/sdrp/README.md`의 "`--no-pace`면 앞의 둘은 `-`"(실제로는 `produced_bytes`와 `backlog_bytes`), 표시기 README의 "`test_preset.py`(17개)"(지금 20개, 설명에 장애 종료와 종료 코드를 더함).
- 권고 8개의 처리:
  1. 제안 원고 13절 14번이 커밋 뒤 코드와 어긋남 → 다른 창이 커밋 해시를 받은 뒤 고치기로 함(그대로).
  2. `board_fault_status`의 범위를 문서가 넓게 적음 → 표시기 README의 종료 코드 문단에 STOP을 보낸 뒤의 ACK, `--duration`이 끝나 정지하는 중의 장애, 창은 마지막 [시작]의 값이라는 것을 적고, `client.py`·`report.py`의 주석을 "STOP을 보내기 전에"로 고침(주석만. 동작은 그대로).
  3. `docs/interface.md`의 "F1–F3, F2" → 행마다 나눠 적음.
  4. "[시작]을 누르면 새 연결로 다시 받습니다"에 "장애 뒤 다시 시작하는 것은 따로 시험하지 않았다"를 붙임. `docs/board-hookup.md`의 `ICD_FAULT`에 "이름은 펌웨어 소스를 읽어 안 것"을 붙임.
  5. UDP 쪽 ACK 분기의 "여전히 형식 오류"를 보는 시험이 없음 → `test_client_udp.py`에 `test_f7_other_ack_while_receiving_is_format_error`를 더함(수신 중 `ACK(START, −5)` → 형식 오류 1, 접속 2, `board_fault_status` 0).
  6. `_stream_tcp` 설명문의 "이전 코드 그대로" → 고침.
  7. `sw/shared/sdrp/README.md`의 "이 서버만의 줄"에 `FW_BACKLOG`를 더함.
  8. `--backlog-log`에 아주 작은 간격을 주면 다음 칸 계산이 끝나지 않을 수 있음 → 간격을 0(끔) 또는 0.01초 이상으로 제한하고, 다음 칸을 `floor`로 한 번에 계산하게 고침. 시험에 0.001과 `nan` 거절을 더함(`jetson-lan`의 D3).
- ICD가 모호해 팀에 물을 것(ACK(STOP)의 `status` ≠ 0의 뜻, STOP과 장애 종료가 엇갈릴 때, 양수 `status`, 장애 ACK 뒤의 연결)은 이미 `docs/interface.md` "팀에 확인할 것" 5, 6, 9번에 있는 줄기라 새로 더하지 않았다.

### `result-reviewer` (2026-12-07 23:4x–23:5x)

읽기 전용 검토 에이전트가 이 기록의 첫 판을 `output/run-094`의 결과 파일, 설계, 요구사항, 감사 기록, 시험 코드와 견줬다(시험 재실행 없음, 젯슨 접속 없음). 결과 파일과 맞는 값(개수, 시간, 시각, 메모리, 온도, 요약 값, 해시 7개, 서버 기록, 화면)은 맞다고 했다. 받은 것 15개(틀린 것 3, 표현·빠짐 12)를 모두 이 판에 반영했다:

- 틀린 것: 화면 확인의 "늦음 최대 43.5 ms"(요약은 61.4 ms) → 고침. F8의 예상과 "기대를 고친 시험 4개"에 확인을 더한 시험 하나가 빠짐 → 고침. FR-13 (3)을 `icd-checker` 전에 "채움"으로 씀 → `icd-checker`를 돌린 뒤 그 결과를 근거로 적음.
- 표현·빠짐: 화면 확인 표를 여섯 칸 꼴로, FR-02 행을 합격 기준 (1)의 START 부분으로 좁히고 실행 위치를 적음, 젯슨 명령(`PYTHONPATH`, 실행 폴더, 화면 저장 경로)과 pyqtgraph 판의 출처, 시험 뒤 바뀐 `sw/shared` 세 파일과 화면 확인에 쓴 서버 판, 결과 파일 목록(중복으로 만든 `screen/jetson-tmp/`는 `screen/jetson/`과 같은 내용이라 지움), 정확한 값(프로세스 21개, 23:05, 23:33), PC 시험 시각, 고치기 전 확인의 순서("설계와 달라진 것" 6), F6의 자리("설계와 달라진 것" 3), F2의 조건(`POLL_S` 3초), F6 표의 "칸이 없고 샘플 0", "측정" 칸의 근거 로그.
- 감사 기록의 "213개/223개 통과(건너뜀 23)"는 통과 수와 건너뜀을 섞어 쓴 것이라 "213개 중 190개 통과, 23개 건너뜀"꼴로 고쳤다.
- 근거를 확인하지 못한 주장으로 받은 것: "고친 코드에서는 약 1초에 끝남"은 기록이 없어 뺐다. 끝나지 않은 첫 실행의 시각은 "기록 없음, 23:18 무렵 멈춤"으로 고쳤다. 해시 비교는 화면으로 본 것이라고 적었다. 다른 창이 그 시각 젯슨을 쓰지 않은 것은 그 창의 알림을 근거로 적었다.

## 커밋과 견줌

- 이 단위의 커밋은 `ccc60d3`(2026-12-08 00:01:17)이다. 코드·시험·문서 9개와 이 기록, 상태·감사 기록이 들어 있다. 코드와 시험 7개 파일의 SHA-256 앞 12자리가 위 표의 `run-096` 값과 모두 같다.
- `sw/shared/sdrp`의 세 파일(`fw_board.py`, `README.md`, `tests/test_fw_board.py`)은 바로 뒤 커밋 `141fc3e`(`jetson-lan`의 D1–D3)에 넣었다. 그래서 `ccc60d3`만 풀면 `run-096/files.sha`와 그 세 파일이 다르다(`79a09d2`판).
- `141fc3e`의 `sw/jetson/iq-viewer`와 `sw/shared`를 풀어 만든 해시 목록이 `output/run-096/files.sha`와 46개 모두 같았다(2026-12-08 02:5x, PC). 그 뒤 `sw/`는 바뀌지 않았다.
- 시험한 판과 커밋한 판의 관계: `run-096`(PC, 젯슨) = `141fc3e`. `run-094`(첫 시험, 화면 확인)는 `client.py`, `report.py`의 주석과 README, UDP 시험 1개가 다르다(위 "설계와 달라진 것" 7).
