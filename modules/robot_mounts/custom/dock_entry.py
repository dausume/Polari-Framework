"""
@module robot_mounts.custom.dock_entry

Does a head's nose find its way into the jig's dock when the arm is off? A MuJoCo run of econ's two-lug nose and cone dock (figures 2026-12-30, NOSE and DOCK;
nothing printed). The head hangs on springs in place of an arm: how stiff an arm is at its tool is not held for any of ours, so `lateral_n_mm` and `tilt_nm_rad`
are stated by the caller, and the answer is given over a range of them. Needs mujoco; no arm model, no gravity, straight down with a limited push.

  enter(err_mm, toward_deg, tilt_deg, tilt_toward_deg, turn_deg, lateral_n_mm, tilt_nm_rad, push_n, friction)
     -> dict(went_in, depth_mm of the nose's end, needed_mm, side_n: the greatest sideways push on the dock)
Solids are laid out in sectors of a ring (convex), so the cone has flats: 24 of them cut 0.1 mm off its mouth.
"""
import math

NOSE = dict(r=7.9, long=11.8, lug_r=10.3, lug_deg=60.0, lug_from=3.15, lug_h=3.0)
DOCK = dict(bore_r=8.05, cone_deg=35.0, cone_deep=5.7, open_deg=72.0, open_r=10.45, ledge=3.0, outer_r=15.65, pocket=5.0)
SECTORS = 60


def _sector(a0, a1, ri_top, ri_low, z_top, z_low, ro):
    """Corner points of one convex piece of a ring, its inner face sloping from ri_top at z_top to ri_low at z_low (mm -> m)."""
    out = []
    for a in (a0, a1):
        c, s = math.cos(a), math.sin(a)
        grow = 1.0 / math.cos((a1 - a0) / 2.0)                          # the outer flats; the inner corners lie on the circle, so flats cut inward
        for r, z in ((ri_top * grow, z_top), (ri_low * grow, z_low), (ro, z_top), (ro, z_low)):
            out += [r * c / 1000.0, r * s / 1000.0, z / 1000.0]
    return ' '.join('%.7f' % v for v in out)


