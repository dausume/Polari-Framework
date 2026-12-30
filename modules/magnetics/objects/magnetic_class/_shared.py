"""
@module magnetics.objects.magnetic_class._shared

arc mcl (Dustin 2026-12-07): "build a catalog of different kinds of materials and magnetic behavior categorizations that
are needed for different parts of a motor. We also need to account for compatibility of different kinds of materials
for being composited, like compositing metals together that are ferrimagnetic and ferromagnetic for tuning magnetic
field amplification."

Four row kinds, all seeded here:
  MagneticBehaviourClass     the classes, on three axes: ORDERING (dia / para / ferro / ferri / antiferro /
                             superpara), COERCIVITY (soft / semi-hard / hard), CONDUCTION (conductor / resistive /
                             insulator)
  MaterialMagneticProfile    which classes each magnetics MaterialOption's material falls in, + its ordering
                             temperature (Curie / Neel), each with a source
  MotorPartSlot              a part of a motor (stator core, PM, plunger, bore liner ...), the classes it allows and
                             the ACTIVE ROLES it performs (composition.custom.part_roles: reused, not redefined)
  MagneticCompositeRule      what happens when two ordering classes are composited: the coupling scale, what it
                             tunes, the effective-property rule, process hazards

HONESTY carried by every composite verdict: compositing does not AMPLIFY beyond the constituents. A composite's
permeability lies between the Hashin-Shtrikman bounds of its phases and its saturation is the volume average; what a
composite TUNES is the trade (permeability vs saturation vs eddy loss vs coercivity), not the ceiling.
"""

PROV = 'mcl-0'

#: the magnetic RESPONSE / ORDERING axis (Dustin 2026-12-07: "antiferromagnetic and all other magnetic material
#: categorizations need done as well")
ORDERING = ('diamagnetic', 'superconducting', 'paramagnetic', 'ferromagnetic', 'ferrimagnetic', 'antiferromagnetic',
            'canted-antiferromagnetic', 'altermagnetic', 'helimagnetic', 'spin-glass', 'superparamagnetic')
COERCIVITY = ('soft', 'semi-hard', 'hard', 'not-applicable')
CONDUCTION = ('conductor', 'resistive', 'insulator')
#: where the preferred magnetisation direction comes from
ANISOTROPY = ('magnetocrystalline-uniaxial', 'magnetocrystalline-cubic', 'shape', 'stress-induced', 'field-induced',
              'exchange-interface', 'random-averaged', 'not-applicable')
#: whether the easy axes of the grains are lined up (anisotropic magnet grades) or random (isotropic grades)
ALIGNMENT = ('aligned', 'isotropic', 'not-applicable')
#: the form / microstructure the material is used in
MICROSTRUCTURE = ('single-crystal', 'cast', 'wrought', 'laminated-sheet', 'sintered', 'bonded', 'powder',
                  'amorphous-ribbon', 'nanocrystalline', 'thin-film', 'colloid', 'wire')
#: coupled effects: magnetism coupled to strain, heat, resistance, electric polarisation, light, shape
FUNCTIONAL = ('magnetostrictive', 'giant-magnetostrictive', 'magnetocaloric', 'magnetoresistive', 'hall-effect',
              'magnetoelectric', 'magneto-optic', 'magnetic-shape-memory', 'metamagnetic-transition',
              'spin-reorientation', 'flux-pinning')
#: the microscopic mechanism of a weak (non-ordered) response
MECHANISM = ('core-diamagnetism', 'landau-diamagnetism', 'perfect-diamagnetism', 'curie-paramagnetism',
             'pauli-paramagnetism', 'van-vleck-paramagnetism')
AXES = {'ordering': ORDERING, 'coercivity': COERCIVITY, 'conduction': CONDUCTION, 'anisotropy': ANISOTROPY,
        'alignment': ALIGNMENT, 'microstructure': MICROSTRUCTURE, 'functional': FUNCTIONAL, 'mechanism': MECHANISM}
#: ordered with a large net moment: can carry flux / be a magnet
ORDERED = ('ferromagnetic', 'ferrimagnetic')
#: families used by the generated composite rules
ORDER_GROUP = {'diamagnetic': 'inert', 'paramagnetic': 'inert', 'ferromagnetic': 'ordered', 'ferrimagnetic': 'ordered',
               'canted-antiferromagnetic': 'weak-net', 'antiferromagnetic': 'compensated',
               'altermagnetic': 'compensated', 'helimagnetic': 'frustrated', 'spin-glass': 'frustrated',
               'superparamagnetic': 'nano', 'superconducting': 'superconducting'}
#: what the ordering temperature is called for each class
ORDER_TEMP_KIND = {'ferromagnetic': 'Curie', 'ferrimagnetic': 'Curie', 'antiferromagnetic': 'Neel',
                   'canted-antiferromagnetic': 'Neel', 'altermagnetic': 'Neel', 'helimagnetic': 'helical ordering',
                   'spin-glass': 'freezing', 'superparamagnetic': 'blocking', 'superconducting': 'critical (Tc)'}

#: KNOBS: class boundaries (conventions, not physics). Coercivity: soft < 1 kA/m, hard > 10 kA/m is a common
#: textbook split (e.g. Coey, Magnetism and Magnetic Materials, 2010, ch. 8 vs 9 framing); semi-hard between.
HC_SOFT_MAX_A_M = 1.0e3
HC_HARD_MIN_A_M = 1.0e4
#: conduction: >= 1e5 S/m carries eddy currents at motor frequencies in mm parts; <= 1e-6 S/m is an insulator.
SIGMA_CONDUCTOR_MIN = 1.0e5
SIGMA_INSULATOR_MAX = 1.0e-6


def coercivity_class(h_c_a_m):
    if h_c_a_m is None:
        return ''
    return 'soft' if h_c_a_m < HC_SOFT_MAX_A_M else ('hard' if h_c_a_m > HC_HARD_MIN_A_M else 'semi-hard')


def conduction_class(sigma):
    if sigma is None:
        return ''
    return 'conductor' if sigma >= SIGMA_CONDUCTOR_MIN else ('insulator' if sigma <= SIGMA_INSULATOR_MAX
                                                             else 'resistive')


def _cls(name, axis, display, chi, order_temp, how, motor_use, examples):
    return dict(name='%s:%s' % (axis, name), value=name, axis=axis, display_name=display, susceptibility_note=chi, ordering_temperature=order_temp,
                description=how, motor_use=motor_use, examples=examples, is_prior=True, provenance_id=PROV,
                source='textbook classification (e.g. Wikipedia "Magnetism", CC BY-SA; Coey 2010)')


