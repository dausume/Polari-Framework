"""
@module mech.objects.mech_network.MechSchematicPort

Row class MechSchematicPort of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechSchematicPort(treeObject):
    """What it is: ONE MECHANICAL CONNECTION OF A COMPONENT TO THE OUTSIDE - a network node it shares with another
    component, or the frame. `kind` shaft (rotary: effort torque N*m, flow angular speed rad/s) | carriage
    (translational: effort force N, flow velocity m/s) | frame (ground); `node_ref` the MechNetworkNode; `connects_to`
    the other component on that node ('' for the frame or an open end). The effort / flow pair is the bond-graph
    pairing with the electronic port (voltage / current).
    Paired: electronic SchematicComponentPort, assembly AssemblySchematicPort."""

    @treeObjectInit
    def __init__(self, name='', component_ref='', network_ref='', node_ref='', kind='', effort='', flow='',
                 connects_to='', order=0, is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.component_ref = component_ref
        self.network_ref = network_ref
        self.node_ref = node_ref
        self.kind = kind
        self.effort = effort
        self.flow = flow
        self.connects_to = connects_to
        self.order = order
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
