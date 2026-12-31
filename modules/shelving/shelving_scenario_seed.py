"""
@module shelving.shelving_scenario_seed

Reusable shelving scenarios as a runnable solution (Dustin 2026-11-29: "we want generalizable solutions for these
supports so we can re-usably define shelves for different scenarios"):

  shelving-design-for-scenario -> shelving-run-design-for-scenario   ShelvingScenario + the selected design's rows +
                                                                     the search (ShelvingOptionStudy / Result)

It runs mech's analyses BY NAME (custom/shelving_scenario). No rows are seeded besides the analysis and its solution.
The pairs are appended to shelving_seed.shelving_seed_pairs() (the analysis to the existing AnalysisDefinition /
SolutionDefinition entries; the class as its own empty entry).

@consumers shelving.shelving_seed (seed pairs), shelving.shelving_selftest
"""
import json

from shelving.shelving_seed import _solution

_OPS = (
    ('shelving-design-for-scenario', 'shelving.custom.shelving_scenario:design_for_scenario',
     {'scenario': 'ShelvingScenario id (created or updated from the fields given)',
      'kind': 'cubby | shelf-unit', 'outer_size_json': 'JSON [width, depth, height] mm (default: the generator\'s)',
      'interior_size_json': 'JSON clear box wanted (recorded; the search uses the outer size)',
      'levels': 'shelf-unit levels', 'target_load_kg': 'uniform load per level (kg)',
      'load_kind': 'uniform (others are named, not checked)',
      'items_json': 'JSON [{name, l_mm, w_mm, h_mm, mass_g, upright_only, count}] to stow (inputs)',
      'corner': 'three-way | bracket | any', 'constraint': "'all printed' | 'hybrid allowed' | 'any'",
      'capability': 'ManufacturingCapability (the machine; a shelf unit needs it)',
      'profile': 'AccessProfile (cost and the manufacturing report)', 'design': 'design id for the selected design'},
     'Design a cubby or shelf unit for a stated requirement: the generators\' support options are tried in a fixed '
     'order (all printed first: as generated, ribs, four-edge, support joists; then, if allowed, the governing '
     'element alone swapped to a bought sheet; then non-printed, named), each generated and checked with '
     'mech-panel-load-check; the first whose allowable load per level meets the target, with no invalid joint and '
     'the items stowed, is recorded with the shelving rows, with every candidate tried and why it failed; cost and '
     'print hours returned. When nothing meets the target it says so and records the best found. An ordered list, '
     'not an optimiser.'),
)

SEED_SHELVING_SCENARIO_ANALYSES = [dict(
    name=n, domain='shelving', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True,
    is_prior=False, provenance_id='shelving-scenario',
    notes='Dustin 2026-11-29: reusable shelves for different scenarios; runs mech by name.')
    for n, ref, p, d in _OPS]
SEED_SHELVING_SCENARIO_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]
SHELVING_SCENARIO_CLASSES = ('ShelvingScenario',)


def shelving_scenario_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from shelving.objects.shelving.ShelvingScenario import ShelvingScenario
    return [('AnalysisDefinition', AnalysisDefinition, [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_SHELVING_SCENARIO_ANALYSES]),
            ('SolutionDefinition', SolutionDefinition, [dict(r, _converge=('definition', 'contract_json')) for r in SEED_SHELVING_SCENARIO_SOLUTIONS]),
            ('ShelvingScenario', ShelvingScenario, [])]
