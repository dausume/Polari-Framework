"""
@module motors.custom.motor_engine_fit

Arc mdg (Dustin 2026-12-28: "in the end what we are going to want is Mechanical Drivers made from our own custom
motors"): which of our own motor designs could drive a request, and through what gear ratio. The first question of a
drive unit built around one of our motors, asked before any gearbox is drawn.

For each design (opened in the motor engine, so any joined kind) and each CONTINUOUS duty point (torque T at speed w
at the output):
    through an ideal reduction n the motor turns at w n and must give T / n. Along the motor's continuous curve that
    holds where  torque(w n) x n >= T,  which is  motor shaft power at that speed >= T w.
    power margin = the most shaft power on the curve / (T w), at ratio  n = that speed / w
    ratio window = every n where the curve still covers the point
Gear loss is NOT taken off (an ideal reduction): a margin near 1 does not survive real teeth. Timed (peak) points are
listed as not modelled for the card-joined kinds. Size and mass are the motor alone against the request's envelope,
which has to hold the gearbox and encoder too.

Every design is kept with its status: fits | short (margin under 1) | unknown | refused.

@consumers motors.drive_interconnect_seed (analysis motors-own-motor-for-request)
"""
from polariNoCode.analysis_calls import read_only


def designs_for(manager, topologies=(), names=()):
    """our design rows of the kinds joined through their own card"""
    from motors.custom import motor_engine as ME, motor_engine_card as MC
    gens = {t: g for t, g in ME.generators(manager).items() if g['status'] == 'built'
            and g['model_ref'] == 'motors.custom.motor_engine_card:open_motor'}
    t = (getattr(manager, 'objectTables', None) or {}).get('MotorDesignDefinition') if manager is not None else None
    rows = [dict(name=getattr(r, 'name', ''), topology=getattr(r, 'topology', '')) for r in (
        t or MC._seed_tables().get('MotorDesignDefinition', {})).values()]
    return sorted((r for r in rows if r['topology'] in gens and (not topologies or r['topology'] in topologies)
                   and (not names or r['name'] in names)), key=lambda r: (r['topology'], r['name']))


def _point(curve, p):
    """one continuous duty point against a motor curve [(speed, torque)]"""
    T, w = p.get('output_torque_nm'), p.get('output_speed_rad_s')
    if T is None or w is None or not w:
        return dict(point=p.get('point'), status='unknown', why='the point states no torque or no speed')
    need = T * w
    best = max(curve, key=lambda c: c[0] * c[1], default=None)
    if best is None or best[0] * best[1] <= 0:
        return dict(point=p.get('point'), status='unknown', why='the motor curve gives no shaft power', need_w=need)
    ok = [c[0] / w for c in curve if c[0] > 0 and c[0] * c[1] >= need]
    return dict(point=p.get('point'), need_w=need, motor_best_w=best[0] * best[1], power_margin=best[0] * best[1] / need,
                ratio_at_best=best[0] / w, motor_speed_at_best_rad_s=best[0], motor_torque_at_best_nm=best[1],
                ratio_window=[min(ok), max(ok)] if ok else None,
                status='fits' if ok else 'short')


@read_only
def motor_for_request(manager=None, request='', designs='', topologies='', bus_v='', detail='', **_):
    """analysis motors-own-motor-for-request"""
    from motors.custom import motor_engine as ME, motor_engine_card as MC, spm_radial as S
    R = S.named(manager, 'MechanicalDriveRequest', request or 'mdr-openarm-wrist-joint')
    if R is None:
        return dict(ok=False, refusal='no MechanicalDriveRequest %r' % request)
    volts = float(bus_v) if bus_v not in ('', None) else S._j(R.get('supply_json')).get('bus_v')
    env = S._j(R.get('envelope_json'))
    duty = S._j(R['duty_json'])
    cont = [p for p in duty if p.get('seconds') is None]
    timed = [p.get('point') for p in duty if p.get('seconds') is not None]
    rows = []
    for d in designs_for(manager, [t.strip() for t in (topologies or '').split(',') if t.strip()],
                         [n.strip() for n in (designs or '').split(',') if n.strip()]):
        try:
            m, _ask, why = ME.open_motor(manager, d['name'], MC.own_conditions(volts), None, detail or 'card')
        except Exception as e:                       # noqa: BLE001 - a design its model cannot solve stays a row
            m, why = None, '%s: %s' % (type(e).__name__, e)
        if why:
            rows.append(dict(design=d['name'], topology=d['topology'], status='refused', why=why, power_margin=None))
            continue
        curve = [(c['speed_rad_s'], c['continuous_torque_nm']) for c in m['curve']]
        pts = [_point(curve, p) for p in cont]
        margins = [p['power_margin'] for p in pts if p.get('power_margin') is not None]
        st = 'unknown' if not pts or any(p['status'] == 'unknown' for p in pts) else \
            'short' if any(p['status'] == 'short' for p in pts) else 'fits'
        size = {k: dict(motor=g, envelope=env.get(e), inside=None if g is None or env.get(e) is None else g <= env[e])
                for k, g, e in (('diameter_mm', m['dims']['outer_d_mm'], 'diameter_mm'),
                                ('length_mm', m['dims']['length_over_end_turns_mm'], 'length_mm'),
                                ('mass_g', None if m['masses']['active_kg'] is None else m['masses']['active_kg'] * 1e3,
                                 'mass_g'))}
        rows.append(dict(design=d['name'], topology=d['topology'], status=st, power_margin=min(margins) if margins
                         else None, points=pts, size=size, materials=m['materials'],
                         winding_limit_c=m['limits'].get('winding_limit_c'),
                         curve_ends_rad_s=curve[-1][0] if curve else None,
                         curve_end_is='the last simulated speed' if m['detail'] == 'drive' else
                         'the card\'s validity edge' if m['limits'].get('no_load_speed_rad_s') is None
                         else 'the no-load speed', model=m['model'], detail=m['detail']))
    rows.sort(key=lambda r: -(r['power_margin'] or -1.0))
    counts = {}
    for r in rows:
        counts[r['status']] = counts.get(r['status'], 0) + 1
    return dict(ok=True, request=R['name'], detail=detail or 'card', bus_v=volts, envelope=env, n=len(rows), counts=counts, rows=rows,
                peak_points_not_modelled=timed,
                basis='MODEL. Ideal reduction (no gear loss); the motor alone against the envelope; each motor on its '
                      'own heat path and winding limit; curves end where the card says.')
