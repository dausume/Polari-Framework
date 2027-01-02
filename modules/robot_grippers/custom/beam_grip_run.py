"""
@module robot_grippers.custom.beam_grip_run

WHICH JAW HOLDS A BEAM BEST? A MuJoCo run of pads, rib and square jaws (gripper_fingers) on one beam: the hand comes from above, closes, lifts, then shakes the beam to and fro along and across it. Nothing built, nothing measured: friction and shaking are the caller's.

  run(beam, finger, hand, off_mm, shake_ms2, along_g...) -> dict(held, sank_mm, tipped_deg, turned_deg, most_n (greatest load up or down on one jaw), lifted)
beam: dict(across_mm, high_mm, long_mm, g, groove (open, lip, deep, heights: over the beam's middle) or None, free_below_mm: it lies on two bars so high, 0: on the table). off_mm: the jaws take it so far off its middle. The jaws are tilted as they would be at this width (gripper_fingers.TILT).
held: did not drop, sank or slid less than SLID_MOST mm, tipped and turned less than TIP_MOST degrees, and no end of a rib or lip bore more than its most_n.
Rigid bodies: the hand itself, fingers and wrist do not bend, and the hand's force is steady, so what bends in reality is not seen. Flat faces touch at their corners here, which makes friction hold tipping somewhat BETTER than gripper_fingers reckons. Needs mujoco. mm, g, N, degrees.
"""
import math

from robot_grippers.custom import gripper_fingers as F

SLID_MOST, TIP_MOST = 3.0, 3.0
LIFT_MM = 60.0


def _box(name, x0, x1, y, z0, z1, cls):
    return '<geom name="%s" class="%s" type="box" pos="%.6f 0 %.6f" size="%.6f %.6f %.6f"/>' % (name, cls, (x0 + x1) / 2000, (z0 + z1) / 2000, abs(x1 - x0) / 2000, y / 2000, abs(z1 - z0) / 2000)


def _beam(b):
    """boxes of its cross-section, its middle at the origin"""
    w, h, n, g = b['across_mm'] / 2.0, b['high_mm'] / 2.0, b['long_mm'], b.get('groove')
    if not g:
        return _box('b0', -w, w, n, -h, h, 'beam')
    out = [_box('b0', -(w - g['deep']), w - g['deep'], n, -h, h, 'beam')]
    for s in (-1, 1):
        edges = [-h] + [z + v * g['open'] / 2.0 for z in sorted(g['heights']) for v in (-1, 1)] + [h]
        for i in range(0, len(edges), 2):
            out.append(_box('b%d%d' % (s + 1, i), s * (w - g['lip']), s * w, n, edges[i], edges[i + 1], 'beam'))
    return ''.join(out)


def _jaw(f, s, h, at):
    """its face at x = 0, part on the -s side; z = 0 is the beam's middle; at: height of the groove a rib goes into"""
    y = f['wide_mm']
    inner = f.get('inner_high_mm') or 0.0
    low = -inner / 2.0 if inner else -h / 2.0
    high = f['high_mm']
    z0 = low if f['kind'] == 'square' else -high / 2.0 + (at if f['kind'] == 'rib' else 0.0)
    z1 = inner / 2.0 if inner else z0 + high
    out = [_box('j%d' % s, 0.0, s * 8.0, y, z0, z1, 'jaw')]
    if f['kind'] == 'rib':
        out.append(_box('r%d' % s, -s * f['rib_deep_mm'], 0.0, y, at - f['rib_high_mm'] / 2.0, at + f['rib_high_mm'] / 2.0, 'jaw'))
    if f['kind'] == 'square':
        out.append(_box('l%d' % s, -s * f['ledge_mm'], s * 8.0, y, low - f['thick_mm'], low, 'jaw'))
        if inner:
            out.append(_box('o%d' % s, -s * f['ledge_mm'], s * 8.0, y, inner / 2.0, inner / 2.0 + f['thick_mm'], 'jaw'))
    return ''.join(out)


