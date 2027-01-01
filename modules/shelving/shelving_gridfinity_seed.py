"""
@module shelving.shelving_gridfinity_seed

The Gridfinity record as a runnable solution (Dustin 2026-11-29: "within those shelves we would likely embed
gridfinity subdividers for the specific parts"):

  shelving-gridfinity-record -> shelving-run-gridfinity-record   ShelvingGridLayout + ShelvingBinPlacement

It runs mech-gridfinity-layout and mech-gridfinity-fill BY NAME (custom/shelving_gridfinity). No rows are seeded besides
the analysis and its solution. The pairs are appended to shelving_seed.shelving_seed_pairs() (the analysis to the
existing AnalysisDefinition / SolutionDefinition entries; the two classes as their own empty entries).

@consumers shelving.shelving_seed (seed pairs), shelving.shelving_gridfinity_selftest
"""
import json

from shelving.shelving_seed import _solution

_OPS = (
    ('shelving-gridfinity-record', 'shelving.custom.shelving_gridfinity:gridfinity_record',
     {'design_ref': 'ShelvingDesign name', 'space': "shelf space index, or '' for every space of the design",
      'mode': "'auto' | 'well' | 'flat' (where the baseplate sits)",
      'capability': 'ManufacturingCapability the Gridfinity parts are printed on',
      'parts_json': 'JSON [{name, l_mm, w_mm, h_mm, count, mass_g, upright_only, bulk, packing_fraction}] (inputs)',
      'profile': 'AccessProfile for mech-bom-cost (default dustin)',
      'fit_clearance_mm': 'extra plate clearance each side (uncited knob; default 0 = no extra allowance beyond the standard\'s own clearance)', 'pad': "'fill' | 'none'",
      'lip': "'yes' | 'no'", 'heights_json': 'JSON bin heights (u) to try',
      'rate_g_per_h_json': 'JSON {material: g/h} print-rate knob'},
     'The Gridfinity grid of every shelf space of one recorded design (mech-gridfinity-layout) and, given part kinds, '
     'its fill (mech-gridfinity-fill), kept as one ShelvingGridLayout per space (cells, margins, height units, '
     'baseplate tiles, masses, floor verdict, cost) and one ShelvingBinPlacement per bin, keyed by revision.'),
)

SEED_SHELVING_GRIDFINITY_ANALYSES = [dict(
    name=n, domain='shelving', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True,
    is_prior=False, provenance_id='shelving-gridfinity',
    notes='Dustin 2026-11-29: Gridfinity subdividers in the reusable shelves; runs mech by name.')
    for n, ref, p, d in _OPS]
SEED_SHELVING_GRIDFINITY_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]
SHELVING_GRIDFINITY_CLASSES = ('ShelvingGridLayout', 'ShelvingBinPlacement')


def shelving_gridfinity_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from shelving.objects.shelving.ShelvingBinPlacement import ShelvingBinPlacement
    from shelving.objects.shelving.ShelvingGridLayout import ShelvingGridLayout
    return [('AnalysisDefinition', AnalysisDefinition, [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_SHELVING_GRIDFINITY_ANALYSES]),
            ('SolutionDefinition', SolutionDefinition, [dict(r, _converge=('definition', 'contract_json')) for r in SEED_SHELVING_GRIDFINITY_SOLUTIONS]),
            ('ShelvingGridLayout', ShelvingGridLayout, []),
            ('ShelvingBinPlacement', ShelvingBinPlacement, [])]
