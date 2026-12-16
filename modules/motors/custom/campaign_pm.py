"""
@module motors.custom.campaign_pm

Coreless axial PM screening adapter (task 2026-12-15). Campaigns exp:pm-coreless-v1909, exp:pm-coreless-r4to3 (one per
baseline casing, magnet grade fixed) and exp:pm-ferrite-m3 (a SEPARATE block: hexaferrite rotors).

Design choices per casing (2 x 2 x 2): coil-pack thickness (the casing's own and +1.5 mm), rotor separation (the
casing's and +1 mm), back-iron thickness (1.0 / 3.2 mm). The winding is the casing's own turns per coil, REQUESTED and fit-checked in each window. Derived, never chosen: stator axial = coil pack + 2 covers
(the casing's own cover: (stator - coil) / 2 of the seeded design); running gap = (rotor separation - stator axial) / 2; turns from the real coil-window fit (winding_process).
Gates: clearance (running gap >= the stated minimum, else the assembly does not clear and is rejected), winding fit,
magnet / back-iron sourcing (NdFeB is commercial-order: allowed, labelled not locally reproducible), controller (a
2-phase stator needs two H-bridges / a stepper-class driver, 3-phase a 3-PWM BLDC stage).
Screen (pm_card, ~1-4 s): at every corner (speed, supply sag, ambient) - voltage headroom (peak phase volts minus back
EMF minus I R minus the inductive drop), loaded torque at speed (torque constant x the current the headroom and the
thermal allowance both permit), ripple from the linkage harmonics (5th / 7th for sinusoidal current: an estimate),
copper heat vs allowance, back-iron saturation status, and radial checks: the midplane B_z at the coil's inner, mid
and outer radius at a pole centre (3-D field, ideal iron). Efficiency printed is COPPER-ONLY: an upper bound, never a
rating. No refine stage (the 2-D saturating FEM correction is the card's own axf-3 path when the iron saturates).

Also here (not campaigns): rotor_ab_m1_m2 (is the seeded M1 / M2 pair a same-stator rotor A/B? answered from the
rows) and lavet_m0_regression (pulse energy and step completion of the Lavet M0, from the existing pulse solve).

Thermal (adapter pm-2): the rating is the winding HOT SPOT, not the mean (long-term limits are hard). Every design
carries an axf_thermal path - the card's conduction network (radial: coil ring -> printed PLA stator plate -> plain rim,
natural convection; axial: coil faces -> plate skin -> gap air -> rotor discs), no fins, no fan - and a POTTING
design choice: air (wound, rewindable) | epoxy (832C class, k 0.3) | alumina-epoxy-31 (k 0.98, pourable). Potted =
not rewindable (recorded, not scored).
"""
import json
import math
import sys

NAME, VERSION = 'pm-coreless', 'pm-3'
MM = 1e-3
CASINGS = {'v1909': 'axf-v1909-n50-2ph', 'r4to3': 'axf-r4to3-n32-3ph',
           'ferrite-sintered': 'axf-ferrite-sintered-2ph', 'ferrite-bonded': 'axf-ferrite-bonded-2ph'}
FIXED = dict(casing='v1909', cover_mm=None, min_running_gap_mm=0.5, process='smooth-contact-wound', load_torque_nm=0.02)
CONTROLS = ()
_CACHE = {}
POTTING = ('air', 'epoxy', 'alumina-epoxy-31')


def thermal_path(potting):
    """the as-built PM cooling path: printed PLA stator plate, no bond layer, a plain rim (no fins), no fan"""
    return dict(potting=potting, former='pla', bond='pla', bond_mm=0.0, sink={'material': 'al-6061', 'fin_h_mm': 0.0},
                air_speed_m_s=0.0)


def _gate(name, ok, why):
    return dict(gate=name, ok=ok, why=why)


def _seed(name):
    from motors.axial_flux_seed import SEED_AXF_DESIGNS
    return json.loads(next(d for d in SEED_AXF_DESIGNS if d['name'] == name)['params_json'])


def _mgr(P):
    import types
    from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS
    row = types.SimpleNamespace(name='_campaign', params_json=json.dumps(P), topology='axial-dual-rotor-coreless',
                                motor_kind='axial-flux-pm')
    return types.SimpleNamespace(objectTables={
        'MotorDesignDefinition': {'_campaign': row},
        'MagneticMaterialOption': {r['name']: types.SimpleNamespace(**r) for r in SEED_MATERIAL_OPTIONS}})


