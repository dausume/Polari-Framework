"""
@module mech_rails.mech_rails_seed

Seed rows of mech_rails (arc mrl-1): the cited reference rows (code-owned, converge from code), the read-only check
analyses with one-node solutions, and the page.
"""
import json

from polariNoCode import graph_builder as gb

from mech_rails.custom.rail_rows import reference_rows
from mech_rails.objects.rail._shared import PROV


def _j(x):
    return json.dumps(x, sort_keys=True)


_A = [
    ('mrl-life', 'rail_checks:life', {"guide": "guide or bushing row name, e.g. mrl-profile-rail-mgn7", "load_N": "load per carriage, N", "fw": "load factor fW (blank = 1.0, flagged)", "stroke_mm": "stroke, mm (optional)", "cycles_per_min": "cycles per minute (optional)"},
     'Basic life ratio (C / (fW P))^p of a guide with an open dynamic rating (none held yet, so unknown), the static safety factor, and hours against the one-week continuous bar.'),
    ('mrl-rail-length', 'rail_checks:rail_length', {"rail": "profile rail, e.g. MGN7 or mrl-profile-rail-mgn7", "length_mm": "rail length, mm"},
     'Hole count and end distances for a rail cut to a length on NopSCADlib rail data: as many holes as fit with both ends at least E_min, centred.'),
]

SEED_MRL_ANALYSES = [dict(name=n, domain='mech_rails', callable_ref='mech_rails.custom.' + fn, description=d,
                              params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV, _converge=('callable_ref', 'description', 'params_json'), notes='arc mrl-1')
                         for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('mrl-', 'mrl-run-', 1)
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


SEED_MRL_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]
SEED_MRL_REFERENCES = reference_rows()


def _pairs():
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from mech_rails.mech_rails_basis import MechRailReference
    from mech_rails.mech_rails_page import SEED_MRL_PAGE_DISPLAYS
    return [('MechRailReference', MechRailReference, SEED_MRL_REFERENCES),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MRL_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MRL_SOLUTIONS),
            ('DisplayDefinition', DisplayDefinition, SEED_MRL_PAGE_DISPLAYS)]


MECH_RAILS_SEED_PAIRS = _pairs()
