"""
@module motors.custom.spm_thermal

Arc mdu (mdu-4): a drive unit rated by its WINDING HOT SPOT instead of the firmware's current limit.

Path, all copper heat in the windings (iron, magnet and gear losses are not in it: optimistic):
  coil (homogenised wires, axf_thermal.k_winding, cooled on its tooth side: q w / 2k at the hot spot) -> slot liner ->
  tooth (heat entering along its height: L / 2kA) -> stator-to-carrier bond -> case, taken at one temperature ->
  still air, finned still air, or finned fan air. The gap, rotor, end turns and the mounting flange carry nothing
  (conservative). Convection on the bare case: winding_thermal.convection_loss (a closed cylinder), radiation off
  because the case finish is not stated.
Fins: longitudinal, on the case side only, the shared fin law (materialsScience.engines.fin_array); still air between
them is the vertical-channel correlation of thermal_schematics (needs the axis VERTICAL), fan air the laminar plate.
Resistance rises with the hot spot (copper / conductor row coefficient): solved for the current where the hot spot
meets the limit. A short run is bounded with the case mass alone storing the heat (no loss to air).

@consumers motors.spm_radial_seed (analysis motors-drive-unit-thermal)
"""
import json
import math


def _winding(P, G, n_coil, r_ph, cond, sigma_ref, T):
    """geometry of the coil sides and the copper share, from the section the field check uses"""
    F = P['fem_section']
    h = F['shoe_radius_mm'] - F['yoke_radius_mm']
    rm = (F['shoe_radius_mm'] + F['yoke_radius_mm']) / 2
    pitch = 2 * math.pi * rm / P['slots']
    tooth = T['tooth_width_frac'] * pitch
    w = (pitch - tooth) / 2 - T['liner_mm']
    mlt = 2e-3 * P['active_length_mm'] + 2 * G['slot_pitch_m']
    n_ph = n_coil * P['slots'] / 3
    a_wire = n_ph * mlt / (sigma_ref * r_ph) * 1e6
    return dict(height_mm=h, tooth_mm=tooth, coil_mm=w, wire_area_mm2=a_wire, phi=n_coil * a_wire / (w * h),
                wall_m2=2 * P['slots'] * h * P['active_length_mm'] * 1e-6, copper_kg=3 * n_ph * mlt * a_wire * 1e-6
                * cond['density_kg_m3'])


def _resistances(P, W, T):
    from motors.custom import axf_thermal as TH
    kw = TH.k_winding(TH.k_of(T['potting']), W['phi'])
    L = P['active_length_mm'] * 1e-3
    a_tooth = P['slots'] * W['tooth_mm'] * 1e-3 * L
    a_bond = 2 * math.pi * P['fem_section']['bore_radius_mm'] * 1e-3 * L
    return dict(coil=W['coil_mm'] * 1e-3 / (2 * kw * W['wall_m2']),
                liner=T['liner_mm'] * 1e-3 / (TH.k_of(T['liner']) * W['wall_m2']),
                tooth=W['height_mm'] * 1e-3 / (2 * TH.k_of(T['steel']) * a_tooth),
                bond=T['bond_mm'] * 1e-3 / (TH.k_of(T['bond']) * a_bond)), kw


def case_loss(T, cool, t_case, amb):
    """W leaving the case at t_case (C)"""
    from materialsScience.engines import fin_array as FA, winding_thermal as WT
    from motors.custom import axf_thermal as TH
    d, L = T['case_d_mm'] * 1e-3, T['case_l_mm'] * 1e-3
    bare, det = WT.convection_loss(dict(r_m=d / 2, h_m=L), t_case + 273.15, amb + 273.15, 0.0, 'vertical')
    fins = cool.get('fins')
    if not fins:
        return bare
    dt = t_case - amb
    side = math.pi * d * L
    if cool.get('air_m_s'):
        h, _ = TH.h_forced(cool['air_m_s'], L)
    else:
        from thermal_schematics.objects.thermal import _data as TD
        h = TD.h_fin_channel_vertical(t_case, amb, L, (fins['pitch_mm'] - fins['t_mm']) * 1e-3, clamp=True)
    c = FA.cell('straight', h, TH.k_of(fins['material']), dict(fin_height_m=fins['h_mm'] * 1e-3, fin_thickness_m=fins[
        't_mm'] * 1e-3, pitch_m=fins['pitch_mm'] * 1e-3))
    ends = bare - det['h_side'] * side * dt
    return h * c['multiplier'] * side * dt + ends


def _bisect(f, lo, hi, n=60):
    for _ in range(n):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if f(mid) > 0 else (lo, mid)
    return (lo + hi) / 2


