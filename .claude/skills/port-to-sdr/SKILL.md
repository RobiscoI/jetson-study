---
name: port-to-sdr
description: jetson-study에서 만든 것 중 필요한 부분만 팀 SDR 저장소로 옮기는 절차입니다. git 명령은 사용자가 직접 실행합니다. "SDR에 올리자", "SDR 저장소로 옮겨" 같은 요청에 사용합니다.
---

# SDR 저장소로 옮기기

이 저장소에서 연습한 결과 중 팀에 필요한 부분만 SDR 저장소(`eroun99/SDR`)로 옮깁니다.
SDR 저장소는 팀이 정한 규칙을 따릅니다. AI-DLC 기록, `AGENTS.md`, `.claude/`는 옮기지 않습니다.

## 지켜야 할 것

- **SDR 저장소의 git 명령은 사용자가 직접 실행합니다.** AI 도우미는 브랜치 생성, `git add`, 커밋, push, Pull Request 생성을 실행하지 않습니다. 실행할 명령과 커밋 메시지, PR 본문을 안내합니다. `git status`, `git diff`, `git log`, `git fetch` 같은 확인용 명령은 실행해도 됩니다.
- SDR 저장소의 파일을 고치기 전에 무엇을 어디에 둘지 사용자에게 보여 주고 확인받습니다.
- SDR 저장소의 `main`에 직접 올리지 않습니다. 작업 브랜치와 Pull Request를 씁니다.

## 절차

1. **SDR 저장소의 최신 상태를 확인합니다.**

   ```bash
   git -C <SDR 폴더> fetch origin
   git -C <SDR 폴더> status -sb
   git -C <SDR 폴더> log --oneline -5 origin/main
   ```

   그 저장소의 `README.md`(협업 방법), `docs/repository-layout.md`(폴더 구성), `docs/requirements.md`, `docs/ICD/`를 읽습니다. 이 저장소의 [`docs/references/sdr-icd-v1.0.md`](../../../docs/references/sdr-icd-v1.0.md)를 옮겨 적은 뒤로 ICD가 바뀌었으면 먼저 사용자에게 알립니다.

2. **옮길 것을 고릅니다.** 사용자와 함께 목록을 만듭니다.

   | 옮기는 것 | 옮기지 않는 것 |
   | --- | --- |
   | 팀이 쓸 프로그램의 소스와 단위 시험 | `docs/aidlc/`, `AGENTS.md`, `CLAUDE.md`, `.claude/` |
   | 그 프로그램의 `README.md`(설치, 실행, 시험 방법) | 연습용 실험, 측정 원본(`output/`) |
   | 팀 문서에 반영할 내용(인터페이스, 구성)의 요약 | 개인 환경 정보(`docs/environment.md`의 주소, 계정) |

3. **옮기기 전에 확인합니다.**

   - 이 저장소에서 단위 시험이 통과하고, 젯슨에서 실행한 기록이 있는가. 없으면 "젯슨 미확인"으로 적습니다.
   - 개인 PC의 절대경로, 계정 이름, 주소, 비밀번호·키가 없는가.

     ```bash
     grep -rnI -i -E '[a-z]:[\\/]users|/home/[a-z]|passw|token|BEGIN .*PRIVATE' <옮길 폴더>
     ```

   - 외부에서 가져온 코드의 출처와 라이선스가 파일에 적혀 있는가.
   - 팀 ICD와 다르게 동작하는 부분이 없는가. `icd-checker` 에이전트로 확인합니다.
   - 팀 문서의 내용과 겹치거나 어긋나는 문서가 없는가.

4. **파일을 복사합니다.** 사용자가 목록을 확인한 뒤, SDR 저장소의 폴더 구성에 맞는 위치에 복사합니다. 이 저장소의 `sw/host/`는 SDR의 `sw/host/`와 같은 자리입니다. SDR에 없는 폴더(`sw/jetson/` 등)를 새로 만들어야 하면 `docs/repository-layout.md`와 `sw/README.md`에 추가할 내용도 함께 준비합니다.

5. **팀 문서를 고칩니다.** 필요한 곳만, 그 문서의 문체에 맞춰 고칩니다. 확인하지 않은 동작을 "검증됨"으로 쓰지 않습니다.

6. **`git status`와 `git diff`로 바뀐 내용을 보여 줍니다.** 의도하지 않은 파일이 없는지 사용자와 확인합니다.

7. **사용자가 실행할 명령을 안내합니다.** 그대로 붙여 넣을 수 있게 PowerShell 기준으로 씁니다.

   ```powershell
   git switch --no-track -c <종류>/<내용> origin/main
   git add <파일 또는 폴더를 하나씩>
   git status
   git commit -m "<제목>" -m "<본문>"
   git push -u origin <종류>/<내용>
   ```

   - 브랜치 이름과 커밋 메시지는 그 저장소의 기존 기록(`git log`)과 `README.md`의 규칙을 따릅니다.
   - PR 본문에는 무엇을 옮겼는지, 어디서 확인했는지(PC, 젯슨, 미확인), 팀 문서의 어느 부분을 바꿨는지 적습니다.
   - 연결할 Issue가 있으면 번호를 적습니다.

8. **이 저장소에 기록합니다.** 진행 중인 작업의 `audit.md`에 옮긴 날짜, 옮긴 파일, 이 저장소의 커밋 해시, SDR의 브랜치 이름을 적습니다. 이 기록은 이 저장소의 규칙대로 AI 도우미가 커밋합니다.

## SDR 저장소에 있는 안전장치

SDR 폴더의 `.claude/settings.local.json`(그 PC에만 있고 커밋되지 않음)에 AI 도우미의 `git add`, `git commit`, `git push`, 브랜치 생성, `gh pr create`를 막는 규칙이 있습니다. 막혔다는 메시지가 나오면 우회하지 않고 사용자에게 명령을 안내합니다.
