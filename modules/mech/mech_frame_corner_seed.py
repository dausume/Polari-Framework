"""
@module mech.mech_frame_corner_seed

Bracket corner (EMBEDDED_PLAN_SET_REVIEW_R1 §8; Dustin 2026-11-28: build the box-frame corner two ways, the three-way
corner cube and brackets, "so we have two structural options"):

  mech-frame-corner-comparison -> mech-run-frame-corner-comparison   the three-way-cube frame and the bracket frame
                                                                     for one parameter set, side by side (facts, no
                                                                     score); custom/frame_corner_compare

The bracket frame itself is the open-frame generator with corner='bracket' (mech-parametric-assembly, seeded in
mech_furniture_seed); the bracket part is the parametric_parts recipe 'corner-bracket', reached through
mech-part-from-source, so no catalogue rows are seeded here.

Its own seed file (not mech_analysis_seed, whose selftest counts its analyses); the pairs are appended in
mech_motion_seed.mech_seed_pairs().
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-frame-corner-comparison', 'mech.custom.frame_corner_compare:frame_corner_comparison',
     {'width_mm': 'outer width along x (mm)', 'depth_mm': 'outer depth along y (mm)',
      'height_mm': 'outer height along z (mm)', 'profile_mm': 'square profile size P (30 or 20)',
      'kind': "ASSEMBLY_KINDS value ('frame' default)", 'beam_material': "core material of the beams ('' = default)",
      'tnut_variant': "bracket frame: a T-nut MechPartVariant to use ('' = the best fitting catalogue row, if any)",
      'screws_per_leg': 'bracket frame: 2 (default) or 1 screw per bracket leg',
      'bracket_tab_mm': 'bracket frame: slot tab depth on each bracket leg (0 = no tab)',
      'bracket_material': "bracket frame: core material of the printed bracket ('pla' default)"},
     'The two box-frame corner options for one parameter set, side by side: the open frame with three-way corner '
     'cubes and with corner brackets, each built through mech-parametric-assembly (or read back when it already '
     'exists) and counted by mech-assembly-dof. Per option: parts by kind, fasteners, total mass with every unknown '
     'mass named, beam lengths, mobility, bodies not connected to the ground, invalid joints, friction-held joints, '
     'printed versus bought parts. Facts only: no score and no winner.'),
)
SEED_FRAME_CORNER_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='bracket-corner',
    notes='EMBEDDED_PLAN_SET_REVIEW_R1 §8 bracket corner: reads MechAssembly / MechPartInstance / MechJoint rows; '
          'writes only through open_frame (ParametricAssembly.write_rows).')
    for n, ref, p, d in _OPS]
SEED_FRAME_CORNER_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def frame_corner_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_FRAME_CORNER_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_FRAME_CORNER_SOLUTIONS)]
