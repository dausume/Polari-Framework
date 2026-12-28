"""
@module motors.custom.spm_radial

Arc mdu (Dustin 2026-12-27: "a pretty good new open source reference engine for combining encoder, engine, and gearbox
into one Mechanical Drive Unit ... incorporate that into new models for electric engines we can modulate on while
ensuring to take account for material differences and the fact those materials may be non-abundant").

A RADIAL SURFACE-PM motor card (outer or inner rotor, tooth-wound three-phase stator), first built for the two frameless
motors of the YHorizon-JM joint actuators (WK4310H in YH-JM1, WK5515H in YH-JM2: 24 slots / 28 poles, outer rotor),
and the MECHANICAL DRIVE UNIT card (motor + planetary stages + vernier encoder) on top of it.

Physics (each a stated relation, no fitted constant):
- slotting: Carter's coefficient, F. W. Carter, "Note on air-gap and interpolar induction", J. IEE 29 (1900) 925-933
  (public domain by age): gamma = (4/pi)[x atan x - ln sqrt(1 + x^2)], x = b0 / 2g; k_c = tau_s / (tau_s - gamma g).
- gap field: a linear-recoil magnet (B = B_r + mu0 mu_r H) in series with the effective gap, Hopkinson's law
  (Wikipedia "Magnetic circuit", CC BY-SA 4.0): B_g = B_r / (1 + mu_r k_c g / h_m). Leakage and saturation not held:
  an UPPER bound on the field; the reference calibration below absorbs both for the as-built geometry.
- fundamental: (4/pi) B_g sin(alpha_p pi / 2), alpha_p = magnet width / pole pitch at the magnet face. A flat block is
  taken as an arc of the same width (ESTIMATE, stated in the card).
- winding factor: the star of slots (axial_flux.coil_layout / phase_sums, the same code the axial cards use) times the
  tooth-coil pitch factor sin(p pi / Q) (derived: a coil spans one slot pitch).
- torque constant: K_t = 1.5 p lambda per ampere of PHASE-PEAK q-axis current, the relation the YHorizon-JM firmware
  states for its own K_t (board_config.h, YH-JM-6012).
- turns: the published sources state no turn count, so the as-built design's k_w N_ph is BACK-SOLVED from its stated
  K_t (calibration, labelled), then checked against its stated phase resistance (copper length vs a plausible wire).
- speed: steady dq with i_d = 0: (R i + w_e lambda)^2 + (w_e L i)^2 = (v_lim V_bus)^2, v_lim the firmware's phase
  voltage limit ratio (0.45).
- demagnetisation (estimate): the magnet's own operating H plus the q-axis armature MMF at a pole edge,
  F_1 = (3/2)(4/pi)(k_w N_ph / 2p) i_pk, H_a = F_1 / (mu_r k_c g + h_m), against the row's coercivity. Intrinsic
  coercivity and its temperature drift are not held by the magnet rows: the margin is an estimate.

Not modelled (named in every card): iron and magnet eddy losses (efficiency is not reported), tooth saturation (the
published stator models merge coil and core, so tooth width is not measured), cogging, gear losses (output torque is
ideal; the unit card adds tooth sliding loss from gears.custom.gear_strength), temperature (the thermal anchor is the firmware's own rated current at equal copper loss).

@consumers motors.spm_radial_seed (analyses motors-spm-card / motors-spm-variants / motors-drive-unit-card)
"""
import copy
import itertools
import json
import math

MU0 = 4e-7 * math.pi
TOPOLOGY = 'radial-outer-rotor-spm'


# ---------------------------------------------------------------- rows

