# 작업 단위 설계: sg-udp

- 묶음: B3 (`inception/units.md`). `sdrp-udp`(B1, 커밋 `9c25bff`)의 MATLAB `+sdrp/`(`checkTransport`, `unpackTransport`, `udpMaxPktSamples`, `Type`)를 불러 쓴다
- 관련 요구사항: FR-01–FR-11(SG), FR-26 중 SG 문서와 `docs/architecture.md`, NFR-08(SG의 버스트), NFR-10(SG). NFR-01, NFR-03, NFR-04, NFR-09는 4.2에서 이 단위의 결과로 잰다
- 관련 결정: ADR-01(명령은 TCP, DATA만 UDP), ADR-03(.NET UDP 소켓), ADR-04(시간에 맞춰 10 ms 분량씩, timer를 나누는 방법은 3.1에서 정함)
- 기준 문서: 제안 원고 [`docs/proposals/sdr-icd-udp-draft.md`](../../../../../proposals/sdr-icd-udp-draft.md)의 8.1(TRANSPORT 처리), 8.2(크기), 8.3(`seq`, `first_sample`), 8.5(보내는 속도), 8.6(절차), 8.7(연결 감시), 8.8(호환), 12절(T1–T3, T7, T8)
- 앞 단위에서 넘겨받은 것(`construction/viewer-udp/measurements.md`):
  - "발견한 것" 1: Windows의 시간 간격이 15.6 ms이면 한 번에 그만큼 몰아 보내게 되고, 2 MS/s 2채널에서는 173개로 젯슨 버퍼(98개)를 넘는다 → 아래 "UDP 송신"과 3.2
  - `icd-checker` 의견 1: 보드가 ACK(STOP, −5)로 끝내면 표시기는 지금 형식 오류로 다룬다 → 아래 "정지와 연결 감시"(SG는 −5로 끝내지 않는다)
  - `docs/interface.md` 57행("TCP keepalive를 쓰지 않으므로")을 TCP 모드로 한정 → 3.3 "바꿀 파일"
- 다른 작업의 변경을 읽음(`units.md` 순서와 이유 4): `git diff bee4d5e HEAD -- sw/host/matlab-sg/`. `sg-scpi`(작업 261203, `7b9a400`)는 `SgApp.m`(실행 인수 `ScpiAddress`·`ScpiPort`, `onTick`이 원격 명령을 가상 보드보다 먼저 처리, 연결 칸 6번째 줄 "원격 명령", `statusSnapshot`의 `Scpi*`, `close`)과 SG README, 시험을 바꿨다. `VirtualBoard.m`과 `run_signal_board.m`은 2.1 분석 때와 같다. 아래 설계는 이 판 위에 더한다
- 질문: 없음. AI 도우미가 정한 것은 맨 아래 "승인 때 확인할 것"에 모았다
- 목적: SG에서 "UDP 허용"을 켜면, 표시기가 TRANSPORT로 고른 대로 DATA를 UDP로 시간에 맞춰 조금씩 보낸다. 늦으면 몰아 보내지 않고 건너뛰고, 그 양을 센다. 끄면(기본) 지금과 같다.

## 3.1 기능 설계

### "UDP 허용"과 전송 방식 (FR-02, FR-03)

| 항목 | 정한 것 |
| --- | --- |
| 설정이 있는 곳 | `VirtualBoard.UdpAllowed`(logical, 기본 `false`). `SgApp`의 이름-값 인수 `UdpAllowed`(기본 `false`)와 화면의 단추, `run_signal_board`의 `UdpAllowed`(기본 `false`)가 이 값을 정한다. 신호 설정(`SgSettings`)이 아니므로 원격 명령으로는 바꾸지 않는다 |
| 연결 중 잠금 (A-02) | 보드가 "대기"(`idle`)가 아닐 때 `UdpAllowed`를 바꾸면 `VirtualBoard:busy` 오류. 화면 단추는 주소·포트·[다시 열기]와 같이 연결이 있는 동안 흐리게 한다. `reopen`으로 새 보드를 만들면 지금 값을 넘긴다 |
| 끈 상태의 TRANSPORT | 상태와 길이(64바이트 이하)에 관계없이 ACK(0x13, −38). 지금 모르는 명령에 답하는 것과 같다 |
| 전송 방식 (`VirtualBoard.DataPath`) | 연결이 없으면 `""`. 연결이 있으면 그 연결에 정해진 DATA 경로 `"tcp"` 또는 `"udp"`(새 연결은 `"tcp"`, TRANSPORT가 성공할 때마다 바뀜). 받는 쪽은 `UdpTarget`(`"주소:포트"`, TCP면 `""`) |

### TRANSPORT 처리 (FR-01, FR-04)

`VirtualBoard.handleCommand`에 `sdrp.Type.Transport`를 더한다. 명령 길이를 읽는 곳(`commandPayloadSize`)은 TRANSPORT를 "길이가 정해지지 않은 종류"로 두어, 지금처럼 64바이트를 넘으면 응답 없이 연결을 닫고(`docs/interface.md`의 "길이가 틀린 TRANSPORT") 그 밖에는 아래 순서로 본다. 처음 걸린 줄의 답을 보낸다.

| 순서 | 경우 | ACK `status` | 바뀌는 것 |
| --- | --- | --- | --- |
| 1 | "UDP 허용"이 꺼져 있음 | −38 | 없음 |
| 2 | `payload_len` ≠ 8 | −22 | 없음 (A-11) |
| 3 | 값 오류(`sdrp.checkTransport`) | −22 | 없음 |
| 4 | 전송 중 | −22 | 없음 (전송은 그대로 계속) |
| 5 | UDP이고 받아들인 CONFIG가 있으며 그 `pkt_samples`가 한도(`sdrp.udpMaxPktSamples`)를 넘음 | −22 | 없음 (FR-04) |
| 6 | UDP인데 소켓을 열거나 keepalive를 켜지 못함 | −5 | 없음 (그때 연 것은 닫음) |
| 7 | UDP | 0 | `DataPath` `"udp"`, `UdpTarget` = (TCP 연결 상대의 IP, `udp_port`). 다음 START부터 적용 |
| 7 | TCP | 0 | `DataPath` `"tcp"`. UDP 소켓을 닫고 keepalive를 끈다(TCP 모드를 지금과 같게, FR-11) |

