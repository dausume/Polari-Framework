"""
@module mech_screw.mech_screw_selftest

arc msr: seeded rows well formed (bases, sources, refs resolve), geometry matches the cited relations, and the axis
check gives the verdicts the data implies - including matching mech's existing TR8x8 efficiency (0.661) and refusing
to pass anything that needs a part-scoped rating it does not have (D-msr-2).

Run: PYTHONPATH=.:modules python3 -m mech_screw.mech_screw_selftest
"""
import math
import sys
from types import SimpleNamespace

from mech_screw.custom.screw_checks import _eq, basis_register, screw_axis_check, thread_geometry
from mech_screw.mech_screw_seed import (MECH_SCREW_SEED_PAIRS, SEED_END_FIXITIES, SEED_MSR_ANALYSES,
                                        SEED_MSR_SOLUTIONS, SEED_NUT_MECHANISMS, SEED_NUTS, SEED_SHAFTS,
                                        SEED_THREAD_FORMS, SEED_THREAD_SIZES)
from mech_screw.objects.screw._shared import (BASIS_KINDS, BASIS_STATUSES, MECHANISM_CATEGORIES, NUT_KINDS,
                                              THREAD_FORM_KINDS)

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


print('== seed rows ==')
check('names unique per class', all(len(r) == len({x['name'] for x in r}) for _, _, r in MECH_SCREW_SEED_PAIRS))
based = SEED_THREAD_FORMS + SEED_NUT_MECHANISMS + SEED_NUTS
bad = [r['name'] for r in based if not (r['basis_kind'] in BASIS_KINDS and r['basis_status'] in BASIS_STATUSES
                                        and r['basis_ref'] and r['basis_note'] and r['source'] and r['status_checked_on'])]
check('every form, mechanism and nut has a basis kind, reference, note, source and checked date', not bad, bad)
check('every patent basis names a US patent', all('US' in r['basis_ref'] for r in based if r['basis_kind'] == 'expired-patent'))
check('no NC / ND licence', not [r['name'] for r in based if any(x in r['licence'].upper() for x in ('-NC', '-ND'))])
check('vocabularies', all(f['kind'] in THREAD_FORM_KINDS for f in SEED_THREAD_FORMS)
      and all(m['category'] in MECHANISM_CATEGORIES for m in SEED_NUT_MECHANISMS)
      and all(n['nut_kind'] in NUT_KINDS for n in SEED_NUTS))
forms = {f['name'] for f in SEED_THREAD_FORMS}
sizes = {s['name'] for s in SEED_THREAD_SIZES}
mechs = {m['name'] for m in SEED_NUT_MECHANISMS}
check('sizes point at forms; lead = starts x pitch', all(s['form_ref'] in forms and abs(s['lead_mm'] - s['starts'] * s['pitch_mm']) < 1e-9
                                                         for s in SEED_THREAD_SIZES))
check('nuts and shafts point at sizes; nut mechanisms resolve', all(n['thread_size_ref'] in sizes for n in SEED_NUTS)
      and all(s['thread_size_ref'] in sizes for s in SEED_SHAFTS)
      and all(r in mechs for n in SEED_NUTS for r in (n['return_mechanism_ref'], n['preload_mechanism_ref']) if r))
check('D-msr-4: own anti-backlash nut and own ball nut are listed as not designed yet',
      {n['name'] for n in SEED_NUTS if n['design_status'] == 'not-designed'} == {'nut:own-anti-backlash-tr8', 'nut:own-ball-nut-sfu1610'})
check('the 1897 ball screws are cited (Stevenson, Glenn)', {'US601451', 'US610044'} <= {m['basis_ref'] for m in SEED_NUT_MECHANISMS})
check('D-msr-3: the trapezoid form is flagged unverified', not next(f for f in SEED_THREAD_FORMS if f['kind'] == 'trapezoidal-30')['factors_verified'])
check('one solution per analysis', len(SEED_MSR_ANALYSES) == len(SEED_MSR_SOLUTIONS) == 4)

print('== geometry ==')
g = thread_geometry(None, 'thread:M8x1.25')
check('M8x1.25 pitch diameter 7.188 mm (d - 0.649519 P)', abs(g['pitch_dia_mm'] - 7.18810) < 1e-4, g)
check('M8x1.25 basic minor 6.647 mm (d - 1.082532 P)', abs(g['minor_dia_mm'] - 6.64684) < 1e-4, g)
g = thread_geometry(None, 'thread:Tr8x8')
check('Tr8x8: lead 8 (4 starts x 2), d2 7.0, d3 = 8 - (2 + 2 x 0.15) = 5.7, flagged unverified',
      g['lead_mm'] == 8 and abs(g['pitch_dia_mm'] - 7.0) < 1e-9 and abs(g['minor_dia_mm'] - 5.7) < 1e-9 and not g['verified'], g)
