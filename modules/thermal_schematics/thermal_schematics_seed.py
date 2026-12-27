"""
@module thermal_schematics.thermal_schematics_seed

Seed rows of thermal_schematics (arc tsc): the element kinds, environments, required temperature windows, the example
schematics (test cases) and the analyses with one-node solutions.
"""
import json

from polariNoCode import graph_builder as gb

from thermal_schematics.objects.thermal._shared import (PROV, SEED_THERMAL_ELEMENT_KINDS,  # noqa: F401
                                                       SEED_THERMAL_FIN_SHAPES)


def _j(x):
    return json.dumps(x, sort_keys=True)


_NOTE = 'arc tsc (Dustin 2026-12-12: thermal schematics and a Thermal Bench)'


def _env(key, display, lo, hi, source, basis=''):
    return dict(name='thermal-env:' + key, display_name=display, ambient_min_C=lo, ambient_max_C=hi, given='min,max',
                source=source, basis_note=basis, is_prior=True, provenance_id=PROV, notes=_NOTE)


#: ambient ranges are SITE inputs: these are labelled knobs until a site states its own
SEED_ENVIRONMENTS = [
    _env('workshop', 'Workshop (heated in winter, not air-conditioned)', 5.0, 35.0, 'knob',
         'stated by econ-core as a starting site; replace with the real site range'),
    _env('unheated-garage', 'Unheated garage / shed', -10.0, 40.0, 'knob',
         'stated by econ-core as a starting site; replace with the real site range'),
    _env('electrical-bench', 'Electrical Bench room (board ThermalSystem default)', 15.0, 35.0,
         'board ThermalSystem default ambient_min_c / ambient_max_c (the Electrical Bench template)',
         'read from the Electrical Bench template so both benches mean the same room'),
]


def _win(key, display, subject, purpose, lo=None, hi=None, during='always', basis='datasheet', source='',
         consequence='damage-machine', near=5.0, derivation=None, notes=''):
    given = ','.join(x for x, v in (('min', lo), ('max', hi)) if v is not None)
    return dict(name='thermal-window:' + key, display_name=display, subject_ref=subject, purpose=purpose,
                applies_during=during, t_min_C=0.0 if lo is None else lo, t_max_C=0.0 if hi is None else hi,
                given=given, basis=basis, derivation_json=_j(derivation or {}), near_margin_K=near,
                consequence=consequence, source=source, is_prior=True, provenance_id=PROV, notes=notes or _NOTE)


_S25R = 'Samsung SDI INR18650-25R specification, Version 1.0 (Mar 2014)'
_NCRB = 'Panasonic (Sanyo) NCR18650B specifications, version 13.11 R1 (2012)'
_MJ1 = 'LG Chem INR18650 MJ1 product specification LRB-PS-CY3500_MJ1 Rev 1 (2016-06-30)'
_A123 = 'A123 Systems ANR26650M1-B data sheet MD100113-02 (2012)'
_LW = 'Lithium Werks ANR26650M1B data sheet SF00008 rev 2 (2022)'
_DOE = ('US DOE AMO, Premium Efficiency Motor Selection and Application Guide, DOE/GO-102014-4107 (2014) Table 6-2, '
        'operating limitation at service factor 1.15 (public domain)')