SEED_BEHAVIOUR_CLASSES = [
    _cls('diamagnetic', 'ordering', 'Diamagnetic', 'chi < 0, |chi| ~1e-5 (mu_r just below 1)', 'none',
         'Every material; induced moments oppose the field. Alone it is "non-magnetic".',
         'field-inert structure, bore liners, shafts and carriers near the gap, winding conductor (copper)',
         'copper, brass, alumina, PTFE, graphite, PLA'),
    _cls('paramagnetic', 'ordering', 'Paramagnetic', 'chi > 0, ~1e-5..1e-3 (mu_r just above 1)', 'none',
         'Unpaired moments align weakly with the field; no order, no remanence.',
         'field-inert like diamagnets for motor purposes', 'aluminium, austenitic stainless (mostly), geopolymer'),
    _cls('ferromagnetic', 'ordering', 'Ferromagnetic', 'mu_r 1e2..1e5 (soft) until saturation', 'Curie temperature',
         'Moments align PARALLEL (exchange); high saturation, metallic, so conducting: eddy currents.',
         'soft: stator/rotor cores, plungers, frames; hard: metallic permanent magnets',
         'iron, electrical steel, nickel, cobalt, alnico, NdFeB, Fe16N2, MnAl-tau'),
    _cls('ferrimagnetic', 'ordering', 'Ferrimagnetic', 'mu_r 10..1e4 (soft ferrites)', 'Curie (ferrimagnetic) temperature',
         'Two unequal ANTI-parallel sublattices: a net moment. Mostly oxides, so resistive/insulating: low eddy '
         'loss, but saturation about 1/4-1/2 of iron.',
         'soft: high-frequency or low-loss cores; hard (hexaferrites): cheap permanent magnets',
         'magnetite, maghemite, NiZn / MnZn ferrite, Sr / Ba hexaferrite'),
    _cls('antiferromagnetic', 'ordering', 'Antiferromagnetic', 'chi small and positive; no net moment', 'Neel temperature',
         'Equal anti-parallel sublattices cancel. No bulk use as a flux carrier; at thin-film interfaces it pins a '
         'ferromagnet (exchange bias).', 'none in bulk motor parts', 'MnO, NiO, chromium, hematite (weakly canted)'),
    _cls('superparamagnetic', 'ordering', 'Superparamagnetic', 'large chi, zero coercivity, zero remanence',
         'blocking temperature',
         'Single-domain nanoparticles (~<20 nm) whose moment flips thermally: magnetic but cannot hold remanence.',
         'ferrofluid seals/dampers; NOT a magnet; diluted it lowers mu', 'nano-magnetite in ferrofluid'),
    _cls('superconducting', 'ordering', 'Superconducting (perfect diamagnet)', 'chi = -1 (Meissner flux exclusion, '
         'type II: flux pinned in vortices)', 'critical temperature Tc',
         'Below Tc: zero resistance and flux expulsion / pinning. Cryogenic (YBCO 93 K, NbTi ~10 K).',
         'superconducting windings (HTS / LTS motors), trapped-field bulk magnets, flux shields; cryostat required',
         'YBCO, NbTi, MgB2'),
    _cls('canted-antiferromagnetic', 'ordering', 'Canted antiferromagnet (weak ferromagnet)',
         'small net moment from canted sublattices', 'Neel temperature (+ spin-reorientation, e.g. Morin)',
         'Antiferromagnetic sublattices tilted slightly (Dzyaloshinskii-Moriya interaction): a weak net moment.',
         'none as a flux carrier (moment too small); a pigment / filler that is nearly field-inert',
         'hematite (above its Morin transition; also reclassified as a g-wave altermagnet)'),
    _cls('altermagnetic', 'ordering', 'Altermagnetic', 'zero net moment like an antiferromagnet',
         'Neel temperature',
         'Compensated sublattices related by a rotation, not a translation: zero net moment but spin-split bands '
         '(Smejkal, Sinova & Jungwirth, Phys. Rev. X 12, 031042 (2022)). A research class.',
         'spintronic sensing research; field-inert in bulk', 'MnTe (RuO2 was proposed, then found non-magnetic)'),
    _cls('helimagnetic', 'ordering', 'Helimagnetic', 'small; spiral order with no net moment in zero field',
         'helical ordering temperature', 'Moments rotate along a spiral; in field can form skyrmion lattices.',
         'none at motor temperatures (MnSi < 29 K)', 'MnSi, FeGe, holmium'),
    _cls('spin-glass', 'ordering', 'Spin glass', 'cusp in susceptibility at freezing', 'freezing temperature',
         'Random, frustrated interactions freeze moments in random directions; no long-range order.',
         'none at motor temperatures (CuMn ~30 K)', 'dilute Mn in Cu (CuMn), AuFe'),
    _cls('soft', 'coercivity', 'Soft magnetic', 'Hc < 1 kA/m (knob)', '',
         'Easily magnetised and demagnetised: carries and switches flux with little hysteresis loss.',
         'cores, plungers, poles, return paths', 'iron, electrical steel, soft ferrites'),
    _cls('semi-hard', 'coercivity', 'Semi-hard', '1 kA/m <= Hc <= 10 kA/m (knob)', '',
         'Holds some remanence but is easily demagnetised.', 'hysteresis motors, latching elements',
         'aligned magnetite chains'),
    _cls('hard', 'coercivity', 'Hard (permanent magnet)', 'Hc > 10 kA/m (knob)', '',
         'Resists demagnetisation: a source of field.', 'permanent magnets', 'hexaferrites, alnico, NdFeB'),
    *[_cls(n, 'anisotropy', d, '', '', how, use, ex) for n, d, how, use, ex in (
        ('magnetocrystalline-uniaxial', 'Uniaxial magnetocrystalline', 'One easy axis set by the crystal (hexagonal '
         '/ tetragonal).', 'what makes hexaferrite, NdFeB, MnAl-tau, Fe16N2 hard', 'SrFe12O19, Nd2Fe14B'),
        ('magnetocrystalline-cubic', 'Cubic magnetocrystalline', 'Several easy axes (cubic crystal); low anisotropy.',
         'soft cores: easy to rotate', 'iron, Fe-Si, spinel ferrites'),
        ('shape', 'Shape anisotropy', 'Elongated particles prefer magnetisation along their length.',
         'alnico\'s coercivity; field-aligned chains', 'alnico, aligned magnetite chains'),
        ('stress-induced', 'Stress-induced', 'Strain sets an easy axis through magnetostriction.',
         'a hazard in press-fitted cores (raises loss); used in magnetostrictive sensors', 'stressed Fe-Si'),
        ('field-induced', 'Field-annealed (induced)', 'An easy axis set by annealing in a field.',
         'tailored soft cores (square or flat loops)', 'field-annealed amorphous / nanocrystalline ribbon'),
        ('exchange-interface', 'Exchange (interface)', 'An easy direction set by exchange with a neighbouring '
         'phase (exchange bias, exchange spring).', 'sensor pinning layers; exchange-spring magnets',
         'IrMn/CoFe films, nanocomposite magnets'),
        ('random-averaged', 'Random / averaged', 'Grains or particles in random orientation: anisotropy averages '
         'out at the part scale.', 'isotropic bonded magnets, powder cores', 'isotropic bonded ferrite'),
        ('not-applicable', 'Not applicable', 'No ordered moment.', '', 'copper, alumina'))],
    *[_cls(n, 'alignment', d, '', '', how, use, '') for n, d, how, use in (
        ('aligned', 'Aligned (anisotropic grade)', 'Easy axes lined up in a field during pressing / moulding.',
         'roughly double the remanence of the isotropic grade for uniaxial magnets; must be formed in a field'),
        ('isotropic', 'Isotropic grade', 'Easy axes random.', 'magnetise in any direction; lower remanence'),
        ('not-applicable', 'Not applicable', 'No ordered moment or no easy axis to align.', ''))],
    *[_cls(n, 'microstructure', n.replace('-', ' ').capitalize(), '', '', how, use, '') for n, how, use in (
        ('single-crystal', 'One crystal.', 'magnetostrictive rods, research'),
        ('cast', 'Solidified from melt.', 'alnico'), ('wrought', 'Rolled / drawn / machined metal.', 'shafts, frames'),
        ('laminated-sheet', 'Thin insulated sheets stacked.', 'cutting eddy loss in metal cores'),
        ('sintered', 'Pressed powder fired dense.', 'ferrite and NdFeB magnets, ferrite cores'),
        ('bonded', 'Particles held in a binder.', 'bonded magnets, composite cores, printable feedstock'),
        ('powder', 'Loose or pressed particles (soft magnetic composite when insulated).', '3-D flux paths'),
        ('amorphous-ribbon', 'Rapidly quenched glassy ribbon.', 'very low-loss cores'),
        ('nanocrystalline', 'Nanometre grains (e.g. annealed ribbon, exchange-spring).', 'low-loss cores, magnets'),
        ('thin-film', 'Deposited layers (nm-um).', 'sensors (GMR / TMR), exchange bias'),
        ('colloid', 'Particles suspended in a liquid.', 'ferrofluid seals and dampers'),
        ('wire', 'Drawn conductor.', 'windings'))],
    *[_cls(n, 'functional', d, '', '', how, use, ex) for n, d, how, use, ex in (
        ('magnetostrictive', 'Magnetostrictive', 'Changes length when magnetised (ppm-scale in iron).',
         'core hum and vibration; stress raises loss', 'iron, Fe-Si, nickel'),
        ('giant-magnetostrictive', 'Giant magnetostrictive', 'Large strain on magnetising (Terfenol-D up to 0.002 '
         'm/m at saturation; Wikipedia "Terfenol-D").', 'magnetostrictive actuators, sonar', 'Terfenol-D, Galfenol'),
        ('magnetocaloric', 'Magnetocaloric', 'Heats on magnetising, cools on demagnetising (near Tc).',
         'magnetic refrigeration, not motors', 'gadolinium'),
        ('magnetoresistive', 'Magnetoresistive (AMR / GMR / TMR)', 'Resistance depends on magnetisation direction.',
         'rotor position / speed sensors and encoders', 'permalloy (AMR), CoFe/IrMn stacks (GMR, TMR)'),
        ('hall-effect', 'Hall effect', 'A transverse voltage proportional to field in a current-carrying '
         'semiconductor.', 'BLDC commutation sensors', 'InSb, GaAs, silicon Hall plates'),
        ('magnetoelectric', 'Magnetoelectric / multiferroic', 'Magnetisation coupled to electric polarisation.',
         'research', 'BiFeO3'),
        ('magneto-optic', 'Magneto-optic', 'Polarisation of light rotated by magnetisation (Faraday / Kerr).',
         'optical isolators, domain imaging', 'YIG'),
        ('magnetic-shape-memory', 'Magnetic shape memory', 'Large field-driven strain by twin-boundary motion.',
         'actuators', 'Ni-Mn-Ga'),
        ('metamagnetic-transition', 'Metamagnetic transition', 'A field-driven jump from low to high '
         'magnetisation.', 'research', 'FeRh'),
        ('spin-reorientation', 'Spin reorientation', 'The easy direction switches at a temperature (Morin in '
         'hematite at 250 K).', 'a temperature-dependent property change', 'hematite'),
        ('flux-pinning', 'Flux pinning', 'Type-II superconductor holds flux vortices in place.',
         'trapped-field magnets, levitation bearings', 'YBCO bulk'))],
    *[_cls(n, 'mechanism', d, chi, '', how, '', ex) for n, d, chi, how, ex in (
        ('core-diamagnetism', 'Core (Langevin) diamagnetism', 'chi ~ -1e-6..-1e-5', 'Orbital response of filled '
         'shells; in every material.', 'alumina, PTFE, water'),
        ('landau-diamagnetism', 'Landau diamagnetism', 'small, negative', 'Orbital response of conduction '
         'electrons; strong in graphite / bismuth.', 'graphite, bismuth, copper'),
        ('perfect-diamagnetism', 'Perfect diamagnetism (Meissner)', 'chi = -1', 'Superconductor below Tc.', 'YBCO'),
        ('curie-paramagnetism', 'Curie paramagnetism', 'chi ~ C/T', 'Localised unpaired moments.',
         'rare-earth salts, iron impurities in ceramics'),
        ('pauli-paramagnetism', 'Pauli paramagnetism', 'small, ~temperature-independent', 'Conduction-electron '
         'spin.', 'aluminium, sodium'),
        ('van-vleck-paramagnetism', 'Van Vleck paramagnetism', 'small, temperature-independent', 'Field-mixed '
         'excited states.', 'Eu3+, Sm3+ compounds'))],
    _cls('not-applicable', 'coercivity', 'Coercivity not applicable', '', '', 'No ordered moment to switch.', '',
         'copper, alumina'),
    _cls('conductor', 'conduction', 'Electrical conductor', 'sigma >= 1e5 S/m (knob)', '',
         'Carries eddy currents in a changing field: loss and drag in a flux path.',
         'windings (want high sigma); in a flux path laminate or powder it', 'copper, aluminium, iron, steel'),
    _cls('resistive', 'conduction', 'Resistive / semiconducting', '1e-6 < sigma < 1e5 S/m (knob)', '',
         'Eddy currents small at motor frequencies.', 'ferrite cores, conductive composites (sensing)',
         'MnZn ferrite, graphite composite'),
    _cls('insulator', 'conduction', 'Insulator', 'sigma <= 1e-6 S/m (knob)', '',
         'No conduction.', 'insulation, potting, bobbins, binders that separate magnetic particles',
         'alumina, PTFE, geopolymer, NiZn ferrite'),
]

