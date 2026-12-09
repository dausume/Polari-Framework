"""Timing-belt analysis and solution tree-object seeds; generic Polari execution only."""
import json
from mech.mech_analysis_seed import _solution

PARAMS = {
    'driver': 'Driver MechPartVariant name (GT2 pulley)',
    'driven': 'Driven MechPartVariant name (GT2 pulley)',
    'belt': 'GT2 belt MechPartVariant name; profile reference, not an endless-belt assertion',
    'center_distance_m': 'Positive shaft center distance in metres',
    'input_speed_rad_s': 'Optional signed input angular speed in rad/s',
    'input_torque_nm': 'Optional nonnegative input driving torque magnitude in N.m',
    'efficiency': 'Optional explicit forward efficiency, 0 < value <= 1; absent means unknown',
    'output_backlash_rad': 'Optional stated output-shaft angular backlash in radians; absent means unknown',
    'measurement_radius_m': 'Optional positive radius in metres for equivalent arc travel',
}
DESCRIPTION = ('Screen an open two-pulley GT2 stage using catalogue parts. SI results with mm, N.mm and mrad '
               'display values. No assumed efficiency, backlash or load capacity; no assembly proof.')
SEED_BELT_ANALYSES = [dict(name='mech-timing-belt', domain='mech',
    callable_ref='mech.custom.belt_drive:timing_belt', description=DESCRIPTION,
    params_json=json.dumps(PARAMS), enabled=True, is_prior=False, provenance_id='belt-1', notes='')]
SEED_BELT_SOLUTIONS = [_solution('mech-timing-belt', PARAMS, DESCRIPTION)]

ENDLESS_PARAMS = {
    'driver': PARAMS['driver'], 'driven': PARAMS['driven'],
    'belt': 'Explicit endless GT2 variant with integer teeth, source_ref and provenance_id',
    'center_min_m': 'Minimum center distance over the adjustment travel, metres',
    'center_max_m': 'Maximum center distance over the adjustment travel, metres',
    'installation_relief_m': 'Required inward installation travel, metres; explicit caller policy',
    'driver_shaft_diameter_m': 'Nominal input shaft diameter, metres',
    'driven_shaft_diameter_m': 'Nominal output shaft diameter, metres',
}
for name, function, params, description in (
    ('mech-endless-belt', 'endless_belt', ENDLESS_PARAMS,
     'Solve integer-tooth endless belt centers within adjustment bounds; provisional geometry only.'),
    ('mech-belt-definition-geometry', 'belt_definition_geometry',
     {'definition': 'Saved MechBeltDriveDefinition name'},
     'Evaluate the geometry of a saved belt drive definition; no physical qualification.'),
):
    SEED_BELT_ANALYSES.append(dict(name=name, domain='mech',
        callable_ref='mech.custom.belt_drive:' + function, description=description,
        params_json=json.dumps(params), enabled=True, is_prior=False, provenance_id='belt-2', notes=''))
    SEED_BELT_SOLUTIONS.append(_solution(name, params, description))


def belt_seed_pairs():
    from polariNoCode.analysis_calls import AnalysisDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from mech.mech_belt_basis import MechBeltDriveDefinition, MechBeltSearchSpec, MechBeltSearchRun
    return [('AnalysisDefinition', AnalysisDefinition, SEED_BELT_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_BELT_SOLUTIONS),
            ('MechBeltDriveDefinition', MechBeltDriveDefinition, []),
            ('MechBeltSearchSpec', MechBeltSearchSpec, []),
            ('MechBeltSearchRun', MechBeltSearchRun, [])]


for name, function, params, description in (
    ('mech-belt-search-policy', 'belt_search_policy',
     {'specification': 'Saved MechBeltSearchSpec name'},
     'Validate a flat fixed-bound engineering score policy; no candidate qualification.'),
    ('mech-prepare-belt-search', 'prepare_belt_search',
     {'specification': 'Saved MechBeltSearchSpec name', 'run': 'New run name; existing content cannot be replaced'},
     'Save revision-frozen geometry search inputs through the ordinary tree; no search execution.'),
):
    SEED_BELT_ANALYSES.append(dict(name=name, domain='mech',
        callable_ref='mech.custom.belt_search:' + function, description=description,
        params_json=json.dumps(params), enabled=True, is_prior=False, provenance_id='belt-3', notes=''))
    SEED_BELT_SOLUTIONS.append(_solution(name, params, description))

_EXECUTE_PARAMS = {'run': 'Prepared MechBeltSearchRun name',
                   'batch_size': 'Number of additional candidates, 1..1000, within frozen total budget'}
SEED_BELT_ANALYSES.append(dict(name='mech-execute-belt-search', domain='mech',
    callable_ref='mech.custom.belt_search:execute_belt_search',
    description='Resume bounded part enumeration and fixed scoring with optional exact finite motor duty; no physical qualification.',
    params_json=json.dumps(_EXECUTE_PARAMS), enabled=True, is_prior=False, provenance_id='belt-4', notes=''))
SEED_BELT_SOLUTIONS.append(_solution('mech-execute-belt-search', _EXECUTE_PARAMS,
    'Resume bounded part enumeration and fixed scoring with optional exact finite motor duty; no physical qualification.'))

_COUPLED_PARAMS = {'definition':'Saved MechBeltDriveDefinition referencing motor and reduced rotary load',
    'coupling_model':'Must explicitly be ideal-rigid-lossless',
    'events_json':'Timestamped STEP/DIR/ENABLE levels', 'duration_s':'Simulation duration, seconds',
    'dt_s':'Maximum integration step, seconds', 'initial_state_json':'Explicit motor currents, angle and speed',
    'output_load_torque_nm':'Explicit signed opposing torque at output shaft, N.m',
    'run':'Optional new MechMotionRun name; keeps provisional report and immutable-by-contract input snapshot'}
SEED_BELT_ANALYSES.append(dict(name='mech-belt-motor-simulation',domain='mech',
    callable_ref='mech.custom.belt_motor:belt_motor_simulation',
    description='Ideal rigid belt coupled to signal-driven PM motor; provisional limiting case.',
    params_json=json.dumps(_COUPLED_PARAMS),enabled=True,is_prior=False,provenance_id='belt-motor-v1',notes=''))
SEED_BELT_SOLUTIONS.append(_solution('mech-belt-motor-simulation',_COUPLED_PARAMS,
    'Ideal rigid belt coupled to signal-driven PM motor; provisional limiting case.'))
