"""
@module motors.motor_engine_selftest

Arc mdg (mdg-1): the motor engine's one shape, its radial surface-PM model at both levels of detail, and the drive
couplings read through it. The field checks take about two minutes.
Run: PYTHONPATH=.:modules:polariApiServer python3 modules/motors/motor_engine_selftest.py
"""
import json
import math
import sys

CHECKS = []


def check(name, ok, extra=''):
    CHECKS.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + ((' :: ' + str(extra)) if extra and not ok else ''), flush=True)


from motors.custom import drive_couplings as DC, motor_engine as ME, spm_iron as I, spm_radial as S, spm_thermal as TH  # noqa: E402
from motors.objects.drive_unit import MechanicalMotorCandidate  # noqa: E402
from motors.custom import spm_fem as F  # noqa: E402
from motors import drive_interconnect_seed as DIS  # noqa: E402
import types  # noqa: E402

U1, FE = 'mdu-yh-jm1', 'opt-sintered-hexaferrite'
near = lambda a, b, rel=1e-3: abs(a / b - 1) < rel  # noqa: E731

C, design, _ = ME.unit_conditions(None, U1, 24.0)
card, ask, why = ME.open_motor(None, design, C)
check('the card answers with every field of the shape', why is None and all(f in card for f in ME.FIELDS), why)
c, th = S.spm_card(None, design)['card'], TH.thermal_card(None, U1)
a = ask(c['torque_rated_nm'], 36.0)
check('it carries the cards\' own numbers', card['winding']['kt_nm_a_peak'] == c['kt_nm_a_peak']
      and a['heat_limited_torque_nm'] == th['rows'][1]['motor_torque_nm'] and near(a['current_a_peak'], c['i_rated_a_peak'])
      and near(a['speed_reachable_rad_s'], c['by_mu_r'][0]['speed_at_rated_rad_s']))
check('the curve ends at no load with nothing left', near(card['curve'][-1]['speed_rad_s'], c['speed_no_load_rad_s'])
      and abs(card['curve'][-1]['continuous_torque_nm']) < 1e-6)
check('what the card leaves out is null and named', card['curve'][1]['heat_w']['stator_steel'] is None
      and any('steel loss' in g for g in card['gaps']))
check('sizes come from the section', near(card['dims']['outer_d_mm'], 49.0) and near(card['dims']['bore_d_mm'], 25.0))
C2, d2, _ = ME.unit_conditions(None, 'mdu-yh-jm2', 24.0)
b2 = ME.open_motor(None, d2, C2)[0]
check('JM2 end turns: within 10 % of the 19 mm in the published stator', near(b2['dims']['length_over_end_turns_mm'], 19.0, 0.1))
check('the motor is a small share of the 360 g unit', 0.05 < card['masses']['active_kg'] < 0.36)
v = ME.open_motor(None, design, C, {'magnet': FE})[0]
w = S.spm_variants(None, design, 'magnet')['rows']
check('a patch gives the variant sweep\'s number', near(v['winding']['kt_nm_a_peak'], next(
    r for r in w if 'sintered-hexaferrite' in r['code'])['kt_nm_a_peak']))

# refusals by name
class _M:
    def __init__(self, cls=None, **row):
        self.objectTables = {cls: {'x': type('R', (), row)()}} if cls else {}


m = _M('MotorDesignDefinition', name='x-srm', topology='axial-flux-srm', params_json='{}', drive_json='{}')
check('a family with no model yet is refused by name', 'axial-flux-srm' in (ME.open_motor(m, 'x-srm', C)[2] or ''))
check('unknown design, detail and cooling are refused', all(ME.open_motor(None, *x)[2] for x in (
    ('none', C), (design, C, None, 'best'), (design, dict(C, cooling='ice')))))
gens = ME.generators(None)
check('motor generators are rows: every seeded design topology has one, the built one names a function that exists', {
    'radial-outer-rotor-spm', 'axial-dual-rotor-coreless', 'axial-dual-stator', 'radial-dual-salient', 'radial-dspm',
    'axial-dspm'} <= set(gens) and all(callable(F._call(g['model_ref'])) for g in gens.values() if g['status'] == 'built')
    and all(__import__('importlib').import_module(g['own_model']) for g in gens.values()))
m2 = types.SimpleNamespace(objectTables={'MotorDesignDefinition': {'x': types.SimpleNamespace(
    name='x-axsrm', topology='axial-dual-stator', params_json='{}')}})
