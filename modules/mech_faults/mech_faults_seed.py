"""
@module mech_faults.mech_faults_seed

Seed rows of mech_faults (arc mfd): the fault rules (data: subject, detector over an existing analysis, failure mode,
operating variable, observable, detection, guards, revisions, consequence) and the analyses with one-node solutions.
"""
import json

from polariNoCode import graph_builder as gb

from mech_faults.objects.faults._shared import PROV


def _j(x):
    return json.dumps(x, sort_keys=True)


_FW = ('watchdog', 'timeout-fsm')   # firmwarefaults Technique rows: a hung controller detects nothing


def _r(slug, display, subject, detector, mode, var, unit, observable, sensing, guards, revisions, consequence,
       evaluated_by, applies=(), firmware=_FW, basis=''):
    return dict(name='mfd-rule:' + slug, display_name=display, subject_kind=subject, applies_to_json=_j(list(applies)),
                detector=detector, failure_mode_ref=mode, condition_var=var, condition_unit=unit, observable=observable,
                detection_json=_j(list(sensing)), firmware_techniques_json=_j(list(firmware)),
                guard_kinds_json=_j(['guard-kind:' + g for g in guards]), revision_kinds_json=_j(list(revisions)),
                consequence=consequence, evaluated_by=evaluated_by, basis_note=basis, is_prior=True, provenance_id=PROV,
                notes='Dustin 2026-12-11: derive faults and their conditions from mechanical schematics')


