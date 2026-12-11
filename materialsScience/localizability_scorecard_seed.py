"""
@module materialsScience.localizability_scorecard_seed

Seed pairs of the material localizability scorecard (D-orl-25): the element metrics, the knob, and the three read-only
analyses with their DirectInvocation -> AnalysisCall -> ReturnValue solutions.
"""
import json

from polariNoCode import graph_builder as gb

PROV = 'orl-card'
_A = (
    ('localizability-element-card', 'element_card', {'symbol': 'element symbol (Cr)', 'knob': 'LocalizabilityWeights name'},
     'One element: crustal abundance and geographic concentration, each scored 0..1 with its source and year, their '
     'weighted composite, and the tier (ruled, or derived from the 30 ppm cutoff).'),
    ('localizability-material-scorecard', 'material_scorecard',
     {'material': 'core material name or alias', 'knob': 'LocalizabilityWeights name'},
     'Every localizability term for one material: element availability (weakest element and mass-weighted), the element '
     'policy gate, and the terms not built yet; with the weakest link and the grade.'),
    ('localizability-scorecards', 'scorecards', {'tag': 'only materials with this tag (e.g. gear-candidate)',
                                                 'knob': 'LocalizabilityWeights name'},
     'Material scorecards side by side, ranked: passing gate first, then score.'),
)
SEED_SCORECARD_ANALYSES = [dict(name=n, domain='materialsScience', callable_ref='materialsScience.localizability_scorecard:' + fn,
                                description=d, params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV,
                                notes='arc orl, D-orl-5 / D-orl-25') for n, fn, p, d in _A]


def _solution(analysis, params, description):
    name = analysis.replace('localizability-', 'localizability-run-', 1)
    graph = gb.solution(name, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                        gb.node('Call', 'AnalysisCall', {'analysis': analysis, 'params': {p: gb.var_src(p) for p in params},
                                                         'resultVariable': 'result'}, outs=[['Return']]),
                        gb.ret('Return', 'result'))
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': json.dumps(graph),
            'contract_json': json.dumps({'description': description,
                                         'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                         'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                         'executionRights': 'invoker'}), 'category': ''}


SEED_SCORECARD_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def scorecard_seed_pairs():
    from materialsScience.element_availability import ElementAvailabilityMetric, LocalizabilityWeights
    from materialsScience.element_availability_seed import SEED_ELEMENT_METRICS, SEED_LOCALIZABILITY_WEIGHTS
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('ElementAvailabilityMetric', ElementAvailabilityMetric, SEED_ELEMENT_METRICS),
            ('LocalizabilityWeights', LocalizabilityWeights, SEED_LOCALIZABILITY_WEIGHTS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_SCORECARD_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_SCORECARD_SOLUTIONS)]
