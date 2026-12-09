"""
@module mech.custom.mech_network_sim

arc mns-3: TIME-DOMAIN SIMULATION of a mechanical network (Dustin 2026-12-08: "get back to the part about the
simulation itself").

Model
  mechanics   the network's state-space model (mech_network.state_space): M q'' + C q' + K q = G T + f_gravity
  motor       a hybrid stepper's torque-angle law, per motor:
                T = T_avail(|w|) sin(N_r (theta_cmd - theta)),   N_r = 90 / step angle (rotor teeth, 50 at 1.8 deg)
              T_avail = the published pull-out curve at the rotor speed (holding torque at standstill, linear between
              points, 0 past the last published point: no data is not torque)
              - c (w - w_cmd): damping on the rotor's SLIP against the commanded field speed, c = 2 zeta
              sqrt(N_r T_hold J_eq) (zeta a stated KNOB: the driver / back-EMF damping is not in any datasheet held)
  command     a trapezoidal move of the target load node (distance, max speed, acceleration); the motor angles that
              produce it are solved from where every load sits once the springs relax (q_free = -K_ff^-1 K_fm theta)
              (the target moves, the others stay: pseudo-inverse), so a CoreXY X move turns both motors the same
              way and a bridge move turns both screws equally
  integrate   fixed-step RK4, dt = 1 / (40 x the highest frequency: the network's modes, each motor's own
              torque-stiffness frequency, and its electrical cycle at the peak commanded speed, N_r x rev/s)
Results
  following error in full steps (torque reverses past 2 full steps: lost synchronism), final load error, settle
  time (load within one full step's travel of the target), ringing (peak-to-peak in the last fifth of the settle
  window), and joules per move: mechanical work of the motors, copper heat (2 phases x I^2 R x time at the rated
  current: a chopper driver holds the current), and the load's potential energy gain.
"""
import json
import math

from mech.custom.mech_gantry import _j, _named, _rows
from mech.custom.mech_network import _get, _load_network, _upsert, state_space
from mech.mech_physics_equations_seed import mech_eq, mech_eq_fn
from mech.objects.mech_gantry._shared import GRAVITY_M_S2

PROV = 'mns-3'
#: driver / back-EMF damping ratio at each rotor, a KNOB (no datasheet states it)
MECH_SIM_MOTOR_DAMPING_RATIO = 0.05
#: integration steps per period of the highest frequency in the model
MECH_SIM_STEPS_PER_PERIOD = 40
#: hold before the move (gravity settles): at least this long, and at least MECH_SIM_PREROLL_DECAYS time constants
#: 1 / (zeta w_own) of the slowest motor; and the settle window after the move (s)
MECH_SIM_PREROLL_S = 0.05
MECH_SIM_PREROLL_DECAYS = 4.0
MECH_SIM_SETTLE_S = 0.15
MECH_SIM_MAX_STEPS = 400000
LOST_SYNC_FULL_STEPS = 2.0


def _trapezoid(D, v, a):
    """time-position profile of a trapezoidal move (triangular when v is not reached)."""
    ta = v / a
    if a * ta * ta >= D:            # never reaches v
        ta = math.sqrt(D / a)
        v = a * ta
        tc = 0.0
    else:
        tc = (D - a * ta * ta) / v
    T = 2 * ta + tc

    def vel(t):
        if t <= 0 or t >= T:
            return 0.0
        if t < ta:
            return a * t
        if t < ta + tc:
            return v
        return a * (T - t)

    def pos(t):
        if t <= 0:
            return 0.0
        if t < ta:
            return 0.5 * a * t * t
        if t < ta + tc:
            return 0.5 * a * ta * ta + v * (t - ta)
        if t < T:
            r = T - t
            return D - 0.5 * a * r * r
        return D
    pos.vel = vel
    return pos, T, v


def _avail(curve, t_hold):
    pts = [(0.0, t_hold)] + [(n, t) for n, t, _b in curve if n > 0]

    def f(rps):
        if rps <= pts[0][0]:
            return pts[0][1]
        for (n0, t0), (n1, t1) in zip(pts, pts[1:]):
            if rps <= n1:
                return t0 + (t1 - t0) * (rps - n0) / (n1 - n0)
        return 0.0
    return f, pts[-1][0]