- 알림 칸에 "TRANSPORT: UDP → 주소:포트", "TRANSPORT: TCP", "TRANSPORT 거절: 이유"를 적는다(CONFIG와 같은 꼴).
- CONFIG(FR-04): `DataPath`가 `"udp"`인 연결에서 받은 CONFIG는 지금의 검사(`sdrp.checkConfig`)를 통과한 뒤 `pkt_samples`가 그 채널 수의 한도를 넘으면 −22로 답하고 앞의 설정을 그대로 둔다(지금 CONFIG 거절과 같음). 채널 수는 `ch_mask` 1·2가 1, 3이 2다.
- TRANSPORT는 CONFIG 앞이든 뒤든 받는다(제안 8.6). CONFIG 전의 TRANSPORT(UDP)는 한도를 보지 않고, 그 뒤의 CONFIG가 본다.

### UDP 소켓 (FR-05, ADR-03, A-09)

| 항목 | 정한 것 | 근거 |
| --- | --- | --- |
| 여는 때와 닫는 때 | 연결마다 하나. 그 연결의 첫 TRANSPORT(UDP)에서 열고, TRANSPORT(TCP)를 받거나 연결이 끝날 때(`resetConnection`) 닫는다. 같은 연결에서 TRANSPORT(UDP)를 다시 받으면(표시기는 START마다 새 포트로 보냄) 소켓은 그대로 두고 목적지만 바꾼다 | 같은 UDP 포트를 두 번 묶으면 10048로 실패한다(3.2 P3) |
| 묶는 곳 | TCP 연결의 내 주소(`Conn.LocalEndPoint`의 IP)와 SG의 서버 포트(`Port`, 기본 5000). 출발 주소가 (SG 주소, 서버 포트)가 된다 | FR-05, 제안 8.1 |
| 목적지 | TCP 연결 상대의 IP와 TRANSPORT의 `udp_port`뿐 | 제안 8.1 |
| 보내기 | 비차단 소켓, 송신 버퍼 1 MiB. 한 번에 보낼 데이터그램을 `sdrp.packDataStream`으로 바이트 배열 하나에 만들고(`NET.convertArray` 한 번) `SendTo`(위치, 길이, 목적지)로 하나씩 보낸다. 체크섬을 끄는 소켓 옵션은 쓰지 않는다 | ADR-03. 3.2 P5–P6 |
| 받는 포트가 닫혔다는 알림(ICMP) | 보내기는 실패하지 않는다. 운영체제가 그 소켓에 오류를 남겨 `Available`이 1이 되고, `Receive`가 10054를 낸다(3.2 P4). 그래서 `step()`마다 `Available`을 보고 읽어 비운다: 10054면 "받는 포트 닫힘"으로 세고, 그 밖에 들어온 데이터그램은 버린다 | A-09 |

### UDP 송신 (FR-05–FR-07, ADR-04, NFR-08)

ADR-04가 3.1로 미룬 "timer를 어떻게 나눌지"는 **UDP 전송 동안만 도는 두 번째 timer**로 정한다.

| 항목 | 정한 것 |
| --- | --- |
| 부르는 곳 | `VirtualBoard`에 공개 메서드 `pump()`를 더한다. UDP 모드로 전송 중이면 보낼 때가 된 DATA를 보내고, 그 밖에는 아무것도 하지 않는다(접속, 명령, TCP 송신을 하지 않음). `step()`도 전송 중이면 같은 송신을 한다 |
| 두 번째 timer | `SgApp`과 `run_signal_board`가 만든다. 이름 `SgAppUdp`, `fixedRate`, 주기 `UdpPeriod`(기본 0.005초), `BusyMode` `drop`, 하는 일은 `Board.pump()` 하나. 지금의 50 ms timer가 `Board.step()` 뒤에 "UDP로 전송 중인가"를 보고 켜고 끈다. 그래서 TCP 모드의 timer와 주기는 지금과 같다(FR-11) |
| 한 번에 보내는 양의 상한 | `UdpBurstSeconds`(공개 속성, 기본 0.010초) 분량의 데이터그램 수 = max(1, ⌊0.010 × fs / `pkt_samples`⌋). 1 MS/s 1채널(360) 27개, 2 MS/s 2채널(180) 111개 |
| 보낼 양 | `due` = ⌊(START 뒤 지난 시간) × fs⌋, 밀린 양 = `due` − `first_sample`(다음에 보낼 샘플 번호). 보낼 데이터그램 = min(⌊밀린 양 / `pkt_samples`⌋, 상한, 남은 `n_blocks`) |
| 건너뛰기 (FR-07) | 보내기 전에 밀린 양이 `UdpMaxLagSeconds`(상수 0.2초) 분량을 넘으면, 상한 분량만 남기고 나머지를 건너뛴다: `first_sample`을 그만큼 앞으로 옮기고 건너뛴 샘플 수를 센다. 건너뛴 샘플은 신호원에서 만들지 않는다(그 뒤 신호의 위상은 이어지지 않는다). 0.2초는 SG 화면이 "밀림"을 보이기 시작하는 값과 같다(UDP 모드에서는 밀림 대신 건너뜀이 보인다) |
| `seq` (FR-06) | UDP DATA의 `seq`는 START마다 0부터(시험용 하위 클래스가 시작 값을 바꿀 수 있게 보호 속성 `UdpSeqStart`), 실제로 보낸 데이터그램마다 1. TCP의 `TxSeq`는 ACK만 센다 |
| `first_sample` (FR-06) | START마다 0부터, 건너뛴 샘플도 센다 |
| 보내다 막힘 | 비차단 `SendTo`가 10035(지금 보낼 수 없음)를 내면 그 차례의 남은 데이터그램은 보내지 않고 건너뛴 것으로 센다(`seq`는 보낸 것까지만 늘고 `first_sample`은 만든 만큼 늘어, 받는 쪽에는 건너뜀으로 보인다). 막힌 횟수도 센다 |

