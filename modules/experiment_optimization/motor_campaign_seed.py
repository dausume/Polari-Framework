"""
@module experiment_optimization.motor_campaign_seed

The motor / actuator design campaigns (task 2026-12-15) as campaign rows, seeded here as the binderless-press example
is (a campaign row names its domain and its adapter by string; motors is imported only when a campaign runs).

  exp:solenoid-latch-pilot       motors.custom.campaign_solenoid  (2 geometries x 2 plunger x 2 yoke recipes x 2 pulses)
  exp:srm-6-4-pilot              motors.custom.campaign_srm       (2 radii x 2 tooth proportions x 2 steel recipes x 3 pottings x 2 scales x 2 wire gauges)
  exp:pm-coreless-v1909          motors.custom.campaign_pm        (per casing: 2 coil packs x 2 rotor separations x
  exp:pm-coreless-r4to3                                            2 back irons, magnet grade fixed)
  exp:pm-ferrite-m3              motors.custom.campaign_pm        (separate block: sintered / bonded hexaferrite rotors)
  exp:cold-fit-grooved-vs-smooth (no adapter: MEASURED only)      paired grooved-vs-smooth cold-fit builds; the run
                                                                   sheet is motors-cold-fit-run-sheet; no measurement
                                                                   rows are seeded (none were made)
Roles: design = what a candidate is; condition = the workload / as-built corners every candidate runs at; numeric =
solver settings (recorded, convergence axes, never choices).
"""
import json

PROV = 'task-2026-12-15-mdc'


def _j(x):
    return json.dumps(x, sort_keys=True)


def _p(camp, param, kind, values=None, low=0.0, high=0.0, role='design', unit='', basis='', order=0):
    return dict(name='exp-param:%s:%s' % (camp.split(':', 1)[1], param), campaign_ref=camp, param=param, kind=kind,
                low=low, high=high, values_json=_j(values or []), levels_json='[]', unit=unit, source_field='',
                bounds_basis=basis, order=order, role=role, is_prior=True, provenance_id=PROV, notes='')


def _t(camp, target, mode, low, high, unit, basis):
    return dict(name='exp-target:%s:%s' % (camp.split(':', 1)[1], target), campaign_ref=camp, target=target, mode=mode,
                low=low, high=high, weight=1.0, unit=unit, source_field='', bounds_basis=basis, is_prior=True,
                provenance_id=PROV, notes='')


def _c(name, title, adapter, fixed, notes, cap=64):
    return dict(name=name, display_name=title, domain='motors', objective='single', batch_size=2,
                measurement_source='', scope_ref='', adapter=adapter, max_candidates=cap, fixed_json=_j(fixed),
                is_prior=True, provenance_id=PROV, notes=notes)


SRMH = 'exp:srm-6-4-hot100'
SOL, SRM, PMV, PMR, PMF, CF = ('exp:solenoid-latch-pilot', 'exp:srm-6-4-pilot', 'exp:pm-coreless-v1909',
                               'exp:pm-coreless-r4to3', 'exp:pm-ferrite-m3', 'exp:cold-fit-grooved-vs-smooth')

SEED_MOTOR_CAMPAIGNS = [
    _c(SOL, 'Solenoid latch pilot: pole / window geometry x plunger and yoke recipes x pulse schedule',
       'motors.custom.campaign_solenoid:ADAPTER', {'wire_d_mm': 0.2, 'process': 'smooth-contact-wound',
                                                    'supply_i_max_a': 2.0},
       'magnet-free pull solenoid; simulated only; the legacy 187 -> 171 C pair stays a closed-hole screening '
       'comparison'),
    _c(SRM, 'Axial 6/4 SRM pilot: radii x tooth proportion x steel recipe at a fixed driver, load and cooling',
       'motors.custom.campaign_srm:ADAPTER', {'bus_v': 24.0, 'driver_i_max_a': 3.0, 'load_torque_nm': 0.010,
                                              'driver_topology': 'asymmetric-half-bridge', 'driver_phases': 3,
                                              'wire_awg': 24, 'process': 'smooth-contact-wound',  # default; design wire_awg wins
                                              't_winding_max_c': 50.0, 'h_w_m2k': 10.0, 'max_case_od_mm': 100.0,
                                              'case_wall_mm': 6.0},
       'simulated only; stock SimpleFOC BLDC is NOT a driver for it (see the controller registry)', cap=128),
    _c(SRMH, 'Axial 6/4 SRM, hot series: no PLA, 100 C winding (family mfam-hot-100)',
       'motors.custom.campaign_srm:ADAPTER', {'family': 'mfam-hot-100', 'bus_v': 24.0, 'driver_i_max_a': 3.0,
                                              'load_torque_nm': 0.010,
                                              'driver_topology': 'asymmetric-half-bridge', 'driver_phases': 3,
                                              'wire_awg': 24, 'process': 'smooth-contact-wound',
                                              't_winding_max_c': 100.0, 'h_w_m2k': 10.0, 'max_case_od_mm': 100.0,
                                              'case_wall_mm': 6.0},
       'simulated only; same driver, load and cooling as the MPSRS pilot so the two families compare directly; '
       'fired alumina / AlN formers are in the family but not swept here (their wall conducts like aluminium\'s '
       'in this model); refused options stay in the sweep so every combination keeps a row', cap=512),
    _c(PMV, 'Coreless axial PM screen, v1909 casing (N50, 2 phases)', 'motors.custom.campaign_pm:ADAPTER',
       {'casing': 'v1909', 'min_running_gap_mm': 0.5, 'load_torque_nm': 0.02}, 'screening adapter; copper-only '
                                                                                'efficiency is not a rating'),
    _c(PMR, 'Coreless axial PM screen, 4:3 casing (N32, 3 phases)', 'motors.custom.campaign_pm:ADAPTER',
       {'casing': 'r4to3', 'min_running_gap_mm': 0.5, 'load_torque_nm': 0.02}, 'screening adapter'),
    _c(PMF, 'Ferrite M3 block: sintered vs bonded hexaferrite rotors (separate from the NdFeB casings)',
       'motors.custom.campaign_pm:ADAPTER', {'casing': 'ferrite-sintered', 'min_running_gap_mm': 0.5,
                                             'load_torque_nm': 0.005}, 'separate block, its own load'),
    dict(name=CF, display_name='Paired cold-fit: printed-groove vs smooth contact-wound former (MEASURED)',
         domain='motors', objective='desirability', batch_size=4, measurement_source='', scope_ref='', adapter='',
         max_candidates=0, fixed_json=_j({'spool': 'one measured spool, AWG 20', 'requested_turns': 24,
                                          'envelope': 'same outer envelope for both formers'}),
         is_prior=True, provenance_id=PROV,
         notes='measurements are entered as ExperimentMeasurement rows (evidence measured, operator_ref) from the '
               'run sheet; none are seeded'),
]

