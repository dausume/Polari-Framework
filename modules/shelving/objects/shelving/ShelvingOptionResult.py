"""
@module shelving.objects.shelving.ShelvingOptionResult

Row class ShelvingOptionResult of the shelving module, one class per file (Dustin 2026-11-29: "make a module for shelving
specifically that stores that data"). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingOptionResult(treeObject):
    """ONE OPTION OR LADDER STEP OF ONE STUDY, KEPT. name = '<study>:<option key>' or '<study>:ladder-<step>'. An option
    the core cannot evaluate is kept with status not-evaluated and its missing values named."""

    @treeObjectInit
    def __init__(self, name='', study_ref='', key='', tier='', status='', rank=-1, material='', thickness_mm=-1.0,
                 change='', allowable_kg=-1.0, allowable_strength_kg=-1.0, governing='', governs_next='',
                 panel_mass_g=-1.0, printed_mass_g=-1.0, non_printed_mass_g=-1.0, non_printed_count=-1, cost=-1.0,
                 currency='', cost_grade='', cost_gap='', printed_hours=-1.0, hours_gap='', missing_json='[]',
                 detail_json='{}', is_prior=True, provenance_id='', notes='', hours_basis_json='{}', manager=None):
        #: the row key (see the class docstring).
        self.name = name
        #: ShelvingOptionStudy name
        self.study_ref = study_ref
        #: option key (e.g. pla-t7.6-ribs3x4x10) or ladder-<n>
        self.key = key
        #: printed | hybrid | non-printed
        self.tier = tier
        #: evaluated | not-evaluated
        self.status = status
        #: rank within its tier by allowable (1 = highest); -1 = not ranked
        self.rank = rank
        #: panel material
        self.material = material
        #: panel thickness
        self.thickness_mm = thickness_mm
        #: what changed against the design as generated (design changes named)
        self.change = change
        #: allowable uniform load
        self.allowable_kg = allowable_kg
        #: by strength alone
        self.allowable_strength_kg = allowable_strength_kg
        #: what governs (check, or element + check for a ladder step)
        self.governing = governing
        #: ladder: the element that governs after this step
        self.governs_next = governs_next
        #: panel (+ joist) mass
        self.panel_mass_g = panel_mass_g
        #: ladder: assembly printed mass
        self.printed_mass_g = printed_mass_g
        #: ladder: non-printed mass
        self.non_printed_mass_g = non_printed_mass_g
        #: ladder: non-printed parts
        self.non_printed_count = non_printed_count
        #: material cost (-1 = a gap)
        self.cost = cost
        #: currency of cost
        self.currency = currency
        #: priced | estimate | gap
        self.cost_grade = cost_grade
        #: why there is no cost
        self.cost_gap = cost_gap
        #: printed hours (-1 = a gap)
        self.printed_hours = printed_hours
        #: why there are no hours
        self.hours_gap = hours_gap
        #: JSON: how the hours were found (mech-bom-cost print_rate: rate g/h, level device | knob | default, grade)
        self.hours_basis_json = hours_basis_json
        #: JSON: the missing values of a not-evaluated option
        self.missing_json = missing_json
        #: JSON: the rest of the result (sag at the masses, gaps, material values, ladder elements)
        self.detail_json = detail_json
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
