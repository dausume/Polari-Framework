"""Selftest of mathshapes.custom.surface_relief: text, pictures and patterns on named surfaces, by configuration.  Needs Pillow, scipy and
the DejaVu fonts.  From modules/: PYTHONPATH=.:.. python3 -m mathshapes.surface_relief_selftest"""
import copy
import sys

import numpy as np

from mathshapes.custom import surface_relief as R

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


def volume(t):
    return float(np.einsum('ij,ij->i', t[:, 0], np.cross(t[:, 1], t[:, 2])).sum() / 6)


def open_edges(t):
    _, i = np.unique(np.round(t.reshape(-1, 3) * 1e4).astype(np.int64), axis=0, return_inverse=True)
    i = i.reshape(-1, 3)
    e = np.concatenate([i[:, [0, 1]], i[:, [1, 2]], i[:, [2, 0]]])
    n = int(e.max()) + 1
    a, b = np.unique(e[:, 0] * n + e[:, 1], return_counts=True), np.unique(e[:, 1] * n + e[:, 0], return_counts=True)
    return 0 if len(a[0]) == len(b[0]) and (a[0] == b[0]).all() and (a[1] == b[1]).all() else 1


FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
text = lambda t, d, at, cap=6.0, align='left': dict(kind='text', text=t, font=FONT, cap_mm=cap, depth_mm=d, at_mm=at, align=align)
SMILE = [[0, 0, 0, 0, 0, 0], [0, 255, 0, 0, 255, 0], [0, 0, 0, 0, 0, 0], [255, 0, 0, 0, 0, 255], [0, 255, 255, 255, 255, 0], [0, 0, 0, 0, 0, 0]]
OWN = dict(title='a face of six by six points', by='made in this selftest', licence='own work', proof='the rows of numbers above')
CFG = dict(
    surfaces=dict(front=dict(origin_mm=[0, -30, 5], u=[0, 1, 0], v=[0, 0, 1], size_mm=[60, 20], raise_max_mm=0.6, sink_max_mm=1.0, faces='side', keep_out_mm=[[0, 0, 60, 2]]),
                  top=dict(origin_mm=[-40, -30, 40], u=[1, 0, 0], v=[0, 1, 0], size_mm=[40, 60], raise_max_mm=2, sink_max_mm=2, faces='up', keep_out_mm=[])),
    designs=dict(label=dict(size_mm=[50, 10], layers=[text('M6 L', 0.4, [25, 2], align='centre')]),
                 badge=dict(size_mm=[30, 30], layers=[dict(kind='pattern', pattern='grid', pitch_mm=4, line_mm=1, size_mm=[30, 30], at_mm=[0, 0], depth_mm=-0.4),
                                                      dict(kind='image', pixels=SMILE, size_mm=[12, 12], at_mm=[9, 14], mode='solid', threshold=0.5, invert=False, depth_mm=0.8, origin=OWN),
                                                      text('OK', 0.6, [15, 4], align='centre')])),
    assign=[dict(surface='front', design='label', at_mm=[5, 5]), dict(surface='top', design='badge', at_mm=[5, 15])],
    printing=dict(nozzle_mm=0.4, layer_mm=0.2, side_raise_max_mm=0.6, thin_share_max=0.03))
CELL = 0.1

h = R.heights(CFG['designs']['label'], CELL)
r, k = np.nonzero(h)
check('TEXT: capitals 6 mm high stand on their base line 2 mm up (rows %.1f to %.1f mm), middle at 25 (%.1f to %.1f), all at 0.4 mm' % (r.min() * CELL, (r.max() + 1) * CELL, k.min() * CELL, (k.max() + 1) * CELL),
      abs(r.min() * CELL - 2) < 0.21 and abs((r.max() + 1) * CELL - 8) < 0.21 and abs((k.min() + k.max() + 1) * CELL / 2 - 25) < 0.4 and set(np.unique(h)) == {0.0, 0.4}, (r.min(), r.max(), k.min(), k.max()))
b = R.heights(CFG['designs']['badge'], CELL)
cell = lambda col, row: b[int((14 + (5.5 - row) * 2) / CELL), int((9 + (col + 0.5) * 2) / CELL)]          # picture row 0 is its top
check('PICTURE, PATTERN AND TEXT IN ONE: the picture stands the right way up at 0.8 mm (eyes above the mouth), the letters at 0.6, the grid sunk 0.4 round them; a later layer '
      'lies over an earlier one', all(abs(cell(c, q) - 0.8) < 1e-9 for q in range(6) for c in range(6) if SMILE[q][c]) and set(np.unique(b).round(6)) == {-0.4, 0.0, 0.6, 0.8}, np.unique(b))