- 원격 명령과의 순서: 원격 명령은 지금처럼 50 ms timer에서 가상 보드보다 먼저 처리한다. UDP 모드에서는 그 사이에 `pump()`가 만든 블록이 있으므로, 원격으로 바꾼 값은 다음 `pump()`부터 쓰인다(최대 한 주기, 약 5 ms 늦음).
- `matlab -batch`에서는 timer가 15.6 ms 단위로 돌아(3.2 P1) 한 번에 약 16 ms 분량이 쌓인다. 상한이 10 ms라 밀림이 계속 커지다 0.2초마다 건너뛴다. 그래서 UDP 모드는 데스크톱 MATLAB에서 돌리고, `-batch`로 돌리려면 `run_signal_board(UdpBurst=0.02)`처럼 상한을 올린다(그때는 NFR-08을 지키지 못함). README에 적는다.

### 정지와 연결 감시 (FR-08, FR-09)

| 경우 | 동작 |
| --- | --- |
| STOP, `n_blocks` 자동 종료 (FR-08) | UDP 송신은 그 자리에서 끝나므로(운영체제에 넘긴 뒤 돌아옴) 지금처럼 `endStream`이 ACK(STOP)을 보내면 그것이 마지막 DATA 뒤다. ACK(STOP) 뒤 `pump()`는 전송 중이 아니라 보내지 않는다. 자동 종료의 마지막 `seq`는 `n_blocks` − 1 |
| ACK(STOP, −5) | 보내지 않는다. SG는 건너뛴 양을 늘 알므로 제안 8.5의 "건너뛰고 `first_sample`로 드러냄"만 쓴다. 그래서 표시기의 처리(STOP 전에 온 ACK(STOP, ≠0)은 형식 오류)는 바꾸지 않는다. 팀에는 제안 13절 14로 물었다 |
| TCP가 끊김 (FIN, RST, 받기 실패) | 지금처럼 `step()`이 알아채 연결을 닫고(`dropConnection`) `resetConnection`이 UDP 소켓을 닫는다. 그 뒤 `pump()`는 보내지 않는다. 50 ms timer 한 주기 안 |
| 응답 없이 사라진 상대 (FR-09) | TRANSPORT(UDP)가 성공할 때 그 연결에 keepalive를 켠다: `SO_KEEPALIVE`와 `TCP_KEEPIDLE` 2초, `TCP_KEEPINTVL` 1초, `TCP_KEEPCNT` 3번(3.2 P2: .NET Framework 4.8에 이름이 없는 옵션은 번호로 넣고 읽어 확인). 실패하면 Windows가 연결을 끊고, `step()`이 끊김으로 알아챈다. 정한 값은 읽어서 `Stats.udpKeepAlive`([2 1 3])에 둔다. 실제로 몇 초 만에 알아채는지는 4.2(NFR-09) |
| 끊긴 까닭 기록 | UDP 모드였던 연결이 끊기면 소켓 오류(`SO_ERROR`)를 읽어, 0이 아니면 알림과 `Stats.lastError`에 번호를 붙인다(예: keepalive 시간 초과 10060). 0이면 지금 알림 그대로. NFR-09 측정에서 SG가 무엇 때문에 멈췄는지 가리려는 것이다(`units.md` 측정 조건의 NFR-09). TCP 모드의 알림은 바꾸지 않는다 |

### 송신 오류 (FR-10)

| 경우 | 동작 | 이유 |
| --- | --- | --- |
| 받는 포트 닫힘(ICMP, 10054) | 계속 보낸다. `udpPortClosed`를 세고 `lastError`에 "받는 쪽 UDP 포트 닫힘(주소:포트)"을 남기며, 스트림마다 첫 번만 알림에 적는다 | 보내기가 실패하지 않는다(A-09). 표시기는 ACK(STOP) 100 ms 뒤에야 포트를 닫으므로 정상 동작에서는 생기지 않고, 받는 쪽이 STOP이나 TCP로 끝낼 수 있다. 요구사항의 시험("받는 소켓을 닫은 뒤에도 SG가 보내게 두면")과 맞는다 |
| 보내다 막힘(10035) | 위 "UDP 송신"의 건너뛰기 | 잠깐 막힌 것이라 연결을 끊을 까닭이 없다 |
| 그 밖의 `SendTo` 예외(경로 없음, 주소 없음 등) | 지금 TCP의 "쓰기 실패"처럼 연결을 닫는다(RST). `lastError` "UDP 송신 실패: …", `udpSendErrors` 1 증가. 접속을 받는 소켓은 그대로라 다음 접속을 바로 받는다 | USB 케이블을 뽑으면 PC의 USB 네트워크 어댑터가 사라져 보내기가 실패할 수 있다. 그때 바로 멈춰 NFR-09(5초 안)를 keepalive보다 먼저 만족한다(어느 쪽이 먼저일지는 4.2에서 관측) |

어느 경우에도 MATLAB 오류로 `step()`이나 `pump()`를 빠져나가지 않는다. 예상하지 못한 오류는 지금처럼 `SgApp`의 `onTickError`가 받는다(두 timer 모두).

### 통계 (FR-03)

`Stats`에 더하는 키. 스트림마다(START에서) 0으로 하는 것과 누적을 나눈다. 지금 키의 뜻은 TCP 모드에서 그대로다.

