"""
@module mech.custom.material_core

mat-2 / mat-7 (MATERIALS_UNIFICATION_PLAN): mech contributes its materials to the ONE material model.

* Every MechMaterialOption gets a core MaterialsScienceMaterial (kebab name in CORE_NAMES; its registry id and any
  name other tables already use become aliases). Its properties_json becomes sections + values through the
  materialsScience vocabulary. Its status, feedstocks, forms and realisation fill the environment and sourcing
  sections. MechMaterialOption keeps only mech facets (roles, preferences) and now points at its core row through
  msci_material_ref. properties_json stays as a mirror until the parity selftest has run long enough to retire it
  (D-mat-5, Dustin's call).
* NEW_MATERIALS adds the profile and fitting materials mech needs: wood/PP (item KH 8, anthracite finish), wood/PE
  (item WFC 8), glass/PU pultruded (80/20 FRP), stainless 304 / 316L, aluminium 6060-T66 / 6063-T5/T6 / 6105-T5,
  S235 / S355 / SPHC, PA6-GF30, and printed PLA / PETG by orientation. dma-8 (material_printing) adds ABS printed
  conditions, a new ASA, and process@fdm-print values migrated from the printable reference classes. Every value names its basis: cited (source
  given), knob (a stated assumption), derived (rule given), or a prior to verify (is_prior=True and a note).

Seeds are produced here, from the frozen option seed, and upserted by name through mech's seed pairs.
"""
import json

from materialsScience.material_view import basis_of, normalize_properties, section_seed_rows

CORE_NAMES = {
    'tpu_mdi': 'tpu-mdi', 'tpc_et': 'tpc-et', 'epdm_peroxide': 'epdm-peroxide-cured', 'cm': 'chlorinated-polyethylene-cm',
    'natural_rubber': 'natural-rubber', 'silicone_vmq': 'silicone-vmq', 'aem': 'ethylene-acrylic-aem', 'neoprene_cr': 'neoprene-cr',
    'sbr': 'sbr', 'nbr_hnbr': 'nbr-hnbr', 'acm': 'polyacrylate-acm', 'sebs_sbs': 'sebs-sbs', 'tpu_tdi': 'tpu-tdi', 'fkm': 'fkm',
    'pla': 'pla', 'petg': 'petg', 'pp': 'polypropylene', 'uhmwpe': 'uhmwpe', 'pa66': 'pa66', 'pa6': 'pa6', 'pa11': 'pa11',
    'peek': 'peek', 'pom': 'pom', 'abs': 'abs', 'pc_bpa': 'polycarbonate-bpa', 'pvc': 'pvc', 'ptfe': 'ptfe',
    'birch_plywood': 'birch-plywood', 'mdf': 'mdf', 'al_6063': 'aluminium-6063', 'al_6061': 'aluminium-6061-t6',
    'al_diecast': 'aluminium-diecast', 'steel_carbon': 'carbon-steel', 'stainless_a2_a4': 'stainless-304',
    'brass_lead_free': 'brass-lead-free', 'brass_leaded': 'brass-leaded', 'zinc_alloy': 'zamak', 'ndfeb': 'ndfeb',
    'glass_fibre_cord': 'glass-fibre', 'aramid_cord': 'aramid-fibre', 'steel_cord': 'steel-cord',
    'zinc_trivalent': 'zinc-trivalent-plating', 'black_oxide': 'black-oxide', 'anodise': 'anodise', 'nitriding': 'nitriding',
    'tic_fecrmn': 'titanium-carbide-fecrmn', 'wc_co': 'tungsten-carbide-cobalt',
    'nickel_plating': 'nickel-plating', 'zinc_hexavalent': 'zinc-hexavalent-plating', 'hard_chrome': 'hard-chrome',
    'cadmium_plating': 'cadmium-plating', 'accel_nitrosamine': 'accel-nitrosamine',
    'accel_nitrosamine_safe': 'accel-nitrosamine-safe', 'ppd6': 'ppd6', 'carbon_black': 'carbon-black',
}
# names other tables already use for these materials (waxprint DeviceMaterialDefinition, magnetics opt-*, ...)
EXTRA_ALIASES = {
    'aluminium-6061-t6': ['aluminum-6061', '6061-t6'], 'stainless-304': ['1.4301', 'aisi-304', 'a2', 'stainless-a2'],
    'brass-leaded': ['brass', 'cuzn39pb3'], 'ptfe': ['teflon'], 'ndfeb': ['opt-ndfeb'],
    'aluminium-6063': ['6063', 'en-aw-6063'], 'carbon-steel': ['steel', 'c45'],
}
CATEGORY = {'polymer': 'structural', 'elastomer': 'structural', 'metal': 'structural', 'wood': 'structural',
            'ceramic': 'structural', 'composite': 'composite', 'fibre': 'filler', 'coating': '', 'additive': 'filler'}
PROV = 'mat-2-mech'


def _option_core(opt):
    name = CORE_NAMES[opt['name']]
    msm = dict(name=name, display_name=opt['display_name'], description='Contributed by mech (MechMaterialOption %s).' % opt['name'],
               material_kind='pure', category=CATEGORY.get(opt['material_class'], ''),
               tags_json=json.dumps(sorted({opt['material_class'], 'mech'})),
               aliases_json=json.dumps([opt['name']] + EXTRA_ALIASES.get(name, [])), provenance_id=PROV)
    entries, unknown, _ = normalize_properties(json.loads(opt['properties_json']))
    if unknown:
        raise ValueError('%s: properties outside the vocabulary: %s' % (opt['name'], unknown))
    by_section = {}
    for e in entries:
        prov = e.pop('source')
        e['basis'] = basis_of(prov)
        e['is_prior'] = 'prior' in prov or 'knob' in prov
        e['source'] = 'mech registry (%s)' % prov if prov else 'mech registry'
        e.pop('from_key')
        by_section.setdefault(e['section'], []).append(e)
    env = [dict(property='polariStatus', kind='text', text_value=opt['status'], source='mech registry'),
           dict(property='worstFeedstockIarc', kind='text', text_value=opt['worst_feedstock_iarc'], source='mech registry (IARC rows not yet checked against the monographs)'),
           dict(property='feedstocks', kind='text', text_value=opt['feedstocks_json'], source='mech registry')]
    if opt.get('end_of_life'):
        env.append(dict(property='endOfLife', kind='text', text_value=opt['end_of_life'], source='mech registry'))
    if opt.get('caveats_json') not in (None, '', '[]'):
        env.append(dict(property='caveats', kind='text', text_value=opt['caveats_json'], source='mech registry'))
    by_section.setdefault('environment', []).extend(env)
    src = [dict(property='realizationLevel', kind='text', text_value=opt['realization_level'], source='mech registry'),
           dict(property='bioOption', kind='text', text_value='yes' if opt.get('bio_option') else 'no', source='mech registry')]
    if opt.get('forms_json') not in (None, '', '[]'):
        src.append(dict(property='forms', kind='text', text_value=opt['forms_json'], source='mech registry'))
    if opt.get('item_ref'):
        src.append(dict(property='catalogueRef', kind='text', text_value=opt['item_ref'], source='mech registry'))
    by_section.setdefault('sourcing', []).extend(src)
    return msm, by_section


