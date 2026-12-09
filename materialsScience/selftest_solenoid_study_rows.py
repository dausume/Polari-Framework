"""Selftest for the solenoid study import (materialsScience/solenoid_study_rows.py).

  PYTHONPATH=.:modules python3 -m materialsScience.selftest_solenoid_study_rows

Checks, on a plain table manager (no server):
  - the import writes one precomputed SimulationRun and, per series row, one MechMotionSimState and one
    SolenoidActuatorSimState on that run with the same step and time
  - simulations.simulation_series.build_series (the endpoint's own function) returns the recorded series exactly,
    for both classes
  - the static field samples become FieldResultSet rows (static-sweep), not time steps
  - a study whose evidence changed (one byte of a copied series) is refused
  - the seed pairs are well formed; every graph panel names a seeded GraphDefinition of the right class
"""
import json
import os
import shutil
import tempfile
from types import SimpleNamespace

PASSED = FAILED = SKIPPED = 0
STUDY = os.path.expanduser('~/collab/actuator-saturation-20261205/solenoid-demo-framed-sat/electrical-steel/study.json')


def check(label, cond, detail=''):
    global PASSED, FAILED
    if cond:
        PASSED += 1
        print('PASS', label)
    else:
        FAILED += 1
        print('FAIL', label, detail)


def _manager():
    return SimpleNamespace(objectTables={}, objectTypingDict={}, db=SimpleNamespace(saveInstanceInDB=lambda row: None))


