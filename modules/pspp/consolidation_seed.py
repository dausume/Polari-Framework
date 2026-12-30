"""
@module pspp.consolidation_seed

pms-3 (2026-12-22): powder CONSOLIDATION by press tier, as MaterialProcessDefinition rows (process_type
'consolidation'). Dustin: the sintering press these magnets need may be a new category of machines to look for, creating
a new category of materials. This is the materials side: what each tier does to a powder and which material rows it
makes. The machines themselves are openmachines rows (isle-core's module, proposed to isle-core 2026-12-22); until they
exist each tier names its machine as an equipment class.

Each row's output_state_schema_json carries `makes`: [{option, status, chain, basis}], where status is
  as-published       a cited paper made the material this way;
  required           the material's stated state needs this tier (e.g. an aligned grade needs the aligning press);
  untested-candidate the tier reaches the published window but nobody has shown the material survives it.
A material reads its lowest tier through magnetics.custom.press_tiers. Unknown windows stay '' (never invented).

Sources: J. Phys. D: Appl. Phys. 54 (2021) 303001 (CC BY 4.0) for ferrite; Crystals 15 (2025) 969 (CC BY 4.0) for
Fe16N2; Nanomaterials 13 (2023) 2097 (CC BY 4.0) for the bonded rows; the open hot sheet press, HardwareX 2024,
PMC11647965 (CC BY 4.0 paper; hardware CERN-OHL v2, designs GPL-3.0; OSHWA CA000055) for the P2 machine.
"""
import json

PROV = 'pms-3'
FAMILY = 'powder-consolidated'
_JPD = 'J. Phys. D: Appl. Phys. 54 (2021) 303001 (CC BY 4.0)'
_FE = 'Crystals 15 (2025) 969 (CC BY 4.0)'
_NANO = 'Nanomaterials 13 (2023) 2097 (CC BY 4.0)'
_PEARCE = ('openmachines other:fast-open-hot-sheet-press: open hot sheet press, HardwareX 2024, PMC11647965 (paper CC '
           'BY 4.0; hardware CERN-OHL-S-2.0 per OSHWA CA000055, designs GPL-3.0)')
#: isle-core's tier names (openmachines requested capabilities, 2026-12-22); K is the existing kiln, under its own name
TIER_REFS = {'P0': 'press-tier:p0-cold-uniaxial-die', 'P1': 'press-tier:p1-field-aligning-die',
             'P2': 'press-tier:p2-low-temp-hot-press', 'P3': 'press-tier:p3-graphite-die-hot-press',
             'P4': 'press-tier:p4-pulsed-current-sps', 'K': 'ose:kiln'}


def _row(name, display, tier, description, constraints, params, makes, machine, open_base, deposition='', notes=''):
    return dict(name=name, display_name=display, description=description, process_type='consolidation',
                execution_effect='TRANSFORMATIVE', energy_deposition_model=deposition, material_family=FAMILY,
                accepted_input_constraints_json=json.dumps(constraints), parameter_schema_json=json.dumps(params),
                transformation_engine_refs_json='[]',
                output_state_schema_json=json.dumps(dict(tier=tier, machine_tier_ref=TIER_REFS[tier],
                                                         machine_equipment_class=machine,
                                                         open_machine_base=open_base, makes=makes)),
                provenance_id=PROV, notes=notes)


def _m(option, status, basis, chain=()):
    return dict(option=option, status=status, chain=list(chain), basis=basis)


_PARAMS = {'temperature_c': 'hold temperature', 'pressure_mpa': 'uniaxial pressure on the die',
           'hold_min': 'time at temperature', 'atmosphere': 'air | inert | nitrogen | vacuum',
           'die_mm': 'die bore', 'field_t': 'aligning field (aligning tiers only)'}

