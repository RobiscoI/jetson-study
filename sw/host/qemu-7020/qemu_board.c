/* qemu_board.c - QEMU에서 팀 7020 펌웨어를 돌리기 위한 가짜 보드 계층.
 *
 * 이 저장소에서 쓴 파일이다(작업 261230-orin-port). 팀 펌웨어의 머리 파일(ad9361.h, axi_dmac.h 등)을
 * 빌드할 때 참조하지만 그 내용을 옮겨 오지 않았다. 빌드 방법은 README.md.
 *
 * 팀 펌웨어의 rx_board.c와 src/no-OS/ 드라이버 대신 링크한다. 흉내 내는 것은 세 가지다.
 *   1. AD9361 설정값: 쓴 값을 기억했다가 그대로 돌려준다(칩, SPI, RF 없음).
 *   2. axi_ad9361 ADC 코어: overflow 비트 하나만 있다.
 *   3. axi_dmac: ID 4개짜리 대기열. fs에 맞춘 시각이 되면 버퍼에 합성 IQ를 채우고 완료 비트를 세운다.
 *      합성 IQ는 run_qemu.ps1 -Waveform으로 넣은 파일이고, 파일이 없으면 톤이다.
 * 나머지(main, icd_server, rx_stream, rx_config, tcp_control, lwIP, GEM/PHY 드라이버)는 팀 코드 그대로다.
 */
#include <errno.h>
#include <inttypes.h>
#include <math.h>
#include <stdio.h>
#include <string.h>
#include "ad9361.h"
#include "ad9361_api.h"
#include "axi_adc_core.h"
#include "axi_dmac.h"
#include "parameters.h"
#include "rx_board.h"
#include "rx_config.h"
#include "rx_stream.h"
#include "xtime_l.h"

/* QEMU의 Cortex-A9 global timer는 BSP 설정(CPU/2)과 상관없이 100 MHz로 센다. */
#define QEMU_TIMER_HZ 100000000ULL
/* 1이면 fs 그대로, 4면 샘플이 4배 느리게 나온다(-DQEMU_SLOW=4). QEMU의 TCP가 못 따라갈 때 쓴다. */
#ifndef QEMU_SLOW
#define QEMU_SLOW 1
#endif
#define BLOCK_BYTES RX_STREAM_BLOCK_BYTES
#define ADC_OVF_REG 0x88U
#define ADC_OVF_BIT 4U

/* ---------- 1. AD9361: 기억만 하는 설정값 ---------- */
static struct ad9361_phy_platform_data fake_pdata;
static struct axi_adc fake_adc = { .name = "qemu_adc", .num_channels = 2 };
static struct ad9361_rf_phy fake_phy = { .pdata = &fake_pdata, .rx_adc = &fake_adc };
static uint32_t cur_fs = RX_SAMPLE_RATE_HZ, cur_rx_bw = RX_RF_BANDWIDTH_HZ, cur_tx_bw = RX_RF_BANDWIDTH_HZ;
static uint64_t cur_rx_lo = RX_DEFAULT_LO_HZ, cur_tx_lo = RX_DEFAULT_LO_HZ;
static uint8_t cur_gc_mode[2];
static int32_t cur_gain[2];

int32_t ad9361_get_rx_sampling_freq(struct ad9361_rf_phy *phy, uint32_t *hz) { (void)phy; *hz = cur_fs; return 0; }
int32_t ad9361_get_rx_rf_bandwidth(struct ad9361_rf_phy *phy, uint32_t *hz) { (void)phy; *hz = cur_rx_bw; return 0; }
int32_t ad9361_get_tx_rf_bandwidth(struct ad9361_rf_phy *phy, uint32_t *hz) { (void)phy; *hz = cur_tx_bw; return 0; }
int32_t ad9361_get_rx_lo_freq(struct ad9361_rf_phy *phy, uint64_t *hz) { (void)phy; *hz = cur_rx_lo; return 0; }
int32_t ad9361_get_tx_lo_freq(struct ad9361_rf_phy *phy, uint64_t *hz) { (void)phy; *hz = cur_tx_lo; return 0; }
int32_t ad9361_set_rx_lo_freq(struct ad9361_rf_phy *phy, uint64_t hz) { (void)phy; cur_rx_lo = hz; return 0; }

int32_t ad9361_set_rx_gain_control_mode(struct ad9361_rf_phy *phy, uint8_t ch, uint8_t mode)
{ (void)phy; cur_gc_mode[ch & 1] = mode; return 0; }
int32_t ad9361_get_rx_gain_control_mode(struct ad9361_rf_phy *phy, uint8_t ch, uint8_t *mode)
{ (void)phy; *mode = cur_gc_mode[ch & 1]; return 0; }
int32_t ad9361_set_rx_rf_gain(struct ad9361_rf_phy *phy, uint8_t ch, int32_t db)
{ (void)phy; cur_gain[ch & 1] = db; return 0; }
int32_t ad9361_get_rx_rf_gain(struct ad9361_rf_phy *phy, uint8_t ch, int32_t *db)
{ (void)phy; *db = cur_gain[ch & 1]; return 0; }

