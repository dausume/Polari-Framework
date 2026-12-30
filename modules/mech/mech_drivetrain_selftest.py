"""
@module mech.mech_drivetrain_selftest
arc mgt-2: a catalogue motor joined to a gantry axis, direct and through mechanical reducers. Hand numbers:
  CoreXY X, 2 x Moons MS17HD6P4200 (0.473 N m at 2.5 rev/s), GT2 20T (40 mm/rev), belt 0.95:
      F = 2 x 0.473 x 2 pi / 0.040 x 0.95 = 141.2 N; v = 2.5 x 40 = 100 mm/s
  TR8x8: d_m = 8 - 2/2 = 7 mm, tan(lambda) = 8 / (pi 7) = 0.3638, mu' = 0.15 / cos 15 = 0.1553
      eta = 0.3638 (1 - 0.1553 x 0.3638) / (0.3638 + 0.1553) = 0.661; back-drives (0.364 > 0.155)
  lift + 16:1 planetary (0.78): F = 0.473 x 16 x 2 pi / 0.040 x 0.78 x 0.95 = 880.9 N at 2.5 / 16 x 40 = 6.25 mm/s
  reflected rotor mass, direct belt: 82 g cm2 = 8.2e-6 kg m2 x (2 pi / 0.040)^2 = 0.2023 kg; x 16^2 = 51.8 kg
"""
import math
import types

from mech.custom import mech_drivetrain as MD
from mech.mech_motion_seed import mech_seed_pairs
from mech.objects.mech_gantry._shared import SEED_MECH_AXIS_DRIVETRAINS

R = []


def check(label, cond, extra=''):
    R.append(bool(cond))
    print('%s: %s%s' % ('PASS' if cond else 'FAIL', label, ('  [%s]' % extra) if extra and not cond else ''))


def _motors():
    import motors.motor_catalog_data as mc
    for v in vars(mc).values():
        if isinstance(v, list) and v and isinstance(v[0], dict) and 'torque_speed_json' in v[0]:
            return v
    return []


def _mgr(extra_trains=()):
    pairs = {c: rows for c, _, rows in mech_seed_pairs()}
    t = lambda rows: {r['name']: types.SimpleNamespace(**r) for r in rows}
    m = types.SimpleNamespace(objectTables={c: t(pairs[c]) for c in (
        'MechDriveKind', 'MechLinearGuideKind', 'MechGantryLayoutKind', 'MechPartFamily', 'MechGantryDefinition')})
    m.objectTables['MechAxisDriveTrain'] = t(list(pairs['MechAxisDriveTrain']) + list(extra_trains))
    m.objectTables['MotorCatalogEntry'] = t(_motors())
    return m


def near(a, b, tol=0.005):
    return a is not None and abs(a - b) <= tol * max(abs(b), 1e-12)


