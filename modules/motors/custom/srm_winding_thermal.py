"""
@module motors.custom.srm_winding_thermal

Winding thermal TIME behaviour of an SRM campaign design: the heat capacity the steady hot-spot model
(campaign_srm.hot_spot) lacks, so that a duty rating can say how long an on-period may last. SIMULATED, lumped.

Two nodes, rises above ambient (K):
  winding   all coils: copper + the potting between the turns, at the HOT-SPOT temperature
  frame     the stator steel (teeth + back discs)
  C_w dTw/dt = P_cu - (Tw - Tf) / R_wf            R_wf = hot_spot r_coil_to_tooth / number of coils
  C_f dTf/dt = P_fe + (Tw - Tf) / R_wf - hA Tf    hA   = the card's lumped surface conductance (hot_spot h_a)
Its steady state IS campaign_srm.hot_spot at the limit temperature (same resistances, copper loss at R(T_max)); the
copper loss is held at R(T_max) for every temperature, which over-states it below the limit (conservative).

Heat capacities (cited; whatever has no cited value is NOT counted, which shortens every time - conservative):
  copper 385 J/(kg K), steel 466 J/(kg K): Wikipedia 'Table of specific heat capacities' (CC BY-SA 4.0), solids, 25 C
  epoxy potting 2100 J/(kg K), 1100 kg/m3: MG Chemicals 832C TDS, as cited in mech material_printing (epoxy-832c)
  alumina-filled epoxy: no cited specific heat -> not counted; air between turns: not counted
  not counted either: rotor, printed formers, hub, case, shaft, bearings (all would lengthen the times)
The winding capacity is multiplied by 8 / pi^2 (0.81): a coil heated uniformly and cooled on one face reaches its
steady centre temperature with the slab's fundamental time constant (4 / pi^2) L^2 / alpha, which is 8 / pi^2 of
the lumped C x R_centre - without the factor the lumped node would lag the real hot spot.

Validity: on-periods long against one electrical period (the loss is the cycle mean of the drive simulation) -
always true here (>= 1 s vs milliseconds). Natural convection as in the card; no fan. Linear network: temperatures
scale with loss, which the envelope uses to rate a current for a stated on-time. Nothing here is measured.
"""
import math

import numpy as np

CP_CU, RHO_CU = 385.0, 8960.0
CP_FE, RHO_FE = 466.0, 7850.0
CP_CITE = "Wikipedia 'Table of specific heat capacities' (CC BY-SA 4.0): copper 0.385, steel 0.466 J/(g K), solid, 25 C"
POTTING_CAP = {'epoxy': dict(cp=2100.0, rho=1100.0, source='MG Chemicals 832C TDS (2.1 J/(g K), 1.1 g/mL cured), as '
                                                             'cited in mech material_printing (epoxy-832c)'),
               'epoxy-832ht': dict(cp=1600.0, rho=1100.0, source='MG Chemicals 832HT TDS Ver. 6.2 (1.6 J/(g K), '
                                                                 '1.1 g/mL cured)')}
SLAB_FACTOR = 8.0 / math.pi ** 2
MM = 1e-3


def capacities(card, g, potting='air'):
    """heat capacity J/K of the winding node and the frame node, with what was and was not counted"""
    n_coils = 2 * g['ns']
    a_cu = math.pi * (float(card['wire_d_mm']) * MM) ** 2 / 4
    mlt = float(card['mean_turn_mm']) * MM
    N = int(card['turns_per_coil'])
    c_cu = n_coils * N * mlt * a_cu * RHO_CU * CP_CU
    pot = POTTING_CAP.get(potting)
    v_matrix = n_coils * max(g['cw'] * g['ch'] - N * a_cu, 0.0) * mlt
    c_pot = v_matrix * pot['rho'] * pot['cp'] if pot else 0.0
    v_teeth = 2 * g['ns'] * g['bs'] / 2 * (g['ro'] ** 2 - g['ri'] ** 2) * g['ht']
    v_disc = 2 * math.pi * (g['ro'] ** 2 - max(g['ri'] - 3 * MM, 0) ** 2) * g['tb']
    c_f = RHO_FE * (v_teeth + v_disc) * CP_FE
    return dict(winding_j_k=SLAB_FACTOR * (c_cu + c_pot), frame_j_k=c_f, copper_j_k=c_cu, potting_j_k=c_pot,
                slab_factor=SLAB_FACTOR,
                potting_counted=bool(pot), sources=[CP_CITE] + ([pot['source']] if pot else []),
                not_counted=([] if pot or potting == 'air' else ['potting %s: no cited specific heat' % potting])
                + ['rotor', 'printed formers', 'hub', 'case', 'shaft and bearings'])


