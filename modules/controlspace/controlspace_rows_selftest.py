"""Selftest of controlspace's rows and registration (cs-2). Host only; no server, no engine.
From modules/:  PYTHONPATH=.:.. python3 -m controlspace.controlspace_rows_selftest"""
import inspect
import json
import sys
from types import SimpleNamespace

from controlspace import controlspace_basis as B, controlspace_seed as S
from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def args(cls):
    return [p for p in inspect.signature(getattr(cls.__init__, '__wrapped__', cls.__init__)).parameters.values()
            if p.name not in ('self', 'manager')]


# ---- the classes
a = args(B.ControlLoopState)
py = {'str': str, 'int': int, 'float': float, 'bool': bool}
check('ControlLoopState has exactly the fields of the reference map, in its order, each with the map\'s type',
      [p.name for p in a] == list(ST.FIELD_NAMES) and all(p.annotation is py[f[1]] for p, f in zip(a, ST.FIELDS)),
      [p.name for p in a])
ap = args(B.ControlProgramPart)
from controlspace.custom import control_vm as VMX
check('ControlProgramPart (cs-12) has exactly the fields of its reference map, in its order, each with the map\'s type',
      [p.name for p in ap] == [f[0] for f in VMX.PART_FIELDS]
      and all(p.annotation is dict(py, bytes=bytes)[f[1]] for p, f in zip(ap, VMX.PART_FIELDS)), [p.name for p in ap])
check('every argument of the three classes has a default and manager comes last',
      all(p.default is not inspect.Parameter.empty for c in B.CONTROLSPACE_CLASSES for p in args(c))
      and all(list(inspect.signature(getattr(c.__init__, '__wrapped__', c.__init__)).parameters)[-1] == 'manager'
              for c in B.CONTROLSPACE_CLASSES))
check('a design\'s period has no default value: not stated is None, never a guessed number',
      {p.name: p.default for p in args(B.ControlDesign)}['period_s'] is None)
check('no gain is a field of the state object: a command cannot retune a loop',
      not {'kp', 'ki', 'kd'} & set(ST.FIELD_NAMES))


def row(cls, **k):
    d = {p.name: p.default for p in args(cls)}
    d.update(k)
    return SimpleNamespace(**d)


def mgr(designs, nodes):
    return SimpleNamespace(objectTables={'ControlDesign': {d.name: d for d in designs},
                                         'ControlNode': {n.name: n for n in nodes}})


N = lambda name, kind, params=None, inputs=(): row(B.ControlNode, name=name, design_name='r', kind=kind,
                                                   params_json=json.dumps(params or {}),
                                                   inputs_json=json.dumps(list(inputs)))