SEED_MOTOR_PARAMETERS = [
    _p(SOL, 'geometry', 'categorical', ['latch-r2', 'wide-pole'], order=0, basis='two buildable pole / window '
                                                                                  'geometries in one envelope'),
    _p(SOL, 'plunger_recipe', 'categorical', ['solid-low-carbon-as-drawn', 'insulated-iron-wire-bundle'], order=1),
    _p(SOL, 'yoke_recipe', 'categorical', ['solid', 'insulated'], order=2),
    _p(SOL, 'pulse', 'categorical', ['short', 'long'], order=3, basis='20 ms / 100 ms on per 1 s'),
    _p(SOL, 'winding', 'categorical', ['max-fit', 'legacy-1400'], order=3,
       basis='max turns the window holds vs the legacy r2 count requested + fit-checked (more ampere-turns at 12 V)'),
    _p(SOL, 'load_N', 'numerical-discrete', [0.0, 0.02], role='condition', unit='N', order=4),
    _p(SOL, 'supply_v', 'numerical-discrete', [10.8, 12.0], role='condition', unit='V', order=5,
       basis='12 V with a 10 % sag'),
    _p(SOL, 'ambient_c', 'numerical-discrete', [25.0, 40.0], role='condition', unit='C', order=6),
    _p(SOL, 'fem_refine', 'numerical-discrete', [8, 12], role='numeric', order=7,
       basis='run at 8 (screen 3 x 3, refine 7 x 4 positions x currents); 12 = the mesh check level, not run here'),
    _p(SRM, 'radii', 'categorical', ['baseline', 'wide'], order=0, basis='18-34 mm | 22.5-42.5 mm'),
    _p(SRM, 'teeth', 'categorical', ['A', 'B'], order=1, basis='A 32 / 36 deg, B 30 / 32 deg'),
    _p(SRM, 'steel', 'categorical', ['mild-sheet-0.5-radial-normal', 'm400-50a-0.5-radial-normal'], order=2),
    _p(SRM, 'speed_rpm', 'numerical-discrete', [1500.0, 3000.0], role='condition', unit='rpm', order=3),
    _p(SRM, 'supply_v', 'numerical-discrete', [21.6, 24.0], role='condition', unit='V', order=4),
    _p(SRM, 'ambient_c', 'numerical-discrete', [25.0, 40.0], role='condition', unit='C', order=5),
    _p(SRM, 'dt_s', 'numerical-discrete', [2e-6, 1e-6], role='numeric', unit='s', order=6,
       basis='drive timestep; finalists checked at dt / 2'),
    _p(SRM, 'potting', 'categorical', ['air', 'epoxy', 'alumina-epoxy-31'], order=7,
       basis='coil fill between turns (thermal only; cited k in motors/custom/axf_thermal); potted = not rewindable'),
    _p(SRM, 'scale', 'numerical-discrete', [1.0, 1.25], order=8,
       basis='every machine length x scale except the air gap, lamination gauge and case wall (review item 10)'),
    _p(SRM, 'wire_awg', 'numerical-discrete', [24, 22], order=9,
       basis='magnet wire gauge; the winding re-fits the same window (fewer, thicker turns at AWG 22)'),
]
# the hot series sweeps the pilot's design space plus the former, with its own pottings
SEED_MOTOR_PARAMETERS += [dict(p, name=p['name'].replace(SRM.split(':', 1)[1], SRMH.split(':', 1)[1]), campaign_ref=SRMH)
                          for p in SEED_MOTOR_PARAMETERS if p['campaign_ref'] == SRM and p['param'] != 'potting']
SEED_MOTOR_PARAMETERS += [
    _p(SRMH, 'potting', 'categorical', ['air', 'epoxy-832ht', 'alumina-epoxy-31'], order=7,
       basis='832HT: service to 225 C; alumina-epoxy-31 (Tg 87 C) is kept to show its refusal'),
    _p(SRMH, 'former', 'categorical', ['geopolymer-mk-fireclay', 'al-6061', 'alumina-epoxy-55'], order=10,
       basis='coil former wall material (thermal only); alumina-epoxy-55 (Tg 87 C) is kept to show its refusal'),
]
for camp in (PMV, PMR):
    SEED_MOTOR_PARAMETERS += [
        _p(camp, 'coil_pack', 'categorical', ['base', 'thick'], order=0, basis='the casing\'s coil and +1.5 mm'),
        _p(camp, 'rotor_sep', 'categorical', ['base', 'wide'], order=1, basis='the casing\'s and +1 mm'),
        _p(camp, 'back_iron_mm', 'numerical-discrete', [1.0, 3.2], unit='mm', order=2),
        _p(camp, 'speed_rpm', 'numerical-discrete', [300.0, 600.0], role='condition', unit='rpm', order=3),
        _p(camp, 'supply_frac', 'numerical-discrete', [0.9, 1.0], role='condition', order=4),
        _p(camp, 'ambient_c', 'numerical-discrete', [25.0, 40.0], role='condition', unit='C', order=5),
        _p(camp, 'potting', 'categorical', ['air', 'epoxy', 'alumina-epoxy-31'], order=6,
           basis='coil fill (hot-spot network, cited k in motors/custom/axf_thermal); potted = not rewindable')]
