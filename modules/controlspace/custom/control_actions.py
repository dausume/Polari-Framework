"""
@module controlspace.custom.control_actions

cs-9 (CONTROL_SPACE_PLAN), first part: the layer ABOVE the loops. Classical control is the instincts level (Dustin
2026-12-27); what learns or plans above it (the Assembly Orchestrator's agents) acts by moving the loops' SETPOINTS
and reads what the loops REPORT. This module states that interface as data, built from the rows that already exist,
so nothing about a loop is described twice:

  the action space        one number per loop: its setpoint, scaled so -1..+1 is the setpoint block's lo..hi
                          (the same range a board refuses commands outside of). `enable` is a separate yes/no
                          per loop, not a number to learn. Gains are NOT actions: they belong to the design.
  the observation space   per loop, from its ControlLoopState report: setpoint and measurement on the same -1..+1
                          scale, the error as a fraction of the range, the output in its own unit, saturated,
                          enabled, the status as one flag each, and whether the last command sent was confirmed.
  what the loop can do    for each loop the latest KEPT run of its design at this revision (rise, settling,
                          overshoot): how fast the instinct is, which the layer above should know rather than
                          rediscover. No kept run = not known (None), never 0.

Unknown stays unknown: a loop with no report yet gives None for every value and `seen` False; a vector for a
network is made only by stating what None becomes (`fill`).

Pure: rows in, dicts and lists out. The commands made here are control_state.command dicts; how they travel (wire
frame, gateway, bus) is the same path as any other command.
"""
import json
import math

from controlspace.custom import control_sim as CS
from controlspace.custom import control_state as ST

OUTSIDE = ('refuse', 'clip')
PER_LOOP = ('setpoint', 'measurement', 'error', 'output', 'saturated', 'enabled') + tuple('status_' + s for s in ST.STATUS) \
    + ('confirmed',)


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _rows(manager, cls):
    table = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(table.values())


def _response(manager, design, rev):
    """The latest kept STEP TRIAL of this design at this revision -> its metrics, or None. A tuning run is not
    used: its best candidate is another set of gains until it is applied, and applying makes a new revision."""
    runs = [r for r in _rows(manager, 'ControlRun') if _g(r, 'design_name') == design and _g(r, 'design_rev') == rev
            and _g(r, 'kind') == 'step-response']       # a tuning run's best is NOT this revision's gains
    runs = [r for r in runs if json.loads(_g(r, 'metrics_json') or '{}')]
    if not runs:
        return None
    def number(x):
        tail = str(_g(x, 'name')).rpartition(':')[2]
        return int(tail) if tail.isdigit() else 0
    r = max(runs, key=lambda x: (str(_g(x, 'ran_at') or ''), number(x)))
    m = json.loads(_g(r, 'metrics_json'))
    return dict(run=_g(r, 'name'), kind=_g(r, 'kind'), verdict=_g(r, 'verdict'), control_plant=_g(r, 'control_plant_name'),
                rise_s=m.get('rise_s'), settling_s=m.get('settling_s'), overshoot=m.get('overshoot'))


def loop_entry(manager, binding_name):
    """One loop of the space, from its ControlBinding row and the design that row names."""
    row = next((r for r in _rows(manager, 'ControlBinding') if _g(r, 'name') == binding_name), None)
    if row is None:
        raise ValueError("no ControlBinding named '%s'" % binding_name)
    design = CS.design_specs(manager, _g(row, 'design_name'))
    lo, hi = ST.setpoint_limits(design)
    if lo is None or hi is None or not lo < hi:
        raise ValueError("loop '%s': design '%s' states no lo / hi on its setpoint block. An action is a place in "
                         'that range, so a loop without one cannot be acted on' % (_g(row, 'loop_name'), design['name']))
    sp = next(s for s in design['specs'].values() if s['kind'] == 'setpoint')
    outs = [design['specs'][n]['params'] for n in design['outputs']]
    return dict(loop=_g(row, 'loop_name'), binding=binding_name, device_id=_g(row, 'device_id'), design=design['name'],
                design_rev=design['revision'], period_s=design['period_s'], unit=sp['params'].get('unit'),
                lo=float(lo), hi=float(hi), output_unit=outs[0].get('unit') if len(outs) == 1 else None,
                response=_response(manager, design['name'], design['revision']))


def space(manager, binding_names):
    """The action and observation spaces of a set of loops, in the order given.
    -> dict(loops, actions [dict(index, loop, unit, lo, hi)], observations [dict(index, loop, field, unit, scale)])"""
    if not binding_names:
        raise ValueError('name the bindings whose loops make up the space')
    loops = [loop_entry(manager, n) for n in binding_names]
    names = [l['loop'] for l in loops]
    twice = sorted({n for n in names if names.count(n) > 1})
    if twice:
        raise ValueError('loop name(s) %s appear in more than one binding: a command would not know which' % ', '.join(twice))
    actions = [dict(index=i, loop=l['loop'], unit=l['unit'], lo=l['lo'], hi=l['hi']) for i, l in enumerate(loops)]
    obs = []
    for l in loops:
        for f in PER_LOOP:
            unit, scale = None, 'flag'
            if f in ('setpoint', 'measurement'):
                unit, scale = l['unit'], '-1..+1 over lo..hi'
            elif f == 'error':
                unit, scale = l['unit'], 'fraction of hi - lo'
            elif f == 'output':
                unit, scale = l['output_unit'], 'its own unit, not scaled'
            obs.append(dict(index=len(obs), loop=l['loop'], field=f, unit=unit, scale=scale))
    return dict(loops=loops, actions=actions, observations=obs)


