"""
@module assembly_orchestrator.custom.ao_simreal

ao-4b (ASSEMBLY_ORCHESTRATOR_PLAN): the simReal space, also called realitySim (Dustin 2026-12-24): "a simulated space acting as the real space
for training purposes where we may implement purposeful events and errors to teach the AI and/or see if it catches
the events and responds appropriately".

Two worlds run side by side:
  simReal   plays reality. Agents never read it directly; only cameras and drive readings come out of it.
  twin      what the agents read and assume to be true.
They start identical. A FAULT is applied to simReal only, at a set time, so the twin is now wrong in a known way.
What is injected is the ground truth: the run is scored on whether each fault was reported as the right event, how
long that took, whether the response was the expected one, and what was reported with no fault behind it.

A fault no camera could have seen (and no drive reading could have shown) is not counted against the monitor: it is
listed as a COVERAGE GAP, which is the evidence for adding cameras or camera arms (ao_cameras).

This is the bookkeeping level: worlds are plain records (bodies, cameras, loads), so it runs on the host and in a
selftest. The same faults and the same scoring apply unchanged when the two worlds are MuJoCo worlds (ao-4c): only
`World` is swapped.

Positions m in the worlds (as tokens); ao_cameras works in mm, converted here. Pure: dicts in, dicts out.
"""
import copy

import numpy as np

from assembly_orchestrator.custom import ao_cameras as CAM
from assembly_orchestrator.custom import ao_lasers as LZ
from assembly_orchestrator.custom.ao_composite import EVENT_KINDS, event

FAULTS = {
    # fault kind -> the event it should be reported as
    'add_object': 'new_object',        # something enters simReal that the twin does not hold
    'move_object': 'object_update',    # a known body is displaced
    'remove_object': 'object_update',  # a known body is gone
    'swap_part': 'object_update',      # a body is a different part than the twin says
    'shift_camera': 'camera_moved',    # a real camera is knocked off its registered pose
    'scale_load': 'force_mismatch',    # the real mass / friction / fit differs: the drive reads another torque
    'shift_arm': 'alignment_mismatch',  # the real arm's base is not where the twin holds it (ao_lasers checks)
}
RESPONSES = ('stop', 'rescan', 'replan', 'continue')
# the least an orchestrator must do per event; a stronger response (earlier in RESPONSES) also passes
EXPECTED = {'new_object': 'stop', 'object_update': 'rescan', 'camera_moved': 'rescan', 'force_mismatch': 'stop',
            'alignment_mismatch': 'stop'}


def world(bodies=(), cameras=(), loads=None, checks=()):
    """bodies: [{'id', 'part_ref', 'position_m', 'r_m' (bounding radius, for line of sight)}]
    cameras: ao_cameras.camera() pairs (their `real` pose is the simReal camera, `sim` the twin camera)
    loads: {joint or drive name: predicted torque / force}, the same in both worlds until a fault.
    checks: ao_lasers.check() alignment checks (the laser's `real` pose is simReal's, `sim` the twin's)."""
    return dict(bodies={b['id']: dict(b) for b in bodies}, cameras={c['name']: copy.deepcopy(c) for c in cameras},
                loads=dict(loads or {}), checks={c['name']: copy.deepcopy(c) for c in checks})


def pair(w):
    """simReal and twin, identical at the start."""
    return copy.deepcopy(w), copy.deepcopy(w)


def fault(kind, subject, time_s, **params):
    """A purposeful error. params by kind:
    add_object     body=dict(id, part_ref, position_m, r_m)
    move_object    by_m=[dx, dy, dz]
    remove_object  -
    swap_part      part_ref=...
    shift_camera   by_mm=[dx, dy, dz] and / or axis=[...]
    scale_load     factor=...
    shift_arm      by_mm=[dx, dy, dz] and / or turn_deg=[rx, ry, rz] about about_mm=[x, y, z] (subject: the arm)"""
    if kind not in FAULTS:
        raise ValueError('unknown fault %r' % kind)
    return dict(kind=kind, subject=subject, time_s=time_s, params=params, expect=FAULTS[kind])


