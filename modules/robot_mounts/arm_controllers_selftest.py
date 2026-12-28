"""Selftest of robot_mounts.custom.arm_controllers: controllers swapped on one arm while its state object stays the
same: the switching rule, a design loaded on a running loop in the twin, defined actions, controller-own state, and
a single whole-arm controller beside the swappable ones. Host only. Every number is a selftest choice; the action
maps stand in for a Jacobian row and are not kinematics of any arm.
From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.arm_controllers_selftest

Builds on mount_control_selftest (the gateway, two loops, their simulated units).
"""
import contextlib
import io
import json
import sys

with contextlib.redirect_stdout(io.StringIO()):
    from robot_mounts import mount_control_selftest as R
from robot_mounts import robot_mounts_basis as B
from robot_mounts.custom import arm_controllers as AC
from robot_mounts.custom import arm_state as AS

ok = []
M, G, GW = R.M, R.G, R.GW
J = G.J                                              # the drive unit selftest: its designs and numbers
ARM = 'arm-c'
DEVICE = dict(shoulder=3, elbow=4)
SETTLE = dict(shoulder=0.001, elbow=0.001)           # rad at the loop
M.objectTables.setdefault('RoboticArmController', {})


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


check('the mount-control selftest this builds on passes (%d checks)' % len(R.ok), all(R.ok))
# a second design for the same unit: the same cascade with half the position gain and a travel of +/- 0.5 rad
J.design('jm1-precise', 1 / J.F_CTRL, [
    ('pref', 'setpoint', dict(lo=-0.5, hi=0.5, unit='rad'), []), ('p', 'measurement', dict(unit='rad'), []),
    ('v', 'measurement', dict(unit='rad/s'), []), ('i', 'measurement', dict(unit='A'), []),
    ('perr', 'sum', dict(signs=[1, -1]), ['pref', 'p']), ('pk', 'gain', dict(k=J.wp / 2.0), ['perr']),
    ('vel', 'component', dict(design='jm1-velocity', ports=['vref', 'v', 'i']), ['pk', 'v', 'i']),
    ('vq', 'output', dict(actuator='vq', unit='V'), ['vel'])], frac_bits=16)
for axis in ('shoulder', 'elbow'):
    R.row(B.RoboticJointMount, name='c-' + axis, arm_ref=ARM, axis_ref=axis, drive_unit_ref='unit-1', variant='drive-at-joint',
          direction=1, zero_offset_rad=0.0, binding_ref='%s-joint' % axis, source=R.SRC)
    R.row(B.JointMechanicalDriveMount, name='c-%s-d' % axis, mount_ref='c-' + axis, body_on='base', output_on='link', source=R.SRC)
SWING = dict(name='swing', description='turn the shoulder', params=dict(by_rad=dict(unit='rad', lo=-1.0, hi=1.0)),
             moves=dict(shoulder=dict(by_rad=1.0)), source=R.SRC)
HEAD = dict(name='head-left', description='move the head to the left by a small distance',
            params=dict(by_m=dict(unit='m', lo=-0.005, hi=0.005)),
            moves=dict(shoulder=dict(by_m=2.0), elbow=dict(by_m=-4.0)),       # rad per m: stand-ins for a Jacobian row
            valid_at=dict(shoulder=[-0.2, 0.2], elbow=[-0.2, 0.2]), adds=dict(offset_m='by_m'), source=R.SRC)


def controller(name, axes, design, rate, actions, state=None, **k):
    R.row(B.RoboticArmController, **dict(dict(
        name=name, arm_ref=ARM, axes_json=json.dumps(axes), designs_json=json.dumps({a: design for a in axes}),
        rates_json=json.dumps({a: rate for a in axes}), tolerance_json=json.dumps({a: 1.5e-4 for a in axes}),
        actions_json=json.dumps(actions), state_json=json.dumps(state or {}), source=R.SRC), **k))