_ECL = 'Eclipse Magnetics NdFeB technical data sheet (2017) Temperature Ratings, p.2'
SEED_WINDOWS = [
    _win('press-hydraulic-side-oil', 'Hydraulic equipment and oil', 'press-hydraulic-side', 'operate', hi=65.0,
         basis='limit', near=10.0,
         source='Enerpac L4215 Rev B (2018): "Do not exceed oil temperatures above 150F [65C]" (mech_press LIMITS '
                'oil_limit_C); Eaton Vickers V-VLDI-MC011-E (2008): 65 C recommended maximum mineral oil temperature'),
    # -- cells: charge only inside its window (Dustin 2026-12-12: "a battery needing to be within a specific range to
    #    actually charge"); surface or ambient temperature as each sheet states it
    _win('cell-25r-charge', 'Samsung 25R charge', 'cell:samsung-inr18650-25r', 'charge', 0.0, 50.0, 'charging',
         source=_S25R + ' 3.11 (surface temperature; recharge release < 45 C recommended)', consequence='damage-machine'),
    _win('cell-25r-discharge', 'Samsung 25R discharge', 'cell:samsung-inr18650-25r', 'discharge', -20.0, 75.0,
         'discharging', source=_S25R + ' 3.11 (surface temperature)'),
    _win('cell-ncr18650b-charge', 'Panasonic NCR18650B charge', 'cell:panasonic-ncr18650b', 'charge', 0.0, 45.0,
         'charging', source=_NCRB + ' p.1 (ambient; below 10 C charge at 0.25C)'),
    _win('cell-ncr18650b-discharge', 'Panasonic NCR18650B discharge', 'cell:panasonic-ncr18650b', 'discharge', -20.0,
         60.0, 'discharging', source=_NCRB + ' p.1 (ambient)'),
    _win('cell-ncr18650b-store', 'Panasonic NCR18650B storage', 'cell:panasonic-ncr18650b', 'store', -20.0, 50.0,
         'storage', source=_NCRB + ' p.1 (ambient)'),
    _win('cell-mj1-charge', 'LG MJ1 charge', 'cell:lg-inr18650-mj1', 'charge', 0.0, 45.0, 'charging',
         source=_MJ1 + ' 2.9'),
    _win('cell-mj1-discharge', 'LG MJ1 discharge', 'cell:lg-inr18650-mj1', 'discharge', -20.0, 60.0, 'discharging',
         source=_MJ1 + ' 2.9'),
    # the two A123-lineage sheets for one part disagree: both are held, so the tighter grades
    _win('cell-anr26650-operate-2012', 'A123 ANR26650M1-B operating (2012 sheet)', 'cell:a123-anr26650m1b', 'operate',
         -30.0, 55.0, source=_A123 + ' p.1 (one operating range, no separate charge range)'),
    _win('cell-anr26650-charge-2022', 'ANR26650M1B charge (2022 sheet)', 'cell:a123-anr26650m1b', 'charge', 0.0, 60.0,
         'charging', source=_LW + ' (below 0 C only < 250 mA for some applications)'),
    # -- fans, grease
    _win('fan-afb1212hhe', 'Delta AFB1212HHE-TP02 fan', 'fan:delta-afb1212hhe-tp02', 'operate', -10.0, 70.0,
         source='Delta AFB1212HHE-TP02 specification for approval, rev 01, sheet A00, section 4', consequence='degrades'),
    _win('fan-aub0812h', 'Delta AUB0812H-E fan', 'fan:delta-aub0812h-e', 'operate', -10.0, 85.0,
         source='Delta AUB0812H-E specification for approval, rev 00 (2021-05-10), section 4', consequence='degrades'),
    _win('grease-skf-lgmt2', 'SKF LGMT 2 lithium grease', 'grease:skf-lgmt2', 'operate', -30.0, 120.0,
         source='SKF LGMT 2 technical data sheet PUB MP/P8 12018/2 EN (June 2017)', consequence='degrades'),
] + [
    _win('winding-class-' + c.lower(), 'Motor winding insulation class %s (SF 1.15)' % c, 'winding:class-' + c.lower(),
         'operate', hi=t, basis='standard', source=_DOE) for c, t in (('A', 110.0), ('B', 130.0), ('F', 155.0),
                                                                      ('H', 175.0))
] + [
    _win('ndfeb-' + g.lower(), 'NdFeB grade suffix %s maximum working temperature' % g, 'magnet:ndfeb-' + g.lower(),
         'operate', hi=t, source=_ECL + (' (N50/N52/N54 are 60 C on this sheet; the EEC sheet gives N52 80 C)'
                                         if g == 'N' else ''))
    for g, t in (('N', 80.0), ('M', 100.0), ('H', 120.0), ('SH', 150.0), ('UH', 180.0), ('EH', 200.0), ('AH', 230.0))
]


# ------------------------------------------------------------------------------------------------- example schematics
def _sch(key, display, subject, env, states, gaps, notes):
    return dict(name='thermal:' + key, display_name=display, subject_ref=subject, environment_ref='thermal-env:' + env,
                states=states, generated_by='seed example (econ-core 2026-12-12)', gaps_json=_j(gaps),
                is_prior=True, provenance_id=PROV, notes=notes)


def _n(sch, key, display, **kw):
    return dict(name='thermal:%s#%s' % (sch, key), schematic_ref='thermal:' + sch, key=key, display_name=display,
                is_prior=True, provenance_id=PROV, notes=_NOTE, **kw)


