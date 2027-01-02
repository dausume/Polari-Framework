"""
@module robot_mounts.custom.open_driver_seat

THE SCREW SEATS: our screwdriver's control law and what it does, in time (the rule for the firmware to come; run here on a model, never on a motor).

  THE LAW (rule, feel): speed by a PI controller whose torque command rises no faster than ramp. NOBODY NEEDS TO KNOW THE SCREW'S LENGTH: the load is reckoned all the time from the command and the rotor's own slowing (feel); when it passes seen_share the speed drops to slow_rpm and the motor brakes, before the screw is tight; should the load fall again (a tight spot in the thread) it runs fast again.
  Stop, tight: the command at stop_share with the rotor nearly still. Stop, FAULT: the bit has turned tight_deg since the load rose and nothing is tight: a stripped thread or a broken bit. Stop, FAULT: the thread's own load was there (held_share) and is now as good as none (free_share): the coupling slips or the bit has jumped out. Stop, FAULT: too long since the load rose.
  limit: the command is never more than the screw's torque asks (share()). slow_turns: where a length is given, slow so much before all the same.
  THE MODEL (run_screw): rotors - (magnetic coupling) - gears - screw. Motor torque from econ's table over the rotor's angle with both_table's phases; the coupling a sine of the lag times its pairs; the screw a load that grows with the turn after the head seats and does not spring back.
  cases: no length known; a length known; the control RUNS AWAY (full torque, full speed, never stops).
All torque and speed at the motor's side unless said; nm at the screw. NOT here: springiness of gears and case (it softens the blow), losses in the coupling while it slips, the current's own rise, torque against current (the command is a share of the torque at 3 A), measuring noise. Pure.
"""
import math

from assembly_orchestrator.custom import ao_arm_layouts as AL
from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_control as C

#: chosen here on the model. ramp: share of full torque a second; kp: share per rad/s; ki: share per rad
LAW = dict(kp=0.02, ki=0.2, ramp=8.0, slow_turns=None, seen_share=0.4, again_share=0.25, feel_s=0.004, tight_deg=120.0, held_share=0.08, free_share=0.05, free_s=0.05, calm_s=0.05, stop_share=0.95, still_rad_s=12.0, still_s=0.03)
#: the fastest run-in, motor a minute, at which the seating still ends near the screw's torque in a STIFF joint (20 degrees from loose to tight) too, found on this model
FAST_RPM = {'M4': 2000.0, 'M6': 3000.0, 'M8': 3000.0}
SLOW_RPM = {'M4': 310.0, 'M6': 570.0, 'M8': 900.0}
#: first sun, its bearing and planets as the motor feels them, ASSUMED
GEARS_KGM2 = 2e-6
_T = None


def _table():
    global _T
    if _T is None:
        _T = [C.torque(i * 0.25 + 0.01, 1, (0.0, 15.0), 0.0, 'smoothed') for i in range(360)]
    return _T


def feel(load, command, rate, rate_before, mean_nm, brake_nm, inertia, law, dt):
    """load at the motor, N m, smoothed over feel_s: what the motor should give less what turns the rotors faster"""
    now = (command * mean_nm if command >= 0 else command * brake_nm) - inertia * (rate - rate_before) / dt
    return load + (now - load) * min(1.0, dt / law['feel_s'])


def share(size, gear):
    """of the motor's torque at 3 A, its mean over a turn, that gives the screw its own in this gear; at most all"""
    T = _table()
    return min(1.0, AL.TIGHTEN_NM[size] / (sum(T) / len(T) * gear['ratio'] * gear['efficiency']))


def rule(want_rpm, rate, command, whole, law, dt, limit=1.0):
    """one tick: -> (command, whole). rate: rotor rad/s; command -1 (braking) to 1"""
    off = want_rpm * math.pi / 30.0 - rate
    free = law['kp'] * off + whole
    new = max(-1.0, min(limit, free, command + law['ramp'] * dt))
    if -1.0 < free < limit:                                             # no winding up at the stops
        whole = max(-0.2, min(1.0, whole + law['ki'] * off * dt))
    return new, whole


