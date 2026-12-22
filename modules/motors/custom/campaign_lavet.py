"""
@module motors.custom.campaign_lavet

Lavet clock stepper on a printed spool at 3.5 V (arc srf step 4, Dustin 2026-12-21: "the solenoid and lavet motor are
the ones small enough they can operate at 3.5 volt and be small amps and run a clock effectively as a means to learn
making custom motors using printed spools"). A design_space adapter (campaign exp:lavet-clock-3v5), screening only.

The physics is the M0 model that already exists, reused, not re-derived: motors.custom.motor_designer
(_lavet_amplitudes: detent and coil-PM co-energy amplitudes from the lumped reluctance loop; lavet_coenergy: the
180-degree-periodic detent plus the coil-PM alignment). What this adapter adds around it, each stated:
  winding     the coil is wound on a printed PLA spool round the stator core (winding_process.fit, the same fit the
              solenoid and SRM campaigns use): turns and resistance come from the window, never stated
  drive       a voltage pulse into the coil's R and L (L = N^2 / the same lumped loop reluctance at the mean gap); the
              current at the end of the pulse sets the coil MMF; the energy is the RL integral (back EMF of the moving
              rotor ignored: it lowers the real current, so the torque here is an upper bound and the energy too)
  load        the train's torque at the rotor is a CONDITION (low = the minute-hand imbalance through the 1800:1
              train, high = the clock-train-m0 row's stated input torque); the quasi-static step is walked on the
              co-energy plus the load's work, both polarities in turn; the largest load that still steps gives the
              torque margin
  thermal     winding temperature = ambient + mean pulse heat through natural convection off the coil surface (h a
              knob, as the SRM campaigns); the PLA spool limit is the MPSRS 50 C

Quasi-static (motor_designer.VALIDITY): inertia, friction and the rotor's swing are not modelled, so the maximum step
rate and overshoot are NOT predicted. The detailed review (simplified-vs-detailed rule) is a planar FEM of the stator
+ PM rotor with a rotor ODE: not built; every result says so.
"""
import math
import sys

from motors.custom import motor_designer as MD

NAME, VERSION = 'lavet-clock', 'lav-3'
MM = 1e-3
ALPHA_CU = 0.00393                      # copper resistance temperature coefficient (as the solenoid adapters)
BASE_DESIGN = 'clock-lavet-m0'
FIXED = dict(base_design=BASE_DESIGN, supply_v=3.5, supply_i_max_a=0.1, t_winding_max_c=50.0,
             process='smooth-contact-wound', spool_wall_mm=0.6, h_w_m2k=10.0, rate_hz=1.0, lead_length_m=0.10,
             design_life_years=10.0, cell='cell:er14505-bobbin', driver='drv:lavet-hc-hbridge')
FIXED_BASIS = {
    'supply_v / supply_i_max_a': 'knob: as sol-task:clock-minute-tick-3v5 (3.5 V nominal, 0.1 A ceiling)',
    't_winding_max_c': 'cited: MPSRS family winding limit 50 C (motors.custom.motor_families mfam-mpsrs, PLA)',
    'process': 'cited: smooth-contact-wound, the printed-spool process the 3.5 V solenoid task uses (fine wire '
               'does not resolve a 0.2 mm-layer groove)',
    'spool_wall_mm': 'knob: 0.6 mm printed tube wall between core and first layer (about one and a half 0.4 mm '
                     'perimeters); not measured',
    'h_w_m2k': 'knob: 10 W/m2 K natural convection, as the SRM campaigns (h_w_m2k)',
    'rate_hz': 'cited: clock-lavet-m0 drive_json rate_hz 1 (one 180-degree step per second)',
    'cell / driver': 'cited rows (motors.clock_power_data, arc cjg): the 3.6 V Li-SOCl2 AA the clock runs from '
                     'directly, and the no-microcontroller drive (crystal, HC logic, BJT H-bridge). The corner '
                     'supply_v is the CELL voltage; the coil sees it less the bridge drop (cited VCE(sat) table, '
                     'solved with the current); the cell gives the base drive too, and the score is per joule FROM '
                     'THE CELL',
    'design_life_years': 'cited: the 10-year clock duty the mag-16 fatigue check (motors.custom.motor_fatigue) '
                         'judges the M0 parts at; stricter than the 1-week long-term pass bar, and the cast '
                         'geopolymer stator fails both (fatigue SF 1.48 at 10 y, 2.25 at 1 week vs 4.0 required)',
    'core': 'derived: the M0 row states overlap_area_m2 1.2e-5 and mean_turn_length_mm 14, consistent with a square '
            'core of side sqrt(area) = 3.46 mm (perimeter 13.9 mm): the spool is wound on that core'}