_WP = 'Wikipedia "Curie temperature" table (CC BY-SA), fetched 2026-12-07'


def _prof(option, ordering, src, curie_c=None, curie_src='', curie_basis='', active='', matrix='', note='',
          material_name=''):
    return dict(name='magprof:' + (option or 'ref-' + material_name), option_ref=option,
                material_name=material_name, ordering=ordering, active_phase_ordering=active,
                matrix_ordering=matrix, ordering_source=src,
                ordering_temp_kind=ORDER_TEMP_KIND.get(active or ordering, ''),
                ordering_temp_c=curie_c if curie_c is not None else -1,
                ordering_temp_basis=curie_basis or ('cited' if curie_c is not None else 'undetermined'),
                ordering_temp_source=curie_src, is_prior=True, provenance_id=PROV, notes=note)


_T = 'textbook class'
SEED_MATERIAL_MAGNETIC_PROFILES = [
    _prof('opt-magnetite-powder', 'ferrimagnetic', _T, 585, _WP + ': "Iron(II,III) oxide (FeOFe2O3) 858 585"'),
    _prof('opt-carbonyl-iron', 'ferromagnetic', _T, 770, _WP + ': "Iron (Fe) 1043 770"'),
    _prof('opt-maghemite', 'ferrimagnetic', _T, 677, 'Wikipedia "Maghemite": "Neel temperature (~950 K)" -> 677 C',
          'cited', note='approximate (~950 K) as stated'),
    _prof('opt-nizn-ferrite-powder', 'ferrimagnetic', _T, None, '',
          note='Curie depends strongly on Ni:Zn ratio; NiO-Fe2O3 end member 585 C (same table), Zn lowers it'),
    _prof('opt-mnzn-ferrite-powder', 'ferrimagnetic', _T, None, '',
          note='Curie depends on Mn:Zn ratio; MnO-Fe2O3 end member 300 C (same table), Zn lowers it'),
    _prof('opt-geopolymer-ferrite', 'ferrimagnetic', _T, None, '', active='ferrimagnetic', matrix='diamagnetic',
          note='composite: the ferrite phase sets the ordering temperature'),
    _prof('opt-solgel-ferrite', 'ferrimagnetic', _T, None, '', active='ferrimagnetic', matrix='diamagnetic'),
    _prof('opt-plain-solgel-mortar', 'diamagnetic', _T),
    _prof('opt-wax-ferrite', 'ferrimagnetic', _T, None, '', active='ferrimagnetic', matrix='diamagnetic',
          note='the wax binder softens far below any ferrite Curie point: the binder limits temperature'),
    _prof('opt-fired-ferrite-ceramic', 'ferrimagnetic', _T, None, '', active='ferrimagnetic', matrix='diamagnetic'),
    _prof('opt-electrical-steel', 'ferromagnetic', _T, None, '', note='Fe-Si; not stated on the fetched pages'),
    _prof('opt-srfe12o19', 'ferrimagnetic', _T, 450, _WP + ': "Strontium ferrite 723 450"'),
    _prof('opt-bafe12o19', 'ferrimagnetic', _T, 450, 'Wikipedia "Barium ferrite": "typically around 450 C (723 K)"'),
    _prof('opt-bonded-hexaferrite-geopolymer', 'ferrimagnetic', _T, 450, _WP + ' (strontium ferrite phase)',
          active='ferrimagnetic', matrix='diamagnetic'),
    _prof('opt-sintered-hexaferrite', 'ferrimagnetic', _T, 450, _WP + ': "Strontium ferrite 723 450"'),
    _prof('opt-aligned-magnetite-chains', 'ferrimagnetic', _T, 585, _WP + ' (magnetite phase)', active='ferrimagnetic',
          matrix='diamagnetic'),
    _prof('opt-fe16n2', 'ferromagnetic', _T, None, '', note='not stated on Wikipedia "Iron nitrides"'),
    _prof('opt-mnal-tau', 'ferromagnetic', _T, None, ''),
    _prof('opt-alnico', 'ferromagnetic', _T, 700, _WP + ': "Alnico 973-1133 700-860" (low end used; 860 for alnico 5)'),
    _prof('opt-exchange-spring', 'ferromagnetic', _T, None, '',
          note='hard + soft phases exchange-coupled at nm scale; ordering set by the weaker phase'),
    _prof('opt-ndfeb', 'ferromagnetic', _T, 310, _WP + ': "Neodymium magnets 583-673 310-400" (low end used)'),
    _prof('opt-copper-magnet-wire', 'diamagnetic', _T),
    _prof('opt-aluminum-wire', 'paramagnetic', _T),
    _prof('opt-ferrite-cnt-composite', 'ferrimagnetic', _T, None, '', active='ferrimagnetic', matrix='diamagnetic'),
    _prof('opt-graphite-composite', 'diamagnetic', _T, note='graphite is strongly diamagnetic; still mu_r ~ 1'),
    _prof('opt-cnt-yarn', 'diamagnetic', _T, note='catalyst iron residue can add a weak ferromagnetic signal'),
    _prof('opt-plain-geopolymer', 'paramagnetic', _T, note='aluminosilicate; iron impurities make it weakly '
          'paramagnetic; mu_r ~ 1'),
    _prof('opt-fired-ceramic', 'paramagnetic', _T, note='clay ceramic: iron impurities, mu_r ~ 1'),
    _prof('opt-hexaferrite-pm-ring', 'ferrimagnetic', _T, 450, _WP + ': "Strontium ferrite 723 450"'),
    _prof('opt-alumina', 'diamagnetic', _T),
    _prof('opt-ptfe-graphite-pad', 'diamagnetic', _T),
    _prof('opt-galvanized-bio-steel', 'ferromagnetic', _T, 770, _WP + ': "Iron (Fe) 1043 770" (plain carbon steel ~ '
          'iron)', 'estimate', note='steel taken as iron; alloying lowers it slightly'),
    _prof('opt-brass-cuzn', 'diamagnetic', _T, note='Cu and Zn both diamagnetic; leaded/free-machining brass can '
          'carry iron impurity (weak attraction)'),
    # pms-1 (2026-12-22): measured rows from open papers
    _prof('opt-fe16n2-sps-bulk', 'ferromagnetic', _T, None, '', note='alpha\'\' phase + alpha-Fe + gamma\'-Fe4N; '
          'the phase decomposes above ~523 K before any ordering temperature is reached'),
    _prof('opt-sfo-bonded-aligned', 'ferrimagnetic', _T, 450, _WP + ': "Strontium ferrite 723 450"',
          active='ferrimagnetic', matrix='diamagnetic'),
    _prof('opt-sfo-fe-dipolar-bonded', 'ferrimagnetic', _T, 450, _WP + ' (strontium ferrite phase; Fe 770)',
          active='ferrimagnetic', matrix='diamagnetic',
          note='hard ferrimagnetic SrFe12O19 + soft ferromagnetic Fe, dipolar-coupled in a polymer'),
    # pms-4 (2026-12-22): Curie temperatures not held from the open sources read: None, never guessed
    _prof('opt-go-steel-hi-b', 'ferromagnetic', _T),
    _prof('opt-fesi-6p5', 'ferromagnetic', _T),
    _prof('opt-feco-49-2v', 'ferromagnetic', _T),
    _prof('opt-amorphous-fesib', 'ferromagnetic', _T),
    _prof('opt-nanomet', 'ferromagnetic', _T),
    _prof('opt-finemet-type', 'ferromagnetic', _T),
    _prof('opt-smc-iron-epoxy', 'ferromagnetic', _T, None, '', active='ferromagnetic', matrix='diamagnetic'),
    _prof('opt-no20-thin-steel', 'ferromagnetic', _T),
    _prof('opt-anisotropic-smc', 'ferromagnetic', _T, None, '', active='ferromagnetic', matrix='diamagnetic'),
    _prof('opt-cu-cnt-cucr-bulk', 'diamagnetic', _T, note='Cu and CNT both diamagnetic; Cr is paramagnetic'),
    _prof('opt-cu-graphene-wire', 'diamagnetic', _T),
    _prof('opt-cu-cnt-wire-commercial', 'diamagnetic', _T),
]