int32_t ad9361_calculate_rf_clock_chain(struct ad9361_rf_phy *phy, uint32_t fs, uint32_t gov,
                                        uint32_t *rx, uint32_t *tx)
{
    int i;
    (void)phy; (void)gov;
    for (i = 0; i < 6; i++) rx[i] = tx[i] = fs; /* 실제 분주 계산은 하지 않는다. */
    return 0;
}
int32_t ad9361_set_trx_clock_chain(struct ad9361_rf_phy *phy, uint32_t *rx, uint32_t *tx)
{ (void)phy; (void)tx; cur_fs = rx[5]; return 0; }
int32_t ad9361_get_trx_path_clks(struct ad9361_rf_phy *phy, uint32_t *rx, uint32_t *tx)
{ return ad9361_calculate_rf_clock_chain(phy, cur_fs, 0, rx, tx); }
int32_t ad9361_update_rf_bandwidth(struct ad9361_rf_phy *phy, uint32_t rx_bw, uint32_t tx_bw)
{ (void)phy; cur_rx_bw = rx_bw; cur_tx_bw = tx_bw; return 0; }
int32_t ad9361_set_no_ch_mode(struct ad9361_rf_phy *phy, uint8_t channels)
{ phy->pdata->rx2tx2 = channels == 2; return 0; }
int32_t ad9361_dig_tune(struct ad9361_rf_phy *phy, uint32_t max_freq, enum dig_tune_flags flags)
{ (void)phy; (void)max_freq; (void)flags; return 0; } /* LVDS가 없으니 늘 성공 */
int32_t ad9361_spi_write(struct no_os_spi_desc *spi, uint32_t reg, uint32_t val)
{ (void)spi; (void)reg; (void)val; return 0; }

/* ---------- 2. ADC 코어: overflow 비트(1을 쓰면 지워짐) ---------- */
static uint32_t adc_overflow;
int32_t axi_adc_read(struct axi_adc *adc, uint32_t reg, uint32_t *value)
{ (void)adc; *value = reg == ADC_OVF_REG ? adc_overflow : 0; return 0; }
int32_t axi_adc_write(struct axi_adc *adc, uint32_t reg, uint32_t value)
{ (void)adc; if (reg == ADC_OVF_REG) adc_overflow &= ~value; return 0; }

/* ---------- 합성 IQ: 블록마다 이어지도록 블록 안에서 정수 바퀴 도는 톤 + 잡음 ---------- */
static int16_t pattern[4][BLOCK_BYTES / 2] __attribute__((aligned(64))); /* [rx_mask] */

static int16_t noise(void)
{
    static uint32_t x = 2463534242U;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    return (int16_t)((x & 31U) - 16U);
}

static void tone(int16_t *iq, uint32_t n, double cycles_per_sample, double amplitude)
{
    double a = 2.0 * 3.14159265358979323846 * cycles_per_sample * n;
    iq[0] = (int16_t)(lrint(amplitude * cos(a)) + noise());
    iq[1] = (int16_t)(lrint(amplitude * sin(a)) + noise());
}

static void make_patterns(void)
{
    uint32_t n;
    for (n = 0; n < BLOCK_BYTES / 4; n++) {
        tone(&pattern[1][2 * n], n, 1.0 / 8.0, 800.0);    /* RX1: +fs/8  */
        tone(&pattern[2][2 * n], n, -1.0 / 16.0, 400.0);  /* RX2: -fs/16 */
    }
    for (n = 0; n < BLOCK_BYTES / 8; n++) {               /* I1 Q1 I2 Q2 */
        memcpy(&pattern[3][4 * n], &pattern[1][2 * n], 4);
        memcpy(&pattern[3][4 * n + 2], &pattern[2][2 * n], 4);
    }
}

/* ---------- 합성 IQ: 파일에서 읽은 파형 ----------
 * QEMU가 시작할 때 파일을 WAVE_IQ에, 표식과 블록 수를 WAVE_INFO에 올려 둔다(-device loader, run_qemu.ps1).
 * 펌웨어가 쓰는 DDR은 0x05300000 아래라 겹치지 않는다. 주소와 표식을 바꾸면 run_qemu.ps1도 함께 고친다. */
#define WAVE_INFO ((const uint32_t *)0x10000000U) /* [0] 표식, [1] BLOCK_BYTES 블록 수 */
#define WAVE_IQ ((const int16_t *)0x10100000U)    /* 한 채널의 I, Q */
#define WAVE_MARK 0x36315149U                     /* "IQ16" */
static uint32_t wave_samples; /* 0이면 파일이 없어 톤을 낸다 */
static uint32_t wave_next;    /* 다음에 낼 파형 샘플. DMA를 멈추면 0으로 */

/* *next부터 이어서 내고, 파형이 끝나면 처음으로 돌아간다. 2채널이면 두 채널에 같은 샘플을 넣는다. */
static void fill_iq(int16_t *iq, uint32_t bytes, uint32_t *next)
{
    uint32_t channels = rx_config_active_channels(), n, c;
    if (!wave_samples) {
        memcpy(iq, pattern[rx_config_rx_mask()], bytes);
        return;
    }
    for (n = bytes / (4U * channels); n; n--) {
        for (c = 0; c < channels; c++, iq += 2) memcpy(iq, &WAVE_IQ[2U * *next], 4);
        if (++*next == wave_samples) *next = 0;
    }
}

