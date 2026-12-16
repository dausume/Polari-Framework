"""
@module plant_composites.plant_composites_seed

Seed rows of the plant_composites module (arc bpc, bpc-1). Plan: suite AI-Notes/plans/BINDERLESS_PLANT_COMPOSITES_PLAN.md
§14 rulings D-bpc-1..8; numbers from BINDERLESS_PLANT_COMPOSITES_RESEARCH.md and BINDERLESS_PROCESS_RULES_EVIDENCE.md
(2026-12-10), each with its source and evidence label. Nothing here is invented: a number the research did not give is 0
('not reported') and a limit whose value is not set is status 'open'.

Test-method standards (EN 310 / 319 / 317 / 323 / 322, ISO 16985, EN 314-2, EN 312, ASTM D1037) are seeded as rows of
material_standards' MaterialUseStandard / MaterialUseStandardEdition, not as a class of this module. EN 312 P-type
thresholds are paywalled and unread, so no requirement rows are seeded from them.
"""
import json

from polariNoCode import graph_builder as gb

from plant_composites.objects.composite._shared import CHECKED, PROV


def _j(x):
    return json.dumps(x)


RESEARCH = 'BINDERLESS_PLANT_COMPOSITES_RESEARCH.md (2026-12-10)'
EVIDENCE_FILE = 'BINDERLESS_PROCESS_RULES_EVIDENCE.md (2026-12-10)'
ROSSI = 'https://pmc.ncbi.nlm.nih.gov/articles/PMC12655928/'
PINTIAUX = ('https://bioresources.cnr.ncsu.edu/resources/binderless-materials-obtained-by-thermo-compressive-processing-'
            'of-lignocellulosic-fibers-a-comprehensive-review/')


# ---- feedstocks (plan §3 roster, research ranking, D-bpc-7) -------------------------------------------------------
def _fs(key, display, plant, part, roles, evidence, family='wood', status='candidate', reason='', ruling='', notes=''):
    return dict(name='feedstock:' + key, display_name=display, plant=plant, part=part, roles_json=_j(list(roles)),
                status=status, evidence=evidence, setpoint_family=family, exclusion_reason=reason, ruling=ruling,
                source=RESEARCH, is_prior=True, provenance_id=PROV, notes=notes)


_RICE_REASON = ('D-bpc-7: rice concentrates arsenic and cadmium tracks the grain (shoot/soil As about 0.8 vs 0.2 barley, '
                '0.1 wheat, Williams 2007; straw As up to 91.8 mg/kg, Abedin 2002); arsenic oxide can volatilise from '
                'about 200 C (Helsen 2003). Left out so the press makes no unneeded harmful fumes; native silica also '
                'lowers self-bonding.')

SEED_FEEDSTOCKS = [
    _fs('coconut-husk', 'Coconut husk / coir', 'coconut', 'husk', ('self-bonding-matrix',), 'via-review',
        notes='husk lignin behaves as a thermoset above about 140 C; degrades above 220 C'),
    _fs('bagasse', 'Sugarcane bagasse', 'sugarcane', 'pith-rind', ('self-bonding-matrix',), 'via-review',
        family='straw-grass'),
    _fs('wheat-straw', 'Wheat straw', 'wheat', 'straw', ('self-bonding-matrix', 'bulk-core'), 'demonstrated',
        family='straw-grass', notes='steam-exploded or refined; chloromethane to measure in trials (D-bpc-8)'),
    _fs('hemp-shiv', 'Hemp shiv (hurd)', 'hemp', 'shiv', ('self-bonding-matrix', 'bulk-core'), 'demonstrated',
        family='straw-grass', notes='untreated boards lost integrity in water; steam-exploded boards held'),
    _fs('hemp-bast', 'Hemp bast fibre', 'hemp', 'bast', ('reinforcement',), 'gap', family='straw-grass',
        notes='bast lignin about 2-6 % vs 15-30 % in shiv: reinforcement inside a self-bonding matrix (unproven)'),
    _fs('flax-shive', 'Flax shives', 'flax', 'shiv', ('self-bonding-matrix',), 'demonstrated', family='straw-grass',
        notes='cohesive hardboard, EN 312 P1 (dry); abstract only'),
    _fs('flax-bast', 'Flax bast fibre', 'flax', 'bast', ('reinforcement',), 'gap', family='straw-grass'),
    _fs('kenaf-core', 'Kenaf core', 'kenaf', 'core', ('self-bonding-matrix', 'interlayer-powder'), 'demonstrated',
        family='straw-grass', notes='IB good, TS failed JIS A 5905 at 0.55 g/cm3 (Xu 2003); steam injection cut TS'),
    _fs('kenaf-bast', 'Kenaf bast fibre', 'kenaf', 'bast', ('reinforcement',), 'gap', family='straw-grass'),
    _fs('bamboo', 'Bamboo', 'bamboo', 'culm', ('self-bonding-matrix', 'reinforcement'), 'demonstrated',
        family='straw-grass', notes='best result used sprayed black liquor (natural additive, not strictly binderless)'),
    _fs('miscanthus', 'Miscanthus', 'miscanthus', 'stem', ('bulk-core',), 'demonstrated', family='straw-grass',
        notes='steam explosion 200 C / 6 min optimum (Velasquez 2003); property numbers not retrieved'),
    _fs('corn-stalk', 'Corn stalk', 'maize', 'stalk', ('bulk-core',), 'unverified', family='straw-grass',
        notes='mechanism study only; fungal pretreatment raised MOR 3.4x (numbers unverified)'),
    _fs('switchgrass', 'Switchgrass', 'switchgrass', 'stem', ('bulk-core',), 'gap', family='straw-grass',
        status='gap', notes='no binderless board found'),
    _fs('wood-powder', 'Sawdust / wood powder', 'wood', 'powder', ('self-bonding-matrix', 'interlayer-powder'),
        'via-review', notes='1 mm sugi powder bonds, 10 um does not; sugi powder interlayer met JAS 2nd grade at 200 C'),
    _fs('rice-straw', 'Rice straw', 'rice', 'straw', (), 'via-review', family='straw-grass', status='excluded',
        reason=_RICE_REASON, ruling='D-bpc-7'),
    _fs('rice-husk', 'Rice husk', 'rice', 'husk', (), 'via-review', family='straw-grass', status='excluded',
        reason=_RICE_REASON, ruling='D-bpc-7'),
]


