# 데이터시트와 제조사 문서 목록

신호 사슬의 속도 계산([`docs/chain-budget.md`](../../chain-budget.md))에 쓴 문서의 목록이다.
받은 파일은 이 폴더에 두지만 커밋하지 않는다(`.gitignore`). 다시 받을 때는 아래 주소를 쓰고, SHA-256으로 같은 판인지 확인한다.

- 받은 날: 2026-12-30. AD9361 문서 둘은 사용자가 받아 작업용 PC에 두었고, 나머지는 AI 도우미가 작업용 PC에서 받았다
- 값을 읽은 쪽 번호는 PDF의 쪽 번호(첫 장이 1)다

## 받아서 읽은 문서

| 대상 | 문서 | 판 | 받는 주소 | 파일 이름 | SHA-256 | 쓴 곳 |
| --- | --- | --- | --- | --- | --- | --- |
| SoC | Zynq-7000 SoC Data Sheet: Overview (DS190) | v1.11.1, 2018-07-02 | https://docs.amd.com/v/u/en-US/ds190-Zynq-7000-Overview | `ds190-Zynq-7000-Overview.pdf` | `f5d9257f94fa6140d4a0519a0185e43fea1dc79c806378f24416fdf25c34ff98` | 1쪽·8쪽: 10/100/1000 이더넷 MAC 2개(GMII, RGMII, SGMII). 1쪽·8쪽: DDR3·DDR3L 16/32비트, 주소 공간 1 GB |
| SoC | Zynq-7000 SoC (Z-7007S – Z-7020): DC and AC Switching Characteristics (DS187) | v1.21, 2020-12-01 | https://docs.amd.com/v/u/en-US/ds187-XC7Z010-XC7Z020-Data-Sheet | `ds187-XC7Z010-XC7Z020-Data-Sheet.pdf` | `61e245380c01d2b9cc1350d529265d185e04c1c0379b0fdb3adcba76585c8dac` | 26쪽 표 36: RGMII 클록 125 MHz(1000 Mb/s 동작 기준) |
| RF 칩 | AD9361 데이터시트 "RF Agile Transceiver" | Rev. G, 2024년 3월, 39쪽 | https://www.analog.com/media/en/technical-documentation/data-sheets/AD9361.pdf | `AD9361.pdf` | `c5a1f4504464bf3ef770d731fa3a433c238c6525c89b2185dabee4536a40b476` | 1쪽: 수신 LO 70 MHz–6.0 GHz, 채널 대역폭 200 kHz 미만–56 MHz, 12비트 ADC, 필터를 지난 뒤 12비트로 나온다는 설명. 6쪽 표 1: 기준 클록 범위(수정 19–50 MHz, 외부 발진기 20–80 MHz). 9쪽 표 1: LVDS `DATA_CLK` 최대 245.76 MHz. 35쪽: 수신 쪽 설명(12비트 Σ-Δ ADC, 속도를 낮추는 필터, 128탭 FIR). 36쪽: BBPLL 700–1400 MHz |
| RF 칩 | AD9361 Reference Manual (UG-570) | Rev. A, 2015년 6월, 128쪽 | https://www.analog.com/media/en/technical-documentation/user-guides/AD9361_Reference_Manual_UG-570.pdf | `AD9361_Reference_Manual_UG-570.pdf` | `51770371c48a7320f7ce540ed554b1f276e85e6e099a76c1e74e3929101e92dc` | 9쪽 식 (3)·(4)와 표 5: 아날로그 필터의 나눗수와 실제 대역폭. 15쪽, 16쪽 그림 3: 외부 기준 클록 5–320 MHz(권장 19–80 MHz). 19쪽, 20쪽 그림 7: BBPLL 715–1430 MHz. 33쪽 그림 17: 수신 신호가 지나는 필터와 ADC의 차례, 아날로그 필터의 모서리, HB3·HB2·HB1의 계수. 34쪽: FIR(그대로, 2분의 1, 4분의 1. 16–128탭). 36쪽: ADC가 바로 내는 값의 범위(+4 – −4), `ClkRF`의 뜻. 107쪽, 109쪽, 110쪽 그림 79: LVDS로 샘플을 싣는 차례와 값의 범위(0x7FF, 0x800). 108쪽: 표 50의 최대 61.44 MSPS(LVDS), 본문의 `DATA_CLK` 최대 245.76 MHz |
| RF 칩 | AD9361 high performance, highly integrated RF Agile Transceiver Linux device driver (ADI 문서 사이트, 웹 문서) | 판 표기 없음. 2026-12-30에 읽음 | https://analogdevicesinc.github.io/linux/drivers/iio-transceiver/ad9361/ | `adi-linux-driver-ad9361.html` | `e4d86b6b7a6de940162a3d4c836f882dac7d4aaf806da2e6193ceb535294a271` | "List chosen RX Path Rates" 표: BBPLL, ADC, R2, R1, RF, RXSAMP의 뜻. 샘플 속도 범위와 ADC 최소 25 MSPS |
| FPGA IP | AXI AD9361 (ADI HDL 문서, 웹 문서) | 판 표기 없음. 2026-12-30에 읽음 | https://analogdevicesinc.github.io/hdl/library/axi_ad9361/index.html | `adi-hdl-axi_ad9361.html` | `2992744841d43ffb23e21b52afb999e3f530b90a8354c5a5776cbbf097ff2af3` | 받는 쪽 샘플은 16비트로 부호 확장된다는 설명 |
| FPGA IP | AXI DMAC (ADI HDL 문서, 웹 문서) | 판 표기 없음. 2026-12-30에 읽음 | https://analogdevicesinc.github.io/hdl/library/axi_dmac/index.html | `adi-hdl-axi_dmac.html` | `eb0c05ba65982f3e922f54d426b46ad7d70ed7195b00916a5cf9a9766e657538` | 레지스터 `X_LENGTH` = 옮길 바이트 수 − 1. `DMA_LENGTH_WIDTH`(기본 24비트) |

