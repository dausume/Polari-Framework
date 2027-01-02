"""
@module robot_mounts.custom.open_driver_firmware

OUR SCREWDRIVER'S CONTROL AS FIRMWARE: the numbers for driver_seat.h (the same law as open_driver_seat.Brain, in whole numbers), and the C run against the same model of the tool.

  config(...)     ds_cfg for one tool, gear and screw, in the header's units
  render(cfg)     that as C text
  build(folder)   compiles the header for this computer, for tests
  CBrain          the compiled C in Brain's place: run_screw(..., brain=...) drives the model with it
NOT here: the board: which pins, PWM, current, temperature, the command from outside. Never run on a chip.
"""
import ctypes
import math
import os
import subprocess

from robot_mounts.custom import open_driver_control as C
from robot_mounts.custom import open_driver_seat as S

HEADER = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'driver_seat.h')
FIELDS = ('mean', 'brake', 'fast', 'slow', 'turning', 'limit', 'ramp', 'stop', 'k_angle', 'k_rate', 'k_load', 'kp', 'ki', 'seen', 'again', 'free', 'again_steps', 'tight_steps', 'free_ticks', 'still_ticks', 'watch_ticks', 'clear_ticks')
ENDED = {0: None, 1: 'tight', 2: 'FAULT: never tight', 3: 'FAULT: nothing holds', 4: 'FAULT: too long', 5: 'FAULT: the disc'}
STEP = math.radians(15.0)


def config(ratio, fast_rpm, slow_rpm, limit, mean_nm, brake_nm, inertia, law=None, dt=1e-3):
    law = dict(S.LAW, **(law or {}))
    rate = lambda rad_s: rad_s * dt / STEP * 2 ** 20
    acc = lambda nm: rate(nm / inertia * dt)
    p, top, slow = law['pole'] * dt, acc(mean_nm * limit), slow_rpm * math.pi / 30.0
    c = dict(mean=acc(mean_nm), brake=acc(brake_nm), fast=rate(fast_rpm * math.pi / 30.0), slow=rate(slow), turning=rate(law['still_rad_s']), limit=4096 * limit, ramp=4096 * law['ramp'] * dt, stop=4096 * limit * law['stop_share'],
             k_angle=3 * p * 65536, k_rate=3 * p * p * 65536, k_load=p ** 3 * 65536, kp=law['kp'] * 4096 * 16 / rate(1.0) * 4096, ki=law['ki'] * dt * 2 ** 24 * 256 / rate(1.0),
             seen=law['seen_share'] * top, again=law['again_share'] * top, free=law['free_share'] * top, again_steps=ratio * 5.0 / 15.0, tight_steps=ratio * law['tight_deg'] / 15.0,
             free_ticks=law['free_s'] / dt, still_ticks=law['still_s'] / dt, watch_ticks=2.0 * law['tight_deg'] * ratio / 6.0 / slow_rpm / dt, clear_ticks=330)
    return {k: int(round(c[k])) for k in FIELDS}


def render(cfg, name='ds_this'):
    return 'static const ds_cfg %s = {%s};\n' % (name, ', '.join('.%s = %d' % (k, cfg[k]) for k in FIELDS))


_SHIM = '''#include <stdlib.h>
#include "driver_seat.h"
ds_state *t_new(int bits) { ds_state *s = malloc(sizeof *s); ds_start(s, (uint8_t)bits); return s; }
void t_edge(ds_state *s, int bits) { ds_edge(s, (uint8_t)bits); }
int t_tick(ds_state *s, const ds_cfg *c) { return ds_tick(s, c); }
int t_ended(const ds_state *s) { return s->ended; }
int t_count(const ds_state *s) { return s->count; }
int t_piece(int bits) { return ds_piece((uint8_t)bits); }
int t_phases(int p, int r, int w) { return ds_phases((uint8_t)p, (uint8_t)r, (uint8_t)w); }
int t_size(void) { return (int)sizeof(ds_state); }
'''


def build(folder, sanitize=False):
    src, out = os.path.join(folder, 'shim.c'), os.path.join(folder, 'seat.so')
    with open(src, 'w') as f:
        f.write(_SHIM)
    subprocess.run(['gcc', '-std=c99', '-O2', '-Wall', '-Wextra', '-Werror', '-shared', '-fPIC', '-I', os.path.dirname(HEADER)] + (['-fsanitize=signed-integer-overflow,bounds', '-fsanitize-undefined-trap-on-error'] if sanitize else []) + [src, '-o', out], check=True, capture_output=True, text=True, timeout=60)
    lib = ctypes.CDLL(out)
    lib.t_new.restype = ctypes.c_void_p
    for n in ('t_edge', 't_tick', 't_ended', 't_count'):
        getattr(lib, n).argtypes = [ctypes.c_void_p] + ([ctypes.c_int] if n == 't_edge' else [ctypes.c_void_p] if n == 't_tick' else [])
    return lib


def bits_at(count):
    b = C.read(15.0 * (count % 6) + 7.5, 0.0)
    return b[0] | b[1] << 1 | b[2] << 2


def brain(lib, seen=None):
    """-> what run_screw takes as brain. seen: a list that gets every command"""
    class CBrain:
        def __init__(self, ratio, fast_rpm, slow_rpm, limit, mean_nm, brake_nm, inertia, law, dt=1e-3, slow_from_step=None):
            if slow_from_step is not None:
                raise ValueError('the firmware takes no screw length')
            c = config(ratio, fast_rpm, slow_rpm, limit, mean_nm, brake_nm, inertia, law, dt)
            self.cfg = (ctypes.c_int32 * len(FIELDS))(*[c[k] for k in FIELDS])
            self.s, self.at = lib.t_new(bits_at(0)), 0

        def step(self, count):
            while self.at != count:                                   # every edge as the interrupt would see it
                self.at += 1 if count > self.at else -1
                lib.t_edge(self.s, bits_at(self.at))
            cmd = lib.t_tick(self.s, ctypes.byref(self.cfg)) / 4096.0
            if seen is not None:
                seen.append(cmd)
            return cmd, ENDED[lib.t_ended(self.s)]
    return CBrain
