"""
@module motors.spm_radial_selftest

Arc mdu: the radial surface-PM card, its variant sweep and the mechanical drive unit card (motors.custom.spm_radial)
against what the YHorizon-JM sources state. Run: PYTHONPATH=.:modules:polariApiServer python3 modules/motors/spm_radial_selftest.py
"""
import importlib
import json
import math
import sys

CHECKS = []


def check(name, ok, extra=''):
    CHECKS.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + ((' :: ' + str(extra)) if extra and not ok else ''), flush=True)


from motors.custom import spm_radial as S  # noqa: E402
from motors.spm_radial_seed import SEED_SPM_DESIGNS, SEED_DRIVE_UNITS, SEED_SPM_VARIANT_AXES  # noqa: E402
from motors.stepper_seed import MOTORS_SEED_PAIRS  # noqa: E402

# 1. every seeded design and unit constructs (the topology tuple accepts all seeded topologies)
from motors.objects.motor.MotorDesignDefinition import MotorDesignDefinition  # noqa: E402
from motors.objects.drive_unit.MechanicalDriveUnitDefinition import MechanicalDriveUnitDefinition  # noqa: E402
bad = []
for cls_name, cls, rows in MOTORS_SEED_PAIRS:
    if cls_name in ('MotorDesignDefinition', 'MechanicalDriveUnitDefinition', 'MotorVariantAxis'):
        for r in rows:
            try:
                cls(**{k: v for k, v in r.items() if not k.startswith('_')})
            except Exception as e:  # noqa: BLE001
                bad.append((r['name'], str(e)))
check('every seeded design, drive unit and variant axis constructs', not bad, bad)
names = {r['name'] for p in MOTORS_SEED_PAIRS for r in p[2] if isinstance(r, dict) and 'name' in r}
check('the mdu analyses are seeded',
      {'motors-spm-card', 'motors-spm-variants', 'motors-drive-unit-card', 'motors-spm-field-check',
       'motors-drive-unit-thermal', 'motors-spm-ferrite-routes', 'motors-spm-speed-check',
       'motors-spm-shape-search'} <= names)
an = [r for p in MOTORS_SEED_PAIRS if p[0] == 'AnalysisDefinition' for r in p[2] if r['name'].startswith('motors-spm')
      or r['name'].startswith('motors-drive-unit')]
ok = True
for r in an:
    mod, fn = r['callable_ref'].split(':')
    ok = ok and callable(getattr(importlib.import_module(mod), fn, None))
check('their callable_refs resolve', ok and len(an) == 8)

# 2. physics pieces
w = S.winding_factor(24, 14)
check('24 slots / 28 poles: k_w = sin(14 pi/24)^2 = 0.933, balanced',
      abs(w['kw'] - math.sin(14 * math.pi / 24) ** 2) < 1e-3 and w['balanced'], w)
check('Carter: no slot opening -> 1, wider opening -> larger',
      abs(S.carter(7e-3, 1e-9, 3e-4) - 1) < 1e-6 and S.carter(7e-3, 2e-3, 3e-4) > S.carter(7e-3, 1e-3, 3e-4) > 1)

# 3. the as-built cards reproduce the stated K_t (calibration) and stay plausible
for d, kt in (('spm-yh-wk4310h-ref', 0.23), ('spm-yh-wk5515h-ref', 0.14)):
    c = S.spm_card(None, d)['card']
    check('%s: card ok, K_t reproduces the stated %.2f' % (d, kt), c['status'] == 'ok' and abs(c['kt_nm_a_peak'] - kt)
          < 1e-4, c.get('kt_nm_a_peak'))
    rc = c['calibration']['resistance_check']
    check('%s: back-solved turns imply a 0.1-1 mm wire for the stated R' % d, 0.1 < rc['implied_wire_d_mm'] < 1.0, rc)
    check('%s: NdFeB marked reference-only' % d, c['magnet']['reference_only'] is True)

