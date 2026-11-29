"""
@module mech.mech_access_seed

dma-6 (DATA_MODEL_ALIGNMENT_PLAN §1a "Tool access is per user", EMBEDDED_PLAN_SET_REVIEW_R1 R-9, R-10, R-17): the
access row classes with NO rows (mech seeds no people, no venues and no machines; the sample profiles live in the
optional module shopprofiles, the Voron machines in voron), and the profile layer of feasibility as a runnable
solution:

  mech-part-feasibility-for-profile -> mech-run-part-feasibility-for-profile
      for one part and one AccessProfile: every capability the profile can reach, judged by mech-part-feasibility
      (unchanged), grouped into the scenarios now / after-sign-offs / once-built / after-buying / after-making-tools,
      with the best answer per scenario (fewest pieces) and the capability that gives it, by the profile's route
      policy

Pairs ride MECH_SEED_PAIRS (mech_motion_seed.mech_seed_pairs) through access_seed_pairs().

@consumers mech.mech_motion_seed (seed pairs), mech.mech_access_selftest, shopprofiles.shopprofiles_selftest
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-part-feasibility-for-profile', 'mech.custom.profile_feasibility:part_feasibility_for_profile',
     {'variant': 'MechPartVariant name',
      'profile': 'AccessProfile name (its ToolAccess rows are the tools it can reach)',
      'material': "core material name the part is made of ('' = not named: the material check is a named gap)",
      'process': "only capabilities of this process, e.g. fdm-print ('' = every process)",
      'wall_nozzle_multiple': 'minimum wall as a multiple of scale:nozzle_diameter (default 2)',
      'orientation_mode': "combined (default: each orientation judged for envelope AND print rules) | envelope-only (the v1 envelope check, print rules NOT applied, labelled in the result)"},
     'Can this profile make this part, and in how many pieces, per scenario: now (ready owned tools and makerspace '
     'tools whose sign-offs are held), after sign-offs (each sign-off named), once built (owned kits not yet '
     'assembled), after buying, after making tools. Each capability is judged by mech-part-feasibility; when a part '
     'does not fit and the tool states no maximum piece length, the longest piece of the part\'s cross-section that '
     'fits the envelope is used (derived, shown). The best answer per scenario is the fewest pieces, then the fewest '
     'unlock steps, then the profile\'s route policy. Refuses naming the knob when no capability rows are loaded.'),
)
SEED_ACCESS_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='dma-6', notes='Tool access per profile (DATA_MODEL_ALIGNMENT_PLAN §1a).') for n, ref, p, d in _OPS]
SEED_ACCESS_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]

#: No AccessProfile / ToolAccess seeds in mech (R-9, R-17): profiles are sample data in shopprofiles.
SEED_ACCESS_PROFILES = []
SEED_TOOL_ACCESS = []


def access_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from mech.mech_access_basis import AccessProfile, ToolAccess
    return [('AccessProfile', AccessProfile, SEED_ACCESS_PROFILES),
            ('ToolAccess', ToolAccess, SEED_TOOL_ACCESS),
            ('AnalysisDefinition', AnalysisDefinition, SEED_ACCESS_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_ACCESS_SOLUTIONS)]
