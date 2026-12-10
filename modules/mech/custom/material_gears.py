"""
@module mech.custom.material_gears

orl-gear (Dustin 2026-12-10, "record these as more materials we could potentially use"): the rust-resistant gear
shortlist for food equipment. Six of the eight materials on that list were not core rows yet; they are added here in the
NEW_MATERIALS shape, the same way material_printing contributes asa. The other two are already core rows:
alumina-ceramic and pom. Food-contact acetal is a pom FEEDSTOCK in a stated condition, not a new material. 316 is added
beside the existing 316L because the carbon limits differ.

The shortlist's ratings (gear suitability, corrosion resistance, local production potential) came from another AI chat
that Dustin forwarded. They are recorded as unverified candidate notes in materialsScience.gear_materials_seed, never as
property values. The refining routes (raw / recycled / commercial-feedstock, kept apart) are notes there as well, plus
OPEN_ROUTES_LOCALIZABILITY_PLAN §3.6.

Values: only density, held as a prior to verify (VERIFY), except 316, which shares the cited Euro Inox Cr-Ni-Mo row
that stainless-316l uses. No modulus or strength is held, so FEM refuses these materials until a datasheet value is
seeded.
"""

from mech.custom.material_core import V, VERIFY

ASTM_CHEM = ('ASTM A276/A276M-25 (bars) and A240/A240M-26 (plate/sheet) chemical requirements, as remembered (tables not '
             're-read)')


def _wt(element, low, high, note=''):
    """One element window, mass %, as a prior to verify (msd-0: the material-use standards read these)."""
    return V('massFraction', low=low, high=high, direction=element, prior=True, source=ASTM_CHEM,
             note=VERIFY + ('; ' + note if note else ''))


#: element windows: the shortlist grades plus the existing 316L / 304 rows
COMPOSITION = {
    'stainless-420': [_wt('Cr', 12.0, 14.0)],
    'stainless-440c': [_wt('Cr', 16.0, 18.0), _wt('Mo', 0.0, 0.75)],
    'stainless-430': [_wt('Cr', 16.0, 18.0)],
    'stainless-316': [_wt('Cr', 16.0, 18.0), _wt('Ni', 10.0, 14.0), _wt('Mo', 2.0, 3.0)],
    'stainless-316l': [_wt('Cr', 16.0, 18.0), _wt('Ni', 10.0, 14.0), _wt('Mo', 2.0, 3.0)],
    'stainless-304': [_wt('Cr', 17.5, 20.0, 'union of the A240 (17.5-19.5) and older A276 (18-20) windows'),
                      _wt('Ni', 8.0, 11.0, 'union of the A240 and A276 windows')],
}


#: minor elements (C, Mn, Si, P, S ...) a stainless grade may also hold, assumed for the iron balance (orl-card)
MINORS_MAX_PCT = 3.0
MASS = {'Al': 26.982, 'Fe': 55.845, 'O': 15.999, 'C': 12.011, 'H': 1.008}


def _stoich(formula):
    """{element: mass %} for a formula given as {element: count}."""
    tot = sum(MASS[e] * n for e, n in formula.items())
    return {e: round(100.0 * MASS[e] * n / tot, 2) for e, n in formula.items()}


def _derived(element, low, high, how):
    return V('massFraction', low=round(low, 2), high=round(high, 2), direction=element, basis='derived', source=how)


def _balance(element, windows, minors=MINORS_MAX_PCT):
    """the base element as the balance of the listed windows (orl-card: the scorecard needs the main element too)"""
    lo = 100.0 - sum(w['high'] for w in windows) - minors
    hi = 100.0 - sum(w['low'] for w in windows)
    return _derived(element, lo, hi, 'balance: 100 - listed windows%s' % (' - up to %g %% minor elements' % minors if minors else ''))


def _from_stoich(formula, how):
    return [_derived(e, v, v, how) for e, v in _stoich(formula).items()]


def gear_composition_sections():
    """{material: [(section, condition, model, values)]} - composition sections (msd-0; base elements orl-card)."""
    out = {m: list(vals) + [_balance('Fe', vals)] for m, vals in COMPOSITION.items()}
    a390 = [_wt('Si', 16.0, 18.0, 'A390 window as remembered'), _wt('Cu', 4.0, 5.0, 'A390 window as remembered'),
            _wt('Mg', 0.45, 0.65, 'A390 window as remembered')]
    out['aluminium-a390'] = a390 + [_balance('Al', a390, minors=1.5)]
    out['iron-aluminide'] = _from_stoich({'Fe': 3, 'Al': 1}, 'Fe3Al stoichiometry (real alloys vary around it)')
    out['alumina-ceramic'] = _from_stoich({'Al': 2, 'O': 3}, 'Al2O3 stoichiometry')
    out['pom'] = _from_stoich({'C': 1, 'H': 2, 'O': 1}, 'polyoxymethylene repeat unit (CH2O)n')
    return {m: [('composition', '', '', vals)] for m, vals in out.items()}

