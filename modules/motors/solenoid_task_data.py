"""
@module motors.solenoid_task_data
arc srf (Dustin 2026-12-20): the solenoid TASKS the parameter search optimises to. Two tasks run through the same
search (reusable-geometry rule): the latch pilot (the conditions the sol-1 campaign used) and the impulse-clock minute
tick (arc sic). Pure data, no imports: experiment_optimization reads it to seed the task campaigns.

-1 = nobody has stated it (no gate, never a guess). Every value's basis is in basis_json; an estimate carries
based_on with the seven keys of tolerancing.custom.estimate_basis.
"""
import json

PROV = 'srf-1'
REF_GEOMETRY = 'latch-12v-6mm-r2'           # materialsScience.solenoid_geometry.DESIGNS: the reference the search widens
REF_RECIPES = dict(plunger='solid-low-carbon-as-drawn', pole='solid-low-carbon-as-drawn',
                   housing='solid-low-carbon-as-drawn', plate='solid-low-carbon-as-drawn')


def _ref(pulse_on_ms):
    return json.dumps(dict(geometry_base=REF_GEOMETRY, plunger_r_mm=3.0, window_depth_mm=5.2, coil_len_mm=18.0,
                           wire_d_mm=0.2, process='smooth-contact-wound', recipes=REF_RECIPES, spring_N_m=20.0,
                           preload_N=0.05, pulse_on_ms=pulse_on_ms), sort_keys=True)


_SOL1 = 'cited from the sol-1 campaign (experiment_optimization.motor_campaign_seed exp:solenoid-latch-pilot + ' \
        'motors.custom.campaign_solenoid FIXED)'
_SIC = 'SOLENOID_IMPULSE_CLOCK_PLAN.md section 3 (rough hand estimates 2026-12-07, NOT simulated)'

