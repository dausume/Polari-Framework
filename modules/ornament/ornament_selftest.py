"""
@module ornament.ornament_selftest

Every motif draws within its face; a pattern without a proven open source is refused; an engraving of a part shows what the part is: right size, right scale, the
inside thread when cut, and it is refused rather than guessed.

Run: PYTHONPATH=.:modules:polariApiServer python3 modules/ornament/ornament_selftest.py
"""
import importlib
import inspect
import json
import math
import sys
from types import SimpleNamespace

import numpy as np

from ornament import ornament_basis as basis, ornament_seed as S
from ornament.custom import designs as D, drawn, motifs, part_view as V

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + ('' if cond else '  [%s]' % (detail,)))


def manager(**extra):
    T = {k: {r['name']: r for r in v} for k, v in S.SEEDS.items()}
    for k, v in extra.items():
        T.setdefault(k, {}).update({(r['name'] if isinstance(r, dict) else r.name): r for r in v})
    return SimpleNamespace(objectTables=T)


check('every seed row fits its class', all(set(r) <= set(inspect.signature(getattr(basis, k).__init__).parameters) for k, v in S.SEEDS.items() for r in v))
check('names unique; every pattern has a theme, sources, a motif and numbers the motif knows', all(len(v) == len({r['name'] for r in v}) for v in S.SEEDS.values()) and all(
    p['theme_ref'] in {t['name'] for t in S.SEED_THEMES} and json.loads(p['source_refs_json']) and set(json.loads(p['params_json'])) <= set(inspect.signature(motifs.MOTIFS[p['motif']]).parameters)
    for p in S.SEED_PATTERNS))
check('the twenty themes and the workshop', len(S.SEED_THEMES) == 21)
check('every analysis resolves and takes the inputs it lists', all(set(json.loads(a['params_json'])) <= set(inspect.signature(getattr(importlib.import_module(a['callable_ref'].split(':')[0]), a[
    'callable_ref'].split(':')[1])).parameters) for a in S.SEED_ANALYSES) and len(S.SEED_ANALYSES) == len(S.SEED_SOLUTIONS) == 6)
bad = []
for n, f in motifs.MOTIFS.items():
    Z = drawn.height_map(f(97, 48, 24), 97, 48, 1.0, 0.25)
    if Z.shape != (192, 388) or not 0.03 < Z.mean() < 0.6 or Z.min() < 0 or Z.max() > 1:
        bad.append((n, Z.shape, Z.mean()))
check('all %d motifs draw on a drawer front of 97 x 48 without leaving it empty or filling it' % len(motifs.MOTIFS), not bad, bad)

SRC = dict(name='s', title='A vase', culture='Greek', made='500 BC', author='', author_died='', holder='A museum', ref='1.2', url='https://example.org/1', licence_ref='cc0', licence_quote='CC0', licence_url='', kind='work',
           proof='confirmed', checked_on='2026-12-30')
PAT = dict(name='p', display_name='Key', theme_ref='greece-rome', source_refs_json='["s"]', motif='meander', params_json='{}', sort='band', repeat_mm=20, line_mm=1.2)
A = dict(pattern='p', width_mm=97, height_mm=48)
ask = lambda s=SRC, **k: D.grey(manager(OrnamentSource=[s] if s else [], OrnamentPattern=[dict(PAT, **k)]), **A)  # noqa: E731
good = ask()
check('a proven pattern gives rows of grey, top row first, with its origin in words', good['ok'] and len(good['rows']) == 240 and len(good['rows'][0]) == 485 and {0, 255} <= set(np.unique(good['rows']).tolist())
      and all(good['origin'][0][k] and isinstance(good['origin'][0][k], str) for k in ('title', 'by', 'licence', 'proof', 'credit')), good.get('refusal'))
check('refused: no source named, source not held, no open licence, never confirmed, no page, no words quoted', not any(r['ok'] for r in (
    ask(source_refs_json='[]'), ask(None), ask(dict(SRC, licence_ref='cc-by-nc')), ask(dict(SRC, proof='unconfirmed')), ask(dict(SRC, url='')), ask(dict(SRC, licence_quote='')))))
check('refused: lines too wide for the repeat, cells too coarse, no size', not any(r['ok'] for r in (ask(line_mm=6), D.grey(manager(OrnamentSource=[SRC], OrnamentPattern=[PAT]), cell_mm=1, **A), D.grey(
    manager(OrnamentSource=[SRC], OrnamentPattern=[PAT]), pattern='p'))))
q = D.svg(manager(OrnamentSource=[dict(SRC, licence_ref='cc-by')], OrnamentPattern=[PAT]), **A)
check('SVG in millimetres carries the credit; CC BY asks for it', 'width="97mm"' in q['svg'] and 'A vase' in q['svg'] and q['origin'][0]['needs_credit'] is True)

