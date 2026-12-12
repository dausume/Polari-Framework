"""
@module mech.objects.mech_network.MechSchematicCheck

Row class MechSchematicCheck of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechSchematicCheck(treeObject):
    """What it is: ONE DECISION ABOUT ONE MECHANICAL COMPONENT, taken from the existing engines and rows, never
    re-implemented: an element value's basis (undetermined = a gap, never guessed), the drivetrain's force / speed
    check, the last simulated move (lost steps, following error). `status` ok | warn | refuse | needed | undetermined.
    Paired: electronic SchematicComponentCheck, assembly AssemblySchematicCheck."""

    @treeObjectInit
    def __init__(self, name='', component_ref='', network_ref='', rule='', subject='', status='', detail='', cite='',
                 order=0, is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.component_ref = component_ref
        self.network_ref = network_ref
        self.rule = rule
        self.subject = subject
        self.status = status
        self.detail = detail
        self.cite = cite
        self.order = order
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
