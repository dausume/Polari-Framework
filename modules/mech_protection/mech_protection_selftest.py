"""
@module mech_protection.mech_protection_selftest

arc mpr: the seeded guard kinds are well formed, and the guard, load-path and shear-pin checks give the verdicts the
data implies (hand-computed fixtures; every value here is a stated test input, not material data).

Run: PYTHONPATH=.:modules python3 -m mech_protection.mech_protection_selftest
"""
import importlib
import json
import math
import sys
from types import SimpleNamespace

from mech_protection.custom.guard_checks import guard_check, path_check, shear_pin_size
from mech_protection.mech_protection_seed import (MECH_PROTECTION_SEED_PAIRS, SEED_GUARD_KINDS, SEED_MPR_ANALYSES,
                                                  SEED_MPR_SOLUTIONS)
from mech_protection.objects.protection._shared import DETECTIONS, RESETS, TRIPS_ON

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


print('== seed rows ==')
check('names unique per class', all(len(rows) == len({r['name'] for r in rows}) for _, _, rows in MECH_PROTECTION_SEED_PAIRS))
check('14 guard kinds, each with a known trip quantity, reset and detections',
      len(SEED_GUARD_KINDS) == 14 and all(k['trips_on'] in TRIPS_ON and k['reset'] in RESETS
                                          and set(json.loads(k['detections_json'])) <= set(DETECTIONS) for k in SEED_GUARD_KINDS))
check('no kind carries a trip number (values belong to guards and their tests)',
      not [k['name'] for k in SEED_GUARD_KINDS if any(ch.isdigit() for ch in k['description'])])
check('shear pin and crush fuse are sacrificial and cannot rely on "inherent" detection',
      all(k['reset'] == 'replace' and 'inherent' not in json.loads(k['detections_json'])
          for k in SEED_GUARD_KINDS if k['name'] in ('guard-kind:shear-pin', 'guard-kind:crush-fuse')))
from firmwarefaults.custom.taxonomy import SEED_TECHNIQUES  # noqa: E402
_tech = {t['name'] for t in SEED_TECHNIQUES}
check('every firmware technique a kind names is a firmwarefaults Technique row',
      all(set(json.loads(k['firmware_techniques_json'])) <= _tech for k in SEED_GUARD_KINDS))
check('one solution per analysis; callables resolve and are read-only',
      len(SEED_MPR_ANALYSES) == len(SEED_MPR_SOLUTIONS) == 3
      and all(getattr(getattr(importlib.import_module(a['callable_ref'].split(':')[0]), a['callable_ref'].split(':')[1]),
                      '_polari_read_only', True) for a in SEED_MPR_ANALYSES))


def ns(rows):
    return {r['name']: SimpleNamespace(**r) for r in rows}


def guard(name, kind, **kw):
    d = dict(name=name, machine='press', kind_ref='guard-kind:' + kind, load_path='press:platen-force', fault='',
             unit='N', trip_low=0.0, trip_high=0.0, trip_source='fixture', path_factor=0.0, normal_max=2000.0,
             margin=1.5, protected_member='platen guide', protected_capacity=12000.0, event_energy_J=0.0,
             stroke_mm=0.0, detection='none', coded_resistance_ohm=0.0, in_enable_loop=False, detection_note='',
             unit_ref='', sizing_json='{}', state='intact', inspected_on='')
    d.update(kw)
    return d


CUR = guard('guard:press:current', 'motor-current-limit', unit='A', trip_low=4.0, trip_high=4.5, path_factor=1000.0,
            normal_max=2.0, detection='motion-mismatch')
FUSE = guard('guard:press:fuse', 'crush-fuse', trip_low=6000.0, trip_high=7000.0, event_energy_J=50.0, stroke_mm=20.0,
             detection='break-wire', coded_resistance_ohm=4700.0, in_enable_loop=True)


def M(*guards, extra=None):
    t = {'MechFaultGuard': ns(list(guards))}
    t.update(extra or {})
    return SimpleNamespace(idList=[], objectTables=t)


