"""Selftest of robot_mounts.custom.sleeve_mechanism: the three-position sliding dog sleeve that locks and connects a
switched joint: its statics worked by hand, what makes it unsound, and the controller's order of a change of joint
run against the sleeves' geometry in the twin. Host only. EVERY NUMBER IS A SELFTEST CHOICE, not a design: a real
sleeve's numbers come from its drawing and the material model.
From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.sleeve_mechanism_selftest

Builds on mount_control_selftest (two switched joints, their loops, the gateway). The twin's limit holds: each loop
has its own simulated drive unit, so the drive ring's alignment is not simulated; the ground ring's is.
"""
import contextlib
import io
import math
import sys

with contextlib.redirect_stdout(io.StringIO()):
    from robot_mounts import mount_control_selftest as R
from robot_mounts import robot_mounts_basis as B
from robot_mounts.custom import sleeve_mechanism as SM

ok = []
M, G, UNIT = R.M, R.G, R.UNIT
STRENGTH = dict(yield_pa=250e6, mu=0.15, sources=['selftest choice'], gaps=[])
BASE = dict(sleeve_material_ref='steel-a', ring_material_ref='steel-a', dog_mean_radius_m=0.02, dog_radial_width_m=0.005,
            ground_dog_count=12, ground_engagement_m=0.004, ground_tooth_thickness_m=0.004, ground_flank_angle_deg=0.0,
            drive_dog_count=6, drive_engagement_m=0.004, drive_tooth_thickness_m=0.008, drive_flank_angle_deg=0.0,
            stroke_m=0.006, spring_preload_n=10.0, spring_rate_n_per_m=1000.0, actuator_kind='solenoid',
            actuator_force_n=30.0, actuator_stroke_m=0.006, actuator_travel_time_s=0.04, load_sharing_fraction=0.5,
            safety_factor=2.0, source=R.SRC)


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def sleeve(axis, **k):
    R.row(B.SwitchedJointSleeveMechanism, **dict(dict(BASE, name='sl-' + axis, mount_ref='sw-' + axis), **k))
    return SM.read(M, 'sw-' + axis)


def close(a, b, rel=1e-9):
    return a is not None and abs(a - b) <= rel * max(1.0, abs(b))


check('the mount-control selftest this builds on passes (%d checks)' % len(R.ok), all(R.ok))
M.objectTables.setdefault('SwitchedJointSleeveMechanism', {})
R.mount('shoulder', 1, lock_positions=12)            # 12 ground dogs, ratio 1
R.mount('elbow', 2, lock_positions=24)               # the same sleeve on a shaft turning twice per axis turn
m = sleeve('shoulder')
c = SM.check(m, STRENGTH)
tau = 125e6 / math.sqrt(3.0)
check('the sleeve has three places and is never in neither ring: 4 mm + 4 mm of engagement on a 6 mm stroke overlap by '
      '%g mm, so the middle place is at %g mm with both rings engaged' % (c['places']['overlap_m'] * 1e3, c['places']['middle_m'] * 1e3),
      c['places']['never_free'] and close(c['places']['overlap_m'], 0.002) and close(c['places']['middle_m'], 0.003))
check('strength, by hand: yield 250 MPa over a safety factor of 2 is 125 MPa. Ground ring, 12 dogs, half taken as carrying: '
      'shear 6 x 5 mm x 4 mm x 72.2 MPa = %.0f N, bearing 6 x 5 x 4 x 125 = %.0f N, bending 6 x 5 x 4^2 x 125 / (3 x 4) = %.0f N; '
      'bending governs, %.0f N m at 20 mm. Drive ring, 6 dogs of 8 mm: bearing governs, %.0f N m. The clearance is what '
      'the pitch leaves: %.3f mm' % (c['ground']['force_n']['shear'], c['ground']['force_n']['bearing'], c['ground']['force_n']['bending'],
                                     c['ground']['torque_nm'], c['drive']['torque_nm'], c['ground']['clearance_m'] * 1e3),
      close(c['ground']['force_n']['shear'], 6 * 0.005 * 0.004 * tau) and close(c['ground']['force_n']['bearing'], 15000.0)
      and close(c['ground']['force_n']['bending'], 5000.0) and c['ground']['governs'] == 'bending' and close(c['ground']['torque_nm'], 100.0)
      and close(c['drive']['torque_nm'], 150.0) and c['drive']['governs'] == 'bearing'
      and close(c['ground']['clearance_m'], 2 * math.pi * 0.02 / 12 - 0.008), c['ground'])
