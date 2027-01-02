"""
@module robot_mounts.custom.screw_rail

SCREWS LINE UP BY THEIR OWN WEIGHT for the cup of the flat head (offset_head.cup), in place of a tray somebody fills hole by hole: two bars with a slot between them, sloping down, level at the very end. The screws hang in the slot by their heads and slide.
  THE GATE: in the queue the heads touch, and the cup, wider than a head, would come down on the neighbour. So the queue waits further up at a pin; one rocker with two pins lets ONE go at a time: in goes the pin behind the first screw, out comes the one before it; the first slides down to the stop and stands there alone, upright. One solenoid and a spring, or one turn of a small motor.

  slot(size)                   width of the slot, what is left of the head on each bar
  gate(size, r)                where the two pins stand, room between two shanks for a pin, room round the screw at the stop for the cup
  coast(size, friction, r)     a screw let go at the gate: how fast it comes onto the level end, how far it would slide there, how far it must
  run(size, long_mm, count, picks, ...)   in MuJoCo: count screws let go on the slope, one after the other let through and lifted out -> where each stands at the stop, its lean, how long it took. Needs mujoco.
NOT here: how loose screws get onto the rail the right way up (a hopper), dirt, oil, burrs; the rocker's drive; the pins are simply there or not. Nothing built. mm, degrees, N outside, m inside.
"""
import math

from robot_mounts.custom import offset_head as H

#: slope, level end behind the stop's screw in heads, clearance of the slot to the shank, bars wide and thick; wait: from the stop to the first screw in the queue, level; pin: of the gate; cover: a strip over the heads on the slope, free above them; aim: a screw may bounce off the stop a little, always back the way it came: the cup aims so far behind the stop's middle
RAIL = dict(slope_deg=30.0, level_heads=0.5, slot_play_mm=0.6, bar_mm=(8.0, 4.0), wait_mm={'M6': 15.0, 'M4': 12.5}, cover_mm=0.6, aim_mm=0.55, pin_mm={'M6': 3.0, 'M4': 2.0})


def slot(size, r=None):
    r, s = dict(RAIL, **(r or {})), H.SCREWS[size]
    w = s['d'] + r['slot_play_mm']
    return dict(wide_mm=w, rests_mm=(s['dk'][0] - w) / 2.0, holds=(s['dk'][0] - w) / 2.0 - r['slot_play_mm'] / 2.0 > 0.5)


def gate(size, r=None):
    """along the slope from where it begins: the first waiting screw, the pin before it, the pin behind it"""
    r, s = dict(RAIL, **(r or {})), H.SCREWS[size]
    dk, p = s['dk'][1], r['pin_mm'][size]
    first = (r['wait_mm'][size] - r['level_heads'] * dk) / math.cos(math.radians(r['slope_deg']))
    cup = H.cup(size, 20.0)['flare_r'] + 0.3
    return dict(first_mm=first, before_mm=first - (s['d'] + p) / 2.0, behind_mm=first + s['dk'][0] / 2.0, room_mm=s['dk'][0] - s['d'] - p, cup_free_mm=r['wait_mm'][size] - dk / 2.0 - cup)


def coast(size, friction, r=None):
    r = dict(RAIL, **(r or {}))
    a, dk = math.radians(r['slope_deg']), H.SCREWS[size]['dk'][1]
    pull = math.sin(a) - friction * math.cos(a)
    v2 = 2.0 * 9810.0 * gate(size, r)['first_mm'] * pull
    return dict(slides=pull > 0, mm_s=math.sqrt(max(0.0, v2)), level_mm=max(0.0, v2) / (2.0 * 9810.0 * friction), must_mm=r['level_heads'] * dk)


