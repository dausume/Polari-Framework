"""
@module mech.mech_shelving_seed

The test shelving (EMBEDDED_PLAN_SET_REVIEW_R1 §4: agg-1, pfp-2, pfp-3; Dustin 2026-11-28 "building out the test
shelving") as runnable solutions:

  mech-beam-splice -> mech-run-beam-splice                       agg-1: a core stud or splice plate on one profile:
                                                                 k_theta from the joint model, its checks, the
                                                                 spliced deflection, the placement rule, the FEM note
  mech-manufacturing-report -> mech-run-manufacturing-report     pfp-2: every part of an assembly with its source,
                                                                 material, route, feasibility under an access profile
                                                                 per scenario, pieces, mass; totals; gaps by name
  mech-shelf-unit-check -> mech-run-shelf-unit-check             pfp-3: the shelf unit's beams, posts, splices and
                                                                 joints under the ruled load, kept as MechBeamStudy /
                                                                 MechBeamStrategyResult rows

The cubby and the shelf unit themselves are generators of mech-parametric-assembly ('cubby', 'shelf-unit';
custom/furniture_units), registered in parametric_assembly.GENERATORS. mech-beam-split and mech-beam-strategy-study
gained optional splice parameters (their seeds are unchanged; a no-code call passes the new names as parameters).

Its own seed file (not mech_analysis_seed, whose selftest counts its analyses); the pairs are appended in
mech_motion_seed.mech_seed_pairs(). No rows are seeded: the analyses write them.

@consumers mech.mech_motion_seed (seed pairs), mech.mech_splice_selftest, mech.mech_cubby_selftest,
mech.mech_shelf_selftest
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-beam-splice', 'mech.custom.beam_splice:splice_check',
     {'kind': "'core-stud' | 'splice-plate'",
      'profile': 'MechExtrusionProfile name of the beam',
      'material': 'core material of the beam',
      'condition': "its material condition (printed-XY lying, printed-Z standing)",
      'span_mm': 'simply supported span (mm)',
      'load_kg': 'total load (kg) | load_n (N)',
      'load_n': 'total load (N), instead of load_kg',
      'load_kind': "udl (default) | point-mid",
      'joints_json': 'JSON list of splice positions along the span (mm)',
      'up_face': "the profile face on top in bending: 'N' (default) or 'E' (the beam turned a quarter)",
      'knobs_json': 'JSON object of splice knobs (beam_splice.SPLICE_KNOBS)',
      'allow_middle_fifth': 'a reason, to allow a splice inside the middle fifth (recorded); empty = refused'},
     'A beam splice as a parametric part with stated geometry and its joint model: the core stud (threaded rod in '
     'the tapped core bores: a tension tie under the compression contact, k_theta = E A_s z^2 / L_e, an upper '
     'bound) or the splice plate (screws into T-nuts in a slotted face: F = M / d, V = F / n, k_theta from plate '
     'stretch and slip, the no-slip bound when no slip modulus is held). Refused on a profile it cannot be fastened '
     'to, and inside the middle fifth of the span unless an override reason is given. Reports why no FEM run of a '
     'plated splice is made.'),
    ('mech-manufacturing-report', 'mech.custom.manufacturing_report:manufacturing_report',
     {'assembly': 'MechAssembly name',
      'profile': 'AccessProfile name (e.g. dustin, starter-voron-0.2)',
      'scenarios': "comma list of scenarios to show (default 'now,after-sign-offs,once-built')"},
     'The manufacturing report of one assembly under one access profile: every part (aggregate parts expanded to '
     'their pieces and splice hardware) with its source, material, route (print orientation and machine, or '
     'procure), feasibility and piece count per scenario, and mass; totals; printed versus bought counts; fasteners '
     'by size; every gap by name.'),
    ('mech-shelf-unit-check', 'mech.custom.shelf_checks:shelf_unit_check',
     {'assembly': 'MechAssembly name of a shelf-unit assembly (mech-parametric-assembly generator shelf-unit)',
      'load_kg_per_beam': 'design load per shelf beam (kg), uniform over its span; the ruling is 10',
      'load_basis': 'where the load comes from',
      'deflection_ratio': 'deflection limit = span / ratio (knob, default 200)',
      'post_k': 'effective length factor K of the posts (knob, default 2.0: sway, pinned at the floor)'},
     'The shelf unit under its stated load: every shelf beam (deflection and stress with its real splice, against '
     '5 w L^4 / (384 E I_eff)), the posts (axial load by the stated tributary distribution, Euler buckling with the '
     'stated K, the splice in compression), the joint loads fed to the fastening checks where inputs exist, and the '
     'long-term creep line on every printed member. Kept as MechBeamStudy + MechBeamStrategyResult rows.'),
)
SEED_SHELVING_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='test-shelving',
    notes='EMBEDDED_PLAN_SET_REVIEW_R1 agg-1 / pfp-2 / pfp-3 (Dustin 2026-11-28: 10 kg per beam; four-slot posts '
          'standing, two-slot flat rails lying; splices out of the middle fifth; both corner options).')
    for n, ref, p, d in _OPS]
SEED_SHELVING_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def shelving_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_SHELVING_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_SHELVING_SOLUTIONS)]
