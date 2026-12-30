"""Selftest of the control space's doors (cs-4a): analyses by row name, control-plants, kept runs. Host only, pure.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_analyses_selftest"""
import inspect
import json
import math
import sys
from types import SimpleNamespace

from controlspace import controlspace_basis as B, controlspace_seed as S
from controlspace.custom import control_analyses as A
from polariNoCode.analysis_calls import call_analysis, is_read_only, read_only_solution

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def args(cls):
    return [p for p in inspect.signature(getattr(cls.__init__, '__wrapped__', cls.__init__)).parameters.values()
            if p.name not in ('self', 'manager')]


def row(cls, **k):
    d = {p.name: p.default for p in args(cls)}
    d.update(k)
    return SimpleNamespace(**d)


PAIRS = {}
for _n, _c, _r in S.CONTROLSPACE_SEED_PAIRS:
    PAIRS.setdefault(_n, []).extend(_r)


def loop(name, kp, ki, kd, out=(-1000.0, 1000.0), period=0.01, **design):
    N = lambda n, kind, params=None, inputs=(): row(B.ControlNode, name='%s-%s' % (name, n), design_name=name, kind=kind,
                                                    params_json=json.dumps(params or {}),
                                                    inputs_json=json.dumps(['%s-%s' % (name, i) for i in inputs]))
    return [row(B.ControlDesign, name=name, period_s=period, **design)], [
        N('sp', 'setpoint', dict(lo=-2.0, hi=2.0, unit='m')), N('y', 'measurement', dict(unit='m')),
        N('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
        N('pid', 'pid', dict(kp=kp, ki=ki, kd=kd, out_min=out[0], out_max=out[1]), ['err']),
        N('out', 'output', dict(actuator='drive', unit='N'), ['pid'])]


designs, nodes = [], []
for a in (loop('crit', 400.0, 0.0, 40.0), loop('light', 400.0, 0.0, 4.0, period=0.001, revision=2, frac_bits=16, report_every=50),
          loop('p-only', 4.0, 0.0, 0.0, out=(-10.0, 10.0))):
    designs += a[0]
    nodes += a[1]
plants = [
    row(B.ControlPlant, name='unit-mass', kind='mass_damper', params_json=json.dumps(dict(mass=1.0, damping=0.0)),
        input_unit='N', output_unit='m', source='selftest: a 1 kg mass with no damping, chosen so the textbook '
                                                'second-order results apply'),
    row(B.ControlPlant, name='lag', kind='first_order', params_json=json.dumps(dict(gain=2.0, tau_s=0.5)),
        source='selftest: gain 2, time constant 0.5 s'),
    row(B.ControlPlant, name='no-source', kind='first_order', params_json=json.dumps(dict(gain=2.0, tau_s=0.5))),
    row(B.ControlPlant, name='half', kind='mass_damper', params_json=json.dumps(dict(mass=1.0)), source='selftest'),
    row(B.ControlPlant, name='odd', kind='spring', params_json='{}', source='selftest'),
]
M = SimpleNamespace(objectTables={
    'ControlDesign': {d.name: d for d in designs}, 'ControlNode': {n.name: n for n in nodes},
    'ControlPlant': {p.name: p for p in plants},
    'AnalysisDefinition': {r['name']: SimpleNamespace(**r) for r in PAIRS['AnalysisDefinition']},
    'GraphCompilerDefinition': {r['name']: SimpleNamespace(**r) for r in PAIRS['GraphCompilerDefinition']}})
run = lambda name, **p: call_analysis(M, name, p)

# ---- the doors are rows
BYNAME = {r['name']: r for r in PAIRS['AnalysisDefinition']}
FOUR = ['controlspace-validate', 'controlspace-step-response', 'controlspace-step-response-record', 'controlspace-compile']
check('the doors are seeded as analyses, each with a one-call solution; of validate, step-response, its recording '
      'twin and compile, three only read and one keeps a row',
      set(FOUR) <= set(BYNAME) and len(PAIRS['SolutionDefinition']) == len(BYNAME)
      and [is_read_only(getattr(A, BYNAME[n]['callable_ref'].split(':')[1])) for n in FOUR] == [True, True, False, True]
      and 'controlspace-run-step-response' in [r['name'] for r in PAIRS['SolutionDefinition']])
sols = {r['name']: json.loads(r['definition']) for r in PAIRS['SolutionDefinition']}
check('a solution that only reads runs without the writer\'s lease; the one that keeps a run does not',
      read_only_solution(M, sols['controlspace-run-step-response']) is True
      and read_only_solution(M, sols['controlspace-run-validate']) is True
      and read_only_solution(M, sols['controlspace-run-step-response-record']) is False)
v = run('controlspace-validate', design_name='crit')
check('validate, asked by row name: the order, one actuator, the period, and the provenance stamp of the door',
      v['ok'] and v['order'][-1] == 'crit-out' and v['actuators'] == ['drive'] and v['period_s'] == 0.01
      and v['_analysis']['name'] == 'controlspace-validate', v)
check('a design that does not exist is an answer, not an exception',
      run('controlspace-validate', design_name='nope') ['ok'] is False)

# ---- a trial states everything
r = run('controlspace-step-response', design_name='crit', control_plant='unit-mass')
check('a trial with no setpoint or duration is refused: neither is assumed', r['ok'] is False and 'neither is assumed' in r['error'], r)
check('a control-plant with no source for its numbers is refused',
      'where its numbers came from' in run('controlspace-step-response', design_name='crit', control_plant='no-source', setpoint=1.0, t_end=2.0)['error'])
check('a control-plant missing a number, or of an unknown kind, is refused by name',
      'missing damping' in run('controlspace-step-response', design_name='crit', control_plant='half', setpoint=1.0, t_end=2.0)['error']
      and 'not one of' in run('controlspace-step-response', design_name='crit', control_plant='odd', setpoint=1.0, t_end=2.0)['error'])
check('a setpoint the board would refuse is refused here too',
      'board would refuse' in run('controlspace-step-response', design_name='crit', control_plant='unit-mass', setpoint=3.0, t_end=2.0)['error'])
check('an unknown limit is refused rather than ignored',
      'unknown limit' in run('controlspace-step-response', design_name='crit', control_plant='unit-mass', setpoint=1.0, t_end=2.0,
                             limits=dict(overshoot=0.1))['error'])

# ---- textbook results through the door
r = run('controlspace-step-response', design_name='crit', control_plant='unit-mass', setpoint=1.0, t_end=2.0)
check('kp 400, kd 40 on a 1 kg mass is critically damped (wn 20 rad/s, zeta 1): no overshoot to speak of, settled; '
      'with no limit stated there is no verdict',
      r['ok'] and r['metrics']['overshoot'] < 0.01 and r['metrics']['settling_s'] is not None and r['verdict'] == ''
      and r['margins'] == {} and r['fixed'] == {} and len(r['trace']) <= 201, r.get('metrics'))
zeta = 4.0 / (2 * 20.0)
theory = math.exp(-math.pi * zeta / math.sqrt(1 - zeta ** 2))
r = run('controlspace-step-response', design_name='light', control_plant='unit-mass', setpoint=1.0, t_end=4.0,
        limits=dict(overshoot_max=0.2, settling_s_max=3.0))
check('kp 400, kd 4 is lightly damped (zeta 0.1): overshoot near the textbook exp(-pi zeta / sqrt(1 - zeta^2)) = %.3f '
      '(a 1 kHz loop, so sampling adds little: within 0.03)' % theory, abs(r['metrics']['overshoot'] - theory) < 0.03, r['metrics'])
check('against a stated overshoot limit of 0.2 the trial is MISSED, with the margin kept (negative: by how much); the '
      'settling limit it does meet has a positive margin',
      r['verdict'] == 'missed' and r['margins']['overshoot_max'] < -0.4 and r['margins']['settling_s_max'] > 0, r['margins'])
check('this design states 16 fraction bits, so the trial also says how far the firmware\'s fixed point is from the float '
      'reference: within 16 counts throughout (2.4e-4 m), no overflow',
      r['fixed']['frac_bits'] == 16 and r['fixed']['worst_difference_counts'] <= 16 and r['fixed']['overflow'] is False, r['fixed'])
r = run('controlspace-step-response', design_name='p-only', control_plant='lag', setpoint=1.0, t_end=4.0,
        limits=dict(steady_state_error_max=0.05))
check('P control (kp 4) on a first-order control-plant of gain 2 settles at 8/9: steady-state error 1/9 by hand, so a 0.05 '
      'limit is missed by 0.061',
      abs(r['metrics']['steady_state_error'] - 1 / 9.0) < 1e-3 and r['verdict'] == 'missed'
      and abs(r['margins']['steady_state_error_max'] - (0.05 - 1 / 9.0)) < 1e-3, (r['metrics'], r['margins']))
r = run('controlspace-step-response', design_name='p-only', control_plant='lag', setpoint=1.0, t_end=0.05, limits=dict(settling_s_max=1.0))
check('a response that never settles in the time run has no settling time (null, not 0) and misses its limit',
      r['metrics']['settling_s'] is None and r['margins']['settling_s_max'] is None and r['verdict'] == 'missed', r['metrics'])

# ---- kept runs
k1 = run('controlspace-step-response-record', design_name='light', control_plant='unit-mass', setpoint=1.0, t_end=4.0,
         limits=dict(overshoot_max=0.2))
k2 = run('controlspace-step-response-record', design_name='crit', control_plant='unit-mass', setpoint=1.0, t_end=2.0,
         limits=dict(overshoot_max=0.2))
k3 = run('controlspace-step-response-record', design_name='light', control_plant='unit-mass', setpoint=0.5, t_end=4.0)
runs = M.objectTables.get('ControlRun', {})
check('recorded trials are kept as rows, the missed one exactly like the met one, named by design, revision and control-plant',
      sorted(runs) == ['crit@0:unit-mass:1', 'light@2:unit-mass:1', 'light@2:unit-mass:2']
      and runs[k1['run']].verdict == 'missed' and runs[k2['run']].verdict == 'met' and runs[k3['run']].verdict == ''
      and json.loads(runs[k1['run']].margins_json)['overshoot_max'] < 0 and runs[k1['run']].design_rev == 2, sorted(runs))
check('a kept run has every field of the row class and nothing else', set(vars(runs[k1['run']])) == {p.name for p in args(B.ControlRun)})
n_before = len(runs)
run('controlspace-step-response-record', design_name='light', control_plant='no-source', setpoint=1.0, t_end=1.0)
check('a refused trial keeps nothing', len(M.objectTables['ControlRun']) == n_before)

# ---- compile through the door
c = run('controlspace-compile', design_name='crit')
check('compile refuses a design that does not state its fraction bits', c['ok'] is False and 'frac_bits' in c['error'], c)
c = run('controlspace-compile', design_name='light')
M.objectTables['ControlBinding'] = {'light-replay': SimpleNamespace(
    name='light-replay', design_name='light', loop_name='axis-x', device_id=0, board='arduino-uno-r3',
    sensor_json=json.dumps(dict(kind='replay', counts=[0, 1, 2], source='selftest table')),
    drive_json=json.dumps(dict(kind='none', source='selftest: nothing driven')))}
f = run('controlspace-compile', design_name='light', binding_name='light-replay')
check('compile gives the step function as text; with a binding, also the design-dependent part of the firmware '
      '(its config and its sensor and drive binding), never the app or the hardware layer',
      c['ok'] and [a['name'] for a in c['artifacts']] == ['light_ctl.h', 'ctl_edge.h', 'light_ctl_report.json']
      and f['firmware_part'] and {'hw_binding.c', 'control_loop_cfg.h'} <= {a['name'] for a in f['artifacts']}
      and 'main.c' not in [a['name'] for a in f['artifacts']], [a['name'] for a in f.get('artifacts', [])])
M.objectTables['GraphCompilerDefinition']['controlspace-loop'].enabled = False
pg = run('controlspace-program', design_name='light')
from controlspace.custom import control_vm as _VM
_m = _VM.Machine(bytes.fromhex(pg.get('image_hex', '')) or b'') if pg.get('ok') else None
check('the program door gives the same design as the bytes a running firmware loads in place of its controller '
      '(%s bytes for %s nodes, in %s parts), with what a device must hold and the setpoint\'s limits in counts; it '
      'reads only, and refuses a design that does not state its fraction bits'
      % (pg.get('bytes'), pg.get('needs', {}).get('nodes'), pg.get('parts')),
      pg['ok'] and _m is not None and _m.frac_bits == 16 and pg['needs']['image'] == pg['bytes'] == len(pg['image_hex']) // 2
      and pg['inputs'][0]['kind'] == 'setpoint' and pg['inputs'][0]['lo'] is not None and pg['revision'] == _m.design_rev
      and is_read_only(A.program) and 'frac_bits' in run('controlspace-program', design_name='crit').get('error', ''), pg)
c = run('controlspace-compile', design_name='light')
check('with the compiler\'s row disabled, the door refuses', c['ok'] is False and 'disabled' in c['error'], c)
M.objectTables['AnalysisDefinition']['controlspace-validate'].enabled = False
try:
    run('controlspace-validate', design_name='crit')
    off = ''
except ValueError as e:
    off = str(e)
check('with an analysis row disabled, that door is closed', 'disabled' in off, off)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
