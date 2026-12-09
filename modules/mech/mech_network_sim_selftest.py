"""
@module mech.mech_network_sim_selftest
arc mns-3: time-domain simulation of the mechanical networks. Hand numbers:
  gravity offset, lift direct (held, settled): tau_g = 5 x 9.80665 x 0.04 / 2 pi = 0.3121 N m;
      T_hold sin(N_r e) = tau_g -> e = asin(0.3121 / 0.63) / 50 = 0.01037 rad = 0.330 full steps (1.8 deg)
  command gains: belt 40 mm/rev -> 2 pi / 0.040 = 157.08 motor rad per metre; through 16:1 x 16 = 2513.3;
      CoreXY pure X: both motors +157.08; bridge: both screws 2 pi / 0.010 = 628.3 (the beam averages them)
  energy: a lift's motor work >= m g dz (5 kg x 9.80665 x 0.05 m = 2.452 J); Z: 3 kg -> 1.471 J
"""
import json
import math
import types

from mech.custom import mech_network as MN
from mech.custom import mech_network_sim as SIM
from mech.mech_motion_seed import mech_seed_pairs

R = []


def check(label, cond, extra=''):
    R.append(bool(cond))
    print('%s: %s%s' % ('PASS' if cond else 'FAIL', label, ('  [%s]' % extra) if extra and not cond else ''))


def near(a, b, tol=0.005):
    return a is not None and abs(a - b) <= tol * max(abs(b), 1e-12)


def _mgr():
    import motors.motor_catalog_data as mc
    motors = next(v for v in vars(mc).values() if isinstance(v, list) and v and isinstance(v[0], dict)
                  and 'torque_speed_json' in v[0])
    pairs = {c: rows for c, _, rows in mech_seed_pairs()}
    t = lambda rows: {r['name']: types.SimpleNamespace(**r) for r in rows}
    m = types.SimpleNamespace(objectTables={c: t(pairs[c]) for c in (
        'MechDriveKind', 'MechLinearGuideKind', 'MechGantryLayoutKind', 'MechPartFamily', 'MechGantryDefinition',
        'MechAxisDriveTrain', 'MechMaterialOption', 'MechNetworkElementKind')})
    m.objectTables['MotorCatalogEntry'] = t(motors)
    for c in ('MechNetwork', 'MechNetworkLevel', 'MechNetworkNode', 'MechNetworkElement'):
        m.objectTables[c] = {}
    for d in pairs['MechAxisDriveTrain']:
        b = MN.build_network(m, d['name'], write='no')
        m.objectTables['MechNetwork'][b['network']['name']] = types.SimpleNamespace(**b['network'])
        for c, k in (('MechNetworkLevel', 'levels'), ('MechNetworkNode', 'nodes'), ('MechNetworkElement', 'elements')):
            for r in b[k]:
                m.objectTables[c][r['name']] = types.SimpleNamespace(**r)
    return m


def main():
    m = _mgr()
    runs = {n: SIM.simulate(m, n, write='no') for n in m.objectTables['MechNetwork']}
    check('every network simulates', all(r['ok'] for r in runs.values()),
          {k: v.get('error') for k, v in runs.items() if not v['ok']})
    check('every default move (80 %% of the usable speed) follows without losing steps',
          all(r['verdict'].startswith('follows') for r in runs.values()), {k: v['verdict'] for k, v in runs.items()})
    g = lambda n: [x['motor_rad_per_m_of_target'] for x in runs['mech-net:' + n]['summary']['motors']]
    check('belt lift command: 2 pi / 0.040 = 157.08 rad per metre (hand)', near(g('lift-direct')[0], 2 * math.pi / 0.04))
    check('through 16:1: x 16 = 2513.3 rad per metre (hand)', near(g('lift-planetary16')[0], 16 * 2 * math.pi / 0.04))
    check('CoreXY pure X: both motors turn +157.08 rad per metre (hand)',
          all(near(v, 2 * math.pi / 0.04) for v in g('corexy-x-ms17hd6')), g('corexy-x-ms17hd6'))
    check('bridge: both screws turn 628.3 rad per metre (the beam averages the two)',
          all(near(v, 2 * math.pi / 0.010) for v in g('bridge-y-st5918')), g('bridge-y-st5918'))
    e = runs['mech-net:bridge-y-st5918']['summary']['max_following_error_full_steps']
    check('bridge: the two identical motors lag equally', near(e[0], e[1], 0.01), e)
    for n, pe in (('lift-direct', 5 * 9.80665 * 0.05), ('lift-planetary16', 5 * 9.80665 * 0.05),
                  ('z-tr8-4118m', 3 * 9.80665 * 0.05)):
        en = runs['mech-net:' + n]['summary']['energy_j']
        check('%s: potential gain m g dz = %.3f J (hand) and motor work >= it (< +20 %%)' % (n, pe),
              near(en['load_potential_gain'], pe) and pe <= en['motor_mechanical_work'] < 1.2 * pe, en)
    # analytic: the settled gravity offset of the held direct lift
    keep = SIM.MECH_SIM_PREROLL_S
    SIM.MECH_SIM_PREROLL_S = 0.6
    try:
        r = SIM.simulate(m, 'mech-net:lift-direct', write='no')
    finally:
        SIM.MECH_SIM_PREROLL_S = keep
    s = json.loads(r['row']['series_json'])
    i = max(j for j, t in enumerate(s['t_s']) if t < 0.59)
    want = math.asin(5 * 9.80665 * 0.04 / (2 * math.pi) / 0.63) / 50 / math.radians(1.8)
    check('held lift settles at the analytic gravity offset %.3f full steps' % want,
          near(s['err_steps'][i], want, 0.01), s['err_steps'][i])
    r = SIM.simulate(m, 'mech-net:lift-direct', 50, 400, 5, write='no')
    check('a hard move (5 kg up at 400 mm/s, 5 m/s2, direct) loses steps', r['verdict'] == 'loses steps' and
          max(r['summary']['max_following_error_full_steps']) > SIM.LOST_SYNC_FULL_STEPS, r['verdict'])
    r = SIM.simulate(m, 'mech-net:lift-direct', 50, 1500, 100, write='no')   # peaks at 1.5 m/s = 37.5 rev/s > 30
    check('a move past the last published curve point says so (no data is not torque)',
          any('past its last published curve point' in x for x in r['gaps']), r['gaps'])
    svg = runs['mech-net:lift-planetary16']['row']['svg_text']
    check('the plot: three panels on their own axes, labelled simulated',
          all(t in svg for t in ('Load position', 'following error', 'Motor 1 torque', 'simulated:')))
    check('the plot carries the joules per move', 'energy per move' in svg and 'holding' in svg)
    check('an unknown network is refused', not SIM.simulate(m, 'nope', write='no')['ok'])
    print('%d/%d checks passed' % (sum(R), len(R)))
    return all(R)


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
