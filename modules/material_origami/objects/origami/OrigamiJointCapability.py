"""
@module material_origami.objects.origami.OrigamiJointCapability

Row class OrigamiJointCapability of the material_origami module (arc mor).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class OrigamiJointCapability(treeObject):
    """What it is: ONE MEASURED OR PUBLISHED NUMBER FOR ONE JOINT TYPE in one material pair and thickness: shear,
    peel or tension per joint, sealing class. One row per number, the ManufacturingLimit shape. The strength check
    (joint >= 2x member demand, D-msj-3) reads LOW, never the mean."""

    @treeObjectInit
    def __init__(self, name: str = '', joint_type_ref: str = '', material_a: str = '', material_b: str = '',
                 t_a_mm: float = 0.0, t_b_mm: float = 0.0, key: str = '', value: float = 0.0, low: float = 0.0,
                 high: float = 0.0, unit: str = '', source_label: str = 'D', source: str = '', condition: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.joint_type_ref = joint_type_ref
        self.material_a = material_a
        self.material_b = material_b
        self.t_a_mm = t_a_mm
        self.t_b_mm = t_b_mm
        self.key = key                          #: 'shear_kN', 'peel_kN', 'tension_kN', 'leak_class'
        self.value = value
        self.low = low
        self.high = high
        self.unit = unit
        self.source_label = source_label
        self.source = source
        self.condition = condition              #: test condition (n, panel type, wet / dry)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
