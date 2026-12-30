"""
@module motors.custom.motor_engine_drive

Arc mdg (Dustin 2026-12-28: our designed motors behind the motor engine; "slow is fine for now so long as it works,
feasibility must be solved for before practicality"). The second level of detail for our own reluctance and hybrid
motors: detail 'drive' = the step-by-step drive simulation the campaigns already use, asked speed by speed.

  what it runs   the campaign adapter of the kind, named on its MechanicalMotorGenerator row (parameters_json
                 'drive_ref', 'gates_ref'): intermediate-angle FEM flux map, the drive stepped in time under the
                 driver current cap, steel loss, the winding HOT SPOT held at its limit (continuous rating). It adds
                 no physics; it asks the existing model at more speeds.
  the design     the design row's params_json 'campaign': {design (the campaign's design choices), fixed (driver,
                 cooling, family, limits), source}. A row without it is refused: the drive simulation takes the
                 campaign's description, not the card's parameter list.
  patch          keys of the campaign design choices (e.g. wire_awg, steel, stack) and 'fixed': {...}
  conditions     bus_v = the supply at the corner; ambient = the campaign's (fixed ambient_c, else the generator
                 row's knob). The heat path is the campaign's own, reported as 'own model'.
  settings       the simulation grid and the commutation angle search are the campaign's seeded ones, named on the
                 generator row ('drive_fixed_from'); a design row that fixes its own keeps them.
  speeds         the generator row's 'drive_speeds_rpm' knob. One simulation each: minutes to tens of minutes a design.
  curve          one point per speed: the usable continuous torque there. A speed the model refuses (past the steel
                 eddy edge, flux lookup outside the solved map, EMF over the bus) is kept with torque 0 and its
                 reason. Nothing is extrapolated: asking below the lowest or above the highest speed is 'not modelled'.

@consumers motors.custom.motor_engine_card (dispatch on detail 'drive')
"""
import copy
import importlib
import json
import math

RPM = 2 * math.pi / 60.0


def _fn(ref):
    mod, fn = ref.split(':')
    return getattr(importlib.import_module(mod), fn)


def _inertia(run):
    """the rotor inertia a campaign run reports, wherever its adapter puts it; None when it reports none"""
    for where in (run, run.get('margins') or {}):
        if where.get('inertia_kg_m2') is not None:
            return float(where['inertia_kg_m2'])
        if where.get('rotor_inertia_g_cm2') is not None:
            return float(where['rotor_inertia_g_cm2']) * 1e-7
    return None


