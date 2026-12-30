"""
@module magnetics.magnet_seed

Section-A seeds: the mag-2r role vocabulary (predicates as knobs,
honesty notes that travel) and the §1c option catalog with
realization levels + per-value provenance. Property numbers tagged
'literature-est' are literature-order values, not ours; 'measured'
appears only when OUR rows exist (none yet — honestly).

Composite mu_eff values reference the msci-22 FEM results
(geopolymer-ferrite 2.196 @35vol%, sol-gel-ferrite 1.714 @25vol%,
ferrite-ceramic 2.484 @40vol%) — provenance 'literature-est' would
be wrong for those: they are OUR simulation outputs, tagged
'simulated' in the note but carried as literature-est-grade evidence
(not measurements) for viability purposes.

@consumers polariServer seed_pairs
"""

import json

PROV = 'mag-2'
#: pms-1 (2026-12-22): the open review the hexaferrite intrinsic values cite
_JPD_REV = ('topical review "Permanent magnets based on hard ferrite ceramics", J. Phys. D: Appl. Phys. 54 (2021) '
            '303001, Table 1 (CC BY 4.0; arXiv 2309.15680)')
_FE16N2_SPS = ('Grigoras et al., "Microstructural and magnetic evolution of alpha\'\'-Fe16N2 bulk magnets consolidated '
               'by spark plasma sintering", Crystals 15 (2025) 969, Tables 1-2, 548 K / 60 MPa (CC BY 4.0)')
#: pms-4 (2026-12-22): conductor and SRM-core sources (open licences checked; US government works are public domain)
_NBS100 = 'NBS Handbook 100, Copper Wire Tables (1966), sections 1.2a-b (US government work)'
_NBS109 = 'NBS Handbook 109, Aluminum Wire Tables (1972), Table 1 (US government work)'
_NASA15 = 'de Groh, NASA/TM-2015-218882, Table 4 (US government work)'
_NASA17 = 'de Groh, NASA/TM-2017-219480 (US government work)'
_CUCNT = ('Kim et al., Sci. Rep. 7:14735 (2017), Table 1 (CC BY 4.0): 5 vol% MWCNT in a CuCr matrix, spark-plasma '
          'sintered BULK disc')
_CUGR = 'Das et al., Small Sci. 5:e202500406 (2025), Fig. 4 (CC BY 4.0): CVD graphene on 80 um Cu wire'
_GO = ('Fu & Fan, Metals 15:268 (2025) (CC BY); Materials 15:8522 (2022) (CC BY); Aggarwal et al., Energies 14:6583 '
       '(2021) (CC BY); Khoshoo et al., Eng 6:7 (2025) (CC BY, a review)')
_SI65 = ('Hiratani et al., AIP Adv. 8:056122 (2018), Table I (CC BY); Ma et al., AIP Adv. 13:025044 (2023), Table III '
         '(CC BY)')
_FECO = 'Materials 17:1274 (2024), 1J22 Fe-49Co-2V, Fig. 3 (CC BY)'
_AMOR = 'US 6,784,588 B2 (Metglas), Example 1 (expired; anticipated expiry 2023-02-03)'
_NANOMET = 'Nishiyama et al., AIP Adv. 6:055925 (2016), Table I (CC BY 3.0)'
_FINEMET = 'Materials 14:7745 (2021) (CC BY)'
_SMC = 'Ferraris et al., Energies 14:4400 (2021), Tables 1-2 (CC BY)'
_NO20 = 'Selema et al., Energies 15:7862 (2022), Appendix A (CC BY)'
_ASMC = 'US 5,898,253 A (GM) (expired)'
_SFO_FE = ('"Remanence increase in SrFe12O19/Fe exchange-decoupled hard-soft composite magnets owing to dipolar '
           'interactions", Nanomaterials 13 (2023) 2097, Table 2 (CC BY 4.0; PMC10386164)')


def _props(**kwargs):
    """properties_json shorthand: prop=(value, unit, provenance[,
    note])."""
    out = {}
    for prop, spec in kwargs.items():
        value, unit, provenance = spec[0], spec[1], spec[2]
        entry = {'value': value, 'unit': unit,
                 'provenance': provenance}
        if len(spec) > 3:
            entry['note'] = spec[3]
        out[prop] = entry
    return json.dumps(out)


