"""
@module mech.mech_joint_fastening_selftest

cft-2 (CONTACT_AND_FASTENING_PLAN §4): the seeded analysis `mech-joint-fastening` on joints built in the test from
SEEDED catalogue rows (ISO 4762 / ISO 7380-1 screws, the extrusion-2020-L300 profile, the corner cube
2020-misumi-hfs5) over the core material rows of material_core_selftest. Every expected number is hand-computed;
the arithmetic is here and in the labels.

  PYTHONPATH=.:modules python3 -m mech.mech_joint_fastening_selftest

Shared numbers (M5x0.8, mm / N / MPa):
  d2 = 5 - 0.6495*0.8 = 4.4804;  d0 = 5 - 0.9382*0.8 = 4.24944;  A_s = pi/4*4.24944^2 = 14.1825 mm^2
  W_p = pi*4.24944^3/16 = pi*76.7353/16 = 15.0669 mm^3
  corner joint: cube seat wall 2.4 (stack), clearance 5.3 (hole), ISO 4762 dw 8.03, screw L 8
    L_e = 8 - 2.4 = 5.6 mm (the tap depth of the profile end bore is not stated: an upper bound) -> 5.6/0.8 = 7.0 turns
    D_m = (8.03 + 5.3)/2 = 6.665 mm;  A_p = pi/4*(8.03^2 - 5.3^2) = pi/4*36.3909 = 28.5813 mm^2
    A_n = pi*5*5.6*(1/2 + 0.57735*0.6495) = 0.874989*pi*28 = 76.968 mm^2
  friction (MechMaterialOption friction rows, kinetic, textbook priors):
    thread steel_carbon on al_6063 0.47;  head pla on steel_carbon 0.35;  steel on steel 0.57
  lever T/F, corner: 0.159*0.8 + 0.577*0.47*4.4804 + 0.35*6.665/2 = 0.1272 + 1.215040 + 1.166375 = 2.508615 mm
  screw limit, unknown class (K-4): ISO 4762 for the family's body materials steel_carbon, stainless_a2_a4 allows
    8.8 (580), 10.9 (830), 12.9 (970), A2-70 (450), A4-70 (450) -> lowest A2-70, R_p0.2 450 MPa
  tension while tightening per newton: sigma/F = 1/14.1825 = 0.0705094; tau/F = 1.342240/15.0669 = 0.0890851
    sigma_red/F = sqrt(0.0705094^2 + 3*0.0890851^2) = 0.169647 MPa/N -> F_lim = 450/0.169647 = 2652.57 N
    T = 2652.57 * 2.508615e-3 = 6.6543 -> rounded down 6.65 N*m; F_max = 6.65/2.508615e-3 = 2650.87 N
  cite-1 (AI-Notes/evaluations/PRINTED_MATERIAL_DATA_R1.md): the core now holds CITED strengths, so the seeded corner
  joint is no longer bounded by the screw alone:
    pla printed-XY compressiveStrength 26.87 MPa (Pastor-Artigues et al., Materials 2020, Table 5, ASTM D695 prism)
    al 6063 (T5) shearStrength 13 ksi = 89.63 MPa (AA Specifications for Aluminum Structures 1967, Table 3.3.1a, min.)
    pla printed-Z compressiveStrength 78.06 MPa (Amza et al., Polymers 2021, Table 3, cube along Z; held as a prior)
    strip 89.63 x 76.968 = 6898.79 N; head 26.87 x 28.5813 = 767.98 N -> head governs:
    T = 767.98 x 2.508615e-3 = 1.92657 -> 1.92 N*m; F_max = 1.92/2.508615e-3 = 765.36 N
"""
import copy
import importlib
import inspect
import json
import math
import sys
from types import SimpleNamespace as NS

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


def near(a, b, rel=1e-4):
    return a is not None and b is not None and abs(a - b) <= rel * abs(b)