def simulate(manager, network='', distance_mm=50.0, speed_mm_s=-1.0, accel_m_s2=-1.0, target_node='',
             write='yes', **_):
    """mech-network-simulate: one commanded move of a network's load, simulated in time."""
    import numpy as np
    from mech.custom.mech_drivetrain import _curve
    distance_mm = 50.0 if distance_mm in (None, '') else float(distance_mm)   # a solution passes unset inputs as None
    speed_mm_s = -1.0 if speed_mm_s in (None, '') else float(speed_mm_s)
    accel_m_s2 = -1.0 if accel_m_s2 in (None, '') else float(accel_m_s2)
    target_node = target_node or ''
    net, levels, nodes, elements = _load_network(manager, network)
    if net is None:
        return {'ok': False, 'error': 'no MechNetwork %r' % network}
    kinds = {k.name: k for k in _rows(manager, 'MechNetworkElementKind')}
    role = lambda e: _get(kinds.get(_get(e, 'kind_ref')), 'bond_role', '')
    prm = lambda e: json.loads(_get(e, 'params_json') or '{}')
    ss = state_space(manager, net.name, None, 'no')
    if not ss.get('ok'):
        return {'ok': False, 'error': 'state space: %s' % ss.get('error')}
    roots, nq = ss['coordinates'], ss['dof']
    M, K, Cm = np.array(ss['M']), np.array(ss['K']), np.array(ss['C'])
    fg = np.array(ss['gravity_generalized_force'])
    maps = ss['node_maps']
    gaps = list(ss.get('gaps', [])) + list(ss.get('notes', []))
    # motors
    motors = []
    for e in elements:
        if role(e) != 'GY':
            continue
        ref = prm(e).get('motor_ref', '')
        row = _named(manager, 'MotorCatalogEntry', ref)
        if row is None:
            return {'ok': False, 'error': 'no MotorCatalogEntry %r' % ref}
        curve = _curve(row)
        th = float(getattr(row, 'holding_torque_nm', -1))
        step = float(getattr(row, 'step_angle_deg', -1))
        if not curve or th <= 0 or step <= 0:
            return {'ok': False, 'error': '%s: needs a pull-out curve, holding torque and step angle' % ref}
        node = _get(e, 'node_a')
        if node not in roots:
            return {'ok': False, 'error': 'motor rotor %s is not an independent coordinate' % node}
        i = roots.index(node)
        # the at-stepper-motor math model (EquationDefinition rows, mpm-0)
        nr = mech_eq('eq-mech-stepper-rotor-teeth', manager, theta=step)
        avail, top_rps = _avail(curve, th)
        c = mech_eq('eq-mech-damping-from-ratio', manager,
                    **{'zeta': MECH_SIM_MOTOR_DAMPING_RATIO, 'N': nr, 'T_{h}': th, 'J': float(M[i, i])})
        motors.append(dict(ref=ref, node=node, i=i, nr=nr, step_rad=math.radians(step), th=th, avail=avail,
                           top_rps=top_rps, c=c, I=float(getattr(row, 'rated_current_a', -1)),
                           R=float(getattr(row, 'phase_resistance_ohm', -1)),
                           f_own=mech_eq('eq-mech-stepper-own-frequency', manager,
                                         **{'N': nr, 'T_{h}': th, 'J': float(M[i, i])})))
    if not motors:
        return {'ok': False, 'error': 'no motor in the network'}
    # loads and the command
    loads = [_get(e, 'node_a') for e in elements if _get(kinds.get(_get(e, 'kind_ref')), 'symbol_key') == 'mass']
    target = target_node or (loads[0] if loads else '')
    if target not in maps:
        return {'ok': False, 'error': 'no target node %r (loads: %s)' % (target, loads)}
    # where each load sits for given motor angles once the springs have relaxed (static): the non-motor
    # coordinates follow q_f = -K_ff^-1 K_fm theta; so parallel paths (two screws into one beam) average properly
    idx_m = [m['i'] for m in motors]
    free = [j for j in range(nq) if j not in idx_m]
    P = np.zeros((nq, len(motors)))
    for k, j in enumerate(idx_m):
        P[j, k] = 1.0
    if free:
        Kff = K[np.ix_(free, free)]
        if np.linalg.matrix_rank(Kff) < len(free):
            return {'ok': False, 'error': 'a coordinate is held by no spring and no motor: the command is undefined'}
        P[free, :] = -np.linalg.solve(Kff, K[np.ix_(free, idx_m)])
    R = np.array([np.array([maps[n].get(r, 0.0) for r in roots]) @ P for n in loads])
    d = np.array([1.0 if n == target else 0.0 for n in loads])
    per_m = np.linalg.pinv(R) @ d                       # motor rad per metre of target travel
    if not np.allclose(R @ per_m, d, atol=1e-9):
        return {'ok': False, 'error': 'the motors cannot move %s alone (the other loads would move)' % target}
    # move defaults from the drivetrain check
    tr = _named(manager, 'MechAxisDriveTrain', getattr(net, 'source_ref', ''))
    if speed_mm_s is None or float(speed_mm_s) <= 0 or accel_m_s2 is None or float(accel_m_s2) <= 0:
        from mech.custom.mech_drivetrain import drivetrain_check
        dc = drivetrain_check(manager, tr.name) if tr is not None else {}
        if speed_mm_s is None or float(speed_mm_s) <= 0:
            speed_mm_s = 0.8 * (dc.get('max_speed_meeting_load_mm_s') or 0) or 50.0
        if accel_m_s2 is None or float(accel_m_s2) <= 0:
            accel_m_s2 = float(getattr(tr, 'target_accel_m_s2', 0) or 0) or 1.0
    D, v, a = float(distance_mm) / 1000.0, float(speed_mm_s) / 1000.0, float(accel_m_s2)
    pos, t_move, v_peak = _trapezoid(D, v, a)
    for m in motors:
        need = abs(per_m[motors.index(m)]) * v_peak / (2 * math.pi)
        if need > m['top_rps']:
            gaps.append('%s: the move needs %.3g rev/s, past its last published curve point %.3g rev/s (0 torque '
                        'assumed there)' % (m['ref'], need, m['top_rps']))
    # step size
    # the electrical (torque-angle) cycle at the peak commanded speed: N_r x rotor rev/s
    f_elec = [m['nr'] * abs(per_m[k]) * v_peak / (2 * math.pi) for k, m in enumerate(motors)]
    fmax = max([m['f_own'] for m in motors] + list(ss['natural_frequencies_hz']) + f_elec + [1.0])
    dt = 1.0 / (MECH_SIM_STEPS_PER_PERIOD * fmax)
    pre = max(MECH_SIM_PREROLL_S, MECH_SIM_PREROLL_DECAYS / (MECH_SIM_MOTOR_DAMPING_RATIO * 2 * math.pi *
                                                            min(m['f_own'] for m in motors)))
    t_end = pre + t_move + MECH_SIM_SETTLE_S
    nsteps = int(math.ceil(t_end / dt))
    if nsteps > MECH_SIM_MAX_STEPS:
        return {'ok': False, 'error': 'needs %d steps (> %d): highest frequency %.0f Hz' % (
            nsteps, MECH_SIM_MAX_STEPS, fmax)}
    Minv = np.linalg.inv(M)
    cmot = np.array([m['c'] for m in motors])
    tgt_map = np.array([maps[target].get(r, 0.0) for r in roots])
    idx = [m['i'] for m in motors]
    nr_ = np.array([m['nr'] for m in motors])
    cmd_gain = np.array(per_m)

    torque_angle = mech_eq_fn('eq-mech-stepper-torque-angle', ['T_{a}', 'N', 'e'], manager)

    def torques(t, q, dq):
        s = pos(t - pre)
        th_cmd = cmd_gain * s
        err = th_cmd - q[idx]
        T = torque_angle(np.array([motors[k]['avail'](abs(dq[idx[k]]) / (2 * math.pi))
                                   for k in range(len(motors))]), nr_, err)
        # driver / back-EMF damping acts on the rotor's slip against the commanded (field) speed, not its speed
        T = T - cmot * (dq[idx] - cmd_gain * pos.vel(t - pre))
        return T, err, th_cmd

    def deriv(t, x):
        q, dq = x[:nq], x[nq:]
        T, _e, _c = torques(t, q, dq)
        F = fg.copy()
        F[idx] += T
        ddq = Minv @ (F - K @ q - Cm @ dq)
        return np.concatenate([dq, ddq])

    x = np.zeros(2 * nq)
    keep_every = max(1, nsteps // 600)
    series = {'t_s': [], 'cmd_mm': [], 'load_mm': [], 'err_steps': [], 'torque_nm': [], 'avail_nm': []}
    max_err = np.zeros(len(motors))
    work = 0.0
    t = 0.0
    for k in range(nsteps + 1):
        q, dq = x[:nq], x[nq:]
        T, err, th_cmd = torques(t, q, dq)
        max_err = np.maximum(max_err, np.abs(err) * 1.0)
        work += float(np.sum(np.abs(T * dq[idx]))) * dt if k else 0.0
        if k and not np.all(np.isfinite(x)):
            return {'ok': False, 'error': 'integration diverged at t = %.4g s' % t}
        if k % keep_every == 0:
            series['t_s'].append(round(t, 6))
            series['cmd_mm'].append(round(pos(t - pre) * 1000, 5))
            series['load_mm'].append(round(float(tgt_map @ q) * 1000, 5))
            series['err_steps'].append(round(float(err[0] / motors[0]['step_rad']), 4))
            series['torque_nm'].append(round(float(T[0]), 5))
            series['avail_nm'].append(round(motors[0]['avail'](abs(dq[idx[0]]) / (2 * math.pi)), 5))
        if k == nsteps:
            break
        k1 = deriv(t, x)
        k2 = deriv(t + dt / 2, x + dt / 2 * k1)
        k3 = deriv(t + dt / 2, x + dt / 2 * k2)
        k4 = deriv(t + dt, x + dt * k3)
        x = x + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
        t += dt
    # results
    err_steps = [float(max_err[k] / motors[k]['step_rad']) for k in range(len(motors))]
    lost = any(e > LOST_SYNC_FULL_STEPS for e in err_steps)
    tol_mm = min(abs(motors[k]['step_rad'] / per_m[k]) * 1000 for k in range(len(motors)) if per_m[k])
    ts, ld = series['t_s'], series['load_mm']
    t_done = pre + t_move
    settle = None
    for j in range(len(ts)):
        if ts[j] >= t_done and all(abs(ld[k] - D * 1000) <= tol_mm for k in range(j, len(ts))):
            settle = ts[j] - t_done
            break
    tail = [ld[j] for j in range(len(ts)) if ts[j] >= t_end - MECH_SIM_SETTLE_S / 5]
    ringing = (max(tail) - min(tail)) if tail else None
    final_err = ld[-1] - D * 1000
    hold_w = sum(mech_eq('eq-mech-stepper-copper-power', manager, I=m['I'], R=m['R'])
                 for m in motors if m['I'] > 0 and m['R'] > 0)
    cu = hold_w * t_move
    pe = 0.0
    tnode = next((n for n in nodes if _get(n, 'name') == target), None)
    tm = next((float(prm(e).get('m_kg', 0)) for e in elements if _get(e, 'node_a') == target and
               _get(kinds.get(_get(e, 'kind_ref')), 'symbol_key') == 'mass'), 0.0)
    if tnode is not None:
        pe = tm * GRAVITY_M_S2 * D * json.loads(_get(tnode, 'axis_json'))[2] if any(
            role(e) == 'Se' for e in elements) else 0.0
    if lost:
        verdict = 'loses steps'
    elif ringing is not None and ringing > tol_mm:
        verdict = 'follows, rings'
    elif settle is None:
        verdict = 'follows, not settled in the window'
    else:
        verdict = 'follows'
    summary = {
        'verdict': verdict, 'move_time_s': t_move, 'peak_speed_mm_s': v_peak * 1000,
        'max_following_error_full_steps': err_steps, 'lost_sync_above_full_steps': LOST_SYNC_FULL_STEPS,
        'final_load_error_mm': final_err, 'settle_time_s': settle, 'settle_tolerance_mm': tol_mm,
        'ringing_pp_mm': ringing, 'holding_copper_power_w': hold_w,
        'energy_j': {'motor_mechanical_work': float(work), 'copper_heat': cu,
                                               'load_potential_gain': pe, 'electrical_in_estimate': float(work + cu)},
        'energy_basis': 'work = integral |T w| dt over the run (the hold does no work); copper = 2 phases x '
                        'I_rated^2 R x the move time (a chopper holds the current: the same heat flows at standstill, '
                        'reported as holding_copper_power_w); potential = m g dz',
        'dt_s': dt, 'steps': nsteps, 'highest_frequency_hz': fmax,
        'motors': [{'ref': m['ref'], 'own_frequency_hz': m['f_own'], 'damping_n_m_s': m['c'],
                    'motor_rad_per_m_of_target': float(per_m[k])} for k, m in enumerate(motors)]}
    move = {'target_node': target, 'distance_mm': distance_mm, 'speed_mm_s': float(speed_mm_s),
            'accel_m_s2': float(accel_m_s2), 'preroll_s': pre, 'settle_s': MECH_SIM_SETTLE_S,
            'knobs': {'MECH_SIM_MOTOR_DAMPING_RATIO': MECH_SIM_MOTOR_DAMPING_RATIO,
                      'MECH_SIM_STEPS_PER_PERIOD': MECH_SIM_STEPS_PER_PERIOD}}
    gaps.append('motor damping ratio %.2f is a KNOB (no datasheet value held)' % MECH_SIM_MOTOR_DAMPING_RATIO)
    short = net.name.split(':', 1)[-1]
    name = 'mech-sim:%s:%gmm@%gmm_s' % (short, float(distance_mm), round(float(speed_mm_s), 1))
    label = '%s - %g mm at %.0f mm/s, %.2g m/s2 - %s' % (short, float(distance_mm), float(speed_mm_s), a, verdict)
    svg = _plot(label, series, summary, motors[0]['ref'], tol_mm)
    row = dict(name=name, network_ref=net.name, drivetrain_ref=getattr(net, 'source_ref', ''), label=label,
               move_json=json.dumps(move), summary_json=json.dumps(summary), series_json=json.dumps(series),
               verdict=verdict, gaps_json=json.dumps(gaps), svg_text=svg, is_prior=False, provenance_id=PROV)
    out = {'ok': True, 'run': name, 'verdict': verdict, 'summary': summary, 'move': move, 'gaps': gaps}
    if str(write).lower() in ('yes', 'true', '1'):
        from mech.objects.mech_network.MechNetworkSimRun import MechNetworkSimRun
        out['written'] = _upsert(manager, 'MechNetworkSimRun', MechNetworkSimRun, [row])
    else:
        out['row'] = row
    return out


def simulate_all(manager, distance_mm=50.0, write='yes', **_):
    """mech-network-simulate-all: the default move (50 mm at 80 % of the drivetrain's usable speed, its target
    acceleration) on every network."""
    distance_mm = 50.0 if distance_mm in (None, '') else float(distance_mm)
    res = []
    for n in _rows(manager, 'MechNetwork'):
        r = simulate(manager, n.name, distance_mm, -1, -1, '', write)
        s = r.get('summary') or {}
        res.append({'network': n.name, 'ok': r.get('ok'), 'error': r.get('error'), 'verdict': r.get('verdict'),
                    'max_err_full_steps': s.get('max_following_error_full_steps'),
                    'settle_time_s': s.get('settle_time_s'), 'ringing_pp_mm': s.get('ringing_pp_mm'),
                    'energy_j': s.get('energy_j'), 'move_time_s': s.get('move_time_s')})
    return {'ok': True, 'runs': res}


# ----------------------------------------------------------------------------------------------------------------
# plot: three panels sharing the time axis (each its own y-axis: never two scales on one)
_BLUE, _ORANGE, _TXT, _MUTE, _GRID = '#257de0', '#f47230', '#1f2933', '#6b7785', '#e3e8ee'


def _esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _panel(y0, h, t, series, title, unit, lines=()):
    """series: [(values, colour, name)]; lines: [(value, text)] horizontal references."""
    x0, w = 90.0, 760.0
    vals = [v for s, _c, _n in series for v in s] + [v for v, _t in lines]
    lo, hi = min(vals), max(vals)
    if hi - lo < 1e-12:
        lo, hi = lo - 1, hi + 1
    pad = 0.06 * (hi - lo)
    lo, hi = lo - pad, hi + pad
    t0, t1 = t[0], t[-1] or 1.0
    X = lambda v: x0 + (v - t0) / (t1 - t0) * w
    Y = lambda v: y0 + h - (v - lo) / (hi - lo) * h
    out = ['<text x="%.0f" y="%.0f" font-size="12" font-weight="bold" fill="%s">%s</text>' % (x0, y0 - 8, _TXT,
                                                                                               _esc(title))]
    for k in range(5):
        v = lo + (hi - lo) * k / 4
        out.append('<line x1="%.0f" y1="%.1f" x2="%.0f" y2="%.1f" stroke="%s"/><text x="%.0f" y="%.1f" '
                   'font-size="10" fill="%s" text-anchor="end">%.3g</text>' % (x0, Y(v), x0 + w, Y(v), _GRID,
                                                                              x0 - 6, Y(v) + 3, _MUTE, v))
    out.append('<text x="%.0f" y="%.0f" font-size="10" fill="%s" transform="rotate(-90 %.0f %.0f)" '
               'text-anchor="middle">%s</text>' % (x0 - 52, y0 + h / 2, _MUTE, x0 - 52, y0 + h / 2, _esc(unit)))
    for v, txt in lines:
        out.append('<line x1="%.0f" y1="%.1f" x2="%.0f" y2="%.1f" stroke="%s" stroke-dasharray="5 4"/><text '
                   'x="%.0f" y="%.1f" font-size="10" fill="%s">%s</text>' % (x0, Y(v), x0 + w, Y(v), _MUTE,
                                                                             x0 + w + 4, Y(v) + 3, _MUTE, _esc(txt)))
    for vals_, col, name in series:
        pts = ' '.join('%.1f,%.1f' % (X(a), Y(b)) for a, b in zip(t, vals_))
        out.append('<polyline points="%s" fill="none" stroke="%s" stroke-width="2" stroke-linejoin="round"/>' % (
            pts, col))
        out.append('<circle cx="%.1f" cy="%.1f" r="4" fill="%s" stroke="#fff" stroke-width="2"/><text x="%.0f" '
                   'y="%.1f" font-size="11" fill="%s">%s</text>' % (X(t[-1]), Y(vals_[-1]), col, x0 + w + 8,
                                                                    Y(vals_[-1]) + 4, _TXT, _esc(name)))
    out.append('<line x1="%.0f" y1="%.0f" x2="%.0f" y2="%.0f" stroke="%s"/>' % (x0, y0 + h, x0 + w, y0 + h, _MUTE))
    return ''.join(out), X


def _plot(label, s, summ, motor, tol_mm):
    t = s['t_s']
    W, H = 980, 720
    p1, X = _panel(110, 150, t, [(s['cmd_mm'], _ORANGE, 'commanded'), (s['load_mm'], _BLUE, 'load')],
                   'Load position', 'mm')
    p2, _ = _panel(320, 140, t, [(s['err_steps'], _BLUE, 'following error')],
                   'Motor 1 following error (%s), in full steps' % motor, 'full steps',
                   [(LOST_SYNC_FULL_STEPS, 'lost sync'), (-LOST_SYNC_FULL_STEPS, 'lost sync')])
    p3, _ = _panel(520, 140, t, [(s['avail_nm'], _ORANGE, 'available'), (s['torque_nm'], _BLUE, 'delivered')],
                   'Motor 1 torque', 'N m')
    ticks = ''.join('<text x="%.1f" y="690" font-size="10" fill="%s" text-anchor="middle">%.3g</text>' % (
        X(t[0] + (t[-1] - t[0]) * k / 5), _MUTE, t[0] + (t[-1] - t[0]) * k / 5) for k in range(6))
    e = summ['energy_j']
    lines = [
        'max following error %s full steps (lost sync above %g); final load error %.3g mm; settle %s (within %.3g mm); '
        'ringing %.3g mm p-p' % (', '.join('%.2f' % v for v in summ['max_following_error_full_steps']),
                                 LOST_SYNC_FULL_STEPS, summ['final_load_error_mm'],
                                 ('%.3g s' % summ['settle_time_s']) if summ['settle_time_s'] is not None else 'not in window',
                                 tol_mm, summ['ringing_pp_mm'] or 0),
        'energy per move: motor work %.3g J, copper heat %.3g J, load potential %.3g J; holding %.3g W; move %.3g s '
        'at peak %.0f mm/s' % (e['motor_mechanical_work'], e['copper_heat'], e['load_potential_gain'],
                               summ['holding_copper_power_w'], summ['move_time_s'], summ['peak_speed_mm_s']),
        'simulated: stepper torque-angle law limited by the published pull-out curve, network state space, RK4 '
        '(dt %.2g s); damping ratio %.2f is a knob' % (summ['dt_s'], MECH_SIM_MOTOR_DAMPING_RATIO)]
    head = ('<text x="20" y="28" font-size="16" font-weight="bold" fill="%s">%s</text>' % (_TXT, _esc(label)) +
            ''.join('<text x="20" y="%d" font-size="11" fill="%s">%s</text>' % (48 + 15 * i, _MUTE, _esc(l))
                    for i, l in enumerate(lines)))
    return ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" '
            'font-family="sans-serif"><rect width="100%%" height="100%%" fill="#fff"/>%s%s%s%s%s<text x="470" y="708" '
            'font-size="11" fill="%s" text-anchor="middle">time (s)</text></svg>' % (
                W, H, W, H, head, p1, p2, p3, ticks, _MUTE))