def _seeded_turns(casing):
    from motors.custom import axial_flux as AX
    k = ('turns', casing)
    if k not in _CACHE:
        _CACHE[k] = int(AX.pm_card(_mgr(_seed(CASINGS[casing])), '_campaign')['turns_per_coil'])
    return _CACHE[k]


def controls_for(casing):
    return ({'coil_pack': 'base', 'rotor_sep': 'base', 'back_iron_mm': _seed(CASINGS[casing]).get(
        'back_iron_t_mm') or 1.0},)


def gates(design, fixed):
    from motors.custom import winding_process as W
    fx = dict(FIXED, **(fixed or {}))
    casing = design.get('casing', fx['casing'])
    P = _seed(CASINGS[casing])
    out, der = [], {}
    base_pack = float(P['coil_axial_mm'])
    pack = base_pack + (1.5 if design.get('coil_pack', 'base') == 'thick' else 0.0)
    base_sep = float(P['stator_axial_mm']) + 2 * float(P['gap_mm'])
    sep = base_sep + (1.0 if design['rotor_sep'] == 'wide' else 0.0)
    cover = fx['cover_mm'] if fx.get('cover_mm') is not None else max(0.0, (float(P['stator_axial_mm']) - base_pack) / 2)
    stator = pack + 2 * cover
    gap = (sep - stator) / 2
    out.append(_gate('clearance', gap >= fx['min_running_gap_mm'] - 1e-9,
                     'running gap %.2f mm each side (rotor separation %.2f - stator %.2f) vs min %.2f mm' % (
                         gap, sep, stator, fx['min_running_gap_mm'])))
    wire = {'wire_d_mm': P['wire_d_mm']} if P.get('wire_d_mm') else {'awg': int(P['wire_awg'])}
    usable = dict(build_m=(float(P['coil_od_mm']) - float(P.get('coil_id_mm', 0.0))) / 2 * MM, traverse_m=pack * MM,
                  former_radius_m=float(P.get('coil_id_mm', 0.0)) / 2 * MM, lead_length_m=0.10)
    # the casing's own winding (turns per coil of the seeded design) is REQUESTED and checked against the window: the
    # campaign varies the mechanics, not the turns (max-fit turns would push the back EMF past the bus at speed)
    req = _seeded_turns(casing)
    wf = W.fit(usable, fx['process'], wire, enamel_od_mm=fx.get('enamel_od_mm'), t_hot_c=P['t_winding_max_c'],
               requested_turns=req)
    der['winding'] = wf
    out.append(_gate('winding fit', bool(wf.get('buildable')), wf.get('refusal') or '%d turns / coil, %d layers' % (
        wf['turns'], wf['layers'])))
    mag = P.get('magnet_material', '')
    out.append(_gate('sourcing', True, '%s: %s' % (mag, 'commercial-order (rare earth: commercial / recycled only, '
                                                         'not locally reproducible)' if 'ndfeb' in mag else
                                                   'hexaferrite (abundant elements)')))
    phases = 2 if 'coil_sets' in P else 3
    drv = fx.get('driver_phases', phases)
    out.append(_gate('controller requirement', drv == phases,
                     '%d-phase stator: %s' % (phases, 'two H-bridges (stepper-class) for 2 phases' if phases == 2
                                              else 'a 3-PWM half-bridge stage for 3 phases')))
    from motors.custom import axf_thermal as TH
    pot = design.get('potting', 'air')
    try:
        k_pot = TH.k_of(pot) if pot in POTTING else None
        out.append(_gate('potting', k_pot is not None, '%s (k %.3g W/m K)%s' % (
            pot, k_pot, '' if pot == 'air' else ': not rewindable') if k_pot is not None else
            'unknown potting %r' % pot))
    except TH.Unknown as exc:
        out.append(_gate('potting', False, 'potting conductivity unknown: %s' % exc))
    if not all(g['ok'] for g in out):
        return out, der
    Q = dict(P, coil_axial_mm=pack, stator_axial_mm=stator, gap_mm=gap, back_iron_t_mm=float(design['back_iron_mm']),
             coil_turns=int(wf['turns']))
    for k in ('fill', 'coil_wire_m'):
        Q.pop(k, None)
    Q['thermal_path'] = thermal_path(pot)
    der.update(potting=pot, serviceability='rewindable' if pot == 'air' else 'potted: not rewindable')
    der.update(params=Q, casing=casing, phases=phases, rotor_separation_mm=sep, stator_axial_mm=stator, running_gap_mm=gap)
    return out, der