why_nj = ME.open_motor(m2, 'x-axsrm', C)[2] or ''
check('a design its own model cannot read is refused in that model\'s words', 'motors.custom.axf_srm:srm_card' in why_nj
      and 'missing' in why_nj, why_nj)
m3 = types.SimpleNamespace(objectTables={'MechanicalMotorGenerator': {'g': types.SimpleNamespace(
    name='mmg-x', label='', topology='radial-dual-salient', motor_kind='', model_ref='', own_model='motors.custom.rsrm',
    status='not-joined', basis='not yet', details_json='[]', stator_tooth_generators_json='[]', parameters_json='{}')}})
why_nj2 = ME.open_motor(m3, 'rsrm-6s4r-lam05-mild', C)[2] or ''
check('a kind whose generator row is not joined is refused, naming its own model', 'not-joined' in why_nj2
      and 'motors.custom.rsrm' in why_nj2, why_nj2)
# our own motors, joined through their cards
from motors.custom import motor_engine_card as MC  # noqa: E402
OC = MC.own_conditions(24.0)
check('every kind of motor we design is joined: its generator row is built and names the card adapter', all(
    gens[t]['status'] == 'built' and gens[t]['model_ref'] == 'motors.custom.motor_engine_card:open_motor' and json.loads(
        gens[t]['parameters_json'])['card_ref']['default'] for t in (
            'axial-dual-rotor-coreless', 'axial-dual-stator', 'radial-dual-salient', 'radial-dspm', 'axial-dspm')))
rr, rask, rwhy = ME.open_motor(None, 'rsrm-6s4r-lam05-mild', OC)
check('our radial reluctance motor opens in the engine\'s shape, on its own heat path, and its curve ends at the '
      'card\'s validity edge', rwhy is None and rr['status'] == 'ok' and rr['conditions']['heat_path'] == 'own model'
      and rr['conditions']['limit_c'] == 50.0 and rr['dims']['outer_d_mm'] == 80.0 and rr['masses']['magnet_kg'] == 0.0
      and abs(rr['curve'][-1]['speed_rad_s'] - rr['limits']['valid_speed_max_rad_s']) < 1e-3
      and rr['limits']['base_speed_rad_s'] > rr['limits']['valid_speed_max_rad_s'], rwhy)
t0, wv = rr['curve'][0]['continuous_torque_nm'], rr['limits']['valid_speed_max_rad_s']
a_in, a_peak, a_fast = rask(t0 / 2, wv / 2), rask(2 * t0, None), rask(t0 / 2, 3 * wv)
check('asked inside its curve it answers; a peak above the curve or a speed past the edge is not modelled, never zero',
      a_in['driver_ok'] is True and abs(a_in['heat_limited_torque_nm'] - t0) < 1e-12 and a_peak['driver_ok'] is None
      and a_peak['speed_reachable_rad_s'] is None and a_fast['heat_limited_torque_nm'] is None
      and a_fast['speed_reachable_rad_s'] is None and 'not modelled' in a_fast['heat_note'], (a_in, a_peak, a_fast))
r2x = ME.open_motor(None, 'rsrm-6s4r-lam05-mild', OC, {'stack_mm': {'x': 2}})[0]
check('a patch reaches the own model (a stack twice as long gives more torque and mass) and the stored design is '
      'untouched', r2x['curve'][0]['continuous_torque_nm'] > 1.5 * t0 and r2x['masses']['active_kg'] > rr['masses'][
          'active_kg'] and ME.open_motor(None, 'rsrm-6s4r-lam05-mild', OC)[0]['curve'][0]['continuous_torque_nm'] == t0)
pm, pask, pwhy = ME.open_motor(None, 'axf-v1909-n50-2ph', OC)
check('our coreless axial PM motor opens too: its curve runs to its no-load speed and its NdFeB magnet is marked '
      'reference only', pwhy is None and pm['limits']['no_load_speed_rad_s'] == pm['curve'][-1]['speed_rad_s']
      and pm['curve'][-1]['continuous_torque_nm'] == 0.0 and pm['materials']['reference_only'] is True, pwhy)