SEED_CONSOLIDATION_PROCESS_DEFINITIONS = [
    _row('consolidation-p0-cold-die-press', 'P0 cold uniaxial die pressing', 'P0',
         'Powder pressed in a die at room temperature into a green compact for a later sinter. Ferrite platelets lie on '
         'their basal plane under uniaxial pressure, which aligns the c-axis without a field (' + _JPD + ', Fig. 2).',
         dict(max_temperature_c=None, atmosphere='air'), _PARAMS,
         [_m('opt-sintered-hexaferrite', 'untested-candidate',
             'the aligned grade WITHOUT a field: platelet self-alignment under uniaxial pressing, then the kiln. '
             'The review reports high self-alignment for pressed/SPS platelet powders; for a cold press + kiln on '
             'our powder it is unproven (' + _JPD + ')',
             chain=('consolidation-p0-cold-die-press', 'consolidation-k-kiln-sintering'))],
         'uniaxial die press (hand or electric, mech_press family)', 'mech_press family; OSE Press Forge (force)',
         notes='Pressing pressure for ferrite green compacts: not held from an open source (unknown).'),
    _row('consolidation-p1-field-aligned-die-press', 'P1 field-aligned die pressing', 'P1',
         'P0 with an aligning field across the die while the powder is fed and pressed, so the easy axes lie along the '
         'magnetisation direction. Anisotropic sintered ferrite reaches 33.0-41.8 kJ/m3 against about 10 for '
         'isotropic (' + _JPD + ').',
         dict(max_temperature_c=None, atmosphere='air'), _PARAMS,
         [_m('opt-sintered-hexaferrite', 'required',
             'aligned sintered ferrite: measured B_r 0.32-0.44 T across the studies in ' + _JPD + ' sections 3.1/3.3 '
             '(0.39 T is one of them, Besenicar & Drofenik); isotropic 0.2-0.21 T (Went 1952, cited there). Cited '
             'examples, not tier limits (isle-core check 2026-12-22)',
             chain=('consolidation-p1-field-aligned-die-press', 'consolidation-k-kiln-sintering')),
          _m('opt-hexaferrite-pm-ring', 'required', 'the same aligned grade as opt-sintered-hexaferrite',
             chain=('consolidation-p1-field-aligned-die-press', 'consolidation-k-kiln-sintering'))],
         'die press + aligning coil + magnetiser', 'none found open: built from P0 and our own coil generators',
         notes='Aligning field strength for ferrite: not held from an open source (unknown).'),
    _row('consolidation-p2-low-temp-hot-press', 'P2 low-temperature hot pressing (to 350 C)', 'P2',
         'Heated platens close on a small hardened die; temperature to 350 C. The published Fe16N2 point (548 K, '
         '60 MPa; range 498-598 K, 40-80 MPa) is a P4 pulsed-current result under vacuum (~1e-2 Pa) for 3-8 min '
         '(' + _FE + '). A heated press in air reaching it is UNTESTED: it needs a vacuum or inert die this press '
         'does not have, and its slower heating may decompose the metastable phase.',
         dict(max_temperature_c=350.0, atmosphere='inert or nitrogen die (Fe16N2); air (polymer-bonded)'), _PARAMS,
         [_m('opt-fe16n2-sps-bulk', 'untested-candidate',
             'in the published window; the slower heating and the die atmosphere are unproven'),
          _m('opt-sfo-bonded-aligned', 'untested-candidate',
             'the published part was injection-moulded in a field (' + _NANO + '); a field-assisted warm press is '
             'the press-route analogue'),
          _m('opt-sfo-fe-dipolar-bonded', 'untested-candidate', 'as opt-sfo-bonded-aligned')],
         'low-temperature hot press with a sealed / inert-gas die', _PEARCE, deposition='conventional-heating',
         notes='The open base is a polymer sheet press: 929 cm2 platens, 4 t (3628 kg) bottle jack standalone or 8 t '
               '(7258 kg) in a hydraulic press (paper); "pressures up to 0.38 MPa are reached in the standalone press" '
               '(paper section 6.1.2; = 4 t over 929 cm2). 60 MPa needs a die no larger than 5.9 cm2 under 4 t or '
               '11.9 cm2 under 8 t (derived). Die material, vacuum / inert atmosphere: owed. Corrections from isle-core '
               '2026-12-22.'),
    _row('consolidation-p3-hot-press-graphite-die', 'P3 high-temperature hot pressing (graphite die)', 'P3',
         'Graphite die heated by induction or resistance in vacuum or inert gas, uniaxial load. Dense ceramics at '
         'lower temperature and grain growth than a kiln sinter.',
         dict(max_temperature_c=None, atmosphere='vacuum or inert'), _PARAMS, [],
         'vacuum hot press (graphite die)', 'none found open: commercial only (no open alternative, as D-mbl-7)',
         deposition='conventional-heating',
         notes='No magnet row is made this way from an open source yet.'),
    _row('consolidation-p4-pulsed-current-sintering', 'P4 pulsed-current sintering (FAST / SPS)', 'P4',
         'Pulsed DC through a graphite die and the powder: very fast heating, minutes at temperature, so metastable '
         'and nanostructured states survive (' + _FE + ').',
         dict(max_temperature_c=None, atmosphere='vacuum or inert'), _PARAMS,
         [_m('opt-fe16n2-sps-bulk', 'as-published', '548 K, 60 MPa, ~80 % dense (' + _FE + ')'),
          _m('opt-exchange-spring', 'required',
             'exchange coupling needs nm-scale soft regions that a slow sinter coarsens (aspiration row)')],
         'pulsed-current sintering press', 'none found open: commercial only; an open design is a gap',
         deposition='joule'),
    _row('consolidation-k-kiln-sintering', 'K kiln sintering of a green compact', 'K',
         'Pressureless sinter of a pressed green compact. Hexaferrites are generally sintered between 1100 and 1350 C '
         '(' + _JPD + ', section 2.2); Stuijts et al tested 1250-1340 C (section 3.1). Small SiO2 additions suppress '
         'grain growth (no range stated); 1-1.8 wt% SiO2 is the range for COERCIVITY, above 1.8 wt% lowers it '
         '(Kobayashi 2013, cited there). CaO promotes densification and so raises remanence, but also causes '
         'extensive grain growth that lowers coercivity. Atmosphere: not stated in the source (a named unknown).',
         dict(max_temperature_c=None, atmosphere=None), _PARAMS,
         [_m('opt-sintered-hexaferrite', 'required', 'conventional ferrite route (' + _JPD + ')',
             chain=('consolidation-p1-field-aligned-die-press', 'consolidation-k-kiln-sintering')),
          _m('opt-hexaferrite-pm-ring', 'required', 'as opt-sintered-hexaferrite',
             chain=('consolidation-p1-field-aligned-die-press', 'consolidation-k-kiln-sintering'))],
         'kiln (exists in the product routes)', 'existing kiln route', deposition='conventional-heating',
         notes='Fe16N2 cannot take this tier: "the alpha\'\'-Fe16N2 phase remains stable up to ~523 K, while its '
               'decomposition into alpha-Fe and gamma\'-Fe4N becomes significant at higher temperatures" (' + _FE +
               ', abstract); its introduction cites decomposition beyond 473 K at ambient pressure (its refs 11-13). '
               'The open kiln row '
               'ose:kiln (OSE wiki "Kiln") states no temperature, so whether it reaches 1100-1350 C is a NAMED GAP '
               '(isle-core 2026-12-22); ose:induction-furnace / ose:electric-arc-furnace are melters, not kilns.'),
]

#: tiers from the most to the least accessible machine (a pottery kiln is commoner than an aligning press)
TIER_ORDER = ('P0', 'K', 'P1', 'P2', 'P3', 'P4')
