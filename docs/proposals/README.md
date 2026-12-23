# 팀 제안

팀 SDR 저장소(`eroun99/SDR`)에 Issue로 올릴 제안의 원고입니다.
올리는 일은 사용자가 직접 합니다(`AGENTS.md`의 git 규칙). 올린 뒤에는 아래 표에 Issue 번호를 적습니다.

| 제안 | 파일 | 상태 |
| --- | --- | --- |
| ICD 확장: DATA를 UDP로도 받기 (명령은 TCP 유지, 하위 호환, v1.1 다음 판 후보) | [`sdr-icd-udp-draft.md`](sdr-icd-udp-draft.md) 초안 전문, [`sdr-icd-udp-issue.md`](sdr-icd-udp-issue.md) Issue 본문, [`sdr-icd-udp-results.md`](sdr-icd-udp-results.md) 개인 연습 환경에서 잰 결과(2026-12-24 작성, 사용자 확인 전) | 올리기 전 (2026-12-05 작성, 2026-12-06·07 보완) |

판 번호 v1.1은 표기 정정 PR #6이 쓰고 있어서, 이 제안은 그다음 판 후보로 적었습니다.

## 올리는 법 (사용자가 실행)

저장소 루트에서:

```powershell
gh issue create --repo eroun99/SDR --title "[작업]: ICD 확장 제안 — DATA를 UDP로도 받을 수 있게(명령은 TCP 유지, 하위 호환)" --label enhancement --body-file docs/proposals/sdr-icd-udp-issue.md
gh issue comment <번호> --repo eroun99/SDR --body-file docs/proposals/sdr-icd-udp-draft.md
gh issue comment <번호> --repo eroun99/SDR --body-file docs/proposals/sdr-icd-udp-results.md
```

- 라벨을 붙일 권한이 없다는 오류가 나면 `--label enhancement`를 빼고 다시 실행합니다.
- 웹에서 올릴 때는 New issue에서 "작업 제안" 양식을 고르고, Issue 본문 파일의 절을 같은 이름의 칸에 옮겨 붙입니다. 초안 전문은 첫 댓글로 붙입니다.