| 키 | 뜻 | 0으로 하는 때 |
| --- | --- | --- |
| `udpDatagrams` | 이 스트림에서 UDP로 보낸 DATA 수 | START |
| `udpSkippedSamples`, `udpSkipEvents` | 건너뛴 샘플 수(채널당)와 건너뛴 횟수(막힘 포함) | START |
| `udpMaxBurst` | 한 번의 `step()`·`pump()`에서 보낸 데이터그램의 최댓값(NFR-08) | START |
| `udpWouldBlock`, `udpPortClosed` | 보내다 막힌 횟수, 받는 포트 닫힘 알림 수 | START |
| `udpSendErrors` | 연결을 닫게 한 송신 실패 수 | 누적 |
| `udpKeepAlive` | 그 연결에 켠 keepalive 값 [쉬는 시간 s, 간격 s, 횟수], 없으면 [] | 연결마다 |

- `dataMessages`(누적 DATA 수)는 UDP로 보낸 것도 센다. `bytesSent`는 지금처럼 TCP로 넘긴 바이트만이다.
- UDP 모드의 `streamSamples`는 실제로 보낸 샘플 수(건너뛴 것 제외)라 화면의 "실제 전송 속도"가 건너뛰는 동안 낮아진다. 밀림 `lagSeconds`는 `due` − `first_sample`(건너뛴 것 포함)로 계산한다.
- 스트림이 끝날 때의 알림에 UDP 모드면 "UDP 데이터그램 n개, 건너뜀 n 샘플, 한 번에 최대 n개"를 덧붙인다.

### SG 화면과 `run_signal_board` (FR-02, FR-03)

| 곳 | 바꿀 것 |
| --- | --- |
| "연결" 칸 (6줄 → 8줄) | 7: "UDP 허용" 단추(끔/켬, 기본 끔, 연결 중 흐림). 8: "전송 방식" — 연결 없음 "-", `"TCP"`, `"UDP → 주소:포트"` |
| "상태" 칸 (8줄 → 9줄) | 9: "UDP 송신" — 두 칸 "데이터그램 n개"(이 스트림), "건너뜀 n 샘플"(건너뛰었으면 주황). UDP로 보내지 않으면 "-" |
| `statusSnapshot` | `UdpAllowed`, `DataPath`(`""`·`"tcp"`·`"udp"`), `DataPathText`, `UdpDatagrams`·`UdpSkipped`(없으면 NaN), `UdpText`. 글자는 새 함수 `sgapp.transportText`가 만든다(지금의 `sgapp.scpiText`와 같은 방식) |
| timer | 위 "UDP 송신"의 두 번째 timer. `close()`는 두 timer를 멈추고 지운다. 같은 오류가 이어져 멈출 때(`Halted`)도 둘 다 멈춘다. 최근 `pump()` 실행 시간을 `UdpTickDurations`에 남긴다(지금 `TickDurations`와 같은 꼴, 3.4 측정용) |
| `run_signal_board` | 이름-값 인수 `UdpAllowed`(false), `UdpPeriod`(0.005), `UdpBurst`(0.010). 두 번째 timer를 같은 방식으로 켜고 끈다. 통계 출력에 UDP 키를 더한다 |

### 바뀌지 않는 것 (FR-11)

- "UDP 허용"을 끈 SG, 새 연결, TRANSPORT(TCP) 뒤의 전송은 지금 코드 경로(`sendDue`의 TCP 부분, `enqueue`, `flushQueue`)를 그대로 쓴다. 50 ms timer, 송신 버퍼, 무응답 10초, 알림 글은 바뀌지 않는다.
- 지금 시험(`tVirtualBoard`, `tSgApp`, `tSgAppText` 등)은 고치지 않는다. 새 시험은 새 파일에 두거나 더하기만 한다.

## 3.2 비기능 설계

### 설계 전에 잰 것 (PC, `output/pc-run-sgudp01`)

PC(Windows 11 Pro 10.0.26300, AMD Ryzen 7 8845HS), MATLAB 26.2.0.3433840 (R2026b) Update 1, .NET Framework 4.8.10008.0. 저장소 코드는 쓰지 않고 .NET 소켓과 timer만 쟀다. 입력은 합성 바이트, 받는 쪽은 PC 안(127.0.0.1). 젯슨은 이때 USB로 연결돼 있지 않았다. 아래 값은 21:41의 `desktop.log`(MCP 데스크톱 MATLAB)와 21:37의 `batch.log`(`matlab -batch`)이고, 같은 측정을 그 전에 대화형으로 한 번씩 돌린 값(파일 없음)도 비슷했다.