# ---- published results (research table; positive controls) -------------------------------------------------------
def _bm(key, fs, pre, dens, temp, *, dens_hi=0.0, route='binderless', p=0.0, t=0.0, th=0.0, mor=0.0, moe=0.0, ib=0.0,
        ts=0.0, std='', caveat='', ev='demonstrated', src='', url='', via='', year=0, notes=''):
    return dict(name='bench:' + key, feedstock_ref='feedstock:' + fs, pretreatment=pre, bond_route=route,
                density_kg_m3=float(dens), density_high_kg_m3=float(dens_hi), press_temp_C=float(temp),
                pressure_MPa=float(p), press_time_min=float(t), thickness_mm=float(th), mor_MPa=float(mor),
                moe_GPa=float(moe), ib_MPa=float(ib), ts_24h_pct=float(ts), standard_reached=std, caveat=caveat,
                evidence=ev, source=src, source_url=url, via=via, year=year, is_prior=True, provenance_id=PROV,
                notes=notes)


TUPC = 'Tupciauskas et al. 2022, Materials 15:3141'
TUPC_URL = 'https://pmc.ncbi.nlm.nih.gov/articles/PMC9104189/'
SEED_BENCHMARKS = [
    _bm('se-wheat-straw-800', 'wheat-straw', 'steam-explosion 220 C 2 min (log R0 3.83)', 800, 220, th=6, mor=15.5,
        ib=0.64, ts=4, std='EN 312 P3', src=TUPC, url=TUPC_URL, year=2022,
        notes='pressed at 150-220 C; press_temp_C is the top of that range'),
    _bm('se-hemp-shiv-1000', 'hemp-shiv', 'steam-explosion 220 C 2 min (log R0 3.83)', 1000, 220, th=6, mor=18.6,
        moe=4.9, ib=1.24, ts=8, std='EN 312 P3', src=TUPC, url=TUPC_URL, year=2022, notes='density "about 1000"'),
    _bm('se-wheat-straw-1200', 'wheat-straw', 'steam-explosion 220 C 2 min (log R0 3.83)', 1200, 220, th=6, mor=27.5,
        ib=1.45, ts=6, std='hardboard-level (not claimed against a grade)',
        caveat='boards at 1200 kg/m3 blistered and sprang back (vapour could not escape)', src=TUPC, url=TUPC_URL,
        year=2022, notes='values as quoted in plan D-bpc-1; the research summary gives "MOR up to 30 MPa" at 1200'),
    _bm('coconut-husk-1300', 'coconut-husk', 'none (ground husk)', 1300, 180, dens_hi=1400, mor=50, moe=5,
        std='"comparable to commercial panels"', caveat='too hard to nail', ev='via-review',
        src='van Dam et al. 2004, Ind. Crops Prod.',
        url='https://research.wur.nl/en/publications/production-process-for-high-density-high-performance-binderless-b/',
        via='Rossi 2025 (' + ROSSI + ')', year=2004),
    _bm('bagasse-depithed-1350', 'bagasse', 'depithed', 1350, 0, p=25.5, mor=63, ts=7.5, ev='via-review',
        src='Mobarak 1982', url=ROSSI, via='Rossi 2025', year=1982,
        notes='25.5 MPa read as the pressing pressure; press temperature not given in the summary'),
    _bm('bagasse-260C-800', 'bagasse', 'none (pith + rind)', 800, 260, mor=16.6, ib=1.2,
        caveat='about 87 % wet-strength retention; pressed at 260 C, above the D-bpc-4 ceiling (reference only)',
        ev='via-review', src='Nonaka 2013', url=ROSSI, via='Rossi 2025', year=2013),
    _bm('wheat-straw-refined-1119', 'wheat-straw', 'mechanically refined; two-stage press', 1119, 220, p=14, mor=98.7,
        ib=1.6, std='hardboard', src='primary paper not named (via Rossi 2025 review)', url=ROSSI, via='Rossi 2025',
        ev='via-review', notes='year 0: primary source year not given'),
    _bm('hemp-shiv-untreated', 'hemp-shiv', 'none (one-step thermoforming)', 0, 0, mor=27,
        std='"EN 312" (as claimed)', caveat='lost integrity within minutes in water', src='Almusawi et al. 2016',
        url='https://agris.fao.org/search/ar/records/65dfaef44c5aef494fe4516a', year=2016,
        notes='27 MPa is flexural strength'),
    _bm('kenaf-core-steam-injection-550', 'kenaf-core', 'steam-injection pressing', 550, 0, mor=12.6, ib=0.49,
        std='IB met; TS and WA exceeded JIS A 5905', caveat='thickness swelling failed', src='Xu et al. 2003, J Wood Sci',
        url='https://link.springer.com/article/10.1007/s10086-002-0485-7', year=2003),
    _bm('bamboo-soda-black-liquor-850', 'bamboo', 'soda-pulped fibre, sprayed black liquor', 850, 200,
        route='natural-additive', mor=16.9, moe=3.25, ib=0.27, std='EN 622-5 HDF MOE met; HDF IB (0.65 MPa) failed',
        src='Bahari et al. 2022, J. Renew. Mater.', url='https://techscience.com/jrm/v10n10/48187/html', year=2022),
    _bm('wood-powder-se-softwood', 'wood-powder', 'steam-explosion (softwood)', 0, 0, ib=3.7, ev='via-review',
        src='Salvado 2003', url=PINTIAUX, via='Pintiaux 2015', year=2003),
    _bm('rice-straw-untreated-800', 'rice-straw', 'none', 800, 0, mor=13, ib=0.3, ev='via-review',
        src='primary paper not named (via Rossi 2025 review)', url=ROSSI, via='Rossi 2025',
        notes='feedstock excluded (D-bpc-7): reference only'),
    _bm('rice-straw-110C-1101', 'rice-straw', 'fine particles; 110 C low-temperature route', 1101, 110, mor=18,
        ev='via-review', src='Ferrandez-Garcia 2017', url=ROSSI, via='Rossi 2025', year=2017,
        notes='feedstock excluded (D-bpc-7): reference only'),
    _bm('rice-husk-1400', 'rice-husk', 'hot-water pretreated, < 0.038 mm', 1400, 0, mor=21, ev='via-review',
        src='primary paper not named (via Rossi 2025 review)', url=ROSSI, via='Rossi 2025',
        notes='feedstock excluded (D-bpc-7): reference only'),
    _bm('wood-ca-sucrose-800', 'wood-powder', 'none; citric acid : sucrose 25:75 at 30 wt %', 800, 200,
        route='bio-adhesive', t=10, mor=20.6, moe=4.6, ib=1.6, ts=11.9, std='JIS A 5908 type 18',
        src='Umemura, Sugihara, Kawai 2013, J. Wood Sci. 59:203-208, doi:10.1007/s10086-013-1326-6',
        url='https://doi.org/10.1007/s10086-013-1326-6', year=2013, notes='wood particles; ' + EVIDENCE_FILE),
]


