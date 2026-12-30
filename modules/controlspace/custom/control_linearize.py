"""
@module controlspace.custom.control_linearize

cs-7 (CONTROL_SPACE_PLAN): a control-plant taken FROM A BENCH: a MuJoCo world linearised about a rest point into the
linear model LQR / LQG design on, and the same world as a control-plant a design can be tried against.

  linearise(xml, actuator, joint, at)   -> the discrete model (a, b, c at the world's timestep), in DEVIATIONS from
                                           the rest point: u is drive added to the rest drive, y is the joint's
                                           position minus its rest position. MuJoCo's own finite differences
                                           (mjd_transitionFD, centred) of its own step: nothing is re-derived here.
  review(xml, ..., model, drive, seconds) -> the simplification replayed against the detailed world: the same drive
                                           step given to both, the worst difference between them. A linear model is
                                           only as good as this says, at the size of motion it was replayed at.
  world_plant(xml, actuator, joint, at) -> the world itself as a (step, read) control-plant in the same deviations.

A model about a point that is not a rest point would need a constant term the linear form does not carry: refused.
Needs mujoco (a capped container on isle-core); importing this module without it raises ImportError at the call.
"""
import hashlib

import numpy as np


def _mj():
    try:
        import mujoco
    except ImportError:
        raise ValueError('this needs MuJoCo, which is not installed here: run it where the physics bench runs')
    return mujoco


REST_ACC = 1e-6          # rad/s^2 or m/s^2: the solver's own residual at a true rest point is far below this


def _open(xml, actuator, joint, at):
    mj = _mj()
    if at is None or not str(at).strip():
        raise ValueError("state `at`: the rest point to work about: 'model' (the world as drawn, no drive) or the name "
                         "of a keyframe of the world")
    try:
        m = mj.MjModel.from_xml_string(xml)
    except Exception as exc:                                     # noqa: BLE001 - mujoco raises its own error types
        raise ValueError('the world does not load: %s' % exc)
    d = mj.MjData(m)
    if at != 'model':
        k = mj.mj_name2id(m, mj.mjtObj.mjOBJ_KEY, at)
        if k < 0:
            raise ValueError("the world has no keyframe '%s'" % at)
        mj.mj_resetDataKeyframe(m, d, k)
    a = mj.mj_name2id(m, mj.mjtObj.mjOBJ_ACTUATOR, actuator)
    j = mj.mj_name2id(m, mj.mjtObj.mjOBJ_JOINT, joint)
    if a < 0 or j < 0:
        raise ValueError("the world has no %s '%s'" % (('actuator', actuator) if a < 0 else ('joint', joint)))
    if int(m.jnt_type[j]) not in (int(mj.mjtJoint.mjJNT_HINGE), int(mj.mjtJoint.mjJNT_SLIDE)):
        raise ValueError("joint '%s' is not a hinge or a slide: its position is not one number" % joint)
    mj.mj_forward(m, d)
    worst = float(np.abs(d.qacc).max()) if m.nv else 0.0
    if worst > REST_ACC or float(np.abs(d.qvel).max()) > 0:
        raise ValueError("'%s' is not a rest point of the world: it is accelerating at up to %.3g (limit %.0e) with "
                         "that drive. Give a keyframe that holds still (its ctrl is the holding drive)" % (at, worst, REST_ACC))
    return mj, m, d, a, j


def linearise(xml, actuator, joint, at, eps=1e-6):
    """-> dict(a, b, c, period_s, states, rest, facts)."""
    mj, m, d, a, j = _open(xml, actuator, joint, at)
    n = 2 * m.nv + m.na
    A, B = np.zeros((n, n)), np.zeros((n, m.nu))
    mj.mjd_transitionFD(m, d, eps, True, A, B, None, None)
    c = np.zeros((1, n))
    c[0, m.jnt_dofadr[j]] = 1.0
    names = []
    for part in ('position', 'velocity'):
        for dof in range(m.nv):
            names.append('%s of %s' % (part, mj.mj_id2name(m, mj.mjtObj.mjOBJ_JOINT, m.dof_jntid[dof]) or 'dof %d' % dof))
    names += ['actuator state %d' % i for i in range(m.na)]
    return dict(a=A.tolist(), b=B[:, a:a + 1].tolist(), c=c.tolist(), period_s=float(m.opt.timestep), states=names,
                rest=dict(position=float(d.qpos[m.jnt_qposadr[j]]), drive=float(d.ctrl[a])),
                facts=dict(mujoco=mj.__version__, method='mjd_transitionFD, centred, eps %g' % eps, at=at,
                           actuator=actuator, joint=joint, world_sha256=hashlib.sha256(xml.encode()).hexdigest(),
                           poles=sorted((float(abs(z)) for z in np.linalg.eigvals(A)), reverse=True)))


def world_plant(xml, actuator, joint, at):
    """The world as a control-plant, in deviations from the rest point. -> a function making a fresh (step, read)."""
    mj, m0, d0, a, j = _open(xml, actuator, joint, at)
    q0, u0, h = float(d0.qpos[m0.jnt_qposadr[j]]), float(d0.ctrl[a]), float(m0.opt.timestep)
    qa, da = int(m0.jnt_qposadr[j]), int(m0.jnt_dofadr[j])
    start = (d0.qpos.copy(), d0.ctrl.copy())
    lim = m0.actuator_ctrlrange[a] if m0.actuator_ctrllimited[a] else None

    def make():
        d = mj.MjData(m0)
        d.qpos[:], d.ctrl[:] = start
        mj.mj_forward(m0, d)

        def step(u, dt):
            k = dt / h
            if abs(k - round(k)) > 1e-9 or round(k) < 1:
                raise ValueError('the control period %r s is not a whole number of the world\'s steps (%r s)' % (dt, h))
            d.ctrl[a] = u0 + u if lim is None else min(max(u0 + u, lim[0]), lim[1])
            for _ in range(int(round(k))):
                mj.mj_step(m0, d)
        from controlspace.custom.control_sim import _reader
        return step, _reader(lambda: float(d.qpos[qa]) - q0,
                             lambda: dict(position=float(d.qpos[qa]) - q0, velocity=float(d.qvel[da])))
    return make


def review(xml, actuator, joint, at, model, drive, seconds):
    """Replay: the same drive step (added to the rest drive, held) on the world and on its linear model.
    -> dict(drive, seconds, steps, largest_motion, worst_difference, relative): relative = worst / largest motion."""
    if not drive or not seconds or seconds <= 0:
        raise ValueError('a review states its drive step (not 0) and its duration in seconds')
    step, read = world_plant(xml, actuator, joint, at)()
    A, B, C = np.array(model['a']), np.array(model['b'])[:, 0], np.array(model['c'])[0]
    h = model['period_s']
    n = int(round(seconds / h))
    x, worst, big = np.zeros(A.shape[0]), 0.0, 0.0
    for _ in range(n):
        step(drive, h)
        x = A @ x + B * drive
        y = read()
        worst, big = max(worst, abs(y - float(C @ x))), max(big, abs(y))
    return dict(drive=drive, seconds=seconds, steps=n, largest_motion=big, worst_difference=worst,
                relative=None if big == 0 else worst / big)