#: form data per option: (anisotropy, alignment, microstructure, functional effects, weak-response mechanism).
#: Textbook classes; '' = not known from the option row (e.g. whether a sintered hexaferrite is an aligned grade).
_U, _C, _NA = 'magnetocrystalline-uniaxial', 'magnetocrystalline-cubic', 'not-applicable'
FORM_OF = {
    'opt-magnetite-powder': (_C, 'isotropic', 'powder', [], ''),
    'opt-carbonyl-iron': (_C, 'isotropic', 'powder', ['magnetostrictive'], ''),
    'opt-maghemite': (_C, 'isotropic', 'powder', [], ''),
    'opt-nizn-ferrite-powder': (_C, 'isotropic', 'powder', [], ''),
    'opt-mnzn-ferrite-powder': (_C, 'isotropic', 'powder', [], ''),
    'opt-geopolymer-ferrite': ('random-averaged', 'isotropic', 'bonded', [], ''),
    'opt-solgel-ferrite': ('random-averaged', 'isotropic', 'bonded', [], ''),
    'opt-plain-solgel-mortar': (_NA, _NA, 'bonded', [], 'core-diamagnetism'),
    'opt-wax-ferrite': ('random-averaged', 'isotropic', 'bonded', [], ''),
    'opt-fired-ferrite-ceramic': ('random-averaged', 'isotropic', 'sintered', [], ''),
    'opt-electrical-steel': (_C, '', 'laminated-sheet', ['magnetostrictive'], ''),
    'opt-srfe12o19': (_U, 'isotropic', 'powder', [], ''),
    'opt-bafe12o19': (_U, 'isotropic', 'powder', [], ''),
    'opt-bonded-hexaferrite-geopolymer': ('random-averaged', 'isotropic', 'bonded', [], ''),
    'opt-sintered-hexaferrite': (_U, '', 'sintered', [], ''),
    'opt-aligned-magnetite-chains': ('shape', 'aligned', 'bonded', [], ''),
    'opt-fe16n2': (_U, '', '', [], ''),
    'opt-mnal-tau': (_U, '', '', [], ''),
    'opt-alnico': ('shape', '', 'cast', [], ''),
    'opt-exchange-spring': ('exchange-interface', '', 'nanocrystalline', [], ''),
    'opt-ndfeb': (_U, 'aligned', 'sintered', [], ''),
    'opt-copper-magnet-wire': (_NA, _NA, 'wire', [], 'landau-diamagnetism'),
    'opt-aluminum-wire': (_NA, _NA, 'wire', [], 'pauli-paramagnetism'),
    'opt-ferrite-cnt-composite': ('random-averaged', 'isotropic', 'bonded', [], ''),
    'opt-graphite-composite': (_NA, _NA, 'bonded', [], 'landau-diamagnetism'),
    'opt-cnt-yarn': (_NA, _NA, 'wire', [], 'landau-diamagnetism'),
    'opt-plain-geopolymer': (_NA, _NA, 'bonded', [], 'curie-paramagnetism'),
    'opt-fired-ceramic': (_NA, _NA, 'sintered', [], 'curie-paramagnetism'),
    'opt-hexaferrite-pm-ring': (_U, '', 'sintered', [], ''),
    'opt-alumina': (_NA, _NA, 'sintered', [], 'core-diamagnetism'),
    'opt-ptfe-graphite-pad': (_NA, _NA, 'bonded', [], 'core-diamagnetism'),
    'opt-galvanized-bio-steel': (_C, 'isotropic', 'wrought', ['magnetostrictive'], ''),
    'opt-brass-cuzn': (_NA, _NA, 'wrought', [], 'landau-diamagnetism'),
    'opt-fe16n2-sps-bulk': (_U, 'isotropic', 'sintered', [], ''),
    'opt-sfo-bonded-aligned': (_U, 'aligned', 'bonded', [], ''),
    'opt-sfo-fe-dipolar-bonded': (_U, 'aligned', 'bonded', [], ''),
    'opt-go-steel-hi-b': (_C, 'aligned', 'laminated-sheet', ['magnetostrictive'], ''),
    'opt-fesi-6p5': (_C, 'isotropic', 'laminated-sheet', ['magnetostrictive'], ''),
    'opt-feco-49-2v': (_C, 'isotropic', 'laminated-sheet', ['magnetostrictive'], ''),
    'opt-amorphous-fesib': ('random-averaged', 'isotropic', 'amorphous-ribbon', [], ''),
    'opt-nanomet': ('random-averaged', 'isotropic', 'nanocrystalline', [], ''),
    'opt-finemet-type': ('random-averaged', 'isotropic', 'nanocrystalline', [], ''),
    'opt-smc-iron-epoxy': (_C, 'isotropic', 'powder', [], ''),
    'opt-no20-thin-steel': (_C, 'isotropic', 'laminated-sheet', ['magnetostrictive'], ''),
    'opt-anisotropic-smc': ('shape', 'aligned', 'powder', [], ''),
    'opt-cu-cnt-cucr-bulk': (_NA, _NA, 'sintered', [], 'landau-diamagnetism'),
    'opt-cu-graphene-wire': (_NA, _NA, 'wire', [], 'landau-diamagnetism'),
    'opt-cu-cnt-wire-commercial': (_NA, _NA, 'wire', [], 'landau-diamagnetism'),
}
for _p in SEED_MATERIAL_MAGNETIC_PROFILES:
    _a, _al, _ms, _fx, _me = FORM_OF[_p['option_ref']]
    _p.update(anisotropy=_a, alignment=_al, microstructure=_ms, functional_json=__import__('json').dumps(_fx),
              mechanism=_me)

