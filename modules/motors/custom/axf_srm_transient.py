"""
@module motors.custom.axf_srm_transient

Arc mfv (mfv-12): the SRM spinning up in time, every phase switching, until it reaches its top speed or its torque
limit against a load (Dustin 2026-12-15: "animate in appropriate time steps so that we can see the different phases
activating ... until we reach top speed and/or torque with the gearbox being abstracted and applied as an external
force implied on the rotor").

Control (D-mfv-12, Dustin 2026-12-15: SimpleFOC does not apply: an SRM has no magnet field to orient current
against, it is switched by rotor angle). The standard SRM drive:
- POSITION-SWITCHED phases: phase k conducts while its rotor angle from alignment phi_k is between the turn-on and
  turn-off angles (an encoder or the coil inductance gives the angle in hardware). The angles follow the speed, from
  the card's waveform table (searched per speed for the most torque at the thermal rating).
- ASYMMETRIC HALF BRIDGE per phase: +V_bus to build current, -V_bus after turn-off until the flux is gone.
- CURRENT REGULATION while on: the current is held at I_ref (average model of hysteresis chopping, as the card's
  waveform model; the chopping ripple is not resolved).
- SPEED LOOP: I_ref = PI(speed error), capped at the card's continuous-safe current FOR THE PRESENT SPEED, so the
  winding never runs past its long-term thermal rating (motors stay cool; long-term limits are hard).

Physics: the card's flux model (FEM aligned / unaligned psi(i), trapezoidal overlap between) per phase,
d psi_k / dt = v_k - R i_k, torque from co-energy, J d omega / dt = T_e - T_load - T_iron - T_friction.
Iron loss (eddy + hysteresis estimates from the card) acts as a drag torque P_iron(omega) / omega.

Load (the gearbox abstracted, applied to the rotor): output torque (constant), output viscous drag, output inertia,
through ratio G (motor turns per output turn) and efficiency eta:
    T_load(rotor) = (T_out + c_out * omega / G) / (G * eta),   J_total = J_rotor + J_out / G^2.

Phase order: with 6 stator teeth and 4 rotor poles the rotor turns OPPOSITE to the stator phase order: phases fire
A, C, B, A ... for rotation in +theta (each stroke 30 deg).
Gaps (labelled on every run): overlap profile idealised (no fringing; intermediate-position FEM not solved),
chopping ripple and converter / switch losses not modelled, rotor hub inertia is the card's assumption, bearing
friction is a knob (default 0: not known), copper temperature held at the card's hot value.
"""
import json
import math
import os

import numpy as np

from motors.custom.axf_srm_waveform import FluxModel

MODEL_REF = 'motors.axf_srm_transient'
GAPS = ['overlap profile idealised: fringing not modelled (intermediate rotor-angle FEM not solved)',
        'current regulation is the average of hysteresis chopping: ripple and switching losses not modelled',
        'rotor inertia includes the card\'s ASSUMED hub (plastic, 40 % fill); shaft and bearings not included',
        'copper resistance held at the card\'s hot value; temperature not tracked during the run',
        'iron loss as drag: the card\'s eddy + hysteresis ESTIMATES, interpolated in speed']


def _interp_table(points, key, w):
    sp = [p['speed_rps'] * 2 * math.pi for p in points]
    return float(np.interp(w, sp, [p[key] for p in points]))


def setup(card, beta_s, beta_r):
    """everything the time loop needs from a waveform-mode SRM card + the tooth / pole arcs (rad)"""
    ch = card['checks']
    wf = ch.get('waveform')
    if not wf or not wf.get('points'):
        raise ValueError('the card has no waveform table: run it with curve_model=waveform')
    fm = FluxModel(ch['currents_a'], ch['psi_aligned_wb'], ch['psi_unaligned_wb'], beta_s, beta_r,
                   int(card['rotor_segments']))
    iron = [(p['speed_rps'] * 2 * math.pi, (p.get('eddy_loss_w_est') or 0.0) + (p.get('hysteresis_loss_w') or 0.0))
            for p in card['curve']]
    return dict(fm=fm, R=float(card['phase_resistance_ohm_hot']), V=float(card['bus_v']), m=int(card['phases']),
                ns=int(card['stator_teeth']), nr=int(card['rotor_segments']),
                J=float(card['rotor_inertia_g_cm2']) * 1e-7, table=wf['points'], iron=iron,
                top_rps=float(wf['points'][-1]['speed_rps']), valid_rps=float(card['valid_speed_max_rps']),
                i_rated=float(card['rated_current_a']))