| ID | 잰 것 | 결과 |
| --- | --- | --- |
| P1 | timer(`fixedRate`, `BusyMode` drop)의 실제 간격, 3초씩, 첫 간격 제외 | 데스크톱: Period 5 ms → n 558, 중앙값 5.25 ms, 95번째 6.14 ms, 최대 6.83 ms(uifigure를 띄우면 n 551, 5.37/6.28/7.54 ms). Period 10 ms → 10.49/11.73/12.82 ms. `-batch`: Period 5 ms와 10 ms 모두 n 189–190, 중앙값 15.78–15.83 ms, 95번째 16.7–16.9 ms, 최대 17.2–18.5 ms(uifigure를 띄워도 같음). `pause(0.005)`도 데스크톱 5.05–5.31 ms, `-batch` 15.76–15.84 ms |
| P2 | keepalive 옵션(A-07) | `SO_KEEPALIVE` 켬. `TCP_KEEPIDLE`(3) 2, `TCP_KEEPINTVL`(17) 1, `TCP_KEEPCNT`(16) 3을 `SetSocketOption`으로 넣고 `GetSocketOption`으로 같은 값을 읽음(.NET Framework 4.8의 `SocketOptionName`에는 이름이 없어 `System.Enum.ToObject`로 번호를 넣음). `IOControl(KeepAliveValues)`도 성공 |
| P3 | TCP 서버 포트 번호에 UDP 묶기(FR-05) | 127.0.0.1:5000에서 TCP를 듣는 동안 UDP 127.0.0.1:5000 묶기 성공. 같은 UDP 포트를 두 번째로 묶으면 10048. 임시 포트로 한 첫 시도는 10013으로 실패했는데, Windows의 UDP 제외 범위(50000–50059 등, `netsh … excludedportrange protocol=udp`)에 걸린 것으로 본다(같은 측정을 다시 하자 다른 임시 포트에서 성공) |
| P4 | 닫힌 포트로 보내기(A-09) | 비차단 `SendTo` 6번(20 ms 간격) 모두 성공. 그 뒤 `Available` 1, `Receive`가 10054. `SIO_UDP_CONNRESET`을 끄면 `Available` 0(알림 없음). `Connect`한 소켓의 `Send`도 같음 |
| P5 | 1,472바이트 `SendTo` 111개(2 MS/s 2채널의 10 ms 분량)를 한 번에, 40번(첫 번 제외) | 묶음 중앙값 4.34–4.47 ms, 95번째 5.8–7.7 ms. 하나당 중앙값 39–40 µs, 95번째 52–69 µs. 21:39의 대화형 한 번은 65 µs였다(흔들림이 큼) |
| P6 | `Connect` 뒤 `Send`, `NET.convertArray`(163,392바이트) | `Send` 하나당 중앙값 37 µs(`SendTo`와 거의 같음). `NET.convertArray` 중앙값 0.055 ms |

### 판단

- **NFR-08과 버스트(ADR-04, A-08)**: 데스크톱 MATLAB에서는 5 ms timer가 약 5.3 ms마다 돌아, 한 번에 보내는 양이 평소 5–7 ms 분량(1 MS/s 1채널 약 15–21개, 2 MS/s 2채널 약 59–83개)이다. 상한 10 ms는 멈춘 뒤 따라잡을 때만 닿고, 그때도 넘지 않는다. 그래서 데스크톱에서는 ADR-04를 유지하고 NFR-08을 상한으로 지킨다. 젯슨 버퍼(98개)보다 평소 묶음이 작아 viewer-udp에서 넘겨받은 문제(15.6 ms 묶음, 2 MS/s 2채널 173개)를 피한다. 따라잡는 속도는 상한 ÷ 주기 ≈ 1.9배라 0.1초 멈추면 약 0.11초 안에 따라잡는다(계산).
- **`-batch`**: timer가 15.8 ms마다라 상한 10 ms로는 따라잡지 못한다(계산: 한 번에 5.8 ms씩 밀려 약 0.55초마다 0.19초를 건너뜀). 측정과 실제 사용은 데스크톱 MATLAB에서 하고, `-batch`는 `UdpBurst`를 올려 쓰게 한다(위 "UDP 송신"). 왜 `-batch`의 시간 간격이 거친지는 확인하지 못했다. 같은 PC의 `-batch`에서 50 ms timer가 62.6 ms였던 때와 50.5 ms였던 때가 있었으므로(작업 261203 `construction/sg-scpi/measurements.md`), 때에 따라 다를 수 있다.
- **CPU**: 보내기 하나에 약 40 µs(PC 안, 흔들림 큼)면 MATLAB 스레드에서 1 MS/s 1채널(초당 2,778개)은 약 0.11초/초, 2 MS/s 1채널은 약 0.22초/초, 2 MS/s 2채널(11,111개)은 약 0.44초/초를 보내기만으로 쓴다(계산). 신호 만들기와 화면이 더해지므로 2 MS/s 2채널은 따라가지 못해 건너뛸 수 있다. 그 조건은 기록만 하는 조건(NFR-03)이라 지금은 줄이지 않고, 3.4에서 `UdpTickDurations`로 실제 값을 잰다. 데이터그램 여러 개를 한 번에 넘기는 방법(.NET `SendPacketsAsync`)은 대안으로만 둔다(콜백과 버퍼 수명을 MATLAB에서 다뤄야 해 복잡하다).
- **`SendTo`와 `Connect` 뒤 `Send`**: 비용이 거의 같아(P5–P6) ADR-03대로 `SendTo`를 쓴다.
- **keepalive(A-07)**: 값을 정할 수 있다(P2). NFR-09를 다시 묻지 않는다.
- **ICMP(A-09)**: 보내기가 실패하지 않으므로 받는 쪽 포트가 닫힌 것은 `Available`·`Receive`로만 안다(P4). `SIO_UDP_CONNRESET`은 끄지 않는다(끄면 알 방법이 없어짐).

### 3.4와 4.2에서 잴 것

- 3.4(PC): NFR-08 — 데스크톱 MATLAB의 `SgApp`에서 샘플률 4개(0.25, 0.5, 1, 2 MS/s) × 1·2채널을 PC 안의 UDP 받는 도구로 10초씩(준비 실행 제외) 받아 `udpMaxBurst`, 건너뜀, `pump()` 실행 시간(횟수, 중앙값, 95번째 백분위수)을 기록한다. `-batch`의 `run_signal_board`도 1 MS/s 1채널에서 한 번 재어 위 계산과 맞는지 본다.
- 3.4(젯슨과): 아래 3.3 "실제 연결 확인"의 G1–G3.
- 4.2: NFR-01(30분), NFR-03, NFR-04, NFR-09(케이블 뽑기, 젯슨에서 SG 포트만 막기)를 이 단위의 SG로 잰다.

## 3.3 구현 계획

순서: (1) `VirtualBoard`의 TRANSPORT와 UDP 송신 → 지금 시험 전체 통과 확인 → 새 시험, (2) `sgapp.transportText`와 `SgApp`(단추, 줄, 두 번째 timer), (3) `run_signal_board`, (4) 시험(MATLAB, PC), (5) 측정과 실제 연결 확인, (6) 문서. SG 파일을 고치기 전에 `git status`로 다른 작업(`261205-board-rx` 등)의 커밋하지 않은 변경이 그 파일에 없는지 보고, 있으면 그 세션에 알린 뒤 순서를 정한다.

