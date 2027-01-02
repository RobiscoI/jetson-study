# 작업 기록

작업(intent)마다 폴더를 하나 만들어 단계별 산출물, 질문과 답, 승인 기록을 남깁니다.
절차는 [`../README.md`](../README.md)를 따릅니다.

## 폴더 이름

`<YYMMDD>-<label>` 형식을 사용합니다. 날짜는 작업 시작일이고, label은 영문 소문자와 `-`로 적습니다.

예: `261201-rx-ddc`, `261203-fix-dma-overflow`

## 폴더 구성

```text
<YYMMDD>-<label>/
  aidlc-state.md                    # 진행 상태 (기준 파일)
  audit.md                          # 결정·승인 기록 (추가만 함)
  ideation/                         # 1. 구상 (선택)
    intent.md
    feasibility.md
    scope.md
  inception/                        # 2. 설계
    reverse-engineering.md
    requirements.md
    requirements-questions.md
    decisions.md
    units.md
  construction/                     # 3. 구현
    <unit>/design.md                #    작업 단위별 설계와 구현 계획
    <unit>/measurements.md          #    단위의 시험과 측정 결과 (있을 때)
    <unit>/tools/                   #    측정과 확인에 쓴 스크립트 (있을 때)
    tools/                          #    여러 단위가 함께 쓴 스크립트 (있을 때)
    build-and-test.md
  operation/                        # 4. 운영
    deployment.md
    validation.md
  archive/                          # 다시 수행한 단계의 이전 파일
```

- 수행하지 않는 단계의 폴더와 파일은 만들지 않습니다.
- 질문 파일은 해당 단계 산출물 옆에 `<단계>-questions.md`로 둡니다.
- 작업이 끝나도 기록은 지우지 않습니다. 새 대화나 다른 PC에서 이어 갈 때와, 적힌 수치의 근거를 다시 볼 때 씁니다.
- 끝낸 단계를 다시 수행하면 이전 파일을 `archive/<YYYY-MM-DD>-<단계>/`로 옮긴 뒤 새로 작성합니다.
- 큰 로그, 파형, I/Q 녹화 파일은 넣지 않고 보관 위치(`output/run-NNN/`)만 적습니다. `output/`은 잰 PC에만 있으므로, 다시 잴 때 필요한 스크립트만 `tools/`에 둡니다.
