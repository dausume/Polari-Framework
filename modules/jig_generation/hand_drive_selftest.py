"""
@module jig_generation.hand_drive_selftest

Housing, finger plate and covers of our gripper drive (jgn-handdrive-1): checks by hand, refusals, and with FreeCAD the real solids: each one valid piece, as large as those drawn and checked against OpenArm's hand on 2027-01-02, and none of them in another.

Run: PYTHONPATH=.:modules:polariApiServer python3 modules/jig_generation/hand_drive_selftest.py
"""
import json
import sys
from types import SimpleNamespace

from jig_generation import jig_generation_seed as S
from jig_generation.custom import hand_drive as D

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + ('' if cond else '  [%s]' % (detail,)))


r = D.hand_drive(None)
check('as drawn it passes: worm in the wheel, walls beside the screws, spurs 40.21 apart, air under the band', r['ok'] and r['verdict'] == 'passes' and abs(r['checks']['spur_pair']['apart_mm'] - 40.21) < .005, r.get('checks'))
check('moved 2 mm the spurs no longer find each other; a screw too near the bearing and a band on the wheel fail', all(D.hand_drive(None, knobs_json=x)['verdict'] == 'fails' for x in (dict(worm_at_mm=[-40.25, 12.4]), dict(screws_mm=[[5.5, -29.0], [30.5, -29.0], [-4.0, -56.0], [42.0, -66.0]]), dict(band_mm=[23.3, 24.5]))))
check('an unknown knob is refused', not D.hand_drive(None, knobs_json='{"x": 1}')['ok'])
row = SimpleNamespace(name='knobs:HAND-DRIVE@' + D.VERSION, knobs_json=json.dumps(dict(post_to_mm=39.0)))
check('the numbers come from the row', D.hand_drive(SimpleNamespace(objectTables=dict(JigKnobSet={'a': row})))['knobs']['post_to_mm'] == 39.0 and any(q['name'] == row.name for q in S.SEED_OWN_KNOB_SETS))
check('the finger plate says whose it was and under which licence', 'CERN-OHL-S-2.0' in r['licence'])
from mech.custom.assembly_geometry import Worker, freecad_available  # noqa: E402
ok, why = freecad_available()
if not ok:
    print('SKIP solids: %s' % why)
else:
    import tempfile
    w = Worker()
    try:
        specs = {n: p['spec'] for n, p in r['parts'].items()}
        pairs = [('housing low', 'housing high'), ('housing low', 'hub'), ('housing high', 'hub'), ('housing high', 'cap with band'), ('housing low', 'cap with band'), ('housing low', 'shield of the worm wheel'), ('housing high', 'shield of the worm wheel')]
        specs.update({'%s + %s' % q: dict(kind='fuse', base=specs[q[0]], tool=specs[q[1]]) for q in pairs})
        longer = D.hand_drive(None, knobs_json=dict(post_to_mm=39.1))
        specs['longer posts'] = longer['parts']['housing high']['spec']
        with tempfile.TemporaryDirectory() as tmp:
            b = w('build', specs=specs, cache_dir=tmp)
    finally:
        w.close()
    v = {n: q['volume_mm3'] for n, q in b.items()}
    check('every part is one valid solid', all(b[n]['valid'] and b[n]['solids'] == 1 for n in r['parts']), {n: (b[n]['valid'], b[n]['solids']) for n in r['parts']})
    drawn = {'housing low': 13208.2, 'housing high': 11669.0, 'hub': 7299.8, 'finger plate': 7026.4, 'cap with band': 5716.7, 'shield on the forearm': 2660.2, 'shield of the worm wheel': 4580.2}
    check('as large as the parts drawn and checked in the hand, within 0.4 %', all(abs(v[n] / q - 1) < .004 for n, q in drawn.items()), {n: round(v[n], 1) for n in drawn})
    over = {q: round(v[q[0]] + v[q[1]] - v['%s + %s' % q], 2) for q in pairs}
    check('no part stands in another; the cap\'s fork alone pinches the post it snaps on', all(a < .05 for a in over.values()), over)
    check('posts 2 mm longer are four rings of 8 across more, less their holes, which move along', abs(v['longer posts'] - v['housing high'] - 4 * 2 * 3.14159265 * 16) < 1.0, v['longer posts'] - v['housing high'])
print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
