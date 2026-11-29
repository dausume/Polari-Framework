"""
@module mech.mech_material_model_seed

mat-9: the one material model's coverage as runnable solutions (seeded by mech until materialsScience has its own
seedPairs, D-mat-4):

  mech-material-coverage  -> mech-run-material-coverage   grade one material (or all) against every physics
                                                          requirement; writes MaterialCoverage rows
  mech-material-view      -> mech-run-material-view       one material's sections, values, constituents and gaps (JSON)
  mech-material-derive    -> mech-run-material-derive     mat-5 rule of mixtures (density, E bounds) as derived values
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-material-coverage', 'materialsScience.material_coverage:refresh_coverage', {'material': 'material (blank = all)'},
     'Grade materials against every physics requirement: valid / provisional / invalid / excluded, plus the '
     'whole-vocabulary gaps. Programs read the MaterialCoverage rows before trusting a material.'),
    ('mech-material-view', 'mech.mech_material_model_seed:material_view_json', {'material': 'material name or alias'},
     'One material from the one material model as JSON: every section and value with its basis, constituents, gaps.'),
    ('mech-material-derive', 'materialsScience.material_view:refresh_derived', {'material': 'material (blank = all with constituents)'},
     'mat-5: rule of mixtures from each mixture\'s constituents - density (linear) and E (Reuss lower / Voigt upper bound) - '
     'written as derived values with their inputs, only where the material states no value of its own.'),
)
SEED_MATERIAL_MODEL_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='mat-9-coverage', notes='One material model (MATERIALS_UNIFICATION_PLAN).') for n, ref, p, d in _OPS]
SEED_MATERIAL_MODEL_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def material_view_json(manager, material='', **_):
    from materialsScience import material_coverage, material_view
    v = material_view.view(manager, material)
    if not v.get('ok'):
        return dict(ok=False, status=404, error=v.get('error'))
    v['gaps'] = material_coverage.gaps(manager, material)
    return dict(ok=True, filename='material-%s.json' % v['material'], content_type='application/json', text=json.dumps(v, indent=1))


def material_model_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_MATERIAL_MODEL_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MATERIAL_MODEL_SOLUTIONS)]