check('forces along the sleeve, by hand: with straight flanks and friction 0.15 the dogs hold themselves, so the lock holds '
      'what the dogs do (%.0f N m, no power needed) and the verdict is sound. Pulling the lock out under load takes '
      'mu x T / r: the actuator\'s 30 N less the spring\'s 10 N manages %.3f N m, so the unit must take the load first. '
      'The spring (16 N at full stroke) pulls the sleeve home under up to %.3f N m. The joint must rest within +/- %.4f '
      'rad of a lock place; locked, it has %.4f rad of play; if power is lost it can move one lock pitch, %.4f rad'
      % (c['lock_holds_at_axis_nm'], c['lock_can_be_released_under_at_axis_nm'], c['spring_returns_sleeve_under_at_axis_nm'],
         c['joint_rest_window_at_axis_rad'], c['locked_play_at_axis_rad'], c['power_loss_worst_motion_at_axis_rad']),
      c['verdict'] == 'sound' and c['findings'] == [] and close(c['lock_holds_at_axis_nm'], 100.0) and c['lock_limited_by'] == 'the dogs (bending)'
      and close(c['lock_can_be_released_under_at_axis_nm'], 20 * 0.02 / 0.15) and close(c['spring_returns_sleeve_under_at_axis_nm'], 16 * 0.02 / 0.15)
      and close(c['joint_rest_window_at_axis_rad'], c['ground']['clearance_m'] / 0.02 / 2) and close(c['power_loss_worst_motion_at_axis_rad'], 2 * math.pi / 12)
      and close(c['actuator_net_n']['full_stroke'], 14.0), c)
e = SM.check(sleeve('elbow'), STRENGTH)
check('the same sleeve before a ratio of 2: twice the torque at the axis (%.0f N m), half the lock pitch and half the play '
      '(%.4f rad), 24 lock places per axis turn as its mount says' % (e['lock_holds_at_axis_nm'], e['locked_play_at_axis_rad']),
      e['verdict'] == 'sound' and close(e['lock_holds_at_axis_nm'], 200.0) and close(e['lock_pitch_at_axis_rad'], 2 * math.pi / 24)
      and close(e['locked_play_at_axis_rad'], c['locked_play_at_axis_rad'] / 2) and e['lock_places_per_axis_turn'] == 24, e)

# ---- what makes it unsound
f = lambda **k: SM.check(sleeve('shoulder', **k), STRENGTH)['findings']
open_flank = SM.check(sleeve('shoulder', ground_flank_angle_deg=10.0), STRENGTH)
by_hand = 10 * 0.02 / math.tan(math.radians(10.0) - math.atan(0.15))
dem = SM.check(sleeve('shoulder'), STRENGTH, dict(hold_torque_at_axis_nm=120.0, drive_torque_at_axis_nm=100.0,
                                                  joint_rest_error_at_axis_rad=0.1, unit_position_error_rad=0.01))
R.mount('shoulder', 1, lock_positions=72)
wrong_row = SM.check(sleeve('shoulder'), STRENGTH)['findings']
R.mount('shoulder', 1, lock_positions=12)
check('unsound designs are named, each for its reason: engagements shorter than the stroke leave the joint free over part '
      'of the travel; an actuator weaker than the spring at full stroke, or shorter than the stroke; flanks opened to 10 '
      'degrees let the spring keep only %.2f N m in the lock, less than the 20 N m its mount states; a load above what '
      'the lock holds; a joint that rests less exactly than the lock\'s window; a mount that states other lock places '
      'than the ring has' % open_flank['lock_holds_at_axis_nm'],
      any('the joint is free' in x for x in f(stroke_m=0.009, actuator_stroke_m=0.009))
      and any('cannot be held in the drive ring' in x for x in f(actuator_force_n=15.0))
      and any('the sleeve needs' in x for x in f(actuator_stroke_m=0.005))
      and close(open_flank['lock_holds_at_axis_nm'], by_hand) and open_flank['lock_limited_by'] == 'the spring against the flanks\' push'
      and any('the mount states the lock holds 20 N m' in x for x in open_flank['findings']) and open_flank['verdict'] == 'not-sound'
      and any('the lock holds 100 N m at the axis; 120 N m is asked' in x for x in dem['findings'])
      and any('the joint rests within +/- 0.1 rad' in x for x in dem['findings']) and len(dem['findings']) == 2
      and any('cannot be pulled out' in x for x in dem['hazards'])
      and any('72 lock places' in x for x in wrong_row), (open_flank['findings'], dem['findings'], wrong_row))
sleeve('shoulder')
door = SM.sleeve_check(M, 'sw-shoulder', hold_torque_at_axis_nm='5')
real = SM.materials
SM.materials = lambda manager, mm: STRENGTH              # the material model's answer, stood in for by the selftest
try:
    door2 = SM.sleeve_check(M, 'sw-shoulder', hold_torque_at_axis_nm='5')
finally:
    SM.materials = real
