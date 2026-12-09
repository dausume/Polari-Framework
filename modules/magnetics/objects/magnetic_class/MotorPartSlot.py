"""
@module magnetics.objects.magnetic_class.MotorPartSlot
Row class MotorPartSlot of the magnetics module: one class per file (design §7). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorPartSlot(treeObject):
    """A part of a motor and what material it needs (arc mcl): allowed ordering / coercivity / conduction
    classes, the ACTIVE ROLES it performs (composition.custom.part_roles names: their property checks are
    reused), and the MotorKindDefinition names it occurs in ('*' = all kinds)."""

    @treeObjectInit
    def __init__(self, name='', display_name='', allowed_ordering_json='[]', allowed_coercivity_json='[]',
                 allowed_conduction_json='[]', required_effects_json='[]',
                 active_roles_json='[]', motor_kinds_json='["*"]', description='',
                 is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.allowed_ordering_json = allowed_ordering_json
        self.allowed_coercivity_json = allowed_coercivity_json
        self.allowed_conduction_json = allowed_conduction_json
        #: any-of: the material must show at least one of these functional effects (sensor, magnetostrictive)
        self.required_effects_json = required_effects_json
        self.active_roles_json = active_roles_json
        self.motor_kinds_json = motor_kinds_json
        self.description = description
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
