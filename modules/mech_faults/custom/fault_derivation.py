"""
@module mech_faults.custom.fault_derivation

arc mfd, slice mfd-1 (MECH_FAULT_DERIVATION_PLAN, Dustin 2026-12-11): derive from a mechanical schematic which faults
can happen and UNDER WHAT CONDITION, through the checks that already exist. Nothing here re-derives physics: every
detector calls an existing analysis and reads its answer as a threshold in an operating variable.

  derive(manager, network='', machine='', write='yes')   one run -> MechFaultDerivation + MechFaultCandidate rows
  derive_all(manager, write='yes')                       every network (and every machine with guards)
  rank(manager, derivation='', view='margin')            the run's candidates, worst first; view='rpn' = stated FMEA
                                                         scores only (MechFaultScore), never invented

Subjects (rule.subject_kind):
  drivetrain       the network's source MechAxisDriveTrain -> mech.custom.mech_drivetrain.drivetrain_check
  network-sim      the network's latest MechNetworkSimRun (mech-network-simulate)
  network-element  each element of a kind the rule names -> e.g. mech_screw.custom.screw_checks.screw_axis_check
  guard            each MechFaultGuard of the machine -> mech_protection guard_check
  load-path        each load path of the machine's guards -> mech_protection path_check

Status at the stated duty: occurs | near (inside the design margin) | clear | unknown (gaps named; never a pass).
Margin = threshold / duty (> 1 = room left), -1 when either is not known. Runs are new rows each time (seq + 1), so a
revised schematic's run sits beside the original's.
"""
import json

from polariNoCode.analysis_calls import read_only

from mech_faults.objects.faults._shared import (CONSEQUENCE_RANK, PROV, STATUS_RANK, loads)


def _g(r, k, d=''):
    v = r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)
    return d if v is None else v