### 바꿀 파일

모두 PC 프로그램(`sw/host/matlab-sg/`)과 문서다. `+sdrp/`와 공유 세 파일은 고치지 않는다(불러 쓰기만 함).

| 파일 | 바꿀 것 |
| --- | --- |
| `VirtualBoard.m` | `UdpAllowed`, `UdpBurstSeconds`(공개), `DataPath`, `UdpTarget`(읽기 전용), `pump()`, 상수(`UdpMaxLagSeconds` 0.2, `UdpSendBufferBytes` 1 MiB, keepalive 2·1·3). TRANSPORT 처리(3.1 표), UDP 모드 CONFIG 한도, `sendDue`의 UDP 갈래(`sendDueUdp`), 소켓 열기·닫기, ICMP 비우기, keepalive, 끊긴 까닭(`SO_ERROR`), 통계 키. 보호 메서드 `udpSendTo`(시험에서 예외를 넣으려고)와 보호 속성 `UdpSeqStart`. TCP 갈래는 고치지 않는다 |
| `SgApp.m` | 인수 `UdpAllowed`, `UdpPeriod`. "연결" 칸 두 줄, "상태" 칸 한 줄, 잠금, 두 번째 timer(켜고 끄기, `close`, `Halted`), `UdpTickDurations`, `statusSnapshot`의 새 필드. 가상 보드의 공개 약속에 `pump`, `UdpAllowed`, `DataPath`, `UdpTarget`을 더한다 |
| `+sgapp/transportText.m` (새 파일) | 전송 방식 글자와 UDP 송신 두 칸의 글자 |
| `run_signal_board.m` | 인수 셋, 두 번째 timer, 통계 출력 |
| `tests/tVirtualBoardUdp.m` (새 파일) | 아래 U1–U17 |
| `tests/helpers/UdpReceiver.m` (새 파일) | 시험용 UDP 받는 도구(.NET, 127.0.0.1의 임시 포트, 비차단으로 모두 읽어 출발 주소·길이·헤더·`seq`·`first_sample`·IQ를 돌려줌) |
| `tests/helpers/UdpFaultBoard.m` (새 파일) | `VirtualBoard`의 하위 클래스: 정한 차례의 `udpSendTo`에서 예외(10035, 10051)를 내고, `UdpSeqStart`를 바꾼다 |
| `tests/tSgApp.m`, `tests/tSgAppText.m` | 시험을 **더하기만** 한다(A1–A4, X1–X3) |
| `README.md` (SG) | UDP 허용, 화면의 새 줄, `run_signal_board`의 인수, 알려진 제한(`-batch`의 timer, 2 MS/s 2채널 CPU, ACK(STOP, −5)을 쓰지 않음, Windows의 UDP 제외 포트, 실험 기능) |
| `docs/architecture.md` | "젯슨이 느리면 TCP가 … 기다린다"를 TCP 모드로 한정하고 UDP 모드의 동작(늦으면 건너뜀, 두 번째 timer)을 더함 |
| `docs/interface.md` | 57행 keepalive 문장을 TCP 모드로 한정, "연결 감시" 줄에 SG의 값(확인함), "길이가 틀린 TRANSPORT" 끝 문장(UDP 허용 끔은 −38, 켬은 −22), 구현 상태에 SG |
| `docs/environment.md` | PC의 MATLAB timer 간격(데스크톱 약 5 ms, `-batch` 15.8 ms), .NET Framework 4.8과 keepalive 옵션, Windows의 UDP 제외 포트 범위 |
| `inception/requirements.md` | A-07(확인: 정할 수 있음), A-08(관측: 데스크톱 5.3 ms, `-batch` 15.8 ms), A-09(확인: 보내기는 실패하지 않고 `Receive`가 10054)의 상태 — 이 설계와 함께 고침 |

### 시험 방법

입력은 모두 합성. 단위 시험은 HEAD를 푼 임시 폴더에 이 단위의 파일만 덮어써 돌린다(B1, B2와 같은 방법). MATLAB R2026b, 데스크톱(MCP)과 `-batch` 둘 다에서 돈다. 시간에 기대는 판정은 간격이 거친 `-batch`에서도 맞도록 불변식(보낸 수, 번호, 상한)으로 본다.

