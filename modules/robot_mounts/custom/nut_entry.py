"""
@module robot_mounts.custom.nut_entry

Does a square nut, let go over the mouth of its chute a little off and a little askew, end flat in its slot?
lowered: the finger tips keep it until its end stands LET_GO deep, giving way sideways as an arm does (2 N/mm); else it is dropped from just over the mouth. A MuJoCo run of econ's nut loader (guide plate, stick; figures of
2026-12-30, computed, nothing printed): the nut falls by its own weight, then the stick comes down with a limited push. Needs mujoco.

  seat(off_mm (x, y), lean_deg, lean_toward_deg, turn_deg, push_n, friction, lowered)   -> dict(seated, depth_mm: of the nut's upper face under the chute's top, home_mm, lean_deg)

The slot's crush rib is not here (its push, 6 to 19 N, comes on top), nor the finger tips letting go. mm outside, m inside.
"""
import math

NUT = (10.0, 7.5, 10.0)                        # along the panel, across, the way it goes in
# The mouth must be SHALLOWER than LET_GO, so that the nut's end stands in the straight part before the tips open: with a mouth 6 deep it tipped over on the flank (run 2026-12-30).
LET_GO = 4.5                                   # the tips hold the nut's upper 5.5 mm and end on the guide's top: so deep its end can be brought
HOLD = (2000.0, 5.0)                           # N/m sideways, N m/rad against leaning, of the arm that holds it: a choice, no arm of ours is measured
CHUTE = dict(wide=(10.3, 7.8), straight=11.0, mouth=3.0, slot=10.3)      # the straight part, a 45 degree mouth over it, the slot in the panel under it
STICK = (9.9, 7.4, 14.15)
START = -0.5                                   # how deep the nut's end stands in the mouth when it is let go: just over it, touching nothing


def _xml(off, lean, toward, turn, push, mu, held, pose=None):
    (wx, wy), s, m, d = CHUTE['wide'], CHUTE['straight'], CHUTE['mouth'], CHUTE['slot']
    k, low = 1e-3, -(m + s + d)
    walls = []
    for ax, w, other in ((0, wx, wy), (1, wy, wx)):
        for sg in (1, -1):
            pos = [0.0, 0.0, (low - m) / 2.0]
            size = [0, 0, (s + d) / 2.0]
            pos[ax], size[ax], size[1 - ax] = sg * (w / 2.0 + 3.0), 3.0, other / 2.0 + 6.0
            walls.append('<geom type="box" pos="%g %g %g" size="%g %g %g"/>' % tuple(v * k for v in pos + size))
            c = [0.0, 0.0, -m / 2.0]                          # the 45 degree flank, its face from the straight wall's upper edge outward
            r = 2.0
            c[ax] = sg * (w / 2.0 + m / 2.0 + r * math.sqrt(0.5))
            c[2] -= r * math.sqrt(0.5)
            half = [m * math.sqrt(0.5), other / 2.0 + 8.0, r] if ax == 0 else [other / 2.0 + 8.0, m * math.sqrt(0.5), r]
            ang = -sg * 45.0 if ax == 0 else sg * 45.0
            walls.append('<geom type="box" pos="%g %g %g" size="%g %g %g" axisangle="%s %g"/>' % (*[v * k for v in c + half], '0 1 0' if ax == 0 else '1 0 0', ang))
    t = math.radians(toward)
    start = NUT[2] / 2.0 - START
    block = '<geom name="n" type="box" size="%g %g %g" mass="%g"/>' % (NUT[0] / 2 * k, NUT[1] / 2 * k, NUT[2] / 2 * k, 0.0007)
    tilt = 'axisangle="%g %g 0 %g"' % (-math.sin(t), math.cos(t), lean)
    if held:                                              # stage one: in the tips of a hand on springs, lowered with a limited push
        nut = '''<body name="hand" pos="%g %g %g"><joint name="hx" type="slide" axis="1 0 0" stiffness="%g" damping="40"/><joint name="hy" type="slide" axis="0 1 0" stiffness="%g" damping="40"/>
<joint name="hz" type="slide" axis="0 0 1" damping="20"/><inertial pos="0 0 0" mass="0.3" diaginertia="1e-3 1e-3 1e-3"/><body name="nut" %s><joint type="hinge" axis="1 0 0" stiffness="%g" damping="0.05"/>
<joint type="hinge" axis="0 1 0" stiffness="%g" damping="0.05"/><joint type="hinge" axis="0 0 1" stiffness="%g" damping="0.05"/><inertial pos="0 0 0" mass="0.1" diaginertia="2e-4 2e-4 2e-4"/>
<body name="turned" axisangle="0 0 1 %g">%s</body></body></body>''' % (off[0] * k, off[1] * k, start * k, HOLD[0], HOLD[0], tilt, HOLD[1], HOLD[1], HOLD[1], turn, block)
        act = '<position name="down" joint="hz" kp="8000" forcerange="-%g %g"/>' % (push, push)
        return _WORLD % dict(mu=mu, walls=''.join(walls), floor=(low - 2.0) * k, things=nut, act=act)
    if pose is None:
        at, how = [off[0] * k, off[1] * k, start * k], tilt
        block = '<body name="turned" axisangle="0 0 1 %g">%s</body>' % (turn, block)
    else:
        at, how = pose[0], 'quat="%g %g %g %g"' % tuple(pose[1])
        block = '<body name="turned">%s</body>' % block
    nut = '<body name="nut" pos="%g %g %g" %s><freejoint/>%s</body>' % (*at, how, block)
    stick = '''<body name="stick" pos="0 0 %g"><joint name="z" type="slide" axis="0 0 1" damping="5"/><joint name="sx" type="slide" axis="1 0 0" stiffness="1000" damping="2"/>
<joint name="sy" type="slide" axis="0 1 0" stiffness="1000" damping="2"/><geom type="box" size="%g %g %g" mass="0.05"/></body>''' % ((STICK[2] / 2.0 + 25.0) * k, STICK[0] / 2 * k, STICK[1] / 2 * k, STICK[2] / 2 * k)
    act = '<position name="down" joint="z" kp="4000" forcerange="-%g %g"/>' % (push, push)
    return _WORLD % dict(mu=mu, walls=''.join(walls), floor=(low - 2.0) * k, things=nut + stick, act=act)


