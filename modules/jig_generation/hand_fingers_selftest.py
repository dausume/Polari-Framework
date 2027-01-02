"""
@module jig_generation.hand_fingers_selftest

Fingers of our own gripper (jgn-handfinger-1): figures by hand, refusals, and with FreeCAD the real solids: each one valid piece, as heavy as the first ones drawn by hand, pads that fit their groove, a rim of 55 that lies in the V.

Run: PYTHONPATH=.:modules:polariApiServer python3 modules/jig_generation/hand_fingers_selftest.py
"""
import json
import math
import sys
from types import SimpleNamespace

from jig_generation.custom import hand_fingers as H
from mech.custom.material_core import core_seed_rows
from mech.mech_material_seed import SEED_MECH_MATERIAL_OPTIONS as _O

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + ('' if cond else '  [%s]' % (detail,)))


T = {k: {x['name']: SimpleNamespace(**x) for x in v} for k, v in core_seed_rows(_O).items()}
T['MechMaterialOption'] = {x['name']: SimpleNamespace(**x) for x in _O}
M = SimpleNamespace(objectTables=T)
A = {n: H.hand_finger(M, size=n) for n in H.SIZES}
check('every size drawn so far answers and is strong enough by the hand sum', all(a['ok'] and a['verdict'] == 'passes' for a in A.values()), {n: a.get('error') or a['checks'] for n, a in A.items() if a.get('verdict') != 'passes'})
check('parallel at 20, 60, 100: the finger swings asin(half the width / 102)', [A[n]['swings_deg'] for n in ('jaw-20', 'jaw-60', 'jaw-100')] == [round(math.degrees(math.asin(w / 204)), 2) for w in (20, 60, 100)])
p = A['jaw-60']['holes_in_the_drawing']['pins_mm']
check('turned for its width the pins stay 16 apart and as far from the pivot', abs(math.dist(*p) - math.dist(*H.HAND_FINGER['pins_mm'])) < 2e-3 and abs(math.dist(p[0], H.HAND_FINGER['pivot_mm']) - math.dist(H.HAND_FINGER['pins_mm'][0], H.HAND_FINGER['pivot_mm'])) < 2e-3, p)
check('a pair serves its own width, and the three pairs leave no width out from 18 to 126 mm', all(a['serves_mm'][0] < a['width_mm'] < a['serves_mm'][1] for a in A.values()) and A['jaw-20']['serves_mm'][0] < 18 and A['jaw-20']['serves_mm'][1] > A['jaw-60']['serves_mm'][0] and A['jaw-60']['serves_mm'][1] > A['jaw-100']['serves_mm'][0] and A['jaw-100']['serves_mm'][1] > 126, {n: a['serves_mm'] for n, a in A.items()})
check('a soft pad grips through more tilt', A['soft-60']['serves_mm'][0] < A['jaw-60']['serves_mm'][0] and A['soft-60']['serves_mm'][1] > A['jaw-60']['serves_mm'][1])
check('any other width: 33 mm flat, a shaft of 40', H.hand_finger(M, kind='flat', width_mm=33)['ok'] and H.hand_finger(M, kind='vee', width_mm=40, knobs_json={'vee_mouth_mm': 14})['ok'])
bad = [H.hand_finger(M), H.hand_finger(M, size='jaw-7'), H.hand_finger(M, kind='flat', width_mm=170), H.hand_finger(M, kind='rib', width_mm=20), H.hand_finger(M, kind='vee', width_mm=90), H.hand_finger(M, kind='vee', width_mm=10), H.hand_finger(M, kind='vee', width_mm=55, soft_mm=2), H.hand_finger(M, size='jaw-20', knobs_json='{"no": 1}')]
check('refused with a reason: nothing stated, an unknown size, wider than the hand opens, a rib without its size, rims too large and too small for the V, a pad on a V, an unknown knob', all(not b['ok'] and b['error'] for b in bad), bad)
check('a jaw 2 mm thin breaks; an unknown material is unknown, not passed', H.hand_finger(M, size='jaw-20', knobs_json={'jaw_thick_mm': 1.5})['verdict'] == 'fails' and H.hand_finger(M, size='jaw-20', material='unobtainium')['verdict'] == 'unknown')
row = SimpleNamespace(name='knobs:HAND-FINGER@' + H.VERSION, knobs_json=json.dumps(dict(pivot_to_tip_mm=110.0)))
check('the numbers come from the row, not from the code', H.hand_finger(SimpleNamespace(objectTables=dict(T, JigKnobSet={'a': row})), size='jaw-60')['swings_deg'] == round(math.degrees(math.asin(30 / 110)), 2))
from jig_generation import jig_generation_seed as S  # noqa: E402
check('seeded: the numbers, the analysis and a solution to run it', any(r['name'] == row.name for r in S.SEED_OWN_KNOB_SETS) and any(a['name'] == 'jgn-hand-finger' and a['callable_ref'].endswith('hand_fingers:hand_finger') for a in S.SEED_JGN_ANALYSES) and any(s['name'] == 'jgn-run-hand-finger' for s in S.SEED_JGN_SOLUTIONS))

