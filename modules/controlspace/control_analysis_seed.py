"""
@module controlspace.control_analysis_seed

cs-4a: the control space's doors as AnalysisDefinition rows, each with a one-call SolutionDefinition (the way to
ask over the API: the generic solution door). No control-plant and no run is seeded.
"""
import json

PROV = 'cs-4a'
_A = (
    ('controlspace-validate', 'validate', {'design_name': 'a ControlDesign name'},
     'Is this control diagram a runnable loop: its evaluation order, inputs, outputs and period, or why not.'),
    ('controlspace-layers', 'layers', {'design_name': 'a ControlDesign name'},
     'The layers of a control design: the designs it is built from (components inside components), how each is wired '
     'in, and the single flat diagram they become, every node named by its path. Those names are what a trial can probe.'),
    ('controlspace-step-response', 'step_response',
     {'design_name': 'a ControlDesign name', 'control_plant': 'a ControlPlant name', 'setpoint': 'the step, in the setpoint\'s unit',
      't_end': 'how long to run, s',
      'limits': 'optional JSON object: overshoot_max, settling_s_max, rise_s_max, steady_state_error_max',
      'measurements': 'optional: for a design with several measurements, {measurement node: control-plant output}',
      'probes': 'optional: node names anywhere in the stack whose signal is recorded'},
     'Try a control design against a control-plant: rise time, overshoot, settling time and steady-state error; the margin to '
     'each limit stated (a limit not stated is not judged); and, when the design states its fraction bits, how far the '
     'firmware\'s fixed point is from the float reference, in counts. Nothing is kept.'),
    ('controlspace-step-response-record', 'step_response_record',
     {'design_name': 'a ControlDesign name', 'control_plant': 'a ControlPlant name', 'setpoint': 'the step', 't_end': 'duration, s',
      'limits': 'optional JSON object of limits', 'notes': 'optional', 'measurements': 'optional: {measurement node: control-plant output}',
      'probes': 'optional: node names to record'},
     'The same trial, kept as a ControlRun row whether it meets its limits or misses them.'),
    ('controlspace-lqr', 'lqr',
     {'control_plant': 'a ControlPlant name', 'period_s': 'the loop\'s period, s', 'q': 'the cost on each state: n numbers (a diagonal) or an n x n matrix',
      'r': 'the cost on the drive (above 0)', 'setpoint': 'optional: a step to simulate on the model', 't_end': 'optional: for how long, s'},
     'LQR: the state-feedback gain that minimises the stated cost on the control-plant\'s linear model, with every state '
     'measured. Gives the gain row, the gain on the setpoint, the closed-loop poles and the solution\'s own residual; '
     'with a setpoint and a duration, the step response of the model under that law. Nothing is kept.'),
    ('controlspace-lqg', 'lqg',
     {'control_plant': 'a ControlPlant name', 'period_s': 'the loop\'s period, s', 'q': 'the cost on each state', 'r': 'the cost on the drive',
      'w': 'how much each state is disturbed a period (variances: n numbers or a matrix)', 'v': 'the measurement\'s variance',
      'noise_source': 'where w and v came from', 'integral': 'true or false: integral action on the error',
      'qi': 'optional: with integral, the cost on the summed error'},
     'LQG: LQR on the states a steady-state Kalman filter estimates from the one measurement. Gives the controller as '
     'one state-space block (inputs setpoint and measurement, output the drive), the estimator gain, and the '
     'controller\'s and estimator\'s poles. Nothing is kept.'),
    ('controlspace-lqg-design', 'lqg_design',
     {'design_name': 'the new ControlDesign name', 'control_plant': 'a ControlPlant name', 'period_s': 'the loop\'s period, s',
      'q': 'the cost on each state', 'r': 'the cost on the drive', 'w': 'state disturbance variances', 'v': 'measurement variance',
      'noise_source': 'where w and v came from', 'integral': 'true or false', 'qi': 'optional: cost on the summed error',
      'actuator': 'what the output drives', 'setpoint_lo': 'optional', 'setpoint_hi': 'optional', 'out_min': 'optional',
      'out_max': 'optional', 'frac_bits': 'optional: for firmware', 'report_every': 'optional: for firmware'},
     'The LQG controller kept as a design (a ControlDesign and its nodes), ready for the same validate, step-response, '
     'compile and board binding as any other design. An existing design is never overwritten.'),
    ('controlspace-drive-control-plant', 'drive_plant',
     {'control_plant_name': 'the new ControlPlant name', 'source': 'where the numbers came from',
      'phase_resistance_ohm': 'phase resistance, ohm', 'phase_inductance_h': 'phase (q-axis) inductance, H',
      'torque_constant_nm_per_a': 'torque constant, N m per A of peak q-axis current', 'gear_ratio': 'motor turns per output turn',
      'inertia_kg_m2': 'inertia, kg m2', 'inertia_side': "'motor' or 'output': the shaft the inertia is stated at",
      'friction': "viscous friction at the output, N m s/rad, or 'not modelled'", 'notes': 'optional'},
     'The control-plant of a drive unit: a motor\'s torque axis, a gearbox and an inertia as a three-state linear model '
     '(current, output velocity, output position; the drive is the q-axis voltage), kept as a ControlPlant that '
     'says what it leaves out.'),
    ('controlspace-control-plant-from-world', 'plant_from_world',
     {'control_plant_name': 'the new ControlPlant name', 'world_xml': 'the MuJoCo world (MJCF text)', 'actuator': 'the actuator driven',
      'joint': 'the hinge or slide joint measured', 'at': "the rest point: 'model' or a keyframe name",
      'review_drive': 'a drive step to replay on both', 'review_s': 'for how long, s', 'input_unit': 'optional',
      'output_unit': 'optional', 'keep_world_as': 'optional: also keep the world itself as a control-plant under this name'},
     'A control-plant from the physics bench: the world linearised about a stated rest point (MuJoCo\'s own finite '
     'differences), kept as a state-space ControlPlant with how it was made and a review: the same drive step replayed '
     'on the world and on the model. Optionally keeps the world itself as a control-plant, so designs can be tried against '
     'the detailed model. Needs MuJoCo.'),
    ('controlspace-tune', 'tune',
     {'design_name': 'a ControlDesign name', 'control_plant': 'a ControlPlant name', 'setpoint': 'the step, in the setpoint\'s unit',
      't_end': 'how long each candidate runs, s',
      'search': 'JSON object: {"<node>.<param>": {"values": [...]} or {"lo", "hi", "steps", "scale": "linear"|"log"}}; a node inside a component is <component>/<node>',
      'objective': 'the measured value to make small: rise_s, settling_s, overshoot, steady_state_error, iae or peak_drive',
      'limits': 'optional JSON object: overshoot_max, settling_s_max, rise_s_max, steady_state_error_max, drive_max',
      'measurements': 'optional: for a design with several measurements, {measurement node: control-plant output}'},
     'Tuning: numbers of a design (gains, limits) searched against a control-plant. Every combination of the stated values is '
     'run and returned with its response; the best is the one with the smallest objective among those that meet the '
     'limits. A candidate that misses or diverges is an answer too. Nothing is kept or changed.'),
    ('controlspace-tune-record', 'tune_record',
     {'design_name': 'a ControlDesign name', 'control_plant': 'a ControlPlant name', 'setpoint': 'the step, in the setpoint\'s unit',
      't_end': 'how long each candidate runs, s',
      'search': 'JSON object: {"<node>.<param>": {"values": [...]} or {"lo", "hi", "steps", "scale": "linear"|"log"}}; a node inside a component is <component>/<node>',
      'objective': 'the measured value to make small: rise_s, settling_s, overshoot, steady_state_error, iae or peak_drive',
      'limits': 'optional JSON object: overshoot_max, settling_s_max, rise_s_max, steady_state_error_max, drive_max',
      'measurements': 'optional: for a design with several measurements, {measurement node: control-plant output}', 'notes': 'optional'},
     'The same search, kept as one ControlRun row (kind tuning) with every candidate, whether any met the limits or not.'),
    ('controlspace-tune-apply', 'tune_apply', {'run_name': 'a kept tuning run (ControlRun of kind tuning)'},
     'Put a kept tuning run\'s best numbers into the design: each goes to the design that owns its node, and every '
     'design changed gets a new revision. Refused when no candidate met the limits or the design changed since.'),
    ('controlspace-lqr-tune', 'lqr_tune',
     {'control_plant': 'a ControlPlant name', 'period_s': 'the loop period, s', 'q': 'the diagonal of the state weight, one number per state',
      'r': 'the weight on the drive', 'search': 'JSON object: {"r": axis, "q[0]": axis, ...}; an axis is {"values": [...]} or {"lo", "hi", "steps", "scale": "linear"|"log"}',
      'objective': 'the measured value to make small: rise_s, settling_s, overshoot, steady_state_error, iae or peak_drive',
      'limits': 'optional JSON object: overshoot_max, settling_s_max, rise_s_max, steady_state_error_max, drive_max',
      'setpoint': 'the step', 't_end': 'how long each candidate runs, s'},
     'Tuning of LQR weights: r and entries of a diagonal q searched as a grid, every candidate solved for its gains and '
     'tried as a step on the control-plant\'s linear model. The best is the smallest objective among those that meet the limits '
     '(state drive_max: the model has no actuator limit). Nothing is kept.'),
    ('controlspace-lqr-tune-record', 'lqr_tune_record',
     {'control_plant': 'a ControlPlant name', 'period_s': 'the loop period, s', 'q': 'the diagonal of the state weight, one number per state',
      'r': 'the weight on the drive', 'search': 'JSON object: {"r": axis, "q[0]": axis, ...}; an axis is {"values": [...]} or {"lo", "hi", "steps", "scale": "linear"|"log"}',
      'objective': 'the measured value to make small: rise_s, settling_s, overshoot, steady_state_error, iae or peak_drive',
      'limits': 'optional JSON object: overshoot_max, settling_s_max, rise_s_max, steady_state_error_max, drive_max',
      'setpoint': 'the step', 't_end': 'how long each candidate runs, s', 'notes': 'optional'},
     'The same search, kept as one ControlRun row (kind lqr-tuning) with every candidate.'),
    ('controlspace-drive-unit-link', 'drive_unit_link',
     {'binding_name': "a ControlBinding of board 'can-drive-unit' that states its twin",
      'setpoint': 'the step, rad of the output shaft', 't_end': 'how long to run, s',
      'silent_at_s': 'optional: the gateway stops at this time while the drive unit goes on'},
     'A drive unit behind a CAN bus tried against its twin through the gateway: the command goes down and the report comes '
     'up as the standing frames of any device, the gateway and link are the code that drives a real unit, and only '
     'the far end of the bus is simulated. With silent_at_s: what the drive unit\'s own command lease does when the '
     'gateway stops, and where the shaft ends.'),
    ('controlspace-compile', 'compile',
     {'design_name': 'a ControlDesign name',
      'binding_name': 'optional: a ControlBinding name (adds the design-dependent part of the firmware)'},
     'The design\'s fixed-point C step function as text; with a binding, also the config and the sensor and drive '
     'binding the board module\'s uno-control-loop variant places in its project. The design must state frac_bits '
     '(and report_every with a binding). Making and building the project: pol board gen / pol board build.'),
    ('controlspace-program', 'program',
     {'design_name': 'a ControlDesign name'},
     'The design as a program for a device\'s interpreter: the bytes a running firmware loads in place of its '
     'controller (the same integer operations as the compiled C), what a device must hold to run them (nodes, words '
     'of state, bytes), its inputs with their stated limits in counts, and how many ControlProgramPart objects carry '
     'it. The design must state frac_bits. Nothing is sent.'),
)
SEED_CONTROL_ANALYSES = [dict(name=n, domain='controlspace', callable_ref='controlspace.custom.control_analyses:' + fn,
                              description=d, params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV,
                              notes='CONTROL_SPACE_PLAN cs-4a') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    """The no-code solution that runs one analysis: the way to ask over the API."""
    from polariNoCode import graph_builder as gb
    name = analysis_name.replace('controlspace-', 'controlspace-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph),
            'contract_json': json.dumps({'description': description,
                                         'inputs': [{'name': p, 'required': not m.startswith('optional'), 'description': m}
                                                    for p, m in params.items()],
                                         'returns': [{'name': 'result', 'description': 'the analysis dict (ok, ...)'}],
                                         'executionRights': 'invoker'}),
            'category': ''}


SEED_CONTROL_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def analysis_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_CONTROL_ANALYSES]),
            ('SolutionDefinition', SolutionDefinition, [dict(r, _converge=('definition', 'contract_json')) for r in SEED_CONTROL_SOLUTIONS])]