/* ---------- 3. axi_dmac: 제출 -> fs에 맞춘 시각에 채우고 완료 ---------- */
static struct axi_dmac fake_dmac = {
    .name = "qemu_rx_dma", .direction = DMA_DEV_TO_MEM, .max_length = 0xFFFFFFU
};
static struct { uint32_t addr, bytes, id; XTime end; } queue[4];
static unsigned q_head, q_count;
static uint32_t dma_dest, dma_xlen, dma_next_id, dma_done;
static XTime dma_last_end;
static int dma_started;

static void dma_service(void)
{
    XTime now;
    XTime_GetTime(&now);
    while (q_count && queue[q_head].end <= now) {
        fill_iq((int16_t *)(uintptr_t)queue[q_head].addr, queue[q_head].bytes, &wave_next);
        dma_done |= 1U << queue[q_head].id;
        q_head = (q_head + 1) & 3U;
        q_count--;
    }
}

static void dma_submit(void)
{
    unsigned slot = (q_head + q_count) & 3U;
    uint32_t bytes = dma_xlen + 1;
    uint64_t rate = (uint64_t)cur_fs * 4U * rx_config_active_channels();
    XTime now;
    if (q_count == 4 || bytes > BLOCK_BYTES) return;
    XTime_GetTime(&now);
    if (!dma_started) dma_last_end = now;
    /* 받을 곳이 없는 동안 들어온 샘플은 실제 하드웨어에서도 넘친다. */
    if (dma_started && !q_count && now > dma_last_end) { adc_overflow |= ADC_OVF_BIT; dma_last_end = now; }
    dma_started = 1;
    dma_last_end += bytes * QEMU_TIMER_HZ * QEMU_SLOW / rate;
    queue[slot].addr = dma_dest;
    queue[slot].bytes = bytes;
    queue[slot].id = dma_next_id;
    queue[slot].end = dma_last_end;
    dma_done &= ~(1U << dma_next_id);
    dma_next_id = (dma_next_id + 1) & 3U;
    q_count++;
}

int32_t axi_dmac_read(struct axi_dmac *dmac, uint32_t reg, uint32_t *value)
{
    (void)dmac;
    dma_service();
    switch (reg) {
    case AXI_DMAC_REG_TRANSFER_SUBMIT: *value = q_count == 4 ? AXI_DMAC_QUEUE_FULL : 0; break;
    case AXI_DMAC_REG_TRANSFER_ID: *value = dma_next_id; break;
    case AXI_DMAC_REG_TRANSFER_DONE: *value = dma_done; break;
    default: *value = 0; break;
    }
    return 0;
}

int32_t axi_dmac_write(struct axi_dmac *dmac, uint32_t reg, uint32_t value)
{
    (void)dmac;
    if (reg == AXI_DMAC_REG_DEST_ADDRESS) dma_dest = value;
    else if (reg == AXI_DMAC_REG_X_LENGTH) dma_xlen = value;
    else if (reg == AXI_DMAC_REG_TRANSFER_SUBMIT && value) dma_submit();
    return 0;
}

void axi_dmac_transfer_stop(struct axi_dmac *dmac)
{
    (void)dmac;
    q_head = q_count = 0;
    dma_started = 0;
    dma_next_id = dma_done = 0;
    wave_next = 0;
}

/* ---------- rx_board.h가 정한 네 함수 ---------- */
static int16_t snapshot[RX_CAPTURE_SAMPLES * 2];
static uint32_t captures;

int rx_board_init(struct ad9361_rf_phy **phy, struct axi_dmac **dma)
{
    if (WAVE_INFO[0] == WAVE_MARK) wave_samples = WAVE_INFO[1] * (BLOCK_BYTES / 4U);
    printf("QEMU_BOARD fake=AD9361,ADC,DMAC iq=synthetic rf=none slow=%d wave_samples=%" PRIu32 "\r\n",
           QEMU_SLOW, wave_samples);
    make_patterns();
    *phy = &fake_phy;
    *dma = &fake_dmac;
    return 0;
}

int rx_board_restore_io(void) { return 0; }

int rx_board_capture_snapshot(void)
{
    uint32_t first = 0;
    fill_iq(snapshot, sizeof(snapshot), &first);
    captures++;
    printf("CAPTURE snapshot=%" PRIu32 " samples=%u rx_mask=%u I0=%d Q0=%d source=qemu\r\n",
           captures, (unsigned)(RX_CAPTURE_SAMPLES / rx_config_active_channels()),
           rx_config_rx_mask(), snapshot[0], snapshot[1]);
    return 0;
}

int rx_board_provide_snapshot(const int16_t **iq, uint32_t *samples, uint32_t *sequence)
{
    int ret = rx_board_capture_snapshot();
    if (ret) return ret;
    *iq = snapshot;
    *samples = RX_CAPTURE_SAMPLES / rx_config_active_channels();
    *sequence = captures;
    return 0;
}
