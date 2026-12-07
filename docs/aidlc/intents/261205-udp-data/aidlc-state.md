# AI-DLC 상태: DATA를 UDP로도 받기 (ICD 확장 실험)

## 작업 정보

- **작업**: 팀에 제안한 ICD 확장(`docs/proposals/sdr-icd-udp-draft.md`)에 따라, 명령은 TCP로 두고 DATA만 UDP로도 보낼 수 있게 MATLAB SG(가상 보드)와 젯슨 표시기를 고친다. 기본값은 TCP이고 UDP는 실험 기능이다
- **Issue**: 없음 (팀 저장소 `eroun99/SDR`에 낼 제안 Issue는 사용자가 올린다. 올리면 번호를 적는다)
- **프로필**: feature
- **문서 깊이**: 표준
- **답변 방식**: 하나씩 묻기
- **영역**: PC 프로그램(MATLAB), 젯슨 프로그램, 공유 Python 코드, 문서
- **브랜치**: `main` (개인 저장소 `jetson-study`. 묶음마다 브랜치를 만들지 않음)
- **담당**: 해당 없음 (개인 저장소)
- **시작일**: 2026-12-05
- **선행 조건**: 작업 `261203-matlab-sg-jetson`의 `sg-app`, `viewer-mod` 3.4가 승인되고 커밋된 뒤에 이 작업의 코드 작성(3.4)과 젯슨·MATLAB 실행을 한다. 같은 파일(`VirtualBoard.m`, `SgApp.m`, `client.py`)을 고치기 때문이다. 설계 문서는 그 전에 써도 된다. (12-05 12:23 무렵 충족: 두 단위 3.4 승인, 커밋 `0c790c3`. `aidlc-state.md`와 `git log`로 확인. 코드는 여전히 이 작업 단위별 3.3 승인 뒤에 쓴다)

## 단계 진행

<!--
[ ] 시작 전, [-] 진행 중, [?] 승인 대기, [R] 수정 중, [x] 완료, [S] 진행 중 건너뜀
프로필에서 처음부터 뺀 단계는 [ ]로 두고 뒤에 "— 제외"를 붙입니다.
-->

### 0. 초기화

- [x] 0.1 기록 폴더 생성

### 1. 구상

- [ ] 1.1 의도 정리 — 제외
- [ ] 1.2 타당성·제약 — 제외
- [ ] 1.3 범위 정의 — 제외

### 2. 설계

- [x] 2.1 기존 코드 분석
- [x] 2.2 요구사항 분석
- [x] 2.3 구조 설계
- [x] 2.4 작업 단위 분해
- [x] 2.5 진행 계획

### 3. 구현

<!-- 작업 단위와 순서는 2.4–2.5에서 정했다(`inception/units.md`, 승인 2026-12-05). -->

#### sdrp-udp (B1, 공유 통신 형식: MATLAB `+sdrp/`, `sdrp_udp.py`, 시험 벡터)

- [x] 3.1 기능 설계
- [x] 3.2 비기능 설계
- [x] 3.3 구현 계획
- [x] 3.4 구현

#### viewer-udp (B2, 젯슨 표시기와 UDP 시험 상대)

- [x] 3.1 기능 설계
- [x] 3.2 비기능 설계
- [x] 3.3 구현 계획
- [x] 3.4 구현

#### sg-udp (B3, MATLAB SG. `SgApp.m`은 `sg-scpi` 3.4 커밋 뒤)

- [x] 3.1 기능 설계
- [x] 3.2 비기능 설계
- [x] 3.3 구현 계획
- [x] 3.4 구현 (2026-12-07 02:58 사전 지시로 넘김, 10:16 사용자 승인)

#### 전체

- [-] 3.5 빌드·시험
- [ ] 3.6 CI 설정 — 제외

### 4. 운영

- [ ] 4.1 보드 적용 (젯슨 적용)
- [ ] 4.2 성능 검증 (젯슨 실측)
- [ ] 4.3 피드백 — 제외 (필요해지면 확인받고 넣는다)

## 현재 상태

