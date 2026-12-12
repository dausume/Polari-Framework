"""
@module mech.mech_schematic_components_selftest

arc msc (msc-5): a stand-in belt-axis network cut into components - motor / reducer / linear drive / carriage; ports
only where a component meets another (or the frame), typed shaft / carriage / frame with their effort-flow pairs; an
undetermined value is a named gap (never guessed); the simulated move's verdict decides blocked / solved.
"""
import json
import sys
import types

from mech.custom import mech_schematic_components as C

passed = total = 0


def check(label, cond, extra=''):
    global passed, total
    total += 1
    passed += bool(cond)
    print('  [%s] %s %s' % ('PASS' if cond else 'FAIL', label, '' if cond else extra))


R = types.SimpleNamespace
N = 'net-x'


def _manager(verdict=None, belt_basis='undetermined'):
    n = lambda k, d: R(name='%s/n:%s' % (N, k), network_ref=N, domain=d)
    e = lambda k, kind, a, b, basis=None: R(name='%s/e:%s' % (N, k), network_ref=N, kind_ref='mech-el:' + kind,
                                            node_a=a, node_b=b, basis_json=json.dumps(basis or {}))
    rotor, s0, drive = '%s/n:ax:rotor' % N, '%s/n:ax:stage0' % N, '%s/n:ax:drive' % N
    t = {'MechNetwork': {1: R(name=N, source_class='MechAxisDriveTrain', source_ref='dt-x')},
         'MechNetworkNode': {1: n('ax:rotor', 'mech-rotary'), 2: n('ax:stage0', 'mech-rotary'),
                             3: n('ax:drive', 'mech-translational')},
         'MechNetworkElement': {i: x for i, x in enumerate([
             e('ax:motor', 'stepper-motor', rotor, 'ground', {'torque': {'basis': 'cited'}}),
             e('ax:J', 'rotor-inertia', rotor, 'ground', {'J_kg_m2': {'basis': 'cited'}}),
             e('ax:stage0', 'planetary', rotor, s0, {'ratio': {'basis': 'cited'}}),
             e('ax:tf', 'belt-pulley', s0, drive, {'terms': {'basis': 'derived'}}),
             e('ax:C', 'belt-stretch', s0, drive, {'k_n_m': {'basis': belt_basis, 'source': 'no GT2 EA held'}}),
             e('ax:m', 'mass', drive, 'ground', {'m_kg': {'basis': 'stated'}}),
             e('ax:guide', 'linear-guide', drive, 'ground')])},
         'MechNetworkElementKind': {1: R(name='mech-el:stepper-motor', bond_role='Se'),
                                    2: R(name='mech-el:belt-pulley', bond_role='TF'),
                                    3: R(name='mech-el:mass', bond_role='I')},
         'MechNetworkSimRun': {} if verdict is None else {1: R(name='run-1', network_ref=N, verdict=verdict, label='50 mm')}}
    return types.SimpleNamespace(objectTables=t)


_DT = {'answer': {'ok': True, 'verdict': 'works', 'gaps': [], 'errors': [], 'low_speed_force_n': 120.0,
                  'low_speed_force_usable_n': 80.0, 'holding_force_n': 150.0, 'load': {'force_needed_n': 20.0},
                  'max_speed_meeting_load_mm_s': 400.0, 'max_accel_at_low_speed_m_s2': 30.0}}


def _isolate():
    import mech.custom.mech_drivetrain as d
    d.drivetrain_check = lambda manager, drivetrain='': dict(_DT['answer'])


def main():
    print('\nmech schematic components (msc-5, msc-6)\n')
    _isolate()
    m = _manager()
    b = C._build(m, m.objectTables['MechNetwork'][1])
    kinds = [c['kind'] for c in b['components']]
    check('cut into motor / reducer / linear drive / carriage', kinds == ['motor', 'reducer', 'linear-drive', 'carriage'],
          str(kinds))
    ports = {(p['component_ref'].split('/c:')[-1], p['kind']) for p in b['ports']}
    check('the motor meets the reducer on a shaft port', ('ax:motor', 'shaft') in ports, str(ports))
    check('the linear drive meets the carriage on a carriage port', ('ax:linear-drive', 'carriage') in ports)
    check('the frame is a port', ('ax:motor', 'frame') in ports and ('ax:carriage', 'frame') in ports)
    shaft = next(p for p in b['ports'] if p['kind'] == 'shaft')
    check('a shaft port pairs torque with angular speed', shaft['effort'].startswith('torque') and
          shaft['flow'].startswith('angular speed'))
    roles = {p['element_ref'].split('/e:')[-1]: (p['bond_role'], p['role']) for p in b['parts']}
    check('parts carry bond role + paired role', roles['ax:motor'] == ('Se', 'supply') and
          roles['ax:C'][1] == 'compliance', str(roles))
    gap = [c for c in b['checks'] if c['rule'] == 'value-basis' and c['status'] == 'undetermined']
    check('an undetermined belt stiffness is a named gap', gap and 'GT2' in gap[0]['detail'])
    st = {c['kind']: c['solve_state'] for c in b['components']}
    check('no simulated move yet -> motor unsolved (needed)', st['motor'] == 'unsolved')
    m2 = _manager(verdict='loses steps')
    st2 = {c['kind']: c['solve_state'] for c in C._build(m2, m2.objectTables['MechNetwork'][1])['components']}
    check('a move that loses steps blocks motor and carriage', st2['motor'] == 'blocked' and st2['carriage'] == 'blocked')
    m3 = _manager(verdict='follows', belt_basis='cited')
    st3 = {c['kind']: c['solve_state'] for c in C._build(m3, m3.objectTables['MechNetwork'][1])['components']}
    check('every value held + a move that follows -> solved', set(st3.values()) == {'solved'}, str(st3))
    env = [c for c in C._build(m3, m3.objectTables['MechNetwork'][1])['checks'] if c['rule'] == 'actuation-envelope']
    check('M1: the carriage carries the drivetrain envelope', env and env[0]['status'] == 'ok'
          and 'usable 80.0 N' in env[0]['detail'], str(env))
    _DT['answer'] = dict(_DT['answer'], verdict='refused', errors=['cannot move the load'])
    st4 = {c['kind']: c['solve_state'] for c in C._build(m3, m3.objectTables['MechNetwork'][1])['components']}
    check('M1: a refused drivetrain blocks the carriage', st4['carriage'] == 'blocked', str(st4))
    check('an unknown network is refused', C.components(m, network='nope', write='no').get('ok') is False)
    print('\n%d/%d checks passed' % (passed, total))
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main())