# 4. drive units against the README
u1 = S.drive_unit_card(None, 'mdu-yh-jm1')
check('JM1: ratio 8, three planets build and clear', u1['ok'] and abs(u1['ratio'] - 8) < 1e-9
      and u1['stages'][0]['neighbour_ok'], u1.get('refusal'))
check('JM1: vernier span 3.875 output turns (README)', abs(u1['encoder_span']['output_turns'] - 3.875) < 1e-6)
check('JM1: the measured 5 N m does not exceed the ideal peak output torque',
      u1['output_torque_peak_nm'] >= 5.0, u1['output_torque_peak_nm'])
u2 = S.drive_unit_card(None, 'mdu-yh-jm2')
check('JM2: two stages give 240/7 (CFG_GEAR_RATIO)', u2['ok'] and abs(u2['ratio'] - 240 / 7) < 1e-5, u2.get('ratio'))
check('JM2: vernier span +/-0.452 output turns (README)',
      abs(u2['encoder_span']['output_turns'] / 2 - 0.452) < 1e-3, u2['encoder_span'])
u3 = S.drive_unit_card(None, 'mdu-yh-jm1', motor_design='spm-yh-wk5515h-ref')
check('a unit re-evaluates with another motor by name', u3['ok'] and u3['motor']['design'] == 'spm-yh-wk5515h-ref')

# 5. variants: every combination kept with a status; conductor scaling; ferrite below NdFeB
v = S.spm_variants(None, 'spm-yh-wk4310h-ref')
n_opts = 1
for a in SEED_SPM_VARIANT_AXES:
    if S.TOPOLOGY not in json.loads(a['topologies_json']):
        continue
    n_opts *= len(json.loads(a['options_json']))
check('every combination kept (%d)' % n_opts, v['n'] == n_opts and all(r['status'] in
      ('ok', 'bound', 'refused', 'unknown') for r in v['rows']))
row = {r['code']: r for r in v['rows']}
cu, al = row['cond=copper/magnet=ndfeb/hm=x1'], row['cond=aluminium/magnet=ndfeb/hm=x1']
from motors.custom.motor_winding import conductor_props  # noqa: E402
s_cu = conductor_props(None, 'opt-copper-magnet-wire')[0]['sigma_20c_s_m']
s_al = conductor_props(None, 'opt-aluminum-wire')[0]['sigma_20c_s_m']
check('aluminium: rated torque x sqrt(sigma_Al / sigma_Cu) at equal copper loss',
      abs(al['torque_rated_nm'] / cu['torque_rated_nm'] - math.sqrt(s_al / s_cu)) < 2e-3)
fe = row['cond=copper/magnet=sintered-hexaferrite/hm=x1']
check('sintered hexaferrite: K_t below NdFeB, thicker magnets raise it',
      fe['kt_nm_a_peak'] < cu['kt_nm_a_peak'] and row['cond=copper/magnet=sintered-hexaferrite/hm=x3']['kt_nm_a_peak']
      > fe['kt_nm_a_peak'])
check('a low-coercivity magnet is refused, not dropped', row['cond=copper/magnet=alnico/hm=x1']['status'] == 'refused')

# 6. gears (mdu-2): the NASA TP-1622 worked example, the CC BY planetary formula, a plain cantilever, the units
from gears.custom import gear_strength as G  # noqa: E402
nasa = [(G.friction(w, 0.0397, 50.0, vs, vt), f) for w, vs, vt, f in
        ((1892, 1.608, 10.51, 0.0279), (1892, 1.542, 10.53, 0.0282), (3785, 0.3418, 10.83, 0.0394))]
check('Benedict-Kelley friction matches NASA TP-1622 table III within 2 %', all(abs(a / b - 1) < 0.02 for a, b in nasa),
      nasa)
mesh = G.mesh_efficiency(48, 80, 3.175, 79.4, 130.2, 3785, 39.7, 2000 * math.pi / 30, 50.0)
check('NASA example: sliding-only mesh efficiency lies above the report\'s 99.34 % system figure and below 1',
      0.9934 < mesh['eta'] < 1.0, mesh)
