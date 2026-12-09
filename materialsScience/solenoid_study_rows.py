"""
@module materialsScience.solenoid_study_rows

Import a finished solenoid study (study.json from solenoid_study_export) into Polari rows, through the EXISTING run /
state / multi-scale structures (Dustin 2026-12-06: reuse the SimSpace multi-level and multi-scale data structures):

  SimulationRun                     one per study (case x core), status 'precomputed', simulation_ref
                                    'solenoid-actuator-transient'; parameter_overrides_json carries the study ref,
                                    the study file's sha256, drive, plunger and winding; label says offline import
  MechMotionSimState  (existing)    per series row: t_s, q (mm), q_dot, q_ddot, drive (= force_N), at_limit,
                                    power_w = force * q_dot; friction / normal / side_force / tip moment 0 (not
                                    solved by this engine: the run label says so)
  SolenoidActuatorSimState (new)    per series row, same run / step / time: currents, voltage, flux, inductance,
                                    force, temperatures, resistance, power, eddy branch
  FieldResultSet      (existing)    one per static field sample (the study's static-field mode), when not already
                                    present: static solves at a plunger offset, NOT frames of the transient

Seeds (solenoid_study_seed_pairs): the SimulationDefinition, the GraphDefinitions, the MultiScaleSimulationDefinition
'solenoid-actuator-study' (graph panels over the imported runs, fanOutSteps comparison of open / framed / generated
designs), and the AnalysisDefinition 'msci-solenoid-study-import' that runs import_study_analysis. Run and state rows
are never seeded (they come from the import, as motion_runs does for mech motion).

The import refuses when any hash in the study no longer matches its file: rows point at evidence, never at a file
that changed after the study was written. Nothing is recomputed; series values are copied as recorded.
"""
import json
import os
from types import SimpleNamespace

SIM_DEF = 'solenoid-actuator-transient'
#: per-run scene / page names (registered by the import: geometry and framing belong to the run)
SPACE_3D = 'solenoid-assembly-3d'
SPACE_2D = 'solenoid-section-2d'
MSIM = 'solenoid-actuator-study'
ANALYSIS = 'msci-solenoid-study-import'
MOTION_FIELDS = ('q', 'q_dot', 'q_ddot', 'drive', 'at_limit')
SOLENOID_FIELDS = ('current_A', 'voltage_V', 'magnetizing_current_A', 'eddy_current_A', 'eddy_power_W',
                   'flux_linkage_Wb', 'inductance_H', 'force_N', 'coil_T_K', 'case_T_K', 'hot_spot_T_K', 'coil_R_ohm',
                   'power_W')


def run_name(study):
    return '%s--%s' % (study['case'], study['core'])


def _is_live(manager):
    return hasattr(manager, 'getObjectTyping')


def _upsert(manager, cls, fields):
    """One row by name into manager.objectTables[class] (+ the db). A live manager gets a real instance, which
    registers ITSELF in the table under its own id (so it is looked up by NAME among the values and never stored a
    second time); a plain table manager (selftests) gets a namespace keyed by name (as mech motion_runs does)."""
    table = manager.objectTables.setdefault(cls.__name__, {})
    live = _is_live(manager)
    row = next((r for r in table.values() if getattr(r, 'name', None) == fields['name']), None) if live else \
        table.get(fields['name'])
    if row is not None:
        for k, v in fields.items():
            setattr(row, k, v)
    elif live:
        row = cls(manager=manager, **fields)
    else:
        row = SimpleNamespace(**fields)
        table[fields['name']] = row
    db = getattr(manager, 'db', None)
    if db is not None and hasattr(db, 'saveInstanceInDB'):
        db.saveInstanceInDB(row)
    return row


def verify_study(study):
    """Every file the study names still has its recorded sha256 -> list of problems ([] = good)."""
    from materialsScience.solenoid_study_export import sha256
    out = []
    for f in study.get('files', ()):
        if not os.path.exists(f['path']):
            out.append('missing: %s' % f['path'])
        elif sha256(f['path']) != f['sha256']:
            out.append('changed since the study was written: %s' % f['path'])
    return out


#: display colours by role (display only; never assign material)
ROLE_COLORS = {'coil': '#b87333', 'armature': '#4f6d8a', 'frame': '#7d8a96', 'spool': '#d9c48a', 'case': '#9aa5ad'}
#: cutaway sweep of the 3-D assembly: 1.5 pi leaves a quarter open (DISPLAY only)
CUTAWAY_SWEEP = 1.5 * 3.141592653589793


def _material_name(m):
    return (m.get('name') or '') if isinstance(m, dict) else (m or '')


def part_display(study, p, sweep=CUTAWAY_SWEEP):
    """Renderer payload + centres of one solid part (rect at rest, metres)."""
    rc = p['rect']
    refs = {q['id']: q.get('partRef', '') for q in study['parts']}
    parent = refs.get(p.get('parent') or '', '') or (study.get('assembly') or {}).get('ref', '')
    ud = {'axisymmetricDisplay': {'r0': rc['r0'], 'r1': rc['r1'], 'length': rc['z1'] - rc['z0'], 'sweep': sweep},
          'partRef': p.get('partRef', ''), 'parentRef': parent, 'region': p.get('regionId'),
          'role': p.get('role', ''), 'material': _material_name(p.get('material'))}
    return {'display_json': json.dumps(ud), 'parent_ref': parent, 'z_m': (rc['z0'] + rc['z1']) / 2,
            'section_x_m': (rc['r0'] + rc['r1']) / 2}


