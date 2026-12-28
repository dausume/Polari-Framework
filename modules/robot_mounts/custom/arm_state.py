"""
@module robot_mounts.custom.arm_state

THE ARM'S STATE OBJECT (Dustin 2026-12-28): for one arm, which joints each drive unit can be switched onto, which
joint each unit is on now, which joints are locked, and which joints are DIRECTLY MOUNTED (the unit at the joint:
nothing to select). Kept as one RoboticArmState row per arm.

Two sources, never mixed up:
  the mount rows      what CAN be: the joints, their variant, which physical unit reaches which joints
  the live report     what IS: a gateway's facts()['shared'] (controlspace SharedUnit: on, takes_commands, phase,
                      each lock's report)
Without a live report a switched joint is `not-known`: a joint is never taken as locked because nobody said otherwise.

  arm_state(manager, arm_ref, shared=None, as_of='', live_source='')   -> the state as a dict
  keep(manager, arm_ref, shared, as_of, live_source)                   -> the same, written to the arm's row when
                                                                          it differs from what the row holds
  arm_state_now(manager, arm_ref)                                      the door: the kept row, or the rows-only state
"""
import json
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


def arm_state(manager, arm_ref, shared=None, as_of='', live_source=''):
    """-> dict(arm, as_of, live_source, joints [...], units [...], directly_mounted [axes], hazards [words]).
    shared: a gateway's facts()['shared'] ({unit instance: facts}) or None."""
    names = sorted(MM._g(r, 'name') for r in MM._rows(manager, 'RoboticJointMount') if MM._g(r, 'arm_ref') == arm_ref and arm_ref)
    if not names:
        raise ValueError("no RoboticJointMount states arm_ref '%s'" % arm_ref)
    mounts = [MM.read(manager, n) for n in names]
    axes = [m['axis'] for m in mounts]
    if len(set(axes)) != len(axes):
        raise ValueError('an axis is driven by more than one mount: %s' % sorted(a for a in set(axes) if axes.count(a) > 1))
    groups = MM.shared_units(mounts)
    if shared and not live_source:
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
        joints.append(dict(axis=m['axis'], mount=m['name'], variant=m['variant'], directly_mounted=m['variant'] == 'drive-at-joint',
                           drive_unit=m['drive_unit'], unit=unit, selectable_by=[unit] if switched else [], loop=loop,
                           state=state, locked=locked))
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
    return dict(arm=arm_ref, as_of=str(as_of or ''), live_source=str(live_source or '') if shared else '',
                joints=joints, units=[units[k] for k in sorted(units)],
                directly_mounted=[j['axis'] for j in joints if j['directly_mounted']], hazards=hazards)


def _fields(st):
    return dict(name=st['arm'], arm_ref=st['arm'], joints_json=json.dumps(st['joints']), units_json=json.dumps(st['units']),
                as_of=st['as_of'], live_source=st['live_source'], notes='')


def keep(manager, arm_ref, shared=None, as_of='', live_source=''):
    """The arm's state, written to its RoboticArmState row when the joints or units differ from what the row holds
    (so calling it every period writes only on a change). -> dict(changed, state)."""
    st = arm_state(manager, arm_ref, shared, as_of, live_source)
    f = _fields(st)
    row = next((r for r in MM._rows(manager, CLASS) if MM._g(r, 'name') == arm_ref), None)
    same = row is not None and all(MM._g(row, k) == f[k] for k in ('joints_json', 'units_json', 'live_source'))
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
                    joints=joints, units=units, directly_mounted=[j['axis'] for j in joints if j.get('directly_mounted')])
    return MM._answer(run)
