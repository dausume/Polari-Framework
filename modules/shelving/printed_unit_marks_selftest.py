"""Selftest of shelving.custom.printed_unit_marks: a drawer front that follows from what the drawer holds. The part's picture comes from a stand-in that looks at our
own printed screw and nut from the side; econ's part_grey is not in this tree.  From modules/: PYTHONPATH=.:.. python3 -m shelving.printed_unit_marks_selftest"""
import sys

import numpy as np
from PIL import Image, ImageDraw

from mathshapes.custom import surface_relief as R
from shelving.custom import printed_screw as S
from shelving.custom import printed_unit as P
from shelving.custom import printed_unit_marks as MK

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


OWN = dict(title='a view of our own part', by='made by Polari', licence='own work', proof='drawn from the generator', needs_credit=False, share_alike=False)


def part_grey(analysis, inputs, width_mm, height_mm, cell_mm, line_mm, view='', roll_deg=0, also=(), same_scale='yes'):
    """The shape of the part from the side, filled: what econ's function answers, in its keys."""
    if analysis not in ('mech-printed-screw', 'mech-printed-nut'):
        return dict(ok=False, refusal='no such generator')
    f = S.SIZES[inputs['size']]
    t = S.mesh(S.screw(f, inputs['length'], 60, 0.1), False) if analysis.endswith('screw') else S.mesh(S.nut(f, 60, 0.1), True)
    p = np.stack([t[..., 0], -t[..., 2]], -1) if roll_deg == 0 else np.stack([-t[..., 2], t[..., 0]], -1)
    lo, hi = p.reshape(-1, 2).min(0), p.reshape(-1, 2).max(0)
    k = min((width_mm - 3) / (hi - lo)[0], (height_mm - 3) / (hi - lo)[1])
    cols, rows = int(round(width_mm / cell_mm)), int(round(height_mm / cell_mm))
    q = ((p - (lo + hi) / 2) * k + [width_mm / 2, height_mm / 2]) / cell_mm
    im = Image.new('L', (cols, rows), 0)
    draw = ImageDraw.Draw(im)
    for tri in q:
        draw.polygon([(float(x), float(rows - 1 - y)) for x, y in tri], fill=255)
    on = np.asarray(im)
    return dict(ok=True, width_mm=width_mm, height_mm=height_mm, cell_mm=cell_mm, rows=on.tolist(), suits='solid', origin=[OWN], clear=inputs.get('clear', True), advice='draw it larger')


LOOK = dict(font='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', cell_mm=0.1, picture_mm=[40, 44], raise_mm=0.6, code_sink_mm=0.8, name_cap_mm=(8.0, 4.0), code_cap_mm=5.0, legend_cap_mm=(4.0, MK.LEAST_CAP_MM), line_mm=0.8,
            printing=dict(nozzle_mm=0.4, layer_mm=0.2, side_raise_max_mm=0.6, thin_share_max=0.05))
u = P.unit(**P.FIRST)
SCREW = dict(name='M6 x 18', code='SHF1-D2', analysis='mech-printed-screw', inputs=dict(size='M6', length=18), view='side', roll_deg=0)
NUT = dict(name='M6 nut', code='SHF1-D3', analysis='mech-printed-nut', inputs=dict(size='M6'), view='side', roll_deg=0)
make = lambda h: MK.front_of(h, u, P.FIRST_SCREW, part_grey, LOOK, 'parts')
a, b = make(SCREW), make(NUT)
ha, hb = (R.heights(c['designs']['front'], 0.1) for c in (a, b))
words = [[l['text'] for l in c['designs']['front']['layers'] if l['kind'] == 'text'] for c in (a, b)]
check('THE FRONT FOLLOWS FROM WHAT THE DRAWER HOLDS: a drawer of screws reads %s, one of nuts %s, each beside a view of its own part, 0.6 mm raised, the code 0.8 sunk' % (words[0], words[1]),
      words[0][0] == 'M6 x 18' and words[1][0] == 'M6 nut' and words[0][1].startswith('SHF1-D2-') and (ha[:, :400] != hb[:, :400]).any() and ha.max() == 0.6 and ha.min() == -0.8 and R.check(a, 0.1)['ok'])
