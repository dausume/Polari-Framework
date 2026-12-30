/*
 * The loop's sensor as an ABSOLUTE ANGLE ENCODER read over a serial line (cs-18, controlspace): chip select, clock and one
 * data line, the frame clocked in bit by bit on ordinary pins. PLAIN C99, integers only; it names no register: the three
 * pins are asked of the generated HAL header by role (HAL_ENC_CS_*, HAL_ENC_CLK_*, HAL_ENC_DATA_*), so this text is the
 * same on every chip the HAL answers GPIO for. Everything that depends on the encoder or the board is a number in the
 * generated configuration (CTL_ENC_*), each from the encoder's datasheet or stated by the build
 * (controlspace.custom.control_encoder, which is also this text's model, held to it bit for bit).
 *
 * A frame, first bit first: the angle (CTL_ENC_ANGLE_BITS, most significant first), status bits (CTL_ENC_STATUS_BITS, may
 * be 0), a check (CTL_ENC_CRC_BITS, may be 0). The clock rests at its idle level; each bit is one pulse away from idle
 * and back, and the data line is read after the edge back (for a clock resting low: the data changes on the rising edge
 * and is read after the falling one; for a clock resting high the other way round). Every pin write is repeated
 * CTL_ENC_REPEAT times: the same level written again, which is the wait the encoder's shortest times ask of this chip.
 *
 * A frame is NOT USED when its check fails, when a status bit the build calls bad is set, or when it is all zeros or all
 * ones and the last used angle was not within CTL_ENC_DEAD_WINDOW counts of the wrap point (a data line stuck low or high
 * reads as exactly those frames, and on some encoders the all-zero frame passes its check). A frame not used leaves the
 * measurement as it was and is counted; CTL_ENC_BAD_MAX of them in a row set `fault`, which the loop turns itself off on.
 *
 * The measurement, in the loop's counts (CTL_ENC_MEASURE_SPEED):
 *   speed  the angle's change since the last control period, the short way round, times CTL_ENC_NUM over
 *          (CTL_ENC_DEN x the period's ticks). More than half a turn in one period cannot be told from the other way.
 *   angle  the changes added up since restart, starting from the angle read then against CTL_ENC_ZERO, times
 *          CTL_ENC_NUM over CTL_ENC_DEN.
 */
#ifndef CTL_SENSE_ENC_H
#define CTL_SENSE_ENC_H

#define CTL_ENC_FRAME_BITS (CTL_ENC_ANGLE_BITS + CTL_ENC_STATUS_BITS + CTL_ENC_CRC_BITS)
#define CTL_ENC_CPR (1L << CTL_ENC_ANGLE_BITS)

typedef struct {
    uint32_t frame;         /* the last frame as it came */
    uint16_t raw;           /* the last used angle, counts */
    int32_t pos;            /* angle mode: counts since restart, from the zero */
    uint8_t have;           /* an angle has been used since restart */
    uint8_t bad;            /* frames not used in a row (stops at 255) */
    uint8_t fault;          /* CTL_ENC_BAD_MAX in a row: latched until restart */
    uint8_t dead;           /* frames in a row that read as a dead data line and were believed (next to the wrap point) */
} ctl_enc_t;

static ctl_enc_t ctl_enc;

static void ctl_enc_init(void)
{
    uint8_t r;
    HAL_ENC_CS_OUTPUT();
    HAL_ENC_CS_SET_HIGH();
    HAL_ENC_CLK_OUTPUT();
    for (r = 0; r < CTL_ENC_REPEAT; r++) { CTL_ENC_CLK_BACK(); }
    HAL_ENC_DATA_INPUT();
    ctl_enc.frame = 0; ctl_enc.raw = 0; ctl_enc.pos = 0; ctl_enc.have = 0; ctl_enc.bad = 0; ctl_enc.fault = 0; ctl_enc.dead = 0;
}

/* one frame off the line */
static uint32_t ctl_enc_read(void)
{
    uint32_t w = 0;
    uint8_t i, r;
    for (r = 0; r < CTL_ENC_REPEAT; r++) { HAL_ENC_CS_SET_LOW(); }
    for (i = 0; i < CTL_ENC_FRAME_BITS; i++) {
        for (r = 0; r < CTL_ENC_REPEAT; r++) { CTL_ENC_CLK_AWAY(); }
        for (r = 0; r < CTL_ENC_REPEAT; r++) { CTL_ENC_CLK_BACK(); }
        w = (w << 1) | (HAL_ENC_DATA_READ() ? 1UL : 0UL);
    }
    for (r = 0; r < CTL_ENC_REPEAT; r++) { CTL_ENC_CLK_BACK(); }
    HAL_ENC_CS_SET_HIGH();
    return w;
}

/* the check over the angle and status bits. CTL_ENC_CHECK: 0 none; 1 the bits most significant first through a register
 * of CTL_ENC_CRC_BITS with CTL_ENC_CRC_POLY from CTL_ENC_CRC_INIT; 2 the value right-aligned in two bytes, high byte
 * first, each byte least significant bit first through the reflected register (CRC-4/ITU as the KTH7812 states it) */
