"""
@module motors.motor_engine_selftest

Arc mdg (mdg-1): the motor engine's one shape, its radial surface-PM model at both levels of detail, and the drive
couplings read through it. The field checks take about two minutes.
Run: PYTHONPATH=.:modules:polariApiServer python3 modules/motors/motor_engine_selftest.py
"""
import json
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
check('a kind whose model is not joined to the engine is refused, naming its own model', 'not-joined' in why_nj
      and 'motors.custom.axf_srm' in why_nj, why_nj)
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

n_ok = sum(1 for _, ok in CHECKS if ok)
print('%d/%d checks passed' % (n_ok, len(CHECKS)))
sys.exit(0 if n_ok == len(CHECKS) else 1)