def motor_heat(P, c, cond, T):
    """the motor alone in the heat path T: its resistances and the current each cooling case allows. c = its card
    -> (dict, None) or (dict with the winding, why)"""
    from motors.custom import spm_radial as S
    cal = c['calibration']
    W = _winding(P, S.geometry(P), cal['n_ph'] / (P['slots'] / 3), cal['r_ph_ref'], cond, cal['sigma_ref'], T)
    if W['coil_mm'] <= 0 or W['phi'] >= T['max_copper_share']:
        return dict(winding=W), 'the winding does not fit: copper share %.2f' % W['phi']
    R, kw = _resistances(P, W, T)
    r_in = sum(R.values())
    hot, amb = T['limit_c'], T['ambient_c']
    r_hot = c['r_ph_ohm'] * (1 + cond['tcr_per_k'] * (hot - 20.0))
    rows = []
    for cool in T['cooling']:
        tc = _bisect(lambda t: (hot - t) / r_in - case_loss(T, cool, t, amb), amb, hot)
        q = (hot - tc) / r_in
        i = math.sqrt(q / (1.5 * r_hot))
        rows.append(dict(cooling=cool['name'], q=q, case_c=tc, current=i, use=min(i, c['i_max_a_peak'])))
    return dict(winding=W, R=R, k_winding=kw, r_in=r_in, r_hot=r_hot, rows=rows), None


def thermal_card(manager=None, unit='', motor_design='', limit_c='', ambient_c='', potting='', **_):
    """analysis motors-drive-unit-thermal"""
    from motors.custom import spm_radial as S
    from motors.custom.motor_winding import conductor_props
    U = S.named(manager, 'MechanicalDriveUnitDefinition', unit or 'mdu-yh-jm1')
    if U is None:
        return dict(ok=False, refusal='no MechanicalDriveUnitDefinition %r' % unit)
    T = S._j(U.get('thermal_json'))
    if not T:
        return dict(ok=False, refusal='%r holds no thermal_json' % U['name'])
    T = dict(T, **{k: float(v) for k, v in (('limit_c', limit_c), ('ambient_c', ambient_c)) if v != '' and v is not None})
    if potting:
        T['potting'] = potting
    P, why = S._design_params(manager, motor_design or U['motor_design_ref'])
    if P is None:
        return dict(ok=False, refusal=why)
    calib, why = S._calib(manager, P)
    if why:
        return dict(ok=False, refusal=why)
    c = S.card(manager, P, calib)
    if c['status'] in ('unknown', 'refused'):
        return dict(ok=False, refusal=c.get('why') or '; '.join(c['gaps']))
    cond, why = conductor_props(manager, P['conductor'])
    if cond is None:
        return dict(ok=False, refusal=why)
    H, why = motor_heat(P, c, cond, T)
    if why:
        return dict(ok=False, refusal=why, winding=H['winding'])
    W, R, kw, r_in = H['winding'], H['R'], H['k_winding'], H['r_in']
    hot, amb = T['limit_c'], T['ambient_c']
    stages, _enc, why = S.unit_parts(manager, U)
    if why:
        return dict(ok=False, refusal=why)
    ratio = 1.0
    for s in stages:
        ratio *= 1.0 + s['ring_teeth'] / s['sun_teeth']
    fw, imax = c['i_rated_a_peak'], c['i_max_a_peak']
    rows = []
    for h in H['rows']:
        q, tc, i, use = h['q'], h['case_c'], h['current'], h['use']
        rows.append(dict(cooling=h['cooling'], heat_w=round(q, 2), case_c=round(tc, 1), current_a_peak=round(i, 3),
                         vs_firmware_rating=round(i / fw, 3), driver_limited=i > imax,
                         motor_torque_nm=round(c['kt_nm_a_peak'] * use, 4),
                         output_torque_ideal_nm=round(c['kt_nm_a_peak'] * use * ratio, 3)))
    out = dict(ok=True, unit=U['name'], motor=motor_design or U['motor_design_ref'], limit_c=hot, ambient_c=amb,
               firmware_rated_a_peak=fw, resistances_k_w={k: round(v, 3) for k, v in R.items()},
               winding={k: round(v, 4) for k, v in W.items()}, k_winding=round(kw, 3), rows=rows,
               basis='MODEL. Copper heat only; case at one temperature; no heat into the mounting. Assumed: %s'
                     % T['assumed'])
    m = S._j(U['envelope_json']).get('mass_g')
    if m and T.get('short_run'):
        t = T['short_run']
        i = t['output_torque_nm'] / ratio / c['kt_nm_a_peak']
        q = 1.5 * i * i * c['r_ph_ohm']
        from materialsScience.engines.winding_thermal import SOLIDS
        rise = q * t['seconds'] / (m * 1e-3 * SOLIDS['copper']['cp'])
        out['short_run'] = dict(t, current_a_peak=round(i, 3), copper_heat_w=round(q, 1),
                                case_rise_max_k=round(rise, 1), winding_over_case_k=round(q * r_in, 1),
                                basis='ideal gearing, 20 C resistance, no heat lost to air, the whole mass at '
                                      'copper\'s specific heat (the lowest of its metals): an upper bound')
    return out