def plunger_display(study):
    mv = study['motion'].get('movingPart')
    p = next((q for q in study['parts'] if q.get('rect') and (q.get('partRef') == mv or q['id'] == mv)), None) or \
        next(q for q in study['parts'] if q.get('rect') and q.get('moving'))
    return part_display(study, p)


#: part id -> part type (the generator families: round solenoid_geometry, concentric solenoid_multispool, D-frame)
PART_TYPES = {
    'plunger': 'SolenoidPlungerPart', 'pole': 'SolenoidPolePiece', 'housing': 'SolenoidContainment',
    'top-plate': 'SolenoidEndPlateTop', 'bottom-plate': 'SolenoidEndPlateBottom', 'spool-tube': 'SolenoidSpoolCore',
    'spool-flange-lower': 'SolenoidSpoolFlangeLower', 'spool-flange-upper': 'SolenoidSpoolFlangeUpper',
    'winding': 'SolenoidMagnetWire', 'winding-wire': 'SolenoidMagnetWireCentreline', 'assembly': 'SolenoidAssembly',
    'stator': 'SolenoidStator', 'spool': 'SolenoidSpool',
}


def part_type(part_id, role=''):
    """A part id -> its type name. Indexed families: spool-<i> -> SolenoidSpoolConcentric<i>, spool-<i>-shell ->
    SolenoidSpoolShell<i>, winding-<i> -> SolenoidMagnetWire<i>, spool-<i>-flange-<side> ->
    SolenoidSpoolConcentric<i>Flange<Side>; anything else -> 'Solenoid' + CamelCase(id) (never the bare class)."""
    import re as _re
    if part_id in PART_TYPES:
        return PART_TYPES[part_id]
    m = _re.fullmatch(r'spool-(\d+)(-shell)?', part_id)
    if m:
        return ('SolenoidSpoolShell%s' if m.group(2) else 'SolenoidSpoolConcentric%s') % m.group(1)
    m = _re.fullmatch(r'spool-(\d+)-flange-(\w+)', part_id)
    if m:
        return 'SolenoidSpoolConcentric%sFlange%s' % (m.group(1), m.group(2).capitalize())
    m = _re.fullmatch(r'winding-(\d+)', part_id)
    if m:
        return 'SolenoidMagnetWire%s' % m.group(1)
    return 'Solenoid' + ''.join(w.capitalize() for w in _re.split(r'[^A-Za-z0-9]+', part_id) if w)


def write_part_rows(manager, study, run):
    """One SolenoidStudyPart per solid part (rect present) of the study, on this run. -> count"""
    from materialsScience.solenoid_study_part import SolenoidStudyPart
    n = 0
    for p in study['parts']:
        rc = p.get('rect')
        if not rc:
            continue
        d = part_display(study, p)
        _upsert(manager, SolenoidStudyPart, {
            'name': '%s--%s' % (run, p['id']), 'simulation_run_ref': run, 'study_ref': study['studyRef'],
            'part_id': p['id'], 'part_ref': p.get('partRef', ''), 'parent_ref': d['parent_ref'],
            'display_name': '%s · %s' % (part_type(p['id'], p.get('role', '')), p.get('displayName') or p['id']),
            'part_type': part_type(p['id'], p.get('role', '')), 'role': p.get('role', ''),
            'material': _material_name(p.get('material')),
            'region_id': -1 if p.get('regionId') is None else int(p['regionId']), 'moving': bool(p.get('moving')),
            'r0_m': rc['r0'], 'r1_m': rc['r1'], 'z0_m': rc['z0'], 'z1_m': rc['z1'], 'x_m': 0.0, 'y_m': 0.0,
            'z_m': d['z_m'], 'section_x_m': d['section_x_m'], 'section_y_m': d['z_m'],
            'color': ROLE_COLORS.get(p.get('role', ''), '#8a8f94'), 'display_json': d['display_json'],
            # a (re-)import is the envelope again until msci-solenoid-attach-detail re-verifies detail against it
            'shape_ref_2d': '', 'shape_ref_3d': '', 'detail_ref': '',
            'note': p.get('note', '')})
        n += 1
    return n


def space_name(base, run):
    return '%s--%s' % (base, run)


def run_page_name(run):
    return '%s--%s' % (MSIM, run)


