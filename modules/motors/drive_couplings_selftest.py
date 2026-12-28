"""
@module motors.drive_couplings_selftest

Arc mdg (mdg-0): the gearbox, encoder, interconnect and request rows, and motors-drive-couplings on YH-JM1 / YH-JM2.
Run: PYTHONPATH=.:modules:polariApiServer python3 modules/motors/drive_couplings_selftest.py
"""
import importlib
import json
import sys

CHECKS = []


def check(name, ok, extra=''):
    CHECKS.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + ((' :: ' + str(extra)) if extra and not ok else ''), flush=True)


from motors.custom import drive_couplings as C, spm_iron as I, spm_radial as S, spm_thermal as T  # noqa: E402
from motors import drive_interconnect_seed as D  # noqa: E402
from mech_gearbox.mech_gearbox_seed import MECH_GEARBOX_SEED_PAIRS, SEED_GEARBOXES  # noqa: E402
from mech_encoders.mech_encoders_seed import MECH_ENCODERS_SEED_PAIRS, SEED_ENCODERS  # noqa: E402
from motors.spm_radial_seed import SEED_DRIVE_UNITS  # noqa: E402
from motors.stepper_seed import MOTORS_SEED_PAIRS  # noqa: E402

NEW = ('MechanicalGearboxDefinition', 'MechanicalEncoderDefinition', 'MechanicalDriveInterconnectKind',
       'MechanicalDriveInterconnect', 'MechanicalDriveRequest')
seeded = {n: (c, r) for n, c, r in MOTORS_SEED_PAIRS + MECH_GEARBOX_SEED_PAIRS + MECH_ENCODERS_SEED_PAIRS if n in NEW}
bad = []
for n, (c, rows) in seeded.items():
    for r in rows:
        o = c(**{k: v for k, v in r.items() if not k.startswith('_')})
        bad += [(n, r['name'], k) for k in r if not k.startswith('_') and getattr(o, k) != r[k]]
check('all five classes are seeded and every row constructs', set(seeded) == set(NEW) and not bad, bad)
man = json.load(open('modules/motors/polari-app.json'))
gman = json.load(open('modules/mech_gearbox/polari-app.json'))
eman = json.load(open('modules/mech_encoders/polari-app.json'))
check('the manifests list their files and classes (the gearbox in mech_gearbox, the sensing in mech_encoders)', all(
    (n in man['classes'] and 'objects/drive_unit/' + n in man['files']['objects'])
    or (n in gman['classes'] and 'objects/gearbox/' + n in gman['files']['objects'])
    or (n in eman['classes'] and 'objects/encoder/' + n in eman['files']['objects']) for n in NEW)
    and 'MechanicalGearboxDefinition' not in man['classes'])
fn = D.DRIVE_ANALYSES[0][1].split(':')
check('the analysis callable resolves', callable(getattr(importlib.import_module(fn[0]), fn[1], None)))

kinds = {k['name']: k for k in D.SEED_INTERCONNECT_KINDS}
check('every rule named by a kind exists', all(not k['rule'] or k['rule'] in C.RULES for k in kinds.values()))
check('each unit makes every kind of interconnect once', all(
    sorted(r['kind_ref'] for r in D.SEED_INTERCONNECTS if r['unit_ref'] == u['name']) == sorted(kinds)
    for u in SEED_DRIVE_UNITS))
check('units point at rows, nothing is held twice', all(
    u['gearbox_ref'] in {g['name'] for g in SEED_GEARBOXES} and u['encoder_ref'] in {e['name'] for e in SEED_ENCODERS}
    and u['request_ref'] in {q['name'] for q in D.SEED_DRIVE_REQUESTS}
    and 'gear_stages_json' not in u and 'encoder_json' not in u for u in SEED_DRIVE_UNITS))

# a missing or doubled part is refused by all three readers, never guessed
class _M:                                                            # noqa: E302
    def __init__(self, **row):
        r = type('R', (), dict(SEED_DRIVE_UNITS[0], **row))()
        self.objectTables = {'MechanicalDriveUnitDefinition': {r.name: r}}
for what, row in (('missing', dict(gearbox_ref='gbx-none')), ('doubled', dict(gear_stages_json='[{"sun_teeth": 1}]'))):  # noqa: E305
    m = _M(**row)
    try:
        I.base(m, 'mdu-yh-jm1')
        raised = False
    except ValueError:
        raised = True
    check('a %s gearbox is refused' % what, raised and not S.drive_unit_card(m, 'mdu-yh-jm1')['ok']
          and not T.thermal_card(m, 'mdu-yh-jm1')['ok'])
g = SEED_GEARBOXES[0]
inline = _M(gearbox_ref='', gear_stages_json=g['stages_json'])
check('a unit with its stages inline still gives the same card', S.drive_unit_card(inline, 'mdu-yh-jm1')
      == S.drive_unit_card(None, 'mdu-yh-jm1'))