from mech.custom.material_core_selftest import M as CORE  # noqa: E402
from mech.mech_catalog_basis import MechPartVariant  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_FAMILIES, SEED_PART_VARIANTS  # noqa: E402
from mech.mech_part_source_seed import corner_cube_rows  # noqa: E402
from mech import mech_joint_fastening_seed as seed  # noqa: E402
from mech.custom import fastener_classes as fc  # noqa: E402

ANALYSIS = next(a for a in seed.SEED_JOINT_FASTENING_ANALYSES if a['name'] == 'mech-joint-fastening')
_mod, _fn = ANALYSIS['callable_ref'].split(':')
run = getattr(importlib.import_module(_mod), _fn)
MPA = 1e6
CUBE = 'tslot-corner-cube-2020-misumi-hfs5'
BORE = 'extrusion-2020-L300:bore:0:end0'
LEVER = 0.1272 + 0.577 * 0.47 * 4.4804 + 0.35 * 6.665 / 2          # 2.508615 mm


def manager():
    m = NS(objectTables={c: dict(r) for c, r in CORE.objectTables.items()})
    _s, fams, variants, feats = corner_cube_rows()
    m.objectTables['MechPartVariant'] = {v['name']: NS(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS + variants}
    m.objectTables['MechFeature'] = {f['name']: NS(**copy.deepcopy(f)) for f in SEED_FEATURES + feats}
    m.objectTables['MechPartFamily'] = {f['name']: NS(**copy.deepcopy(f)) for f in SEED_PART_FAMILIES + fams}
    return m


def inst(name, variant, role='body', material=''):
    return NS(name=name, assembly_ref='cj', variant_ref=variant, component_ref='', placement_json='{}',
              material_option_ref=material, quantity_role=role, quantity=1)


def build(m, screw='iso4762-M5x8', screw_mat='', clamped_mat='', tapped_mat=''):
    m.objectTables['MechAssembly'] = {'cj': NS(name='cj', ground_instance='beam', kind='frame')}
    m.objectTables['MechPartInstance'] = {i.name: i for i in [
        inst('cube', CUBE, material=clamped_mat), inst('beam', 'extrusion-2020-L300', material=tapped_mat),
        inst('screw', screw, 'fastener', screw_mat)]}
    m.objectTables['MechJoint'] = {
        'cj-x': NS(name='cj-x', assembly_ref='cj', kind='fixed', instance_a='beam', feature_a=BORE,
                   instance_b='cube', feature_b=CUBE + ':screw-x', interface_ref='', dof_json='', limits_json='{}',
                   ratio=0.0, preload_json='{}', fastener_refs_json='["screw"]', valid=True, invalid_reason='',
                   notes='', is_prior=True, provenance_id='test'),
        'cj-key': NS(name='cj-key', assembly_ref='cj', kind='slider', instance_a='cube', feature_a=CUBE + ':slot-key',
                     instance_b='beam', feature_b='', interface_ref='', dof_json='', limits_json='{}', ratio=0.0,
                     preload_json='{}', fastener_refs_json='[]', valid=True, invalid_reason='', notes='',
                     is_prior=True, provenance_id='test')}
    return m


def chk(r, name):
    return next(c for c in r['checks'] if c['check'] == name)


print('== seed contract ==')
sig = inspect.signature(MechPartVariant.__init__).parameters
check("MechPartVariant gains strength_class, default '' (unknown); no seeded variant sets one (kit hardware)",
      sig['strength_class'].default == '' and not any('strength_class' in v for v in SEED_PART_VARIANTS)
      and all(getattr(r, 'strength_class', '') == '' for r in manager().objectTables['MechPartVariant'].values()))
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402
_pairs = list(mech_seed_pairs())
_fast = [rows for c, _cls, rows in _pairs if c == 'AnalysisDefinition' and any(
    r['name'] == 'mech-joint-fastening' for r in rows)]
check('mech-joint-fastening is seeded once through mech_seed_pairs (one AnalysisDefinition entry carries it) '
      'with its one-call solution mech-run-joint-fastening',
      len(_fast) == 1 and [s['name'] for s in seed.SEED_JOINT_FASTENING_SOLUTIONS] == ['mech-run-joint-fastening']
      and sum(1 for c, _cls, rows in _pairs for r in rows if r.get('name') == 'mech-joint-fastening') == 1)
from mech.mech_analysis_seed import SEED_MECH_ANALYSES  # noqa: E402
check('mech_analysis_seed is untouched: it does not carry mech-joint-fastening',
      not any(a['name'] == 'mech-joint-fastening' for a in SEED_MECH_ANALYSES))

print('\n== property-class table ==')
check('ISO 898-1 S_p,nom: 8.8 = 580 MPa (d <= 16), 600 (d > 16); 10.9 = 830; 12.9 = 970; each cites its table',
      fc.class_limit('8.8', 5)['limit_pa'] == 580e6 and fc.class_limit('8.8', 20)['limit_pa'] == 600e6
      and fc.class_limit('10.9', 5)['limit_pa'] == 830e6 and fc.class_limit('12.9', 5)['limit_pa'] == 970e6
      and all('ISO 898-1' in fc.class_limit(c, 5)['source'] and 'Table' in fc.class_limit(c, 5)['source']
              for c in ('8.8', '10.9', '12.9')))
check('ISO 3506-1 R_p0.2: A2-70 = A4-70 = 450 MPa, A2-50 = 210 MPa; each cites its table',
      fc.class_limit('A2-70', 5)['limit_pa'] == 450e6 and fc.class_limit('A4-70', 5)['limit_pa'] == 450e6
      and fc.class_limit('A2-50', 5)['limit_pa'] == 210e6
      and all('ISO 3506-1' in fc.class_limit(c, 5)['source'] for c in ('A2-70', 'A4-70', 'A2-50')))
check('a class not in the table (A3-70, CU2, 4.6) is refused by name, never approximated',
      all(not fc.class_limit(c, 5)['ok'] and c in fc.class_limit(c, 5)['why'] for c in ('A3-70', 'CU2', '4.6')))
lc = fc.lowest_class('ISO 4762', [], 5)
check('ISO 4762 with the screw material unknown: CU2, CU3, A3-70, A5-70 hold no cited limit -> no lowest class, '
      'each named', not lc['ok'] and set(lc['missing']) == {'proof stress of class %s' % c for c in
                                                             ('A3-70', 'A5-70', 'CU2', 'CU3')})

print('\n== the corner joint from seeded parts (real core, no tool) ==')
m = build(manager())
before = copy.deepcopy(vars(m.objectTables['MechJoint']['cj-x']))
r = run(m, joint='cj-x', clamped_condition='printed-XY')
check('it returns a torque: 1.92 N*m (cite-1: head limit 26.87 MPa x 28.5813 mm^2 = 767.98 N x 2.508615 mm = 1.92657, '
      'rounded down; was 6.65 N*m from the screw alone)',
      r.get('ok') and r['torque_nm'] == 1.92 and near(r['lever_m'], LEVER * 1e-3, 1e-6), r.get('torque_nm'))
check('geometry from the rows: L_e = 8 - 2.4 = 5.6 mm, D_m = (8.03 + 5.3)/2 = 6.665 mm, 7.0 run-in turns',
      r['inputs']['engaged_length']['value'] == 5.6 and near(r['inputs']['mean_bearing_diameter']['value'], 6.665)
      and near(r['turns']['run_in'], 7.0, 1e-12))
check('friction from the pair rows: thread steel_carbon/al_6063 0.47, head steel_carbon/pla 0.35 (kinetic)',
      r['inputs']['mu_thread']['value'] == 0.47 and r['inputs']['mu_head']['value'] == 0.35
      and 'friction_json' in r['inputs']['mu_head']['basis'])
PROV = {'mu_thread', 'mu_head', 'screw_limit', 'engaged_length', 'screw_material', 'clamped_material',
        'tapped_material'}
check('every provisional input is listed by name: %s' % ', '.join(sorted(PROV)),
      PROV <= set(r['provisional']) and 'textbook-prior' in r['provisional']['mu_thread']
      and 'upper bound' in r['provisional']['engaged_length'], sorted(r['provisional']))
c1 = chk(r, 'screw-tension-tightening')
check('cite-1: crushing under the head now governs; screw tension F_lim = 450/0.169647 = 2652.57 N is not the '
      'smallest; at F_max 765.36 N sigma_red = 765.36 x 0.169647 = 129.84 MPa against 450 MPa, both numbers given',
      r['governing'] == 'head-bearing' and near(r['preload_limits_n']['screw-tension-tightening'], 2652.57)
      and near(r['preload_n']['max'], 765.36) and near(c1['demand'] / MPA, 129.84) and c1['capacity'] == 450e6
      and c1['status'] == 'pass', '%s %s' % (c1.get('demand'), r['preload_limits_n']))
t = r['torque_terms_nm']
check('torque terms at 765.36 N (cite-1): pitch 0.1272 x = 0.097354, thread 1.215040 x = 0.929946, head 1.166375 x = '
      '0.892700; sum 1.92', near(t['pitch'], 0.097354) and near(t['thread_friction'], 0.929946)
      and near(t['head_friction'], 0.892700) and near(sum(t.values()), 1.92, 1e-9))
check('cite-1: thread stripping and crushing ARE evaluated from cited core values: strip 89.63 MPa x 76.968 = '
      '6898.79 N >= 765.36 N; head p = 765.36/28.5813 = 26.778 MPa <= 26.87 MPa (pla printed-XY); both pass',
      chk(r, 'thread-strip')['status'] == 'pass' and near(chk(r, 'thread-strip')['capacity'], 6898.79)
      and chk(r, 'head-bearing')['status'] == 'pass' and near(chk(r, 'head-bearing')['demand'] / MPA, 26.778)
      and chk(r, 'head-bearing')['capacity'] == 26.87e6
      and 'cited' in r['inputs']['clamped_compressive_strength']['basis']
      and 'cited' in r['inputs']['tapped_shear_strength']['basis'])
check('cite-1: one grade, provisional (every check evaluated; friction, class and engagement still priors); status '
      'pass; the torque is bounded by all three checks',
      r['grade'] == 'provisional' and r['status'] == 'pass'
      and r['bounded_by'] == ['screw-tension-tightening', 'thread-strip', 'head-bearing'] and r['not_bounded_by'] == [])
check('no tool: uncontrolled torque, no F_min (tightening_factor named missing), a torque driver suggested',
      r['torque_control'] == 'uncontrolled torque' and r['preload_n']['min'] is None
      and 'tightening_factor' in r['missing'] and 'torque-driver' in r['tool']['suggestion'])
check('apply=False leaves the joint row byte-identical', vars(m.objectTables['MechJoint']['cj-x']) == before)

print('\n== unknown property class (K-4) ==')
check('unknown class: the tension check grades provisional and says why: A2-70, the lowest ISO 4762 allows for '
      'steel_carbon / stainless_a2_a4',
      c1['grade'] == 'provisional' and 'K-4' in c1['provisional_inputs']['screw_limit']
      and 'A2-70' in c1['provisional_inputs']['screw_limit'] and r['strength_class']['used'] == 'A2-70'
      and r['strength_class']['candidates'] == ['8.8', '10.9', '12.9', 'A2-70', 'A4-70'])
ms = build(manager(), screw_mat='steel_carbon')
rs = run(ms, joint='cj-x', clamped_condition='printed-XY')
check('screw stated steel_carbon on the instance: lowest is 8.8 at 580 MPa -> F_lim = 580/0.169647 = 3418.86 N',
      rs['strength_class']['used'] == '8.8' and near(rs['preload_limits_n']['screw-tension-tightening'], 3418.86)
      and 'screw_material' not in rs['provisional'])
mk = build(manager())
mk.objectTables['MechPartVariant']['iso4762-M5x8'].strength_class = '10.9'
rk = run(mk, joint='cj-x', clamped_condition='printed-XY')
check('class 10.9 stated on the variant: 830 MPa from ISO 898-1, screw_limit not provisional; F_lim = '
      '830/0.169647 = 4892.5 N', 'screw_limit' not in rk['provisional']
      and near(rk['preload_limits_n']['screw-tension-tightening'], 4892.5))
mb = build(manager(), screw='iso7380-1-M5x8')
rb = run(mb, joint='cj-x', clamped_condition='printed-XY')
check('ISO 7380-1 button head of unknown class: its allowed classes are not in the table -> tension not-evaluated, '
      'naming the missing class list; cite-1: strip and head now bound it: head 26.87 x pi/4 (9.5^2 - 5.3^2) = 26.87 x '
      '48.8199 = 1311.80 N x lever 2.637240 mm = 3.4595 -> 3.45 N*m, incomplete (tension not bounded)',
      rb['status'] == 'incomplete' and rb['torque_nm'] == 3.45 and rb['not_bounded_by'] == ['screw-tension-tightening']
      and 'allowed property classes of ISO 7380-1' in rb['missing']['screw_limit'])
check('the button head has no dw: dk 9.5 stands in for the bearing face, provisional and said',
      rb['inputs']['head_bearing_diameter']['value'] == 9.5 and 'dk' in rb['provisional']['head_bearing_diameter'])

print('\n== crushing under the M5 head at the steel-on-steel torque ==')
# steel on steel: screw, cube and profile all steel_carbon (stated) -> 8.8, 580 MPa, mu 0.57 both:
#   thread lever 0.1272 + 0.577*0.57*4.4804 = 1.600759 mm; tau/F = 1.600759/15.0669 = 0.106243
#   sigma_red/F = sqrt(0.0705094^2 + 3*0.106243^2) = 0.197064 -> F_lim = 580/0.197064 = 2943.20 N
#   lever 1.600759 + 0.57*6.665/2 = 3.500284 mm -> T = 2943.20 x 3.500284e-3 = 10.3020 -> 10.30 N*m
mss = build(manager(), screw_mat='steel_carbon', clamped_mat='steel_carbon', tapped_mat='steel_carbon')
rss = run(mss, joint='cj-x')
check('the steel-on-steel joint allows 10.30 N*m, governed by screw tension (8.8): 580/0.197064 = 2943.20 N',
      rss['torque_nm'] == 10.3 and rss['governing'] == 'screw-tension-tightening'
      and near(rss['preload_limits_n']['screw-tension-tightening'], 2943.20), rss.get('torque_nm'))
rz = run(build(manager()), joint='cj-x', torque_nm=10.3, clamped_condition='printed-Z')
cz = chk(rz, 'head-bearing')
check('cite-1: pla printed-Z now holds compressiveStrength 78.06 MPa (Amza 2021 cube along Z, held as a prior), so '
      'crushing under the head at 10.30 N*m is evaluated: p = 4105.85/28.5813 = 143.65 MPa > 78.06 -> fails, provisional',
      cz['status'] == 'fail' and near(cz['demand'] / MPA, 143.65, 1e-4) and cz['capacity'] == 78.06e6
      and cz['grade'] == 'provisional')
check('...and the same torque on pla already breaks the A2-70 screw limit: F = 10.3/2.508615e-3 = 4105.9 N, '
      'sigma_red = 4105.9 x 0.169647 = 696.6 MPa > 450 -> screw tension fails, both numbers given',
      chk(rz, 'screw-tension-tightening')['status'] == 'fail' and near(rz['preload_n']['max'], 4105.85, 1e-4)
      and near(chk(rz, 'screw-tension-tightening')['demand'] / MPA, 696.55, 1e-3) and rz['status'] == 'fail')


# ---- FIXTURE material values (test-only, basis knob; NOT data about PLA or 6063) ----
def fixture(m):
    pv = m.objectTables['MaterialPropertyValue']
    for name, sec, mat, section, prop, val in (
            ('pla#strength@printed-Z:compressiveStrength', 'pla#strength@printed-Z', 'pla', 'strength',
             'compressiveStrength', 50e6),
            ('aluminium-6063#strength:shearStrength', 'aluminium-6063#strength', 'aluminium-6063', 'strength',
             'shearStrength', 100e6)):
        pv[name] = NS(name=name, section_name=sec, material_name=mat, section=section, property=prop, kind='value',
                      value=val, low=0.0, high=0.0, text_value='', unit='Pa', direction='', conditions_json='{}',
                      basis='knob', is_prior=True, source='', provenance_id='test-fixture',
                      notes='FIXTURE for mech_joint_fastening_selftest only')
    opt = copy.deepcopy(m.objectTables['MechMaterialOption']['pla'])
    props = json.loads(opt.properties_json)
    props['friction_json']['value']['al_6063'] = {'mu_static': 0.3, 'mu_kinetic': 0.25, 'basis': 'knob',
                                                  'note': 'FIXTURE'}
    opt.properties_json = json.dumps(props)
    m.objectTables['MechMaterialOption']['pla'] = opt
    return m


print('\n== FIXTURE values: which check governs ==')
mf = fixture(build(manager()))
rf = run(mf, joint='cj-x', clamped_condition='printed-Z', scatter_factor=1.6, scatter_basis='fixture: stated',
         shear_load_n=100)
# limits: tension 2652.57 N; strip 100 MPa x 76.968 = 7696.8 N; head 50 MPa x 28.5813 = 1429.07 N -> head governs
#   T = 1429.07 x 2.508615e-3 = 3.5850 -> 3.58 N*m; F_max = 3.58/2.508615e-3 = 1427.08 N; F_min = /1.6 = 891.93 N
check('three limits by hand: tension 2652.57 N, strip 100 x 76.968 = 7696.8 N, head 50 x 28.5813 = 1429.07 N',
      near(rf['preload_limits_n']['screw-tension-tightening'], 2652.57)
      and near(rf['preload_limits_n']['thread-strip'], 7696.8) and near(rf['preload_limits_n']['head-bearing'], 1429.07))
check('crushing under the head governs: T = 1429.07 x 2.508615e-3 = 3.585 -> 3.58 N*m, F_max = 1427.08 N',
      rf['governing'] == 'head-bearing' and rf['torque_nm'] == 3.58 and near(rf['preload_n']['max'], 1427.08))
cb = chk(rf, 'head-bearing')
check('head bearing at F_max: p = 1427.08/28.5813 = 49.931 MPa <= 50 MPa, pass; every check passes at F_max',
      cb['status'] == 'pass' and near(cb['demand'] / MPA, 49.931) and all(
          chk(rf, n)['status'] == 'pass' for n in ('screw-tension-tightening', 'thread-strip', 'head-bearing')))
cs = chk(rf, 'slip')
check('slip at minimum preload: F_min = 1427.08/1.6 = 891.93 N; 0.3 x 891.93 = 267.58 N >= 100 N (fixture mu)',
      near(rf['preload_n']['min'], 891.93) and cs['status'] == 'pass' and near(cs['capacity'], 267.58)
      and cs['demand'] == 100)
check('the fixture values are knob basis, so the grade is provisional and names them',
      rf['grade'] == 'provisional' and {'clamped_compressive_strength', 'tapped_shear_strength', 'mu_interface',
                                        'tightening_factor'} <= set(rf['provisional']))
rft = run(mf, joint='cj-x', clamped_condition='printed-Z', tension_load_n=300, scatter_factor=1.6,
          scatter_basis='fixture: stated')
cse = chk(rft, 'separation')
phi = rft['stiffness']['phi']
check('separation at F_min 891.93 N against 300 N: clamp lost (1 - Phi) x 300 with Phi = k_b/(k_b + k_c) from the '
      'cft-1 stiffness functions (hand-checked there); 0 < Phi < 1',
      0 < phi < 1 and near(cse['demand'], (1 - phi) * 300, 1e-12) and near(cse['capacity'], 891.93)
      and cse['status'] == 'pass')
rcz = run(mf, joint='cj-x', torque_nm=10.3, clamped_condition='printed-Z')
cz = chk(rcz, 'head-bearing')
check('FIXTURE pla printed-Z 50 MPa at the steel-on-steel 10.30 N*m: F = 4105.85 N, p = 4105.85/28.5813 = 143.66 '
      'MPa > 50 MPa -> "crushing under head" fails, both numbers given',
      cz['status'] == 'fail' and near(cz['demand'] / MPA, 143.66, 1e-4) and cz['capacity'] == 50e6)

print('\n== a tool capability ==')
mf.objectTables['ManufacturingCapability'] = {'fixture-torque-driver': NS(
    name='fixture-torque-driver', label='fixture torque driver', operation_kind='join', process='torque-driver',
    tool_ref='', is_prior=True, provenance_id='test', notes='')}
mf.objectTables['ManufacturingLimit'] = {n: NS(name=n, capability_ref='fixture-torque-driver', group='force-torque',
                                               key=k, kind=kind, value=v, low=lo, high=hi, text_value='', unit=u,
                                               material_scope='', condition_scope='', basis='knob', source='',
                                               is_prior=True, provenance_id='test', notes='FIXTURE')
                                         for n, k, kind, v, lo, hi, u in (
    ('fixture-torque-driver:force-torque:torque_range', 'torque_range', 'range', 0.0, 0.5, 3.0, 'N*m'),
    ('fixture-torque-driver:force-torque:tightening_factor', 'tightening_factor', 'value', 1.4, 0, 0, ''))}
rt = run(mf, joint='cj-x', clamped_condition='printed-Z', capability='fixture-torque-driver')
check('the tool range 0.5..3.0 N*m caps the 3.58 N*m: T = 3.00, F_max = 3/2.508615e-3 = 1195.88 N, '
      'F_min = /1.4 = 854.20 N; controlled torque',
      rt['torque_nm'] == 3.0 and near(rt['preload_n']['max'], 1195.88) and near(rt['preload_n']['min'], 854.20)
      and rt['capped_by'] and rt['torque_control'] == 'controlled torque (fixture-torque-driver)'
      and chk(rt, 'tool-torque-range')['status'] == 'pass' and 'torque_range' in rt['provisional'])

print('\n== apply ==')
ra = run(m, joint='cj-x', clamped_condition='printed-XY', apply=True)
pre = json.loads(m.objectTables['MechJoint']['cj-x'].preload_json)
check('apply=True writes {torque_nm, clamp_n, clamp_n_min, basis, grade}: cite-1: 1.92 N*m, 765.4 N, None, provisional',
      set(pre) == {'torque_nm', 'clamp_n', 'clamp_n_min', 'basis', 'grade'} and pre['torque_nm'] == 1.92
      and pre['clamp_n'] == 765.4 and pre['clamp_n_min'] is None and pre['grade'] == 'provisional'
      and 'mech-joint-fastening' in pre['basis'] and ra['applied'])
after = vars(m.objectTables['MechJoint']['cj-x'])
check('apply changed preload_json and nothing else on the joint',
      {k for k in after if after[k] != before[k]} == {'preload_json'})
ras = run(m, assembly='cj', clamped_condition='printed-XY')
check('assembly mode: the screw joint is evaluated, the key joint (no screw) is skipped with its reason',
      [e['joint'] for e in ras['joints']] == ['cj-x'] and [s['joint'] for s in ras['skipped']] == ['cj-key']
      and 'no screw' in ras['skipped'][0]['why'])
check('refusals: no joint or assembly named; an unknown joint', run(m)['ok'] is False
      and run(m, joint='nope')['status'] == 404)

n_, ok = len(_results), sum(_results)
print('\n%d/%d checks passed' % (ok, n_))
if ok != n_:
    sys.exit(1)
