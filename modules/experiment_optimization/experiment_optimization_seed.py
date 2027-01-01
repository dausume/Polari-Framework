"""
@module experiment_optimization.experiment_optimization_seed

Seed rows of experiment_optimization (arc exo): one worked campaign (binderless hot pressing, bound to the
plant_composites press runs) and the read-only analyses with their solutions.

The example's bounds are not chosen here, they are read off held rows (the selftest checks they still match):
  platen temperature: low 110 C = the lowest binderless benchmark press temperature (SEED_BENCHMARKS); high 210 C =
    the straw-grass platen limit row's upper value (limit:platen_setpoint_max_C:straw-grass, D-bpc-8), the stricter
    of the two limit rows, so every feedstock in the campaign stays inside its limit
  pressure: 14-25.5 MPa = the span of the binderless benchmark rows that state one (two rows: narrow)
  feedstock: the binderless benchmark feedstocks less the excluded rice straw / husk (D-bpc-7)
  targets: MOR and IB maximised, desirability bounds = the binderless benchmark spans (12.6-98.7 / 0.3-3.7 MPa),
    weights equal (stated)
Not a parameter: press time - no held row states a range for it; add it when a recipe or benchmark row does.
"""
import json

from experiment_optimization import studies_seed as studies
from polariNoCode import graph_builder as gb

from experiment_optimization.objects.experiment._shared import PROV


def _j(x):
    return json.dumps(x, sort_keys=True)


CAMP = 'exp:binderless-press'
SEED_CAMPAIGNS = [
    dict(name=CAMP, display_name='Binderless hot pressing: MOR and IB', domain='plant_composites',
         objective='desirability', batch_size=3, measurement_source='plant_composites.press-runs', scope_ref='',
         is_prior=True, provenance_id=PROV,
         notes='worked example; bounds read off the plant_composites benchmark and limit rows (see the seed doc)'),
]
FEEDSTOCKS = ['feedstock:bagasse', 'feedstock:coconut-husk', 'feedstock:hemp-shiv', 'feedstock:kenaf-core',
              'feedstock:wheat-straw', 'feedstock:wood-powder']
SEED_PARAMETERS = [
    dict(name='exp-param:binderless-press:platen_C', campaign_ref=CAMP, param='platen_C', kind='numerical-continuous',
         low=110.0, high=210.0, values_json='[]', unit='C', source_field='run:platen_max_C', order=0,
         bounds_basis='low: lowest binderless benchmark press temperature; high: limit:platen_setpoint_max_C:'
                      'straw-grass upper value (D-bpc-8)', is_prior=True, provenance_id=PROV,
         notes='measurements read the run\'s logged platen maximum, not its setpoint'),
    dict(name='exp-param:binderless-press:pressure_MPa', campaign_ref=CAMP, param='pressure_MPa',
         kind='numerical-continuous', low=14.0, high=25.5, values_json='[]', unit='MPa',
         source_field='run:pressure_max_MPa', order=1,
         bounds_basis='span of the binderless benchmark rows that state a pressure (two rows)', is_prior=True,
         provenance_id=PROV, notes=''),
    dict(name='exp-param:binderless-press:feedstock', campaign_ref=CAMP, param='feedstock', kind='categorical',
         low=0.0, high=0.0, values_json=_j(FEEDSTOCKS), unit='', source_field='layup:feedstock', order=2,
         bounds_basis='binderless benchmark feedstocks less rice straw / husk (excluded, D-bpc-7)', is_prior=True,
         provenance_id=PROV, notes=''),
]
SEED_TARGETS = [
    dict(name='exp-target:binderless-press:mor', campaign_ref=CAMP, target='mor', mode='MAX', low=12.6, high=98.7,
         weight=1.0, unit='MPa', source_field='result:mor', bounds_basis='binderless benchmark MOR span',
         is_prior=True, provenance_id=PROV, notes='weight stated (equal)'),
    dict(name='exp-target:binderless-press:ib', campaign_ref=CAMP, target='ib', mode='MAX', low=0.3, high=3.7,
         weight=1.0, unit='MPa', source_field='result:ib', bounds_basis='binderless benchmark IB span',
         is_prior=True, provenance_id=PROV, notes='weight stated (equal)'),
]
SEED_MEASUREMENTS = []

