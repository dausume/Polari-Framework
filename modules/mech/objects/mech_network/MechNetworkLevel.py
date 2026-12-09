"""
@module mech.objects.mech_network.MechNetworkLevel
Row class MechNetworkLevel of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechNetworkLevel(treeObject):
    """A REFERENCE PLANE of a mechanical network's schematic (Dustin 2026-12-08: "multiple reference plane views,
    each from above, so the diagram splits into levels"). A horizontal band z_min_mm..z_max_mm of the schematic's
    3-D layout; every node whose z falls in the band is drawn on this level's top-down view. An element between two
    levels is drawn as an off-level connector on both (as off-page connectors in an electrical schematic)."""

    @treeObjectInit
    def __init__(self, name='', network_ref='', label='', order=0, z_min_mm=0.0, z_max_mm=0.0, is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.network_ref = network_ref
        self.label = label
        self.order = order
        self.z_min_mm = z_min_mm
        self.z_max_mm = z_max_mm
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