check('the levels of detail a kind answers at come from its generator row: field is refused for a reluctance motor, '
      'naming card and drive; a free winding is refused saying what is missing',
      'card or drive' in (ME.open_motor(None, 'rsrm-6s4r-lam05-mild', OC, None, 'field')[2] or '')
      and 'not behind the' in (ME.open_motor(None, 'rsrm-6s4r-lam05-mild', OC, None, 'card', {'copper_share': 0.4})[2]
                               or ''))
# detail drive: the campaign's step-by-step drive simulation, speed by speed
check('a design row with no campaign description is refused at detail drive, pointing at card',
      'campaign description' in (ME.open_motor(None, 'rsrm-6s4r-lam05-mild', OC, None, 'drive')[2] or ''))
lead = {r_['name']: r_ for r_ in DIS.SEED_CAMPAIGN_LEADER_DESIGNS}
check('the four search leaders are design rows, one per kind, each holding the campaign design, its fixed conditions '
      'and where it came from', {r_['topology'] for r_ in lead.values()} == {
          'axial-dual-stator', 'radial-dual-salient', 'axial-dspm', 'radial-dspm'} and all(
              {'adapter', 'design', 'fixed', 'source'} <= set(json.loads(r_['params_json'])['campaign'])
              for r_ in lead.values()))
_calls = []


def _fake_gates(design, fixed):
    return [dict(ok=design.get('wire_awg') != 99, why='wire too thin')], dict(case_od_mm=80.0, winding=dict(turns=50))


def _fake_drive(design, der, fixed, corner, numeric):
    _calls.append(corner)
    if corner['speed_rpm'] > 3000:
        return dict(ok=False, error='past the eddy edge')
    faces = (design.get('gang') or {}).get('faces', 0)             # a unit with neighbours holds less
    return dict(ok=True, usable_torque_nm=0.05 * corner['supply_v'] / 24.0 * (1 - 0.1 * faces), i_peak_a=3.0,
                copper_loss_w=5.0, hot_spot_c=90.0, limits=['driver cap'], body_length_mm=40.0, mass_kg=1.0)


sys.modules['_mdg_fake'] = types.SimpleNamespace(gates=_fake_gates, drive=_fake_drive)
gk = json.loads(gens['radial-dual-salient']['parameters_json'])
gk['drive_ref']['default'], gk['gates_ref']['default'] = '_mdg_fake:drive', '_mdg_fake:gates'
gk['drive_speeds_rpm']['default'] = [600.0, 3000.0, 5400.0]
m4 = types.SimpleNamespace(objectTables={'MechanicalMotorGenerator': {'g': types.SimpleNamespace(**dict(
    gens['radial-dual-salient'], parameters_json=json.dumps(gk)))}})
dr, dask, dwhy = ME.open_motor(m4, 'srx6-srm-radial-speed-s1', MC.own_conditions(36.0), None, 'drive')
check('detail drive asks the named campaign function once per speed at the supply given, keeps a refused speed as a '
      'point with torque 0 and its reason, and answers in the engine\'s shape', dwhy is None and len(_calls) == 3
      and all(c_['supply_v'] == 36.0 for c_ in _calls) and [round(p_['continuous_torque_nm'], 4) for p_ in dr['curve']]
      == [0.075, 0.075, 0.0] and 'eddy edge' in dr['curve'][2]['limited_by'] and dr['detail'] == 'drive'
      and dr['conditions']['heat_path'] == 'own model' and dr['limits']['driver_i_max_a_peak'] == 3.0, dwhy)
w600 = 600 * 2 * 3.141592653589793 / 60
a_d, a_lo, a_pk = dask(0.05, 2 * w600), dask(0.05, w600 / 2), dask(0.2, 2 * w600)
check('asked between simulated speeds it interpolates; below the lowest speed or above the curve it is not modelled',
      a_d['driver_ok'] is True and abs(a_d['heat_limited_torque_nm'] - 0.075) < 1e-9 and a_lo['heat_limited_torque_nm']
      is None and 'not modelled' in a_lo['heat_note'] and a_pk['driver_ok'] is None, (a_d, a_lo, a_pk))
check('a patch changes a campaign design choice; a key that is not one, or a design the gates refuse, is refused',
      'not a design choice' in (ME.open_motor(m4, 'srx6-srm-radial-speed-s1', OC, {'stack_mm': 3}, 'drive')[2] or '')
      and 'wire too thin' in (ME.open_motor(m4, 'srx6-srm-radial-speed-s1', OC, {'wire_awg': 99}, 'drive')[2] or ''))