dots = dict(size_mm=[20, 10], layers=[dict(kind='pattern', pattern='dots', pitch_mm=2, line_mm=1, size_mm=[20, 10], at_mm=[0, 0], depth_mm=0.4), dict(kind='clear', at_mm=[4, 2], size_mm=[8, 6])])
q = R.heights(dots, CELL)
check('A CLEARED FIELD in a pattern is flat, the pattern round it stays', not q[20:80, 40:120].any() and q[:20].any() and q[:, 120:].any(), q.sum())
grey = dict(size_mm=[10, 5], layers=[dict(kind='image', pixels=[[0, 64, 128, 191, 255]] * 5, size_mm=[10, 5], at_mm=[0, 0], mode='relief', invert=False, depth_mm=2.0, origin=OWN)])
g = R.heights(grey, 0.5)
check('GREY AS DEPTH: a grey ramp becomes a ramp from 0 to 2 mm', abs(g.max() - 2) < 1e-9 and (np.diff(g[2]) >= -1e-9).all() and 0.9 < g[2][10] < 1.1, g[2])
c = R.check(CFG, CELL)
check('THE CONFIGURATION HOLDS: both designs lie on their surfaces; a purely raised one on a face that lies up may be coloured by a change of filament, one on a side or with sunk '
      'parts may not', c['ok'] and [p['colour_change_mm'] for p in c['placed']] == [None, None], c)


def changed(fn):
    x = copy.deepcopy(CFG)
    fn(x)
    return ' | '.join(R.check(x, CELL)['problems'])


wrong = {'too deep': (lambda x: x['designs']['badge']['layers'][0].update(depth_mm=-2.4), 'surface allows 2'), 'no whole layers': (lambda x: x['designs']['badge']['layers'][0].update(depth_mm=-0.5), 'whole number'),
         'stands out of a side': (lambda x: (x['designs']['label']['layers'][0].update(depth_mm=0.6), x['printing'].update(side_raise_max_mm=0.5)), 'hang over'),
         'off the surface': (lambda x: x['assign'][0].update(at_mm=[20, 5]), 'does not lie within'), 'on a kept place': (lambda x: x['assign'][0].update(at_mm=[5, -0.0]) or x['surfaces']['front'].update(keep_out_mm=[[0, 0, 60, 4]]), 'kept free'),
         'letters too fine': (lambda x: x['designs']['label']['layers'][0].update(cap_mm=1.5), 'finer than the 0.4 mm nozzle'),
         'raised on the bed': (lambda x: x['surfaces']['front'].update(faces='down'), 'printer\'s bed'), 'two at one place': (lambda x: x['assign'].append(dict(surface='front', design='label', at_mm=[8, 6])), 'overlaps')}
got = {n: changed(f) for n, (f, _) in wrong.items()}
check('WHAT CANNOT BE PRINTED OR DOES NOT FIT IS NAMED: %s; and a letter the font lacks, or text wider than its design, is refused' % ', '.join(wrong),
      all(w in got[n] for n, (_, w) in wrong.items()) and 'has no' in bad(lambda: R.heights(dict(size_mm=[50, 10], layers=[text('中', 0.4, [5, 2])]), CELL))
      and 'reaches outside' in bad(lambda: R.heights(dict(size_mm=[10, 10], layers=[text('LONG WORD', 0.4, [1, 2])]), CELL)) and 'hang over' in bad(lambda: R.put(None, (lambda x: (wrong['stands out of a side'][0](x), x)[1])(copy.deepcopy(CFG)), CELL)), got)


def block(x0, x1, y0, y1, z0, z1):
    q = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return np.array([[q[a], q[b], q[c]] for a, b, c, d in f] + [[q[a], q[c], q[d]] for a, b, c, d in f])


body = block(-40, 0, -30, 30, 0, 40)
done = R.put(body, CFG, CELL)
gain = (h.sum() + b.sum()) * CELL ** 2
check('SEWN IN: a 40 x 60 x 40 mm block takes the label on its front and the badge on its top, stays closed, and gains exactly what the designs say (%.3f mm3, by hand %.3f); the label '
      'stands 0.4 mm out of the front, the badge 0.8 out of the top' % (volume(done) - volume(body), gain), open_edges(body) == 0 and open_edges(done) == 0
      and abs(volume(done) - volume(body) - gain) < 1e-4 * abs(gain) + 1e-3 and abs(done[..., 0].max() - 0.4) < 1e-9 and abs(done[..., 2].max() - 40.8) < 1e-9, (open_edges(done), volume(done) - volume(body), gain))