#if CTL_ENC_CHECK != 0
static uint8_t ctl_enc_check(uint32_t data)
{
#if CTL_ENC_CHECK == 1
    uint8_t crc = CTL_ENC_CRC_INIT, top;
    int8_t b;
    for (b = (int8_t)(CTL_ENC_ANGLE_BITS + CTL_ENC_STATUS_BITS - 1); b >= 0; b--) {
        top = (uint8_t)((crc >> (CTL_ENC_CRC_BITS - 1)) & 1u);
        crc = (uint8_t)((crc << 1) & ((1u << CTL_ENC_CRC_BITS) - 1u));
        if (top ^ (uint8_t)((data >> b) & 1UL)) crc ^= CTL_ENC_CRC_POLY;
    }
    return crc;
#elif CTL_ENC_CHECK == 2
    uint8_t crc = 0, k, j;
    for (k = 0; k < 2; k++) {
        crc ^= (uint8_t)((data >> (k ? 0 : 8)) & 0xFFu);
        for (j = 0; j < 8; j++) crc = (crc & 1u) ? (uint8_t)((crc >> 1) ^ CTL_ENC_CRC_POLY) : (uint8_t)(crc >> 1);
    }
    return (uint8_t)(crc & ((1u << CTL_ENC_CRC_BITS) - 1u));
#endif
}
#endif

/* a frame -> 1 and its angle when it may be used */
static uint8_t ctl_enc_decode(uint32_t w, uint16_t *raw)
{
    uint32_t data = w >> CTL_ENC_CRC_BITS;
    uint32_t ones = (CTL_ENC_FRAME_BITS >= 32) ? 0xFFFFFFFFUL : ((1UL << CTL_ENC_FRAME_BITS) - 1UL);
    uint16_t a = (uint16_t)(data >> CTL_ENC_STATUS_BITS);
#if CTL_ENC_CHECK != 0
    if (ctl_enc_check(data) != (uint8_t)(w & ((1UL << CTL_ENC_CRC_BITS) - 1UL))) return 0;
#endif
#if CTL_ENC_STATUS_BITS != 0
    if ((data & ((1UL << CTL_ENC_STATUS_BITS) - 1UL)) & (uint32_t)CTL_ENC_STATUS_BAD_MASK) return 0;
#endif
    if (w == 0UL || w == ones) {            /* what a dead data line reads: believed only next to the wrap point */
        if (!ctl_enc.have) return 0;
        if (!((int32_t)ctl_enc.raw < (int32_t)CTL_ENC_DEAD_WINDOW || (int32_t)ctl_enc.raw >= (int32_t)(CTL_ENC_CPR - CTL_ENC_DEAD_WINDOW))) return 0;
    }
    *raw = a;
    return 1;
}

static int64_t ctl_enc_div(int64_t num, int64_t den)
{
    return (num >= 0) ? (num + den / 2) / den : -((-num + den / 2) / den);
}

/* One reading. in_period: a control period has just ended (1), or the loop is only taking note of where it stands (0:
 * the angle is latched, a speed is left as it was). ticks: the period's ticks. -> the measurement, counts */
static int32_t ctl_enc_sense(int32_t measurement, uint8_t in_period, uint16_t ticks)
{
    uint16_t a = 0;
    int32_t d;
    int64_t m;
    ctl_enc.frame = ctl_enc_read();
    if (!ctl_enc_decode(ctl_enc.frame, &a)) {
        if (ctl_enc.bad < 255u) ctl_enc.bad++;
        if (ctl_enc.bad >= CTL_ENC_BAD_MAX) ctl_enc.fault = 1;
        return measurement;
    }
    ctl_enc.bad = 0;
    {   /* A frame of all zeros or all ones next to the wrap point may be the angle or a dead line: one cannot be told from
         * the other, and believing it keeps the angle next to the wrap point, so the next is believed too. CTL_ENC_BAD_MAX
         * of them in a row are taken for the dead line. */
        uint32_t ones = (CTL_ENC_FRAME_BITS >= 32) ? 0xFFFFFFFFUL : ((1UL << CTL_ENC_FRAME_BITS) - 1UL);
        if (ctl_enc.frame == 0UL || ctl_enc.frame == ones) {
            if (ctl_enc.dead < 255u) ctl_enc.dead++;
            if (ctl_enc.dead >= CTL_ENC_BAD_MAX) ctl_enc.fault = 1;
        } else {
            ctl_enc.dead = 0;
        }
    }
    if (!ctl_enc.have) {
        ctl_enc.have = 1;
        d = (int32_t)a - (int32_t)CTL_ENC_ZERO;
        if (d >= CTL_ENC_CPR / 2) d -= CTL_ENC_CPR;
        if (d < -(CTL_ENC_CPR / 2)) d += CTL_ENC_CPR;
        ctl_enc.pos = d;
        ctl_enc.raw = a;
        d = 0;
    } else {
        d = (int32_t)a - (int32_t)ctl_enc.raw;
        if (d >= CTL_ENC_CPR / 2) d -= CTL_ENC_CPR;
        if (d < -(CTL_ENC_CPR / 2)) d += CTL_ENC_CPR;
        ctl_enc.pos += d;
        ctl_enc.raw = a;
    }
#if CTL_ENC_MEASURE_SPEED
    if (!in_period || ticks == 0u) return measurement;
    m = ctl_enc_div((int64_t)d * (int64_t)CTL_ENC_NUM, (int64_t)CTL_ENC_DEN * (int64_t)ticks);
#else
    (void)in_period; (void)ticks;
    m = ctl_enc_div((int64_t)ctl_enc.pos * (int64_t)CTL_ENC_NUM, (int64_t)CTL_ENC_DEN);
#endif
    if (m > 2147483647LL) m = 2147483647LL;
    if (m < -2147483647LL) m = -2147483647LL;
    return (int32_t)m;
}

#endif