_NT = 'Wikipedia "Curie temperature", Neel table (CC BY-SA), fetched 2026-12-07'


def _ref(material, ordering, temp_k, src, anis, micro, fx, mech='', note='', basis='cited'):
    p = _prof('', ordering, _T, round(temp_k - 273.15, 2) if temp_k is not None else None, src,
              basis if temp_k is not None else '', note=note, material_name=material)
    p.update(anisotropy=anis, alignment=_NA if anis == _NA else '', microstructure=micro,
             functional_json=__import__('json').dumps(fx), mechanism=mech)
    return p


#: REFERENCE profiles (no MagneticMaterialOption): every ordering class has at least one cited example, so the
#: catalogue covers antiferromagnets and the rest even where no motor option uses them yet.
SEED_REFERENCE_PROFILES = [
    _ref('chromium', 'antiferromagnetic', 308, _NT + ': "Cr 308"', _C, 'wrought', [],
         note='Wikipedia "Chromium" says paramagnetic above 38 C; the Neel table gives 308 K (35 C)'),
    _ref('nickel-oxide', 'antiferromagnetic', 525, _NT + ': "NiO 525"', _C, 'thin-film', [],
         note='classic exchange-bias pinning layer'),
    _ref('manganese-oxide', 'antiferromagnetic', 116, _NT + ': "MnO 116"', _C, 'powder', []),
    _ref('cobalt-oxide', 'antiferromagnetic', 291, _NT + ': "CoO 291"', _C, 'thin-film', []),
    _ref('hematite', 'canted-antiferromagnetic', 948, 'Wikipedia "Hematite": "Neel temperature at 948 K (675 C)"',
         _U, 'powder', ['spin-reorientation'],
         note='antiferromagnetic below the Morin transition at 250 K (-23 C), weakly ferromagnetic above it; '
              'recently reclassified as a g-wave altermagnet (Wikipedia "Altermagnetism")'),
    _ref('manganese-telluride', 'altermagnetic', 307, _NT + ': "MnTe 307"', _U, 'thin-film', [],
         note='altermagnetic band evidence first published 2024 (Wikipedia "Altermagnetism")'),
    _ref('manganese-silicide', 'helimagnetic', 29, 'Wikipedia "Helimagnetism": "MnSi, < 29 K"', _NA,
         'single-crystal', [], note='skyrmion lattice host'),
    _ref('copper-manganese-dilute', 'spin-glass', 30, 'Wikipedia "Spin glass": "dilute manganese in copper, the '
         'freezing temperature is typically as low as 30 kelvins"', _NA, 'wrought', [], basis='cited',
         note='"typically as low as": order of magnitude'),
    _ref('ybco', 'superconducting', 93, 'Wikipedia "Yttrium barium copper oxide": "Tc of 93 K"', _NA, 'thin-film',
         ['flux-pinning'], mech='perfect-diamagnetism', note='coated-conductor tape or bulk'),
    _ref('niobium-titanium', 'superconducting', 10, 'Wikipedia "Niobium-titanium": "critical temperature is about '
         '10 kelvins"', _NA, 'wire', ['flux-pinning'], mech='perfect-diamagnetism'),
    _ref('terfenol-d', 'ferrimagnetic', None, '', _C, 'single-crystal', ['giant-magnetostrictive'],
         note='Tb-Dy-Fe Laves phase (rare-earth and iron sublattices antiparallel); Wikipedia "Terfenol-D": '
              'magnetostriction "up to 0.002 m/m at saturation", "may operate at a maximum of 200 C"; Curie not '
              'stated'),
    _ref('galfenol', 'ferromagnetic', None, '', _C, 'wrought', ['magnetostrictive'],
         note='Fe-Ga; Wikipedia "Galfenol": "amplify iron\'s magnetostrictive effect up to tenfold"; Curie not stated'),
    _ref('nano-magnetite', 'superparamagnetic', None, '', 'random-averaged', 'colloid', [],
         note='Wikipedia "Superparamagnetism": superparamagnetic when "diameter is below 3-50 nm, depending on the '
              'materials"; blocking temperature depends on size'),
]