def _xml(b, f, hand, off_mm, friction, back_mm):
    w, h, n, kg = b['across_mm'], b['high_mm'], b['long_mm'], b['g'] / 1000.0
    free = b.get('free_below_mm') or 0.0
    bars = ''.join('<geom class="floor" type="box" pos="0 %.5f %.5f" size="%.5f 0.004 %.5f"/>' % (y / 1000, free / 2000, w / 2000, free / 2000) for y in (-0.42 * n + off_mm, 0.42 * n + off_mm)) if free else ''
    tilt = F.TILT * (w - f['at_mm'])
    ine = (kg * (n * n + h * h) / 12e6, kg * (w * w + h * h) / 12e6, kg * (n * n + w * w) / 12e6)
    jaws = ''.join('<body name="jaw%d" pos="%.6f 0 0"><joint name="x%d" type="slide" axis="%d 0 0" damping="20"/><inertial pos="0 0 0" mass="0.05" diaginertia="1e-5 1e-5 1e-5"/><body euler="0 %.6f 0">%s</body></body>' % (s + 1, s * (w / 2 + back_mm) / 1000, s + 1, -s, -s * tilt, _jaw(f, s, h, max((b.get('groove') or dict(heights=(0.0,)))['heights']))) for s in (-1, 1))
    return """<mujoco><compiler angle="radian"/><option timestep="0.0005" gravity="0 0 -9.80665" integrator="implicitfast" cone="elliptic" impratio="20" noslip_iterations="5"/>
<default><default class="beam"><geom contype="1" conaffinity="6" friction="%(mu)g 0 0" solref="0.002 1" mass="0"/></default><default class="jaw"><geom contype="2" conaffinity="1" friction="%(mu)g 0 0" solref="0.002 1" mass="0.001"/></default>
<default class="floor"><geom contype="4" conaffinity="1" friction="0.3 0 0" solref="0.002 1"/></default></default>
<worldbody><geom class="floor" type="plane" size="2 2 0.1"/>%(bars)s
<body name="beam" pos="0 %(off).6f %(z).6f"><freejoint/><inertial pos="0 0 0" mass="%(kg)g" diaginertia="%(ix)g %(iy)g %(iz)g"/>%(beam)s</body>
<body name="hand" pos="0 0 %(z).6f"><joint name="hx" type="slide" axis="1 0 0"/><joint name="hy" type="slide" axis="0 1 0"/><joint name="hz" type="slide" axis="0 0 1"/><inertial pos="0 0 0" mass="5" diaginertia="0.01 0.01 0.01"/>%(jaws)s</body></worldbody>
<equality><joint joint1="x0" joint2="x2" solref="0.002 1"/></equality>
<actuator><position joint="hx" kp="200000" kv="2000"/><position joint="hy" kp="200000" kv="2000"/><position joint="hz" kp="200000" kv="2000"/><motor name="f0" joint="x0"/><motor name="f2" joint="x2"/></actuator></mujoco>""" % dict(
        mu=friction, bars=bars, off=off_mm / 1000, z=(free + h / 2.0 + 0.02) / 1000, kg=kg, ix=ine[0], iy=ine[1], iz=ine[2], beam=_beam(b), jaws=jaws)