SEED_MOTOR_PARAMETERS += [
    _p(PMF, 'casing', 'categorical', ['ferrite-sintered', 'ferrite-bonded'], order=0),
    _p(PMF, 'coil_pack', 'categorical', ['base', 'base'], order=1),
    _p(PMF, 'rotor_sep', 'categorical', ['base', 'wide'], order=2),
    _p(PMF, 'back_iron_mm', 'numerical-discrete', [1.0, 3.2], unit='mm', order=3),
    _p(PMF, 'speed_rpm', 'numerical-discrete', [120.0, 300.0], role='condition', unit='rpm', order=4),
    _p(PMF, 'ambient_c', 'numerical-discrete', [25.0, 40.0], role='condition', unit='C', order=5),
    _p(PMF, 'potting', 'categorical', ['air', 'epoxy', 'alumina-epoxy-31'], order=6,
       basis='coil fill (hot-spot network, cited k in motors/custom/axf_thermal); potted = not rewindable'),
    _p(CF, 'process', 'categorical', ['fdm-voron-0.2-grooved', 'smooth-contact-wound'], order=0),
    _p(CF, 'operator', 'categorical', ['op-1', 'op-2'], role='condition', order=1,
       basis='placeholders: name the builders on the run sheet'),
    _p(CF, 'build_order', 'numerical-discrete', [1, 2, 3, 4], role='condition', order=2,
       basis='alternating ABBA per operator'),
]
SEED_MOTOR_TARGETS = [
    _t(SOL, 'actuations_per_j', 'MAX', 0.0, 100.0, '1/J', 'worst corner, 0 when it fails'),
    _t(SRM, 'usable_torque_nm', 'MAX', 0.0, 0.1, 'N m', 'mean torque at speed, worst corner, 0 beyond a regime edge'),
    _t(SRMH, 'usable_torque_nm', 'MAX', 0.0, 0.3, 'N m', 'mean torque at speed, worst corner, 0 beyond a regime edge'),
    _t(PMV, 'torque_at_speed_nm', 'MAX', 0.0, 0.2, 'N m', 'worst corner'),
    _t(PMR, 'torque_at_speed_nm', 'MAX', 0.0, 0.2, 'N m', 'worst corner'),
    _t(PMF, 'torque_at_speed_nm', 'MAX', 0.0, 0.05, 'N m', 'worst corner'),
    _t(CF, 'winding_time_s', 'MIN', 60.0, 3600.0, 's', 'stopwatch, former in hand to leads tied'),
    _t(CF, 'turn_error', 'MIN', 0.0, 5.0, 'turns', '|actual - requested|'),
    _t(CF, 'rework_count', 'MIN', 0.0, 5.0, '', 'unwinds / re-lays'),
    _t(CF, 'envelope_over_mm', 'MIN', 0.0, 2.0, 'mm', 'wound OD above the former flange'),
]
# ---- arc srx (srx-3, 2026-12-22): the RADIAL 6/4 SRM at the axial pilot's task (same fixed values, conditions,
# control policy and hot-spot rating; motors.custom.campaign_rsrm). 'matched' puts the radial case at the axial
# baseline case OD (80 mm), the fair comparison; 'full' is the 80 mm stator in a 92 mm case.
RSRM = 'exp:rsrm-6-4-pilot'
SEED_MOTOR_CAMPAIGNS.append(_c(
    RSRM, 'Radial 6/4 SRM pilot: envelope x split ratio x tooth proportion x steel, at the axial pilot\'s task',
    'motors.custom.campaign_rsrm:ADAPTER', json.loads(SEED_MOTOR_CAMPAIGNS[1]['fixed_json']),
    'simulated only; compare with exp:srm-6-4-pilot (same driver, load, cooling, conditions)', cap=256))
SEED_MOTOR_PARAMETERS += [
    _p(RSRM, 'envelope', 'categorical', ['matched', 'full'], order=0,
       basis='stator OD 68 mm (case 80 mm = the axial baseline case) | 80 mm (case 92 mm)'),
    _p(RSRM, 'split', 'numerical-discrete', [0.45, 0.5, 0.55], order=1, basis='rotor OD / stator OD (knob range)'),
    _p(RSRM, 'teeth', 'categorical', ['A', 'B'], order=2, basis='A 32 / 36 deg, B 30 / 32 deg (the axial pilot\'s)'),
    _p(RSRM, 'steel', 'categorical', ['mild-sheet-0.5-radial-normal', 'm400-50a-0.5-radial-normal'], order=3),
    _p(RSRM, 'potting', 'categorical', ['air', 'epoxy', 'alumina-epoxy-31'], order=4,
       basis='coil fill (thermal only; cited k in axf_thermal); potted = not rewindable'),
    _p(RSRM, 'wire_awg', 'numerical-discrete', [24, 22], order=5, basis='magnet wire gauge; the winding re-fits'),
]
SEED_MOTOR_PARAMETERS += [dict(p, name=p['name'].replace(SRM.split(':', 1)[1], RSRM.split(':', 1)[1]),
                               campaign_ref=RSRM)
                          for p in SEED_MOTOR_PARAMETERS if p['campaign_ref'] == SRM and p['role'] != 'design']
SEED_MOTOR_TARGETS.append(_t(RSRM, 'usable_torque_nm', 'MAX', 0.0, 0.1, 'N m',
                             'mean torque at speed, worst corner, 0 beyond a regime edge (as the axial pilot)'))

# ---- arc srx-6 (Dustin 2026-12-22): one SMALL campaign per purpose, pure SRM first (the fallback if the ferrite
# routes stall); the hybrid (DSPM) pair follows on the same levers plus the magnet. Only the levers that obviously
# push each machine toward its purpose are swept (2 x 2 x 2 = 8 designs each); the rest are held at one value
# through fixed_json 'design_defaults'. Same driver, cooling, supply and ambient corners as the pilots.
SRT, RSS = 'exp:srm-axial-torque', 'exp:srm-radial-speed'
_fx_pilot = json.loads(SEED_MOTOR_CAMPAIGNS[1]['fixed_json'])
SEED_MOTOR_CAMPAIGNS += [
    _c(SRT, 'Axial 6/4 SRM pushed for TORQUE: active radii x potting x wire gauge, at low speed',
       'motors.custom.campaign_srm:ADAPTER',
       dict(_fx_pilot, design_defaults={'teeth': 'B', 'steel': 'mild-sheet-0.5-radial-normal', 'scale': 1.0}),
       'srx-6: torque is force x radius, capped by the winding hot spot: wide radii put the area at the longer '
       'lever arm, alumina-epoxy potting and the thicker wire raise the current the hot spot allows. Simulated '
       'only; pure SRM (no magnet); held for the 107 run window', cap=8),
    _c(RSS, 'Radial 6/4 SRM pushed for SPEED: rotor split x steel x wire gauge, its best reach (no cap)',
       'motors.custom.campaign_dspm:ADAPTER',
       dict(_fx_pilot, machine='radial', hybrid=False, supply_v=21.6, ambient_c=40.0,
            design_defaults={'envelope': 'matched', 'teeth': 'B', 'potting': 'air', 'scale': 1.0}),
       'srx-6 (Dustin 2026-12-22: "SRM that are speed focused, see what their best is"): speed is set by the '
       'current rise the 24 V bus allows and by the steel loss edges: the smaller rotor (split 0.45) cuts inertia '
       'and tip speed, M400 cuts steel loss, AWG 22 (fewer turns) cuts inductance. Scored by the speed the SRM '
       'card reaches, no cap, at the same card level as exp:dspm-radial-speed. Simulated only; held for the 107 '
       'run window', cap=8),
]
SEED_MOTOR_PARAMETERS += [
    _p(SRT, 'radii', 'categorical', ['baseline', 'wide'], order=0, basis='18-34 mm | 22.5-42.5 mm (lever arm)'),
    _p(SRT, 'potting', 'categorical', ['air', 'alumina-epoxy-31'], order=1,
       basis='alumina-epoxy (k 0.98) carries the coil heat out: more current at the same hot spot'),
    _p(SRT, 'wire_awg', 'numerical-discrete', [24, 22], order=2, basis='the winding re-fits the same window'),
    _p(SRT, 'speed_rpm', 'numerical-discrete', [300.0, 600.0], role='condition', unit='rpm', order=3,
       basis='the torque purpose: low speed (as the ferrite PM block)'),
    _p(RSS, 'split', 'numerical-discrete', [0.45, 0.5], order=0, basis='rotor OD / stator OD: smaller rotor'),
    _p(RSS, 'steel', 'categorical', ['mild-sheet-0.5-radial-normal', 'm400-50a-0.5-radial-normal'], order=1,
       basis='steel loss rises with frequency; 6.5 % Si joins when its recipe row is held'),
    _p(RSS, 'wire_awg', 'numerical-discrete', [24, 22], order=2, basis='fewer, thicker turns: lower back-EMF per amp'),
]
SEED_MOTOR_PARAMETERS += [dict(p, name=p['name'].replace(SRM.split(':', 1)[1], c.split(':', 1)[1]), campaign_ref=c)
                          for c in (SRT,) for p in SEED_MOTOR_PARAMETERS
                          if p['campaign_ref'] == SRM and p['role'] != 'design' and p['param'] != 'speed_rpm']
