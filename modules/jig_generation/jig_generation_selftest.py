"""
@module jig_generation.jig_generation_selftest

arc jgn: the seeded rows are well formed; migration step 1 holds (rows == mech.custom.assembly_jigs, hashes equal);
coverage names every missing hand / machine route; the fold-clamp-leaf generator gives a stable hash, its hand and
machine demands from the origami fold model, and (when FreeCAD is present) four valid single solids whose volumes
match the hand calculation. Also runs the fold-jig solution through the solution graph with blank params.

Run: PYTHONPATH=.:modules python3 -m jig_generation.jig_generation_selftest
"""
import json
import math
import sys
from types import SimpleNamespace

from jig_generation.custom.fold_jig import fold_clamp_leaf
from jig_generation.custom.jig_checks import coverage, knob_parity, knob_set, registry
from jig_generation.jig_generation_seed import (FOLD_LEAF, JIG_GENERATION_SEED_PAIRS, SEED_JGN_ANALYSES,
                                                SEED_JGN_SOLUTIONS, tables)
from jig_generation.objects.jig._shared import BUILD_STATUSES, STAGES

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


T = tables()
print('== seed rows ==')
check('names unique per class', all(len(r) == len({x['name'] for x in r}) for _, _, r in JIG_GENERATION_SEED_PAIRS))
fams = {f['name'] for f in T['JigFamily']}
check('families have known stages', all(f['stage'] in STAGES for f in T['JigFamily']))
check('strategies point at families, known build status, a basis', all(s['family_ref'] in fams and s['build_status']
                                                                         in BUILD_STATUSES and s['basis'] for s in T['JigStrategy']))
ks = {k['name'] for k in T['JigKnobSet']}
check('knob-set refs resolve', all(not s['knob_set_ref'] or s['knob_set_ref'] in ks for s in T['JigStrategy']))
check('a built / designed strategy names its generator', all(s['generator'] for s in T['JigStrategy']
                                                              if s['build_status'] in ('built', 'designed')))
check('one solution per analysis', len(SEED_JGN_ANALYSES) == len(SEED_JGN_SOLUTIONS) == 3)

print('== migration step 1: rows equal mech.custom.assembly_jigs ==')
from mech.custom import assembly_jigs as aj
p = knob_parity()
check('JIG / FENCE / PIN / SADDLE / PEG rows equal the code, and their design hashes too', all(
    r['equal'] and r['hash_equal'] for r in p['knob_sets']), p['knob_sets'])
check('REGISTRY rebuilt from the rows equals the code, in order', p['registry_equal'])
check('registry(stage=fasten) is the code\'s fasten list in order', [e['id'] for e in registry(None, 'fasten')]
      == [e['id'] for e in aj.REGISTRY if e['stage'] == 'fasten'])
check('a missing knob set falls back to the code dict', knob_set(None, 'NOPE', aj.VERSION, fallback={'a': 1}) ==
      ({'a': 1}, 'code fallback'))
live = SimpleNamespace(objectTables={'JigKnobSet': {'x': SimpleNamespace(name='knobs:JIG@x', set_name='JIG', version=aj.VERSION,
                                                                         knobs_json=json.dumps(dict(aj.JIG, clearance_mm=0.4)))}})
p2 = knob_parity(live)
check('an edited live knob row is detected (not equal, hash differs)', not next(r for r in p2['knob_sets'] if r['set'] == 'JIG')['hash_equal'])

print('== coverage (D-plw-12) ==')
c = coverage()
check('every family listed', len(c['families']) == len(T['JigFamily']))
check('existing bench jigs have no machine route: named as gaps', 'jig:beam-jig-go-no-go: machine route' in c['gaps']
      and 'jig:through-hole-pin: machine route' in c['gaps'])
check('the friction fallback is not reported as a missing jig', not [g for g in c['gaps'] if g.startswith('jig:friction')])
check('the fold family has a usable (designed) strategy', next(f for f in c['families'] if f['family'] == 'jig-family:fold')['has_usable'])

print('== fold-clamp-leaf ==')
args = dict(material_key='steel-dc01', temper='annealed', thickness_mm=1.5, fold_width_mm=300, inside_radius_mm=1.0,
            flange_mm=40, lever_m=0.5)
r = fold_clamp_leaf(None, **args)
check('design named by hash, stable across calls', r['design'].startswith('jig:') and fold_clamp_leaf(None, **args)['design'] == r['design'])
check('a different radius gives a different design', fold_clamp_leaf(None, **dict(args, inside_radius_mm=2.0))['design'] != r['design'])
hand = next(v for v in r['variants'] if v['route'] == 'hand')
mach = next(v for v in r['variants'] if v['route'] == 'machine')
M = 1.5 * (300 * 1.5 ** 2 / 4) * 300 * 1.0 / 1000.0
check('machine demand = fold torque 1.5 m b = %.2f N m' % M, abs(mach['demand']['torque_Nm'] - round(M, 2)) < 0.01, mach)
check('hand demand = torque / 0.5 m lever, within 200 N', abs(hand['demand']['force_N'] - round(M / 0.5, 1)) < 0.11
      and hand['within_limit'] == 'yes', hand)
