"""
@module mech.objects.assembly_schematic.AssemblySchematic

Row class AssemblySchematic of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class AssemblySchematic(treeObject):
    """What it is: ONE WHOLE ASSEMBLY SCHEMATIC - the components of one composition tree (its root CompositionNode and the
    nodes under it), the joins between their members and the order they are made in. Derived state, written by
    mech-assembly-schematic-build from the composition, joint and step rows; never drawn by hand.
    `root_node_ref` the root CompositionNode; `assembly_ref` the MechAssembly realising it ('' when none);
    `solve_state` rolls up its components (blocked if any is blocked, else unsolved if any is, else solved);
    `summary_json` counts (components, members, joins, free ports, checks by status); `inputs_hash` the hash of the rows it
    was built from (a later build with a different hash marks it stale).
    Paired: electronic = one schematic per HardwareSolution (hwnocode); mechanical = MechNetwork."""

    @treeObjectInit
    def __init__(self, name='', display_name='', root_node_ref='', assembly_ref='', solve_state='unsolved',
                 summary_json='{}', inputs_hash='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.root_node_ref = root_node_ref
        self.assembly_ref = assembly_ref
        self.solve_state = solve_state
        self.summary_json = summary_json
        self.inputs_hash = inputs_hash
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
