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
    ('mrl-life', 'rail_checks:life', {"guide": "guide or bushing row name, e.g. mrl-mgn-7-c, mrl-lm-8", "load_N": "load per carriage, N", "fw": "load factor fW (blank = 1.0, flagged)", "stroke_mm": "stroke, mm (optional)", "cycles_per_min": "cycles per minute (optional)"},
     'Rated travel life of a ball guide or bushing, the static safety factor, and hours against the one-week continuous bar.'),
    ('mrl-rail-length', 'rail_checks:rail_length', {"family": "mgn | mgw", "size": "rail size, e.g. 7", "length_mm": "rail length, mm"},
     'Hole count and end distances for a rail cut to a length (HIWIN MG rule E_min <= E <= P/2), and whether it is a catalogue length.'),
]

SEED_MRL_ANALYSES = [dict(name=n, domain='mech_rails', callable_ref='mech_rails.custom.' + fn, description=d,
                              params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV, notes='arc mrl-1')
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
            'category': ''}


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
