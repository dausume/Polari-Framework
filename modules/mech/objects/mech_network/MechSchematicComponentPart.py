"""
@module mech.objects.mech_network.MechSchematicComponentPart

Row class MechSchematicComponentPart of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechSchematicComponentPart(treeObject):
    """What it is: ONE NETWORK ELEMENT INSIDE A MECHANICAL COMPONENT, by role. `element_ref` the MechNetworkElement;
    `bond_role` its bond-graph role (Se, I, C, R, TF, GY, constraint); `role` the paired conditioning role (plan §3b):
    supply (the motor) | inertia | transform (reducer, belt, screw) | compliance (stretch: the mechanical filter) |
    loss (friction, damping: the mechanical series limit) | guide | load | gravity.
    Paired: electronic SchematicComponentPart (core / pull / series / guard / filter / supply)."""

    @treeObjectInit
    def __init__(self, name='', component_ref='', network_ref='', element_ref='', bond_role='', role='', order=0,
                 is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.component_ref = component_ref
        self.network_ref = network_ref
        self.element_ref = element_ref
        self.bond_role = bond_role
        self.role = role
        self.order = order
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
