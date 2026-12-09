"""
@module mech.objects.mech_gantry.MechGantryDefinition
Row class MechGantryDefinition of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechGantryDefinition(treeObject):
    """A MECHANICAL GANTRY (or linear stage), arc mgt: a layout plus, per axis, a mechanical guide (kind +
    catalogue family + size + count) and a mechanical drive (kind + family + size), travel and motor count.
    Checked by the mech-gantry-check analysis."""

    @treeObjectInit
    def __init__(self, name='', display_name='', layout_ref='', axes_json='[]', is_prior=True, provenance_id='',
                 notes='', manager=None):
        self.name = name
        self.display_name = display_name
        self.layout_ref = layout_ref
        self.axes_json = axes_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