def network(hs, n_coils, caps):
    """the two-node network from a campaign_srm.hot_spot record and capacities()"""
    r_wf = float(hs['r_coil_to_tooth_k_w']) / n_coils
    hA = float(hs['h_a_w_k'])
    cw, cf = float(caps['winding_j_k']), float(caps['frame_j_k'])
    A = np.array([[-1.0 / (cw * r_wf), 1.0 / (cw * r_wf)], [1.0 / (cf * r_wf), -(1.0 / r_wf + hA) / cf]])
    lam, V = np.linalg.eig(A)
    return dict(A=A, lam=lam.real, V=V.real, Vi=np.linalg.inv(V.real), cw=cw, cf=cf, r_wf=r_wf, hA=hA,
                tau_s=sorted(float(-1.0 / x) for x in lam.real))


def _exp(net, t):
    return net['V'] @ np.diag(np.exp(net['lam'] * t)) @ net['Vi']


def steady(net, p_cu, p_fe):
    """steady rises (winding, frame) K at constant loss"""
    tf = (p_cu + p_fe) / net['hA']
    return np.array([tf + p_cu * net['r_wf'], tf])


def rise_at(net, p_cu, p_fe, t, x0=(0.0, 0.0)):
    xs = steady(net, p_cu, p_fe)
    return xs + _exp(net, t) @ (np.asarray(x0, float) - xs)


def burst_time(net, p_cu, p_fe, limit_rise, x0=(0.0, 0.0)):
    """seconds of constant loss, starting from x0 (default: soaked at ambient), until the winding rise reaches
    limit_rise. None = never (the steady state is at or below the limit); 0 = already at it."""
    if x0[0] >= limit_rise:
        return 0.0
    if steady(net, p_cu, p_fe)[0] <= limit_rise:
        return None
    hi = 1.0
    while rise_at(net, p_cu, p_fe, hi, x0)[0] < limit_rise:
        hi *= 2.0
    lo = 0.0
    for _ in range(60):
        mid = 0.5 * (lo + hi)
        if rise_at(net, p_cu, p_fe, mid, x0)[0] < limit_rise:
            lo = mid
        else:
            hi = mid
    return lo


def periodic_peak(net, p_cu, p_fe, duty, t_on):
    """winding rise K at the END of each on-period once the on / off cycle has repeated until it is periodic
    (on for t_on at the given loss, off for t_on (1 - duty) / duty at zero loss)"""
    if duty >= 1.0:
        return float(steady(net, p_cu, p_fe)[0])
    xs = steady(net, p_cu, p_fe)
    e_on, e_off = _exp(net, t_on), _exp(net, t_on * (1.0 - duty) / duty)
    x0 = np.linalg.solve(np.eye(2) - e_off @ e_on, e_off @ (np.eye(2) - e_on) @ xs)
    return float((xs + e_on @ (x0 - xs))[0])


def max_on_time(net, p_cu, p_fe, duty, limit_rise, t_max_s=1e6):
    """longest on-period s that, repeated at this duty for ever, keeps the periodic peak at or below limit_rise.
    None = unlimited (continuous running is under the limit); 0 = even infinitely short pulses are over."""
    if steady(net, p_cu, p_fe)[0] <= limit_rise:
        return None
    if duty * steady(net, p_cu, p_fe)[0] > limit_rise:
        return 0.0
    lo, hi = 1e-3, t_max_s
    if periodic_peak(net, p_cu, p_fe, duty, lo) > limit_rise:
        return 0.0
    for _ in range(60):
        mid = math.sqrt(lo * hi)
        if periodic_peak(net, p_cu, p_fe, duty, mid) <= limit_rise:
            lo = mid
        else:
            hi = mid
    return lo


def loss_scale_for(net, p_cu, p_fe, duty, t_on, limit_rise):
    """factor on the loss (linear network) that puts the periodic peak exactly at limit_rise"""
    pk = periodic_peak(net, p_cu, p_fe, duty, t_on)
    return limit_rise / pk if pk > 0 else float('inf')


def describe(net, caps):
    return dict(model='two-node lumped: winding hot spot -> stator steel -> ambient', evidence='simulated',
                winding_capacity_j_k=round(net['cw'], 2), frame_capacity_j_k=round(net['cf'], 2),
                r_winding_to_frame_k_w=round(net['r_wf'], 4), surface_w_k=round(net['hA'], 4),
                time_constants_s=[round(t, 1) for t in net['tau_s']], copper_j_k=round(caps['copper_j_k'], 2),
                potting_j_k=round(caps['potting_j_k'], 2), slab_factor=round(caps['slab_factor'], 4),
                sources=caps['sources'], not_counted=caps['not_counted'],
                conservative='uncounted heat capacity and copper loss held at R(T_max) both shorten the times')
