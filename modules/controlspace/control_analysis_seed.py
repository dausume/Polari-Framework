"""
@module controlspace.control_analysis_seed

cs-4a: the control space's doors as AnalysisDefinition rows, each with a one-call SolutionDefinition (the way to
ask over the API: the generic solution door). No plant and no run is seeded.
"""
import json

PROV = 'cs-4a'
_A = (
    ('controlspace-validate', 'validate', {'design_name': 'a ControlDesign name'},
     'Is this control diagram a runnable loop: its evaluation order, inputs, outputs and period, or why not.'),
    ('controlspace-step-response', 'step_response',
     {'design_name': 'a ControlDesign name', 'plant': 'a ControlPlant name', 'setpoint': 'the step, in the setpoint\'s unit',
      't_end': 'how long to run, s',
      'limits': 'optional JSON object: overshoot_max, settling_s_max, rise_s_max, steady_state_error_max'},
     'Try a control design against a plant: rise time, overshoot, settling time and steady-state error; the margin to '
     'each limit stated (a limit not stated is not judged); and, when the design states its fraction bits, how far the '
     'firmware\'s fixed point is from the float reference, in counts. Nothing is kept.'),
    ('controlspace-step-response-record', 'step_response_record',
     {'design_name': 'a ControlDesign name', 'plant': 'a ControlPlant name', 'setpoint': 'the step', 't_end': 'duration, s',
      'limits': 'optional JSON object of limits', 'notes': 'optional'},
     'The same trial, kept as a ControlRun row whether it meets its limits or misses them.'),
    ('controlspace-compile', 'compile',
     {'design_name': 'a ControlDesign name', 'loop_name': 'optional: the loop\'s name on its board (gives the whole firmware project)',
      'device_id': 'optional wire device id',
      'binding_name': 'optional: a ControlBinding name (the project with its sensor and drive; it builds)'},
     'The design\'s fixed-point C step function, or with a loop name the whole ATmega328P firmware project, as text '
     'artifacts. The design must state frac_bits (and report_every for a project).'),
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
    return [('AnalysisDefinition', AnalysisDefinition, SEED_CONTROL_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_CONTROL_SOLUTIONS)]