check('nothing is guessed: dogs that do not fit round the circle, a flank angle not stated, a mount that is not switched '
      'are refused; the door reads strength and friction from the material model only, and where it holds none the '
      'verdict is unknown with the gap named (%r) while the geometry is still answered; with them it is sound'
      % door['unknown'][0],
      'do not fit round' in R.bad(lambda: SM.check(sleeve('shoulder', ground_tooth_thickness_m=0.006), STRENGTH))
      and 'ground_flank_angle_deg is not stated' in R.bad(lambda: sleeve('shoulder', ground_flank_angle_deg=None))
      and 'stroke_m is not stated' in R.bad(lambda: sleeve('shoulder', stroke_m=None)) and sleeve('shoulder')
      and SM.sleeve_check.polari_read_only is True and door['ok'] and door['verdict'] == 'unknown'
      and door['lock_holds_at_axis_nm'] is None and door['places']['never_free'] and len(door['unknown']) == 3
      and door2['verdict'] == 'sound' and SM.sleeve_check(M, 'nope')['ok'] is False, door)


# ---- the controller's order against the sleeves' geometry
class Rig(R.Rig):
    def __init__(self, boot):
        R.Rig.__init__(self, boot)
        mechs = dict(shoulder=SM.read(M, 'sw-shoulder'), elbow=SM.read(M, 'sw-elbow'))
        self.sel = SM.SleeveSelector(mechs, G.SEND, {l: (lambda l=l: self.link[l].state['measurement']) for l in mechs})
        self.su = self.share()[UNIT]['unit']
        self.n = 0

    def cmd(self, loop, **k):
        self.n += 1
        self.gw.receive(G.DEV.command_frame(self.gw.spec, self.n, G.ST.command(loop, self.n, **k),
                                            device_id=dict(shoulder=3, elbow=4)[loop]))

    def trace(self, seconds):
        seen = []
        for _ in range(int(round(seconds / G.SEND))):
            self.spin(G.SEND)
            rep = self.sel.report()
            s = tuple(('L' if rep['locked'][l] else '-') + ('C' if self.sel.x[l] >= self.sel.pl[l]['middle_m'] - 1e-9 else '-')
                      for l in ('shoulder', 'elbow'))
            if not seen or seen[-1] != s:
                seen.append(s)
        return seen


PLACE = 2 * math.pi / 12                             # a lock place of the shoulder
r = Rig(81)
r.gw.select(UNIT, 'shoulder')
t1 = r.trace(0.3)
r.cmd('shoulder', setpoint=PLACE, enable=True)
r.spin(1.5)
r.gw.select(UNIT, 'elbow')
t2 = r.trace(0.5)
fa = r.su.facts()
never_free = all(s[0] != '--' and s[1] != '--' for s in t1 + t2)
check('the controller\'s order runs on real sleeve travel. Each joint as (L locked, C connected): to the shoulder %s; then, '
      'the shoulder resting on a lock place (%.4f rad), from the shoulder to the elbow %s. A joint passes through locked-'
      'and-connected on its way and is at no moment neither; the unit ends on the elbow, the shoulder\'s sleeve home at 0 mm'
      % (' > '.join('/'.join(s) for s in t1), PLACE, ' > '.join('/'.join(s) for s in t2)),
      t1 == [('L-', 'L-'), ('LC', 'L-'), ('-C', 'L-')] and t2 == [('-C', 'L-'), ('LC', 'L-'), ('L-', 'L-'), ('L-', 'LC'), ('L-', '-C')]
      and never_free and fa['phase'] == 'steady' and fa['takes_commands'] == 'elbow' and abs(r.sel.x['shoulder']) < 1e-12
      and close(r.sel.x['elbow'], 0.006), (t1, t2, fa))
b = Rig(82)
b.gw.select(UNIT, 'shoulder')
b.spin(0.3)
b.cmd('shoulder', setpoint=0.3, enable=True)        # 0.3 rad is between lock places (0 and 0.5236): outside the window
b.spin(1.5)
b.gw.select(UNIT, 'elbow')
b.spin(0.5)
fb, rb = b.su.facts(), b.sel.report()
check('a joint left BETWEEN lock places cannot be locked, and the geometry says so: the shoulder rests at 0.3 rad, its '
      'sleeve stops tooth on tooth at the ground ring\'s face (%.1f mm), still in the drive ring; the lock is not confirmed, '
      'the change ends in a fault with the unit still holding the shoulder (%r). So a plan must leave a switched joint '
      'on a lock place' % (rb['position_m']['shoulder'] * 1e3, fb['why']),
      fb['phase'] == 'fault' and 'confirm-locked' in fb['why'] and fb['on'] == 'shoulder' and rb['tooth_on_tooth'] == ['shoulder']
      and close(rb['position_m']['shoulder'], 0.004) and rb['locked']['shoulder'] is False and rb['engaged'] == 'shoulder'
      and b.link['shoulder'].state['enable'] is True and abs(rb['position_m']['elbow']) < 1e-12, (fb, rb))
check('a sleeve whose two engagements do not overlap is not accepted as a lock by the twin either',
      'can be in neither ring' in R.bad(lambda: SM.SleeveSelector(
          dict(shoulder=sleeve('shoulder', stroke_m=0.009, actuator_stroke_m=0.009)), G.SEND, dict(shoulder=lambda: 0.0))))
sleeve('shoulder')


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
