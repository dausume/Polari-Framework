"""
@module shelving.objects.shelving.StructuralCaseStudy

Row class StructuralCaseStudy of the shelving module, one class per file (Structural Shelving case studies, Dustin 2026-12-30). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class StructuralCaseStudy(treeObject):
    """ONE STRUCTURE MADE IN ONE MATERIAL AND WAY, kept to learn from: what it teaches, what is predicted for it, what limits it, what was measured. Every case answers the same requirement, so that they can be
    compared; a case that fails stays, with its margins. A prediction is never entered as a measurement."""

    @treeObjectInit
    def __init__(self, name='', display_name='', structure='', requirement='', material_ref='', stock='', techniques_json='[]', state='planned', design_ref='',
                 teaches='', weakest='', size_mm_json='null', predicted_json='[]', measured_json='[]', open_json='[]', our_tools_only=None, stress_text='', holds_each='', holds_all='', compartments='', storage_text='', tags='', twin_ref='', twin_note='', files_ref='',
                 search_text='', is_prior=True, provenance_id='', notes='', manager=None):
        self.name = name
        #: in words, by custom.case_studies.capacity: the hardest worked part against what is allowed, as `times the planned load`
        self.stress_text = stress_text
        #: the most one drawer may hold, and what sets it; `not known` where the part that gives first has no strength held
        self.holds_each = holds_each
        #: the most of all drawers together, with all of them full and out at once, and with one out at a time
        self.holds_all = holds_all
        #: how many places it has
        self.compartments = compartments
        #: room inside the drawers, room the shelf takes up, and the share of it
        self.storage_text = storage_text
        self.display_name = display_name
        #: what it is, in words
        self.structure = structure
        #: name of the task all these cases share (custom.case_studies.REQUIREMENT says it in words)
        self.requirement = requirement
        #: core material name
        self.material_ref = material_ref
        #: what it is made from
        self.stock = stock
        #: JSON [words]: how it is made
        self.techniques_json = techniques_json
        #: planned | sized | drawn | made | tested
        self.state = state
        #: module:name that holds the design
        self.design_ref = design_ref
        #: what this case shows about its material or way of making
        self.teaches = teaches
        #: what gives first, as far as is known
        self.weakest = weakest
        #: JSON [wide, deep with its foot, high]
        self.size_mm_json = size_mm_json
        #: JSON [{what, value, unit, limit, basis}]; value null = open
        self.predicted_json = predicted_json
        #: JSON [{what, value, unit, how, on}]
        self.measured_json = measured_json
        #: JSON [words]: what is not known
        self.open_json = open_json
        #: True when no bought service or machine we do not hold is needed; None = not looked at
        self.our_tools_only = our_tools_only
        #: how it behaves and what it shows, in words to search by (anisotropic, brittle, fold ...)
        self.tags = tags
        #: the same shelf printed, or in its real material ('' = none), and why, or why none is made
        self.twin_ref = twin_ref
        self.twin_note = twin_note
        #: where its cutting or printing files are
        self.files_ref = files_ref
        #: its words in one line, for the search box
        self.search_text = search_text
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