# ---- a gang of our own motors as one motor, and a whole drive unit solved from it
gr, gask, gwhy = ME.open_gang(m4, 'srx6-srm-radial-speed-s1', MC.own_conditions(36.0), 8, 'mgc-spaced', detail='drive')
gp = gr['curve'][0] if gr else {}
check('a spaced gang of 8 is run once per place (2 end units with one facing face, 6 middle with two), the torques '
      'add up place by place, the current stays per unit, and its length is 8 units and 7 gaps',
      gwhy is None and [(u_['position'], u_['count']) for u_ in gp['units']] == [('end', 2), ('middle', 6)]
      and abs(gp['continuous_torque_nm'] - (2 * 0.075 * 0.9 + 6 * 0.075 * 0.8)) < 1e-9 and gp['current_a_peak'] == 3.0
      and gr['dims']['length_over_end_turns_mm'] == 8 * 40.0 + 7 * 8.0 and gr['gang']['drivers'] == 8
      and abs(gr['masses']['active_kg'] - 8.0) < 1e-9, (gwhy, gp))
ga = gask(0.3, 2 * w600)
check('asked at a point, the gang splits the torque by what each place can hold and answers with the sum',
      abs(ga['heat_limited_torque_nm'] - gp['continuous_torque_nm']) < 1e-9 and ga['driver_ok'] is True
      and gask(9.0, 2 * w600)['driver_ok'] is None, ga)
check('a gang cooling case that tells the model about neighbours is refused at a detail it is not answered at; an '
      'unknown case is refused by name',
      'detail drive' in (ME.open_gang(m4, 'srx6-srm-radial-speed-s1', OC, 4, 'mgc-touching', detail='card')[2] or '')
      and 'mgc-none' in (ME.open_gang(m4, 'srx6-srm-radial-speed-s1', OC, 4, 'mgc-none', detail='drive')[2] or ''))
from motors.custom import campaign_srm as CS, drive_unit_solve as DUS, drive_box as DB  # noqa: E402
_c = dict(outer_diameter_mm=97.0, body_length_mm=41.0)
_sh = [CS.spaced_h_a(_c, dict(faces=2, gap_mm=g_), 1.0, 40.0, 80.0)[0] for g_ in (0.0, 4.0, 8.0, 25.0)]
check('a unit between two neighbours keeps more of its cooling the wider the gap, never all of it, and with no gap '
      'only its rim; an end unit keeps more than a middle one', _sh == sorted(_sh) and _sh[-1] < 1.0
      and abs(_sh[0] - 41.0 / (41.0 + 48.5)) < 1e-9
      and CS.spaced_h_a(_c, dict(faces=1, gap_mm=8.0), 1.0, 40.0, 80.0)[0] > _sh[2], _sh)
check('a solid shaft in torsion: 40 N m at 150 MPa needs 11.07 mm', abs(DB.shaft_d_mm(40.0, 150.0) - 11.0736) < 1e-3)
sv = DUS.solve(m4, motor_design='srx6-srm-radial-speed-s1', motor_count=8, bus_v=36, reduction=30)
sb = sv.get('box') or {}
check('a whole drive unit for the shoulder on the base from 8 of our motors: the reduction asked, planetary stages '
      'sized and checked at the request\'s fatigue margin of 3, the parts laid out in an open frame with their lengths '
      'adding up, a 17 mm output shaft at the same margin, and '
      'every interconnect given a status; the unit comes back as drive unit fields', sv.get('ok')
      and abs(sv['gearbox']['ratio'] / 30 - 1) <= 0.02 and sv['gearbox']['min_bending_margin'] >= 3.0
      and sb['output_shaft']['d_mm'] == 17 and abs(sb['body_length_mm'] - (12 + 6 + 376 + 6 + sv['gearbox']['length_mm']
                                                                         + 6)) < 1e-6
      and sv['unit']['motor_count'] == 8 and sv['unit']['motor_gang_cooling'] == 'mgc-spaced'
      and len(sv['couplings']['interconnects']) == 7, sv.get('refusal') or sv.get('status'))
env = next(i_ for i_ in sv['couplings']['interconnects'] if i_['kind'] == 'mdi-envelope-parts-case') if sv.get('ok') else {}
check('resting on the base, mass is not a limit and the room is not stated: mass passes whatever it is, size stays '
      'unknown', {i_['quantity']: i_['status'] for i_ in env.get('items', [])[:3]} == {
          'diameter_mm': 'unknown', 'length_mm': 'unknown', 'mass_g': 'ok'}, env.get('items'))
