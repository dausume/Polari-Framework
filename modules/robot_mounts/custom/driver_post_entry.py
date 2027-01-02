"""
@module robot_mounts.custom.driver_post_entry

DOES THE SCREWDRIVER FIND ITS TWO POSTS when the plate at the top brings it down a little off? A MuJoCo run of the dock of open_driver_dock: two pointed posts on the jig, a cross-piece with two bushings on the tool, the tool hanging on soft springs under a lift.
Nothing printed, nothing measured. How soft the hanging is, friction and the plate's error are stated by the caller.

  enter(...) -> dict(went_in, depth_mm how far the bushings came down over the posts' points, needed_mm, side_n the greatest sideways pull on the lift, turned_nm the greatest turning on it, push_n the greatest push down, leak_nm)
The bushings are rings of flat convex pieces, so their bore is a polygon whose flats touch the stated circle. The posts are rigid. Needs mujoco. mm, degrees, N, N/mm, N m/rad.
"""
import math

from robot_mounts.custom import dock_entry as D

#: post: thick, its point's blunt end and length. bush: bore, how much wider its mouth is a side, over what height, how long. apart: between the posts
POST = dict(d=16.0, point_d=6.0, point_mm=10.0)
BUSH = dict(bore_d=16.2, open_mm=2.0, open_high_mm=3.5, long_mm=20.0, outer_d=28.0)
APART_MM, SECTORS = 120.0, 24


def _xml(p, b, kg, off, turn_deg, tilt, side_n_mm, turn_nm_rad, tilt_nm_rad, push_n, friction, hang_mm):
    mesh, rings = [], []
    r, ro, mouth = b['bore_d'] / 2.0, b['outer_d'] / 2.0, b['bore_d'] / 2.0 + b['open_mm']
    for s in (-1, 1):
        for i in range(SECTORS):
            a0, a1 = 2 * math.pi * i / SECTORS, 2 * math.pi * (i + 1) / SECTORS
            # the body's origin is the underside of the bushings' middle; z up
            for top, low, rt, rl in ((b['long_mm'], b['open_high_mm'], r, r), (b['open_high_mm'], 0.0, r, mouth)):
                n = 'b%d' % len(mesh)
                mesh.append('<mesh name="%s" vertex="%s"/>' % (n, D._sector(a0, a1, rt, rl, top, low, ro)))
                rings.append('<geom type="mesh" mesh="%s" pos="%.5f 0 0" class="tool"/>' % (n, s * APART_MM / 2000.0))
    pts = []
    for j in range(32):
        a = 2 * math.pi * j / 32
        pts += [p['d'] / 2000 * math.cos(a), p['d'] / 2000 * math.sin(a), -p['point_mm'] / 1000, p['point_d'] / 2000 * math.cos(a), p['point_d'] / 2000 * math.sin(a), 0.0]
    mesh.append('<mesh name="point" vertex="%s"/>' % ' '.join('%.7f' % v for v in pts))
    posts = ''.join('<geom type="mesh" mesh="point" pos="%.5f 0 0" class="post"/><geom type="cylinder" size="%.5f 0.05" pos="%.5f 0 %.5f" class="post"/>' % (s * APART_MM / 2000, p['d'] / 2000, s * APART_MM / 2000, -p['point_mm'] / 1000 - 0.05) for s in (-1, 1))
    t, w = math.radians(tilt[0]), math.radians(tilt[1])
    k = side_n_mm * 1000.0
    return """<mujoco><compiler angle="radian"/><option timestep="0.0005" gravity="0 0 -9.80665" integrator="implicitfast" cone="elliptic"/>
<default><default class="post"><geom contype="1" conaffinity="2" friction="%(f)g 0 0" solref="0.002 1"/></default><default class="tool"><geom contype="2" conaffinity="1" friction="%(f)g 0 0" solref="0.002 1" mass="0.001"/></default></default>
<asset>%(mesh)s</asset><worldbody>%(posts)s
<body name="lift" pos="%(x).6f %(y).6f 0.002"><joint name="z" type="slide" axis="0 0 1" damping="50"/><inertial pos="0 0 0" mass="0.2" diaginertia="1e-3 1e-3 1e-3"/>
<body name="hang" pos="0 0 %(hang).5f"><joint name="x" type="slide" axis="1 0 0" stiffness="%(k)g" damping="%(b)g"/><joint name="y" type="slide" axis="0 1 0" stiffness="%(k)g" damping="%(b)g"/>
<joint name="rx" type="hinge" axis="1 0 0" stiffness="%(ki)g" damping="0.6"/><joint name="ry" type="hinge" axis="0 1 0" stiffness="%(ki)g" damping="0.6"/><joint name="rz" type="hinge" axis="0 0 1" stiffness="%(kt)g" damping="0.05"/>
<inertial pos="0 0 %(com).5f" mass="%(kg)g" diaginertia="%(i)g %(i)g %(iz)g"/>
<body name="tool" pos="0 0 -%(hang).5f" quat="1 0 0 0"><body axisangle="%(ax).6f %(ay).6f 0 %(t).6f"><body axisangle="0 0 1 %(turn).6f">%(rings)s</body></body></body></body></body></worldbody>
<actuator><position name="down" joint="z" kp="20000" forcerange="-%(push)g 1000"/></actuator></mujoco>""" % dict(
        f=friction, mesh=''.join(mesh), posts=posts, rings=''.join(rings), x=off[0] / 1000, y=off[1] / 1000, hang=hang_mm / 1000, k=k, b=2 * 0.5 * math.sqrt(k * kg), kt=turn_nm_rad, ki=tilt_nm_rad,
        com=-hang_mm / 1000 * 0.5, kg=kg, i=kg * (0.224 ** 2 / 12 + 0.0375 ** 2 / 4), iz=kg * 0.0375 ** 2 / 2, ax=-math.sin(w), ay=math.cos(w), t=t, turn=math.radians(turn_deg), push=push_n)


