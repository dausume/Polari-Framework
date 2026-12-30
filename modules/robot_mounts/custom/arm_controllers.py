"""
@module robot_mounts.custom.arm_controllers

SWAPPABLE CONTROLLERS FOR AN ARM (Dustin 2026-12-28). The arm's state and how it is measured stay the same; what is
swapped is the controller (a RoboticArmController row): the axes it commands, the loop design on each, the actions
it offers, and its own state.

  read(manager, name)                 one controller row, checked against the arm's mounts and the designs
  ArmControllers(...)                 the controllers of one arm on a gateway:
      activate(name)                  the switching rule (below) -> dict(ok, why)
      act(action, **params)           a defined action of the ACTIVE controller -> the goals {loop: where to be}, for a
                                      device agent (assembly_orchestrator MoveAgent) with this controller's rates
      facts()                         which is active, each controller's kept state, what is loaded on each loop
  controllers_of(manager, arm_ref)    the door: every controller of an arm, each checked

THE SWITCHING RULE. A controller is changed only when nothing is in motion that the change touches:
  - every axis either controller commands is at rest: its loop off, or on and within the stated settle of its setpoint;
  - no drive unit shared by such an axis is changing joint or in fault;
  - every design the new controller needs can be loaded on its loop (the loader's own refusals: travel, period).
Everything is checked first; only then are designs loaded, and only where the design differs. If a load fails part
way, the loops already changed are put back and the old controller stays active. The outgoing controller's state is
kept for its return.

An action is a LINEAR map from its parameters to changes of the axes' desired places, valid where the row says
(`valid_at`). "Move the head 3 mm left" is such a map taken at a pose; it is not kinematics, and outside its stated
range it is refused rather than extrapolated. Goals start from where each axis is WANTED now (its setpoint while its
loop is on, else where it stands), and a goal outside the loop's travel is refused.

Stated limits: a command sent to a loop OUTSIDE the active controller's scope is not refused at the gateway (only
act() keeps to the scope); a real drive unit has no loader yet (controlspace load_design), so swapping designs works on
the twin only; a design is loaded with empty controller state.
"""
import json
import math

from polariNoCode.analysis_calls import read_only
from robot_mounts.custom import mount_map as MM

CLASS = 'RoboticArmController'


def _json(name, field, text, kind):
    try:
        v = json.loads(text or ('[]' if kind is list else '{}'))
    except ValueError:
        raise ValueError("controller '%s': %s is not JSON" % (name, field))
    if not isinstance(v, kind):
        raise ValueError("controller '%s': %s is not a %s" % (name, field, 'list' if kind is list else 'JSON object'))
    return v


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def arm_loops(manager, arm_ref):
    """{axis: dict(loop, binding, mount)} of an arm's mounts (a mount with no binding has loop None)."""
    out = {}
    for r in MM._rows(manager, 'RoboticJointMount'):
        if MM._g(r, 'arm_ref') == arm_ref and arm_ref:
            b = MM._g(r, 'binding_ref') or ''
            row = next((x for x in MM._rows(manager, 'ControlBinding') if MM._g(x, 'name') == b), None) if b else None
            out[MM._g(r, 'axis_ref')] = dict(loop=(MM._g(row, 'loop_name') or None) if row is not None else None, binding=b,
                                             mount=MM._g(r, 'name'), unit=MM._g(r, 'drive_unit_instance') or '')
    if not out:
        raise ValueError("no RoboticJointMount states arm_ref '%s'" % arm_ref)
    return out


