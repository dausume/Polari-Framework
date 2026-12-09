"""
@module mech.objects.mech_network.MechNetworkPartGroup
Row class MechNetworkPartGroup of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechNetworkPartGroup(treeObject):
    """A KIND OF MECHANICAL PART a schematic can be filtered to (Dustin 2026-12-08: "filter to different kinds of
    mechanical parts"): motors, reducers, linear drives, inertias, compliances, losses, guides, loads ... Every drawn
    element carries the classes of its groups (p-<key>) and of its element kind (k-<key>); picking a group or a kind
    on the page dims every other element of the drawing."""

    @treeObjectInit
    def __init__(self, name='', display_name='', description='', order=0, is_prior=True, provenance_id='', notes='',
                 manager=None):
        self.name = name
        self.display_name = display_name
        self.description = description
        self.order = order
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
