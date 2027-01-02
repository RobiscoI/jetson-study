# jetson-study

PC(Windows, MATLAB)와 Jetson Nano 2GB로 무선 신호처리를 연습하는 개인 학습 프로젝트입니다.
여기서 먼저 만들어 보고, 팀 SDR 프로젝트에 필요한 부분만 SDR 저장소로 옮깁니다.

## 작업

| 작업 | 내용 | 상태 |
| --- | --- | --- |
| [`261203-matlab-sg-jetson`](docs/aidlc/intents/261203-matlab-sg-jetson/aidlc-state.md) | MATLAB으로 만든 가상 SG(가상 보드)가 IQ를 보내고, 젯슨 표시기가 스펙트럼·성상도·히스토그램 등을 그린다 | 끝남(2027-01-01). 2 MS/s 30분 무손실은 USB 연결이 끊겨 실패로 남김 |

다른 작업의 기록은 [`docs/aidlc/intents/`](docs/aidlc/intents/)에 있습니다.

## 폴더

| 폴더 | 내용 |
| --- | --- |
| `sw/host/` | PC에서 실행하는 프로그램 |
| `sw/jetson/` | 젯슨에서 실행하는 프로그램 |
| `sw/shared/` | PC와 젯슨이 함께 쓰는 통신 모듈(`sdrp/`), 스펙트럼 결과 형식(`spec/`), 시험 벡터(`test-vectors/`) |
| `docs/` | [구성](docs/architecture.md), [인터페이스](docs/interface.md), [환경](docs/environment.md), [보드 연결 절차서](docs/board-hookup.md), 참고 자료 |
| `docs/aidlc/` | 작업 절차(AI-DLC), 규칙, 템플릿, 작업 기록 |
| `.claude/` | AI 도우미용 명령, 스킬, 보조 에이전트, 훅 |

`output/`(실행 결과), `build/`(빌드 결과물), `vendor/`(받아 둔 설치 파일)는 작업하는 PC에만 두고 커밋하지 않습니다(`.gitignore`).

## 작업 방법

AI 도우미와 함께 [AI-DLC 절차](docs/aidlc/README.md)로 진행합니다. 규칙은 [`AGENTS.md`](AGENTS.md)와 [`docs/aidlc/rules.md`](docs/aidlc/rules.md)에 있습니다.

| 명령 | 하는 일 |
| --- | --- |
| `/aidlc [작업 설명 \| 상태]` | AI-DLC 절차로 작업을 시작하거나 이어서 진행 |
| `/jetson-preflight` | 젯슨 연결, 시각, 메모리, 설치된 패키지 확인 |
| `/jetson-run` | 코드를 젯슨에 옮겨 실행하고 결과를 가져옴 |
| `/jetson-offline-install` | 인터넷이 없는 젯슨에 패키지를 옮겨 설치하는 절차 |
| `/port-to-sdr` | 필요한 부분을 SDR 저장소로 옮기는 절차 (git은 직접 실행) |

## 관련 저장소와 자료

- 팀 SDR 프로젝트: `eroun99/SDR`. 통신 형식은 그 저장소의 ICD v1.0을 따릅니다([옮겨 적은 내용](docs/references/sdr-icd-v1.0.md)).
- 개인 학습 교재 코드: `wireless-dsp-learning-hub`의 `jetson/` 폴더(Edge DSP 교재, ICD 실습 코드).
