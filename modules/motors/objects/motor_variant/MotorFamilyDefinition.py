"""
@module motors.objects.motor_variant.MotorFamilyDefinition

Row class MotorFamilyDefinition of the motors module, one class per file (Dustin 2026-12-17: "we should make
different constraint defined motor families"). The class docstring is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MotorFamilyDefinition(treeObject):
    """A CONSTRAINT-DEFINED FAMILY OF DESIGNED MOTORS: one hard winding temperature limit plus the materials the
    family may and may not use. A design belongs to a family only when every material in its coil stack (former,
    potting) has a CITED service limit at or above the family's winding limit; a material with no cited limit is
    unknown and the design is refused for that family (unknown stays unknown). Families never replace each other:
    the extreme-budget PLA / 50 C family stays beside the hotter ones."""

    @treeObjectInit
    def __init__(self, name='', display_name='', t_winding_max_c=50.0, constraints_json='{}', basis='',
                 description='', is_prior=True, provenance_id='', notes='', manager=None):
        #: 'mfam-<family>' e.g. 'mfam-extreme-budget'.
        self.name = name
        self.display_name = display_name
        #: The family's HARD winding hot-spot limit, C (long-term limits are hard).
        self.t_winding_max_c = t_winding_max_c
        #: {forbidden_materials: [..], formers: [..], pottings: [..], body: 'note on hub / case material'}
        #: material names are the keys of motors.custom.axf_thermal.MATERIALS / motor_families.SERVICE_LIMITS.
        self.constraints_json = constraints_json
        #: Why this limit: which material or insulation sets it.
        self.basis = basis
        self.description = description
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