CONTROLS = ()


def _gate(name, ok, why, margin=None):
    g = dict(gate=name, ok=ok, why=why)
    if margin is not None:
        g['margin'] = round(margin, 4)
    return g


def _manager(params):
    """a manager holding the material rows and one design row, for motor_designer's lookups"""
    import json
    import types
    from magnetics.magnet_seed import SEED_MATERIAL_OPTIONS
    row = types.SimpleNamespace(name='_campaign', params_json=json.dumps(params), topology='lavet-clock-stepper',
                                drive_json=json.dumps({'rate_hz': 1.0, 'kind': 'alternating-pulse'}))
    return types.SimpleNamespace(objectTables={
        'MotorDesignDefinition': {'_campaign': row},
        'MagneticMaterialOption': {r['name']: types.SimpleNamespace(**r) for r in SEED_MATERIAL_OPTIONS}})


_LIFE = {}
#: the M0 part each varied material is judged on: its geometry and load stay the M0 row's, only the material changes
#: (the same idealisation motor_fatigue.substitution_search makes)
LIFE_PARTS = {'stator_material': 'lavet-v2-stator', 'rotor_material': 'lavet-v2-rotor-magnet'}


def _life_manager():
    if 'mgr' not in _LIFE:
        import types
        from gears.gear_seed import SEED_GEARS, SEED_GEAR_TRAINS
        from magnetics.magnet_seed import SEED_MAGNETIC_POWDERS, SEED_MATERIAL_OPTIONS, SEED_USE_ROLES
        from motors.motor_basis import SEED_MOTOR_DESIGNS
        from motors.motor_parts_basis import SEED_MOTOR_PARTS
        from motors.motor_shapes_seed import SEED_LAVET_V2_PART_SHAPES

        def t(seed):
            return {r['name']: types.SimpleNamespace(**r) for r in seed}
        _LIFE['mgr'] = types.SimpleNamespace(objectTables={
            'MaterialUseRole': t(SEED_USE_ROLES), 'MagneticMaterialOption': t(SEED_MATERIAL_OPTIONS),
            'MagneticPowderDefinition': t(SEED_MAGNETIC_POWDERS), 'MotorDesignDefinition': t(SEED_MOTOR_DESIGNS),
            'MotorPartDefinition': t(SEED_MOTOR_PARTS), 'MathShapeDefinition': t(SEED_LAVET_V2_PART_SHAPES),
            'GearDefinition': t(SEED_GEARS), 'GearTrainDefinition': t(SEED_GEAR_TRAINS)})
    return _LIFE['mgr']


def part_life(part_name, material, years, base=BASE_DESIGN):
    """motor_fatigue.part_fatigue on the base design's part with this material (cached: geometry is fixed)"""
    key = (base, part_name, material, float(years))
    if key not in _LIFE:
        from motors.custom.motor_fatigue import part_fatigue
        mgr = _life_manager()
        part = mgr.objectTables['MotorPartDefinition'][part_name]
        orig = part.material_ref
        try:
            part.material_ref = material
            _LIFE[key] = part_fatigue(mgr, base, part_name, years=float(years))
        finally:
            part.material_ref = orig
    return _LIFE[key]


def base_params(name=BASE_DESIGN):
    import json
    from motors.objects.motor._shared import SEED_MOTOR_DESIGNS
    return json.loads(next(d for d in SEED_MOTOR_DESIGNS if d['name'] == name)['params_json'])


def _loop_r(mgr, P, gap):
    """the same lumped loop reluctance motor_designer._lavet_amplitudes uses (magnet + short-yoke stator + 2 gaps)"""
    mu0 = MD.MU0
    area = float(P['overlap_area_m2'])
    mu_rec = MD._prop(mgr, P['rotor_material'], 'mu_r_eff')
    stator_mu = MD._prop(mgr, P['stator_material'], 'mu_r_eff')
    return (float(P['magnet_length_m']) / (mu0 * mu_rec * area) + 0.02 / (mu0 * stator_mu * area)
            + 2.0 * gap / (mu0 * area))


