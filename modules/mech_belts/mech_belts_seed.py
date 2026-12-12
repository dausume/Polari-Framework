"""
@module mech_belts.mech_belts_seed

Seed rows of mech_belts (arc mbl-1): the cited reference rows (code-owned, converge from code), the read-only check
analyses with one-node solutions, and the page.
"""
import json

from polariNoCode import graph_builder as gb

from mech_belts.custom.belt_rows import reference_rows
from mech_belts.objects.belt._shared import PROV


def _j(x):
    return json.dumps(x, sort_keys=True)


_A = [
    ('mbl-pulley', 'belt_checks:pulley', {"profile": "belt profile row name or ident, e.g. G2M, GT2, T5, H5M, 40", "teeth": "pulley / sprocket teeth"},
     'Pitch and outside diameter of a synchronous pulley or chain sprocket from an open profile row (minimum teeth unknown until an open rule is held).'),
    ('mbl-drive-check', 'belt_checks:drive', {"profile": "belt profile row name or ident", "teeth_1": "driver teeth", "teeth_2": "driven teeth", "centre_mm": "centre distance, mm", "idlers_json": "idlers, JSON list of {kind: inside-toothed | inside-flat | backside, teeth or od_mm}"},
     "Check an open two-pulley belt drive: pitch length, belt teeth, wrap and teeth in mesh, minimum teeth, and each idler against the profile's open idler rules (none held yet, so unknown)."),
]

SEED_MBL_ANALYSES = [dict(name=n, domain='mech_belts', callable_ref='mech_belts.custom.' + fn, description=d,
                              params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV, _converge=('callable_ref', 'description', 'params_json'), notes='arc mbl-1')
                         for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('mbl-', 'mbl-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': _j(graph),
            'contract_json': _j({'description': description,
                                 'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                 'executionRights': 'invoker'}),
            'category': '',
            '_converge': ('definition', 'contract_json')}


SEED_MBL_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]
SEED_MBL_REFERENCES = reference_rows()


def _pairs():
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from mech_belts.mech_belts_basis import MechBeltReference
    from mech_belts.mech_belts_page import SEED_MBL_PAGE_DISPLAYS
    return [('MechBeltReference', MechBeltReference, SEED_MBL_REFERENCES),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MBL_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MBL_SOLUTIONS),
            ('DisplayDefinition', DisplayDefinition, SEED_MBL_PAGE_DISPLAYS)]


MECH_BELTS_SEED_PAIRS = _pairs()
