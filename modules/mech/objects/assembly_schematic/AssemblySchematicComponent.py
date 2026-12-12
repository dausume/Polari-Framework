"""
@module mech.objects.assembly_schematic.AssemblySchematicComponent

Row class AssemblySchematicComponent of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class AssemblySchematicComponent(treeObject):
    """What it is: ONE COMPONENT OF AN ASSEMBLY SCHEMATIC - a segment combined with others into the whole: one
    CompositionNode seen as an assembly (its members, the joins inside it, the mating features it leaves free for the
    outside). One row per node per schematic. `composition_node_ref` the bridge node; `parent_ref` the component it sits
    in ('' at the root); `level` the node's declared level (part | assembly | ...); `members_json` the member instances
    [{instance, part, variant, quantity, fastener}]; `solve_state` unsolved | solved | blocked | stale from its
    AssemblySchematicCheck rows: blocked = a check refuses, unsolved = a check says needed or undetermined, solved =
    every check ok / placed / not-needed.
    Paired: electronic SchematicComponent (hwnocode), mechanical MechSchematicComponent."""

    @treeObjectInit
    def __init__(self, name='', display_name='', schematic_ref='', composition_node_ref='', parent_ref='', level='',
                 assembly_ref='', members_json='[]', solve_state='unsolved', checks_summary_json='{}', is_prior=True,
                 provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.schematic_ref = schematic_ref
        self.composition_node_ref = composition_node_ref
        self.parent_ref = parent_ref
        self.level = level
        self.assembly_ref = assembly_ref
        self.members_json = members_json
        self.solve_state = solve_state
        self.checks_summary_json = checks_summary_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