SEED_SOLENOID_TASKS = [
    dict(name='sol-task:latch-pilot', display_name='Latch pilot: 6 mm pull at 1 Hz, 12 V',
         application='small door / cabinet latch pull (the sol-1 pilot conditions, a demo task, not a product)',
         stroke_mm=6.0, load_low_n=0.0, load_high_n=0.02, return_force_min_n=0.05, actuation_period_s=1.0,
         pulse_max_ms=100.0, supply_v=12.0, supply_sag_frac=0.10, supply_i_max_a=2.0, life_actuations=-1.0,
         ambient_low_c=25.0, ambient_high_c=40.0, envelope_r_mm=11.0, envelope_len_mm=-1.0, orientation='',
         insulation_limit_c=155.0, family_ref='', reference_design_json=_ref(100.0),
         objectives_json=json.dumps(['pull in at every corner', 'max actuations per joule (worst corner)',
                                     'min winding hot spot', 'localizability shown beside performance']),
         basis_json=json.dumps({
             'stroke_mm': 'cited: ' + _SOL1, 'load': 'cited: ' + _SOL1 + ' (condition load_N 0 / 0.02 N)',
             'return_force_min_n': 'knob: the rev-2 spring preload 0.05 N (solenoid_geometry latch-12v-6mm-r2 '
                                   'sources.spring, ASSUMED there)',
             'drive': 'cited: ' + _SOL1 + ' (12 V, -10 % sag, 2 A switch, long pulse 100 ms per 1 s)',
             'ambient': 'cited: ' + _SOL1, 'envelope_r_mm': 'cited: ' + _SOL1,
             'insulation_limit_c': 'knob: enamel class F, as sol-1 (the enamel grade is not measured)',
             'life_actuations': 'not stated for the pilot', 'envelope_len_mm': 'not stated',
             'orientation': 'not stated'}, sort_keys=True),
         search_bounds_json='{}', is_prior=True, provenance_id=PROV,
         notes='Reproduces the conditions of the 16-point sol-1 pilot so the widened search can be compared with it.'),
    dict(name='sol-task:clock-minute-tick', display_name='Impulse clock: one 6 mm tick per minute',
         application='minute-impulse slave clock (arc sic): the plunger drives a pawl one tooth of a 60-tooth '
                     'ratchet wheel per minute, into a positive overrun lock',
         stroke_mm=6.0, load_low_n=0.0019, load_high_n=0.02, return_force_min_n=-1.0, actuation_period_s=60.0,
         pulse_max_ms=26.0, supply_v=12.0, supply_sag_frac=0.10, supply_i_max_a=2.0, life_actuations=525600.0,
         ambient_low_c=20.0, ambient_high_c=40.0, envelope_r_mm=-1.0, envelope_len_mm=-1.0, orientation='',
         insulation_limit_c=155.0, family_ref='', reference_design_json=_ref(26.0),
         objectives_json=json.dumps(['advance at every corner with margin at the LOWEST drive energy (impact, wear '
                                     'and heat fall together)', 'life >= 1 week continuous (hard pass bar), target '
                                     '1 year', 'localizability shown beside performance']),
         basis_json=json.dumps({
             'stroke_mm': 'cited: %s (ratchet pitch ~ stroke 6 mm less ~1 mm pickup)' % _SIC,
             'load_low_n': {'basis': 'estimate', 'based_on': {
                 'document': _SIC, 'where': 'section 3, minute hand imbalance and ratchet wheel rows',
                 'source': '', 'assumptions': 'hand imbalance 0.09 mN m carried by the pawl at the ~48 mm ratchet '
                                              'radius: 0.09e-3 / 0.048 = 1.9 mN; pawl and click friction ignored',
                 'why_estimate': 'the pawl / wheel / click model (sic-2) does not exist yet',
                 'replace_with': 'the sic-2 per-tick model (pawl, wheel and click spring over the corners)',
                 'statement': 'about 1.9 mN from the hand imbalance alone; the true pawl load is higher'}},
             'load_high_n': 'knob: 0.02 N, the latch pilot upper load, about 10x the hand-imbalance estimate, held '
                            'until sic-2 gives the click spring and friction',
             'return_force_min_n': 'not stated: the pawl and click-spring return need sic-2',
             'actuation_period_s': 'cited: %s (one pulse per minute)' % _SIC,
             'pulse_max_ms': 'knob: 26 ms, the pulse %s assumes for its 0.04 %% duty' % _SIC,
             'supply': 'knob: 12 V, -10 %% sag, 2 A as the pilot; %s says choose the lowest voltage that still '
                       'advances with margin (sic-2)' % _SIC,
             'life_actuations': 'cited: %s (525 600 strokes per year); hard pass bar >= 1 week = 10 080 '
                                '(long-term limits rule)' % _SIC,
             'ambient': 'cited: SOLENOID_IMPULSE_CLOCK_PLAN.md sic-2 (20-40 C corners)',
             'insulation_limit_c': 'knob: enamel class F, as the pilot',
             'envelope': 'not stated', 'orientation': 'not stated'}, sort_keys=True),
         search_bounds_json='{}', is_prior=True, provenance_id=PROV,
         notes='The second task through the same search. Its load and return are rough until sic-2.'),
]

