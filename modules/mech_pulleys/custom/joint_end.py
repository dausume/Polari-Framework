"""
@module mech_pulleys.custom.joint_end

The output end of one of our drive units DRAWN: what mech-joint-seat sizes, as pieces that can be turned and milled, joined to the planets of the unit's last gear stage (Dustin 2026-12-31: an arm on our own open drives).

  joint_end(...)   analysis mech-joint-end

One piece carries everything that turns: flange, hollow spindle, and at its rear the front plate of the planet carrier with a post between every two planets. The bearings go on over the flange, so the flange may not be wider
than their bore; a split ring holds the front one. A rear plate sits on the posts' spigots, each with a screw, so every planet pin is held at both ends. The housing is one piece with the unit's front plate: a lip in front,
the bearings pushed in from behind with a spacer between, four holes for the unit's rods. The next piece of the unit, the ring gear's body, closes it from behind.

Frame: the axis is z, the flange's face z = 0, everything lies at z < 0. Solids for the CAD worker, mm. MODEL, nothing made. Teeth are not drawn.
"""
import json
import math

from mech_pulleys.custom.joint_seat import _g, _num, _rows, joint_seat, rule
from polariNoCode.analysis_calls import read_only

VERSION = 'mje-1'


def _cyl(r, z0, h, x=0.0, y=0.0):
    return dict(kind='cylinder', r=round(r, 5), h=round(h, 5), origin=[round(x, 5), round(y, 5), round(z0, 5)])


def _fuse(q):
    out = q[0]
    for s in q[1:]:
        out = dict(kind='fuse', base=out, tool=s)
    return out


def _cut(a, *b):
    return dict(kind='cut', base=a, tool=_fuse(list(b)))


def _round(n, circle, start=0.0):
    return [(circle / 2.0 * math.cos(math.radians(start + 360.0 * i / n)), circle / 2.0 * math.sin(math.radians(start + 360.0 * i / n))) for i in range(n)]


def carrier(T, st, k):
    """pins, posts and plates for the planets of one stage under T (N m): the smallest pin that holds, or why none does"""
    zs, zp, n, m, face = st['sun_teeth'], st['planet_teeth'], st['planets'], st['module_mm'], st['face_width_mm']
    rc, tip, root, sun = m * (zs + zp) / 2.0, m * (zp + 2) / 2.0, m * (zp - 2.5) / 2.0, m * (zs + 2) / 2.0
    F = T * 1e3 / (n * rc) * k['uneven']                                           # what one planet's pin carries, the planets not sharing evenly
    t1, t2, gap = k['front_plate_mm'], k['rear_plate_mm'], k['clear_mm']
    high = face + 2 * gap
    why = []
    pin = None
    for d in k['pins_mm']:
        bends = F * (high + (t1 + t2) / 2.0) / 4.0 / (math.pi * d ** 3 / 32.0)
        bush = F / (d * face)
        plate = F / 2.0 / (d * min(t1, t2))
        rim = root - d / 2.0 - k['bush_wall_mm']
        bad = [w for w, no in (('bends', bends * k['margin_pin'] > k['pin_yield_mpa']), ('presses its bush', bush > k['bush_mpa']), ('presses the plate', plate > k['plate_bears_mpa']), ('leaves the planet no rim', rim < k['rim_modules'] * m),
                               ('comes too near the sun', rc - d / 2.0 - k['wall_mm'] < sun + gap)) if no]
        if not bad:
            pin = dict(size_mm=d, bends_mpa=round(bends, 1), bush_mpa=round(bush, 1), plate_mpa=round(plate, 1), rim_mm=round(rim, 2))
            break
        why.append('%g mm: %s' % (d, ', '.join(bad)))
    # a post between every two planets: as thick as they leave room for
    best = None
    out_r = rc + (pin['size_mm'] if pin else max(k['pins_mm'])) / 2.0 + k['wall_mm']
    for i in range(int(4 * sun), int(4 * out_r) + 1):
        rp = i / 4.0
        far = math.sqrt(rc ** 2 + rp ** 2 - 2 * rc * rp * math.cos(math.pi / n))
        r = min(far - tip - gap, rp - sun - gap, out_r - rp)
        if best is None or r > best[1]:
            best = (rp, r)
    rp, r = best[0], math.floor(best[1] * 4) / 4.0
    post = None
    if r > 0:
        P = T * 1e3 / 2.0 / (n * rp) * k['uneven']                                  # half the turning reaches the rear plate through the posts, bent like an S
        post = dict(radius_mm=r, at_mm=rp, bends_mpa=round(P * high / 2.0 / (math.pi * r ** 3 / 4.0), 1), spigot_mpa=round(P / (2 * (r - 0.5) * k['spigot_mm']), 1))
        post['screw_mm'] = next((d for d in sorted(k['post_screws_mm'], reverse=True) if r - 0.5 - d / 2.0 >= 1.0), None)
    holds = bool(pin and post and post['bends_mpa'] <= k['post_mpa'] and post['spigot_mpa'] <= k['plate_bears_mpa'] and post['screw_mm'])
    return dict(planet_n=round(F), pin=pin, why_no_pin=why if not pin else [], post=post, centres_mm=rc, outside_mm=2 * out_r, sun_tip_mm=2 * sun, planet_tip_mm=2 * tip, high_mm=high, ok=holds)


