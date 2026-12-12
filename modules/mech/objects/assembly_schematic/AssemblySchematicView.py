"""
@module mech.objects.assembly_schematic.AssemblySchematicView

Row class AssemblySchematicView of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class AssemblySchematicView(treeObject):
    """What it is: ONE DRAWN VIEW OF AN ASSEMBLY SCHEMATIC as SVG text (derived, written by mech-assembly-schematic-build,
    never hand-edited). `view_kind` structure (members, joins, free ports, state colours) | more later (steps, handling,
    service loads). `pick_key` '<schematic>|<view_kind>': the one field the page filters on.
    Paired: mechanical MechSchematicView, electronic solution-schematic."""

    @treeObjectInit
    def __init__(self, name='', schematic_ref='', view_kind='structure', pick_key='', label='', svg_text='',
                 legend_json='[]', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.schematic_ref = schematic_ref
        self.view_kind = view_kind
        self.pick_key = pick_key
        self.label = label
        self.svg_text = svg_text
        self.legend_json = legend_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