- **현재 단계**: 3.5 빌드·시험 (진행 중, 2026-12-07T05:43+09:00 시작). `sg-udp` 3.4는 02:58에 사전 지시로 넘기고 커밋했고(`b01e139`), 10:16에 사용자가 승인함
- **다음 단계**: 젯슨을 가져오는 날: `/jetson-preflight` → 실제 연결 확인(3.5 질문 Q1 A, Q2 A. 도구와 순서는 [`construction/tools/README.md`](construction/tools/README.md)의 "3.5 실제 연결 확인": 커밋한 판을 `~/jetson-study/output/run-092/src`에 풀어 `check35.sh`의 `off`, `on`, `t4`, `tcp`) → `result-reviewer` → 3.5 승인 요청(질문 Q5·Q6의 사전 지시 적용도 함께 확인) → 4.1 젯슨 적용(`sw/shared/test-vectors`도 함께) → 4.2(NFR-01·02·11 30분 먼저, `construction/tools/nfr01.sh`)
- **대기 중인 결정**: 팀 Issue 번호를 받으면 `docs/proposals/README.md`와 여기에 적는다
- **마지막 갱신**: 2026-12-07T11:17+09:00

## 이어서 할 일

- 작업 시작(2026-12-05 12:13): 프로필, 단계, 결정 (a)·(b), 규칙 예외를 사용자가 "승인"으로 확인. 규칙 예외는 `AGENTS.md`(프로젝트 규칙의 통신 형식 항목 아래)와 `docs/aidlc/rules.md`(결정 사항)에 넣음.
- 작업 전에 대화에서 정한 것(2.2 요구사항에 출처와 함께 옮긴다): `audit.md`의 12:13 "결정" 항목.
- 2.1 산출물: `inception/reverse-engineering.md` (12:22 작성, 12:30 머리말 보완, 14:02 무렵 승인, 승인 때 커밋). 젯슨에서 네트워크 설정값을 읽기만 함(12:16, 4절).
- 2.2(14:09 시작): 설계 전 확인으로 팀 SDR 저장소 main을 다시 봤다(`0e0ad1d` 그대로, PR #6과 Issue #5 열림, Issue #5 댓글 0. 14:07 GitHub API). Q1–Q3을 물었고 사용자가 15:38 무렵 "모두 권장"으로 답했다(Q1 A, Q2 A, Q3 A·B·C·D). `inception/requirements.md`를 썼다(FR-01–FR-27, NFR-01–NFR-11, 가정·질문 A-01–A-11). 제안 원고의 권장값은 출처를 달아 옮겼고, MATLAB에서 지키기 어려운 값(keepalive 시간 A-07, 10 ms 버스트 A-08)이 나오면 3.1–3.2에서 다시 묻는다. 승인 때 확인할 가정: A-01(SG의 "UDP 허용"은 꺼진 채 시작), A-02(연결이 있는 동안 잠금), A-03(UDP를 고르면 표시기 블록 크기 기본값을 한도로), A-04(NFR-01의 손실 0은 잃은 데이터그램과 SG 건너뜀 모두 0, SG와 표시기를 조작하지 않는 동안). 2.3에서 정할 것: UDP 코드와 시험 상대를 둘 곳(A-10, 공유 세 파일은 여기서 고치지 않는 규칙), SG가 보내는 간격(NFR-08). 16:24 무렵 사용자가 "승인"(가정 A-01–A-04 확인 포함).
- 2.3(16:32 시작): 팀 SDR 저장소 main 다시 확인(`0e0ad1d` 그대로, 열린 것은 PR #6과 Issue #5뿐. 16:26–16:32 사이 GitHub API). `inception/decisions.md` 초안: ADR-01(명령은 TCP, DATA만 UDP. 작업 시작 때의 결정을 기록으로 옮김), ADR-02(Python 쪽 UDP 코드를 둘 곳, Q1), ADR-03(SG의 UDP 송신은 .NET UDP 소켓), ADR-04(SG는 MATLAB timer로 10 ms 분량씩 보냄. 3.2에서 PC로 재고 NFR-01과 부딪히면 다시 물음), ADR-05(표시기는 수신 스레드 하나에서 select로 TCP·UDP를 함께 기다림). 다른 세션이 `sg-scpi`(작업 261203, B4)의 기능 설계를 시작했고(그쪽 `construction/sg-scpi/design-questions.md`), 그 Q1 A는 `SgApp`의 timer가 50 ms마다 원격 명령을 먼저 읽게 한다. 같은 `SgApp.m`의 timer 처리를 이 작업(ADR-04)도 고치므로 2.5에서 순서와 합치는 방법을 정한다. Q1은 16:35 무렵 A(사용자: "A (권장)")로 답을 받아 ADR-02에 반영했다(`sw/shared/sdrp/sdrp_udp.py` 새 파일, UDP 시험 상대는 표시기 시험 폴더). 16:35 무렵 다른 세션이 `sg-scpi` 설계 승인을 요청했다며 순서를 물어 왔다. 그쪽 3.4에서 `SgApp.m`(실행 인수 `ScpiAddress`·`ScpiPort`, `onTick`에서 `scpi.step()`을 `board.step()`보다 먼저, 연결 영역에 "원격 명령" 줄, `statusSnapshot`의 `Scpi*`, `close()`), `README.md`, `docs/interface.md`, `docs/architecture.md`를 고친다. 이 작업의 코드는 작업 단위별 3.3 승인 뒤라 그쪽보다 늦을 것으로 보여, 그쪽이 먼저 고치고 커밋하면 이쪽은 3.1 전에 그 변경을 다시 읽는 것으로 답했다(확정은 2.5, 사용자 승인). 16:37 무렵 다른 세션이 받아들였다고 알려 왔다: `sg-scpi`가 `SgApp.m`·`README.md`·`docs/interface.md`를 먼저 고치고 커밋한다. `scpi.step()`은 시간으로 판단하는 것이 없고 한 번에 처리하는 양의 상한(64 KB, 100줄)이 `step()` 한 번 기준이라 10 ms로 불러도 같으며, 그 시험을 더했다. `VirtualBoard.m`과 `run_signal_board.m`은 고치지 않는다. `SgApp.m`에서 그쪽이 건드리는 곳은 실행 인수 둘, `onTick` 맨 앞의 `scpi.step()`(따로 try), 연결 영역의 "원격 명령" 줄, `statusSnapshot`의 `Scpi*` 필드, `close()`다. 그쪽 설계는 아직 사용자 승인 대기이고, 3.4를 커밋하면 커밋 해시를 알려 주기로 했다. 16:39 무렵 사용자가 "승인"(ADR-01–ADR-05).
- 2.4–2.5(16:51 시작, 함께 승인받음): `inception/units.md` 초안. 작업을 시작할 때 제안한 단위 세 개를 그대로 쓰고 UDP 시험 상대는 ADR-02에 따라 `viewer-udp`에 둔다. 순서는 B1 `sdrp-udp` → B2 `viewer-udp` → B3 `sg-udp`이다. 다른 작업의 `sg-scpi`가 같은 `SgApp.m`, SG README, `docs/interface.md`, `docs/architecture.md`를 먼저 고치고 커밋하므로 겹치지 않는 표시기를 먼저 한다. 요구사항 38개가 모두 단위나 통합 확인(3.5, 4.2)에 연결됨을 스크립트로 대조했다. 요구사항이 2.5로 미룬 측정 조건 세 가지를 `inception/units-questions.md` Q1–Q3로 묻는다. `requirements.md`의 A-10을 "해결"(2.3 ADR-02)로 고쳤다. 다른 작업의 `sg-scpi`는 3.1–3.3이 승인되어(`3b4cb51`) 3.4를 시작했다(`sw/host/matlab-sg/+sgscpi/`가 커밋하지 않은 새 폴더로 보임). 18:10 무렵 사용자가 Q1–Q3에 "다 권장으로 해줘"로 답했다(모두 A: NFR-03은 조건마다 5분, NFR-04는 1 MS/s 1채널과 2 MS/s 2채널에서 TCP·UDP 3번씩, NFR-09는 케이블 뽑기와 젯슨에서 SG 포트 패킷만 잠시 버리기). `units.md`의 측정 조건과 `requirements.md`의 NFR-03, NFR-04, NFR-09에 반영하고 승인을 요청했다. 이때 다른 세션의 `sg-scpi` 3.4는 아직 커밋되지 않았다(`git log` 맨 위 `6382206`). 19:56 무렵 사용자가 "승인"(가정 넷 확인: 2.4와 2.5를 함께 승인, 입력부터 출력까지의 최소 경로를 따로 만들지 않음, B1의 `docs/interface.md` 변경은 차례가 먼저 오면 `sg-scpi` 커밋 뒤로 미룸, 3.5의 UDP 정상 수신 조건은 3.5에서 정함). 단계 경계 확인(설계 → 구현)을 기록했다. `requirements.md`의 A-05 확인 시점을 위험 표대로 `viewer-udp` 3.2로 맞췄다.
- `sdrp-udp` 3.1–3.3: 2.4–2.5 커밋(`88e2dbc`) 뒤 시작. 19:57 팀 SDR 저장소 확인(main `0e0ad1d` 그대로, 열린 것은 PR #6과 Issue #5뿐, 댓글 0. GitHub API). 제안 원고 3–8절, `sw/shared/sdrp/`의 `sdrp.py`·시험·벡터, MATLAB `+sdrp/`와 `tSdrpPacket`, 표시기가 `sdrp.py`를 찾는 방법(`iqviewer/__init__.py`)을 읽었다. 작업 261203처럼 3.1–3.3을 `construction/sdrp-udp/design.md` 하나에 쓰고 함께 승인받는다. 설계를 쓰고 승인을 요청했다. 사용자에게 물을 것은 없었고, AI 도우미가 정한 것 8가지(값 검사를 이 단위에 둠, 만드는 함수는 필드 범위만 봄, 크기 한도는 IPv4만, `seq` 판정은 Python에만 `judge_seq`로, 벡터는 기존 파일에 더하고 `test_vectors.py`는 그대로, 시험은 HEAD를 푼 임시 폴더에서, `docs/interface.md`는 `sg-scpi` 커밋 뒤, 결과는 `measurements.md`)를 승인 때 확인받는다. 20:19 무렵 사용자가 "승인"(8가지 포함). 설계를 `43e136c`로 커밋했다.
- `sdrp-udp` 3.4: 설계 커밋(`43e136c`) 뒤 시작. 고칠 파일(`+sdrp/`, `tSdrpPacket.m`, `sw/shared/sdrp/`)에 다른 세션의 커밋하지 않은 변경이 없음을 `git status`로 확인했다. 다른 세션의 `sg-scpi` 3.4는 아직 커밋 전이다(그쪽 `measurements.md`가 새로 보임). 코드, 벡터, 시험, README를 쓰고 HEAD(`43e136c`)를 푼 임시 폴더에서 돌렸다: MATLAB R2026b 전체 157개 통과(`tSdrpPacket` 16개), PC Python 3.12.10 공유 형식 22개 통과와 표시기 124개 통과·17개 건너뜀, 젯슨 Python 3.6.9 22개 통과(`run-052`). `icd-checker` 검토는 틀림 0개였고 제안에 따라 시험을 보강했다. 고장 낸 사본은 Python 20개, MATLAB 17개를 모두 잡았다. 참고 측정 U1(젯슨, `judge_seq` 호출당 중앙값 1.5–1.7 µs)을 기록했다. `docs/interface.md`는 `sg-scpi`가 아직 커밋되지 않아 미뤘고 문안을 `construction/sdrp-udp/measurements.md`에 두었다. 가져온 세 파일의 README 해시 표가 CRLF 파일의 값인데 "LF 기준"으로 적혀 있어 두 값을 모두 적고 설명을 고쳤다. 20:53 승인 요청. 22:16 무렵 사용자가 "승인"(함께 확인할 것 네 가지 포함: `docs/interface.md`를 미룬 것과 넣는 때, README 해시 표 수정, 계획에 없던 시험 보강과 고장 낸 사본 확인, 사소한 검토 의견 셋을 고치지 않은 것). 이 단위의 파일과 기록만 이름을 지정해 커밋했다(`9c25bff`).
- `viewer-udp` 3.1–3.3: `9c25bff` 뒤 시작(22:18). 팀 SDR 저장소 확인(main `0e0ad1d` 그대로, 열린 것은 PR #6과 Issue #5뿐, 댓글 0. 22:18 GitHub API). `sdrp-udp`처럼 3.1–3.3을 `construction/viewer-udp/design.md` 하나에 쓰고 함께 승인받는다. 고칠 표시기 파일(`sw/jetson/iq-viewer/`)에 다른 세션의 커밋하지 않은 변경이 없다(`git status`). 표시기 코드(`client.py`, `__main__.py`, `window.py`, `view.py`, `report.py`, 시험의 `FakeBoard`)와 제안 원고 7, 8.3–8.8, 11, 12절을 읽고 설계를 썼다. 3.2에서 계획대로 젯슨을 쟀다(`output/run-053`, 측정용 임시 스크립트, 22:26–22:34): 1,472바이트 데이터그램이 최대 버퍼(425,984)에 98개만 들어가고(하나 약 4,347바이트, A-06), PC에서 나간 UDP가 도착했다(A-05). 화면 없이 1 MS/s 1채널은 60초 손실 0(CPU 33–37 %), 2 MS/s 1채널 0.05–0.14 %, 2 MS/s 2채널 0.07–3.7 % 손실(버퍼 넘침)이라 ADR-05는 유지하고 `sg-udp`에 버스트 크기를 넘긴다. 다른 세션의 `sg-scpi`가 커밋되어(`7b9a400`, 그 세션이 알려 옴) B1에서 미룬 `docs/interface.md` UDP 소절을 넣고 `icd-checker`로 검토했다(1차 틀림 3개(크기 한도가 UDP 요청일 때만인 것, 64바이트 상한, 지금 SG는 TRANSPORT에 −38로 답한다는 것)와 제안 11개를 반영했고, 고친 판의 재검토에서 나온 틀림 1개(64바이트 상한은 제안 원고가 아니라 이 저장소가 정한 것)와 제안 5개도 반영했다. 예시 바이트열, 벡터 21개, 한도 계산은 검토자가 따로 계산해 일치. 남은 제안 하나(57행 "TCP keepalive를 쓰지 않으므로"를 TCP 모드로 한정)는 SG 동작이 바뀌는 `sg-udp`에서 고친다). 22:44 승인 요청. 23:05 무렵 사용자가 "승인"("승인 때 확인할 것" 1–12 포함). 설계, `docs/interface.md`, `requirements.md`, 기록을 커밋했다(`330d3a5`).
- `viewer-udp` 3.4: `330d3a5` 뒤 시작(23:05). 고칠 표시기 폴더(`sw/jetson/iq-viewer/`)에 다른 세션의 커밋하지 않은 변경이 없다(`git status`). 코드와 시험을 쓰고 PC·젯슨 단위 시험(175개), 고장 낸 사본(21개), J1(MATLAB SG, `run-055`), J2–J3(`run-056` 첫 회차는 비교에서 뺌, `run-057`), K1–K2(`run-058`)를 했다. 측정 중 `udp_board.py`의 송신 시계(Windows `time.monotonic` 15.6 ms)와 `report.finish`의 `udp_after_stop`을 고쳤다. `icd-checker`와 `result-reviewer` 검토를 반영했다. Q1·Q2를 `implementation-questions.md`에 적고 00:35에 승인을 요청했다. 다른 세션이 사용자의 말("ICD는 UDP도 쓰도록 업데이트가 완료되고 명령어 알려주면 git에 올려볼게", 그 세션이 적은 시각 23:4x)을 전해 와, 팀 저장소에 올리는 시기와 범위를 승인 요청 때 묻는다(`/port-to-sdr`, git은 사용자가 실행). 승인 요청 때 권장안: Q1 A, Q2 A, 팀 저장소는 `icd-checker`가 찾은 팀 질문 4개(`measurements.md` "검토")를 제안 원고에 더한 뒤 `/port-to-sdr`로 명령·커밋 메시지·PR 본문을 안내.
- 다른 PC로 옮기기(12-06 21:25): 사용자가 "다른 pc에서 진행할 수 있게 정리해주고, git push해줘"라고 요청했다. 승인이 아니므로 3.4는 승인 대기(`[?]`) 그대로이고, 이 단위의 코드·시험·문서·기록을 승인 전 상태로 커밋해 push했다(`git log`에서 "승인 대기" 커밋). 다른 PC에서 준비할 것은 `docs/environment.md` "다른 PC에서 작업할 때"에 있다. 이 단위의 결과 원본(`output/run-054`–`run-058`, `output/pc-run-vudp01`, 측정·고장 낸 사본 스크립트의 사본 포함)은 작업 PC에만 있다. 젯슨의 `~/jetson-study/sw/jetson/iq-viewer/`에는 이 커밋과 같은 표시기 파일 17개가 있다(`run-058`의 `files-*-final.sha`, 00:35). 다른 작업 `261205-board-rx`의 커밋하지 않은 기록은 이 커밋에 넣지 않았고 그 세션에 알렸다.
- 커밋: 작업 시작 때 승인받은 것(제안 원고 `docs/proposals/`, 규칙 예외, 이 폴더)을 커밋하고 push했다. 2.1 산출물도 승인 때 커밋했다(`0ce2517`). 2.2는 `bee818b`, 2.3은 `6382206`. 2.4–2.5는 `88e2dbc`. 이후 단계도 승인 때 커밋한다.
- 다른 세션이 기록을 커밋했다(`37a57d1`, `a7f9fc4`, 12-05). `docs/interface.md`를 고칠 때는 그 커밋에서 바뀐 IQ 스트림 비고(52행, 68행 무렵)를 먼저 확인한다. 그 뒤 `sg-app`, `viewer-mod` 3.4가 승인되어 `0c790c3`으로 커밋됐다(12:23 무렵). `sw/`의 코드는 `bee4d5e`와 같고 `sw/host/matlab-sg/README.md`에 세 줄만 더해졌다(2.1 분석 머리말에 반영).
- 참고(다른 세션이 알려 옴, 12-05 11:06): 젯슨·MATLAB 측정이 끝나 써도 된다. A3 동안 젯슨 시계가 PC보다 약 0.40초 늦어졌다가 10:57 무렵 맞춰졌으니, 두 시계를 맞대는 측정은 회차마다 시계를 다시 잰다(`docs/environment.md` "긴 측정 중의 시각").
- `viewer-udp` 3.4 승인(12-06 21:27): 사용자가 "권장대로 진행해줘"로 답했다. Q1 A, Q2 A, 3.4 승인, 팀 저장소는 권장안대로. 승인 기록을 커밋했다. 이어서 제안 원고 보강과 `/port-to-sdr` 안내, `sg-udp` 3.1–3.3을 시작했다.
- `sg-udp` 3.1–3.3(21:30 시작): `VirtualBoard.m`, `SgApp.m`, `run_signal_board.m`, `+sdrp`, 시험 도우미를 읽고(`sg-scpi`가 바꾼 것 위에 더함), 3.2에서 PC로 .NET 소켓과 timer를 쟀다(`output/pc-run-sgudp01`, 커밋하지 않음): keepalive 2·1·3을 번호로 정할 수 있음(A-07), 데스크톱 MATLAB의 5 ms timer는 약 5.3 ms·`-batch`는 15.8 ms(A-08), 닫힌 포트로 보내도 실패하지 않고 `Receive`가 10054(A-09), `SendTo` 하나 약 40 µs. `construction/sg-udp/design.md`를 쓰고 `requirements.md`의 A-07–A-09 상태를 고쳤다. 질문 파일은 만들지 않았고 AI 도우미가 정한 것 12가지를 "승인 때 확인할 것"에 모았다. 21:46 승인 요청. 이때 젯슨은 USB로 연결돼 있지 않았다. 21:51 사용자가 "승인"("승인 때 확인할 것" 1–12 포함). 설계와 기록을 커밋하고 3.4를 시작했다.
- `sg-udp` 3.4 진행(12-06 23:35, 사용 한도로 멈춤, 00:40 예약 재개): 시험 전체 `-batch` 242개 통과(t3). 데스크톱 2번은 241 통과·U14 미완료 — `tSgApp` 뒤에 돌면 Windows가 루프백 ICMP를 아예 보내지 않음(ICMP 통계 그대로, `output/pc-run-sgudp04/icmp-watch.log`). 원인 미확인, U14 안내 글("다른 프로그램이…")을 고쳐야 함. G 첫 시도(`output/run-064/attempt1`)는 방화벽 창(23:23:53 MATLAB 인바운드 차단 → 23:25:26 허용)으로 실패, 그때 SG keepalive가 차단 규칙이 생긴 4.8초 뒤에 끊었으나 알림에 소켓 오류 번호가 없음(SO_ERROR 0 → `dropConnection`에서 Receive로 번호를 얻게 고칠 것). G1–G2 재실행(`run-064`)은 연결 정상이나 SG가 12–18 % 건너뜀(50 ms timer 95번째 81–103 ms, 첫 시도 2·3회차는 40–50 ms·건너뜀 0) — 원인 조사 필요. 남은 일: G 결과 요약(`gsum.py`), G3, 건너뜀 원인, U14·SO_ERROR 수정, FR-11, P7, `-batch` 측정, 고장 낸 사본, 문서(README 일부 씀, `interface.md` 일부, `environment.md`), `measurements.md`, 검토, 승인 기록, 커밋. 젯슨은 다른 세션이 측정 중일 수 있으니 쓰기 전에 묻는다.
- `sg-udp` 3.4 마무리(12-07 00:40 재개–02:58): E1로 상태 칸 다시 쓰기가 UDP 송신을 막는 것을 찾아 구현 질문 Q2(권장안 A를 사전 지시로 가정 적용, 01:08), 끊긴 까닭의 오류 번호를 `Receive`로 읽게 고침, G1–G3 다시(`run-069`, 건너뜀 0), 창 최소화 비교(README 안내를 반대로, 01:18), P7, FR-11, `-batch` 송신, 고장 낸 사본 M00–M28, ICMP 알림 E2(Windows의 알림 수 제한). `icd-checker`(A–G)에서 건너뛸 때 신호원 번호가 어긋남을 찾아 Q3(권장안 A 가정 적용, 02:14, 신호원 `skip(n)`). `result-reviewer` 지적 반영. Q3 뒤 판 `-batch`·데스크톱 253개 중 251 통과(기존 밀림 시험 2개 실패, U14 통과), 고장 낸 사본 M29–M35 모두 잡음. 다른 세션(261205-board-rx)이 젯슨과 포트 5000을 넘겨 줬고(02:42), 이쪽이 06:00까지 쓰며 결과 폴더 run-090–run-099를 쓴다고 알렸다. 그 세션의 `sg-exe`는 이 커밋을 기준으로 설계한다.
- 3.5(12-07 05:43 시작): PC Python과 젯슨 Python 단위 시험을 커밋 `b01e139`로 다시 돌려 모두 통과(젯슨 첫 실행은 시험 벡터 폴더를 빠뜨린 준비 실수로 12개 오류, 다시 돌려 통과). MATLAB은 `sg-udp` 3.4의 Q3 뒤 실행을 옮김(코드가 README 한 줄 말고 같음). 09:36 사용자가 젯슨을 두고 와 젯슨 없이 할 수 있는 것부터 했다: FR-26 문서 검토(19개)와 3.5 `icd-checker`(틀림 0, 모호 2, 제안 2)를 문서 여섯 개에 반영, 요구사항 연결 대조. 질문 Q1–Q4는 10:12 "모두 권장"(모두 A). 나중에 할 일(Q3 A): `sw/jetson/iq-viewer/tests/udp_board.py`가 보내지 못한 데이터그램에도 `seq`를 쓰는 것(SG처럼 `first_sample`만 옮기게)과 10줄 머리 주석의 낡은 문구를 다음에 시험 보드를 손볼 때 고친다.
- 10:14–10:16: 사용자가 "아 pc 계정 이름 빼줘. 질문 5개 넣어줘."에 이어 "권장안 승인". `sg-udp` 3.4 승인(Q2 A, Q3 A, 달라진 것 1–7, FR-11 기존 결함, NFR-10). 권장안대로 제안 원고 13절에 질문 18–23(검토의 다섯과 3.5 검토가 덧붙인 하나)을 넣고 14절에 2026-12-07 결과를 더함. `docs/environment.md`에서 PC 계정 이름 6곳을 지움(과거 커밋에는 남아 있음).
- 10:39 사전 지시("오후 3시까지 자동으로 권장 승인해서 진행해"): 15:00까지 권장안으로 진행하고 그때 보고한다. 교정 한 줄(계정 이름)을 `docs/aidlc/rules.md`에 넣음(사용자 확인 전). 젯슨이 없어 젯슨을 가져오는 날의 준비(실제 연결 확인·4.2 스크립트)를 `output/`에 한다.
- 10:46–11:17 (사전 지시): 3.5 질문 Q5(도구를 지금 만들고 PC 안에서 도구만 확인), Q6(도구를 `construction/tools/`에 커밋)을 적고 A를 적용. `probe_sg.py`, `check35.sh`, `sg_window_shot.ps1`, `sg_snapshot.m`을 새로 쓰고 `output/`에 있던 4.2 도구를 옮김. PC 안 도구 확인 두 회차 모두 맞음(`pc-run-udp36`, `pc-run-udp37`). T8 시각 맞물림과 `exportapp`가 SG를 멈추는 것을 찾아 도구를 고침.
