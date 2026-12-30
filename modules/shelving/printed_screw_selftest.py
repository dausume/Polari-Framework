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
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