| ID | 시험 (파일) | 확인하는 요구사항 | 합격 기준 |
| --- | --- | --- | --- |
| U1 | "UDP 허용" 끔: TRANSPORT(UDP), TRANSPORT(TCP), 길이 7인 TRANSPORT가 모두 −38, 이어서 CONFIG, START, STOP이 TCP로 지금과 같음(`tVirtualBoardUdp`) | FR-02 (T1), FR-11 | ACK `status`, DATA가 TCP로 옴, UDP로 아무것도 오지 않음 |
| U2 | 값 오류 5가지와 길이 7·9 → −22, 연결 유지. 길이 65 → 응답 없이 닫힘. 각 경우 뒤 START는 TCP | FR-01 (T2) | 표 대로 |
| U3 | 전송 중 TRANSPORT → −22, 전송은 같은 경로로 이어짐 | FR-01 | 같음 |
| U4 | 크기 한도: UDP 연결에서 CONFIG 1채널 361 −22 / 360 0, `ch_mask` 3의 181 −22 / 180 0, `ch_mask` 2의 360 0. TCP에서 361을 받아들인 뒤 TRANSPORT(UDP) −22. 거절 뒤 앞 설정이 남음 | FR-04 (T3) | 같음 |
| U5 | 시험이 UDP 5000 같은 포트를 먼저 묶어 둠 → TRANSPORT(UDP) −5, START는 TCP | FR-01 | 같음 |
| U6 | 정상 UDP 스트림: 출발 주소 (127.0.0.1, 보드 포트), 길이 32 + `pkt` × 채널 × 4, 헤더, `seq` 0부터 빈틈없이, `first_sample` 이어짐, IQ가 `SignalSource`를 직접 부른 값과 같음, TCP로는 ACK만 오고 그 `seq`가 0, 1, 2, …로 이어짐 | FR-05, FR-06 | 같음 |
| U7 | STOP 뒤 새 포트로 TRANSPORT(UDP), START: 새 스트림의 `seq`가 0부터, 앞 포트에는 ACK(STOP) 뒤 아무것도 오지 않음 | FR-06, FR-08 | 같음 |
| U8 | TRANSPORT(UDP) 뒤 TRANSPORT(TCP), START: DATA가 TCP로 오고, UDP 소켓이 닫혀 시험이 UDP 보드 포트를 묶을 수 있으며 `udpKeepAlive`가 빔 | FR-01, FR-11 | 같음 |
| U9 | 건너뛰기: 전송 중 0.6초 동안 `step()`·`pump()`를 부르지 않은 뒤 한 번 부름 | FR-07 | 받은 `first_sample`이 뛴 양 = `udpSkippedSamples`, \|0.6 × fs − 뛴 양\| ≤ 0.2 × fs + `pkt`, 그 차례에 보낸 수 ≤ 상한 |
| U10 | 상한: `pump()`를 2초 동안 짧게 부르기(1 MS/s 1채널, 2 MS/s 2채널) | NFR-08, FR-07 | `udpMaxBurst` ≤ 상한, 받은 데이터그램의 `first_sample` 뛴 양의 합 = `udpSkippedSamples`, 받은 수 = `udpDatagrams` |
| U11 | 정지 순서: STOP 뒤와 `n_blocks` 자동 종료 뒤 0.5초 동안 `step()`·`pump()`를 불러도 데이터그램이 더 오지 않음. 받은 수 = `udpDatagrams`. 자동 종료의 마지막 `seq` = `n_blocks` − 1 | FR-08 (T7) | 같음 |
| U12 | 전송 중 클라이언트가 TCP를 닫음(FIN과 RST 각각) | FR-09 (T8) | 다음 `step()` 뒤 1초 동안 데이터그램이 오지 않음, UDP 소켓 닫힘 |
| U13 | keepalive: TRANSPORT(UDP) 뒤 `udpKeepAlive` = [2 1 3], TRANSPORT(TCP) 뒤 [] | FR-09 | 같음 |
| U14 | 받는 쪽이 UDP 소켓을 닫음 → 1초 동안 `step()`·`pump()`가 MATLAB 오류 없이 돌고 `udpPortClosed` ≥ 1, `lastError`에 "포트 닫힘". 그 뒤 새 연결(TCP)이 정상 | FR-10 | 같음 |
| U15 | `UdpFaultBoard`: (a) 10051을 냄 → 연결이 닫히고(RST) `lastError` "UDP 송신 실패", `udpSendErrors` 1, 다음 연결 정상. (b) 10035를 냄 → 그 차례의 나머지가 건너뜀으로 셈, `seq` 이어짐, `first_sample` 뛴 양 = 건너뜀 | FR-10, FR-07 | 같음 |
| U16 | 연결 중 `UdpAllowed`를 바꾸면 `VirtualBoard:busy`, 대기에서는 바뀜 | FR-02 (A-02) | 같음 |
| U17 | `seq` 넘침: `UdpFaultBoard`로 `UdpSeqStart`를 2^32 − 3으로 두고 6개 보냄 | FR-06 | `seq`가 …, 2^32 − 1, 0, 1, 2 |
| A1 | SG 화면: "UDP 허용" 기본 끔, 연결이 생기면 단추가 흐려지고 끊기면 풀림(`tSgApp`) | FR-02 | 같음 |
| A2 | `statusSnapshot`의 전송 방식과 UDP 송신이 새 연결("TCP"), TRANSPORT(UDP) 뒤 START("UDP → 127.0.0.1:포트", 데이터그램 늘어남), TRANSPORT(TCP) 뒤 START("TCP"), 건너뜀이 생긴 때(시험이 MATLAB을 0.5초 붙잡음) 각각 2초 안에 바뀜 | FR-03 | 같음 |
| A3 | 두 번째 timer가 UDP로 전송하는 동안만 돌고, `close()` 뒤 이름이 `SgAppUdp`인 timer가 남지 않음 | ADR-04 | 같음 |
| A4 | `SgApp(UdpAllowed=true)`가 보드에 넘어가고 `reopen` 뒤에도 유지 | FR-02 | 같음 |
| X1–X3 | `sgapp.transportText`의 글자(연결 없음, TCP, UDP와 건너뜀) (`tSgAppText`) | FR-03 | 정한 글자 |
| 기존 | 지금 MATLAB 시험 전체를 고치지 않고 | FR-11 | 모두 통과 |

- 시험이 실패할 수 있는지: 앞 단위처럼 일부러 고장 낸 사본(예: 끈 상태에서 TRANSPORT를 받아들임, 전송 중 TRANSPORT를 받아들임, CONFIG의 한도 검사 빠짐, TRANSPORT의 한도 검사 빠짐, UDP `seq`를 START에서 0으로 하지 않음, UDP DATA로 `TxSeq`를 늘림, `first_sample`에서 건너뜀을 뺌, 상한 없음, 마지막 DATA 전에 ACK(STOP), keepalive 빠짐, 끊길 때 UDP 소켓을 닫지 않음, ICMP 오류로 MATLAB 오류, 막힘을 건너뜀으로 세지 않음, 목적지를 상대 IP가 아닌 곳으로, TRANSPORT(TCP)가 UDP 소켓을 닫지 않음, 두 번째 timer를 멈추지 않음 등 15개 안팎)을 만들어 시험이 잡는지 PC에서 본다.
- FR-11의 참조 클라이언트 확인: PC 안에서 `run_signal_board`(UDP 허용 끔)에 `pc_client.py`로 받아 지금(HEAD)과 같은 결과인지 본다(받은 블록 수, `seq` 오류 0).