def _radial(Q, card):
    """midplane B_z at the coil's inner / mid / outer radius at a pole centre (3-D, ideal iron when present)"""
    import numpy as np
    from motors.custom import axial_flux as AX
    g = dict(nm=int(Q['magnets_per_rotor']), p=int(Q['magnets_per_rotor']) // 2, R=float(Q['magnet_d_mm']) * MM / 2,
             h=float(Q['magnet_h_mm']) * MM, rp=float(Q['magnet_pitch_radius_mm']) * MM,
             G=2 * float(Q['gap_mm']) * MM + float(Q['stator_axial_mm']) * MM, Br=card.get('_br', 1.0),
             iron=float(Q.get('back_iron_t_mm') or 0) > 0)
    rc = float(Q.get('coil_pitch_radius_mm', Q['magnet_pitch_radius_mm'])) * MM
    ro = float(Q['coil_od_mm']) * MM / 2
    ri = float(Q.get('coil_id_mm', 0.0)) * MM / 2
    loops = AX._loops(g)
    z = AX._z_mid(g)
    pts = {'inner': rc - (ri + ro) / 2, 'mid': rc, 'outer': rc + (ri + ro) / 2}
    xs = np.array(list(pts.values()))
    b = AX._bz(xs, np.zeros(3), np.full(3, z), loops)
    edge = {'magnet_inner_mm': round((g['rp'] - g['R']) / MM, 2), 'magnet_outer_mm': round((g['rp'] + g['R']) / MM, 2),
            'coil_conductor_inner_mm': round((rc - ro) / MM, 2), 'coil_conductor_outer_mm': round((rc + ro) / MM, 2)}
    return dict({k: dict(r_mm=round(v / MM, 2), bz_t_per_br=round(float(bb), 4)) for (k, v), bb in zip(pts.items(), b)},
                edges=edge, basis='B_z per tesla of remanence at the midplane, pole centre (closed-form loop field)')


def screen(design, der, fixed, corner, numeric):
    from motors.custom import axial_flux as AX
    fx = dict(FIXED, **(fixed or {}))
    Q = dict(der['params'], t_ambient_c=float(corner.get('ambient_c', 25.0)))
    base_bus = float(_seed(CASINGS[der['casing']]).get('bus_v', 24.0 if der['phases'] == 2 else 12.0))
    bus = base_bus * float(corner.get('supply_frac', 1.0))
    key = json.dumps([Q, bus], sort_keys=True)
    if key not in _CACHE:
        # a saturating back iron is ranked on the card's 2-D saturating-FEM correction (axf-3), never on the
        # no-iron LOWER bound (which would rank a saturated disc by a pessimistic bound)
        _CACHE[key] = AX.pm_card(_mgr(Q), '_campaign', bus_v=bus, fem=True)
    c = _CACHE[key]
    if c.get('error'):
        return dict(ok=False, error='pm_card refused: %s' % c['error'])
    rpm = float(corner.get('speed_rpm', 300.0))
    w_m = 2 * math.pi * rpm / 60.0
    w_e = w_m * c['pole_pairs']
    kt = c['torque_constant_nm_a']
    R = c['phase_resistance_ohm_hot']
    L = c['phase_inductance_mh'] * 1e-3
    v_pk = c['peak_phase_v']
    e_pk = c['psi1_wb'] * w_e
    # current the voltage allows (phasor: |E + (R + j w L) I| <= V, I in phase with E) and the thermal rating
    a = R * R + (w_e * L) ** 2
    b = 2 * e_pk * R
    cc = e_pk * e_pk - v_pk * v_pk
    disc = b * b - 4 * a * cc
    i_v = (-b + math.sqrt(disc)) / (2 * a) if disc >= 0 and cc <= 0 else 0.0
    i_use = max(0.0, min(c['rated_current_a'], i_v))
    T = kt * i_use
    T_load = float(corner.get('load_torque_nm', fx['load_torque_nm']))
    headroom = v_pk - math.hypot(e_pk + R * c['rated_current_a'], w_e * L * c['rated_current_a'])
    h = (c.get('checks') or {}).get('linkage_harmonics') or {}
    ripple = None
    if isinstance(h, dict) and h.get('h5') is not None:
        # sinusoidal current: 2 phases see the 3rd and 5th linkage harmonics as torque ripple, 3 phases the 5th / 7th
        ripple = (abs(h.get('h3') or 0) + abs(h.get('h5') or 0)) if der['phases'] == 2 else \
            (abs(h.get('h5') or 0) + abs(h.get('h7') or 0))
    bi = (c.get('checks') or {}).get('back_iron') or {}
    limits = []
    if headroom < 0:
        limits.append('voltage-limited at %.0f rpm: headroom %.2f V at rated current' % (rpm, headroom))
    if bi.get('status') in ('saturates', 'near saturation'):
        fr = (c.get('checks') or {}).get('fem2d')
        limits.append('back iron %s (%.2f T in %.2f mm)%s' % (
            bi['status'], bi.get('b_t', 0), bi.get('t_mm', 0),
            ': torque from the 2-D saturating FEM correction x %.3f (%s curve%s)' % (
                fr['ratio'], fr['curve'], ', MODEL' if str(fr['curve']).startswith('frohlich') else '')
            if fr else ': 2-D FEM correction refused, card on a bound'))
    p_cu = (T_load / kt) ** 2 * R * (der['phases'] / 2.0) if kt else None
    return dict(ok=True, score=T, margins=dict(torque=round(T / T_load - 1.0, 4) if T_load else 0.0,
                                               voltage=round(headroom / v_pk, 4)),
                limits=limits, torque_at_speed_nm=T, current_used_a=i_use, voltage_limited_current_a=i_v,
                back_emf_peak_v=e_pk, voltage_headroom_v=headroom, bus_v=bus, ripple_estimate=ripple,
                ripple_basis='linkage harmonics (2-phase: 3rd + 5th, 3-phase: 5th + 7th), sinusoidal current: an estimate' if ripple is not None
                else 'linkage harmonics not reported by the card: ripple unknown',
                copper_loss_at_load_w=p_cu, allowed_copper_loss_w=c['allowed_copper_loss_w'],
                efficiency_copper_only=(T_load * w_m / (T_load * w_m + p_cu)) if p_cu else None,
                efficiency_basis='COPPER ONLY: an upper bound, not a rating (no magnet / back-iron eddy, bearing, '
                                 'windage, driver loss)',
                back_iron=bi, radial=_radial(Q, dict(_br=1.0)), turns_per_coil=c['turns_per_coil'],
                rotor_pull_n=(c.get('checks') or {}).get('rotor_pull_n'), bound=c.get('bound'),
                running_gap_mm=der['running_gap_mm'], rotor_separation_mm=der['rotor_separation_mm'],
                mass_kg=c['mass_kg'], evidence='simulated')