def _e(sch, key, kind, a, b='', sense='', src='', **params):
    return dict(name='thermal:%s#%s' % (sch, key), schematic_ref='thermal:' + sch, key=key,
                kind_ref='thermal-el:' + kind, node_a=a, node_b=b, sense_node=sense, params_json=_j(params),
                source_note=src, is_prior=True, provenance_id=PROV, notes=_NOTE)


# test case 2: four Samsung 25R cells rapid-charging in a closed 3 mm PLA box (example design, stated by econ-core):
# box 100 x 60 x 80 mm (walls 0.0376 m2, treated as vertical, L = 80 mm); cells 18.33 x 64.85 mm (25R spec 3.10),
# 4 x pi d h = 0.01494 m2 treated as vertical surfaces (L = 64.85 mm); charge heat I^2 R per cell at the rapid charge
# current 4 A (spec 3.4) and the initial AC impedance <= 18 mOhm (spec 7.5) = 0.288 W - a LOWER bound (DC resistance
# exceeds the 1 kHz AC impedance; not held)
_B, _BF = 'example-18650-box', 'example-18650-box-fan-heater'
_CELL_A, _WALL_A, _Q = 4 * 3.14159265 * 0.01833 * 0.06485, 2 * (0.1 * 0.06 + 0.1 * 0.08 + 0.06 * 0.08), 4 * 0.288
_GAPS_B = ['charge heat = I^2 x the 1 kHz AC impedance (a lower bound; DC resistance not held)',
           'cylindrical cells and box walls treated as vertical plates for natural convection',
           'emissivity of the cell wrap and of PLA not held: radiation is bracketed over [0, 1]']


def _box(sch, fan_heater=False):
    nodes = [_n(sch, 'cells', 'Four 25R cells', part_ref='cell:samsung-inr18650-25r'),
             _n(sch, 'air', 'Air in the box', part_ref='fan:delta-aub0812h-e' if fan_heater else ''),
             _n(sch, 'wall', 'PLA wall (3 mm)', material_ref='pla'),
             _n(sch, 'ambient', 'Room air', boundary='ambient')]
    els = [_e(sch, 'charge-heat', 'heat-source', 'cells', src=_S25R + ' 3.4 (4 A) and 7.5 (<= 18 mOhm)', P_W=_Q),
           _e(sch, 'wall-in', 'convection', 'wall', 'air', area_m2=_WALL_A, correlation='natural-vertical',
              length_m=0.08),
           _e(sch, 'wall-out', 'convection', 'wall', 'ambient', area_m2=_WALL_A, correlation='natural-vertical',
              length_m=0.08),
           _e(sch, 'cells-rad', 'radiation', 'cells', 'wall', area_m2=_CELL_A, emissivity_ref='cell-wrap',
              view_factor=1.0),
           _e(sch, 'wall-rad', 'radiation', 'wall', 'ambient', area_m2=_WALL_A, emissivity_ref='pla',
              view_factor=1.0)]
    if fan_heater:
        # the revision under test: a Delta AUB0812H-E fan (85.26 m3/h free air, its sheet) through the box, cells in
        # its stream (mean velocity = flow / box cross-section 60 x 80 mm), and a 10 W pad heater on a 5 C thermostat
        # (stated example design values, not sourced)
        els += [_e(sch, 'fan', 'airflow', 'ambient', 'air', src='Delta AUB0812H-E rev 00: 1.421 m3/min free air',
                   flow_m3_h=85.26),
                _e(sch, 'cells-air', 'convection', 'cells', 'air', area_m2=_CELL_A, correlation='forced-plate',
                   length_m=0.06485, velocity_m_s=85.26 / 3600.0 / (0.06 * 0.08)),
                _e(sch, 'pad-heater', 'heater', 'cells', sense='cells', src='example design: 10 W pad, 5 C set point',
                   P_max_W=10.0, set_C=5.0, band_K=2.0)]
    else:
        els.append(_e(sch, 'cells-air', 'convection', 'cells', 'air', area_m2=_CELL_A, correlation='natural-vertical',
                      length_m=0.06485))
    return nodes, els


