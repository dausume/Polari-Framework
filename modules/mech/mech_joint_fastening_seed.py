"""
@module mech.mech_joint_fastening_seed

cft-2 (CONTACT_AND_FASTENING_PLAN §4): fastening on joints as a runnable solution. No new row classes (the one new
field, MechPartVariant.strength_class, is on an existing class); no seeded property classes on any variant (kit
hardware is unknown, decision K-4).

  mech-joint-fastening -> mech-run-joint-fastening   recommended torque, preload range, the three torque terms, the
                                                     tightening and joint checks with both numbers, the turns and
                                                     one coverage grade; writes MechJoint.preload_json only with
                                                     apply=True

Pairs ride MECH_SEED_PAIRS (mech_motion_seed.mech_seed_pairs), appended after capability_seed_pairs().

@consumers mech.mech_motion_seed (seed pairs), mech.mech_joint_fastening_selftest
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-joint-fastening', 'mech.custom.joint_fastening:joint_fastening',
     {'joint': 'MechJoint name (or give assembly)',
      'assembly': "MechAssembly name: every joint a screw realises ('' when joint is given)",
      'capability': "ManufacturingCapability of the tightening tool; its force-torque limits torque_range (N*m) and "
                    "tightening_factor set the torque window and scatter ('' = uncontrolled torque)",
      'scatter_factor': 'tightening factor alpha_A = F_max/F_min when no tool is named; used only with scatter_basis',
      'scatter_basis': 'where scatter_factor comes from (a citation or a measurement)',
      'torque_nm': "evaluate this torque instead of recommending one ('' = recommend)",
      'shear_load_n': "shear load on the joint for the slip check at minimum preload ('' = none)",
      'tension_load_n': "external tension for the separation and service tension checks ('' = none)",
      'n_interfaces': 'slip planes (default 1)',
      'clamped_condition': "material condition of the clamped part under the head, e.g. printed-Z ('' = unconditioned)",
      'tapped_condition': "material condition of the tapped part ('' = unconditioned)",
      'k_tau': 'share of thread torsion in the shank while tightening (1 = wrench on, VDI 2230 R8)',
      'apply': 'true writes {torque_nm, clamp_n, clamp_n_min, basis, grade} into MechJoint.preload_json'},
     'Fastening on a joint: from the joint rows, its screw, clamped and tapped parts, friction rows, core material '
     'strengths, the screw property class (or the lowest its standard allows) and the tool capability, the largest '
     'torque at which screw tension while tightening, thread stripping and crushing under the head all pass; the '
     'preload range, torque terms, slip and separation at minimum preload, turns, and one coverage grade with every '
     'provisional or missing input named. Nothing is defaulted.'),
)
SEED_JOINT_FASTENING_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='cft-2', notes='CONTACT_AND_FASTENING_PLAN cft-2: wraps mech.custom.fastening; property classes '
                                 'in mech.custom.fastener_classes.') for n, ref, p, d in _OPS]
SEED_JOINT_FASTENING_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _OPS]


def joint_fastening_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_JOINT_FASTENING_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_JOINT_FASTENING_SOLUTIONS)]
