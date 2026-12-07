"""
@module mech.mech_capability_seed

dma-3 (DATA_MODEL_ALIGNMENT_PLAN §1a, EMBEDDED_PLAN_SET_REVIEW_R1 R-7 / R-17): the capability row classes with NO
rows (mech seeds no machines; voron and shopprofiles seed them later), and their coverage as a runnable solution:

  mech-capability-coverage -> mech-run-capability-coverage   one capability's limits grouped and graded
                                                             valid / provisional / invalid, uncited and missing by key
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-capability-coverage', 'mech.custom.capability_coverage:capability_coverage',
     {'capability': 'ManufacturingCapability name',
      'requested': "limits wanted, 'group:key[@material][#condition]', comma-separated or a JSON list ('' = every limit row)",
      'material': "default material scope for the requests ('' = any)",
      'condition': "default condition scope for the requests ('' = any)"},
     "One manufacturing capability's limits grouped (material, dimension, scale, tolerance, lead-time, force-torque, rate) "
     'and graded with the material-coverage words: valid when every limit used is cited, provisional when any is '
     'not (listed by key with why), invalid when a requested limit has no row (listed as a named gap, never 0).'),
)
SEED_CAPABILITY_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='dma-3', notes='Manufacturing capability rows (DATA_MODEL_ALIGNMENT_PLAN §1a).') for n, ref, p, d in _OPS]
SEED_CAPABILITY_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]

#: No ManufacturingCapability / ManufacturingLimit seeds in mech (R-17): machines are sample profiles in other modules.
SEED_MANUFACTURING_CAPABILITIES = []
SEED_MANUFACTURING_LIMITS = []


def capability_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from mech.mech_capability_basis import ManufacturingCapability, ManufacturingLimit
    return [('ManufacturingCapability', ManufacturingCapability, SEED_MANUFACTURING_CAPABILITIES),
            ('ManufacturingLimit', ManufacturingLimit, SEED_MANUFACTURING_LIMITS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_CAPABILITY_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_CAPABILITY_SOLUTIONS)]
