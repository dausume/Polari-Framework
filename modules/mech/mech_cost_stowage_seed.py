"""
@module mech.mech_cost_stowage_seed

Cost, stowage and the floor panel (Dustin 2026-11-29: "we should be able to calculate the BOM cost as well (in terms
of raw materials cost, not energy and time for manufacturing things ourselves)"; "give examples of what kind of
parts and how many would be placable in particular cubby's"; "we will need to do a load check of the floor panel";
"we can try different materials for that as well ... start with making it feasible with as many 3D printed parts
first"; "find key structural areas that can be replaced ... keeping non-critical parts printed"; "estimating the
printer-time costs as a separate time unit accounting") as runnable solutions:

  mech-bom-cost -> mech-run-bom-cost                         raw material cost of an assembly (custom/bom_cost), with
                                                             the print-time account beside it (never in the money)
  mech-stowage-count -> mech-run-stowage-count               how many of one item fit (custom/stowage), floor checked
  mech-panel-load-check -> mech-run-panel-load-check         one panel under a load (custom/panel_load)
  mech-panel-option-study -> mech-run-panel-option-study     the panel over printed and non-printed options, ranked
  mech-panel-hybrid-ladder -> mech-run-panel-hybrid-ladder   swap only the governing element, step by step

Its own seed file (mech_analysis_seed's selftest counts its analyses); the pairs are appended in
mech_motion_seed.mech_seed_pairs(). No rows are seeded here: the price rows are supplychain's
(supplychain.mech_parts_sourcing_seed), read by class name.

@consumers mech.mech_motion_seed (seed pairs), mech.mech_bom_cost_selftest, mech.mech_stowage_selftest,
mech.mech_panel_load_selftest
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-bom-cost', 'mech.custom.bom_cost:bom_cost',
     {'assembly': 'MechAssembly name',
      'profile': 'AccessProfile name for the manufacturing report (e.g. dustin)',
      'currency': 'only use prices in this currency (default: any; mixed currencies are reported per currency)',
      'infill_fraction': 'fraction of the solid mass actually printed (knob, default 1.0 = solid upper bound)',
      'waste_fraction': 'extra feedstock lost as a fraction (knob, default 0)',
      'feedstock_form': "the item_ref prefix of the feedstock price rows (default 'filament')",
      'capability': 'ManufacturingCapability for the print-time rate (default: each line\'s now capability)',
      'rate_g_per_h_json': 'JSON {material: g/h}: stated average deposition rates (knob) where no row holds one'},
     'The raw material cost of one assembly: every printed line priced as mass x feedstock price per kg (the mass is '
     'solid volume x density: an upper bound on filament), every bought line as count x unit price from its pack '
     'price, totals as consumed and as purchased in whole spools / packs, part volumes, every unpriced line a named '
     'gap, graded, the citations with dates. Energy, machine time and labour are excluded. A separate print-time '
     'account (hours = mass / average deposition rate) is reported beside it and never added to the money.'),
    ('mech-stowage-count', 'mech.custom.stowage:stowage_count',
     {'assembly': 'MechAssembly name of a cubby or shelf-unit (its interior is read from the generated geometry)',
      'item_json': 'JSON {name, l_mm, w_mm, h_mm, mass_g, upright_only}',
      'interior_json': 'JSON {size_mm: [X, Y, Z], opening_mm: [w, h]} instead of an assembly',
      'panel': "the floor panel checked (default 'bottom')",
      'safety_factor': 'floor check safety factor (knob, default 2.0)',
      'deflection_ratio': 'floor deflection limit span / ratio (knob, default 200)'},
     'How many of one item box fit in the clear interior by axis-aligned grid packing in the best single orientation '
     '(a lower bound: mixed orientations are not tried), whether it passes the entry opening, layers, total mass, '
     'and the floor panel check at that mass with the safe count capped at its allowable load.'),
    ('mech-panel-load-check', 'mech.custom.panel_load:panel_load_check',
     {'assembly': 'MechAssembly name (cubby or shelf-unit)',
      'panel': "panel occurrence: 'bottom' (default), 'top', a shelf tile occurrence, or 'governing' (every load-bearing panel checked, the lowest allowable reported)",
      'load_kg': 'uniformly distributed load (kg)', 'point_kg': 'point load at the centre (kg)',
      'material': 'override the panel material', 'condition': 'override its condition (printed polymers: printed-XY)',
      'thickness_mm': 'override the thickness', 'supports': "'' (as generated) | 'four-edge'",
      'span_mm': 'override the clear span (mm)', 'ribs_json': 'JSON {count, width_mm, height_mm}',
      'joist_json': 'JSON {width_mm, height_mm, length_mm}', 'safety_factor': 'knob, default 2.0',
      'deflection_ratio': 'knob, default 200', 'include_self_weight': "'yes' to add the panel's own weight"},
     'One panel under a load, supported as the generated geometry and joints show (a one-way strip between two '
     'supported edges unless four are): closed-form deflection and bending stress against the core material in its '
     'printed condition, edge draw-in from the slot, bearing on the slot lip or rail top, screw reactions, the '
     'supporting rails\' sag; the allowable uniform load and the governing check; creep named (not rated).'),
    ('mech-panel-option-study', 'mech.custom.panel_load:panel_option_study',
     {'assembly': 'MechAssembly name', 'panel': "panel occurrence (default 'bottom')",
      'masses_kg_json': 'JSON list of loads (kg) at which each option\'s sag is reported',
      'options_json': 'JSON list of options (default: the generated tier 1 / tier 2 list)',
      'safety_factor': 'knob, default 2.0', 'deflection_ratio': 'knob, default 200',
      'capability': 'ManufacturingCapability for the printed-hours rate (its rate:deposition_rate_g_per_h)',
      'rate_g_per_h_json': 'JSON {material: g/h} (knob) where no device rate is held; else the stated default 8 g/h'},
     'The panel check over a list of options ranked by allowable load, every result kept, in two tiers: all printed '
     '(polymers with held values, thicknesses the slot takes, ribs, an added joist, four-edge support with the '
     'geometry change it needs) and not printed (sheet materials with held values); per option the governing check, '
     'sag at the given masses, panel mass, grade, gaps and feedstock cost where priced.'),
    ('mech-panel-hybrid-ladder', 'mech.custom.panel_load:hybrid_ladder',
     {'assembly': 'MechAssembly name', 'panel': "the floor panel (default 'bottom')",
      'capability': 'ManufacturingCapability the rails are printed on (for mech-beam-strategy-study)',
      'start_json': 'JSON panel state to start from (a tier 1 design change: material, thickness_mm, ribs, joist, '
                    'supports, span_mm, change)',
      'max_steps': 'steps (default 4)', 'min_gain': 'stop below this relative gain (knob, default 0.05)',
      'safety_factor': 'knob, default 2.0', 'deflection_ratio': 'knob, default 200',
      'rate_g_per_h': 'average deposition rate for printed hours per step (knob; the frame material)',
      'rate_g_per_h_json': 'JSON {material: g/h} (knob); without a device rate or knob the stated default 8 g/h'},
     'The floor load path (panel -> rails -> corner joints): the governing element, then only that element replaced '
     'by the strongest non-printed alternative the model holds (a sheet panel; a rail strategy of '
     'mech-beam-strategy-study with bought parts), repeated; each step keeps the allowable load, governing element, '
     'printed and non-printed masses and counts, printed feedstock cost and printed hours where held.'),
)
SEED_COST_STOWAGE_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='cost-stowage',
    notes='Dustin 2026-11-29: BOM raw material cost, stowage counts, floor panel load check, panel options, hybrid '
          'ladder, print-time account (CUBBY_COST_AND_STOWAGE_R1).')
    for n, ref, p, d in _OPS]
SEED_COST_STOWAGE_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def cost_stowage_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_COST_STOWAGE_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_COST_STOWAGE_SOLUTIONS)]