def _slot(name, display, ordering, coercivity, conduction, roles, kinds, why, effects=()):
    return dict(name=name, display_name=display, allowed_ordering_json=__import__('json').dumps(ordering),
                required_effects_json=__import__('json').dumps(list(effects)),
                allowed_coercivity_json=__import__('json').dumps(coercivity),
                allowed_conduction_json=__import__('json').dumps(conduction),
                active_roles_json=__import__('json').dumps(roles), motor_kinds_json=__import__('json').dumps(kinds),
                description=why, is_prior=True, provenance_id=PROV)


_ALL_KINDS = ['*']
_FIELD_INERT = ['diamagnetic', 'paramagnetic']
SEED_MOTOR_PART_SLOTS = [
    _slot('stator-core', 'Stator core / yoke / teeth', ORDERED, ['soft'], ['conductor', 'resistive', 'insulator'],
          ['static-structural', 'flux-carrying'], _ALL_KINDS,
          'Carries the working flux. Soft so it switches with little hysteresis loss; a conductor must be laminated or '
          'powdered (eddy loss), which the conduction class flags.'),
    _slot('rotor-core', 'Rotor core / salient poles', ORDERED, ['soft'], ['conductor', 'resistive', 'insulator'],
          ['moving', 'press-fitted', 'flux-carrying'],
          ['switched-reluctance', 'hybrid-stepper', 'axial-flux-reluctance', 'induction', 'brushed-dc'],
          'Reluctance torque needs a SOFT, high-mu rotor; it also turns, so it needs fatigue data.'),
    _slot('permanent-magnet', 'Permanent magnet (rotor or stator)', ORDERED, ['hard'],
          ['conductor', 'resistive', 'insulator'], ['moving', 'torque-magnet-active'],
          ['hybrid-stepper', 'can-stack-pm-stepper', 'lavet-clock-stepper', 'pm-synchronous', 'axial-flux-pm',
           'brushed-dc', 'voice-coil'],
          'Supplies the field. Must be HARD; its ordering temperature minus margin caps the motor\'s temperature.'),
    _slot('plunger', 'Solenoid plunger / armature', ORDERED, ['soft'], ['conductor', 'resistive', 'insulator'],
          ['moving', 'sliding', 'colliding', 'flux-carrying'], ['plunger-solenoid'],
          'Pulled into the gap by reluctance: soft and high saturation; it slides and hits the stop.'),
    _slot('solenoid-frame', 'Solenoid frame / pole piece / return path', ORDERED, ['soft'],
          ['conductor', 'resistive', 'insulator'], ['static-structural', 'flux-carrying'], ['plunger-solenoid'],
          'Closes the magnetic circuit around the coil.'),
    _slot('winding', 'Winding conductor', _FIELD_INERT, ['not-applicable'], ['conductor'], ['current-carrying'],
          _ALL_KINDS, 'Carries the drive current; a magnetic conductor would distort the field it makes.'),
    _slot('winding-insulation', 'Winding insulation / potting / bobbin', _FIELD_INERT + ['ferrimagnetic'],
          ['not-applicable', 'soft'], ['insulator'], ['static-structural'], _ALL_KINDS,
          'Insulates turns and holds them. A ferrite-filled potting is allowed (it is an insulator) and raises mu.'),
    _slot('shaft', 'Shaft', _FIELD_INERT + ['ferromagnetic'], ['not-applicable', 'soft'],
          ['conductor', 'resistive', 'insulator'], ['moving', 'press-fitted'], _ALL_KINDS,
          'Transmits torque. Steel shafts are normal; inside a flux path a magnetic shaft is part of the circuit and '
          'must be modelled as such.'),
    _slot('magnet-carrier', 'Magnet carrier / hub (non-shorting)', _FIELD_INERT, ['not-applicable'],
          ['conductor', 'resistive', 'insulator'], ['moving', 'press-fitted', 'field-inert', 'static-structural'],
          ['pm-synchronous', 'axial-flux-pm'],
          'Holds a magnet ring without shorting its poles: must be magnetically inert (M2 rotor carrier).'),
    _slot('retention-sleeve', 'Magnet retention sleeve', _FIELD_INERT, ['not-applicable'], ['resistive', 'insulator'],
          ['moving', 'static-structural', 'field-inert'], ['pm-synchronous'],
          'Holds surface magnets against centrifugal load across the gap: inert, and preferably non-conducting '
          '(a metal sleeve in the gap carries eddy currents).'),
    _slot('bore-liner', 'Bore liner / plunger guide', _FIELD_INERT, ['not-applicable'],
          ['conductor', 'resistive', 'insulator'], ['static-structural', 'sliding', 'field-inert'],
          ['plunger-solenoid'], 'The brass liner: guides the plunger inside the gap without carrying flux.'),
    _slot('flux-barrier', 'Flux barrier / fence', _FIELD_INERT, ['not-applicable'], ['resistive', 'insulator'],
          ['static-structural', 'field-inert'], _ALL_KINDS,
          'Blocks a leakage path by being non-magnetic (mu ~ 1).'),
    _slot('flux-shunt', 'Flux shunt / shield', ORDERED, ['soft'], ['conductor', 'resistive', 'insulator'],
          ['static-structural', 'flux-carrying'], _ALL_KINDS, 'Diverts stray flux by being high-mu.'),
    _slot('housing', 'Housing / frame (outside the magnetic circuit)', ORDERING[:3], ['not-applicable', 'soft'],
          ['conductor', 'resistive', 'insulator'], ['static-structural'], _ALL_KINDS,
          'Mechanical only; a ferrous housing becomes part of the circuit if it touches it.'),
    _slot('bearing', 'Bearing / pivot', _FIELD_INERT + ['ferromagnetic'], ['not-applicable', 'soft'],
          ['conductor', 'resistive', 'insulator'], ['moving', 'sliding'], _ALL_KINDS,
          'Steel ball bearings are normal outside the gap; a jewel/PTFE pivot for clock-scale motors.'),
    _slot('pinion', 'Output pinion / gear (near the field)', _FIELD_INERT, ['not-applicable'],
          ['conductor', 'resistive', 'insulator'], ['moving', 'colliding', 'field-buffered', 'press-fitted'],
          ['lavet-clock-stepper', 'hybrid-stepper', 'can-stack-pm-stepper'],
          'The brass-pinion case: mechanical first, field-isolated by geometry.'),
    _slot('position-sensor-element', 'Rotor position / speed sensor element', list(ORDERING), list(COERCIVITY),
          list(CONDUCTION), ['static-structural'], ['pm-synchronous', 'brushed-dc', 'axial-flux-pm',
                                                    'switched-reluctance', 'hybrid-stepper'],
          'Hall plate or magnetoresistive stack that reads the rotor field for commutation / closed loop.',
          effects=('hall-effect', 'magnetoresistive')),
    _slot('sensor-pinning-layer', 'Sensor pinning layer (exchange bias)', ['antiferromagnetic', 'altermagnetic'],
          ['not-applicable'], list(CONDUCTION), ['static-structural'], ['pm-synchronous', 'axial-flux-pm',
                                                                         'hybrid-stepper'],
          'The antiferromagnetic film that pins the reference layer of a GMR / TMR sensor (Meiklejohn & Bean, '
          'Phys. Rev. 102, 1413 (1956)). Where an antiferromagnet does a job in a motor.'),
    _slot('magnetostrictive-driver', 'Magnetostrictive driver rod', ORDERED, ['soft'], list(CONDUCTION),
          ['static-structural'], ['magnetostrictive-actuator'], 'The rod that lengthens when magnetised.',
          effects=('giant-magnetostrictive', 'magnetostrictive')),
    _slot('superconducting-winding', 'Superconducting winding (cryogenic)', ['superconducting'],
          ['not-applicable'], ['conductor'], ['current-carrying'], ['pm-synchronous', 'induction'],
          'Zero-resistance winding below Tc; needs a cryostat; field and current limits per conductor.'),
    _slot('ferrofluid-seal', 'Ferrofluid shaft seal / damper', ['superparamagnetic'], ['not-applicable'],
          list(CONDUCTION), ['sliding'], ['*'], 'Superparamagnetic colloid held in a gap by a magnet ring.'),
]