_WORLD = '''<mujoco><compiler angle="degree"/><option timestep="0.0002" integrator="implicitfast" cone="elliptic"/>
<default><geom friction="%(mu)g 0.001 0.0001" solref="0.001 1" condim="4"/></default><worldbody>%(walls)s
<geom type="box" pos="0 0 %(floor)g" size="0.012 0.012 0.002"/>%(things)s</worldbody><actuator>%(act)s</actuator></mujoco>'''


def seat(off_mm, lean_deg, lean_toward_deg, turn_deg, push_n, friction, lowered=True, lower_s=0.4, fall_s=0.4, push_s=0.8):
    import mujoco
    import numpy as np
    pose = None
    if lowered:
        m = mujoco.MjModel.from_xml_string(_xml(off_mm, lean_deg, lean_toward_deg, turn_deg, push_n, friction, True))
        d = mujoco.MjData(m)
        n0 = int(lower_s / m.opt.timestep)
        for i in range(n0):
            d.ctrl[0] = -(LET_GO - START) * 1e-3 * min(1.0, i / (0.8 * n0))
            mujoco.mj_step(m, d)
        pose = (d.body('turned').xpos.copy(), d.body('turned').xquat.copy())
    m = mujoco.MjModel.from_xml_string(_xml(off_mm, lean_deg, lean_toward_deg, turn_deg, push_n, friction, False, pose))
    d = mujoco.MjData(m)
    travel = 25.0 + STICK[2] + 0.5                                         # its shoulder would stop it at the chute's top
    n1, n2 = int(fall_s / m.opt.timestep), int(push_s / m.opt.timestep)
    for i in range(n1 + n2):
        d.ctrl[0] = 0.0 if i < n1 else -travel * 1e-3 * min(1.0, (i - n1) / (0.8 * n2))
        mujoco.mj_step(m, d)
    b = d.body('turned')
    up = b.xmat.reshape(3, 3)[:, 2]
    home = CHUTE['mouth'] + CHUTE['straight'] + CHUTE['slot'] - NUT[2]
    depth = -(b.xpos[2] * 1000.0 + NUT[2] / 2.0)
    lean = math.degrees(math.acos(min(1.0, abs(float(up[2])))))
    return dict(seated=bool(depth > home - 0.4 and lean < 3.0), depth_mm=float(depth), home_mm=home, lean_deg=lean)
