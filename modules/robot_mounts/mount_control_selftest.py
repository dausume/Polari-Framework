"""Selftest of robot_mounts.custom.mount_control: the joints that share one drive unit in the MOUNT ROWS become a
SharedUnit on a gateway. Host only. Every number is a selftest choice, not a fact of any arm.
From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.mount_control_selftest

Builds on the rows and the bus of control_gateway_selftest, which it runs first and requires to pass. The stated
limit holds here too: each loop has its own simulated drive unit (one bus node per loop).
"""
import contextlib
import inspect
import io
import sys
from types import SimpleNamespace

with contextlib.redirect_stdout(io.StringIO()):
    from controlspace import control_gateway_selftest as G
from controlspace.custom import control_shared as SH
from robot_mounts import robot_mounts_basis as B
from robot_mounts.custom import mount_control as MC

ok = []
M, GW, BUS = G.M, G.GW, G.BUS
SRC = 'selftest choice'
ARM, UNIT = 'arm-s', 'box-unit'
NAMES = ['shoulder-joint', 'elbow-joint']
RATIO = dict(shoulder=1.0, elbow=2.0)            # shaft turns per axis turn through the selector (selftest choices)
SETTLE = dict(shoulder=0.001, elbow=0.0005)      # rad at the AXIS
SETTLE_N, CONFIRM_N = 10, 20                     # periods
for c in B.ROBOT_MOUNTS_CLASSES:
    M.objectTables.setdefault(c.__name__, {})


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
        return ''
    except ValueError as exc:
        return str(exc)


def row(cls, **k):
    d = {p.name: p.default for p in inspect.signature(getattr(cls.__init__, '__wrapped__', cls.__init__)).parameters.values()
         if p.name not in ('self', 'manager')}
    assert not set(k) - set(d), set(k) - set(d)
    d.update(k)
    M.objectTables[cls.__name__][d['name']] = SimpleNamespace(**d)


def mount(axis, output, top=None, **k):
    row(B.RoboticJointMount, **dict(dict(name='sw-' + axis, arm_ref=ARM, axis_ref=axis, drive_unit_ref='unit-1',
                                         drive_unit_instance=UNIT, variant='switched', direction=1, zero_offset_rad=0.0,
                                         binding_ref='%s-joint' % axis, source=SRC), **(top or {})))
    d = dict(name='sw-%s-d' % axis, mount_ref='sw-' + axis, box_on='base', selector_kind='dog-clutch', output=output,
             ratio=RATIO[axis], engage_positions=6, efficiency='0.9', lock_kind='dog-lock', lock_positions=72,
             lock_holds_without_power='yes', lock_holding_torque_nm='20', shift_time_s='0.5', source=SRC)
    row(B.RoboticSwitchedJointMount, **dict(d, **k))


def rows():
    mount('shoulder', 1)
    mount('elbow', 2)


class Rig:
    def __init__(self, boot):
        near, far = BUS.pair()
        self.gw = GW.gateway_from_bindings(M, NAMES, near, boot_session=boot)
        self.seg = GW.twin_segment(M, NAMES, far)
        self.sel = SH.SimSelector(['shoulder', 'elbow'], delay=2)
        self.link = {ln.state['name']: ln for ln in self.gw.links.values()}
        self.spin(0.1)

    def spin(self, seconds):
        for _ in range(int(round(seconds / G.SEND))):
            self.gw.tick()
            self.sel.tick()
            self.seg.pump(G.SEND)

    def share(self, **k):
        a = dict(selectors={UNIT: self.sel}, settle_rad=SETTLE, settle_periods=SETTLE_N, confirm_periods=CONFIRM_N)
        a.update(k)
        return MC.share_on_gateway(M, self.gw, ARM, a['selectors'], a['settle_rad'], a['settle_periods'], a['confirm_periods'])


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


check('the gateway selftest this builds on passes (%d checks)' % len(G.ok), all(G.ok))
rows()
r = Rig(51)
made = r.share()
u = made[UNIT]
f = r.gw.facts()['shared'][UNIT]
check('two switched mounts naming one drive unit instance become ONE shared unit on the gateway, named by that instance; '
      'each joint\'s loop is the one its mount\'s binding names, with its place on the selector from the rows (%r). A '
      'settle tolerance stated at the axis is the ratio times that at the loop, which measures the unit\'s output shaft '
      '(elbow: %g rad at the axis, ratio %g, %g rad at the loop)' % (u['outputs'], SETTLE['elbow'], RATIO['elbow'], u['unit'].settle['elbow']),
      list(made) == [UNIT] and u['loops'] == dict(shoulder='shoulder', elbow='elbow') and u['outputs'] == dict(shoulder=1, elbow=2)
      and u['ratio'] == RATIO and u['unit'].settle == dict(shoulder=0.001, elbow=0.001) and u['hazards'] == [] and u['unknown'] == []
      and f['loops'] == ['elbow', 'shoulder'] and f['on'] == '' and f['takes_commands'] == ''
      and all('not connected to this joint' in r.link[l].held for l in ('shoulder', 'elbow')), (made, f))
