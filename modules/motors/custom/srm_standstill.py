"""
@module motors.custom.srm_standstill

What a switched reluctance motor of a campaign design holds WITHOUT TURNING, for as long as asked. An arm joint
spends most of its time holding weight still; the drive simulation's continuous curve starts at a speed, where the
three phases share the copper loss in turn. At rest they do not: the phase that pulls the right way at the rotor's
angle carries all of it, in a third of the coils, and the torque it gives depends on where the rotor happens to
stand. Both make the held torque less than the turning one.

  torque     the design's own flux map (the refine map the drive simulation uses): phase k at rotor angle th gives
             T(th - k x stroke, i). One phase on: the best phase at each angle. Two on: every phase that pulls the
             right way (each at i; phases taken as independent, as the map has them).
  worst      the least of that over one rotor tooth pitch: the rotor may be asked to stand anywhere.
  heat       steady direct current i in the phases that are on: i^2 R each, no steel loss; campaign_srm.hot_spot with
             the copper loss in those phases' coils only. i is raised until the hot spot is at the design's limit,
             the driver's current or the top of the flux map, whichever comes first.
SIMULATED. Not in it: stepping between phases to spread the heat (dither), heat crossing from a heated coil to its
cold neighbours other than through the shared surface, a brake.
"""
import copy
import json
import math

M_PHASES = 3


def _open(manager, design_name, bus_v=None, patch=None):
    """the campaign design behind a MotorDesignDefinition row, as the engine opens it -> (design, der, fixed, why)"""
    from motors.custom import spm_radial as S, motor_engine as ME, motor_engine_drive as MD
    row = S.named(manager, 'MotorDesignDefinition', design_name)
    if row is None:
        return None, None, None, 'no MotorDesignDefinition %r' % design_name
    gen = ME.generators(manager).get(row.get('topology')) or {}
    K = S._j(gen.get('parameters_json'))
    from motors import drive_interconnect_seed as DI
    seeded = next((S._j(g['parameters_json']) for g in DI.SEED_MOTOR_GENERATORS if g['name'] == gen.get('name')), {})
    K = dict({k: v for k, v in seeded.items() if k not in K}, **K)
    camp = S._j(row['params_json']).get('campaign')
    if not camp or not (K.get('gates_ref') or {}).get('default'):
        return None, None, None, '%s holds no campaign description: nothing to take a flux map from' % design_name
    design, fixed = copy.deepcopy(camp['design']), copy.deepcopy(camp['fixed'])
    for k, v in (patch or {}).items():
        if k == 'fixed' and isinstance(v, dict):
            fixed.update(v)
        else:
            design[k] = v
    for k, ref in ((K.get('drive_fixed_from') or {}).get('default') or {}).items():
        if k not in fixed:
            fixed[k] = copy.deepcopy(MD._fn(ref))
    if bus_v:
        fixed['supply_v'] = float(bus_v)
    fixed.setdefault('ambient_c', (K.get('drive_ambient_c') or {}).get('default'))
    gates, der = MD._fn(K['gates_ref']['default'])(design, fixed)
    bad = [g['why'] for g in gates if not g['ok']]
    if bad:
        return None, None, None, 'the campaign gates refuse this design: ' + '; '.join(bad)
    return design, der, fixed, None


def torque_at_rest(fmap, nr, i, n_angles=121):
    """over one rotor tooth pitch -> (angles, one phase on, every helping phase on, how many phases help)"""
    stroke = 2 * math.pi / (nr * M_PHASES)
    one, two, helping = [], [], []
    ths = [2 * math.pi / nr * k / (n_angles - 1) for k in range(n_angles)]
    for th in ths:
        t = [fmap.torque(th - k * stroke, i) for k in range(M_PHASES)]
        pos = [x for x in t if x > 0]
        one.append(max(t))
        two.append(sum(pos))
        helping.append(len(pos))
    return ths, one, two, helping


def gang_hold(holds, stagger):
    """several motors on one shaft held at rest. holds: one hold() answer per motor, in shaft order.
    stagger 'alike': every rotor at the same angle, so their weakest angles coincide and the worsts add.
    stagger 'spread': the rotors set evenly over one stroke (stroke / count apart), so where one is weak another is
    not: the gang's worst is the least of the SUM of their torque-by-angle curves. Each motor commutates on its own
    angle (one driver each), so spreading costs the running motor nothing in this model.
    -> (worst N m, mean N m, basis) | (None, None, why)"""
    if stagger == 'alike':
        return (sum(h['hold_torque_worst_nm'] for h in holds), sum(h['hold_torque_mean_nm'] for h in holds),
                'rotors set alike on the shaft: their weakest angles coincide')
    if stagger != 'spread':
        return None, None, 'rotor stagger %r is not alike or spread' % stagger
    if any(not h.get('torque_by_angle') for h in holds):
        return None, None, 'a motor\'s answer at rest holds no torque-by-angle curve: the rotors cannot be spread'
    n, stroke = len(holds), holds[0]['stroke_deg']
    grid = [stroke * i / 360.0 for i in range(360)]

    def at(h, a):
        A_, T_ = h['torque_by_angle']['angle_deg'], h['torque_by_angle']['torque_nm']
        span = A_[-1] - A_[0]
        a = A_[0] + (a - A_[0]) % span
        j = max(i for i in range(len(A_)) if A_[i] <= a + 1e-12)
        if j >= len(A_) - 1:
            return T_[-1]
        f = (a - A_[j]) / (A_[j + 1] - A_[j])
        return T_[j] + f * (T_[j + 1] - T_[j])
    total = [sum(at(h, a + k * stroke / n) for k, h in enumerate(holds)) for a in grid]
    return min(total), sum(total) / len(total), ('rotors spread evenly over one stroke (%.4g deg apart): the least '
                                                 'of the summed torque-by-angle curves' % (stroke / n))