def _rule(a, b, scale, tunes, effective, hazards, default, why, src):
    import json
    a, b = sorted((a, b))
    return dict(name='comp:%s+%s' % (a, b), class_a=a, class_b=b, coupling_scale=scale, tunes_json=json.dumps(tunes),
                effective_rule=effective, process_hazards=hazards, default_verdict=default, description=why,
                source=src, is_prior=True, provenance_id=PROV)


_HS = 'Hashin & Shtrikman, J. Appl. Phys. 33, 3125 (1962): bounds for the effective permeability of a two-phase mix'
SEED_COMPOSITE_RULES = [
    _rule('ferromagnetic', 'ferrimagnetic', 'magnetostatic (um-mm grains); exchange only if nm-intimate',
          ['eddy loss (ferrite coats / insulates iron grains)', 'permeability', 'saturation (volume average)',
           'frequency range'],
          'hashin-shtrikman + volume-average saturation',
          'Co-firing iron with iron oxides: in air the iron oxidises; above ~570 C Fe + Fe3O4 form wustite (FeO) '
          '(Fe-O phase diagram, Darken & Gurry, JACS 67, 1398 (1945)). Bond below that (polymer, geopolymer, '
          'sol-gel) or sinter under a controlled atmosphere. Galvanic: metal grains in a wet binder corrode.',
          'conditional',
          'The real use of ferro + ferri: a SOFT MAGNETIC COMPOSITE. Ferrite around iron grains raises resistivity '
          '(less eddy loss) while keeping more saturation than ferrite alone. It does not exceed iron: saturation is '
          'the volume average, permeability lies between the HS bounds.', _HS),
    _rule('ferromagnetic', 'ferromagnetic', 'alloying (atomic) or mixture (grains)',
          ['saturation', 'permeability', 'coercivity', 'resistivity (Si, Ni)'], 'alloy: new material; mix: HS',
          'Galvanic couple between dissimilar metals in moisture; differential thermal expansion.', 'compatible',
          'Alloys (Fe-Si, Fe-Ni, Fe-Co) are new materials with their own rows; a grain mixture follows the HS bounds.',
          _HS),
    _rule('ferrimagnetic', 'ferrimagnetic', 'co-sintered: interdiffusion to a mixed ferrite',
          ['permeability vs frequency', 'Curie temperature', 'loss'], 'sintered: mixed ferrite; bonded: HS',
          'Co-sintering spinels makes a solid solution, not a two-phase part; hexaferrite + spinel keep two phases.',
          'compatible', 'NiZn / MnZn mixing is how ferrite grades are tuned; the result is a new ferrite.', _HS),
    _rule('ferromagnetic', 'diamagnetic', 'magnetostatic dilution',
          ['permeability (down)', 'resistivity (up, below percolation)', 'machinability / printability'],
          'hashin-shtrikman (the matrix is the mu~1 phase)',
          'Metal + polymer: binder temperature limit; metal + ceramic binder: firing atmosphere.', 'compatible',
          'Bonded / powder cores: dilution trades mu for low eddy loss and formability.', _HS),
    _rule('ferrimagnetic', 'diamagnetic', 'magnetostatic dilution',
          ['permeability (down)', 'formability', 'mechanical strength'], 'hashin-shtrikman',
          'The binder sets the temperature limit (wax, PLA), not the ferrite.', 'compatible',
          'The geopolymer / sol-gel / wax ferrite rungs (msci-22 FEM: 35 vol% -> mu 2.2).', _HS),
    _rule('ferromagnetic', 'paramagnetic', 'magnetostatic dilution', ['permeability (down)'], 'hashin-shtrikman',
          'As diamagnetic matrix.', 'compatible', 'Paramagnetic matrices behave as mu ~ 1.', _HS),
    _rule('ferrimagnetic', 'paramagnetic', 'magnetostatic dilution', ['permeability (down)'], 'hashin-shtrikman',
          'As diamagnetic matrix.', 'compatible', 'Paramagnetic matrices behave as mu ~ 1.', _HS),
    _rule('diamagnetic', 'paramagnetic', 'none', ['mechanical / thermal only'], 'mu ~ 1 either way', '',
          'compatible', 'Both field-inert: the composite stays field-inert.', 'textbook'),
    _rule('diamagnetic', 'diamagnetic', 'none', ['mechanical / thermal only'], 'mu ~ 1', '', 'compatible',
          'Field-inert.', 'textbook'),
    _rule('paramagnetic', 'paramagnetic', 'none', ['mechanical / thermal only'], 'mu ~ 1', '', 'compatible',
          'Field-inert.', 'textbook'),
    _rule('antiferromagnetic', 'ferromagnetic', 'exchange bias at an interface (nm films)',
          ['pinning / coercivity of the ferromagnet (thin film only)'], 'none for bulk',
          'Bulk mixtures show no useful effect.', 'not-useful-in-bulk',
          'Exchange bias is a spin-valve / sensor thin-film effect, not a motor-part composite.', 'textbook'),
    _rule('antiferromagnetic', 'ferrimagnetic', 'exchange bias at an interface (nm films)',
          ['pinning (thin film only)'], 'none for bulk', '', 'not-useful-in-bulk', 'As antiferro + ferro.',
          'textbook'),
    _rule('superparamagnetic', 'diamagnetic', 'dipolar (colloid)', ['field-responsive fluid / seal'],
          'dilute susceptibility', 'Particles oxidise / agglomerate without surfactant.', 'conditional',
          'Ferrofluid: a seal or damper, not a flux path or magnet.', 'textbook'),
]
_GROUP_RULES = {
    ('compensated', 'inert'): ('none in bulk', ['mechanical / thermal only'], 'mu ~ 1 (compensated phase)', '',
                               'compatible', 'Both are field-inert in bulk; above its Neel temperature the '
                               'compensated phase is simply paramagnetic.'),
    ('frustrated', 'inert'): ('none at motor temperature', ['mechanical / thermal only'], 'mu ~ 1', '', 'compatible',
                              'Helimagnets and spin glasses order only far below room temperature: paramagnetic in '
                              'a motor.'),
    ('inert', 'weak-net'): ('weak dipolar', ['colour / filler'], 'mu ~ 1', '', 'compatible',
                            'A canted antiferromagnet\'s net moment is small: the composite is nearly field-inert.'),
    ('inert', 'nano'): ('dipolar (dispersion)', ['field response of a fluid or soft solid'], 'dilute susceptibility',
                        'Particles agglomerate / oxidise without surfactant.', 'conditional',
                        'Superparamagnetic particles in a matrix: magnetic fluids, magnetorheological solids.'),
    ('inert', 'superconducting'): ('none (the inert phase is a stabiliser / substrate)', ['mechanical support',
                                   'thermal stabilisation (copper matrix around NbTi)'], 'none', 'Cryogenic.',
                                   'conditional-cryogenic', 'Superconducting wire is itself a composite: NbTi '
                                   'filaments in copper.'),
    ('ordered', 'weak-net'): ('magnetostatic dilution', ['permeability (down)'], 'hashin-shtrikman (weak phase mu~1)',
                              'Iron oxides inter-convert during firing (hematite <-> magnetite with atmosphere).',
                              'conditional', 'The canted phase is a diluent.'),
    ('compensated', 'ordered'): ('exchange bias at an interface (nm films)', ['pinning (thin film only)'],
                                 'none for bulk', 'Bulk mixtures show no useful effect.', 'not-useful-in-bulk',
                                 'Exchange bias is a thin-film sensor effect (Meiklejohn & Bean 1956), not a bulk '
                                 'motor composite.'),
    ('frustrated', 'ordered'): ('magnetostatic dilution', ['permeability (down)'], 'hashin-shtrikman',
                                '', 'compatible', 'Paramagnetic at motor temperature: a diluent.'),
    ('nano', 'ordered'): ('dipolar; exchange if in contact', ['permeability', 'damping'],
                          'hashin-shtrikman (nano phase low mu)', 'Contact with the ordered phase can block the '
                          'particles (no longer superparamagnetic).', 'conditional',
                          'Nanoparticle fillers in cores or magnets.'),
    ('ordered', 'superconducting'): ('flux exclusion / pinning', ['flux guiding and shielding', 'trapped field'],
                                     'none (not a mixing problem)', 'Cryogenic; iron saturates in HTS machines.',
                                     'conditional-cryogenic', 'Iron + superconductor appear together in '
                                     'superconducting machines as separate parts, not as a mixed composite.'),
}
_SAME_GROUP = ('none in bulk', ['mechanical / thermal only'], 'mu ~ 1', '', 'compatible',
               'Neither phase carries useful flux at motor temperature.')