def write_run_scenes(manager, study, run):
    """Per-run SimSpaceDefinition rows (3-D assembly, 2-D axial half-section; viewport fitted to the run's parts
    over the whole stroke) and a per-run MultiScaleSimulationDefinition page (/multi-scale-sim/<name>) whose panels pin
    that run: both scenes + the four graphs. Bindings are the seeded SolenoidStudyPart / SolenoidActuatorSimState
    ones (defaultVisible False: only these scenes show them). -> the page name"""
    from simSpace.sim_space_binding_definition import SimSpaceBindingDefinition
    from simSpace.sim_space_definition import SimSpaceDefinition
    from simulations.multi_scale_simulation_definition import MultiScaleSimulationDefinition
    # the boot seeder only CREATES missing rows; the bindings these scenes rely on are upserted here so a changed
    # binding (e.g. display.scale) reaches an existing instance with its next import
    for b in SEED_BINDINGS:
        _upsert(manager, SimSpaceBindingDefinition, b)
    rects = [p['rect'] for p in study['parts'] if p.get('rect')]
    stroke = study['motion'].get('strokeM') or [0.0, 0.0]
    r1 = max(r['r1'] for r in rects)
    z0 = min(r['z0'] for r in rects) + min(0.0, stroke[0])
    z1 = max(r['z1'] for r in rects) + max(0.0, stroke[1])
    # viewport extents are HALF-extents (SimSpace viewport contract: center +/- extent)
    zc, half = (z0 + z1) / 2, max(z1 - z0, 2 * r1) / 2 * 1.15
    s = SCENE_3D_SCALE
    eng = study.get('engineering') or {}
    verdict = ('FAILS HOT: this cold playback is NOT sustained operation' if eng.get('failsHot') else
               'does not pull in even at ambient' if eng.get('pullsInCold') is False else
               'pulls in hot (study engineering.hotPullIn)')
    bound = json.dumps([{'className': 'SolenoidStudyPart'}, {'className': 'SolenoidActuatorSimState'}])
    common = ('Run %s (study %s): the exact geometry this run solved, from its study.json (metres, axis +z). The '
              'plunger is placed from the recorded travel q of the selected step (z = z_rest + q / 1000). %s. ' %
              (run, study['studyRef'], verdict))
    _upsert(manager, SimSpaceDefinition, {
        'name': space_name(SPACE_3D, run), 'dimensionality': '3d', 'coordinate_system': 'math', 'unit_scale': 1.0,
        'description': common + 'Drawn in MILLIMETRES (rows in metres). Solid of revolution about z; the quarter cutaway is a display operation only; the '
                                'winding is drawn as its envelope, not individual turns.',
        'viewport_json': json.dumps({'center': [0, 0, zc * s], 'extent': [half * s] * 3}),
        'camera_json': json.dumps({'mode': 'orbit', 'position': [1.5 * half * s, -2.1 * half * s, (zc + 1.1 * half) * s],
                                   'target': [0, 0, zc * s], 'up': [0, 0, 1]}),
        'bound_classes_json': bound, 'definition': json.dumps({'sceneHelpers': False, 'boundClassesOnly': True})})
    _upsert(manager, SimSpaceDefinition, {
        'name': space_name(SPACE_2D, run), 'dimensionality': '2d', 'coordinate_system': 'math', 'unit_scale': 1.0,
        'description': common + 'Axial half-section: r to the right, z up (m); each part is its solved r-z rectangle.',
        'viewport_json': json.dumps({'center': [r1 * 0.55, zc], 'extent': [r1 * 0.7, half]}),
        'camera_json': '', 'bound_classes_json': bound, 'definition': json.dumps({'boundClassesOnly': True})})
    name = run_page_name(run)
    graphs = [('solenoid-plunger-travel', 'MechMotionSimState'), ('solenoid-coil-current', 'SolenoidActuatorSimState'),
              ('solenoid-force', 'SolenoidActuatorSimState'), ('solenoid-temperatures', 'SolenoidActuatorSimState')]
    _upsert(manager, MultiScaleSimulationDefinition, {
        'name': name,
        'description': '%s: 3-D assembly and 2-D section of run %s, with its recorded plunger travel, currents, force '
                       'and temperatures. %s. Imported study (precomputed); nothing is re-solved in the browser.'
                       % (study.get('subject') or run, run, verdict),
        'member_simulation_refs_json': json.dumps([SIM_DEF]), 'coupling_refs_json': '[]',
        'primary_simulation_ref': SIM_DEF, 'stages_json': '[]',
        'panels_json': json.dumps(
            [{'kind': 'scene', 'simSpaceRef': space_name(SPACE_3D, run), 'run': run,
              'title': '3-D assembly (cutaway is display only)'},
             {'kind': 'scene', 'simSpaceRef': space_name(SPACE_2D, run), 'run': run, 'title': '2-D axial section'},
             # Dustin 2026-12-07: tab through every individual part beside the overall views (Codex msim-parts-panel)
             {'kind': 'parts', 'sourceClass': 'SolenoidStudyPart', 'run': run, 'title': 'Parts (tab through)'}] +
            [{'kind': 'graph', 'graphRef': g, 'sourceClass': c, 'runs': [run]} for g, c in graphs]),
        'display_ref': '', 'compare_run_policy_json': json.dumps({'mode': 'single', 'runs': [run]}),
        'profile_ref': '', 'enabled': True})
    return name