_A = (
    ('exo-campaign-check', 'campaign_check', {'campaign': 'ExperimentCampaign name'},
     'A campaign\'s parameters, targets and measurements checked for consistency, and the measurements its source '
     'yields (e.g. plant_composites press runs + test results). No engine needed.'),
    ('exo-recommend', 'recommend',
     {'campaign': 'ExperimentCampaign name', 'batch_size': 'experiments to recommend (default the campaign\'s)',
      'random_seed': 'fix the random start (optional)',
      'evidence': 'which measurements fit the model: measured (default) | simulated | derived - never mixed'},
     'The next batch of experiments for a campaign (BayBE, Apache-2.0; optional local engine - unknown where it is '
     'not installed). A recommendation is what to try next, never a result. A generated campaign (adapter set) '
     'searches only its feasible candidates.'),
)
_A_DESIGN = (
    ('exo-design-campaign', 'design_campaign',
     {'campaign': 'ExperimentCampaign name (with an adapter)', 'write': 'yes (default) writes ExperimentCandidate rows',
      'space_fill_n': 'Latin-hypercube points per feasible continuous block (0 = none)', 'seed': 'space-fill seed',
      'promote_top': 'leaders promoted to the refined fidelity (default 2)', 'limit': 'first n designs only (debug)'},
     'A generated design campaign: the bounded deterministic product of the design choices (refused over the cap), '
     'every candidate through the adapter\'s feasibility gates (geometry, mount / clearance, topology, winding fit, '
     'sourcing, controller requirement) with reasons kept, the feasible ones screened at every workload / as-built '
     'corner, leaders and near-limit cases refined. Simulated / derived, never measured.'),
    ('exo-characterization', 'characterization_points', {'campaign': 'ExperimentCampaign name (generated)'},
     'Every completed run of a generated campaign as points for an equation fit, designs that fail included, with '
     'signed margins. Runs that could not answer are counted, not given.'),
)
SEED_EXO_ANALYSES = [dict(name=n, domain='experiment_optimization',
                          callable_ref='experiment_optimization.custom.baybe_bridge:' + fn, description=d,
                          params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV, notes='arc exo')
                     for n, fn, p, d in _A] + [
    dict(name=n, domain='experiment_optimization', callable_ref='experiment_optimization.custom.design_space:' + fn,
         description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
         notes='task 2026-12-15: generated campaigns') for n, fn, p, d in _A_DESIGN] + [
    dict(name=n, domain='experiment_optimization', callable_ref='experiment_optimization.custom.studies:' + fn, description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id='std-1', notes='arc std') for n, fn, p, d in studies.ANALYSES]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('exo-', 'exo-run-', 1).replace('study-', 'study-do-', 1)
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


SEED_EXO_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A + _A_DESIGN + studies.ANALYSES]


def tables():
    from experiment_optimization.motor_campaign_seed import (SEED_MOTOR_CAMPAIGNS, SEED_MOTOR_PARAMETERS,
                                                             SEED_MOTOR_TARGETS)
    return {'ExperimentCampaign': SEED_CAMPAIGNS + SEED_MOTOR_CAMPAIGNS,
            'ExperimentParameter': SEED_PARAMETERS + SEED_MOTOR_PARAMETERS,
            'ExperimentTarget': SEED_TARGETS + SEED_MOTOR_TARGETS, 'ExperimentMeasurement': SEED_MEASUREMENTS, **{c: [dict(r, _converge=tuple(k for k in r if k != 'name' and k not in studies.KEEPS.get(c, ()))) for r in rows] for c, rows in studies.ROWS.items()}}


def _pairs():
    import experiment_optimization.experiment_optimization_basis as b
    from experiment_optimization.studies_page import SEED_STUDIES_PAGE_DISPLAYS
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return ([(c, getattr(b, c), rows) for c, rows in tables().items()]
            + [('AnalysisDefinition', AnalysisDefinition, SEED_EXO_ANALYSES),
               ('SolutionDefinition', SolutionDefinition, SEED_EXO_SOLUTIONS),
               ('DisplayDefinition', DisplayDefinition, SEED_STUDIES_PAGE_DISPLAYS)])


EXPERIMENT_OPTIMIZATION_SEED_PAIRS = _pairs()
