"""
@module mech_gearbox.mech_gearbox_page

`/display/mech-gears` - Gear generator and gearboxes (arc mdg): what a CAD gear generator gives, on generic parts only.

  generate     three door-forms: one gear or a pair, a planetary stage from tooth counts, a stage of a gearbox row
  drawing      the picked MechanicalGearDrawing through the generic api-svg-panel reading the CRUDE door
  drawings     one row per generated drawing (click one = scope `drawing`), with its dimension table;
               /display/mech-gears?drawing=<name> opens one directly
  gearboxes    the gearbox rows, a check at a load, the sizing search and the candidates they write

Every table reads a row class through the generic CRUDE door; every button runs a seeded solution. No custom door.
"""
import json as _json

from polariApiServer.module_pages_seed import _component, _page, _row, _svg_panel, _table


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


def _form(solution, fields, submit, success):
    return {'fields': [{'name': n, 'label': l} for n, l in fields],
            'action': _run(solution, submit, {n: '{%s}' % n for n, _l in fields}),
            'submit_label': submit, 'success_text': success}


_SAVE = ('save_as', 'Name to save the drawing under (e.g. mgd-my-gear)')
_TG = ('tooth_generator', 'Tooth generator row (blank = mgt-involute-clear; mgt-involute-rack-cut draws undercut)')
_G = _form('mech-gear-run-generate',
           [('teeth', 'Teeth'), ('module_mm', 'Module, mm'), ('pressure_angle_deg', 'Pressure angle, deg (20)'),
            ('profile_shift', 'Profile shift, + = thicker tooth (0)'), ('internal', "Internal gear? ('yes')"),
            ('face_width_mm', 'Face width, mm'), ('bore_mm', 'Bore diameter, mm'),
            ('fit_clearance_mm', 'Step every flank back by, mm (0 = zero backlash)'),
            ('mate_teeth', 'Mate teeth (blank = one gear)'), ('mate_profile_shift', 'Mate profile shift (0)'),
            ('mate_internal', "Mate is a ring? ('yes')"), _TG, _SAVE],
           'Generate the gear', 'Drawing written; pick it in the drawings table.')
_P = _form('mech-gear-run-planetary',
           [('sun_teeth', 'Sun teeth'), ('ring_teeth', 'Ring teeth'), ('planets', 'Planets (3)'),
            ('module_mm', 'Module, mm'), ('face_width_mm', 'Face width, mm'),
            ('sun_shift', 'Sun shift (blank = what the tooth generator uses)'), _TG, _SAVE],
           'Generate the planetary stage', 'Drawing written; pick it in the drawings table.')
_B = _form('mech-gear-run-planetary',
           [('gearbox', 'Gearbox or candidate row (e.g. gbx-yh-jm1)'), ('stage', 'Stage number (1)'), _TG, _SAVE],
           'Draw a gearbox stage', 'Drawing written; pick it in the drawings table.')
_C = _form('mech-gearbox-run-check',
           [('gearbox', 'Gearbox (e.g. gbx-yh-jm1)'), ('torque_nm', 'Torque in, N m'),
            ('speed_rad_s', 'Speed in, rad/s'), ('min_bending_margin', 'Tooth margin wanted'),
            ('save_as', 'Name to save the answer under (e.g. mgc-jm1-rated)')],
           'Check the gearbox', 'Answer written; see the candidates table.')
_S = _form('mech-gearbox-run-size',
           [('ratio', 'Reduction wanted'), ('torque_nm', 'Torque in, N m'), ('speed_rad_s', 'Speed in, rad/s'),
            ('ratio_tol', 'Ratio tolerance, fraction (0.02)'), ('outer_d_mm', 'Largest ring outside diameter, mm'),
            ('length_mm', 'Largest length, mm'), ('min_bending_margin', 'Tooth margin wanted (1)'),
            _TG, ('save', 'Which listed candidate to save (0 = the smallest)'),
            ('save_as', 'Name to save it under (e.g. mgc-ratio8)')],
           'Size a gearbox', 'Best candidate written; see the candidates table.')

_D = '{scope:drawing}'