try:
    from mech_fasteners import mech_fasteners_seed as FS
    M = manager(**{k: v for k, v in FS.SEEDS.items()}, AnalysisDefinition=[SimpleNamespace(**{k: v for k, v in a.items() if k != '_converge'}) for a in FS.SEED_ANALYSES])
except ImportError as e:
    print('SKIP parts: %s' % e)
else:
    P = lambda a, i, **k: D.part_grey(M, analysis=a, inputs=json.dumps(i), **dict(dict(width_mm=48, height_mm=52, dims='no'), **k))  # noqa: E731
    n = P('mech-printed-nut', dict(d_mm=6), view='below', margin_mm=2, spin_deg=0)
    ink = np.array(n['rows']) > 127
    y, x = np.nonzero(ink)
    w_, h_ = (x.max() - x.min() + 1) * n['cell_mm'], (y.max() - y.min() + 1) * n['cell_mm']
    check('a nut seen along its axis is a hexagon: 2 / root 3 wider one way than the other', abs(max(w_, h_) / min(w_, h_) - 2 / math.sqrt(3)) < 0.03, (w_, h_))
    s6, s12 = (P('mech-printed-screw', dict(d_mm=d, length_mm=2 * d), spin_deg=0) for d in (6, 12))
    check('a twice larger screw is drawn at half the scale', abs(s6['drawn_at_scale'] / s12['drawn_at_scale'] - 2) < 0.02, (s6['drawn_at_scale'], s12['drawn_at_scale']))
    t = P('mech-printed-screw', dict(d_mm=6, length_mm=18), view='side', spin_deg=0)
    R = np.array(t['rows']) > 127
    mid = R[:, R.shape[1] // 2]
    marks = int(((~mid[:-1]) & mid[1:]).sum())
    check('its thread shows: about one line for each of its 18 turns', 14 <= marks <= 26, marks)
    nv, sv, lv = P('mech-printed-nut', dict(d_mm=6)), P('mech-printed-screw', dict(d_mm=6, length_mm=18)), P('mech-printed-screw', dict(d_mm=6, length_mm=60), width_mm=80, height_mm=40)
    check('with no view asked a nut is shown at a slant, a screw from the side, a long one laid down', (nv['view'], sv['view'], sv['roll_deg'], lv['roll_deg']) == ('slant', 'side', 0.0, 90.0), (
        nv['view'], sv['view'], sv['roll_deg'], lv['roll_deg']))
    three = P('mech-printed-screw', dict(d_mm=6, length_mm=18), view='side, below, cut', width_mm=86, height_mm=47)
    J = np.array(three['rows']) > 127
    empty = (~J.any(0)).astype(int)
    runs = int(((empty[:-1] == 0) & (empty[1:] == 1)).sum())
    check('three views side by side at one scale, each apart from the next, all inside the place', three['ok'] and runs == 3 and len({round(p['scale'], 6) for p in three['pictures']}) == 1
          and not J[:, :9].any() and not J[:, -9:].any() and not J[:9].any() and not J[-9:].any(), (runs, np.nonzero(J.any(0))[0][[0, -1]], np.nonzero(J.any(1))[0][[0, -1]], J.shape))
    pair = P('mech-printed-screw', dict(d_mm=6, length_mm=18), view='side', also=[dict(analysis='mech-printed-nut', inputs=dict(d_mm=6), view='slant')], same_scale='no', width_mm=86, height_mm=47)
    check('a screw and its nut together, each as large as it goes, each with its origin', pair['ok'] and len(pair['origin']) == 2 and pair['pictures'][1]['scale'] != pair['pictures'][0]['scale'], pair.get('refusal'))
    check('refused: an unknown view in the list, more than eight pictures, a list that is none', not any(r['ok'] for r in (P('mech-printed-nut', dict(d_mm=6), view='side, inside'), P(
        'mech-printed-nut', dict(d_mm=6), view=['side'] * 9), P('mech-printed-nut', dict(d_mm=6), also='nut'))))
    ex = P('mech-printed-screw', dict(d_mm=6, length_mm=18), dims='yes', width_mm=86, height_mm=47)
    check('exact figures by default: M6 and 18 on the drawing, the name M6 x 18, in the list only what the drawing does not say; head and height only when all are asked', ex['ok'] and ex['pictures'][0]['dimensions'] == ['M6', '18'] and ex['name'] == 'M6 x 18'
          and ex['legend'] == ['Pitch: 1 mm'] and [q['what'] for q in ex['dimensions']] == ['Thread Size', 'Pitch', 'Thread Length', 'Head Width', 'Head Height'] and P(
              'mech-printed-screw', dict(d_mm=6, length_mm=18), dims='all', width_mm=86, height_mm=47)['pictures'][0]['dimensions'] == ['M6', '18', '12', '6.6'], (ex.get('refusal'), ex.get('legend')))
    rg = P('mech-printed-screw', dict(d_mm=[6, 8], length_mm=[10, 30]), dims='yes', width_mm=86, height_mm=47)
    check('a range: names and ranges on the drawing; both ends when they stay clear, else one typical part', rg['ok'] and rg['pictures'][-1]['dimensions'] == ['Thread Size M6 to M8', 'Thread Length 10 to 30 mm'] and rg['name'] == 'M6 to M8 x 10 to 30'
          and rg['legend'] == ['Pitch: 1, 1.25 mm'] and rg['clear'] and P('mech-printed-screw', dict(d_mm=[6, 8], length_mm=[10, 30]), dims='yes', width_mm=86, height_mm=47, view='side', legend='yes')['clear'] and len(P('mech-printed-screw', dict(d_mm=[10, 12], length_mm=[16, 20]), width_mm=86, height_mm=47)['pictures']) == 2, (rg.get('refusal'), rg.get('legend')))
    st = P('mech-bit-render', dict(bit=['mbit-phillips-1', 'mbit-phillips-2', 'mbit-hex-4']), dims='yes', width_mm=86, height_mm=47)
    check('a set: one typical bit, and what is in the set', st['ok'] and len(st['pictures']) == 1 and st['name'] == 'Phillips 1, 2; Hexagon 4 mm', (st.get('refusal'), st.get('name')))
    check('a casual shelf never gets part engravings: no theme but the workshop\'s speaks of parts, and it has no faces', all('orn-part' not in t['what'] or t['name'] == 'workshop' for t in S.SEED_THEMES)
          and json.loads(next(t for t in S.SEED_THEMES if t['name'] == 'workshop')['faces_json']) == {})
    check('of a set all may be shown; two sets at once are refused', len(P('mech-bit-render', dict(bit=['mbit-phillips-1', 'mbit-phillips-2', 'mbit-hex-4']), show='all')['pictures']) == 3 and not P(
        'mech-printed-screw', dict(d_mm=[6, 8, 10], length_mm=[10, 20, 30]))['ok'])
    from ornament.custom import dimensions as DM
    bt = P('mech-bit-render', dict(bit='mbit-phillips-2'), dims='yes', view='side', width_mm=86, height_mm=47)
    check('a quarter inch shank is given in inches and in mm, on the drawing and in words', bt['ok'] and any(q['says'] == '1/4 in (6.35 mm)' for q in bt['dimensions']) and bt['legend'] == ['Phillips 2'] and '1/4 in 6.35 mm' in bt['pictures'][0]['dimensions'], (
        bt.get('refusal'), bt.get('legend')))
    check('inches only where they are exact: 6.35, 12.7, 9.525 and 28.575 are, 6 and 10 are not', [DM.inches(v) for v in (6.35, 12.7, 9.525, 28.575, 6, 10)] == ['1/4 in', '1/2 in', '3/8 in', '1 1/8 in', None, None])
    cube = np.array([(x, y, z) for x in (-5, 5) for y in (-5, 5) for z in (0, 4)], float)
    def says(v):
        try:
            return bool(DM.measured(cube, [dict(sym='w', what='width', kind='across', at='low', value='w', flats=True)], {}, dict(w=v)))
        except ValueError:
            return False
    check('a figure the solid does not have is not engraved: 10 wide is, 11 is not', says(10) and not says(11))
    c, o = (P('mech-printed-nut', dict(d_mm=6), view=v) for v in ('cut', 'side'))
    check('cut open, the nut shows more than from outside: its inside thread and the hatched cut', np.array(c['rows']).sum() > 1.5 * np.array(o['rows']).sum() and c['clear'])
    rel = P('mech-printed-nut', dict(d_mm=6), view='slant', style='relief')
    check('as relief it has depth, not only black and white', rel['suits'] == 'relief' and len(np.unique(rel['rows'])) > 60)
    v = D.part_svg(M, analysis='mech-printed-nut', inputs='{"d_mm": 6}', view='cut', width_mm=48, height_mm=40)
    check('the same as SVG curves, own work, no credit owed', v['ok'] and v['svg'].count('M') > 5 and v['origin'][0]['licence'] == 'own work' and v['origin'][0]['needs_credit'] is False)
    check('refused: unknown generator, a part without its size, an unknown view, no place, an ornament as a part', not any(r['ok'] for r in (
        P('nothing', {}), P('mech-printed-screw', {}), P('mech-printed-nut', dict(d_mm=6), view='inside'), D.part_grey(M, analysis='mech-printed-nut', inputs='{"d_mm": 6}'), P('orn-design-grey', {}))))
    tiny = P('mech-printed-screw', dict(d_mm=6, length_mm=40), width_mm=14, height_mm=14)
    check('too small a place is said to be too crowded, with what to do', not tiny['clear'] and 'relief' in tiny['advice'], tiny['crowded'])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