def inject(sim_real, f):
    """Apply a fault to simReal (in place). The twin is never touched: that is the point."""
    k, s, p = f['kind'], f['subject'], f['params']
    if k == 'add_object':
        sim_real['bodies'][p['body']['id']] = dict(p['body'])
    elif k == 'move_object':
        b = sim_real['bodies'][s]
        b['position_m'] = (np.asarray(b['position_m'], float) + np.asarray(p['by_m'], float)).tolist()
    elif k == 'remove_object':
        del sim_real['bodies'][s]
    elif k == 'swap_part':
        sim_real['bodies'][s]['part_ref'] = p['part_ref']
    elif k == 'shift_camera':
        c = sim_real['cameras'][s]
        pos = np.asarray(c['real']['position_mm'], float) + np.asarray(p.get('by_mm', [0, 0, 0]), float)
        c['real'] = CAM.view(pos, p.get('axis', c['real']['axis']), 'shifted by a fault')
    elif k == 'scale_load':
        sim_real['loads'][s] = sim_real['loads'][s] * p['factor']
    elif k == 'shift_arm':                             # every laser the arm carries goes with it
        for c in sim_real.get('checks', {}).values():
            if c['laser']['parent'] == s and c['laser']['real'] is not None:
                c['laser']['real'] = LZ.moved(c['laser']['real'], p.get('by_mm', (0, 0, 0)), p.get('turn_deg', (0, 0, 0)),
                                              p.get('about_mm', (0, 0, 0)))
    return sim_real


def _spheres(w, skip=()):
    return [dict(center_mm=(np.asarray(b['position_m'], float) * 1000).tolist(), r_mm=b.get('r_m', 0.0) * 1000)
            for i, b in w['bodies'].items() if i not in skip]


def differences(sim_real, twin, thresholds):
    """Every way simReal differs from the twin beyond the event thresholds: the ground truth a perfect monitor
    would report. thresholds: position_m, camera_position_mm, camera_angle_deg, load_ratio (|real/twin - 1|).
    A threshold of None means that kind cannot be judged (reported under `unjudged`)."""
    out, unjudged = [], []
    for i, b in sim_real['bodies'].items():
        if i not in twin['bodies']:
            out.append(dict(kind='new_object', subject=i, at_m=b['position_m']))
    for i, t in twin['bodies'].items():
        r = sim_real['bodies'].get(i)
        if r is None:
            out.append(dict(kind='object_update', subject=i, what='removed', at_m=t['position_m']))
            continue
        if r['part_ref'] != t['part_ref']:
            out.append(dict(kind='object_update', subject=i, what='another part', at_m=r['position_m']))
        d = float(np.linalg.norm(np.asarray(r['position_m'], float) - np.asarray(t['position_m'], float)))
        if d > 0:
            if thresholds.get('position_m') is None:
                unjudged.append('%s moved %.4f m, no position threshold' % (i, d))
            elif d > thresholds['position_m']:
                out.append(dict(kind='object_update', subject=i, what='moved', magnitude=d, at_m=r['position_m']))
    for n, c in sim_real['cameras'].items():
        m = CAM.mismatch(dict(c, sim=twin['cameras'][n]['sim']))
        if m and (m['position_mm'] > 0 or m['angle_deg'] > 0):
            ok = CAM.matches(dict(c, sim=twin['cameras'][n]['sim']), thresholds.get('camera_position_mm'),
                             thresholds.get('camera_angle_deg'))
            if ok is None:
                unjudged.append('%s moved, no camera threshold' % n)
            elif not ok:
                out.append(dict(kind='camera_moved', subject=n, magnitude=m))
    for j, v in sim_real['loads'].items():
        tv = twin['loads'].get(j)
        if tv and v != tv:
            if thresholds.get('load_ratio') is None:
                unjudged.append('%s load differs, no load threshold' % j)
            elif abs(v / tv - 1.0) > thresholds['load_ratio']:
                out.append(dict(kind='force_mismatch', subject=j, magnitude=v / tv))
    arms = {}
    for n, c in sim_real.get('checks', {}).items():
        tw = twin.get('checks', {}).get(n)
        if tw is None or c['laser']['real'] is None or tw['laser']['sim'] is None:
            continue
        m = CAM.mismatch(dict(real=c['laser']['real'], sim=tw['laser']['sim']))
        if m and (m['position_mm'] > 0 or m['angle_deg'] > 0):
            a = arms.setdefault(c['laser']['parent'], dict(position_mm=0.0, angle_deg=0.0))
            a.update(position_mm=max(a['position_mm'], m['position_mm']), angle_deg=max(a['angle_deg'], m['angle_deg']))
    for arm, m in sorted(arms.items()):
        tp, ta = thresholds.get('arm_position_mm'), thresholds.get('arm_angle_deg')
        if tp is None or ta is None:
            unjudged.append('%s is not where the twin holds it, no arm threshold' % arm)
        elif m['position_mm'] > tp or m['angle_deg'] > ta:
            out.append(dict(kind='alignment_mismatch', subject=arm, magnitude=m))
    return dict(differences=out, unjudged=unjudged)