# ---- process limits (D-bpc-4, D-bpc-8, evidence §1.4 / §4) ---------------------------------------------------------
def _lim(key, value, unit, hard, status, ruling, reason, *, family='any', high=0.0, src=EVIDENCE_FILE, notes=''):
    suffix = '' if family == 'any' else ':' + family
    return dict(name='limit:' + key + suffix, key=key, value=float(value), high=float(high), unit=unit,
                setpoint_family=family, hard=hard, status=status, ruling=ruling, reason=reason, source=src,
                is_prior=True, provenance_id=PROV, notes=notes)


SEED_PROCESS_LIMITS = [
    _lim('platen_setpoint_max_C', 220, 'C', False, 'ruled-numbers-proposed', 'D-bpc-4',
         'operating ceiling: 65-95 K below tar onset, >= 165 K below PAH formation'),
    _lim('platen_setpoint_max_C', 200, 'C', False, 'ruled-numbers-proposed', 'D-bpc-8', family='straw-grass', high=210,
         reason='straw and grass are more reactive and make about 4x more PAH than wood at equal char temperature '
                '(Keiluweit); 200-210 C until trials show chloromethane and charring stay absent'),
    _lim('hard_abort_C', 235, 'C', True, 'ruled-numbers-proposed', 'D-bpc-4',
         'any measured platen or mat temperature above it aborts the cycle; 15 K below glowing ignition (~250 C)'),
    _lim('review_exception_C', 250, 'C', True, 'ruled-numbers-proposed', 'D-bpc-4',
         'nothing at or above 250 C without a reviewed exception: a fire limit (glowing ignition), not only chemistry'),
    _lim('time_above_210C_max_min', 0, 'min', True, 'open', 'D-bpc-8',
         'time-at-temperature cap per recipe (cumulative mat-surface minutes above 210 C); each recipe states its own, '
         'set from the longest cycle in the qualified recipe', notes='value not set: no recipe qualified yet'),
    _lim('no_hot_stacking', 1, 'flag', True, 'ruled', 'D-bpc-8',
         'cool boards before stacking (prevents smouldering, i.e. uncontrolled pyrolysis); log core temperature at '
         'unloading', notes='Dustin 2026-12-10: "sure no stacking of hot boards"'),
    _lim('fume_chain_required', 1, 'flag', True, 'ruled', 'D-bpc-5',
         'a press without a qualified fume chain (capture, condense, biofilter, polish, monitor) cannot produce '
         'qualified boards'),
    _lim('bioglue_ca_temp_max_C', 200, 'C', True, 'ruled-numbers-proposed', 'D-bpc-8',
         'citric-acid glues: anhydride vapour (sensitisers) rises with temperature; 200 C / 10 min is the effective '
         'recipe in the cited studies'),
    _lim('bioglue_ca_time_max_min', 10, 'min', True, 'ruled-numbers-proposed', 'D-bpc-8',
         'citric-acid glue press time ceiling (with the fume chain on)'),
]