def _rows(manager, cls):
    live = list(((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values()) if manager is not None else []
    if live or cls != 'MechFaultRule':
        return live
    from mech_faults.mech_faults_seed import SEED_FAULT_RULES
    return SEED_FAULT_RULES


def _by(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if v == v and v not in (float('inf'), float('-inf')) else None


def _f(status, condition, threshold=None, duty=None, unit='', gaps=(), **detail):
    m = threshold / duty if threshold is not None and duty not in (None, 0) else None
    return dict(status=status, condition=condition, threshold=threshold, duty=duty, unit=unit,
                margin=m, gaps=list(gaps), detail=detail)


# ---------------------------------------------------------------- detectors: (manager, subject, rule) -> [finding]
def _drivetrain(manager, dt_name):
    try:
        from mech.custom.mech_drivetrain import drivetrain_check
        return drivetrain_check(manager, drivetrain=dt_name)
    except Exception as exc:                               # noqa: BLE001 - reported as a gap, never swallowed
        return {'ok': False, 'error': '%s: %s' % (type(exc).__name__, exc)}


def det_drivetrain_stall(manager, subject, rule, ctx):
    dt = ctx.setdefault('dt', _drivetrain(manager, subject))
    if not dt.get('ok'):
        return [_f('unknown', 'stall force not known', gaps=[dt.get('error') or 'no answer'])]
    raw, usable = _num(dt.get('low_speed_force_n')), _num(dt.get('low_speed_force_usable_n'))
    need = _num((dt.get('load') or {}).get('force_needed_n'))
    k = (dt.get('knobs') or {}).get('MECH_STEPPER_TORQUE_MARGIN')
    if raw is None or not need:
        return [_f('unknown', 'stall force or needed force not stated', gaps=dt.get('gaps') or [])]
    st = 'occurs' if raw < need else ('near' if usable is not None and usable < need else 'clear')
    return [_f(st, 'stalls when the axis needs more than %.1f N at low speed (design bar %.1f N with the x%s torque '
                   'margin); the stated load needs %.1f N' % (raw, usable or 0, k, need),
               raw, need, 'N', gaps=dt.get('gaps') or [], cite='mech-axis-drivetrain-check', verdict=dt.get('verdict'))]


def det_drivetrain_speed(manager, subject, rule, ctx):
    dt = ctx.setdefault('dt', _drivetrain(manager, subject))
    if not dt.get('ok'):
        return [_f('unknown', 'usable speed not known', gaps=[dt.get('error') or 'no answer'])]
    vmax = _num(dt.get('max_speed_meeting_load_mm_s'))
    run = ctx.get('sim')
    v = _num((loads(_g(run, 'move_json'), {}) or {}).get('speed_mm_s')) if run is not None else None
    cond = ('stalls (pull-out) above %.0f mm/s at the stated load' % vmax) if vmax else \
        'cannot move the stated load at any speed on the curve'
    if not vmax:
        return [_f('occurs', cond, 0.0, v, 'mm/s', cite='mech-axis-drivetrain-check')]
    if v is None:
        return [_f('unknown', cond, vmax, None, 'mm/s', gaps=['no commanded speed: no simulated move on this network '
                                                             'and the drivetrain states none'],
                   cite='mech-axis-drivetrain-check')]
    st = 'occurs' if v > vmax else 'clear'
    return [_f(st, cond + '; the simulated move commands %.0f mm/s' % v, vmax, v, 'mm/s',
               cite='mech-axis-drivetrain-check + ' + _g(run, 'name'))]


def det_drivetrain_fall(manager, subject, rule, ctx):
    dt = ctx.setdefault('dt', _drivetrain(manager, subject))
    if not dt.get('ok'):
        return [_f('unknown', 'back-drive not known', gaps=[dt.get('error') or 'no answer'])]
    if not (dt.get('load') or {}).get('vertical'):
        return []                                          # a horizontal axis has no gravity load to drop
    notes = ' '.join(dt.get('notes') or [])
    if 'FALLS' in notes:
        return [_f('occurs', 'the load falls whenever the motor is unpowered (power loss, e-stop, driver fault)',
                   unit='', cite='mech-axis-drivetrain-check', note=notes)]
    if 'does not back-drive' in notes:
        return [_f('clear', 'the drive does not back-drive: the load stays put unpowered', cite=notes)]
    return [_f('near', 'the reducer back-drives poorly: the load mostly stays put unpowered, no figure held (not a '
                       'brake)', gaps=['no back-drive torque held for the reducer'], note=notes)]


def det_sim_lost_steps(manager, subject, rule, ctx):
    run = ctx.get('sim')
    if run is None:
        return [_f('unknown', 'no simulated move', gaps=['run mech-run-network-simulate on %s' % subject])]
    s = loads(_g(run, 'summary_json'), {})
    err, lim = _num(s.get('max_following_error_full_steps')), _num(s.get('lost_sync_above_full_steps'))
    v = _g(run, 'verdict')
    st = 'occurs' if 'loses steps' in v else 'clear'
    cond = ('loses steps when the following error passes %s full steps; the simulated move reached %s'
            % (lim if lim is not None else '?', ('%.2f' % err) if err is not None else '?'))
    return [_f(st, cond + ' (%s)' % (_g(run, 'label') or _g(run, 'name')), lim, err, 'full steps',
               gaps=loads(_g(run, 'gaps_json'), []), cite=_g(run, 'name'), verdict=v)]


def det_sim_ringing(manager, subject, rule, ctx):
    run = ctx.get('sim')
    if run is None:
        return [_f('unknown', 'no simulated move', gaps=['run mech-run-network-simulate on %s' % subject])]
    s = loads(_g(run, 'summary_json'), {})
    v = _g(run, 'verdict')
    pp, tol = _num(s.get('ringing_pp_mm')), _num(s.get('settle_tolerance_mm'))
    st = 'near' if ('rings' in v or 'not settled' in v) else ('clear' if 'follows' in v else 'unknown')
    cond = ('the load rings %s mm peak-to-peak after the move (settle band %s mm, own frequencies %s Hz)'
            % (('%.3f' % pp) if pp is not None else '?', tol if tol is not None else '?',
               [round(m.get('own_frequency_hz') or 0, 1) for m in (s.get('motors') or [])]))
    return [_f(st, cond, tol, pp, 'mm', gaps=loads(_g(run, 'gaps_json'), []), cite=_g(run, 'name'), verdict=v)]


_SCREW_KEYS = ('shaft', 'thread', 'length_mm', 'material_ref', 'end_fixity', 'speed_rpm', 'axial_load_N', 'compressive',
               'nut', 'mean_speed_rpm', 'mean_load_N', 'delta_T_K', 'margin', 'root_dia_mm')


def det_screw(check_key, unit, crit_key, duty_key, words):
    def det(manager, subject, rule, ctx):
        el = _by(manager, 'MechNetworkElement', subject)
        params = loads(_g(el, 'params_json'), {}) if el is not None else {}
        given = {k: params[k] for k in _SCREW_KEYS if k in params and params[k] not in ('', None)}
        need = [k for k in ('length_mm', 'thread') if k not in given and not (k == 'thread' and 'shaft' in given)]
        if need:
            return [_f('unknown', words + ' not evaluated', gaps=['the element states no %s (screw_axis_check needs '
                                                                  'them)' % ', '.join(need)])]
        try:
            from mech_screw.custom.screw_checks import screw_axis_check
            res = screw_axis_check(manager, **given)
        except ImportError:
            return [_f('unknown', words + ' not evaluated', gaps=['mech_screw is not installed'])]
        c = (res.get('checks') or {}).get(check_key) if res.get('ok') else None
        if not c:
            return [_f('unknown', words + ' not evaluated', gaps=[res.get('error') or 'no %s check' % check_key])]
        v = c.get('verdict')
        crit, duty = _num(c.get(crit_key)), _num(c.get(duty_key))
        if duty is None:
            duty = _num(given.get(duty_key))
        st = {'fails': 'occurs', 'passes': 'clear'}.get(v, 'unknown')
        if st == 'occurs' and crit is not None and duty is not None and duty < crit:
            st = 'near'                                    # past the check's own margin, short of the limit itself
        return [_f(st, '%s above %s %s' % (words, crit if crit is not None else '?', unit), crit, duty, unit,
                   gaps=[c['reason']] if c.get('reason') and st == 'unknown' else [], cite='mech-screw-axis-check',
                   verdict=v)]
    return det


def det_guard(manager, subject, rule, ctx):
    from mech_protection.custom.guard_checks import guard_check
    r = guard_check(manager, subject)
    v = r.get('verdict')
    st = {'fails': 'occurs', 'refused': 'occurs', 'passes': 'clear'}.get(v, 'unknown')
    z = _by(manager, 'MechFaultGuard', subject)
    hi, f, cap = (_num(_g(z, 'trip_high')), _num(_g(z, 'path_factor')) or 1.0, _num(_g(z, 'protected_capacity'))) \
        if z is not None else (None, 1.0, None)
    bad = sorted(k for k, c in (r.get('checks') or {}).items() if c.get('verdict') != 'passes')
    return [_f(st, 'the guard does not do its job (%s)' % (', '.join(bad) or 'checks pass'),
               cap or None, (hi * f) if hi else None, _g(z, 'unit'),
               gaps=[r['why']] if r.get('why') else [], cite='mpr-guard-check', verdict=v, failing=bad)]


def det_path(manager, subject, rule, ctx):
    from mech_protection.custom.guard_checks import path_check
    r = path_check(manager, subject)
    v = r.get('verdict')
    st = {'fails': 'occurs', 'refused': 'occurs', 'passes': 'clear', 'needs-check': 'near'}.get(v, 'unknown')
    bad = sorted(k for k, c in (r.get('checks') or {}).items() if c.get('verdict') != 'passes')
    return [_f(st, 'the guards on this path do not trip in a certain order below the weakest member (%s)'
               % (', '.join(bad) or 'checks pass'), gaps=r.get('missing') or ([r['why']] if r.get('why') else []),
               cite='mpr-path-check', verdict=v, failing=bad)]


#: (threshold key, duty key) in each mpress-check check, for the candidate's margin
_PRESS_TD = {'cylinders': ('rated_bar', 'p_sys_bar'), 'relief': ('lowest_rated_bar', 'set_bar'),
             'hose': ('working_bar', 'relief_bar'), 'hand_force': ('limit_N', 'handle_N'),
             'hand_strokes': ('knob_max', 'total_strokes'), 'reservoir': ('usable_cm3', 'oil_cm3'),
             'rods': ('limit_MPa', 'stress_MPa'), 'crosshead': ('deflection_limit_mm', 'deflection_mm'),
             'crosshead_fatigue': ('threshold_MPa', 'stress_range_MPa'), 'insulation_temp': ('board_max_C', 'platen_C'),
             'insulation_strength': ('strength_MPa', 'stress_MPa')}
_PRESS_STATUS = {'fails': 'occurs', 'needs-check': 'near', 'passes': 'clear'}


def det_press(manager, subject, rule, ctx):
    press, key = subject.split('#', 1)
    cache = ctx.setdefault('press', {})
    if press not in cache:
        try:
            from mech_press.custom.press_design import press_check
            cache[press] = press_check(manager, design=press)
        except ImportError:
            cache[press] = {'ok': False, 'error': 'mech_press is not installed'}
    r = cache[press]
    if not r.get('ok'):
        return [_f('unknown', 'press not checked', gaps=[r.get('error') or 'no answer'])]
    c = (r.get('checks') or {}).get(key)
    if c is None:
        return []                                          # a check this drive does not have (hand vs electric)
    v = c.get('verdict')
    tk, dk = _PRESS_TD.get(key, (None, None))
    th, du = (_num(c.get(tk)), _num(c.get(dk))) if tk else (None, None)
    nums = ', '.join('%s %s' % (k, x) for k, x in c.items() if k not in ('verdict', 'why', 'note'))
    cond = '%s: %s%s' % (key, c.get('why') or ('ok' if v == 'passes' else v), (' (%s)' % nums) if nums else '')
    gaps = [c['why']] if v == 'unknown' and c.get('why') else []
    return [_f(_PRESS_STATUS.get(v, 'unknown'), cond, th, du, '', gaps=gaps, cite='mpress-check ' + press, verdict=v,
               note=c.get('note'))]


def _thermal_eval(manager, ctx, schematic):
    cache = ctx.setdefault('thermal', {})
    if schematic not in cache:
        try:
            from thermal_schematics.custom.thermal_solve import evaluate
            cache[schematic] = evaluate(manager, schematic)
        except ImportError:
            cache[schematic] = {'ok': False, 'error': 'thermal_schematics is not installed'}
    return cache[schematic]


def _thermal_sides(g):
    if g.get('basis') == 'cte-clearance':
        return {'fit'}
    return set(g.get('sides') or {}) or {'above'}           # a window with no graded end: unknown, raised once


def det_thermal(manager, subject, rule, ctx):
    """subject '<schematic>#<window>@<node>': the window's worst grade over the ambient cases (tsc-solve)."""
    sch, rest = subject.split('#', 1)
    win, node = rest.rsplit('@', 1)
    r = _thermal_eval(manager, ctx, sch)
    if not r.get('ok'):
        return [_f('unknown', 'thermal schematic not solved', gaps=[r.get('error') or 'no answer'])]
    gs = [g for g in r['windows'] if g['window'] == win and (g.get('node') or '') == node]
    if not gs:
        return []
    side = (set(loads(_g(rule, 'applies_to_json'), [])) - {'fit'} or {''}).pop()
    if side and any(g.get('sides') for g in gs):
        # this rule grades one end of the band: the worst case for that end
        gs = [dict(g, status=g['sides'][side]['status'], margin_K=g['sides'][side]['margin_K'])
              for g in gs if side in (g.get('sides') or {})]
        if not gs:
            return []
    w = min(gs, key=lambda g: (STATUS_RANK.get(g['status'], 9),
                               g['margin_K'] if g.get('margin_K') is not None else
                               (g.get('remaining_mm') if g.get('remaining_mm') is not None else 1e9)))
    if w.get('basis') == 'cte-clearance':
        cond = ('fit closes: closure %s mm of %s mm clearance (%s case; inner %.1f C, outer %.1f C)%s'
                % (w.get('closure_mm'), w.get('clearance_mm'), w['case'], w.get('inner_C', float('nan')),
                   w.get('outer_C', float('nan')), '; with both parts at one temperature it closes at %.1f C'
                   % w['band_if_both_at_one_temperature_C'][1] if (w.get('band_if_both_at_one_temperature_C') or
                                                                    [None, None])[1] is not None else ''))
        th, du, unit = w.get('clearance_mm'), w.get('closure_mm'), 'mm'
    else:
        lo, hi = (w.get('band_C') or [None, None])
        at = (w.get('at_C') or [None, None])
        t = at[0] if side == 'below' else at[1]
        cond = '%s window %s..%s C (%s): %s C at the %s ambient' % (
            w.get('purpose'), '' if lo is None else lo, '' if hi is None else hi, w['window'],
            'unknown' if t is None else '%.1f' % t, w['case'])
        th, du, unit = None, None, 'C'
    gaps = [w['why']] if w['status'] == 'unknown' and w.get('why') else list(w.get('gaps') or [])
    return [_f(w['status'], cond, th, du, unit, gaps=gaps, cite='tsc-solve ' + sch, margin_K=w.get('margin_K'),
               consequence=w.get('consequence') or '',
               cases={g['case']: g['status'] for g in gs}, source=w.get('source'))]


DETECTORS = {
    'drivetrain-stall': det_drivetrain_stall,
    'drivetrain-speed': det_drivetrain_speed,
    'drivetrain-fall': det_drivetrain_fall,
    'sim-lost-steps': det_sim_lost_steps,
    'sim-ringing': det_sim_ringing,
    'screw-whirl': det_screw('whirl', 'rpm', 'critical_rpm', 'speed_rpm', 'whirls'),
    'screw-buckling': det_screw('buckling', 'N', 'critical_N', 'load_N', 'buckles'),
    'screw-nut-wear': det_screw('nut_pv', 'MPa*m/s', 'limit', 'pv', 'the nut wears past its PV limit'),
    'guard': det_guard,
    'guard-path': det_path,
    'press-check': det_press,
    'thermal-window': det_thermal,
}


# ---------------------------------------------------------------- derivation
def _subjects(manager, rule, net, machine, press='', thermal='', ctx=None):
    sk = _g(rule, 'subject_kind')
    if sk == 'thermal-schematic':
        if not thermal:
            return []
        r = _thermal_eval(manager, ctx if ctx is not None else {}, thermal)
        if not r.get('ok'):
            return ['%s#%s@' % (thermal, 'solve')] if _g(rule, 'name').endswith('-above') else []
        sides = set(loads(_g(rule, 'applies_to_json'), []))
        return sorted({'%s#%s@%s' % (thermal, g['window'], g.get('node') or '') for g in r['windows']
                       if _thermal_sides(g) & sides})
    if sk == 'press-design':
        return ['%s#%s' % (press, k) for k in loads(_g(rule, 'applies_to_json'), [])] if press else []
    if sk == 'drivetrain':
        ok = net is not None and _g(net, 'source_class') == 'MechAxisDriveTrain' and _g(net, 'source_ref')
        return [_g(net, 'source_ref')] if ok else []
    if sk == 'network-sim':
        return [_g(net, 'name')] if net is not None else []
    if sk == 'network-element':
        if net is None:
            return []
        kinds = set(loads(_g(rule, 'applies_to_json'), []))
        return [_g(e, 'name') for e in _rows(manager, 'MechNetworkElement') if _g(e, 'network_ref') == _g(net, 'name')
                and (not kinds or _g(e, 'kind_ref').split(':', 1)[-1] in kinds)]
    guards = [z for z in _rows(manager, 'MechFaultGuard') if machine and _g(z, 'machine') == machine]
    if sk == 'guard':
        return [_g(z, 'name') for z in guards]
    if sk == 'load-path':
        return sorted({_g(z, 'load_path') for z in guards if _g(z, 'load_path')})
    return []


def _last_sim(manager, net):
    if net is None:
        return None
    runs = [r for r in _rows(manager, 'MechNetworkSimRun') if _g(r, 'network_ref') == _g(net, 'name')]
    return runs[-1] if runs else None


def _order(c):
    m = c['margin']
    return (STATUS_RANK.get(c['status'], 9), CONSEQUENCE_RANK.get(c['consequence'], 9),
            m if (m is not None and m >= 0) else 1e9)


def _build(manager, network='', machine='', press='', thermal=''):
    net = _by(manager, 'MechNetwork', network) if network else None
    if network and net is None:
        return {'ok': False, 'error': 'no MechNetwork %r' % network}
    key = network or machine or press or thermal
    seq = 1 + sum(1 for r in _rows(manager, 'MechFaultDerivation') if _g(r, 'network_ref') == network
                  and _g(r, 'machine') == (machine or press or thermal))
    run = 'mfd-run:%s:%d' % (key, seq)
    ctx = {'sim': _last_sim(manager, net)}
    cands, applied, gaps = [], 0, []
    for rule in sorted(_rows(manager, 'MechFaultRule'), key=lambda r: _g(r, 'name')):
        det = DETECTORS.get(_g(rule, 'detector'))
        if det is None:
            gaps.append('%s: unknown detector %r' % (_g(rule, 'name'), _g(rule, 'detector')))
            continue
        subjects = _subjects(manager, rule, net, machine, press, thermal, ctx)
        applied += bool(subjects)
        for s in subjects:
            try:
                found = det(manager, s, rule, ctx)
            except Exception as exc:                       # noqa: BLE001 - a broken detector is a named gap
                found = [_f('unknown', 'detector failed', gaps=['%s: %s' % (type(exc).__name__, exc)])]
            for f in found:
                cands.append(dict(
                    name='%s|%s|%s' % (run, _g(rule, 'name'), s), derivation_ref=run, rule_ref=_g(rule, 'name'),
                    failure_mode_ref=_g(rule, 'failure_mode_ref'), subject_kind=_g(rule, 'subject_kind'),
                    subject_ref=s, status=f['status'], condition=f['condition'], threshold=f['threshold'],
                    duty=f['duty'], unit=f['unit'], margin=f['margin'],
                    consequence=(f['detail'] or {}).get('consequence') or _g(rule, 'consequence'),
                    gaps=f['gaps'], detail=f['detail']))
    cands.sort(key=_order)
    counts = {}
    for i, c in enumerate(cands):
        c['rank'] = i + 1
        counts[c['status']] = counts.get(c['status'], 0) + 1
    return {'ok': True, 'derivation': run, 'network': network, 'machine': machine or press or thermal, 'seq': seq,
            'rules_applied': applied, 'counts': counts, 'gaps': gaps, 'candidates': cands}


def _row(c):
    m = lambda x: -1.0 if x is None else float(x)          # noqa: E731
    return dict(name=c['name'], derivation_ref=c['derivation_ref'], rule_ref=c['rule_ref'],
                failure_mode_ref=c['failure_mode_ref'], subject_kind=c['subject_kind'], subject_ref=c['subject_ref'],
                status=c['status'], condition=c['condition'], threshold=m(c['threshold']), duty=m(c['duty']),
                unit=c['unit'], margin=m(c['margin']), consequence=c['consequence'], rank=c['rank'],
                gaps_json=json.dumps(c['gaps']), detail_json=json.dumps(c['detail'], default=str), is_prior=False,
                provenance_id=PROV)


def _write(manager, b):
    from mech_faults.objects.faults.MechFaultCandidate import MechFaultCandidate
    from mech_faults.objects.faults.MechFaultDerivation import MechFaultDerivation
    MechFaultDerivation(manager=manager, name=b['derivation'], network_ref=b['network'], machine=b['machine'],
                        seq=b['seq'], rules_applied=b['rules_applied'], counts_json=json.dumps(b['counts']),
                        gaps_json=json.dumps(b['gaps']), is_prior=False, provenance_id=PROV)
    for c in b['candidates']:
        MechFaultCandidate(manager=manager, **_row(c))
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason='mech-fault-derivation')
    except Exception:                                      # noqa: BLE001
        pass
    return {'MechFaultDerivation': 1, 'MechFaultCandidate': len(b['candidates'])}


def _brief(c):
    return {k: c[k] for k in ('rank', 'status', 'rule_ref', 'subject_ref', 'condition', 'margin', 'consequence')}


def derive(manager, network='', machine='', press='', thermal='', write='yes', **_):
    """mfd-derive: the potential faults of one mechanical network (and / or one machine's guards, or one press
    design), each with the condition under which it happens, ranked by status, consequence and margin."""
    if not network and not machine and not press and not thermal:
        return {'ok': False, 'error': 'name a MechNetwork (network), a machine with MechFaultGuard rows, a '
                                      'MechPressDesign (press) or a ThermalSchematic (thermal)'}
    b = _build(manager, network or '', machine or '', press or '', thermal or '')
    if not b.get('ok'):
        return b
    out = {k: b[k] for k in ('ok', 'derivation', 'network', 'machine', 'rules_applied', 'counts', 'gaps')}
    out['candidates'] = [_brief(c) for c in b['candidates']]
    if str(write).lower() in ('yes', 'true', '1'):
        out['written'] = _write(manager, b)
    return out


def derive_all(manager, write='yes', **_):
    """mfd-derive-all: one run per network and per machine that has guards."""
    res = [derive(manager, network=_g(n, 'name'), write=write) for n in _rows(manager, 'MechNetwork')]
    res += [derive(manager, machine=m, write=write)
            for m in sorted({_g(z, 'machine') for z in _rows(manager, 'MechFaultGuard') if _g(z, 'machine')})]
    res += [derive(manager, press=_g(d, 'name'), write=write) for d in _rows(manager, 'MechPressDesign')]
    res += [derive(manager, thermal=_g(t, 'name'), write=write) for t in _rows(manager, 'ThermalSchematic')]
    return {'ok': all(r.get('ok') for r in res), 'runs': [{k: r.get(k) for k in ('derivation', 'counts', 'error')}
                                                         for r in res]}


@read_only
def rank(manager=None, derivation='', view='margin'):
    """mfd-rank: a written run's candidates worst first. view='margin' (default, D-mfd-3): status, consequence class,
    margin. view='rpn': severity x occurrence x detection from MechFaultScore rows a person stated; an unscored
    candidate is listed as unscored, never given a number."""
    cs = [c for c in _rows(manager, 'MechFaultCandidate') if _g(c, 'derivation_ref') == derivation]
    if not cs:
        return {'ok': False, 'error': 'no candidates for derivation %r' % derivation}
    out = [dict(rank=int(_g(c, 'rank') or 0), status=_g(c, 'status'), rule=_g(c, 'rule_ref'),
                subject=_g(c, 'subject_ref'), condition=_g(c, 'condition'),
                margin=None if _num(_g(c, 'margin')) in (None, -1.0) else _num(_g(c, 'margin')),
                consequence=_g(c, 'consequence')) for c in cs]
    if view != 'rpn':
        return {'ok': True, 'view': 'margin', 'candidates': sorted(out, key=lambda c: c['rank'])}
    scores = {(_g(s, 'rule_ref'), _g(s, 'subject_ref')): s for s in _rows(manager, 'MechFaultScore')}
    scored, unscored = [], []
    for c in out:
        s = scores.get((c['rule'], c['subject']))
        sod = [int(_num(_g(s, k)) or 0) for k in ('severity', 'occurrence', 'detection')] if s is not None else []
        if sod and all(1 <= v <= 10 for v in sod):
            scored.append(dict(c, severity=sod[0], occurrence=sod[1], detection=sod[2], rpn=sod[0] * sod[1] * sod[2],
                               stated_by=_g(s, 'stated_by')))
        else:
            unscored.append(c)
    scored.sort(key=lambda c: (-c['rpn'], c['rank']))
    return {'ok': True, 'view': 'rpn', 'candidates': scored, 'unscored': unscored,
            'note': 'RPN = severity x occurrence x detection as a person stated them (MechFaultScore); judgement '
                    'inputs, not derived'}