a = r.gw.select(UNIT, 'elbow')
r.spin(0.3)
f2 = r.gw.facts()['shared'][UNIT]
check('and it is the same shared unit as one made by hand: asked for the elbow it goes there in order and only the '
      'elbow then takes commands', a['ok'] and f2['takes_commands'] == 'elbow' and f2['locked'] == dict(shoulder=True, elbow=False)
      and r.link['shoulder'].held and not r.link['elbow'].held, f2)


def refused(change, restore=rows, **k):
    rig = Rig(52)
    change()
    try:
        why = bad(lambda: rig.share(**k))
        return why, [l for l, ln in rig.link.items() if ln.held], sorted(rig.gw.shared)
    finally:
        M.objectTables['RoboticJointMount'].clear()
        M.objectTables['RoboticSwitchedJointMount'].clear()
        restore()


cases = [
    ('no lock', lambda: mount('elbow', 2, lock_kind='none', lock_positions=None, lock_holds_without_power='', lock_holding_torque_nm=''), {}, 'has no lock'),
    ('no binding', lambda: mount('elbow', 2, top=dict(binding_ref='')), {}, 'names no binding_ref'),
    ('a binding that is not a row', lambda: mount('elbow', 2, top=dict(binding_ref='wrist-joint')), {}, "no ControlBinding named 'wrist-joint'"),
    ('both mounts on one loop', lambda: mount('elbow', 2, top=dict(binding_ref='shoulder-joint')), {}, "name the loop 'shoulder'"),
    ('one joint on the selector', lambda: M.objectTables['RoboticJointMount'].pop('sw-elbow'), {}, 'nothing is shared'),
    ('no selector given', lambda: None, dict(selectors={}), "no selector is given for drive unit 'box-unit'"),
    ('no settle for an axis', lambda: None, dict(settle_rad=dict(shoulder=0.001)), "settle_rad is not stated for axis 'elbow'"),
    ('a settle of 0', lambda: None, dict(settle_rad=dict(shoulder=0.001, elbow=0)), 'is not stated (a number above 0)'),
    ('no waiting periods', lambda: None, dict(confirm_periods=0), 'whole number of periods'),
]
got = [(label,) + refused(change, **k) for label, change, k, _w in cases]
check('nothing is guessed, and a refusal leaves the gateway untouched (no loop held, no shared unit): %s'
      % '; '.join(c[0] for c in cases),
      all(want in g[1] and g[2] == [] and g[3] == [] for (_l, _c, _k, want), g in zip(cases, got)),
      [(g[0], g[1], g[2], g[3]) for (_l, _c, _k, want), g in zip(cases, got) if not (want in g[1] and g[2] == [] and g[3] == [])])
r3 = Rig(53)
one = GW.gateway_from_bindings(M, ['shoulder-joint'], BUS.pair()[0], boot_session=54)
check('a loop the gateway does not carry, an arm with no mounts and the same arm shared twice are refused',
      "loop 'elbow' of binding 'elbow-joint' (device 4) is not on this gateway" in bad(
          lambda: MC.share_on_gateway(M, one, ARM, {UNIT: r3.sel}, SETTLE, SETTLE_N, CONFIRM_N))
      and "no RoboticJointMount states arm_ref 'arm-x'" in bad(lambda: MC.share_on_gateway(M, r3.gw, 'arm-x', {UNIT: r3.sel}, SETTLE, SETTLE_N, CONFIRM_N))
      and r3.share() and "already has a shared unit named 'box-unit'" in bad(lambda: r3.share()))
mount('elbow', 2, lock_kind='spring-brake', lock_positions=None, lock_holds_without_power='no', lock_holding_torque_nm='not stated')
r4 = Rig(55)
h = r4.share()[UNIT]
M.objectTables['RoboticJointMount'].clear()
M.objectTables['RoboticSwitchedJointMount'].clear()
rows()
check('what the rows say is unsafe or unknown comes along with the unit, in words: %s; %s' % ('; '.join(h['hazards']), '; '.join(h['unknown'])),
      h['hazards'] == ['the lock of axis elbow lets go without power']
      and h['unknown'] == ['how much torque the lock of axis elbow holds (not stated)'], h)

if __name__ == '__main__':
    sys.exit(main())
