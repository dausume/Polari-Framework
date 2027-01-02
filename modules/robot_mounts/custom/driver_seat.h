/* driver_seat.h - our screwdriver's control as firmware: open_driver_seat.Brain in whole numbers, plus the rotor disc.
 *
 * No hardware in here: the board calls ds_edge() from the interrupt of the three disc sensors, ds_tick() every
 * millisecond, puts ds_phases() on the three phase switches and the command on their PWM. The numbers of one tool,
 * gear and screw come as ds_cfg (open_driver_firmware.config works them out); nothing is worked out here.
 *
 * Units: angle 1/4096 of a 15 degree step, from the edge below; rate 1/2^20 step a tick; torque as the change of rate
 * it makes in one tick; command 1/4096 of the torque at full current, -4096 (braking) to 4096. 32 bit throughout.
 * Right shifts of negative numbers are taken to keep the sign, as gcc and clang do. */
#ifndef DRIVER_SEAT_H
#define DRIVER_SEAT_H
#include <stdint.h>

enum { DS_RUN = 0, DS_TIGHT, DS_NEVER_TIGHT, DS_NOTHING_HOLDS, DS_TOO_LONG, DS_DISC };

typedef struct {
    int32_t mean, brake;                 /* full command, full braking: change of rate a tick */
    int32_t fast, slow, turning;         /* rates; turning: below it there is nothing to brake */
    int32_t limit, ramp, stop;           /* commands; ramp a tick */
    int32_t k_angle, k_rate, k_load;     /* observer, for one tick since the last correction, in 1/65536 */
    int32_t kp, ki;                      /* 1/4096 of command for 16 of rate; 1/2^24 of command for 256 of rate */
    int32_t seen, again, free;     /* loads */
    int32_t again_steps, tight_steps;    /* steps of the disc */
    int32_t free_ticks, still_ticks, watch_ticks, clear_ticks;
} ds_cfg;

typedef struct {
    volatile int32_t count;              /* steps of the disc, by ds_edge */
    volatile uint8_t piece, disc_bad;
    int32_t last, angle, rate, load, command, whole, calm, since, stand;
    int32_t age, free_n, still_n, watch_n, clear_n;
    uint8_t loaded, seen, ended;
} ds_state;

/* the disc: reading (bit 0, 1, 2 = sensor 0, 30, 60 degrees) -> piece 0..5; 255: no such reading on a whole disc */
static uint8_t ds_piece(uint8_t bits)
{
    static const uint8_t t[8] = {255, 1, 3, 2, 5, 0, 4, 255};
    return t[bits & 7u];
}

/* phases with current (bit 0, 1, 2), turning forward (way 1) or back (way 0); rotor 1 stands 15 degrees after rotor 0. Made by
 * open_driver_control.both_table, not by hand; the selftest compares them */
static uint8_t ds_phases(uint8_t piece, uint8_t rotor, uint8_t way)
{
    static const uint8_t t[2][2][6] = {{{5, 1, 3, 2, 6, 4}, {4, 5, 1, 3, 2, 6}}, {{2, 6, 4, 5, 1, 3}, {3, 2, 6, 4, 5, 1}}};
    return piece > 5 ? 0 : t[way & 1u][rotor & 1u][piece];
}

static void ds_start(ds_state *s, uint8_t bits)
{
    ds_state z = {0};
    *s = z;
    s->piece = ds_piece(bits);
    s->disc_bad = s->piece > 5;
    s->angle = 2048;
}

/* at every change of a sensor. A reading that is none, or a piece left out, ends the run: the rotor's place is not known */
static void ds_edge(ds_state *s, uint8_t bits)
{
    uint8_t p = ds_piece(bits), d;
    if (p > 5 || s->piece > 5) { s->disc_bad = 1; return; }
    d = (uint8_t)((p + 6 - s->piece) % 6);
    if (d == 1) s->count++;
    else if (d == 5) s->count--;
    else if (d != 0) s->disc_bad = 1;
    s->piece = p;
}

static int32_t ds_clip(int32_t v, int32_t lo, int32_t hi) { return v < lo ? lo : v > hi ? hi : v; }

static void ds_observe(ds_state *s, const ds_cfg *c, int32_t count)
{
    int32_t off = 0, n, moved = count - s->last;
    s->rate += (s->command >= 0 ? (s->command * c->mean) / 4096 : s->rate > 0 ? (s->command * c->brake) / 4096 : 0) - s->load;
    s->angle += s->rate >> 8;
    if (s->age < 10) s->age++;
    s->angle -= ds_clip(moved, -64, 64) * 4096;
    if (moved && s->rate < 1048576 && s->rate > -1048576)
        off = (moved > 0 ? 0 : 4096) + (s->rate >> 9) - s->angle;       /* the edge came half a tick ago, on the average */
    else if (s->angle < 0) off = -s->angle;
    else if (s->angle > 4096) off = 4096 - s->angle;
    if (off) {
        off = ds_clip(off, -16384, 16384);
        n = s->age;
        s->angle += (int32_t)(((off * ((n * c->k_angle) >> 4)) >> 12));
        s->rate += (off * ((n * c->k_rate) >> 4)) >> 4;
        s->load -= (off * ((n * c->k_load) >> 4)) >> 4;
        s->age = 0;
    }
    s->last = count;
    s->load = ds_clip(s->load, -c->mean, 2 * c->mean);
}

/* one millisecond -> the command; s->ended tells when and how it is over (then the command is 0) */
static int32_t ds_tick(ds_state *s, const ds_cfg *c)
{
    int32_t count = s->count, turned, off, free, next;
    if (s->ended) return 0;
    if (s->disc_bad) { s->ended = DS_DISC; goto over; }
    ds_observe(s, c, count);
    turned = s->loaded ? count - s->since : 0;
    if (!s->loaded && s->load > c->seen) {
        s->loaded = s->seen = 1;
        s->since = count;
        if (s->whole > 0) s->whole = 0;
    } else if (s->loaded && s->load < c->again && s->rate > c->slow / 5 * 4 && turned > c->again_steps) {
        s->loaded = 0;
    } else if (turned > c->tight_steps) { s->ended = DS_NEVER_TIGHT; goto over; }
    s->calm += (s->load * 256 - s->calm) / 50;
    s->free_n = s->seen && s->calm < c->free * 256 && s->rate > c->slow / 5 * 3 ? s->free_n + 1 : 0;
    if (s->free_n > c->free_ticks) { s->ended = DS_NOTHING_HOLDS; goto over; }
    if (s->loaded) s->clear_n = 0; else if (s->clear_n <= c->clear_ticks) s->clear_n++;
    s->watch_n = !s->seen || s->clear_n > c->clear_ticks ? 0 : s->watch_n + 1;
    if (s->watch_n > c->watch_ticks) { s->ended = DS_TOO_LONG; goto over; }
    off = (s->loaded ? c->slow : c->fast) - s->rate;
    free = (((off >> 4) * c->kp) >> 12) + s->whole / 4096;
    next = s->command + c->ramp;
    if (free < next) next = free;
    next = ds_clip(next, -4096, c->limit);
    if (s->rate < c->turning && next < 0) next = 0;
    if (free > -4096 && free < c->limit) s->whole = ds_clip(s->whole + (((off >> 8) * c->ki)), -3355443, 16777216);
    s->command = next;
    if (next < c->stop || count - s->stand > 1 || s->stand - count > 1) { s->still_n = 0; s->stand = count; }
    if (++s->still_n > c->still_ticks) { s->ended = DS_TIGHT; goto over; }
    return next;
over:
    s->command = 0;
    return 0;
}
#endif