def hold(manager=None, motor_design='', bus_v='', patch=None, phases_on=1, **_):
    """the torque one motor of the design holds at rest without end -> dict"""
    from motors.custom import campaign_srm as C, srm_drive_sim as D
    design, der, fixed, why = _open(manager, motor_design, bus_v, patch)
    if why:
        return dict(ok=False, refusal=why)
    design = C.with_defaults(design, fixed)
    fx = C.fixed_for(fixed)
    P = der['params']
    amb = float(fixed.get('ambient_c') or 25.0)
    volts = float(fixed.get('supply_v') or fx['bus_v'])
    card = C._card(P, volts, amb)
    if card.get('error'):
        return dict(ok=False, refusal='card refused: %s' % card['error'])
    g = C.fmap_geo(P)
    i_top = C._card(P, fx['bus_v'], 25.0, full=True)['rated_current_a']
    key = ('map', 'refine', json.dumps(P, sort_keys=True))            # the drive simulation's own map, kept by it
    if key not in C._CACHE:
        tab, err = C._psi_table(P, i_top, angles_deg=C.MAP_ANGLES_DEG, fractions=C.MAP_FRACTIONS)
        if err:
            return dict(ok=False, refusal='flux map refused: %s' % err)
        C._CACHE[key] = D.FluxMap([math.radians(a) for a in C.MAP_ANGLES_DEG], tab['currents'], tab['psi'], 4,
                                  'fem-map')
    fmap = C._CACHE[key]
    R = card['phase_resistance_ohm_hot']
    n_on = int(phases_on)
    pot, frm = C.stack_of(design)
    t_max = float(card['t_winding_max_c'])

    def hot(i):
        try:
            return C.hot_spot(card, g, P, amb, n_on * i * i * R, 0.0, pot, frm, C.gang_of(design),
                              coils_heated=n_on * int(card['coils_per_phase']))
        except ValueError:                       # hotter than the air table reaches: over any limit held
            return dict(hot_spot_c=float('inf'))

    i_cap = min(float(fx['driver_i_max_a']), fmap.i_max)
    capped_by = 'the driver\'s current' if i_cap == float(fx['driver_i_max_a']) else 'the top of the flux map'
    lo, hi = 0.0, i_cap
    if hot(i_cap)['hot_spot_c'] > t_max:
        for _ in range(40):
            mid = 0.5 * (lo + hi)
            lo, hi = (mid, hi) if hot(mid)['hot_spot_c'] <= t_max else (lo, mid)
        i, capped_by = lo, 'the winding hot spot'
    else:
        i = i_cap
    hs = hot(i)
    ths, one, two, helping = torque_at_rest(fmap, g['nr'], i)
    series = one if n_on == 1 else two
    k = min(range(len(series)), key=lambda j: series[j])
    return dict(ok=True, motor_design=motor_design, supply_v=volts, ambient_c=amb, phases_on=n_on,
                current_a=i, limited_by=capped_by, copper_loss_w=hs['copper_loss_at_hot_w'],
                hot_spot_c=hs['hot_spot_c'], limit_c=t_max,
                hold_torque_worst_nm=series[k], worst_angle_deg=math.degrees(ths[k]),
                hold_torque_mean_nm=sum(series) / len(series), hold_torque_best_nm=max(series),
                phases_helping_at_worst=helping[k], rotor_teeth=g['nr'],
                stroke_deg=360.0 / (g['nr'] * M_PHASES),
                torque_by_angle=dict(angle_deg=[round(math.degrees(t), 4) for t in ths],
                                     torque_nm=[round(x, 6) for x in series],
                                     meaning='what is held at each rotor angle over one rotor tooth pitch, at the '
                                             'current above'),
                basis='SIMULATED: the design\'s flux map at rest, direct current in %d phase(s), hot spot by '
                      'campaign_srm.hot_spot with the loss in those coils only' % n_on,
                not_modelled=['stepping between phases to spread the heat', 'heat from a heated coil to its cold '
                              'neighbours other than through the shared surface', 'a brake',
                              'mutual coupling between two phases on together'])