flat = G.lewis([[9.0, 2.0], [9.5, 2.0], [10.0, 2.0]], 11.0, 10.0, 100.0, 5.0)
check('Lewis: a straight tooth is a cantilever, 6 F l / (b t^2) at the deepest section',
      abs(flat['stress_mpa'] / (6 * 100 * 2 / (5 * 4)) - 1) < 0.01 and flat['at_radius_mm'] == 9.0, flat)
for u in (u1, u2):
    g = u['gear_check']
    st = [s for k in ('rated', 'peak') for s in g[k]['stages']]
    check('%s: gear check runs, efficiency 0.90-0.99, output below ideal' % u['unit'],
          all(g[k]['status'] == 'ok' and 0.90 < g[k]['efficiency'] < 0.99 for k in g)
          and g['peak']['output_torque_nm'] < u['output_torque_peak_nm'], g['peak'].get('why'))
    check('%s: weakest section on the root side, contact reported without a made-up limit' % u['unit'],
          all(s['members']['sun']['at_radius_mm'] < s_['module_mm'] * s_['sun_teeth'] / 2 for s, s_ in
              zip(g['peak']['stages'], json.loads(next(r for r in SEED_DRIVE_UNITS if r['name'] == u['unit'])
                                                 ['gear_stages_json']))) and all(s['contact']['limit'] is None for s in st))
check('JM1: the measured 5 N m still fits after gear loss', u1['gear_check']['peak']['output_torque_nm'] >= 5.0)
gone = G.stage_check({'sun_teeth': 12}, 1.0, 1.0, {}, {})
check('a stage without tooth data is unknown, never guessed', gone['status'] == 'unknown')

# 7. the 2-D field check (mdu-3)
from motors.custom import spm_fem as F  # noqa: E402
from motors.spm_radial_seed import _WK5515H  # noqa: E402
g_ = dict(_WK5515H['fem_section'], tooth_width_frac=0.45)
ideal = dict(mu_r=5000.0)
a_, e_ = F.no_load(_WK5515H, g_, 0.39, 1.1, ideal, 6, 8)
check('field: three phases balanced', not e_ and max(a_['lam1'].values()) / min(a_['lam1'].values()) - 1 < 0.01, e_)
G_, W_ = S.geometry(_WK5515H), S.winding_factor(24, 14)
an_ = W_['kw'] * 8 * S._flux_per_pole(G_, S.field(G_, S.magnet_props(None, 'opt-sintered-hexaferrite')[0], 1.1)['b1_t'])
check('field with near-ideal iron agrees with the analytic linkage within 15 %',
      not e_ and abs(a_['lam1']['A'] / an_ - 1) < 0.15, (a_ and a_['lam1']['A'], an_))
b_, e_ = F.loaded(_WK5515H, g_, 0.39, 1.1, ideal, a_, 35.0)
check('field torque agrees with the linkage torque within 5 % once the mesh bias is cancelled',
      not e_ and b_['torque_nm'] > 0 and abs(b_['torque_nm'] / b_['torque_from_linkage_nm'] - 1) < 0.05, b_)

# 8. hot-spot rating (mdu-4)
from motors.custom import spm_thermal as TH  # noqa: E402
for u in ('mdu-yh-jm1', 'mdu-yh-jm2'):
    t_ = TH.thermal_card(None, u)
    q_ = [r['heat_w'] for r in t_.get('rows', [])]
    check('%s: heat carried rises bare -> fins -> fan' % u, t_['ok'] and q_ == sorted(q_) and q_[0] > 0, t_)
    check('%s: heat balance closes at the hot-spot limit' % u,
          all(abs(r['case_c'] + r['heat_w'] * sum(t_['resistances_k_w'].values()) - t_['limit_c']) < 0.2
              for r in t_['rows']))
    c_ = TH.thermal_card(None, u, ambient_c='60')
    check('%s: a hotter room lowers every rating' % u,
          all(a['current_a_peak'] < b['current_a_peak'] for a, b in zip(c_['rows'], t_['rows'])))
check('a unit without a heat path is refused', TH.thermal_card(None, 'nope')['ok'] is False)