# ---- byproducts (D-bpc-8 table) -----------------------------------------------------------------------------------
def _bp(key, compounds, treatment, fate, verdict, prevented=(), notes=''):
    return dict(name='byproduct:' + key, compounds=compounds, treatment=treatment, fate_if_leaked=fate,
                verdict=verdict, prevented_by_json=_j(['limit:' + p for p in prevented]), ruling='D-bpc-8',
                source=EVIDENCE_FILE, is_prior=True, provenance_id=PROV, notes=notes)


SEED_BYPRODUCTS = [
    _bp('press-vocs', 'acetic / formic acid, methanol, furfural, natural formaldehyde, terpenes',
        'condensate (biologically treated) + biofilter; methanol slips most, so the biofilter is sized to it',
        'break down in hours to about 12 days; biodegradable', 'allowed-captured',
        notes='always emitted: binderless bonding relies on hemicellulose breakdown (190-220 C); alarm on formaldehyde '
              '(0.3 ppm EU) and furfural (0.2 ppm ACGIH)'),
    _bp('citric-anhydrides', 'cis-aconitic, itaconic / citraconic anhydride (citric-acid glues)',
        'hydrolyse to the acids -> biofilter / condensate', 'hydrolyse in moist air -> biodegradable acids',
        'allowed-under-limit', ('bioglue_ca_temp_max_C', 'bioglue_ca_time_max_min', 'fume_chain_required'),
        notes='respiratory and skin sensitisers as a class: protect workers'),
    _bp('chloromethane', 'chloromethane (heated straw)', 'biofilter removal unknown',
        'natural breakdown about 1 year (OH radicals); ozone-depleting', 'unproven',
        ('platen_setpoint_max_C:straw-grass',), notes='measure in straw trials; straw stays under its limits until it '
                                                     'passes'),
    _bp('pah-tar-dioxin-arsenic', 'PAHs, tars, dioxins, arsenic oxide', 'not reliably', 'persistent / toxic',
        'must-not-produce', ('platen_setpoint_max_C', 'hard_abort_C', 'review_exception_C', 'time_above_210C_max_min',
                             'no_hot_stacking'),
        notes='also prevented by the feedstock exclusions (D-bpc-7)'),
]


# ---- capability levels (plan §11 + research verdicts) -------------------------------------------------------------
def _lv(n, title, desc, verdict, gate, equipment):
    return dict(name='level:L%d' % n, level=n, title=title, description=desc, research_verdict=verdict, gate=gate,
                equipment=equipment, validated=n == 0, is_prior=True, provenance_id=PROV,
                notes='L0 uses bought, already-qualified boards' if n == 0 else '')


