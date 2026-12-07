# 작업 단위 설계: jetson-lan

- 상태: 3.1–3.3은 2026-12-07 02:06에 사용자의 사전 지시("오전 6시까지는 자동으로 권장 내용으로 진행해줘", 2026-12-06)에 따라 권장안으로 넘어감. **사용자가 보고 승인한 것이 아니다. 아침에 확인 필요**(아래 "승인 때 확인할 것"). 질문 파일은 없다. 3.4는 "가"(USB 쪽과 PC 안)만 진행하고 "나"(유선)는 사용자가 주소와 방화벽 규칙을 넣은 뒤에 한다
- 묶음: B3. 관련 요구사항: FR-04, FR-05, FR-09, NFR-01, NFR-02, NFR-03, NFR-06. 결정: ADR-05, ADR-06
- 기대는 것: `fw-board`(보드 흉내 서버, `rx_rate.py`), `viewer-preset`(`--preset board`), `viewer-bundle`(묶음 `./iq-viewer <주소>`)
- 이 단위는 코드를 새로 만들지 않는다. 젯슨 설정(사용자가 실행), 측정, 문서가 산출물이다.

## 3.1 기능 설계

### 동작

두 부분으로 나눈다. 가르는 기준은 "사용자가 손으로 해야 하는 일이 필요한가"다.

| 부분 | 내용 | 필요한 것 |
| --- | --- | --- |
| 가. USB 쪽과 PC 안 | 서버가 각 샘플률을 내는지(PC 루프백), USB 네트워크의 최대 처리량, USB로 표시기를 1·2.56·5·10 MS/s에서 받기, USB로 2.56 MS/s 10분 | 지금 있는 것만(젯슨 USB 연결, 방화벽 규칙 "SDRP 5000 (Jetson USB)") |
| 나. 유선 쪽 | 젯슨 유선 주소 넣기, PC 방화벽 규칙, 유선으로 같은 측정, 절차서(`docs/board-hookup.md`)를 보드 없이 할 수 있는 데까지 따라 하기 | **사용자**: 젯슨에서 `sudo nmcli …`(아래), PC에서 관리자 PowerShell로 방화벽 규칙, 랜선 연결 확인 |

가를 먼저 하고, 나는 사용자가 아래 "사용자가 실행할 것"을 한 뒤에 한다. 3.4는 나까지 끝나야 끝난다.

측정하는 길과 프로그램(ADR-06):

```text
PC  fw_board.py --bind <PC 주소> --port 5000 [--limits icd] [--no-pace]
      │  USB 네트워크: PC 192.168.55.100 ↔ 젯슨 192.168.55.1
      │  랜선:         PC 유선 주소      ↔ 젯슨 유선 주소 (나)
      ▼
젯슨  (a) rx_rate.py --host <PC 주소> …            받기만 함(최대 처리량)
      (b) <묶음>/iq-viewer <PC 주소> --fs … …      표시기(묶음으로 설치한 것, B3의 완료 조건)
```

- 표시기는 `viewer-bundle`의 묶음(`iq-viewer-<커밋>.tar.gz`)을 젯슨의 `~/iq-viewer-test/`에 풀어 쓴다. 사용자가 실제로 쓸 형태로 잰다(`units.md`).
- 접속 전에 젯슨에서 `ip route get <PC 주소>`로 어느 장치로 나가는지 적는다(FR-04).
- 1 MS/s는 펌웨어의 범위(2.56 MS/s 이상) 밖이라 흉내 서버를 `--limits icd`로 띄운 실행에서만 잰다. 나머지는 보드 조건(`--limits fw`)이다.

### 입출력

| 신호·레지스터·함수 | 방향 | 폭·형식 | 설명 |
| --- | --- | --- | --- |
| `docs/board-hookup.md` | 출력 | 문서 | 보드를 받은 날의 절차서(FR-09) |
| `docs/environment.md` | 출력 | 문서 | 젯슨 유선 설정, PC 방화벽 규칙, 화면 보호기 관찰을 적음(다른 작업이 고치는 중인 파일이라 그 작업과 맞춘 뒤에) |
| `construction/jetson-lan/measurements.md` | 출력 | 문서 | 측정 기록 |
| 젯슨 NetworkManager 설정 `sdr-static` | 설정(사용자) | 주소 두 개 | ADR-05 |
| PC 방화벽 규칙 "SDRP 5000 (Jetson LAN)" | 설정(사용자) | TCP 5000, 젯슨 유선 주소에서만 | ADR-05 |

### 상태와 제어

- 통신 형식과 프로그램 코드는 바꾸지 않는다. 측정에 쓰는 스크립트는 결과 폴더(`output/run-NNN/`)에 함께 두고 커밋하지 않는다.
- 사용자가 실행할 것(나). AI 도우미는 실행하지 않는다. 젯슨의 `nmcli`는 SSH에서 설정을 바꿀 권한이 없다(`nmcli general permissions`의 `settings.modify.system`이 `auth`, 2026-12-07 확인).

