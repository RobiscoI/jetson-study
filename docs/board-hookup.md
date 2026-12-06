# 보드 연결 절차서: 7020-SDR 보드의 IQ를 젯슨 화면에

7020-SDR 보드(팀 bare-metal 펌웨어, SDR ICD v1.0, TCP 5000)를 받은 날 따라 하는 순서입니다(작업 261205-board-rx, FR-09).

- **이 문서의 보드 쪽 내용은 팀 저장소(`main`의 `aa2e848`, 2026-12-06에 읽음)의 문서와 소스에서 읽은 것이고, 보드에서 해 본 것이 아닙니다.** 해 본 부분은 "보드 없이 해 보기"에 따로 적습니다. 보드에서 해 보면 이 문서를 고칩니다.
- 신호원은 SG 계측기(Keysight, 모델 미정)이고 손으로 조작합니다. 송신은 하지 않습니다(팀 펌웨어는 수신만).
- 주소: 보드 192.168.10.2/24(팀 문서의 고정 값), 젯슨 유선 192.168.10.10/24(이 저장소에서 정함, ADR-05).

## 0. 준비물

| 준비물 | 비고 |
| --- | --- |
| 7020-SDR 보드, 전원, JTAG·시리얼용 USB 케이블 | 콘솔은 PS UART1, 115200 baud(팀 문서) |
| Vitis 2022.2가 있는 PC | 펌웨어(`sdr.elf`)를 JTAG로 올림. 올리는 절차는 팀 저장소의 README를 따름 |
| 랜선 | 보드 ↔ 젯슨 직접 연결 |
| SG 계측기, SMA 케이블 | 보드 RX1에 연결. 필요하면 감쇠기 |
| 젯슨(모니터, 키보드), 표시기 묶음 `iq-viewer-<커밋>.tar.gz` | 묶음 만들기와 풀기는 `sw/jetson/iq-viewer/README.md`의 "묶음으로 쓰기" |

## 1. 한 번만 해 두는 것: 젯슨 유선 주소

젯슨의 유선 포트에 고정 주소 설정 `sdr-static`을 만듭니다(`sudo` 필요, 사용자가 실행).

```bash
sudo nmcli connection add type ethernet ifname eth0 con-name sdr-static autoconnect yes ip4 192.168.10.10/24
sudo nmcli connection modify sdr-static +ipv4.addresses <젯슨의 PC 대역 주소>/24 ipv4.never-default yes ipv6.method ignore connection.autoconnect-priority 10
sudo nmcli connection up sdr-static
ip -4 addr show eth0
```

- 둘째 주소(PC 대역)는 PC와 랜선으로 이어 시험할 때 씁니다. 값은 PC마다 달라 이 문서에 적지 않습니다.
- 인터넷용 랜을 꽂을 때: `sudo nmcli connection up "Wired connection 1"`. 다시 고정 주소로: `sudo nmcli connection up sdr-static`.
- 되돌리기: `sudo nmcli connection delete sdr-static`.

## 2. 잇는 순서

1. **RF를 끈 채로** 시작합니다. 계측기의 RF 출력이 꺼져 있는지 확인합니다.
2. 계측기 출력을 **−50 dBm 이하**로 맞춥니다(주의 사항은 아래 "입력 크기").
3. SMA 케이블로 계측기 출력 → 보드 RX1을 잇습니다. 안테나는 달지 않습니다.
4. 랜선으로 보드 ↔ 젯슨을 잇습니다.
5. 보드 전원을 켜고, Vitis가 있는 PC에서 펌웨어를 JTAG로 올립니다(팀 README).
6. 보드 콘솔(115200 baud)에 아래 줄이 나오는지 봅니다.

   ```text
   ICD_LISTEN ip=192.168.10.2 port=5000 protocol=SDR_ICD_v1.0 …
   ```

   이 줄이 나오지 않으면 표시기를 띄우지 않고 팀 README의 문제 해결을 봅니다.

## 3. 젯슨에서 확인하고 실행

```bash
ip route get 192.168.10.2        # "dev eth0 src 192.168.10.10"이 나와야 함
ping -c 3 192.168.10.2           # 답이 오는지 (보드가 ping에 답하는지는 보드에서 확인하지 못함)
cd iq-viewer-<커밋>
./iq-viewer 192.168.10.2
```

- 창이 뜨고 상태가 "수신 중"이 되면 연결된 것입니다. 보드 조건(2.56 MS/s, 대역폭 2 MHz, 0 dBFS 기준 2048, 이득 수동 0 dB, RX1)으로 시작합니다. 수동 0 dB는 거의 가장 낮은 이득이라 신호가 작게 보일 수 있습니다. 그때는 아래의 이득 옵션을 씁니다(보드에서 쓸 시작 이득은 미정).
- 중심 주파수를 바꾸려면: `./iq-viewer 192.168.10.2 --fc 2400000000`. 이득: `--gain-mode 0 --gain-db 20`(수동) 또는 `--gain-mode 1`(slow attack). 옵션 전체는 `./iq-viewer --help`.
- "설정 거부"가 뜨면 화면의 코드를 봅니다: −22는 보드가 받지 않는 값(샘플률 2.56 MS/s 미만 등), −5는 보드 안의 장치 설정이나 수신 시작이 실패한 것입니다(`sw/jetson/iq-viewer/README.md`의 "보드에 붙이기").