def import_study(manager, study_path, field_rows=True):
    """study.json -> SimulationRun + per-step MechMotionSimState and SolenoidActuatorSimState rows (+ FieldResultSet
    rows for the static samples). -> {'ok', 'run', 'steps', 'fieldRows', 'error'}"""
    from simulations.simulation_run import SimulationRun
    from mech.objects.motion.MechMotionSimState import MechMotionSimState
    from materialsScience.solenoid_actuator_state import SolenoidActuatorSimState
    from materialsScience.solenoid_study_export import FORMAT, sha256
    with open(study_path) as f:
        study = json.load(f)
    if study.get('format') != FORMAT:
        return {'ok': False, 'error': 'not a %s file' % FORMAT}
    bad = verify_study(study)
    if bad:
        return {'ok': False, 'error': 'study evidence does not match: ' + '; '.join(bad[:5])}
    mode = study['modes']['transient-playback']
    with open(mode['source']) as f:
        series = json.load(f)
    rows = series['rows']
    run = run_name(study)
    dt = rows[1]['t_s'] - rows[0]['t_s'] if len(rows) > 1 else 0.0
    eng = study.get('engineering') or {}
    label = ('offline import of %s (sha256 %s) via %s; motion rows carry q / q_dot / q_ddot / drive (= magnetic '
             'force) only: friction, normal and side force are not solved by this engine%s'
             % (mode['source'], sha256(mode['source'])[:16], os.path.basename(study_path),
                '; FAILS HOT: not sustained operation' if eng.get('failsHot') else
                '; DOES NOT PULL IN even at ambient' if eng.get('pullsInCold') is False else ''))
    _upsert(manager, SimulationRun, {
        'name': run, 'simulation_ref': SIM_DEF, 'status': 'precomputed',
        'started_at': study.get('runWrittenAt', ''), 'completed_at': study.get('runWrittenAt', ''),
        'total_steps': len(rows), 'recorded_steps': len(rows), 'last_recorded_step': len(rows) - 1,
        'error_message': '', 'label': label, 'initial_conditions_overrides_json': '{}',
        'time_step_seconds': dt, 'field_save_overrides_json': '{}',
        'parameter_overrides_json': json.dumps({
            'studyRef': study['studyRef'], 'study': os.path.abspath(study_path),
            'studySha256': sha256(study_path), 'drive': study['drive'], 'motion': study['motion'],
            'winding': study['winding'], 'failsHot': eng.get('failsHot'),
            'eddyNetworkInTransient': study.get('eddyNetworkInTransient')}),
        'coupled_run_refs_json': '{}'})
    pl = plunger_display(study)
    for step, r in enumerate(rows):
        t = float(r['t_s'])
        _upsert(manager, MechMotionSimState, dict(
            {'name': '%s-mech-motion-%d' % (run, step), 'simulation_run_ref': run, 'run_ref': run, 'step': step,
             'time': t, 't_s': t, 'friction': 0.0, 'normal': 0.0, 'side_force': 0.0, 'tip_moment_nm': 0.0,
             'stop_force': 0.0, 'power_w': float(r['force_N']) * float(r['q_dot']) / 1000.0},
            **{k: (bool(r[k]) if k == 'at_limit' else float(r[k])) for k in MOTION_FIELDS}))
        _upsert(manager, SolenoidActuatorSimState, dict(
            {'name': '%s-solenoid-%d' % (run, step), 'simulation_run_ref': run, 'step': step, 'time': t, 't_s': t,
             'plunger_x_m': 0.0, 'plunger_y_m': 0.0, 'plunger_section_x_m': pl['section_x_m'],
             'plunger_z_m': pl['z_m'] + float(r['q']) / 1000.0, 'plunger_display_json': pl['display_json']},
            **{k: float(r.get(k) or 0.0) for k in SOLENOID_FIELDS}))
    n_parts = write_part_rows(manager, study, run)
    page = write_run_scenes(manager, study, run)
    n_fields = 0
    if field_rows:
        from materialsScience.field_results import read_field_result, row_kwargs, save_row
        have = {getattr(r, 'name', k) for k, r in (manager.objectTables.get('FieldResultSet') or {}).items()}
        for s in study['modes']['static-field']['samples']:
            if s['name'] in have:
                continue
            fr = read_field_result(s['manifest'])
            if not fr.get('ok'):
                return {'ok': False, 'error': 'field %s: %s' % (s['name'], fr.get('error'))}
            m = fr['manifest']
            kw = row_kwargs(m, os.path.join(os.path.dirname(s['manifest']), m['file']), s['manifest'])
            kw['notes'] = (kw.get('notes', '') + ' | static sample of study %s at q = %g mm, I = %.6g A'
                           % (study['studyRef'], s['plungerOffsetMm'], s['coilCurrentA'])).strip(' |')
            res = save_row(manager, s['name'], kw)
            if not res.get('persisted'):
                return {'ok': False, 'error': 'field row %s: %s' % (s['name'], res.get('persist_error'))}
            n_fields += 1
    return {'ok': True, 'run': run, 'steps': len(rows), 'fieldRows': n_fields, 'partRows': n_parts,
            'studyRef': study['studyRef'],
            'scenes': {'3d': '/api/simspace/%s/snapshot?run=%s' % (space_name(SPACE_3D, run), run),
                       '2d': '/api/simspace/%s/snapshot?run=%s' % (SPACE_2D, run),
                       'page': '/multi-scale-sim/%s' % page, 'comparisonPage': '/multi-scale-sim/%s' % MSIM},
            'failsHot': eng.get('failsHot'),
            'series': {'motion': '/api/simulations/runs/%s/series?class=MechMotionSimState&fields=q,q_dot' % run,
                       'solenoid': '/api/simulations/runs/%s/series?class=SolenoidActuatorSimState&fields='
                                   'current_A,force_N,coil_T_K,case_T_K,hot_spot_T_K' % run}}


def import_study_analysis(manager, study_json='', field_rows='1'):
    """AnalysisDefinition msci-solenoid-study-import: study_json = one study.json path, or several separated by
    commas / newlines."""
    paths = [p.strip() for p in str(study_json).replace('\n', ',').split(',') if p.strip()]
    if not paths:
        return {'ok': False, 'error': 'study_json: give the path of a study.json (solenoid_study_export)'}
    out = [import_study(manager, p, field_rows=str(field_rows) not in ('0', 'false', 'False', '')) for p in paths]
    return {'ok': all(o['ok'] for o in out), 'imports': out}


