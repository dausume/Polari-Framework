"""
@module controlspace.custom.control_synthesis

cs-5b (CONTROL_SPACE_PLAN): OPTIMAL linear control as a design step: LQR (the gain that minimises a stated cost
on a stated model) and LQG (LQR on the states a steady-state Kalman filter estimates from one measurement).

  model       x' = A x + B u, y = C x: a ControlPlant row of kind state_space (control_analyses.linear_model), one
              input (the drive), one measured output. Continuous time (discretised here, exactly, for a drive
              held constant over a period) or already discrete at the loop's period.
  weights     the cost is  sum over periods of  x'Qx + u'Ru.  Q and R are STATED by the designer: they are the
              design decision (how much each state's error matters against drive effort). No default.
  noise       for LQG: W (how much the model's states are disturbed each period) and V (the measurement's
              variance). STATED, with where they came from; they decide how far the estimate trusts the model
              against the sensor.

What comes out is ordinary control-space material: an LQG controller is ONE state_space node (control_sim), with
inputs (setpoint, measurement) and one output, so it validates, simulates, compiles to fixed point and runs on a
board exactly like a PID design. LQR with every state measured is a row of gains.

Numerics: numpy / scipy (scipy.linalg.solve_discrete_are, expm). Every result carries its own check: the Riccati
residual, the closed-loop poles, and for LQG the separation of controller and estimator poles.
"""
import math

import numpy as np


def _mat(what, v, rows=None, cols=None):
    try:
        m = np.array(v, dtype=float)
    except (TypeError, ValueError):
        raise ValueError('%s is not a matrix of numbers' % what)
    if m.ndim == 1:
        m = m.reshape(1, -1) if rows == 1 else m.reshape(-1, 1) if cols == 1 else m
    if m.ndim != 2 or (rows is not None and m.shape[0] != rows) or (cols is not None and m.shape[1] != cols) \
            or not np.all(np.isfinite(m)):
        raise ValueError('%s must be %s x %s finite numbers (got shape %s)' % (
            what, rows if rows is not None else 'n', cols if cols is not None else 'm', 'x'.join(map(str, m.shape))))
    return m


def weight(what, v, n, strictly=False):
    """A cost or noise weight as an n x n matrix: a list of n numbers is its diagonal. Must be symmetric and
    positive semi-definite (positive definite when `strictly`)."""
    if v is None:
        raise ValueError('%s is not stated: it is the design decision, there is no default' % what)
    m = np.array(v, dtype=float)
    if m.ndim == 0:
        m = m.reshape(1, 1)
    if m.ndim == 1:
        m = np.diag(m)
    if m.shape != (n, n) or not np.all(np.isfinite(m)):
        raise ValueError('%s must be %d numbers (a diagonal) or a %d x %d matrix' % (what, n, n, n))
    if not np.allclose(m, m.T, atol=1e-12 * max(1.0, float(np.abs(m).max()))):
        raise ValueError('%s is not symmetric' % what)
    ev = np.linalg.eigvalsh(m)
    if ev.min() < -1e-12 * max(1.0, abs(ev.max())) or (strictly and ev.min() <= 0):
        raise ValueError('%s must be positive %s' % (what, 'definite (every direction costs something)' if strictly
                                                     else 'semi-definite'))
    return m


def discretize(a, b, dt):
    """Continuous (A, B) -> discrete (Ad, Bd) for an input held constant over dt (zero-order hold), exactly, by
    the matrix exponential of [[A, B], [0, 0]] dt."""
    from scipy.linalg import expm
    n, m = b.shape
    blk = np.zeros((n + m, n + m))
    blk[:n, :n], blk[:n, n:] = a, b
    e = expm(blk * dt)
    return e[:n, :n], e[:n, n:]


def _dare(a, b, q, r, what):
    from scipy.linalg import solve_discrete_are
    try:
        p = solve_discrete_are(a, b, q, r)
    except (np.linalg.LinAlgError, ValueError) as exc:
        raise ValueError('%s has no stabilising solution for this model and these weights (%s): check that the drive '
                         'can reach, and the cost can see, every unstable state' % (what, exc))
    if not np.all(np.isfinite(p)):
        raise ValueError('%s did not converge' % what)
    return p