SEED_LEVELS = [
    _lv(0, 'Commercial materials', 'bought plywood, hardwood and engineered boards while local capability grows',
        'acceptable intermediate (plan §1)', 'none: bought boards carry their own grade', 'none'),
    _lv(1, 'Binderless fibreboards', 'small panels from agricultural remnants, random fibres',
        'supported: fibre boards reach EN 312 P3 / hardboard; boards <= 800 kg/m3 are weak without steam',
        'reproduce a published positive control, then a qualified recipe passing density, MC, MOR/MOE, IB, TS/WA 24 h',
        'coupon press 20-50 t with heated platens + logging; steam pretreatment vessel (D-bpc-1); fume chain'),
    _lv(2, 'Oriented fibre composites', 'controlled fibre alignment and directional properties',
        'weakly supported: the only cross-oriented binderless strand board (oil palm) had TS 79 % (Widyorini 2024)',
        'research, not a base level: show oriented boards meet the L1 test set in both directions',
        'L1 + fibre aligner'),
    _lv(3, 'Cross-laminated composites', 'multilayer panels with independent ply orientations',
        'risky as one thick press: thicker boards lose IB and blister; build thickness from thin sheets',
        'stack lamination test: re-pressed thin sheets (with / without powder interlayer) vs one thick board, IB + '
        'wet delamination', 'multi-opening press for thin standard sheets (PLY-S / PLY-M)'),
    _lv(4, 'Hardwood-faced composites', 'hardwood veneer faces on a plant-fibre core',
        'undemonstrated for 1 mm faces; intact-veneer self-bonding needs about 250 C (outside D-bpc-4)',
        'face bond passes EN 314-2 class 1 / 2 pretreatment at <= 220 C (powder interlayer or bio-glue fallback)',
        'L3 press; veneer bought or sliced (veneer lathe optional, D-bpc-3)'),
    _lv(5, 'Mineral-reinforced composites', 'basalt / glass fibre, clay, silica and other mineral additions',
        'contradicted as bulk fillers in self-bonded boards; works as faces (geopolymer / kaolin) or in an inorganic '
        'matrix', 'IB-vs-loading series (0, 2, 5, 10 %) per additive, defaulting to "expected to weaken"',
        'L1 press + mineral handling'),
    _lv(6, 'Functionally graded composites', 'spatially varied mechanical, thermal, electrical and surface properties',
        'no evidence yet', 'each graded layer qualified on its own before combining', 'all of the above'),
]


# ---- test-method standards, as material_standards rows -------------------------------------------------------------
def _std(key, designation, title, issuer, kind, url, notes=''):
    return dict(name=key, designation=designation, title=title, issuer=issuer, kind=kind, jurisdiction=(
        'international' if issuer in ('ISO', 'ASTM International') else 'EU' if issuer == 'CEN' else 'JP'),
        domains_json=_j(['wood-based-panels', 'test-method' if kind == 'consensus-standard' else 'panel-specification']),
        home_url=url, is_prior=True, provenance_id=PROV, notes=notes)


def _ed(key, edition, printed, year, status, url, note):
    return dict(name='%s@%s' % (key, edition), standard_ref=key, edition=printed, year=year, published='',
                status=status, status_checked=CHECKED, supersedes_ref='', source_url=url, source_note=note,
                read_status='summary-only', is_prior=True, provenance_id=PROV, notes='arc bpc test method')