def main():
    global SKIPPED
    from materialsScience import solenoid_study_rows as s
    from simulations.simulation_series import build_series

    pairs = s.solenoid_study_seed_pairs()
    graphs = {g['name']: g['source_class'] for g in s.SEED_GRAPH_DEFINITIONS}
    panels = json.loads(s.SEED_MULTI_SCALE_SIMS[0]['panels_json'])
    check('seed pairs well formed; every graph panel names a seeded graph of its source class',
          all(len(p) == 3 for p in pairs) and
          all(p['kind'] != 'graph' or graphs.get(p['graphRef']) == p['sourceClass'] for p in panels))

    if not os.path.exists(STUDY):
        SKIPPED += 1
        print('SKIP import checks (%s absent: run solenoid_study_export first)' % STUDY)
        print('%d/%d checks passed, %d skipped' % (PASSED, PASSED + FAILED, SKIPPED))
        return FAILED == 0
    study = json.load(open(STUDY))
    series = json.load(open(study['modes']['transient-playback']['source']))
    rows = series['rows']
    m = _manager()
    r = s.import_study(m, STUDY)
    check('import ok: run %s, %d steps, %d field rows' % (r.get('run'), r.get('steps', 0), r.get('fieldRows', 0)),
          r['ok'] and r['steps'] == len(rows) and r['fieldRows'] == len(study['modes']['static-field']['samples']),
          r.get('error'))
    run = m.objectTables['SimulationRun'][r['run']]
    check('one precomputed SimulationRun on solenoid-actuator-transient, steps recorded, fails-hot in its label',
          run.status == 'precomputed' and run.simulation_ref == s.SIM_DEF and run.total_steps == len(rows) and
          'FAILS HOT' in run.label)
    mot = build_series(m, r['run'], 'MechMotionSimState', ['q', 'drive'])
    sol = build_series(m, r['run'], 'SolenoidActuatorSimState', ['current_A', 'coil_T_K', 'force_N'])
    worst = max(max(abs(a - b['q']) for a, b in zip(mot['fields']['q'], rows)),
                max(abs(a - b['current_A']) for a, b in zip(sol['fields']['current_A'], rows)),
                max(abs(a - b['coil_T_K']) for a, b in zip(sol['fields']['coil_T_K'], rows)),
                max(abs(a - b['t_s']) for a, b in zip(sol['times'], rows)))
    check('build_series (the endpoint\'s function) returns the recorded series exactly, both classes (%.1e)' % worst,
          len(mot['steps']) == len(rows) == len(sol['steps']) and worst == 0.0 and mot['times'] == sol['times'])
    check('motion drive = the magnetic force (the series meaning), same step on both classes',
          all(a == b for a, b in zip(mot['fields']['drive'], sol['fields']['force_N'])))
    frs = m.objectTables.get('FieldResultSet', {})
    check('static samples are FieldResultSet rows of kind static-sweep (not time steps)',
          len(frs) == r['fieldRows'] and all(v['sample_kind'] == 'static-sweep' for v in frs.values()))
    # scenes: per-run part rows, SimSpaces and page; the real compilers draw parts + ONE plunger track
    from simSpace.compilers.compile_3d import compile_3d
    from simSpace.compilers.compile_2d import compile_2d
    from simSpace.sim_space_binding_definition import SimSpaceBindingDefinition
    for b in s.SEED_BINDINGS:
        s._upsert(m, SimSpaceBindingDefinition, b)
    # a FOREIGN defaultVisible binding (another module's class with rows): must not leak into the solenoid scenes
    from types import SimpleNamespace as _NS
    for dim in ('2d', '3d'):
        s._upsert(m, SimSpaceBindingDefinition, {
            'name': 'foreign-%s' % dim, 'class_name': 'ForeignThing', 'dimensionality': dim, 'enabled': True,
            'binding_json': json.dumps({'enabled': True, 'dimensionality': dim, 'kind': 'object', 'defaultVisible': True,
                                        'position': {'kind': 'fields', 'fields': dict(zip('xyz', ('x', 'y', 'z')))},
                                        'visual': {'shapeRef': 'circle', 'styleRef': 'default'}})})
    m.objectTables.setdefault('ForeignThing', {})['f1'] = _NS(name='f1', x=0.0, y=0.0, z=0.0)
    solids = [p for p in study['parts'] if p.get('rect')]
    parts = [v for v in m.objectTables['SolenoidStudyPart'].values() if v.simulation_run_ref == r['run']]
    check('one SolenoidStudyPart per solid part on the run, rest rectangles copied exactly',
          len(parts) == len(solids) == r['partRows'] and all(
              (p.r0_m, p.r1_m, p.z0_m, p.z1_m) == tuple(q['rect'][k] for k in ('r0', 'r1', 'z0', 'z1'))
              for p in parts for q in solids if q['id'] == p.part_id))
    spaces = {v.name: v for v in m.objectTables['SimSpaceDefinition'].values()}
    msims = {v.name: v for v in m.objectTables['MultiScaleSimulationDefinition'].values()}
    page = msims.get(s.run_page_name(r['run']))
    panels = json.loads(page.panels_json) if page else []
    check('per-run page: 3-D + 2-D scene panels + parts panel pinned to the run (both SimSpaces exist) + 4 graphs on the run',
          page is not None and [p['kind'] for p in panels] == ['scene', 'scene', 'parts'] + ['graph'] * 4 and
          all(p.get('run') == r['run'] or p.get('runs') == [r['run']] for p in panels) and
          all(p['simSpaceRef'] in spaces for p in panels if p['kind'] == 'scene') and
          all(p.get('run') == r['run'] for p in panels if p['kind'] == 'parts'))
    mv = next(p for p in solids if p.get('moving'))
    z_rest = (mv['rect']['z0'] + mv['rect']['z1']) / 2
    for dim, comp, base in (('3d', compile_3d, s.SPACE_3D), ('2d', compile_2d, s.SPACE_2D)):
        w = []
        objs = comp(m, spaces[s.space_name(base, r['run'])], w, [], run_filter=r['run'])[0]
        foreign = [o for o in objs if o['classRef']['className'] == 'ForeignThing']
        check('%s scene: boundClassesOnly keeps a foreign defaultVisible binding out (%d leaked)' % (dim, len(foreign)),
              not foreign)
        st = [o for o in objs if o['classRef']['className'] == 'SolenoidStudyPart']
        pl = [o for o in objs if o['classRef']['className'] == 'SolenoidActuatorSimState']
        sc = s.SCENE_3D_SCALE if dim == '3d' else 1.0       # the 3-D scene is drawn in mm
        err = max(abs(o['position'][-1] / sc - (z_rest + rows[i]['q'] / 1000.0)) for i, o in enumerate(pl))
        ad = pl[0]['userData']['axisymmetricDisplay']
        err = max(err, abs(ad['length'] / sc - (mv['rect']['z1'] - mv['rect']['z0'])))
        check('%s scene: static parts skip the plunger (%d), one plunger object per step at z_rest + q/1000 (%.1e m), '
              'axisymmetric payload, no warnings' % (dim, len(st), err),
              len(st) == len(solids) - 1 and len(pl) == len(rows) and err < 1e-12 and not w and
              all(o['userData'].get('axisymmetricDisplay') and o.get('colorOverride') for o in st + pl[:1]))

    again = s.import_study(m, STUDY)
    check('re-import is idempotent (same run, no duplicate rows)',
          again['ok'] and again['fieldRows'] == 0 and len(m.objectTables['MechMotionSimState']) == len(rows))

    tmp = tempfile.mkdtemp(prefix='study-rows-')
    src = study['modes']['transient-playback']['source']
    cp = os.path.join(tmp, 'series-nominal.json')
    shutil.copy(src, cp)
    with open(cp, 'a') as f:
        f.write(' ')
    bad = dict(study, files=[dict(f, path=cp) if f['path'] == src else f for f in study['files']],
               modes=dict(study['modes'], **{'transient-playback': dict(study['modes']['transient-playback'],
                                                                         source=cp)}))
    bp = os.path.join(tmp, 'study.json')
    json.dump(bad, open(bp, 'w'))
    refused = s.import_study(_manager(), bp)
    check('a study whose series changed by one byte is refused', not refused['ok'] and 'changed' in refused['error'],
          refused)
    # a LIVE-like manager: instances register themselves by id (as treeObject does); upsert must find by name
    class LiveMgr:
        def __init__(self):
            self.objectTables = {}

        def getObjectTyping(self, *a):
            return None

    class Row:
        n = 0

        def __init__(self, manager=None, **kw):
            Row.n += 1
            self.id = 'id%d' % Row.n
            self.__dict__.update(kw)
            manager.objectTables.setdefault('Row', {})[self.id] = self
    lm = LiveMgr()
    a = s._upsert(lm, Row, {'name': 'x', 'v': 1})
    b = s._upsert(lm, Row, {'name': 'x', 'v': 2})
    check('live manager: a row is stored ONCE (under its own id) and re-upsert updates it in place',
          a is b and len(lm.objectTables['Row']) == 1 and b.v == 2, lm.objectTables)
    print('%d/%d checks passed, %d skipped' % (PASSED, PASSED + FAILED, SKIPPED))
    return FAILED == 0


if __name__ == '__main__':
    raise SystemExit(0 if main() else 1)
