"""
@module motors.rsrm_selftest

Selftest of the radial switched-reluctance motor (arc srx): geometry, the log-polar section, mesh convergence, the
three seeded steels through the axial card pipeline, and the same-envelope comparison with the axial SRM.
Run from polari-framework/: PYTHONPATH=.:modules python3 -m motors.rsrm_selftest
"""
import json
import math
import sys
import types

from motors.custom import axf_srm as SR
from motors.custom import rsrm as R
from motors.rsrm_seed import SEED_RSRM_DESIGNS
from motors.axial_flux_seed import SEED_AXF_DESIGNS

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s %s' % ('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m', label, extra if not cond else ''))


NS = types.SimpleNamespace
M = NS(objectTables={'MotorDesignDefinition': {r['name']: NS(**{k: v for k, v in r.items() if not k.startswith('_')})
                                               for r in SEED_RSRM_DESIGNS + SEED_AXF_DESIGNS}})
P = json.loads(SEED_RSRM_DESIGNS[0]['params_json'])

print('== geometry and section ==')
g = R.geometry(P)
check('the radii close: shaft < rotor root < rotor OD < bore < slot bottom < stator OD', g['ok'])
check('the bore is the rotor OD plus the gap', abs(g['r_sb'] - g['r_ro'] - 0.5e-3) < 1e-12)
s = R.section(g, True, dict(bh='frohlich-iron', mu_ri=1000.0))
check('one go side per phase-A coil (2 coils for 6/4, a wrapped side counted once)', abs(R.go_sides(s) - 2) < 1e-9)
check('the coil sides close: sum of sign x share is 0', abs(sum(c['sign'] * c['frac'] for c in s['coils'])) < 1e-12)
check('the section is the whole machine: theta spans 2 pi, periodic', abs(s['height'] - 2 * math.pi) < 1e-12)

print('== field ==')
iron = dict(bh='M400-50A')
a3, _ = R.flux_linkage(g, 100, 1.0, True, iron, refine=3)
a5, _ = R.flux_linkage(g, 100, 1.0, True, iron, refine=5)
u3, _ = R.flux_linkage(g, 100, 1.0, False, iron, refine=3)
check('aligned flux linkage converged: refine 3 vs 5 within 2 %', abs(a3['psi'] / a5['psi'] - 1) < 0.02,
      (a3['psi'], a5['psi']))
L_hand = (2 * 100) ** 2 * 4e-7 * math.pi * (g['bs'] * (g['r_ro'] + g['r_sb']) / 2 * g['L']) / (2 * g['gap'])
check('aligned inductance at low current within 25 % above the gap-only hand value (fringing adds, never less)',
      1.0 <= a3['psi'] / 1.0 / L_hand < 1.25, (a3['psi'], L_hand))
check('aligned / unaligned ratio of a 6/4 SRM (> 4)', a3['psi'] / u3['psi'] > 4)
ab, _ = R.flux_linkage(g, 100, 1.0, None, iron, refine=3, phi=0.0)
check('phi = 0 is the aligned position', abs(ab['psi'] / a3['psi'] - 1) < 1e-9)
t, _ = R.flux_linkage(g, 100, 2.0, None, iron, refine=4, phi=-0.25, torque=True)
check('torque at an intermediate angle pulls the rotor towards alignment (+theta from phi < 0)',
      t['torque_nm'] is not None and t['torque_nm'] > 0, t['torque_nm'])

print('== cards (axial pipeline) ==')
cards = {d['name']: SR.srm_card(M, d['name']) for d in SEED_RSRM_DESIGNS}
check('every seeded radial steel gives a card', all('error' not in c for c in cards.values()),
      {k: c.get('error') for k, c in cards.items()})
c = cards['rsrm-6s4r-lam05-mild']
check('the card is labelled radial (topology, kind, model, validity)', c['topology'] == R.TOPOLOGY
      and c['motor_kind'] == 'switched-reluctance' and c['model_ref'] == R.MODEL_REF and 'log-polar' in c['validity'])
check('one stator ring: 2 coils per phase (6/4)', c['coils_per_phase'] == 2)
check('laminations lift the eddy edge above solid steel', c['valid_speed_max_rps'] >
      cards['rsrm-6s4r-steel']['valid_speed_max_rps'])