# arc srf step 2 (Dustin 2026-12-21: "making this especially small so that it can be used as a 3.5V powered engine
# directly for a clock"): the minute tick at 3.5 V, searched small, with coil length and wire diameter as design
# parameters. No envelope is stated: every result reports its housing radius and length, so the size against
# energy-per-tick frontier is read from the run, not pre-judged.
_CLOCK = SEED_SOLENOID_TASKS[1]
_WIRE_AWG = {40: 0.0799, 38: 0.1007, 36: 0.1270, 34: 0.1601}   # motors.custom.motor_winding.AWG_DIAMETER_MM
SEED_SOLENOID_TASKS.append(dict(
    _CLOCK, name='sol-task:clock-minute-tick-3v5',
    display_name='Impulse clock: one 6 mm tick per minute, 3.5 V direct at small current, printed spool, searched small',
    supply_v=3.5, supply_i_max_a=0.1, insulation_limit_c=50.0, family_ref='mfam-mpsrs',
    reference_design_json=_ref(26.0),
    basis_json=json.dumps(dict(json.loads(_CLOCK['basis_json']), **{
        'supply': 'knob: 3.5 V nominal at "small amps" (Dustin 2026-12-21: "a 3.5V powered engine directly for a '
                  'clock", "operate at 3.5 volt and be small amps"); -10 % sag as the other tasks (the source is not '
                  'named); 0.1 A ceiling, a knob five times the M0 Lavet coil current (clock-lavet-m0 coil_amps '
                  '0.02): every result reports its peak current, so a lower ceiling is read from the run',
        'insulation_limit_c': 'cited: 50 C, the MPSRS family winding limit (motors.custom.motor_families '
                              'mfam-mpsrs: printed PLA formers hold shape to about 50 C)',
        'process': 'Dustin 2026-12-21: "a means to learn making custom motors using printed spools": a printed PLA '
                   'spool (hence the 50 C limit) wound in contact without a groove (winding_process '
                   'smooth-contact-wound). The printed groove (fdm-voron-0.2-grooved) needs the wire OD to span '
                   'GROOVE_MIN_LAYERS 0.2 mm layers, which AWG 34 and finer do not (gate probe 2026-12-21); '
                   'a finer-layer or resin groove is the route to a grooved fine-wire spool',
        'envelope': 'not stated: searched small; each result reports housing radius and length',
        'search_bounds': 'knob: plunger 1-3 mm and window 1.5-4 mm reach down to a 5.3 mm housing radius in the '
                         'gate probe (2026-12-21); coil 8-18 mm; wire AWG 40-34 (thicker draws far over 0.1 A at '
                         '3.5 V); pulse half to all of the 26 ms ceiling'}), sort_keys=True),
    search_bounds_json=json.dumps({
        'plunger_r_mm': [1.0, 3.0, 'knob: small plungers, down to a 5.3 mm housing radius'],
        'window_depth_mm': [1.5, 4.0, 'knob: shallow to medium windows'],
        'coil_len_mm': [8.0, 18.0, 'knob: 8 mm (just over the 6 mm stroke) to the 18 mm reference'],
        'wire_d_mm': {'levels': [_WIRE_AWG[k] for k in (40, 38, 36, 34)],
                      'basis': 'AWG 40 / 38 / 36 / 34 bare diameters (motors.custom.motor_winding.AWG_DIAMETER_MM); '
                               'thicker wire draws far over the 0.1 A ceiling at 3.5 V; the M0 Lavet uses AWG 44'}}, sort_keys=True),
    notes='The clock tick at 3.5 V direct drive, searched small (arc srf step 2). Load and return are rough until '
          'sic-2, as the 12 V clock task.'))

# arc srf step 3 (Dustin 2026-12-22, "sure" to a short-stroke lever version): the 3.5 V tick through a 4:1 lever. The
# 64-design direct search (2026-12-22) failed everywhere: at a 6 mm start gap the best design pulled 0.0038 N against
# 0.070 N. A lever trades stroke for force: the plunger moves 6 / 4 = 1.5 mm and carries 4x the tick load. Lever
# friction and mass are ignored (stated). The return-spring preload is a knob, lowered from the latch's 0.05 N.
_C35 = SEED_SOLENOID_TASKS[2]
_LEVER = 4.0
SEED_SOLENOID_TASKS.append(dict(
    _C35, name='sol-task:clock-minute-tick-3v5-lever4',
    display_name='Impulse clock: 6 mm tick through a 4:1 lever (1.5 mm plunger stroke), 3.5 V direct at small '
                 'current, printed spool',
    stroke_mm=6.0 / _LEVER, load_low_n=_C35['load_low_n'] * _LEVER, load_high_n=_C35['load_high_n'] * _LEVER,
    reference_design_json=json.dumps(dict(json.loads(_ref(26.0)), preload_N=0.005), sort_keys=True),
    basis_json=json.dumps(dict(json.loads(_C35['basis_json']), **{
        'stroke_mm': 'derived: the 6 mm tick (as sol-task:clock-minute-tick) through a 4:1 lever: 1.5 mm at the '
                     'plunger. Lever ratio a knob: the probe of 2:1 / 3:1 / 4:1 (2026-12-22) found 4:1 strongest',
        'load_low_n': 'derived: the clock tick low load (1.9 mN estimate, see sol-task:clock-minute-tick) x 4 at the '
                      'plunger; lever friction and lever mass ignored',
        'load_high_n': 'derived: the 0.02 N knob of the clock tick x 4 at the plunger; lever friction ignored',
        'preload_n': 'knob: 0.005 N return preload, a tenth of the latch\'s ASSUMED 0.05 N; the true pawl / click '
                     'return force needs sic-2',
        'search_bounds': 'knob: around the probe\'s strongest point (plunger 3 mm, window 4 mm, coil 18 mm, AWG '
                         '34-36)'}), sort_keys=True),
    search_bounds_json=json.dumps({
        'plunger_r_mm': [2.0, 3.0, 'knob: the thick plungers the direct search and the lever probe favoured'],
        'window_depth_mm': [2.5, 4.0, 'knob: medium windows'],
        'coil_len_mm': [12.0, 18.0, 'knob: the longer coils (the 18 mm coil pulled 2.3x the 8 mm one in the probe)'],
        'wire_d_mm': {'levels': [_WIRE_AWG[k] for k in (36, 34)],
                      'basis': 'AWG 36 / 34: the two gauges that pulled most in the direct search inside 0.1 A'}},
        sort_keys=True),
    notes='The direct 3.5 V tick (sol-task:clock-minute-tick-3v5) failed at every design; this is the lever '
          'variant. Load and return are rough until sic-2.'))


