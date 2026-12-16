"""
@module tolerancing.tolerancing_thread_selftest

arc gdt, gdt-2..4: ISO metric threads match every printed limit of IS 14962-2 (the coarse series, both sides); the
designation rules of IS 14962-1 clause 5.2 (no class = 6H / 6g, coarse pitch omitted); dashes refused; the thread fit
on the pitch diameter; mech's features read their tolerances (a key is never read as the feature's own class); a
stack link held to a process capability, and unknown when that capability is.

Run: PYTHONPATH=.:modules python3 -m tolerancing.tolerancing_thread_selftest
"""
import sys
from types import SimpleNamespace as NS

from tolerancing.custom import iso965, iso965_data as T
from tolerancing.custom.tol_checks import capability_tolerance, evaluate_stack, tol_fit_check, tol_stack_check
from tolerancing.custom.tol_feature_checks import resolve, tol_feature_fit, tol_feature_limits
from tolerancing.custom.tol_thread_checks import tol_thread_crosscheck, tol_thread_fit, tol_thread_limits
from tolerancing.tolerancing_seed import SEED_GDT_ANALYSES, TABLES

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


def feat(name, kind, role, key, dims='{}'):
    return NS(name=name, kind=kind, role=role, key=key, dims_json=dims, variant_ref=name.split(':')[0])


print('== threads: tables against the printed limits ==')
x = tol_thread_crosscheck()
check('all %d printed IS 14962-2 coarse limits (M1..M64, 5H/6H and 6h/6g) agree to 3 decimals' % x['printed_checked'],
      x['printed_checked'] == 65 and x['printed_agree'] == 65, x['printed_disagree'][:3])
check('clause 13 formulae agree with %d of %d table values (the standard: rounding "not always" followed)' % (
      x['formula_agree'], x['formula_checked']), x['formula_checked'] > 700 and x['formula_agree'] / x['formula_checked'] > 0.8)
check('coarse pitches agree with IS 14962-2 Table 1 (D1 min = D - 1.082532 P + EI)',
      all(abs((d - v[3]) / 1.082532 - T.COARSE_PITCH[d]) < 0.002 for d, v in T.ISO965_2_INTERNAL.items()))

print('== threads: designation ==')
r = tol_thread_limits(designation='M10', kind='external')
check('M10 with no class = 6g, coarse 1.5: d 9.968 / 9.732, d2 8.994 / 8.862', r['ok'] and r['tolerance_class'] == '6g'
      and r['pitch'] == 1.5 and not r['class_designated'] and r['limits_mm']['d_max'] == 9.968
      and r['limits_mm']['d2_min'] == 8.862, r)
r = tol_thread_limits(designation='M10', kind='internal')
check('M10 internal with no class = 6H: D2 9.026..9.206, D1 8.376..8.676', r['tolerance_class'] == '6H'
      and r['limits_mm']['D2_min'] == 9.026 and r['limits_mm']['D2_max'] == 9.206 and r['limits_mm']['D1_max'] == 8.676)
check('M1.2 with no class = 5H / 6h (clause 5.2)', iso965.limits('M1.2', True)['tolerance_class'] == '5H'
      and iso965.limits('M1.2', False)['tolerance_class'] == '6h')
r = iso965.limits('M10x1.25-5g6g', False)
check('5g6g: pitch grade 5, crest grade 6 (M10x1.25: d2 9.160..9.065, d 9.972..9.760)',
      r['limits_mm']['d2_max'] == 9.160 and r['limits_mm']['d2_min'] == 9.065 and r['limits_mm']['d_min'] == 9.76, r)
check('fine pitch is not coarse', iso965.limits('M10x1.25-6g', False)['coarse'] is False)
check('engagement 9 mm on M6 is group N, 2 mm is S', iso965.engagement_group(6, 1, 9) == 'N'
      and iso965.engagement_group(6, 1, 2) == 'S' and iso965.engagement_group(6, 1, 10) == 'L')