def _xml(tilt_deg, tilt_toward_deg, turn_deg, err, lateral_n_mm, tilt_nm_rad, push_n, friction):
    d, n, mesh, geom = DOCK, NOSE, [], []
    mouth = d['bore_r'] + d['cone_deep'] * math.tan(math.radians(d['cone_deg']))
    k = 0

    def piece(*a):
        nonlocal k
        mesh.append('<mesh name="m%d" vertex="%s"/>' % (k, _sector(*a)))
        geom.append('<geom type="mesh" mesh="m%d" class="dock"/>' % k)
        k += 1
    low = d['cone_deep'] + d['ledge']
    for i in range(SECTORS):
        a0, a1 = 2 * math.pi * i / SECTORS, 2 * math.pi * (i + 1) / SECTORS
        mid = math.degrees((a0 + a1) / 2) % 180.0
        opening = min(mid, 180.0 - mid) < d['open_deg'] / 2.0
        if opening:
            piece(a0, a1, max(mouth, d['open_r']), d['open_r'], 0.0, -d['cone_deep'], d['outer_r'])
            piece(a0, a1, d['open_r'], d['open_r'], -d['cone_deep'], -low, d['outer_r'])
        else:
            piece(a0, a1, mouth, d['bore_r'], 0.0, -d['cone_deep'], d['outer_r'])
            piece(a0, a1, d['bore_r'], d['bore_r'], -d['cone_deep'], -low, d['outer_r'])
        piece(a0, a1, d['open_r'], d['open_r'], -low, -low - d['pocket'], d['outer_r'])
    lugs = []
    for side in (0.0, math.pi):
        for j in range(10):                                             # each lug as thin wedges
            a0 = side + math.radians(-n['lug_deg'] / 2 + n['lug_deg'] * j / 10)
            a1 = side + math.radians(-n['lug_deg'] / 2 + n['lug_deg'] * (j + 1) / 10)
            top = n['long'] - n['lug_from']                             # above the nose's end, which is the body's origin
            pts = []
            for a in (a0, a1):
                for r in (n['r'] - 1.0, n['lug_r']):
                    for z in (top, top - n['lug_h']):
                        pts += [r * math.cos(a) / 1000, r * math.sin(a) / 1000, z / 1000]
            mesh.append('<mesh name="l%d" vertex="%s"/>' % (len(lugs), ' '.join('%.7f' % v for v in pts)))
            lugs.append('<geom type="mesh" mesh="l%d" class="head"/>' % len(lugs))
    t, w = math.radians(tilt_deg), math.radians(tilt_toward_deg)
    return """<mujoco><option timestep="0.0005" gravity="0 0 0" integrator="implicitfast" cone="elliptic"/>
<default><default class="dock"><geom contype="1" conaffinity="2" friction="%(f)g 0 0" solref="0.002 1"/></default>
<default class="head"><geom contype="2" conaffinity="1" friction="%(f)g 0 0" solref="0.002 1" mass="0.005"/></default></default>
<asset>%(mesh)s</asset><worldbody>%(geom)s
<body name="arm" pos="%(x).7f %(y).7f 0.002" ><joint name="x" type="slide" axis="1 0 0" stiffness="%(k)g" damping="%(b)g"/><joint name="y" type="slide" axis="0 1 0" stiffness="%(k)g" damping="%(b)g"/>
<joint name="z" type="slide" axis="0 0 1" damping="20"/><inertial pos="0 0 0" mass="0.3" diaginertia="1e-3 1e-3 1e-3"/>
<body name="nose" axisangle="%(ax).7f %(ay).7f 0 %(t).7f"><joint name="rx" type="hinge" axis="1 0 0" stiffness="%(kr)g" damping="0.05"/><joint name="ry" type="hinge" axis="0 1 0" stiffness="%(kr)g" damping="0.05"/>
<joint name="rz" type="hinge" axis="0 0 1" stiffness="%(kr)g" damping="0.05"/><inertial pos="0 0 0.02" mass="0.1" diaginertia="2e-4 2e-4 2e-4"/>
<body axisangle="0 0 1 %(turn).7f"><geom type="cylinder" size="%(r).7f %(h).7f" pos="0 0 %(h).7f" class="head"/>%(lugs)s</body></body></body></worldbody>
<actuator><position name="down" joint="z" kp="8000" forcerange="-%(push)g %(push)g"/></actuator></mujoco>""" % dict(
        f=friction, mesh=''.join(mesh), geom=''.join(geom), lugs=''.join(lugs), x=err[0] / 1000, y=err[1] / 1000, k=lateral_n_mm * 1000, b=2 * math.sqrt(lateral_n_mm * 1000 * 0.4),
        kr=tilt_nm_rad, ax=-math.sin(w), ay=math.cos(w), t=t, turn=math.radians(turn_deg), r=n['r'] / 1000, h=n['long'] / 2000, push=push_n)


def enter(err_mm, toward_deg, tilt_deg, tilt_toward_deg, turn_deg, lateral_n_mm, tilt_nm_rad, push_n, friction, seconds=1.0):
    import mujoco
    import numpy as np
    m = mujoco.MjModel.from_xml_string(('%s' % _xml(tilt_deg, tilt_toward_deg, turn_deg, (err_mm * math.cos(math.radians(toward_deg)), err_mm * math.sin(math.radians(toward_deg))),
                                                    lateral_n_mm, tilt_nm_rad, push_n, friction)).replace('<mujoco>', '<mujoco><compiler angle="radian"/>'))
    d = mujoco.MjData(m)
    needed = DOCK['cone_deep'] + DOCK['ledge'] + NOSE['long'] - NOSE['lug_from'] + 0.1      # the lugs' tops clear under the ledge
    goal, side = needed + 0.6, 0.0
    steps = int(seconds / m.opt.timestep)
    for i in range(steps):
        d.ctrl[0] = -(goal + 2.0) / 1000.0 * min(1.0, i / (0.8 * steps))
        mujoco.mj_step(m, d)
        side = max(side, float(np.hypot(d.qpos[0], d.qpos[1])) * lateral_n_mm * 1000)
    depth = -(d.body('nose').xpos[2]) * 1000.0
    return dict(went_in=bool(depth >= needed), depth_mm=float(depth), needed_mm=float(needed), side_n=side)