def lqr(ad, bd, q, r):
    """Discrete LQR: u = -K x minimising sum x'Qx + u'Ru. -> dict(K, P, poles, residual). `residual` is the
    largest entry of the Riccati equation evaluated at P, relative to P: the solution's own check."""
    p = _dare(ad, bd, q, r, 'the LQR equation')
    g = r + bd.T @ p @ bd
    k = np.linalg.solve(g, bd.T @ p @ ad)
    res = ad.T @ p @ ad - p - ad.T @ p @ bd @ k + q
    poles = np.linalg.eigvals(ad - bd @ k)
    if np.abs(poles).max() >= 1.0:
        raise ValueError('the LQR gain does not stabilise the model (largest pole %.6f)' % np.abs(poles).max())
    return dict(K=k, P=p, poles=poles, residual=float(np.abs(res).max() / max(1e-300, np.abs(p).max())))


def kalman(ad, c, w, v):
    """Steady-state Kalman PREDICTOR gain L:  xh+ = A xh + B u + L (y - C xh).  -> dict(L, P, poles, residual)."""
    p = _dare(ad.T, c.T, w, v, 'the estimator equation')
    s = c @ p @ c.T + v
    l_ = ad @ p @ c.T @ np.linalg.inv(s)
    res = ad @ p @ ad.T - p - l_ @ s @ l_.T + w
    poles = np.linalg.eigvals(ad - l_ @ c)
    if np.abs(poles).max() >= 1.0:
        raise ValueError('the estimator does not converge on this model (largest pole %.6f)' % np.abs(poles).max())
    return dict(L=l_, P=p, poles=poles, residual=float(np.abs(res).max() / max(1e-300, np.abs(p).max())))


def reference_gains(ad, bd, c):
    """(Nx, Nu): the state and the drive at which the output rests at 1. Refused when the model cannot hold its
    output at a constant (no such rest point)."""
    n = ad.shape[0]
    m = np.zeros((n + 1, n + 1))
    m[:n, :n], m[:n, n:], m[n:, :n] = ad - np.eye(n), bd, c
    if abs(np.linalg.det(m)) < 1e-12 * max(1.0, np.abs(m).max()) ** (n + 1):
        raise ValueError('this model cannot hold its output at a constant setpoint (no rest point): use integral action')
    sol = np.linalg.solve(m, np.concatenate([np.zeros(n), [1.0]]))
    return sol[:n].reshape(n, 1), float(sol[n])


def model_matrices(model, period_s):
    """A linear_model dict -> (Ad, Bd, C) at the loop's period. One drive, one measured output."""
    a, b, c = _mat('a', model['a']), _mat('b', model['b']), _mat('c', model['c'], rows=1)
    n = a.shape[0]
    if a.shape != (n, n) or b.shape != (n, 1) or c.shape != (1, n):
        raise ValueError('the model must have a (n x n), b (n x 1: one drive) and c (1 x n: one measured output); got '
                         '%s, %s, %s' % (a.shape, b.shape, c.shape))
    if model['time'] == 'continuous':
        ad, bd = discretize(a, b, period_s)
    else:
        k = period_s / float(model['period_s'])
        if abs(k - round(k)) > 1e-9 or round(k) < 1:
            raise ValueError('the model is discrete at %r s; the loop\'s period %r s is not a whole number of those '
                             'steps' % (model['period_s'], period_s))
        ad, bd = np.eye(n), np.zeros((n, 1))
        for _ in range(int(round(k))):          # k model steps with the drive held: A^k and (A^(k-1) + ... + I) B
            ad, bd = a @ ad, a @ bd + b
    return ad, bd, c


def _poles(p):
    return sorted(([float(z.real), float(z.imag)] for z in p), key=lambda z: (-math.hypot(*z), z[1]))


def lqr_design(model, period_s, q, r):
    """Full-state LQR on a stated model. -> dict(K, feedforward (Nx, Nu, the gain on the setpoint), poles, ...)."""
    ad, bd, c = model_matrices(model, period_s)
    n = ad.shape[0]
    res = lqr(ad, bd, weight('q', q, n), weight('r', r, 1, strictly=True))
    nx, nu = reference_gains(ad, bd, c)
    return dict(states=n, period_s=period_s, K=res['K'].tolist(), setpoint_gain=float(nu + (res['K'] @ nx)[0, 0]),
                rest_state=nx.ravel().tolist(), rest_drive=nu, poles=_poles(res['poles']),
                slowest_pole=float(np.abs(res['poles']).max()), riccati_residual=res['residual'],
                ad=ad.tolist(), bd=bd.tolist(), c=c.tolist())