# test case 3: an aluminium 6061-T6 bushing (30 mm, 40 mm long) running in a steel S355 housing bore with 0.015 mm
# diametral clearance, assembled at 20 C; 3 W of friction / motor loss into the bushing (example design values)
_C = 'example-al-bushing-in-steel'
SEED_SCHEMATICS = [
    _sch(_B, 'Example: 4 x 18650 rapid-charging in a closed PLA box', 'example design', 'unheated-garage', 'charging',
         _GAPS_B, 'test case 2 (arc tsc): a battery that must be inside its window to charge'),
    _sch(_BF, 'Example: the same box with a fan and a 10 W pad heater on a 5 C thermostat', 'example design',
         'unheated-garage', 'charging', _GAPS_B, 'test case 2, the revision: heater for the cold end, fan for the hot'),
    _sch(_C, 'Example: aluminium bushing in a steel bore (thermal expansion fit)', 'example design', 'workshop', '',
         ['bushing and housing treated as isothermal lumps'],
         'test case 3 (arc tsc): a part that must stay under a temperature or its fit closes'),
]
_n1, _e1 = _box(_B)
_n2, _e2 = _box(_BF, fan_heater=True)
SEED_NODES = _n1 + _n2 + [
    _n(_C, 'bushing', 'Aluminium bushing', material_ref='aluminium-6061-t6', part_ref='grease:skf-lgmt2'),
    _n(_C, 'housing', 'Steel housing', material_ref='steel-s355'),
    _n(_C, 'ambient', 'Workshop air', boundary='ambient')]
SEED_ELEMENTS = _e1 + _e2 + [
    _e(_C, 'friction', 'heat-source', 'bushing', src='example design: 3 W friction / motor loss', P_W=3.0),
    _e(_C, 'fit-contact', 'contact', 'bushing', 'housing', contact_ref='bare-metal', area_m2=3.14159265 * 0.03 * 0.04),
    _e(_C, 'housing-convection', 'convection', 'housing', 'ambient', area_m2=0.03, correlation='natural-vertical',
       length_m=0.1),
    _e(_C, 'housing-radiation', 'radiation', 'housing', 'ambient', area_m2=0.03, emissivity_ref='steel-oxidised',
       view_factor=1.0)]
SEED_WINDOWS.append(_win(
    'example-bushing-fit', 'Bushing fit closes when the aluminium grows into the steel', 'thermal:' + _C, 'hold-fit',
    basis='cte-clearance', consequence='damage-machine',
    derivation=dict(inner_node='bushing', outer_node='housing', inner_material='aluminium-6061-t6',
                    outer_material='steel-s355', length_mm=30.0, clearance_mm=0.015, assembly_C=20.0),
    source='derived from the core materials\' thermalExpansion (example design: 30 mm, 0.015 mm diametral clearance)'))

# ------------------------------------------------------------------------- fins (arc tsc-fin, Dustin 2026-12-27)
_FN = 'arc tsc-fin (Dustin 2026-12-27: wrap any part with fins; a core part of the Thermal Bench)'


def _fins(key, display, shape, dims, layers, make, src):
    return dict(name='thermal-fins:' + key, display_name=display, shape_ref='thermal-fin-shape:' + shape,
                dims_json=_j(dims), layers_json=_j(layers), make_note=make, source_note=src, is_prior=True,
                provenance_id='tsc-fin', notes=_FN)


def _wrap(key, display, subject, kind, fins, base, attach, field='none', src=''):
    return dict(name='thermal-fin-wrap:' + key, display_name=display, subject_ref=subject, subject_kind=kind,
                fin_array_ref='thermal-fins:' + fins, base_json=_j(base), attach_json=_j(attach), near_field=field,
                source_note=src, is_prior=True, provenance_id='tsc-fin', notes=_FN)


_SRX = ('the motor cards\' default sink (motors axf_thermal sink: al-6061, fin 15 mm, 1.5 mm, pitch 5 mm; '
        'SRM_RADIAL_AND_HYBRID_PLAN srx-6 cooling cases)')
#: the core material aluminium-6061-t6 holds no thermalConductivity yet: the layers state the motor cards' cited value
#: (motors axf_thermal MATERIALS al-6061) until the core row carries it
_AL_K = dict(material='aluminium-6061-t6', k_W_mK=154.0,
             source='NIST Cryogenic Material Properties, 6061-T6 fit at 293 K (public domain), as motors axf_thermal')
