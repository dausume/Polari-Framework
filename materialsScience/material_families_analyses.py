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


def _solution(analysis, params, description, name=''):
    name = name or analysis.replace('material-family-', 'material-family-run-', 1)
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

# --- mfr-2: material relations ---
_R = (
    ('material-relations', 'material_relations', 'material-relations-run',
     {'material': 'material / feedstock / source name; empty = every relation', 'kind': 'optional relation kind'},
     'The typed relations (refines-to, recycles-to, substitutes-for, by-product-of, downgrades-to) of one material, '
     'or the list of all relations.'),
    ('material-relation-check', 'relation_check', 'material-relation-run-check',
     {'relation': 'relation name; empty = every relation'},
     'Relation findings: endpoints exist, process named where a process makes the edge, a role for substitutions, '
     'main products for by-products, agreement with the family lineage (D-mfr-3). Warnings always listed.'),
)
SEED_RELATION_ANALYSES = [dict(name=n, domain='materialsScience', callable_ref='materialsScience.material_relations:' + fn,
                               description=d, params_json=json.dumps(p), enabled=True, is_prior=True,
                               provenance_id='mfr-2', notes='arc mfr, plan §1.3') for n, fn, _s, p, d in _R]
SEED_RELATION_SOLUTIONS = [_solution(n, p, d, name=s) for n, fn, s, p, d in _R]

# --- mfr-4: refinement physics / process / implementation ---
_F = (
    ('refinement-family', 'refinement_family', 'refinement-run-family',
     {'physics': 'physics name; empty = every physics', 'material': 'optional material (any input or output)'},
     'Refinement physics -> processes -> implementations, with each process\'s maturity, byproduct closure and '
     'warning.'),
    ('refinement-check', 'refinement_check', 'refinement-run-check',
     {'process': 'process name; empty = every process and implementation'},
     'Refinement findings: physics exists, feed and product named, endpoints resolve, implementations name a real '
     'machine row, and byproduct closure (D-mfr-9): closed, undeclared, fails, or fails-accepted-with-warning.'),
)
SEED_REFINEMENT_ANALYSES = [dict(name=n, domain='materialsScience',
                                 callable_ref='materialsScience.refinement_processes:' + fn, description=d,
                                 params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id='mfr-4',
                                 notes='arc mfr, plan §2, D-mfr-6..9') for n, fn, _s, p, d in _F]
SEED_REFINEMENT_SOLUTIONS = [_solution(n, p, d, name=s) for n, fn, s, p, d in _F]

# --- mfr-5: routes as process chains ---
_C = (
    ('material-route-chain', 'route_chain', 'material-route-run-chain',
     {'route': 'route name (<candidate>:<origin>); empty = every route', 'candidate': 'optional candidate filter'},
     'A route as an ordered chain of refinement processes: links between steps, chain breaks, the final product '
     'against the candidate family, and the roll-up (weakest maturity, known temperature, energy only when every step '
     'is cited, worst byproduct closure, products / by-products, implementations, warnings).'),
)
SEED_ROUTE_CHAIN_ANALYSES = [dict(name=n, domain='materialsScience', callable_ref='materialsScience.route_chains:' + fn,
                                  description=d, params_json=json.dumps(p), enabled=True, is_prior=True,
                                  provenance_id='mfr-5', notes='arc mfr, plan §2 routes') for n, fn, _s, p, d in _C]
SEED_ROUTE_CHAIN_SOLUTIONS = [_solution(n, p, d, name=s) for n, fn, s, p, d in _C]