# ---------------------------------------------------------------------------------------------------------------
# mat-7: new materials. (section, condition, model, [values]) per material; values use canonical keys and units.

def V(prop, value=None, *, low=None, high=None, text=None, direction='', basis='cited', source='', prior=False, note='', cond=None):
    d = dict(property=prop, direction=direction, basis=basis, source=source, is_prior=prior, notes=note)
    if text is not None:
        d.update(kind='text', text_value=text)
    elif low is not None:
        d.update(kind='range', low=low, high=high)
    else:
        d.update(kind='value', value=value)
    if cond:
        d['conditions'] = cond
    return d


KH = 'item Profile KH 8 datasheet, version 04/2024 (klefinghaus.de DOK_DATA_Datenblatt-Profil-8-KH_SEN_AIN_V3.pdf)'
WFC = 'item Profile WFC 8 40x40 datasheet (klefinghaus.de DOK_PROD_72459_SEN_AIN_V1.pdf)'
FRP = '80/20 FRP profiles: 8020.net/blog/what-are-frp-profiles.html and 8020.net/1515frp-black.html'
#: AASHTO LRFD fatigue detail categories as published by the FHWA (US government works, public domain):
#: FHWA-IF-12-052 Vol. 12 (Steel Bridge Design Handbook: Design for Fatigue, Mertz, Nov 2012) Table 1 (CAFT, ksi) and
#: Table 2 (constant A, ksi^3); category meanings and grade independence from FHWA-NHI-16-016 (2016) sections 2.3.1,
#: 4.1.3.2 and 6.3.1.2. Category A = non-weathering plain base metal, rolled or cleaned surfaces, flame-cut edges to
#: the specified surface finish, NO change in geometry (e.g. a cope). Stress RANGE; fully compressive ranges may be
#: ignored (AASHTO, per NHI-16-016 4.1.3.2).
KSI = 6.894757e6
FHWA_FATIGUE = ('FHWA-IF-12-052 Vol. 12 (2012) Table 1 / Table 2; categories per FHWA-NHI-16-016 (2016) 6.3.1.2; '
                'grade independence 2.3.1')
AASHTO_DETAILS = (('A', 24.0, 250e8), ('B', 16.0, 120e8), ("B'", 12.0, 61e8), ('C', 10.0, 44e8),
                  ("C'", 12.0, 44e8), ('D', 7.0, 22e8), ('E', 4.5, 11e8), ("E'", 2.6, 3.9e8))


def fatigue_detail_sections():
    """one strength section per AASHTO detail category: threshold (Pa) and A (Pa^3), cited (FHWA, public domain)."""
    return [('strength', 'aashto-detail-' + c, '',
             [V('fatigueThreshold', t * KSI, source=FHWA_FATIGUE,
                note='%g ksi; structural steel, independent of grade (NHI-16-016 2.3.1)' % t),
              V('fatigueDetailConstant', a * KSI ** 3, source=FHWA_FATIGUE, note='%g x 10^8 ksi^3' % (a / 1e8))])
            for c, t, a in AASHTO_DETAILS]


VERIFY = 'value from the standard as remembered, not re-read in this session: verify against the table before design use'