# arc cjg (Dustin 2026-12-22: "how long they would last using the 3.5 volt batteries directly", "normal electronics
# without needing a microcontroller"): the lever tick on the cited cell through the no-microcontroller drive. The supply
# corners are the cell's stated closed-circuit range (3.0 to 3.4 V) instead of the 3.5 V knob and its 10 % sag; the coil
# sees them less the switch drop; the pulse levels are the crystal drive's counter stages.
for _t in SEED_SOLENOID_TASKS:
    _t.setdefault('cell_ref', '')
    _t.setdefault('driver_ref', '')
_L4 = SEED_SOLENOID_TASKS[3]
SEED_SOLENOID_TASKS.append(dict(
    _L4, name='sol-task:clock-minute-tick-cell-lever4',
    display_name='Impulse clock: 6 mm tick through a 4:1 lever, one 3.6 V lithium AA through a no-microcontroller '
                 'drive, printed spool',
    supply_v=3.4, supply_sag_frac=round(1 - 3.0 / 3.4, 6), pulse_max_ms=62.5, cell_ref='cell:er14505-bobbin',
    driver_ref='drv:solenoid-hc-lowside-predriver',
    reference_design_json=json.dumps(dict(json.loads(_L4['reference_design_json']), pulse_on_ms=62.5),
                                     sort_keys=True),
    basis_json=json.dumps(dict(json.loads(_L4['basis_json']), **{
        'supply': 'cited: the cell row cell:er14505-bobbin, closed-circuit voltage "3.4 to 3.0V (temperature and '
                  'load dependent)" (Ultralife UHE-ER14505-X): supply_v 3.4 and sag 1 - 3.0 / 3.4; the coil sees it '
                  'less the switch drop of drv:solenoid-hc-lowside-predriver (cited VCE(sat)); 0.1 A ceiling kept '
                  'as a knob beside the cell\'s pulse rating',
        'pulse_max_ms': 'cited: the longest crystal-exact pulse of the drive, HC4060 Q12 (2^11 / 32768 s = 62.5 ms)',
        'cell_ref / driver_ref': 'the rows the battery life and the drive gates read (motors.clock_power_data)'}),
        sort_keys=True),
    search_bounds_json=json.dumps(dict(json.loads(_L4['search_bounds_json']), pulse_on_ms={
        'levels': [15.625, 62.5], 'unit': 'ms',
        'basis': 'cited: the drive\'s crystal-exact pulses, HC4060 Q10 and Q12 (drv:solenoid-hc-lowside timing_json)'}),
        sort_keys=True),
    notes='The lever tick on the real cell and drive (arc cjg). Load and return are rough until sic-2.'))
