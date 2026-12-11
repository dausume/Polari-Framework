"""
@module mech_screw.objects.screw.MechScrewShaft

Row class MechScrewShaft of the mech_screw module (arc msr).
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechScrewShaft(treeObject):
    """What it is: ONE SCREW SHAFT as used on an axis: its thread size, material (a mech or core material row), length,
    root diameter (stated, or 0 = from the form factors), end machining, how it was made (process route) and its
    catalogue part when bought. Lead accuracy is a part-scoped MechScrewPartRating row, or a gap."""

    @treeObjectInit
    def __init__(self, name: str = '', thread_size_ref: str = '', material_ref: str = '', length_mm: float = 0.0, root_dia_mm: float = 0.0, end_machining_json: str = '{}', making_route_ref: str = '', catalog_ref: str = '', source: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name
        self.thread_size_ref = thread_size_ref
        self.material_ref = material_ref  #: mech material id or core material name
        self.length_mm = length_mm
        self.root_dia_mm = root_dia_mm  #: 0 = derive from the form
        self.end_machining_json = end_machining_json
        self.making_route_ref = making_route_ref  #: process / route row; empty = bought
        self.catalog_ref = catalog_ref  #: MechPartVariant when bought
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