NEW_MATERIALS = [
    dict(name='wood-fibre', display_name='Wood fibre (sawmill residue)', kind='pure', category='filler', aliases=[],
         tags=['wood', 'bio', 'mech'], description='Constituent identity for wood-plastic composites; no properties held yet.',
         sections=[]),
    dict(name='polyethylene-recycled', display_name='Recycled polyethylene', kind='pure', category='matrix', aliases=['rpe'],
         tags=['polymer', 'recycled', 'mech'], description='Matrix of item WFC 8.', sections=[]),
    dict(name='polyurethane-rigid', display_name='Rigid polyurethane resin (pultrusion matrix)', kind='pure', category='matrix',
         aliases=['pu-resin'], tags=['polymer', 'thermoset', 'mech'], description='Matrix of glass/PU pultrusions.',
         sections=[('physical', '', '', [V('density', 1150.0, basis='knob', prior=True, note='typical rigid PU resin; assumption')]),
                   ('elastic', '', 'isotropic', [V('youngsModulus', 3.0e9, basis='knob', prior=True, note='typical rigid PU resin; assumption'),
                                                 V('poissonsRatio', 0.35, basis='knob', prior=True)])]),
    dict(name='wood-pp-composite', display_name='Wood / polypropylene composite (item KH 8)', kind='composite', category='composite',
         aliases=['item-kh-8', 'kh-8'], tags=['wood', 'polymer', 'composite', 'electrically-insulating', 'mech'],
         description='Extruded wood-PP composite of the item KH 8 profiles. "Anthracite" is its colour (finish), not a material.',
         constituents=[('wood-fibre', 'filler', -1, -1, 'particle', '', 'fractions not published'),
                       ('polypropylene', 'matrix', -1, -1, '', '', 'fractions not published')],
         sections=[
             ('physical', '', '', [V('density', 1170.0, source=KH, cond={'standard': 'DIN 1306'}),
                                   V('waterAbsorption', 1.17, source=KH, cond={'standard': 'DIN EN ISO 62', 'temperature_c': 23, 'rh_pct': 50})]),
             ('elastic', '', 'isotropic', [V('flexuralModulus', 6.2e9, source=KH, cond={'standard': 'DIN EN ISO 178', 'rate_mm_min': 2}),
                                           V('poissonsRatio', 0.3, basis='knob', prior=True, note='not published; typical WPC 0.3')]),
             ('strength', '', '', [V('flexuralStrength', 80e6, source=KH, cond={'standard': 'DIN EN ISO 178'}),
                                   V('tensileStrength', 40e6, source=KH, cond={'standard': 'DIN EN ISO 527', 'rate_mm_min': 1}),
                                   V('elongationAtBreak', 1.59, source=KH, cond={'standard': 'DIN EN ISO 527'})]),
             ('thermal', '', '', [V('thermalExpansion', low=16e-6, high=31e-6, direction='1', source=KH, note='length (extrusion direction)'),
                                  V('thermalExpansion', low=20e-6, high=70e-6, direction='2', source=KH, note='width'),
                                  V('thermalConductivity', 0.349, source=KH, cond={'standard': 'DIN EN ISO 22007-1'}),
                                  V('vicatSoftening', 85.0, source=KH, cond={'standard': 'ISO 306'}),
                                  V('calorificValue', 6.3 * 3.6e6, source=KH, cond={'standard': 'DIN 51900'})]),
             ('electrical', '', '', [V('relativePermittivity', 4.4, source=KH), V('dissipationFactor', 126e-4, source=KH, cond={'frequency_hz': 1e4}),
                                     V('surfaceResistance', 1e11, source=KH, note='lower bound (>= 1e11 ohm)')]),
             ('environment', '', '', [V('flameClass', text='B2 (DIN 4102-1)', source=KH)]),
             ('appearance', 'anthracite', 'pbr', [V('baseColorSrgb', text='[0.039, 0.039, 0.039]', source=KH + ': anthracite similar to RAL 9005'),
                                                  V('metallic', 0.0, basis='knob'), V('roughness', 0.6, basis='knob', prior=True)]),
             ('process', 'extrusion', 'extrusion', [])],
         axes='1 = extrusion direction'),
    dict(name='wood-pe-composite', display_name='Wood / recycled-PE composite (item WFC 8)', kind='composite', category='composite',
         aliases=['item-wfc-8', 'wfc-8'], tags=['wood', 'recycled', 'composite', 'electrically-insulating', 'mech'],
         description='75 % sawmill wood fibre + 25 % recycled PE (item WFC 8). No modulus is published: FEM refuses until one is held.',
         constituents=[('wood-fibre', 'filler', -1, 0.75, 'particle', '', WFC), ('polyethylene-recycled', 'matrix', -1, 0.25, '', '', WFC)],
         sections=[
             ('physical', '', '', [V('density', 1.20 / 9.21e-4, basis='derived', source=WFC, note='1.20 kg/m over 9.21 cm2 section')]),
             ('strength', '', '', [V('slotPullOutForce', 750.0, source=WFC, note='permissible groove extraction force, Line 8 profile')]),
             ('appearance', 'natural', 'pbr', [V('baseColorSrgb', text='[0.55, 0.42, 0.30]', basis='knob', prior=True), V('roughness', 0.75, basis='knob', prior=True)]),
             ('process', 'extrusion', 'extrusion', [])]),
    dict(name='glass-pu-pultruded', display_name='Glass-fibre / polyurethane, pultruded (80/20 FRP)', kind='composite', category='composite',
         aliases=['8020-frp', 'frp-glass-pu'], tags=['composite', 'fibre-reinforced', 'electrically-insulating', 'mech'],
         description='80 % fiberglass + 20 % polyurethane resin, pultruded (80/20). Stiffness is directional; it is derived from '
                     'the constituents by rules of mixtures until a datasheet value is held.',
         constituents=[('glass-fibre', 'fibre', -1, 0.80, 'continuous-fibre', '1', FRP), ('polyurethane-rigid', 'matrix', -1, 0.20, '', '', FRP)],
         sections=[
             ('strength', '', '', [V('tensileStrength', 171000 * 6894.76, direction='1', source=FRP,
                                     note='listed as "yield strength 171,000 psi"; for a pultrusion this is the axial ultimate')]),
             ('process', 'pultrusion', 'pultrusion', [])],
         axes='1 = pultrusion direction'),
    dict(name='stainless-316l', display_name='Stainless steel 1.4404 / 316L (A4)', kind='pure', category='structural',
         aliases=['1.4404', 'aisi-316l', 'a4', 'stainless-a4'], tags=['metal', 'stainless', 'mech'],
         description='Austenitic Cr-Ni-Mo stainless.',
         sections=[
             ('physical', '', '', [V('density', 8000.0, source='Euro Inox / Cedinox technical tables, Cr-Ni-Mo group typical at 20 C')]),
             ('elastic', '', 'isotropic', [V('youngsModulus', 200e9, source='Euro Inox / Cedinox technical tables, Cr-Ni-Mo group'),
                                           V('poissonsRatio', 0.3, source='Euro Inox / Cedinox technical tables')]),
             ('thermal', '', '', [V('thermalConductivity', 15.0, source='Euro Inox / Cedinox technical tables, 20 C'),
                                  V('thermalExpansion', 16.0e-6, source='Euro Inox / Cedinox technical tables, 20-100 C')]),
             ('strength', 'annealed', '', [V('yieldStrength', 240e6, prior=True, source='EN 10088-2 (cold-rolled strip, minimum)', note=VERIFY),
                                           V('tensileStrength', low=530e6, high=680e6, prior=True, source='EN 10088-2', note=VERIFY)])]),
    dict(name='aluminium-6060', display_name='Aluminium EN AW-6060 (extrusion)', kind='pure', category='structural',
         aliases=['en-aw-6060', '6060'], tags=['metal', 'aluminium', 'extrusion', 'mech'], description='Common item / Bosch profile alloy class (AlMgSi).',
         sections=[
             ('physical', '', '', [V('density', 2700.0, source='Hydro EN AW-6060 alloy datasheet')]),
             ('elastic', '', 'isotropic', [V('youngsModulus', 69.5e9, prior=True, source='Hydro EN AW-6060 alloy datasheet', note=VERIFY),
                                           V('poissonsRatio', 0.33, prior=True, source='typical wrought aluminium')]),
             ('strength', 'T5', '', [V('yieldStrength', 120e6, source='Hydro EN AW-6060 datasheet (EN 755-2:2016), t <= 5 mm, minimum'),
                                     V('tensileStrength', 160e6, source='Hydro EN AW-6060 datasheet (EN 755-2:2016), t <= 5 mm, minimum')]),
             ('strength', 'T66', '', [V('yieldStrength', 150e6, prior=True, source='Hydro EN AW-6060 datasheet row 5 < t <= 25 mm',
                                        note='temper label of that row not confirmed (T6 or T66): verify EN 755-2 Table 47'),
                                      V('tensileStrength', 195e6, prior=True, source='Hydro EN AW-6060 datasheet', note='as above')]),
             ('process', 'extrusion', 'extrusion', [])]),
    dict(name='aluminium-6105-t5', display_name='Aluminium 6105-T5 (extrusion)', kind='pure', category='structural',
         aliases=['6105-t5', 'aa-6105'], tags=['metal', 'aluminium', 'extrusion', 'mech'], description='OpenBuilds / 8020 plate and profile alloy.',
         sections=[
             ('physical', '', '', [V('density', 2690.0, source='en.wikipedia.org/wiki/6105_aluminium_alloy')]),
             ('elastic', '', 'isotropic', [V('youngsModulus', low=68e9, high=70e9, source='makeitfrom.com 6105-T5 (68 GPa); Wikipedia 6105 (70 GPa)'),
                                           V('poissonsRatio', 0.33, prior=True, source='typical wrought aluminium')]),
             ('strength', 'T5', '', [V('yieldStrength', 35000 * 6894.76, source='ASTM B221 T5 minimum, thin sections (as reproduced in an extrusion property table)'),
                                     V('tensileStrength', 38000 * 6894.76, source='same table, minimum'),
                                     V('elongationAtBreak', 8.0, source='same table, minimum, t <= 0.124 in')]),
             ('process', 'extrusion', 'extrusion', [])]),
    dict(name='steel-s235', display_name='Structural steel S235', kind='pure', category='structural', aliases=['s235', 's235jr'],
         tags=['metal', 'steel', 'structural', 'mech'], description='EN 10025-2 non-alloy structural steel.',
         sections=[
             ('physical', '', '', [V('density', 7850.0, prior=True, source='EN 1993-1-1 3.2.6', note=VERIFY)]),
             ('elastic', '', 'isotropic', [V('youngsModulus', 210e9, prior=True, source='EN 1993-1-1 3.2.6', note=VERIFY),
                                           V('poissonsRatio', 0.3, prior=True, source='EN 1993-1-1 3.2.6', note=VERIFY)]),
             ('thermal', '', '', [V('thermalExpansion', 12e-6, prior=True, source='EN 1993-1-1 3.2.6', note=VERIFY)]),
             ('strength', '', '', [V('yieldStrength', 235e6, prior=True, source='EN 10025-2, t <= 16 mm, minimum', note=VERIFY),
                                   V('tensileStrength', low=360e6, high=510e6, prior=True, source='EN 10025-2', note=VERIFY)])]
         + fatigue_detail_sections()),
    dict(name='steel-s355', display_name='Structural steel S355', kind='pure', category='structural', aliases=['s355', 's355j2'],
         tags=['metal', 'steel', 'structural', 'mech'], description='EN 10025-2 non-alloy structural steel.',
         sections=[
             ('physical', '', '', [V('density', 7850.0, prior=True, source='EN 1993-1-1 3.2.6', note=VERIFY)]),
             ('elastic', '', 'isotropic', [V('youngsModulus', 210e9, prior=True, source='EN 1993-1-1 3.2.6', note=VERIFY),
                                           V('poissonsRatio', 0.3, prior=True, source='EN 1993-1-1 3.2.6', note=VERIFY)]),
             ('thermal', '', '', [V('thermalExpansion', 12e-6, prior=True, source='EN 1993-1-1 3.2.6', note=VERIFY)]),
             ('strength', '', '', [V('yieldStrength', 355e6, prior=True, source='EN 10025-2, t <= 16 mm, minimum', note=VERIFY),
                                   V('tensileStrength', low=470e6, high=630e6, prior=True, source='EN 10025-2', note=VERIFY)])]
         + fatigue_detail_sections()),
    dict(name='steel-sphc', display_name='Hot-rolled steel sheet SPHC', kind='pure', category='structural', aliases=['sphc'],
         tags=['metal', 'steel', 'sheet', 'mech'], description='JIS G 3131 commercial hot-rolled sheet (Misumi steel plates).',
         sections=[
             ('physical', '', '', [V('density', 7850.0, prior=True, source='typical carbon steel')]),
             ('elastic', '', 'isotropic', [V('youngsModulus', 205e9, prior=True, source='typical carbon steel'), V('poissonsRatio', 0.29, prior=True, source='typical carbon steel')]),
             ('strength', '', '', [V('tensileStrength', 270e6, prior=True, source='JIS G 3131 SPHC minimum', note=VERIFY)])]),
    dict(name='pa6-gf30', display_name='PA6 with 30 % short glass fibre', kind='composite', category='composite', aliases=['pa6gf30', 'pa-gf30'],
         tags=['polymer', 'fibre-reinforced', 'composite', 'mech'], description='Injection-moulded glass-filled nylon (brackets, glass-filled nylon profiles).',
         constituents=[('pa6', 'matrix', -1, 0.70, '', '', 'GF30 = 30 wt% glass by designation'),
                       ('glass-fibre', 'fibre', -1, 0.30, 'short-fibre', 'random-2d', 'GF30 = 30 wt% glass by designation')],
         sections=[
             ('physical', '', '', [V('density', 1360.0, prior=True, source='typical PA6-GF30 datasheet value', note='verify against the supplier datasheet')]),
             ('elastic', 'dry', 'isotropic', [V('youngsModulus', 9.5e9, prior=True, source='typical PA6-GF30, dry as moulded', note='verify against the supplier datasheet'),
                                              V('poissonsRatio', 0.35, prior=True, source='typical')]),
             ('elastic', 'conditioned', 'isotropic', [V('youngsModulus', 6.2e9, prior=True, source='typical PA6-GF30, conditioned (ISO 1110)', note='verify'),
                                                      V('poissonsRatio', 0.38, prior=True, source='typical')]),
             ('strength', 'dry', '', [V('tensileStrength', 185e6, prior=True, source='typical PA6-GF30, dry', note='verify')]),
             ('strength', 'conditioned', '', [V('tensileStrength', 115e6, prior=True, source='typical PA6-GF30, conditioned', note='verify')])]),
]