```bash
# 젯슨 (ssh -t <젯슨>). <젯슨의 PC 대역 주소>는 PC 유선 어댑터와 같은 /24에서 겹치지 않는 주소로 정한다(저장소에 적지 않음).
sudo nmcli connection add type ethernet ifname eth0 con-name sdr-static autoconnect yes ip4 192.168.10.10/24
sudo nmcli connection modify sdr-static +ipv4.addresses <젯슨의 PC 대역 주소>/24 ipv4.never-default yes ipv6.method ignore connection.autoconnect-priority 10
sudo nmcli connection up sdr-static
ip -4 addr show eth0          # 주소 두 개가 보이면 됨
# 되돌리기:  sudo nmcli connection delete sdr-static
# 인터넷용 랜을 꽂을 때:  sudo nmcli connection up "Wired connection 1"   (다시 고정 주소로: sudo nmcli connection up sdr-static)
```

```powershell
# PC (관리자 PowerShell). 지금 있는 규칙 "SDRP 5000 (Jetson USB)"와 같은 꼴에 주소만 다르다.
New-NetFirewallRule -DisplayName "SDRP 5000 (Jetson LAN)" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5000 -RemoteAddress <젯슨의 PC 대역 주소>
# 되돌리기:  Remove-NetFirewallRule -DisplayName "SDRP 5000 (Jetson LAN)"
```

- 위 `nmcli` 명령의 옵션 이름은 젯슨의 `nmcli` 1.10.6 도움말과 지금 설정(`Wired connection 1`: 자동, 우선순위 −999)을 읽고 정했다. **실행해 본 것이 아니다.**
- 2026-12-07 01:50쯤 읽은 상태: 젯슨 `eth0`은 링크가 올라와 있고(1000 Mb/s) IPv4 주소가 없다(DHCP 답을 기다리는 중). PC의 유선 어댑터(USB 기가비트)는 연결됨 1 Gbps이고 고정 주소가 있다. 두 포트가 같은 선으로 이어져 있는지는 확인하지 못했다.

## 3.2 비기능 설계

| 항목 | 목표 | 설계 방법 |
| --- | --- | --- |
| 유선 수신 (FR-04) | 2.56 MS/s 1채널 60초, `first_sample` 끊김 0, `seq` 오류 0, 그래프가 뜸. 접속이 유선으로 감 | 측정 L2의 2.56 MS/s 실행과 `ip route get` 기록 |
| USB·랜선 비교 (FR-05) | 목표 없음(표를 냄) | 측정 U1–U2, L1–L2. 길마다 같은 스크립트, 같은 묶음, 같은 서버 |
| 2.56 MS/s 10분 (NFR-01) | 끊김 0, 밀림이 늘지 않음. 그래프 갱신률은 기록 | 측정 U3, L3. "밀림이 늘지 않음"의 판정: 10분을 1분씩 나눠 본 늦은 정도의 중앙값이 첫 1분보다 마지막 1분에서 100 ms 넘게 크지 않고, 서버의 `ring_would_overflow`가 false |
| 자원 (NFR-02) | 스왑이 늘지 않음, 메모리는 available 절반 이하, CPU는 기록 | U2·U3·L2·L3에서 `free -m`, `/proc/vmstat`의 `pswpin`·`pswpout`, 표시기의 `/proc/<pid>/stat`(1초마다)과 `top -bn1`을 기록 |
| 더 높은 샘플률 (NFR-03) | 목표 없음(어디까지 끊김 없이 받는지 기록) | U2, L2의 5·10 MS/s |
| 보내는 쪽 확인 (ADR-06) | PC 루프백에서 각 샘플률 ± 1% | 2.56·5·10 MS/s는 `fw-board` 기록의 값을 쓰고, 1 MS/s(`--limits icd`)만 새로 잰다(P1). 측정하는 동안 PC의 다른 부하를 적는다 |
| 측정 조건 | 전원 모드 MAXN, 온도, 양쪽 커밋, 묶음의 SHA-256, 화면 보호기 상태 | 실행마다 기록. `/jetson-preflight`를 측정 전에 한다 |
| 화면 보호기 | 표시기를 재는 동안 꺼진 상태 | 실행마다 시작 전에 `xscreensaver-command -deactivate`(사람이 마우스를 움직인 것과 같다. 설정은 바꾸지 않음. 30분 뒤 다시 켜짐)를 부르고 앞뒤로 `-time`을 적는다. 앞 단위의 측정(J1–J3)은 화면 보호기가 켜진 채였으므로 그 값과 바로 견주지 않는다 |
| 통계 | 조건마다 4번 돌려 첫 번을 빼고 3번(2.2 Q2 답). 3번의 중앙값과 최소–최대를 적는다. 95번째 백분위수는 3번으로 낼 수 없어, 실행 안의 값(DATA마다의 늦은 정도)의 95번째 백분위수를 적는다 | `viewer-preset`의 J2·J3과 같은 방법 |