print('== guard check ==')
g = guard_check(M(FUSE), 'guard:press:fuse')
check('crush fuse: 6000 >= 1.5 x 2000, 7000 < 12000, 6000 N x 20 mm = 120 J >= 50 J, coded break-wire in the loop, '
      'intact -> passes', g['verdict'] == 'passes' and g['checks']['energy']['absorbs_J'] == 120.0, g['checks'])


def G(base, **kw):
    z = dict(base, **kw)
    return guard_check(M(z), z['name'])


check('crush fuse with no detection -> refused', G(FUSE, detection='none')['checks']['detection']['verdict'] == 'refused')
check('crush fuse with "inherent" detection -> refused (a spent fuse does not stop the drive)',
      G(FUSE, detection='inherent')['checks']['detection']['verdict'] == 'refused')
check('break-wire without a coded resistance -> fails', G(FUSE, coded_resistance_ohm=0.0)['checks']['detection']['verdict'] == 'fails')
check('break-wire outside the hardware enable loop -> fails', G(FUSE, in_enable_loop=False)['checks']['detection']['verdict'] == 'fails')
check('geometry lock with a note -> passes; without -> fails',
      G(FUSE, detection='geometry-lock', detection_note='short fuse never reaches the closed-height switch')['checks']['detection']['verdict'] == 'passes'
      and G(FUSE, detection='geometry-lock')['checks']['detection']['verdict'] == 'fails')
check('tripped -> fails (replace before running)', G(FUSE, state='tripped')['checks']['state']['verdict'] == 'fails')
check('normal 5000 x 1.5 = 7500 > 6000 -> would trip in normal running, fails', G(FUSE, normal_max=5000.0)['checks']['no_trip']['verdict'] == 'fails')
check('capacity 6500 < trip high 7000 -> member goes first, fails', G(FUSE, protected_capacity=6500.0)['checks']['protects']['verdict'] == 'fails')
check('fault 150 J > 120 J -> bottoms out, fails', G(FUSE, event_energy_J=150.0)['checks']['energy']['verdict'] == 'fails')
check('no trip source -> unknown', G(FUSE, trip_source='')['checks']['trip_band']['verdict'] == 'unknown')
c = guard_check(M(CUR), 'guard:press:current')
check('current limit: 4.5 A x 1000 N/A = 4500 N < 12000 passes; motion-mismatch detection is firmware -> needs-check',
      c['checks']['protects']['trip_high_path'] == 4500.0 and c['checks']['detection']['verdict'] == 'needs-check'
      and 'watchdog' in c['checks']['detection']['firmware_techniques'], c['checks'])
BRK = guard('guard:press:breaker', 'circuit-breaker', unit='A', trip_low=10.0, trip_high=13.0, path_factor=0.0,
            normal_max=5.0, margin=1.5, protected_capacity=20.0, detection='inherent')
check('breaker with inherent detection -> passes (it opens the circuit and stays open)',
      guard_check(M(BRK), 'guard:press:breaker')['checks']['detection']['verdict'] == 'passes')
RV = guard('guard:press:relief', 'relief-valve', unit='MPa', trip_low=20.0, trip_high=21.0, normal_max=12.0,
           protected_capacity=30.0, detection='inherent')
check('relief valve, auto-resetting with inherent detection only -> needs-check (repeated trips unseen)',
      guard_check(M(RV), 'guard:press:relief')['checks']['detection']['verdict'] == 'needs-check')
check('shear pin cannot use "inherent" -> refused',
      G(FUSE, name='guard:press:pin', kind_ref='guard-kind:shear-pin', detection='inherent')['checks']['detection']['verdict'] == 'refused')
check('contact not in the enable loop -> fails',
      G(BRK, detection='contact')['checks']['detection']['verdict'] == 'fails')

print('== load path ==')
p = path_check(M(CUR, FUSE), 'press:platen-force')
check('current limit 4000-4500 N, then fuse 6000-7000 N: order certain, below 12000, above 3000, resettable first',
      p['verdict'] == 'passes' and p['checks']['order']['order'] == ['guard:press:current', 'guard:press:fuse'], p['checks'])