_SCREWS = ('lead-screw', 'ball-screw')
SEED_FAULT_RULES = [
    _r('drive-stall', 'Drive stalls under the load', 'drivetrain', 'drivetrain-stall', 'fm-mech-stall', 'axis force',
       'N', 'commanded motion with no motion; current at its limit', ('encoder', 'current-sense', 'home-check'),
       ('motor-current-limit', 'friction-slip-clutch', 'ball-detent-torque-limiter'),
       ('change-ratio', 'swap-motor', 'reduce-duty'), 'damage-work', 'mech-axis-drivetrain-check'),
    _r('drive-speed', 'Drive stalls above a speed', 'drivetrain', 'drivetrain-speed', 'fm-mech-stall', 'axis speed',
       'mm/s', 'stall partway through a fast move', ('encoder', 'home-check'), ('motor-current-limit',),
       ('change-ratio', 'swap-motor', 'reduce-duty'), 'damage-work', 'mech-axis-drivetrain-check',
       basis='the duty speed is the latest simulated move\'s commanded speed'),
    _r('drive-falls', 'Vertical load falls when unpowered', 'drivetrain', 'drivetrain-fall', 'fm-mech-back-drive',
       'motor power', '', 'axis drops on power loss, e-stop or driver fault', ('encoder', 'limit-switch'),
       ('hard-stop',), ('add-brake', 'add-counterweight', 'self-locking-drive'), 'injury', 'mech-axis-drivetrain-check',
       firmware=()),
    _r('lost-steps', 'Stepper loses steps in the move', 'network-sim', 'sim-lost-steps', 'fm-mech-lost-steps',
       'following error', 'full steps', 'position wrong after the move, silently on open loop',
       ('encoder', 'home-check'), (), ('reduce-duty', 'change-ratio', 'swap-motor'), 'damage-work',
       'mech-network-simulate'),
    _r('ringing', 'Load rings after the move', 'network-sim', 'sim-ringing', 'fm-mech-resonance',
       'residual vibration', 'mm', 'vibration and noise after moves; marks on the work', ('accelerometer', 'encoder'),
       (), ('add-damper', 'stiffen-member', 'reduce-duty'), 'degrades', 'mech-network-simulate', firmware=()),
    _r('screw-whirl', 'Screw whirls', 'network-element', 'screw-whirl', 'fm-mech-whirl', 'screw speed', 'rpm',
       'vibration rising with speed', ('accelerometer',), (), ('reduce-duty', 'add-support', 'shorten-span',
                                                              'state-missing-value'),
       'damage-machine', 'mech-screw-axis-check', applies=_SCREWS, firmware=()),
    _r('screw-buckling', 'Screw buckles in compression', 'network-element', 'screw-buckling', 'fm-mech-buckling',
       'axial load', 'N', 'bow, sudden collapse', ('load-cell', 'current-sense'),
       ('motor-current-limit', 'shear-pin'), ('add-support', 'shorten-span', 'state-missing-value'), 'damage-machine',
       'mech-screw-axis-check', applies=_SCREWS),
    _r('screw-nut-wear', 'Screw nut wears out', 'network-element', 'screw-nut-wear', 'fm-archard-wear', 'nut PV',
       'MPa*m/s', 'backlash grows', ('encoder', 'home-check'), (), ('swap-part', 'reduce-duty', 'state-missing-value'),
       'degrades', 'mech-screw-axis-check', applies=_SCREWS, firmware=()),
    _r('guard-misses', 'A guard does not do its job', 'guard', 'guard', 'fm-mech-guard-misses', 'guard trip',
       '', 'damage behind a guard that did not trip, or nuisance trips', ('guard-channel',), (),
       ('add-guard', 'state-missing-value'), 'damage-machine', 'mpr-guard-check'),
    _r('path-order', 'Guards on a path trip in an uncertain order', 'load-path', 'guard-path', 'fm-mech-guard-misses',
       'trip order', '', 'the wrong guard trips first (a part lost where a reset would do)', ('guard-channel',), (),
       ('add-guard', 'state-missing-value'), 'damage-machine', 'mpr-path-check'),
]
# the press family (mfd-4): one rule per group of mpress-check checks (applies_to_json = the check keys)
_PRESS = (
    ('over-pressure', 'Press over-pressure', ['relief', 'gauge'], 'fm-mech-over-pressure', 'system pressure', 'bar',
     'gauge past the set point; relief venting', ('pressure-sensor',), ('relief-valve', 'burst-disc'),
     ('add-guard', 'state-missing-value'), 'injury'),
    ('cylinder-overload', 'Press cylinders over their rating', ['cylinders'], 'fm-mech-overload', 'system pressure',
     'bar', 'cylinder seals weep, rods score', ('pressure-sensor',), ('relief-valve',), ('swap-part',), 'damage-machine'),
    ('hose-burst', 'Press hose burst', ['hose'], 'fm-mech-hose-burst', 'hose working pressure', 'bar',
     'oil spray, sudden pressure loss', ('pressure-sensor',), ('relief-valve',), ('swap-part', 'state-missing-value'),
     'injury'),
    ('hand-force', 'Press handle force beyond a person', ['hand_force'], 'fm-mech-operator-overexertion',
     'handle force', 'N', 'strain, unfinished cycles', (), (), ('swap-part', 'change-ratio', 'reduce-duty'), 'injury'),
    ('hand-strokes', 'Press needs too many hand strokes', ['hand_strokes'], 'fm-mech-operator-overexertion',
     'strokes per cycle', 'strokes', 'slow, skipped or unfinished cycles', (), (), ('swap-part', 'reduce-duty'),
     'degrades'),
    ('reservoir', 'Press pump runs out of oil', ['reservoir'], 'fm-mech-stall', 'oil moved', 'cm3',
     'pump strokes with no pressure rise', ('pressure-sensor', 'stroke-sensor'), (), ('swap-part',), 'stops-machine'),
    ('pump-duty', 'Electric pump overheats', ['pump_duty'], 'fm-mech-overheat', 'duty cycle', '',
     'pump and oil hot, motor trips', ('temperature',), ('thermal-cutout', 'motor-current-limit'),
     ('state-missing-value', 'swap-part'), 'stops-machine'),
    ('oil-thermal', 'Held pressure drifts with oil temperature', ['oil_thermal'], 'fm-mech-pressure-decay',
     'oil temperature change', 'K', 'pressure trend over the hold', ('pressure-sensor', 'temperature'),
     ('relief-valve',), ('state-missing-value',), 'damage-work'),
    ('frame-strength', 'Press frame overload', ['rods', 'crosshead'], 'fm-mech-overload', 'frame stress / deflection',
     'MPa / mm', 'permanent set, platens out of parallel', ('load-cell',), ('relief-valve',),
     ('stiffen-member', 'change-material'), 'damage-machine'),
    ('frame-fatigue', 'Press frame fatigue', ['rod_fatigue', 'crosshead_fatigue'], 'fm-subcritical-crack-growth',
     'stress range per cycle', 'MPa', 'cracks at threads or holes', (), (), ('stiffen-member', 'state-missing-value'),
     'damage-machine'),
    ('insulation', 'Platen insulation overheats or crushes', ['insulation_temp', 'insulation_strength'],
     'fm-mech-overheat', 'board temperature / stress', 'C / MPa', 'board discolours, platen sinks', ('temperature',),
     ('thermal-cutout',), ('change-material',), 'damage-machine'),
    ('hydraulic-heat', 'Hydraulics heated by the platens', ['hydraulic_side_temp'], 'fm-mech-overheat',
     'cylinder-side temperature', 'C', 'seals weep, oil thins', ('temperature',), ('thermal-cutout',),
     ('add-support', 'state-missing-value'), 'damage-machine'),
    ('platen-tilt', 'Press platen tilts', ['eccentric_load'], 'fm-mech-platen-tilt', 'off-centre moment', 'kN*m',
     'thickness wedge across the panel', ('stroke-sensor',), (), ('add-support', 'state-missing-value'),
     'damage-machine'),
    ('over-closure', 'Press over-closes', ['over_closure'], 'fm-mech-over-closure', 'platen gap', 'mm',
     'panel thinner than set; platens touch', ('stroke-sensor', 'limit-switch'), ('hard-stop', 'crush-fuse'),
     ('add-guard',), 'damage-machine'),
    ('steam-blow', 'Panel blows at opening', ['steam'], 'fm-mech-steam-blow', 'degas and opening time', 's',
     'blisters, delamination, a bang', ('pressure-sensor', 'stroke-sensor'), (), ('reduce-duty',
                                                                                  'state-missing-value'), 'injury'),
)
SEED_FAULT_RULES += [
    _r('press-' + s, disp, 'press-design', 'press-check', mode, var, unit, obs, sens, guards, revs, cons,
       'mpress-check', applies=keys, firmware=())
    for s, disp, keys, mode, var, unit, obs, sens, guards, revs, cons in _PRESS]

