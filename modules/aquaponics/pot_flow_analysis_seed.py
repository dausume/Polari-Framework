"""cpc-4: the pot-flow study's analyses (custom/pot_flow_analyses.py) as AnalysisDefinition rows + one runnable
SolutionDefinition each (DirectInvocation -> AnalysisCall -> ReturnValue), named aquaponics-run-*. The configured
/display/pot-flow page reads them through the generic `solution:` data path."""
import json

from polariNoCode import graph_builder as gb

_ANALYSES = (
    ('aquaponics-pot-flow-variants', 'variants_with_family', {},
     'Pot-flow variants with their hydraulic model (which soil-wetting study applies).'),
    ('aquaponics-pot-flow-compare', 'pot_flow_compare',
     {'scenario': 'PotFlowScenario name', 'rank': 'candidate rank for the per-tier detail (1 = best)',
      'objective': 'worst_nutrient | worst_water | catch_l (default: the scenario\'s)'},
     'Rank a saved tower scenario\'s candidates by water / nutrient served per tier (well-mixed root and sump volumes).'),
    ('aquaponics-pot-flow-soil-pulse', 'pot_flow_soil_pulse', {'variant': 'PotFlowVariant name', 'spec': 'input overrides (JSON)'},
     'Soil wetting after one dose for a bottom-feed or through-soil variant (van Genuchten-Mualem column).'),
    ('aquaponics-pot-flow-cad', 'pot_flow_cad', {'variant': 'PotFlowVariant name', 'knobs': 'candidate knobs (JSON)'},
     'The variant as a FreeCAD macro file.'),
    ('aquaponics-pot-flow-assembly', 'pot_flow_assembly', {'variant': 'PotFlowVariant name', 'knobs': 'candidate knobs (JSON)'},
     'The variant\'s compiled assembly (geometry + mechanical rows) as a JSON file.'),
    ('aquaponics-pot-flow-to-bench', 'pot_flow_to_bench',
     {'variant': 'PotFlowVariant name', 'knobs': 'candidate knobs (JSON)', 'key': 'bench design name'},
     'Save the variant as an Assembly Bench design.'),
)

SEED_POT_FLOW_ANALYSES = [dict(
    name=n, domain='aquaponics', callable_ref='aquaponics.custom.pot_flow_analyses:' + fn, description=d,
    params_json=json.dumps(p), enabled=True, is_prior=False, provenance_id='aquaponics-pot-flow-rows-v1',
    notes='cpc-4: the pot-flow study on rows; replaces the bespoke pot-flow-study page\'s calls to /api/aquaponics/pot-flow.')
    for n, fn, p, d in _ANALYSES]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('aquaponics-', 'aquaponics-run-', 1)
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
                                         'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                         'returns': [{'name': 'result', 'description': 'the analysis dict (ok, ...)'}],
                                         'executionRights': 'invoker'}),
            'category': ''}


SEED_POT_FLOW_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _ANALYSES]


def _pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from aquaponics.aquaponics_read_seed import read_pairs
    return [('AnalysisDefinition', AnalysisDefinition, SEED_POT_FLOW_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_POT_FLOW_SOLUTIONS),
            # backend-first (2026-12-10): every /api/aquaponics door route as a row (aquaponics_read_seed)
            *read_pairs()]


class _LazySeedPairs(list):
    """Filled on first use, so importing the seed does not import the server classes (same as mech's)."""
    def _fill(self):
        if not list.__len__(self):
            self.extend(_pairs())

    def __iter__(self):
        self._fill(); return list.__iter__(self)

    def __len__(self):
        self._fill(); return list.__len__(self)


AQUAPONICS_SEED_PAIRS = _LazySeedPairs()