SEED_MOTOR_TARGETS += [
    _t(SRT, 'usable_torque_nm', 'MAX', 0.0, 0.3, 'N m', 'mean torque at speed, worst corner (300 / 600 rpm)'),
    _t(RSS, 'valid_speed_max_rpm', 'MAX', 0.0, 30000.0, 'rpm', 'the speed the SRM card reaches: no cap'),
]

# ---- srx-6 piece 2: the HYBRID (DSPM) half, the same stators as the SRM pair (motors.custom.campaign_dspm). No
# torque floor, no speed cap: see where the hybrids' best performances realistically are first. One card per design
# at the pilots' worst corner (21.6 V, 40 C), stated in fixed_json.
DAT, DRS = 'exp:dspm-axial-torque', 'exp:dspm-radial-speed'
SEED_MOTOR_CAMPAIGNS += [
    _c(DAT, 'Axial 6/4 HYBRID (DSPM) pushed for TORQUE: magnet length x active radii x wire gauge',
       'motors.custom.campaign_dspm:ADAPTER',
       dict(_fx_pilot, machine='axial', supply_v=21.6, ambient_c=40.0,
            design_defaults={'teeth': 'B', 'steel': 'mild-sheet-0.5-radial-normal', 'scale': 1.0, 'potting': 'air',
                             'magnet': 'opt-sintered-hexaferrite'}),
       'srx-6 piece 2: a longer magnet drives more flux across the two gaps (the main hybrid lever), wide radii put '
       'the area at the longer lever arm; the stator is exp:srm-axial-torque\'s. Simulated only; no floor or cap; '
       'held for the 107 run window', cap=8),
    _c(DRS, 'Radial 6/4 HYBRID (DSPM) pushed for SPEED: magnet route x steel x wire gauge',
       'motors.custom.campaign_dspm:ADAPTER',
       dict(_fx_pilot, machine='radial', supply_v=21.6, ambient_c=40.0,
            design_defaults={'envelope': 'matched', 'teeth': 'B', 'potting': 'air', 'scale': 1.0, 'split': 0.5,
                             'magnet_mm': 6.0}),
       'srx-6 piece 2: the plain-steel rotor carries no magnet; the weaker bonded ferrite lowers back-EMF, M400 '
       'cuts steel loss, AWG 22 lowers back-EMF per amp. Scored by the speed the card reaches, no cap. Simulated '
       'only; held for the 107 run window', cap=8),
]
SEED_MOTOR_PARAMETERS += [
    _p(DAT, 'magnet_mm', 'numerical-discrete', [6.0, 12.0], unit='mm', order=0,
       basis='sintered ferrite tangential length (the seeded 6 mm and the 12 mm screen point)'),
    _p(DAT, 'radii', 'categorical', ['baseline', 'wide'], order=1, basis='18-34 mm | 22.5-42.5 mm (lever arm)'),
    _p(DAT, 'wire_awg', 'numerical-discrete', [24, 22], order=2, basis='the winding re-fits the same window'),
    _p(DAT, 'speed_rpm', 'numerical-discrete', [300.0, 600.0], role='condition', unit='rpm', order=3,
       basis='the torque purpose (as exp:srm-axial-torque)'),
    _p(DRS, 'magnet', 'categorical', ['opt-sintered-hexaferrite', 'opt-bonded-hexaferrite-geopolymer'], order=0,
       basis='sintered (stronger) vs geopolymer-bonded (weaker, fully local): lower back-EMF reaches higher speed'),
    _p(DRS, 'steel', 'categorical', ['mild-sheet-0.5-radial-normal', 'm400-50a-0.5-radial-normal'], order=1,
       basis='steel loss rises with frequency'),
    _p(DRS, 'wire_awg', 'numerical-discrete', [24, 22], order=2, basis='fewer, thicker turns: lower back-EMF per amp'),
]
SEED_MOTOR_TARGETS += [
    _t(DAT, 'torque_at_speed_nm', 'MAX', 0.0, 0.3, 'N m', 'torque at speed from the card curve, worst corner'),
    _t(DRS, 'valid_speed_max_rpm', 'MAX', 0.0, 30000.0, 'rpm', 'the speed the card reaches: no cap'),
]