short = block(-40, 0, -30, 10, 0, 40)
check('A SURFACE THAT IS NOT THERE IS REFUSED: on a block whose front ends inside the label', 'not one flat face' in bad(lambda: R.put(short, CFG, CELL)))
def catalogue(pattern, w, d, cell, **asked):        # stands in for econ's ornament.custom.designs.grey, by the shape agreed on 2026-12-30
    if pattern != 'open one':
        return dict(ok=False, refusal='no source with an open licence')
    return dict(ok=True, width_mm=w, height_mm=d, cell_mm=cell, rows=np.kron(np.array(SMILE), np.ones((int(round(d / cell / 6)), int(round(w / cell / 6))), int)).tolist(), suits='solid', credit='x', origin=[OWN, dict(OWN, title='a second source')])


layer = R.ornament('open one', 0.4, [2, 2], [12, 12], CELL, catalogue)
part = dict(CFG, designs=dict(CFG['designs'], label=dict(size_mm=[50, 14], layers=[layer])), assign=[CFG['assign'][0]])
nameless = copy.deepcopy(part)
nameless['designs']['label']['layers'][0]['origin'] = dict(OWN, licence=' ')
check('NO PICTURE WITHOUT ITS ORIGIN: a catalogue design comes in with both its sources (%s), one the catalogue refuses is refused in its words, and a picture whose licence is not stated is '
      'refused' % ', '.join(o['title'] for o in R.origins(part)), len(R.origins(part)) == 2 and R.check(part, CELL)['ok'] and 'no source with an open licence' in bad(lambda: R.ornament('other', 0.4, [2, 2], [12, 12], CELL, catalogue))
      and 'no origin' in bad(lambda: R.check(nameless, CELL)))
rng = np.random.default_rng(5)
SPECK = (rng.random((60, 60)) > 0.5).astype(int) * 255                       # single points, holes and slivers: all of it must arrive
exact = dict(size_mm=[6, 6], layers=[dict(kind='image', pixels=SPECK.tolist(), size_mm=[6, 6], at_mm=[0, 0], mode='solid', threshold=0.5, invert=False, depth_mm=0.4, origin=OWN, exact=True)])
arrived = R.heights(exact, 0.1) > 0
soft = dict(exact, layers=[dict(exact['layers'][0], pixels=(SPECK // 5 + 60).tolist(), mode='relief')])
del soft['layers'][0]['threshold']
check('THE ORIGINAL IS NOT ALTERED: %d scattered points arrive one for one; at another cell size it is refused, not resampled; grey is not stretched to the full depth; and what is too fine '
      'is refused, not thickened' % int((SPECK > 0).sum()), (arrived == (SPECK[::-1] > 0)).all() and 'resampled' in bad(lambda: R.heights(exact, 0.15)) and abs(R.heights(soft, 0.1).max() - 0.4 * 111 / 255) < 1e-9
      and layer['exact'] is True and 'finer than' in ' '.join(R.check(dict(CFG, designs=dict(CFG['designs'], label=exact), assign=[CFG['assign'][0]]), 0.1)['problems']))


def with_origin(*o):
    c = copy.deepcopy(part)
    c['designs']['label']['layers'][0].update(origin=list(o), credit='')
    return c


BY, SA = dict(OWN, licence='CC BY 4.0', needs_credit=True, share_alike=False, credit='Drawn by us after A.'), dict(OWN, title='b', licence='CC BY-SA 4.0', needs_credit=True, share_alike=True, credit='After B.')
free = dict(OWN, title='c', licence='public domain', needs_credit=False, share_alike=False)
said = R.notice(with_origin(BY, SA, free))
check('WHAT MUST GO WITH THE FILES IS WRITTEN OUT: credits owed, and that the whole must carry a share-alike licence; refused when a credit is owed and missing, or two such licences clash',
      'Drawn by us after A.' in said and 'must carry the same licence: CC BY-SA 4.0' in said and 'not stated' not in said and 'not stated whether' in R.notice(part)
      and 'must be credited' in bad(lambda: R.notice(with_origin(dict(BY, credit='')))) and 'different licences' in bad(lambda: R.notice(with_origin(SA, dict(SA, title='d', licence='CC BY-SA 3.0')))), said)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