half = ha[:, 20:420] > 0
r = np.nonzero(half.any(1))[0]
wide = half.sum(1)
check('the screw stands head up: wide above, narrow below', wide[r[-1] - 20] > 1.7 * wide[r[0] + 60], (wide[r[-1] - 20], wide[r[0] + 60]))
long_ = make(dict(SCREW, name='M6 x 18 flat'))
cap = lambda c: c['designs']['front']['layers'][1]['cap_mm']
check('A LONGER NAME GETS SMALLER LETTERS (%g mm, %g for the short one); one that cannot go in is refused' % (cap(long_), cap(a)), 4 <= cap(long_) < cap(a) and 'does not go beside' in bad(lambda: make(dict(SCREW, name='M6 x 18 printed lying on its flat'))))
check('REFUSED IN WORDS: a picture whose lines run together (with the advice), a generator that is not there, a drawer that does not say what it holds', 'draw it larger' in bad(lambda: make(dict(SCREW, inputs=dict(size='M6', length=18, clear=False))))
      and 'no such generator' in bad(lambda: make(dict(SCREW, analysis='x'))) and 'says what it holds' in bad(lambda: make(dict(name='x'))))
check('whose work it carries goes with it', R.origins(a)[0]['licence'] == 'own work' and 'own work' in R.notice(a) and 'not stated' not in R.notice(a))
s = P.sizes(u)


def block(x0, x1, y0, y1, z0, z1):
    q = np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)
    return np.array([[q[a], q[b], q[c]] for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)) for a, b, c in ((f[0], f[1], f[2]), (f[0], f[2], f[3]))])


box = block(0, s['drawer_l'], u['flange_out'], u['flange_out'] + s['box_w'], 0, s['box_h'])      # the drawer over its runners: no wider than this
sewn = R.put(box, a, 0.1)
check('IT GOES ONTO THE DRAWER: sewn into a face as wide as the box alone (%.1f mm), closed' % s['box_w'], S.open_edges(np.round(sewn, 4)) == 0 and abs(sewn[..., 0].max() - s['drawer_l'] - 0.6) < 1e-6)
from assembly_orchestrator.custom import ao_kit  # noqa: E402
from shelving import shelving_seed  # noqa: E402
from shelving.custom import drawer_contents as DC  # noqa: E402

ROW = dict(name='shelf 1:column 1, layer 2', use='parts', unit_ref='shelf 1', place='column 1, layer 2', part_name='M6 x 18', label_code='SHF1-D2', part_analysis='mech-printed-screw',
           part_inputs_json='{"size": "M6", "length": 18}', view='', roll_deg='', need=24)
cls = next(p[1] for p in shelving_seed.shelving_seed_pairs() if p[0] == 'ShelvingDrawerContents')
row = cls(**ROW)
front = make(DC.holds(row))
printed = [l['text'] for l in front['designs']['front']['layers'] if l['kind'] == 'text']
slot = DC.slots([row])['column 1, layer 2']
second = dict(ROW, name='b', place='column 2, layer 2')
check('ONE ROW, TWO READERS: the code printed on the front (%s) is the one the kit check looks for (%s, %d of %s); the view is left to the part\'s shape' % (printed[1], slot['code'], slot['need'], slot['part']),
      ao_kit.read_label(printed[1])[0] == slot['code'] and printed[0] == slot['part'] and slot['need'] == 24 and 'view' not in DC.holds(row) and DC.holds(dict(ROW, view='cut', roll_deg='90'))['roll_deg'] == 90.0)
check('REFUSED: two drawers with one code, a drawer that does not say how its part is made', 'share a place or a code' in bad(lambda: DC.slots([ROW, second])) and 'analysis' in bad(lambda: DC.holds(dict(ROW, part_analysis='')))
      and 'JSON' in bad(lambda: DC.holds(dict(ROW, part_inputs_json='M6'))))
asked = {}


def spy(analysis, inputs, **k):
    asked.update(k)
    out = part_grey(analysis, inputs, **{a: b for a, b in k.items() if a not in ('view', 'also', 'same_scale')})
    return dict(out, clear=False, advice='take fewer', pictures=[dict(part='nut', view='cut', clear=False), dict(part='screw', view='side', clear=True)]) if 'cut' in str(k.get('view')) else out