r2 = fold_clamp_leaf(None, **dict(args, thickness_mm=2.5))
check('2.5 mm steel by hand exceeds 200 N: hand variant "no", machine variant still offered',
      next(v for v in r2['variants'] if v['route'] == 'hand')['within_limit'] == 'no' and len(r2['variants']) == 2)
check('leaf grows to fit a long flange', fold_clamp_leaf(None, **dict(args, flange_mm=100))['design_json']['leaf_w_mm'] == 105)
check('nose radius never below the knob minimum', fold_clamp_leaf(None, **dict(args, inside_radius_mm=0.0))
      ['design_json']['nose_radius_mm'] == FOLD_LEAF['nose_r_min_mm'])
check('jig stiffness named as not covered', any('stiffness' in x for x in r['not_covered']))
check('missing inputs -> error, not a design', not fold_clamp_leaf(None, material_key='steel-dc01')['ok'])

print('== mounting: clamps to a bench or bolts to a stand (Dustin 2026-12-10) ==')
mt = r['mounting']
check('default mount: bench edge + clamp on the lands', mt['support'] == 'support:bench-edge' and mt['mount'] == 'mount:clamp-edge')
check('force per clamp = M / (2 x 0.040 m) = %.0f N' % (M / 0.08), abs(mt['hold']['force_per_point_N'] - round(M / 0.08, 1)) < 0.2, mt['hold'])
check('no clamp rating held -> unknown (part-scoped data only)', mt['hold']['verdict'] == 'unknown')
check('footprint includes the two 60 mm lands: 450 x 80 mm', r['design_json']['base_footprint_mm'] == [450.0, 80.0])
check('a support that offers no clamp edge fails the mount', fold_clamp_leaf(None, **dict(args, support='support:roller-stand'))
      ['mounting']['verdict'] == 'fails')
rated = SimpleNamespace(objectTables={
    'JigMountInterface': {'m': SimpleNamespace(name='mount:clamp-edge', clamp_rating_N=1200.0, clamp_rating_source='clamp datasheet')},
    'JigWorkSupport': {'s': SimpleNamespace(name='support:bench-edge', mount_refs_json='["mount:clamp-edge"]',
                                            top_size_json='{"x_mm": 1200, "y_mm": 600}')}})
mt2 = fold_clamp_leaf(rated, **args)['mounting']
check('with a part-scoped clamp rating (1200 N) and a stated top: hold passes, fit passes',
      mt2['hold']['verdict'] == 'passes' and mt2['fit']['verdict'] == 'passes' and mt2['verdict'] == 'passes', mt2)
check('supports grouped with the jigs: work-support family and its strategies seeded',
      any(f['name'] == 'jig-family:work-support' for f in T['JigFamily'])
      and sum(1 for st in T['JigStrategy'] if st['family_ref'] == 'jig-family:work-support') == 3)

print('== through the solution graph ==')
from polariNoCode import graph_builder as gb
mgr = SimpleNamespace(idList=[], objectTables={'AnalysisDefinition': {a['name']: SimpleNamespace(**a) for a in SEED_JGN_ANALYSES}})
sol = next(s for s in SEED_JGN_SOLUTIONS if s['name'] == 'jgn-run-fold-clamp-leaf')
ret = gb.execute(json.loads(sol['definition']), manager=mgr, params=dict(args, lever_m=None)).final_return_value
check('blank lever / fold_line / line_pattern: design made with the 0.5 m default lever', ret.get('ok') and
      next(v for v in ret['variants'] if v['route'] == 'hand')['drive']['lever_m'] == 0.5, ret.get('error'))

print('== FreeCAD solids ==')
from mech.custom.assembly_geometry import Worker, freecad_available
ok, why = freecad_available()
if not ok:
    print('SKIP: %s' % why)
else:
    w = Worker()
    try:
        exp = dict(base=450 * 80 * 12 - 2 * math.pi * 4.25 ** 2 * 12, leaf=330 * 60 * 12, lever=30 * (500 - 60) * 12,
                   clamp=330 * 39 * 12 + math.pi * 1.0 ** 2 / 2 * 330)
        for part, v in r['parts'].items():
            s = w('spec_solid', spec=v['spec'])
            check('%s: one valid solid, volume %.0f mm3' % (part, exp[part]), s['valid'] and s['solids'] == 1
                  and abs(s['volume_mm3'] - exp[part]) < 1.0, s)
    finally:
        w.close()

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