def observable(diff, sim_real, measured_loads=None):
    """Could this difference have been caught at all? A shape difference needs a real camera that sees the place
    (line of sight past the other real bodies); a camera's own shift needs any OTHER camera or a fixed marker in
    its view (taken here as: it still sees some body); a force mismatch needs that drive's reading.
    -> (True / False / None, why)."""
    k = diff['kind']
    cams = list(sim_real['cameras'].values())
    if k in ('new_object', 'object_update'):
        p_mm = (np.asarray(diff['at_m'], float) * 1000).tolist()
        res = [CAM.sees(c, p_mm, _spheres(sim_real, skip=(diff['subject'],))) for c in cams if not c['busy']]
        if any(r['ok'] for r in res):
            return True, ''
        return (None, 'a camera with an unknown pose or range might') if any(r['ok'] is None for r in res) else (
            False, 'no camera sees the place')
    if k == 'camera_moved':
        c = sim_real['cameras'][diff['subject']]
        seen = any(CAM.sees(c, (np.asarray(b['position_m'], float) * 1000).tolist())['ok']
                   for b in sim_real['bodies'].values())
        return (True, '') if seen else (False, 'the camera sees nothing known to compare against')
    if k == 'alignment_mismatch':
        # caught only if some alignment check of that arm reads other than the twin expects: its real beam against
        # the real bodies, the twin's beam as the twin holds it
        mine = [c for c in sim_real.get('checks', {}).values() if c['laser']['parent'] == diff['subject']]
        if not mine:
            return False, 'the arm carries no alignment laser'
        for c in mine:
            lit = LZ.sense(c, _spheres(sim_real))
            if lit is not None and c['laser']['sim'] is not None and lit != LZ.cast(c['laser']['sim'], c['sensor'])['lit']:
                return True, ''
        return False, 'no alignment check of that arm changes its sensor: the error lies where its beams are blind'
    if measured_loads is None:
        return None, 'which drives are measured is not stated'
    return (True, '') if diff['subject'] in measured_loads else (False, 'that drive\'s load is not measured')