# ---- srx-6 piece 3 (Dustin 2026-12-22: "combine all of the materials we saw giving us our best results when varying
# from the base instead of just varying one at a time"). Every lever that beat the base in an earlier run is held at
# its winner together; only the open questions are swept (2 x 2 = 4 designs each). The single-lever campaigns above
# stay as the exploration record. Winners and where they were seen:
#   family mfam-hot-100 (100 C winding, geopolymer former): the biggest lever - wide/A/M400/AWG 18 gave 0.068 N m at
#     40 C ambient under it vs 0.0192 N m under the 50 C PLA rule (rerun/hot30 vs rerun/hot srm_torque_compare)
#   radii wide, teeth A, steel M400: the pilot's two finalists (exp:srm-6-4-pilot, 2026-12-17 outputs)
#   thicker wire: AWG 22 beat 24 throughout the pilot; 18 / 20 are swept here (the window re-fits)
#   potting: alumina-epoxy-31 is not on the 100 C family's list (service range), so air vs epoxy-832ht is swept
#   radial: the 'full' envelope (case 92 mm) is the radial case nearest the axial wide case (97 mm), both < 100 mm
_HOT = dict(_fx_pilot, family='mfam-hot-100')
_BEST_AX = {'radii': 'wide', 'teeth': 'A', 'steel': 'm400-50a-0.5-radial-normal', 'scale': 1.0,
            'former': 'geopolymer-mk-fireclay'}
_BEST_RA = {'envelope': 'full', 'teeth': 'A', 'steel': 'm400-50a-0.5-radial-normal', 'scale': 1.0,
            'former': 'geopolymer-mk-fireclay'}
SRTB, RSSB, DATB, DRSB = (c + '-best' for c in (SRT, RSS, DAT, DRS))
SEED_MOTOR_CAMPAIGNS += [
    _c(SRTB, 'Axial 6/4 SRM, TORQUE, every winning lever combined: potting x wire gauge',
       'motors.custom.campaign_srm:ADAPTER', dict(_HOT, design_defaults=_BEST_AX),
       'srx-6 piece 3: the winners of the single-lever runs held together (100 C family, wide, A, M400, geopolymer '
       'former); simulated only', cap=4),
    _c(RSSB, 'Radial 6/4 SRM, SPEED, every winning lever combined: rotor split x wire gauge',
       'motors.custom.campaign_dspm:ADAPTER',
       dict(_HOT, machine='radial', hybrid=False, supply_v=21.6, ambient_c=40.0,
            design_defaults=dict(_BEST_RA, potting='air')),
       'srx-6 piece 3: 100 C family, full envelope, A, M400, geopolymer former; scored by its uncapped reach; '
       'simulated only', cap=4),
    _c(DATB, 'Axial 6/4 HYBRID, TORQUE, every winning lever combined: magnet length x wire gauge',
       'motors.custom.campaign_dspm:ADAPTER',
       dict(_HOT, machine='axial', supply_v=21.6, ambient_c=40.0,
            design_defaults=dict(_BEST_AX, potting='air', magnet='opt-sintered-hexaferrite')),
       'srx-6 piece 3: the SRM winners plus sintered ferrite; simulated only', cap=4),
    _c(DRSB, 'Radial 6/4 HYBRID, SPEED, every winning lever combined: magnet route x wire gauge',
       'motors.custom.campaign_dspm:ADAPTER',
       dict(_HOT, machine='radial', supply_v=21.6, ambient_c=40.0,
            design_defaults=dict(_BEST_RA, potting='air', split=0.5, magnet_mm=6.0)),
       'srx-6 piece 3: the SRM winners plus the magnet route; simulated only', cap=4),
]
SEED_MOTOR_PARAMETERS += [
    _p(SRTB, 'potting', 'categorical', ['air', 'epoxy-832ht'], order=0,
       basis='the 100 C family pottings: unpotted (primary route) vs the high-temperature epoxy'),
    _p(SRTB, 'wire_awg', 'numerical-discrete', [20, 18], order=1, basis='thicker than the pilot winner (22)'),
    _p(SRTB, 'speed_rpm', 'numerical-discrete', [300.0, 600.0], role='condition', unit='rpm', order=2,
       basis='the torque purpose (as exp:srm-axial-torque)'),
    _p(RSSB, 'split', 'numerical-discrete', [0.45, 0.5], order=0, basis='rotor OD / stator OD: smaller rotor'),
    _p(RSSB, 'wire_awg', 'numerical-discrete', [22, 20], order=1, basis='fewer, thicker turns: lower back-EMF per amp'),
    _p(DATB, 'magnet_mm', 'numerical-discrete', [6.0, 12.0], unit='mm', order=0,
       basis='sintered ferrite tangential length (as exp:dspm-axial-torque)'),
    _p(DATB, 'wire_awg', 'numerical-discrete', [20, 18], order=1, basis='thicker than the pilot winner (22)'),
    _p(DATB, 'speed_rpm', 'numerical-discrete', [300.0, 600.0], role='condition', unit='rpm', order=2,
       basis='the torque purpose (as exp:srm-axial-torque)'),
    _p(DRSB, 'magnet', 'categorical', ['opt-sintered-hexaferrite', 'opt-bonded-hexaferrite-geopolymer'], order=0,
       basis='sintered vs geopolymer-bonded (lower back-EMF)'),
    _p(DRSB, 'wire_awg', 'numerical-discrete', [22, 20], order=1, basis='fewer, thicker turns: lower back-EMF per amp'),
]
SEED_MOTOR_PARAMETERS += [dict(p, name=p['name'].replace(SRM.split(':', 1)[1], c.split(':', 1)[1]), campaign_ref=c)
                          for c in (SRTB,) for p in SEED_MOTOR_PARAMETERS
                          if p['campaign_ref'] == SRM and p['role'] != 'design' and p['param'] != 'speed_rpm']
SEED_MOTOR_TARGETS += [
    _t(SRTB, 'usable_torque_nm', 'MAX', 0.0, 0.3, 'N m', 'mean torque at speed, worst corner (300 / 600 rpm)'),
    _t(RSSB, 'valid_speed_max_rpm', 'MAX', 0.0, 30000.0, 'rpm', 'the speed the SRM card reaches: no cap'),
    _t(DATB, 'torque_at_speed_nm', 'MAX', 0.0, 0.3, 'N m', 'torque at speed from the card curve, worst corner'),
    _t(DRSB, 'valid_speed_max_rpm', 'MAX', 0.0, 30000.0, 'rpm', 'the speed the card reaches: no cap'),
]

