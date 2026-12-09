"""
@module mech.objects.mech_network.MechNetwork
Row class MechNetwork of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechNetwork(treeObject):
    """One MECHANICAL NETWORK (arc mns): the lumped, bond-graph-typed model of a mechanical system, the mechanical
    equivalent of a circuit. Generated from a source row (a MechAxisDriveTrain: motor -> reducers -> axis drive ->
    carriage) so it never drifts from it; its nodes / elements / levels are rows naming this network. The
    state-space model and the drawn schematic views are derived from it (mech-network-state-space,
    mech-network-render)."""

    @treeObjectInit
    def __init__(self, name='', display_name='', source_class='', source_ref='', mech_layout_ref='', summary_json='{}', gaps_json='[]', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.source_class = source_class
        self.source_ref = source_ref
        self.mech_layout_ref = mech_layout_ref
        #: counts, degrees of freedom and the state-space result of the last derivation
        self.summary_json = summary_json
        #: what the network could not be given a value for (belt stiffness, guide friction ...)
        self.gaps_json = gaps_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