def lqg_block(model, period_s, q, r, w, v, integral=None, qi=None):
    """LQG as ONE state_space block, inputs (setpoint, measurement), output the drive.

    integral False:  xh+ = (A - B K - L C) xh + B G r + L y;   u = -K xh + G r      (G = Nu + K Nx)
                     It rests on the setpoint only if the model is right and nothing pushes steadily on the control-plant.
    integral True:   one more state z, the running sum of (r - y) x period, weighted qi in the cost; the drive is
                     u = -Kx xh - Kz z. A steady push or a wrong gain is then removed (no feedforward needed).

    `integral` is stated either way (it changes what the loop does under a steady disturbance)."""
    if integral not in (True, False):
        raise ValueError('state integral: true (remove steady error under a constant disturbance) or false')
    ad, bd, c = model_matrices(model, period_s)
    n = ad.shape[0]
    qm, rm = weight('q', q, n), weight('r', r, 1, strictly=True)
    est = kalman(ad, c, weight('w', w, n), weight('v', v, 1, strictly=True))
    l_ = est['L']
    if integral:
        if qi is None or not (isinstance(qi, (int, float)) and not isinstance(qi, bool) and qi > 0):
            raise ValueError('with integral action state qi, the cost on the summed error (above 0)')
        aa = np.zeros((n + 1, n + 1))
        aa[:n, :n], aa[n, :n], aa[n, n] = ad, -period_s * c[0], 1.0
        ba = np.vstack([bd, [[0.0]]])
        qa = np.zeros((n + 1, n + 1))
        qa[:n, :n], qa[n, n] = qm, qi
        ctl = lqr(aa, ba, qa, rm)
        kx, kz = ctl['K'][:, :n], float(ctl['K'][0, n])
        a_blk = np.zeros((n + 1, n + 1))
        a_blk[:n, :n], a_blk[:n, n:], a_blk[n, n] = ad - bd @ kx - l_ @ c, -bd * kz, 1.0
        b_blk = np.zeros((n + 1, 2))
        b_blk[:n, 1:], b_blk[n, 0], b_blk[n, 1] = l_, period_s, -period_s
        c_blk, d_blk = np.concatenate([-kx[0], [-kz]]), [0.0, 0.0]
        extra = dict(K=kx.tolist(), Kz=kz)
    else:
        ctl = lqr(ad, bd, qm, rm)
        kx = ctl['K']
        nx, nu = reference_gains(ad, bd, c)
        g = float(nu + (kx @ nx)[0, 0])
        a_blk = ad - bd @ kx - l_ @ c
        b_blk = np.hstack([bd * g, l_])
        c_blk, d_blk = -kx[0], [g, 0.0]
        extra = dict(K=kx.tolist(), setpoint_gain=g)
    return dict(states=n, block_states=a_blk.shape[0], period_s=period_s, integral=bool(integral),
                a=a_blk.tolist(), b=b_blk.tolist(), c=np.asarray(c_blk).tolist(), d=list(d_blk), L=l_.tolist(),
                controller_poles=_poles(ctl['poles']), estimator_poles=_poles(est['poles']),
                slowest_pole=float(max(np.abs(ctl['poles']).max(), np.abs(est['poles']).max())),
                riccati_residual=max(ctl['residual'], est['residual']),
                ad=ad.tolist(), bd=bd.tolist(), c_model=c.tolist(), **extra)


def closed_loop_poles(blk):
    """The poles of the model in loop with its LQG block (setpoint held): for the separation check."""
    ad, bd, c = np.array(blk['ad']), np.array(blk['bd']), np.array(blk['c_model'])
    a, b, cc, d = np.array(blk['a']), np.array(blk['b']), np.array(blk['c']).reshape(1, -1), np.array(blk['d'])
    n, k = ad.shape[0], a.shape[0]
    m = np.zeros((n + k, n + k))
    by = b[:, 1:2]
    m[:n, :n] = ad + bd @ (d[1] * c)
    m[:n, n:] = bd @ cc
    m[n:, :n] = by @ c
    m[n:, n:] = a
    return np.linalg.eigvals(m)
