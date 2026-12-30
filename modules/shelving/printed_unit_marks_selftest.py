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


def part_grey(analysis, inputs, width_mm, height_mm, cell_mm, line_mm, view='', roll_deg=0):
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


LOOK = dict(font='/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', cell_mm=0.1, picture_mm=[40, 44], raise_mm=0.6, code_sink_mm=0.8, name_cap_mm=(8.0, 4.0), code_cap_mm=5.0, line_mm=0.8,
            printing=dict(nozzle_mm=0.4, layer_mm=0.2, side_raise_max_mm=0.6, thin_share_max=0.05))
u = P.unit(**P.FIRST)
SCREW = dict(name='M6 x 18', code='SHF1-D2', analysis='mech-printed-screw', inputs=dict(size='M6', length=18), view='side', roll_deg=0)
NUT = dict(name='M6 nut', code='SHF1-D3', analysis='mech-printed-nut', inputs=dict(size='M6'), view='side', roll_deg=0)
make = lambda h: MK.front_of(h, u, P.FIRST_SCREW, part_grey, LOOK)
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

ROW = dict(name='shelf 1:column 1, layer 2', unit_ref='shelf 1', place='column 1, layer 2', part_name='M6 x 18', label_code='SHF1-D2', part_analysis='mech-printed-screw',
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
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