# printed orientation knock-downs (Polari knobs, stated as assumptions until measured coupons replace them)
PRINT_FACTORS = {'printed-XY': dict(E=0.95, strength=0.85), 'printed-Z': dict(E=0.80, strength=0.55)}


def printed_sections(E, nu, uts):
    """elastic / strength sections per printed orientation (bulk value x the PRINT_FACTORS knob) + the fdm-print route."""
    note = 'knob: bulk prior x %s (FDM orientation knock-down, assumption until coupons are measured)'
    out = []
    for cond, f in PRINT_FACTORS.items():
        out += [('elastic', cond, 'isotropic', [
            V('youngsModulus', E * f['E'], basis='knob', prior=True, note=note % f['E']),
            V('poissonsRatio', nu, basis='knob', prior=True, note='bulk value')]),
            ('strength', cond, '', [V('tensileStrength', uts * f['strength'], basis='knob', prior=True, note=note % f['strength'])]),
            ('process', 'fdm-print', 'fdm-print', [])]
    return out

# extra values for migrated materials (added only where the option holds no value for that key)
EXTRA_VALUES = {
    'stainless-304': [('thermal', '', '', [V('thermalConductivity', 15.0, prior=True, source='EN 10088-1 Annex E typical', note=VERIFY),
                                           V('thermalExpansion', 16.0e-6, prior=True, source='EN 10088-1 Annex E typical, 20-100 C', note=VERIFY)])],
    'aluminium-6063': [('strength', 'T6', '', [V('yieldStrength', 214e6, prior=True, source='Aluminum Association typical 6063-T6', note=VERIFY),
                                               V('tensileStrength', 241e6, prior=True, source='Aluminum Association typical 6063-T6', note=VERIFY)]),
                       ('process', 'extrusion', 'extrusion', [])],
}

