"""
@module shelving.objects.shelving.ShelvingCostResult

Row class ShelvingCostResult of the shelving module, one class per file (Dustin 2026-11-29: "make a module for shelving
specifically that stores that data"). The class docstring below is the explanation.
"""
from objectTreeDecorators import treeObject, treeObjectInit


class ShelvingCostResult(treeObject):
    """THE RAW MATERIAL COST OF ONE DESIGN REVISION IN ONE CURRENCY (mech-bom-cost). name = '<design
    row>:cost:<currency>@r<revision>'. Energy, machine time and labour are excluded (mech-bom-cost says so); print hours
    are a separate account, never added to the money."""

    @treeObjectInit
    def __init__(self, name='', design_ref='', revision='', currency='', printed_cost=-1.0, bought_cost=-1.0,
                 consumed_total=-1.0, purchase_total=-1.0, grade='', unpriced_json='[]', citations_json='[]',
                 printed_volume_cm3=-1.0, printed_mass_g=-1.0, print_hours=-1.0, rate_basis_json='{}', knobs_json='{}',
                 words='', is_prior=True, provenance_id='', notes='', manager=None):
        #: the row key (see the class docstring).
        self.name = name
        #: ShelvingDesign name
        self.design_ref = design_ref
        #: sha256[:12] of the inputs, prices used and the result
        self.revision = revision
        #: currency (lines in another currency are a separate row)
        self.currency = currency
        #: printed feedstock as consumed
        self.printed_cost = printed_cost
        #: bought parts as consumed
        self.bought_cost = bought_cost
        #: materials cost as consumed
        self.consumed_total = consumed_total
        #: whole spools / packs
        self.purchase_total = purchase_total
        #: valid | provisional | invalid
        self.grade = grade
        #: JSON: unpriced lines, each with why
        self.unpriced_json = unpriced_json
        #: JSON: PriceCitation names used with observed_at, price, estimate flag
        self.citations_json = citations_json
        #: printed solid volume
        self.printed_volume_cm3 = printed_volume_cm3
        #: printed solid mass (upper bound on filament)
        self.printed_mass_g = printed_mass_g
        #: print hours (-1 = a gap)
        self.print_hours = print_hours
        #: JSON: rate per line and its level / basis, or the gap
        self.rate_basis_json = rate_basis_json
        #: JSON: infill_fraction, waste_fraction
        self.knobs_json = knobs_json
        #: one line
        self.words = words
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