OFFSET = dict(offset_m=dict(unit='m', value=0.0, description='how far the head has been moved from where precise work began'))
controller('shoulder-only', ['shoulder'], 'jm1-position', 1.0, [SWING])
controller('precise', ['shoulder', 'elbow'], 'jm1-precise', 0.05, [HEAD], OFFSET)
controller('whole-arm', ['shoulder', 'elbow'], 'jm1-position', 1.0, [SWING, HEAD], OFFSET)
door = AC.controllers_of(M, ARM)
by = {c['name']: c for c in door['controllers']}
check('three controllers of one arm, read and checked: one for the shoulder alone, one for precise small moves of both '
      'axes on its own loop design, and one whole-arm controller offering every action. Each states its scope, the '
      'design on each axis, its rates, its actions as maps with the range where they hold, and its own state',
      door['ok'] and door['refused'] == {} and sorted(by) == ['precise', 'shoulder-only', 'whole-arm']
      and by['shoulder-only']['axes'] == ['shoulder'] and by['shoulder-only']['whole_arm'] is False
      and by['whole-arm']['whole_arm'] is True and by['precise']['designs'] == dict(shoulder='jm1-precise', elbow='jm1-precise')
      and by['precise']['state'] == dict(offset_m=0.0) and [a['name'] for a in by['whole-arm']['actions']] == ['swing', 'head-left']
      and AC.controllers_of.polari_read_only is True, door)


def refused(**k):
    base = dict(axes=['shoulder'], design='jm1-position', rate=1.0, actions=[SWING])
    base.update({x: k.pop(x) for x in list(k) if x in base})
    controller('bad', base['axes'], base['design'], base['rate'], base['actions'], **k)
    try:
        return R.bad(lambda: AC.read(M, 'bad'))
    finally:
        del M.objectTables['RoboticArmController']['bad']


check('a controller that does not hold together is refused with the reason: an axis the arm does not have, a design '
      'that is not a row, a rate not stated for one of its axes, an action that moves an axis outside its scope, an '
      'action with no source for its map, a parameter without its range, no source',
      "which no mount of arm 'arm-c' drives" in refused(axes=['wrist'])
      and 'jm1-nope' in refused(design='jm1-nope')
      and 'rates is stated for exactly its axes' in refused(rates_json='{}')
      and "outside the controller's scope" in refused(actions=[HEAD])
      and 'state where its map came from' in refused(actions=[dict(SWING, source='')])
      and 'states unit, lo and hi' in refused(actions=[dict(SWING, params=dict(by_rad=dict(unit='rad')))])
      and 'does not state its source' in refused(source=''))


class Rig(R.Rig):
    def __init__(self, boot):
        R.Rig.__init__(self, boot)
        self.unit = {u.node: u for u in self.seg.drive_units}
        twin = {b['loop_name']: (b['twin'], self.unit[b['drive']['node']]) for b in (GW.read_binding(M, n) for n in R.NAMES)}
        self.loads = []

        def load(loop, design):
            GW.load_design(M, self.link[loop], design, twin_unit=twin[loop][1], twin=twin[loop][0])
            self.loads.append((loop, design))
        self.ac = AC.ArmControllers(M, ARM, self.gw, SETTLE, load)
        self.n = 0

    def go(self, goals, wait=1.5):
        for loop, where in goals.items():
            self.n += 1
            self.gw.receive(G.DEV.command_frame(self.gw.spec, self.n, G.ST.command(loop, self.n, setpoint=where, enable=True),
                                                device_id=DEVICE[loop]))
        self.spin(wait)

    def at(self, loop):
        return self.link[loop].report()['measurement']

    def state(self, t):
        return AS.arm_state(M, ARM, as_of=t, live_source='selftest', loops={l: ln.report() for l, ln in self.link.items()},
                            controller=self.ac.facts())


r = Rig(91)
none = r.ac.act('swing', by_rad=0.1)
a1 = r.ac.activate('shoulder-only')
s1 = r.ac.act('swing', by_rad=0.1)
out = r.ac.act('head-left', by_m=0.001)
wide = r.ac.act('swing', by_rad=2.0)
r.go(s1['goals'])
st1 = r.state('t1')
check('with no controller active no action is offered. `shoulder-only` active: its action `swing` by 0.1 rad gives the '
      'goal %r with this controller\'s rate (%g rad/s), and the loop takes it there (%.4f rad). An action of another '
      'controller is not offered (%r), and a parameter outside the action\'s stated range is refused'
      % (s1['goals'], s1['rates']['shoulder'], r.at('shoulder'), out['why']),
      none['ok'] is False and a1['ok'] and a1['loaded'] == [] and s1['ok'] and abs(s1['goals']['shoulder'] - 0.1) < 1e-9
      and s1['rates'] == dict(shoulder=1.0) and abs(r.at('shoulder') - 0.1) <= 2e-4 and out['ok'] is False
      and "has no action 'head-left'" in out['why'] and wide['ok'] is False and 'outside -1 to 1 rad' in wide['why'], (s1, out, wide))