check('a request that leaves the supply open needs one; a unit is not solved without a motor design',
      'bus_v' in DUS.solve(m4, motor_design='x')['refusal'] and 'motor_design' in DUS.solve(m4, bus_v=36)['refusal'])
tg = {r['name']: r for r in DIS.SEED_STATOR_TOOTH_GENERATORS}
check('stator tooth generators are rows: one default, every built one names functions that exist', sum(
    1 for r in tg.values() if r['is_default']) == 1 and all(callable(F._call(r[k])) for r in tg.values()
                                                             if r['status'] == 'built' for k in ('prepare_ref', 'regions_ref')))
P1 = S._j(S.named(None, 'MotorDesignDefinition', design)['params_json'])
F1 = dict(P1['fem_section'], tooth_width_frac=0.45)
iron = dict(mu_r=1000.0)
base = F.section(P1, F1, 0.0, iron)
named_ = F.section(dict(P1, stator_tooth_generator='mst-parallel-shoe'), F1, 0.0, iron)
open_ = F.section(dict(P1, stator_tooth_generator='mst-straight-open'), F1, 0.0, iron)
check('naming the default tooth generator changes nothing in the section', json.dumps(base, default=str, sort_keys=True)
      == json.dumps(named_, default=str, sort_keys=True))


def _shoe_widths(sec):
    regs = sec['regs']
    xs = sorted({round(r['x0'], 9) for r in regs if 'y0' in r})
    return regs, xs


rb, _ = _shoe_widths(base)
ro, _ = _shoe_widths(open_)
check('the straight open tooth has the same blocks with the shoe as wide as the body (iron area at the gap falls)',
      len(rb) == len(ro) and sum((r['y1'] - r['y0']) * (r['x1'] - r['x0']) for r in ro if r.get('mu_r') != 1.0) < sum(
          (r['y1'] - r['y0']) * (r['x1'] - r['x0']) for r in rb if r.get('mu_r') != 1.0))
so = ME.open_motor(None, design, C, {'stator_tooth_generator': 'mst-straight-open'})
check('a design patched to the straight open tooth answers at card detail in the same shape', so[2] is None
      and all(f in so[0] for f in ME.FIELDS), so[2])
bad_t = None
try:
    ME.open_motor(None, design, C, {'stator_tooth_generator': 'mst-tapered'})
except ValueError as e_:
    bad_t = str(e_)
check('a tooth generator not built yet is refused by name', bad_t and 'not-built' in bad_t, bad_t)
check('a free winding is refused at card detail', ME.open_motor(None, design, C, None, 'card', dict(
    copper_share=.4, design_speed_rad_s=36.))[2])
check('a half-stated free winding is refused', not ME.motor_analysis(None, copper_share='0.4')['ok'])
J = ME.motor_analysis(None, U1, torque_nm='0.2', speed_rad_s='36')
check('the analysis answers and is JSON', J['ok'] and J['asked']['driver_ok'] and json.dumps(J))
row = MechanicalMotorCandidate(name='c')
check('the row class holds every field', all(hasattr(row, k + '_json') for k in (
    'patch', 'conditions', 'dims', 'masses', 'materials', 'winding', 'limits', 'curve', 'gaps')))
man = json.load(open('modules/motors/polari-app.json'))
check('the manifest lists it', 'MechanicalMotorCandidate' in man['classes']
      and 'objects/drive_unit/MechanicalMotorCandidate' in man['files']['objects'])

# field: the same assumptions as the shape search give the same operating point from the speed-independent scans
_u, T, P, cond, phi, ratio = I.base(None, U1)
mag, _ = S.magnet_props(None, P['magnet'])
E = P['electrical']
o = I.operating_point(P, mag, T, T['cooling'][1], E['rated_rad_s'], phi, cond, E['v_limit_ratio'] * 24.0, E['i_max_a_peak'])
free, fask, why = ME.open_motor(None, design, C, None, 'field', dict(copper_share=phi, design_speed_rad_s=36.0))
check('field: matches the one-speed solve of the shape search', why is None and near(
    fask(None, 36.0)['heat_limited_torque_nm'], o['shaft_torque_nm'], 2e-3) and near(
    free['winding']['turns_per_coil'], o['turns_max'], 2e-3), (why, o['shaft_torque_nm']))
