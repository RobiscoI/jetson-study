# 7020 보드를 QEMU로 대신할 수 있는지 검토

작성: 2026-12-30. 사용자 요청 "7020보드는 qemu로 진행할 수 있는지 검토해줘".

## 결론

- **할 수 있다. 단, 통신까지다.** 팀 펌웨어의 통신 코드(ICD 서버, 스트림, 설정, lwIP)는 QEMU에서 그대로 돌고, PC와 Orin이 거기에 접속해 IQ를 받았다.
- 팀이 만드는 `sdr.elf`를 고치지 않고 돌리면 AD9361 확인에서 멈춘다. AD9361과 PL(FPGA)을 가짜 보드 파일 하나로 바꿔 링크해야 한다.
- RF, AD9361, PL, 실제 속도는 QEMU로 확인할 수 없다. 이것들은 보드가 있어야 한다.

구성도: [`qemu-flow.drawio`](qemu-flow.drawio)

## 확인한 환경

| 항목 | 값 |
| --- | --- |
| 실행 위치 | 작업용 PC(Windows 11). 받는 쪽은 같은 PC와 Orin Nano Super |
| QEMU | Vitis 2022.2에 든 6.1.0(`data/emulation/qemu_win/qemu`), 기계 `xilinx-zynq-a9`, 메모리 1024 MB |
| 팀 펌웨어 | 팀 저장소 `origin/main` `aa2e848`. `git archive`로 꺼내 복사본에서 빌드함(팀 저장소는 고치지 않음) |
| 컴파일러 | Vitis 2022.2의 `arm-none-eabi-gcc`, BSP는 xsct로 다시 만듦(lwip211 1.8, 팀 `tools/generate_platform.tcl`과 같은 옵션) |
| 받는 프로그램 | 이 저장소 `b6258b9`의 `sw/shared/sdrp/rx_rate.py`, `pc_client.py`. 팀의 `tools/set_rx.py` |
| 신호 | 합성(가짜 보드가 만든 톤과 잡음). RF 없음 |
| 파일과 로그 | `output/run-130/`(이 PC에만 있음. 커밋하지 않음) |

## 무엇을 바꿨나

| 부분 | QEMU에서 | 비고 |
| --- | --- | --- |
| `main.c`, `icd_server.c`, `rx_stream.c`, `rx_config.c`, `tcp_control.c`, `lo_command.c`, `board/xemacpsif_physpeed.c` | 팀 코드 그대로 | 팀 `tools/build.ps1`이 만든 오브젝트를 그대로 링크함 |
| lwIP, 이더넷 드라이버, 타이머, UART | Xilinx BSP 그대로 | QEMU가 GEM, PHY, 타이머, UART를 흉내 냄 |
| `rx_board.c`, `no-OS/`(AD9361, axi_dmac, axi_adc) | `qemu_board.c`로 바꿈 | 설정값을 기억만 하고, fs에 맞춘 시각에 DMA 버퍼를 합성 IQ로 채움 |

가짜 보드의 신호는 고정이다. RX1은 +fs/8, RX2는 −fs/16에 톤이 있고, LO와 이득을 바꿔도 변하지 않는다. 밖에서 IQ를 넣는 길은 없다.

## 결과

모두 작업용 PC의 QEMU, 합성 신호, 2026-12-30 00:36–00:59. 동작을 보려고 한 번씩 돌린 값이라 성능 기준값으로 쓰지 않는다.