## 4. 신호를 넣어 확인 (FR-10, FR-12)

1. 계측기 주파수를 수신 중심에서 **+160 kHz** 띄웁니다(예: 중심 915 MHz면 915.16 MHz). CW, −50 dBm 이하.
2. RF 출력을 켭니다. 스펙트럼에 봉우리가 중심 +160 kHz 근처에 보이는지 봅니다. 허용 오차는 **미정**입니다(보드와 계측기의 기준 클록 오차를 모름).
3. 봉우리가 낮으면 계측기 출력을 올리기 전에 먼저 표시기의 이득을 올립니다.
4. RF 출력을 껐다 켜며 봉우리가 사라지고 돌아오는지 봅니다. 끄고 켠 시각을 적습니다.

## 5. 적어 둘 것 (FR-11)

| 항목 | 어디서 보는가 |
| --- | --- |
| 샘플의 최대 절댓값(12비트 범위 −2048…2047 안인지) | 표시기의 히스토그램과 측정값 |
| 보드가 받은 설정과 적용한 값(Fs, BW, LO) | 보드 콘솔의 `ICD_CONFIG … status=N` 줄(요청한 값과 결과), `ICD_START` 줄, 그리고 적용한 값을 읽어 찍는 `APPLIED source=driver_readback …` 줄(`fs_hz`·`bw_hz`, `lo_hz`, `gain_mode`·`gain_db`). 팀 소스(`rx_config.c`, 팀 저장소 `main`의 `aa2e848`)를 읽으면 ICD의 CONFIG도 이 줄을 찍는 함수를 거친다. 보드에서 본 것은 아니다. 팀 문서는 이 값이 드라이버가 되읽은 값이고 실제 클록을 잰 것이 아니라고 적는다 |
| 받은 샘플률, 끊김, 늦은 정도 | 표시기의 상태 줄, 끝날 때의 요약(`SUMMARY`) |
| 거절 코드가 나왔다면 그 코드와 그때의 설정 | 표시기의 상태 줄 |
| 계측기의 주파수와 출력, 케이블, 감쇠기 | 손으로 |

예상과 다른 값은 지우지 않고 그대로 적습니다. 결과에는 "젯슨, 실제 SDR"이라고 적습니다.

## 입력 크기 (NFR-06)

- 보드 RX가 견디는 최대 입력은 **확인하지 못했습니다**(보드 앞단에 LNA가 있는지 모름). 확인하기 전에는 계측기 출력을 −50 dBm 이하에서 시작해 조금씩 올립니다.
- 히스토그램의 "양 끝 칸"이 0%가 아니게 되면(포화) 더 올리지 않고 이득이나 출력을 낮춥니다.
- 안테나로 내보내지 않습니다. 케이블로만 잇습니다.

## 끝낼 때

1. 계측기 RF 출력을 끕니다.
2. 표시기 창의 [정지]를 누르거나 창을 닫습니다.
3. 보드 전원을 끕니다.

## 보드 없이 해 보기

보드 자리에 PC의 보드 흉내 서버를 세워 2–3절을 미리 해 봅니다(합성 신호. "보드에서 됨"이 아닙니다).

```bash
# PC (랜선으로 젯슨과 이음)
python sw/shared/sdrp/fw_board.py --bind <PC 유선 주소> --port 5000
# 젯슨
ip route get <PC 유선 주소>       # dev eth0
./iq-viewer <PC 유선 주소>
# 스펙트럼의 봉우리가 중심 +160 kHz, 약 −6 dBFS면 정상
```

- PC 방화벽에 젯슨의 유선 주소에서 오는 TCP 5000을 허용하는 규칙이 있어야 합니다(관리자 PowerShell): `New-NetFirewallRule -DisplayName "SDRP 5000 (Jetson LAN)" -Direction Inbound -Action Allow -Protocol TCP -LocalPort 5000 -RemoteAddress <젯슨의 PC 대역 주소>`
- 선택: PC 유선 어댑터에 192.168.10.2를 하나 더 넣으면 3절의 명령을 글자 그대로 해 볼 수 있습니다(끝나면 지웁니다. 보드와 같은 주소라 보드를 이을 때 남아 있으면 안 됩니다).

해 본 결과:

- **유선으로는 아직 해 보지 않았습니다**(젯슨 유선 주소와 PC 방화벽 규칙을 넣기 전, 2026-12-07 기준). 해 보면 날짜와 결과를 여기에 적습니다.
- 같은 묶음으로 USB 네트워크(랜선 대신 USB 케이블, 젯슨 쪽 `l4tbr0`)에서는 해 봤습니다: 젯슨의 빈 폴더에 풀고 `./iq-viewer <PC의 USB 쪽 주소>`로 창이 뜨고 끊김 없이 받았습니다(합성 신호, 봉우리 +160 kHz, −6.02 dBFS). 2.56 MS/s를 10분 받는 동안 끊김 0, 화면은 초당 20번 그렸습니다. USB 네트워크는 약 33 MB/s까지라 5 MS/s는 되고 10 MS/s는 되지 않았습니다(2026-12-07, 젯슨). 기록은 작업 261205-board-rx의 `construction/viewer-bundle/measurements.md`, `construction/jetson-lan/measurements.md`입니다.
