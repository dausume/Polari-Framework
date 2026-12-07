"""
@module mech.mech_beam_split_seed

agg-0 (EMBEDDED_PLAN_SET_REVIEW_R1 R-13, §4; PART_AGGREGATION_PLAN §3.1): the beam split as a runnable solution:

  mech-beam-split -> mech-run-beam-split   a straight MechExtrusionBeam too long for a capability -> piece beams,
                                           their variants (mech-part-from-source), one PartComponentDefinition per
                                           piece, the aggregate CompositionNode with one splice InterfaceDefinition
                                           per joint, and the logical MechPartInstance whose component_ref is the node

Its own seed file (not mech_analysis_seed, whose selftest counts its analyses); the pairs are appended in
mech_motion_seed.mech_seed_pairs(). No rows are seeded: the analysis writes them (keyed by revision).

@consumers mech.mech_motion_seed (seed pairs), mech.mech_beam_split_selftest
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-beam-split', 'mech.custom.beam_split:beam_split',
     {'beam': 'MechExtrusionBeam name (profile segments only)',
      'capability': 'ManufacturingCapability name (its limits are read through mech-part-feasibility)',
      'material': "core material of the pieces ('' = the beam row's material_ref)",
      'max_piece_length_mm': 'a stated maximum piece length (mm; 0 = none: the capability and its envelope decide)',
      'forbidden_json': 'JSON list of [from_mm, to_mm] open intervals along the beam where no joint may sit',
      'assembly': "MechAssembly the logical instance belongs to ('' allowed)",
      'instance': "an existing MechPartInstance to re-point at the aggregate node ('' = write <beam>@r<rev>)",
      'wall_nozzle_multiple': 'passed to mech-part-feasibility (default 2)',
      'orientation_mode': "combined (default: each orientation judged for envelope AND print rules) | envelope-only (the v1 envelope check, print rules NOT applied, labelled in the result)"},
     'Split a straight beam into the fewest equal printable pieces (ceil(L / M), M = the smallest of the stated '
     'maximum, the capability\'s dimension:max_piece_length and the longest piece that fits its envelope); joints in a '
     'forbidden interval move to the nearest allowed position that keeps every piece <= M (refused when none '
     'exists). Writes the piece beams and variants, and the aggregate part as a CompositionNode whose members are the '
     'pieces and whose InterfaceDefinitions are the splices (kind unspecified until agg-1); the logical '
     'MechPartInstance points at the node through component_ref. Each piece is re-checked with '
     'mech-part-feasibility. A beam that already fits returns one piece and no node. Revisioned: a changed input '
     'writes new rows and never edits earlier ones.'),
)
SEED_BEAM_SPLIT_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='agg-0',
    notes='EMBEDDED_PLAN_SET_REVIEW_R1 agg-0 / R-13: composition CompositionNode + InterfaceDefinition rows; '
          'pieces through extrusion_rows and part_source; feasibility through part_feasibility.')
    for n, ref, p, d in _OPS]
SEED_BEAM_SPLIT_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def beam_split_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_BEAM_SPLIT_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_BEAM_SPLIT_SOLUTIONS)]
