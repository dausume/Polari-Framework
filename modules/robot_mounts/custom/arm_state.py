"""
@module robot_mounts.custom.arm_state

THE ARM'S STATE OBJECT (Dustin 2026-12-28): for one arm, which joints each drive unit can be switched onto, which
joint each unit is on now, which joints are locked, and which joints are DIRECTLY MOUNTED (the unit at the joint:
nothing to select). Kept as one RoboticArmState row per arm.

Two sources, never mixed up:
  the mount rows      what CAN be: the joints, their variant, which physical unit reaches which joints
  the live report     what IS: a gateway's facts()['shared'] (controlspace SharedUnit: on, takes_commands, phase,
                      each lock's report)
  the loops' reports  where each joint IS and where it is WANTED: the ControlLoopState reports of the joints' loops
                      (the same objects that travel the wire): measurement = known, setpoint = desired while the
                      loop is on. The sensors are read whether or not the loop is on, so a joint moved from
                      outside (a hand, a test's applied force) shows in `known` all the same.
Without a live report a switched joint is `not-known`: a joint is never taken as locked because nobody said otherwise.

Per joint, then: `known` / `desired` (the loop's own unit: the drive unit's output shaft, rad) and, where the mount
is not coupled to another axis and its zero is known, `known_at_axis` / `desired_at_axis`; `error`; `enabled`;
`pending`, the actions under way or asked for to reach the desired state (a change of joint's current step, and
whatever the caller says is planned); and two flags judged against a STATED tolerance: `off_target` (loop on, but
the joint is not where it is wanted: something holds or pushes it) and `moved_unasked` (loop off, and the joint is
not where it was left: `rest_at` is kept in the row from the moment the loop went off).

  arm_state(manager, arm_ref, shared=None, as_of='', live_source='')   -> the state as a dict
  keep(manager, arm_ref, shared, as_of, live_source)                   -> the same, written to the arm's row when
                                                                          it differs from what the row holds
  arm_state_now(manager, arm_ref)                                      the door: the kept row, or the rows-only state
"""
import json
import math
from types import SimpleNamespace

from polariNoCode.analysis_calls import read_only
from robot_mounts.custom import mount_map as MM

STATES = ('always-connected', 'selected', 'locked', 'engaged-locked', 'changing', 'free', 'not-known')
CLASS = 'RoboticArmState'


def _loop_of(manager, binding):
    """The loop a mount's binding names, or None (no binding, or no such row): read from the row, nothing else."""
    row = next((r for r in MM._rows(manager, 'ControlBinding') if MM._g(r, 'name') == binding), None) if binding else None
    return (MM._g(row, 'loop_name') or None) if row is not None else None


def _joint_state(loop, u):
    """A switched joint's state from its unit's live report."""
    if u is None or loop is None or loop not in (u.get('loops') or ()):
        return 'not-known', None
    locked = (u.get('locked') or {}).get(loop)
    locked = locked if isinstance(locked, bool) else None
    step = u.get('step')
    if u.get('phase') == 'shifting' and (loop == u.get('on') or (step and step[1] == loop)):
        return 'changing', locked
    if u.get('takes_commands') == loop and u.get('phase') == 'steady':
        return 'selected', locked
    if locked is None:
        return 'not-known', None
    if u.get('on') == loop or u.get('engaged') == loop:
        # a unit in fault that still holds the joint it is on (loop on, lock open) is not `free`; it is not
        # `selected` either, since it takes no commands
        return ('engaged-locked' if locked else 'changing' if u.get('phase') != 'steady' else 'free'), locked
    return ('locked' if locked else 'free'), locked