# arc tsc (tsc-2): the temperature windows of a thermal schematic, graded by tsc-solve at both ambient ends; the
# window's own consequence wins over the rule's (a fan degrades, a cell charged out of its window is damaged)
SEED_FAULT_RULES += [
    _r('thermal-above', 'Runs above its temperature window', 'thermal-schematic', 'thermal-window', 'fm-mech-overheat',
       'node temperature', 'C', 'temperature past the window\'s top; derating, softening, trips', ('temperature',),
       ('thermal-cutout',), ('add-cooling', 'reduce-duty', 'change-material', 'state-missing-value'),
       'damage-machine', 'tsc-solve', applies=('above',), firmware=('watchdog',)),
    _r('thermal-below', 'Used below its temperature window', 'thermal-schematic', 'thermal-window',
       'fm-mech-under-temperature', 'node temperature', 'C', 'temperature under the window\'s bottom (a cell charged '
       'cold plates lithium)', ('temperature',), (), ('add-heater', 'state-missing-value'), 'damage-machine',
       'tsc-solve', applies=('below',), firmware=('watchdog',)),
    _r('thermal-fit', 'Running fit closed by thermal expansion', 'thermal-schematic', 'thermal-window',
       'fm-mech-thermal-fit-closure', 'fit closure', 'mm', 'friction and drive current rising as it warms; seizure',
       ('current-sense', 'temperature'), ('motor-current-limit',), ('change-clearance', 'change-material',
                                                                   'add-cooling'), 'damage-machine', 'tsc-solve',
       applies=('fit',), firmware=()),
]

_A = (
    ('mfd-derive', 'derive', {'network': 'MechNetwork name', 'machine': 'machine with MechFaultGuard rows',
                              'press': 'MechPressDesign name', 'thermal': 'ThermalSchematic name',
                              'write': 'yes | no'},
     'The potential faults of a mechanical network (and / or a machine\'s guards), each with the condition under '
     'which it happens, its margin at the stated duty and its consequence class, ranked; a new run each time.'),
    ('mfd-derive-all', 'derive_all', {'write': 'yes | no'}, 'Fault derivation for every network and guarded machine.'),
    ('mfd-rank', 'rank', {'derivation': 'MechFaultDerivation name', 'view': 'margin | rpn'},
     'A run\'s candidates worst first: by status, consequence and margin, or by stated FMEA scores (RPN view).'),
)
SEED_MFD_ANALYSES = [dict(name=n, domain='mech_faults', callable_ref='mech_faults.custom.fault_derivation:' + fn,
                          description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='arc mfd') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('mfd-', 'mfd-run-', 1)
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


SEED_MFD_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]
# tsc-2 added the `thermal` input to mfd-derive: a DB seeded before it follows the code on boot
for _row_ in SEED_MFD_ANALYSES:
    _row_['_converge'] = ('params_json', 'description')
for _row_ in SEED_MFD_SOLUTIONS:
    _row_['_converge'] = ('definition', 'contract_json')


def _pairs():
    from mech_faults.mech_faults_basis import MechFaultCandidate, MechFaultDerivation, MechFaultRule, MechFaultScore
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [('MechFaultRule', MechFaultRule, SEED_FAULT_RULES),
            ('MechFaultDerivation', MechFaultDerivation, []), ('MechFaultCandidate', MechFaultCandidate, []),
            ('MechFaultScore', MechFaultScore, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_MFD_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_MFD_SOLUTIONS)]


MECH_FAULTS_SEED_PAIRS = _pairs()