### 실제 연결 확인과 측정 (B3 완료 조건)

| ID | 확인 | 실행 위치와 입력 | 기록 |
| --- | --- | --- | --- |
| P7 | NFR-08 측정(3.2 "3.4와 4.2에서 잴 것") | PC, 데스크톱 MATLAB의 `SgApp`(UDP 허용 켬) → PC 안의 UDP 받는 도구, 합성 신호, 조건 8개 × 10초 + 준비 실행 | 조건별 `udpMaxBurst`, 건너뜀, `pump()` 실행 시간. `-batch`의 `run_signal_board` 1 MS/s 1채널 한 번 |
| G1 | SG가 보낸 UDP를 젯슨 표시기가 받는다 | PC의 `SgApp`(데스크톱 MATLAB, UDP 허용 켬) → 젯슨 표시기 `--transport udp --no-gui`, 1 MS/s 1채널 60초 | 표시기 요약(`transport` "UDP", 손실, SG 건너뜀, 형식 오류, 늦은 정도), SG 통계(데이터그램, 건너뜀, `udpMaxBurst`) |
| G2 | 2 MS/s 2채널의 손실과 SG 부담 | G1과 같은 연결, 20초 3번(준비 실행 제외) | 회차별 손실, 건너뜀, SG `pump()` 실행 시간, 표시기 CPU. `viewer-udp` J3(시험 보드)와 비교 |
| G3 | "UDP 허용"을 끄면 표시기가 TCP로 받는다 | 같은 연결, 30초 | 표시기 요약의 `transport_note`(−38), 손실 |

- G1–G3에는 젯슨이 USB로 연결돼 있어야 한다(설계 전 측정을 한 21:36 무렵에는 연결돼 있지 않았다). 3.4를 시작할 때 연결을 부탁하고 `/jetson-preflight`를 한다. 젯슨에서 표시기를 돌리기 전에 다른 세션에 MATLAB과 5000 포트를 쓴다고 알린다.
- G1–G3는 4.2의 측정(30분, 조건표, 멈춤, 연결 감시)을 대신하지 않는다. 결과는 `construction/sg-udp/measurements.md`에 적고 `result-reviewer`로, 통신 코드와 `docs/interface.md`는 `icd-checker`로 검토받는다.

### 승인 때 확인할 것 (AI 도우미가 정한 것)

1. 시간에 맞춘 송신은 UDP로 전송하는 동안만 도는 두 번째 timer(5 ms)가 `VirtualBoard.pump()`를 불러 한다. 지금 50 ms timer와 TCP 모드는 그대로다.
2. 한 번에 보내는 양은 10 ms 분량까지(`UdpBurstSeconds`, 바꿀 수 있음). 0.2초 넘게 밀리면 10 ms 분량만 남기고 건너뛴다. 건너뛴 샘플은 만들지 않는다(그 뒤 신호의 위상이 이어지지 않음). 보내다 막힌 것도 건너뜀으로 센다.
3. `-batch`에서는 timer가 15.8 ms마다라 기본값으로는 건너뛴다. UDP 모드는 데스크톱 MATLAB에서 쓰고, `-batch`는 `UdpBurst=0.02`처럼 올려 쓴다(그때는 NFR-08을 지키지 못함). README에 적는다.
4. UDP 소켓은 연결마다 하나, 첫 TRANSPORT(UDP)에서 (TCP 연결의 내 주소, 서버 포트)에 묶고 TRANSPORT(TCP)나 연결 끝에서 닫는다. 비차단, 송신 버퍼 1 MiB, `SendTo`(ADR-03).
5. TRANSPORT의 검사 순서(3.1 표). "UDP 허용"을 끄면 길이와 관계없이 −38. 64바이트를 넘는 길이는 지금처럼 연결을 닫는다.
6. keepalive(2초, 1초, 3번)는 TRANSPORT(UDP)가 성공할 때 켜고 TRANSPORT(TCP)에서 끈다. 켜지 못하면 −5. UDP 모드였던 연결이 끊기면 소켓 오류 번호를 알림에 붙인다.
7. 받는 포트 닫힘(ICMP)은 세고 남기기만 하고 계속 보낸다. 그 밖의 송신 실패는 TCP의 쓰기 실패처럼 연결을 닫는다. SG는 ACK(STOP, −5)로 스트림을 끝내지 않으므로 표시기는 바꾸지 않는다.
8. 통계 키와 그 뜻(3.1 "통계"): UDP 모드의 `streamSamples`는 실제로 보낸 샘플, 밀림은 건너뜀을 포함한 위치로 계산한다. `dataMessages`는 UDP도 세고 `bytesSent`는 TCP만.
9. 화면: "연결" 칸에 "UDP 허용"과 "전송 방식", "상태" 칸에 "UDP 송신". 글자는 새 함수 `sgapp.transportText`. "UDP 허용"은 신호 설정이 아니므로 원격 명령으로 바꾸지 않는다.
10. 시험에서 송신 예외와 `seq` 시작 값을 넣으려고 `VirtualBoard`에 보호 메서드 `udpSendTo`와 보호 속성 `UdpSeqStart`를 두고, 시험 폴더의 하위 클래스가 바꾼다.
11. 3.2에서 PC로 잰 것(`output/pc-run-sgudp01`, 커밋하지 않음)에 따라 ADR-03, ADR-04를 유지한다. `requirements.md`의 A-07, A-08, A-09 상태를 이 설계와 함께 고쳤다.
12. 3.4의 G1–G3에는 젯슨 연결이 필요하다.

### 승인

- 3.1–3.3을 함께 승인받는다. 승인되면 이 설계와 `requirements.md`의 가정 상태, 기록을 커밋한다. 코드는 그 뒤(3.4)에 쓴다.
