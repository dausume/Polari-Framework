"""Selftest of shelving.custom.plywood_unit.  From modules/: PYTHONPATH=.:.. python3 -m shelving.plywood_unit_selftest"""
import itertools
import sys

from shelving.custom import plywood_drawer as D
from shelving.custom import plywood_unit as W
from shelving.custom import printed_unit as P

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def meets(ps, qs, k, lo, hi):
    """does any of ps run into any of qs on its way from lo to hi along axis k (1: to the back, 2: up)? Exact: no steps to slip between."""
    o = [i for i in range(3) if i != k]
    b = [x for q in qs for x in W.boxes(q)]
    for p in ps:
        for x in W.boxes(p):
            for y in b:
                if all(min(x[i][1], y[i][1]) - max(x[i][0], y[i][0]) > 0.01 for i in o) and y[k][0] - x[k][1] + 0.01 < hi and y[k][1] - x[k][0] - 0.01 > lo:
                    return True
    return False


def faults(d):
    """everything that must be true of the pieces in place; [] = nothing wrong"""
    ps, out = d['pieces'], []
    bx = [W.boxes(p) for p in ps]
    out += ['%s in %s' % (ps[i]['name'], ps[j]['name']) for i, j in itertools.combinations(range(len(ps)), 2) if W.clashes(bx[i], bx[j]) > 0]
    fixed, backs = [p for p in ps if p['kind'] in ('side', 'flat')], [p for p in ps if p['kind'] == 'back']
    l, whole = d['box_l'], d['box'][1]
    for who in sorted({p['name'].rsplit(', ', 1)[0] for p in ps if p['kind'] == 'drawer'}):
        one = [p for p in ps if p['name'].startswith(who)]
        rest = [p for p in ps if p['kind'] == 'drawer' and p not in one]
        out += ['%s sticks on its way out' % who] if meets(one, fixed + rest, 1, -l, 0.0) else []
        out += ['%s is not stopped when right out' % who] if not meets(one, fixed, 1, -l - 0.1, -l) else []
        out += ['%s does not go in from behind' % who] if meets(one, fixed + rest, 1, 0.0, whole + 60) else []
        out += ['%s is not held by the back' % who] if not meets(one, backs, 1, 0.0, d['given']['end_gap'] + 1.0) else []
        out += ['%s does not rest on its groove' % who] if not meets(one, fixed, 2, -d['given']['play_up'] - 0.1, 0.0) else []
        # no gap and no double wall anywhere in the box: its pieces fill exactly the shell
        t, (bw, _, h) = d['given']['drawer_t'], d['box']
        shell = bw * l * h - (bw - 2 * t) * (l - 2 * t) * (h - t) + 2 * t * (whole - l) * h - d['given']['notch'][0] * d['given']['notch'][1] * t
        has = sum(p['area_mm2'] * t for p in one if 'runner' not in p['name'])
        out += ['%s: its joints leave %.0f mm3' % (who, shell - has)] if abs(shell - has) > 0.5 else []
    out += ['%s does not lift out' % b['name'] for b in backs if meets([b], [p for p in ps if p is not b], 2, 0.0, d['height'] + 20)]
    out += ['%s is loose' % b['name'] for b in backs if not meets([b], fixed, 1, -0.5, 0.0) or not meets([b], fixed, 1, 0.0, 0.5)]
    return out


g = dict(W.FIRST)
LIGHT, HEAVY = dict(body=600.0, drawer=600.0), dict(body=700.0, drawer=700.0)     # kg/m3, both sides of the birch plywood econ cites (630 to 680, 2026-12-30)
BED, EDGE, GAP = (600.0, 400.0), 5.0, 3.0                                            # maker_projects open_tools fabulaser-mini-laser; edge and gap: this plan's choice
d = W.design(g)
print('  %.1f wide, %.1f deep and a foot of %g, %.1f high; %d pieces' % (d['width'], d['depth'], g['foot'], d['height'], len(d['pieces'])))
f = faults(d)
check('EVERY PIECE FITS: none in another; each drawer slides, stops when right out, goes in from behind, is shut in by the back, and the back lifts out by itself', not f, f)
s = P.sizes(d['u'])
check('THE SAME ROOM IN A DRAWER as in the printed shelf', all(d['u'][k] == P.FIRST[k] for k in ('inside_w', 'inside_d', 'inside_h', 'columns', 'drawers')) and abs(P.loads(d['u'])['contents_kg'] - P.loads(P.unit(**P.FIRST))['contents_kg']) < 1e-9)

broken = W.design(g)
for p in broken['pieces']:
    if p['name'].startswith('drawer 1, column 1, runner left'):
        p['at'] -= 4.0
check('a runner glued 4 mm too far out is noticed', faults(broken))
broken = W.design(g)
broken['pieces'] = [p for p in broken['pieces'] if 'strip over groove' not in p['name']]
check('without the strips over the grooves no drawer is stopped, and that is noticed', any('not stopped' in x for x in faults(broken)))

for T, t in ((5.6, 2.7), (6.5, 3.2)):
    e = W.design(dict(g, body_t=T, drawer_t=t))
    check('SHEETS THAT MEASURE %g and %g mm: solved with those sizes it fits as well' % (T, t), not faults(e), faults(e))
one = W.design(dict(g, columns=1, drawers=1))
check('one column with one drawer too', not faults(one), faults(one))