r.go(dict(shoulder=0.15), wait=0.01)                 # the shoulder is under way
moving = r.ac.activate('precise')
r.spin(1.5)
a2 = r.ac.activate('precise')
rep = r.link['shoulder'].report()
st2 = r.state('t2')
h = r.ac.act('head-left', by_m=0.003)
far = r.ac.act('head-left', by_m=0.01)
r.go(h['goals'], wait=2.0)
st3 = r.state('t3')
same_shape = [sorted(j) for j in st1['joints']] == [sorted(j) for j in st3['joints']]
check('the switching rule: with the shoulder still moving the change is refused (%r). At rest it is made: the design '
      '`jm1-precise` is loaded on both loops, each loop\'s own state object now says so (design %r, travel %r) and its '
      'place has not jumped (%.4f rad). The precise controller\'s action `head-left` by 3 mm maps to %r rad and the '
      'NEWLY LOADED loops carry it out (shoulder %.4f, elbow %.4f rad); 10 mm is outside what the action is defined for. '
      'The arm state is the same object throughout: the same joints with the same fields, only the controller entry '
      'changes (%r -> %r)' % (moving['why'], rep['design'], r.link['shoulder'].limits, st2['joints'][1]['known'], h['by'],
                              r.at('shoulder'), r.at('elbow'), st1['controller']['active'], st3['controller']['active']),
      moving['ok'] is False and 'shoulder is still moving' in moving['why'] and r.ac.facts()['active'] == 'precise'
      and a2['ok'] and a2['loaded'] == ['shoulder', 'elbow'] and rep['design'] == 'jm1-precise' and r.link['shoulder'].limits == (-0.5, 0.5)
      and abs(st2['joints'][1]['known'] - 0.15) <= 2e-4 and h['ok'] and abs(h['by']['shoulder'] - 0.006) < 1e-12
      and abs(h['by']['elbow'] + 0.012) < 1e-12 and h['rates'] == dict(shoulder=0.05, elbow=0.05)
      and abs(r.at('shoulder') - 0.156) <= 2e-4 and abs(r.at('elbow') + 0.012) <= 2e-4 and far['ok'] is False
      and same_shape and st1['controller']['active'] == 'shoulder-only' and st3['controller']['active'] == 'precise'
      and st3['controller']['loaded'] == dict(shoulder='jm1-precise', elbow='jm1-precise'), (moving, a2, h, st3['controller']))

a3 = r.ac.activate('whole-arm')
kept = r.ac.facts()['state']
r.go(r.ac.act('swing', by_rad=0.6)['goals'])          # the shoulder to 0.756 rad: outside the precise design's travel
back = r.ac.activate('precise')
loaded_after = r.ac.facts()['loaded']
blocked = r.ac.act('head-left', by_m=0.001)
r.go(r.ac.act('swing', by_rad=-0.7)['goals'])
a4 = r.ac.activate('precise')
check('a controller keeps its own state while another is active: `precise` has moved the head %.3f m; under `whole-arm` '
      'that is still kept, and it is there when `precise` returns. A change that cannot be completed changes NOTHING: '
      'with the shoulder at %.3f rad, outside the precise design\'s travel, the change is refused (%r), the loops still '
      'run %r and `whole-arm` stays active. The whole-arm controller\'s own `head-left` is refused there too, because '
      'the map only holds near where it was taken. Back inside, the change is made'
      % (kept['precise']['offset_m'], 0.756, back['why'], loaded_after),
      a3['ok'] and abs(kept['precise']['offset_m'] - 0.003) < 1e-12 and kept['whole-arm']['offset_m'] == 0.0
      and back['ok'] is False and 'outside the travel -0.5 to 0.5' in back['why'] and 'nothing was changed' in back['why']
      and loaded_after == dict(shoulder='jm1-position', elbow='jm1-position') and blocked['ok'] is False
      and 'holds while shoulder is between' in blocked['why'] and a4['ok'] and r.ac.facts()['active'] == 'precise'
      and abs(r.ac.facts()['state']['precise']['offset_m'] - 0.003) < 1e-12, (back, loaded_after, blocked, a4))