SEED_FIN_ARRAYS = [
    _fins('al-h15-t1.5-p5', 'Aluminium straight fins 15 / 1.5 / 5 mm', 'straight',
          dict(fin_height_m=0.015, pitch_m=0.005), [dict(_AL_K, thickness_m=0.0015)],
          'extruded or machined aluminium', _SRX),
    _fins('al-long-h15-t1.5-p5', 'Aluminium longitudinal fins 15 / 1.5 / 5 mm round a housing', 'longitudinal',
          dict(fin_height_m=0.015, pitch_m=0.005), [dict(_AL_K, thickness_m=0.0015)],
          'extruded aluminium housing', _SRX + ', laid along a cylinder'),
    _fins('pla-al-skin-h15-p6', 'Printed PLA fins with aluminium skins (example)', 'straight',
          dict(fin_height_m=0.015, pitch_m=0.006),
          [dict(_AL_K, thickness_m=0.0001), dict(material='pla', thickness_m=0.0012), dict(_AL_K, thickness_m=0.0001)],
          'FDM PLA core, a 0.1 mm aluminium skin bonded on each face (SRM plan A2 fin skins)',
          'example design (econ-core 2026-12-27); the skin is aluminium-6061-t6 standing in for a foil grade '
          'not held'),
]
SEED_FIN_WRAPS = [
    _wrap('example-board-spreader', 'Example: a 100 x 60 mm board heat spreader with straight fins',
          'example design', 'board', 'al-h15-t1.5-p5', dict(kind='flat', length_m=0.06, width_m=0.1),
          dict(contact_ref='thermal-pad'), src='example design (econ-core 2026-12-27)'),
    _wrap('example-board-spreader-skinned', 'Example: the same spreader with printed skinned fins',
          'example design', 'board', 'pla-al-skin-h15-p6', dict(kind='flat', length_m=0.06, width_m=0.1),
          dict(contact_ref='thermal-pad'), src='example design (econ-core 2026-12-27)'),
    _wrap('example-motor-housing', 'Example: a 97 mm motor housing, 60 mm long, with longitudinal fins',
          'example design', 'motor', 'al-long-h15-t1.5-p5', dict(kind='cylinder', diameter_m=0.097, length_m=0.06),
          dict(contact_ref='silicone-grease'), field='magnetic',
          src='example design (econ-core 2026-12-27): case OD of the srx-6 radial leader, length stated for the example'),
]
_F = 'example-finned-board'
SEED_SCHEMATICS.append(_sch(_F, 'Example: a 10 W board spreader with fins, still air and a 2 m/s fan',
                            'example design', 'workshop', '', ['fins in still air: plate h on fin faces (upper bound)'],
                            'arc tsc-fin test case: one part wrapped with fins, still and fanned'))
SEED_NODES += [_n(_F, 'board', 'Board heat spreader', material_ref='aluminium-6061-t6'),
               _n(_F, 'fins', 'Fin array base'),
               _n(_F, 'ambient', 'Workshop air', boundary='ambient')]
SEED_ELEMENTS += [
    _e(_F, 'loss', 'heat-source', 'board', src='example design: 10 W', P_W=10.0),
    _e(_F, 'attach', 'contact', 'board', 'fins', contact_ref='thermal-pad', area_m2=0.06 * 0.1),
    _e(_F, 'fins-still', 'finned-surface', 'fins', 'ambient', fin_wrap='thermal-fin-wrap:example-board-spreader',
       correlation='natural-vertical', length_m=0.06)]
_FC = 'example-finned-board-channel'
SEED_SCHEMATICS.append(_sch(_FC, 'Example: the same 10 W board spreader, fin channel counted (Bar-Cohen & Rohsenow)',
                            'example design', 'workshop', '', [],
                            'arc tsc-fin test case: the still-air rating with the channel between fins counted'))
SEED_NODES += [_n(_FC, 'board', 'Board heat spreader', material_ref='aluminium-6061-t6'),
               _n(_FC, 'fins', 'Fin array base'),
               _n(_FC, 'ambient', 'Workshop air', boundary='ambient')]
SEED_ELEMENTS += [
    _e(_FC, 'loss', 'heat-source', 'board', src='example design: 10 W', P_W=10.0),
    _e(_FC, 'attach', 'contact', 'board', 'fins', contact_ref='thermal-pad', area_m2=0.06 * 0.1),
    _e(_FC, 'fins-channel', 'finned-surface', 'fins', 'ambient', fin_wrap='thermal-fin-wrap:example-board-spreader',
       correlation='natural-fin-channel-vertical', length_m=0.06)]