def gates(design, fixed):
    from motors.custom import winding_process as W
    fx = dict(FIXED, **{k: v for k, v in (fixed or {}).items() if k != 'task'})
    P = dict(base_params(fx['base_design']))
    for k in ('stator_material', 'rotor_material'):
        if design.get(k):
            P[k] = design[k]
    P['gap_asym_m'] = float(design.get('gap_asym_mm', P['gap_asym_m'] / MM)) * MM
    out, der = [], {}
    pulse = float(design['pulse_ms'])
    period_ms = 1000.0 / float(fx['rate_hz'])
    out.append(_gate('pulse inside the period', pulse < period_ms, 'pulse %.1f ms in a %.0f ms period' % (
        pulse, period_ms)))
    side = math.sqrt(float(P['overlap_area_m2']))
    wall = float(fx['spool_wall_mm']) * MM
    usable = dict(build_m=float(design['coil_build_mm']) * MM, traverse_m=float(design['coil_traverse_mm']) * MM,
                  former_perimeter_m=4 * (side + 2 * wall), lead_length_m=float(fx['lead_length_m']))
    wf = W.fit(usable, fx['process'], {'awg': int(design['wire_awg'])}, t_hot_c=fx['t_winding_max_c'])
    der['winding'] = wf
    out.append(_gate('winding fit', bool(wf.get('buildable')), wf.get('refusal') or '%d turns, %d layers, R20 %.1f '
                     'ohm' % (wf['turns'], wf['layers'], wf['r_20c_ohm'])))
    if not wf.get('buildable'):
        return out, der
    mgr = _manager(P)
    try:
        for role, key in (('torque-magnet', 'rotor_material'), ('magnetic-conductor', 'stator_material')):
            MD._prop(mgr, P[key], 'mu_r_eff')
        MD._prop(mgr, P['rotor_material'], 'b_r_t')
        MD._prop(mgr, P['rotor_material'], 'h_c_ka_m')
    except ValueError as exc:
        out.append(_gate('material data', False, str(exc)))
        return out, der
    out.append(_gate('material data', True, 'rotor %s, stator %s: B_r, H_c and mu_r stated on the rows' % (
        P['rotor_material'], P['stator_material'])))
    yrs = float(fx['design_life_years'])
    life, ok_life, sf_min = [], True, None
    for key, part_name in LIFE_PARTS.items():
        r = part_life(part_name, P[key], yrs, fx['base_design'])
        if not r.get('ok'):
            ok_life = False
            life.append('%s in %s: no fatigue answer (%s)' % (part_name, P[key], (r.get('refusal') or '')[:90]))
            continue
        ok_life = ok_life and bool(r['passes'])
        sf = r['fatigueSafetyFactor'] / r['requiredSafetyFactor'] if r.get('fatigueSafetyFactor') else 0.0
        sf_min = sf if sf_min is None else min(sf_min, sf)
        life.append('%s in %s: fatigue SF %s vs %s over %g y' % (part_name, P[key], r['fatigueSafetyFactor'],
                                                                  r['requiredSafetyFactor'], yrs))
    out.append(_gate('part life (fatigue)', ok_life, '; '.join(life),
                     margin=None if sf_min is None else sf_min - 1.0))
    if not ok_life:
        return out, der
    src = {'opt-electrical-steel': 'commercial-order sheet (abundant Fe-Si; recyclable)',
           'opt-fired-ferrite-ceramic': 'local fired (the M0b product stator: cast, then kiln-fired)',
           'opt-sintered-hexaferrite': 'commercial-order magnet (abundant Sr/Ba-Fe oxide)'}
    out.append(_gate('sourcing', True, '; '.join('%s: %s' % (P[k], src.get(P[k], 'local cast (the M0 recipe)'))
                                                  for k in ('rotor_material', 'stator_material'))))
    from motors.custom import clock_power as CP
    cl, drv = CP.cell(fx['cell']), CP.driver(design.get('driver') or fx['driver'])
    v_hi = float(cl['ocv_v'] if cl['ocv_v'] > 0 else cl['ccv_high_v'])
    pz = CP.pulse(drv, cl, v_hi, wf['r_20c_ohm'], 20.0, float(design['pulse_ms']))
    i_cold = pz['i_coil_a']
    i_max = float(fx['supply_i_max_a'])
    out.append(_gate('controller / supply', i_cold <= i_max + 1e-12, 'cold current %.3f A at the cell\'s %.2f V open '
                     'circuit less the %.2f V bridge drop vs %.2f A' % (i_cold, v_hi, pz['drop_v'], i_max),
                     margin=1 - i_cold / i_max))
    for g in pz['gates']:
        lim = None
        if g['gate'].startswith('base drive'):
            b = CP.base_drive(drv, i_cold)
            lim = 1 - b['logic_ma'] / float(b['limit_ma']) if b['limit_ma'] else None
        else:
            rated = cl['max_pulse_ma'] if (cl['max_pulse_ma'] > 0 and pz['on_s'] <= cl['max_pulse_s']) else \
                cl['max_continuous_ma']
            lim = 1 - pz['i_supply_a'] * 1e3 / rated if rated > 0 else None
        out.append(_gate(g['gate'], g['ok'], g['why'] + ' (at the open-circuit voltage)', margin=lim))
    if not all(g['ok'] for g in pz['gates']):
        return out, der
    g_mean = float(P['gap_base_m']) + float(P['gap_asym_m']) / 2
    l_h = wf['turns'] ** 2 / _loop_r(mgr, P, g_mean)
    outer = side + 2 * wall + 2 * wf['build_used_m']
    der.update(params=P, l_h=l_h, coil_outer_mm=round(outer / MM, 3), coil_traverse_mm=float(design['coil_traverse_mm']),
               surface_m2=4 * outer * float(design['coil_traverse_mm']) * MM, fixed=fx, i_cold_a=i_cold, cell=cl,
               driver=drv)
    return out, der