def run(S, speed_cmd_rps=None, gear_ratio=1.0, gear_eff=1.0, load_torque_out_nm=0.0, load_viscous_out=0.0,
        load_inertia_out=0.0, friction_nm=0.0, t_end_s=4.0, dtheta_max_deg=0.25, dt_max_s=2e-5,
        kp_frac=0.1, ki_per_s=4.0, store_every=1, settle_s=0.5, speed_loop=None):
    """time-step the machine from standstill. -> (summary dict, series dict of numpy arrays)

    speed_loop: None = the speed PI written here. Otherwise a function (t s, rotor speed rad/s, the current cap for
    this speed A) -> the current asked for, A: an outside speed controller (a controlspace design, see
    controlspace.custom.control_srm). What it asks for is still held to 0..cap here: the thermal cap is the
    machine's, not the controller's."""
    fm, R, V, m, ns = S['fm'], S['R'], S['V'], S['m'], S['ns']
    pitch = fm.geo['pitch']
    G, eta = float(gear_ratio), float(gear_eff)
    if G <= 0 or not 0 < eta <= 1:
        raise ValueError('gear ratio must be > 0 and efficiency in (0, 1]')
    w_cmd = 2 * math.pi * float(speed_cmd_rps if speed_cmd_rps not in (None, '') else S['top_rps'])
    if w_cmd / (2 * math.pi) > S['valid_rps']:
        raise ValueError('speed command %.1f rev/s is past the card\'s valid edge %.1f rev/s' % (
            w_cmd / (2 * math.pi), S['valid_rps']))
    J = S['J'] + float(load_inertia_out) / (G * G)
    theta_k = np.array([k * 2 * math.pi / ns for k in range(m)])          # A, B, C aligned positions
    # start: rotor with phase A's poles 20 deg before alignment (a phase that can start it is always available)
    theta, w = -math.radians(20.0), 0.0
    psi = np.zeros(m)
    i_int = 0.0
    kp = S['i_rated'] / (kp_frac * w_cmd)
    t = 0.0
    rows = []
    e_in = e_cu = w_load = w_iron = 0.0
    reached, t_reach = 'time-limit', None
    marks, mark = [], [theta]
    step = 0
    w_floor = 2 * math.pi * 0.5
    while t < t_end_s:
        dt = min(dt_max_s, math.radians(dtheta_max_deg) / max(abs(w), w_floor))
        on_deg = _interp_table(S['table'], 'on_deg', w)
        off_deg = _interp_table(S['table'], 'off_deg', w)
        i_cap = _interp_table(S['table'], 'i_ref_a', min(w, 2 * math.pi * S['top_rps']))
        err = w_cmd - w
        if speed_loop is None:
            i_ref = kp * err + i_int
            i_sat = min(max(i_ref, 0.0), i_cap)
            if i_sat == i_ref or (i_ref > i_cap and err < 0) or (i_ref < 0 and err > 0):
                i_int += kp * ki_per_s * err * dt                           # anti-windup: integrate only unsaturated
            i_ref = i_sat
        else:
            i_ref = min(max(float(speed_loop(t, w, i_cap)), 0.0), i_cap)
        on, off = math.radians(on_deg), math.radians(off_deg)
        span = (off - on) % pitch
        T_e = 0.0
        v_k = np.zeros(m)
        i_k = np.zeros(m)
        cond = np.zeros(m, dtype=bool)
        for k in range(m):
            phi = theta - theta_k[k]
            i = fm.current(phi, psi[k]) if psi[k] > 0 else 0.0
            conducting = ((phi - on) % pitch) < span and i_ref > 0
            if conducting:
                target = fm.psi(phi, i_ref)
                v = V
                dpsi = (v - R * i) * dt
                if psi[k] + dpsi >= target:
                    v = max((target - psi[k]) / dt + R * i, -V)
                    dpsi = (v - R * i) * dt
            else:
                v = -V if psi[k] > 0 else 0.0
                dpsi = (v - R * i) * dt
                if psi[k] + dpsi < 0:
                    dpsi = -psi[k]
                    v = dpsi / dt + R * i
            psi_new = psi[k] + dpsi
            i_new = fm.current(phi + w * dt, psi_new) if psi_new > 0 else 0.0
            im = 0.5 * (i + i_new)
            T_e += fm.torque(phi, im)
            e_in += v * im * dt
            e_cu += R * im * im * dt
            psi[k] = psi_new
            v_k[k], i_k[k], cond[k] = v, im, conducting
        p_iron = float(np.interp(abs(w), [a for a, _ in S['iron']], [b for _, b in S['iron']]))
        T_iron = p_iron / max(abs(w), w_floor) if w != 0 else 0.0
        T_load = (float(load_torque_out_nm) + float(load_viscous_out) * w / G) / (G * eta)
        T_fric = float(friction_nm) if w > 0 else 0.0
        T_net = T_e - T_load - T_iron - T_fric
        if w <= 0 and T_net < 0:
            T_net = 0.0                                                     # static: the load cannot drive it back
        w_new = w + T_net / J * dt
        theta += 0.5 * (w + w_new) * dt
        w_load += T_load * w * dt
        w_iron += (T_iron + T_fric) * w * dt
        w = w_new
        t += dt
        if step % store_every == 0:
            rows.append((t, theta, w, i_ref, T_e, T_load, T_iron + T_fric, *i_k, *v_k, *psi, *cond))
        step += 1
        # stop: speed settled (changed < 0.5 % over the last 0.5 s and 20 strokes): at the command, or torque-limited
        stroke = 2 * math.pi / (m * S['nr'])
        if theta - mark[0] >= stroke:
            marks.append((t, w))
            mark[0] = theta
            old_ = [x for x in marks if x[0] <= t - settle_s]
            if len(marks) > 20 and old_ and abs(w - old_[-1][1]) < 0.005 * max(abs(w), 1e-9) and w > w_floor:
                reached = 'command-speed' if abs(w - w_cmd) < 0.01 * w_cmd else 'torque-limit'
                t_reach = t
                break
        if t > 0.2 and w < w_floor and T_e < T_load:
            reached = 'stall'
            t_reach = t
            break
    A = np.array(rows, dtype=float)
    cols = ['t_s', 'theta_rad', 'omega_rad_s', 'i_ref_a', 'torque_e_nm', 'torque_load_nm', 'torque_drag_nm'] + \
           ['i_%s_a' % p for p in 'ABC'[:m]] + ['v_%s_v' % p for p in 'ABC'[:m]] + \
           ['psi_%s_wb' % p for p in 'ABC'[:m]] + ['on_%s' % p for p in 'ABC'[:m]]
    series = {c: A[:, j] for j, c in enumerate(cols)}
    e_kin = 0.5 * J * w * w
    e_mag = 0.0                                                             # stored magnetic energy at the end
    for k in range(m):
        if psi[k] > 0:
            phi = theta - theta_k[k]
            i_end = fm.current(phi, psi[k])
            ig = np.linspace(0, i_end, 50)
            co = float(np.trapz([fm.psi(phi, x) for x in ig], ig))
            e_mag += psi[k] * i_end - co                                     # field energy = psi i - co-energy
    bal = (e_in - e_cu - w_load - w_iron - e_kin - e_mag) / max(abs(e_in), 1e-12)
    # firing order seen in the run: the sequence of phases turning on
    order = []
    onm = A[:, -m:] > 0.5
    for j in range(1, len(onm)):
        for k in range(m):
            if onm[j, k] and not onm[j - 1, k]:
                order.append('ABC'[k])
    w_out = w / G
    summary = dict(reached=reached, t_reach_s=round(t_reach, 5) if t_reach else None, t_end_s=round(t, 5),
                   speed_cmd_rps=round(w_cmd / (2 * math.pi), 4), final_speed_rps=round(w / (2 * math.pi), 4),
                   output_speed_rps=round(w_out / (2 * math.pi), 4), revolutions=round(theta / (2 * math.pi), 3),
                   strokes=int((theta + math.radians(20)) // (2 * math.pi / (m * S['nr']))),
                   final_torque_e_nm=round(float(A[-50:, 4].mean()), 6),
                   output_torque_nm=round(float(A[-50:, 5].mean()) * G * eta, 6),
                   peak_current_a=round(float(A[:, 7:7 + m].max()), 4),
                   firing_order=''.join(order[:12]), energy_in_j=round(float(e_in), 5), copper_loss_j=round(e_cu, 5),
                   load_work_j=round(w_load, 5), drag_work_j=round(w_iron, 5), kinetic_j=round(e_kin, 6),
                   energy_balance=round(float(bal), 5), steps=step, samples=len(A),
                   inertia_kg_m2=J, load=dict(gear_ratio=G, gear_eff=eta, load_torque_out_nm=load_torque_out_nm,
                                              load_viscous_out=load_viscous_out, load_inertia_out=load_inertia_out,
                                              friction_nm=friction_nm),
                   control='SRM angle switching (asymmetric half bridge, average current regulation), %s, '
                           'current capped at the card\'s continuous-safe current for the speed'
                           % ('speed PI' if speed_loop is None else 'speed loop from outside (speed_loop)'),
                   rotation='rotor turns opposite to the stator phase order (6/4): phases fire A, C, B',
                   gaps=GAPS + ([] if friction_nm else ['bearing friction not known: 0 (knob friction_nm)']))
    return summary, series


def srm_transient(manager, design_name, out_dir='', write=True, **kw):
    """card (waveform mode) -> time run -> series .npz in the field results directory + a MotorTransientRun row"""
    from materialsScience import field_results as FR
    from motors.custom.axf_srm import srm_card
    card = srm_card(manager, design_name, curve_model='waveform')
    if card.get('error'):
        return {'ok': False, 'error': card['error']}
    rate = srm_card(manager, design_name, rating_only=True)
    g = rate['geometry']
    S = setup(card, g['bs'], g['br'])
    try:
        summary, series = run(S, **kw)
    except ValueError as e:
        return {'ok': False, 'error': str(e)}
    out = dict(ok=True, design=design_name, summary=summary)
    if write:
        d = out_dir or FR.results_dir()
        os.makedirs(d, exist_ok=True)
        key = json.dumps(summary['load'], sort_keys=True) + str(summary['speed_cmd_rps'])
        import hashlib
        tag = hashlib.sha256(key.encode()).hexdigest()[:10]
        name = '%s-spinup-%s' % (design_name, tag)
        path = os.path.join(d, name + '.npz')
        np.savez_compressed(path, **series)
        sha = hashlib.sha256(open(path, 'rb').read()).hexdigest()
        if manager is not None:
            from motors.objects.motor_transient.MotorTransientRun import MotorTransientRun
            from motors.custom.axf_field_render import _upsert
            _upsert(manager, MotorTransientRun, dict(
                name=name, design_ref=design_name, controller='srm-angle-switching', model_ref=MODEL_REF,
                reached=summary['reached'], top_speed_rps=summary['final_speed_rps'],
                t_reach_s=summary['t_reach_s'] or -1.0, load_json=json.dumps(summary['load']),
                summary_json=json.dumps({k: v for k, v in summary.items() if k not in ('gaps', 'load')}),
                series_file=os.path.basename(path), series_dir=d, series_sha256=sha,
                samples=summary['samples'], energy_balance=summary['energy_balance'],
                gaps_json=json.dumps(summary['gaps']), status='model-not-measured'))
        out.update(name=name, series=path, sha256=sha)
    return out


def axf_srm_transient(manager, design='', speed_cmd_rps='', gear_ratio='', gear_eff='', load_torque_out_nm='',
                      load_viscous_out='', load_inertia_out='', friction_nm='', t_end_s='', write='yes', **_):
    """analysis motors-axf-srm-transient (blank inputs keep the defaults)"""
    if not design:
        return {'error': 'pass design'}

    def num(v, d):
        return d if v in (None, '') else float(v)
    r = srm_transient(manager, design, write=str(write).lower() in ('yes', 'true', '1'),
                      speed_cmd_rps=num(speed_cmd_rps, None), gear_ratio=num(gear_ratio, 1.0),
                      gear_eff=num(gear_eff, 1.0), load_torque_out_nm=num(load_torque_out_nm, 0.0),
                      load_viscous_out=num(load_viscous_out, 0.0), load_inertia_out=num(load_inertia_out, 0.0),
                      friction_nm=num(friction_nm, 0.0), t_end_s=num(t_end_s, 4.0))
    return r if r.get('ok') else {'error': r.get('error')}
