"""
@module mech.mech_network_page

`/display/mech-networks` - mechanical networks (arc mns): the circuit-diagram equivalent for mechanical systems.

  drawing      every MechSchematicView (one per network x reference level), each a level SEEN FROM ABOVE with
               z-angles labelled, through the generic api-svg-panel reading the CRUDE door /MechSchematicView
  networks     one row per network (click one = scope `network`), its state-space summary; Build all regenerates
               every network from the drivetrains (mech-run-network-all)
  levels / nodes / elements   of the selected network
  drivetrains  the MechAxisDriveTrain rows the networks are generated from, with the force / speed check

Every table reads a row class through the generic CRUDE door; every button runs a seeded solution. No custom door.
"""
import json as _json

from polariApiServer.module_pages_seed import _page, _row, _svg_panel, _table

_N = '{scope:network}'
_V = '{scope:view}'


def _focus_panel():
    """the drawing: the CRUDE door /MechSchematicView narrowed to the picked network and view (an unpicked scope is
    an empty filter value); `focus` carries the picked part kind or group into the drawing's own dimming CSS."""
    item = _svg_panel('mech-network-svg', 0, 12, 'Schematic - the picked network and view, one drawing per level '
                      '(each seen from above)', '/MechSchematicView?pick_key=%s|%s' % (_N, _V),
                      description='Pick a network below and a view above (and optionally a part filter). Dashed = out '
                                  'of the plane, drawn shortened, labelled with its z-angle and true length; dot in '
                                  'circle = points up at you, cross in circle = away; a pentagon continues on another '
                                  'level. Each drawing lists its symbols underneath.')
    item['componentProps']['inputs']['focus'] = '{scope:part}'
    return item


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


