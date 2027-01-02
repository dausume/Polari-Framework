"""
@module robot_mounts.custom.offset_head_rest

WHERE THE FLAT HEADS AND THEIR SCREWS WAIT (offset_head.py): a fork for each head, a tray for the screws.

  THE FORK: two tines slide from the side into two straight grooves in the rim of the head's round plate, left and right of the screwdriver's axis, so that pressing the screwdriver on and pulling it off go straight into the fork and tip nothing. Needs one level move of some 24 mm to slide out.
  THE KEY: the grooves of the M6 head and of the M4 head lie at different heights, and the tines of a place fit only one: a head can only hang in its own place. That is how the screwdriver knows WHICH head it took; an M4 bit breaks in the M6's gear.
  THE TRAY: screws stand head up in holes, each on a soft ring that holds it against turning while the bit finds its recess. The head's case stays over the neighbours' heads, only the cup goes down between them.

  fork(...)     stress in tines and in the lips of the groove, room between the keys
  wrong(...)    how much steel stands in the way of the wrong head
  tray(...)     pitch, how far off the head may come down, size for a number of screws
  sequence()    the moves, and what must be seen after each
NOT here: who fills the tray, screws lying wrong, how the soft ring wears, a cover against chips. Nothing built. mm, N, MPa; pure.
"""
import math

from robot_mounts.custom import offset_head as H

#: from_axis: where the grooves' floor lies, level from the screwdriver's axis; low: the groove's underside over the plate's; wide: the groove; tine: its thickness; outer: how wide and high the tine is outside the plate; web_at: where the fork's back begins, from the axis
FORK = dict(from_axis_mm=31.0, low_mm={'M6': 1.0, 'M4': 2.0}, wide_mm=2.0, tine_mm=1.7, floor_gap_mm=0.3, rim_gap_mm=0.6, outer_mm=(7.0, 10.0), web_at_mm=38.0, web_mm=6.0, reach_mm=8.0)
#: tray: between a cup and the neighbour's head; soft ring under the head; play of the shank in its hole
TRAY = dict(between_mm=1.0, ring_mm=2.0, hole_play_mm=0.3, bottom_mm=3.0)


def fork(on_n, off_n, size, f=None):
    f = dict(FORK, **(f or {}))
    R, a = H.STOP['plate_r'], f['from_axis_mm']
    half = math.sqrt(R * R - a * a)
    low, high = f['low_mm'][size], H.STOP['plate_mm'] - f['low_mm'][size] - f['wide_mm']
    over = R - a
    long = half + min(half, f['reach_mm'])                            # of the groove that the tine fills
    lip = lambda n, t: n / 2.0 * over * 0.5 / (long * t * t / 6.0)     # push taken at half the depth
    w, t = f['outer_mm']
    arm = f['web_at_mm']
    return dict(groove_long_mm=2.0 * half, deep_mm=over, pulled_lip_mpa=lip(off_n, low), pressed_lip_mpa=lip(on_n, high), tine_root_mpa=max(on_n, off_n) / 2.0 * arm / (w * t * t / 6.0),
                inner_tine_mpa=lip(max(on_n, off_n), f['tine_mm']), play_mm=f['wide_mm'] - f['tine_mm'], slide_mm=half + f['reach_mm'] + 2.0)


def wrong(f=None):
    """tine of one place against the groove of the other head: overlap of steel in height, the play already taken off"""
    f = dict(FORK, **(f or {}))
    a, b = sorted(f['low_mm'].values())
    return (b - a) - (f['wide_mm'] - f['tine_mm'])


def tray(size, long_mm, count, across, t=None):
    t, s, c = dict(TRAY, **(t or {})), H.SCREWS[size], H.cup(size, long_mm)
    pitch = c['flare_r'] + 0.3 + s['dk'][1] / 2.0 + t['hole_play_mm'] + t['between_mm']
    rows = math.ceil(count / across)
    return dict(pitch_mm=pitch, under_case_mm=c['stands_mm'], catches_mm=c['flare_r'] - s['dk'][1] / 2.0, hole_d=s['d'] + 2.0 * t['hole_play_mm'], off_mm=c['flare_r'] - s['dk'][1] / 2.0 - t['hole_play_mm'],
                size_mm=(pitch * across, pitch * rows, long_mm + t['bottom_mm'] + t['ring_mm']), press_n=c['press_n'])


def sequence():
    return (('down onto the head in its place', 'head'), ('level, out of the fork', 'head'), ('down onto a screw, turning slowly', 'head'), ('carry it in, drive, pull back', 'head'), ('level, into the same fork', 'head'), ('up', 'free'))