NBS_310 = 'https://www.thenbs.com/PublicationIndex/documents/details?Pub=BSI&DocID=285168'
SEED_TEST_STANDARDS = [
    _std('en-310', 'EN 310', 'Wood-based panels: determination of modulus of elasticity in bending and of bending '
         'strength', 'CEN', 'consensus-standard', NBS_310, 'strip 50 mm wide, span 20 x thickness'),
    _std('en-319', 'EN 319', 'Particleboards and fibreboards: determination of tensile strength perpendicular to the '
         'plane of the board (internal bond)', 'CEN', 'consensus-standard',
         'https://www.nen.nl/en/nen-en-319-1993-en-10374', '50 x 50 mm specimens failing in 60 +/- 30 s'),
    _std('en-317', 'EN 317', 'Particleboards and fibreboards: determination of swelling in thickness after immersion '
         'in water', 'CEN', 'consensus-standard', 'https://www.nen.nl/en/nen-en-317-1993-en-10328'),
    _std('en-312', 'EN 312', 'Particleboards: specifications (types P1-P7)', 'CEN', 'material-specification',
         'https://www.evs.ee/en/evs-en-312-2010', 'P-type thresholds paywalled and unread: no requirement rows'),
    _std('en-314-2', 'EN 314-2', 'Plywood: bonding quality, requirements (bond classes 1-3)', 'CEN',
         'material-specification', 'https://apawood-europe.org/official-guidelines/european-standards/individual-'
         'standards/en-314-2/', 'class 1 cold soak, class 2 6 h boil, class 3 boil-dry-boil'),
    _std('iso-16985', 'ISO 16985', 'Wood-based panels: determination of dimensional changes associated with changes in '
         'relative humidity', 'ISO', 'consensus-standard', 'https://www.iso.org/standard/32842.html'),
    _std('astm-d1037', 'ASTM D1037', 'Evaluating properties of wood-base fiber and particle panel materials',
         'ASTM International', 'consensus-standard', 'https://standards.iteh.ai/catalog/standards/astm/'
         '0112d9b4-84fb-41c9-adb8-1365bca15ef4/astm-d1037-12-2020'),
]
SEED_TEST_EDITIONS = [
    _ed('en-310', '1993', 'EN 310:1993', 1993, 'current', NBS_310,
        'listed current; not replaced by EN 326 or EN 789; not cited in the EU OJ for CE marking (WPIF)'),
    _ed('en-319', '1993', 'EN 319:1993', 1993, 'current', 'https://www.nen.nl/en/nen-en-319-1993-en-10374',
        'NEN listing'),
    _ed('en-317', '1993', 'EN 317:1993', 1993, 'current', 'https://www.nen.nl/en/nen-en-317-1993-en-10328',
        'reconfirmed 2025 (NEN)'),
    _ed('en-312', '2010', 'EN 312:2010', 2010, 'current', 'https://www.evs.ee/en/evs-en-312-2010', 'EVS listing'),
    _ed('en-314-2', '1993', 'EN 314-2:1993', 1993, 'current', 'https://apawood-europe.org/official-guidelines/'
        'european-standards/individual-standards/en-314-2/', 'APA Europe summary of the three bond classes'),
    _ed('iso-16985', '2003', 'ISO 16985:2003', 2003, 'current', 'https://www.iso.org/standard/32842.html',
        'reconfirmed by ISO'),
    _ed('astm-d1037', '12-2020', 'ASTM D1037-12 (reapproved 2020)', 2012, 'current', 'https://standards.iteh.ai/'
        'catalog/standards/astm/0112d9b4-84fb-41c9-adb8-1365bca15ef4/astm-d1037-12-2020', 'iTeh listing'),
]


