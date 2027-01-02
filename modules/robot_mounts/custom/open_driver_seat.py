"""
@module robot_mounts.custom.open_driver_seat

THE SCREW SEATS: our screwdriver's control law and what it does, in time (the rule for the firmware to come; run here on a model, never on a motor).

  THE LAW (Brain): speed by a PI controller whose torque command rises no faster than ramp. NOBODY NEEDS TO KNOW THE SCREW'S LENGTH: the load is reckoned all the time by an observer from the command and the steps of the rotor's disc; when it passes seen_share the speed drops to slow_rpm and the motor brakes, before the screw is tight; should the load fall again (a tight spot in the thread) it runs fast again.
  Stop, tight: the command at stop_share and the disc no more than one step on for still_s. Stop, FAULT: the bit has turned tight_deg since the load rose and nothing is tight: a stripped thread or a broken bit. Stop, FAULT: the load had risen and is now no more than the coupling's washer drags (free_share, which must lie between that and what a screw asks running in): the coupling slips or the bit has jumped out. The tool then lets the motor come to rest, so that the magnets catch each other, and drives ONCE more: a screw that was all but tight (a stiff joint, a warm coupling) ends tight at once. Stop, FAULT: too long since the load rose.
  limit: the command is never more than the screw's torque asks (share()), nor than most_share, which falls as the magnetic coupling gets warm (open_driver_coupling.command_most). slow_turns: where a length is given, slow so much before all the same.
  THE MODEL (run_screw): rotors - (magnetic coupling) - gears - screw. Motor torque from econ's table over the rotor's angle with both_table's phases; the coupling a sine of the lag times its pairs; the screw a load that grows with the turn after the head seats and does not spring back.
  cases: no length known; a length known; the control RUNS AWAY (full torque, full speed, never stops).
All torque and speed at the motor's side unless said; nm at the screw. NOT here: springiness of gears and case (it softens the blow), losses in the coupling while it slips, the current's own rise, torque against current (the command is a share of the torque at 3 A), measuring noise. Pure.
"""
import math

from assembly_orchestrator.custom import ao_arm_layouts as AL
from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_control as C

#: chosen here on the model. ramp: share of full torque a second; kp: share per rad/s; ki: share per rad
LAW = dict(kp=0.02, ki=0.2, ramp=8.0, slow_turns=None, seen_share=0.4, again_share=0.25, pole=65.0, gain_s=0.01, tight_deg=120.0, free_share=0.12, free_s=0.05, calm_s=0.05, stop_share=0.95, most_share=1.0, still_rad_s=12.0, still_s=0.08)
#: the fastest run-in, motor a minute, at which the seating still ends near the screw's torque in a STIFF joint (20 degrees from loose to tight) too, found on this model
FAST_RPM = {'M4': 1200.0, 'M6': 3000.0, 'M8': 3000.0}
SLOW_RPM = {'M4': 310.0, 'M6': 570.0, 'M8': 900.0}
#: first sun, its bearing and planets as the motor feels them, ASSUMED
GEARS_KGM2 = 2e-6
_T = None


def _table():
    global _T
    if _T is None:
        _T = [C.torque(i * 0.25 + 0.01, 1, (0.0, 15.0), 0.0, 'smoothed') for i in range(360)]
    return _T


def share(size, gear):
    """of the motor's torque at 3 A, its mean over a turn, that gives the screw its own in this gear; at most all"""
    T = _table()
    return min(1.0, AL.TIGHTEN_NM[size] / (sum(T) / len(T) * gear['ratio'] * gear['efficiency']))


