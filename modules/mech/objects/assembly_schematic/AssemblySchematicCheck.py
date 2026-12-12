"""
@module mech.objects.assembly_schematic.AssemblySchematicCheck

Row class AssemblySchematicCheck of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class AssemblySchematicCheck(treeObject):
    """What it is: ONE DECISION ABOUT ONE ASSEMBLY COMPONENT - one rule on one subject (a join, a member, the whole
    component), taken from the existing mech engines, never re-implemented here: joint validity (MechJoint), the fit
    checks (fit_checks.check_assembly), the DOF count (dof_solver), the retention basis (MechJoint.preload_json), and
    whether an assembly step makes each join. `status` ok | warn | refuse | needed | undetermined (+ placed |
    not-needed, the electronic words); `detail` the reason in words; `cite` the source the engine gave.
    Paired: electronic SchematicComponentCheck, mechanical MechSchematicCheck."""

    @treeObjectInit
    def __init__(self, name='', component_ref='', schematic_ref='', rule='', subject='', status='', detail='', cite='', order=0,
                 is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.component_ref = component_ref
        #: the AssemblySchematic (one field the page filters on)
        self.schematic_ref = schematic_ref
        self.rule = rule
        self.subject = subject
        self.status = status
        self.detail = detail
        self.cite = cite
        self.order = order
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
