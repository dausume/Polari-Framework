"""
@module mech_press.mech_press_seed

Seed rows of mech_press (arc mfd, mfd-4): the datasheet components (mech_press_components) and the analyses with
their one-node solutions. Press designs are generated (mpress-family) or stated by a person: none is seeded.
"""
import json

from polariNoCode import graph_builder as gb

from mech_press.mech_press_components import SEED_PRESS_COMPONENTS
from mech_press.objects.press._shared import PROV


def _j(x):
    return json.dumps(x, sort_keys=True)


_A = (
    ('mpress-check', 'press_check', {'design': 'MechPressDesign name'},
     'Check one heated hydraulic panel press: cylinders, relief, hose, gauge, hand or electric drive, reservoir, '
     'trapped-oil temperature, tie rods, crosshead strength / fatigue / deflection, insulation, heat into the '
     'hydraulics, platen guidance, stop bars, degassing.'),
    ('mpress-family', 'press_family', {'panels': 'e.g. 200x200,500x500,1000x1000 (mm)', 'pressure_MPa': 'panel pressure',
                                       'drives': 'hand,electric', 'temperature_C': 'platen temperature',
                                       'pressure_min_MPa': 'lowest pressure the process accepts in the hold',
                                       'frame_material': 'core material key', 'write': 'yes | no'},
     'Generate and check one press per panel size and drive (hand pump or electric pump), sized from the datasheet '
     'rows and the frame material; write stores them as MechPressDesign rows.'),
)
SEED_MPRESS_ANALYSES = [dict(name=n, domain='mech_press', callable_ref='mech_press.custom.press_design:' + fn,
                             description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                             notes='arc mfd (mfd-4), D-mfd-5') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('mpress-', 'mpress-run-', 1)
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


SEED_MPRESS_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


def _pairs():
    from mech_press.mech_press_basis import MechPressComponent, MechPressDesign
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('MechPressComponent', MechPressComponent, SEED_PRESS_COMPONENTS),
            ('MechPressDesign', MechPressDesign, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MPRESS_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MPRESS_SOLUTIONS)]


MECH_PRESS_SEED_PAIRS = _pairs()
