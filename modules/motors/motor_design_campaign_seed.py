"""
@module motors.motor_design_campaign_seed

Task 2026-12-15 (motor design campaigns + controller compatibility): the motors-side analyses and solutions. The
campaign rows themselves are seeded by experiment_optimization (motor_campaign_seed) and run through its
exo-design-campaign analysis; the adapters live in motors/custom/campaign_*.py.
"""
import json

from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import AnalysisDefinition
from polariApiServer.solutionDefinition import SolutionDefinition

PROV = 'task-2026-12-15-mdc'

_ANALYSES = [
    ('motors-cold-fit-run-sheet', 'motors.custom.cold_fit_sheet:cold_fit_run_sheet',
     {'operators': 'comma list of builder names (default op-1, op-2)',
      'builds_per_process': 'builds of each former per operator (default 2)', 'awg': 'spool gauge (default 20)',
      'requested_turns': 'the same requested turns for both formers (default 24)',
      'enamel_od_mm': 'measured enamel OD of the spool (blank = nominal, labelled)'},
     'Run sheet of the paired grooved-vs-smooth cold-fit campaign: same envelope, same measured spool, same '
     'requested turns, maximum usable turns measured separately, alternating ABBA build order per operator, the '
     'derived prediction per process beside EMPTY measured columns (winding time, actual turns, envelope, room '
     'resistance, rework). Nothing in it is a measurement.'),
]


def _rows(analyses):
    an, so = [], []
    for name, fn, params, desc in analyses:
        an.append(dict(name=name, domain='motors', callable_ref=fn, description=desc, params_json=json.dumps(params),
                       enabled=True, is_prior=False, provenance_id=PROV, notes='task 2026-12-15',
                       _converge=('callable_ref', 'description', 'params_json')))
        sol = name.replace('motors-', 'motors-run-', 1)
        graph = gb.solution(sol, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                            gb.node('Call', 'AnalysisCall', {'analysis': name,
                                                             'params': {p: gb.var_src(p) for p in params},
                                                             'resultVariable': 'result'}, outs=[['Return']]),
                            gb.ret('Return', 'result'))
        so.append(dict(name=sol, function_name=sol.replace('-', '_'), target_runtime='python_backend',
                       definition=json.dumps(graph), category='', _converge=('definition', 'contract_json'),
                       contract_json=json.dumps({'description': desc,
                                                 'inputs': [{'name': p, 'required': False, 'description': d}
                                                            for p, d in params.items()],
                                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                                 'executionRights': 'invoker'})))
    return an, so


SEED_MDC_ANALYSES, SEED_MDC_SOLUTIONS = _rows(_ANALYSES)
MOTOR_DESIGN_CAMPAIGN_SEED_PAIRS = [('AnalysisDefinition', AnalysisDefinition, SEED_MDC_ANALYSES),
                                    ('SolutionDefinition', SolutionDefinition, SEED_MDC_SOLUTIONS)]
