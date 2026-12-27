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
check('the three mdu analyses are seeded',
      {'motors-spm-card', 'motors-spm-variants', 'motors-drive-unit-card'} <= names)
an = [r for p in MOTORS_SEED_PAIRS if p[0] == 'AnalysisDefinition' for r in p[2] if r['name'].startswith('motors-spm')
      or r['name'] == 'motors-drive-unit-card']
ok = True
for r in an:
    mod, fn = r['callable_ref'].split(':')
    ok = ok and callable(getattr(importlib.import_module(mod), fn, None))
check('their callable_refs resolve', ok and len(an) == 3)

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

n_ok = sum(1 for _, ok in CHECKS if ok)
print('%d/%d checks passed' % (n_ok, len(CHECKS)))
sys.exit(0 if n_ok == len(CHECKS) else 1)