# ---- srx-6 commutation angles (Dustin 2026-12-23: "start on the code", the commutation-angle lever). The pure-SRM
# -best campaigns with the per-corner angle search on (campaign_srm._angle_search): at every corner the turn-on /
# turn-off pair is searched as advances (deg mechanical, + = earlier) from the reference policy, each pair judged
# after the winding hot-spot derate. Grid basis: turn-on may advance until it reaches the half rotor pitch (the
# reference sits 8 deg from it on the radial 6/4 leader, 11 deg on the axial); turn-off from 12 deg LATER to 6 deg
# earlier - the radial leader's first test (2026-12-23) moved off 3 deg earlier / on 2 deg earlier for +17 %
# at 5400 rpm, and its best sat inside this range. 2 deg / 3 deg steps; coordinate passes 2.
# Widened 2026-12-25 to turn-on 16 deg early: the 12 V radial S1 finalist's best sat on the old 10 deg edge at
# 3000 rpm (torque still rising, flat: 0.0354 at 6, 0.0361 at 10). Pairs past the rotor geometry are refused by
# campaign_srm._angles_ok, so the extra levels cost runs only where they are valid.
ANGLE_SEARCH = dict(on_advance_deg=[0.0, 2.0, 4.0, 6.0, 8.0, 10.0, 12.0, 14.0, 16.0], off_advance_deg=[-12.0, -9.0, -6.0, -3.0, 0.0, 3.0, 6.0],
                    passes=2)
SRTA, RSSA = SRTB + '-angles', RSSB + '-angles'
SEED_MOTOR_CAMPAIGNS += [
    _c(SRTA, 'Axial 6/4 SRM, TORQUE, -best levers with the commutation angles searched per corner',
       'motors.custom.campaign_srm:ADAPTER', dict(_HOT, design_defaults=_BEST_AX, angle_search=ANGLE_SEARCH),
       'srx-6: as %s, with the turn-on / turn-off angles searched at every corner; simulated only' % SRTB, cap=4),
    _c(RSSA, 'Radial 6/4 SRM, SPEED, -best levers with the commutation angles searched per corner',
       'motors.custom.campaign_rsrm:ADAPTER',
       dict(_HOT, machine='radial', hybrid=False, supply_v=21.6, ambient_c=40.0,
            design_defaults=dict(_BEST_RA, potting='air'), angle_search=ANGLE_SEARCH),
       'srx-6: the radial SRM on the drive simulation (campaign_rsrm) with the angles searched at every corner; '
       'simulated only', cap=4),
]
SEED_MOTOR_PARAMETERS += [dict(p, name=p['name'] + '-angles', campaign_ref=p['campaign_ref'] + '-angles')
                          for p in list(SEED_MOTOR_PARAMETERS) if p['campaign_ref'] in (SRTB, RSSB)]
SEED_MOTOR_TARGETS += [
    _t(SRTA, 'usable_torque_nm', 'MAX', 0.0, 0.3, 'N m', 'mean torque at speed, worst corner, angles searched'),
    _t(RSSA, 'usable_torque_nm', 'MAX', 0.0, 0.3, 'N m', 'mean torque at speed, angles searched'),
]

# ---- srx-6c the HYBRID on the step-by-step drive (Dustin 2026-12-23 "yes" to the hybrid drive simulation; 2026-12-24
# "please work on them"): motors.custom.campaign_dspm.drive_screen on dspm_drive_sim (dds-1).
# Flux map grid: 3 deg over the 90 deg rotor pitch (30 angles, the card's own step) x currents 0 and +/- 0.35, 0.7,
# 1.0, 1.3 of the chop ceiling min(card rating, driver cap); 1.3 covers the sim's 1.25 x chop current limit. The
# axial solve costs ~8 s (radial ~0.45 s) on this machine (2026-12-24), so 270 solves = ~36 min per axial design:
# finalists only. dt 2 us and 4 periods as the pure-SRM drive runs (campaign_srm._corner_run). The hot-spot derate
# bisects the chop level 10 times (0.1 % of the start level: below the map's own uncertainty).
DRIVE_SIM = dict(map_step_deg=3.0, current_fractions=[0.35, 0.7, 1.0, 1.3], current_top_factor=1.0, dt_s=2e-6,
                 periods=4, derate_bisections=10)
# Hybrid commutation advances (deg mechanical, + = earlier) from the magnet-flux zero crossings (bipolar: each sign's
# window is half the 90 deg pitch). Current rise lags at speed, so turn-on advances to +12 deg (48 deg electrical);
# turn-off from 6 deg late to 15 deg early (turn-off may not pass the next window's turn-on: off >= on, checked in
# campaign_dspm._pair_ok). 3 deg steps; 2 coordinate passes then the grid pattern search. A first range, not tuned:
# the selected pair is reported with every pair tried, so a best on the grid edge shows. Widened 2026-12-24 to 24 deg
# early: the radial S2 finalist's best sat on the old 15 deg edge at 5400 rpm (S1 / S3 bests were inside, 6-9 deg).
# Widened again 2026-12-24 to turn-on 12 deg late: a scratch rerun of the S2 finalists on turn-on -15..12 / turn-off
# -6..36 put every best inside that grid (axial -9 / 21 at 300 and 600 rpm, radial -3 / 24 at 3000, 0 / 24 at 5400);
# turn-off past 27 deg early fell off in every case, so 30 keeps one step of margin beyond the last best.
HYBRID_ANGLE_SEARCH = dict(on_advance_deg=[-12.0, -9.0, -6.0, -3.0, 0.0, 3.0, 6.0, 9.0, 12.0],
                           off_advance_deg=[-6.0, -3.0, 0.0, 3.0, 6.0, 9.0, 12.0, 15.0, 18.0, 21.0, 24.0, 27.0, 30.0], passes=2)
DATD, DRSD = DATB + '-drive', DRSB + '-drive'
SEED_MOTOR_CAMPAIGNS += [
    _c(DATD, 'Axial 6/4 HYBRID, TORQUE, on the step-by-step bipolar drive with the commutation angles searched',
       'motors.custom.campaign_dspm:ADAPTER',
       dict(_HOT, machine='axial', supply_v=21.6, ambient_c=40.0, drive_sim=DRIVE_SIM,
            angle_search_hybrid=HYBRID_ANGLE_SEARCH,
            design_defaults=dict(_BEST_AX, potting='air', magnet='opt-sintered-hexaferrite')),
       'srx-6c: as %s, judged by the hybrid drive simulation (full-pitch FEM map, driver cap, winding hot spot) '
       'instead of the card curve; simulated only' % DATB, cap=4),
    _c(DRSD, 'Radial 6/4 HYBRID, SPEED, on the step-by-step bipolar drive with the commutation angles searched',
       'motors.custom.campaign_dspm:ADAPTER',
       dict(_HOT, machine='radial', supply_v=21.6, ambient_c=40.0, drive_sim=DRIVE_SIM,
            angle_search_hybrid=HYBRID_ANGLE_SEARCH,
            design_defaults=dict(_BEST_RA, potting='air', split=0.5, magnet_mm=6.0)),
       'srx-6c: as %s, torque at the speed corners from the hybrid drive simulation; simulated only' % DRSB, cap=4),
]
SEED_MOTOR_PARAMETERS += [dict(p, name=p['name'] + '-drive', campaign_ref=p['campaign_ref'] + '-drive')
                          for p in list(SEED_MOTOR_PARAMETERS) if p['campaign_ref'] in (DATB, DRSB)]