def _settle(theta, pol, amps, load, direction, step=0.5):
    """quasi-static walk to the local minimum of co-energy + the load's work (load opposes `direction`)"""
    d_amp, c_amp = amps

    def u(th):
        return MD.lavet_coenergy(th, pol, d_amp, c_amp) + load * direction * math.radians(th)
    for _ in range(4000):
        here, fwd, back = u(theta), u(theta + step), u(theta - step)
        if fwd < here and fwd <= back:
            theta += step
        elif back < here:
            theta -= step
        else:
            return theta, True
    return theta, False                                     # ran away: the load back-drives the rotor


def _steps(amps, load, direction=None, pulses=4):
    """-> (steps taken of `pulses`, direction): commissioning picks the advancing polarity at no load, as clock_sim"""
    th, _ = _settle(0.0, 0, amps, 0.0, 1)
    pol = 1
    if direction is None:
        for p in (1, -1):
            t1, _ = _settle(_settle(th, p, amps, 0.0, 1)[0], 0, amps, 0.0, 1)
            adv = t1 - th
            if 90.0 < abs(adv) < 270.0:
                pol, direction = p, (1 if adv > 0 else -1)
                break
        if direction is None:
            return 0, None, pol
    else:
        for p in (1, -1):
            t1, _ = _settle(_settle(th, p, amps, 0.0, 1)[0], 0, amps, 0.0, 1)
            if 90.0 < (t1 - th) * direction < 270.0:
                pol = p
                break
    th, _ = _settle(th, 0, amps, load, direction)
    taken = 0
    for _ in range(pulses):
        before = th
        th, ok1 = _settle(th, pol, amps, load, direction)
        th, ok2 = _settle(th, 0, amps, load, direction)
        if ok1 and ok2 and 90.0 < (th - before) * direction < 270.0:
            taken += 1
        pol = -pol
    return taken, direction, pol


