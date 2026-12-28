"""
@module mech_encoders.custom.encoder

Arc mdg (mdg-3). Position sensing of a mechanical drive, checked against a need and SIZED for one, native to Polari.
Nothing here knows about a motor or a gearbox: the ratio, the speed, the pole pairs and any stray field arrive as
numbers over the interconnects.

span        two single-turn angle sensors on a tooth pair (za on the sensed shaft, zb beside it): the pair of readings
            repeats every zb / gcd(za, zb) turns of the shaft. Through a reduction of ratio i that is span / i turns
            of the output.
decode      the turn count is read from b - a za / zb, which takes one of zb / gcd values spaced gcd / zb of a turn of
            the second gear apart. It is read wrong once the error of that difference passes half a step:
              allowed = 180 gcd / zb degrees;  error = e_b + lash + e_a za / zb
            (e_a, e_b the two sensors' angle errors, lash the tooth pair's backlash seen at the second gear).
resolution  a sensor of N counts a turn on the shaft resolves 360 / N there and 360 / (N i) at the output.
timing      a reading that is tau old is omega tau behind; for commutation that is p omega tau electrical.
field       a disc magnet magnetised across its diameter, read on the axis by a sensor that takes the DIRECTION of the
            in-plane field at one point. On the axis, z from the magnet's centre, R its radius, t its thickness:
              B = (Br / 4) [ (z + t/2) / sqrt(R^2 + (z + t/2)^2) - (z - t/2) / sqrt(R^2 + (z - t/2)^2) ]
            (surface-charge model of a uniformly magnetised cylinder). Off the axis the same charges are summed
            around the rim. A sensor a distance e off the turning axis reads an angle that wanders over the turn;
            a stray in-plane field Bs turns the reading by at most asin(Bs / B).
            Checked once against magpylib 5.1.1 (BSD-2-Clause): equal to 13 digits at four points on and off the
            axis; the selftest holds those values.

A sensor's own figures (counts, angle error, delay, field window) are only ever what the row's source states or what the
caller gives: none is assumed. Left out, named in every answer: temperature drift of the magnet, tilt, a sensor that
reads something other than the in-plane direction at one point, tooth-pair eccentricity, noise.

@consumers mech_encoders.mech_encoders_seed (analyses mech-encoder-check / mech-encoder-size), motors.custom.spm_radial
"""
import json
import math

SPACE = 'mes-vernier-small'
GAPS = ['temperature drift of the magnet', 'tilt of magnet or sensor', 'a sensor that reads something other than the '
        'direction of the in-plane field at one point', 'eccentricity of the tooth pair', 'sensor noise']
FIELDS = ('status', 'sensing', 'need', 'span', 'decode', 'resolution', 'timing', 'field', 'items', 'gaps', 'basis')
#: what a caller may state over a row's sensing_json, each a number
SENSING_NUMBERS = ('counts_per_turn', 'sensor_error_deg', 'pair_backlash_deg', 'delay_s', 'sample_hz',
                   'max_speed_rad_s', 'magnet_d_mm', 'magnet_t_mm', 'air_gap_mm', 'remanence_t', 'sensor_offset_mm',
                   'field_min_t', 'field_max_t')


def _j(v):
    return json.loads(v) if isinstance(v, str) and v else (v or {})