def open_motor(manager, row, conditions, patch, gen):
    from motors.custom import spm_radial as S
    from motors.custom.motor_engine_card import _interp, _reach
    K = S._j(gen.get('parameters_json'))
    # a kept row made before a knob existed lacks it (seeding adds rows, never fields): the seed row's value stands in
    from motors import drive_interconnect_seed as DI
    seeded = next((S._j(g['parameters_json']) for g in DI.SEED_MOTOR_GENERATORS if g['name'] == gen.get('name')), {})
    K = dict({k: v for k, v in seeded.items() if k not in K}, **K)
    refs = {k: (K.get(k) or {}).get('default') for k in ('drive_ref', 'gates_ref', 'drive_speeds_rpm',
                                                        'drive_ambient_c', 'drive_fixed_from', 'hold_ref',
                                                        'hold_phases_on')}
    if not refs['drive_ref'] or not refs['gates_ref']:
        return None, None, 'motor generator %s names no drive simulation' % gen['name']
    camp = S._j(row['params_json']).get('campaign')
    if not camp:
        return None, None, ('%s holds no campaign description (params_json campaign): the drive simulation takes the '
                            'campaign\'s design choices. Ask at detail card' % row['name'])
    design, fixed = copy.deepcopy(camp['design']), copy.deepcopy(camp['fixed'])
    for k, v in (patch or {}).items():
        if k == 'fixed' and isinstance(v, dict):
            fixed.update(v)
        elif k in design or k in ('stack', 'gang'):
            design[k] = v
        else:
            return None, None, 'patch key %r is not a design choice of this campaign design (%s)' % (k, sorted(design))
    for k, ref in (refs['drive_fixed_from'] or {}).items():    # simulation settings the campaign rows hold
        if k not in fixed:
            fixed[k] = copy.deepcopy(_fn(ref))
    from motors.custom import campaign_srm
    limit_c = campaign_srm.fixed_for(fixed)['t_winding_max_c']         # the family's limit when one is named
    volts = conditions.get('bus_v') or fixed.get('supply_v') or fixed.get('bus_v')
    amb = fixed.get('ambient_c', refs['drive_ambient_c'])
    gates, der = _fn(refs['gates_ref'])(design, fixed)
    bad = [g['why'] for g in gates if not g['ok']]
    if bad:
        return None, None, 'the campaign gates refuse this design: ' + '; '.join(bad)
    run = _fn(refs['drive_ref'])
    pts, first = [], None
    for rpm in refs['drive_speeds_rpm']:
        corner = dict(speed_rpm=float(rpm), supply_v=float(volts), ambient_c=float(amb),
                      load_torque_nm=fixed.get('load_torque_nm', 0.0))
        try:
            r = run(design, der, fixed, corner, None)
        except Exception as e:                       # noqa: BLE001 - a speed the model cannot hold stays a point
            r = dict(ok=False, error='%s: %s' % (type(e).__name__, e))
        if not r.get('ok'):
            pts.append(dict(rpm=rpm, torque=0.0, why=r.get('error') or 'refused', r=None))
            continue
        first = first or r
        pts.append(dict(rpm=rpm, torque=float(r.get('usable_torque_nm') or 0.0), r=r,
                        why='; '.join(str(x) for x in r.get('limits') or [])))
    if first is None:
        return None, None, 'the drive simulation refused every speed: %s' % pts[0]['why']
    curve = [(p['rpm'] * RPM, p['torque']) for p in pts]
    i_cap = fixed.get('driver_i_max_a')

    hold = None
    if refs['hold_ref']:                       # what the motor holds without turning: the kind's own model of it
        hold = _fn(refs['hold_ref'])(manager, row['name'], volts, patch, refs['hold_phases_on'] or 1)
        if not hold.get('ok'):
            hold = dict(refusal=hold.get('refusal'))

    def ask(torque, w):
        if w == 0:
            cont = (hold or {}).get('hold_torque_worst_nm')
            within = None if torque is None or cont is None else torque <= cont * (1 + 1e-9)
            return dict(torque_nm=torque, speed_rad_s=0.0, current_a_peak=hold.get('current_a') if within else None,
                        driver_ok=True if within else None, speed_reachable_rad_s=0.0 if within else None,
                        heat_limited_torque_nm=cont,
                        heat_note='held at rest, worst rotor angle (%s)' % refs['hold_ref'] if cont is not None else
                        'no model of this kind at rest' if hold is None else 'at rest: %s' % hold.get('refusal'))
        if w is not None and 0 < w < curve[0][0] * (1 - 1e-9) and (hold or {}).get('hold_torque_worst_nm') is not None:
            # slower than the slowest simulated speed: no simulation there. Taken as no better than at rest at the
            # worst rotor angle (turning slowly shares the heat between the phases, so this is the low side), and
            # no better than the slowest simulated point
            cont = min(hold['hold_torque_worst_nm'], curve[0][1])
            within = None if torque is None else torque <= cont * (1 + 1e-9)
            return dict(torque_nm=torque, speed_rad_s=w, current_a_peak=hold.get('current_a') if within else None,
                        driver_ok=True if within else None, speed_reachable_rad_s=w if within else None,
                        heat_limited_torque_nm=cont,
                        heat_note='below the slowest simulated speed (%.4g rad/s): taken as what is held at rest at '
                                  'the worst rotor angle, the low side' % curve[0][0])
        inside = w is not None and curve[0][0] * (1 - 1e-9) <= w <= curve[-1][0] * (1 + 1e-9)
        cont = _interp(curve, w) if inside else None
        note = 'the drive simulation\'s continuous curve (hot spot at its limit); peaks are not modelled'
        if w is None:
            note = 'no speed stated: the drive simulation answers at a speed'
        elif not inside:
            note = 'outside the simulated speeds (%.4g to %.4g rad/s): not modelled here' % (curve[0][0], curve[-1][0])
        within = None if torque is None or cont is None else torque <= cont * (1 + 1e-9)
        near = min(pts, key=lambda p: abs(p['rpm'] * RPM - (w or 0.0)))
        return dict(torque_nm=torque, speed_rad_s=w,
                    current_a_peak=(near['r'] or {}).get('i_peak_a') if within else None,
                    driver_ok=True if within else None,
                    speed_reachable_rad_s=_reach(curve, torque) if within else None,
                    heat_limited_torque_nm=cont, heat_note=note)

    mag = design.get('magnet')
    mprops = S.magnet_props(manager, mag)[0] if mag else None
    card = der.get('card') or {}
    mass = first.get('mass_kg') or card.get('mass_kg') or der.get('mass_kg')
    out = dict(
        model=refs['drive_ref'], status='ok' if any(p['torque'] > 0 for p in pts) else 'unknown',
        dims=dict(outer_d_mm=der.get('case_od_mm'), bore_d_mm=None, active_length_mm=None,
                  length_over_end_turns_mm=first.get('body_length_mm') or der.get('body_length_mm') or card.get(
                      'body_length_mm'),
                  end_turn_basis='the campaign\'s derived case'),
        masses=dict(active_kg=mass, magnet_kg=None if mag else 0.0, copper_kg=None, stator_steel_kg=None,
                    rotor_steel_kg=None, basis='the campaign\'s derived values; what is None it does not report'),
        rotor_inertia_kg_m2=_inertia(first),
        materials=dict(magnet=mag, conductor=None, stator=design.get('steel'), former=design.get('former'),
                       potting=design.get('potting'), reference_only=bool(mprops and mprops.get('reference_only')),
                       magnet_grade_stated=None),
        winding=dict(turns_per_coil=(der.get('winding') or {}).get('turns') or first.get('turns_per_coil'), coils=None,
                     pole_pairs=None, phases=fixed.get('driver_phases'), copper_share=None, r_ph_20c_ohm=None,
                     l_ph_h=None, kt_nm_a_peak=None, wire_awg=design.get('wire_awg') or fixed.get('wire_awg'),
                     basis='the campaign\'s winding fit'),
        limits=dict(driver_i_max_a_peak=i_cap, rated_speed_rad_s=max(curve, key=lambda c: c[0] * c[1])[0],
                    no_load_speed_rad_s=None, voltage_peak_v=volts, demag_margin=(first.get('demag') or {}).get('margin'),
                    demag_area_share=None, winding_limit_c=limit_c,
                    simulated_from_rad_s=curve[0][0], simulated_to_rad_s=curve[-1][0],
                    rated_speed_basis='the simulated speed of most shaft power'),
        curve=[dict(speed_rad_s=p['rpm'] * RPM, continuous_torque_nm=p['torque'],
                    limited_by=p['why'] or 'winding hot spot / driver cap',
                    current_a_peak=(p['r'] or {}).get('i_peak_a'), heat_w=(p['r'] or {}).get('copper_loss_w'),
                    efficiency=None, peak_torque_nm=None, hot_spot_c=(p['r'] or {}).get('hot_spot_c'),
                    i_ref_a=(p['r'] or {}).get('i_ref_a'),
                    gang=((p['r'] or {}).get('hot_spot') or {}).get('gang')) for p in pts],
        gaps=['heat path is the campaign\'s, not a drive unit case and cooling', 'peak torque (continuous rating only)',
              'speeds between and outside the simulated ones (interpolated between, not modelled outside)',
              'no-load speed', 'rotor inertia and part masses'],
        basis='SIMULATED: %s at %d speeds, %g V, %g C ambient; source of the design: %s' % (
            refs['drive_ref'], len(pts), volts, amb, camp.get('source', 'not stated')),
        conditions_own=dict(heat_path='own model', limit_c=limit_c, ambient_c=amb, bus_v=volts,
                            cooling='h %s W/m2K (campaign fixed)' % fixed.get('h_w_m2k'),
                            case_d_mm=der.get('case_od_mm'), case_l_mm=None, family=fixed.get('family')))
    if hold is not None:
        out['hold'] = hold
    return json.loads(json.dumps(out, default=float)), ask, None
