"""
@module mech.mech_assembly_schematic_page

arc msc (msc-1, msc-2): `/display/assembly-schematics` - which parts join to which and how, per composition node, as a
CONFIGURED page (generic tables + the generic SVG panel over CRUDE rows; buttons run seeded solutions; no custom door).

  schematics   one row per AssemblySchematic (click one = scope `schematic`); Rebuild runs
               mech-run-assembly-schematic-build for its node; Build all for every node
  drawing      the structure view of the picked schematic: members, joins (red dashed = a check refuses it), free ports
  checks       every decision the existing engines made about it (joint validity, fit, DOF, retention, step)
  ports        every member feature as a port: joined / fastener / free (searchable)
"""
import json as _json

from polariApiServer.module_pages_seed import _component, _page, _row, _svg_panel, _table

_S = '{scope:schematic}'


def _run(solution, label, inputs):
    return {'label': label, 'method': 'POST', 'path': '/executeSolutionStepped',
            'body_template': {'solutionName': solution, 'inputParams': inputs, 'targetRuntime': 'python_backend'}}


SEED_ASSEMBLY_SCHEMATIC_PAGE_DISPLAYS = [_page(
    'assembly-schematics', 'assembly-schematics',
    'Assembly schematics: which parts join to which and how, the mating features left free for the outside, and every '
    'check the existing engines make - one component per composition node (arc msc).',
    'AssemblySchematic', [
        _row(0, [_component('asm-build-all', 0, 3, 'Build', 'door-form', {
            'fields': [], 'action': _run('mech-run-assembly-schematic-all', 'Build all', {'write': 'yes'}),
            'submit_label': 'Build every assembly schematic', 'success_text': 'Built - the table reloads.'},
            description='Re-reads every composition node and writes its schematic rows.'),
                 _table('asm-schematics', 1, 9, 'Assembly schematics - click one', 'AssemblySchematic',
                        columns='display_name,solve_state,assembly_ref,root_node_ref,summary_json',
                        select_field='name', select_scope='schematic', selected_value=_S,
                        row_action=_run('mech-run-assembly-schematic-build', 'Rebuild', {'node': '{root_node_ref}'}),
                        description='One row = the assembly schematic of one composition node. solve_state: solved '
                                    '(every check passes), unsolved (a check says needed / undetermined), blocked (a '
                                    'check refuses). Rebuild re-reads the composition, joint and feature rows.')]),
        _row(1, [_svg_panel('asm-schematic-svg', 0, 12, 'Structure - members, joins and free ports',
                            '/AssemblySchematicView?pick_key=%s|structure' % _S,
                            description='Boxes = member parts; lines = joins (kind, fasteners); red dashed = a check '
                                        'refuses that join; right = mating features no join uses (free ports). Border '
                                        'colour = solve state.')]),
        _row(2, [_table('asm-checks', 0, 12, 'Checks', 'AssemblySchematicCheck',
                        columns='rule,subject,status,detail,cite', filter_field='schematic_ref', filter_value=_S,
                        empty_text='Pick a schematic above.', searchable=True, max_height=360,
                        description='One row = one decision of an existing engine (joint validity, fit checks, DOF '
                                    'count, retention basis, assembly step) about this schematic.')]),
        _row(3, [_table('asm-ports', 0, 12, 'Ports (member features)', 'AssemblySchematicPort',
                        columns='instance_ref,feature_ref,kind,key,role,state,joined_by', filter_field='schematic_ref',
                        filter_value=_S, empty_text='Pick a schematic above.', searchable=True, max_height=360,
                        description='joined = a joint names it; fastener = it belongs to a fastener a joint lists; '
                                    'free = no joint of this assembly names it (open to a join from outside).')]),
    ], title='Assembly schematics')]

for _display in SEED_ASSEMBLY_SCHEMATIC_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)   # code-owned page: the existing row follows the code on boot