check('ball-groove size has no form factors: a stated gap, not a number', thread_geometry(None, 'thread:SFU1610')['minor_dia_mm'] is None)
check('unknown thread is an error', not thread_geometry(None, 'thread:nope')['ok'])

print('== equations against hand calculation ==')
n1 = _eq('eq-screw-whirl-speed', B=math.pi, D=0.01, L=1.0, E=200e9, R=7850)
check('whirl, pinned-pinned 10 mm x 1 m steel: pi/2 x 0.01/4 x sqrt(E/rho)', abs(n1 - (math.pi / 2) * 0.0025 * math.sqrt(200e9 / 7850)) < 1e-6, n1)
p = _eq('eq-screw-buckling-load', E=200e9, D=0.01, K=1.0, L=1.0)
check('buckling = pi^2 E (pi d^4/64) / L^2', abs(p - math.pi ** 2 * 200e9 * math.pi * 1e-8 / 64) < 1e-6, p)
check('L10: C 10 kN, P 1 kN, 100 rpm -> 166,667 h', abs(_eq('eq-screw-ball-l10-hours', C=10000, F=1000, n=100) - 1e9 / 6000) < 1e-3)

print('== axis checks ==')
r = screw_axis_check(None, 'shaft:tr8x8-300-stainless', speed_rpm=600, axial_load_N=100, compressive=True)
check('TR8x8 efficiency 0.661 = mech drivetrain selftest (same eq rows)', r['checks']['efficiency']['eta'] == 0.661, r['checks']['efficiency'])
check('TR8x8 back-drives (lead angle ~20 deg)', r['checks']['efficiency']['back_drives'])
check('TR8x8 300 mm at 600 rpm passes whirl; 100 N passes buckling', r['checks']['whirl']['verdict'] == 'passes'
      and r['checks']['buckling']['verdict'] == 'passes', r['checks'])
r2 = screw_axis_check(None, 'shaft:tr8x8-300-stainless', speed_rpm=600, end_fixity='fixity:fixed-free', length_mm=1000)
check('longer and fixed-free -> lower whirl speed', r2['checks']['whirl']['critical_rpm'] < r['checks']['whirl']['critical_rpm'])
fast = screw_axis_check(None, 'shaft:tr8x8-300-stainless', speed_rpm=1e5)
check('100,000 rpm fails whirl', fast['checks']['whirl']['verdict'] == 'fails')
check('compressive load with no value -> buckling unknown',
      screw_axis_check(None, 'shaft:tr8x8-300-stainless', speed_rpm=100, compressive=True)['checks']['buckling']['verdict'] == 'unknown')
r = screw_axis_check(None, 'shaft:tr8x8-300-stainless', speed_rpm=600, axial_load_N=100, nut='nut:LSN8x8')
check('LSN8x8 has no engaged turns or PV rating: nut PV unknown, never a pass', r['checks']['nut_pv']['verdict'] == 'unknown')
mgr = SimpleNamespace(objectTables={
    'MechScrewNut': {n['name']: SimpleNamespace(**dict(n, engaged_turns=4.0) if n['name'] == 'nut:LSN8x8' else n) for n in SEED_NUTS},
    'MechScrewPartRating': {'r1': SimpleNamespace(name='r1', part_ref='nut:LSN8x8', key='PV_limit_MPa_m_s', value=0.01,
                                                  source='test datasheet', source_label='V')}})
r = screw_axis_check(mgr, 'shaft:tr8x8-300-stainless', speed_rpm=600, axial_load_N=100, nut='nut:LSN8x8')
pv = r['checks']['nut_pv']
check('with 4 engaged turns and a part-scoped PV row the check gives a verdict against it',
      pv['verdict'] in ('passes', 'fails') and pv['limit'] == 0.01, pv)
check('p = F / (pi d2 h N) = 100 / (pi 7 x 1 x 4)', abs(pv['p_MPa'] - round(100 / (math.pi * 7 * 1 * 4), 3)) < 1e-9, pv)
r = screw_axis_check(None, 'shaft:sfu1610-600', speed_rpm=1500, nut='nut:SFU1610')
check('SFU1610: no material, root diameter or C rating -> whirl and life unknown',
      r['checks']['whirl']['verdict'] == 'unknown' and r['checks']['life']['verdict'] == 'unknown', r['checks'])
mgr = SimpleNamespace(objectTables={'MechScrewPartRating': {'c': SimpleNamespace(
    name='c', part_ref='nut:SFU1610', key='C_dynamic_N', value=10000, source='bought nut datasheet', source_label='V')}})
