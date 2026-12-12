"""
@module mech_faults.mech_faults_selftest

arc mfd (mfd-1): faults derived from a stand-in mechanical schematic through the existing checks - a vertical screw
axis whose drivetrain, simulated move, screw element and guards each raise their faults with the CONDITION under which
they happen; unknown is never a pass; ranking by status, consequence and margin; RPN only from stated scores.
"""
import json
import sys
import types

from mech_faults.custom import fault_derivation as F
from mech_faults.mech_faults_seed import SEED_FAULT_RULES, SEED_MFD_ANALYSES
from mech_faults.objects.faults._shared import CONSEQUENCES, REVISION_KINDS, SENSING, SUBJECT_KINDS

passed = total = 0


def check(label, cond, extra=''):
    global passed, total
    total += 1
    passed += bool(cond)
    print('  [%s] %s %s' % ('PASS' if cond else 'FAIL', label, '' if cond else extra))


R = types.SimpleNamespace
N = 'net-z'
_DT = {}
_SCREW = {}


def _isolate():
    import mech.custom.mech_drivetrain as d
    d.drivetrain_check = lambda manager, drivetrain='': json.loads(json.dumps(_DT['answer']))
    import mech_screw.custom.screw_checks as s
    s.screw_axis_check = lambda manager=None, **kw: dict(ok=True, checks=json.loads(json.dumps(_SCREW['checks'])))


def _dt(raw=120.0, usable=80.0, need=90.0, vmax=300.0, vertical=True, notes=('vertical and back-drivable: the load '
                                                                             'FALLS when the motor is unpowered',)):
    _DT['answer'] = {'ok': True, 'verdict': 'works', 'gaps': [], 'errors': [], 'low_speed_force_n': raw,
                     'low_speed_force_usable_n': usable, 'load': {'force_needed_n': need, 'vertical': vertical},
                     'max_speed_meeting_load_mm_s': vmax, 'notes': list(notes),
                     'knobs': {'MECH_STEPPER_TORQUE_MARGIN': 1.5}}


def _manager(sim=None, screw_params=None, guards=()):
    rules = {i: R(**r) for i, r in enumerate(SEED_FAULT_RULES)}
    t = {'MechFaultRule': rules,
         'MechNetwork': {1: R(name=N, source_class='MechAxisDriveTrain', source_ref='dt-z')},
         'MechNetworkElement': {1: R(name=N + '/e:z:tf', network_ref=N, kind_ref='mech-el:lead-screw',
                                     params_json=json.dumps(screw_params or {})),
                                2: R(name=N + '/e:z:m', network_ref=N, kind_ref='mech-el:mass', params_json='{}')},
         'MechNetworkSimRun': {} if sim is None else {1: sim},
         'MechFaultGuard': {i: g for i, g in enumerate(guards)},
         'MechFaultDerivation': {}, 'MechFaultCandidate': {}, 'MechFaultScore': {}}
    return R(objectTables=t)


def _sim(verdict, err=1.2, lim=2.0, speed=200.0):
    return R(name='mech-sim:z', network_ref=N, verdict=verdict, label='50 mm', gaps_json='[]',
             move_json=json.dumps({'speed_mm_s': speed}),
             summary_json=json.dumps({'max_following_error_full_steps': err, 'lost_sync_above_full_steps': lim,
                                      'ringing_pp_mm': 0.04, 'settle_tolerance_mm': 0.01,
                                      'motors': [{'own_frequency_hz': 61.3}]}))


def _guard(name, path, lo, hi, state='armed', machine='press-z'):
    return R(name=name, machine=machine, kind_ref='guard-kind:motor-current-limit', load_path=path, fault='stall',
             unit='N', trip_low=lo, trip_high=hi, trip_source='test', path_factor=0.0, normal_max=50.0, margin=1.2,
             protected_member='screw', protected_capacity=900.0, event_energy_J=0.0, stroke_mm=0.0,
             detection='contact', coded_resistance_ohm=0.0, in_enable_loop=True, detection_note='', unit_ref='',
             state=state)


def _by(res, rule, subject=None):
    return [c for c in res['candidates'] if c['rule_ref'] == 'mfd-rule:' + rule
            and (subject is None or c['subject_ref'] == subject)]


