# sg-exe 확인 도구

`sg-exe` 3.4에서 실행 파일(`sg.exe`)을 확인할 때 쓴 스크립트의 사본입니다(2026-12-07, 작업용 PC, `output/run-076`).
**제품 코드가 아니고** SDR 저장소로 옮기지 않습니다. 다른 PC에서 `sg.exe`를 다시 만들었을 때 같은 확인을 되풀이할 수 있게 여기에 둡니다.

- Windows 전용입니다(Python의 `ctypes`·`winreg`, PowerShell). Python 표준 라이브러리만 씁니다(numpy 없이 돕니다).
- PC 안(127.0.0.1, 포트 5100과 5125)에서 씁니다. `extra_check.py`의 "인수 없이 실행"만 기본 포트를 엽니다: 127.0.0.1:5025, 그리고 젯슨을 USB로 이은 PC에서는 192.168.55.100:5000도(2027-01-02에 그랬음). 젯슨 측정과 겹치지 않게 돌립니다. 젯슨은 `e5_*`만 씁니다.
- `sgexe_check.py`, `extra_check.py`, `shot.ps1`은 `run-076`에서 쓴 그대로입니다. 2027-01-02에 작업용 PC에서 `sg.exe`를 다시 만들었을 때 이 폴더의 스크립트를 고치지 않고 다시 썼습니다(`output/run-154`. 기록은 `../measurements.md`의 "작업용 PC에서 다시 빌드 (2027-01-02, `run-154`)").

| 파일 | 하는 일 |
| --- | --- |
| `sgexe_check.py <sg.exe> <결과 폴더> <저장소 폴더> <단계…>` | 단계 `startup`(E2: 창과 포트, 시작 시간 6번), `rate`(E3: 1 MS/s 60초 `rx_rate.py`, CPU와 메모리. E4: `scpi_check.py`), `badbind`(E6: 없는 주소, 주소를 바꿔 실행), `args`(인수 오류와 사용법의 알림 창, 끝낸 값). 실행마다 창을 닫아 끝나는 시간을 잼(E7). 결과는 표준 출력의 `CHECK {json}` 줄 |
| `extra_check.py <sg.exe> <결과 폴더> <저장소 폴더>` | 신호 종류별 전송(디지털 변조 셋, AM, FM, 잡음, CW+잡음), `--scpi-bind`, 인수 없이 실행, 나머지 인수 오류, 끝난 뒤 자식 프로세스, 창 전체 그림 |
| `shot.ps1 -Handle <창 핸들> -Out <파일>` | 창을 PNG로 찍음(위 두 스크립트가 부름) |
| `e4_matlab.sh` | E4의 나머지 반쪽: MATLAB에서 띄운 SG(127.0.0.1:5100, 5125)에 `scpi_check.py`를 돌려 `sg.exe`의 결과 표와 견줌(약 35초) |
| `e5_all.sh`, `e5_orin.py`, `e5.sh` | E5를 Jetson Orin Nano Super로: 젯슨에 `e5.sh`를 옮기고, PC에서 `sg.exe`를 띄워 RF를 켜고, 젯슨 표시기로 준비 10초와 창 60초를 받고, 결과를 가져옴 |
| `closerep.py` | 창을 닫은 뒤 프로세스가 끝날 때까지의 시간을 되풀이해 잼(`-h` 알림 창 8번, SG 창 4번, 한도 180초) |

위 표의 마지막 세 줄(`e4_matlab.sh`, `e5_*`, `closerep.py`)은 2027-01-02에 `output/run-154`에서 쓴 그대로의 사본이라 그 폴더 이름이 글자로 들어 있습니다. 다시 쓸 때는 실행 번호를 바꾸고, `e5.sh`는 `output/run-NNN/orin-scripts/`에 둡니다.

## 다른 PC에서 실행 파일을 다시 만들 때

`build/`는 커밋하지 않으므로 PC마다 다시 만듭니다. 기록한 빌드(커밋 `87737b0`, 작업용 PC)와는 다른 파일이 되므로 그 PC의 결과로 따로 적습니다.

