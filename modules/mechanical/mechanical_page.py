"""
@module mechanical.mechanical_page

`/display/mechanical` - the Mechanical assembly app's front page: its pieces, then one saved Bench design at a time
through every assembly engine mech already has. Pure page data from the generic kinds (configured tables, tabs, row
actions through /executeSolutionStepped), like board's workbench page and mech's rendering page.

  top        the app's pieces (parts, generators, Bench, checks, motion, rendering, and pot-flow as a consumer), each
             opening where it lives (`view:{route}`)
  checks     saved designs (click one = scope `design`; `open` opens it on the Bench) -> its checks, its planned join
             sequence and its per-occurrence freedoms, each row naming the engine that answered
  fixtures   the seeded reference assemblies (mfx-1..3) with mech's full fit check (`mech-run-assembly-check`)
  motion     motion cases with `Run` (`mech-run-motion-run`) and the runs they landed
  engines    this app's requires.engines, resolved on this instance

Nothing on this page writes a design. Designs are made and saved on the Bench; this page reads them back.
"""
from polariApiServer.module_pages_seed import _page, _row, _table, _tab

_D = '{scope:design}'
_REV = 'rev=r{scope:rev}'
_DESIGN_Q = 'design=%s&%s' % (_D, _REV)
_PICK = 'Pick a design in the table above.'


def _run(solution, label, params):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'))


def _checks_tab():
    return _tab('checks', 'Designs and checks', [
        _row(0, [_table('mech-designs', 0, 12, 'Saved Bench designs - click one to check it', '',
                        columns='name,revision,occurrences,joins,ground,ground_basis,planned_steps,mobility,dof_status,open',
                        column_formats='open:view:/assembly-bench?design={id}',
                        data_path='/api/mechanical/designs?' + _REV, select_field='id', select_scope='design',
                        selected_value=_D, empty_text='No saved designs yet. Make one on the Assembly Bench.',
                        description='One row per design saved on the Bench (any app may save one). Mobility is the '
                                    'nominal count of free joint coordinates; open = edit it on the Bench.')], min_height=220),
        _row(1, [_table('mech-design-checks', 0, 12, 'Checks', '', columns='check,result,detail,engine',
                        data_path='/api/mechanical/design-checks?' + _DESIGN_Q, empty_text=_PICK,
                        description='Every row names the engine that answered it. Planned and counted, never measured.')]),
        _row(2, [_table('mech-design-steps', 0, 6, 'Planned join sequence', '',
                        columns='sequence,operation,method,summary,requires,status',
                        data_path='/api/mechanical/design-steps?' + _DESIGN_Q, empty_text=_PICK,
                        description='The Bench joins in order, replayed through the process planner. A gate without '
                                    'evidence refuses instead of passing.'),
                 _table('mech-design-dof', 1, 6, 'Freedom per occurrence', '',
                        columns='occurrence,part,ground,group,free,free_count,unintended',
                        data_path='/api/mechanical/design-dof?' + _DESIGN_Q, empty_text=_PICK,
                        description='Bodies fixed to each other share a rigid group. free = axes left relative to the ground.')],
             css_class='side-by-side'),
    ], description='Make or edit a design on the Assembly Bench; check it here.')


def _fixtures_tab():
    return _tab('fixtures', 'Reference assemblies', [
        _row(0, [_table('mech-fixtures', 0, 12, 'Seeded reference assemblies', 'MechAssembly',
                        columns='name,display_name,kind,ground_instance,notes',
                        row_action=_run('mech-run-assembly-check', 'Run fit checks', dict(assembly='{name}')),
                        description='mfx-1 (beam, brackets, T-nuts), mfx-2 (bins on a baseplate), mfx-3 (drawer). Fit '
                                    'checks: thread engagement, ISO 273 clearance, slot pairing, grid occupancy, slide rating.')]),
        _row(1, [_table('mech-conflicts', 0, 12, 'Conflicts found', 'MechConflict',
                        columns='name,assembly_ref,kind,severity,detail_json,notes')]),
    ], description='Hand-checked fixtures the mech selftests pin; the same engines as the design checks, plus fit.')


def _motion_tab():
    return _tab('motion', 'Motion', [
        _row(0, [_table('mech-motion-cases', 0, 12, 'Motion cases', 'MechMotionCase',
                        columns='name,assembly_ref,joint_ref,drive,formula,force_n,duration_s,running_gear',
                        row_action=_run('mech-run-motion-run', 'Run', dict(motion_case='{name}', load_case='', fem_model='')),
                        description='One-degree-of-freedom cases (linear or rotary) with stick/slip friction, hard '
                                    'stops and detents. Run lands a MechMotionRun with every check and its number.')]),
        _row(1, [_table('mech-motion-runs', 0, 12, 'Runs', 'MechMotionRun',
                        columns='name,motion_case_ref,load_case_ref,engine,ok,started,inputs_sha256',
                        column_formats='inputs_sha256:sha',
                        description='Runs are made by the engine, never seeded. Friction, ratings and detents are '
                                    'knobs with their basis until a measured run lands.')]),
    ], description='Motion runs on the Polari 1-DOF engine.')


def _engines_tab():
    return _tab('engines', 'Engines', [
        _row(0, [_table('mech-engines', 0, 12, 'Engines this app uses', '', columns='engine,kind,where,state,used_for',
                        data_path='/api/mechanical/engines?' + _REV,
                        description='A worker runs on the isle and binds through EngineProviderBinding when deployed; '
                                    'a system engine is a binary probed on this host.')])])


SEED_MECHANICAL_PAGE_DISPLAYS = [_page(
    'mechanical', 'mechanical',
    'Mechanical assembly: pick parts, put them together on the Bench, then check each saved design through the DOF '
    'count and the join sequence, run motion cases, and prepare displays. Everything here is nominal until measured.',
    'MechAssembly',
    [_row(0, [_table('mech-pieces', 0, 12, 'The pieces of this app', '', columns='piece,what,count,counts,open',
                     column_formats='open:view:{route}', data_path='/api/mechanical/pieces?' + _REV,
                     description='Open a piece where it lives. Counts are live on this instance.')], min_height=200)],
    title='Mechanical assembly',
    tabs=[_checks_tab(), _fixtures_tab(), _motion_tab(), _engines_tab()],
    scope_query=['design'])]