# jgn owed data (2026-12-11), each read from the source on that day:
AA_1967_LAYOUT = ('Aluminum Association, Aluminum Construction Manual, Specifications for Aluminum Structures (1967; '
                  'incorporated by reference in 24 CFR 200 Subpart S)' 
    ', section 6.1 b "Laying Out": "The coefficient of expansion shall be taken as 0.000012 per degree Fahrenheit" '
    '(scope 1.1 covers 6061-T6 and 6063-T5 / -T6; https://law.resource.org/pub/us/cfr/ibr/001/aa.construct.manual.1967.pdf)')
WP_LEADSCREW = ('Wikipedia, "Leadscrew", table "Coefficient of friction for leadscrew threads" (after Shigley p. 408 and '
                'Machinery\'s Handbook 30th ed. pp. 1800-1805), revision 1372857424 (2026-09-02), CC BY-SA 4.0: steel '
                'screw / steel nut, machine oil, 0.11-0.17')
OWED_VALUES = {
    name: [('thermal', '', '', [V('thermalExpansion', 12e-6 * 9.0 / 5.0, source=AA_1967_LAYOUT,
                                  note='the specification\'s layout value for its alloys (0.000012 /F = 21.6e-6 /K); a '
                                       'design value, not a measured temperature curve')])]
    for name in ('aluminium-6061-t6', 'aluminium-6063')}
OWED_VALUES['carbon-steel'] = [('tribology', 'machine-oil', '', [
    V('frictionKineticSelf', low=0.11, high=0.17, source=WP_LEADSCREW,
      note='screw-thread sliding with machine oil; for an oiled pin or pad a stated analogue, not a journal-bearing test')])]


# cite-1 (AI-Notes/evaluations/PRINTED_MATERIAL_DATA_R1.md): metal values READ from a named standard on 2026-11-28.
# core_seed_rows adds CITED_VALUES (and material_printing.cited_printed_values) BEFORE the priors, so for the same
# material / key / condition the cited row governs and the prior it replaces is written into its notes; the prior
# entries above stay where they are.
AA_1967 = ('Aluminum Association, Aluminum Construction Manual, Specifications for Aluminum Structures (second printing Nov '
           '1968; incorporated by reference in 24 CFR 200 Subpart S), Table 3.3.1a "Minimum mechanical properties for '
           'aluminum alloys" (https://law.resource.org/pub/us/cfr/ibr/001/aa.construct.manual.1967.pdf, read 2026-11-28)')
ASM_AA = ('ASM / MatWeb material data sheets "Aluminum 6063-T5" and "Aluminum 6063-T6", values marked "AA; Typical" '
          '(copies at https://www.aerospacemetals.com/wp-content/uploads/2023/06/Aluminum-6063-T5.pdf and ...-6063-T6.pdf, '
          'read 2026-11-28)')
EC9_GITTER = ('EN 1999-1-1 Table 3.2b and EN 755-2 Table 37 (EN AW-6060), as reproduced in R. Gitter, "Design of Aluminium '
              'structures: Selection of Structural Alloys", EUROCODES Background and Applications workshop, Brussels 2008, '
              'Tables A.3 / A.4 (https://www.is-argebau.de/Dokumente/42310430.pdf, read 2026-11-28)')
EC9_SHEAR = ('EN 1999-1-1 clause 6.2.6, design shear resistance V_Rd = A_v f_o / (sqrt(3) gamma_M1), as quoted in European '
             'Aluminium, "Design of aluminium structures: Introduction to Eurocode 9 with worked examples", Nov 2020, p. 40 '
             '(https://european-aluminium.eu/wp-content/uploads/2022/08/design-of-aluminium-structure-introduction-to-'
             'eurocode-9-with-worked-examples-1.pdf, read 2026-11-28)')