own, oask, why = ME.open_motor(None, design, C, None, 'field')
check('field: the stated K_t and resistance both come back', near(own['winding']['kt_nm_a_peak'], E['kt_nm_a_peak'])
      and near(own['winding']['r_ph_20c_ohm'], E['r_ll_ohm'] / 2))
cv = own['curve']
check('field: torque never rises with speed, peak is never under continuous', all(
    x['continuous_torque_nm'] >= y['continuous_torque_nm'] - 1e-9 for x, y in zip(cv, cv[1:]))
    and all(x['peak_torque_nm'] >= x['continuous_torque_nm'] - 1e-9 for x in cv))
pt = cv[2]
back = oask(pt['continuous_torque_nm'], pt['speed_rad_s'])
check('field: asking for a curve point gives that point back', near(back['current_a_peak'], pt['current_a_peak'])
      and (pt['limited_by'] != 'voltage' or near(back['speed_reachable_rad_s'], pt['speed_rad_s'])), back)
check('field: more than the driver can give is said so', oask(10.0, 10.0)['driver_ok'] is False)
top = oask(own['curve'][0]['peak_torque_nm'] * 1.05, None)
check('field: a current the bus cannot push hot reaches no speed', top['driver_ok'] and top['speed_reachable_rad_s'] == 0.0, top)
check('couplings: an unknown detail is refused', not DC.drive_couplings(None, U1, detail='best')['ok'])

# which of our own motors could drive a request, and through what ratio
from motors.custom import motor_engine_fit as MF  # noqa: E402
from polariNoCode.analysis_calls import is_read_only as _iro  # noqa: E402
pt = MF._point([(0.0, 1.0), (100.0, 1.0), (200.0, 0.4), (300.0, 0.0)], dict(point='p', output_torque_nm=4.0,
                                                                         output_speed_rad_s=20.0))
check('a duty point against a motor curve: 100 W on the curve over 80 W asked is margin 1.25 at ratio 5, and the '
      'ratio window is every ratio whose curve point still carries it', pt['status'] == 'fits' and abs(
          pt['power_margin'] - 1.25) < 1e-12 and pt['ratio_at_best'] == 5.0 and pt['ratio_window'] == [5.0, 10.0], pt)
fit = MF.motor_for_request(None, 'mdr-openarm-wrist-joint', designs='rsrm-6s4r-lam05-mild,axf-v1909-n50-2ph,none')
fb = {r_['design']: r_ for r_ in fit['rows']}
check('our own designs against the OpenArm wrist joint: each kept with its power margin, best first, peak points '
      'named as not modelled; read-only', fit['ok'] and set(fb) == {'rsrm-6s4r-lam05-mild', 'axf-v1909-n50-2ph'}
      and all(r_['status'] == 'short' and 0 < r_['power_margin'] < 1 for r_ in fb.values())
      and fit['rows'][0]['design'] == 'axf-v1909-n50-2ph' and fit['peak_points_not_modelled'] == ['peak']
      and fb['axf-v1909-n50-2ph']['size']['diameter_mm']['inside'] is False and _iro(MF.motor_for_request),
      {k_: (v_['status'], v_['power_margin']) for k_, v_ in fb.items()})

from motors.custom import drive_unit_solve as _DS  # noqa: E402
from motors.custom import spm_radial as _S  # noqa: E402
_Rc = _S.named(None, 'MechanicalDriveRequest', 'mdr-own-arm-elbow-by-cord')
_Rd, _cord = _DS.at_the_drum(None, _Rc, '2.0', '1.111')
_d = json.loads(_Rd['duty_json'])
_Rs, _none = _DS.at_the_drum(None, _S.named(None, 'MechanicalDriveRequest', 'mdr-own-arm-shoulder-on-base'))
check('a cord-connected request is solved at the drum: torque / 2, speed x 2, the drum turns as given; a joint-mounted '
      'one is left alone', abs(_d[0]['output_torque_nm'] - 4.5) < 1e-9 and abs(_d[1]['output_torque_nm'] - 13.5) < 1e-9
      and abs(_d[0]['output_speed_rad_s'] - 2 * json.loads(_Rc['duty_json'])[0]['output_speed_rad_s']) < 1e-9
      and json.loads(_Rd['position_json'])['absolute_output_turns'] == 1.111 and _cord['drum_turns_per_joint_turn'] == 2.0
      and _none is None and _Rs['name'] == 'mdr-own-arm-shoulder-on-base')