def enter(off_mm, toward_deg, turn_deg, tilt_deg, tilt_toward_deg, kg, side_n_mm, turn_nm_rad, tilt_nm_rad, push_n, friction, hang_mm, mm_s, post=None, bush=None, twist_nm=0.0):
    """off_mm toward toward_deg (0: along the line through both posts), turned by turn_deg, tilted by tilt_deg: how the lift brings the tool. push_n: how hard the lift may push down beyond the tool's weight. hang_mm: from the bushings up to where the tool hangs. mm_s: speed down. twist_nm: once down, the screw's torque on the tool -> leak_nm, what of it reaches the lift"""
    import mujoco
    p, b = dict(POST, **(post or {})), dict(BUSH, **(bush or {}))
    m = mujoco.MjModel.from_xml_string(_xml(p, b, kg, (off_mm * math.cos(math.radians(toward_deg)), off_mm * math.sin(math.radians(toward_deg))), turn_deg, (tilt_deg, tilt_toward_deg), side_n_mm, turn_nm_rad, tilt_nm_rad, push_n, friction, hang_mm))
    d = mujoco.MjData(m)
    needed = p['point_mm'] + b['long_mm']                              # the whole bushing is past the point; the lift aims 7 mm deeper, for friction keeps it a little high
    aim = needed + 7.0
    steps = int((aim + 2.0) / mm_s / m.opt.timestep)
    q = {n: m.joint(n).qposadr[0] for n in ('x', 'y', 'rz', 'z')}
    hold = (kg + 0.2) * 9.80665 / 20000.0                              # the lift carries the weight: without this it would hang a little low
    side = turned = push = 0.0
    for i in range(steps + 400):
        d.ctrl[0] = 0.0 - (aim + 2.0) / 1000.0 * min(1.0, i / float(steps)) + hold
        mujoco.mj_step(m, d)
        if i * m.opt.timestep > 0.02:
            side = max(side, math.hypot(d.qpos[q['x']], d.qpos[q['y']]) * 1000 * side_n_mm)
            turned = max(turned, abs(d.qpos[q['rz']]) * turn_nm_rad)
            push = max(push, -float(d.actuator_force[0]))
    depth = -(float(d.qpos[q['z']]) * 1000.0 + 2.0)                 # of the lift: the bushings of a leaning tool stand a little higher or lower
    leak = None
    if twist_nm and depth >= needed:
        before, v = float(d.qpos[q['rz']]), m.joint('rz').dofadr[0]
        for i in range(800):
            d.qfrc_applied[v] = twist_nm * min(1.0, i / 400.0)
            mujoco.mj_step(m, d)
        leak = abs(float(d.qpos[q['rz']]) - before) * turn_nm_rad
    return dict(leak_nm=leak, went_in=bool(depth >= needed), depth_mm=float(depth), needed_mm=needed, side_n=side, turned_nm=float(turned), push_n=push)
