"""Assess source context with existing mech checks without inferring physics.

An empty conflict list is not acceptance: the current fit checker omits a
failed DOF solve from its conflict conversion. Preserve that refusal directly.
"""
import copy
from types import SimpleNamespace
from .late_support_rows import validate


def assess(bundle):
    from mech.custom.dof_solver import solve_dof
    from mech.custom.fit_checks import check_assembly
    validate(bundle)
    rows = copy.deepcopy(bundle['rows'])
    manager = SimpleNamespace(objectTables={kind: {
        row['name']: SimpleNamespace(**row) for row in records
    } for kind, records in rows.items()})
    assembly = next(iter(manager.objectTables['MechAssembly'].values()))
    dof = solve_dof(assembly, manager)
    conflicts = check_assembly(assembly, manager)
    unassigned_material = [r['name'] for r in rows['PartComponentDefinition']
                           if not r.get('material_ref')]
    unknown_mass = [r['name'] for r in rows['MechPartVariant']
                    if r.get('mass_g', -1) < 0]
    unapproved_collision = [b['instance_ref'] for b in bundle['geometry_bindings']
                             if b.get('collision_approved') is not True]
    blockers = []
    if not dof.get('ok'):
        blockers.append({'kind':'dof-unassessed', 'detail':dof.get('refusal', 'solver refused')})
    if not rows.get('MechJoint'):
        blockers.append({'kind':'joint-definitions-missing', 'detail':'No structural or kinematic interfaces have been assigned.'})
    for kind, names in [('material-unassigned',unassigned_material),
                        ('mass-unknown',unknown_mass),
                        ('collision-representation-unapproved',unapproved_collision)]:
        if names: blockers.append({'kind':kind, 'count':len(names), 'references':names})
    return {'schema':'polari.source-context-physics-readiness.v1',
            'assembly_ref':assembly.name, 'dof_result':dof,
            'existing_fit_conflicts':conflicts, 'blockers':blockers,
            'empty_conflicts_mean_ready':False, 'physics_ready':False,
            'assessment_scope':'Source snapshot readiness only; no solver launch, material default, collision repair or inferred joint.',
            'note':'This source adapter never certifies physics. Passing future metadata checks would still require explicit engine and physical-model validation.'}
