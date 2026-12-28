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
    w = w_out * ratio if w_out is not None else ctx['rated_rad_s']
    t, g = t_out / ratio, None
    for _ in range(4):
        g = S._gear_check(ctx['manager'], ctx['stages'], t, w, GEAR_MATERIAL, LUBRICANT)
        if g['status'] != 'ok':
            return dict(torque=None, speed=w, gears=g, assumed_speed=w_out is None)
        t = t_out / ratio / g['efficiency']
    return dict(torque=t, speed=None if w_out is None else w, gears=g, assumed_speed=w_out is None)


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
        if p.get('seconds'):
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
    out = [_item(k, u, have.get(k), want.get(k), _at_most) for k, u in (('diameter_mm', 'mm'), ('length_mm', 'mm'),
                                                                        ('mass_g', 'g'))]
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


def drive_couplings(manager=None, unit='', request='', motor_design='', detail='', **_):
    """analysis motors-drive-couplings"""
    from motors import drive_interconnect_seed as D
    from motors.custom import motor_engine as ME
    from motors.custom.spm_thermal import thermal_card
    unit = unit or 'mdu-yh-jm1'
    card = S.drive_unit_card(manager, unit, motor_design)
    if not card.get('ok'):
        return dict(ok=False, refusal=card.get('refusal'))
    U = S.named(manager, 'MechanicalDriveUnitDefinition', unit)
    request = request or U.get('request_ref')
    R = S.named(manager, 'MechanicalDriveRequest', request) if request else None
    if R is None:
        return dict(ok=False, refusal='no MechanicalDriveRequest %r' % request)
    stages, sensing, _why = S.unit_parts(manager, U)
    C, _own, why = ME.unit_conditions(manager, unit, S._j(R.get('supply_json')).get('bus_v'), R.get('cooling'))
    if why:
        return dict(ok=False, refusal=why)
    motor, ask, why = ME.open_motor(manager, card['motor']['design'], C, detail=detail or 'card')
    if why:
        return dict(ok=False, refusal=why)
    ctx = dict(manager=manager, unit=U, request=R, card=card, stages=stages, sensing=sensing,
               limits=S._j(R.get('limits_json')), position=S._j(R.get('position_json')),
               motor=motor,
               rated_rad_s=motor['limits']['rated_speed_rad_s'], thermal=thermal_card(manager, unit, motor_design))
    ctx['points'] = [(p, _motor_side(ctx, p)) for p in S._j(R['duty_json'])]
    for _p, m in ctx['points']:
        m['ask'] = ask(m['torque'], m['speed'])
    kinds = {k['name']: k for k in _rows(manager, 'MechanicalDriveInterconnectKind', D.SEED_INTERCONNECT_KINDS)}
    out = []
    for r in sorted((r for r in _rows(manager, 'MechanicalDriveInterconnect', D.SEED_INTERCONNECTS)
                     if r['unit_ref'] == unit), key=lambda r: r['name']):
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
                status=_worst([r['status'] for r in out]), interconnects=out,
                material=dict(policy=R['material_policy'], magnet=motor['materials']['magnet'], reference_only=ref_only,
                              status='not-met' if ref_only and R['material_policy'] == 'abundant-only' else 'ok'),
                basis='MODEL. Engines: motors-spm-card, motors-drive-unit-thermal, gears.custom.gear_strength (%s, %s), '
                      'vernier span rule' % (GEAR_MATERIAL, LUBRICANT))
