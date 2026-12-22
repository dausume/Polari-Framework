"""
@module motors.custom.dspm

Arc srx (Dustin 2026-12-22: "a first hybrid design would be ideal"): the first hybrid PM-reluctance motor, a
DOUBLY-SALIENT PERMANENT-MAGNET motor (DSPM) 6/4. Base: US5304882 (Lipo & Liao, 1994, expired; MotorBaseSource
mbs:hybrid-lorentz-induction:dspm-fluxswitch-patents:US5304882): a doubly-salient variable reluctance motor with
permanent magnets in the STATOR, six stator poles at pi/3, pole arc pi/6, four rotor poles, "a linearly increasing flux
linkage over the entire area of pole overlap". It is the radial SRM (motors.custom.rsrm) with two magnets set into the
stator yoke at the slot centres a half-turn apart, so the yoke splits into two halves of three teeth: the magnets'
flux leaves one half's teeth, crosses the rotor and returns through the other half. Each phase has a tooth in each
half, so every phase links the magnet flux, and the rotor's saliency switches it: torque = i d(psi_pm)/d(theta) (the
magnet torque, both current signs: a bipolar drive), plus reluctance torque, plus cogging.

The magnets are Sr/Ba hexaferrite (abundant elements; sintered, or bonded in geopolymer), the rare-earth-free use of
ferrite (plan §7: HARD ferrite, a magnet, not the soft flux carrier).

Model (MODEL_REF): the log-polar planar FEM of the whole machine (fem_planar_magnetostatic_nl, periodic theta, linear
recoil magnets, saturating steel), phase A only, at rotor angles over one rotor-pole pitch and currents 0, +I, -I:
  - Arkkio band torque T_A(theta, i), the cogging T_A(theta, 0), the flux linkage psi_A(theta, i)
  - phase B and C are phase A shifted by the 6/4 stroke (30 deg) - mutual coupling between phases is NOT modelled
  - machine torque, one phase at a time (the SRM card's thermal rating: one phase's I^2 R): at each angle the cogging
    plus the best single phase at +I, -I or off; mean over the pitch = the card torque; min = the ripple floor
  - back-EMF constant k_e = max |d psi_A / d theta| at i = 0 (V s / rad); base speed (V_bus - I R_hot) / k_e
  - demagnetisation: the least H along the magnetisation in any magnet cell, over every solve, against -H_c
The winding, resistance and thermal rating are the SRM card's (axf_srm.srm_card rating_only) for the same stator.
"""
import json
import math

import numpy as np

MM = 1e-3
TOPOLOGY = 'radial-dspm'
KIND = 'doubly-salient-pm'
MODEL_REF = 'dspm-radial-v1'
MU0 = 4e-7 * math.pi
VALIDITY = ('MODEL, NOT MEASURED. Log-polar r-theta FEM of the whole machine (wedge teeth and poles), phase A solved '
            'at rotor angles over one rotor-pole pitch; phases B and C are phase A shifted by the stroke (mutual '
            'coupling not modelled); one phase on at a time with ideal bipolar commutation at the SRM thermal rating; '
            'linear recoil magnets at the material row\'s remanence (no temperature derating); losses: copper only '
            '(iron loss not computed for the DSPM yet), so no efficiency is stated; no end effects.')
NEED = ('magnet_material', 'magnet_arc_deg')
GAPS_ALWAYS = ['model, not measured: no torque, speed or EMF test of this design exists',
               'phases superposed from phase A (mutual coupling and the other phases\' saturation not modelled)',
               'iron loss not computed: no efficiency, no eddy speed edge beyond the steel penetration estimate',
               'magnet remanence and coercivity are the material row\'s literature estimates; no temperature '
               'coefficient is held (ferrite remanence falls when hot, its coercivity falls when COLD)',
               'needs a bipolar drive (full H-bridge per phase or a split supply) and position sensing']


def _g(r, k, d=None):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _named(manager, cls, name):
    for r in ((getattr(manager, 'objectTables', None) or {}).get(cls) or {}).values():
        if _g(r, 'name') == name:
            return r
    return None


