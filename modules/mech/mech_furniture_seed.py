"""
@module mech.mech_furniture_seed

pfp-1b (EMBEDDED_PLAN_SET_REVIEW_R1 §4): the parametric assembly generator as a runnable solution:

  mech-parametric-assembly -> mech-run-parametric-assembly   a named generator (custom/parametric_assembly
                                                             GENERATORS; first: 'open-frame', custom/furniture_frames)
                                                             writes MechAssembly + MechPartInstance + MechJoint rows

The furniture families (panel, shelf-bracket) are parametric_parts recipes; they need no catalogue rows (they reach
the catalogue through mech-part-from-source, as every recipe does). The new assembly kinds (cubby, shelf_unit,
cabinet) are in objects/assembly/_shared.ASSEMBLY_KINDS.

Its own seed file (not mech_analysis_seed, whose selftest counts its analyses); the pairs are appended in
mech_motion_seed.mech_seed_pairs().
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-parametric-assembly', 'mech.custom.parametric_assembly:parametric_assembly',
     {'generator': "generator key ('open-frame')",
      'parameters_json': 'JSON object of the generator parameters (merged under the keyword parameters)',
      'width_mm': 'open-frame: outer width along x (mm)',
      'depth_mm': 'open-frame: outer depth along y (mm)',
      'height_mm': 'open-frame: outer height along z (mm)',
      'profile_mm': 'open-frame: square profile size P (30 -> profile 30-4 + cube 3030; 20 -> 20x20-4 + cube 2020)',
      'kind': "ASSEMBLY_KINDS value ('frame' default; cubby, shelf_unit, cabinet ...; unknown -> generic)",
      'beam_material': "core material of the beams ('' = the beam row default, aluminium-6060)",
      'cube_variant': "an existing MechPartVariant to use as the corner cube ('' = tslot-corner-cube:<configuration>)",
      'corner': "open-frame: 'two-way' (default, tslot-corner-cube) | 'three-way' (tslot-corner-cube-3way: a screw and "
                "a key on all three mating faces) | 'bracket' (posts full height, rails butting into them, one L "
                "bracket per rail end screwed into T-nuts; custom/frame_brackets)",
      'bracket_variant': "open-frame corner='bracket': a bracket MechPartVariant ('' = a catalogue bracket that fits, "
                         "else the corner-bracket recipe)",
      'tnut_variant': "open-frame corner='bracket': a T-nut MechPartVariant ('' = the best fitting catalogue row)",
      'screws_per_leg': "open-frame corner='bracket': 2 (default) or 1",
      'bracket_tab_mm': "open-frame corner='bracket': slot tab depth per bracket leg (0 = none)",
      'bracket_material': "open-frame corner='bracket': core material of the printed bracket ('pla')",
      'screw_family': "open-frame corner='bracket': the flat-seat screw family, 'iso7380-1' (default), 'iso4762' or "
                      "'iso4017'; each is its own assembly, so the approaches can be compared"},
     'A parametric assembly from a small parameter set: the generator obtains its parts through '
     'mech-part-from-source and writes one MechAssembly with its MechPartInstance and MechJoint rows. The name is a '
     'hash of the parameters: changed parameters give a new assembly; earlier rows are never edited. open-frame: 12 '
     'beams (L = outer - 2P), 8 corner cubes, the cube screws and keys derived from the cube features; a beam end on a '
     'cube face with no screw hole or key is written as an invalid joint naming the face.'),
)
SEED_FURNITURE_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='pfp-1b',
    notes='EMBEDDED_PLAN_SET_REVIEW_R1 pfp-1b: ParametricAssembly.write_rows (library_rows._put, schedule_persist); '
          'parts via part_source.part_from_source.')
    for n, ref, p, d in _OPS]
SEED_FURNITURE_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def furniture_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_FURNITURE_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_FURNITURE_SOLUTIONS)]
