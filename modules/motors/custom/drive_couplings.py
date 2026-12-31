"""
@module motors.custom.drive_couplings

Arc mdg (mdg-0): evaluate the interconnects of one mechanical drive unit against a request. Each engine (motor, gear strength, encoder span) is asked on its own; what one gives the other is compared HERE and nowhere else.
The motor answers through motors.custom.motor_engine, so any family it holds can stand here.
Every interconnect is returned with a status:
  ok       every value that crosses it is known and fits
  not-met  a known value does not fit
  unknown  nothing known fails, but a value is missing or the coupling is not modelled (said in why)

@consumers motors.drive_interconnect_seed (analysis motors-drive-couplings)
"""
from motors.custom import spm_radial as S

GEAR_MATERIAL, LUBRICANT = 'grb-medium-carbon-steel-proxy', 'grb-lube-50cp'


def _item(quantity, unit, given, needed, fits, **extra):
    return dict(quantity=quantity, unit=unit, given=given, needed=needed,
                status='unknown' if given is None or needed is None else 'ok' if fits(given, needed) else 'not-met', **extra)


def _at_least(g, n):
    return g >= n * (1 - 1e-9)


def _at_most(g, n):
    return g <= n * (1 + 1e-9)


def _motor_side(ctx, point):
    """motor torque and speed for one output point, tooth loss included; gear check at that point"""
    ratio, t_out, w_out = ctx['card']['ratio'], point.get('output_torque_nm'), point.get('output_speed_rad_s')
    if t_out is None:
        return dict(torque=None, speed=None, gears=None, assumed_speed=False)
    at_rest = w_out == 0
    # at rest the teeth are checked as if turning at the motor's rated speed: tooth friction then helps the motor
    # hold, so charging it the loss of turning asks more of it than holding does
    w = w_out * ratio if w_out else ctx['rated_rad_s']
    t, g = t_out / ratio, None
    for _ in range(4):
        g = S._gear_check(ctx['manager'], ctx['stages'], t, w, GEAR_MATERIAL, LUBRICANT)
        if g['status'] != 'ok':
            return dict(torque=None, speed=0.0 if at_rest else w, gears=g, assumed_speed=w_out is None)
        t = t_out / ratio / g['efficiency']
    return dict(torque=t, speed=None if w_out is None else 0.0 if at_rest else w, gears=g, assumed_speed=w_out is None)


def shaft_torque(ctx):
    out = []
    for p, m in ctx['points']:
        g = m['gears'] or {}
        out.append(_item('bending margin at %s' % p['point'], '1', g.get('min_bending_margin'),
                         ctx['limits'].get('min_bending_margin'), _at_least, motor_torque_nm=m['torque'],
                         note='rated at the motor\'s rated speed: this point states none' if m['assumed_speed'] else ''))
    return out


def shaft_sensor(ctx):
    w = [m['speed'] for _p, m in ctx['points'] if m['speed'] is not None]
    return [_item('sensor speed limit', 'rad/s', ctx['sensing'].get('max_speed_rad_s'), max(w) if w else None, _at_least)]


def ratio_span(ctx):
    span = (ctx['card'].get('encoder_span') or {}).get('output_turns')
    return [_item('absolute range at the output', 'turns', span, ctx['position'].get('absolute_output_turns'), _at_least)]


def heat(ctx):
    out = []
    for p, m in ctx['points']:
        if p.get('seconds') and 'short_run' not in ctx['thermal']:
            # no short-run heat model for this motor: a torque it holds continuously it holds for the seconds too
            if m['assumed_speed']:                    # no speed stated: the most the motor holds at any speed
                top = max(ctx['motor']['curve'], key=lambda c: c['continuous_torque_nm'] or 0.0)
                held = [c['speed_rad_s'] for c in ctx['motor']['curve'] if m['torque'] is not None and
                        (c['continuous_torque_nm'] or 0.0) >= m['torque'] * (1 - 1e-9)]
                have = top['continuous_torque_nm']
                note = 'this point states no speed: the most the motor holds continuously at any speed%s' % (
                    ' (it holds this torque up to %.4g rad/s at the motor)' % max(held) if held else '')
            else:
                have, note = m['ask']['heat_limited_torque_nm'], m['ask']['heat_note']
            i = _item('continuous motor torque at %s' % p['point'], 'N m', have, m['torque'], _at_least,
                      note='held continuously, so for %g s too; %s' % (p['seconds'], note))
            if i['status'] == 'not-met':             # under the continuous rating is not a failed short run
                i.update(status='unknown', why='needs %.4g N m for %g s, the continuous rating is %.4g N m and '
                                               'this motor has no short-time rating yet' % (
                                                   m['torque'], p['seconds'], have))
            out.append(i)
        elif p.get('seconds'):
            s = ctx['thermal'].get('short_run') or {}
            same = s.get('output_torque_nm') == p['output_torque_nm'] and s.get('seconds') == p['seconds']
            hot = ctx['thermal']['ambient_c'] + s['case_rise_max_k'] + s['winding_over_case_k'] if same else None
            i = _item('winding temperature at %s' % p['point'], 'C', hot, ctx['thermal'].get('limit_c'), _at_most,
                      note='no heat lost to air; copper at its 20 C resistance, ideal gearing')
            if i['status'] == 'not-met':              # a figure that ignores all cooling cannot fail a unit
                i.update(status='unknown', why='%.4g C with no heat lost to air is over the %.4g C limit: too coarse to '
                                               'judge' % (hot, i['needed']))
            out.append(i)
        else:
            out.append(_item('continuous motor torque at %s' % p['point'], 'N m', m['ask']['heat_limited_torque_nm'],
                             m['torque'], _at_least, note=m['ask']['heat_note']))
    return out