from jig_generation.custom import fold_cover as FC  # noqa: E402
fc = FC.fold_cover(M)
_L = [[math.dist(p, q) for p, q in zip(f[2][2:-3], f[2][3:-2])] for f in (FC.folds(FC.FOLD_COVER, a) for a in (35.3, 60, 85.3, 110, 135.3))]
check('the folding cover: every leaf keeps its length from closed to open', fc['ok'] and max(abs(v - fc['leaf_long_mm']) for r in _L for v in r) < 1e-9, fc.get('error') or _L)
_d = (35.3 - 2 * 6.1) / 12
check('closed its leaves are 25.75 x 1.925 degrees apart inside; it folds up, and nothing is said to pass that was not bent', abs(fc['checks']['folds_up']['leaves_apart_mm'] - 25.75 * math.radians(_d)) < 1e-6 and fc['checks']['folds_up']['verdict'] == 'passes' and fc['verdict'] == 'unknown', fc['checks'])
check('too many leaves do not fold up; an odd number, ends nearer than the necks and an unknown knob are refused', FC.fold_cover(M, leaves=18)['verdict'] == 'fails' and not any(x['ok'] for x in (FC.fold_cover(M, leaves=9), FC.fold_cover(M, closed_deg=10), FC.fold_cover(M, knobs_json='{"x": 1}'), FC.fold_cover(M, inner_r_mm=40))))
from jig_generation.custom import fold_cover_bend as FB  # noqa: E402
c = FB.cantilever()
check('the solver gives the known tip of a strongly bent cantilever: 0.4935 down, 0.1606 back', abs(c[0] - .4935) < 1e-4 and abs(c[1] - .1606) < 1e-4, c)
fb = FB.fold_cover_bend(M)
check('bent from closed to open the cover stays in its place, rests on the band, its leaves do not meet, the stretch is under 5 %, and it hardly pulls on the wrist', fb['ok'] and fb['checks']['stays_in_place']['verdict'] == fb['checks']['leaves_apart']['verdict'] == 'passes' and .03 < fb['checks']['life']['stretch'] < .05 and fb['rests_at_r_mm'] > 25.2 and fb['most_moment_on_the_joint_nmm'] < 10, fb.get('error') or fb['checks'])
check('its life stays unknown', fb['verdict'] == 'unknown' and fb['checks']['life']['verdict'] == 'unknown')
fo = FB.fold_cover_bend(M, knobs_json=dict(outer_r_mm=33, leaves=10, leaf_mm=.6, printed_deg=85.3))
check('the first draft, printed half open, bows out by 15 mm and fails', fo['ok'] and fo['verdict'] == 'fails' and fo['checks']['stays_in_place']['reaches_r_mm'] > 48, fo.get('error') or fo['checks'])
a_, b_ = (FB.bend(FC.FOLD_COVER, 50.0, m=m, steps=40)[-1]['stretch'] for m in (6, 12))
check('twice as many beams a leaf change the stretch by less than 2 %', abs(a_ / b_ - 1) < .02, (a_, b_))
from mech.custom.assembly_geometry import Worker, freecad_available  # noqa: E402
ok, why = freecad_available()
if not ok:
    print('SKIP solids: %s' % why)