# ---- read-only analyses -------------------------------------------------------------------------------------------
_A = (
    ('bpc-press-force', 'press_force', {'panel_x_mm': 'panel length', 'panel_y_mm': 'panel width',
                                         'pressure_MPa': 'specific pressure (default 5)'},
     'Press force for a panel at a pressure (tonnes-force and kN), plus the plw laser sheets PLY-S / M / L for scale.'),
    ('bpc-press-run-check', 'press_run_check', {'run': 'PlantCompositePressRun name'},
     'Is a press run\'s product qualified? Checks the run against every process limit (temperature ceiling and abort, '
     'straw setpoint, time at temperature, hot stacking, fume chain, smoke alarm). Unset limits report unknown.'),
    ('bpc-layup-check', 'layup_check', {'layup': 'PlantCompositeLayup name'},
     'A formulation against the rules before pressing: excluded or gap feedstocks, symmetry about the mid-plane, ply '
     'thickness sum, recipe temperature vs the limits for its feedstock family, press force, areal mass.'),
    ('bpc-feedstock-rank', 'feedstock_rank', {},
     'Feedstocks ranked by binderless evidence, with their best published result; excluded ones listed with reasons.'),
    ('bpc-benchmark-limits', 'benchmark_limits', {},
     'Which published results were made inside our process limits (usable as positive controls) and which are '
     'reference only.'),
    ('bpc-coupon-plan', 'coupon_plan', {'board_x_mm': 'board length (default 200)', 'board_y_mm': 'board width '
                                        '(default 200)', 'thickness_mm': 'board thickness (default 6)',
                                        'kerf_mm': 'cut kerf between coupons (default 0 = not included)'},
     'The minimum coupon test set cut from one small board: EN 310 strips, EN 319 / EN 317 squares, and how many fit.'),
    ('bpc-factorial', 'factorial', {'factors_json': 'JSON {factor: [low, high]} (default: the research 2^3)'},
     'A two-level full factorial run table (2^k runs, standard order) for a press campaign.'),
    ('bpc-layup-results', 'layup_results', {'layup': 'PlantCompositeLayup name'},
     'The measured properties of a formulation (bpc-2): each test result checked (method fits the property, '
     'specimens stated, press run qualified), pooled per property, the L1 test set still unmeasured, and the same '
     'feedstock\'s published results as a reference (never a pass mark).'),
    ('bpc-bondline-law', 'bondline:bondline_law',
     {'interface': 'PlantCompositeInterface name', 'beta': 'mode mixity d_shear / d3 (optional)',
      'points': 'traction-separation points to return (optional)'},
     'bpc-5: the cohesive law of one bond line (Camanho & Davila, NASA/TM-2002-211737): onset and final relative '
     'displacements in mode I, shear and at a given mixity (B-K); values not held keep it incomplete.'),
    ('bpc-bondline-bending', 'bondline:bondline_bending',
     {'layup': 'PlantCompositeLayup name', 'load_N': 'three-point bending load', 'width_mm': 'specimen width'},
     'bpc-5: interlaminar shear at every bond line of a layup in three-point bending against each interface\'s '
     'shear strength (quadratic onset, TM eq. 27); unknown where the strength is not held.'),
    ('bpc-layup-moisture', 'clt:layup_moisture',
     {'layup': 'PlantCompositeLayup name', 'delta_mc_pct': 'moisture content change, % MC (required)',
      'span_mm': 'panel span for the movement and cup (optional)', 'allowed_mm': 'allowed movement / cup (optional)'},
     'bpc-4: free moisture strain and curvature of a layup (hygral CLT) from the plies\' stiffness and the Wood '
     'Handbook dimensional change coefficients; movement and cup over a span; unknown unless a limit is given.'),
    ('bpc-layup-clt', 'clt:layup_clt', {'layup': 'PlantCompositeLayup name'},
     'Classical laminate theory estimate of a formulation (bpc-3): each ply\'s stiffness from its core material '
     '(wood veneer in the L-T plane), the A / B / D matrices, effective in-plane and bending moduli, symmetry, and the '
     'ratio to the measured MOE (never a pass mark). Missing stiffness keeps it unknown.'),
)
SEED_BPC_ANALYSES = [dict(name=n, domain='plant_composites',
                          callable_ref='plant_composites.custom.' + (fn if ':' in fn else 'composite_checks:' + fn),
                          description=d,
                          params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV, notes='arc bpc')
                     for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('bpc-', 'bpc-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': _j(graph),
            'contract_json': _j({'description': description,
                                 'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                 'executionRights': 'invoker'}),
            'category': ''}


SEED_BPC_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]


# ---- bpc-2: the press and the pretreatment as refinement rows (mfr-4 classes, core materialsScience) ---------------
#: Figures only where a row already holds them: the platen setpoints are the D-bpc-4 / D-bpc-8 limit rows above, the
#: steam-explosion condition is the Tupciauskas 2022 benchmark condition. Pressures, times and energy are not entered
#: (0 = unknown). PAHs / tars are not an output: the limit rows exist to prevent them (D-bpc-8), and a run past them
#: is aborted, not accepted with a warning.
BPC_PRESS = 'self-bonding-hot-pressing:plant-fibre-mat->binderless-board'
BPC_PRESS_STRAW = 'self-bonding-hot-pressing:straw-grass-mat->binderless-board'
BPC_STEAM = 'steam-explosion:plant-fibre->steam-exploded-fibre'


def _bpc_rows():
    from materialsScience.refinement_processes_seed import _impl, _out, _ph, _proc
    vocs = [r for r in SEED_BYPRODUCTS if r['name'] == 'byproduct:press-vocs'][0]
    chloro = [r for r in SEED_BYPRODUCTS if r['name'] == 'byproduct:chloromethane'][0]
    voc_out = _out('press VOCs (' + vocs['compounds'] + ')', 'emission', treatment=vocs['treatment'],
                   fate='breaks-down')
    physics = [
        _ph('self-bonding-hot-pressing', 'Self-bonding hot pressing (binderless)',
            'heat + pressure plasticise lignin and break down hemicellulose; the products bond the fibres without an '
            'added adhesive', source=RESEARCH, decision='D-bpc-1; D-bpc-4'),
        _ph('steam-explosion', 'Steam explosion', 'saturated steam hydrolyses hemicellulose, then a sudden pressure '
            'release defibrates; severity log R0 = log(t * exp((T - 100) / 14.75))', source=RESEARCH,
            decision='D-bpc-1'),
    ]
    common = dict(source=RESEARCH + '; ' + EVIDENCE_FILE)
    processes = [
        _proc(BPC_PRESS, 'Binderless hot pressing of a plant-fibre mat (wood-like families)', 'self-bonding-hot-pressing',
              [{'ref': 'plant-fibre mat (PlantCompositeFeedstock rows; steam-exploded or refined preferred)',
                'kind': 'text', 'role': 'feed'}],
              [_out('binderless fibreboard', 'product'), voc_out],
              'lab', grade_in='plant-fibre-mat', grade_out='binderless-board', t=220.0, decision='D-bpc-1; D-bpc-4; D-bpc-8',
              notes='temperature = the limit row platen_setpoint_max_C (ruled-numbers-proposed); hard abort 235 C, '
                    'review exception 250 C, no hot stacking, fume chain required. Lab maturity: published boards '
                    '(PlantCompositeBenchmark), none made here yet.', **common),
        _proc(BPC_PRESS_STRAW, 'Binderless hot pressing of a straw / grass mat', 'self-bonding-hot-pressing',
              [{'ref': 'straw / grass fibre mat (PlantCompositeFeedstock rows, family straw-grass)', 'kind': 'text',
                'role': 'feed'}],
              [_out('binderless fibreboard', 'product'), voc_out,
               _out('chloromethane (heated straw)', 'emission', treatment='')],
              'lab', grade_in='straw-grass-mat', grade_out='binderless-board', t=200.0,
              decision='D-bpc-8', notes='temperature = the straw-grass setpoint 200 C (210 C upper; limit row). '
              'Chloromethane: ' + chloro['verdict'] + '; ' + chloro['fate_if_leaked'] + '. Closure stays undeclared '
              'until straw trials measure it.', **common),
        _proc(BPC_STEAM, 'Steam explosion of plant fibre (pretreatment)', 'steam-explosion',
              [{'ref': 'plant fibre / shiv / straw (PlantCompositeFeedstock rows)', 'kind': 'text', 'role': 'feed'},
               {'ref': 'saturated steam', 'kind': 'text', 'role': 'energy-carrier'}],
              [_out('steam-exploded fibre', 'product'),
               _out('pretreatment condensate (acetic acid, furfural, sugars)', 'by-product')],
              'lab', grade_in='plant-fibre', grade_out='steam-exploded-fibre', t=220.0, pressure_pa=0.0,
              decision='D-bpc-1', model_params_json=json.dumps({'hold_min': 2.0, 'log_R0': 3.83}),
              notes='condition of the Tupciauskas 2022 benchmarks (220 C, 2 min, log R0 3.83). Pressure is the '
                    'saturated-steam pressure at that temperature, not entered here. A pressure-cooker class vessel '
                    '(Widyorini 2024) is the small route; >0.05 MPa steam brings pressure-vessel compliance. '
                    'Condensate composition from the bonding-chemistry review; its closure is not declared.',
              source=TUPC + ' ' + TUPC_URL + '; ' + RESEARCH),
    ]
    for r in physics + processes:
        r['provenance_id'] = 'bpc-2'
    impls = [
        _impl(BPC_PRESS, 'equipment-class', 'coupon press 20-50 t with heated platens + logging',
              level='L1', source='SEED_LEVELS level:L1', notes='plant_composites capability level L1'),
        _impl(BPC_PRESS, 'equipment-class', 'multi-opening press for thin standard sheets (PLY-S / PLY-M)',
              level='L3', source='SEED_LEVELS level:L3; research §5 scaling estimate'),
        _impl(BPC_STEAM, 'equipment-class', 'pressure-cooker class steam vessel', level='L1',
              source='research §2 (Widyorini 2024 pressure-cooker steam explosion)',
              notes='No open design found (research §4); a Polari-generated design is a later slice.'),
    ]
    for r in impls:
        r['provenance_id'] = 'bpc-2'
    return physics, processes, impls


SEED_BPC_PHYSICS, SEED_BPC_PROCESSES, SEED_BPC_IMPLEMENTATIONS = _bpc_rows()


def tables():
    return {'PlantCompositeFeedstock': SEED_FEEDSTOCKS, 'PlantCompositeBenchmark': SEED_BENCHMARKS,
            'PlantCompositeProcessLimit': SEED_PROCESS_LIMITS, 'PlantCompositeByproduct': SEED_BYPRODUCTS,
            'PlantCompositeLevel': SEED_LEVELS}


# the analysis / solution rows are code-owned: their callable, params and graph converge on a node that already holds
# them (`_converge`, as the motors seeds), so a changed check reaches every node (review 2026-12-15)
def _pairs():
    import plant_composites.plant_composites_basis as b
    from material_standards.material_standards_basis import MaterialUseStandard, MaterialUseStandardEdition
    from materialsScience.refinement_processes import RefinementImplementation, RefinementPhysics, RefinementProcess
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return ([(c, getattr(b, c), rows) for c, rows in tables().items()]
            + [('RefinementPhysics', RefinementPhysics, SEED_BPC_PHYSICS),
               ('RefinementProcess', RefinementProcess, SEED_BPC_PROCESSES),
               ('RefinementImplementation', RefinementImplementation, SEED_BPC_IMPLEMENTATIONS),
               ('MaterialUseStandard', MaterialUseStandard, SEED_TEST_STANDARDS),
               ('MaterialUseStandardEdition', MaterialUseStandardEdition, SEED_TEST_EDITIONS),
               ('AnalysisDefinition', AnalysisDefinition,
             [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_BPC_ANALYSES]),
               ('SolutionDefinition', SolutionDefinition,
             [dict(r, _converge=('definition', 'contract_json')) for r in SEED_BPC_SOLUTIONS])])


PLANT_COMPOSITES_SEED_PAIRS = _pairs()