def read(manager, name, check_designs=True):
    """A RoboticArmController row, checked -> dict(name, arm, axes, designs, rates, tolerance, actions {name: ...},
    state {key: value}, state_meta, whole_arm, source)."""
    row = next((r for r in MM._rows(manager, CLASS) if MM._g(r, 'name') == name), None)
    if row is None:
        raise ValueError("no RoboticArmController named '%s'" % name)
    arm = MM._g(row, 'arm_ref')
    if not arm or not MM._g(row, 'source'):
        raise ValueError("controller '%s' does not state its %s" % (name, 'arm_ref' if not arm else 'source'))
    loops = arm_loops(manager, arm)
    axes = _json(name, 'axes_json', MM._g(row, 'axes_json'), list)
    if not axes or len(set(axes)) != len(axes):
        raise ValueError("controller '%s' names the axes it commands, each once" % name)
    for a in axes:
        if a not in loops:
            raise ValueError("controller '%s' commands axis '%s', which no mount of arm '%s' drives" % (name, a, arm))
        if not loops[a]['loop']:
            raise ValueError("controller '%s': axis '%s' has no loop (its mount names no binding)" % (name, a))
    given = {f: _json(name, f + '_json', MM._g(row, f + '_json'), dict) for f in ('designs', 'rates', 'tolerance', 'state')}
    for f in ('designs', 'rates', 'tolerance'):
        missing, extra = sorted(set(axes) - set(given[f])), sorted(set(given[f]) - set(axes))
        if missing or extra:
            raise ValueError("controller '%s': %s is stated for exactly its axes%s%s" % (
                name, f, '; missing: ' + ', '.join(missing) if missing else '', '; not its axes: ' + ', '.join(extra) if extra else ''))
    for f in ('rates', 'tolerance'):
        for a, v in given[f].items():
            MM._pos("controller '%s': %s of %s" % (name, f, a), v)
    if check_designs:
        from controlspace.custom import control_sim as CS
        for a, d in sorted(given['designs'].items()):
            CS.design_specs(manager, d)                    # refuses a design that is not there or does not hold together
    state, meta = {}, {}
    for k, e in given['state'].items():
        if not isinstance(e, dict) or 'value' not in e or 'unit' not in e:
            raise ValueError("controller '%s': state '%s' is {unit, value, description}" % (name, k))
        state[k], meta[k] = e['value'], dict(unit=e.get('unit'), description=e.get('description', ''))
    actions = {}
    for a in _json(name, 'actions_json', MM._g(row, 'actions_json'), list):
        an = a.get('name') if isinstance(a, dict) else None
        if not an or an in actions:
            raise ValueError("controller '%s': every action has its own name" % name)
        if not a.get('source'):
            raise ValueError("controller '%s', action '%s': state where its map came from (source)" % (name, an))
        params = a.get('params') or {}
        for p, e in params.items():
            if not isinstance(e, dict) or not _number(e.get('lo')) or not _number(e.get('hi')) or not e['lo'] <= e['hi'] or 'unit' not in e:
                raise ValueError("controller '%s', action '%s': parameter '%s' states unit, lo and hi" % (name, an, p))
        moves = a.get('moves') or {}
        if not moves:
            raise ValueError("controller '%s', action '%s' moves no axis" % (name, an))
        for ax, m in moves.items():
            if ax not in axes:
                raise ValueError("controller '%s', action '%s' moves axis '%s', outside the controller's scope" % (name, an, ax))
            if not isinstance(m, dict) or not m or any(p not in params or not _number(g) for p, g in m.items()):
                raise ValueError("controller '%s', action '%s': the move of '%s' is {parameter: loop units per unit}, over its "
                                 "own parameters" % (name, an, ax))
        for ax, rng in (a.get('valid_at') or {}).items():
            if ax not in loops or not isinstance(rng, list) or len(rng) != 2 or not all(_number(x) for x in rng) or rng[0] > rng[1]:
                raise ValueError("controller '%s', action '%s': valid_at of '%s' is [lo, hi] for an axis of the arm" % (name, an, ax))
        for k, p in (a.get('adds') or {}).items():
            if k not in state or p not in params or not _number(state[k]):
                raise ValueError("controller '%s', action '%s': adds %s to state '%s', which must be its own parameter and a "
                                 "number of its own state" % (name, an, p, k))
        actions[an] = dict(name=an, description=a.get('description', ''), params=params, moves=moves, valid_at=a.get('valid_at') or {},
                           adds=a.get('adds') or {}, source=a['source'])
    return dict(name=name, arm=arm, axes=list(axes), designs=given['designs'], rates=given['rates'], tolerance=given['tolerance'],
                actions=actions, state=state, state_meta=meta, whole_arm=set(axes) == set(loops), source=MM._g(row, 'source'),
                loops={a: loops[a]['loop'] for a in axes})