COL = dict(ROW, view='side, below', also_json='[{"analysis": "mech-printed-nut", "inputs": {"size": "M6"}}]', same_scale='no', words='code')
col = MK.front_of(DC.holds(COL), u, P.FIRST_SCREW, spy, LOOK, 'parts', words=DC.words(COL))
size = lambda c: [l for l in c['designs']['front']['layers'] if l['kind'] == 'image'][0]['size_mm']
full = MK.front_of(DC.holds(dict(COL, need=0, words='none')), u, P.FIRST_SCREW, spy, LOOK, 'parts', words='none')
crowded = bad(lambda: MK.front_of(DC.holds(dict(COL, view='side, cut')), u, P.FIRST_SCREW, spy, LOOK, 'parts', words='code'))
check('A COLLAGE: several views and a second part are asked for as the row says; with the code alone the picture has %.0f x %.0f mm, without words %.0f x %.0f; the picture that is too crowded is '
      'named (%s)' % (*size(col), *size(full), crowded[-60:]), asked['also'][0]['analysis'] == 'mech-printed-nut' and asked['same_scale'] == 'no' and [l['kind'] for l in col['designs']['front']['layers']] == ['image', 'text']
      and size(col)[0] > 80 and size(full)[1] > size(col)[1] and len(full['designs']['front']['layers']) == 1 and '(nut cut)' in crowded, asked)
check('A KIT\'S DRAWER KEEPS ITS CODE: without it the row is refused, for the front and for the kit alike', 'must bear the code' in bad(lambda: DC.words(dict(COL, words='none'))) and 'must bear the code' in bad(lambda: DC.slots([dict(COL, words='none')])))
def of_a_set(analysis, inputs, **k):
    return dict(part_grey(analysis, dict(size='M8', length=20), **k), legend=inputs['say'], name='M6 to M8')


SET = dict(ROW, part_name='', part_inputs_json='{"d_mm": [6, 8], "length_mm": [10, 30], "say": ["Pitch: 1 mm", "1/4 in (6.35 mm)"]}')
s_ = MK.front_of(DC.holds(SET), u, P.FIRST_SCREW, of_a_set, LOOK, 'parts')
lines = [(l['text'], l['cap_mm'], l['at_mm'][1]) for l in s_['designs']['front']['layers'] if l['kind'] == 'text']
order = sorted(lines, key=lambda l: -l[2])
many = dict(SET, part_inputs_json='{"say": ["a", "b", "c", "d", "e", "f", "g", "h"]}')
check('A DRAWER FOR A SET says what its drawing does not: %s, from top to foot; the name comes with the picture; nothing overlaps' % [l[0] for l in order], [l[0] for l in order] ==
      ['M6 to M8', 'Pitch: 1 mm', '1/4 in (6.35 mm)', printed[1]] and all(a[2] >= b[2] + b[1] for a, b in zip(order, order[1:])) and all(l[1] >= MK.LEAST_CAP_MM for l in lines), order)
check('A MIXED DRAWER FEEDS NO KIT: its count would not say which size was counted', 'not a set' in bad(lambda: DC.slots([dict(SET, part_name='M6 to M8')])) and DC.slots([dict(SET, need=0)]) == {})
check('too many lines are refused; with the code alone the legend is left out', 'do not go between' in bad(lambda: MK.front_of(DC.holds(many), u, P.FIRST_SCREW, of_a_set, LOOK, 'parts'))
      and [l['kind'] for l in MK.front_of(DC.holds(SET), u, P.FIRST_SCREW, of_a_set, LOOK, 'parts', words='code')['designs']['front']['layers']] == ['image', 'text'])
spied = {}
MK.front_of(DC.holds(dict(ROW, dims='all', show='ends')), u, P.FIRST_SCREW, lambda a, i, **k: (spied.update(k), part_grey(a, i, **{x: y for x, y in k.items() if x not in ('dims', 'show')}))[1], LOOK, 'parts')
check('ONLY DRAWERS OF PARTS SHOW THEIR CONTENTS: a casual shelf is refused, by the row and by the front, and so is one whose use is not stated; what a row asks of the drawing (dims, show) is passed on',
      'only a theme' in bad(lambda: MK.front_of(DC.holds(ROW), u, P.FIRST_SCREW, part_grey, LOOK, 'casual')) and 'only a drawer of parts' in bad(lambda: DC.holds(dict(ROW, use='casual')))
      and 'not stated' in bad(lambda: DC.holds(dict(ROW, use=''))) and spied['dims'] == 'all' and spied['show'] == 'ends')
bars = [R._thin(R.heights(dict(size_mm=[30, 5], layers=[dict(kind='pattern', pattern='stripes', pitch_mm=3, line_mm=w_, size_mm=[30, 5], at_mm=[0, 0], depth_mm=0.6)]), 0.1) > 0, 4) for w_ in (0.6, 0.3)]
check('dimension lines 0.6 mm wide print with a 0.4 mm nozzle (a round tip loses only their square ends), 0.3 mm ones do not', bars[0] < 0.05 and bars[1] == 1, bars)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
