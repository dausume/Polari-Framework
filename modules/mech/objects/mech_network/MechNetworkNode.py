"""
@module mech.objects.mech_network.MechNetworkNode
Row class MechNetworkNode of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechNetworkNode(treeObject):
    """A NODE of a mechanical network: a point with one velocity (a 1-junction in bond-graph terms): a shaft
    (mech-rotary, rad/s) or a carriage / belt point (mech-translational, m/s), or 'ground'. position_json is its
    place in the schematic's 3-D layout (mm); axis_json is the unit direction it moves along (translational) or turns
    about (rotary). Viewed from above, the axis's z-component is shown as an angle (Dustin 2026-12-08: "tell the angle
    they are at in the z-axis despite it being flat and/or shortened")."""

    @treeObjectInit
    def __init__(self, name='', network_ref='', label='', domain='', position_json='[0, 0, 0]', axis_json='[1, 0, 0]', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.network_ref = network_ref
        self.label = label
        self.domain = domain
        self.position_json = position_json
        self.axis_json = axis_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
