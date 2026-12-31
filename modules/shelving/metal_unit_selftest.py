"""Selftest of shelving.custom.metal_unit.  From modules/: PYTHONPATH=.:.. python3 -m shelving.metal_unit_selftest"""
import itertools
import sys

from shelving.custom import metal_unit as M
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
    out, bx = [], {p.name: M.boxes(p) for p in d['parts']}
    riv = [(r, M.rivet_boxes(r)) for r in d['rivets']]
    out += ['%s in %s' % (a, b) for a, b in itertools.combinations(bx, 2) if W.clashes(bx[a], bx[b]) > 0]
    out += ['a rivet of %s in %s' % (r['names'], n) for r, b in riv for n in bx if W.clashes(b, bx[n]) > 0]
    out += ['rivets of %s and %s' % (a[0]['names'], b[0]['names']) for a, b in itertools.combinations(riv, 2) if W.clashes(a[1], b[1]) > 0]
    whole, l = d['box'][1], d['box_l']
    for who in [p.name for p in d['parts'] if p.kind == 'drawer']:
        one = bx[who] + [b for r, q in riv if r['kind'] == who for b in q]
        rest = [b for p in d['parts'] if p.name != who for b in bx[p.name]] + [b for r, q in riv if r['kind'] != who for b in q]
        noback = [b for p in d['parts'] if p.name not in (who, 'back') for b in bx[p.name]] + [b for r, q in riv if r['kind'] != who and 'back' not in r['names'] for b in q]
        out += ['%s sticks on its way out' % who] if meets(one, rest, 1, -l, 0.0) else []
        out += ['%s is not stopped when right out' % who] if not meets(one, rest, 1, -l - 0.1, -l) else []
        out += ['%s does not go in from behind' % who] if meets(one, noback, 1, 0.0, whole + 60) else []
        out += ['%s is not shut in by the back' % who] if not meets(one, bx['back'], 1, 0.0, d['given']['end_gap'] + 0.1) else []
        out += ['%s does not hang on its ledges' % who] if not meets(bx[who], rest, 2, -d['given']['play_up'] - 0.1, 0.0) else []
        tail = [tuple((q[k][0] + (-l if k == 1 else 0), q[k][1] + (-l if k == 1 else 0)) for k in range(3)) for q in bx[who]]
        out += ['the tail of %s is not held down when it is right out' % who] if not meets(tail, rest, 2, 0.0, d['given']['play_up'] + 0.1) else []
    for p in d['parts']:
        f = M.flat(p, 0.4)
        out += ['the blank of %s has an inner cut or falls apart' % p.name] if len(f['loops']) != 1 else []
        out += ['%s: a rivet hole %.1f mm from an edge, %.1f from a bend' % (p.name, h['edge_mm'], h['bend_mm']) for h in p.holes if h['edge_mm'] < 1.5 * h['d'] - 0.01 or h['bend_mm'] < d['given']['rivet'][1] / 2.0]
        w, h = sorted(f['size_mm'])
        out += ['%s, %.0f x %.0f, does not go on the Milo V2.0' % (p.name, h, w)] if h + 2 * M.CUTTER > 348 or w + 2 * M.CUTTER > 210 else []
    return out


#: 5052-H32: 2.68 g/cm3, 28 ksi yield (Aluminum Association typical, by onlinemetals.com), 70 GPa (smithmetal.com). DC01: yield 140 MPa, the low end ArcelorMittal states; 210 GPa and 7850 kg/m3 usual for steel
METALS = {'aluminium 5052-H32': dict(density=2680.0, e=70000.0, yield_mpa=193.0, foot=M.FIRST['foot']), 'steel DC01': dict(density=P.STEEL_KG_M3, e=210000.0, yield_mpa=140.0, foot=M.STEEL_FOOT)}
d = M.design(dict(M.FIRST))
print('  %.1f wide, %.1f deep and a foot of %g, %.1f high; %d parts, %d rivets' % (d['width'], d['depth'], M.FIRST['foot'], d['height'], len(d['parts']), len(d['rivets'])))
f = faults(d)
check('EVERY PART FITS, rivets too: drawers slide, stop when right out, their tail is held down, they go in from behind before the back is on; no inner cuts; holes clear of edges and bends; blanks go on the Milo', not f, f)
check('THE SAME ROOM IN A DRAWER as in the printed shelf', all(d['u'][k] == P.FIRST[k] for k in ('inside_w', 'inside_d', 'inside_h', 'columns', 'drawers')))
bad = M.design(dict(M.FIRST))
bad['parts'] = [p for p in bad['parts'] if p.kind != 'holder']
check('without the short ledges no drawer is stopped or held down, and that is noticed', sum('not stopped' in x or 'not held down' in x for x in faults(bad)) == 8, faults(bad))
check('a sheet of 0.9 and a shelf of one drawer fit too', not faults(M.design(dict(M.FIRST, t=0.9))) and not faults(M.design(dict(M.FIRST, columns=1, drawers=1))), (faults(M.design(dict(M.FIRST, t=0.9))), faults(M.design(dict(M.FIRST, columns=1, drawers=1)))))
for name, m in METALS.items():
    e = M.design(dict(M.FIRST, foot=m['foot']))
    s, q = M.stands(e, m['density']), M.demands(e, m['e'])
    short = M.solve_foot(M.FIRST, P.STANDS, m['density'], 120)
    print('  %s: %.2f kg, stands %.2f times over with a foot of %g (shortest %s)' % (name, s['kg'], s['margin'], m['foot'], short))
    worst = max(q['floor_mpa'], q['ledge_mpa'], q['foot_mpa'])
    check('%s: stands %.1f times over; floor sags %.2f mm; worst stress %.0f MPa, on the ledge, is %.0f %% of its yield point (0.75 allowed)' % (name, P.STANDS, q['floor_sag_mm'], worst, 100 * worst / m['yield_mpa']),
          s['margin'] >= P.STANDS and short <= m['foot'] and q['floor_sag_mm'] < 0.6 and worst <= 0.75 * m['yield_mpa'] and worst == q['ledge_mpa'], (s, q, short))
fl = M.flat(d['parts'][0], 0.4)
by_hand = 2 * 12 + d['height'] - 1 - 12 - 2 * (4 - 1.5707963267948966 * 1.4)
check('a panel is cut %.2f high (by hand: 12 + 112.5 + 12, less two bends)' % fl['size_mm'][1], abs(max(fl['size_mm']) - by_hand) < 1e-6 and [b['up'] for b in fl['bends']] == [True, True], (fl['size_mm'], by_hand))
t = M.dxf(fl, 'k 0.4 stated')
check('its drawing holds the outline, every hole and both bends', t.count('CIRCLE') == len(fl['holes']) and t.count('BEND_UP') == 2 and t.count('POLYLINE') == 1)
check('no two holes of a blank run into one another', all(((a['at'][0] - b['at'][0]) ** 2 + (a['at'][1] - b['at'][1]) ** 2) ** 0.5 > a['d'] for p in d['parts'] for a, b in itertools.combinations(M.flat(p, 0.4)['holes'], 2)))
b = M.strips(1.0, 1.0, 50.0, 65.0, 0.4)
check('the bend test piece: 50 x %.1f flat, one bend, one hole for the weight' % max(b['size_mm']), len(b['bends']) == 1 and len(b['holes']) == 1 and abs(max(b['size_mm']) - (130 - 4 + 1.5707963267948966 * 1.4)) < 1e-6)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
