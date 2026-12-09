"""
@module mech.objects.mech_network.MechSchematicView
Row class MechSchematicView of the mech module: one class per file. The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class MechSchematicView(treeObject):
    """One DRAWN VIEW of a mechanical network: a reference level seen from above, as SVG text (derived state,
    written by mech-network-render, never hand-edited). The /display page's SVG panel lists these rows."""

    @treeObjectInit
    def __init__(self, name='', network_ref='', level_ref='', view_kind='', pick_key='', label='', svg_text='', legend_json='[]', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.network_ref = network_ref
        self.level_ref = level_ref
        #: the MechSchematicViewKind: which behaviour this drawing focuses on
        self.view_kind = view_kind
        #: '<network_ref>|<view_kind>': ONE field the page filters on (the CRUDE door's field filter fails when given
        #: two fields: the core query engine resets its eliminated-instances dict to a list after the first field)
        self.pick_key = pick_key
        self.label = label
        self.svg_text = svg_text
        self.legend_json = legend_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