def rotor_ab_m1_m2():
    """is the seeded M1 / M2 pair a same-stator rotor A/B? answered from the design rows"""
    from motors.motor_basis import SEED_MOTOR_DESIGNS
    rows = {d['name']: json.loads(d['params_json']) for d in SEED_MOTOR_DESIGNS}
    a, b = rows['reluctance-6s4p-m1'], rows['ferrite-pm-m2']
    keys = ('stator_material', 'slots', 'gap_base_m', 'tooth_area_m2', 'coil_turns', 'wire_awg', 'bobbin_window_mm2')
    diff = {k: (a.get(k), b.get(k)) for k in keys if a.get(k) != b.get(k)}
    return dict(same_stator=not diff, differences=diff,
                verdict=('a same-stator rotor A/B: compare the rotors directly' if not diff else
                         'NOT a same-stator A/B: the seeded M1 and M2 stators differ in %s. A true A/B needs one stator '
                         'row with both rotors (e.g. the M2 stator with the M1 reluctance rotor) - not created here, it '
                         'would be a new unverified design' % sorted(diff)))


def lavet_m0_regression(manager):
    """pulse energy and step completion of the Lavet M0 from the existing pulse solve (inductance.pulse_response)"""
    from motors.custom.inductance import pulse_response
    pr = pulse_response(manager, 'clock-lavet-m0')
    if not pr.get('ok'):
        return dict(ok=False, error=pr.get('refusal') or pr.get('error'))
    v = pr.get('voltageV') or pr.get('driveVoltageV')
    i = pr.get('finalCurrentA') or pr.get('currentA')
    t = (pr.get('pulseMs') or 0) / 1000.0
    e = (v * i * t) if (v and i and t) else None
    return dict(ok=True, pulse_ms=pr.get('pulseMs'), pulse_over_tau=pr.get('pulseOverTau'),
                fraction_of_final_reached=pr.get('fractionOfFinalReached'),
                step_completes=bool(pr.get('fractionOfFinalReached', 0) > 0.99),
                pulse_energy_j_upper=e, energy_basis='V x I_final x pulse (an upper bound: the rise is ignored)'
                if e else 'voltage / current not in the pulse result: energy unknown', raw_keys=sorted(pr))


ADAPTER = sys.modules[__name__]