def main():
    check('every drivetrain row is mech-prefixed', all(r['name'].startswith('mech-train:')
                                                       for r in SEED_MECH_AXIS_DRIVETRAINS))
    m = _mgr()
    motors = m.objectTables['MotorCatalogEntry']
    check('every sample motor is a catalogue row with a curve',
          all(r['motor_ref'] in motors and motors[r['motor_ref']].torque_speed_json not in ('', '[]')
              for r in SEED_MECH_AXIS_DRIVETRAINS))
    r = MD.drivetrain_check(m, 'mech-train:corexy-x-ms17hd6')
    check('CoreXY pure X move: both motors drive (k = 2)', r['driving_motors'] == 2, r.get('driving_motors'))
    check('CoreXY X low-speed force 141.2 N (hand)', near(r['low_speed_force_n'], 2 * 0.473 * 2 * math.pi / 0.04 * 0.95),
          r['low_speed_force_n'])
    check('CoreXY X: 100 mm/s at 2.5 rev/s', near(r['table'][0]['axis_speed_mm_s'], 100.0))
    check('CoreXY X works for 1 kg at 10 m/s2', r['verdict'] == 'works', r['verdict'])
    r = MD.drivetrain_check(m, 'mech-train:z-tr8-4118m')
    tl, mu = 8 / (math.pi * 7), 0.15 / math.cos(math.radians(15))
    check('TR8x8 efficiency derived 0.661 (hand)', near(r['mech_axis_drive_efficiency'], tl * (1 - mu * tl) / (tl + mu))
          and near(r['mech_axis_drive_efficiency'], 0.661, 0.002), r['mech_axis_drive_efficiency'])
    check('TR8x8 back-drives: the vertical load falls unpowered',
          r['mech_axis_drive_basis']['back_drives'] and any('FALLS' in n for n in r['notes']), r['notes'])
    check('TR8x8: 40 um per full step (8 mm / 200)', near(r['travel_per_full_step_um'], 40.0))
    check('Z: usable speed stops where the curve falls below the load (120 mm/s)',
          near(r['max_speed_meeting_load_mm_s'], 120.0), r['max_speed_meeting_load_mm_s'])
    d = MD.drivetrain_check(m, 'mech-train:lift-direct')
    p = MD.drivetrain_check(m, 'mech-train:lift-planetary16')
    c = MD.drivetrain_check(m, 'mech-train:lift-cycloidal15')
    check('lift direct: refused, 5 kg + 1 m/s2 needs more than half the pull-out force',
          d['verdict'] == 'refused' and any('cannot move the load' in e for e in d['errors']), d['errors'])
    check('lift direct reflected rotor mass 0.2023 kg (hand)',
          near(d['load']['reflected_rotor_mass_kg'], 82e-7 * (2 * math.pi / 0.04) ** 2), d['load'])
    check('planetary 16:1 multiplies force by 16 x 0.78 (880.9 N)',
          near(p['low_speed_force_n'], d['low_speed_force_n'] * 16 * 0.78) and near(p['low_speed_force_n'], 880.9, 0.002),
          p['low_speed_force_n'])
    check('planetary 16:1 divides speed by 16 (6.25 mm/s at 2.5 rev/s)', near(p['table'][0]['axis_speed_mm_s'], 6.25))
    check('planetary 16:1 reflected rotor mass x 256',
          near(p['load']['reflected_rotor_mass_kg'], d['load']['reflected_rotor_mass_kg'] * 256))
    check('planetary 16:1 lifts the load, with the torque-rating / endurance / inertia gaps stated',
          p['verdict'] == 'works with gaps' and any('torque rating' in g for g in p['gaps']), p['verdict'])
    check('cycloidal: reference build failed endurance, refused for continuous duty',
          c['verdict'] == 'refused' and any('FAILED endurance' in e for e in c['errors']), c['errors'])
    check('cycloidal back-drives poorly: noted, not called a brake', any('not a brake' in n for n in c['notes']))
    bad = [dict(name='t-screw-stage', display_name='', gantry_ref='mech-gantry:lift-belt-mgn12', axis='z',
                motor_class='MotorCatalogEntry', motor_ref='cat:moons:ms17hd6p4200',
                mech_stages_json='[{"drive_ref": "mech-drive:lead-screw", "ratio": 2, "efficiency": 0.5}]',
                moving_mass_kg=1.0, vertical=False, target_accel_m_s2=0.0),
           dict(name='t-nocurve', display_name='', gantry_ref='mech-gantry:lift-belt-mgn12', axis='z',
                motor_class='MotorCatalogEntry', motor_ref='cat:ldo-motors:ldo-42sth48-2504ac',
                mech_stages_json='[]', moving_mass_kg=1.0, vertical=False, target_accel_m_s2=0.0)]
    m = _mgr(bad)
    r = MD.drivetrain_check(m, 't-screw-stage')
    check('a linear drive as a reducer stage is refused', any('not a mechanical speed reducer' in e
                                                              for e in r['errors']), r.get('errors'))
    r = MD.drivetrain_check(m, 't-nocurve')
    check('a motor with no published curve is refused, not estimated', not r['ok'] and 'no published' in r['error'])
    check('an unknown drivetrain is refused', not MD.drivetrain_check(m, 'nope')['ok'])
    a = MD.all_drivetrains(_mgr())
    check('all seven sample drivetrains report', len(a['comparison']) == 7, len(a['comparison']))
    j = MD.drivetrain_check(_mgr(), 'mech-train:lift-yh-jm1-8')
    st = j['mech_stages'][0] if j.get('mech_stages') else (j.get('stages') or [{}])[0]
    check('a gearbox ROW as the reducer: ratio 8 from its teeth, efficiency and tooth margin computed',
          near(st.get('ratio'), 8.0) and 0.95 < st.get('efficiency', 0) < 1 and st.get('bending_margin', 0) > 1
          and not any('torque rating' in g for g in j['gaps']), (st, j.get('errors')))
    check('its inertia is in the reflected mass, and what the gearbox model leaves out is listed',
          j['load']['reflected_rotor_mass_kg'] > d['load']['reflected_rotor_mass_kg'] * 64
          and any('backlash' in g for g in j['gaps']), j['load'])
    m2 = _mgr([dict(bad[0], name='t-nogbx', mech_stages_json='[{"drive_ref": "mech-drive:planetary", '
                                                             '"gearbox_ref": "gbx-none"}]')])
    check('an unknown gearbox row is refused', any('gbx-none' in e for e in MD.drivetrain_check(m2, 't-nogbx')['errors']))
    print('%d/%d checks passed' % (sum(R), len(R)))
    return all(R)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