# ---------------------------------------------------------------- mpe-18: a design run as ONE Polari function
RUN_DESIGN = 'msci-solenoid-design-run'
FIELD_POLICIES = ('keep-files', 'summary')


def runs_dir():
    return os.environ.get('POLARI_SOLENOID_RUNS_DIR') or os.path.join(os.environ.get('DATABASE_PATH', './data'),
                                                                      'solenoid-runs')


def _imported(manager, case, core):
    name = '%s--%s' % (case, core)
    return next((r for r in (manager.objectTables.get('SimulationRun') or {}).values()
                 if getattr(r, 'name', None) == name and getattr(r, 'status', '') == 'precomputed'), None)


def _drop_field_files(manager, study_path):
    """Field policy 'summary': delete the VTU files of a study's static samples AFTER their FieldResultSet rows are
    written; the rows keep sha256, manifest (fields, frame, solver, accountability) and say the file is not kept."""
    with open(study_path) as f:
        study = json.load(f)
    dropped = 0
    names = {s['name']: s for s in study['modes']['static-field']['samples']}
    for key, r in (manager.objectTables.get('FieldResultSet') or {}).items():
        d = r if isinstance(r, dict) else r.__dict__          # stub rows are dicts keyed by name; live rows objects
        nm = d.get('name', key)
        ref = d.get('file_ref') or ''
        if nm not in names or not ref or not os.path.exists(ref):
            continue
        os.remove(ref)
        d['notes'] = ((d.get('notes') or '') + ' | file not kept (field policy summary): sha256 %s identifies it; '
                      're-run the design to regenerate' % d.get('sha256', '')).strip(' |')
        db = getattr(manager, 'db', None)
        if not isinstance(r, dict) and db is not None and hasattr(db, 'saveInstanceInDB'):
            db.saveInstanceInDB(r)
        dropped += 1
    return dropped


def run_design(manager, design='', design_json='', cores='', out_dir='', fields='keep-files', corners='1',
               winding_model='pack'):
    """generate -> case_spec -> run_case (FieldResultSet rows as it writes) -> export_study per core ->
    import_study (SimulationRun + per-step state rows + part rows + scenes + page). The unit of work is one
    design; a design whose core runs are already imported is skipped, and one whose verified study.json exists is
    imported without re-solving (resume). Synchronous: one transient case is minutes to ~25 min of FEM."""
    from materialsScience import solenoid_geometry as g
    from materialsScience.solenoid_actuator_case import run_case
    from materialsScience.solenoid_study_export import export_study
    # a no-code solution passes unset inputs as None (overriding these defaults): normalise
    design, design_json, cores, out_dir = design or '', design_json or '', cores or '', out_dir or ''
    fields, winding_model = fields or 'keep-files', winding_model or 'pack'
    corners = '1' if corners is None else corners
    if fields not in FIELD_POLICIES:
        return {'ok': False, 'error': 'fields is one of %s' % (FIELD_POLICIES,)}
    if design_json:
        d = json.loads(design_json)
        if not d.get('name'):
            return {'ok': False, 'error': 'design_json needs a name'}
    elif design in g.DESIGNS:
        d = design
    else:
        return {'ok': False, 'error': 'design is one of %s, or give design_json' % sorted(g.DESIGNS)}
    gen = g.generate(d, winding_model=winding_model)
    if not gen.get('ok', True) or 'spec' not in gen:
        return {'ok': False, 'error': 'generate: %s' % gen.get('error')}
    spec = g.case_spec(gen)
    want = [c.strip() for c in cores.split(',') if c.strip()] or [c['name'] for c in spec['cores']]
    spec['cores'] = [c for c in spec['cores'] if c['name'] in want]
    if not spec['cores']:
        return {'ok': False, 'error': 'no such cores %s' % want}
    case = spec['name']
    root = out_dir or runs_dir()
    case_dir = os.path.join(root, case)
    todo, out = [], []
    for c in spec['cores']:
        if _imported(manager, case, c['name']) is not None:
            out.append({'core': c['name'], 'skipped': 'already imported', 'run': '%s--%s' % (case, c['name'])})
            continue
        sp = os.path.join(case_dir, c['name'], 'study.json')
        if os.path.exists(sp) and not verify_study(json.load(open(sp))):
            r = import_study(manager, sp)
            if r.get('ok') and fields == 'summary':
                r['fieldFilesDropped'] = _drop_field_files(manager, sp)
            out.append(dict(r, core=c['name'], resumed='verified study.json, not re-solved'))
            continue
        todo.append(c['name'])
    solve = None
    if todo:
        spec_run = dict(spec, cores=[c for c in spec['cores'] if c['name'] in todo])
        solve = run_case(spec_run, root, write_fields=True, corners=str(corners) not in ('0', 'false', ''),
                         manager=manager)
        if not solve.get('ok'):
            return {'ok': False, 'error': 'run_case: %s' % solve.get('error'), 'done': out}
        for core in todo:
            ex = export_study(spec_run, case_dir, core)
            if not ex.get('ok'):
                return {'ok': False, 'error': 'export %s: %s' % (core, ex.get('error')), 'done': out}
            r = import_study(manager, ex['study'])
            if r.get('ok') and fields == 'summary':
                r['fieldFilesDropped'] = _drop_field_files(manager, ex['study'])
            out.append(dict(r, core=core))
    return {'ok': all(o.get('ok', True) for o in out), 'case': case, 'caseDir': case_dir, 'fields': fields,
            'solved': todo, 'cores': out}