def run_screw(size, gear, motor, rotors, fast_rpm, slow_rpm, turns=3.0, coupling=None, disc_kgm2=0.0, pairs=4, law=None, runaway=False, run_share=0.15, deg=45.0, dt=2e-5, most_s=12.0):
    """gear: a row of open_driver.gears. turns: of the bit before the head seats. coupling: pull-out N m, None: rotors and gears in one piece. -> most and last torque at the screw, slips, seconds, ended"""
    law, T, limit = dict(LAW, **(law or {})), _table(), share(size, gear)
    n, eff = gear['ratio'], gear['efficiency']
    nm, two = AL.TIGHTEN_NM[size], 2.0 * math.pi
    stiff = nm * (1.0 - run_share) / math.radians(deg)
    seat = turns * two * n
    jr = rotors * O.ROTOR_KGM2 + (disc_kgm2 if coupling else 0.0)
    jg = GEARS_KGM2 + (disc_kgm2 if coupling else 0.0)
    a = b = t = whole = cmd = still = 0.0
    wa = wb = fast_rpm * math.pi / 30.0
    full, brake = len(T), rotors * C.BRAKE_NM
    most = load = 0.0
    tick, next_tick, slips, ended, lap = 1e-3, 0.0, 0, 'time', 0
    felt, before, since, mean, seen, held, free, clear, watch = run_share * nm / n / eff, wa, None, sum(T) / full, False, False, 0.0, 0.0, 0.0
    calm = felt
    while t < most_s:
        if t >= next_tick:
            next_tick += tick
            if runaway:
                cmd = 1.0
            else:
                felt = feel(felt, cmd, wa, before, mean, brake, jr, law, tick)
                before = wa
                if since is None and felt > law['seen_share'] * mean * limit:
                    seen, since, whole = True, a, min(whole, 0.0)
                elif since is not None and felt < law['again_share'] * mean * limit and wa * 30.0 / math.pi > 0.8 * slow_rpm and a - since > math.radians(5.0) * n:
                    since = None
                if since is not None and a - since > math.radians(law['tight_deg']) * n:
                    ended = 'FAULT: never tight'
                    break
                held = held or felt > law['held_share'] * mean * limit
                calm += (felt - calm) * tick / law['calm_s']              # slipping magnets shake the reading: a slow mean
                free = free + tick if held and calm < law['free_share'] * mean * limit and wa > 3.0 * law['still_rad_s'] else 0.0
                if free > law['free_s']:
                    ended = 'FAULT: nothing holds'
                    break
                # a watch: from the first load on, twice the time that tight_deg takes at the slow speed; set back only after a third of a second of running free
                clear = 0.0 if since is not None else clear + tick
                watch = 0.0 if not seen or clear > 0.33 else watch + tick
                if watch > 2.0 * law['tight_deg'] * n / 6.0 / slow_rpm:
                    ended = 'FAULT: too long'
                    break
                near = law['slow_turns'] is not None and turns - a / (two * n) < law['slow_turns']
                cmd, whole = rule(slow_rpm if since is not None or near else fast_rpm, wa, cmd, whole, law, tick, limit)
                slow = abs(wa) < law['still_rad_s']
                still = still + tick if slow and cmd >= law['stop_share'] * limit else 0.0
                if still >= law['still_s']:
                    ended = 'tight'
                    break
        deg_now = math.degrees(a) % 90.0
        m = cmd * T[int(deg_now * 4) % full] if cmd >= 0 else cmd * brake * (1.0 if wa > 0 else 0.0)
        if runaway and wa > motor['run_rpm'] * math.pi / 30.0:
            m = 0.0
        out = b if coupling else a
        load = (run_share * nm + max(0.0, out / n - seat / n) * stiff)
        back = load / (n * eff)
        if coupling:
            c = coupling * math.sin(pairs * (a - b))
            k = int((pairs * (a - b) + math.pi) // two)
            if k != lap:
                slips, lap = slips + 1, k
            wa += (m - c) / jr * dt
            net = c - back if wb > 0 or c > back else 0.0
            wb = max(0.0, wb + net / jg * dt) if net or wb else 0.0
            a, b = a + wa * dt, b + wb * dt
        else:
            net = m - back if wa > 0 or m > back else 0.0
            wa = max(0.0, wa + net / (jr + jg) * dt)
            a += wa * dt
            b = a
        if out > seat:
            most = max(most, load)
        t += dt
        if runaway and ((coupling and slips > 20) or (not coupling and wa == 0.0 and t > 0.1)):
            ended = 'cut off by the coupling' if coupling else 'stalled'
            break
    return dict(most_nm=most, last_nm=load if b > seat else 0.0, slips=slips, seconds=t, ended=ended)