def material_row_props(manager, ref):
    """the properties_json of a MagneticMaterialOption row, live or seed: ({key: {value, unit, provenance, ...}},
    None) or (None, why)"""
    row = _named(manager, 'MagneticMaterialOption', ref)
    if row is None:
        from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS
        row = next((r for r in SEED_MATERIAL_OPTIONS if r['name'] == ref), None)
    if row is None:
        return None, 'no MagneticMaterialOption %r' % ref
    pj = _g(row, 'properties_json')
    return (json.loads(pj) if isinstance(pj, str) and pj else (pj or {})), None


def material_section(manager, ref):
    """pms-1: the catalogue section (MagneticMaterialOption.family) a material is filed under, live or seed. A filing,
    never a gate: a material outside its home section is used wherever the physics checks pass (Dustin 2026-12-22)"""
    row = _named(manager, 'MagneticMaterialOption', ref)
    if row is None:
        from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS
        row = next((r for r in SEED_MATERIAL_OPTIONS if r['name'] == ref), None)
    return _g(row, 'family') if row is not None else None


def magnet_props(manager, ref):
    """(Br T, mu_rec, Hc A/m, density, basis) from the MagneticMaterialOption row, live or seed; None = refused"""
    props, why = material_row_props(manager, ref)
    if props is None:
        return None, why

    def v(k):
        e = props.get(k)
        return float(e['value']) if isinstance(e, dict) and e.get('value') is not None else None
    out = dict(br=v('b_r_t'), mu_r=v('mu_r_eff'), hc=(v('h_c_ka_m') or 0) * 1e3 or None,
               density=v('density_kg_m3'),
               basis={k: '%s: %s' % ((props.get(k) or {}).get('basis') or (props.get(k) or {}).get('provenance', ''),
                                     (props.get(k) or {}).get('value')) for k in ('b_r_t', 'mu_r_eff', 'h_c_ka_m')})
    miss = [k for k in ('br', 'mu_r') if out[k] is None]
    if miss:
        return None, '%s holds no %s' % (ref, miss)
    return out, None


def magnets(g, P, mag):
    """the two magnet sectors in log-polar: the yoke (r_sy..r_so) at the slot centres theta = pi/2 and 3 pi/2 (A+ at
    pi), magnetised tangentially into the half that holds A+ (top +theta, bottom -theta)"""
    from motors.custom.rsrm import _x
    w = math.radians(float(P['magnet_arc_deg']))
    x0, x1 = _x(g, g['r_sy']), _x(g, g['r_so'])
    out = []
    for c, sgn in ((math.pi / 2, 1.0), (3 * math.pi / 2, -1.0)):
        out.append(dict(x0=x0, x1=x1, y0=c - w / 2, y1=c + w / 2, br_x=0.0, br_y=sgn * mag['br'], mu_r=mag['mu_r'],
                        sign=sgn))
    return out