m, h = W.stands(d, LIGHT), W.stands(d, HEAVY)
foot = W.solve_foot(g, P.STANDS, LIGHT, BED[1] - 2 * EDGE)
print('  all four full and out: %.2f times over at 600 kg/m3, %.2f at 700; weighs %.2f to %.2f kg; the shortest foot for %.1f times is %s mm' % (m['margin'], h['margin'], m['kg'], h['kg'], P.STANDS, foot))
check('IT STANDS %.1f times over with every full drawer right out, even of light plywood, and a foot one shorter than the shortest does not' % P.STANDS, m['margin'] >= P.STANDS and foot <= g['foot']
      and W.stands(W.design(dict(g, foot=foot - 1)), LIGHT)['margin'] < P.STANDS, (m, foot))
q = D.demands(d['u'], g['drawer_t'], 14750.0)                   # MPa along the outer grain, birch plywood, cited by econ 2026-12-30
check('WHAT IT MUST BEAR: floor %.1f MPa and %.2f mm of sag with its grain left to right (allowed %.2f), sides %.1f MPa, corner %.2f N a mm, runner glue %.2f MPa'
      % (q['floor_bending_mpa'], q['floor_sag_mm'], P.sag_limit(d['u']), q['side_bending_mpa'], q['fold_n_per_mm'], q['runner_glue_mpa']), q['floor_sag_mm'] < P.sag_limit(d['u']) and all(
          p['grain'] == 'x' for p in d['pieces'] if p['name'].endswith('floor')) and D.demands(d['u'], g['drawer_t'], 1300.0)['floor_sag_mm'] > P.sag_limit(d['u']), q)

cuts = W.cut_list(d['pieces'])
j, st = W.jig(d, 20), W.strips(d, 50, 65, 50, 5)
every = [('shelf', cuts), ('jig', W.cut_list(j)), ('test', W.cut_list(st))]
for name, c in every:
    sheets = W.nest(c, BED, EDGE, GAP)
    lie = []
    for i, x in enumerate(sheets):
        for a, b in itertools.combinations(x['items'], 2):
            if a['x'] < b['x'] + b['size_mm'][0] + GAP - 1e-6 and b['x'] < a['x'] + a['size_mm'][0] + GAP - 1e-6 and a['y'] < b['y'] + b['size_mm'][1] + GAP - 1e-6 and b['y'] < a['y'] + a['size_mm'][1] + GAP - 1e-6:
                lie.append((a['name'], b['name']))
        lie += [a['name'] for a in x['items'] if a['x'] < EDGE - 1e-9 or a['y'] < EDGE - 1e-9 or a['x'] + a['size_mm'][0] > BED[0] - EDGE + 1e-9 or a['y'] + a['size_mm'][1] > BED[1] - EDGE + 1e-9]
    n, want = sum(len(x['items']) for x in sheets), sum(k['count'] for k in c)
    # read the DXF back: closed loops, areas as drawn, nothing lost
    areas = 0.0
    for x in sheets:
        for poly in W.dxf(x, 0.0).split('POLYLINE')[1:]:
            v = poly.split('SEQEND')[0].split('\n')
            xy = [(float(v[k + 1]), float(v[k + 3])) for k in range(len(v) - 3) if v[k] == '10' and v[k + 2] == '20']
            areas += W.area(xy)
    want_a = sum(W.area(q) * k['count'] for k in c for q in k['loops'])
    check('CUTTING, %s: %d pieces of %d shapes on %s, none over another, all in the drawings' % (name, n, len(c), ', '.join('%.1f mm (%.0f %% used)' % (x['t'], 100 * x['used']) for x in sheets)), not lie and n == want
          and abs(areas - want_a) < 1.0, (lie, n, want, areas, want_a))
sq = [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]
check('the kerf makes a piece larger and a hole smaller', W.area(W.widened(sq, 0.1)) > 100 and abs(W.area(W.widened(sq[::-1], 0.1))) < 100)

# the jig: the middle's layers in it, by the combs; the left side is its first two levels
mid = [dict(p) for p in d['pieces'] if p['name'].startswith('middle 1')]
x = min(p['at'] for p in mid)
for p in mid:
    p['at'] -= x
low = [p for p in mid if p['at'] < 0.1 and 'layer' not in p['name']]
check('THE JIG: the three layers of a middle side lie in it with both combs and nothing presses on another', not any(meets([p], j, 1, 0.0, 0.0) for p in mid) and not sum(W.clashes(W.boxes(a), W.boxes(b)) for a, b in itertools.combinations(j, 2)),
      [(a['name'], b['name']) for a in mid + j for b in j if a is not b and W.clashes(W.boxes(a), W.boxes(b))])
check('in it a strip can move neither up, down nor to the front by more than 0.3 mm', all(meets([p], j, 2, 0.0, 0.31) and meets([p], j, 2, -0.31, 0.0) and meets([p], j, 1, -0.31, 0.0) for p in low))
check('the press plates stand proud of the tray, so the press bears on the work', max(b[0][1] for p in j if 'press' in p['name'] for b in W.boxes(p)) - 3 * g['body_t'] >= g['body_t'])
check('the two test pieces make one corner', not W.clashes(W.boxes(st[0]), W.boxes(st[1])) and abs(sum(p['area_mm2'] for p in st) - (50 * (65 + 65 - g['drawer_t']) - 25)) < 1e-6)
try:
    W.design(dict(g, drawer_t=1.5))
    no = False
except ValueError:
    no = True
check('a runner too thin to hold is refused', no)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
