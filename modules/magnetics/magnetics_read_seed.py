"""
@module magnetics.magnetics_read_seed

The /api/magnetics/* reads as rows (backend-first, Dustin 2026-12-09): one AnalysisDefinition per read in
custom/magnetics_read and one DirectInvocation -> AnalysisCall -> ReturnValue solution each (`magnetics-run-read-*`),
so a configured page reads them with `solution:magnetics-run-read-<x>?k=v` and the door can go once its frontend callers
have moved. Appended to MAGNETICS_SEED_PAIRS (magnet_core_seed).
"""
import json

from polariApiServer.solutionDefinition import SolutionDefinition
from polariNoCode import graph_builder as gb
from polariNoCode.analysis_calls import AnalysisDefinition

PROV = 'cea-3'
_OPTION = {'option': 'MagneticMaterialOption name'}
_LAYOUT = {'layout': 'BlockLayoutDefinition name'}

#: (analysis suffix, function, params, description) - one per door route (the two promotion routes share one)
READS = (
    ('catalog', 'catalog', {}, 'Every magnetic material option with its realization gates (GET /catalog).'),
    ('roles', 'roles', {}, 'The material use-role vocabulary (GET /roles).'),
    ('viability', 'viability', _OPTION, 'One option: its gates and its verdict for every use role (GET /viability/{option}).'),
    ('search', 'search', {'role': 'MaterialUseRole name', 'form': 'optional form'},
     'The casual role + form search over every option (GET /search).'),
    ('powders', 'powders', {}, 'The powder definitions the composite predictor uses (GET /powders).'),
    ('predict', 'predict', {'powder': 'MagneticPowderDefinition name', 'matrix': 'binder matrix name',
                            'volPct': 'powder volume percent'},
     'The powder designer: one powder in one matrix at a volume fraction (GET /predict).'),
    ('ladder', 'ladder', {'role': 'MaterialUseRole name (required)', 'form': 'optional form'},
     'The best option per realization rung for a role (GET /ladder).'),
    ('promotion', 'promotion', {'option': "MagneticMaterialOption name ('' = every option)"},
     'What measured evidence would promote an option (a suggestion, never a mutation) (GET /promotion[/{option}]).'),
    ('circuits', 'circuits', {}, 'Every magnetic circuit with its elements (GET /circuits).'),
    ('solve', 'solve', {'circuit': 'MagneticCircuitDefinition name'}, 'Solve one magnetic circuit (GET /solve/{circuit}).'),
    ('parity', 'parity', {'circuit': 'MagneticCircuitDefinition name'},
     'The circuit against its SPICE analogy (GET /parity/{circuit}).'),
    ('layouts', 'layouts', {}, 'Every block layout with its placements (GET /layouts).'),
    ('layout-network', 'layout_network', _LAYOUT, 'One block layout solved as a reluctance network (GET /layout/{x}/network).'),
    ('layout-cost', 'layout_cost', dict(_LAYOUT, policy='optional SourcePreferencePolicy name'),
     'One block layout costed (GET /layout/{x}/cost).'),
    ('layout-dryfit', 'layout_dryfit', _LAYOUT, 'One block layout dry-fitted (GET /layout/{x}/dryfit).'),
    ('fieldviews', 'fieldviews', {}, 'Every field view and view group (GET /fieldviews).'),
    ('fieldview', 'fieldview', {'view': 'FieldViewDefinition name'}, 'One field view payload (GET /fieldview/{view}).'),
    ('fieldview-group', 'fieldview_group', {'group': 'FieldViewGroup name'},
     'One field view group payload (GET /fieldview-group/{group}).'),
)

SEED_MAGNETICS_READ_ANALYSES, SEED_MAGNETICS_READ_SOLUTIONS = [], []
for _suffix, _fn, _params, _desc in READS:
    _name = 'magnetics-read-' + _suffix
    SEED_MAGNETICS_READ_ANALYSES.append(dict(
        name=_name, domain='magnetics', callable_ref='magnetics.custom.magnetics_read:' + _fn, description=_desc,
        params_json=json.dumps(_params), enabled=True, is_prior=True, provenance_id=PROV,
        notes='the /api/magnetics door read, as a row (backend-first, 2026-12-09)'))
    _sol = 'magnetics-run-read-' + _suffix
    _graph = gb.solution(_sol, gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
                         gb.node('Call', 'AnalysisCall', {'analysis': _name,
                                                          'params': {p: gb.var_src(p) for p in _params},
                                                          'resultVariable': 'result'}, outs=[['Return']]),
                         gb.ret('Return', 'result'))
    SEED_MAGNETICS_READ_SOLUTIONS.append(dict(
        name=_sol, function_name=_sol.replace('-', '_'), target_runtime='python_backend', definition=json.dumps(_graph),
        category='', contract_json=json.dumps({
            'description': _desc,
            'inputs': [{'name': p, 'required': False, 'description': d} for p, d in _params.items()],
            'returns': [{'name': 'result', 'description': 'what the door answered; a refusal is ok False with '
                                                          'http_status'}],
            'executionRights': 'invoker'})))

MAGNETICS_READ_SEED_PAIRS = [
    ('AnalysisDefinition', AnalysisDefinition, SEED_MAGNETICS_READ_ANALYSES),
    ('SolutionDefinition', SolutionDefinition, SEED_MAGNETICS_READ_SOLUTIONS),
]
