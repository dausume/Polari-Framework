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
    first = {'jaw-20': 28.3, 'jaw-60': 28.5, 'jaw-100': 29.9, 'rib-20': 29.1, 'rib-15': 28.6, 'round-55': 31.8}
    check('as large as the first ones, drawn by hand on 2027-01-02, within 1 %', all(abs(vol(n + ' finger') / 1000 - v) < .01 * v for n, v in first.items()), {n: round(vol(n + ' finger') / 1000, 2) for n in first})
    check('the right finger is as large as the left', all(abs(vol(n + ' finger') - vol(n + ' finger, right')) < 1 for n in A))
    over = lambda both, x, y: vol(x) + vol(y) - vol(both)  # noqa: E731
    check('a rim of 55 lies in the V without cutting in, one of 55.2 does not', over('V with rim', 'round-55 finger', 'rim 55') < .05 < over('V with rim, 0.1 more', 'round-55 finger', 'rim 55') + math.pi * (27.6 ** 2 - 27.5 ** 2) * k['vee_long_mm'], over('V with rim', 'round-55 finger', 'rim 55'))
    check('the pad sits in its groove with play, cutting nowhere', over('soft with pad', 'soft-60 finger', 'soft-60 pad') < .05, over('soft with pad', 'soft-60 finger', 'soft-60 pad'))
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
