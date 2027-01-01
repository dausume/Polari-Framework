"""
@module waste_conversion.objects.waste.WasteComposite

Row class WasteComposite of the waste_conversion module.
"""
from objectTreeDecorators import treeObject, treeObjectInit

from waste_conversion.objects.waste._shared import CARBON_GRADES, CHARGE, STAGES, STATES


class WasteComposite(treeObject):
    """What it is: one composite that uses up carbon won from waste gas: what it is mixed into, which quality of carbon is
    good enough, and what it is good for.
    Related concepts: product_ref and machines_json name things of the economic loop; WasteCompositeSample holds the
    measured points behind it. A composite that takes raw carbon takes the cleaner grades
    too, unless nanotubes_ok is False: then only charcoal may go in.
    How it is measured or derived: load and kg_carbon_per_unit are estimates with their basis named; charge says what the
    finished part is meant to do with static charge, by the limits in _shared.CHARGE_LIMITS, and is a goal until the part is
    measured dry."""

    @treeObjectInit
    def __init__(self, name: str = '', title: str = '', matrix: str = '', worst_carbon: str = 'raw', product_ref: str = '',
                 nanotubes_ok: bool = False, charge: str = 'dissipative', stronger: str = '', wear_candidate: bool = False, stage: str = 'product', load_wt_min: float = None, load_wt_max: float = None,
                 kg_carbon_per_unit: float = None, unit: str = '', load_basis: str = '', steps: str = '',
                 machines_json: str = '[]', used_for_json: str = '[]', sample_matrix: str = '', rank: int = 99,
                 rank_reason: str = '', state: str = 'idea', documents_json: str = '[]', gap: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        for value, allowed, what in ((worst_carbon, CARBON_GRADES, 'worst_carbon'), (charge, CHARGE, 'charge'), (stage, STAGES, 'stage'),
                                     (state, STATES, 'state')):
            if value not in allowed:
                raise ValueError("%s '%s' is not one of %s" % (what, value, ', '.join(allowed)))
        self.name = name
        self.title = title
        self.matrix = matrix
        self.worst_carbon = worst_carbon            #: the least clean grade that will do
        self.nanotubes_ok = nanotubes_ok            #: False: the part wears or is touched, so charcoal only (product_safety)
        self.product_ref = product_ref
        self.charge = charge
        self.stronger = stronger                    #: what the carbon does to strength and wear, in words, with source
        self.stage = stage                          #: product, or intermediate = used up in making something else
        self.wear_candidate = wear_candidate        #: meant for parts that wear, not yet allowed there: product_safety decides
        self.load_wt_min = load_wt_min              #: % by weight
        self.load_wt_max = load_wt_max
        self.kg_carbon_per_unit = kg_carbon_per_unit
        self.unit = unit                            #: m2, m3, m, kg
        self.load_basis = load_basis
        self.steps = steps
        self.machines_json = machines_json
        self.used_for_json = used_for_json
        self.sample_matrix = sample_matrix          #: words the matrix of its WasteCompositeSamples holds, '|' between
        self.rank = rank                            #: 1 = first: raw carbon, simple, uses much, useful
        self.rank_reason = rank_reason
        self.state = state
        self.documents_json = documents_json
        self.gap = gap
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
