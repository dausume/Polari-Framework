"""
@module mech_axis_specs.mech_axis_specs_page

`/display/mech-axis-specs` - Mechanical Axis Specs (arc mas-1): what an axis must move (spec ranges), the abstract
concept, each element's derived load envelope, and the open candidates matched against it. Generic tables,
door-forms and seeded solutions only.
"""
import json as _json

from polariApiServer.module_pages_seed import _component, _page, _row, _table


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


def _form(solution, fields, submit, success):
    return {'fields': [{'name': n, 'label': l} for n, l in fields],
            'action': _run(solution, submit, {n: '{%s}' % n for n, _l in fields}),
            'submit_label': submit, 'success_text': success}


_F0 = _form('mas-run-derive', [('concept', 'Concept (e.g. mas-concept-tool-head-x-rail)')], 'Derive the loads',
            'Element envelopes written; see the elements table.')
_F1 = _form('mas-run-match', [('concept', 'Concept (e.g. mas-concept-bin-lift-rods)')], 'Match candidates',
            'Candidate matches written; see the matches table.')
_F3 = _form('mas-run-route-plan', [('spec', 'Spec (e.g. mas-spec-bin-lift-25)'),
                                   ('shaft_power_W', 'Continuous shaft power, W')],
            'Plan lift routes', 'Route fits written and ranked; see the route fits table.')
_F4 = _form('mas-run-limiter-check', [('limiter', 'Limiter (e.g. mas-limiter-bin25-short-6to1)')],
            'Check a speed limiter', 'Limiter checked; see the speed limiters table.')
_F5 = _form('mas-run-transfer-plan', [('spec', 'Horizontal spec (e.g. mas-spec-shelf-unit-roll)'),
                                      ('shaft_power_W', 'Continuous shaft power, W')],
            'Plan sideways transfer', 'Transfer fits written and ranked; see the route fits table.')
_F6 = _form('mas-run-sequence-check', [('sequence', 'Sequence (e.g. mas-seq-shelf300)')],
            'Check a lift-lock-transfer sequence', 'Sequence checked; see the sequences table.')
_F7 = _form('mas-run-drive-size', [('spec', 'Spec (e.g. mas-spec-bin-lift-25)'),
                                   ('route', 'Lift route (e.g. mas-route-belt-counterweight)'),
                                   ('motors', 'Motors, comma list (blank = all with a pull-out curve)'),
                                   ('max_ganged', 'Most motors on one shaft (4)'), ('units', 'Unit counts, e.g. 1,2,4'),
                                   ('top', 'Options to write (10)'),
                                   ('include_models', "Include model motors ('yes'; never better than unknown)")],
            'Size the drive', 'Drive options written and ranked; see the drive options table.')
_F8 = _form('mas-run-scale-study', [('study', 'Study (e.g. mas-study-bin-5-100)')],
            'Run a scale study', 'Study written; see result_json on the scale studies table.')
_F9 = _form('mas-run-member-check', [('spec', 'Spec (e.g. mas-spec-bin-lift-25)'),
                                     ('route', 'Lift route (e.g. mas-route-belt-counterweight)'),
                                     ('units', 'Lift units sharing the load (1)')],
            'Check the belts and ropes', 'Members checked; untested ones have a planned test row.')
_F10 = _form('motors-run-axf-pm-card', [('design', 'Design (e.g. axf-v1909-n50-2ph)'),
                                         ('bus_v', 'Drive bus voltage, V (blank = the design\'s)'),
                                         ('h_w_m2k', 'Cooling coefficient, W/m2K (blank = the design\'s)')],
             'Compute the motor card', 'Model card written; see the model motors table.')
_F11 = _form('mas-run-gantry-frame', [('frame', 'Gantry (e.g. mas-gantry-arm-hung)'), ('sizes', 'Box sizes to try, mm (e.g. 160,200,240)')], 'Check the gantry', 'status and result_json written on the gantry row.')
_F2 = _form('mas-run-lock-check', [('lock', 'Lock (e.g. mas-lock-bin25-steel-pins)')], 'Check the lock',
            'status and result_json written on the lock row.')