_Rp, _pl = _DS.with_passed_cords(None, _Rs, '[{"request": "mdr-openarm-elbow-joint", "share": 0.3}]')
_dp = {p['point']: p['output_torque_nm'] for p in json.loads(_Rp['duty_json'])}
check('cords passing a joint add their share of the torque they carry to its duty: shoulder 20 + 0.3 x 9, 40 + 0.3 x 27',
      abs(_dp['rated'] - 22.7) < 1e-9 and abs(_dp['peak'] - 48.1) < 1e-9 and len(_pl['added']) == 2
      and isinstance(_DS.with_passed_cords(None, _Rs, '[{"request": "nope", "share": 1}]')[1], str)
      and _DS.with_passed_cords(None, _Rs)[1] is None)

_Rh, _sh = _DS.one_of_several(_Rp, '2')
check('one of two equal units on a joint is solved for half of every duty torque, at the same speed',
      abs(json.loads(_Rh['duty_json'])[1]['output_torque_nm'] - 24.05) < 1e-9 and _sh['units'] == 2
      and json.loads(_Rh['duty_json'])[0]['output_speed_rad_s'] == json.loads(_Rp['duty_json'])[0]['output_speed_rad_s']
      and _DS.one_of_several(_Rp)[1] is None)

_Rc, _cc = _DS.with_carried(_Rp, '[{"name": "elbow unit", "torque_nm": 5.0}, {"name": "wrist unit", "torque_nm": -1.5}]')
check('weight carried beyond the request is added to every duty point, whatever its sign; none given changes nothing',
      all(abs(a['output_torque_nm'] - b['output_torque_nm'] - 6.5) < 1e-9
          for a, b in zip(json.loads(_Rc['duty_json']), json.loads(_Rp['duty_json'])))
      and _DS.with_carried(_Rp)[1] is None and isinstance(_DS.with_carried(_Rp, '[{"name": "x"}]')[1], str))

check('a duty that is not a list of duty points is refused before anything is solved',
      _DS.solve(None, duty='{"x": 1}', motor_design='x').get('refusal', '').startswith('duty:'))

from motors.custom import srm_standstill as _SS  # noqa: E402


class _Map:                                   # a made-up map: each phase pulls over half a tooth pitch, as a sine
    def torque(self, phi, i):
        return i * math.sin(4 * phi)


_th, _one, _two, _help = _SS.torque_at_rest(_Map(), 4, 2.0, n_angles=361)
check('a rotor held still: one phase on gives the best phase at each angle, least where two phases cross '
      '(sin 30 deg of the top for three sine phases); every helping phase on gives more',
      abs(min(_one) - 2.0 * math.sin(math.radians(30))) < 0.02 and abs(max(_one) - 2.0) < 1e-3
      and all(b_ >= a_ - 1e-12 for a_, b_ in zip(_one, _two)) and max(_help) == 2)
check('a design with no campaign description is refused at rest, not guessed',
      not _SS.hold(None, 'no-such-design').get('ok'))

_crv = [(100.0, 0.28), (400.0, 0.05)]
_dty = [dict(point='hold', output_torque_nm=16.0, output_speed_rad_s=0.0),
        dict(point='rated', output_torque_nm=16.0, output_speed_rad_s=1.0)]
_r_hold, _ = _DS.ratio_best_worst_point(_crv, _dty, _dty[1], dict(ratio_scan_steps=300, hold_torque_nm=0.07))
_r_free, _ = _DS.ratio_best_worst_point(_crv, _dty[1:], _dty[1], dict(ratio_scan_steps=300))
check('a point held at rest is judged by what the motor holds still: holding a quarter of what it turns with, the '
      'reduction chosen is higher than without the point',
      _r_hold > _r_free * 1.5, (_r_hold, _r_free))

from motors.custom import motor_engine as _ME  # noqa: E402
_run = dict(design='d1', topology='t', model='m', detail='drive', status='ok', conditions=dict(bus_v=36.0), dims={},
            masses={}, rotor_inertia_kg_m2=1e-5, materials={}, winding={}, limits={}, gaps=[], basis='made up',
            patch={'gang': {'faces': 1, 'gap_mm': 8.0}},
            curve=[dict(speed_rad_s=100.0, continuous_torque_nm=0.2, current_a_peak=2.0),
                   dict(speed_rad_s=400.0, continuous_torque_nm=0.1, current_a_peak=2.0)],
            hold=dict(ok=True, hold_torque_worst_nm=0.07, hold_torque_mean_nm=0.12, current_a=2.1))