# ---------------------------------------------------------------- seeds (existing classes only + the new state)

#: Run names the comparison expects once imported (the seed names them; missing ones are simply absent).
COMPARE_RUNS = ['solenoid-demo-framed-sat--electrical-steel', 'solenoid-demo-framed-sat--low-carbon-steel',
                'solenoid-demo-open-sat--electrical-steel', 'solenoid-demo-open-sat--low-carbon-steel',
                'gen-demo-24v-40mm--electrical-steel', 'gen-latch-12v-6mm--electrical-steel']

SEED_SIMULATION_DEFINITIONS = [{
    'name': SIM_DEF,
    'description': 'Solenoid actuator transient (materialsScience engines/solenoid_actuator): circuit + 1-DOF plunger '
                   'motion + two-node winding thermal (+ fitted iron eddy network), over a magnetostatic flux table. '
                   'Runs are PRECOMPUTED imports of a study (msci-solenoid-study-import); motion in '
                   'MechMotionSimState, circuit and thermal in SolenoidActuatorSimState, same run and step.',
    'intent': 'feasibility',
    'participating_sim_state_classes_json': json.dumps(['MechMotionSimState', 'SolenoidActuatorSimState']),
    'time_step_seconds': 0.005, 'duration_seconds': 10.0, 'recording_interval_steps': 1,
    'initial_conditions_overrides_json': '{}',
    'parameters_json': json.dumps({'study_format': 'polari-solenoid-study/1',
                                   'q_unit': 'mm', 'q_to_geometry': 'z = z_rest + q / 1000 (m)'}),
}]


def _graph(name, cls, ys, ylabel, desc):
    return {'name': name, 'description': desc, 'source_class': cls,
            'definition': json.dumps({'graphConfig': {
                'renderStyle': 'lineY', 'xDimension': 'time', 'yDimensions': list(ys), 'seriesColors': [],
                'options': {'legend': True, 'xLabel': 'time (s)', 'yLabel': ylabel}, 'aggregation': None}})}


SEED_GRAPH_DEFINITIONS = [
    _graph('solenoid-plunger-travel', 'MechMotionSimState', ['q'], 'plunger travel q (mm, +z into the coil)',
           'Recorded plunger travel of the solenoid transient (pull-in, seat, release).'),
    _graph('solenoid-coil-current', 'SolenoidActuatorSimState', ['current_A', 'magnetizing_current_A',
                                                                 'eddy_current_A'], 'current (A)',
           'Coil terminal current and its magnetizing / iron-eddy branches (the dip at pull-in is the back-EMF).'),
    _graph('solenoid-force', 'SolenoidActuatorSimState', ['force_N'], 'magnetic force on the plunger (N)',
           'Magnetic force along +q from the saturating co-energy table.'),
    _graph('solenoid-temperatures', 'SolenoidActuatorSimState', ['coil_T_K', 'hot_spot_T_K', 'case_T_K'],
           'temperature (K)', 'Winding mean, winding hot spot and case node over the run. The hot-operation check '
                              '(study engineering.hotPullIn) decides sustained operation, not this cold run.'),
]

SEED_MULTI_SCALE_SIMS = [{
    'name': MSIM,
    'description': 'Solenoid actuator study: the same transient across designs (the demo open / framed, and the '
                   'designs from the reusable generator) and core materials. Levels: assembly -> part -> field '
                   'region -> material, by the study\'s partRef / regionId. Static fields are FieldResultSet rows '
                   '(static solves at plunger offsets), never frames of the playback. Each imported run also gets its OWN '
                   'page, solenoid-actuator-study--<run>, with its 3-D assembly and 2-D section scenes (geometry and '
                   'framing belong to the run); this page compares the runs\' graphs.',
    'member_simulation_refs_json': json.dumps([SIM_DEF]),
    'coupling_refs_json': '[]',
    'primary_simulation_ref': SIM_DEF,
    'stages_json': '[]',
    'panels_json': json.dumps([
        {'kind': 'graph', 'graphRef': 'solenoid-plunger-travel', 'sourceClass': 'MechMotionSimState',
         'runs': ['primary', 'compare']},
        {'kind': 'graph', 'graphRef': 'solenoid-coil-current', 'sourceClass': 'SolenoidActuatorSimState',
         'runs': ['primary', 'compare']},
        {'kind': 'graph', 'graphRef': 'solenoid-force', 'sourceClass': 'SolenoidActuatorSimState',
         'runs': ['primary', 'compare']},
        {'kind': 'graph', 'graphRef': 'solenoid-temperatures', 'sourceClass': 'SolenoidActuatorSimState',
         'runs': ['primary', 'compare']},
    ]),
    'display_ref': '',
    'compare_run_policy_json': json.dumps({'mode': 'fanOutSteps', 'runs': COMPARE_RUNS}),
    'profile_ref': '', 'enabled': True,
}]

#: the 3-D scene is drawn in MILLIMETRES (rows stay in metres): the three renderer's camera near plane is a fixed
#: 0.1 scene unit, which in metres clips a 40 mm part whole. The 2-D scene stays in metres (no near plane).
SCENE_3D_SCALE = 1000.0
#: hover label of the moving plunger (drawn from the per-step state rows, not a part row)
PLUNGER_LABEL = 'SolenoidPlungerPart · plunger (moving armature)'


