"""
@module thermal_schematics.objects.thermal.ThermalNode

Row class ThermalNode of the thermal_schematics module (arc tsc, AI-Notes/plans/THERMAL_SCHEMATICS_PLAN.md).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ThermalNode(treeObject):
    """What it is:
    ONE NODE OF A THERMAL SCHEMATIC: a lump held at one temperature - a part, a volume of air, oil or water - or a
    boundary (boundary 'ambient' follows the environment; 'fixed' holds fixed_C). Its capacity is capacity_J_K when
    stated, else mass_kg x the specific heat of material_ref; a node with neither has none (an algebraic node: fine
    in a steady solve, said in a transient one). part_ref lets part windows (a cell's charge range) find it."""

    @treeObjectInit
    def __init__(self, name: str = '', schematic_ref: str = '', key: str = '', display_name: str = '',
                 part_ref: str = '', material_ref: str = '', mass_kg: float = 0.0, capacity_J_K: float = 0.0,
                 boundary: str = '', fixed_C: float = 0.0, is_prior: bool = False, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name  #: '<schematic>#<key>'
        self.schematic_ref = schematic_ref
        self.key = key
        self.display_name = display_name
        self.part_ref = part_ref  #: the part(s) it is, comma list (windows keyed by part apply)
        self.material_ref = material_ref  #: core material key
        self.mass_kg = mass_kg  #: 0 = not stated
        self.capacity_J_K = capacity_J_K  #: 0 = from mass x specific heat
        self.boundary = boundary  #: '' | ambient | fixed
        self.fixed_C = fixed_C  #: when boundary = fixed
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