else:
    import tempfile
    w = Worker()
    try:
        specs = {'%s %s' % (n, q): v['spec'] for n, a in A.items() for q, v in a['parts'].items()}
        k, jy = H.HAND_FINGER, H.HAND_FINGER['jaw_y_mm']
        zm = sum(k['jaw_z_mm']) / 2
        specs['rim 55'] = dict(kind='cylinder', r=27.5, h=k['vee_long_mm'], origin=[0, jy[0], zm], axis=[0, 1, 0])
        specs.update({'fold cover': fc['parts']['cover']['spec'], 'fold cover holder': fc['parts']['test holder']['spec']})
        specs.update({'fold cover at %g' % a: FC.solid(FC.FOLD_COVER, a) for a in (35.3, 85.3, 135.3)})
        _lost = lambda d: sum(1 / math.tan(math.radians(FC.angle(FC.folds(FC.FOLD_COVER, d)[2], i) / 2)) for i in range(2, 14)) * .225 ** 2 * 16.4  # noqa: E731
        with_ = lambda a, b: dict(kind='fuse', base=specs[a], tool=specs[b])  # noqa: E731
        specs['V with rim'] = with_('round-55 finger', 'rim 55')
        specs['V with rim, 0.1 more'] = dict(kind='fuse', base=specs['round-55 finger'], tool=dict(specs['rim 55'], r=27.6))
        specs['soft with pad'] = with_('soft-60 finger', 'soft-60 pad')
        with tempfile.TemporaryDirectory() as tmp:
            b = w('build', specs=specs, cache_dir=tmp)
    finally:
        w.close()
    vol = lambda n: b[n].get('volume_mm3') or b[n].get('volume')  # noqa: E731
    print('     one answer of the worker:', {x: y for x, y in b['jaw-20 finger'].items() if x not in ('brep', 'stl')})
    check('every finger and pad is one valid solid', all(b['%s %s' % (n, q)]['valid'] and b['%s %s' % (n, q)]['solids'] == 1 for n, a in A.items() for q in a['parts']), {n: v for n, v in b.items() if not v.get('valid') or v.get('solids') != 1})
    check('the folding cover is one valid solid, its holder too; closed it loses only the corners where two leaves run into each other (0.225^2 x cot of half the angle a fold)', all(b[n]['valid'] and b[n]['solids'] == 1 for n in b if n.startswith('fold')) and abs(vol('fold cover at 85.3') - vol('fold cover at 35.3') - (_lost(35.3) - _lost(85.3))) < 8, {n: (b[n]['solids'], vol(n)) for n in b if n.startswith('fold')})
    first = {'jaw-20': 28.3, 'jaw-60': 28.5, 'jaw-100': 29.9, 'rib-20': 29.1, 'rib-15': 28.6, 'round-55': 31.8}
    check('as large as the first ones, drawn by hand on 2027-01-02, within 1 %', all(abs(vol(n + ' finger') / 1000 - v) < .01 * v for n, v in first.items()), {n: round(vol(n + ' finger') / 1000, 2) for n in first})
    check('the right finger is as large as the left', all(abs(vol(n + ' finger') - vol(n + ' finger, right')) < 1 for n in A))
    over = lambda both, x, y: vol(x) + vol(y) - vol(both)  # noqa: E731
    check('a rim of 55 lies in the V without cutting in, one of 55.2 does not', over('V with rim', 'round-55 finger', 'rim 55') < .05 < over('V with rim, 0.1 more', 'round-55 finger', 'rim 55') + math.pi * (27.6 ** 2 - 27.5 ** 2) * k['vee_long_mm'], over('V with rim', 'round-55 finger', 'rim 55'))
    check('the pad sits in its groove with play, cutting nowhere', over('soft with pad', 'soft-60 finger', 'soft-60 pad') < .05, over('soft with pad', 'soft-60 finger', 'soft-60 pad'))
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
