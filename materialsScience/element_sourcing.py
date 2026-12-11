"""
@cross-cutting
@module materialsScience.element_sourcing

orl element tiers (Dustin 2026-12-10, D-orl-24): how Polari sources and uses an element, as a ruling on that element.

  localizable          abundant enough to plan local routes from raw material; refining complexity is not a reason to
                       downgrade (Dustin: "complexity of refinement is not something I am concerned about, we can
                       overcome those"). A missing raw route is a gap to close.
  pseudo-abundant      not abundant enough everywhere (D-orl-25: crustal abundance <= 30 ppm, unless ruled otherwise): focus on recycling capability and commercial routes; other
                       refining/sourcing ways are welcome, but raw-local routes are not planned (was D-orl-22 "rare").
  too-rare-to-use      do not design with it: a material that holds it fails the material-use policy check
                       (material_standards `polari-element-policy`).

Elements without a row are not ruled. Read with `tier(manager, symbol)`.
"""
from objectTreeDecorators import treeObject, treeObjectInit

ELEMENT_TIERS = ('abundant', 'localizable', 'pseudo-abundant', 'rare', 'too-rare-to-use')
#: derived bands (D-orl-25 + D-orl-28): ppm in the element's reservoir; rulings override
DEFAULT_BANDS = {'abundant_min_ppm': 1000.0, 'pseudo_abundant_max_ppm': 30.0, 'rare_max_ppm': 5.0}
PROV = 'orl-tiers'


class ElementSourcingTier(treeObject):
    """What it is: ONE ELEMENT'S SOURCING TIER, as Dustin ruled it, with the abundance note that informed it."""

    @treeObjectInit
    def __init__(self, name: str = '', symbol: str = '', tier: str = '', ruling: str = '', ruled: str = '',
                 decision_ref: str = '', abundance_note: str = '', basis: str = 'ruling', source: str = '',
                 is_prior: bool = True, provenance_id: str = '', notes: str = '', manager=None):
        self.name = name                    #: 'tier:<symbol>'
        self.symbol = symbol                #: ChemicalElementDefinition name ('Mo')
        self.tier = tier                    #: ELEMENT_TIERS
        self.ruling = ruling                #: Dustin's words
        self.ruled = ruled                  #: date
        self.decision_ref = decision_ref    #: 'D-orl-24'
        self.abundance_note = abundance_note  #: crustal abundance context (with its source and how sure it is)
        self.basis = basis
        self.source = source
        self.is_prior = is_prior
        self.provenance_id = provenance_id
        self.notes = notes


def _rows(manager, cls):
    return list(((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values())


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def band(ppm, bands):
    """The derived tier of an abundance value (ppm) under the band edges."""
    if ppm > float(bands['abundant_min_ppm']):
        return 'abundant'
    if ppm > float(bands['pseudo_abundant_max_ppm']):
        return 'localizable'
    if ppm >= float(bands['rare_max_ppm']):
        return 'pseudo-abundant'
    return 'rare'


def bands_of(manager):
    import json
    w = next((x for x in _rows(manager, 'LocalizabilityWeights') if _g(x, 'name') == 'default'), None)
    p = json.loads(_g(w, 'params_json', '{}') or '{}') if w else {}
    return {k: float(p.get(k, v)) for k, v in DEFAULT_BANDS.items()}


def tier(manager, symbol, bands=None):
    """An element's tier: the RULED row when there is one; otherwise DERIVED from its cited abundance against the ruled
    bands (D-orl-25 30 ppm pseudo-abundant; D-orl-28 > 1000 ppm abundant, < 5 ppm rare). None when neither is held.
    A derived tier is never too-rare-to-use: only a ruling puts an element there. 'rare' follows D-orl-22 (commercial +
    recycled routes only, no score penalty for the missing raw route)."""
    for r in _rows(manager, 'ElementSourcingTier'):
        if _g(r, 'symbol') == symbol:
            out = {k: _g(r, k) for k in ('symbol', 'tier', 'ruling', 'ruled', 'decision_ref', 'abundance_note')}
            out['how'] = 'ruled'
            return out
    ppm = next((float(_g(m, 'value')) for m in _rows(manager, 'ElementAvailabilityMetric')
                if _g(m, 'symbol') == symbol and _g(m, 'kind') == 'crustal-abundance'), None)
    if ppm is None:
        return None
    b = bands or bands_of(manager)
    return {'symbol': symbol, 'tier': band(ppm, b), 'how': 'derived', 'decision_ref': 'D-orl-25/28', 'ruling': '',
            'ruled': '', 'abundance_note': '%g ppm crustal (CRC 97th ed.); bands >%g / >%g / >=%g ppm'
            % (ppm, b['abundant_min_ppm'], b['pseudo_abundant_max_ppm'], b['rare_max_ppm'])}