# the couplings
j1, j2 = C.drive_couplings(None, 'mdu-yh-jm1'), C.drive_couplings(None, 'mdu-yh-jm2')
k1 = {r['kind']: r for r in j1.get('interconnects', [])}
check('both units evaluate, seven interconnects each', j1['ok'] and j2['ok'] and len(k1) == 7
      and len(j2['interconnects']) == 7)
card, th = S.drive_unit_card(None, 'mdu-yh-jm1'), T.thermal_card(None, 'mdu-yh-jm1')
check('the couplings carry the cards\' own numbers',
      k1['mdi-ratio-gearbox-encoder']['items'][0]['given'] == card['encoder_span']['output_turns'] == 3.875
      and k1['mdi-heat-motor-case']['items'][0]['given'] == th['rows'][1]['motor_torque_nm'])
check('what is not modelled stays unknown', k1['mdi-structure-bearings']['status'] == 'unknown'
      and k1['mdi-shaft-motor-encoder']['status'] == 'unknown')
lr = next(i for i in k1['mdi-heat-motor-case']['items'] if i['quantity'].endswith('load run'))
check('a figure that ignores cooling cannot fail the load run', lr['given'] > lr['needed'] and lr['status'] == 'unknown')
swap = C.drive_couplings(None, 'mdu-yh-jm2', request='mdr-yh-jm1-own-duty')
check('JM2 asked for a full absolute turn: not met, 0.904 turns', next(
    r for r in swap['interconnects'] if r['kind'] == 'mdi-ratio-gearbox-encoder')['status'] == 'not-met')
check('an unknown request is refused', not C.drive_couplings(None, 'mdu-yh-jm1', request='mdr-none')['ok'])

# numbers for a control model (asked for by isle's controlspace)
from motors.custom.drive_control_numbers import drive_control_numbers as DCN  # noqa: E402
from polariNoCode.analysis_calls import is_read_only  # noqa: E402
cn = DCN(None, 'mdu-yh-jm1')
check('control numbers of JM1: phase R 3.01 ohm and L 0.45 mH (half the stated line-to-line), Kt 0.23, ratio 8, each '
      'stated with its source', cn['ok'] and abs(cn['phase_resistance_ohm']['value'] - 3.01) < 1e-9
      and abs(cn['phase_inductance_h']['value'] - 0.00045) < 1e-12 and cn['torque_constant_nm_per_a']['value'] == 0.23
      and cn['gear_ratio']['value'] == 8.0 and all(cn[k]['kind'] == 'stated' and cn[k]['source'] for k in (
          'phase_resistance_ohm', 'phase_inductance_h', 'torque_constant_nm_per_a', 'gear_ratio')))
check('inertia is a model at the motor shaft, rotor plus gearbox, and says it is a floor', cn['inertia_kg_m2'][
    'kind'] == 'model' and cn['inertia_kg_m2']['inertia_side'] == 'motor' and abs(
        cn['inertia_kg_m2']['value'] - cn['inertia_kg_m2']['rotor_kg_m2'] - cn['inertia_kg_m2']['gearbox_at_input_kg_m2'])
    < 1e-18 and 'FLOOR' in cn['inertia_kg_m2']['leaves_out'])
check('what nobody states comes back None with words, never 0: backlash, travel, counts, turn-count margin; friction '
      'is the words not modelled', cn['backlash_rad']['value'] is None and cn['limits']['travel_rad']['value'] is None
      and cn['position']['resolution_rad_per_count']['value'] is None and cn['friction']['value'] == 'not modelled'
      and {'backlash_rad', 'friction', 'limits.travel_rad'} <= set(cn['unknown'])
      and all(v['source'] for v in (cn['backlash_rad'], cn['limits']['travel_rad'])))
check('efficiency is marked an upper bound; the absolute range is 3.875 output turns', cn['efficiency'][
    'is_bound'] == 'upper' and abs(cn['position']['absolute_range_rad']['value'] / (2 * 3.141592653589793) - 3.875) < 1e-9)
check('speeds at the output: rated 4.5 rad/s stated, no-load 8.80 rad/s from the motor model (voltage limit, no load)',
      abs(cn['limits']['max_speed_rad_s']['value'] - 4.5) < 1e-9 and abs(cn['limits']['no_load_speed_rad_s']['value']
                                                                         - 8.804) < 0.01
      and cn['limits']['no_load_speed_rad_s']['kind'] == 'model', cn['limits']['no_load_speed_rad_s'])
check('it is declared read-only and refuses an unknown unit', is_read_only(DCN) and not DCN(None, 'mdu-none')['ok'])

# the common motor search: materials by role, for a purpose
from motors.custom import motor_material_search as MS  # noqa: E402
from motors import drive_interconnect_seed as DS  # noqa: E402
import types as _types  # noqa: E402
pur = {r_['name']: r_ for r_ in DS.SEED_DRIVE_PURPOSES}
check('purposes are confirmed or asserted, each saying on what; one with no request says where its numbers come from',
      all(r_['standing'] in ('confirmed', 'asserted') and r_['standing_basis'] for r_ in pur.values())
      and all((r_['status'] == 'quantified') == bool(json.loads(r_['request_refs_json'])) and r_['numbers_from']
              for r_ in pur.values()) and pur['mdp-arm-drive-unit']['standing'] == 'confirmed')
have, lack = MS.roles_for(None, 'radial-outer-rotor-spm')
hx, lx = MS.roles_for(None, 'axial-dual-stator')
check('material roles are asked the same way of every kind: the radial PM motor has magnet and conductor choices, the '
      'axial SRM steel, sheet, anneal, potting and former, and each role without choices says why',
      {h_['role'] for h_ in have} == {'magnet', 'conductor'} and {h_['role'] for h_ in hx} == {
          'core-steel', 'sheet', 'anneal', 'potting', 'former'} and all(l_['why'] for l_ in lack + lx)
      and next(l_ for l_ in lx if l_['role'] == 'magnet')['why'] == 'no magnets')
ms = MS.material_search(None)
r0 = ms['rows'][0]
check('JM1 for the arm drive unit purpose: 18 combinations (9 magnets x 2 conductors), every one kept; the as-built '
      'copper and NdFeB leads with margin 0.964 at its own firmware rating', ms['ok'] and ms['n'] == 18 and sum(
          ms['counts'].values()) == 18 and r0['code'] == 'conductor=copper/magnet=ndfeb' and abs(r0['margin'] - 0.964)
      < 2e-3 and ms['standing'] == 'confirmed', (ms.get('counts'), r0.get('code'), r0.get('margin')))
ab = MS.material_search(None, material_policy='abundant-only', roles='magnet')
check('abundant-only marks the reference-only magnet not-met and still lists it; one role varied gives 9 rows',
      ab['n'] == 9 and 'reference only' in next(r_ for r_ in ab['rows'] if r_['choices']['magnet'] == 'ndfeb')['why'])
check('a purpose with no request is refused saying it is asserted and where its numbers would come from',
      'asserted' in MS.material_search(None, purpose='mdp-gantry-axis').get('refusal', ''))
mgr = _types.SimpleNamespace(objectTables={'MechanicalMotorCandidate': {}})


class _Cand:
    def __init__(self, name='', manager=None, **k):
        self.__dict__.update(k, name=name, notes='')
        manager.objectTables['MechanicalMotorCandidate'][name] = self


import motors.objects.drive_unit.MechanicalMotorCandidate  # noqa: E402,F401
_MC = sys.modules['motors.objects.drive_unit.MechanicalMotorCandidate']
_keep, _MC.MechanicalMotorCandidate = _MC.MechanicalMotorCandidate, _Cand
sv = MS.material_search(mgr, roles='magnet', save='0', save_as='mmc-test-arm')
_MC.MechanicalMotorCandidate = _keep
look = MS.purpose_solutions(mgr, 'mdp-arm-drive-unit')['purposes'][0]
check('what an assembly looks up: the purpose, its standing, its requests, the units that serve it and the candidate '
      'saved for it', sv.get('written') == 'created' and look['standing'] == 'confirmed' and {
          u_['name'] for u_ in look['drive_units']} == {'mdu-yh-jm1', 'mdu-yh-jm2'} and [
              c_['name'] for c_ in look['motor_candidates']] == ['mmc-test-arm'], (sv.get('written'), look))
allp = MS.purpose_solutions(None)
check('the purposes list apart as confirmed and asserted', allp['confirmed'] == ['mdp-arm-drive-unit', 'mdp-small-servo-arm-joint'] and set(
    allp['asserted']) == {'mdp-gantry-axis', 'mdp-lift-axis'} and is_read_only(MS.purpose_solutions))

# the specific motor search: shape numbers of a kind of motor, and the trends kept
from motors.custom import motor_shape_trends as MT  # noqa: E402
sp = MT.parameters_for(None, 'radial-outer-rotor-spm')
check('shape numbers are rows of one kind of motor, each with a path, what it trades and which details see it; a '
      'kind that has not joined has none', len(sp) == 8 and all(r_['path'] and r_['trades'] and json.loads(
          r_['seen_by_json']) for r_ in sp) and MT.parameters_for(None, 'axial-dual-stator') == [])
