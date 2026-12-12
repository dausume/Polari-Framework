"""
@module mech.objects.mech_network.MechSchematicComponent

Row class MechSchematicComponent of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechSchematicComponent(treeObject):
    """What it is: ONE COMPONENT OF A MECHANICAL SCHEMATIC - a segment of a MechNetwork combined with others into the
    whole motion chain: a motor (with its rotor inertia), one reducer stage, the rotary-to-linear drive (with its
    stretch), the carriage (its mass, guide, friction, gravity). Derived by mech-schematic-components from the network
    rows; never drawn by hand. `kind` motor | reducer | linear-drive | carriage; `network_ref` the MechNetwork;
    `composition_node_ref` the bridge CompositionNode when one is known ('' otherwise); `parent_ref` '' at the top;
    `solve_state` unsolved | solved | blocked | stale from its MechSchematicCheck rows (same words as the electronic
    SchematicComponent and AssemblySchematicComponent).
    Paired: electronic SchematicComponent (hwnocode), assembly AssemblySchematicComponent."""

    @treeObjectInit
    def __init__(self, name='', display_name='', network_ref='', kind='', composition_node_ref='', parent_ref='',
                 order=0, solve_state='unsolved', checks_summary_json='{}', is_prior=True, provenance_id='', notes='',
                 manager=None):
        self.name = name
        self.display_name = display_name
        self.network_ref = network_ref
        self.kind = kind
        self.composition_node_ref = composition_node_ref
        self.parent_ref = parent_ref
        self.order = order
        self.solve_state = solve_state
        self.checks_summary_json = checks_summary_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
