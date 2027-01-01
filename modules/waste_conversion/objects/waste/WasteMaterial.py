"""
@module waste_conversion.objects.waste.WasteMaterial

Row class WasteMaterial of the waste_conversion module.
"""
from objectTreeDecorators import treeObject, treeObjectInit

from waste_conversion.objects.waste._shared import FORMS, HARMS


class WasteMaterial(treeObject):
    """What it is: one waste gas, vapor, dust or liquor as an open material, in one range of concentration. The same gas
    at another concentration is another row, because it needs other machines: carbon monoxide at 95 % feeds a nanotube
    reactor, at 1 % it does not.
    Related concepts: WasteSource says what gives it off, WasteConversion what it becomes; species is shared by all
    concentrations of one gas.
    How it is measured or derived: fraction_min and fraction_max are class limits we chose to sort machines by, not
    measurements. harm_if_leaked is a JSON list of HARMS; harmful is True when it is not empty. gwp100 is kg CO2
    equivalent per kg over 100 years with its source, None when the gas has none or none was looked up."""

    @treeObjectInit
    def __init__(self, name: str = '', title: str = '', species: str = '', formula: str = '', form: str = 'gas',
                 fraction_min: float = 0.0, fraction_max: float = 1.0, rest: str = '', harm_if_leaked: str = '[]',
                 harmful: bool = False, gwp100: float = None, gwp_source: str = '', is_open_material: bool = True,
                 must_convert: bool = False, leak_rule: str = '', is_prior: bool = True, provenance_id: str = '',
                 notes: str = '', manager=None):
        if form not in FORMS:
            raise ValueError("form '%s' is not one of %s" % (form, ', '.join(FORMS)))
        import json
        wrong = [h for h in json.loads(harm_if_leaked or '[]') if h not in HARMS]
        if wrong:
            raise ValueError('harm_if_leaked names unknown harm: %s' % ', '.join(wrong))
        self.name = name
        self.title = title
        self.species = species
        self.formula = formula              #: '' for a mixture without one
        self.form = form
        self.fraction_min = fraction_min    #: by volume for gases
        self.fraction_max = fraction_max
        self.rest = rest                    #: what the rest usually is
        self.harm_if_leaked = harm_if_leaked
        self.harmful = harmful
        self.gwp100 = gwp100
        self.gwp_source = gwp_source
        self.is_open_material = is_open_material  #: a feed anyone may use, not refuse
        self.must_convert = must_convert    #: may not be vented: needs a WasteConversion to a product
        self.leak_rule = leak_rule
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