- AMD 문서는 위 주소가 보기 화면이라 PDF가 바로 내려오지 않는다. 화면의 내려받기 단추를 쓰거나, 문서 사이트의 검색으로 문서 번호를 찾아 받는다
- AD9361 문서 둘을 사용자가 받은 까닭은 AI 도우미가 쓰는 명령줄 내려받기에 `www.analog.com`이 응답하지 않아서다. 첫 장과 PDF의 문서 정보로 제목과 판을 확인했다. UG-570의 주소는 ADI 문서 사이트의 AD9361 설명 쪽이 거는 것이다(https://analogdevicesinc.github.io/system-level/solutions/reference-designs/fmcomms2/common/ad9361_ad9363_ad9364_general_description/)
- **번호가 같은 다른 문서에 주의**: AMD의 UG570은 "UltraScale Architecture Configuration User Guide"로, UltraScale FPGA의 설정 안내서다. AD9361과 관계없고 이 보드의 칩(Zynq-7020)에도 해당하지 않는다
- 웹 문서는 판 번호가 없어 읽은 날과 그날 받은 HTML의 SHA-256을 적었다. 내용이 바뀌면 값이 달라진다

## 받지 않은 문서

| 대상 | 문서 | 받는 주소 | 상태 |
| --- | --- | --- | --- |
| 랜 PHY | RTL8211E 데이터시트 | 미정(제조사가 공개 주소로 주지 않음) | 받지 않음 |

- 계획에 넣었던 AXI DMA 제품 안내서(PG021)는 쓰지 않는다. 팀 보드의 로직은 Xilinx AXI DMA가 아니라 ADI의 AXI DMAC를 쓴다(팀 저장소 `aa2e848`의 `rx_board.c`가 `axi_dmac`를 씀)
- Zynq-7000 기술 참고서(UG585)는 웹 문서로만 제공되고(https://docs.amd.com/r/en-US/ug585-zynq-7000-SoC-TRM) 이번 계산에는 쓰지 않았다

## 문서가 아닌 근거

| 근거 | 위치 | 쓴 곳 |
| --- | --- | --- |
| 팀 SDR 저장소의 보드 펌웨어 소스(읽기만) | 커밋 `aa2e848`(2026-12-06), `vivado_project/sdr/vitis/sdr/src/` | 기준 클록, 부팅 클록 사슬, 샘플 속도와 대역폭의 한계, 블록과 링 크기, 포트 |
| 팀 저장소에 든 ADI no-OS 드라이버(`no-OS/ad9361.c`, `ad9361.h`, `ad9361_api.c`. Analog Devices, 2014, BSD 계열 조건) | 같은 커밋, 같은 폴더의 `no-OS/` | ADC와 BBPLL의 범위(상수), 속도를 낮추는 비율의 표, 클록 사슬을 정하는 함수 |
| 팀 문서 | 같은 커밋, `docs/hw-design-spec.md`, `docs/bw10m-design.md`, `docs/implemented-spec.md` | 칩 종류(XC7Z020-1CLG400, AD9361, RTL8211E), 1.28의 출처, 랜선 사용량 계산 |

팀 저장소의 파일은 이 저장소로 옮기지 않았다. 값과 위치만 적는다.