def solve(g, P, mag, turns, current, phi, iron, refine=3, with_magnets=True):
    from materialsScience.engines.fem_planar_magnetostatic_nl import solve_planar_magnetostatic_nl as S
    from motors.custom import rsrm as R
    s = R.section(g, None, iron, phi)
    coils = [dict(c, turns=turns * c['frac']) for c in s['coils']]
    mg = magnets(g, P, mag) if with_magnets else []
    r = S(s['width'], s['height'], s['depth'], coils=coils, regions=s['regions'], magnets=mg, turns=turns,
          current=current, refine=max(int(refine), 1) * 4, coords='log-polar', r_ref=s['r_ref'], periodic_y=True,
          torque_band=s['torque_band'], include_field=True)
    if not r.get('ok'):
        return None, r.get('error', 'solve refused')
    F = r.pop('field')
    P_, T_ = np.asarray(F['points']), np.asarray(F['triangles'])
    c = P_[T_].mean(axis=1)
    B = np.asarray(F['B_xy_cell'])
    h_min = None
    for m in mg:
        sel = (c[:, 0] > m['x0']) & (c[:, 0] < m['x1']) & (c[:, 1] > m['y0']) & (c[:, 1] < m['y1'])
        if sel.any():
            b_par = B[sel, 1] * m['sign']                      # B along the magnetisation (tangential)
            h_par = (b_par - mag['br']) / (MU0 * mag['mu_r'])
            h_min = float(h_par.min()) if h_min is None else min(h_min, float(h_par.min()))
    rm_ = r.get('regionMeanBT') or []

    def vol(q):                                    # the sector's physical volume
        return g['L'] * (math.exp(2 * q['x1']) - math.exp(2 * q['x0'])) / 2 * (q['y1'] - q['y0']) * s['r_ref'] ** 2
    bvol = [(float(b), vol(q)) for b, q in zip(rm_, s['regions'])
            if b is not None and (q.get('bh') or q.get('mu_r', 1.0) != 1.0)]
    return dict(torque=float(r['torqueNm']), psi=float(r['fluxLinkageWb']), peak_b=r['peakBT'], h_min=h_min,
                yoke_b=rm_[0] if rm_ else None, bvol=bvol), None


def torque_map(g, P, mag, turns, i_rated, iron, step_deg=3.0, refine=3, with_magnets=True, solve_fn=None):
    solve_fn = solve_fn or solve
    nr = g['nr']
    pitch = 2 * math.pi / nr
    n = int(round(math.degrees(pitch) / step_deg))
    th = [pitch * k / n for k in range(n)]
    out = {i: [] for i in ((0.0, i_rated, -i_rated) if with_magnets else (0.0, i_rated))}
    for i in out:
        if i == 0.0 and not with_magnets:            # no magnet, no current: no field, no cogging
            out[i] = [dict(torque=0.0, psi=0.0, peak_b=0.0, h_min=None, yoke_b=0.0) for _ in th]
            continue
        for t in th:
            r, err = solve_fn(g, P, mag, turns, i, t, iron, refine, with_magnets)
            if err:
                return None, 'solve at %.1f deg, %g A: %s' % (math.degrees(t), i, err)
            out[i].append(r)
    return dict(theta=th, pitch=pitch, step=pitch / n, by_current=out), None


def machine_torque(tm, stroke):
    """one phase at a time: cogging + the best single phase (A, B, C = A shifted by 0, stroke, 2 stroke)"""
    th, step = tm['theta'], tm['step']
    n = len(th)
    k_s = int(round(stroke / step))
    cog = [r['torque'] for r in tm['by_current'][0.0]]
    curs = [c for c in tm['by_current'] if c != 0.0]
    tot, choice = [], []
    for k in range(n):
        best, pick = 0.0, ('off', None)
        for ph in range(3):
            j = (k + ph * k_s) % n
            for c in curs:
                d = tm['by_current'][c][j]['torque'] - cog[j]
                if d > best:
                    best, pick = d, ('ABC'[ph], c)
        tot.append(cog[k] + best)
        choice.append(pick)
    return dict(torque=tot, choice=choice, cogging=cog, mean=float(np.mean(tot)), min=float(np.min(tot)),
                max=float(np.max(tot)), cogging_peak=float(np.max(np.abs(cog))))