_A = (
    ('tsc-solve', 'thermal_solve', 'solve',
     {'schematic': 'ThermalSchematic name', 'environment': 'ThermalEnvironment (blank = the schematic\'s)',
      'mode': 'steady | transient', 't_end_s': 'transient length (s)', 'dt_s': 'transient step (s)',
      'write': 'yes | no'},
     'A thermal schematic solved at both ends of its ambient range: node temperatures, heat flows (W and BTU/h), '
     'heater duty, and every required temperature window graded (occurs / near / clear / unknown); a new run each '
     'time.'),
    ('tsc-solve-all', 'thermal_solve', 'solve_all', {'write': 'yes | no'}, 'Every thermal schematic, solved.'),
    ('tsc-windows', 'thermal_solve', 'windows', {'schematic': 'ThermalSchematic name'},
     'The temperature windows that apply to a schematic: stated (node or part), material service limits, CTE fits.'),
    ('tsc-from-press', 'thermal_from_press', 'from_press',
     {'design': 'MechPressDesign name (blank = generate one)', 'panel': '<x>x<y> mm when generating',
      'drive': 'hand | electric', 'temperature_C': 'platen temperature', 'pressure_MPa': 'panel pressure',
      'cooling': 'none | ventilated-gap | water-cooled-bolster (blank = the design\'s)',
      'water_C': 'cooling water temperature', 'gap_flow_m3_h': 'ventilated gap fan flow', 'gap_mm': 'gap height',
      'environment': 'ThermalEnvironment', 'write': 'yes | no'},
     'A hot press\'s heat path (heated platen, insulation board, cylinder-side plate, its cooling) as a thermal '
     'schematic, solved; the hydraulic side graded against the 65 C oil limit.'),
)
SEED_TSC_ANALYSES = [dict(name=n, domain='thermal_schematics',
                          callable_ref='thermal_schematics.custom.%s:%s' % (mod, fn), description=d,
                          params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV, notes='arc tsc')
                     for n, mod, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('tsc-', 'tsc-run-', 1)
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


SEED_TSC_SOLUTIONS = [_solution(n, p, d) for n, mod, fn, p, d in _A]


# the analysis / solution rows are code-owned: their callable, params and graph converge on a node that already holds
# them (`_converge`, as the motors seeds), so a changed check reaches every node (review 2026-12-15)
def _pairs():
    from thermal_schematics.thermal_schematics_basis import (ThermalElement, ThermalElementKind, ThermalEnvironment,
                                                             ThermalNode, ThermalRun, ThermalSchematic, ThermalWindow)
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from thermal_schematics.thermal_bench_page import SEED_THERMAL_BENCH_PAGE_DISPLAYS
    from thermal_schematics.thermal_schematics_basis import ThermalFinArray, ThermalFinShape, ThermalFinWrap
    return [('ThermalElementKind', ThermalElementKind, SEED_THERMAL_ELEMENT_KINDS),
            ('ThermalFinShape', ThermalFinShape, SEED_THERMAL_FIN_SHAPES),
            ('ThermalFinArray', ThermalFinArray, SEED_FIN_ARRAYS),
            ('ThermalFinWrap', ThermalFinWrap, SEED_FIN_WRAPS),
            ('ThermalEnvironment', ThermalEnvironment, SEED_ENVIRONMENTS),
            ('ThermalWindow', ThermalWindow, SEED_WINDOWS),
            ('ThermalSchematic', ThermalSchematic, SEED_SCHEMATICS),
            ('ThermalNode', ThermalNode, SEED_NODES),
            ('ThermalElement', ThermalElement, SEED_ELEMENTS),
            ('ThermalRun', ThermalRun, []),
            ('AnalysisDefinition', AnalysisDefinition,
             [dict(r, _converge=('callable_ref', 'description', 'params_json')) for r in SEED_TSC_ANALYSES]),
            ('SolutionDefinition', SolutionDefinition,
             [dict(r, _converge=('definition', 'contract_json')) for r in SEED_TSC_SOLUTIONS]),
            # the Thermal Bench page (tsc-3): seeded on boot, code-owned definition
            ('DisplayDefinition', DisplayDefinition, SEED_THERMAL_BENCH_PAGE_DISPLAYS)]


THERMAL_SCHEMATICS_SEED_PAIRS = _pairs()