KSI = 6894757.29
CITED_VALUES = {
    'aluminium-6063': [
        ('strength', '', '', [V('shearStrength', 13 * KSI, source=AA_1967, cond={'temper': 'T5', 'product': 'extrusions',
                                                                                  'thickness_in': 'up thru 0.500', 'basis': 'minimum expected'},
                                note='AA 1967 Table 3.3.1a row "6063-T5 Extrusions up thru 0.500": Ftu 22, Fty 16, Fcy 16, Fsu 13, '
                                     'Fsy 9, Fbu 46, Fby 26 ksi; Fsu = 13 ksi x 6.894757 MPa/ksi = 89.63 MPa (minimum expected; '
                                     'over 0.500 in: 12 ksi). The unconditioned 6063 section is T5 (the registry values are '
                                     '6063-T5). ASM/MatWeb "AA; Typical" 6063-T5 shear strength 117 MPa (17000 psi) is higher: '
                                     'the minimum is entered. Old edition: the current Aluminum Design Manual was not read.')]),
        ('strength', 'T6', '', [V('shearStrength', 19 * KSI, source=AA_1967, cond={'temper': 'T6', 'product': 'extrusions',
                                                                                     'thickness_in': 'all', 'basis': 'minimum expected'},
                                  note='AA 1967 Table 3.3.1a row "6063-T6 Extrusions All": Ftu 30, Fty 25, Fcy 25, Fsu 19, Fsy 14, '
                                       'Fbu 63, Fby 40 ksi; Fsu = 19 ksi = 131.0 MPa (minimum expected). ASM/MatWeb "AA; Typical" '
                                       '6063-T6: 152 MPa (22000 psi); the minimum is entered.')])],
    'aluminium-6060': [
        ('strength', 'T66', '', [
            V('yieldStrength', 150e6, source=EC9_GITTER, cond={'product': 'EP (extruded profile)', 'thickness_mm': '3 < t <= 25'},
              note='EN 1999-1-1 Table 3.2b row 6060 T66 EP 3 < t <= 25: f_o 150, f_u 195 N/mm2 (t <= 3: 160 / 215); EN 755-2 '
                   'Table 37 extruded profile T66 3 < e <= 25: Rp0,2 150, Rm 195 MPa. Confirms the temper label of the Hydro row '
                   'that was a prior. The thicker band (lower values) is entered.'),
            V('tensileStrength', 195e6, source=EC9_GITTER, cond={'product': 'EP (extruded profile)', 'thickness_mm': '3 < t <= 25'},
              note='as yieldStrength: f_u 195 N/mm2 (t <= 3: 215).'),
            V('shearStrength', 150e6 / 3 ** 0.5, basis='derived', source=EC9_SHEAR + '; f_o from ' + EC9_GITTER,
              note='DERIVED, a stand-in: no ultimate shear strength of 6060 was found in a source that could be opened. EN 1999-1-1 '
                   '6.2.6 resists shear with f_o / sqrt(3) (a shear YIELD, von Mises): 150 / 1.7320508 = 86.60 MPa. It is below '
                   'any ultimate shear strength, so a thread-strip check against it is conservative; replace it with a cited '
                   'ultimate value when one is read.')]),
        ('strength', 'T5', '', [
            V('shearStrength', 120e6 / 3 ** 0.5, basis='derived', source=EC9_SHEAR + '; f_o = the T5 yieldStrength held (Hydro, EN 755-2)',
              note='DERIVED stand-in as for T66: f_o / sqrt(3) = 120 / 1.7320508 = 69.28 MPa (t <= 5 mm); a shear yield, below '
                   'the ultimate.')])],
}


# mat-9: deliberate absences (not gaps). (material or material_class, section, condition, reason)
NOT_APPLICABLE = [
    ('@coating', 'elastic', '', 'a surface coating, not a bulk structural material: use the substrate'),
    ('@coating', 'strength', '', 'a surface coating, not a bulk structural material: use the substrate'),
    ('@additive', 'elastic', '', 'a compounding additive, not a material a part is made of'),
    ('@additive', 'strength', '', 'a compounding additive, not a material a part is made of'),
    ('glass-pu-pultruded', 'process', 'casting', 'thermoset pultrusion: cannot be re-melted or cast'),
    ('glass-pu-pultruded', 'process', 'fdm-print', 'thermoset pultrusion: cannot be re-melted or printed'),
    ('glass-pu-pultruded', 'process', 'extrusion', 'made by pultrusion, not extrusion'),
]