def envelope(ctx):
    have, want = S._j(ctx['unit'].get('envelope_json')), S._j(ctx['request'].get('envelope_json'))
    M = S.named(ctx['manager'], 'MechanicalDriveMounting', want.get('mounting')) if want.get('mounting') else None
    binds = S._j(M['binds_json']) if M else {}
    out = []
    for k, u in (('diameter_mm', 'mm'), ('length_mm', 'mm'), ('mass_g', 'g')):
        i = _item(k, u, have.get(k), want.get(k), _at_most)
        b = binds.get(k, 'limit')
        if b != 'limit':                              # the mounting says this value does not limit the unit
            why = '%s at %s: %s' % (b, M['name'], (binds.get('why') or {}).get(k, ''))
            i.update(status='ok' if b == 'not a limit' else 'unknown', note=why,
                     **({} if b == 'not a limit' else {'why': why}))
        out.append(i)
    return out + [_item('rotor inside the case', 'mm', ctx['motor']['dims']['outer_d_mm'], S._j(ctx['unit'].get('thermal_json')).get(
        'case_d_mm'), _at_most)]


def electrical(ctx):
    out = []
    for p, m in ctx['points']:
        out.append(_item('driver current at %s' % p['point'], 'A peak', ctx['motor']['limits']['driver_i_max_a_peak'],
                         m['ask']['current_a_peak'], _at_least))
        out.append(_item('motor speed at %s' % p['point'], 'rad/s', m['ask']['speed_reachable_rad_s'], m['speed'],
                         _at_least))
    return out


#: the names a MechanicalDriveInterconnectKind row may give in `rule`
RULES = {'shaft-torque': shaft_torque, 'shaft-sensor': shaft_sensor, 'ratio-span': ratio_span, 'heat': heat,
         'envelope': envelope, 'electrical': electrical}


def _worst(states):
    return next((s for s in ('not-met', 'unknown') if s in states), 'ok')


def _rows(manager, cls, seeds):
    t = (getattr(manager, 'objectTables', {}) or {}).get(cls, {}) if manager is not None else {}
    return [S.named(manager, cls, getattr(r, 'name', '')) for r in (t or {}).values()] or [dict(r) for r in seeds]


def unit_frame(manager, U):
    """(what a unit's gearbox and sensing give whatever its motor is: stages, ratio, absolute range; None) or
    (None, why)"""
    raw, sensing, why = S.unit_parts(manager, U)
    if why:
        return None, why
    stages = [S._stage(s) for s in raw]
    if not all(s.get('buildable') and s['planet_teeth_ok'] and s['neighbour_ok'] for s in stages):
        return None, 'a stage cannot be built'
    ratio = 1.0
    for s in stages:
        ratio *= s['ratio']
    span = None
    if sensing.get('vernier_teeth'):
        from mech_encoders.custom.encoder import span as _span   # za on the motor shaft, zb beside it
        span = _span(sensing['vernier_teeth'], ratio)
    return dict(raw=raw, sensing=sensing, ratio=round(ratio, 6), encoder_span=span), None


def drive_couplings(manager=None, unit='', request='', motor_design='', detail='', **_):
    """analysis motors-drive-couplings"""
    from motors.custom import motor_engine as ME
    unit = unit or 'mdu-yh-jm1'
    U = S.named(manager, 'MechanicalDriveUnitDefinition', unit)
    if U is None:
        return dict(ok=False, refusal='no MechanicalDriveUnitDefinition %r' % unit)
    request = request or U.get('request_ref')
    R = S.named(manager, 'MechanicalDriveRequest', request) if request else None
    if R is None:
        return dict(ok=False, refusal='no MechanicalDriveRequest %r' % request)
    bus = S._j(R.get('supply_json')).get('bus_v') or S._j(U.get('electronics_json')).get('supply_v')
    C, _own, why = ME.unit_conditions(manager, unit, bus, R.get('cooling'))
    if why:
        return dict(ok=False, refusal=why)
    design = motor_design or U['motor_design_ref']
    n = int(U.get('motor_count') or 1)
    motor, ask, why = ME.open_gang(manager, design, C, n, U.get('motor_gang_cooling') or '',
                                   U.get('motor_gang_gap_mm'),
                                   detail=detail or S._j(U.get('electronics_json')).get('motor_detail') or 'card')
    if why:
        return dict(ok=False, refusal=why)
    return evaluate(manager, U, R, motor, ask, motor_design=motor_design)