def _binding(name, cls, dim, pos, shape, display):
    return {'name': name, 'class_name': cls, 'dimensionality': dim, 'enabled': True,
            'binding_json': json.dumps({
                'enabled': True, 'dimensionality': dim, 'kind': 'object', 'position': {'kind': 'fields', 'fields': pos},
                'visual': {'shapeRef': shape, 'styleRef': 'matte-gray'}, 'display': display,
                'clickAction': 'navigate-to-instance', 'defaultVisible': False,
                **({'temporal': {'kind': 'time', 'field': 'time', 'unit': 'second', 'cumulative': False}}
                   if cls == 'SolenoidActuatorSimState' else {})})}


#: SimSpace bindings (compiler display extras: simSpace.compilers.common.apply_display_fields). Static parts skip the
#: moving one; the plunger comes from the per-step state rows (one render track per run).
SEED_BINDINGS = [
    _binding('SolenoidStudyPart-3d', 'SolenoidStudyPart', '3d', {'x': 'x_m', 'y': 'y_m', 'z': 'z_m'},
             'display:axisymmetric-solid', {'skipWhenField': 'moving', 'userDataField': 'display_json',
                                            'colorField': 'color', 'labelField': 'display_name',
                                            'trackKeyField': 'part_ref', 'scale': SCENE_3D_SCALE,
                                            'shapeRefField': 'shape_ref_3d'}),
    _binding('SolenoidStudyPart-2d', 'SolenoidStudyPart', '2d', {'x': 'section_x_m', 'y': 'section_y_m'},
             'display:axisymmetric-section', {'skipWhenField': 'moving', 'userDataField': 'display_json',
                                              'colorField': 'color', 'labelField': 'display_name',
                                              'trackKeyField': 'part_ref', 'shapeRefField': 'shape_ref_2d'}),
    _binding('SolenoidActuatorSimState-plunger-3d', 'SolenoidActuatorSimState', '3d',
             {'x': 'plunger_x_m', 'y': 'plunger_y_m', 'z': 'plunger_z_m'}, 'display:axisymmetric-solid',
             {'userDataField': 'plunger_display_json', 'trackKeyField': 'simulation_run_ref',
              'color': ROLE_COLORS['armature'], 'scale': SCENE_3D_SCALE, 'label': PLUNGER_LABEL}),
    _binding('SolenoidActuatorSimState-plunger-2d', 'SolenoidActuatorSimState', '2d',
             {'x': 'plunger_section_x_m', 'y': 'plunger_z_m'}, 'display:axisymmetric-section',
             {'userDataField': 'plunger_display_json', 'trackKeyField': 'simulation_run_ref',
              'color': ROLE_COLORS['armature'], 'label': PLUNGER_LABEL}),
]

SEED_ANALYSES = [{
    'name': ANALYSIS, 'domain': 'materialsScience',
    'callable_ref': 'materialsScience.solenoid_study_rows:import_study_analysis',
    'description': 'Import a finished solenoid study (study.json) as a precomputed SimulationRun with '
                   'MechMotionSimState + SolenoidActuatorSimState rows per step and FieldResultSet rows for its '
                   'static field samples. Refuses when any file hash in the study no longer matches.',
    'params_json': json.dumps({'study_json': 'path of a study.json (or several, comma separated)',
                               'field_rows': '1 to add FieldResultSet rows for the static samples'}),
    'enabled': True, 'is_prior': False, 'provenance_id': 'mpe-9-study-import',
    'notes': 'Dustin 2026-12-06: reuse the existing run / state / multi-scale structures; no custom API.'}]


SEED_ANALYSES.append({
    'name': RUN_DESIGN, 'domain': 'materials_science', 'callable_ref': 'materialsScience.solenoid_study_rows:run_design',
    'description': 'Run one solenoid design end to end inside Polari: generate its parts, solve the transient case '
                   '(saturating magnetics, two-node thermal, corners), write FieldResultSet rows, export + import the '
                   'study (SimulationRun + per-step rows + part rows + its 3-D/2-D scenes and page). Resumes: imported '
                   'cores are skipped, verified studies re-imported without re-solving.',
    'params_json': json.dumps({'design': 'a solenoid_geometry.DESIGNS name', 'design_json': 'or a full design dict '
                               '(with name)', 'cores': 'comma list of core names (default all)', 'out_dir':
                               'run files root (default $POLARI_SOLENOID_RUNS_DIR or $DATABASE_PATH/solenoid-runs)',
                               'fields': 'keep-files | summary (VTU dropped after its row; sha256 + manifest kept)',
                               'corners': '1 = tolerance corners', 'winding_model': 'pack | window'}),
    'enabled': True, 'is_prior': False, 'provenance_id': 'mpe-18-design-run',
    'notes': 'Dustin 2026-12-06: everything runnable from Polari as rows; persistence chosen per run.'})
