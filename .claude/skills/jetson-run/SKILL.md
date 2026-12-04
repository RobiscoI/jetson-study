---
name: jetson-run
description: PC에서 고친 코드를 젯슨에 옮겨 시험이나 프로그램을 실행하고, 환경 정보와 결과를 output/run-NNN/에 모아 가져옵니다. "젯슨에서 돌려 봐", "젯슨에서 시험 실행", 젯슨 측정 요청에 사용합니다.
---

# 젯슨에서 실행하고 결과 가져오기

젯슨에는 인터넷과 git이 없어서 코드는 PC에서 `scp`로 옮깁니다.
PC와 젯슨이 같은 파일로 실행했다는 것을 기록으로 남기는 것이 이 절차의 목적입니다.

## 시작하기 전에

1. `/jetson-preflight`를 이번 대화에서 아직 하지 않았으면 먼저 합니다.
2. 옮길 코드에 커밋하지 않은 변경이 있으면 사용자에게 알립니다. 측정 기록에는 커밋 해시를 적어야 하므로, 측정이 목적이면 먼저 커밋합니다. 빠른 확인이 목적이면 "커밋 안 된 변경 있음"으로 기록합니다.
3. 젯슨용 Python 파일은 PC에서 먼저 확인합니다.

   ```bash
   python -m unittest discover -s <시험 폴더> -v        # PC (Python 3.12)
   ```

## 절차

`<대상>`은 사용자의 SSH 설정에 있는 젯슨, `<폴더>`는 옮길 폴더(예: `sw/jetson/iq-viewer`)입니다.
젯슨의 작업 위치는 `~/jetson-study/`이고, 저장소와 같은 상대경로를 씁니다.

1. 실행 번호를 정합니다. PC의 `output/`에서 가장 큰 `run-NNN` 다음 번호를 씁니다.

2. 코드를 옮깁니다. 폴더를 통째로 바꿔 옛 파일이 남지 않게 합니다.

   ```bash
   ssh <대상> 'mkdir -p ~/jetson-study/<폴더의 부모> && rm -rf ~/jetson-study/<폴더>'
   scp -r -q <폴더> <대상>:~/jetson-study/<폴더>
   ```

   `sw/shared/`의 시험 벡터를 쓰는 코드라면 그 폴더도 같은 방법으로 옮깁니다.

3. 옮긴 파일이 같은지 확인합니다. 양쪽에서 같은 목록의 해시를 비교합니다.

   ```bash
   list='find . -type f -not -path "*/__pycache__/*" | LC_ALL=C sort | xargs sha256sum | sed "s/ [ *]/  /"'
   (cd <폴더> && eval "$list") > "$TMP/pc.sha"
   ssh <대상> "cd ~/jetson-study/<폴더> && $list" > "$TMP/jetson.sha"
   diff "$TMP/pc.sha" "$TMP/jetson.sha" && echo 같음
   ```

   - `LC_ALL=C sort`와 `sed`는 PC(Git Bash)와 젯슨의 출력 형식을 맞추기 위한 것입니다. PC의 `sha256sum`은 이름 앞에 `*`를 붙이고 정렬 순서도 달라, 그대로 비교하면 내용이 같아도 다르다고 나옵니다(2026-12-04 확인).
   - 옮기기 전에 PC의 `__pycache__` 폴더를 지웁니다.
   - 해시가 다르면 멈춥니다. 줄바꿈 변환(CRLF)이 원인인 경우가 많습니다.

4. 젯슨에서 실행합니다. 환경 정보를 먼저 남기고, 명령의 출력을 파일로 받습니다.

   ```bash
   ssh <대상> 'bash -s' <<'EOF'
   set -u
   RUN=~/jetson-study/output/run-NNN
   mkdir -p "$RUN" && cd ~/jetson-study
   { uname -a; head -n1 /etc/nv_tegra_release; } > "$RUN/system.txt"
   python3 --version > "$RUN/python.txt" 2>&1
   date -Is > "$RUN/started.txt"
   free -m > "$RUN/free-before.txt"
   export PYTHONIOENCODING=utf-8
   ( <실행할 명령> ) > "$RUN/stdout.log" 2> "$RUN/stderr.log"
   echo $? > "$RUN/exit-code.txt"
   free -m > "$RUN/free-after.txt"
   cat /sys/devices/virtual/thermal/thermal_zone*/temp > "$RUN/temp.txt" 2>/dev/null
   date -Is > "$RUN/finished.txt"
   EOF
   ```

   - 단위 시험: `python3 -m unittest discover -s <폴더>/tests -v`
   - 화면이 필요한 프로그램(표시기): SSH에서 띄우려면 `DISPLAY=:0`을 앞에 붙입니다. 젯슨 데스크톱에 로그인돼 있어야 합니다.
   - 오래 도는 프로그램: `timeout <초>`를 붙여 끝나는 시각을 정합니다. 끝나지 않는 명령을 그대로 두지 않습니다.
   - 부하를 걸고 재는 측정: 같은 접속에서 `tegrastats --interval 1000 > "$RUN/tegrastats.log" &`로 기록을 시작하고, 끝나면 그 프로세스를 끝냅니다. `sudo` 없이 나오는 값만 씁니다.

5. 결과를 가져옵니다.

   ```bash
   mkdir -p output && scp -r -q <대상>:~/jetson-study/output/run-NNN output/
   git rev-parse HEAD > output/run-NNN/commit.txt
   git status --short > output/run-NNN/uncommitted.txt
   ```

6. `exit-code.txt`, `stdout.log`, `stderr.log`를 읽고 결과를 보고합니다.

## 결과를 적는 방법

- 실행 위치를 반드시 적습니다: "젯슨(Python 3.6.9)", "PC(Python 3.12)", "MATLAB R2026b". PC나 WSL의 결과를 젯슨 결과로 쓰지 않습니다.
- 표는 `시험 | 조건 | 예상 | 측정 | 판정 | 차이 설명` 여섯 칸으로 씁니다. 예상과 다른 줄은 지우지 않고 설명합니다.
- 시간 측정은 첫 실행을 빼고 횟수, 중앙값, 95번째 백분위수를 적습니다. 전원 모드와 온도를 함께 적습니다.
- 관측하지 못한 값은 0이 아니라 "관측 못 함"으로 적습니다.
- `output/`은 커밋하지 않습니다. AI-DLC 기록(`construction/<unit>/measurements.md`, `build-and-test.md`)에는 요약과 `output/run-NNN`이라는 위치, 커밋 해시를 적습니다.

## 하지 않는 것

- 젯슨에서 `sudo`, `apt`, `pip install`을 실행하지 않습니다. 필요하면 사용자가 실행할 명령을 안내합니다.
- 젯슨의 `~/jetson-study/` 밖의 파일을 지우거나 고치지 않습니다.
- 큰 IQ 파일을 PC로 가져오지 않습니다. 크기와 해시만 기록합니다.