check('M400-50A gives more torque than mild sheet at the same current rating', cards['rsrm-6s4r-lam05-m400'][
    'holding_torque_nm'] > c['holding_torque_nm'])
ax = SR.srm_card(M, 'axf-srm-6s4r-lam05-mild')
check('radial STATOR OD = the axial CASE OD (80 mm), body length within 5 mm (the cased comparison is the '
      'campaign\'s matched envelope, campaign_rsrm)', c['outer_diameter_mm'] ==
      ax['outer_diameter_mm'] == 80.0 and abs(c['body_length_mm'] - ax['body_length_mm']) < 5.0)
print('   radial %.4f N m vs axial %.4f N m at rated current (same steel, envelope, wire, 50 C)' % (
    c['holding_torque_nm'], ax['holding_torque_nm']))
check('an axial design still runs the axial branch', ax['topology'] == 'axial-dual-stator')
bad = dict(SEED_RSRM_DESIGNS[0], name='rsrm-bad', params_json=json.dumps(dict(P, rotor_od_mm=70.0)))
Mb = NS(objectTables={'MotorDesignDefinition': {'rsrm-bad': NS(**bad)}})
check('a rotor that does not fit the stator is refused', 'error' in SR.srm_card(Mb, 'rsrm-bad'))
th = dict(SEED_RSRM_DESIGNS[0], name='rsrm-th', params_json=json.dumps(dict(P, thermal_path='aln')))
check('the axial conduction network is refused for a radial design (lumped only)',
      'error' in SR.srm_card(NS(objectTables={'MotorDesignDefinition': {'rsrm-th': NS(**th)}}), 'rsrm-th'))

print('== linear cast core (srx-5, M1 route) ==')
cg = cards['rsrm-6s4r-geoferrite']
check('the cast geopolymer-ferrite core cards on the linear path (mu_r from its material row, no laminations)',
      'error' not in cg and cg['aligned_inductance_mh'] > cg['unaligned_inductance_mh'])
check('mu_r ~2.2 leaves almost no saliency: torque under 1 % of the laminated mild-steel machine',
      cg['holding_torque_nm'] < 0.01 * c['holding_torque_nm'], (cg['holding_torque_nm'], c['holding_torque_nm']))
check('no resistivity held: the eddy edge and loss are stated UNKNOWN (no eddy edge on the card), hysteresis too',
      any(gp.startswith('EDDY UNKNOWN') for gp in cg['gaps']) and any('HYSTERESIS UNKNOWN' in gp for gp in cg['gaps'])
      and not any(e['regime'].startswith('eddy') for e in cg['checks']['validity_edges']))
check('mass at the core row\'s density (3120 kg/m3), lighter than the steel machine', cg['mass_kg'] < c['mass_kg'])
lc = dict(SEED_RSRM_DESIGNS[-1], name='rsrm-lc', params_json=json.dumps(dict(
    json.loads(SEED_RSRM_DESIGNS[-1]['params_json']), steel_lamination_mm=0.5, steel_stacking_factor=0.9)))
check('a cast core with laminations is refused', 'error' in SR.srm_card(
    NS(objectTables={'MotorDesignDefinition': {'rsrm-lc': NS(**lc)}}), 'rsrm-lc'))
_cp = R.core_props
R.core_props = lambda mgr, ref: (dict(_cp(mgr, ref)[0], b_sat=0.01), None)      # a core that saturates early
try:
    cs = SR.srm_card(M, 'rsrm-6s4r-geoferrite')
finally:
    R.core_props = _cp
check('a linear core past its B_sat is flagged (the linear model holds only to the current where peak B = B_sat)',
      'error' not in cs and any('PAST SATURATION' in gp for gp in cs['gaps'])
      and not any('PAST SATURATION' in gp for gp in cg['gaps']))

print('== seeded ==')
from motors.stepper_seed import MOTORS_SEED_PAIRS  # noqa: E402
names = {r['name'] for p in MOTORS_SEED_PAIRS if p[0] == 'MotorDesignDefinition' for r in p[2]}
an = {r['name'] for p in MOTORS_SEED_PAIRS if p[0] == 'AnalysisDefinition' for r in p[2]}
check('radial design rows and the motors-rsrm-card analysis are seeded',
      {d['name'] for d in SEED_RSRM_DESIGNS} <= names and 'motors-rsrm-card' in an)

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