GEOMETRY_BUNDLE = 'msci-solenoid-geometry-bundle'
SEED_ANALYSES.append({
    'name': GEOMETRY_BUNDLE, 'domain': 'materials_science',
    'callable_ref': 'materialsScience.solenoid_geometry_bundle:geometry_bundle_analysis',
    'description': 'Write the FULL generated definition of a solenoid design (schema polari.solenoid-geometry.v2) for '
                   'detailed rendering: part tree with part types and features (printed pitch groove, lead slot, '
                   'leads), winding layers, the wire helix through every turn, FDM print/coat sizing, checks, labels.',
    'params_json': json.dumps({'design': 'a solenoid_geometry.DESIGNS name', 'design_json': 'or a full design dict',
                               'out_dir': 'default $POLARI_SOLENOID_RUNS_DIR/geometry',
                               'pts_per_turn': 'helix points per turn (default 24)',
                               'family': "'' / round (default) or dframe",
                               'point_json': 'dframe: a design-space point (DesignSpacePoint.point_json)',
                               'name': 'dframe: the bundle name'}),
    'enabled': True, 'is_prior': False, 'provenance_id': 'mpe-18-geometry-bundle',
    'notes': 'Dustin 2026-12-07: renders too abstract; Blender (Codex) builds the detailed render from this bundle.'})
ATTACH_DETAIL = 'msci-solenoid-attach-detail'
SEED_ANALYSES.append({
    'name': ATTACH_DETAIL, 'domain': 'materials_science',
    'callable_ref': 'materialsScience.solenoid_detail_rows:attach_detail_analysis',
    'description': 'Draw a run\'s parts in DETAIL: 2-D true section from the geometry bundle (every wire turn a circle, '
                   'printed groove notches) and 3-D Blender assets (the wire swept along every turn, grooved spool), '
                   'verified per part against the solved geometry (partRef + r-z rect); RenderPartAsset rows per asset.',
    'params_json': json.dumps({'run': 'the imported run (SolenoidStudyPart.simulation_run_ref)',
                               'bundle_path': 'the design\'s *.geometry.json (msci-solenoid-geometry-bundle)',
                               'assets_dir': 'optional: the Blender export folder holding assets.json',
                               'asset_url_base': 'URL prefix the browser loads asset files from (default '
                                                 '/solenoid-assets)'}),
    'enabled': True, 'is_prior': False, 'provenance_id': 'mpe-18-attach-detail',
    'notes': 'Dustin 2026-12-07: "a wire needs to actually look like a wire not just a block in the 3d picture".'})
RUN_SOLUTION = 'msci-run-solenoid-study-import'


def _run_solution():
    """DirectInvocation -> AnalysisCall -> ReturnValue (the mech_analysis_seed pattern): the import as a runnable
    no-code solution, so a user starts it from Polari (/executeSolutionStepped), not from Python."""
    from polariNoCode import graph_builder as gb
    params = json.loads(SEED_ANALYSES[0]['params_json'])
    graph = gb.solution(
        RUN_SOLUTION,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': ANALYSIS, 'params': {k: gb.var_src(k) for k in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'))
    return {'name': RUN_SOLUTION, 'function_name': RUN_SOLUTION.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph), 'category': '',
            'contract_json': json.dumps({
                'description': SEED_ANALYSES[0]['description'] + ' Each run then has its own page '
                               '/multi-scale-sim/solenoid-actuator-study--<run> (3-D assembly, 2-D section, graphs).',
                'inputs': [{'name': k, 'required': k == 'study_json', 'description': v} for k, v in params.items()],
                'returns': [{'name': 'result', 'description': 'per study: ok, run, steps, partRows, scenes.page'}],
                'executionRights': 'invoker'})}


def solenoid_study_seed_pairs():
    """Additive seed pairs: the new state class (empty: rows come from the import), the simulation, graphs, the
    multi-scale study and the import analysis."""
    from materialsScience.solenoid_actuator_state import SolenoidActuatorSimState
    from materialsScience.solenoid_study_part import SolenoidStudyPart
    from simSpace.sim_space_binding_definition import SimSpaceBindingDefinition
    from polariApiServer.graphDefinition import GraphDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from simulations.multi_scale_simulation_definition import MultiScaleSimulationDefinition
    from simulations.simulation_definition import SimulationDefinition
    return [('SolenoidActuatorSimState', SolenoidActuatorSimState, []),
            ('SolenoidStudyPart', SolenoidStudyPart, []),
            ('SimSpaceBindingDefinition', SimSpaceBindingDefinition, SEED_BINDINGS),
            ('SimulationDefinition', SimulationDefinition, SEED_SIMULATION_DEFINITIONS),
            ('GraphDefinition', GraphDefinition, SEED_GRAPH_DEFINITIONS),
            ('MultiScaleSimulationDefinition', MultiScaleSimulationDefinition, SEED_MULTI_SCALE_SIMS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, [_run_solution(), _design_solution(),
                                                        _solution_for(GEOMETRY_BUNDLE),
                                                        _solution_for(ATTACH_DETAIL)])] + _winding_pairs()


def _winding_pairs():
    """arc swa (2026-12-07): the winding-assembly replay's frame class, simulation, analysis and solution."""
    from materialsScience.solenoid_winding_assembly import seed_pairs
    return seed_pairs()


def _solution_for(analysis_name):
    from simulations.design_space_rows import _solution
    a = next(x for x in SEED_ANALYSES if x['name'] == analysis_name)
    return _solution(analysis_name, json.loads(a['params_json']), a['description'])


def _design_solution():
    """msci-run-solenoid-design: the design run as a no-code solution (same graph shape as _run_solution)."""
    from simulations.design_space_rows import _solution
    a = next(x for x in SEED_ANALYSES if x['name'] == RUN_DESIGN)
    s = _solution(RUN_DESIGN, json.loads(a['params_json']), a['description'])
    return s
