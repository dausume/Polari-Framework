"""Selftest of shelving.custom.bar_unit.  From modules/: PYTHONPATH=.:.. python3 -m shelving.bar_unit_selftest"""
import itertools
import sys

from shelving.custom import bar_unit as B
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
    for who in [p['name'] for p in ps if p['kind'] == 'drawer']:
        one = [q for p in ps if p['name'].startswith(who) for q in p['boxes']]
        rest = [q for p in ps if not p['name'].startswith(who) for q in p['boxes']]
        loose = [q for p in ps if p['name'] == who for q in p['boxes']]
        moved = [(x, (y[0] - l, y[1] - l), z) for x, y, z in one]
        out += ['%s sticks on its way out' % who] if meets(one, rest, 1, -l, 0.0) else []
        out += ['%s is not stopped when right out' % who] if not meets(one, rest, 1, -l - 0.1, -l) else []
        out += ['the tail of %s is not held down when right out' % who] if not meets(moved, rest, 2, 0.0, play + 0.1) else []
        out += ['%s does not rest on its rails' % who] if not meets(one, rest, 2, -0.1, 0.0) else []
        out += ['%s does not come away with its two screws undone' % who] if meets(loose, rest, 1, -d['whole'] - 5, 0.0) else []
        # the nuts and pads hold it sideways
        out += ['%s is not guided sideways' % who] if not (meets(one, rest, 0, 0.0, d['given']['clear'] + 0.1) and meets(one, rest, 0, -d['given']['clear'] - 0.1, 0.0)) else []
    return out


for slot in B.SLOTS:
    d = B.design(dict(B.FIRST, slot=slot))
    f = faults(d)
    check('%s: EVERY PART FITS; each drawer slides, stops when right out, its tail is held down then, and it comes away when its two screws are undone' % slot, not f, f)
    for m in B.MATERIALS:
        e = B.design(dict(B.FIRST, slot=slot, foot=B.FEET[slot, m]))
        s, q, best = B.stands(e, m), B.demands(e, m), B.solve_foot(dict(B.FIRST, slot=slot), P.STANDS, m, 100)
        limit = 0.75 * B.MATERIALS[m]['yield_mpa'] if m == 'metal' else P.BREAKS_MPA
        print('  %s, %s: %.1f x %.1f + foot %g x %.1f mm, %.2f kg, stands %.2f times over; most stress %.1f MPa in the foot bar; a front joint holds %.0f N' % (slot, m, e['width'], e['depth'], e['given']['foot'], e['height'], s['kg'], s['margin'], q['foot_mpa'], q['slip_n']))
        check('%s, %s: stands %.1f times over with the shortest foot that does, and its bars are far from their limit' % (slot, m, P.STANDS), s['margin'] >= P.STANDS and best == B.FEET[slot, m] and max(q['foot_mpa'], q['cross_mpa'], q['rail_mpa']) < limit / 5, (s, best, q))
d = B.design(dict(B.FIRST))
check('THE SAME ROOM IN A DRAWER as in the printed shelf', all(d['u'][k] == P.FIRST[k] for k in ('inside_w', 'inside_d', 'inside_h', 'columns', 'drawers')))
bad = B.design(dict(B.FIRST))
bad['parts'] = [p for p in bad['parts'] if p['kind'] not in ('nut', 'pad')]
check('without nuts and pads no drawer is stopped or held down, and that is noticed', sum('not stopped' in x or 'not held down' in x for x in faults(bad)) == 8, faults(bad))
one = B.design(dict(B.FIRST, columns=1, drawers=1, slot='v-slot'))
check('one column with one drawer fits too', not faults(one), faults(one))
t, v = (B.section(k, False) for k in B.SLOTS)
check('OUR BAR AGAINST SOLD ONES: V-slot second moment %.0f mm4 (sellers state 6988 and 7200), %.2f kg/m (0.44 to 0.5)' % (v['ixx_mm4'], v['mass_kg_per_m']), abs(v['ixx_mm4'] / 7094 - 1) < 0.1 and 0.42 < v['mass_kg_per_m'] < 0.5 and t['ixx_mm4'] > v['ixx_mm4'])
c, j = B.cut_list(d), B.joints(d)
check('THE SAW LIST: %s; %d end screws, %d slot nuts' % (', '.join('%d of %.1f' % (n, l) for l, n, _ in c), j['end_screws'], j['slot_nuts']), sum(n for _, n, _ in c) == sum(p['bar'] for p in d['parts']) == 29)
fit = lambda foot, room: max(max(q[1][1] for p in d['parts'] if p['bar'] for q in p['boxes']) + foot, d['levels'][-1]) <= room
check('PRINTED: the longest bar, %.1f mm, goes on the CORE One (220 deep) and not on the Voron 0.2 (116): there it must be spliced' % (d['depth'] + 44), fit(44, 220) and not fit(44, 116))
try:
    B.design(dict(B.FIRST, nut=(11.0, 6.0, 3.0)))
    no = False
except ValueError:
    no = True
check('a nut that would slip out of the slot is refused', no)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