def to_setpoint(entry, a):
    """-1..+1 -> the setpoint in its unit."""
    return entry['lo'] + (a + 1.0) * 0.5 * (entry['hi'] - entry['lo'])


def to_action(entry, value):
    """A value in the setpoint's unit -> its place on -1..+1 (beyond that when it is outside lo..hi)."""
    return 2.0 * (value - entry['lo']) / (entry['hi'] - entry['lo']) - 1.0


def commands(sp, vector, next_ids, outside, enable=None):
    """An action -> the commands to send. vector: one number per loop in the space's order, or None for a loop not
    commanded this step. next_ids: {loop: the command number to use}. enable: {loop: True | False} for the loops
    whose enable changes. outside (stated): what to do with a number beyond -1..+1: 'refuse' the whole action, or
    'clip' it to the range and say so. -> dict(commands [control_state.command], clipped [loop], setpoints {loop: value})"""
    if outside not in OUTSIDE:
        raise ValueError('state outside: refuse (an action beyond -1..+1 is an error) or clip (held to the range, and reported)')
    if len(vector) != len(sp['loops']):
        raise ValueError('the action has %d numbers; the space has %d loops' % (len(vector), len(sp['loops'])))
    enable = dict(enable or {})
    unknown = sorted(set(enable) - {l['loop'] for l in sp['loops']})
    if unknown:
        raise ValueError('enable names loop(s) not in the space: %s' % ', '.join(unknown))
    wrong = sorted(k for k, v in enable.items() if not isinstance(v, bool))
    if wrong:
        raise ValueError('enable is true or false; not so for: %s' % ', '.join(wrong))
    out, clipped, setpoints = [], [], {}
    for entry, a in zip(sp['loops'], vector):
        loop, value = entry['loop'], None
        if a is not None:
            if not isinstance(a, (int, float)) or isinstance(a, bool) or not math.isfinite(a):
                raise ValueError("action for loop '%s' is not a finite number: %r" % (loop, a))
            if abs(a) > 1.0:
                if outside == 'refuse':
                    raise ValueError("action for loop '%s' is %r, beyond -1..+1 (its range is %g to %g %s)"
                                     % (loop, a, entry['lo'], entry['hi'], entry['unit'] or ''))
                a = max(-1.0, min(1.0, a))
                clipped.append(loop)
            value = min(max(to_setpoint(entry, float(a)), entry['lo']), entry['hi'])
            setpoints[loop] = value
        if value is None and loop not in enable:
            continue
        if loop not in next_ids:
            raise ValueError("no command number for loop '%s'" % loop)
        out.append(ST.command(loop, next_ids[loop], setpoint=value, enable=enable.get(loop)))
    return dict(commands=out, clipped=clipped, setpoints=setpoints)


def observe(sp, reports, sent=None):
    """The loops' latest reports -> the observation. reports: {loop: ControlLoopState report dict} (a loop with no
    report yet is absent). sent: {loop: (command number, the board start it was sent into)} for the confirmation
    flag. -> dict(values [number or None], seen {loop: bool}, names [..]). None = not known."""
    sent = dict(sent or {})
    values, seen = [], {}
    for entry in sp['loops']:
        loop = entry['loop']
        r = reports.get(loop)
        seen[loop] = r is not None
        if r is None:
            values += [None] * len(PER_LOOP)
            continue
        lacking = sorted(k for k in ('setpoint', 'measurement', 'error', 'output', 'saturated', 'enable', 'status',
                                     'boot_session', 'last_command_id', 'last_command_result') if k not in r)
        if lacking:
            raise ValueError("the report of loop '%s' lacks %s: a report is a whole ControlLoopState" % (loop, ', '.join(lacking)))
        span = entry['hi'] - entry['lo']
        conf = None
        if loop in sent:
            c = ST.confirmed(r, sent[loop][0], sent[loop][1])
            conf = None if c is None else 1.0 if c else 0.0
        values += [to_action(entry, r['setpoint']), to_action(entry, r['measurement']), r['error'] / span, r['output'],
                   1.0 if r['saturated'] else 0.0, 1.0 if r['enable'] else 0.0]
        values += [1.0 if r['status'] == s else 0.0 for s in ST.STATUS]
        values.append(conf)
    return dict(values=values, seen=seen, names=['%s.%s' % (o['loop'], o['field']) for o in sp['observations']])


def vector(observation, fill):
    """The observation as plain numbers for a network. fill (stated): what a value that is not known becomes;
    `known` says, per entry, whether it was."""
    if not isinstance(fill, (int, float)) or isinstance(fill, bool) or not math.isfinite(fill):
        raise ValueError('state fill, the number an unknown value becomes (the `known` flags say which were)')
    return dict(vector=[float(fill) if v is None else float(v) for v in observation['values']],
                known=[0.0 if v is None else 1.0 for v in observation['values']])