tr = MT.shape_trends(None)
by = {r_['parameter']: r_ for r_ in tr['trends']}
check('JM1 for the arm drive unit, card: the base is the common search\'s 0.964; wider and thicker magnets and a '
      'smaller gap raise the margin, and the two step sizes agree', tr['ok'] and abs(tr['base_result'] - r0['margin'])
      < 1e-9 and by['magnet-width']['direction'] == 'raise' and by['magnet-thickness']['direction'] == 'raise'
      and by['gap']['direction'] == 'lower' and all(r_['status'] == 'ok' for r_ in (
          by['magnet-width'], by['magnet-thickness'], by['gap'])) and abs(by['magnet-width']['sensitivity'] - 0.534)
      < 5e-3, {k_: (v_['status'], v_['sensitivity']) for k_, v_ in by.items()})
check('a magnet twice as heavy per share is said so beside the gain (magnet mass sensitivity 1), and the strongest '
      'clean trend is the suggested next move', abs(by['magnet-width']['others']['magnet_kg'] - 1.0) < 1e-6
      and tr['next']['parameter'] == 'magnet-width')
check('a number the card does not see is marked not-seen, never zero',
      by['rotor-shell']['status'] == 'not-seen' and by['rotor-shell']['sensitivity'] is None
      and by['tooth-width']['status'] == 'not-seen' and by['tooth-width']['sensitivity'] is None,
      (by['rotor-shell']['status'], by['tooth-width']))
mgr2 = _types.SimpleNamespace(objectTables={})


class _Tr:
    def __init__(self, name='', manager=None, **k):
        self.__dict__.update(k, name=name)
        manager.objectTables['MechanicalMotorShapeTrend'][name] = self


import motors.objects.drive_unit.MechanicalMotorShapeTrend  # noqa: E402,F401
_MT = sys.modules['motors.objects.drive_unit.MechanicalMotorShapeTrend']
_keep2, _MT.MechanicalMotorShapeTrend = _MT.MechanicalMotorShapeTrend, _Tr
w1 = MT.shape_trends(mgr2, parameters='gap,magnet-width', check='no')
w2 = MT.shape_trends(mgr2, parameters='gap', check='no', patch='{"magnet": "opt-sintered-hexaferrite"}')
w3 = MT.shape_trends(mgr2, parameters='gap', check='no')
_MT.MechanicalMotorShapeTrend = _keep2
kept = MT.trends_kept(mgr2, purpose='mdp-arm-drive-unit')
check('trends are kept as rows: a rerun replaces its row, another magnet is its own row, and the kept trends read back '
      'by use case with the next move', [x_['did'] for x_ in w1['written']] == ['created', 'created'] and w2[
          'written'][0]['did'] == 'created' and w3['written'][0]['did'] == 'updated' and kept['n'] == 3 and len(
              kept['next_by_use_case']) == 2 and is_read_only(MT.trends_kept), (kept['n'], kept['next_by_use_case']))
check('an asserted use case with no request has no trends to take: refused saying so',
      'asserted' in MT.shape_trends(None, purpose='mdp-lift-axis').get('refusal', ''))

# the joints of an open arm as requests: can a drive unit of ours stand in for the bought actuator
def _sub(u_, q_):
    r_ = C.drive_couplings(None, u_, 'mdr-openarm-%s-joint' % q_)
    return r_, {i_['quantity']: i_ for c_ in r_['interconnects'] for i_ in c_['items']}


sw, iw = _sub('mdu-yh-jm1', 'wrist')
check('JM1 at the OpenArm wrist joint: the continuous torque is there (0.386 against 0.383 N m at the motor), the '
      'speed is not (37.7 against 100.5 rad/s) and the peak is over the driver; kept as not-met with each reason',
      sw['status'] == 'not-met' and iw['continuous motor torque at rated']['status'] == 'ok'
      and iw['motor speed at rated']['status'] == 'not-met' and abs(iw['motor speed at rated']['given'] - 37.7) < 0.1
      and iw['driver current at peak']['status'] == 'not-met', {k_: v_['status'] for k_, v_ in iw.items()})
se, ie = _sub('mdu-yh-jm2', 'elbow')
check('JM2 at the OpenArm elbow joint: continuous torque and gears hold, speed reaches 89.6 of 129.3 rad/s, its '
      'unstated size stays unknown', ie['continuous motor torque at rated']['status'] == 'ok' and ie[
          'bending margin at peak']['status'] == 'ok' and ie['motor speed at rated']['status'] == 'not-met' and ie[
              'diameter_mm']['status'] == 'unknown', {k_: v_['status'] for k_, v_ in ie.items()})

n_ok = sum(1 for _, ok in CHECKS if ok)
print('%d/%d checks passed' % (n_ok, len(CHECKS)))
sys.exit(0 if n_ok == len(CHECKS) else 1)