```bash
matlab -batch "cd sw/host/matlab-sg; build_sg_exe"        # MATLAB Compiler 필요. 켜 둔 MATLAB 창이 아니라 -batch로
mkdir -p output/run-NNN/pc
python docs/aidlc/intents/261205-board-rx/construction/sg-exe/tools/sgexe_check.py build/sg-exe/sg.exe output/run-NNN/pc . startup rate badbind args > output/run-NNN/pc/e-check.log
python docs/aidlc/intents/261205-board-rx/construction/sg-exe/tools/extra_check.py build/sg-exe/sg.exe output/run-NNN/pc . > output/run-NNN/pc/x-check.log
```

- 약 9–12분 걸립니다(창을 닫은 뒤 프로세스가 끝나기까지 1–22초씩 기다립니다. 40초 안에 끝나지 않으면 강제로 끝내고 `close_s`를 비워 둡니다).
- 실행 파일은 MATLAB의 `runtime\win64` 폴더가 PATH에 있어야 뜹니다. 스크립트는 새 터미널과 같은 PATH(레지스트리)로 띄웁니다.
- `e-check.log`에는 창 제목이 들어가므로 기록에 그대로 붙이지 않습니다(요약만 적습니다).
- RTX 노트북에는 MATLAB R2026b와 MATLAB Compiler가 있다고 적혀 있으므로(`docs/environment.md`) 다시 만든 실행 파일은 그 MATLAB의 런타임으로 뜰 것으로 봅니다(노트북에서는 해 보지 않음). 실행 파일이 런타임을 찾지 못한다고 하거나 MathWorks에서 MATLAB Runtime을 받으라고 하면 R2026b 판을 받아 설치하고, D 드라이브에 설치할 수 있으면 D 드라이브에 둡니다(2026-12-07 사용자 지시, `docs/environment.md`의 "다른 PC에서 작업할 때"). 관리자 권한이 필요한 설치 단계는 사용자가 합니다. 설치했으면 받은 판(업데이트 번호)과 설치 위치의 종류(드라이브)를 기록에 적습니다.

## E5 (젯슨 표시기를 붙이는 확인)

아래는 손으로 하는 순서입니다(`../design.md`의 E5: 표시기 스펙트럼에 CW 톤이 보이고 끊김 0). 2027-01-02에는 Jetson Orin Nano Super로 `e5_all.sh`를 써서 했습니다.

1. `/jetson-preflight`. PC의 USB 네트워크 어댑터 주소가 192.168.55.100인지, 방화벽이 젯슨에서 오는 TCP 5000을 받는지 봅니다(가정 S-02: 지금의 규칙이 `sg.exe`라는 새 프로그램에도 통하는지, Windows가 허용을 묻는 창을 띄우는지를 적습니다. 관리자 권한이 필요한 일은 사용자가 합니다).
   - 작업용 PC에서는 MATLAB의 SG가 192.168.55.100에 소켓을 처음 묶을 때 Windows 방화벽 확인 창이 떴고, 창이 열린 동안 접속이 끊긴 적이 있습니다(작업 261205-udp-data `sg-udp/measurements.md`의 "G 첫 시도"). `sg.exe`를 처음 띄울 때도 뜰 수 있으므로, 판정하지 않는 준비 실행을 한 번 먼저 하고 그때 본 것을 적습니다.
   - 실행 번호는 노트북의 `output/`이 비어 있어도 run-094부터 씁니다(젯슨의 `~/jetson-study/output/` 목록과도 겹치지 않는지 봅니다).
2. PC: `build\sg-exe\sg.exe 192.168.55.100`(터미널에서). 창에서 RF 출력을 켭니다(CW, 기본 설정).
3. 젯슨: 묶음의 표시기를 SG용 값으로 띄웁니다(묶음의 `./iq-viewer <주소>`는 보드 조건이라 2.56 MS/s를 요청합니다. SG에는 프리셋 없이 띄웁니다).

   ```bash
   ./iq-viewer --host 192.168.55.100 --start --duration 60 --screenshot <결과 폴더>/window.png
   ```

4. 적을 것: `SUMMARY`의 손실·순서 오류·형식 오류, 톤의 위치와 크기, 저장한 화면, PC와 젯슨의 판, `sg.exe`의 `BUILD-INFO.txt`(커밋, SHA-256), 방화벽에서 본 것. 실행 위치는 "젯슨(표시기), PC(sg.exe), 합성, USB 네트워크"로 적습니다.
5. `../measurements.md`의 E5 줄과 "하지 않은 것", 요구사항 표(FR-06 (1))를 고치고 `result-reviewer` 검토 뒤 3.4 승인을 요청합니다.