check('6g at group N is first choice medium', iso965.limits('M6-6g', False)['recommended'] == {'quality': 'medium',
                                                                                              'choice': 1})
for des, kind, why in (('M2-6e', False, 'dash'), ('M10-5h', False, 'Table 4'), ('M10-6J', True, 'position'),
                       ('Tr8x2', False, 'not an ISO metric'), ('M400', False, 'coarse pitch'),
                       ('M6-6g', True, 'external')):
    r = iso965.limits(des, kind)
    check('refused: %s (%s)' % (des, r.get('why')), not r['ok'] and why in r.get('why', ''), r)

print('== threads: fits ==')
f = tol_thread_fit(designation='M6-6H/6g')
check('M6 6H/6g: flank clearance 0.026 .. 0.288 mm, preferred H/g', f['ok'] and f['min_clearance_mm'] == 0.026
      and f['max_clearance_mm'] == 0.288 and f['preferred'] and f['verdict'] == 'passes', f)
f = tol_thread_fit(designation='M6-6G/6g')
check('G/g is not a preferred fit (clause 12): said, not failed above M1.4', not f['preferred'] and f['notes']
      and f['verdict'] == 'passes')
f = tol_thread_fit(designation='M1.4-6G/6g')
check('up to M1.4 a G/g fit fails (clause 12 "shall")', f['verdict'] == 'fails', f.get('notes'))
check('M6 does not mate with M8', tol_thread_fit(internal='M6-6H', external='M8-6g')['verdict'] == 'fails')
fr = tol_fit_check(fit='example:clamp-thread-fit')
check('a TolFit of two thread rows is checked on the pitch diameter', fr.get('on') == 'pitch diameter'
      and fr['verdict'] == 'passes' and fr['kind'] == 'clearance', fr)
check('the pin fit still uses sizes', tol_fit_check(fit='example:pin-fit')['verdict'] == 'passes')

print('== mech features read their tolerances ==')
FE = [feat('nut:thread', 'thread', 'female', 'M5x0.8'), feat('screw:thread', 'thread', 'male', 'M5x0.8'),
      feat('brg:bore', 'bore', 'socket', 'bore-8H7', '{"d": 8, "tolerance": "H7"}'),
      feat('rod:shaft', 'shaft', 'male', 'bore-8H7', '{"d": 8}'),
      feat('plate:pilot-bore', 'bore', 'female', 'bore-22H7', '{"d": 22.2}'),
      feat('washer:bore', 'bore', 'socket', 'M5x0.8', '{"d1": 5.3}'),
      feat('lead:thread', 'thread', 'male', 'Tr8x2'), feat('pin:shaft', 'shaft', 'male', '', '{"d": 8}')]
m = NS(objectTables={'MechFeature': {f.name: f for f in FE},
                     'TolSizeTolerance': {'pin-g6': NS(name='pin-g6', feature_ref='pin:shaft', kind='shaft',
                                                       nominal_mm=8.0, tolerance_class='g6', upper_dev_um='',
                                                       lower_dev_um='')}})
R_ = {f.name: resolve(m, f) for f in FE}
check('a female M5x0.8 with no class gets 6H by the standard', R_['nut:thread']['source'] == 'standard'
      and R_['nut:thread']['thread']['tolerance_class'] == '6H')
check('a male M5x0.8 gets 6g', R_['screw:thread']['thread']['tolerance_class'] == '6g')
check('a bore with its own dims tolerance H7: 8.000 .. 8.015', R_['brg:bore']['source'] == 'dims'
      and R_['brg:bore']['size']['max_mm'] == 8.015 and R_['brg:bore']['size']['min_mm'] == 8.0)
check('a shaft keyed bore-8H7 stays unknown (the key is its mate, not its class)',
      R_['rod:shaft']['verdict'] == 'unknown' and R_['rod:shaft']['mates_with'] == '8 H7')
check('a pilot bore keyed bore-22H7 but drawn 22.2 is unknown and says the +0.2',
      R_['plate:pilot-bore']['verdict'] == 'unknown' and '+0.2' in R_['plate:pilot-bore']['why'], R_['plate:pilot-bore'])