def evaluate(manager, U, R, motor, ask, interconnects=None, motor_design=''):
    """the interconnects of one unit (a row as a dict, saved or not) against one request, its motor already opened"""
    from motors import drive_interconnect_seed as D
    unit, request = U['name'], R['name']
    frame, why = unit_frame(manager, U)
    if why:
        return dict(ok=False, refusal=why)
    card = dict(frame, motor=dict(design=motor['design']))
    stages, sensing = frame['raw'], frame['sensing']
    if motor['conditions'].get('heat_path') == 'own model':       # the motor's own model holds its heat path
        thermal = dict(limit_c=motor['conditions'].get('limit_c'), ambient_c=motor['conditions'].get('ambient_c'))
    else:
        from motors.custom.spm_thermal import thermal_card
        thermal = thermal_card(manager, unit, motor_design)
    ctx = dict(manager=manager, unit=U, request=R, card=card, stages=stages, sensing=sensing,
               limits=S._j(R.get('limits_json')), position=S._j(R.get('position_json')),
               motor=motor, ask=ask,
               rated_rad_s=motor['limits']['rated_speed_rad_s'], thermal=thermal)
    ctx['points'] = [(p, _motor_side(ctx, p)) for p in S._j(R['duty_json'])]
    own = 'short_run' not in thermal
    for _p, m in ctx['points']:
        w = m['speed']
        if w is None and own and m['torque'] is not None:      # no speed stated: the fastest the motor holds it at
            held = [c['speed_rad_s'] for c in motor['curve'] if (c['continuous_torque_nm'] or 0.0) >= m['torque'] * (
                1 - 1e-9)]
            w = max(held) if held else None
        m['ask'] = ask(m['torque'], w)
    kinds = {k['name']: k for k in _rows(manager, 'MechanicalDriveInterconnectKind', D.SEED_INTERCONNECT_KINDS)}
    out = []
    mine = interconnects if interconnects is not None else [
        r for r in _rows(manager, 'MechanicalDriveInterconnect', D.SEED_INTERCONNECTS) if r['unit_ref'] == unit]
    for r in sorted(mine, key=lambda r: r['name']):
        k = kinds.get(r['kind_ref'])
        row = dict(interconnect=r['name'], kind=r['kind_ref'], arrangement=r['arrangement'])
        if k is None or (k['rule'] and k['rule'] not in RULES):
            out.append(dict(row, status='unknown', why='no kind row %r' % r['kind_ref'] if k is None else
                            'no rule %r' % k['rule'], items=[]))
            continue
        items = RULES[k['rule']](ctx) if k['rule'] else []
        st = _worst([i['status'] for i in items]) if items else 'unknown'
        why = ['%s: %s' % (i['quantity'], i.get('why') or 'missing ' + ' and '.join(q for q in ('given', 'needed') if i[q] is None)
                           if i['status'] == 'unknown' else 'gives %.4g, needs %.4g %s' % (i['given'], i['needed'],
                                                                                        i['unit']))
               for i in items if i['status'] != 'ok'] or ([] if items else ['not modelled'])
        out.append(dict(row, side_a=k['side_a'], side_b=k['side_b'], status=st, why='; '.join(why), items=items,
                        not_modelled=S._j(k['not_modelled_json'])))
    if not out:
        return dict(ok=False, refusal='%r has no MechanicalDriveInterconnect rows' % unit)
    ref_only = motor['materials']['reference_only']
    return dict(ok=True, unit=unit, request=request, motor=card['motor']['design'],
                **({'gang': motor['gang']} if motor.get('gang') else {}),
                status=_worst([r['status'] for r in out]), interconnects=out,
                material=dict(policy=R['material_policy'], magnet=motor['materials']['magnet'], reference_only=ref_only,
                              status='not-met' if ref_only and R['material_policy'] == 'abundant-only' else 'ok'),
                basis='MODEL. Engines: motors-spm-card, motors-drive-unit-thermal, gears.custom.gear_strength (%s, %s), '
                      'vernier span rule' % (GEAR_MATERIAL, LUBRICANT))