class Brain:
    """The law, one call a tick (1 ms). It is told ONE thing: the rotor disc's count of 15 degree steps (open_driver_control.read), no speed, no current, no length.
    AN OBSERVER makes speed and load of that: it turns a rotor of known inertia by the torque it commands, keeps the reckoned angle inside the 15 degree piece the disc shows, and lays what does not fit on speed and load. Poles all at `pole`, the gain of a correction by the time since the last one, no more than gain_s"""

    def __init__(self, ratio, fast_rpm, slow_rpm, limit, mean_nm, brake_nm, inertia, law, dt=1e-3, slow_from_step=None):
        self.n, self.fast, self.slow, self.limit, self.mean, self.brake, self.j, self.law, self.dt = ratio, fast_rpm * math.pi / 30.0, slow_rpm * math.pi / 30.0, limit, mean_nm, brake_nm, inertia, law, dt
        self.angle, self.rate, self.load, self.count, self.age = math.radians(7.5), 0.0, 0.0, 0, 0.0
        self.cmd = self.whole = self.calm = self.free = self.clear = self.watch = self.still = 0.0
        self.stand = 0
        self.since, self.seen, self.slow_from = None, False, slow_from_step
        self.watch_most = 2.0 * law['tight_deg'] * ratio / 6.0 / slow_rpm

    def observe(self, count):
        dt, law, step = self.dt, self.law, math.radians(15.0)
        torque = self.cmd * self.mean if self.cmd >= 0 else (self.cmd * self.brake if self.rate > 0 else 0.0)
        self.rate += (torque - self.load) / self.j * dt
        self.angle += self.rate * dt
        self.age += dt
        lo, off = count * step, 0.0
        if count != self.count:                                       # an edge in this tick, half a tick ago on the average
            off = (lo if count > self.count else lo + step) + self.rate * dt / 2.0 - self.angle
            if abs(self.rate) * dt > step:                            # several steps a tick: only the piece is known
                off = min(0.0, lo + step - self.angle) + max(0.0, lo - self.angle)
        elif self.angle < lo or self.angle > lo + step:
            off = (lo if self.angle < lo else lo + step) - self.angle
        if off:
            g = law['pole'] * min(self.age, law['gain_s'])
            self.angle += min(1.0, 3.0 * g) * off
            self.rate += 3.0 * law['pole'] * g * off
            self.load -= law['pole'] ** 2 * g * off * self.j
            self.age = 0.0
        self.count = count
        self.load = max(-self.mean, min(2.0 * self.mean, self.load))

    def step(self, count):
        """-> (command, None or how it ended)"""
        law, dt, top = self.law, self.dt, self.mean * self.limit
        self.observe(count)
        felt = self.load
        turned = 0.0 if self.since is None else (self.angle - self.since) / self.n
        if self.since is None and felt > law['seen_share'] * top:
            self.seen, self.since, self.whole = True, self.angle, min(self.whole, 0.0)
        elif self.since is not None and felt < law['again_share'] * top and self.rate > 0.8 * self.slow and turned > math.radians(5.0):
            self.since = None
        elif turned > math.radians(law['tight_deg']):
            return 0.0, 'FAULT: never tight'
        self.calm += (felt - self.calm) * dt / law['calm_s']              # slipping magnets shake the reading: a slow mean
        self.free = self.free + dt if self.seen and self.calm < law['free_share'] * top and self.rate > 0.6 * self.slow else 0.0
        if self.free > law['free_s']:
            return 0.0, 'FAULT: nothing holds'
        # a watch: from the first load on, twice the time that tight_deg takes at the slow speed; set back only after a third of a second of running free
        self.clear = 0.0 if self.since is not None else self.clear + dt
        self.watch = 0.0 if not self.seen or self.clear > 0.33 else self.watch + dt
        if self.watch > self.watch_most:
            return 0.0, 'FAULT: too long'
        want = self.slow if self.since is not None or (self.slow_from is not None and count >= self.slow_from) else self.fast
        off = want - self.rate
        free = law['kp'] * off + self.whole
        new = max(-1.0, min(self.limit, free, self.cmd + law['ramp'] * dt))
        if self.rate < law['still_rad_s']:
            new = max(0.0, new)                                          # nothing to brake
        if -1.0 < free < self.limit:                                     # no winding up at the stops
            self.whole = max(-0.2, min(1.0, self.whole + law['ki'] * off * dt))
        self.cmd = new
        if new < law['stop_share'] * self.limit or abs(count - self.stand) > 1:    # swinging about one edge on the coupling's spring is standing
            self.still, self.stand = 0.0, count
        self.still += dt
        return new, 'tight' if self.still >= law['still_s'] else None


def run_screw(size, gear, motor, rotors, fast_rpm, slow_rpm, turns=3.0, coupling=None, disc_kgm2=0.0, pairs=4, law=None, runaway=False, run_share=0.15, deg=45.0, dt=2e-5, most_s=12.0, brain=None, washer_nm=0.0):
    """gear: a row of open_driver.gears. turns: of the bit before the head seats; less than 0: it is so far tightened already. washer_nm: friction of the washer between the discs, which damps their swinging. coupling: pull-out N m, None: rotors and gears in one piece. -> most and last torque at the screw, slips, seconds, ended"""
    law, T, limit = dict(LAW, **(law or {})), _table(), min(share(size, gear), (law or {}).get('most_share', 1.0))
    n, eff = gear['ratio'], gear['efficiency']
    nm, two = AL.TIGHTEN_NM[size], 2.0 * math.pi
    stiff = nm * (1.0 - run_share) / math.radians(deg)
    seat = turns * two * n
    jr = rotors * O.ROTOR_KGM2 + (disc_kgm2 if coupling else 0.0)
    jg = GEARS_KGM2 + (disc_kgm2 if coupling else 0.0)
    a = b = t = cmd = 0.0
    wa = wb = fast_rpm * math.pi / 30.0 if runaway else 0.0
    full, brake = len(T), rotors * C.BRAKE_NM
    most = load = 0.0
    tick, next_tick, slips, ended, lap = 1e-3, 0.0, 0, 'time', 0
    mean = sum(T) / full
    brain = (brain or Brain)(n, fast_rpm, slow_rpm, limit, mean, brake, jr, law, tick, None if law['slow_turns'] is None else int((turns - law['slow_turns']) * 24 * n))
    while t < most_s:
        if t >= next_tick:
            next_tick += tick
            if runaway:
                cmd = 1.0
            else:
                cmd, end = brain.step(int(a // math.radians(15.0)))
                if end:
                    ended = end
                    break
        deg_now = math.degrees(a) % 90.0
        m = cmd * T[int(deg_now * 4) % full] if cmd >= 0 else cmd * brake * (1.0 if wa > 0 else 0.0)
        if runaway and wa > motor['run_rpm'] * math.pi / 30.0:
            m = 0.0
        out = b if coupling else a
        load = (run_share * nm + max(0.0, out / n - seat / n) * stiff)
        back = load / (n * eff)
        if coupling:
            c = coupling * math.sin(pairs * (a - b)) + washer_nm * max(-1.0, min(1.0, (wa - wb) / 2.0))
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
