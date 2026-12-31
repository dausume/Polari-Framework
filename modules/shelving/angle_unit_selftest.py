"""Selftest of shelving.custom.angle_unit.  From modules/: PYTHONPATH=.:.. python3 -m shelving.angle_unit_selftest"""
import itertools
import sys

from shelving.custom import angle_unit as A
from shelving.custom import plywood_unit as W
from shelving.custom import printed_unit as P

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def meets(a, b, k, lo, hi):
    """does any box of a run into one of b on its way from lo to hi along axis k? exact"""
    o = [i for i in range(3) if i != k]
    return any(all(min(x[i][1], y[i][1]) - max(x[i][0], y[i][0]) > 0.01 for i in o) and y[k][0] - x[k][1] + 0.01 < hi and y[k][1] - x[k][0] - 0.01 > lo for x in a for y in b)


def faults(d):
    ps = d['parts']
    out = ['%s in %s' % (a['name'], b['name']) for a, b in itertools.combinations(ps, 2) if W.clashes(a['boxes'], b['boxes']) > 0]
    l, play = d['box_l'], d['given']['play']
    for p in [p for p in ps if p['kind'] == 'drawer']:
        who, one = p['name'], p['boxes']
        rest = [q for o in ps if o is not p for q in o['boxes']]
        open_ = [q for o in ps if o is not p and not (o['kind'] == 'bolt' and o['name'].endswith('front')) for q in o['boxes']]
        moved = [(x, (y[0] - l, y[1] - l), z) for x, y, z in one]
        out += ['%s sticks on its way out' % who] if meets(one, rest, 1, -l, 0.0) else []
        out += ['%s is not stopped when right out' % who] if not meets(one, rest, 1, -l - 0.1, -l) else []
        out += ['the tail of %s is not held down when right out' % who] if not meets(moved, rest, 2, 0.0, play + 0.1) else []
        out += ['%s does not rest on its rails' % who] if not meets(one, rest, 2, -0.1, 0.0) else []
        out += ['%s does not come out with the front bolts gone' % who] if meets(one, open_, 1, -d['whole'] - 40, 0.0) else []
        out += ['%s runs into the bolts behind' % who] if not meets(one, rest, 1, 0.0, 5.0) else []
    return out


for m, q in A.MATERIALS.items():
    d = A.design(dict(A.FIRST, t=q['t'], foot=A.FEET[m]))
    f = faults(d)
    check('%s: EVERY PART FITS; each drawer slides, the front bolt stops it when right out and holds its tail down, and with the front bolts gone it comes out' % m, not f, f)
    s, w, best = A.stands(d, m), A.demands(d, m), A.solve_foot(dict(A.FIRST, t=q['t']), P.STANDS, m, 100)
    print('  %s: %.1f x %.1f + foot %g x %.1f mm, %.2f kg, stands %.2f times over; rail lip %.1f MPa, foot %.1f, lug of the drawer %.1f' % (m, d['width'], d['depth'], d['given']['foot'], d['height'], s['kg'], s['margin'], w['lip_mpa'], w['foot_mpa'], w['lug_mpa']))
    check('%s: stands %.1f times over with the shortest foot that does; %s' % (m, P.STANDS, 'its worst stress, on the rail\'s lip, is %.0f %% of the yield point' % (100 * w['lip_mpa'] / q['yield_mpa']) if m == 'metal' else 'no stress reaches the 15 MPa that broke PLA in hours, but the rail\'s lip comes to more than half of it'),
          s['margin'] >= P.STANDS and best == A.FEET[m] and (w['lip_mpa'] <= 0.75 * q['yield_mpa'] if m == 'metal' else P.BREAKS_MPA / 2 < w['lip_mpa'] < P.BREAKS_MPA), (s, best, w))
d = A.design(dict(A.FIRST))
check('THE SAME ROOM IN A DRAWER as in the printed shelf', all(d['u'][k] == P.FIRST[k] for k in ('inside_w', 'inside_d', 'inside_h', 'columns', 'drawers')))
bad = A.design(dict(A.FIRST))
bad['parts'] = [p for p in bad['parts'] if not (p['kind'] == 'bolt' and p['name'].endswith('front'))]
check('without the front bolts no drawer is stopped or held down, and that is noticed', sum('not stopped' in x or 'not held down' in x for x in faults(bad)) == 8, faults(bad))
from mech.custom.families import formed_steel as F  # noqa: E402
g, L = A.FIRST, 250.0
b = F.build(F.ANGLE, dict(section='equal-140-study', width_mm=25.0, height_mm=25.0, wall_mm=1.5, inside_radius_mm=1.5, length_mm=L))
mine = A.section(g)['mean_mm2'] * L
check('OUR BAR AGAINST THE FORMED-STEEL GENERATOR: %.0f and %.0f mm3 for 250 mm, holes out, bend radius apart' % (mine, b['volume_mm3']), abs(mine / b['volume_mm3'] - 1) < 0.04, (mine, b['volume_mm3']))
solid = dict(g, hole=1e-6, slot=1e-6)
check('the holes cost the bar %.0f %% of its bending strength' % (100 - 100 * A.section(g)['z_mm3'] / A.section(solid)['z_mm3']), A.section(g)['z_mm3'] < A.section(solid)['z_mm3'])
check('THE SAW LIST: %s' % ', '.join('%d %s of %.1f' % (n, k, l) for k, l, n, _ in A.cut_list(d)), sum(n for _, _, n, _ in A.cut_list(d)) == sum(p['bar'] for p in d['parts']) == 25)
for change, why in ((dict(t=5.5), 'a wall so thick that no lug fits under the bolt'), (dict(tail=25), 'a tail too short for its lug')):
    try:
        A.design(dict(A.FIRST, **change))
        no = False
    except ValueError:
        no = True
    check('refused: ' + why, no)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