## 3.3 구현 계획

<!-- 이 절이 승인되기 전에는 코드를 작성하지 않습니다. -->

### 바꿀 파일

- [x] `docs/board-hookup.md` (새 문서, FR-09. 초안. "보드 없이 해 보기"의 유선 결과는 "나"에서 채움)
- [-] `docs/aidlc/intents/261205-board-rx/construction/jetson-lan/measurements.md` ("가"만 적음. "나"의 결과를 더해야 끝남)
- [ ] `docs/environment.md`: 젯슨 유선 설정, PC 방화벽 규칙, 화면 보호기와 화면 합성 프로그램의 CPU 사용(다른 작업의 변경이 커밋된 뒤에 고친다)
- 고치지 않는 것: `sw/` 아래의 코드.

### 측정 순서

가 (지금 있는 것으로):

| 번호 | 내용 | 조건 | 기록할 것 |
| --- | --- | --- | --- |
| P1 | PC 루프백에서 서버가 1 MS/s를 냄 | PC, `--limits icd`, 10초, 6번(첫 번 제외) | 보낸 샘플률, 끊김 |
| U1 | USB 최대 처리량 | 서버 `--no-pace`, 젯슨 `rx_rate.py`, 10초, 6번(첫 번 제외) | MB/s(중앙값, 최소–최대), 끊김, `seq` 오류, 젯슨 CPU |
| U2 | USB로 표시기 | 묶음, `--graphs spectrum,waterfall`, 1·2.56·5·10 MS/s, 60초, 4번(첫 번 제외) | 받은 샘플률, 끊김, 늦은 정도, 초당 그린 횟수, CPU, 메모리, 스왑, 온도, 서버에 밀린 양 |
| U2n | 끊김이나 밀림이 난 단계를 창 없이 | `--no-gui`, 60초, 1번 | 같음(그리기 때문인지 받기 때문인지 가름) |
| U3 | USB로 2.56 MS/s 10분 (NFR-01) | 묶음, 스펙트럼과 워터폴, 600초, 1번 | 끊김, 1분마다의 늦은 정도, 초당 그린 횟수, 자원 |

나 (사용자가 주소와 방화벽 규칙을 넣은 뒤): L1, L2, L2n, L3은 U1, U2, U2n, U3과 같고 주소만 PC의 유선 주소다. 그 앞에 `ip route get`이 `eth0`을 가리키는지 본다. 그리고 `docs/board-hookup.md`의 "보드 없이 해 보기"를 그대로 따라 한다(PC가 보드 자리에 서는 선택 사항 포함 여부는 사용자가 정함, ADR-05).

- 가의 측정은 약 45분 동안 젯슨, PC 포트 5000을 쓰고 PC가 한가해야 한다. 다른 세션에 미리 알리고, 그 세션이 PC에서 MATLAB 시험을 돌리는 동안에는 재지 않는다.
- 5·10 MS/s에서 표시기의 메모리가 available의 절반을 넘으면 그 단계에서 멈추고 기록한다.

### 시험 방법

- 새 코드가 없어 단위 시험을 더하지 않는다. 측정 스크립트는 4초짜리 사전 실행으로 값이 제대로 적히는지 본 뒤에 쓴다.
- 기록은 `result-reviewer`로 검토한다.

### 가정

| ID | 내용 |
| --- | --- |
| L-01 | 젯슨 `eth0`과 PC의 유선 어댑터가 직접 이어져 있다(또는 사용자가 잇는다). 사이에 다른 장비가 있으면 기록에 적는다 |
| L-02 | USB 네트워크의 방화벽 규칙과 주소(192.168.55.100)는 지금 그대로다 |
| L-03 | 계측기 출력의 시작 크기(−50 dBm 이하, NFR-06)와 보드 RX의 최대 입력은 팀 문서에서 확인하지 못했다. 절차서에 "확인 전에는 −50 dBm 이하"로 적는다 |

### 승인 때 확인할 것 (AI 도우미가 정한 것)

- 가와 나로 나눠, 사용자가 자는 동안 가만 하는 것.
- 표시기를 잴 때 화면 보호기를 깨우는 것(`xscreensaver-command -deactivate`. 설정 파일은 바꾸지 않음).
- "밀림이 늘지 않음"의 판정 기준(첫 1분과 마지막 1분의 중앙값 차이 100 ms 이하).
- 젯슨에 `iperf3`가 있지만(`/usr/bin/iperf3`) 쓰지 않는 것(PC에는 없고 설치하지 않는다. ADR-06).
- 위 `nmcli`와 방화벽 명령의 꼴.