def _row(manager, cls, name):
    if manager is not None:
        r = (getattr(manager, 'objectTables', {}) or {}).get(cls, {}).get(name)
        if r is None:
            for v in ((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values():
                if getattr(v, 'name', None) == name:
                    r = v
                    break
        if r is not None:
            return {k: getattr(r, k) for k in dir(r) if not k.startswith('_') and not callable(getattr(r, k))}
    return None


def _seed_row(cls, name):
    if cls == 'MagneticMaterialOption':
        from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS as S
    elif cls == 'MotorDesignDefinition':
        from motors.spm_radial_seed import SEED_SPM_DESIGNS as S
    elif cls == 'MechanicalDriveUnitDefinition':
        from motors.spm_radial_seed import SEED_DRIVE_UNITS as S
    elif cls == 'MotorVariantAxis':
        from motors.spm_radial_seed import SEED_SPM_VARIANT_AXES as S
    elif cls == 'MechanicalGearboxDefinition':
        from motors.spm_radial_seed import SEED_GEARBOXES as S
    elif cls == 'MechanicalEncoderDefinition':
        from motors.spm_radial_seed import SEED_ENCODERS as S
    elif cls == 'MechanicalDriveRequest':
        from motors.drive_interconnect_seed import SEED_DRIVE_REQUESTS as S
    elif cls == 'MechanicalDriveInterconnectKind':
        from motors.drive_interconnect_seed import SEED_INTERCONNECT_KINDS as S
    else:
        return None
    return next((dict(r) for r in S if r['name'] == name), None)


def named(manager, cls, name):
    return _row(manager, cls, name) or _seed_row(cls, name)


def _j(v):
    return json.loads(v) if isinstance(v, str) and v else (v or {})


def magnet_props(manager, ref):
    """B_r, mu_r (or its bracket), coercivity, density of a MagneticMaterialOption; (props, None) | (None, why)"""
    row = named(manager, 'MagneticMaterialOption', ref)
    if row is None:
        return None, 'no MagneticMaterialOption %r' % ref
    p = _j(row.get('properties_json'))

    def v(k):
        e = p.get(k)
        return float(e['value']) if isinstance(e, dict) and e.get('value') is not None else None
    br, hc, mur, rho = v('b_r_t'), v('h_c_ka_m'), v('mu_r_eff'), v('density_kg_m3')
    if br is None or hc is None:
        return None, '%s holds no %s' % (ref, 'b_r_t' if br is None else 'h_c_ka_m')
    out = dict(ref=ref, display=row.get('display_name'), b_r_t=br, h_c_a_m=hc * 1e3, density_kg_m3=rho,
               reference_only=bool(row.get('is_reference_only')), realization_level=row.get('realization_level'),
               notes=row.get('notes', ''))
    if mur is not None:
        out['mu_r'] = [mur]
        out['mu_r_basis'] = 'the row\'s mu_r_eff'
    else:
        top = br / (MU0 * hc * 1e3)
        out['mu_r'] = sorted({1.0, max(1.0, top)})
        out['mu_r_basis'] = ('not held by the row: bracketed between 1 and the straight line B_r -> H_c '
                             '(B_r / mu0 H_c = %.2f)' % top)
    return out, None


# ---------------------------------------------------------------- physics

def carter(slot_pitch_m, slot_opening_m, gap_m):
    x = slot_opening_m / (2.0 * gap_m)
    gamma = 4.0 / math.pi * (x * math.atan(x) - math.log(math.sqrt(1.0 + x * x)))
    return slot_pitch_m / (slot_pitch_m - gamma * gap_m)


def winding_factor(Q, p):
    from motors.custom import axial_flux as AX
    coils, how = AX.coil_layout({'coils': Q}, p)
    sums = AX.phase_sums(coils, p, AX.STAR_PHASE_AXIS_DEG)
    kd = min(v['winding_factor'] for v in sums.values())
    balanced = len({v['count'] for v in sums.values()}) == 1 and not any(v['misplaced'] for v in sums.values())
    kp = abs(math.sin(p * math.pi / Q))
    return dict(kw=kd * kp, kd=kd, kp=kp, balanced=balanced, basis=how + ' x tooth-coil pitch sin(p pi / Q)')


def field(G, mag, mu_r):
    """gap and fundamental flux density for one mu_r; G = geometry (SI)"""
    kc = carter(G['slot_pitch_m'], G['slot_opening_m'], G['gap_m'])
    g_eff = kc * G['gap_m']
    bg = mag['b_r_t'] / (1.0 + mu_r * g_eff / G['h_m_m'])
    alpha = min(1.0, G['magnet_width_m'] / G['pole_pitch_m'])
    b1 = 4.0 / math.pi * bg * math.sin(alpha * math.pi / 2.0)
    return dict(k_c=kc, g_eff_m=g_eff, b_gap_t=bg, alpha_p=alpha, b1_t=b1)


def geometry(P):
    """SI geometry from the design params (mm in the row)"""
    mm = 1e-3
    Q, p = int(P['slots']), int(P['pole_pairs'])
    r_tip = P['stator_tip_radius_mm'] * mm
    g = P['gap_mm'] * mm
    hm = P['magnet_thickness_mm'] * mm
    outer = P.get('rotor', 'outer') == 'outer'
    r_mag_face = r_tip + g if outer else r_tip - g
    r_gap = r_tip + g / 2.0 if outer else r_tip - g / 2.0
    tau_s = 2.0 * math.pi * r_tip / Q
    out = dict(Q=Q, p=p, outer=outer, gap_m=g, h_m_m=hm, stack_m=P['active_length_mm'] * mm,
               r_gap_m=r_gap, r_magnet_face_m=r_mag_face, slot_pitch_m=tau_s,
               slot_opening_m=P['slot_opening_frac'] * tau_s,
               pole_pitch_m=2.0 * math.pi * r_mag_face / (2 * p), magnet_width_m=P['magnet_width_mm'] * mm,
               n_magnets=int(P.get('n_magnets', 2 * p)))
    back = P.get('rotor_back_iron_mm', 0.0) * mm
    out['rotor_od_m'] = 2.0 * (r_mag_face + hm + back) if outer else None
    return out


def _flux_per_pole(G, b1):
    return b1 * (2.0 * G['r_gap_m']) * G['stack_m'] / G['p']


def _speed(R, L, lam, i, v, p):
    """motor mechanical speed (rad/s) where the dq voltage reaches v (phase peak), i_d = 0"""
    a = lam * lam + (L * i) ** 2
    b = 2.0 * R * i * lam
    c = (R * i) ** 2 - v * v
    disc = b * b - 4 * a * c
    if c >= 0 or disc < 0:
        return 0.0
    return (-b + math.sqrt(disc)) / (2 * a) / p


def _r_check(G, n_ph, r_ph, cond):
    """plausibility of the back-solved turns: the wire the stated phase resistance implies, with a mean turn of two
    active lengths plus two slot pitches (ESTIMATE: tooth width and end-turn shape are not measured)"""
    mlt = 2.0 * G['stack_m'] + 2.0 * G['slot_pitch_m']
    area = n_ph * mlt / (cond['sigma_20c_s_m'] * r_ph)
    return dict(mean_turn_mm=round(mlt * 1e3, 2), implied_wire_d_mm=round(2.0 * math.sqrt(area / math.pi) * 1e3, 3),
                basis='single strand, series turns; parallel strands or paths would each be thinner')


def card(manager, P, calib=None):
    """one SPM card from params P. calib = the as-built design's back-solved k_w N_ph and reference magnet
    (variants inherit the reference turns). -> dict with status ok | bound | unknown | refused"""
    gaps = []
    G = geometry(P)
    W = winding_factor(G['Q'], G['p'])
    mag, why = magnet_props(manager, P['magnet'])
    if mag is None:
        return dict(status='unknown', why=why)
    from motors.custom.motor_winding import conductor_props
    cond, cwhy = conductor_props(manager, P['conductor'])
    if cond is None:
        return dict(status='unknown', why=cwhy)
    E = P['electrical']
    fields = {mr: field(G, mag, mr) for mr in mag['mu_r']}
    if calib is None:
        # the as-built design: back-solve k_w N_ph from its stated K_t with its own magnet
        mr0 = mag['mu_r'][0]
        lam_ref = E['kt_nm_a_peak'] / (1.5 * G['p'])
        kwn = lam_ref / _flux_per_pole(G, fields[mr0]['b1_t'])
        calib = dict(kw_nph=kwn, n_ph=kwn / W['kw'], lambda_wb=lam_ref, sigma_ref=cond['sigma_20c_s_m'],
                     r_ph_ref=E['r_ll_ohm'] / 2.0, l_ph_ref=E['l_ll_h'] / 2.0, i_rated_ref=E['rated_a_peak'],
                     i_max_ref=E['i_max_a_peak'], magnet_ref=mag['ref'],
                     resistance_check=_r_check(G, kwn / W['kw'], E['r_ll_ohm'] / 2.0, cond),
                     basis='k_w N_ph back-solved from the stated K_t %.4g N m/A (phase-peak) with %s at B_r %.3g T '
                           '(%s); N_ph = %.1f turns per phase' % (E['kt_nm_a_peak'], mag['ref'], mag['b_r_t'],
                                                                  'the row value: the real grade is NOT stated by '
                                                                  'the source' if P.get('magnet_grade_stated') is False
                                                                  else 'row value', kwn / W['kw']))
    # conductor swap at the same copper cross-section and turns: R scales with resistivity; the thermal anchor is
    # equal copper loss, so the rated current scales by sqrt(R_ref / R)
    r_ph = calib['r_ph_ref'] * calib['sigma_ref'] / cond['sigma_20c_s_m']
    l_ph = calib['l_ph_ref']   # same turns, same magnetic gap order: L kept (estimate; the gap change is not held)
    i_rated = calib['i_rated_ref'] * math.sqrt(calib['r_ph_ref'] / r_ph)
    i_max = min(calib['i_max_ref'], E.get('driver_i_max_a_peak', calib['i_max_ref']))
    v = E['v_limit_ratio'] * E['bus_v']
    out_by_mu = []
    for mr, F in fields.items():
        lam = calib['kw_nph'] * _flux_per_pole(G, F['b1_t'])
        kt = 1.5 * G['p'] * lam
        # demag at the peak current (estimate)
        f1 = 1.5 * 4.0 / math.pi * (calib['kw_nph'] / (2 * G['p'])) * i_max
        h_a = f1 / (mr * F['g_eff_m'] + G['h_m_m'])
        h_self = (F['b_gap_t'] - mag['b_r_t']) / (MU0 * mr)
        h_tot = h_self - h_a
        out_by_mu.append(dict(
            mu_r=mr, **{k: round(x, 5) for k, x in F.items()}, lambda_wb=round(lam, 6), kt_nm_a_peak=round(kt, 5),
            torque_rated_nm=round(kt * i_rated, 4), torque_peak_nm=round(kt * i_max, 4),
            speed_no_load_rad_s=round(_speed(r_ph, l_ph, lam, 0.0, v, G['p']), 2),
            speed_at_rated_rad_s=round(_speed(r_ph, l_ph, lam, i_rated, v, G['p']), 2),
            demag=dict(h_self_a_m=round(h_self), h_armature_a_m=round(h_a), h_total_a_m=round(h_tot),
                       coercivity_a_m=mag['h_c_a_m'], margin=round(mag['h_c_a_m'] / abs(h_tot), 3) if h_tot else None,
                       ok=abs(h_tot) < mag['h_c_a_m'],
                       basis='ESTIMATE: q-axis armature MMF at a pole edge at the peak current; the row coercivity '
                             'is used for the knee (intrinsic H_cj and temperature drift not held)')))
    worst = min(out_by_mu, key=lambda r: r['kt_nm_a_peak'])
    m_mag = (G['n_magnets'] * G['magnet_width_m'] * G['h_m_m'] * G['stack_m'] * mag['density_kg_m3']
             if mag.get('density_kg_m3') else None)
    if len(mag['mu_r']) > 1:
        gaps.append('magnet mu_r not held: torque is a bracket (%s)' % mag['mu_r_basis'])
    if not all(r['demag']['ok'] for r in out_by_mu):
        status = 'refused'
        gaps.append('the magnet demagnetises at the peak current (estimate): derate the current or thicken it')
    else:
        status = 'bound' if len(mag['mu_r']) > 1 else 'ok'
    return dict(
        status=status, topology=TOPOLOGY, magnet=dict(ref=mag['ref'], display=mag['display'], b_r_t=mag['b_r_t'],
                                                       reference_only=mag['reference_only'],
                                                       realization_level=mag['realization_level'],
                                                       mu_r_basis=mag['mu_r_basis']),
        conductor=dict(ref=cond['ref'], sigma_20c_s_m=cond['sigma_20c_s_m']),
        winding=W, calibration=calib, geometry={k: (round(x, 6) if isinstance(x, float) else x) for k, x in G.items()},
        r_ph_ohm=round(r_ph, 4), l_ph_h=l_ph, i_rated_a_peak=round(i_rated, 4), i_max_a_peak=i_max,
        copper_loss_rated_w=round(1.5 * i_rated ** 2 * r_ph, 3),
        thermal_basis='rated current = the as-built firmware rating at equal copper loss (20 C resistance; '
                      'temperature not modelled)',
        by_mu_r=out_by_mu, kt_nm_a_peak=worst['kt_nm_a_peak'], torque_rated_nm=worst['torque_rated_nm'],
        torque_peak_nm=worst['torque_peak_nm'], speed_no_load_rad_s=worst['speed_no_load_rad_s'],
        magnet_mass_kg=round(m_mag, 5) if m_mag else None, gaps=gaps,
        not_modelled=['iron and magnet eddy losses (no efficiency)', 'tooth saturation', 'cogging', 'temperature',
                      'flat-block magnet taken as an arc of equal width'])


def _design_params(manager, design):
    row = named(manager, 'MotorDesignDefinition', design)
    if row is None:
        return None, 'no MotorDesignDefinition %r' % design
    if row.get('topology') != TOPOLOGY:
        return None, '%r is not a %s design' % (design, TOPOLOGY)
    return _j(row['params_json']), None


def _calib(manager, P):
    ref = P.get('calibrated_from')
    if not ref:
        return None, None
    Pr, why = _design_params(manager, ref)
    if Pr is None:
        return None, why
    c = card(manager, Pr)
    return c.get('calibration'), (None if c.get('calibration') else c.get('why'))


def spm_card(manager=None, design='', **_):
    """analysis motors-spm-card"""
    P, why = _design_params(manager, design or 'spm-yh-wk5515h-ref')
    if P is None:
        return dict(ok=False, refusal=why)
    calib, why = _calib(manager, P)
    if why:
        return dict(ok=False, refusal=why)
    return dict(ok=True, design=design, card=card(manager, P, calib))


def _merge(base, patch):
    out = copy.deepcopy(base)
    for k, v in patch.items():
        out[k] = _merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def _scale(P, patch):
    """option patches may scale a param: {'magnet_thickness_mm': {'x': 2}}"""
    out = copy.deepcopy(P)
    for k, v in patch.items():
        if isinstance(v, dict) and set(v) == {'x'}:
            out[k] = out[k] * float(v['x'])
        elif isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def axes_for(manager):
    rows = []
    tables = (getattr(manager, 'objectTables', {}) or {}).get('MotorVariantAxis', {}) if manager is not None else {}
    for r in (tables or {}).values():
        if TOPOLOGY in _j(getattr(r, 'topologies_json', '[]')):
            rows.append({k: getattr(r, k) for k in ('name', 'axis_key', 'options_json', 'default_option')})
    if not rows:
        from motors.spm_radial_seed import SEED_SPM_VARIANT_AXES
        rows = [dict(r) for r in SEED_SPM_VARIANT_AXES if TOPOLOGY in _j(r['topologies_json'])]
    return sorted(rows, key=lambda r: r['name'])


def spm_variants(manager=None, design='', axes='', **_):
    """analysis motors-spm-variants: every combination of the SPM variant axes on a base design, each kept with its
    status (ok / bound / refused / unknown), never dropped"""
    design = design or 'spm-yh-wk5515h-ref'
    P, why = _design_params(manager, design)
    if P is None:
        return dict(ok=False, refusal=why)
    calib, why = _calib(manager, P)
    if why:
        return dict(ok=False, refusal=why)
    if calib is None:
        calib = card(manager, P).get('calibration')
    want = [a.strip() for a in (axes or '').split(',') if a.strip()]
    AX = [a for a in axes_for(manager) if not want or a['axis_key'] in want]
    opts = [[dict(o, axis=a['axis_key']) for o in _j(a['options_json'])] for a in AX]
    rows = []
    for combo in itertools.product(*opts):
        Pv = P
        for o in combo:
            Pv = _scale(Pv, o.get('patch') or {})
        c = card(manager, Pv, calib)
        avail = [o.get('availability') for o in combo]
        rows.append(dict(code='/'.join('%s=%s' % (o['axis'], o['value']) for o in combo), status=c.get('status'),
                         why=c.get('why'), kt_nm_a_peak=c.get('kt_nm_a_peak'), torque_rated_nm=c.get('torque_rated_nm'),
                         torque_peak_nm=c.get('torque_peak_nm'), speed_no_load_rad_s=c.get('speed_no_load_rad_s'),
                         rotor_od_mm=round(c['geometry']['rotor_od_m'] * 1e3, 2) if c.get('geometry', {}).get(
                             'rotor_od_m') else None,
                         magnet_mass_g=round(c['magnet_mass_kg'] * 1e3, 2) if c.get('magnet_mass_kg') else None,
                         demag_margin=min((r['demag']['margin'] or 0) for r in c['by_mu_r']) if c.get('by_mu_r')
                         else None,
                         reference_only=(c.get('magnet') or {}).get('reference_only'),
                         availability=avail, gaps=c.get('gaps')))
    return dict(ok=True, design=design, calibration=calib, n=len(rows), rows=rows)


# ---------------------------------------------------------------- the drive unit

def unit_parts(manager, U):
    """(gear stages, encoder dict, None) of a unit from its gearbox and encoder rows, or from its inline fields;
    (None, None, why) when a named row is missing or both are given"""
    out = []
    for ref, inline, cls, field in (('gearbox_ref', 'gear_stages_json', 'MechanicalGearboxDefinition', 'stages_json'),
                                    ('encoder_ref', 'encoder_json', 'MechanicalEncoderDefinition', 'sensing_json')):
        name, here = U.get(ref), _j(U.get(inline))
        if not name:
            out.append(here)
            continue
        if here:
            return None, None, '%s gives both %s and %s' % (U['name'], ref, inline)
        row = named(manager, cls, name)
        if row is None:
            return None, None, 'no %s %r' % (cls, name)
        out.append(_j(row[field]))
    return out[0], out[1], None


def _stage(st):
    from gears.custom.planetary import planetary_ratio
    r = planetary_ratio(st['sun_teeth'], st['ring_teeth'], st.get('configuration', 'ring-fixed'), st['planets'])
    m = float(st['module_mm'])
    zs, zp, n = st['sun_teeth'], st['planet_teeth'], st['planets']
    a = m * (zs + zp) / 2.0
    tip_p = m * (zp + 2 + 2 * float(st.get('planet_shift', 0.0)))
    return dict(r, stated_planet_teeth=zp, planet_teeth_ok=(r.get('planetTeeth') == zp), centre_distance_mm=a,
                planet_tip_d_mm=round(tip_p, 3), neighbour_room_mm=round(2 * a * math.sin(math.pi / n) - tip_p, 3),
                neighbour_ok=2 * a * math.sin(math.pi / n) > tip_p)


def _gear_check(manager, raw, torque_nm, w_motor, material, lubricant):
    """the stages in series at one motor torque: each stage's output (after its loss) drives the next sun"""
    from gears.custom import gear_strength as GS
    mat, lub = GS.basis_row(manager, material), GS.basis_row(manager, lubricant)
    if mat is None or lub is None:
        return dict(status='unknown', why='no GearRatingBasis %r' % (material if mat is None else lubricant))
    t, w, eta, out = torque_nm, w_motor, 1.0, []
    for st in raw:
        c = GS.stage_check(st, t, w, mat, lub)
        out.append(c)
        if c['status'] != 'ok':
            return dict(status=c['status'], why=c.get('why'), stages=out)
        ratio = 1.0 + st['ring_teeth'] / st['sun_teeth']
        eta *= c['efficiency']
        t, w = t * ratio * c['efficiency'], w / ratio
    margins = [m['margin'] for c in out for m in c['members'].values() if m['margin'] is not None]
    return dict(status='ok', motor_torque_nm=torque_nm, motor_speed_rad_s=w_motor, output_torque_nm=round(t, 3),
                efficiency=round(eta, 4), min_bending_margin=min(margins) if margins else None, stages=out,
                material=dict(ref=material, standing=mat['standing']), lubricant=dict(ref=lubricant,
                                                                                    standing=lub['standing']),
                basis='efficiency is an UPPER bound (tooth sliding only); bending margin against a fatigue limit, '
                      'whole load at the tooth tip, no fillet stress concentration')


def drive_unit_card(manager=None, unit='', motor_design='', gear_material='', lubricant='', **_):
    """analysis motors-drive-unit-card: motor card x planetary stages x vernier encoder span. motor_design swaps the
    unit's motor for a variant design (same envelope)"""
    U = named(manager, 'MechanicalDriveUnitDefinition', unit or 'mdu-yh-jm1')
    if U is None:
        return dict(ok=False, refusal='no MechanicalDriveUnitDefinition %r' % unit)
    raw, enc, why = unit_parts(manager, U)
    if why:
        return dict(ok=False, refusal=why)
    stages = [_stage(s) for s in raw]
    if not all(s.get('buildable') and s['planet_teeth_ok'] and s['neighbour_ok'] for s in stages):
        return dict(ok=False, refusal='a stage cannot be built', stages=stages)
    ratio = 1.0
    for s in stages:
        ratio *= s['ratio']
    mc = spm_card(manager, motor_design or U['motor_design_ref'])
    if not mc.get('ok'):
        return dict(ok=False, refusal=mc.get('refusal'), stages=stages)
    c = mc['card']
    P, _why = _design_params(manager, mc['design'])
    w_rated = P['electrical'].get('rated_rad_s')
    gears = {k: _gear_check(manager, raw, c[f], w_rated, gear_material or 'grb-medium-carbon-steel-proxy',
                            lubricant or 'grb-lube-50cp') if c.get(f) and w_rated else
             dict(status='unknown', why='no motor torque or rated speed')
             for k, f in (('rated', 'torque_rated_nm'), ('peak', 'torque_peak_nm'))}
    span = None
    if enc.get('vernier_teeth'):
        za, zb = enc['vernier_teeth']
        span_motor = zb / math.gcd(za, zb)   # za on the motor shaft, zb beside it
        span = dict(motor_turns=span_motor, output_turns=round(span_motor / ratio, 4),
                    basis='two single-turn encoders on a %d / %d tooth pair: their phase difference repeats every %g '
                          'motor turns (gcd rule)' % (za, zb, span_motor))
    out = dict(ratio=round(ratio, 6), stages=stages, motor=dict(design=mc['design'], status=c['status']),
               output_torque_rated_nm=round(c['torque_rated_nm'] * ratio, 3) if c.get('torque_rated_nm') else None,
               output_torque_peak_nm=round(c['torque_peak_nm'] * ratio, 3) if c.get('torque_peak_nm') else None,
               output_speed_no_load_rad_s=round(c['speed_no_load_rad_s'] / ratio, 3)
               if c.get('speed_no_load_rad_s') is not None else None,
               gear_check=gears, torque_basis='ideal gearing; gear_check holds the torque after tooth sliding loss; motor card status %s'
                            % c['status'],
               encoder_span=span, measured=_j(U.get('measured_json')), materials=_j(U.get('materials_json')),
               card=c)
    return dict(ok=True, unit=U['name'], **out)
