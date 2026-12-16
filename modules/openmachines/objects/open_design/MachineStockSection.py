"""
@module openmachines.objects.open_design.MachineStockSection

Row class MachineStockSection of the openmachines module (arc mpm, mpm-3).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MachineStockSection(treeObject):
    """What it is: ONE STOCK CROSS-SECTION (2"x2"x1/4" angle, 1/4" plate, 2"x6"x1/4" tube ...), stored ONCE for every
    machine and material that uses it. Geometry only: the family and its section numbers in mm. The name is a hash
    of exactly those, so the same section read from two machines' BOMs is the same row (compression, plan §3.1).
    `mech_family_ref` names the mech parametric family that generates it, where one exists."""

    @treeObjectInit
    def __init__(self, name: str = '', family: str = '', section_json: str = '{}', mech_family_ref: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: 'stock:<family>:<hash of family + section>'
        self.family = family                #: angle-section | plate | rectangular-tube | flat-bar | ...
        self.section_json = section_json    #: {"leg_a_mm":, "leg_b_mm":, "thickness_mm":} etc.
        self.mech_family_ref = mech_family_ref  #: mech parametric_parts family ('' = proposed to the mech owners)
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
