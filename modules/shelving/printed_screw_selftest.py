"""Selftest of shelving.custom.printed_screw (the printed M6 screw and nut).  From modules/: python -m shelving.printed_screw_selftest"""
import math
import sys

import numpy as np

from shelving.custom import printed_screw as S
from shelving.custom import printed_unit as P

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


f, L = S.M6, P.FIRST_SCREW['length']
sr, nr = S.screw(f, L, 120, 0.05), S.nut(f, 120, 0.05)
st, nt = S.mesh(sr, False), S.mesh(nr, True)
# volumes by hand: head less recess less chamfer ring, and the shank between its two cylinders; the nut between its bounds
R, h, c = f['head_d'] / 2, f['head_h'], f['head_chamfer']
head = math.pi * R * R * (h - c) + math.pi * c / 3 * (R * R + R * (R - c) + (R - c) ** 2) - math.sqrt(3) / 2 * f['recess_af'] ** 2 * f['recess_h']
lo, hi = (math.pi / 4 * (f['screw_major'] - k * f['depth']) ** 2 * L for k in (2, 0))
hexagon = math.sqrt(3) / 2 * f['nut_af'] ** 2
nlo, nhi = (hexagon - math.pi / 4 * f['nut_mouth_d'] ** 2 - 4) * f['nut_h'], (hexagon - math.pi / 4 * (f['nut_major'] - 2 * f['depth']) ** 2) * f['nut_h']
vs, vn = S.volume(st), S.volume(nt)
check('BOTH SURFACES ARE CLOSED and face outward: screw %.0f mm3 (head by hand %.0f, shank between %.0f and %.0f), nut %.0f mm3 (between %.0f and %.0f)'
      % (vs, head, lo, hi, vn, nlo, nhi), S.open_edges(st) == 0 and S.open_edges(nt) == 0 and head + lo - 8 < vs < head + hi and nlo < vn < nhi, (S.open_edges(st), S.open_edges(nt), vs, vn))
torn = S.open_edges(st[1:])
check('the check has teeth: with one triangle taken out it finds %d open edges' % torn, torn == 3, torn)


def gap(turn, lift):
    """least room between the threads, measured along the radius, the nut turned and lifted on the screw at mid-shank"""
    a = S._angles(720)
    return min(float(np.min(f['nut_major'] / 2 - S._thread(f, a - turn, z - lift) - (f['screw_major'] / 2 - S._thread(f, a, z)))) for z in np.arange(6, 9, 0.02))


along = [gap(t, f['pitch'] * t / (2 * math.pi)) for t in (0, 1.0, 2.5, 6.0)]
check('THE NUT TURNS ON: at every turn that goes with its lead the threads stand %.3f mm apart along the radius (0.15 designed); turned WITHOUT going along, half a turn '
      'makes them cross by %.2f mm, and turned the wrong way (left hand) they cross too' % (min(along), -gap(math.pi, 0.0)),
      all(abs(g - 0.15) < 1e-9 for g in along) and gap(math.pi, 0.0) < -0.1 and gap(1.5, -f['pitch'] * 1.5 / (2 * math.pi)) < 0, along)
w, u = P.FIRST_SCREW, P.unit(**P.FIRST)
top = u['head_h'] + L                                        # the screw's end above the table, its head sunk flush in the sole
nut_top = u['sole_t'] + w['ledge'] + w['slot_h']
check('IT FITS THE UNIT: the head is the one planned; the end stands %.1f mm past the nut\'s slot and %.1f mm short of the hole\'s end; the nut has %.2f mm across the '
      'flats and %.2f mm in height' % (top - nut_top, u['sole_t'] + w['reach'] - top, w['slot_af'] - f['nut_af'], w['slot_h'] - f['nut_h']),
      (f['head_d'], f['head_h']) == (u['head_d'], u['head_h']) and top - nut_top > 0.5 and u['sole_t'] + w['reach'] > top + 0.5 and w['slot_af'] > f['nut_af']
      and w['slot_h'] > f['nut_h'] and w['hole_d'] > f['screw_major'], (top, nut_top))
shapes = {}
for name, g in S.SIZES.items():
    a_, b_ = S.mesh(S.screw(g, 3 * g['d'], 120, 0.1), False), S.mesh(S.nut(g, 120, 0.1), True)
    shapes[name] = (S.open_edges(a_), S.open_edges(b_), S.volume(a_), S.volume(b_), a_[..., 2].min(), a_[..., 2].max())
check('EVERY SIZE HELD (%s) gives a closed screw and nut; the M6 is econ\'s to the hundredth (major 5.85 and 6.15, minor 4.767 and 5.067, mouth 6.55, corners 11.55)' % ', '.join(S.SIZES),
      all(v[0] == v[1] == 0 and v[2] > 0 and v[3] > 0 and abs(v[4] + S.SIZES[k]['head_h']) < 1e-9 and abs(v[5] - 3 * S.SIZES[k]['d']) < 1e-9 for k, v in shapes.items())
      and [round(x, 3) for x in (f['screw_major'], f['nut_major'], f['screw_major'] - 2 * f['depth'], f['nut_major'] - 2 * f['depth'], f['nut_mouth_d'], f['nut_corner_d'])]
      == [5.85, 6.15, 4.767, 5.067, 6.55, 11.55], shapes)