def run(b, f, hand, off_mm, shake_ms2, shake_hz=3.0, friction=None):
    """friction: in the run only (None: the finger's own). shake: first across, then along, then up and down, one second each"""
    import mujoco
    import numpy as np
    back = max(f.get('rib_deep_mm', 0.0), f.get('ledge_mm', 0.0)) + 2.0
    m = mujoco.MjModel.from_xml_string(_xml(b, f, hand, off_mm, f['friction'] if friction is None else friction, back))
    d = mujoco.MjData(m)
    dt, beam, hnd = m.opt.timestep, m.body('beam').id, m.body('hand').id
    jaw_of = {g: m.geom(g).name[1:] for g in range(m.ngeom) if m.geom(g).name[:1] in 'jrlo' and m.geom(g).name}
    mg = b['g'] / 1000.0 * F.G
    swing, om = shake_ms2 / (2 * math.pi * shake_hz) ** 2, 2 * math.pi * shake_hz
    CLOSE, LIFT, REST, SHAKE = 0.5, 0.6, 0.2, 1.0
    ref, most, worst = None, 0.0, [0.0, 0.0, 0.0]
    c6 = np.zeros(6)
    total = CLOSE + LIFT + REST + 3 * SHAKE
    for i in range(int(total / dt)):
        t = i * dt
        force = hand['force_n'] * min(1.0, t / 0.2)
        d.ctrl[3] = d.ctrl[4] = force
        u = min(1.0, max(0.0, (t - CLOSE) / LIFT))
        goal = [0.0, 0.0, LIFT_MM / 1000 * (10 * u ** 3 - 15 * u ** 4 + 6 * u ** 5)]
        s = t - CLOSE - LIFT - REST
        if s > 0:
            k = min(2, int(s / SHAKE))
            r = s - k * SHAKE
            goal[(0, 1, 2)[k]] += swing * math.sin(om * r) * math.sin(math.pi * r / SHAKE) ** 2
        d.ctrl[:3] = goal
        mujoco.mj_step(m, d)
        if ref is None and t >= CLOSE - dt:
            ref = (d.xpos[beam] - d.xpos[hnd]).copy(), d.xmat[beam].reshape(3, 3).copy()
        if t > CLOSE:
            R = d.xmat[beam].reshape(3, 3)
            # what moved is where the jaws hold, not the beam's middle
            at = d.xpos[beam] + R @ np.array([0, -off_mm / 1000, 0]) - d.xpos[hnd]
            at0 = ref[0] + ref[1] @ np.array([0, -off_mm / 1000, 0])
            worst[0] = max(worst[0], 1000 * float(np.linalg.norm(at - at0)))
            worst[1] = max(worst[1], math.degrees(abs(math.asin(max(-1.0, min(1.0, R[2, 1]))))), math.degrees(abs(math.asin(max(-1.0, min(1.0, R[2, 0]))))))
            worst[2] = max(worst[2], math.degrees(abs(math.atan2(R[0, 1], R[1, 1]))))
            if i % 4 == 0:
                up = {}
                for c in range(d.ncon):
                    con = d.contact[c]
                    g = con.geom1 if con.geom1 in jaw_of else con.geom2
                    if g in jaw_of:
                        mujoco.mj_contactForce(m, d, c, c6)
                        z = abs(float((con.frame.reshape(3, 3).T @ c6[:3])[2]))
                        side = 'front' if con.pos[1] > d.xpos[hnd][1] else 'back'
                        up[(jaw_of[g], side)] = up.get((jaw_of[g], side), 0.0) + z
                most = max([most] + list(up.values()))
            if worst[0] > 30.0 or worst[1] > 45.0:
                break
    lifted = bool(d.xpos[beam][2] * 1000 > (b.get('free_below_mm') or 0.0) + b['high_mm'] / 2.0 + LIFT_MM / 2.0)
    return dict(held=bool(lifted and most <= f.get('most_n', most) and worst[0] <= SLID_MOST and max(worst[1:]) <= TIP_MOST), lifted=lifted, sank_mm=worst[0], tipped_deg=worst[1], turned_deg=worst[2], most_n=most, weighs_n=mg)


def reach(b, f, hand, shake_ms2, step_mm, **k):
    """the farthest off its middle, in steps, at which it is still held, every nearer one held too; None: not even at its middle"""
    far, off, most = None, 0.0, b['long_mm'] / 2.0 - f['wide_mm'] / 2.0
    while off <= most:
        if not run(b, f, hand, off, shake_ms2, **k)['held']:
            break
        far, off = off, off + step_mm
    return far