class ArmControllers:
    """The controllers of one arm on one gateway.

    settle: {axis: how close, in its loop's unit, a loop that is on must be to its setpoint to count as at rest}, for
    every axis any controller commands. load(loop, design): puts a design on a loop, raising ValueError with the
    reason if it cannot (controlspace.custom.control_gateway.load_design bound to the device side)."""

    def __init__(self, manager, arm_ref, gateway, settle, load):
        names = sorted(MM._g(r, 'name') for r in MM._rows(manager, CLASS) if MM._g(r, 'arm_ref') == arm_ref and arm_ref)
        if not names:
            raise ValueError("no RoboticArmController states arm_ref '%s'" % arm_ref)
        self.arm, self.gw, self.load = arm_ref, gateway, load
        self.ctl = {n: read(manager, n) for n in names}
        self.axis_loops = arm_loops(manager, arm_ref)
        self.links = {ln.state['name']: ln for ln in gateway.links.values()}
        used = sorted({a for c in self.ctl.values() for a in c['axes']})
        for a in used:
            if self.axis_loops[a]['loop'] not in self.links:
                raise ValueError("axis '%s': its loop '%s' is not on this gateway" % (a, self.axis_loops[a]['loop']))
            MM._pos("settle of axis '%s'" % a, (settle or {}).get(a))
        self.settle = {a: float(settle[a]) for a in used}
        self.active, self.state, self.swaps, self.log = '', {n: dict(c['state']) for n, c in self.ctl.items()}, 0, []

    def _link(self, axis):
        return self.links[self.axis_loops[axis]['loop']]

    def _not_at_rest(self, axes):
        why = []
        for a in sorted(axes):
            ln, s = self._link(a), self._link(a).state
            if s['enable'] and not (_number(s['error']) and abs(s['error']) <= self.settle[a]):
                why.append('%s is still moving (%g from its setpoint; at rest is within %g)' % (a, s['error'], self.settle[a]))
            if ln.fault:
                why.append('the loop of %s is in fault' % a)
            unit = self.axis_loops[a]['unit']
            su = self.gw.shared.get(unit) if unit else None
            if su is not None and su.phase != 'steady':
                why.append("drive unit '%s' of %s is %s" % (unit, a, 'in fault' if su.phase == 'fault' else 'changing joint'))
        return why

    def activate(self, name):
        """Make `name` the active controller, by the switching rule. -> dict(ok, why, loaded [loops whose design changed])"""
        if name not in self.ctl:
            return dict(ok=False, why="arm '%s' has no controller '%s'" % (self.arm, name), loaded=[])
        if name == self.active:
            return dict(ok=True, why='already active', loaded=[])
        new, old = self.ctl[name], self.ctl.get(self.active)
        touched = set(new['axes']) | set(old['axes'] if old else ())
        why = self._not_at_rest(touched)
        if why:
            return dict(ok=False, why='; '.join(why), loaded=[])
        done = []
        try:
            for a in new['axes']:
                ln = self._link(a)
                if ln.state['design'] != new['designs'][a]:
                    before = ln.state['design']
                    self.load(ln.state['name'], new['designs'][a])
                    done.append((ln.state['name'], before))
        except ValueError as exc:
            for loop, before in reversed(done):                # put back what was changed: the old controller stays
                self.load(loop, before)
            return dict(ok=False, why='%s; nothing was changed' % exc, loaded=[])
        self.active, self.swaps = name, self.swaps + 1
        self.log.append((name, [l for l, _b in done]))
        return dict(ok=True, why='', loaded=[l for l, _b in done])

    def act(self, action, **params):
        """A defined action of the active controller -> dict(ok, why, goals {loop: where to be}, rates, tolerance, by
        {axis: change}). Nothing is sent: the goals go to a device agent, with this controller's rates and tolerance."""
        no = lambda why: dict(ok=False, why=why, goals={}, by={})
        c = self.ctl.get(self.active)
        if c is None:
            return no('no controller is active')
        a = c['actions'].get(action)
        if a is None:
            return no("controller '%s' has no action '%s' (it offers: %s)" % (c['name'], action, ', '.join(sorted(c['actions'])) or 'none'))
        missing, extra = sorted(set(a['params']) - set(params)), sorted(set(params) - set(a['params']))
        if missing or extra:
            return no("action '%s' takes exactly: %s" % (action, ', '.join(sorted(a['params']))))
        for p, e in a['params'].items():
            if not _number(params[p]) or not e['lo'] <= params[p] <= e['hi']:
                return no("%s = %r is outside %g to %g %s, where action '%s' is defined" % (p, params[p], e['lo'], e['hi'], e['unit'], action))
        for ax, (lo, hi) in sorted(a['valid_at'].items()):
            y = self._link(ax).state['measurement'] if self.axis_loops[ax]['loop'] in self.links else None
            if not _number(y) or not lo <= y <= hi:
                return no("action '%s' holds while %s is between %g and %g; it stands at %r" % (action, ax, lo, hi, y))
        goals, by = {}, {}
        for ax, m in sorted(a['moves'].items()):
            ln, s = self._link(ax), self._link(ax).state
            start = s['setpoint'] if s['enable'] else s['measurement']
            if not _number(start):
                return no('where %s stands is not known' % ax)
            by[ax] = sum(g * params[p] for p, g in m.items())
            goal = start + by[ax]
            if not ln.limits[0] <= goal <= ln.limits[1]:
                return no("action '%s' would put %s at %g, outside its travel %g to %g under design '%s'"
                          % (action, ax, goal, ln.limits[0], ln.limits[1], s['design']))
            goals[s['name']] = goal
        for k, p in a['adds'].items():
            self.state[c['name']][k] += params[p]
        loops = {ax: c['loops'][ax] for ax in a['moves']}
        return dict(ok=True, why='', goals=goals, by=by, rates={loops[ax]: c['rates'][ax] for ax in loops},
                    tolerance={loops[ax]: c['tolerance'][ax] for ax in loops}, source=a['source'])

    def facts(self):
        c = self.ctl.get(self.active)
        return dict(arm=self.arm, active=self.active, swaps=self.swaps, scope=list(c['axes']) if c else [],
                    whole_arm=bool(c and c['whole_arm']), actions=sorted(c['actions']) if c else [],
                    state={n: dict(s) for n, s in sorted(self.state.items())}, controllers=sorted(self.ctl),
                    loaded={a: self._link(a).state['design'] for a in sorted(self.settle)})


@read_only
def controllers_of(manager, arm_ref='', **_):
    """Every controller of one arm: its scope, designs, actions and own state; one that does not hold together is
    listed with the reason."""
    def run():
        names = sorted(MM._g(r, 'name') for r in MM._rows(manager, CLASS) if MM._g(r, 'arm_ref') == arm_ref and arm_ref)
        if not names:
            raise ValueError("no RoboticArmController states arm_ref '%s'" % arm_ref)
        good, wrong = [], {}
        for n in names:
            try:
                c = read(manager, n)
                good.append(dict(name=n, axes=c['axes'], whole_arm=c['whole_arm'], designs=c['designs'], rates=c['rates'],
                                 tolerance=c['tolerance'], state=c['state'], source=c['source'],
                                 actions=[dict(name=a['name'], description=a['description'], params=a['params'],
                                               moves=a['moves'], valid_at=a['valid_at'], source=a['source'])
                                          for a in c['actions'].values()]))
            except ValueError as exc:
                wrong[n] = str(exc)
        return dict(ok=True, arm=arm_ref, controllers=good, refused=wrong)
    return MM._answer(run)
