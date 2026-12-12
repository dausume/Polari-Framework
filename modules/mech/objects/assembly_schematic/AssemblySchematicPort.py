"""
@module mech.objects.assembly_schematic.AssemblySchematicPort

Row class AssemblySchematicPort of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class AssemblySchematicPort(treeObject):
    """What it is: ONE MATING FEATURE OF AN ASSEMBLY COMPONENT AS A PORT - where it can meet something. One row per
    feature of a member instance. `feature_ref` the MechFeature; `kind` / `key` / `role` copied from it (thread M4x0.7
    female, slot slot-B6/20 rider, face plane ...); `state` joined (a MechJoint names it: `joined_by`) | fastener (the
    instance is a fastener a joint lists) | free (no joint of this assembly names it: open to a join from outside).
    `free` is stated from the joint rows only; a feature a fastener engages without a joint naming it reads as free.
    Paired: electronic SchematicComponentPort (signal / supply / ground on a pin), mechanical MechSchematicPort
    (effort / flow pair)."""

    @treeObjectInit
    def __init__(self, name='', component_ref='', schematic_ref='', instance_ref='', feature_ref='', kind='', key='', role='',
                 state='free', joined_by='', order=0, is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.component_ref = component_ref
        #: the AssemblySchematic (one field the page filters on)
        self.schematic_ref = schematic_ref
        self.instance_ref = instance_ref
        self.feature_ref = feature_ref
        self.kind = kind
        self.key = key
        self.role = role
        self.state = state
        self.joined_by = joined_by
        self.order = order
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