def dspm_card(manager, design_name, bus_v=None, refine=3, step_deg=3.0):
    from motors.custom import axf_srm as SR
    from motors.custom import rsrm as R
    from motors.custom import dspm_axial as AX
    from motors.custom.axf_equations import eq
    d = _named(manager, 'MotorDesignDefinition', design_name)
    if d is None:
        return dict(error='no MotorDesignDefinition %r' % design_name)
    if _g(d, 'topology') not in (TOPOLOGY, AX.TOPOLOGY):
        return dict(error='%s is %r, not %s or %s' % (design_name, _g(d, 'topology'), TOPOLOGY, AX.TOPOLOGY))
    axial = _g(d, 'topology') == AX.TOPOLOGY
    solve_fn = AX.solve if axial else solve
    P = json.loads(_g(d, 'params_json') or '{}')
    D = json.loads(_g(d, 'drive_json') or '{}')
    miss = [k for k in (AX.NEED if axial else R.NEED + NEED) if k not in P]
    if miss:
        return dict(error='design params missing %s' % miss)
    mag, why = magnet_props(manager, P['magnet_material'])
    if mag is None:
        return dict(error='magnet: %s' % why)
    rating = SR.srm_card(manager, design_name, bus_v=bus_v, rating_only=True)
    if 'error' in rating:
        return dict(error='stator rating: %s' % rating['error'])
    g, N, I, iron = rating['geometry'], rating['turns'], rating['rated_current_a'], rating['iron']
    wind = rating['winding']
    w_mag = math.radians(float(P['magnet_arc_deg']))
    slot = 2 * math.pi / g['ns'] - g['bs']
    if w_mag >= slot:
        return dict(error='the magnet (%.1f deg) is wider than the slot it sits behind (%.1f deg): it would cut into '
                          'the teeth roots' % (math.degrees(w_mag), math.degrees(slot)))
    tm, err = torque_map(g, P, mag, N, I, iron, step_deg, refine, solve_fn=solve_fn)
    if err:
        return dict(error=err)
    stroke = 2 * math.pi / (g['m'] * g['nr'])
    mt = machine_torque(tm, stroke)
    psi0 = [r['psi'] for r in tm['by_current'][0.0]]
    # the map spans one pitch [0, pitch): psi is periodic, so use the wrapped central difference
    dpsi = (np.roll(psi0, -1) - np.roll(psi0, 1)) / (2 * tm['step'])
    k_e = float(np.max(np.abs(dpsi)))
    bus = float(bus_v or D.get('bus_v', 24.0))
    R_hot = wind['r_phase_hot_ohm']
    w_base = (bus - I * R_hot) / k_e if k_e > 0 and bus > I * R_hot else 0.0
    h_min = min(r['h_min'] for rs in tm['by_current'].values() for r in rs if r['h_min'] is not None)
    # the same stator with NO magnet slots, by the same method: what the magnets add (the pure radial SRM)
    ref, err = torque_map(g, P, mag, N, I, iron, step_deg, refine, with_magnets=False, solve_fn=solve_fn)
    if err:
        return dict(error='SRM reference: %s' % err)
    srm_ref = machine_torque(ref, stroke)
    demag = dict(h_min_a_m=h_min, h_c_a_m=mag['hc'],
                 margin=(1 - (-h_min) / mag['hc']) if (mag['hc'] and h_min < 0) else (1.0 if mag['hc'] else None),
                 ok=None if not mag['hc'] else (-h_min) < 0.9 * mag['hc'],
                 basis='least H along the magnetisation over every solve vs 0.9 x the row\'s H_c (a 10 % margin '
                       'knob); no knee or temperature data held, so cold operation is unchecked')
    gaps = list(GAPS_ALWAYS)
    if demag['ok'] is False:
        gaps.append('DEMAGNETISATION: the armature drives the magnet to H = %.0f kA/m vs H_c %.0f kA/m' % (
            h_min / 1e3, mag['hc'] / 1e3))
    # mass: the SRM stator / rotor steel with the yoke share the magnets replace, + copper + magnets
    k_stack = float(P.get('steel_stacking_factor') or 1.0)
    if axial:
        v_mag, v_st = AX.magnet_volume(g, P), AX.steel_volume(g)
        od_mm, body_mm = AX.envelope(g, P)
        j_per_rho, thick = AX.rotor_J_per_density(g), AX.thickest(g)
    else:
        v_mag, v_st = 2 * w_mag / 2 * (g['r_so'] ** 2 - g['r_sy'] ** 2) * g['L'], g['v_steel']
        od_mm, body_mm = 2 * g['r_so'] / MM, g['body_len'] / MM
        j_per_rho, thick = g['rotor_J_per_density'], max(g['parts'].values())
    m_cu = rating['winding']['coils_per_phase'] * g['m'] * N * wind['mlt_m'] * math.pi * wind['wire_d_m'] ** 2 / 4 * \
        8960.0
    mass = 7850.0 * k_stack * (v_st - v_mag) + m_cu + v_mag * (mag['density'] or 0.0)
    # eddy penetration edge of the steel (as the SRM card), the curve's other end
    from materialsScience.engines.bh_curves import CURVES, BHCurve
    bh = P.get('steel_bh', 'frohlich-iron')
    rho_fe = float(P.get('steel_resistivity_ohm_m') or 0) or float(CURVES[bh]['resistivity_ohm_m'])
    mu_r = float(P.get('steel_mu_ri') or 0) or BHCurve(bh).mu_ri
    t_thick = float(P['steel_lamination_mm']) * MM if P.get('steel_lamination_mm') else thick
    f_pen = eq('eq-axf-penetration-frequency', manager, r=rho_fe, u=MU0 * mu_r, t=t_thick)
    w_pen = 2 * math.pi * f_pen / g['nr']
    w_end = min(w_base, w_pen) if w_base > 0 else 0.0
    # srx-6: steel loss (as the SRM card's estimates) at the aligned, rated-current field. Classical eddy
    # m pi^2 f^2 t^2 / (6 rho) sum B_r^2 V_r in the SHEET (B / k, volume k V), f = N_r x rev/s; hysteresis k_h f B^a
    # for cited grades only. The region-mean B counts the magnets' DC bias as alternating: an UPPER estimate.
    from materialsScience.engines.steel_losses import hysteresis_spec, hysteresis_w
    kk = k_stack
    bvol_sheet = [(b / kk, v * kk) for b, v in tm['by_current'][I][0].get('bvol') or []]
    b2v_sheet = sum(b * b * v for b, v in bvol_sheet)
    m_ph = g['m']
    hspec = hysteresis_spec(bh)
    h_known = hspec.get('status') != 'unknown' and bool(bvol_sheet)
    annealed = str(P.get('steel_annealed', 'yes')).lower() not in ('no', 'false', '0')

    def p_fe(w):
        f = g['nr'] * w / (2 * math.pi)
        pe = m_ph * math.pi ** 2 * f * f * t_thick ** 2 / (6 * rho_fe) * b2v_sheet
        ph = (m_ph * hysteresis_w(bh, f, bvol_sheet, annealed) or 0.0) if h_known and f > 0 else 0.0
        return pe, ph
    p_allow = I * I * R_hot                       # the rating: copper alone fills the cooling allowance
    if not h_known:
        gaps.append('HYSTERESIS UNKNOWN for %s: steel loss is a lower bound there, the derated curve an upper bound'
                    % bh)
    # long-term limits are hard: steel heat shares the cooling, so the current is lowered until copper + steel =
    # the allowance; torque then taken in proportion to current (the magnet torque is linear in i; the reluctance
    # share falls faster, so this is an UPPER estimate below rated current)
    # the thermal edge: eddy ~ w^2, hysteresis ~ w; the speed where steel loss alone = the allowance
    pe1, ph1 = p_fe(1.0)
    w_th = (-ph1 + math.sqrt(ph1 * ph1 + 4 * pe1 * p_allow)) / (2 * pe1) if pe1 > 0 else \
        (p_allow / ph1 if ph1 > 0 else None)
    if w_th is not None and w_th < w_end:
        w_end = w_th
    else:
        w_th = None
    curve = []
    for k in range(9):
        w = w_end * k / 8
        pe, ph = p_fe(w)
        left = p_allow - pe - ph
        i_w = math.sqrt(max(left, 0.0) / R_hot)
        t_w = mt['mean'] * i_w / I
        p_out = t_w * w
        p_in = p_out + i_w * i_w * R_hot + pe + ph
        curve.append(dict(speed_rps=round(w / (2 * math.pi), 5), torque_nm=round(t_w, 6), current_a=round(i_w, 4),
                          eddy_w=round(pe, 4), hysteresis_w=round(ph, 4) if h_known else None,
                          efficiency=round(p_out / p_in, 4) if p_in > 0 and w > 0 else None))
    gaps.append('curve: mean torque to %.3g rev/s (%s), current derated for the steel loss; an estimate: no '
                'current-rise or field-weakening simulation' % (w_end / (2 * math.pi), 'back-EMF base speed'
                                                               if w_base <= w_pen else 'steel eddy penetration edge'))
    if w_th is not None:
        gaps.append('VALID ONLY TO %.3g rev/s (thermal: the steel loss alone fills the cooling allowance there, no '
                    'torque left); thinner or better steel, or more cooling, moves it' % (w_th / (2 * math.pi)))
    return dict(
        design=design_name, model_ref=AX.MODEL_REF if axial else MODEL_REF,
        validity=AX.VALIDITY if axial else VALIDITY, topology=AX.TOPOLOGY if axial else TOPOLOGY, motor_kind=KIND,
        force_principle='hybrid-pm-reluctance', phases=g['m'], stator_teeth=g['ns'], rotor_segments=g['nr'],
        turns_per_coil=N, coils_per_phase=wind['coils_per_phase'], phase_resistance_ohm_20c=round(
            wind['r_phase_20c_ohm'], 4), phase_resistance_ohm_hot=round(R_hot, 4), rated_current_a=round(I, 4),
        holding_torque_nm=round(mt['mean'], 6), torque_min_nm=round(mt['min'], 6), torque_max_nm=round(mt['max'], 6),
        holding_condition='one phase at a time at rated current, ideal bipolar commutation: MEAN torque over a rotor '
                          'pitch (min and max beside it); unpowered: the cogging holds up to the detent torque',
        torque_constant_nm_a=round(mt['mean'] / I, 6), detent_torque_nm=round(mt['cogging_peak'], 6),
        back_emf_v_s_rad=round(k_e, 6), bus_v=bus, base_speed_rps=round(w_base / (2 * math.pi), 4),
        valid_speed_max_rps=round(w_end / (2 * math.pi), 4), eddy_edge_rps=round(w_pen / (2 * math.pi), 4),
        thermal_edge_rps=round(w_th / (2 * math.pi), 4) if w_th else None,
        step_angle_deg=round(math.degrees(stroke), 4), mass_kg=round(mass, 4), outer_diameter_mm=round(
            od_mm, 1), body_length_mm=round(body_mm, 2),
        rotor_inertia_g_cm2=round(7850.0 * k_stack * j_per_rho * 1e7, 3),
        holds_unpowered=mt['cogging_peak'] > 0, shorted_winding_braking=True, magnet=dict(
            material=P['magnet_material'], section=material_section(manager, P['magnet_material']), br_t=mag['br'], mu_rec=mag['mu_r'], hc_ka_m=(mag['hc'] or 0) / 1e3,
            arc_deg=float(P['magnet_arc_deg']), volume_cm3=round(v_mag * 1e6, 3), basis=mag['basis']),
        demag=demag, curve=curve,
        steel_loss=dict(at_rps=curve[-1]['speed_rps'], eddy_w=curve[-1]['eddy_w'],
                        hysteresis_w=curve[-1]['hysteresis_w'], hysteresis_status=hspec.get('status'),
                        lamination_mm=t_thick / MM, resistivity_ohm_m=rho_fe,
                        basis='classical eddy (region-mean B at the aligned, rated field; DC magnet bias counted as '
                              'alternating: an upper estimate) + hysteresis for cited grades; rotor and yoke included'),
        srm_reference=dict(mean_nm=round(srm_ref['mean'], 6), min_nm=round(srm_ref['min'], 6),
                           gain=round(mt['mean'] / srm_ref['mean'] - 1, 4) if srm_ref['mean'] > 0 else None,
                           basis='the same stator, rotor, winding and current with a continuous yoke (no magnet '
                                 'slots), by the same best-single-phase method'),
        checks=dict(theta_deg=[round(math.degrees(t), 3) for t in tm['theta']], torque_nm=mt['torque'],
                    phase_choice=mt['choice'], cogging_nm=mt['cogging'], psi_pm_wb=psi0,
                    psi_plus_wb=[r['psi'] for r in tm['by_current'][I]],
                    peak_b_t=max(r['peak_b'] for rs in tm['by_current'].values() for r in rs),
                    yoke_mean_b_t=max(r['yoke_b'] or 0 for rs in tm['by_current'].values() for r in rs),
                    winding=wind, refine=refine, step_deg=step_deg),
        basis=dict(field='%s planar FEM, refine %d, %g deg steps' % (
            'mean-radius unrolled (periodic, two-gap band force)' if axial else 'log-polar', refine, step_deg),
                   rating='the SRM card\'s thermal rating of the same stator (one phase\'s I^2 R)',
                   source='US5304882 (Lipo & Liao, expired): 6/4 doubly-salient, magnets in the stator%s' % (
                       '; moved into the axial SRM\'s back discs (srx-4)' if axial else '')),
        gaps=gaps)


