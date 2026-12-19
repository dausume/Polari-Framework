"""
@module tolerancing.tolerancing_position_selftest

arc gdt, gdt-10: position zones worked out from the fit, and the simulation that tests them.

Run: PYTHONPATH=.:modules python3 -m tolerancing.tolerancing_position_selftest
"""
import math
import sys
from types import SimpleNamespace as NS

from tolerancing.custom import tol_position_checks as Q
from tolerancing.custom.tol_checks import tol_frame_check
from tolerancing.custom.tol_pairing_checks import tol_definition_pairing
from tolerancing.tolerancing_seed import SEED_GDT10_DATUMS, SEED_GDT10_FRAMES, SEED_GDT_ANALYSES, TABLES

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('PASS' if cond else 'FAIL') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


def mgr(hole_dims='{"d": 5.5, "tolerance": "H13"}'):
    feats = {'h': NS(name='p:hole', variant_ref='p', kind='bore', role='socket', key='M5x0.8', dims_json=hole_dims),
             'h2': NS(name='q:hole', variant_ref='q', kind='bore', role='socket', key='M5x0.8',
                      dims_json='{"d": 5.5, "tolerance": "H13"}'),
             't': NS(name='q:thread', variant_ref='q', kind='thread', role='female', key='M5x0.8',
                     dims_json='{"d": 5, "pitch": 0.8}'),
             't4': NS(name='q:thread4', variant_ref='q', kind='thread', role='female', key='M4x0.7',
                      dims_json='{"d": 4, "pitch": 0.7}')}
    return NS(objectTables={'MechFeature': feats, 'MechPartFamily': {}, 'MechPartVariant': {},
                            'TolGeneralTolerance': {}, 'TolSizeTolerance': {}, 'TolThreadTolerance': {},
                            'TolProcessCapability': {}, 'TolDatum': {}, 'TolFeatureControl': {}})


print('== derivation (synthetic: a 5.5 H13 hole for an M5 screw) ==')
M = mgr()
fx = Q.tol_position_from_fit(M, hole='p:hole', mate='q:thread')
check('fixed joint: 5.5 H13 smallest 5.5 - M5 6g largest 4.976 = 0.524 mm, shared 0.262 / 0.262',
      fx['ok'] and abs(fx['budget_mm'] - 0.524) < 1e-9 and fx['zones_mm'] == {'p:hole': 0.262, 'q:thread': 0.262},
      str(fx.get('zones_mm')))
fl = Q.tol_position_from_fit(M, hole='p:hole', mate='q:hole', joint='floating')
check('floating joint: each hole keeps its whole budget 0.524 mm',
      fl['zones_mm'] == {'p:hole': 0.524, 'q:hole': 0.524})
check('the split is a knob: a hole share of 0.75 gives 0.393 / 0.131 and the sum is unchanged',
      Q.tol_position_from_fit(M, hole='p:hole', mate='q:thread', hole_share='0.75')['zones_mm'] == {
          'p:hole': 0.393, 'q:thread': 0.131})
check('a hole with no limits of its own gives no zone: unknown, nothing invented',
      Q.tol_position_from_fit(mgr('{"d": 5.5}'), hole='p:hole', mate='q:thread')['verdict'] == 'unknown')
check('a hole smaller than its screw fails; a thread of another size and a non-hole are refused',
      Q.tol_position_from_fit(mgr('{"d": 4.9, "tolerance": "H13"}'), hole='p:hole', mate='q:thread')['verdict'] ==
      'fails' and Q.tol_position_from_fit(M, hole='p:hole', mate='q:thread4')['verdict'] == 'refused'
      and Q.tol_position_from_fit(M, hole='q:thread')['verdict'] == 'unknown')
check('process check: H13 on 5.5 mm is 0 .. +0.18, so +/- 0.09: needs 2 sqrt(2) x 0.09 = 0.255 mm, the 0.262 zone holds',
      abs(fx['process']['zone_needed_mm'] - round(2 * math.sqrt(2) * 0.09, 6)) < 1e-9 and fx['process']['holds'])

