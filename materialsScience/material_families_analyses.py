"""
@module materialsScience.material_families_analyses

The read-only analyses of the material family tree (mfr-1) and their DirectInvocation -> AnalysisCall -> ReturnValue
solutions (pure reads: they run without the single-writer lease).
"""
import json

from polariNoCode import graph_builder as gb

PROV = 'mfr-1'
_A = (
    ('material-family-tree', 'family_tree', {'root': 'family root (e.g. aluminium-metal); empty = every root'},
     'The material family tree (one parent per material, class first), plus the core materials not placed yet.'),
    ('material-family-check', 'family_check', {'material': 'core material; empty = every placed material'},
     'Lineage findings: parent exists, no cycle, class matches the parent, dominant element, composition windows inside '
     'the parent\'s, sole-precursor children name their process. Lists what could not be checked.'),
    ('material-family-value', 'family_value', {'material': 'core material', 'property': 'vocabulary property',
                                               'direction': 'optional direction', 'condition': 'optional condition'},
     'A property value with family inheritance: the material\'s own value, else the nearest ancestor\'s, marked '
     'inherited and graded provisional (D-mfr-4).'),
)
SEED_FAMILY_ANALYSES = [dict(name=n, domain='materialsScience', callable_ref='materialsScience.material_families:' + fn,
                             description=d, params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV,
                             notes='arc mfr, D-mfr-1..5') for n, fn, p, d in _A]


def _solution(analysis, params, description):
    name = analysis.replace('material-family-', 'material-family-run-', 1)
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


SEED_FAMILY_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]