SEED_MOTOR_PARAMETERS += [
    _p(DRSD, 'speed_rpm', 'numerical-discrete', [3000.0, 5400.0], role='condition', unit='rpm', order=2,
       basis='the speed purpose\'s rungs (as the radial SRM drive runs: 5400 rpm scored, 3000 reported)'),
]
SEED_MOTOR_TARGETS += [
    _t(DATD, 'usable_torque_nm', 'MAX', 0.0, 0.3, 'N m', 'drive-sim mean torque at speed, worst corner, angles searched'),
    _t(DRSD, 'usable_torque_nm', 'MAX', 0.0, 0.3, 'N m', 'drive-sim mean torque at the speed corners, angles searched'),
]

# the ferrite block's 'coil_pack' is held at the casing's (a categorical with one level would fail the check)
SEED_MOTOR_PARAMETERS = [p for p in SEED_MOTOR_PARAMETERS if p['name'] != 'exp-param:pm-ferrite-m3:coil_pack']


# ---- arc srf step 1 (Dustin 2026-12-20): the task-driven solenoid search (adapter sol-2). Per task two blocks (the
# design_space rule: split a large space into blocks, never truncate it):
#   exp:sol-task-<task>-materials  a recipe per part (plunger, pole, return tube, end plates) at the task's reference
#                                  geometry; the candidates per part are every recipe whose stack lies along that
#                                  part's flux (role_candidates), so a new recipe widens the block on the next boot
#   exp:sol-task-<task>-geometry   plunger radius, window depth and pulse on-time (continuous, 2 grid levels, then
#                                  space-fill + BayBE inside the feasible block) at the task's reference recipes
# The conditions come from the task row (load range, supply and its sag, ambient range). Parameters the block does
# not list come from the task's reference design. A task may state its own ranges (search_bounds_json): the 3.5 V
# clock task searches coil length and wire diameter too (step 2, 2026-12-21). Spring rate and preload widen in step 3.
SOLENOID_TASK_BLOCKS = []
try:
    from motors.solenoid_task_data import SEED_SOLENOID_TASKS as _TASKS
    from motors.custom.campaign_solenoid_task import PART_FLUX as _PART_FLUX, role_candidates as _cands
except ImportError:            # the motors module is not present: no task campaigns
    _TASKS = []
_GEOM_BOUNDS = {   # knobs: they bracket the sol-1 pilot's two geometries (plunger r 3 / 4 mm, window 5.2 / 4.2 mm)
    'plunger_r_mm': (2.5, 4.0, 'knob: brackets the sol-1 latch-r2 (3 mm) and wide-pole (4 mm) plungers'),
    'window_depth_mm': (3.5, 5.5, 'knob: brackets the sol-1 latch-r2 (5.2 mm) and wide-pole (4.2 mm) windows')}
for _t_ in _TASKS:
    _short = _t_['name'].split(':', 1)[1]
    _task_ref = {'task': _t_['name']}
    _conds = [('load_N', [_t_['load_low_n'], _t_['load_high_n']], 'N', 'the task load range'),
              ('supply_v', [round(_t_['supply_v'] * (1 - _t_['supply_sag_frac']), 4), _t_['supply_v']], 'V',
               'the task supply and its sag'),
              ('ambient_c', [_t_['ambient_low_c'], _t_['ambient_high_c']], 'C', 'the task ambient range')]
    for _blk, _title in (('materials', 'a material recipe per part at the reference geometry'),
                         ('geometry', 'plunger radius x window depth x pulse at the reference recipes')):
        _camp = 'exp:sol-task-%s-%s' % (_short, _blk)
        _ps = []
        if _blk == 'materials':
            for _o, _k in enumerate(_PART_FLUX):
                _ps.append(_p(_camp, _k, 'categorical', _cands(_k), order=_o,
                              basis='every recipe whose stack contains the part\'s %s flux (role_candidates)'
                                    % _PART_FLUX[_k]))
        else:
            # the task row's own ranges when it states them (search_bounds_json, arc srf step 2), else the pilot's
            _bounds = json.loads(_t_.get('search_bounds_json') or '{}') or \
                {k: [lo, hi, b] for k, (lo, hi, b) in _GEOM_BOUNDS.items()}
            _o = 0
            for _k in sorted(_bounds):
                _v = _bounds[_k]
                if isinstance(_v, dict):              # discrete: stated levels (e.g. wire diameters by gauge)
                    _ps.append(_p(_camp, _k, 'numerical-discrete', [float(x) for x in _v['levels']],
                                  unit=_v.get('unit', 'mm'), order=_o, basis=_v['basis']))
                else:
                    _lo, _hi, _b = _v
                    _ps.append(dict(_p(_camp, _k, 'numerical-continuous', low=_lo, high=_hi, unit='mm', order=_o,
                                       basis=_b), levels_json=_j([_lo, _hi])))
                _o += 1
            _pmax = _t_['pulse_max_ms']
            if 'pulse_on_ms' not in _bounds:         # a task may state its pulse levels (the crystal drive's stages)
                _ps.append(dict(_p(_camp, 'pulse_on_ms', 'numerical-continuous', low=_pmax / 2, high=_pmax, unit='ms',
                                   order=_o, basis='knob: half to all of the task pulse ceiling'),
                                levels_json=_j([_pmax / 2, _pmax])))
        for _o, (_k, _vals, _u, _b) in enumerate(_conds):
            if _vals[0] != _vals[1]:
                _ps.append(_p(_camp, _k, 'numerical-discrete', [float(v) for v in _vals], role='condition', unit=_u,
                              order=10 + _o, basis=_b))
        _n = 1
        for _q in _ps:
            if _q['role'] == 'design':
                _n *= len(json.loads(_q['values_json'])) if _q['kind'] != 'numerical-continuous' else 2
        if _blk == 'geometry' and json.loads(_t_.get('search_bounds_json') or '{}'):
            _title = ' x '.join(q['name'].rsplit(':', 1)[1] for q in _ps if q['role'] == 'design') + \
                ' at the reference recipes'
        SOLENOID_TASK_BLOCKS.append(_camp)
        SEED_MOTOR_CAMPAIGNS.append(dict(_c(_camp, '%s: %s' % (_t_['display_name'], _title),
                                            'motors.custom.campaign_solenoid_task:ADAPTER', _task_ref,
                                            'arc srf step 1; task row %s; simulated only' % _t_['name'], cap=_n),
                                         provenance_id='srf-1'))
        SEED_MOTOR_PARAMETERS += [dict(q, provenance_id='srf-1') for q in _ps]
        SEED_MOTOR_TARGETS.append(dict(_t(_camp, 'actuations_per_j', 'MAX', 0.0, 1000.0, '1/J',
                                          'nominal corner, 0 when it fails to pull in at the worst corner or '
                                          'overheats'), provenance_id='srf-1'))


