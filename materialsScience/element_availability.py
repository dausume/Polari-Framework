"""
@cross-cutting
@module materialsScience.element_availability

The element terms of the material localizability scorecard (Dustin 2026-12-10, D-orl-25): an element's availability is
two different metrics, weighted and combined into a composite:

  crustal-abundance          how much of it the continental crust holds (ppm by mass). Ruled cutoff: <= 30 ppm is
                             pseudo-abundant (Dustin: "Let's define 30 or below as the cut-off for pseudo-abundant").
  geographic-concentration   how concentrated its supply is across countries (Herfindahl-Hirschman index of production or
                             reserve shares, 0..1; 1 = one country). Very concentrated supply lowers availability even when
                             the crust holds plenty.

Each metric is one row with its value, unit, basis and source, including the source's edition and year. The weights and
the scale parameters are a LocalizabilityWeights row: an editable knob, never hard-coded (D-orl-5).
"""
from objectTreeDecorators import treeObject, treeObjectInit

METRIC_KINDS = ('crustal-abundance', 'geographic-concentration')


class ElementAvailabilityMetric(treeObject):
    """What it is: ONE MEASURED FACT ABOUT HOW AVAILABLE AN ELEMENT IS, from a named source with its edition and year."""

    @treeObjectInit
    def __init__(self, name: str = '', symbol: str = '', kind: str = '', value: float = 0.0, unit: str = '',
                 reservoir: str = '', basis: str = 'cited', source: str = '', source_url: str = '', edition: str = '',
                 year: int = 0, retrieved: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name                    #: 'metric:<symbol>:<kind>'
        self.symbol = symbol
        self.kind = kind                    #: METRIC_KINDS
        self.value = value                  #: ppm for abundance; HHI 0..1 for concentration
        self.unit = unit
        self.reservoir = reservoir          #: 'continental crust'; for concentration: 'mine production 2025' / 'reserves'
        self.basis = basis
        self.source = source                #: the work cited (and the page it was read through)
        self.source_url = source_url
        self.edition = edition              #: e.g. 'CRC Handbook 97th edition'
        self.year = year                    #: the source edition's year
        self.retrieved = retrieved
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes


class LocalizabilityWeights(treeObject):
    """What it is: THE KNOB that turns scorecard terms into scores - term weights and scale parameters, each with who set
    it (ruled or proposed). Never hard-coded in the scorer (D-orl-5)."""

    @treeObjectInit
    def __init__(self, name: str = '', weights_json: str = '{}', params_json: str = '{}', status_json: str = '{}',
                 basis: str = 'ruling', source: str = '', is_prior: bool = True, provenance_id: str = '', notes: str = '',
                 manager=None):
        self.name = name
        self.weights_json = weights_json    #: {"crustal-abundance": 0.7, "geographic-concentration": 0.3, ...}
        self.params_json = params_json      #: {"pseudo_abundant_max_ppm": 30, "floor_ppm": 1, "saturate_ppm": 10000, ...}
        self.status_json = status_json      #: {key: "ruled 2026-12-10 D-orl-25" | "proposed"} per weight / param
        self.basis = basis
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes
