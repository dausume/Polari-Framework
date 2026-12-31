"""
@module shelving.objects.shelving.StructuralSizePoint

Row class StructuralSizePoint of the shelving module, one class per file (the size ladder of the Structural Shelving case studies, Dustin 2026-12-31). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class StructuralSizePoint(treeObject):
    """ONE SHELF AT ONE SIZE on the way up from the small case shelves. One size is changed at a time (wider, deeper drawers, more levels), each drawer filled solid with steel, the feet found anew so that it stands 2.5 times
    over. `stretched`: the small shelf's own thickness kept, to see which limit takes over; `fitted`: the lightest of our stocks that holds, with ribs under the drawers if need be, or why none does. Computed by custom.size_ladder, none built."""

    @treeObjectInit
    def __init__(self, name='', display_name='', family='', way='', size='', wide_mm=0.0, deep_mm=0.0, levels=0, drawers=0, planned_each_kg=0.0, planned_all_kg=0.0, inside_l=0.0, stretched_holds=False, governs='', stretched_text='',
                 fitted_text='', fitted_governs='', weight_text='', carries_text='', space_text='', push_text='', unknown_text='', search_text='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        self.display_name = display_name
        #: material and way of building
        self.family = family
        #: wider | deeper | higher: which one size was changed
        self.way = way
        self.size = size
        #: inside of one drawer
        self.wide_mm = wide_mm
        self.deep_mm = deep_mm
        self.levels = levels
        self.drawers = drawers
        #: a drawer full of solid steel, and all of them
        self.planned_each_kg = planned_each_kg
        self.planned_all_kg = planned_all_kg
        self.inside_l = inside_l
        #: does it still hold with the small shelf's thickness
        self.stretched_holds = stretched_holds
        #: the limit that comes first then
        self.governs = governs
        self.stretched_text = stretched_text
        #: thickness, foot; or why nothing we stock will do
        self.fitted_text = fitted_text
        self.fitted_governs = fitted_governs
        self.weight_text = weight_text
        #: planned load for each kg of its own weight
        self.carries_text = carries_text
        #: share of the room it takes up that is storage
        self.space_text = space_text
        #: a push sideways at the top edge that tips it over, all drawers in
        self.push_text = push_text
        #: what is asked of parts nobody has measured
        self.unknown_text = unknown_text
        self.search_text = search_text
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
