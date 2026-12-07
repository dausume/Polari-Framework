"""
@module shelving.objects.shelving.ShelvingStowageResult

Row class ShelvingStowageResult of the shelving module, one class per file (Dustin 2026-11-29: "make a module for shelving
specifically that stores that data"). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingStowageResult(treeObject):
    """HOW MANY OF ONE ITEM FIT IN ONE DESIGN REVISION (mech-stowage-count). name = '<design
    row>:stow:<item>@r<revision>'. The item box is an INPUT (typical figures given by the caller, not catalogue
    facts)."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', revision='', item_name='', item_box_json='[]', item_mass_g=-1.0,
                 upright_only=False, item_is_input=True, count=-1, layers=-1, orientation_json='[]',
                 passes_opening=False, total_mass_g=-1.0, floor_verdict='', floor_allowable_kg=-1.0, safe_count=-1,
                 gaps_json='[]', words='', is_prior=True, provenance_id='', notes='', manager=None):
        #: the row key (see the class docstring).
        self.name = name
        #: ShelvingDesign name
        self.design_ref = design_ref
        #: sha256[:12] of the item and the result
        self.revision = revision
        #: item name (input)
        self.item_name = item_name
        #: JSON [l, w, h] mm (input)
        self.item_box_json = item_box_json
        #: item mass (input; -1 = not given)
        self.item_mass_g = item_mass_g
        #: the item keeps h vertical (input)
        self.upright_only = upright_only
        #: always True: the item figures are inputs, not catalogue facts
        self.item_is_input = item_is_input
        #: geometric count (a lower bound: one orientation)
        self.count = count
        #: layers
        self.layers = layers
        #: JSON: the item dims along x / depth / height and nx, ny, nz
        self.orientation_json = orientation_json
        #: one item passes the entry opening
        self.passes_opening = passes_opening
        #: count x item mass
        self.total_mass_g = total_mass_g
        #: pass | fail | not checked
        self.floor_verdict = floor_verdict
        #: floor allowable uniform load
        self.floor_allowable_kg = floor_allowable_kg
        #: count capped at the floor allowable (-1 = not checked)
        self.safe_count = safe_count
        #: JSON list of named gaps
        self.gaps_json = gaps_json
        #: one line
        self.words = words
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