SEED_MECH_NETWORK_PAGE_DISPLAYS = [_page(
    'mech-networks', 'mech-networks',
    'Mechanical networks: each motor-to-axis drivetrain as a mechanical circuit (bond-graph typed: inertias, '
    'compliances, frictions, sources, transformers for reducers / belts / screws / the CoreXY coupler, the motor as '
    'a gyrator), its state-space model, and its schematic drawn level by level, each level seen from above with the '
    'z-angle of anything that leaves the plane.',
    'MechNetwork',
    [_row(0, [_table('mech-network-view-kinds', 0, 4, 'View - what behaviour to show (click one)',
                     'MechSchematicViewKind', columns='display_name,description', select_field='name',
                     select_scope='view', selected_value=_V, max_height=330,
                     description='Each view draws the same network focusing on one behaviour: structure, motion '
                                 '(speed ratios), force flow, inertia, stiffness and modes, losses and loads, value '
                                 'basis.'),
              _table('mech-network-part-groups', 1, 4, 'Parts - filter to a kind of part (click one)',
                     'MechNetworkPartGroup', columns='display_name,description', select_field='name',
                     select_scope='part', selected_value='{scope:part}', max_height=330,
                     description='Everything else in the drawing is dimmed. Everything = no filter.'),
              _table('mech-network-part-kinds', 2, 4, 'Or one element kind (click one)', 'MechNetworkElementKind',
                     columns='display_name,bond_role', select_field='name', select_scope='part',
                     selected_value='{scope:part}', max_height=330,
                     description='Dims everything that is not this element kind. The last part pick (group or kind) is the filter.')],
          css_class='side-by-side', min_height=340),
     _row(1, [_focus_panel()], min_height=680),
     _row(2, [_svg_panel('mech-network-sim-svg', 0, 12, 'Simulation - moves of the picked network in time',
                         '/MechNetworkSimRun?network_ref=%s' % _N,
                         description='Each run: the commanded move against the load, the motor\'s following error in '
                                     'full steps (past 2 the torque reverses: lost synchronism) and its torque against '
                                     'what the pull-out curve allows; the joules per move in the header.')],
          min_height=740),
     _row(3, [_table('mech-network-sim-runs', 0, 12, 'Simulation runs', 'MechNetworkSimRun',
                     columns='label,verdict,move_json,summary_json,gaps_json', filter_field='network_ref',
                     filter_value=_N, row_action=_run('mech-run-network-simulate-all', 'Simulate all', {}),
                     empty_text='Pick a network; Simulate all runs the default move on every network.',
                     description='One row = one simulated move. summary_json: following error (full steps), lost '
                                 'sync, final error, settle time, ringing, joules per move.')]),
     _row(4, [_table('mech-networks', 0, 12, 'Networks - click one', 'MechNetwork',
                     columns='name,display_name,source_ref,mech_layout_ref,summary_json,gaps_json',
                     select_field='name', select_scope='network', selected_value=_N,
                     row_action=_run('mech-run-network-from-drivetrain', 'Rebuild', dict(drivetrain='{source_ref}')),
                     row_actions=[_run('mech-run-schematic-components', 'Components', dict(network='{name}'))],
                     empty_text='No networks yet: press Build all on the drivetrains table below.',
                     description='One row = one mechanical network, generated from the drivetrain in source_ref. '
                                 'summary_json carries the state-space result (degrees of freedom, natural '
                                 'frequencies, rigid-body modes); gaps_json what has no value yet.')], min_height=220),
     _row(5, [_table('mech-network-levels', 0, 4, 'Reference levels of the selected network', 'MechNetworkLevel',
                     columns='label,z_min_mm,z_max_mm', filter_field='network_ref', filter_value=_N,
                     empty_text='Pick a network above.'),
              _table('mech-network-nodes', 1, 8, 'Nodes (one velocity each): position and axis in the 3-D layout',
                     'MechNetworkNode', columns='label,domain,position_json,axis_json', filter_field='network_ref',
                     filter_value=_N, empty_text='Pick a network above.')], css_class='side-by-side'),
     _row(6, [_table('mech-network-elements', 0, 12, 'Elements: kind (bond-graph role), between which nodes, value and '
                     'where it came from', 'MechNetworkElement',
                     columns='label,kind_ref,node_a,node_b,params_json,basis_json', filter_field='network_ref',
                     filter_value=_N, empty_text='Pick a network above.')]),
     _row(7, [_table('mech-network-drivetrains', 0, 12, 'Drivetrains (motor -> reducers -> axis) the networks come from',
                     'MechAxisDriveTrain',
                     columns='name,display_name,gantry_ref,axis,motor_ref,mech_stages_json,moving_mass_kg,vertical,'
                             'target_accel_m_s2',
                     row_action=_run('mech-run-network-all', 'Build all', {}),
                     description='Build all regenerates every network, its state space and its drawings.')]),
     # arc msc (msc-5): the network cut into components - each a segment with ports (shaft torque / speed, carriage
     # force / velocity, frame), parts by role and checks; Components on a network row (re)builds them
     _row(9, [_table('mech-schematic-components', 0, 12, 'Components of the selected network (motor / reducer / linear '
                     'drive / carriage)', 'MechSchematicComponent',
                     columns='display_name,kind,solve_state,checks_summary_json', filter_field='network_ref',
                     filter_value=_N, empty_text='Pick a network above and press its Components button.',
                     description='One row = one segment of the mechanical schematic, combined with the next through '
                                 'its ports. solve_state: solved (every check ok), unsolved (a value is undetermined or '
                                 'no move simulated yet), blocked (the simulated move loses steps).')]),
     _row(10, [_table('mech-schematic-ports', 0, 6, 'Ports (effort / flow pairs)', 'MechSchematicPort',
                      columns='component_ref,kind,effort,flow,connects_to', filter_field='network_ref', filter_value=_N,
                      empty_text='Pick a network above.'),
               _table('mech-schematic-parts', 1, 6, 'Parts by role', 'MechSchematicComponentPart',
                      columns='component_ref,element_ref,bond_role,role', filter_field='network_ref', filter_value=_N,
                      empty_text='Pick a network above.')], css_class='side-by-side'),
     _row(11, [_table('mech-schematic-checks', 0, 12, 'Component checks', 'MechSchematicCheck',
                      columns='component_ref,rule,subject,status,detail,cite', filter_field='network_ref',
                      filter_value=_N, searchable=True, empty_text='Pick a network above.')]),
     _row(8, [_table('mech-network-kinds', 0, 12, 'Element kinds: bond-graph role and symbol', 'MechNetworkElementKind',
                     columns='name,display_name,bond_role,symbol_key,domain,mech_drive_ref')])],
    title='Mechanical networks',
    scope_query=['network', 'view', 'part'])]

for _display in SEED_MECH_NETWORK_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    # the page is code-owned: the existing row follows the code on boot (arc msc added the component tables)
    _display['_converge'] = ('definition',)