# ---- swappable controllers beside one large controller, on the same two tasks
def tasks(rig, names):
    """swing the shoulder by 0.1 rad, then move the head 3 mm left; names: which controller does each."""
    for name, (action, params) in zip(names, (('swing', dict(by_rad=0.1)), ('head-left', dict(by_m=0.003)))):
        if not rig.ac.activate(name)['ok']:
            return None
        a = rig.ac.act(action, **params)
        if not a['ok']:
            return None
        rig.go(a['goals'], wait=2.0)
    return dict(shoulder=rig.at('shoulder'), elbow=rig.at('elbow'), swaps=rig.ac.swaps, loads=len(rig.loads),
                rates=a['rates'])


sw = tasks(Rig(92), ('shoulder-only', 'precise'))
one = tasks(Rig(93), ('whole-arm', 'whole-arm'))
check('both ways can now be run on the same tasks and compared: swappable controllers (%d changes, %d design loads) and '
      'one whole-arm controller (%d change, %d loads) reach the same places (shoulder %.4f / %.4f, elbow %.4f / %.4f rad). '
      'What differs is stated: the precise controller moves at %g rad/s on its own design, the whole-arm one at %g rad/s '
      'on the general design. Which is better per scenario is for scored runs to say'
      % (sw['swaps'], sw['loads'], one['swaps'], one['loads'], sw['shoulder'], one['shoulder'], sw['elbow'], one['elbow'],
         sw['rates']['shoulder'], one['rates']['shoulder']),
      sw and one and sw['swaps'] == 2 and sw['loads'] == 2 and one['swaps'] == 1 and one['loads'] == 0
      and abs(sw['shoulder'] - one['shoulder']) <= 3e-4 and abs(sw['elbow'] - one['elbow']) <= 3e-4
      and abs(one['shoulder'] - 0.106) <= 2e-4 and sw['rates']['shoulder'] == 0.05 and one['rates']['shoulder'] == 1.0, (sw, one))
rb = Rig(95)
rb.ac.activate('whole-arm')
rb.go(dict(elbow=0.7))                               # the elbow outside the precise design's travel, the shoulder inside
half = rb.ac.activate('precise')
check('a change that fails PART WAY is undone: the shoulder takes the precise design, the elbow (at 0.7 rad) cannot, so '
      'the shoulder is given its former design back (%r); both loops run the general design again and `whole-arm` stays '
      'active' % (rb.loads,),
      half['ok'] is False and "loop 'elbow' stands at 0.7" in half['why']
      and rb.loads == [('shoulder', 'jm1-precise'), ('shoulder', 'jm1-position')] and rb.ac.facts()['active'] == 'whole-arm'
      and rb.ac.facts()['loaded'] == dict(shoulder='jm1-position', elbow='jm1-position')
      and rb.link['shoulder'].limits == (-3.0, 3.0), (half, rb.loads))
q = Rig(94)
check('nothing is guessed: a design is not loaded into a real drive unit (no loader exists; it is refused, not '
      'relabelled); a settle not stated for a commanded axis, an arm with no controller and an unknown controller are '
      'refused or answered',
      'no way yet to load a design into a real drive unit' in R.bad(lambda: GW.load_design(M, q.link['shoulder'], 'jm1-precise'))
      and q.link['shoulder'].state['design'] == 'jm1-position'
      and "settle of axis 'elbow'" in R.bad(lambda: AC.ArmControllers(M, ARM, q.gw, dict(shoulder=0.001), None))
      and 'no RoboticArmController' in R.bad(lambda: AC.ArmControllers(M, 'arm-none', q.gw, SETTLE, None))
      and q.ac.activate('nope')['ok'] is False and AC.controllers_of(M, 'arm-none')['ok'] is False)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