nodes = [N('r-sp', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad')), N('r-y', 'measurement', dict(unit='rad')),
         N('r-err', 'sum', dict(signs=[1, -1]), ['r-sp', 'r-y']),
         N('r-pid', 'pid', dict(kp=5.0, ki=20.0, kd=0.0, out_min=-10.0, out_max=10.0), ['r-err']),
         N('r-out', 'output', dict(actuator='drive', unit='N m'), ['r-pid'])]
try:
    CS.design_specs(mgr([row(B.ControlDesign, name='r')], nodes), 'r')
    refused = ''
except ValueError as e:
    refused = str(e)
check('rows shaped as the classes with the period left unstated: the design is refused', 'period' in refused, refused)
d = CS.design_specs(mgr([row(B.ControlDesign, name='r', period_s=0.01)], nodes), 'r')
tr = CS.closed_loop(CS.Controller(d), CS.first_order(1.0, 0.2), 0.5, 4.0, 'r-sp', 'r-y', 'drive')
check('rows shaped as the classes run in the reference evaluator: a PI loop brings a first-order control-plant to 0.5',
      abs(tr[-1]['y'] - 0.5) < 1e-4, tr[-1])

# ---- seeds: none, on purpose
PAIRS = {}
for _n, _c, _r in S.CONTROLSPACE_SEED_PAIRS:
    PAIRS.setdefault(_n, []).extend(_r)
check('the eight classes register with no seeded rows: a seeded design, control-plant or binding would carry numbers with no '
      'source, runs are made by trials, and a timing profile is a measurement of one build',
      [(n, c.__name__, len(r)) for n, c, r in S.CONTROLSPACE_SEED_PAIRS[:8]]
      == [(c, c, 0) for c in ('ControlDesign', 'ControlNode', 'ControlLoopState', 'ControlPlant', 'ControlRun',
                              'ControlBinding', 'ControlProgramPart', 'ControlTimingProfile')])
from grpcbridge.custom import wire_contract as WC
from controlspace.custom import control_device as DV
erows = [SimpleNamespace(**r) for r in S.SEED_CONTROL_ENUM_MAPPINGS]
emgr = SimpleNamespace(objectTables={'EnumMapping': {r.name: r for r in erows}})
tabs = WC.enum_tables(emgr, 'ControlLoopState')
check('what IS seeded are rows of other modules\' classes that describe ours: the compiler, the analyses each with its '
      'one-call solution, the board module\'s firmware variant for a loop, and the two word-to-byte mappings; a server reading the mappings builds the same wire '
      '(same hash) as the code-held labels',
      sorted(PAIRS) == sorted(['ControlDesign', 'ControlNode', 'ControlLoopState', 'ControlPlant', 'ControlRun', 'ControlBinding',
                               'ControlProgramPart', 'ControlTimingProfile', 'GraphCompilerDefinition', 'AnalysisDefinition', 'SolutionDefinition', 'EnumMapping',
                               'FirmwareVariant'])
      and [v['app'] for v in PAIRS['FirmwareVariant']] == ['control_loop']
      and len(PAIRS['AnalysisDefinition']) >= 4 and len(PAIRS['SolutionDefinition']) == len(PAIRS['AnalysisDefinition'])
      and {k: v['labels'] for k, v in tabs.items()} == ST.ENUMS
      and WC.spec('ControlLoopState', DV.field_map(), enums=tabs)['hash_v2'] == DV.wire_spec()['hash_v2'], tabs)

# ---- registration
from moduleService import manifests, module_loading, app_taxonomy
from polariApiServer import feature_imports

rep = manifests.conform('controlspace')
check('the manifest conforms: files, concepts and classes match what is on disk', rep['ok'], rep['findings'])
src = inspect.getsource(feature_imports)
reg = json.load(open(manifests.module_dir('controlspace') + '/../polari-modules.json'))['modules']
check('the module is a feature module (may be absent), in the taxonomy, the register and the feature imports',
      'controlspace' in module_loading.FEATURE_MODULES and 'controlspace' in app_taxonomy.DEFAULTS
      and reg['controlspace']['path'] == 'modules/controlspace' and "'CONTROLSPACE_SEED_PAIRS'" in src)
check('its sub-categories are ones the taxonomy knows',
      all(s in app_taxonomy.SUBCATEGORIES for s in app_taxonomy.DEFAULTS['controlspace'][1]))

# ---- the wire contract is what the standing automation derives from the class: nothing written by hand
from grpcbridge.custom import proto_gen as pg, c_twin

fm = pg.merge_field_map(ST.field_snapshot())
f = fm['fields']
check('the framework\'s own rule gives the field map: 15 fields, tags alphabetical, the four values as double (SI '
      'floats on the wire), flags as bool, counters as int64',
      len(f) == 15 and [n for n in sorted(f, key=lambda n: f[n]['tag'])] == sorted(f)
      and all(f[n]['proto_type'] == 'double' for n in ('setpoint', 'measurement', 'output', 'error'))
      and f['enable']['proto_type'] == 'bool' and f['saturated']['proto_type'] == 'bool'
      and f['command_id']['proto_type'] == 'int64' and f['status']['proto_type'] == 'string', f)
msg, svc = pg.render_message('ControlLoopState', fm), pg.render_service('ControlLoopState')
check('the generated message and service: commands stream down and reports are pushed up as the SAME message',
      'double setpoint' in msg and 'rpc Commands (WatchRequest) returns (stream ControlLoopState)' in svc
      and 'rpc Push (stream ControlLoopState)' in svc, msg)
hh = c_twin.render_c_header('ControlLoopState', fm, 1, version=1, contract_hash=pg.contract_hash(ST.field_snapshot()))
ha = c_twin.render_c_header('ControlLoopState', fm, 1, version=1, contract_hash=pg.contract_hash(ST.field_snapshot()),
                            target='avr')
check('the generated C codec exists for a host and for an AVR board (which has no 8-byte double: the standing '
      'software conversion is used), both with every field',
      all(n in hh and n in ha for n in f) and 'polari_f32_to_f64' in ha and 'polari_f32_to_f64' not in hh)

# ---- the compiler, through the core's graph-compiler seam
from polariNoCode.graph_compilers import compile_with
crow = SimpleNamespace(**PAIRS['GraphCompilerDefinition'][0])


def refused(**k):
    try:
        compile_with(crow, dict(k))
        return ''
    except Exception as e:
        return str(e)


m_plain = mgr([row(B.ControlDesign, name='r', period_s=0.01)], nodes)
m_fw = mgr([row(B.ControlDesign, name='r', period_s=0.01, revision=4, frac_bits=16, report_every=5)], nodes)
check('a design that does not state its fraction bits is refused by the compiler (it still validates and runs)',
      'frac_bits' in refused(manager=m_plain, design_name='r'), refused(manager=m_plain, design_name='r'))
res = compile_with(crow, dict(manager=m_fw, design_name='r'))
names = [a['name'] for a in res['artifacts']]
rep = json.loads(res['artifacts'][-1]['text'])
check('with them stated, the registered compiler gives the step function, the edge and a report of every '
      'coefficient with its rounding error',
      names == ['r_ctl.h', 'ctl_edge.h', 'r_ctl_report.json'] and 'r_ctl_step' in res['artifacts'][0]['text']
      and rep['revision'] == 4 and {c['name'] for c in rep['coefficients']} >= {'r-pid.kp', 'r-pid.ki*dt'}, names)
from controlspace.custom import control_device as DV0
REPLAY = dict(name='r-replay', design_name='r', loop_name='axis-1', device_id=2, board='arduino-uno-r3',
              sensor_json=json.dumps(dict(kind='replay', counts=[0, 100, None], source='selftest table')),
              drive_json=json.dumps(dict(kind='none', source='selftest: nothing driven')))
m_fw.objectTables['ControlBinding'] = {'r-replay': SimpleNamespace(**REPLAY)}
fw = compile_with(crow, dict(manager=m_fw, design_name='r', binding_name='r-replay'))
fn = [a['name'] for a in fw['artifacts']]
cfg = next(a['text'] for a in fw['artifacts'] if a['name'] == 'control_loop_cfg.h')
check('given a binding it gives the DESIGN-DEPENDENT PART of the firmware only (config, step function, edge, sensor '
      'and drive binding): no app, no codec header, no hardware layer, which are the board template\'s; and it says '
      'which board knobs the rows fix and which wire its model expects',
      set(fn) == {'control_loop_cfg.h', 'ctl_edge.h', 'r_ctl.h', 'hw_binding.c', 'r_ctl_report.json'}
      and '#define CTL_DESIGN_REV 4' in cfg and '#define CTL_REPORT_EVERY 5u' in cfg
      and fw['board_part']['knobs'] == {'rig_name': 'axis-1', 'device_id': 2} and fw['board_part']['hal_header'] is None
      and fw['board_part']['wire_hash_v2'] == {'ControlLoopState': DV0.wire_spec()['hash_v2']}, (fn, fw.get('board_part')))
check('a disabled compiler row refuses', refused(manager=m_fw, design_name='r') == '' and 'disabled' in (lambda: (
    setattr(crow, 'enabled', False), refused(manager=m_fw, design_name='r'))[1])().lower())


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
