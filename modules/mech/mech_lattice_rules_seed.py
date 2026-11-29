"""
@module mech.mech_lattice_rules_seed

pfp-1 (EMBEDDED_PLAN_SET_REVIEW_R1 §4, PRINTED_FURNITURE_PROOF_PLAN §3.3): the printed-lattice process rules as a
runnable solution:

  mech-lattice-print-rules -> mech-run-lattice-print-rules   a lattice profile's walls, ties, lips and webs against
                                                             the nozzle; its overhangs and bridges for a print
                                                             orientation; from ManufacturingLimit rows only

Its own seed file (not mech_analysis_seed, whose selftest counts its analyses); the pairs are appended in
mech_motion_seed.mech_seed_pairs(). No rows: the analysis reads profiles and limits and writes nothing.

@consumers mech.mech_motion_seed (seed pairs), mech.mech_lattice_rules_selftest
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-lattice-print-rules', 'mech.custom.lattice_print_rules:lattice_print_rules',
     {'profile': 'MechExtrusionProfile name (its system_ref names the MechExtrusionSystem row it is built from)',
      'capability': 'ManufacturingCapability name',
      'orientation': "standing (length vertical, printed-Z) | flat (lying on a face, printed-XY; default)",
      'down_face': "flat: the section face on the bed, N | E | S | W (default S)",
      'material': "material scope for the limit rows ('' = unscoped rows only)",
      'wall_nozzle_multiple': 'minimum feature thickness as a multiple of scale:nozzle_diameter (default 2)',
      'wall_nozzle_multiple_basis': "basis of that multiple: knob (default) | cited | measured | derived",
      'step_mm': 'lateral grid of the overhang / bridge scan (default 0.05 mm; rows are 4 columns high)'},
     'Printed-lattice rules for one profile and one capability: every wall, tie, slot lip, slot floor web and core '
     'tube wall of the section against wall_nozzle_multiple x scale:nozzle_diameter (and scale:min_wall); overhangs '
     '(scale:max_overhang_deg) and bridges (dimension:max_bridge_length) of what the section holds for the stated '
     'orientation: standing has none (a prism), lying flat is scanned layer by layer from the geometry tree and each '
     'unsupported region is a bridge, a cantilever or an island. A missing limit is a named gap (undetermined), an '
     'uncited one provisional; a dimension the profile rows lack is not-evaluated, never a pass.'),
)
SEED_LATTICE_RULES_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='pfp-1',
    notes='EMBEDDED_PLAN_SET_REVIEW_R1 pfp-1: limit keys scale:nozzle_diameter, scale:min_wall, '
          'scale:max_overhang_deg, dimension:max_bridge_length (capability rows, dma-3).')
    for n, ref, p, d in _OPS]
SEED_LATTICE_RULES_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def lattice_rules_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_LATTICE_RULES_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_LATTICE_RULES_SOLUTIONS)]