r = screw_axis_check(mgr, 'shaft:sfu1610-600', speed_rpm=1500, axial_load_N=1000, nut='nut:SFU1610',
                     material_ref='steel_carbon', root_dia_mm=12.0)
check('SFU1610 with its own C row, a stated material and root diameter: life computed, whirl decided',
      r['checks']['life']['L10_h'] > 0 and r['checks']['whirl']['verdict'] in ('passes', 'fails'), r['checks'])
print('== through the solution graph (blank params as a live solution passes them) ==')
import json as _json
from polariNoCode import graph_builder as _gb
from mech_screw.mech_screw_seed import SEED_SCREW_EQUATIONS
_mgr = SimpleNamespace(idList=[], objectTables={'AnalysisDefinition': {a['name']: SimpleNamespace(**a) for a in SEED_MSR_ANALYSES}})
_sol = next(s for s in SEED_MSR_SOLUTIONS if s['name'] == 'msr-run-axis-check')
_ret = _gb.execute(_json.loads(_sol['definition']), manager=_mgr, params={'shaft': 'shaft:tr8x8-300-stainless', 'speed_rpm': 600,
                                                                         'axial_load_N': 100, 'compressive': True}).final_return_value
check('solution with end_fixity not given: whirl and buckling still decided, fixity flagged as assumed',
      _ret['checks']['whirl']['verdict'] == 'passes' and _ret['checks']['buckling']['verdict'] == 'passes'
      and _ret['end_fixity_assumed'], {k: v.get('verdict') for k, v in _ret.get('checks', {}).items()})
b = basis_register()
check('basis register lists every based row', len(b['rows']) == len(based))

print('== msr-2: own spring split nut (US4131031, expired) ==')
import math  # noqa: E402
from mech.custom.material_core_selftest import M as _CM  # noqa: E402
from mech_screw.custom.split_nut import split_nut  # noqa: E402
from mech_screw.mech_screw_seed import SPLIT_NUT as _SK  # noqa: E402
sn = split_nut(_CM, axial_load_N=30)
c_ = sn.get('checks', {})
check('designed, hash-named halves, keys and a bought spring', sn.get('ok') and sn['design'].startswith('nut-design:')
      and set(sn['parts']) == {'half_a', 'half_b', 'key_pin', 'spring'} and sn['parts']['spring']['bought'], sn.get('error'))
check('preload = k (free - gap) = 5 x (14 - 6) = 40 N >= 30 N reversing load', c_['preload']['preload_N'] == 40.0
      and c_['preload']['verdict'] == 'passes')
check('a reversing load above the preload fails (the backlash returns)',
      split_nut(_CM, axial_load_N=41)['checks']['preload']['verdict'] == 'fails')
check('flank pressure (30 + 40) / (pi 7 x 1 x 5) = %.3f MPa, unknown without a rating row (D-msr-2)'
      % (70 / (math.pi * 7 * 1 * 5)), abs(c_['flank']['pressure_MPa'] - 70 / (math.pi * 7 * 5)) < 1e-3
      and c_['flank']['verdict'] == 'unknown')
check('thread shear 70 / (pi 8 x 10 x 0.5) against PETG yield / sqrt 3', abs(c_['shear']['tau_MPa'] - 70 / (math.pi * 40))
      < 1e-3 and c_['shear']['verdict'] == 'passes')
check('wear take-up (40 - 30) / 5 = 2 mm', c_['wear']['takeup_mm'] == 2.0)
check('spring: assembly length 5.5 >= solid 4 + 1; ID 12 clears the 11 mm spigot; keys clear of the spring',
      c_['spring']['verdict'] == 'passes' and c_['keys']['verdict'] == 'passes')
check('drag torque unknown: no PETG-on-stainless friction row', c_['drag']['verdict'] == 'unknown')
check('missing reversing load refused; a plain nut refused', not split_nut(_CM)['ok']
      and not split_nut(_CM, nut='nut:LSN8x8', axial_load_N=10)['ok'])

print('== review 2026-12-15: the load direction is stated or unknown ==')
_b = lambda **kw: screw_axis_check(None, 'shaft:tr8x8-300-stainless', speed_rpm=100, axial_load_N=2000, **kw)['checks']['buckling']
check('direction unstated -> buckling unknown, never "passes (tension)"', _b()['verdict'] == 'unknown', _b())
check('stated tension (compressive=false) -> passes', _b(compressive='false')['verdict'] == 'passes')
check('stated compression -> buckling computed', _b(compressive=True).get('critical_N') is not None)

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