| 확인한 것 | 결과 |
| --- | --- |
| 고치지 않은 팀 ELF | `SPI_PRODUCT_ID[0]=0x00` → `FAIL stage=SPI_PREFLIGHT status=-19`. 네트워크는 시작되지 않음 |
| 가짜 보드로 바꾼 ELF | `READY`까지 올라오고 5000, 5001, 5002를 엶 |
| CONFIG, START, DATA, STOP | 정상. 끊김 0, seq 오류 0 |
| 범위 밖 설정(99 MS/s) | `ACK(CONFIG, −22)` |
| `n_blocks` 7 | DATA 7개를 보내고 스스로 `ACK(STOP, 0)` |
| 제어 포트 5001(`set_rx.py`) | 2채널, 대역폭 4 MHz로 바뀌고 5.12 MS/s로 답함 |
| IQ 내용(2채널, 채널당 131,072샘플) | RX1 +0.32 MHz, RX2 −0.16 MHz(2.56 MS/s의 +fs/8, −fs/16). 채널 순서가 맞음 |
| Orin에서 받기(SSH 터널, 4배 느리게) | 1채널 9.7초, 2채널 4.8초. 끊김 0, seq 오류 0 |

### 속도

| 가짜 보드 | 설정 | 필요한 양 | 나간 양 | 결과 |
| --- | --- | --- | --- | --- |
| 실제 시간 | 2.56 MS/s 1채널, 5초 | 10.24 MB/s | 7.0–7.4 MB/s | 5초 동안은 끊기지 않음 |
| 실제 시간 | 2.56 MS/s 1채널, 45초 요청 | 10.24 MB/s | 4.7 MB/s | 11.9초에 링이 차서 `ACK(STOP, −5)` |
| 실제 시간 | 5.12 MS/s 1채널 | 20.48 MB/s | 6.8 MB/s | 4.8초에 같은 이유로 끝남 |
| 실제 시간 | 25.6 MS/s 1채널 | 102.4 MB/s | 8.5 MB/s | 0.7초에 같은 이유로 끝남 |
| 4배 느리게 | 2.56 MS/s 1채널, 30초 | 2.56 MB/s | 2.57 MB/s | 끊김 없음 |
| 4배 느리게 | 2.56 MS/s 2채널, 5초 | 5.12 MB/s | 5.14 MB/s | 끊김 없음 |

- `pkt_samples` 256, 4,096, 65,536의 속도는 7.38, 6.99, 7.43 MB/s로 차이가 작다.
- TCP 송신 버퍼를 65,535에서 32,768로 줄여도 느려지지 않았다(5.3–5.5 → 5.8–6.0 MB/s). 창 크기가 막는 것이 아니라 QEMU의 처리 속도가 한계로 보인다. 이때 다른 세션의 시험이 같은 PC에서 돌고 있었다.
- 00:43–00:44에 QEMU 둘이 같은 포트로 겹친 결과는 버렸다.

## 할 수 있는 것과 없는 것

| QEMU로 확인할 수 있음 | 보드가 있어야 함 |
| --- | --- |
| ICD 메시지 형식과 순서, 오류 응답 | RF 수신, LO, 이득, 필터 |
| 링이 찼을 때와 연결이 끊겼을 때의 처리 | AD9361 초기화, LVDS 조정 |
| 펌웨어를 고친 뒤의 통신 회귀 시험 | PL의 실제 DMA와 overflow |
| 표시기가 팀 코드와 붙는지 | 25.6 MS/s(102.4 MB/s) 전송 속도 |

`sw/shared/sdrp/fw_board.py`(펌웨어 동작을 흉내 낸 Python 서버)와의 차이: 그쪽은 빠르고 준비할 것이 없지만 흉내이고, QEMU는 느리지만 팀의 실제 코드다.

## 알아 둘 것

- 부팅 때 `unable to determine type of EMAC`이 찍히지만 동작에는 영향이 없다. Xilinx lwIP의 `xadapter.c`에서 해당 `case`에 `break`가 없어 다음 문장까지 실행되는 것이다(소스를 읽은 것).
- QEMU의 global timer는 100 MHz로 센다. 펌웨어는 CPU 클럭의 절반으로 계산하므로 펌웨어의 "1초"는 실제로 약 3.3초다. 가짜 보드는 100 MHz로 계산해 샘플 시각을 맞춘다.
- Vitis가 만드는 경로가 길어서 작업 폴더 경로가 길면 260자 제한에 걸려 BSP 만들기가 실패한다. `C:\work\qemu7020`처럼 짧은 폴더를 쓴다.