EURO_INOX = 'Euro Inox / Cedinox technical tables, Cr-Ni-Mo group typical at 20 C'
SHORTLIST = 'Dustin 2026-12-10, rust-resistant gear shortlist for food equipment (materialsScience.gear_materials_seed)'
TAGS = ['metal', 'mech', 'gear-candidate', 'food-equipment-candidate']


def gear_new_materials():
    """NEW_MATERIALS-shaped entries for the gear shortlist (orl-gear)."""
    return [
        dict(name='stainless-420', display_name='Stainless steel AISI 420 (1.4021 / 1.4028, martensitic)', kind='pure',
             category='structural', aliases=['aisi-420', '1.4021', '1.4028', 'ss-420'], tags=TAGS + ['stainless', 'hardenable'],
             description='Martensitic Cr stainless, hardenable by quench and temper. Nominal composition (ASTM A276): C >= 0.15, '
                         'Cr 12-14. ' + SHORTLIST + '. Its chromium is below the 16 % food-zone floor in NSF/ANSI 51 (see its notes).',
             sections=[('physical', '', '', [V('density', 7740.0, prior=True, source='typical AISI 420 producer datasheet value',
                                                   note=VERIFY)])]),
        dict(name='stainless-440c', display_name='Stainless steel AISI 440C (1.4125, martensitic, high carbon)', kind='pure',
             category='structural', aliases=['aisi-440c', '1.4125', 'ss-440c'], tags=TAGS + ['stainless', 'hardenable'],
             description='High-carbon martensitic stainless, the hardest of the common stainless steels after heat treatment '
                         '(bearing and cutlery grade). Nominal composition (ASTM A276): C 0.95-1.20, Cr 16-18, Mo <= 0.75. '
                         + SHORTLIST + '.',
             sections=[('physical', '', '', [V('density', 7650.0, prior=True, source='typical AISI 440C producer datasheet value',
                                                   note=VERIFY)])]),
        dict(name='stainless-430', display_name='Stainless steel AISI 430 (1.4016, ferritic)', kind='pure', category='structural',
             aliases=['aisi-430', '1.4016', 'ss-430'], tags=TAGS + ['stainless', 'magnetic'],
             description='Ferritic Cr stainless, nickel-free and not hardenable by quenching. Nominal composition (ASTM A240): '
                         'C <= 0.12, Cr 16-18. ' + SHORTLIST + '.',
             sections=[('physical', '', '', [V('density', 7700.0, prior=True, source='typical AISI 430 producer datasheet value',
                                                   note=VERIFY)])]),
        dict(name='stainless-316', display_name='Stainless steel AISI 316 (1.4401, austenitic)', kind='pure', category='structural',
             aliases=['aisi-316', '1.4401', 'ss-316'], tags=TAGS + ['stainless'],
             description='Austenitic Cr-Ni-Mo stainless; carbon up to 0.08 (316L, a separate row, is <= 0.03). Nominal composition '
                         '(ASTM A240): Cr 16-18, Ni 10-14, Mo 2-3. ' + SHORTLIST + '.',
             sections=[('physical', '', '', [V('density', 8000.0, source=EURO_INOX)])]),
        dict(name='iron-aluminide', display_name='Iron aluminide (Fe3Al / FeAl-based alloys)', kind='pure', category='structural',
             aliases=['fe3al', 'feal', 'iron-aluminum-alloy', 'fe-al'], tags=TAGS + ['intermetallic', 'experimental'],
             description='Ordered Fe-Al intermetallic alloys (Fe3Al is about 28 at.% Al). Made from abundant iron and aluminium. '
                         'ORNL melted them from steel scrap and commercial aluminium by air induction melting (Exo-Melt charge '
                         'order). Experimental as a gear material. ' + SHORTLIST + '.',
             sections=[('physical', '', '', [V('density', 6700.0, prior=True, source='typical Fe3Al value, literature',
                                                   note=VERIFY)])]),
        dict(name='aluminium-a390', display_name='Aluminium-silicon casting alloy A390 (hypereutectic)', kind='pure',
             category='structural', aliases=['a390', 'a390.0', 'hypereutectic-al-si', 'aluminum-silicon-alloy'],
             tags=TAGS + ['aluminium', 'casting', 'wear-resistant'],
             description='Hypereutectic Al-Si casting alloy whose wear resistance comes from primary silicon particles. Nominal '
                         'composition: Si 16-18, Cu 4-5, Mg 0.45-0.65. This is the reference grade for the "aluminium-silicon '
                         'alloys" line on the shortlist; other Al-Si grades become sibling rows if they are needed. '
                         + SHORTLIST + '.',
             sections=[('physical', '', '', [V('density', 2730.0, prior=True, source='typical A390 value, literature',
                                                   note=VERIFY)])]),
    ]