print('== simulation ==')
s = Q.tol_position_sim(M, hole='p:hole', mate='q:thread', samples='5000')
check('inside the zones every assembly of 4 screws fits and the worst corner is exactly touching (margin 0)',
      s['verdict'] == 'passes' and s['inside_zones']['failures'] == 0
      and abs(s['inside_zones']['worst_corner_margin_mm']) < 1e-9 and s['inside_zones']['worst_margin_mm'] >= 0)
check('at 1.5 x the zones the corner interferes by a quarter of the budget and random assemblies fail: the zone is '
      'the edge', abs(s['stressed']['worst_corner_margin_mm'] + 0.524 / 4) < 1e-9 and s['stressed']['failures'] > 0,
      str(s['stressed']))
s2 = Q.tol_position_sim(M, hole='p:hole', mate='q:thread', samples='5000')
check('same seed, same result; another seed still has no failure inside the zones',
      s2['stressed'] == s['stressed'] and Q.tol_position_sim(M, hole='p:hole', mate='q:thread', samples='5000',
                                                              seed='7')['inside_zones']['failures'] == 0)
check('the result is labelled simulated and says what it leaves out',
      s['evidence'] == 'simulated' and any('tilt' in x for x in s['not_modelled']))
f = Q.tol_position_sim(M, hole='p:hole', mate='q:hole', joint='floating', samples='5000')
check('floating joint simulates the same way', f['verdict'] == 'passes' and f['inside_zones']['failures'] == 0
      and f['stressed']['failures'] > 0)
check('an underivable joint is not simulated',
      Q.tol_position_sim(mgr('{"d": 5.5}'), hole='p:hole')['simulated'] is False)

print('== seeded motor plates ==')
if SEED_GDT10_FRAMES:
    check('%d frames and %d datums generated for the printed motor plates; each frame equals the derivation' % (
        len(SEED_GDT10_FRAMES), len(SEED_GDT10_DATUMS)), all(
            float(r['zone_mm']) == Q.derive(None, r['feature_ref'])['zones_mm'][r['feature_ref']]
            for r in SEED_GDT10_FRAMES))
    check('every generated frame is well formed and checks (zone stated, datums A and B resolve)',
          all(tol_frame_check(None, r['name'])['verdict'] == 'passes' for r in SEED_GDT10_FRAMES),
          str([tol_frame_check(None, r['name'])['problems'] for r in SEED_GDT10_FRAMES[:1]]))
    one = SEED_GDT10_FRAMES[0]['feature_ref']
    sim = Q.tol_position_sim(None, hole=one, samples='4000')
    check('a seeded plate joint (%s): no failure inside its zone, failures past it' % one,
          sim['verdict'] == 'passes', sim.get('why'))
    tight = [r['feature_ref'] for r in SEED_GDT10_FRAMES if not Q.derive(None, r['feature_ref'])['process']['holds']]
    check('finding kept, not hidden: on %d of %d plate holes the derived zone is smaller than the declared print '
          'tolerance can stray (the frame note says so)' % (len(tight), len(SEED_GDT10_FRAMES)),
          all('too small for how it is made' in r['notes'] for r in SEED_GDT10_FRAMES if r['feature_ref'] in tight))
    pr = tol_definition_pairing(None, variant=one.split(':')[0])['parts'][0]
    check('the plate now has datums A, B and passing frames in its pairing report',
          pr['datums'] == ['A', 'B'] and pr['frames']['total'] >= 1 and pr['frames']['passing'] == pr['frames']['total'],
          str(pr['frames']))
else:
    print('SKIP: mech not present')
print('== estimate (gdt-11) ==')
from tolerancing.custom.tol_checks import capability_tolerance  # noqa: E402
from tolerancing.tolerancing_seed import SEED_GDT11_CAPABILITIES  # noqa: E402
cap = SEED_GDT11_CAPABILITIES[0]
check('the position accuracy row is a knob that says it is an estimate, neither measured nor cited',
      cap['basis'] == 'knob' and 'ESTIMATE' in cap['display_name'] and 'not measured' in cap['evidence_ref'])
check('a knob is never applied: capability_tolerance does not hand the estimate to any check',
      capability_tolerance(None, cap['name'])[0] is None and capability_tolerance(None, 'process:fdm-print')[0] == 0.2,
      str(capability_tolerance(None, cap['name'])))
e = Q.tol_position_estimate(M, hole='p:hole', position_pm_mm='0.1', samples='4000')
check('estimate on the synthetic 5.5 H13 hole: evidence estimate, verdict unknown, as-drawn plus three IS 1821 '
      'series', e['ok'] and e['evidence'] == 'estimate' and e['verdict'] == 'unknown' and len(e['cases']) == 4
      and e['cases'][0]['case'] == 'as drawn', str(e.get('why')))
check('series holes are the standard ones: M5 fine 5.3 H12, medium 5.5 H13, coarse 5.8 H14',
      [(c['hole_min_mm'], c['hole_max_mm']) for c in e['cases'][1:]] == [(5.3, 5.42), (5.5, 5.68), (5.8, 6.1)],
      str([(c['hole_min_mm'], c['hole_max_mm']) for c in e['cases'][1:]]))
check('a larger series never fits worse, and a zero position error fits every time',
      e['cases'][1]['fit_fraction'] <= e['cases'][2]['fit_fraction'] <= e['cases'][3]['fit_fraction']
      and all(c['fit_fraction'] == 1.0 for c in Q.tol_position_estimate(
          M, hole='p:hole', position_pm_mm='0', samples='2000')['cases']))
check('no estimate held and none given: unknown; a thread is refused',
      Q.tol_position_estimate(M, hole='p:hole')['verdict'] == 'unknown'
      and Q.tol_position_estimate(M, hole='q:thread', position_pm_mm='0.1')['verdict'] == 'refused')
if SEED_GDT10_FRAMES:
    e17 = Q.tol_position_estimate(None, hole='motor-plate-nema-17:motor-hole:0', samples='4000')
    check('NEMA 17 plate with the seeded estimate: reads the knob row and suggests a standard series',
          e17['position_estimate']['plus_minus_mm'] == 0.1 and e17['position_estimate']['basis'] == 'knob'
          and (e17['suggestion'] or '').startswith('IS 1821'), str(e17.get('suggestion')))
check('both analyses are seeded and the generated rows are in the tables',
      {'gdt-position-from-fit', 'gdt-position-sim', 'gdt-position-estimate'} <= {a['name'] for a in SEED_GDT_ANALYSES}
      and all(r in TABLES['TolFeatureControl'] for r in SEED_GDT10_FRAMES))
from tolerancing.custom import estimate_basis as _EB  # noqa: E402
_pe = e['based_on']
check('the hole-position estimate states what it was based on: no document (the value was given with the request), '
      'its assumptions, why it is a guess, and that a measured coupon row replaces it',
      not _EB.complete(_pe) and _pe['document'].startswith('no document: given with the request')
      and _pe['source'] == '' and 'coupon' in _pe['replace_with'] and any('guess' in w for w in _pe['why_estimate'])
      and len(_pe['assumptions']) == 3, str(_pe))
_ps = [f['name'] for f in __import__('mech.mech_catalog_seed', fromlist=['x']).SEED_FEATURES
       if f['name'].startswith('motor-plate-nema') and 'hole' in f['name']][:1]
_pk = Q.tol_position_estimate(None, hole=_ps[0]) if _ps else {}
check('from the seeded knob row it names that row as its source',
      _pk.get('ok') and _pk['based_on']['source'] == Q.POSITION_CAPABILITY
      and 'TolProcessCapability' in _pk['based_on']['document'], str(_pk.get('based_on') or _pk.get('why')))

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