SEED_USE_ROLES = [
    {
        'name': 'electric-conductor-power',
        'display_name': 'Electric conductor — POWER grade',
        'description': 'Carries winding current. Copper-class '
                       'conductivity required; today only magnet '
                       'wire qualifies.',
        'predicates_json': json.dumps({'all': [
            {'prop': 'sigma_s_m', 'op': '>=', 'value': 1.0e7}]}),
        'applicable_forms_json': json.dumps(['wire']),
        'honesty_note': '',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Threshold 1e7 S/m (copper 5.96e7, aluminum '
                 '3.5e7) — an editable knob, not physics.',
    },
    {
        'name': 'electric-conductor-signal',
        'display_name': 'Electric conductor — SIGNAL grade',
        'description': 'Carries signals/sensing through the matrix; '
                       'percolated-composite territory.',
        'predicates_json': json.dumps({'all': [
            {'prop': 'sigma_s_m', 'op': '>=', 'value': 10.0}]}),
        'applicable_forms_json': json.dumps(
            ['trace', 'mortar', 'castable-block', 'wire']),
        'honesty_note': 'Composite conduction sits ~5 orders below '
                        'copper (227 S/m vs 6e7) — signals, '
                        'shielding, static dissipation; NEVER power '
                        'windings, NOT induction cages until a '
                        'measured row says otherwise.',
        'is_prior': True, 'provenance_id': PROV, 'notes': '',
    },
    {
        'name': 'magnetic-conductor',
        'display_name': 'Magnetic conductor (soft flux guide)',
        'description': 'Guides flux: min effective permeability, '
                       'LOW coercivity (soft).',
        'predicates_json': json.dumps({'all': [
            {'prop': 'mu_r_eff', 'op': '>=', 'value': 1.5},
            {'prop': 'h_c_ka_m', 'op': '<=', 'value': 20.0}]}),
        'applicable_forms_json': json.dumps(
            ['castable-block', 'mortar', 'powder', 'sintered-part']),
        'honesty_note': 'Our cast composites run mu ~1.7-2.5 — '
                        'air-gap-dominated parts yes, motor iron '
                        'no (laminated steel runs 1e3-1e4).',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'mu>=1.5 admits the cast composites BY DESIGN — '
                 'the honesty note carries the caveat; raise the '
                 'knob to exclude them.',
    },
    {
        'name': 'torque-magnet',
        'display_name': 'Torque magnet (hard PM doing work)',
        'description': 'Permanent magnet producing usable torque: '
                       'min remanence AND min coercivity.',
        'predicates_json': json.dumps({'all': [
            {'prop': 'b_r_t', 'op': '>=', 'value': 0.1},
            {'prop': 'h_c_ka_m', 'op': '>=', 'value': 100.0}]}),
        'applicable_forms_json': json.dumps(
            ['sintered-part', 'castable-block', 'powder']),
        'honesty_note': 'Magnetite FAILS this predicate (soft) — '
                        'the taxonomy itself enforces the '
                        'soft/hard split.',
        'is_prior': True, 'provenance_id': PROV, 'notes': '',
    },
    {
        'name': 'flux-containment',
        'display_name': 'Flux containment (shunt OR fence)',
        'description': 'Keeps stray flux where it belongs — two '
                       'REAL mechanisms, the matched one is tagged '
                       'on every verdict.',
        'predicates_json': json.dumps({'any': [
            {'mechanism': 'high-mu-shunt', 'all': [
                {'prop': 'mu_r_eff', 'op': '>=', 'value': 1.5}]},
            {'mechanism': 'non-magnetic-fence', 'all': [
                {'prop': 'mu_r_eff', 'op': '<=', 'value': 1.1}]},
        ]}),
        'applicable_forms_json': json.dumps(
            ['castable-block', 'mortar', 'sintered-part']),
        'honesty_note': 'A shunt ROUTES stray flux (higher mu than '
                        'surroundings); a fence bounds it (mu~1 '
                        'boundary courses). Both viable; pick by '
                        'geometry.',
        'is_prior': True, 'provenance_id': PROV, 'notes': '',
    },
    {
        'name': 'structural-containment',
        'display_name': 'Structural containment (rotor safety)',
        'description': 'Physically contains the spinning rotor — '
                       'needs strength/toughness data.',
        'predicates_json': json.dumps({'all': [
            {'prop': 'tensile_mpa', 'op': '>=', 'value': 5.0}]}),
        'applicable_forms_json': json.dumps(
            ['castable-block', 'sintered-part']),
        'honesty_note': 'Most rows lack mechanical data — they '
                        'stay UNASSESSED until it exists; nothing '
                        'is assumed strong.',
        'is_prior': True, 'provenance_id': PROV, 'notes': '',
    },
    {
        'name': 'magnetic-bearing',
        'display_name': 'Magnetic bearing (PM centering)',
        'description': 'PM rings holding the rotor centered.',
        'predicates_json': json.dumps({'all': [
            {'prop': 'b_r_t', 'op': '>=', 'value': 0.2},
            {'prop': 'h_c_ka_m', 'op': '>=', 'value': 150.0}]}),
        'applicable_forms_json': json.dumps(
            ['sintered-part', 'castable-block']),
        'honesty_note': 'EARNSHAW (theorem, not opinion): passive '
                        'PM levitation is unstable in at least one '
                        'axis. Real designs center radially with PM '
                        'rings and constrain ONE axis mechanically '
                        '(jewel/pin point contact) or with active/'
                        'diamagnetic assist. The role is viable; '
                        '"fully floating passive" is not.',
        'is_prior': True, 'provenance_id': PROV, 'notes': '',
    },
    {
        'name': 'in-matrix-sensing',
        'display_name': 'In-matrix sensing (cast-in electrodes)',
        'description': 'Sensing electrodes/traces cast into blocks '
                       'or carried by the mortar.',
        'predicates_json': json.dumps({'all': [
            {'prop': 'sigma_s_m', 'op': '>=', 'value': 1.0},
            {'prop': 'sigma_s_m', 'op': '<=', 'value': 1.0e5}]}),
        'applicable_forms_json': json.dumps(
            ['trace', 'mortar', 'castable-block']),
        'honesty_note': 'The near-term ferrite-CNT win: sensor '
                        'wiring disappears into the matrix. Signal '
                        'band only — the copper gap prints on '
                        'every report.',
        'is_prior': True, 'provenance_id': PROV, 'notes': '',
    },
    {
        'name': 'potting-encapsulant',
        'display_name': 'Potting / encapsulant (winding pot)',
        'description': 'Encapsulates windings into the monolith '
                       '(§2b) — electrically insulating.',
        'predicates_json': json.dumps({'all': [
            {'prop': 'sigma_s_m', 'op': '<=', 'value': 1.0e-3}]}),
        'applicable_forms_json': json.dumps(['potting', 'mortar']),
        'honesty_note': 'Enamel magnet-wire vs ALKALINE geopolymer '
                        'contact = chemistry compatibility UNKNOWN '
                        '(a QA check row, not an assumption); '
                        'washed near-neutral sol-gel is the safer '
                        'potting bet.',
        'is_prior': True, 'provenance_id': PROV, 'notes': '',
    },
    {
        'name': 'mortar-joint',
        'display_name': 'Mortar joint (block-to-block)',
        'description': 'Fills the joints of the §2b monolith; '
                       'magnetic grade for flux continuity, plain '
                       'grade as a deliberate gap.',
        'predicates_json': json.dumps({'any': [
            {'mechanism': 'flux-continuity', 'all': [
                {'prop': 'mu_r_eff', 'op': '>=', 'value': 1.5}]},
            {'mechanism': 'deliberate-gap', 'all': [
                {'prop': 'mu_r_eff', 'op': '<=', 'value': 1.1}]},
        ]}),
        'applicable_forms_json': json.dumps(['mortar']),
        'honesty_note': 'Every joint IS a circuit element (thin '
                        'series reluctance) — the mortar grade per '
                        'joint is a DESIGN knob the solver prices.',
        'is_prior': True, 'provenance_id': PROV, 'notes': '',
    },
]


SEED_MAGNETIC_POWDERS = [
    # --- real powders (item_refs tie into the mag-1 citations) ---
    {
        'name': 'magnetite-powder-def',
        'display_name': 'Magnetite (Fe3O4) pigment powder',
        'is_theoretical': False, 'item_ref': 'magnetite-powder',
        'mu_i': 70.0, 'b_sat_t': 0.60, 'h_c_ka_m': 8.0,
        'b_r_t': 0.02, 'density_kg_m3': 5200.0,
        'particle_size_um': 5.0, 'sigma_s_m': 2.5e4,
        'property_provenance': 'literature-est',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Soft-ish oxide; mu_i literature scatter is WIDE '
                 '(20-100s, grain/size dependent). CONDUCTIVE '
                 '(half-metal ~2.5e4 S/m) — eddy/percolation '
                 'caveat for AC use, msci-23 covers the axis.',
    },
    {
        'name': 'carbonyl-iron-powder-def',
        'display_name': 'Carbonyl iron powder',
        'is_theoretical': False, 'item_ref': 'carbonyl-iron-powder',
        'mu_i': 100.0, 'b_sat_t': 2.15, 'h_c_ka_m': 0.3,
        'b_r_t': 0.005, 'density_kg_m3': 7860.0,
        'particle_size_um': 5.0, 'sigma_s_m': 1.0e7,
        'property_provenance': 'literature-est',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Commercial powdered-iron cores ARE this + binder; '
                 'highest B_sat of our cheap fillers — likely best '
                 'core filler. Metallic conductivity mandates '
                 'insulated particles (the binder does it).',
    },
    {
        'name': 'srfe12o19-powder-def',
        'display_name': 'Strontium hexaferrite (SrFe12O19) powder',
        'is_theoretical': False, 'item_ref': 'srfe12o19-powder',
        'mu_i': 1.3, 'b_sat_t': 0.45, 'h_c_ka_m': 250.0,
        'b_r_t': 0.40, 'density_kg_m3': 5100.0,
        'particle_size_um': 1.5, 'sigma_s_m': 1.0e-6,
        'property_provenance': 'literature-est',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'THE local hard magnet (§1b Rung 1). B_r 0.40 is '
                 'the SINTERED literature order; bonded isotropic '
                 'lands ~0.2. Insulating — no eddy caveat.',
    },
    {
        'name': 'nizn-ferrite-powder-def',
        'display_name': 'NiZn soft-ferrite powder',
        'is_theoretical': False, 'item_ref': 'mnzn-ferrite-powder',
        'mu_i': 200.0, 'b_sat_t': 0.33, 'h_c_ka_m': 1.0,
        'b_r_t': 0.01, 'density_kg_m3': 5300.0,
        'particle_size_um': 1.0, 'sigma_s_m': 1.0e-3,
        'property_provenance': 'literature-est',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Insulating high-frequency soft ferrite; sol-gel '
                 'synthesis route exists in literature (our stack '
                 'could make it — an uncited candidate recipe).',
    },
    {
        'name': 'mnzn-ferrite-powder-def',
        'display_name': 'MnZn soft-ferrite powder',
        'is_theoretical': False, 'item_ref': 'mnzn-ferrite-powder',
        'mu_i': 800.0, 'b_sat_t': 0.45, 'h_c_ka_m': 0.5,
        'b_r_t': 0.01, 'density_kg_m3': 4900.0,
        'particle_size_um': 50.0, 'sigma_s_m': 1.0,
        'property_provenance': 'literature-est',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Higher mu, lower frequency; the msci FEM rows use '
                 'mu 800 as the literature-order inclusion value — '
                 'THIS row is that number\'s home.',
    },
    # --- theoretical powders (mag-2t watermarked hypotheses) ---
    {
        'name': 'fe16n2-theoretical',
        'display_name': "α″-Fe16N2 (theoretical here; Niron-class)",
        'is_theoretical': True, 'item_ref': '',
        'mu_i': 1.5, 'b_sat_t': 2.9, 'h_c_ka_m': 190.0,
        'b_r_t': 1.0, 'density_kg_m3': 7200.0,
        'particle_size_um': 0.05, 'sigma_s_m': 1.0e6,
        'property_provenance': 'theoretical',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Iron + ammonia-derived nitrogen, ~150-200C '
                 'nitriding — the flagship proof nanostructure '
                 'physics can beat rare elements (actively '
                 'commercialized by others). Metastable nanoscale '
                 'control = the hard part. SIMULATION-ONLY here.',
    },
    {
        'name': 'exchange-spring-theoretical',
        'display_name': 'Exchange-spring hexaferrite/magnetite '
                        'nanocomposite (theoretical)',
        'is_theoretical': True, 'item_ref': '',
        'mu_i': 1.4, 'b_sat_t': 0.8, 'h_c_ka_m': 180.0,
        'b_r_t': 0.55, 'density_kg_m3': 5150.0,
        'particle_size_um': 0.01, 'sigma_s_m': 1.0e-2,
        'property_provenance': 'theoretical',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Hard+soft coupled at ~10 nm — the sol-gel '
                 'toolkit\'s long-run target. L4-CLASS GAP flagged: '
                 'true exchange coupling is beyond mean-field '
                 'homogenization; these numbers are aspiration '
                 'bookkeeping, not predictions.',
    },
]


SEED_MATERIAL_OPTIONS = [
    # ---------------- SOFT MAGNETIC ---------------- #
    {
        'name': 'opt-magnetite-powder',
        'display_name': 'Magnetite powder (Fe3O4)',
        'family': 'soft-magnetic',
        'realization_level': 'recipe-seeded',
        'item_ref': 'magnetite-powder',
        'msci_material_ref': '',
        'powder_ref': 'magnetite-powder-def',
        'forms_json': json.dumps(['powder']),
        'properties_json': _props(
            mu_r_eff=(70.0, '', 'literature-est',
                      'intrinsic powder value — composites land '
                      'far lower'),
            b_sat_t=(0.60, 'T', 'literature-est'),
            h_c_ka_m=(8.0, 'kA/m', 'literature-est'),
            b_r_t=(0.02, 'T', 'literature-est'),
            density_kg_m3=(5200.0, 'kg/m3', 'vendor'),
            sigma_s_m=(2.5e4, 'S/m', 'literature-est')),
        'role_overrides_json': '{}',
        'is_reference_only': False,
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Buy 9.70/kg beats make 20.11 (src-6/7) — cited '
                 'AND recipe-seeded.',
    },
    {
        'name': 'opt-carbonyl-iron',
        'display_name': 'Carbonyl/atomized iron powder',
        'family': 'switched-reluctance-core',
        'realization_level': 'literature-demonstrated',
        'item_ref': 'carbonyl-iron-powder',
        'powder_ref': 'carbonyl-iron-powder-def',
        'forms_json': json.dumps(['powder']),
        'properties_json': _props(
            mu_r_eff=(100.0, '', 'literature-est'),
            b_sat_t=(2.15, 'T', 'literature-est'),
            h_c_ka_m=(0.3, 'kA/m', 'literature-est'),
            b_r_t=(0.005, 'T', 'literature-est'),
            density_kg_m3=(7860.0, 'kg/m3', 'vendor'),
            sigma_s_m=(1.0e7, 'S/m', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Commercial powdered-iron cores ARE this + '
                 'binder; highest B_sat cheap filler (mag-1 cite '
                 '86/kg small-lot, out-of-stock at observation).',
    },
    {
        'name': 'opt-maghemite',
        'display_name': 'Maghemite (γ-Fe2O3)',
        'family': 'soft-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': '', 'powder_ref': '',
        'forms_json': json.dumps(['powder']),
        'properties_json': _props(
            b_sat_t=(0.39, 'T', 'literature-est'),
            density_kg_m3=(4900.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Magnetite oxidation product; ACICULAR particles '
                 '= semi-hard (recording-tape physics), equiaxed = '
                 'soft. mu/H_c honestly unassessed until a shape '
                 'is pinned.',
    },
    {
        'name': 'opt-nizn-ferrite-powder',
        'display_name': 'NiZn ferrite powder',
        'family': 'soft-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': 'mnzn-ferrite-powder',
        'powder_ref': 'nizn-ferrite-powder-def',
        'forms_json': json.dumps(['powder']),
        'properties_json': _props(
            mu_r_eff=(200.0, '', 'literature-est'),
            b_sat_t=(0.33, 'T', 'literature-est'),
            h_c_ka_m=(1.0, 'kA/m', 'literature-est'),
            sigma_s_m=(1.0e-3, 'S/m', 'literature-est'),
            density_kg_m3=(5300.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Insulating high-frequency soft ferrite; '
                 'literature sol-gel route = a makeable candidate '
                 '(uncited recipe gap).',
    },
    {
        'name': 'opt-mnzn-ferrite-powder',
        'display_name': 'MnZn ferrite powder',
        'family': 'soft-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': 'mnzn-ferrite-powder',
        'powder_ref': 'mnzn-ferrite-powder-def',
        'forms_json': json.dumps(['powder']),
        'properties_json': _props(
            mu_r_eff=(800.0, '', 'literature-est'),
            b_sat_t=(0.45, 'T', 'literature-est'),
            h_c_ka_m=(0.5, 'kA/m', 'literature-est'),
            sigma_s_m=(1.0, 'S/m', 'literature-est'),
            density_kg_m3=(4900.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'The msci FEM inclusion value (mu 800) lives '
                 'here. UK small-lot retail cited est (mag-1); US '
                 'channel quote-only.',
    },
    {
        'name': 'opt-geopolymer-ferrite',
        'display_name': 'Geopolymer-ferrite composite (35 vol%)',
        'family': 'soft-magnetic',
        'realization_level': 'recipe-seeded',
        'item_ref': 'magnetic-geopolymer-mix',
        'msci_material_ref': 'geopolymer-ferrite',
        'forms_json': json.dumps(['castable-block']),
        'properties_json': _props(
            hardness_hv=(85, 'HV', 'literature-est', 'Vickers, literature CLASS value. Contact/tooth faces fail at the SURFACE — this is what resists it'),
            fatigue_class=('brittle-scg', '', 'literature-est', 'decides the fatigue MODEL: brittle ceramics have no metal-style endurance limit — they fail by SUBCRITICAL CRACK GROWTH, so allowable stress keeps falling with cycles forever'),
            scg_exponent_n=(15, '', 'literature-est', 'crack-growth exponent; LOWER is worse. Allowable = strength x N^(-1/n)'),
            weibull_modulus=(7, '', 'literature-est', 'brittle strength SCATTERS; a design must target a survival PROBABILITY, not the mean. Lower m = wider scatter = bigger derate'),
            tensile_mpa=(3.5, 'MPa', 'literature-est', 'literature CLASS value; our castings are untested, and brittle strength scatters widely (Weibull) so the mean is not the design number'),
            youngs_modulus_mpa=(16000.0, 'MPa', 'literature-est', 'FEM elasticity needs E; literature order for this material CLASS, never measured on our castings'),
            poisson_ratio=(0.2, '', 'literature-est'),
            compressive_mpa=(50.0, 'MPa', 'literature-est', 'the compressive/tensile ASYMMETRY here is exactly why von Mises is the wrong criterion for this material'),
            failure_class=('brittle', '', 'literature-est', 'decides the criterion: brittle -> max PRINCIPAL stress, ductile -> von Mises'),
            mu_r_eff=(2.196, '', 'literature-est',
                      'OUR msci-22 FEM homogenization @35vol% — '
                      'simulated, not measured'),
            h_c_ka_m=(8.0, 'kA/m', 'literature-est',
                      'inherits the filler\'s soft character'),
            b_sat_t=(0.21, 'T', 'literature-est',
                     'volume-diluted filler B_sat (0.6 T x 35 '
                     'vol%) — the honest composite ceiling prior'),
            density_kg_m3=(3120.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'The bulk castable magnetic part; cascades '
                 '6.09/kg (mag-1). Cure-with-ferrite + moisture = '
                 'stated unknowns.',
    },
    {
        'name': 'opt-solgel-ferrite',
        'display_name': 'Sol-gel-ferrite mortar (25 vol%)',
        'family': 'soft-magnetic',
        'realization_level': 'recipe-seeded',
        'item_ref': 'magnetic-solgel-composite',
        'msci_material_ref': 'sol-gel-ferrite',
        'forms_json': json.dumps(['mortar', 'potting']),
        'properties_json': _props(
            mu_r_eff=(1.714, '', 'literature-est',
                      'msci-22 FEM @25vol% — simulated'),
            h_c_ka_m=(8.0, 'kA/m', 'literature-est'),
            sigma_s_m=(1.0e-4, 'S/m', 'literature-est',
                       'sub-percolation at 25vol% oxide — '
                       'unverified'),
            density_kg_m3=(2800.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'THE flux-continuity mortar of the §2b monolith '
                 'model; 10.22/kg cascaded.',
    },
    {
        'name': 'opt-plain-solgel-mortar',
        'display_name': 'Plain sol-gel mortar (mu~1)',
        'family': 'containment-structural',
        'realization_level': 'recipe-seeded',
        'item_ref': 'silica-xerogel',
        'forms_json': json.dumps(['mortar', 'potting']),
        'properties_json': _props(
            mu_r_eff=(1.0, '', 'literature-est'),
            sigma_s_m=(1.0e-6, 'S/m', 'literature-est'),
            density_kg_m3=(2000.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Magnetically a GAP — use where flux should NOT '
                 'couple; the deliberate-gap mortar grade and the '
                 'safer (near-neutral) winding potting.',
    },
    {
        'name': 'opt-wax-ferrite',
        'display_name': 'Wax-ferrite print feedstock (30 vol%)',
        'family': 'soft-magnetic',
        'realization_level': 'recipe-seeded',
        'item_ref': 'wax-ferrite-feedstock',
        'msci_material_ref': '',
        'forms_json': json.dumps(['castable-block']),
        'properties_json': _props(
            mu_r_eff=(1.9, '', 'literature-est',
                      'msci wax-ferrite row @30vol% — simulated '
                      'order'),
            density_kg_m3=(2210.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'PRINTABLE magnetics (10.01/kg cascaded); 71wt% '
                 'loading printability = trial-gated; melts back '
                 'to the reclaim pool.',
    },
    {
        'name': 'opt-fired-ferrite-ceramic',
        'display_name': 'Fired ferrite-ceramic (Table 8.8 rung)',
        'family': 'soft-magnetic',
        'realization_level': 'recipe-seeded',
        'item_ref': '',
        'msci_material_ref': 'ferrite-ceramic',
        'forms_json': json.dumps(['sintered-part',
                                  'castable-block']),
        'properties_json': _props(
            hardness_hv=(650, 'HV', 'literature-est', 'Vickers, literature CLASS value. Contact/tooth faces fail at the SURFACE — this is what resists it'),
            fatigue_class=('brittle-scg', '', 'literature-est', 'decides the fatigue MODEL: brittle ceramics have no metal-style endurance limit — they fail by SUBCRITICAL CRACK GROWTH, so allowable stress keeps falling with cycles forever'),
            scg_exponent_n=(32, '', 'literature-est', 'crack-growth exponent; LOWER is worse. Allowable = strength x N^(-1/n)'),
            weibull_modulus=(11, '', 'literature-est', 'brittle strength SCATTERS; a design must target a survival PROBABILITY, not the mean. Lower m = wider scatter = bigger derate'),
            tensile_mpa=(35.0, 'MPa', 'literature-est', 'literature CLASS value; our castings are untested, and brittle strength scatters widely (Weibull) so the mean is not the design number'),
            youngs_modulus_mpa=(110000.0, 'MPa', 'literature-est', 'FEM elasticity needs E; literature order for this material CLASS, never measured on our castings'),
            poisson_ratio=(0.24, '', 'literature-est'),
            compressive_mpa=(450.0, 'MPa', 'literature-est', 'the compressive/tensile ASYMMETRY here is exactly why von Mises is the wrong criterion for this material'),
            failure_class=('brittle', '', 'literature-est', 'decides the criterion: brittle -> max PRINCIPAL stress, ductile -> von Mises'),
            mu_r_eff=(2.484, '', 'literature-est',
                      'msci FEM @40vol% — the cast-composite '
                      'ceiling; SINTERED ferrite parts run '
                      '1e2-1e4'),
            b_sat_t=(0.24, 'T', 'literature-est',
                     'volume-diluted filler B_sat (0.6 T x 40 '
                     'vol%)'),
            density_kg_m3=(3400.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'The mu escalation of any cast composite '
                 '(geopolymer->ceramic firing; kiln energy '
                 'excluded-loud). No item_ref: costing rides the '
                 'input composite + firing.',
    },
    {
        'name': 'opt-electrical-steel',
        'display_name': 'Electrical steel laminations (REFERENCE)',
        'family': 'switched-reluctance-core',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'forms_json': json.dumps(['sintered-part']),
        'properties_json': _props(
            hardness_hv=(150, 'HV', 'literature-est', 'Vickers, literature CLASS value. Contact/tooth faces fail at the SURFACE — this is what resists it'),
            fatigue_class=('ductile-endurance-limit', '', 'literature-est', 'decides the fatigue MODEL: brittle ceramics have no metal-style endurance limit — they fail by SUBCRITICAL CRACK GROWTH, so allowable stress keeps falling with cycles forever'),
            endurance_limit_ratio=(0.45, '', 'literature-est', 'steel has a true endurance limit ~0.45 UTS; below it, life is effectively infinite'),
            tensile_mpa=(350.0, 'MPa', 'literature-est', 'literature CLASS value; our castings are untested, and brittle strength scatters widely (Weibull) so the mean is not the design number'),
            youngs_modulus_mpa=(200000.0, 'MPa', 'literature-est', 'FEM elasticity needs E; literature order for this material CLASS, never measured on our castings'),
            poisson_ratio=(0.29, '', 'literature-est'),
            compressive_mpa=(350.0, 'MPa', 'literature-est', 'the compressive/tensile ASYMMETRY here is exactly why von Mises is the wrong criterion for this material'),
            failure_class=('ductile', '', 'literature-est', 'decides the criterion: brittle -> max PRINCIPAL stress, ductile -> von Mises'),
            mu_r_eff=(4000.0, '', 'literature-est'),
            b_sat_t=(2.0, 'T', 'literature-est'),
            h_c_ka_m=(0.06, 'kA/m', 'literature-est'),
            density_kg_m3=(7650.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_reference_only': True,
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Benchmark row for parity math — NOT our route '
                 '(radial laminations want manufacturing we '
                 'don\'t have; §2d designs AROUND this).',
    },
    # ---------------- HARD MAGNETIC ---------------- #
    {
        'name': 'opt-srfe12o19',
        'display_name': 'Strontium hexaferrite powder (SrFe12O19)',
        'family': 'hard-magnetic',
        'realization_level': 'recipe-seeded',
        'item_ref': 'srfe12o19-powder',
        'powder_ref': 'srfe12o19-powder-def',
        'forms_json': json.dumps(['powder']),
        'properties_json': _props(
            b_r_t=(0.40, 'T', 'literature-est',
                   'sintered order; bonded isotropic ~0.2'),
            h_c_ka_m=(250.0, 'kA/m', 'literature-est'),
            b_sat_t=(0.48, 'T', 'literature-est',
                     'pms-1: room-temperature B_s of SrFe12O19, ' + _JPD_REV + ' (was 0.45, uncited)'),
            m_s_am2_kg=(74.5, 'Am2/kg', 'literature-est', 'room-temperature M_s, ' + _JPD_REV),
            k1_mj_m3=(0.355, 'MJ/m3', 'literature-est',
                      'first anisotropy constant K1, 0.35-0.36 MJ/m3 (mid value), ' + _JPD_REV),
            bh_max_kj_m3=(45.0, 'kJ/m3', 'theoretical',
                          'the theoretical maximum energy product the review states for M-type ferrite magnets '
                          '(fully dense, fully aligned); anisotropic sintered magnets reach 33.0-41.8, isotropic '
                          'about 10, La-Co substituted up to 44 (same review, section 3)'),
            mu_r_eff=(1.3, '', 'literature-est'),
            sigma_s_m=(1.0e-6, 'S/m', 'literature-est'),
            density_kg_m3=(5100.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': '§1b Rung 1: MAKEABLE from pottery chemicals '
                 '(mag-1 recipes 11.81-16.94/kg feed, kiln '
                 'excluded); buy-side QUOTE-ONLY in the US — the '
                 'local route answers a real gap. Magnetizing '
                 'pulse required.',
    },
    {
        'name': 'opt-bafe12o19',
        'display_name': 'Barium hexaferrite powder (BaFe12O19)',
        'family': 'hard-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': 'barium-carbonate',
        'forms_json': json.dumps(['powder']),
        'properties_json': _props(
            mu_r_eff=(1.1, '', 'literature-est',
                      'RECOIL permeability of a sintered hard ferrite — near 1 because a saturated hard magnet barely responds to an applied field. Standard class value (1.05-1.15) across sintered Sr/Ba grades. This is mu_rec, NOT the initial permeability of a SOFT ferrite, and the two are routinely confused: a soft MnZn reads ~800, this reads ~1.1.'),
            b_r_t=(0.38, 'T', 'literature-est'),
            h_c_ka_m=(240.0, 'kA/m', 'literature-est'),
            density_kg_m3=(5300.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Same chemistry as SrM; BaCO3 TOXICITY caveat as '
                 'data (mag-1 citation note) — SrCO3 preferred for '
                 'exactly this reason. item_ref points at the '
                 'feedstock (no BaM recipe seeded on purpose).',
    },
    {
        'name': 'opt-bonded-hexaferrite-geopolymer',
        'display_name': 'Bonded hexaferrite in geopolymer '
                        '(isotropic)',
        'family': 'hard-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'powder_ref': 'srfe12o19-powder-def',
        'forms_json': json.dumps(['castable-block']),
        'properties_json': _props(
            hardness_hv=(80, 'HV', 'literature-est', 'Vickers, literature CLASS value. Contact/tooth faces fail at the SURFACE — this is what resists it'),
            fatigue_class=('brittle-scg', '', 'literature-est', 'decides the fatigue MODEL: brittle ceramics have no metal-style endurance limit — they fail by SUBCRITICAL CRACK GROWTH, so allowable stress keeps falling with cycles forever'),
            scg_exponent_n=(14, '', 'literature-est', 'crack-growth exponent; LOWER is worse. Allowable = strength x N^(-1/n)'),
            weibull_modulus=(7, '', 'literature-est', 'brittle strength SCATTERS; a design must target a survival PROBABILITY, not the mean. Lower m = wider scatter = bigger derate'),
            tensile_mpa=(3.0, 'MPa', 'literature-est', 'literature CLASS value; our castings are untested, and brittle strength scatters widely (Weibull) so the mean is not the design number'),
            youngs_modulus_mpa=(14000.0, 'MPa', 'literature-est', 'FEM elasticity needs E; literature order for this material CLASS, never measured on our castings'),
            poisson_ratio=(0.22, '', 'literature-est'),
            compressive_mpa=(45.0, 'MPa', 'literature-est', 'the compressive/tensile ASYMMETRY here is exactly why von Mises is the wrong criterion for this material'),
            failure_class=('brittle', '', 'literature-est', 'decides the criterion: brittle -> max PRINCIPAL stress, ductile -> von Mises'),
            b_r_t=(0.12, 'T', 'literature-est',
                   'isotropic bonded at ~50-60wt% — literature '
                   'order for bonded magnets, OUR matrix untested'),
            h_c_ka_m=(200.0, 'kA/m', 'literature-est'),
            mu_r_eff=(1.15, '', 'literature-est',
                      'recoil permeability order for bonded '
                      'hexaferrite'),
            density_kg_m3=(3200.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'DERIVED option: rides the SrFe12O19 recipe + the '
                 'magnetic-geopolymer requirement (hexaferrite is '
                 'a filler candidate there). Anisotropic grade '
                 'needs the ALIGNER (§1b: itself a buildable '
                 'tool). Commercial bonded-ferrite BLDC motors = '
                 'the industry proof.',
    },
    {
        'name': 'opt-sintered-hexaferrite',
        'display_name': 'Sintered hexaferrite (ceramic magnet)',
        'family': 'hard-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': 'ceramic-ring-magnet',
        'forms_json': json.dumps(['sintered-part']),
        'properties_json': _props(
            mu_r_eff=(1.1, '', 'literature-est',
                      'RECOIL permeability of a sintered hard ferrite — near 1 because a saturated hard magnet barely responds to an applied field. Standard class value (1.05-1.15) across sintered Sr/Ba grades. This is mu_rec, NOT the initial permeability of a SOFT ferrite, and the two are routinely confused: a soft MnZn reads ~800, this reads ~1.1.'),
            hardness_hv=(550, 'HV', 'literature-est', 'Vickers, literature CLASS value. Contact/tooth faces fail at the SURFACE — this is what resists it'),
            fatigue_class=('brittle-scg', '', 'literature-est', 'decides the fatigue MODEL: brittle ceramics have no metal-style endurance limit — they fail by SUBCRITICAL CRACK GROWTH, so allowable stress keeps falling with cycles forever'),
            scg_exponent_n=(30, '', 'literature-est', 'crack-growth exponent; LOWER is worse. Allowable = strength x N^(-1/n)'),
            weibull_modulus=(12, '', 'literature-est', 'brittle strength SCATTERS; a design must target a survival PROBABILITY, not the mean. Lower m = wider scatter = bigger derate'),
            tensile_mpa=(35.0, 'MPa', 'literature-est', 'literature CLASS value; our castings are untested, and brittle strength scatters widely (Weibull) so the mean is not the design number'),
            youngs_modulus_mpa=(150000.0, 'MPa', 'literature-est', 'FEM elasticity needs E; literature order for this material CLASS, never measured on our castings'),
            poisson_ratio=(0.28, '', 'literature-est'),
            compressive_mpa=(600.0, 'MPa', 'literature-est', 'the compressive/tensile ASYMMETRY here is exactly why von Mises is the wrong criterion for this material'),
            failure_class=('brittle', '', 'literature-est', 'decides the criterion: brittle -> max PRINCIPAL stress, ductile -> von Mises'),
            b_r_t=(0.39, 'T', 'literature-est',
                   'grade 5 ceramic order'),
            h_c_ka_m=(260.0, 'kA/m', 'literature-est'),
            density_kg_m3=(4900.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'BUYABLE-CITED (mag-1 ring magnets, deep tiers) = '
                 'the make-vs-buy benchmark for the PM rotor; also '
                 'OUR pottery-kiln sinter rung once powder lands.',
    },
    {
        'name': 'opt-aligned-magnetite-chains',
        'display_name': 'Field-aligned magnetite chains (semi-hard)',
        'family': 'hard-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'msci_material_ref': '',
        'forms_json': json.dumps(['castable-block', 'mortar']),
        'properties_json': _props(
            b_r_t=(0.03, 'T', 'literature-est',
                   'shape-anisotropy chains — WEAK vs hexaferrite '
                   'by an order'),
            h_c_ka_m=(30.0, 'kA/m', 'literature-est'),
            density_kg_m3=(3100.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': '§1b Rung 2 — the msci ferrite-chaining rows '
                 '(lambda=12, 20nm) ARE this physics; field-align '
                 'during cure. Honest ceiling: bias/bearing-assist '
                 '/sensing, NOT main torque (fails the '
                 'torque-magnet predicate by design).',
    },
    {
        'name': 'opt-fe16n2',
        'display_name': "α″-Fe16N2 (aspiration node)",
        'family': 'hard-magnetic',
        'realization_level': 'theoretical',
        'item_ref': '', 'powder_ref': 'fe16n2-theoretical',
        'forms_json': json.dumps(['powder']),
        'properties_json': _props(
            b_r_t=(1.0, 'T', 'theoretical'),
            h_c_ka_m=(190.0, 'kA/m', 'theoretical'),
            b_sat_t=(2.9, 'T', 'theoretical'),
            density_kg_m3=(7200.0, 'kg/m3', 'theoretical')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Literature-demonstrated BY OTHERS (Niron); '
                 'theoretical FOR US — realization says our state, '
                 'the note says the world\'s. Low-temp nitriding '
                 '(~150-200C!) is the tantalizing part.',
    },
    {
        'name': 'opt-mnal-tau',
        'display_name': 'MnAl τ-phase (aspiration node)',
        'family': 'hard-magnetic',
        'realization_level': 'theoretical',
        'item_ref': '',
        'forms_json': json.dumps(['powder']),
        'properties_json': _props(
            b_r_t=(0.55, 'T', 'theoretical',
                   'lab order; real-world (BH)max modest so far'),
            h_c_ka_m=(200.0, 'kA/m', 'theoretical'),
            density_kg_m3=(5100.0, 'kg/m3', 'theoretical')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Dirt-common elements, metastable quench+anneal '
                 'metallurgy — the foundry-adjacent aspiration.',
    },
    {
        'name': 'opt-alnico',
        'display_name': 'Alnico (foundry rung)',
        'family': 'hard-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'forms_json': json.dumps(['sintered-part']),
        'properties_json': _props(
            mu_r_eff=(4.0, '', 'literature-est',
                      'RECOIL permeability. Alnico is the EXCEPTION among hard magnets: its recoil permeability is genuinely several — ~2-6 across grades — not the ~1.1 of a ceramic or NdFeB. A single value applied across the hard-magnet family would be wrong HERE specifically, which is why it is stated per material.'),
            b_r_t=(1.25, 'T', 'literature-est',
                   'HIGH B_r...'),
            h_c_ka_m=(50.0, 'kA/m', 'literature-est',
                      '...but LOW H_c — demagnetizes in motor '
                      'duty without careful circuit design'),
            density_kg_m3=(7300.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Needs foundry ~1600C + field heat-treat (later '
                 'metal-casting tree); cobalt = semi-scarce (not '
                 'rare-earth). H_c 50 FAILS the torque-magnet '
                 'predicate (>=100) — the taxonomy honestly '
                 'excludes it for PM-motor duty (demag risk); '
                 'the threshold is an editable knob.',
    },
    {
        'name': 'opt-exchange-spring',
        'display_name': 'Exchange-spring nanocomposite (long-run)',
        'family': 'hybrid-magnetic',
        'realization_level': 'theoretical',
        'item_ref': '', 'powder_ref': 'exchange-spring-theoretical',
        'forms_json': json.dumps(['powder']),
        'properties_json': _props(
            b_r_t=(0.55, 'T', 'theoretical'),
            h_c_ka_m=(180.0, 'kA/m', 'theoretical'),
            density_kg_m3=(5150.0, 'kg/m3', 'theoretical')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'L4-CLASS GAP flagged: beyond mean-field '
                 'homogenization — aspiration bookkeeping, not '
                 'prediction.',
    },
    {
        'name': 'opt-ndfeb',
        'display_name': 'NdFeB (REFERENCE ONLY)',
        'family': 'hard-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'forms_json': json.dumps(['sintered-part']),
        'properties_json': _props(
            mu_r_eff=(1.1, '', 'literature-est',
                      'RECOIL permeability of a sintered hard ferrite — near 1 because a saturated hard magnet barely responds to an applied field. Standard class value (1.05-1.15) across sintered Sr/Ba grades. This is mu_rec, NOT the initial permeability of a SOFT ferrite, and the two are routinely confused: a soft MnZn reads ~800, this reads ~1.1.'),
            hardness_hv=(600, 'HV', 'literature-est', 'Vickers, literature CLASS value. Contact/tooth faces fail at the SURFACE — this is what resists it'),
            fatigue_class=('brittle-scg', '', 'literature-est', 'decides the fatigue MODEL: brittle ceramics have no metal-style endurance limit — they fail by SUBCRITICAL CRACK GROWTH, so allowable stress keeps falling with cycles forever'),
            scg_exponent_n=(30, '', 'literature-est', 'crack-growth exponent; LOWER is worse. Allowable = strength x N^(-1/n)'),
            weibull_modulus=(10, '', 'literature-est', 'brittle strength SCATTERS; a design must target a survival PROBABILITY, not the mean. Lower m = wider scatter = bigger derate'),
            tensile_mpa=(80.0, 'MPa', 'literature-est', 'literature CLASS value; our castings are untested, and brittle strength scatters widely (Weibull) so the mean is not the design number'),
            youngs_modulus_mpa=(160000.0, 'MPa', 'literature-est', 'FEM elasticity needs E; literature order for this material CLASS, never measured on our castings'),
            poisson_ratio=(0.24, '', 'literature-est'),
            compressive_mpa=(1100.0, 'MPa', 'literature-est', 'the compressive/tensile ASYMMETRY here is exactly why von Mises is the wrong criterion for this material'),
            failure_class=('brittle', '', 'literature-est', 'decides the criterion: brittle -> max PRINCIPAL stress, ductile -> von Mises'),
            b_r_t=(1.3, 'T', 'literature-est'),
            h_c_ka_m=(900.0, 'kA/m', 'literature-est'),
            density_kg_m3=(7500.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_reference_only': True,
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'THE parity benchmark torque_parity() compares '
                 'against (ferrite B_r 0.2-0.4 vs 1.2-1.4 -> '
                 '3-6x gap area for parity, §2d). Against the '
                 'local ethos for USE; priced for HONESTY when a '
                 'citation lands.',
    },
    # ---- pms-1 (2026-12-22): measured rows from open papers. Sections are a filing, never a gate: a material
    # outside its home section is used wherever the physics checks pass (Dustin 2026-12-22).
    {
        'name': 'opt-fe16n2-sps-bulk',
        'display_name': "alpha''-Fe16N2 bulk, spark-plasma sintered (measured, isotropic)",
        'family': 'hard-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'forms_json': json.dumps(['sintered-part']),
        'properties_json': _props(
            b_r_t=(0.714, 'T', 'literature-est',
                   'DERIVED here: mu0 x M_r 96.5 Am2/kg x density 5890 kg/m3 (both measured, ' + _FE16N2_SPS + '); '
                   'isotropic, M_r/M_s 0.42'),
            h_c_ka_m=(86.5, 'kA/m', 'literature-est', 'measured coercivity, ' + _FE16N2_SPS),
            bh_max_kj_m3=(15.71, 'kJ/m3', 'literature-est', 'measured, ' + _FE16N2_SPS),
            m_s_am2_kg=(229.8, 'Am2/kg', 'literature-est', 'measured, ' + _FE16N2_SPS),
            density_kg_m3=(5890.0, 'kg/m3', 'literature-est', 'measured, 79 % of 7440 theoretical, ' + _FE16N2_SPS)),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': 'pms-1',
        'notes': 'The measured bulk state of Fe16N2 (iron + nitrogen only, the most abundant possible magnet). '
                 'Powder: gas-atomised iron, nitrided, 57 % alpha\'\' phase; consolidated by spark plasma '
                 'sintering (pulsed-DC hot press) at 548 K, because the phase decomposes to alpha-Fe + '
                 'gamma\'-Fe4N above ~523 K: it cannot be kiln-sintered like ferrite. H_c 86.5 kA/m is under the '
                 'torque-magnet predicate (100): high remanence, low coercivity, an alnico-like demagnetisation '
                 'risk. Recoil permeability and long-term service temperature: NOT held (unknown).',
    },
    {
        'name': 'opt-sfo-bonded-aligned',
        'display_name': 'SrFe12O19 bonded, injection-moulded, aligned (measured reference)',
        'family': 'hard-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'forms_json': json.dumps(['castable-block']),
        'properties_json': _props(
            b_r_t=(0.248, 'T', 'literature-est', 'measured remanent polarisation J_R, ' + _SFO_FE),
            h_c_ka_m=(219.6, 'kA/m', 'literature-est', 'measured, ' + _SFO_FE)),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': 'pms-1',
        'notes': 'The pure-ferrite twin of opt-sfo-fe-dipolar-bonded, made on the same pilot line (porosity '
                 '3.8 %): the pair reads the soft-phase effect directly. Polymer binder (injection moulding).',
    },
    {
        'name': 'opt-sfo-fe-dipolar-bonded',
        'display_name': 'SrFe12O19 + 10 vol% Fe, bonded, aligned (measured hybrid)',
        'family': 'hybrid-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'forms_json': json.dumps(['castable-block']),
        'properties_json': _props(
            b_r_t=(0.255, 'T', 'literature-est',
                   'measured J_R with 50 nm (and 1 um) Fe; 0.250 with 11 um Fe, ' + _SFO_FE),
            h_c_ka_m=(144.8, 'kA/m', 'literature-est', 'measured with 50 nm Fe (184.7 with 11 um Fe), ' + _SFO_FE)),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': 'pms-1',
        'notes': 'The measured hybrid: +2.8 % remanence over its pure twin (0.255 vs 0.248 T) for -34 % '
                 'coercivity (144.8 vs 219.6 kA/m). NOT exchange-coupled (no hard-soft contact; S-shaped '
                 'demagnetisation curve): the gain is dipolar, ~4 % of the Fe spins align. The exchange-coupled '
                 'ceiling is the magnetics-hybrid-bound analysis; this row is what was achieved.',
    },
    # ---- pms-4 (2026-12-22): advanced switched-reluctance cores and nanocomposite conductors, measured values from
    # open sources only. A row with no B-H curve is catalogue-only for the card until its curve is held.
    {'name': 'opt-go-steel-hi-b', 'display_name': 'Grain-oriented electrical steel, Hi-B (anisotropic)',
     'family': 'switched-reluctance-core', 'realization_level': 'literature-demonstrated', 'item_ref': '',
     'forms_json': json.dumps(['sheet']),
     'properties_json': _props(
         core_loss_w_kg=(0.975, 'W/kg', 'literature-est', 'P1.7/50 along the rolling direction (RD), trial grade '
                         '23Q100; B8 1.902 T in RD, Fu & Fan, Metals 15:268 (2025) (CC BY)')),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': 'ANISOTROPIC: best in RD, worst at ~55 deg from RD (not 90, which elliptical FEA interpolation wrongly '
              'gives); beats 0.3 mm non-oriented only within ~+-30 deg of RD; transverse is slightly worse than NO. '
              'Layout: radial SRM = segmented teeth with RD along each tooth (yoke flux runs across); axial SRM = RD '
              'axial in each tooth (from the AFPM statement, no open axial-SRM GO paper). GO segment rotor in a 6/4 '
              'SRM: +1.5 % efficiency at 1800 rpm (a review citing its ref). Saturation, direction-resolved B-H and '
              '400 Hz loss: NOT held as numbers (figures only): the card cannot run it yet. Sources: ' + _GO},
    {'name': 'opt-fesi-6p5', 'display_name': 'High-silicon steel 6.5 % Si (CVD sheet, 0.1 mm)',
     'family': 'switched-reluctance-core', 'realization_level': 'literature-demonstrated', 'item_ref': '',
     'forms_json': json.dumps(['sheet']),
     'properties_json': _props(
         b_sat_t=(1.79, 'T', 'literature-est', 'J_s, uniform 6.5 % Si, ' + _SI65),
         h_c_ka_m=(0.0183, 'kA/m', 'literature-est', '18.3 A/m DC, ' + _SI65),
         resistivity_ohm_m=(8.35e-7, 'ohm.m', 'literature-est', '83.5 uOhm cm, 10JNEX900, ' + _SI65),
         density_kg_m3=(7490.0, 'kg/m3', 'literature-est', _SI65)),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': 'Isotropic. ~3.5x the resistivity of 3 % Si steel: low eddy loss at SRM pulse frequencies; ~87 % lower '
              'loss than 0.5 % Si at 1 T (Ma 2023); B at 6000 A/m ~17 % lower. Si is on the US 2025 critical list but '
              'abundant. The card runs it through bh_curves frohlich-fesi-6.5 (a MODEL curve, J_s cited).'},
    {'name': 'opt-feco-49-2v', 'display_name': 'Iron-cobalt Fe-49Co-2V (1J22, 0.35 mm)',
     'family': 'switched-reluctance-core', 'realization_level': 'literature-demonstrated', 'item_ref': '',
     'forms_json': json.dumps(['sheet']),
     'properties_json': _props(b_sat_t=(2.3, 'T', 'literature-est', 'measured peak B_s, annealed 850 C, ' + _FECO)),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': 'The highest saturation (more flux per tooth = more SRM torque before saturation), loss about that of Si '
              'steel at low and mid frequency. COBALT ~49 % (critical, semi-scarce) and vanadium: fails the abundant '
              'tiers, kept as a row. Resistivity in the source carries a unit error: not taken. No B-H curve held.'},
    {'name': 'opt-amorphous-fesib', 'display_name': 'Amorphous Fe-Si-B ribbon (Fe80B11Si9, ~22 um)',
     'family': 'switched-reluctance-core', 'realization_level': 'literature-demonstrated', 'item_ref': '',
     'forms_json': json.dumps(['ribbon']),
     'properties_json': _props(
         b_sat_t=(1.56, 'T', 'literature-est', '2605SA1, ' + _AMOR),
         core_loss_w_kg=(1.6, 'W/kg', 'literature-est', 'measured on a stator at 1.0 T / 400 Hz (0.21 at 50 Hz, 9.5 '
                         'at 2 kHz), at least 6x below a non-oriented stator at 400 Hz, ' + _AMOR)),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': 'Very low loss, lower saturation. Axial-flux stators are spiral-wound from ribbon with slots cut in one '
              'face, and the expired US 7,144,468 B2 names switched reluctance motors as a use. Boron is on the US '
              '2025 critical list. Permeability not held; no B-H curve held.'},
    {'name': 'opt-nanomet', 'display_name': 'Nanocrystalline Fe-Co-Si-B-P-Cu ribbon (NANOMET type, 30 um)',
     'family': 'switched-reluctance-core', 'realization_level': 'literature-demonstrated', 'item_ref': '',
     'forms_json': json.dumps(['ribbon']),
     'properties_json': _props(
         b_sat_t=(1.80, 'T', 'literature-est', _NANOMET),
         h_c_ka_m=(0.0074, 'kA/m', 'literature-est', '7.4 A/m, ' + _NANOMET),
         core_loss_w_kg=(0.51, 'W/kg', 'literature-est', 'W1.5/50, ' + _NANOMET)),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': 'Si-steel saturation with ribbon losses. Replacing a non-oriented core in a BLDC motor (80 mN m, 1920 rpm) '
              'cut core loss 1.4 -> 0.4 W and raised efficiency 85 -> 91 % (same source). Contains 4 % Co and B.'},
    {'name': 'opt-finemet-type', 'display_name': 'Nanocrystalline Fe-Si-B-Nb-Cu ribbon (FINEMET type, 18 um)',
     'family': 'switched-reluctance-core', 'realization_level': 'literature-demonstrated', 'item_ref': '',
     'forms_json': json.dumps(['ribbon']),
     'properties_json': _props(
         b_sat_t=(1.2, 'T', 'literature-est', '"near 1.2 T", ' + _FINEMET),
         resistivity_ohm_m=(1.41e-6, 'ohm.m', 'literature-est', '141 uOhm cm, ' + _FINEMET),
         density_kg_m3=(7730.0, 'kg/m3', 'literature-est', _FINEMET)),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': 'High-frequency soft ribbon (data to 300 mT only): low saturation for SRM torque; a soft-core-section '
              'candidate as much as an SRM one. Niobium (critical) and boron.'},
    {'name': 'opt-smc-iron-epoxy', 'display_name': 'Soft magnetic composite, iron powder + 0.2 % epoxy (700 MPa)',
     'family': 'switched-reluctance-core', 'realization_level': 'literature-demonstrated', 'item_ref': '',
     'forms_json': json.dumps(['powder', 'sintered-part']),
     'properties_json': _props(
         density_kg_m3=(7370.0, 'kg/m3', 'literature-est', _SMC),
         core_loss_w_kg=(89.06, 'W/kg', 'literature-est', '1 T / 400 Hz at 20 C (80.83 at 125 C; 8.68 at 50 Hz), '
                         + _SMC)),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': '1.33 T at 5000 A/m (best mix; B-H independent of temperature); bending strength 84.5 MPa. ISOTROPIC '
              'magnetically and thermally, so 3-D flux paths (axial-flux teeth + yoke in one pressed part) need no '
              'laminations; lower permeability, saturation and strength than laminations. Pressed at P0 (cold die) '
              'and cured, a local route. No saturation or B-H table held as numbers.'},
    {'name': 'opt-no20-thin-steel', 'display_name': 'Thin non-oriented electrical steel NO20 (0.20 mm)',
     'family': 'switched-reluctance-core', 'realization_level': 'literature-demonstrated', 'item_ref': '',
     'forms_json': json.dumps(['sheet']),
     'properties_json': _props(
         core_loss_w_kg=(12.1, 'W/kg', 'literature-est', '1.0 T / 400 Hz standard value (30.1 at 1.5 T), ' + _NO20),
         resistivity_ohm_m=(5.1e-7, 'ohm.m', 'literature-est', '51 uOhm cm, ' + _NO20),
         tensile_mpa=(450.0, 'MPa', 'literature-est', 'Rm, ' + _NO20),
         density_kg_m3=(7650.0, 'kg/m3', 'literature-est', _NO20)),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': 'Measured on a whole SRM stator stack: laser cutting added ~200 % loss at 1.5 T / 50 Hz and ~50 % at '
              '400 Hz (same source), so the cutting route matters as much as the grade. No B-H curve held.'},
    {'name': 'opt-anisotropic-smc', 'display_name': 'Field-aligned (anisotropic) iron-powder composite',
     'family': 'switched-reluctance-core', 'realization_level': 'theoretical', 'item_ref': '',
     'forms_json': json.dumps(['powder', 'sintered-part']),
     'properties_json': _props(),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': 'An SMC pressed after 1 T field pulses align the particles: U-shaped pieces in a synchronous reluctance '
              'rotor gave a d/q reactance ratio of 12 (8-15; prior art 4-6), compacted at 50 tsi, ' + _ASMC + '. No '
              'permeability, loss or strength numbers given: an aspiration row. Made on the P1 field-aligning press.'},
    {'name': 'opt-cu-cnt-cucr-bulk', 'display_name': 'Cu(Cr)-CNT composite, 5 vol% MWCNT (bulk, low TCR)',
     'family': 'electric-conductor', 'realization_level': 'literature-demonstrated', 'item_ref': '',
     'forms_json': json.dumps(['sintered-part']),
     'properties_json': _props(
         sigma_s_m=(5.491e7, 'S/m', 'literature-est', '94.66 % IACS, ' + _CUCNT),
         tcr_per_k=(0.0014511, '1/K', 'literature-est', '1451.1 ppm/C over 25-125 C (copper 3658 in the same work), '
                    + _CUCNT),
         density_kg_m3=(8562.0, 'kg/m3', 'literature-est', _CUCNT)),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': 'THE nanocomposite effect that matters for a hot winding: resistance rises ~2.5x more slowly with '
              'temperature than copper, so above ~60 C it conducts better than copper. A BULK disc, not a wire: a '
              'what-if conductor for the card. Drawing it into enamelled wire, enamel compatibility and ageing: '
              'unknown. Chromium in the matrix.'},
    {'name': 'opt-cu-graphene-wire', 'display_name': 'Graphene-coated copper wire (80 um)',
     'family': 'electric-conductor', 'realization_level': 'literature-demonstrated', 'item_ref': '',
     'forms_json': json.dumps(['wire']),
     'properties_json': _props(
         sigma_s_m=(5.86e7, 'S/m', 'literature-est', '101.03 % IACS x 5.8e7 (derived from the stated % IACS), '
                    'still ~3.1 % above annealed Cu at 3-9 % strain, ' + _CUGR)),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': 'The best measured WIRE: +1 % over the annealed standard, +3.2 % over its own annealed wire, UTS +14.8 %. '
              'TCR of the wire: NOT held (a coated foil showed 0.00398, as copper), so the card refuses it rather '
              'than assume one. CVD at 960 C.'},
    {'name': 'opt-cu-cnt-wire-commercial', 'display_name': 'Cu-CNT wire, commercial 20 AWG (~5 vol% CNT)',
     'family': 'electric-conductor', 'realization_level': 'literature-demonstrated', 'item_ref': '',
     'forms_json': json.dumps(['wire']),
     'properties_json': _props(
         sigma_s_m=(5.021e7, 'S/m', 'literature-est', 'comparator diameter, the lowest of the measured samples '
                    '(5.021-5.413e7), ' + _NASA15)),
     'role_overrides_json': '{}', 'is_prior': True, 'provenance_id': 'pms-4',
     'notes': 'Measured 6.7-13 % BELOW the IACS standard, ~3 % below pure Cu from RT to 340 C; ampacity 3.8 % LOWER '
              'than copper (' + _NASA17 + '). A real wire with no gain yet. TCR and density: not held.'},
    # ---------------- ELECTRIC CONDUCTORS ---------------- #
    {
        'name': 'opt-copper-magnet-wire',
        'display_name': 'Copper magnet wire (enameled)',
        'family': 'electric-conductor',
        'realization_level': 'made-and-measured',
        'item_ref': 'magnet-wire-copper',
        'forms_json': json.dumps(['wire']),
        'properties_json': _props(
            hardness_hv=(50, 'HV', 'literature-est', 'Vickers, literature CLASS value. Contact/tooth faces fail at the SURFACE — this is what resists it'),
            fatigue_class=('ductile-no-endurance-limit', '', 'literature-est', 'decides the fatigue MODEL: brittle ceramics have no metal-style endurance limit — they fail by SUBCRITICAL CRACK GROWTH, so allowable stress keeps falling with cycles forever'),
            tensile_mpa=(210.0, 'MPa', 'literature-est', 'literature CLASS value; our castings are untested, and brittle strength scatters widely (Weibull) so the mean is not the design number'),
            youngs_modulus_mpa=(117000.0, 'MPa', 'literature-est', 'FEM elasticity needs E; literature order for this material CLASS, never measured on our castings'),
            poisson_ratio=(0.34, '', 'literature-est'),
            compressive_mpa=(210.0, 'MPa', 'literature-est', 'the compressive/tensile ASYMMETRY here is exactly why von Mises is the wrong criterion for this material'),
            failure_class=('ductile', '', 'literature-est', 'decides the criterion: brittle -> max PRINCIPAL stress, ductile -> von Mises'),
            sigma_s_m=(5.8e7, 'S/m', 'literature-est',
                       'pms-4: annealed-copper standard (IACS) 1.7241 uOhm cm at 20 C = 100/58, ' + _NBS100 +
                       ' (was 5.96e7, the pure-copper figure; the cards always used IACS)'),
            tcr_per_k=(0.00393, '1/K', 'literature-est', 'temperature coefficient at 20 C, 100 % IACS, ' + _NBS100),
            density_kg_m3=(8890.0, 'kg/m3', 'literature-est', 'at 20 C, ' + _NBS100 + ' (was 8960, uncited)')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'made-and-measured is fair here: commodity wire '
                 'IS the measured state of the art, cited '
                 '31-108/kg by gauge (mag-1). Power current '
                 'stays in magnet wire — every ferrite-CNT '
                 'report prints this.',
    },
    {
        'name': 'opt-aluminum-wire',
        'display_name': 'Aluminum winding wire',
        'family': 'electric-conductor',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'forms_json': json.dumps(['wire']),
        'properties_json': _props(
            sigma_s_m=(3.538e7, 'S/m', 'literature-est',
                       'pms-4: EC-H19 aluminium 61.0 % IACS, 0.028264 Ohm mm2/m at 20 C, ' + _NBS109 + ' (was 3.5e7, '
                       'uncited; EC-0 annealed is 61.8 %)'),
            tcr_per_k=(0.00403, '1/K', 'literature-est', 'EC-H19 at 20 C, ' + _NBS109),
            density_kg_m3=(2703.0, 'kg/m3', 'literature-est', 'at 20 C, ' + _NBS109)),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Power-lite alternative (61% IACS but 1/3 the '
                 'density — better sigma/kg than copper). '
                 'UNCITED: the mag-1 hunt found NO posted retail '
                 'price (Amazon/eBay bot-blocked) — a named gap.',
    },
    {
        'name': 'opt-ferrite-cnt-composite',
        'display_name': 'Ferrite-CNT composite (magnetic + signal)',
        'family': 'electric-conductor',
        'realization_level': 'recipe-seeded',
        'item_ref': 'ferrite-cnt-solgel-mortar',
        'forms_json': json.dumps(['mortar', 'trace',
                                  'castable-block']),
        'properties_json': _props(
            sigma_s_m=(227.0, 'S/m', 'literature-est',
                       'msci-23 percolation @2vol% CNT — '
                       'simulated'),
            mu_r_eff=(1.6, '', 'literature-est',
                      'ferrite fraction sets mu — simulated '
                      'order'),
            density_kg_m3=(2900.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Dual-property mortar (9.96/kg cascaded, mag-1); '
                 'sensor wiring disappears into the monolith. '
                 'Copper gap ~5 orders — printed on every report.',
    },
    {
        'name': 'opt-graphite-composite',
        'display_name': 'Graphite/carbon-black composite trace',
        'family': 'electric-conductor',
        'realization_level': 'literature-demonstrated',
        'item_ref': 'graphite-powder',
        'forms_json': json.dumps(['trace', 'mortar']),
        'properties_json': _props(
            sigma_s_m=(50.0, 'S/m', 'literature-est',
                       'percolated graphite-in-binder order — '
                       'loading-dependent, unverified here'),
            density_kg_m3=(2100.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'The CHEAP common conductive filler (cited est '
                 '18.99/lb, mag-1) — resistive/signal grade; '
                 'the humble alternative to CNT.',
    },
    {
        'name': 'opt-cnt-yarn',
        'display_name': 'CNT yarn (commercial yarn measured; not made here)',
        'family': 'electric-conductor',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'forms_json': json.dumps(['wire']),
        'properties_json': _props(
            sigma_s_m=(2.782e5, 'S/m', 'literature-est',
                       'pms-4: MEASURED commercial 28 AWG CNT yarn (Nanocomp), ' + _NASA15 + '; it failed at ~1 A after '
                       '~10 min at 237-296 C (' + _NASA17 + '). Best acid-spun doped fibre 10.9 MS/m, typical 2.5-8.5 '
                       '(Bulmer et al., Adv. Mater. 2021, CC BY, a review)'),
            density_kg_m3=(830.0, 'kg/m3', 'literature-est', 'the same yarn, ' + _NASA15)),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'CNT synthesis is the EXPLICIT far-off '
                 'assumption (src-6) — yarn even further. '
                 'pms-4: now literature-demonstrated by a measured commercial yarn (~200x copper resistivity, '
                 'fails at ~1 A); still simulation-only for us.',
    },
    # ------------- CONTAINMENT / STRUCTURAL / BEARING ------------- #
    {
        'name': 'opt-plain-geopolymer',
        'display_name': 'Plain geopolymer (structural + fence)',
        'family': 'containment-structural',
        'realization_level': 'recipe-seeded',
        'item_ref': 'geopolymer-mix',
        'forms_json': json.dumps(['castable-block', 'mortar']),
        'properties_json': _props(
            hardness_hv=(90, 'HV', 'literature-est', 'Vickers, literature CLASS value. Contact/tooth faces fail at the SURFACE — this is what resists it'),
            fatigue_class=('brittle-scg', '', 'literature-est', 'decides the fatigue MODEL: brittle ceramics have no metal-style endurance limit — they fail by SUBCRITICAL CRACK GROWTH, so allowable stress keeps falling with cycles forever'),
            scg_exponent_n=(15, '', 'literature-est', 'crack-growth exponent; LOWER is worse. Allowable = strength x N^(-1/n)'),
            weibull_modulus=(8, '', 'literature-est', 'brittle strength SCATTERS; a design must target a survival PROBABILITY, not the mean. Lower m = wider scatter = bigger derate'),
            youngs_modulus_mpa=(18000.0, 'MPa', 'literature-est', 'FEM elasticity needs E; literature order for this material CLASS, never measured on our castings'),
            poisson_ratio=(0.2, '', 'literature-est'),
            compressive_mpa=(60.0, 'MPa', 'literature-est', 'the compressive/tensile ASYMMETRY here is exactly why von Mises is the wrong criterion for this material'),
            failure_class=('brittle', '', 'literature-est', 'decides the criterion: brittle -> max PRINCIPAL stress, ductile -> von Mises'),
            mu_r_eff=(1.0, '', 'literature-est'),
            tensile_mpa=(4.0, 'MPa', 'literature-est',
                         'flexural/tensile literature order for '
                         'ambient-cured — OUR mixes unmeasured'),
            sigma_s_m=(1.0e-5, 'S/m', 'literature-est'),
            density_kg_m3=(2000.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'Structural body + flux fence (mu~1) at 1.11/kg '
                 'cascaded. tensile 4 MPa FAILS the 5 MPa '
                 'structural predicate -> honestly unviable for '
                 'rotor containment until OUR measured rows beat '
                 'it (or the knob moves with reason).',
    },
    {
        'name': 'opt-fired-ceramic',
        'display_name': 'Fired ceramic (Table 8.8 structural rung)',
        'family': 'containment-structural',
        'realization_level': 'recipe-seeded',
        'item_ref': '',
        'forms_json': json.dumps(['sintered-part',
                                  'castable-block']),
        'properties_json': _props(
            hardness_hv=(600, 'HV', 'literature-est', 'Vickers, literature CLASS value. Contact/tooth faces fail at the SURFACE — this is what resists it'),
            fatigue_class=('brittle-scg', '', 'literature-est', 'decides the fatigue MODEL: brittle ceramics have no metal-style endurance limit — they fail by SUBCRITICAL CRACK GROWTH, so allowable stress keeps falling with cycles forever'),
            scg_exponent_n=(30, '', 'literature-est', 'crack-growth exponent; LOWER is worse. Allowable = strength x N^(-1/n)'),
            weibull_modulus=(10, '', 'literature-est', 'brittle strength SCATTERS; a design must target a survival PROBABILITY, not the mean. Lower m = wider scatter = bigger derate'),
            youngs_modulus_mpa=(90000.0, 'MPa', 'literature-est', 'FEM elasticity needs E; literature order for this material CLASS, never measured on our castings'),
            poisson_ratio=(0.22, '', 'literature-est'),
            compressive_mpa=(400.0, 'MPa', 'literature-est', 'the compressive/tensile ASYMMETRY here is exactly why von Mises is the wrong criterion for this material'),
            failure_class=('brittle', '', 'literature-est', 'decides the criterion: brittle -> max PRINCIPAL stress, ductile -> von Mises'),
            mu_r_eff=(1.0, '', 'literature-est'),
            tensile_mpa=(30.0, 'MPa', 'literature-est'),
            density_kg_m3=(2400.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'The dimensional-stability + strength escalation '
                 '(T2 in the §2c ladder); kiln energy '
                 'excluded-loud.',
    },
    {
        'name': 'opt-hexaferrite-pm-ring',
        'display_name': 'Hexaferrite PM ring (bearing centering)',
        'family': 'hard-magnetic',
        'realization_level': 'literature-demonstrated',
        'item_ref': 'ceramic-ring-magnet',
        'forms_json': json.dumps(['sintered-part']),
        'properties_json': _props(
            mu_r_eff=(1.1, '', 'literature-est',
                      'RECOIL permeability of a sintered hard ferrite — near 1 because a saturated hard magnet barely responds to an applied field. Standard class value (1.05-1.15) across sintered Sr/Ba grades. This is mu_rec, NOT the initial permeability of a SOFT ferrite, and the two are routinely confused: a soft MnZn reads ~800, this reads ~1.1.'),
            b_r_t=(0.39, 'T', 'literature-est'),
            h_c_ka_m=(260.0, 'kA/m', 'literature-est'),
            density_kg_m3=(4900.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'The magnetic-bearing candidate — Earnshaw '
                 'honesty travels on every match via the role.',
    },
    {
        'name': 'opt-alumina',
        'display_name': 'Alumina (jewel/pin contact)',
        'family': 'containment-structural',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'msci_material_ref': 'alumina-geopolymer',
        'forms_json': json.dumps(['sintered-part']),
        'properties_json': _props(
            hardness_hv=(1600, 'HV', 'literature-est', 'Vickers, literature CLASS value. Contact/tooth faces fail at the SURFACE — this is what resists it'),
            fatigue_class=('brittle-scg', '', 'literature-est', 'decides the fatigue MODEL: brittle ceramics have no metal-style endurance limit — they fail by SUBCRITICAL CRACK GROWTH, so allowable stress keeps falling with cycles forever'),
            scg_exponent_n=(45, '', 'literature-est', 'crack-growth exponent; LOWER is worse. Allowable = strength x N^(-1/n)'),
            weibull_modulus=(15, '', 'literature-est', 'brittle strength SCATTERS; a design must target a survival PROBABILITY, not the mean. Lower m = wider scatter = bigger derate'),
            youngs_modulus_mpa=(370000.0, 'MPa', 'literature-est', 'FEM elasticity needs E; literature order for this material CLASS, never measured on our castings'),
            poisson_ratio=(0.22, '', 'literature-est'),
            compressive_mpa=(2500.0, 'MPa', 'literature-est', 'the compressive/tensile ASYMMETRY here is exactly why von Mises is the wrong criterion for this material'),
            failure_class=('brittle', '', 'literature-est', 'decides the criterion: brittle -> max PRINCIPAL stress, ductile -> von Mises'),
            tensile_mpa=(260.0, 'MPa', 'literature-est'),
            mu_r_eff=(1.0, '', 'literature-est'),
            density_kg_m3=(3950.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'The ONE mechanically-constrained axis of the '
                 'Earnshaw-honest bearing (jewel/pin, '
                 'near-frictionless point contact).',
    },
    {
        'name': 'opt-ptfe-graphite-pad',
        'display_name': 'PTFE/graphite dry-slide pad',
        'family': 'containment-structural',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'forms_json': json.dumps(['sintered-part']),
        'properties_json': _props(
            tensile_mpa=(25.0, 'MPa', 'literature-est'),
            density_kg_m3=(2200.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': PROV,
        'notes': 'The humble constrained-axis option (uncited — '
                 'hunt named); often beats cleverness.',
    },
    {
        'name': 'opt-galvanized-bio-steel',
        'display_name': 'Galvanized bio-steel (biocarbon-reduced, '
                        'zinc-coated)',
        'family': 'containment-structural',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'forms_json': json.dumps(['sheet', 'rod', 'cut-part']),
        'properties_json': _props(
            hardness_hv=(150, 'HV', 'literature-est',
                         'mild steel; the zinc layer itself is much '
                         'softer (~40 HV) and wears off a contact '
                         'face first'),
            fatigue_class=('ductile-endurance-limit', '',
                           'literature-est',
                           'a REAL endurance limit — the property '
                           'our cast brittle parts do not have'),
            endurance_limit_ratio=(0.45, '', 'literature-est'),
            youngs_modulus_mpa=(200e3, 'MPa', 'literature-est'),
            poisson_ratio=(0.29, '', 'literature-est'),
            tensile_mpa=(350.0, 'MPa', 'literature-est'),
            compressive_mpa=(350.0, 'MPa', 'literature-est'),
            failure_class=('ductile', '', 'literature-est'),
            weibull_modulus=(None, '', 'n/a',
                             'ductile metals are not Weibull-'
                             'governed; they yield rather than '
                             'failing from the worst flaw'),
            mu_r_eff=(2000.0, '', 'literature-est',
                      'FERROMAGNETIC — excellent as a flux path, '
                      'DISQUALIFYING as a field-transparent part'),
            sigma_s_m=(6.99e6, 'S/m', 'literature-est',
                       'conductive: eddy currents in a changing '
                       'field. The zinc coat (1.7e7 S/m) is worse '
                       'still'),
            density_kg_m3=(7850.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': 'mag-17',
        'notes': 'BIO ROUTE, honestly: iron ore reduced with '
                 'BIOCHAR/charcoal instead of coke is real and was '
                 'historically the ONLY route (charcoal blast '
                 'furnaces predate coke); modern green steel uses '
                 'biocarbon or hydrogen. So the CARBON can be bio. '
                 'The ZINC cannot — galvanizing needs smelted zinc, '
                 'and no bio route to it exists in this stack '
                 '(bioleaching recovers zinc from tailings, which '
                 'is recovery, not production). Call it '
                 'bio-CARBON steel, not bio steel, or the name '
                 'overclaims. MAGNETICALLY: mu~2000 makes this an '
                 'EXCELLENT stator/flux-path material — far better '
                 'than our mu~2 castings — and simultaneously '
                 'disqualifies it for any field-transparent role '
                 'like a pinion. Same material, opposite verdicts, '
                 'which is exactly why roles are per-PART.',
    },
    {
        'name': 'opt-brass-cuzn',
        'display_name': 'Brass (Cu-Zn) — the clock-pinion alloy',
        'family': 'containment-structural',
        'realization_level': 'literature-demonstrated',
        'item_ref': '',
        'forms_json': json.dumps(['rod', 'cut-part']),
        'properties_json': _props(
            hardness_hv=(120, 'HV', 'literature-est',
                         'cold-worked CuZn37; hard enough to hold a '
                         'tooth profile where pure copper (50 HV) '
                         'brinells'),
            fatigue_class=('ductile-no-endurance-limit', '',
                           'literature-est',
                           'copper alloys have NO true endurance '
                           'limit — the S-N curve keeps falling'),
            youngs_modulus_mpa=(100e3, 'MPa', 'literature-est'),
            poisson_ratio=(0.34, '', 'literature-est'),
            tensile_mpa=(340.0, 'MPa', 'literature-est'),
            compressive_mpa=(340.0, 'MPa', 'literature-est'),
            failure_class=('ductile', '', 'literature-est'),
            mu_r_eff=(1.0, '', 'literature-est',
                      'NON-magnetic — the property that makes it a '
                      'pinion material inside a magnetic machine'),
            sigma_s_m=(1.5e7, 'S/m', 'literature-est',
                       'STILL CONDUCTIVE: brass fails a strict '
                       'field-transparent test on eddy currents. '
                       'Real movements accept this because the '
                       'pinion sits OUTSIDE the working gap where '
                       'dB/dt is small — a geometry argument this '
                       'property-only screen cannot make'),
            density_kg_m3=(8470.0, 'kg/m3', 'literature-est')),
        'role_overrides_json': '{}',
        'is_prior': True, 'provenance_id': 'mag-17',
        'notes': 'WHAT REAL CLOCK MOVEMENTS USE for pinions and '
                 'wheels, and the answer the role screen was '
                 'reaching for: non-magnetic, hard enough to hold a '
                 'tooth, ductile so it yields rather than shatters. '
                 'BIO ROUTE: the copper half is genuinely '
                 'bio-reachable — BIOLEACHING with Acidithiobacillus '
                 'is ~20% of world copper production TODAY and the '
                 'biomining module already seeds that agent; zinc '
                 'is bio-RECOVERABLE from tailings but not '
                 'bio-produced. So brass is partly bio-sourceable '
                 'and the honest claim is "bioleached copper", not '
                 '"bio brass".',
    },
]


# mat-3 (MATERIALS_UNIFICATION_PLAN): every option points at its core material (magnetics.custom.material_core.CORE_NAMES), and
# records the section condition its values sit under where the core's default state is another contributor's.
# properties_json above stays the mirror.
from magnetics.custom.material_core import annotate_options as _annotate_options  # noqa: E402

_annotate_options(SEED_MATERIAL_OPTIONS)