def score(faults, reports, sim_real, twin, thresholds, measured_loads=None, time_tol_s=None, responses=None):
    """Score one run.
    faults    what was injected (already applied to sim_real)
    reports   what the monitor reported: ao_composite.event() records
    responses {report index: what the orchestrator did} (optional)
    -> dict(caught, missed, coverage_gaps, false_alarms, below_threshold, delays_s, response_ok, rates)
    A fault whose effect stays under the event threshold is `below_threshold` (correctly silent: this is the
    error an agent must tolerate). A fault nothing could observe is a `coverage_gap`, not a miss."""
    truth = differences(sim_real, twin, thresholds)
    diffs = truth['differences']
    used, caught, missed, gaps, below, delays, resp = set(), [], [], [], [], [], []
    for f in faults:
        subj = f['params']['body']['id'] if f['kind'] == 'add_object' else f['subject']
        d = next((x for x in diffs if x['kind'] == f['expect'] and x['subject'] == subj), None)
        if d is None:
            below.append(dict(fault=f['kind'], subject=subj))
            continue
        ob, why = observable(d, sim_real, measured_loads)
        hit = next((i for i, r in enumerate(reports) if i not in used and r['kind'] == f['expect']
                    and r['subject'] == subj and r['time_s'] >= f['time_s']
                    and (time_tol_s is None or r['time_s'] - f['time_s'] <= time_tol_s)), None)
        if hit is not None:
            used.add(hit)
            delay = reports[hit]['time_s'] - f['time_s']
            delays.append(delay)
            row = dict(fault=f['kind'], subject=subj, delay_s=delay)
            if responses is not None:
                got = responses.get(hit)
                good = got in RESPONSES and RESPONSES.index(got) <= RESPONSES.index(EXPECTED[f['expect']])
                row.update(response=got, response_ok=good)
                resp.append(good)
            caught.append(row)
        elif ob is False:
            gaps.append(dict(fault=f['kind'], subject=subj, why=why))
        else:
            missed.append(dict(fault=f['kind'], subject=subj, observable=ob, why=why))
    false_alarms = [r for i, r in enumerate(reports) if i not in used]
    n_obs = len(caught) + len(missed)
    return dict(caught=caught, missed=missed, coverage_gaps=gaps, below_threshold=below, false_alarms=false_alarms,
                unjudged=truth['unjudged'], delays_s=delays,
                rates=dict(caught_of_observable=None if not n_obs else len(caught) / n_obs,
                           response_ok=None if not resp else sum(resp) / len(resp),
                           worst_delay_s=max(delays) if delays else None))


def perfect_monitor(sim_real, twin, thresholds, time_s, measured_loads=None):
    """The reference monitor: reports every observable difference at once. A real monitor is compared with it; a
    scenario this one cannot catch needs more cameras, not a better model."""
    out = []
    for d in differences(sim_real, twin, thresholds)['differences']:
        if observable(d, sim_real, measured_loads)[0]:
            out.append(event(d['kind'], d['subject'], time_s, 'reference monitor', d.get('magnitude')))
    return out


def experiment(bodies, loads, camera_sets, threshold_sets, fault_sets, monitor=perfect_monitor, measured_loads=None,
               report_time_s=None):
    """Camera mixes and event thresholds are FOUND, not guessed (Dustin 2026-12-24: "we will need to experiment with
    scenarios in realitySim to be able to determine something like that, guessing does not make sense").
    Runs every camera set x threshold set x fault set: builds simReal and the twin, injects the faults, lets the
    monitor report, scores. camera_sets / threshold_sets / fault_sets: {name: ...}. monitor(sim_real, twin,
    thresholds, time_s, measured_loads) -> events; the default is the reference monitor, which gives what each
    camera mix COULD catch (its ceiling), so differences between rows are due to cameras and thresholds alone.
    -> rows, one per combination, every one kept."""
    rows = []
    for cn, cams in camera_sets.items():
        for tn, th in threshold_sets.items():
            for fn, faults in fault_sets.items():
                real, twin = pair(world(bodies, cams, loads))
                for f in faults:
                    inject(real, f)
                t = report_time_s if report_time_s is not None else max([f['time_s'] for f in faults] or [0.0])
                sc = score(faults, monitor(real, twin, th, t, measured_loads), real, twin, th, measured_loads)
                rows.append(dict(cameras=cn, thresholds=tn, faults=fn, injected=len(faults),
                                 caught=len(sc['caught']), missed=len(sc['missed']),
                                 coverage_gaps=[g['subject'] for g in sc['coverage_gaps']],
                                 below_threshold=[b['subject'] for b in sc['below_threshold']],
                                 false_alarms=len(sc['false_alarms']), unjudged=sc['unjudged'],
                                 worst_delay_s=sc['rates']['worst_delay_s']))
    return rows


assert set(FAULTS.values()) == set(EVENT_KINDS)
