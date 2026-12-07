"""
@module mech.mech_gridfinity_seed

Gridfinity in shelf spaces (Dustin 2026-11-29: shelves are defined reusably "and within those shelves we would likely
embed gridfinity subdividers for the specific parts") as runnable solutions:

  mech-gridfinity-part -> mech-run-gridfinity-part      one generated bin / baseplate variant (custom/families/gridfinity)
  mech-gridfinity-layout -> mech-run-gridfinity-layout  cells, margins, padding, height units, print tiles, plate mass
                                                        for one floor (custom/gridfinity_layout)
  mech-gridfinity-fill -> mech-run-gridfinity-fill      bins for a list of parts, packed on that grid, mass against the
                                                        floor, printed mass / cost / hours through mech-bom-cost

Rows seeded here: the DimensionSource row the cited table needs beyond the held
gridfinity-rebuilt:standard.scad, and the two generated families (gridfinity-bin-gen, gridfinity-baseplate-gen) whose
dimension_table_json is the cited table. The pairs are appended to the existing entries in
mech_motion_seed.mech_seed_pairs() (no new class entry).

@consumers mech.mech_motion_seed (seed pairs), mech.mech_gridfinity_selftest, shelving (by analysis name)
"""
import json

from mech.mech_analysis_seed import _solution

_LAYOUT_PARAMS = {
    'assembly': 'MechAssembly name of a cubby or shelf unit (its interior is read from the generated geometry)',
    'space': 'shelf space index for a shelf unit (default 0)',
    'mode': "'auto' (default: well if the interior has a floor well) | 'well' | 'flat'",
    'floor_json': 'JSON {size_mm: [X, Y], clear_height_mm, opening_height_mm} instead of an assembly',
    'capability': 'ManufacturingCapability the baseplate is printed on (mech-part-feasibility)',
    'material': "printed material (default 'pla')",
    'fit_clearance_mm': 'EXTRA allowance each side between the plate and the floor walls (uncited knob; default 0 = no extra allowance beyond the standard\'s own bin-to-plate clearance, which the result reports)',
    'pad': "'fill' (default: solid edge padding fills the leftover) | 'none'",
    'lip': "'yes' (default: bins with the stacking lip) | 'no'",
}
_OPS = (
    ('mech-gridfinity-part', 'mech.custom.families.gridfinity:gridfinity_part',
     {'kind': "'bin' | 'baseplate'", 'nx': 'cells along x', 'ny': 'cells along y', 'u': 'bin height units',
      'wall_mm': 'bin wall (default 0.95, S2)', 'dividers_x': 'dividers across x', 'dividers_y': 'dividers across y',
      'lip': "'yes' | 'no'", 'magnets': "'no' | 'yes' (6.5 x 2.4 holes)", 'pad_json': 'baseplate JSON [x-, x+, y-, '
                                                                                     'y+] padding mm',
      'rounded_corners': 'baseplate rounded outer corners (4 whole; tiles fewer)', 'material': "default 'pla'"},
     'One generated Gridfinity bin or baseplate from the cited dimensions (gridfinity-rebuilt-openscad 910e22d, MIT, '
     'fetched 2026-11-29; generated from scratch, no design file copied): a MechPartVariant with its closed-form volume (exact '
     'chamfer stack, offset-arc corners), mass from the core density, bounding box and the bin pocket sizes.'),
    ('mech-gridfinity-layout', 'mech.custom.gridfinity_layout:gridfinity_layout', _LAYOUT_PARAMS,
     'A Gridfinity grid in one floor (a cubby, a shelf space or a given rectangle): cells that fit, the leftover and '
     'padding per side, height units under the clear height and through the entry opening (both checks), whether the '
     'baseplate prints in one piece on the capability or the fewest tiles that do (mech-part-feasibility), and the '
     'baseplate mass. A floor well (the three-way cubby) and a flat floor are handled explicitly.'),
    ('mech-gridfinity-fill', 'mech.custom.gridfinity_layout:gridfinity_fill',
     dict(_LAYOUT_PARAMS, layout_json='JSON of a mech-gridfinity-layout result (else the layout parameters are used)',
          parts_json='JSON [{name, l_mm, w_mm, h_mm, count, mass_g, upright_only, bulk, packing_fraction}] (inputs)',
          profile='AccessProfile for mech-bom-cost (default dustin)',
          heights_json='JSON list of bin heights (u) to try (default 3, 6, 9, 12 up to the layout)',
          rate_g_per_h_json='JSON {material: g/h} print-rate knob for mech-bom-cost',
          panel='floor panel to check (default: found under the plate)',
          safety_factor='floor check knob (default 2.0)', deflection_ratio='floor check knob (default 200)'),
     'Bins for a list of parts on a Gridfinity layout: per part kind a standard bin size (cells and height units, '
     'items per pocket by mech-stowage-count), pairs of small kinds sharing a divided bin, row packing on the grid '
     '(a feasible layout, not an optimum), what did not fit, the total mass (parts + bins + plate) against the floor '
     'panel (mech-panel-load-check), and the printed mass, raw material cost and print hours of the Gridfinity parts '
     '(mech-bom-cost on the set written as one assembly).'),
)
SEED_GRIDFINITY_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='gridfinity',
    notes='Dustin 2026-11-29: Gridfinity subdividers inside the reusable shelves (GRIDFINITY_IN_SHELVES_R1).')
    for n, ref, p, d in _OPS]
SEED_GRIDFINITY_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def gridfinity_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from mech.mech_catalog_basis import DimensionSource, MechPartFamily
    from mech.custom.families.gridfinity import SOURCES, family_rows
    return [('AnalysisDefinition', AnalysisDefinition, SEED_GRIDFINITY_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_GRIDFINITY_SOLUTIONS),
            ('DimensionSource', DimensionSource, [dict(s) for s in SOURCES]),
            ('MechPartFamily', MechPartFamily, family_rows())]