def row(manager, cls, name):
    """a row as a dict: the live one, else the seed"""
    for r in ((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values() if manager is not None else ():
        if getattr(r, 'name', None) == name:
            return {k: getattr(r, k) for k in dir(r) if not k.startswith('_') and not callable(getattr(r, k))}
    from mech_encoders import mech_encoders_seed as S
    return next((dict(r) for r in S.SEEDS.get(cls, ()) if r['name'] == name), None)


# ---------------------------------------------------------------- the relations

def span(teeth, ratio=None):
    """absolute range of a tooth pair [za on the sensed shaft, zb beside it]"""
    za, zb = teeth
    turns = zb / math.gcd(za, zb)
    return dict(motor_turns=turns, output_turns=round(turns / ratio, 4) if ratio else None,
                basis='two single-turn encoders on a %d / %d tooth pair: their phase difference repeats every %g '
                      'motor turns (gcd rule)' % (za, zb, turns))


def decode(teeth, sensor_error_deg=None, pair_backlash_deg=None):
    """how much angle error the turn count survives, and the margin if the errors are known"""
    za, zb = teeth
    g = math.gcd(za, zb)
    allowed = 180.0 * g / zb
    err = None if sensor_error_deg is None or pair_backlash_deg is None else \
        sensor_error_deg * (1.0 + za / zb) + pair_backlash_deg
    return dict(step_deg=2.0 * allowed, allowed_error_deg=allowed, error_deg=err,
                margin=None if err is None else (allowed / err if err > 0 else None),
                basis='turn count from b - a %d/%d, steps of %.4g deg at the second gear; wrong past half a step. '
                      'error = sensor error x (1 + %d/%d) + pair backlash%s' % (
                          za, zb, 2.0 * allowed, za, zb,
                          '' if err is not None else ' (not both given: margin unknown)'))


def resolution(counts_per_turn=None, ratio=None):
    if not counts_per_turn:
        return dict(counts_per_turn=None, motor_step_deg=None, output_step_deg=None,
                    basis='counts per turn not stated by the source and not given')
    step = 360.0 / counts_per_turn
    return dict(counts_per_turn=counts_per_turn, motor_step_deg=step, output_step_deg=step / ratio if ratio else None,
                bits=math.log2(counts_per_turn), basis='360 / counts on the sensed shaft, / ratio at the output')


def timing(speed_rad_s=None, delay_s=None, sample_hz=None, pole_pairs=None):
    w = speed_rad_s
    lag = None if w is None or delay_s is None else math.degrees(w * delay_s)
    return dict(lag_deg=lag, electrical_lag_deg=None if lag is None or not pole_pairs else lag * pole_pairs,
                turn_per_sample_deg=None if w is None or not sample_hz else math.degrees(w / sample_hz),
                basis='a reading delay_s old is speed x delay behind (x pole pairs for commutation); between samples '
                      'the shaft turns speed / sample rate' + ('' if lag is not None else
                                                              ' (speed or delay not given: lag unknown)'))


def disc_field(remanence_t, d_mm, t_mm, point_mm, n=720):
    """B (T) of a disc magnetised along +x, at (x, y, z) mm from its centre, z along its axis: (Bx, By, Bz)"""
    r, (x, y, z) = d_mm / 2.0, point_mm
    if x == 0 and y == 0:
        f = lambda u: u / math.hypot(r, u)  # noqa: E731
        return -remanence_t / 4.0 * (f(z + t_mm / 2.0) - f(z - t_mm / 2.0)), 0.0, 0.0
    import numpy as np
    phi = np.arange(n) * 2.0 * np.pi / n
    c, s = np.cos(phi), np.sin(phi)
    dx, dy = x - r * c, y - r * s
    rho2 = dx * dx + dy * dy
    a, b = z - t_mm / 2.0, z + t_mm / 2.0
    fu = lambda u: u / (rho2 * np.sqrt(rho2 + u * u))  # noqa: E731
    gu = lambda u: -1.0 / np.sqrt(rho2 + u * u)  # noqa: E731
    k = remanence_t * r / (4.0 * np.pi) * (2.0 * np.pi / n)
    w = fu(b) - fu(a)
    return float(k * np.sum(c * dx * w)), float(k * np.sum(c * dy * w)), float(k * np.sum(c * (gu(b) - gu(a))))


def runout_error_deg(d_mm, t_mm, air_gap_mm, offset_mm, steps=72):
    """peak wander of the read angle over a turn, sensor offset_mm off the turning axis (its mean, a fixed zero
    offset, is taken out)"""
    z, errs = t_mm / 2.0 + air_gap_mm, []
    for i in range(steps):
        th = 2.0 * math.pi * i / steps
        # the sensor's place seen from the turning magnet, then the field turned back to the bench
        bx, by, _bz = disc_field(1.0, d_mm, t_mm, (offset_mm * math.cos(-th), offset_mm * math.sin(-th), z))
        read = math.atan2(bx * math.sin(th) + by * math.cos(th), bx * math.cos(th) - by * math.sin(th))
        e = read - th - math.pi
        errs.append(math.degrees(math.atan2(math.sin(e), math.cos(e))))
    mean = sum(errs) / len(errs)
    return max(abs(e - mean) for e in errs)


def field(s, stray_field_t=None):
    """the magnet's field at the sensor and the angle errors that come from it"""
    d, t, gap = s.get('magnet_d_mm'), s.get('magnet_t_mm'), s.get('air_gap_mm')
    if not d or not t:
        return dict(field_per_remanence=None, field_t=None, runout_error_deg=None, stray_error_deg=None,
                    basis='magnet size not stated: field unknown')
    if gap is None:
        return dict(field_per_remanence=None, field_t=None, runout_error_deg=None, stray_error_deg=None,
                    magnet_d_mm=d, magnet_t_mm=t, basis='gap between magnet face and sensor not stated: field unknown')
    per = abs(disc_field(1.0, d, t, (0.0, 0.0, t / 2.0 + gap))[0])
    br, off = s.get('remanence_t'), s.get('sensor_offset_mm')
    b = per * br if br else None
    stray = None
    if stray_field_t is not None and b:
        stray = math.degrees(math.asin(stray_field_t / b)) if stray_field_t < b else 90.0
    return dict(magnet_d_mm=d, magnet_t_mm=t, air_gap_mm=gap, field_per_remanence=per, field_t=b,
                runout_error_deg=runout_error_deg(d, t, gap, off) if off else (0.0 if off == 0 else None),
                stray_error_deg=stray,
                basis='MODEL: uniformly magnetised disc, field on its axis %.4g of the remanence at %.3g mm from the '
                      'face%s%s' % (per, gap, '' if br else '; remanence not stated, so no field in tesla',
                                    '' if off is not None else '; sensor offset not given, so no wander'))


def _item(item, unit, have, need, ok):
    status = 'not-asked' if need is None else 'unknown' if have is None else 'met' if ok(have, need) else 'not-met'
    return dict(item=item, unit=unit, have=have, need=need, status=status)


_GE = lambda h, n: h >= n * (1 - 1e-9)  # noqa: E731
_LE = lambda h, n: h <= n * (1 + 1e-9)  # noqa: E731


def answer(sensing, need):
    """the common shape for one sensing set against one need.
    need: ratio, absolute_output_turns, output_resolution_deg, speed_rad_s, pole_pairs, electrical_lag_max_deg,
          decode_margin_min, stray_field_t, output_error_max_deg (all optional)"""
    s, ratio = dict(sensing), need.get('ratio')
    teeth = s.get('vernier_teeth')
    sp = span(teeth, ratio) if teeth else dict(motor_turns=1.0, output_turns=round(1.0 / ratio, 4) if ratio else None,
                                               basis='one single-turn sensor: absolute within one turn of its shaft')
    de = decode(teeth, s.get('sensor_error_deg'), s.get('pair_backlash_deg')) if teeth else None
    re_ = resolution(s.get('counts_per_turn'), ratio)
    ti = timing(need.get('speed_rad_s'), s.get('delay_s'), s.get('sample_hz'), need.get('pole_pairs'))
    fi = field(s, need.get('stray_field_t'))
    parts = [s.get('sensor_error_deg'), fi['runout_error_deg'], fi['stray_error_deg']]
    out_err = None if ratio is None or any(p is None for p in parts[:1]) else \
        sum(p for p in parts if p is not None) / ratio
    items = [
        _item('absolute range at the output', 'turns', sp['output_turns'], need.get('absolute_output_turns'), _GE),
        _item('turn-count margin', '1', de and de['margin'], need.get('decode_margin_min') if teeth else None, _GE),
        _item('resolution at the output', 'deg', re_['output_step_deg'], need.get('output_resolution_deg'), _LE),
        _item('angle error at the output from the sensor', 'deg', out_err, need.get('output_error_max_deg'), _LE),
        _item('commutation angle lag', 'deg electrical', ti['electrical_lag_deg'], need.get('electrical_lag_max_deg'),
              _LE),
        _item('sensor speed limit', 'rad/s', s.get('max_speed_rad_s'), need.get('speed_rad_s')
              if s.get('max_speed_rad_s') is not None or need.get('check_speed_limit') else None, _GE),
        _item('field at the sensor, low side', 'T', fi['field_t'], s.get('field_min_t'), _GE),
        _item('field at the sensor, high side', 'T', fi['field_t'], s.get('field_max_t'), _LE),
    ]
    asked = [i for i in items if i['status'] != 'not-asked']
    status = ('not-met' if any(i['status'] == 'not-met' for i in asked) else
              'unknown' if any(i['status'] == 'unknown' for i in asked) or not asked else 'ok')
    gaps = list(GAPS)
    if out_err is not None and (fi['runout_error_deg'] is None or fi['stray_error_deg'] is None):
        gaps.append('the output angle error counts the sensor error only where wander and stray field are unknown')
    if ratio:
        gaps.append('backlash and wind-up of the reduction between the sensed shaft and the output (the sensors do '
                    'not see them)')
    return dict(status=status, sensing=s, need=need, span=sp, decode=de, resolution=re_, timing=ti, field=fi,
                items=items, gaps=gaps,
                basis='MODEL. Exact counting relations for range, turn count and resolution; the field is a '
                      'uniformly magnetised disc. A sensor figure the source does not state is unknown, never assumed.')


# ---------------------------------------------------------------- sizing

def size(manager, ratio, absolute_output_turns, sensor_error_deg=None, pair_backlash_deg=None, counts_per_turn=None,
         output_resolution_deg=None, decode_margin_min=None, space=SPACE):
    """every tooth pair of the space against a range wanted at the output -> dict(ok, rows, counts)"""
    sp = row(manager, 'MechanicalEncoderSpace', space or SPACE)
    if sp is None:
        return dict(ok=False, refusal='no MechanicalEncoderSpace %r' % space)
    ranges, rules = _j(sp['ranges_json']), _j(sp['rules_json'])
    want = decode_margin_min if decode_margin_min is not None else rules['decode_margin_min']
    need_turns = absolute_output_turns * ratio
    rows = []
    for za in range(ranges['motor_side_teeth'][0], ranges['motor_side_teeth'][1] + 1):
        for dz in ranges['tooth_difference']:
            zb = za + dz
            if zb < 2:
                continue
            s, d = span((za, zb), ratio), decode((za, zb), sensor_error_deg, pair_backlash_deg)
            why = []
            if s['motor_turns'] < need_turns * (1 - 1e-9):
                why.append('range %.4g output turns, %.4g wanted' % (s['motor_turns'] / ratio, absolute_output_turns))
            if d['margin'] is not None and d['margin'] < want:
                why.append('turn-count margin %.3g, %.3g wanted' % (d['margin'], want))
            status = 'not-met' if why else ('ok' if d['margin'] is not None else 'unknown')
            if status == 'unknown':
                why.append('sensor error and pair backlash not both given: the turn-count margin is unknown')
            rows.append(dict(status=status, why='; '.join(why), vernier_teeth=[za, zb], motor_turns=s['motor_turns'],
                             output_turns=s['motor_turns'] / ratio, allowed_error_deg=d['allowed_error_deg'],
                             error_deg=d['error_deg'], margin=d['margin'],
                             centre_distance_per_module=(za + zb) / 2.0))
    # fewer teeth on the second gear = a wider step = more error survived; then the smaller pair
    order = {'ok': 0, 'unknown': 1, 'not-met': 2}
    rows.sort(key=lambda r: (order[r['status']], -r['allowed_error_deg'], r['centre_distance_per_module']))
    counts = {}
    for r in rows:
        counts[r['status']] = counts.get(r['status'], 0) + 1
    need_counts = None if not output_resolution_deg else 360.0 / (output_resolution_deg * ratio)
    return dict(ok=True, asked=dict(ratio=ratio, absolute_output_turns=absolute_output_turns,
                                    motor_turns_needed=need_turns, sensor_error_deg=sensor_error_deg,
                                    pair_backlash_deg=pair_backlash_deg, decode_margin_min=want,
                                    output_resolution_deg=output_resolution_deg),
                space=space or SPACE, n=len(rows), counts=counts, rows=rows,
                counts_per_turn=dict(needed=need_counts, bits_needed=None if not need_counts else
                                     math.ceil(math.log2(need_counts) - 1e-9), given=counts_per_turn,
                                     status='not-asked' if not need_counts else 'unknown' if not counts_per_turn else
                                     'met' if counts_per_turn >= need_counts else 'not-met'),
                modules_mm=ranges.get('modules_mm'), gaps=list(GAPS),
                basis='MODEL. Exact counting relations. The widest turn-count step that still gives the range is '
                      'listed first: it survives the most sensor error.')


# ---------------------------------------------------------------- analyses

def _f(v):
    return float(v) if v not in ('', None) else None


def write_candidate(manager, name, ans, encoder='', space=''):
    from mech_encoders.objects.encoder.MechanicalEncoderCandidate import MechanicalEncoderCandidate
    vals = dict(encoder_ref=encoder, space_ref=space, status=ans['status'], basis=ans['basis'], is_prior=False,
                provenance_id='mdg-3', **{k + '_json': json.dumps(ans[k], default=float) for k in (
                    'sensing', 'need', 'span', 'decode', 'resolution', 'timing', 'field', 'items', 'gaps')})
    r = next((r for r in manager.objectTables.get('MechanicalEncoderCandidate', {}).values() if r.name == name), None)
    if r is None:
        MechanicalEncoderCandidate(name=name, manager=manager, **vals)
        return 'created'
    for k, v in vals.items():
        setattr(r, k, v)
    return 'updated'


_NEED = ('ratio', 'absolute_output_turns', 'output_resolution_deg', 'output_error_max_deg', 'speed_rad_s', 'pole_pairs',
         'electrical_lag_max_deg', 'decode_margin_min', 'stray_field_t')


def encoder_check(manager=None, encoder='', vernier_teeth='', save_as='', **kw):
    """analysis mech-encoder-check"""
    e = row(manager, 'MechanicalEncoderDefinition', encoder or 'enc-yh-jm1')
    if e is None:
        return dict(ok=False, refusal='no MechanicalEncoderDefinition %r' % encoder)
    s = _j(e['sensing_json'])
    try:
        s.update({k: _f(kw[k]) for k in SENSING_NUMBERS if kw.get(k) not in ('', None)})
        need = {k: _f(kw[k]) for k in _NEED if kw.get(k) not in ('', None)}
        if vernier_teeth:
            s['vernier_teeth'] = [int(v) for v in str(vernier_teeth).replace('/', ',').split(',')]
    except ValueError as err:
        return dict(ok=False, refusal='not a number: %s' % err)
    ans = answer(s, need)
    out = dict(ok=True, encoder=e['name'], **ans)
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        out['written'] = write_candidate(manager, save_as, ans, e['name'])
    return out


def encoder_size(manager=None, ratio='', absolute_output_turns='', sensor_error_deg='', pair_backlash_deg='',
                 counts_per_turn='', output_resolution_deg='', decode_margin_min='', space='', limit='', save='',
                 save_as='', **_):
    """analysis mech-encoder-size"""
    if _f(ratio) is None or _f(absolute_output_turns) is None:
        return dict(ok=False, refusal='give ratio (sensed shaft turns per output turn) and absolute_output_turns')
    out = size(manager, _f(ratio), _f(absolute_output_turns), _f(sensor_error_deg), _f(pair_backlash_deg),
               _f(counts_per_turn), _f(output_resolution_deg), _f(decode_margin_min), space or SPACE)
    if not out['ok']:
        return out
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        i = int(_f(save) or 0)
        if i >= len(out['rows']):
            return dict(ok=False, refusal='no row %d' % i)
        s = dict(vernier_teeth=out['rows'][i]['vernier_teeth'])
        s.update({k: v for k, v in (('sensor_error_deg', _f(sensor_error_deg)), ('pair_backlash_deg',
                                                                                  _f(pair_backlash_deg)),
                                    ('counts_per_turn', _f(counts_per_turn))) if v is not None})
        need = {k: v for k, v in (('ratio', _f(ratio)), ('absolute_output_turns', _f(absolute_output_turns)),
                                  ('output_resolution_deg', _f(output_resolution_deg)),
                                  ('decode_margin_min', out['asked']['decode_margin_min'])) if v is not None}
        out['written'] = write_candidate(manager, save_as, answer(s, need), '', space or SPACE)
    n = int(_f(limit) or 40)
    out.update(listed=min(n, len(out['rows'])), not_listed=max(0, len(out['rows']) - n), rows=out['rows'][:n])
    return out
