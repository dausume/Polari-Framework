"""
@module mech.objects.mech_network.MechNetworkElement
Row class MechNetworkElement of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechNetworkElement(treeObject):
    """An ELEMENT of a mechanical network, between node_a and node_b (node_b 'ground' for a mass or a source).
    kind_ref is a MechNetworkElementKind (its bond role decides the equation). params_json holds the value
    ({'m_kg'}, {'J_kg_m2'}, {'k_n_m'}, {'c_n_s_m'}, {'terms': [[input_node, gain], ...]} for a transformer, {'ratio',
    'efficiency'} for a reducer, {'torque': 'input'} for a motor); basis_json says where each value came from
    (cited | derived | knob | stated | undetermined). A value of -1 is undetermined and listed as a network gap."""

    @treeObjectInit
    def __init__(self, name='', network_ref='', kind_ref='', label='', node_a='', node_b='', params_json='{}', basis_json='{}', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.network_ref = network_ref
        self.kind_ref = kind_ref
        self.label = label
        self.node_a = node_a
        self.node_b = node_b
        self.params_json = params_json
        self.basis_json = basis_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
