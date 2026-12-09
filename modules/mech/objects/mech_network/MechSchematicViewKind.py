"""
@module mech.objects.mech_network.MechSchematicViewKind
Row class MechSchematicViewKind of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechSchematicViewKind(treeObject):
    """A KIND OF SCHEMATIC VIEW: which behaviour of the mechanism the drawing focuses on (Dustin 2026-12-08:
    "different kinds of views that show visualizations focusing on different kinds of behaviors"): structure,
    motion (speed ratios), force flow (torque / force carried at each node), inertia (where the moving inertia sits
    seen from the motor), stiffness and modes (springs, natural frequencies, mode shapes), losses and loads, and value
    basis (where every value came from). Each MechSchematicView is one network x level x view kind."""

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