SEED_MECH_GEARBOX_PAGE_DISPLAYS = [_page(
    'mech-gears', 'mech-gears',
    'Gear generator and gearboxes: type in teeth, module, pressure angle and profile shift and get the involute gear '
    'drawn with its pitch and base circles, a dimension table (diameters, pitches, tooth thickness, span measurement, '
    'centre distance, contact ratio) and the outline as DXF; draw a pair or a whole planetary stage in mesh; check a '
    'gearbox at a load and list every gearbox that makes a ratio. Models, not measurements.',
    'MechanicalGearDrawing',
    [_row(0, [_component('mech-gear-form-gear', 0, 4, 'Generate a gear or a pair', 'door-form', _G,
                         description='One involute gear, or two in mesh when mate teeth are given. The default '
                                     'tooth generator refuses a gear that would be undercut and names the shift that '
                                     'fixes it; mgt-involute-rack-cut draws it as a rack cuts it and says what the '
                                     'undercut cost.'),
              _component('mech-gear-form-planetary', 1, 4, 'Generate a planetary stage', 'door-form', _P,
                         description='Planet teeth = (ring - sun) / 2. The planet takes the opposite shift and the '
                                     'ring follows the planet, so both centre distances stay standard; a ring whose '
                                     'tips would reach the planet root is shortened.'),
              _component('mech-gear-form-stage', 2, 4, 'Draw a stage of a gearbox row', 'door-form', _B,
                         description='Redraws a stage from its counts, module and shifts. A published gearbox cut to '
                                     'another rule is refused, saying why; one cut with undercut (gbx-yh-jm2) needs '
                                     'mgt-involute-rack-cut.')]),
     _row(1, [_svg_panel('mech-gear-svg', 0, 12, 'Drawing - the picked gear, pair or stage, 1 unit = 1 mm',
                         '/MechanicalGearDrawing?name=%s' % _D,
                         description='Pick a drawing in the table below. Dash-dot red = pitch circle, dotted green = '
                                     'base circle.')], min_height=680),
     _row(2, [_table('mech-gear-drawings', 0, 12, 'Drawings (click one)', 'MechanicalGearDrawing',
                     columns='name,kind,label,status,dimensions_json,params_json,gaps_json',
                     select_field='name', select_scope='drawing', selected_value=_D,
                     description='One row per generated gear, pair or stage. dimensions_json is the dimension table. '
                                 'Each row also holds dxf_text (the outline as DXF polylines, 1 unit = 1 mm) and '
                                 'shape_rows_json (the same gears as math-shape parameter sets): read them from '
                                 '/MechanicalGearDrawing?name=<name>.')], min_height=320),
     _row(3, [_table('mech-gearboxes', 0, 8, 'Gearboxes', 'MechanicalGearboxDefinition',
                     columns='name,display_name,stages_json,source_json',
                     description='One row per gearbox: its stages in order from the input. Reference rows are read '
                                 'from open hardware sources.'),
              _component('mech-gearbox-form-check', 1, 4, 'Check a gearbox at a load', 'door-form', _C)],
          min_height=300),
     _row(4, [_table('mech-gearbox-candidates', 0, 8, 'Gearbox answers (checked or sized)',
                     'MechanicalGearboxCandidate',
                     columns='name,gearbox_ref,space_ref,status,ratio,stages_json,check_json,dims_json,masses_json,'
                             'inertia_at_input_kg_m2,gaps_json',
                     description='One gearbox as it answers a load: tooth margins, efficiency (an upper bound), '
                                 'estimated size and mass, and what is left out. Draw one by giving its name to the '
                                 'stage form above.'),
              _component('mech-gearbox-form-size', 1, 4, 'Size a gearbox for a ratio and a load', 'door-form', _S)],
          min_height=340),
     _row(5, [_table('mech-gear-tooth-generators', 0, 12, 'Tooth generators', 'MechanicalGearToothGenerator',
                     columns='name,label,tooth_kind,status,is_default,applies_to_json,parameters_json,refuses,source,'
                             'gaps_json',
                     description='The ways a tooth can be generated. Every form above takes one of these names; a '
                                 'row marked not-built is a way nobody has written yet.')], min_height=220),
     _row(6, [_table('mech-gearbox-spaces', 0, 12, 'Where the sizing search looks', 'MechanicalGearboxSpace',
                     columns='name,display_name,ranges_json,rules_json,basis_json',
                     description='Tooth-count, module and planet ranges and the body rules behind the size estimates; '
                                 'basis_json says where each comes from (KNOB = nobody published it).')],
          min_height=220)],
    title='Gear generator', scope_query=['drawing'])]

for _display in SEED_MECH_GEARBOX_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)