N = S.STEADY_N
for name in S.SIZES:
    g = S.flatted(name)
    t_ = S.mesh(S.screw(g, 3 * g['d'], 120, 0.1), False)
    e = np.array([math.cos(math.pi / 6), math.sin(math.pi / 6), 0])
    far, base = (t_ @ e), (t_ @ e) > g['flat_at'] - 1e-9
    rest = t_[base.all(axis=1)]
    whole = S.volume(S.mesh(S.screw(dict(g, flat_at=99.0), 3 * g['d'], 120, 0.1), False))
    shapes[name] = (S.open_edges(t_), far.max() - g['flat_at'], rest[..., 2].min() + g['head_h'], 3 * g['d'] - rest[..., 2].max(), S.volume(t_) / whole)
check('ONE FLAT ALONG THE SCREW: in every size it stays closed, nothing stands beyond the plane, and it touches the bed from the head\'s end to within %.1f mm of the '
      'tip, so nothing hangs. The M6 keeps %.0f %% of its plastic' % (max(v[3] for v in shapes.values()), 100 * shapes['M6'][4]),
      set(S.TORQUE_NM) == set(S.FLAT) == set(S.SIZES) and all(S.TIGHTEN_NM[k] < S.TORQUE_NM[k] for k in S.TIGHTEN_NM) and all(v[0] == 0 and v[1] < 1e-9 and abs(v[2]) < 1.7 and 0 <= v[3] < 2 and 0.8 < v[4] < 1 for v in shapes.values()), shapes)
tilted = S.choose(dict(pull_n=4.1, print='tilted 45', nut_room_mm=14, wall_mm=3.5, head_room_mm=15, sink_mm=7), N, 0.75)
small = S.choose(dict(pull_n=4.1, print='lying', nut_room_mm=14, wall_mm=3.5, head_room_mm=15, sink_mm=7), N, 0.75)
large = dict(pull_n=5.0, print='standing', nut_room_mm=30, wall_mm=4, head_room_mm=30, sink_mm=20)
big, more = S.choose(large, N, 0.75), S.choose(dict(large, pull_n=25.0, print='lying'), N, 0.75)
words = {k: {n: v['verdict'] for n, v in d.items()} for k, d in (('small shelf', small), ('small shelf, tilted 45', tilted), ('thick plates, 5 N standing', big), ('thick plates, 25 N lying', more))}
try:
    S.size(10, 1.5, 0.3, 11, 12, 20, 11)
    thin = False
except ValueError:
    thin = True
check('WHICH SIZE FOR WHICH JOINT: %s. Tilted 45 degrees no size serves the small shelf. A nut without a wall is refused' % words,
      {k: [n for n, v in d.items() if v == 'serves'] for k, d in words.items()} == {'small shelf': ['M6'], 'small shelf, tilted 45': [], 'thick plates, 5 N standing': ['M8', 'M10', 'M12'],
                                                                                    'thick plates, 25 N lying': ['M8', 'M10', 'M12']} and thin
      and S.choose(dict(large, pull_n=1.0, print='on its head'), N, 0.75)['M8']['verdict'] == 'not known', words)
r = {k: S.as_printed('M6', 'lying', k) for k in (True, False, 2.7)}
wide = S.as_printed('M6', 'lying', True, gap=0.4)


def refused(*a, **k):
    try:
        S.as_printed(*a, **k)
    except ValueError:
        return True
    return False


check('THE FLAT IS A CHOICE: on (%.2f mm from the axis), off, or at a plane of one\'s own (2.70); the settled planes are 0.6 of the thread\'s depth in; refused on a standing or tilted screw, in the '
      'core and past the crests. The gap is one too: 0.4 changes the nut alone' % r[True]['flat_at'], r[True]['flat_at'] == 2.6 and 'flat_at' not in r[False] and r[2.7]['flat_at'] == 2.7
      and all(abs(S.FLAT[k][0] - (g['screw_major'] / 2 - 0.6 * g['depth'])) < 0.006 for k, g in S.SIZES.items()) and all(S.open_edges(S.mesh(S.screw(v, 18, 120, 0.1), False)) == 0 for v in r.values())
      and refused('M6', 'standing', True) and refused('M6', 'tilted 30', 2.6) and refused('M6', 'lying', 2.3) and refused('M6', 'lying', 3.0) and refused('M6', 'lying', True, gap=0)
      and abs(wide['nut_major'] - wide['screw_major'] - 0.4) < 1e-9 and wide['screw_major'] == S.M6['screw_major'] and S.open_edges(S.mesh(S.nut(wide, 120, 0.1), True)) == 0, r)
sq = S.nut(f, 120, 0.05, square=True)
q4 = S.mesh(sq, True)
wide = q4.reshape(-1, 3)
check('THE SQUARE NUT for the unit\'s slots: closed, %.2f mm across both ways, the same thread and height; in its slot it ends 0.15 mm inside the panel\'s face' % (wide[:, 0].max() - wide[:, 0].min()),
      S.open_edges(q4) == 0 and abs(wide[:, 0].max() - 5.0) < 1e-6 and abs(wide[:, 1].max() - 5.0) < 1e-6 and abs(wide[:, 2].max() - f['nut_h']) < 1e-9 and S.volume(q4) > S.volume(nt)
      and abs(w['slot_af'] / 2.0 - 5.0 - 0.15) < 1e-9)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