def _run(design, der, fixed, corner):
    fx, P, wf = der['fixed'], der['params'], der['winding']
    from motors.custom import clock_power as CP
    cl, drv = der['cell'], der['driver']
    v_cell = float(corner.get('supply_v', fx['supply_v']))
    t_amb = float(corner.get('ambient_c', 20.0))
    load = float(corner.get('load_torque_nm', 0.0))
    on_s = float(design['pulse_ms']) * 1e-3
    period = 1.0 / float(fx['rate_hz'])
    r20, l_h = wf['r_20c_ohm'], der['l_h']
    t_w = t_amb
    for _ in range(50):                                      # mean pulse heat off the coil surface
        r = r20 * (1 + ALPHA_CU * (t_w - 20.0))
        i_set, drop, drop_in = CP.coil_current(v_cell, r, drv)
        v = v_cell - drop                                    # the coil's voltage behind the bridge
        tau = l_h / r
        e = v * v / r * (on_s - tau * (1 - math.exp(-on_s / tau)))
        t_new = t_amb + (e / period) / (float(fx['h_w_m2k']) * der['surface_m2'])
        if abs(t_new - t_w) < 1e-6:
            break
        t_w = t_new
    i_end = v / r * (1 - math.exp(-on_s / tau))
    P2 = dict(P, coil_turns=wf['turns'], coil_amps=i_end)
    mgr = _manager(P2)
    d_amp, c_amp, cal = MD._lavet_amplitudes(mgr, P2)
    amps = (d_amp, c_amp)
    n, direction, _ = _steps(amps, load)
    stepped = direction is not None and n == 4
    # the largest load that still steps every pulse (bisection; quasi-static)
    t_max = 0.0
    if direction is not None and _steps(amps, 0.0, direction)[0] == 4:
        lo, hi = 0.0, 4.0 * (d_amp + c_amp)
        for _ in range(30):
            mid = (lo + hi) / 2
            if _steps(amps, mid, direction)[0] == 4:
                lo = mid
            else:
                hi = mid
        t_max = lo
    t_lim = float(fx['t_winding_max_c'])
    m_th = (t_lim - t_w) / max(t_lim - t_amb, 1e-9)
    m_load = (t_max / load - 1.0) if load > 0 else None
    limits = []
    if not stepped:
        limits.append('misses steps at this load (%d of 4 pulses stepped)' % n)
        if t_max == 0.0:
            limits.append('does not step even unloaded: the detent (amplitude %.2e J) holds against the coil pull '
                          '(%.2e J)' % (d_amp, c_amp))
    if m_th < 0:
        limits.append('winding %.0f C above the %.0f C spool limit' % (t_w, t_lim))
    if on_s / tau < 5:
        limits.append('inductance-limited: pulse %.1f tau, the current is still rising at the pulse end' % (on_s / tau))
    limits.append('pulse length not validated: quasi-static, so the shortest pulse the rotor still swings through '
                  'is unknown until the rotor-dynamics review exists (energy here scales with the pulse)')
    bd = CP.base_drive(drv, i_end)
    # from the cell: the coil's charge (RL integral / v) at the cell voltage, plus the conducting bases
    q_coil = e / v if v > 0 else 0.0
    q_cell = q_coil * (1 + bd['extra_supply_a'] / i_end) if i_end > 0 else 0.0
    e_cell = v_cell * q_cell
    sb, unstated = CP.standing_ua(drv, v_cell)
    i_mean = q_cell / period + sb * 1e-6
    life_y = CP.life(cl, i_mean)
    if not drop_in:
        limits.append('bridge drop outside the cited VCE(sat) points at %.1f mA (held at the nearest point below 10 mA, '
                      'extended above 50 mA)' % (i_set * 1e3))
    limits.append('battery life is an upper bound: the standing current omits %d unstated item(s) (oscillator '
                  'bias, uncited chips)' % len(unstated))
    ok_perf = stepped and m_th >= 0
    e_min = e_cell * 60.0 / period                           # energy per clock minute from the cell
    margins = dict(thermal=round(m_th, 4))
    if m_load is not None:
        margins['load_torque'] = round(m_load, 4)
    return dict(ok=True, score=(1.0 / e_cell if ok_perf and e_cell > 0 else 0.0), margins=margins, limits=limits,
                cell_v=v_cell, coil_v=v, bridge_drop_v=drop, energy_per_step_from_cell_j=e_cell,
                mean_current_ua=i_mean * 1e6, standing_bound_ua=sb, life_years=life_y,
                steps_taken=n, pulses=4, step_direction=direction, max_load_torque_nm=t_max,
                load_torque_nm=load, detent_amp_j=d_amp, coil_amp_j=c_amp, coil_to_detent=c_amp / d_amp if d_amp else None,
                calibration=cal,
                coil_turns=wf['turns'], r_hot_ohm=round(r, 3), l_h=l_h, tau_s=tau, pulse_over_tau=on_s / tau,
                peak_current_a=i_end, energy_per_step_j=e, energy_per_minute_j=e_min,
                energy_per_year_j=e * 3.15576e7 / period, winding_c=round(t_w, 3),
                coil_outer_mm=der['coil_outer_mm'], coil_traverse_mm=der['coil_traverse_mm'],
                evidence='simulated', fidelity='screen (lumped, quasi-static)',
                validity=MD.VALIDITY + '; back EMF of the moving rotor ignored (current and torque upper bounds); '
                                       'detailed review (planar FEM + rotor ODE) not built',
                score_basis='steps per joule from the cell, 0 when any of 4 pulses misses at this corner or the winding overheats')


def screen(design, der, fixed, corner, numeric):
    return _run(design, der, fixed, corner)


ADAPTER = sys.modules[__name__]