# ---- arc srf step 4 (Dustin 2026-12-21: "the solenoid and lavet motor are the ones small enough they can operate at
# 3.5 volt and be small amps and run a clock effectively as a means to learn making custom motors using printed
# spools"): the Lavet clock stepper on a printed spool at 3.5 V (adapter lav-3, motors.custom.campaign_lavet; the M0
# lumped co-energy model, quasi-static, plus the mag-16 part-life gate, and from lav-3 the cited cell + no-microcontroller
# drive of motors.clock_power_data, with or without pre-drivers). 3 x 3 x 3 x 2^5 = 864 designs, 8 corners; the 3.5 V solenoid tick is its comparison.
LAV = 'exp:lavet-clock-3v5'
_LAV_SIC = 'SOLENOID_IMPULSE_CLOCK_PLAN.md section 3 (minute hand imbalance ~0.09 mN m, rough hand estimate)'
SEED_MOTOR_CAMPAIGNS.append(dict(_c(
    LAV, 'Lavet clock stepper at 3.5 V on a printed spool: wire x coil length x build x detent notch x pulse x stator '
         'x rotor', 'motors.custom.campaign_lavet:ADAPTER', {'base_design': 'clock-lavet-m0'},
    'arc srf step 4; the M0 lumped co-energy model (quasi-static, screening only); supply 3.5 V / 0.1 A and the 50 C '
    'PLA spool limit as sol-task:clock-minute-tick-3v5; simulated only', cap=864), provenance_id='srf-4'))


def _pc(name, lo, hi, unit, basis, order):
    return dict(_p(LAV, name, 'numerical-continuous', low=lo, high=hi, unit=unit, order=order, basis=basis),
                levels_json=_j([lo, hi]), provenance_id='srf-4')


SEED_MOTOR_PARAMETERS += [dict(q, provenance_id='srf-4') for q in (
    _p(LAV, 'wire_awg', 'numerical-discrete', [40, 42, 44], order=0,
       basis='knob: AWG 44 is the M0 coil (clock-lavet-m0 wire_awg); 40 / 42 carry more current at 3.5 V'),
    _p(LAV, 'pulse_ms', 'numerical-discrete', [7.8125, 15.625, 62.5], unit='ms', order=4,
       basis='cited: the pulse lengths the no-microcontroller drive gives crystal-exact, HC4060 stages Q9 / Q10 / Q12 '
             '(drv:lavet-hc-hbridge timing_json: 2^8, 2^9, 2^11 over 32768 s); the shortest pulse the rotor swings '
             'through needs the rotor-dynamics review (not built)'),
    _p(LAV, 'stator_material', 'categorical', ['opt-geopolymer-ferrite', 'opt-fired-ferrite-ceramic',
                                                    'opt-electrical-steel'], order=5,
       basis='the M0 cast stator, the M0b fired-ferrite product stator (mag-16: firing is the fatigue answer) and '
             'commercial Fe-Si sheet (MagneticMaterialOption rows); every one is judged by the part-life gate'),
    _p(LAV, 'rotor_material', 'categorical', ['opt-bonded-hexaferrite-geopolymer', 'opt-sintered-hexaferrite'],
       order=6, basis='the M0 cast rotor vs a commercial sintered hexaferrite (abundant Sr/Ba-Fe oxide)'),
    _p(LAV, 'driver', 'categorical', ['drv:lavet-hc-hbridge', 'drv:lavet-hc-hbridge-predriver'], order=7,
       basis='the two no-microcontroller drive rows (motors.clock_power_data): the plain BJT H-bridge, and the same '
             'bridge with a pre-driver per switch (four more transistors) so a lower-resistance coil can run'),
    _p(LAV, 'load_torque_nm', 'numerical-discrete', [5e-8, 1e-6], role='condition', unit='N m', order=10,
       basis='low: estimate from %s through the clock-train-m0 1800:1 rotor-to-minute ratio (30 rpm to 1/60 rpm), '
             'train friction ignored: 0.09e-3 / 1800 = 5e-8 N m; high: knob, the clock-train-m0 row\'s stated '
             'input_torque_nm 1e-6 (a seeded prior, about 20x the low)' % _LAV_SIC),
    _p(LAV, 'supply_v', 'numerical-discrete', [3.0, 3.4], role='condition', unit='V', order=11,
       basis='cited: the cell row cell:er14505-bobbin closed-circuit voltage "3.4 to 3.0V (temperature and load '
             'dependent)" (Ultralife UHE-ER14505-X); the coil sees it less the bridge drop'),
    _p(LAV, 'ambient_c', 'numerical-discrete', [20.0, 40.0], role='condition', unit='C', order=12,
       basis='the clock ambient range (sic-2 corners), as the solenoid clock tasks'))] + [
    _pc('coil_traverse_mm', 6.0, 12.0, 'mm', 'knob: printed spool length along the core', 1),
    _pc('coil_build_mm', 1.0, 3.0, 'mm', 'knob: winding depth on the spool (M0 states a 12 mm2 window)', 2),
    _pc('gap_asym_mm', 0.2, 0.6, 'mm', 'knob: the detent-notch gap step either side of the M0 0.4 mm', 3)]
SEED_MOTOR_TARGETS.append(dict(_t(LAV, 'steps_per_j', 'MAX', 0.0, 1e4, '1/J',
                                  'worst corner, 0 when any pulse misses or the winding overheats'),
                               provenance_id='srf-4'))