check('fuse band 4200-5000 overlaps the current limit -> order needs-check',
      path_check(M(CUR, dict(FUSE, trip_low=4200.0, trip_high=5000.0)), 'press:platen-force')['checks']['order']['verdict'] == 'needs-check')
check('current limit set above the fuse (8000-9000 N): the sacrificial fuse goes first -> needs-check',
      path_check(M(dict(CUR, trip_low=8.0, trip_high=9.0), FUSE), 'press:platen-force')['checks']['resettable_first']['verdict'] == 'needs-check')
check('a guard in another unit with no path factor -> unknown',
      path_check(M(dict(CUR, path_factor=0.0), FUSE), 'press:platen-force')['verdict'] == 'unknown')
check('highest trip 7000 above capacity 6800 -> fails',
      path_check(M(CUR, dict(FUSE, protected_capacity=6800.0)), 'press:platen-force')['checks']['below_capacity']['verdict'] == 'fails')

print('== shear pin ==')
s = shear_pin_size(None, tau_u_MPa=300.0, tau_source='fixture', diameter_mm=4.0, planes=2, radius_mm=20.0)
_F = 2 * math.pi * 4.0 ** 2 / 4 * 300.0
check('d 4 mm, double shear, tau 300 MPa: F = 2 (pi 16 / 4) 300 = %.1f N, T at 20 mm = %.3f N m; nominal -> needs-check'
      % (_F, _F * 0.02), abs(s['trip_force_N'] - _F) < 1e-3 and abs(s['trip_torque_Nm'] - _F * 0.02) < 1e-5
      and s['verdict'] == 'needs-check', s)
inv = shear_pin_size(None, tau_u_MPa=300.0, tau_source='fixture', planes=2, radius_mm=20.0, target_torque_Nm=_F * 0.02)
check('inverse: the diameter for that torque is 4 mm', abs(inv['diameter_mm'] - 4.0) < 1e-6, inv)
check('3 shear planes -> unknown', shear_pin_size(None, tau_u_MPa=300.0, diameter_mm=4.0, planes=3)['verdict'] == 'unknown')
check('tau stated without a source is flagged', 'without a source' in shear_pin_size(None, tau_u_MPa=300.0, diameter_mm=4.0, planes=1)['why'])
check('a material with no shearStrength row -> unknown',
      shear_pin_size(SimpleNamespace(idList=[], objectTables={}), material_ref='no-such-material', diameter_mm=4.0, planes=1)['verdict'] == 'unknown')

print('== folded crush fuse unit (material_origami) ==')
_U = dict(name='unit:tight', display_name='', role='crush-fuse', sheet_refs_json='["sheet:t"]')
_S = dict(name='sheet:t', display_name='', sheet_kind='plywood', material_key='plywood-birch', material_ref='', temper='pf-bonded',
          thickness_mm=3.0, grain_dir_json='[]', outline_shape_ref='', cut_route_refs_json='[]', fold_json='{}')


def _fl(r):
    return dict(name='fl:t', sheet_ref='sheet:t', polyline_json='[[0, 0], [100, 0]]', assignment='V', fold_angle_deg=90.0,
                inside_radius_mm=r, line_pattern_ref='line-kerf-dense-linear', pattern_params_json='{}', bridge_fraction=1.0,
                fold_order=1, overbend_deg=0.0, relief_json='[]', route='machine')


for r, want in ((60.0, 'passes'), (40.0, 'fails')):
    z = dict(FUSE, unit_ref='unit:tight')
    out = guard_check(M(z, extra={'OrigamiUnit': ns([_U]), 'OrigamiSheet': ns([_S]), 'OrigamiFoldLine': ns([_fl(r)])}), z['name'])
    check('fuse unit with a %g mm kerf fold in 3 mm birch (min 50 mm) -> unit folds %s' % (r, want),
          out['checks']['unit_folds']['verdict'] == want, out['checks'].get('unit_folds'))

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