def write_entry(manager, card, label=''):
    from motors.objects.motor_card.MotorModelEntry import MotorModelEntry
    name = 'dspm-model-' + card['design'].replace('dspm-', '', 1)
    vals = dict(display_name=label or ('%s (model, not measured)' % card['design']), design_ref=card['design'],
                topology=card['topology'], motor_kind=KIND, status='model-not-measured', model_ref=card['model_ref'],
                body_length_mm=card['body_length_mm'], outer_diameter_mm=card['outer_diameter_mm'],
                step_angle_deg=card['step_angle_deg'], phases=card['phases'],
                connection='%d tooth coils in series per phase, bipolar' % card['coils_per_phase'],
                rated_current_a=card['rated_current_a'], phase_resistance_ohm=card['phase_resistance_ohm_20c'],
                phase_inductance_mh=-1.0, holding_torque_nm=card['holding_torque_nm'],
                holding_condition=card['holding_condition'], detent_torque_nm=card['detent_torque_nm'],
                torque_constant_nm_a=card['torque_constant_nm_a'], rotor_inertia_g_cm2=card['rotor_inertia_g_cm2'],
                mass_kg=card['mass_kg'], rated_voltage_v=card['bus_v'], max_temp_rise_c=-1.0, ambient_range_c='',
                torque_speed_json=json.dumps(card['curve']),
                torque_speed_conditions='bus %g V, bipolar drive one phase at a time, rated current, flat mean torque '
                                        'to %g rev/s (estimate)' % (card['bus_v'], card['valid_speed_max_rps']),
                curve_current_a=card['rated_current_a'], validity=card['validity'],
                checks_json=json.dumps(card['checks'], default=float), basis_json=json.dumps(card['basis']),
                gaps_json=json.dumps(card['gaps']), is_prior=False, provenance_id='srx-2',
                notes='computed by motors-dspm-card')
    table = manager.objectTables.get('MotorModelEntry', {})
    row = next((r for r in table.values() if getattr(r, 'name', '') == name), None)
    if row is None:
        MotorModelEntry(name=name, manager=manager, **vals)
        return name, 'created'
    for k, v in vals.items():
        setattr(row, k, v)
    return name, 'updated'


def dspm_card_analysis(manager, design='', bus_v='', write='yes', refine='', step_deg='', **_):
    """analysis motors-dspm-card (blank parameters restored)"""
    card = dspm_card(manager, design or 'dspm-6s4r-sintered-lam05-mild', bus_v=float(bus_v) if bus_v else None,
                     refine=int(refine) if refine else 3, step_deg=float(step_deg) if step_deg else 3.0)
    if 'error' in card:
        return card
    if str(write or 'yes').lower() in ('yes', 'true', '1') and manager is not None:
        card['row'], card['row_action'] = write_entry(manager, card)
    return card