def core_seed_rows(options):
    """{class: rows} for MaterialsScienceMaterial, MaterialConstituent, MaterialSection, MaterialPropertyValue,
    MaterialInteraction (mat-11)."""
    out = {'MaterialsScienceMaterial': [], 'MaterialConstituent': [], 'MaterialSection': [], 'MaterialPropertyValue': []}

    cited = {}                                          # cite-1: value-row name -> the cited row that governs it

    def add_sections(material, sections, contributed='mech', axes='', governing=False):
        for section, condition, model, values in sections:
            srow, vrows = section_seed_rows(material, section, values, condition=condition, model=model, contributed_by=contributed,
                                            axes_note=axes, provenance_id=PROV)
            if srow['name'] in {r['name'] for r in out['MaterialSection']}:
                have = {r['name'] for r in out['MaterialPropertyValue']}
                for v in vrows:                         # a prior for a key a cited row already holds: say what it replaced
                    held = cited.get(v['name'])
                    if held is not None and v['name'] in have and 'supersedes' not in held['notes']:
                        was = ('%g..%g' % (v['low'], v['high'])) if v['kind'] == 'range' else '%g' % v['value']
                        held['notes'] += ' [supersedes the %s%s value %s %s: %s]' % (
                            v['basis'], ' prior' if v['is_prior'] else '', was, v['unit'], v['notes'] or v['source'])
                vrows = [v for v in vrows if v['name'] not in have]
            else:
                out['MaterialSection'].append(srow)
            out['MaterialPropertyValue'].extend(vrows)
            if governing:
                cited.update({v['name']: v for v in vrows})
    by_name = {}
    for opt in options:
        msm, by_section = _option_core(opt)
        out['MaterialsScienceMaterial'].append(msm)
        by_name[msm['name']] = by_section
        model = {'elastic': 'isotropic'}
        add_sections(msm['name'], [(sec, '', model.get(sec, ''), vals) for sec, vals in sorted(by_section.items())])
    from mech.custom.material_printing import CLASS_DEFAULTS, cited_printed_values, fdm_process_values, printing_new_materials
    for name, secs in list(CITED_VALUES.items()) + list(cited_printed_values().items()):   # cite-1: before the priors
        add_sections(name, secs, governing=True)
    for name, secs in OWED_VALUES.items():                 # cited: before the priors, like CITED_VALUES
        add_sections(name, secs, governing=True)
    for name, extra in EXTRA_VALUES.items():
        add_sections(name, extra)
    from mech.custom.material_gears import gear_composition_sections     # msd-0: element windows (stainless)
    composition_later = gear_composition_sections()
    for base in ('pla', 'petg', 'abs'):                 # printed orientations, from the bulk prior and stated knobs (abs: dma-8)
        vals = {v['property']: v for v in by_name[base].get('elastic', []) + by_name[base].get('strength', [])}
        add_sections(base, printed_sections(vals['youngsModulus']['value'], vals['poissonsRatio']['value'],
                                            vals['tensileStrength']['value']))
    for base in CLASS_DEFAULTS:                         # dma-8: process@fdm-print values from the printable reference classes
        add_sections(base, [('process', 'fdm-print', 'fdm-print', fdm_process_values(base))])
    classes = {CORE_NAMES[o['name']]: o['material_class'] for o in options}
    for who, section, condition, reason in NOT_APPLICABLE:
        targets = [n for n, c in classes.items() if '@' + c == who] if who.startswith('@') else [who]
        for t in targets:
            srow, _ = section_seed_rows(t, section, [], condition=condition, contributed_by='mech', provenance_id=PROV,
                                        status='not-applicable')
            srow['notes'] = reason
            out['MaterialSection'] = [r for r in out['MaterialSection'] if r['name'] != srow['name']] + [srow]
            out['MaterialPropertyValue'] = [v for v in out['MaterialPropertyValue'] if v['section_name'] != srow['name']]
    from mech.custom.material_gears import gear_new_materials     # orl-gear: the food-equipment gear shortlist
    from mech.custom.material_woods import wood_new_materials     # bpc-3: clear-wood species for veneer plies
    from mech.custom.material_plants import plant_new_materials   # the starter plant set (2026-12-11)
    from mech.custom.material_enamels import enamel_new_materials  # wire enamels by thermal class (2026-12-17)
    from mech.custom.material_kit_parts import kit_part_new_materials   # mkw-1: what kit parts are made of
    for m in (NEW_MATERIALS + printing_new_materials() + gear_new_materials() + wood_new_materials()
              + plant_new_materials() + enamel_new_materials() + kit_part_new_materials()):
        out['MaterialsScienceMaterial'].append(dict(
            name=m['name'], display_name=m['display_name'], description=m['description'], material_kind=m['kind'],
            category=m['category'], tags_json=json.dumps(sorted(m['tags'])), aliases_json=json.dumps(m['aliases']), provenance_id=PROV))
        for (cname, role, vf, wf, form, orient, src) in m.get('constituents', []):
            out['MaterialConstituent'].append(dict(
                name='%s|%s' % (m['name'], cname), material_name=m['name'], constituent_name=cname, role=role, volume_fraction=float(vf),
                weight_fraction=float(wf), form=form, orientation=orient, basis='cited' if wf >= 0 or vf >= 0 else 'undetermined',
                source=src, provenance_id=PROV))
        add_sections(m['name'], m['sections'], axes=m.get('axes', ''))
    for name, secs in composition_later.items():       # after NEW_MATERIALS, so the gear rows exist
        add_sections(name, secs)
    friction_interaction_rows(options, out)
    cited_friction_rows(out)                           # mj-4: cited values govern the mirror's priors
    return out


def friction_interaction_rows(options, out):
    """mat-11: MechMaterialOption friction_json (the mirror, kept) -> the core. A material against itself becomes its
    own frictionStaticSelf / frictionKineticSelf (tribology section; a '@<state>' key such as '@rolling' becomes the
    section condition); two materials become MaterialInteraction rows (kind friction, mu_static / mu_kinetic, pair
    sorted). Each keeps the mirror's basis: a 'knob' tag -> basis knob, else basis_of(tag); 'prior' / 'knob' -> is_prior.
    A pair written from both sides must agree (it is one physical pair); a disagreement raises."""
    from materialsScience.material_view import interaction_seed_row
    out.setdefault('MaterialInteraction', [])
    pairs = {r['name']: r for r in out['MaterialInteraction']}
    sections = {r['name'] for r in out['MaterialSection']}
    for opt in options:
        fj = json.loads(opt['properties_json']).get('friction_json') or {}
        for key, e in sorted((fj.get('value') or {}).items()):
            counter, _, state = key.partition('@')
            a, b = CORE_NAMES[opt['name']], CORE_NAMES[counter]
            tag = e.get('basis') or fj.get('provenance') or ''
            basis = 'knob' if 'knob' in tag else basis_of(tag)
            prior = 'prior' in tag or 'knob' in tag
            src = 'mech MechMaterialOption %s friction_json[%s] (%s)' % (opt['name'], key, tag)
            vals = (('mu_static', 'frictionStaticSelf', e['mu_static']), ('mu_kinetic', 'frictionKineticSelf', e['mu_kinetic']))
            if a == b:
                srow, vrows = section_seed_rows(a, 'tribology', [
                    dict(property=sk, value=float(v), basis=basis, is_prior=prior, source=src, notes=e.get('note', ''))
                    for _p, sk, v in vals], condition=state, contributed_by='mech', provenance_id='mat-11-mech-friction')
                if srow['name'] not in sections:
                    sections.add(srow['name'])
                    out['MaterialSection'].append(srow)
                have = {r['name'] for r in out['MaterialPropertyValue']}
                out['MaterialPropertyValue'].extend(v for v in vrows if v['name'] not in have)
                continue
            for p, _sk, v in vals:
                row = interaction_seed_row(a, b, 'friction', p, float(v), state=state, basis=basis, is_prior=prior,
                                           source=src, contributed_by='mech', provenance_id='mat-11-mech-friction',
                                           notes=e.get('note', ''))
                held = pairs.get(row['name'])
                if held is None:
                    pairs[row['name']] = row
                    out['MaterialInteraction'].append(row)
                elif (held['value'], held['basis'], held['is_prior']) != (row['value'], row['basis'], row['is_prior']):
                    raise ValueError('friction_json disagrees across sides for %s: %s vs %s' % (row['name'], held['source'], src))
                else:
                    held['source'] += '; ' + src
                    if row['notes'] and row['notes'] not in held['notes']:
                        held['notes'] = '; '.join(x for x in (held['notes'], row['notes']) if x)
    return out