def main():
    print('\nmech fault derivation (mfd-1)\n')
    _isolate()
    # --- the seed is consistent with the rows it names
    from composition.objects.failure_modes._shared import SEED_FAILURE_MODES
    modes = {m['name'] for m in SEED_FAILURE_MODES}
    check('every rule raises a catalogued failure mode', all(r['failure_mode_ref'] in modes for r in SEED_FAULT_RULES),
          str([r['failure_mode_ref'] for r in SEED_FAULT_RULES if r['failure_mode_ref'] not in modes]))
    check('every rule has a detector', all(r['detector'] in F.DETECTORS for r in SEED_FAULT_RULES))
    from mech_protection.mech_protection_seed import SEED_GUARD_KINDS
    kinds = {k['name'] for k in SEED_GUARD_KINDS}
    check('guards named by rules are seeded guard kinds',
          all(set(json.loads(r['guard_kinds_json'])) <= kinds for r in SEED_FAULT_RULES))
    from firmwarefaults.custom.taxonomy import SEED_TECHNIQUES
    tech = {t['name'] if isinstance(t, dict) else t.name for t in SEED_TECHNIQUES}
    check('firmware techniques are firmwarefaults rows',
          all(set(json.loads(r['firmware_techniques_json'])) <= tech for r in SEED_FAULT_RULES), str(sorted(tech)))
    check('vocabularies hold', all(r['subject_kind'] in SUBJECT_KINDS and r['consequence'] in CONSEQUENCES
                                   and set(json.loads(r['revision_kinds_json'])) <= set(REVISION_KINDS)
                                   and set(json.loads(r['detection_json'])) <= set(SENSING) for r in SEED_FAULT_RULES))
    check('analyses point at real functions', all(hasattr(F, a['callable_ref'].split(':')[1]) for a in SEED_MFD_ANALYSES))

    # --- a vertical screw axis, no simulated move yet, screw with no length stated
    _dt()
    m = _manager()
    r = F.derive(m, network=N, write='no')
    check('derivation runs', r['ok'] and r['derivation'] == 'mfd-run:%s:1' % N, str(r)[:300])
    st = _by(r, 'drive-stall')[0]
    check('stall: near when inside the torque margin, with the force threshold stated',
          st['status'] == 'near' and '120.0 N' in st['condition'] and abs(st['margin'] - 120 / 90.0) < 1e-9, str(st))
    fall = _by(r, 'drive-falls')[0]
    check('vertical back-drivable axis: the load falls unpowered (occurs, injury)',
          fall['status'] == 'occurs' and fall['consequence'] == 'injury')
    check('ranked first: occurs + injury', r['candidates'][0]['rule_ref'] == 'mfd-rule:drive-falls')
    sp = _by(r, 'drive-speed')[0]
    check('speed: threshold known, no duty -> unknown (never a pass)', sp['status'] == 'unknown' and
          '300 mm/s' in sp['condition'])
    ls = _by(r, 'lost-steps')[0]
    check('no simulated move: lost steps unknown with the step named', ls['status'] == 'unknown')
    sw = _by(r, 'screw-whirl')
    check('screw rules apply only to screw elements', len(sw) == 1 and sw[0]['subject_ref'].endswith(':tf'))
    b = F._build(m, network=N)
    gw = next(c for c in b['candidates'] if c['rule_ref'] == 'mfd-rule:screw-whirl')
    check('screw with no length: whirl unknown, the missing value named', gw['status'] == 'unknown'
          and 'length_mm' in ' '.join(gw['gaps']), str(gw['gaps']))

    # --- after a simulated move that loses steps, and a stated screw
    _SCREW['checks'] = {'whirl': {'verdict': 'fails', 'critical_rpm': 900, 'speed_rpm': 850},
                        'buckling': {'verdict': 'passes', 'critical_N': 5000, 'load_N': 60.0},
                        'nut_pv': {'verdict': 'unknown', 'pv': 0.4, 'reason': 'no PV rating row for this nut'}}
    m = _manager(sim=_sim('loses steps', err=2.6, speed=400.0),
                 screw_params={'thread': 'Tr8x8', 'length_mm': 400, 'speed_rpm': 850})
    r = F.derive(m, network=N, write='no')
    ls = _by(r, 'lost-steps')[0]
    check('lost steps occurs, threshold = the sync limit', ls['status'] == 'occurs' and abs(ls['margin'] - 2 / 2.6) < 1e-9)
    sp = _by(r, 'drive-speed')[0]
    check('speed: the simulated 400 mm/s exceeds the 300 mm/s pull-out -> occurs', sp['status'] == 'occurs')
    sw = _by(r, 'screw-whirl')[0]
    check('whirl past the check margin but below critical -> near', sw['status'] == 'near', str(sw))
    bk = _by(r, 'screw-buckling')[0]
    check('buckling clear, margin = critical / load', bk['status'] == 'clear' and abs(bk['margin'] - 5000 / 60.0) < 1e-6)
    nw = _by(r, 'screw-nut-wear')[0]
    check('nut wear with no PV rating stays unknown', nw['status'] == 'unknown')
    ring = _by(r, 'ringing')[0]
    check('ringing reads the run (own frequency in the condition)', '61.3' in ring['condition'])

    # --- a machine's guards: one tripped, two on a path with overlapping bands
    _dt(vertical=False, notes=())
    gs = (_guard('guard:a', 'press-z:force', 100.0, 200.0, state='tripped'), _guard('guard:b', 'press-z:force', 150.0,
                                                                                    300.0))
    m = _manager(guards=gs)
    r = F.derive(m, machine='press-z', write='no')
    g = {c['subject_ref']: c for c in _by(r, 'guard-misses')}
    check('a tripped guard: the protection fault occurs', g['guard:a']['status'] == 'occurs', str(g['guard:a']))
    po = _by(r, 'path-order')
    check('overlapping bands on one path: near (trip order not certain)', po and po[0]['status'] == 'near', str(po))
    check('machine-only run applies no network rules', not _by(r, 'drive-stall'))
    r2 = F.derive(m, network=N, write='no')
    check('horizontal axis: no fall candidate', not _by(r2, 'drive-falls'))
    check('nothing named -> error', not F.derive(m)['ok'])

    # --- runs are new rows; ranking views
    b = F._build(m, machine='press-z')
    rows = [F._row(c) for c in b['candidates']]
    check('rows: unknown margin stored as -1, gaps as JSON', all(isinstance(x['gaps_json'], str) for x in rows)
          and any(x['margin'] == -1.0 for x in rows))
    m.objectTables['MechFaultDerivation'][1] = R(name=b['derivation'], network_ref='', machine='press-z')
    check('a second run gets the next sequence number', F._build(m, machine='press-z')['seq'] == 2)
    m.objectTables['MechFaultCandidate'] = {i: R(**x) for i, x in enumerate(rows)}
    v = F.rank(m, derivation=b['derivation'])
    check('margin view lists every candidate in rank order', [c['rank'] for c in v['candidates']] ==
          list(range(1, len(rows) + 1)))
    m.objectTables['MechFaultScore'] = {1: R(name='s', rule_ref='mfd-rule:guard-misses', subject_ref='guard:b',
                                             severity=7, occurrence=3, detection=4, stated_by='test'),
                                        2: R(name='s2', rule_ref='mfd-rule:guard-misses', subject_ref='guard:a',
                                             severity=9, occurrence=0, detection=2, stated_by='test')}
    v = F.rank(m, derivation=b['derivation'], view='rpn')
    check('RPN only from fully stated scores', len(v['candidates']) == 1 and v['candidates'][0]['rpn'] == 84
          and len(v['unscored']) == len(rows) - 1, str(v)[:300])

    # --- the press family (mfd-4): a generated 1 m hand press, its faults through mpress-check
    from mech.custom.material_core_selftest import M as CORE
    from mech_press.custom.press_design import press_family
    g = press_family(CORE, panels='1000x1000', drives='hand', pressure_MPa=5, pressure_min_MPa=4)['detail'][0]
    CORE.objectTables['MechPressDesign'] = {1: R(name='press:t', **g['design'])}
    for k in ('MechFaultRule', 'MechFaultDerivation'):
        CORE.objectTables.pop(k, None)
    r = F.derive(CORE, press='press:t', write='no')
    top = r['candidates'][0]
    check('press: the pump running dry ranks first (occurs)', top['status'] == 'occurs' and
          top['subject_ref'] == 'press:t#reservoir', str(top))
    subs = {c['subject_ref'].split('#')[1] for c in r['candidates']}
    check('press: every check of the drive is a candidate, none of the other drive', 'hand_strokes' in subs
          and 'electric_drive' not in subs and 'pump_duty' not in subs, str(sorted(subs)))
    check('press: rod fatigue unknown with its gap', any(c['subject_ref'].endswith('#rod_fatigue') and
                                                         c['status'] == 'unknown' for c in r['candidates']))
    hs = next(c for c in r['candidates'] if c['subject_ref'].endswith('#hand_strokes'))
    check('press: hand strokes near, margin = knob / strokes', hs['status'] == 'near' and hs['margin'] < 1)

    print('\n%d/%d checks passed' % (passed, total))
    return 0 if passed == total else 1


if __name__ == '__main__':
    sys.exit(main())