def _num(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def _motion(m, trans, loop, loops, rest, tol, actions, unit_facts):
    """The known / desired part of one joint from its loop's report."""
    rep = (loops or {}).get(loop) if loop else None
    out = dict(known=None, desired=None, known_at_axis=None, desired_at_axis=None, error=None, enabled=None, loop_status=None,
               rest_at=None, off_target=None, moved_unasked=None, pending=list((actions or {}).get(m['axis']) or []))
    step = (unit_facts or {}).get('step')
    if step and loop and step[1] == loop:
        out['pending'].insert(0, 'change of joint: %s' % step[0])
    if rep is None:
        return out
    known, enabled = _num(rep.get('measurement')), rep.get('enable') is True
    desired = _num(rep.get('setpoint')) if enabled else None
    to_axis = None
    if trans is not None and not trans['coupling'] and m['zero_offset_rad'] is not None:
        to_axis = lambda shaft: m['zero_offset_rad'] + shaft / (trans['direction'] * trans['ratio'])
    out.update(known=known, desired=desired, enabled=enabled, loop_status=rep.get('status'),
               error=None if known is None or desired is None else desired - known,
               known_at_axis=None if known is None or to_axis is None else to_axis(known),
               desired_at_axis=None if desired is None or to_axis is None else to_axis(desired))
    t = (tol or {}).get(m['axis'])
    if enabled:
        if t is not None and out['error'] is not None:
            out['off_target'] = abs(out['error']) > t
    elif known is not None:
        out['rest_at'] = known if rest is None else rest       # where it stood when the loop was first seen off
        if t is not None:
            out['moved_unasked'] = abs(known - out['rest_at']) > t
    return out


def arm_state(manager, arm_ref, shared=None, as_of='', live_source='', loops=None, moved_tolerance=None, actions=None,
              rest=None, controller=None):
    """-> dict(arm, as_of, live_source, joints [...], units [...], directly_mounted [axes], hazards [words]).
    shared: a gateway's facts()['shared'] ({unit instance: facts}) or None. loops: {loop: its ControlLoopState
    report} or None. moved_tolerance: {axis: how far, in the loop's unit, a joint may be from where it is wanted or
    was left before that is flagged}; an axis not stated is not judged. actions: {axis: [words]} planned from above.
    rest: {axis: where the joint stood when its loop went off} from the kept row (keep() passes it)."""
    names = sorted(MM._g(r, 'name') for r in MM._rows(manager, 'RoboticJointMount') if MM._g(r, 'arm_ref') == arm_ref and arm_ref)
    if not names:
        raise ValueError("no RoboticJointMount states arm_ref '%s'" % arm_ref)
    mounts = [MM.read(manager, n) for n in names]
    axes = [m['axis'] for m in mounts]
    if len(set(axes)) != len(axes):
        raise ValueError('an axis is driven by more than one mount: %s' % sorted(a for a in set(axes) if axes.count(a) > 1))
    groups = MM.shared_units(mounts)
    for a, t in (moved_tolerance or {}).items():
        MM._pos("moved_tolerance of axis '%s'" % a, t)
    if (shared or loops) and not live_source:
        raise ValueError('a live report is given without live_source: say where it came from')
    joints, units, hazards = [], {}, []
    for m in mounts:
        switched = m['variant'] == 'switched'
        unit = m['unit_instance'] or None
        loop = _loop_of(manager, m['binding'])
        if switched:
            u = (shared or {}).get(unit)
            state, locked = _joint_state(loop, u)
            if state == 'free':
                hazards.append('axis %s: its lock is reported open and no drive unit is holding it' % m['axis'])
        else:
            state, locked = 'always-connected', None
        try:
            trans = MM.transmission(m)
        except ValueError:
            trans = None
        j = dict(axis=m['axis'], mount=m['name'], variant=m['variant'], directly_mounted=m['variant'] == 'drive-at-joint',
                 drive_unit=m['drive_unit'], unit=unit, selectable_by=[unit] if switched else [], loop=loop,
                 state=state, locked=locked)
        j.update(_motion(m, trans, loop, loops, (rest or {}).get(m['axis']), moved_tolerance, actions,
                         (shared or {}).get(unit) if switched else None))
        if j['moved_unasked']:
            hazards.append('axis %s has moved %g (its loop\'s unit) from where it was left with its loop off: something '
                           'outside moved it' % (m['axis'], j['known'] - j['rest_at']))
        if j['off_target']:
            hazards.append('axis %s is %g (its loop\'s unit) from where it is wanted with its loop on' % (m['axis'], j['error']))
        joints.append(j)
        key = unit or '(the unit of mount %s)' % m['name']
        e = units.setdefault(key, dict(unit=unit, drive_unit=m['drive_unit'], shared=switched and len(groups.get(unit, ())) > 1,
                                       behind_selector=switched, can_select=[], always_on=[], selected='', engaged='',
                                       phase='not-known' if switched else 'steady', why=''))
        (e['can_select'] if switched else e['always_on']).append(m['axis'])
    by_loop = {j['loop']: j['axis'] for j in joints if j['loop']}
    for key, e in units.items():
        u = (shared or {}).get(e['unit']) if e['behind_selector'] else None
        if u is not None:
            e.update(selected=by_loop.get(u.get('takes_commands'), ''), engaged=by_loop.get(u.get('on'), ''),
                     phase=u.get('phase') or 'not-known', why=u.get('why') or '')
            if e['phase'] == 'fault':
                hazards.append('drive unit %s is in fault: %s' % (e['unit'], e['why']))
    return dict(arm=arm_ref, as_of=str(as_of or ''), live_source=str(live_source or '') if (shared or loops) else '',
                joints=joints, units=[units[k] for k in sorted(units)],
                # which controller is active and its own state (arm_controllers.ArmControllers.facts()); the joints
                # above are the same object whichever it is
                controller=None if controller is None else dict(active=controller.get('active', ''), scope=list(controller.get('scope') or []),
                                                                state=dict((controller.get('state') or {}).get(controller.get('active', ''), {})),
                                                                loaded=dict(controller.get('loaded') or {})),
                directly_mounted=[j['axis'] for j in joints if j['directly_mounted']], hazards=hazards)


def _fields(st):
    return dict(name=st['arm'], arm_ref=st['arm'], joints_json=json.dumps(st['joints']), units_json=json.dumps(st['units']),
                controller_json=json.dumps(st['controller'] or {}), as_of=st['as_of'], live_source=st['live_source'], notes='')


_MOVING = ('known', 'desired', 'known_at_axis', 'desired_at_axis', 'error')


def _same(old, new, tol):
    """Is the kept list of joints the same as the new one, a number that only crept within the tolerance aside?"""
    if len(old) != len(new):
        return False
    for a, b in zip(old, new):
        if {k: v for k, v in a.items() if k not in _MOVING} != {k: v for k, v in b.items() if k not in _MOVING}:
            return False
        t = (tol or {}).get(b['axis'])
        for k in ('known', 'desired'):
            if (a.get(k) is None) != (b.get(k) is None):
                return False
            if a.get(k) is not None and (t is None or abs(a[k] - b[k]) > t) and a[k] != b[k]:
                return False
    return True


def keep(manager, arm_ref, shared=None, as_of='', live_source='', loops=None, moved_tolerance=None, actions=None,
         controller=None):
    """The arm's state, written to its RoboticArmState row when it differs from what the row holds: a state, a flag,
    a pending action, or a joint's known or desired place by more than its stated tolerance (so calling it every
    period writes only on a change). Where a joint stood when its loop went off is carried on from the row.
    -> dict(changed, state)."""
    row = next((r for r in MM._rows(manager, CLASS) if MM._g(r, 'name') == arm_ref), None)
    old = json.loads(MM._g(row, 'joints_json') or '[]') if row is not None else []
    rest = {j['axis']: j.get('rest_at') for j in old if j.get('rest_at') is not None and j.get('enabled') is False}
    st = arm_state(manager, arm_ref, shared, as_of, live_source, loops, moved_tolerance, actions, rest, controller)
    f = _fields(st)
    same = row is not None and all(MM._g(row, k) == f[k] for k in ('units_json', 'live_source', 'controller_json')) and _same(old, st['joints'], moved_tolerance)
    if same:
        return dict(changed=False, state=st)
    if row is not None:
        for k, v in f.items():
            setattr(row, k, v)
    elif isinstance(manager, SimpleNamespace):
        if getattr(manager, 'objectTables', None) is None:
            manager.objectTables = {}
        manager.objectTables.setdefault(CLASS, {})[arm_ref] = SimpleNamespace(**f)
    else:
        from robot_mounts import robot_mounts_basis as B
        getattr(B, CLASS)(manager=manager, **f)
    if not isinstance(manager, SimpleNamespace):
        try:
            from polariApiServer.persist_debounce import schedule_persist
            schedule_persist(manager, reason='robot_mounts arm state')
        except Exception:                                  # noqa: BLE001 - a stub manager cannot persist
            pass
    return dict(changed=True, state=st)


@read_only
def arm_state_now(manager, arm_ref='', **_):
    """The arm's kept state (its RoboticArmState row); where none is kept, what the mount rows alone say, with every
    switched joint not-known."""
    def run():
        row = next((r for r in MM._rows(manager, CLASS) if MM._g(r, 'name') == arm_ref and arm_ref), None)
        if row is None:
            return dict(ok=True, kept=False, **arm_state(manager, arm_ref))
        joints, units = json.loads(MM._g(row, 'joints_json') or '[]'), json.loads(MM._g(row, 'units_json') or '[]')
        return dict(ok=True, kept=True, arm=arm_ref, as_of=MM._g(row, 'as_of') or '', live_source=MM._g(row, 'live_source') or '',
                    joints=joints, units=units, directly_mounted=[j['axis'] for j in joints if j.get('directly_mounted')],
                    controller=json.loads(MM._g(row, 'controller_json') or '{}') or None)
    return MM._answer(run)