check('a clearance hole keyed by its screw: placed in the ISO 273 series (fine), its own class unknown',
      R_['washer:bore']['verdict'] == 'unknown' and R_['washer:bore']['clearance_hole']['series'] == 'fine')
check('a Tr thread takes IS 7008-4 (gdt-7): 7e assumed, said', R_['lead:thread']['verdict'] == 'passes'
      and R_['lead:thread']['trapezoid']['tolerance_class'] == '7e' and 'recommends' in R_['lead:thread']['why'])
check('a TolSizeTolerance row naming the feature wins', R_['pin:shaft']['source'] == 'row'
      and R_['pin:shaft']['verdict'] == 'passes')
ff = tol_feature_fit(m, 'nut:thread', 'screw:thread')
check('nut on screw: M5 6H/6g flank clearance from 0.024 mm', ff['ok'] and ff['min_clearance_mm'] == 0.024, ff)
ff = tol_feature_fit(m, 'brg:bore', 'pin:shaft')
check('8 H7 bore on the 8 g6 pin: clearance 0.005 .. 0.029', ff['ok'] and ff['min_clearance_mm'] == 0.005
      and ff['max_clearance_mm'] == 0.029, ff)
check('bore on a shaft with no class: unknown, naming it', tol_feature_fit(m, 'brg:bore', 'rod:shaft')['verdict'] ==
      'unknown')
check('no MechFeature table and no mech: unknown',
      tol_feature_limits(NS(objectTables={'MechFeature': {}}))['verdict'] == 'unknown')
try:
    import mech.mech_catalog_seed  # noqa: F401
    allf = tol_feature_limits(limit=0)
    check('the mech catalog: %d thread / bore / shaft features, none crashes, nothing read from a key (%s)' % (
        allf['features'], allf['counts']), allf['features'] > 500 and not any(k.endswith(':key') for k in allf['counts']))
except ImportError:
    print('SKIP: mech not present')

print('== stacks held to a process ==')
t, src = capability_tolerance(None, 'process:resin-print')
check('resin capability: 0.05 mm cited (mech ManufacturingLimit)', t == 0.05 and 'cited' in src, src)
t, src = capability_tolerance(None, 'process:fdm-print-bladed')
check('bladed FDM: undetermined -> None', t is None and 'undetermined' in src)
st = tol_stack_check(stack='axf-v1909-n50-2ph:gap-pair')
check('the v1909 gap pair at FDM (0.20 high end): 2.0 +/- 0.4 mm worst case', st['ok']
      and abs(st['worst_min_mm'] - 1.6) < 1e-9 and abs(st['worst_max_mm'] - 2.4) < 1e-9, st)
ev = evaluate_stack(None, 'axf-v1909-n50-2ph:gap-pair', {'process:fdm-print': (None, 'unknown here')})
check('a capability override of None makes the stack unknown', ev['verdict'] == 'unknown' and 'unknown here' in ev['why'])
m2 = NS(objectTables={'TolProcessCapability': {'k': NS(name='k', process='process:fdm-print', plus_minus_mm=0.1,
                                                        basis='knob')}})
check('a knob capability row is not a number to stack on', capability_tolerance(m2, 'process:fdm-print')[0] is None)

print('== seed ==')
check('thread rows designate ISO metric threads and resolve', all(tol_thread_limits(thread=r['name'])['ok']
                                                                  for r in TABLES['TolThreadTolerance']))
check('every new analysis callable imports', all(__import__(a['callable_ref'].split(':')[0], fromlist=['x']) and
                                                 hasattr(sys.modules[a['callable_ref'].split(':')[0]],
                                                         a['callable_ref'].split(':')[1]) for a in SEED_GDT_ANALYSES))
check('the thread sources carry a full sha256', all(len(s['sha256']) == 64 for s in TABLES['TolSource']
                                                   if '14962' in s['name'] or '4218' in s['name']))

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