_kr, _ka, _kw = _ME.open_kept(None, _run, 'd1', dict(bus_v=36.0), {'gang': {'faces': 1, 'gap_mm': 8.0}})
check('a kept motor run answers without simulating: its curve between its speeds, its hold at rest, nothing '
      'outside its speeds', _kw is None and abs(_ka(None, 250.0)['heat_limited_torque_nm'] - 0.15) < 1e-9
      and _ka(None, 0)['heat_limited_torque_nm'] == 0.07 and _ka(None, 500.0)['heat_limited_torque_nm'] is None
      and _ka(0.05, 0)['driver_ok'] is True and _ka(0.08, 0)['driver_ok'] is None, _kw)
check('a kept run of another design, another supply or other design changes is refused, not bent to fit',
      all(_ME.open_kept(None, _run, d, dict(bus_v=v), pt)[2] for d, v, pt in (
          ('d2', 36.0, _run['patch']), ('d1', 24.0, _run['patch']), ('d1', 36.0, {}),
          ('d1', 36.0, {'gang': {'faces': 2, 'gap_mm': 8.0}})))
      and _ME.open_kept(None, 'mmc-no-such-row', 'd1', dict(bus_v=36.0), {})[2])
_ang = [90.0 * i / 120 for i in range(121)]


def _hd(amp):
    t_ = [amp * max(math.sin(math.radians(4 * (a_ - k_ * 30))) for k_ in range(3)) for a_ in _ang]
    return dict(hold_torque_worst_nm=min(t_), hold_torque_mean_nm=sum(t_) / len(t_), stroke_deg=30.0,
                torque_by_angle=dict(angle_deg=_ang, torque_nm=t_))


_al, _sp = _SS.gang_hold([_hd(1.0)] * 2, 'alike'), _SS.gang_hold([_hd(1.0)] * 2, 'spread')
check('two rotors set alike hold twice one motor\'s worst; spread half a stroke apart they hold more, and never '
      'more than their means added; without a torque-by-angle curve spreading is refused',
      abs(_al[0] - 1.0) < 1e-6 and _al[0] * 1.3 < _sp[0] <= _sp[1] + 1e-9 and abs(_sp[1] - _al[1]) < 0.01
      and _SS.gang_hold([dict(hold_torque_worst_nm=1, hold_torque_mean_nm=1)] * 2, 'spread')[0] is None
      and _SS.gang_hold([_hd(1.0)], 'sideways')[0] is None, (_al[:2], _sp[:2]))

check('a kept run is matched on its design changes as numbers: a gap that comes back from a stored row as the '
      'text 8.0 is the same gap', _ME.open_kept(None, _run, 'd1', dict(bus_v=36.0),
                                               {'gang': {'faces': '1', 'gap_mm': '8.0'}})[2] is None
      and _ME.open_kept(None, _run, 'd1', dict(bus_v=36.0), {'gang': {'faces': 1, 'gap_mm': '9.0'}})[2])
_slow = _ka(None, 50.0)
check('slower than a kept run\'s slowest speed there is no simulation: the answer is what is held at rest at the '
      'worst angle (the low side), said so, never the turning figure',
      _slow['heat_limited_torque_nm'] == 0.07 and 'below the slowest' in _slow['heat_note']
      and _ka(0.08, 50.0)['driver_ok'] is None and _ka(0.06, 50.0)['driver_ok'] is True, _slow)
from mech_gearbox.custom import gearbox as _GB  # noqa: E402
_r2, _r3 = _GB.reach(None, 'mgs-planetary-small')[0], _GB.reach(None, 'mgs-planetary-small-three-stage')[0]
check('a gear space says the most reduction its teeth make: one stage\'s most to the power of its stages; an '
      'unknown space is refused', _r2 and _r3 and abs(_r3 - _r2 ** 1.5) < 1e-6 * _r3
      and _GB.reach(None, 'mgs-no-such')[0] is None, (_r2, _r3))

n_ok = sum(1 for _, ok in CHECKS if ok)
print('%d/%d checks passed' % (n_ok, len(CHECKS)))
sys.exit(0 if n_ok == len(CHECKS) else 1)