def _complete_rules(rules):
    """Fill every remaining ordering pair from the group templates; explicit rules win."""
    have = {r['name'] for r in rules}
    out = list(rules)
    for i, a in enumerate(ORDERING):
        for b in ORDERING[i:]:
            x, y = sorted((a, b))
            if 'comp:%s+%s' % (x, y) in have:
                continue
            ga, gb = sorted((ORDER_GROUP[x], ORDER_GROUP[y]))
            tpl = _GROUP_RULES.get((ga, gb))
            if tpl is None:
                if 'superconducting' in (ga, gb):
                    tpl = ('flux exclusion', ['shielding'], 'none', 'Cryogenic.', 'conditional-cryogenic',
                           'Superconductor next to a weakly magnetic phase: a cryogenic part, not a mixture.')
                elif 'nano' in (ga, gb):
                    tpl = _GROUP_RULES[('inert', 'nano')]
                else:
                    tpl = _SAME_GROUP
            scale, tunes, eff, haz, verdict, why = tpl
            out.append(_rule(x, y, scale, tunes, eff, haz, verdict, why + ' (group rule %s + %s)' % (ga, gb),
                             'group template (arc mcl)'))
    return out


SEED_COMPOSITE_RULES = _complete_rules(SEED_COMPOSITE_RULES)
#: hard + soft, exchange-coupled: a rule on the COERCIVITY axis, applied in the composite check
EXCHANGE_SPRING = dict(
    rule='hard + soft exchange-coupled (exchange spring)',
    condition='the soft phase must be no thicker than about twice the hard phase\'s domain-wall width (~10 nm '
              'scale) and in intimate contact; coarser mixtures couple only magnetostatically, and the soft phase '
              'then LOWERS the coercivity (it reverses first)',
    tunes=['(BH)max via higher remanence from the soft phase while the hard phase holds coercivity'],
    source='Kneller & Hawig, IEEE Trans. Magn. 27, 3588 (1991)')
