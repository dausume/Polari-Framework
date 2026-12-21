"""
@module mech.mech_reactions_seed

cft-4 (CONTACT_AND_FASTENING_PLAN §4, level C1): joint reactions by rigid-body equilibrium as a runnable solution:

  mech-assembly-reactions -> mech-run-assembly-reactions   force and moment each joint carries in the stored pose,
                                                           or a refusal naming the redundancy / the free motion

Its own seed file (not mech_analysis_seed, whose selftest counts its analyses); the pairs are appended in
mech_motion_seed.mech_seed_pairs().
"""
import json

from mech.mech_analysis_seed import _solution

_OPS = (
    ('mech-assembly-reactions', 'mech.custom.reactions:assembly_reactions',
     {'assembly': 'MechAssembly name (solved in its stored pose; the ground instance is fixed)',
      'load_case': "MechLoadCase name ('' = weight only); each load's point_json needs frame 'instance' or 'assembly'",
      'gravity_direction': "unit vector in assembly axes, e.g. [0, 0, -1] ('' = the assembly's parameters_json "
                           "gravity_direction; required when neither gives it and a weight or mass load applies)",
      'g_m_s2': "gravity magnitude ('' = parameters_json g_m_s2, else standard 9.80665)",
      'self_weight': 'true (default) applies each body weight m*g at its centre of mass; false omits it',
      'com_json': '{instance: [x, y, z] mm in the part frame}: the centre of mass per body (the rows hold none yet)',
      'joint_frames_json': '{joint: {origin_mm, z, x?}} in assembly axes: overrides the frame from the joint '
                           'features; x is needed for a joint not symmetric in its x and y axes',
      'stiffness_json': "cft-8: {instance: {members: [{from_mm, to_mm, E_MPa, G_MPa, A_mm2, Iy_mm4, Iz_mm4, J_mm4, "
                        "y_dir?}], weight?: 'com'|'members', basis} | 'rigid'} for every free body ('' = none): a "
                        "redundant support set is then shared by the frame solver instead of refused",
      'supports_json': "cft-8b: [{name, instance, point_mm (part frame), transmits: ['tx', ...], z?, x?, basis}] "
                       "('' = none): the floor (or any outside support) holds these points on the axes stated, "
                       "and the assembly's stored ground instance becomes a free body",
      'rest_as_contact': "cft-8b: true lets a joint whose limits_json says rest also carry its free normal (tz) as "
                         "a contact, compression only (a tension is reported as lift-off); false (default) leaves "
                         "it free"},
     'Joint reactions (C1) by rigid-body equilibrium of every non-ground body under gravity and the load case. '
     'Unknowns are the components each joint transmits (the complement of its free axes, as dof_solver reads '
     'them). Determinate: the force and moment per joint in assembly axes and split in the joint frame (axial, '
     'shear, torsion, bending), with a residual check. Redundant: refused with the degree and the joints, unless '
     'stiffness_json gives a stiffness model of every free body; then the frame solver (cft-8, materialsScience) '
     'shares the reactions, after its proofs pass (joints that share load through rigid parts only are flagged not '
     'unique and given as a group resultant; member forces are reported). cft-8b: supports_json stands the '
     'assembly on outside supports (the floor); a load point_json with "to" is uniform along that line; '
     'rest_as_contact. Mechanism: refused naming the free motion. Friction-held axes are '
     'reported as the moment friction must carry. Read-only.'),
)
SEED_REACTIONS_ANALYSES = [dict(
    name=n, domain='mech', callable_ref=ref, description=d, params_json=json.dumps(p), enabled=True, is_prior=False,
    provenance_id='cft-4', notes='CONTACT_AND_FASTENING_PLAN cft-4: reuses dof_solver.joint_constraints; numpy SVD. '
                                 'cft-8 adds stiffness_json (materialsScience.engines.frame_engine); cft-8b '
                                 'supports_json, rest_as_contact, line loads.',
    _converge=('callable_ref', 'description', 'params_json', 'notes'))
    for n, ref, p, d in _OPS]
#: cft-8 (and cft-8b) added inputs, so an existing row must follow the code (the graph passes inputs by name).
SEED_REACTIONS_SOLUTIONS = [dict(_solution(n, p, d), _converge=('definition', 'contract_json')) for n, _, p, d in _OPS]


def reactions_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('AnalysisDefinition', AnalysisDefinition, SEED_REACTIONS_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_REACTIONS_SOLUTIONS)]