# 9. ferrite routes (mdu-5)
f_ = F.ferrite_routes(None, 'spm-yh-wk4310h-ref', routes='swap,slim-teeth,geared,spoke-6', load='no')
q_ = {r['route']: r for r in f_.get('rows', [])}
check('ferrite routes: all evaluated', f_['ok'] and len(q_) == 4 and all(r['status'] == 'ok' for r in q_.values()), f_)
check('ferrite routes: swap < slim teeth < flux-concentrating rotor < as built',
      q_['swap']['torque_vs_as_built'] < q_['slim-teeth']['torque_vs_as_built']
      < q_['spoke-6']['torque_vs_as_built'] < 1, q_)
check('ferrite routes: the extra stage multiplies the output by its ratio',
      abs(q_['geared']['output_torque_vs_as_built'] / q_['geared']['torque_vs_as_built'] - (1 + 42 / 18)) < 0.01)

# 10. steel loss at speed (mdu-6)
from motors.custom import spm_iron as I  # noqa: E402
k_, how_ = I.excess_k('M400-50A')
h_ = 2.01e-2 * 50 * 1.5 ** 1.87 + (math.pi * 5e-4 * 75) ** 2 / (6 * 4.6e-7 * 7650) + k_ * 75 ** 1.5
check('steel: the high-side terms add up to the grade guarantee (4.00 W/kg)', abs(h_ - 4.0) < 1e-6, h_)
s_ = I.speed_check(None, 'mdu-yh-jm1', routes='geared', speeds_x='1')
q_ = {r['route']: r for r in s_.get('rows', [])}
check('steel: as-built and geared both run at rated output speed', s_['ok'] and all(r['status'] == 'ok' for r in q_.values()), s_)
a_, g_ = q_['as-built'], q_['geared']
check('steel: loss grows with the geared speed and stays under a tenth of the copper loss',
      a_['steel_w'] < g_['steel_w'] < 0.1 * g_['copper_w'], (a_['steel_w'], g_['steel_w']))
check('steel: more loss, less winding current than without it',
      g_['at_peak'] < I.allowed_at(I.path(dict(S._design_params(None, 'spm-yh-wk4310h-ref')[0], fem_section=dict(
          json.loads(next(d for d in SEED_SPM_DESIGNS if d['name'] == 'spm-yh-wk4310h-ref')['params_json'])['fem_section'],
          tooth_width_frac=0.2)), I.base(None, 'mdu-yh-jm1')[1], I.base(None, 'mdu-yh-jm1')[4],
          I.base(None, 'mdu-yh-jm1')[3]), I.base(None, 'mdu-yh-jm1')[1], I.base(None, 'mdu-yh-jm1')[1]['cooling'][1],
          0.0, 0.0)[0])

# 11. shape search (mdu-7)
from motors.custom import spm_search as X  # noqa: E402
c_ = X.context(None, 'mdu-yh-jm1')
P_, _v, why_ = X.decode(c_['P0'], c_['space'], X.as_built_u(c_))
check('search: the as-built shape is a point of the space', why_ is None and all(
    abs(P_[k] - c_['P0'][k]) < 1e-6 for k in ('stator_tip_radius_mm', 'magnet_thickness_mm', 'magnet_width_mm')), why_)
r_ = X.search(None, 'mdu-yh-jm1', 'opt-sintered-hexaferrite', extra_stage='none', n_start='2', n_refine='1')
check('search: every point kept, the best at least the plain swap', r_['ok'] and r_['n'] == 4 and
      r_['best']['score'] >= r_['as_built_shape']['score'] > 0, r_.get('n'))
check('JM2 unit is marked reference-only', next(u for u in SEED_DRIVE_UNITS if u['name'] == 'mdu-yh-jm2')
      ['is_reference_only'] is True)

n_ok = sum(1 for _, ok in CHECKS if ok)
print('%d/%d checks passed' % (n_ok, len(CHECKS)))
sys.exit(0 if n_ok == len(CHECKS) else 1)