SEED_MAS_PAGE_DISPLAYS = [_page(
    'mech-axis-specs', 'mech-axis-specs',
    'Mechanical Axis Specs: say what a linear axis must move as ranges (mass, forces, offsets, speed, '
    'acceleration, duty, life >= 1 week), pick an abstract concept (guide kind and count, belt drive), and derive '
    'the loads on each element through equation rows. Open candidates (belts, pulleys, idlers, rails, bushings) are '
    'then matched: fails / unknown (needs a proof test) / derived-ok (our own math clears the safety factor). No '
    'catalogue values.',
    'MechAxisConcept',
    [_row(0, [_table('mas-specs', 0, 12, 'Motion specs', 'MechMotionSpec',
                     columns='name,display_name,what_moves,mass_kg_json,process_force_N_json,normal_force_N_json,'
                             'guide_friction_json,incline_deg,com_offset_mm_json,travel_mm,speed_max_mm_s,'
                             'accel_max_m_s2,duty_json,life_h',
                     description='What each axis must move, as ranges. Blank friction or offsets are stated gaps.')],
          min_height=220),
     _row(1, [_table('mas-concepts', 0, 12, 'Axis concepts', 'MechAxisConcept',
                     columns='name,display_name,spec_ref,guide_kind,rails,carriages_per_rail,carriage_spacing_mm,'
                             'rail_spacing_mm,drive_kind,belt_layout,pretension_factor,static_safety_factor,status,'
                             'derived_json',
                     description='An abstract axis for a spec; status and derived_json are written by mas-match.')],
          min_height=220),
     _row(2, [_component('mas-form-0', 0, 6, 'Derive the loads', 'door-form', _F0),
              _component('mas-form-1', 1, 6, 'Match candidates', 'door-form', _F1)]),
     _row(3, [_table('mas-elements', 0, 12, 'Element load envelopes', 'MechConceptElement',
                     columns='name,concept_ref,role,envelope_json,basis_json,gaps_json',
                     description='Worst case over every corner of the spec ranges; basis_json names the equation '
                                 'rows.')], min_height=260),
     _row(4, [_table('mas-matches', 0, 12, 'Candidate matches', 'MechCandidateMatch',
                     columns='name,role,candidate_ref,status,geometry_json,capacity_json,gaps_json,proof_test_json,'
                             'proof_ref',
                     description='One open candidate per element. unknown = no open capacity value: the proof test '
                                 'says what would prove it.')], min_height=360),
     _row(5, [_table('mas-lock-kinds', 0, 12, 'Lock kinds', 'MechLockKind',
                     columns='name,display_name,holds_by,fail_safe,checks_json,geometry_keys_json,derivation,'
                             'failure_modes_json',
                     description='What can hold a lifted load so the lift carries nothing (D-mas-9). derivation '
                                 'owed = its strength math is not built yet.')], min_height=220),
     _row(6, [_table('mas-locks', 0, 9, 'Lock designs', 'MechLockDesign',
                     columns='name,display_name,kind_ref,spec_ref,material_ref,seat_material_ref,spring_engaged,'
                             'safety_factor,status,result_json',
                     description='One concrete lock per row; status and result_json are written by mas-lock-check.'),
              _component('mas-form-2', 1, 3, 'Check a lock', 'door-form', _F2)], min_height=300),
     _row(7, [_table('mas-routes', 0, 12, 'Lift routes', 'MechLiftRoute',
                     columns='name,display_name,components_json,suited_json,strengths_json,weaknesses_json,'
                             'wear_items_json,state',
                     description='Each route = lift + hold + normal lowering + passive speed limiter + catch '
                                 '(D-mas-13..16). Pick by scenario with mas-route-plan.')], min_height=260),
     _row(8, [_table('mas-route-fits', 0, 9, 'Route fits per spec', 'MechRouteFit',
                     columns='name,spec_ref,route_ref,shaft_power_W,verdict,rank,numbers_json,reasons_json,'
                             'gaps_json',
                     description='rank 1 = the suited route that needs the least shaft power for the duty.'),
              _component('mas-form-3', 1, 3, 'Plan lift routes', 'door-form', _F3)], min_height=320),
     _row(9, [_table('mas-limiters', 0, 9, 'Passive speed limiters', 'MechSpeedLimiter',
                     columns='name,display_name,kind,spec_ref,route_ref,motor_ref,drive_json,target_speed_mm_s,'
                             'status,result_json',
                     description='Shorted motor windings or an eddy disc: no power needed, they brake harder the '
                                 'faster the load falls (D-mas-14).'),
              _component('mas-form-4', 1, 3, 'Check a speed limiter', 'door-form', _F4)], min_height=300),
     _row(10, [_table('mas-rolling', 0, 6, 'Rolling resistance (open sources only)', 'MechRollingPair',
                      columns='name,wheel,surface,crr_min,crr_max,b_mm,source,licence',
                      description='D-mas-18: -1 = no open value held; the planner says unknown and asks for a pull '
                                  'test.'),
               _table('mas-transfers', 6, 6, 'Sideways transfer routes', 'MechTransferRoute',
                      columns='name,display_name,support,rolling_pair_ref,slide_material,slide_counter,suited_json,'
                              'strengths_json,weaknesses_json')], min_height=260),
     _row(11, [_table('mas-sequences', 0, 9, 'Lift, lock, transfer sequences', 'MechLiftSequence',
                      columns='name,display_name,lift_route_ref,lock_ref,limiter_ref,transfer_route_ref,'
                              'shaft_power_W,status,steps_json,result_json',
                      description='D-mas-17: sideways only with the load on its lock and the lift drive unloaded.'),
               _component('mas-form-5', 1, 3, 'Plan sideways transfer', 'door-form', _F5),
               _component('mas-form-6', 2, 3, 'Check a sequence', 'door-form', _F6)], min_height=340),
     _row(16, [_table('mas-gantry-frames', 0, 9, 'Gantries an arm rides on', 'MechGantryFrame', columns='name,display_name,layout,column_json,beam_json,geometry_json,give_mm,status,result_json',
                      description='Judged locked, with the arm working: gantry and arm never move at the same time. Written by mas-gantry-frame.'),
              _component('mas-form-11', 1, 3, 'Check a gantry', 'door-form', _F11)], min_height=260),
     _row(12, [_table('mas-drive-options', 0, 9, 'Drive options (motors x ganged x units x ratio)', 'MechDriveOption',
                      columns='name,route_ref,motor_ref,motors_ganged,units,gear_ratio,speed_mm_s,stroke_s,'
                              'meets_duty,rank,numbers_json',
                      description='D-mas-19: several light motors ganged, or several lift units in parallel; rank 1 '
                                  '= fewest motors meeting the duty.'),
               _component('mas-form-7', 1, 3, 'Size the drive', 'door-form', _F7)], min_height=340),
     _row(13, [_table('mas-scale-studies', 0, 9, 'Scale studies', 'MechScaleStudy',
                      columns='name,display_name,base_spec_ref,masses_kg_json,max_ganged,units_json,status,'
                              'result_json',
                      description='One scenario swept over several masses: per mass and route the fewest-motor, '
                                  'smallest-motor and fastest drive.'),
               _component('mas-form-8', 1, 3, 'Run a scale study', 'door-form', _F8)], min_height=300),
     _row(14, [_table('mas-tension-tests', 0, 9, 'Belt, rope and cord tests (planned and measured)',
                      'MechTensionTest',
                      columns='name,member_kind,member_ref,target_break_N,target_creep_N,uses_json,samples_json,'
                              'creep_load_N,creep_hours,creep_passed,status',
                      description='D-mas-20: no open data gives a belt\'s cords or a rope\'s strength, so capacity '
                                  'comes only from these tests. Allowable = min(lowest of 3 breaks / 5, a creep load '
                                  'held 168 h). Enter measured samples here and set status to measured.'),
               _component('mas-form-9', 1, 3, 'Check the belts and ropes', 'door-form', _F9)], min_height=300),
     _row(15, [_table('mas-model-motors', 0, 9, 'Model motors (axial flux, not measured)', 'MotorModelEntry',
                      columns='name,design_ref,status,phases,step_angle_deg,holding_torque_nm,rated_current_a,'
                              'phase_resistance_ohm,phase_inductance_mh,torque_constant_nm_a,mass_kg,'
                              'rated_voltage_v,torque_speed_json,checks_json,gaps_json',
                      description='Arc axf (D-axf-2 / D-axf-6): Open Source Ecology style coreless axial-flux motors '
                                  'computed from first principles. Size a drive with them by naming them in the '
                                  'drive form or answering yes to include model motors; their options stay '
                                  'unknown until a dyno test exists.'),
               _component('mas-form-10', 1, 3, 'Compute an axial-flux motor card', 'door-form', _F10)],
          min_height=300)],
    title='Mechanical Axis Specs')]

for _display in SEED_MAS_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)