@read_only
def joint_end(manager=None, end='', drive='', stage='', hung_kg='', hung_at_mm='', knobs=''):
    """analysis mech-joint-end"""
    row = next((r for r in _rows(manager, 'MechArmJointEnd') if end and _g(r, 'name') == end), None)
    if end and row is None:
        return dict(ok=False, error='no MechArmJointEnd row %r' % end)
    get = (lambda f: _g(row, f)) if row is not None else (lambda f: None)
    try:
        st = json.loads(stage) if isinstance(stage, str) and stage else stage or json.loads(get('stage_json') or '{}')
        given = json.loads(knobs) if isinstance(knobs, str) and knobs else (knobs or {})
    except ValueError as e:
        return dict(ok=False, error='stage and knobs are JSON: %s' % e)
    if any(not st.get(x) for x in ('sun_teeth', 'planet_teeth', 'planets', 'module_mm', 'face_width_mm')):
        return dict(ok=False, error='state end (a MechArmJointEnd), or drive and stage: {sun_teeth, planet_teeth, planets, module_mm, face_width_mm} of the unit\'s last gears')
    k, basis = rule(manager, 'mech-joint-end')
    if set(given) - set(k):
        return dict(ok=False, error='no such knob: %s' % sorted(set(given) - set(k)))
    k = dict(k, **given)
    drive = drive or get('drive_ref')
    # the bearings must pass over the flange
    seat = joint_seat(manager, drive=drive, hung_kg=hung_kg if hung_kg not in ('', None) else get('hung_kg'), hung_at_mm=hung_at_mm if hung_at_mm not in ('', None) else get('hung_at_mm'), knobs=dict(over_flange=True, turn_thread_mm=get('turn_thread_mm')))
    if not seat.get('ok') or not seat.get('seat'):
        return dict(ok=False, error=seat.get('error') or 'no bearing holds that passes over the flange')
    s, f, sk, pins = seat['seat'], seat['flange'], seat['rule'], seat['pins']
    T = seat['loads']['torque_nm']
    c = carrier(T, st, k)
    if not c['pin'] or not c['post']:
        return dict(ok=True, version=VERSION, verdict='fails', carrier=c, seat=s, why=c['why_no_pin'] or ['no room for a post between two planets'])
    bore, out, wide = s['bore_mm'], s['outside_mm'], s['wide_mm']
    tf, web, spread = sk['flange_mm'], sk['web_mm'], s['spread_mm']
    disc = min(f['outside_mm'], bore)
    z_front = -(tf + web)                                                          # front face of the front bearing
    z_rear = z_front - spread - wide                                               # rear face of the rear bearing: the shoulder
    t1, t2, high = k['front_plate_mm'], k['rear_plate_mm'], c['high_mm']
    plate = max(c['outside_mm'], bore + 2 * k['shoulder_mm'])
    hole = min(s['spindle_hole_mm'], 2 * (c['centres_mm'] - c['pin']['size_mm'] / 2.0 - k['wall_mm']))
    zp = z_rear - t1                                                               # rear face of the carrier's front plate
    n, pin, post = int(st['planets']), c['pin'], c['post']
    at = _round(n, 2 * c['centres_mm'])
    posts = _round(n, 2 * post['at_mm'], 180.0 / n)
    sp = k['spigot_mm']
    # behind the flange the spindle stays closed for the web's thickness: its hole may be as wide as the flange, and the two would hang together on nothing
    joins = 4.0 * seat['loads']['tilt_nm'] * 1e3 / (math.pi * min(disc, s['spindle_hole_mm']) ** 2 * web) + 2.0 * T * 1e3 / (math.pi * min(disc, s['spindle_hole_mm']) ** 2 * web)
    solid = _fuse([_cyl(disc / 2.0, -tf, tf), _cyl(bore / 2.0, z_rear, -tf - z_rear), _cyl(plate / 2.0, zp, t1)] + [_cyl(post['radius_mm'], zp - high, high + 0.5, x, y) for x, y in posts]
                  + [_cyl(post['radius_mm'] - 0.5, zp - high - sp, sp + 0.5, x, y) for x, y in posts])
    ring_w, ring_d = k['split_ring_mm']
    groove = dict(kind='cut', base=_cyl(bore / 2.0 + 1.0, z_front, ring_w), tool=_cyl(bore / 2.0 - ring_d, z_front - 1.0, ring_w + 2.0))
    d_scr = f['thread_mm']
    # the flange's screws are cut as threads: drilled to the core
    turn = [_cyl(d_scr * k['core_share'] / 2.0, -tf - 1.0, tf + 2.0, x, y) for x, y in _round(f['count'], f['circle_mm'], k['screws_start_deg'])]
    dowel = [_cyl(pins['size_mm'] / 2.0, -tf - 1.0, tf + 2.0, x, y) for x, y in _round(pins['count'], f['circle_mm'], 0.0)] if pins else []
    outp = _cut(solid, _cyl(s['spindle_hole_mm'] / 2.0, z_rear + k['step_mm'], z_front - z_rear - k['step_mm']), _cyl(hole / 2.0, zp - 1.0, t1 + 1.0 + k['step_mm'] + 0.01), _cyl(min(hole, f['circle_mm'] - 2 * d_scr - 2 * k['wall_mm']) / 2.0, -tf - 1.0, tf + 2.0),
                groove, *(turn + dowel + [_cyl(pin['size_mm'] / 2.0, zp - 1.0, t1 + 2.0, x, y) for x, y in at] + [_cyl(post['screw_mm'] * k['core_share'] / 2.0, zp - high - sp - 1.0, high + sp + 1.0, x, y) for x, y in posts]))
    z2 = zp - high
    rear = _cut(_cyl(c['outside_mm'] / 2.0, z2 - t2, t2), _cyl(c['sun_tip_mm'] / 2.0 + 2 * k['clear_mm'], z2 - t2 - 1.0, t2 + 2.0),
                *([_cyl(pin['size_mm'] / 2.0, z2 - t2 - 1.0, t2 + 2.0, x, y) for x, y in at] + [_cyl(post['radius_mm'] - 0.5 + 0.02, z2 - sp - 0.05, sp + 1.0, x, y) for x, y in posts]
                  + [_cyl(post['screw_mm'] / 2.0 + 0.2, z2 - t2 - 1.0, t2 + 2.0, x, y) for x, y in posts]))
    a_pin = [_cyl(pin['size_mm'] / 2.0, z2 - t2, t2 + high + t1, x, y) for x, y in at]
    planets = [dict(kind='cut', base=_cyl(c['planet_tip_mm'] / 2.0, z2 + k['clear_mm'], st['face_width_mm'], x, y), tool=_cyl(pin['size_mm'] / 2.0 + k['bush_wall_mm'], z2, high, x, y)) for x, y in at]
    ho, wall_z = out / 2.0 + sk['housing_wall_mm'], z_rear
    lip = (bore + out) / 4.0 + 1.0                                                 # touches the outer ring only
    base_t = k['base_plate_mm']
    house = _cut(_fuse([_cyl(ho, wall_z, z_front + web - k['clear_mm'] - wall_z), _cyl(k['across_mm'] / 2.0, wall_z, base_t)]), _cyl(out / 2.0, wall_z - 1.0, z_front - wall_z + 1.0), _cyl(lip, wall_z, 200.0),
                 *[_cyl(sk['rod_mm'] / 2.0 + 0.2, wall_z - 1.0, base_t + 2.0, x, y) for x, y in _round(int(sk['rods']), sk['rod_circle_mm'], 45.0)])
    between = spread - wide
    parts = dict(output=dict(spec=outp, quantity=1, material=sk['ends_material'], make='turn in one clamping from the flange side, then mill posts, holes and groove'),
                 rear_plate=dict(spec=rear, quantity=1, material=sk['ends_material'], make='mill; ream the pin holes together with the output piece'),
                 housing=dict(spec=house, quantity=1, material=sk['ends_material'], make='turn both bearing seats in one clamping, then drill'),
                 inner_spacer=dict(spec=dict(kind='cut', base=_cyl(bore / 2.0 + 2.0, z_rear + wide, between), tool=_cyl(bore / 2.0 + 0.05, z_rear, 2 * spread)), quantity=1, material=sk['ends_material'], make='turn; as long as the outer one within 0.01'),
                 outer_spacer=dict(spec=dict(kind='cut', base=_cyl(out / 2.0 - 0.05, z_rear + wide, between), tool=_cyl(out / 2.0 - 2.0, z_rear, 2 * spread)), quantity=1, material=sk['ends_material'], make='turn'),
                 planet_pin=dict(spec=a_pin[0], quantity=n, material='steel', make='cut from ground rod'))
    # the whole unit on a scale: its row weighs magnetic parts, copper and gears only (mechanical drive box: plates, rods, shafts, bearings, drivers and sensing not counted)
    drow = next(r for r in _rows(manager, 'MechArmJointDrive') if _g(r, 'name') == drive)
    al, fe, bare = sk['ends_rho'], 7.85, _num(_g(drow, 'bare_mass_kg')) or _num(_g(drow, 'mass_kg'))
    ring = lambda d_out, d_in, long_mm, rho: math.pi / 4.0 * (d_out ** 2 - d_in ** 2) * long_mm * 1e-6 * rho   # noqa: E731
    long_ = json.loads(_g(drow, 'box_json') or '{}').get('length_mm') or 0.0
    kg = dict(output=ring(disc, min(hole, f['circle_mm'] - 2 * d_scr - 2 * k['wall_mm']), tf, al) + ring(bore, 0.0, web, al) + ring(bore, s['spindle_hole_mm'], z_front - z_rear - k['step_mm'], al) + ring(plate, hole, t1 + k['step_mm'] / 2.0, al)
              + n * ring(2 * post['radius_mm'], post['screw_mm'], high + sp, al),
              rear_plate=ring(c['outside_mm'], c['sun_tip_mm'], t2, al) * 0.75, housing=ring(2 * ho, out, z_front + web - wall_z, al) + ring(k['across_mm'], 2 * ho, base_t, al),
              spacers=ring(bore + 4, bore, between, al) + ring(out, out - 4, between, al), planet_pins=n * ring(pin['size_mm'], 0.0, t1 + t2 + high, fe), bearings=2 * ring(out, bore, wide, fe) * sk['ring_full'],
              middle_and_rear_plate=2 * ring(k['across_mm'], 0.0, base_t, al) * k['plate_full'], rods=int(sk['rods']) * (ring(sk['rod_mm'] * 0.9, 0.0, long_ + k['rod_beyond_mm'], fe) + 4 * k['nut_kg']), motor_shaft=ring(k['motor_shaft_mm'], 0.0, long_, fe),
              boards_and_small=k['boards_kg'])
    weighs = dict(bare_kg=bare, adds_kg=round(sum(kg.values()), 3), whole_kg=round(bare + sum(kg.values()), 3), parts_kg={a: round(b, 3) for a, b in kg.items()}, basis='pieces drawn here by their measures; plates, rods, shaft '
                  'and boards ESTIMATED: not drawn; no brake, no cable')
    clash = dict(planets=planets, bearings=[dict(kind='cut', base=_cyl(out / 2.0 - 0.02, z, wide), tool=_cyl(bore / 2.0 + 0.02, z - 1.0, wide + 2.0)) for z in (z_front - wide, z_rear)], pins=a_pin)
    fails = [w for w, no in (('the planet carrier', not c['ok']), ('the flange\'s thread', seat['ends']['thread'] != 'passes'), ('the seat', seat['verdict'] != 'found'), ('the wall between flange and spindle', joins * sk['margin'] > k['post_mpa'])) if no]
    return dict(ok=True, version=VERSION, verdict='fails' if fails else 'passes', fails=fails, drive=drive, torque_nm=T, seat=s, flange=dict(f, outside_mm=disc), pins=pins, carrier=c, weighs=weighs, parts=parts, bodies=clash,
                housing_outside_mm=2 * ho, behind_flange_mm=round(-wall_z, 2), whole_mm=round(-(z2 - t2), 2), flange_joins_mpa=round(joins, 1), rule=k, rule_basis=basis,
                order=['the rear bearing over the flange against the shoulder, inner and outer spacer, the front bearing, the split ring into its groove', 'all of it into the housing from behind, up to the lip', 'planets with their bushes on the pins, pins into the '
                       'front plate', 'the rear plate onto spigots and pins, a screw into every post, secured with adhesive', 'the ring gear\'s body behind, the four rods through all'],
                not_checked=['teeth: only their tip circles are drawn', 'how round and in line two bearing seats come out', 'heat and grease', 'the split ring\'s own strength: only the weight along the axis pulls on it', 'the seal', 'the sensor for the angle'])