def _xml(size, long_mm, count, friction, r):
    s, w = H.SCREWS[size], slot(size, r)['wide_mm']
    k, a, (bw, bt) = 1e-3, math.radians(r['slope_deg']), r['bar_mm']
    dk, kh, d = s['dk'][1], s['k'], s['d']
    level = r['level_heads'] * dk
    run = gate(size, r)['first_mm'] + (count + 2) * dk * 1.1
    bars = []
    for side in (1, -1):
        y = side * (w + bw) / 2.0
        bars.append('<geom type="box" pos="%g %g %g" size="%g %g %g"/>' % ((level - dk) / 2.0 * k, y * k, -bt / 2 * k, (level + dk) / 2.0 * k, bw / 2 * k, bt / 2 * k))
        cx, cz = level + run / 2.0 * math.cos(a) + bt / 2.0 * math.sin(a), run / 2.0 * math.sin(a) - bt / 2.0 * math.cos(a)
        bars.append('<geom type="box" pos="%g %g %g" size="%g %g %g" euler="0 %g 0"/>' % (cx * k, y * k, cz * k, run / 2 * k, bw / 2 * k, bt / 2 * k, -r['slope_deg']))
    c0 = dk / 2.0
    up, mid = kh + r['cover_mm'] + 1.0, c0 + (run - c0) / 2.0
    bars.append('<geom type="box" pos="%g 0 %g" size="%g %g %g" euler="0 %g 0"/>' % ((level + mid * math.cos(a) - up * math.sin(a)) * k, (mid * math.sin(a) + up * math.cos(a)) * k, (run - c0) / 2.0 * k, dk / 2 * k, 1.0 * k, -r['slope_deg']))
    # the stop: two posts that centre the head between them, its middle at x 0
    for side in (1, -1):
        g = math.radians(180.0 - 40.0 * side)
        bars.append('<geom type="cylinder" pos="%g %g %g" size="%g %g"/>' % ((dk / 2 + 2.0) * math.cos(g) * k, (dk / 2 + 2.0) * math.sin(g) * k, kh / 2 * k, 2.0 * k, kh / 2 * k))
    g, tall = gate(size, r), 5.0                                         # the gate's pins: through the slot's way under the bars, square to them
    for name in ('before', 'behind'):
        x, z = level + g[name + '_mm'] * math.cos(a) + (bt + tall) * math.sin(a), g[name + '_mm'] * math.sin(a) - (bt + tall) * math.cos(a)
        bars.append('<geom name="%s" type="cylinder" pos="%g 0 %g" size="%g %g" euler="0 %g 0"/>' % (name, x * k, z * k, r['pin_mm'][size] / 2 * k, tall * k, -r['slope_deg']))
    bodies = []
    for i in range(count):
        along = gate(size, r)['first_mm'] + (i + 0.3) * dk * 1.05
        x, z = level + along * math.cos(a) - 0.3 * math.sin(a), along * math.sin(a) + 0.3 * math.cos(a)
        bodies.append('<body name="s%d" pos="%g %g %g" euler="0 %g 0"><freejoint/><geom type="cylinder" pos="0 0 %g" size="%g %g" density="7850"/><geom type="capsule" fromto="0 0 0 0 0 %g" size="%g" density="7850"/></body>' % (i, x * k, 0.0, z * k, -r['slope_deg'], kh / 2 * k, dk / 2 * k, kh / 2 * k, -(long_mm - d / 2.0) * k, d / 2 * k))
    return '<mujoco><compiler angle="degree"/><option timestep="0.0002" integrator="implicitfast" cone="elliptic"/><default><geom friction="%g 0.001 0.00001" condim="4" solref="0.002 1"/></default><worldbody>%s%s</worldbody></mujoco>' % (friction, ''.join(bars), ''.join(bodies))


def run(size, long_mm, count, picks, friction=0.2, r=None, most_s=3.0, lift_mm_s=100.0):
    """-> one dict a pick: off_mm from where the cup aims, back_mm from the stop's middle, lean_deg, seconds, arrived; next_mm: level distance to the next screw meanwhile; still: it stays while the queue moves up"""
    import mujoco
    import numpy as np
    r, dk = dict(RAIL, **(r or {})), H.SCREWS[size]['dk'][1]
    m = mujoco.MjModel.from_xml_string(_xml(size, long_mm, count, friction, r))
    d = mujoco.MjData(m)
    out, h = [], m.opt.timestep

    def rest(i):
        quiet, t = 0.0, 0.0
        while t < most_s and quiet < 0.1:
            mujoco.mj_step(m, d)
            t += h
            v = d.qvel[6 * i:6 * i + 6]
            near = np.hypot(*d.qpos[7 * i:7 * i + 2]) < 0.5e-3 * dk
            quiet = quiet + h if near and np.abs(v[:3]).max() < 2e-3 and np.abs(v[3:]).max() < 0.2 else 0.0
        p, q = d.qpos[7 * i:7 * i + 3] * 1000.0, d.qpos[7 * i + 3:7 * i + 7]
        lean = math.degrees(math.acos(max(-1.0, min(1.0, 1.0 - 2.0 * (q[1] ** 2 + q[2] ** 2)))))
        return dict(off_mm=float(np.hypot(p[0] - r['aim_mm'], p[1])), back_mm=float(p[0]), lean_deg=lean, up_mm=float(p[2]), seconds=t, arrived=quiet >= 0.1)

    pins = {n: mujoco.mj_name2id(m, mujoco.mjtObj.mjOBJ_GEOM, n) for n in ('before', 'behind')}

    def pin(name, there):
        m.geom_contype[pins[name]] = m.geom_conaffinity[pins[name]] = int(there)

    def wait(t):
        for _ in range(int(t / h)):
            mujoco.mj_step(m, d)

    pin('behind', False)
    wait(0.5)
    for i in range(picks):
        pin('behind', True)
        wait(0.05)
        pin('before', False)
        got = rest(i)
        pin('before', True)
        pin('behind', False)
        alone = min(math.hypot(d.qpos[7 * j] - d.qpos[7 * i], d.qpos[7 * j + 1] - d.qpos[7 * i + 1]) for j in range(i + 1, count)) * 1000.0
        wait(0.3)
        out.append(dict(got, next_mm=alone, still=bool(abs(d.qpos[7 * i] * 1000.0 - got['back_mm']) < 0.1)))
        if not got['arrived']:
            break
        at, z = d.qpos[7 * i:7 * i + 7].copy(), 0.0
        while z < (long_mm + 12.0) / 1000.0:                              # the cup lifts it straight up
            z += lift_mm_s / 1000.0 * h
            d.qpos[7 * i:7 * i + 7] = at
            d.qpos[7 * i + 2] = at[2] + z
            d.qvel[6 * i:6 * i + 6] = (0, 0, lift_mm_s / 1000.0, 0, 0, 0)
            mujoco.mj_step(m, d)
        m.geom_contype[m.body_geomadr[i + 1]:m.body_geomadr[i + 1] + 2] = 0
        m.geom_conaffinity[m.body_geomadr[i + 1]:m.body_geomadr[i + 1] + 2] = 0
    return out