# mj-4 (2026-12-22): friction values for MuJoCo contact, the LOWEST published static value (the question asked of them
# is whether a part slides off where it was set down), each read from its source and approved by Dustin 2026-12-22.
SANTANA_2021 = ('Santana, Lino Alves, Sabino Netto, "Effect of the angle of the laid-up filaments on the surfaces on the '
                'coefficient of static friction between parts manufactured by extrusion-based 3D printing", Proc. IMechE '
                'Part L 235(6):1351-1367, 2021, doi 10.1177/1464420720978997')
STOIMENOV_2024 = ('Stoimenov, Kandeva, Zagorski, Panev, "Static and Kinetic Friction of 3D Printed Polymers and Composites", '
                  'Tribology in Industry 46(1):97-106, 2024, doi 10.24874/ti.1546.08.23.10')
FRICTION_APPROVED = 'approved by Dustin 2026-12-22 (mj-4)'
AL_ON_PLA_RULE = ('reference estimate (Dustin 2026-12-22): no measurement of PLA on aluminium was found, so the PLA-on-steel '
                  'value stands in. Reason: aluminium, like steel, is far harder and stiffer than PLA (an anodised face is '
                  'aluminium oxide, harder still), so in a dry polymer-on-metal contact the polymer side deforms and shears '
                  'and sets the friction; the counterface roughness matters more than which metal it is. Replace with a '
                  'measurement (inclined plane, mu = tan theta) when one exists.')


def cited_friction_rows(out):
    """mj-4: PLA on itself (its own frictionStaticSelf), PLA on carbon steel (cited pair rows that govern the mirror's
    textbook priors, each naming what it replaced), aluminium on PLA (a DERIVED row per core aluminium material: the
    PLA-on-steel value with its rule, graded provisional by the coverage rules; a held value for the pair wins)."""
    from materialsScience.material_view import interaction_seed_row
    srow, vrows = section_seed_rows('pla', 'tribology', [dict(
        property='frictionStaticSelf', value=0.12, basis='cited', source=SANTANA_2021,
        conditions={'method': 'inclined plane', 'surfaces': 'as-printed FDM faces, filament angles 0 / 45 / 90 deg',
                    'state': 'dry'},
        notes='lowest of the published range 0.12-0.38 (faces with differing filament angles; matching angles '
              'interlock and give the highest); abstract read, the per-combination table not; ' + FRICTION_APPROVED)],
        contributed_by='mech', provenance_id='mj-4-friction')
    if srow['name'] not in {r['name'] for r in out['MaterialSection']}:
        out['MaterialSection'].append(srow)
    have = {r['name'] for r in out['MaterialPropertyValue']}
    out['MaterialPropertyValue'].extend(v for v in vrows if v['name'] not in have)
    rows = out.setdefault('MaterialInteraction', [])
    for prop, val, where in (('mu_static', 0.20, 'Fig. 9: 0.30 / 0.22 / 0.20 at 30 / 50 / 70 N'),
                             ('mu_kinetic', 0.14, 'Fig. 10: 0.23 / 0.18 / 0.14 at 30 / 50 / 70 N')):
        row = interaction_seed_row('pla', 'carbon-steel', 'friction', prop, val, basis='cited', source=STOIMENOV_2024,
                                   conditions={'method': 'pull test, micrometer screw and dynamometer, quasi-static, '
                                               '120 s dwell', 'normal_load_n': 70, 'state': 'dry',
                                               'pla_surface': 'printed, contact face sanded to Ra 0.123 um'},
                                   contributed_by='mech', provenance_id='mj-4-friction',
                                   notes='lowest of %s; %s' % (where, FRICTION_APPROVED))
        for i, held in enumerate(rows):
            if held['name'] == row['name']:
                row['notes'] += ' [supersedes the %s%s value %g: %s]' % (
                    held['basis'], ' prior' if held['is_prior'] else '', held['value'], held['source'])
                rows[i] = row
                break
        else:
            rows.append(row)
    names = {r['name'] for r in rows}
    for m in sorted(r['name'] for r in out['MaterialsScienceMaterial'] if r['name'].startswith('aluminium')):
        row = interaction_seed_row(m, 'pla', 'friction', 'mu_static', 0.20, basis='derived',
                                   source='reference estimate from carbon-steel~pla#friction:mu_static (%s)' % STOIMENOV_2024,
                                   derivation=dict(rule=AL_ON_PLA_RULE, source=FRICTION_APPROVED, inputs=[dict(
                                       material='carbon-steel~pla', property='friction mu_static', basis='cited',
                                       value=0.20)]),
                                   contributed_by='mech', provenance_id='mj-4-friction',
                                   notes='REFERENCE ESTIMATE, not a measurement: ' + AL_ON_PLA_RULE)
        if row['name'] not in names:
            rows.append(row)
    return out


def core_seed_pairs(options):
    from materialsScience.materials_basis import MaterialsScienceMaterial
    from materialsScience.material_sections import MaterialConstituent, MaterialPropertyValue, MaterialSection
    from materialsScience.material_interaction import MaterialInteraction
    rows = core_seed_rows(options)
    return [('MaterialsScienceMaterial', MaterialsScienceMaterial, rows['MaterialsScienceMaterial']),
            ('MaterialConstituent', MaterialConstituent, rows['MaterialConstituent']),
            ('MaterialSection', MaterialSection, rows['MaterialSection']),
            ('MaterialPropertyValue', MaterialPropertyValue, rows['MaterialPropertyValue']),
            ('MaterialInteraction', MaterialInteraction, rows['MaterialInteraction'])]
