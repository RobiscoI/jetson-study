# qemu-7020: 팀 7020 펌웨어를 QEMU에서 돌리기

7020-SDR 보드가 없어도 팀 펌웨어의 통신 부분(ICD 서버, 스트림, 설정, lwIP)을 PC의 QEMU에서 돌려,
PC나 젯슨의 프로그램이 접속해 IQ를 받게 한다. 작업 261230-orin-port에서 만들었다.

- 확인되는 것: ICD 메시지 형식과 순서, 오류 응답, 링이 찼을 때의 처리, 받는 프로그램과의 연결
- 확인되지 않는 것: RF, AD9361, PL(FPGA), 실제 전송 속도. IQ는 가짜 보드가 만든 고정 톤이다
- 검토 기록: [`docs/aidlc/intents/261230-orin-port/inception/qemu-feasibility.md`](../../../docs/aidlc/intents/261230-orin-port/inception/qemu-feasibility.md)

## 파일

| 파일 | 하는 일 |
| --- | --- |
| `qemu_board.c` | 가짜 보드. 팀 펌웨어의 `rx_board.c`와 `no-OS/` 드라이버 대신 링크한다 |
| `make_bsp.tcl` | Xilinx BSP와 lwIP를 만든다(xsct). `build_qemu.ps1`이 부른다 |
| `build_qemu.ps1` | 팀 소스를 작업 폴더에 복사해 빌드하고 가짜 보드와 링크한다 |
| `run_qemu.ps1` | QEMU를 실행한다. UART가 그 창에 나온다 |
| `plot_iq.py` | `pc_client.py`가 저장한 IQ를 그림으로 그린다(numpy, matplotlib) |

## 준비물

- Vitis 2022.2(QEMU 6.1.0과 ARM 컴파일러가 들어 있다)
- 팀 SDR 저장소 사본(`git fetch`가 된 것). 읽기만 한다(`git archive`)
- 짧은 경로의 작업 폴더. Vitis가 만드는 경로가 길어 Windows의 260자 제한에 걸린다.
  스크립트는 작업 폴더 경로가 60자를 넘으면 멈춘다(넉넉히 잡은 값이고 정확한 한계를 잰 것은 아니다)

## 쓰는 법

PowerShell에서, 이 폴더에서 실행한다.

```powershell
$sdr = "<팀 SDR 저장소 폴더>"; $vitis = "<Vitis 2022.2 폴더>"; $work = "<짧은 작업 폴더>"
.\build_qemu.ps1 -SdrRepo $sdr -Vitis $vitis -Work $work -Slow 4    # 처음 약 35초, 다음부터 약 6초
.\run_qemu.ps1 -Vitis $vitis -Elf $work\sdr_qemu_slow4.elf           # READY가 나오면 접속할 수 있다. Ctrl+C로 끈다
```

다른 창에서, 저장소 최상위에서 받는다.

```powershell
python sw\shared\sdrp\rx_rate.py --host 127.0.0.1 --port 15000 --fs 2560000 --bw 2000000 --duration 5 --quiet
```

| 만들어지는 파일(작업 폴더) | 내용 |
| --- | --- |
| `sdr_team.elf` | 팀 펌웨어 그대로. QEMU에서는 AD9361 확인에서 멈춘다(비교용) |
| `sdr_qemu.elf` | 가짜 보드, 샘플이 실제 시간 속도로 나옴. QEMU가 못 따라가 링이 찬다(장애 처리를 볼 때) |
| `sdr_qemu_slow4.elf` | 가짜 보드, 샘플이 4배 천천히 나옴(`-Slow 4`). 평소에 쓴다 |
| `source-commit.txt`, `*.log` | 복사한 팀 소스의 커밋, 단계별 로그 |

- 포트: PC의 `127.0.0.1` 15000, 15001, 15002가 펌웨어의 5000(ICD), 5001(제어), 5002(연속 IQ)로 이어진다. `-Base`로 바꾼다
- 다른 장비(젯슨)에서 받을 때는 SSH 터널을 쓴다: `ssh -R 15000:127.0.0.1:15000 <젯슨>` 뒤 젯슨에서 `--host 127.0.0.1 --port 15000`
- 팀 소스를 다시 복사하려면 작업 폴더의 `ws`를 지운다

## 가짜 보드가 하는 일

| 실제 보드 | 가짜 보드 |
| --- | --- |
| AD9361 설정(SPI) | 쓴 값을 변수에 기억했다가 그대로 돌려준다. LO와 이득을 바꿔도 신호는 변하지 않는다 |
| ADC 코어 | overflow 비트 하나만 있다 |
| DMA(axi_dmac) | ID 4개짜리 대기열. 샘플률에 맞춘 시각이 되면 버퍼를 합성 IQ로 채우고 완료 비트를 세운다 |
| RF 신호 | RX1은 +fs/8(진폭 800), RX2는 −fs/16(진폭 400)의 톤과 작은 잡음. 0 dBFS 기준 2048 |

QEMU의 타이머는 100 MHz로 센다(펌웨어는 CPU 클럭의 절반으로 계산한다). 그래서 펌웨어의 "1초"는 약 3.3초이고,
가짜 보드는 100 MHz로 계산해 샘플이 나오는 시각을 맞춘다.

## 확인한 것

2026-12-30, 작업용 PC(Windows 11), Vitis 2022.2, 팀 저장소 `aa2e848`, 합성 신호.
이 폴더의 스크립트로 처음부터 빌드해 `sdr_qemu_slow4.elf`를 띄우고 받았다.

- 샘플률 설정 2.56 MS/s, 1채널, 10초 요청(받은 시간 9.73초): DATA 1,525개, 끊김 0, seq 오류 0, `ACK(STOP, 0)`. 4배 천천히 내보내는 빌드라 실제로 받은 속도는 0.64 MS/s다
- 2채널 32블록: 순서와 연속성 통과, RX1 +0.32 MHz, RX2 −0.16 MHz
- Orin Nano Super에서 받기(SSH 터널)는 옮기기 전의 같은 파일로 확인했다(검토 기록)

젯슨 Nano 2GB에서는 받아 보지 않았다.

## 출처와 라이선스

- 이 폴더의 파일은 이 저장소에서 쓴 것이다. 팀 저장소나 외부의 코드를 옮겨 오지 않았다
- `make_bsp.tcl`의 BSP 옵션 값은 팀 저장소 `aa2e848`의 `tools/generate_platform.tcl`에 있는 값과 같게 맞췄다
- 빌드할 때 팀 펌웨어와 그 안의 Analog Devices no-OS 코드를 작업 폴더에 복사해 쓴다. 만들어진 ELF는 커밋하지 않는다.
  Analog Devices의 라이선스에는 "Analog Devices 부품에서 실행하거나 그 부품에 직접 연결해 쓸 것"이라는 조건이 있다.
  QEMU에서 돌리는 것이 이 조건에 맞는지는 확인하지 않았으니, 만든 ELF를 밖에 내보내지 않는다
