"""
@module mech_pulleys.custom.drive_bay

Arc mpl (Dustin 2026-12-29: "More than one box is fine so long as they can all rest on a single gantry assembly ... or
two paired gantry assemblies"; "If the shoulder joints need to be the strongest then it is preferable they stay
directly mounted rather than cord mounted"; "Split into two balanced halves"). WHERE THE DRIVE UNITS OF AN ARM GO.

Every unit is a box: a length along its shaft and a square section across it (motors.custom.drive_box gives both).
A MechDriveBayLayout row's function places them from the arm row; this module then checks the placed boxes:
  room     the box round everything that rests on the gantry, and its mass.
  swing    what rides on the arm sweeps a disc round the joint that carries it: its radius and where along the
           joint's axis; nothing on the gantry may reach into it.
  added    what the riding units add to the joint that carries them: the weight torque of their common mass centre
           about that joint's axis (zero when balanced) and their moment of inertia about it (boxes as uniform bars).
  clash    boxes on the gantry against each other, against the swept disc, and against the corridor the cords run
           in between their drums and the first eyelets.
Boxes are placed square to the bay's own directions (across the arm, back from the arm, up), so every check is a
comparison of ranges.

Left out, stated on the layout row: the gantry itself, frames, bearings and the joints' structure, wiring and the
drivers, the arm's own links against the units, cooling of units standing near each other.

@consumers mech_pulleys.mech_pulleys_seed (analysis mech-drive-bay)
"""
import json
import math

import numpy as np

from mech_pulleys.custom import arm_samples as A, pulley_system as PS

G = 9.80665


def _box(name, rests_on, c, along, L, a, mass, drives, note=''):
    return dict(name=name, rests_on=rests_on, center_mm=[float(x) for x in c], long_axis=along, length_mm=float(L),
                across_mm=float(a), mass_kg=mass, drives=drives, note=note)


def _range(b, k):
    """(low, high) of a box along bay direction k (0 across, 1 back, 2 up)"""
    half = b['length_mm'] / 2 if 'abu'[k] == b['long_axis'] else b['across_mm'] / 2
    return b['center_mm'][k] - half, b['center_mm'][k] + half


def _apart(lo_hi_a, lo_hi_b):
    """how far two ranges are apart (negative = they overlap by that much)"""
    return max(lo_hi_a[0] - lo_hi_b[1], lo_hi_b[0] - lo_hi_a[1])


def bay_shoulder_direct(arm, units, K):
    """the 'shoulder direct, the rest by cord' rule, for an arm whose first joint is a twist and second a bend.
    Bay directions: a = across the arm (the second joint's axis), b = back from the arm along the first joint's
    axis, u = up (a x b). Origin = the first joint.
      first joint   its unit lies along b ABOVE the axis by the height of a cord unit, front face just behind the
                    joint, and turns the joint through a final gear pair onto a hollow joint shaft: the axis itself
                    is kept free for the cords, which pass the joint through eyelets on it. With count 2, a second
                    equal unit lies BELOW the axis the same way, its pinion on the opposite side of the same gear.
      second joint  two equal units ride on the first link, one each side of the joint on its axis, shafts toward
                    each other: balanced about the first joint's axis.
      cords         each cord unit lies along a with its two drums on its shaft at the bay's middle, the units of
                    lanes on the - side reaching out to -a and the others to +a, on the line the routing rule puts
                    its drums on (its own guide and drum setbacks). With count 2 a cord drive is two equal units,
                    one each side of its drums on one shaft through them; their inner ends stand outside EVERY
                    cord's lane, so the two are placed alike, and cords of a drive further back pass that shaft."""
    joints, _links = A.chain(arm)
    kinds = PS.joint_kinds(arm, dict(twist_angle_deg=K['twist_angle_deg']))
    if len(joints) < 2 or kinds[0]['kind'] != 'twist' or kinds[1]['kind'] != 'bend':
        return None, 'this rule needs an arm whose first joint is a twist and second a bend'
    need = [k for k in ('joint1', 'joint2_half', 'cords') if k not in units]
    if need:
        return None, 'units must hold %s' % need
    a1, a2 = PS._unit(joints[0]['axis']), PS._unit(joints[1]['axis'])
    run = PS._runs(joints)[0]
    b = -a1 * np.sign(a1 @ run)
    a = a2 - float(a2 @ b) * b
    a = a / np.linalg.norm(a)
    u = np.cross(a, b)
    down = np.asarray(A._j(arm['gravity_json']).get('direction') or [0, 0, 0], float)
    if float(u @ down) > 0:                                  # 'up' is against the arm row's gravity
        a, u = -a, -u
    O2 = np.asarray(joints[1]['origin_m'], float) * 1e3            # second joint, from the first, mm (parent frame)
    o2 = np.array([float(O2 @ a), float(O2 @ b), float(O2 @ u)])
    boxes = []
    # cord units
    cords = sorted(units['cords'], key=lambda c: c['lane_mm'])
    sides = {}
    edge = lambda c: abs(c['lane_mm']) + c['cord_offset_mm'] + c['pulley_width_mm'] / 2          # noqa: E731
    outside = max([edge(c) for c in cords] or [0.0]) + K['drum_to_box_mm']
    for c in cords:
        back = c['guide_setback_mm'] + c['drum_setback_mm']
        note = 'two drums of %.0f mm radius on its shaft, %.0f mm behind the first joint' % (c['drum_radius_mm'], back)
        n = int(c.get('count') or 1)
        if n == 2:
            if c.get('shaft_d_mm') is None:
                return None, 'a paired cord unit needs its shaft diameter (shaft_d_mm): other cords may pass it'
            for side, tag in ((-1.0, 'a'), (1.0, 'b')):
                boxes.append(_box('%s-%s' % (c['name'], tag), 'gantry', [side * (outside + c['length_mm'] / 2), back, 0.0],
                                  'a', c['length_mm'], c['across_mm'], c.get('mass_kg'), c['joint'],
                                  note + '; one of two equal units on that shaft'))
            continue
        if n != 1:
            return None, 'a cord drive is one unit or two (count 1 or 2)'
        side = -1.0 if c['lane_mm'] < 0 or (c['lane_mm'] == 0 and (-1.0, back) not in sides.values()) else 1.0
        if (side, back) in sides.values():
            return None, 'two cord units on the %s side: this rule places one each side' % ('-' if side < 0 else '+')
        sides[c['name']] = (side, back)
        inner = edge(c) + K['drum_to_box_mm']
        boxes.append(_box(c['name'], 'gantry', [side * (inner + c['length_mm'] / 2), back, 0.0], 'a', c['length_mm'],
                          c['across_mm'], c.get('mass_kg'), c['joint'], note))
    tall = max([c['across_mm'] for c in cords] or [0.0])
    j1 = units['joint1']
    lift = tall / 2 + j1['across_mm'] / 2 + K['box_clearance_mm']
    n1 = int(j1.get('count') or 1)
    if n1 not in (1, 2):
        return None, 'this rule places one unit on the first joint (above the axis) or two (above and below)'
    for i in range(n1):
        boxes.append(_box(j1['name'] if n1 == 1 else '%s-%s' % (j1['name'], 'ab'[i]), 'gantry',
                          [0.0, K['joint1_front_gap_mm'] + j1['length_mm'] / 2, lift * (1 - 2 * i)], 'b',
                          j1['length_mm'], j1['across_mm'], j1.get('mass_kg'), joints[0]['name'],
                          'turns the joint through a final gear pair, centres %.0f mm apart, onto a hollow joint '
                          'shaft (not designed)%s' % (lift, '; two pinions on opposite sides of the one gear'
                                                      if n1 == 2 else '')))
    h = units['joint2_half']
    for side, tag in ((-1.0, 'a'), (1.0, 'b')):
        c = o2 + np.array([side * (K['joint2_half_gap_mm'] + h['length_mm'] / 2), 0.0, 0.0])
        boxes.append(_box('%s-%s' % (h['name'], tag), joints[0]['child'], c, 'a', h['length_mm'], h['across_mm'],
                          h.get('mass_kg'), joints[1]['name'], 'rides on the first link, shaft toward the joint'))
    return dict(boxes=boxes, frame=dict(a=a.tolist(), b=b.tolist(), u=u.tolist(), origin=joints[0]['name']),
                second_joint_mm=o2.tolist(), cords=cords, final_pair_centres_mm=lift,
                carried_by=joints[0]['name']), None


def check(lay, K):
    """the placed boxes checked: room on the gantry, the swing of what rides, what it adds, clashes"""
    boxes = lay['boxes']
    gantry = [x for x in boxes if x['rests_on'] == 'gantry']
    riding = [x for x in boxes if x['rests_on'] != 'gantry']
    env = [(min(_range(x, k)[0] for x in gantry), max(_range(x, k)[1] for x in gantry)) for k in range(3)]
    clashes = []
    gap = K['box_clearance_mm']
    for i, p in enumerate(gantry):
        for q in gantry[i + 1:]:
            d = max(_apart(_range(p, k), _range(q, k)) for k in range(3))
            if d < gap - 1e-9:
                clashes.append(dict(a=p['name'], b=q['name'], apart_mm=round(d, 2), asked_mm=gap, what='two units'))
    # what rides: sweeps round the first joint's axis (bay direction b through the origin)
    swing = None
    if riding:
        r = max(math.hypot(max(abs(v) for v in _range(x, 0)), max(abs(v) for v in _range(x, 2))) for x in riding)
        along = (min(_range(x, 1)[0] for x in riding), max(_range(x, 1)[1] for x in riding))
        swing = dict(radius_mm=r, along_axis_mm=list(along), round=lay['carried_by'])
        for p in gantry:
            if _apart(_range(p, 1), along) < gap - 1e-9:
                near = math.hypot(*(0.0 if lo <= 0 <= hi else min(abs(lo), abs(hi))
                                    for lo, hi in (_range(p, 0), _range(p, 2))))
                if near < r + gap:
                    clashes.append(dict(a=p['name'], b='the swing of the riding units', apart_mm=round(
                        _apart(_range(p, 1), along), 2), asked_mm=gap, what='a unit inside the swept disc'))
    passes = []
    # the corridor of the cords: from each drum to its eyelet, as wide as the lanes and as tall as the drums
    for c in lay['cords']:
        lo = c['lane_mm'] - c['cord_offset_mm'] - c['pulley_width_mm'] / 2
        hi = c['lane_mm'] + c['cord_offset_mm'] + c['pulley_width_mm'] / 2
        cor = ((lo, hi), (c['guide_setback_mm'], c['guide_setback_mm'] + c['drum_setback_mm']),
               (-c['drum_radius_mm'], c['drum_radius_mm']))
        for p in gantry:
            if p['drives'] == c['joint']:
                continue
            d = max(_apart(_range(p, k), cor[k]) for k in range(3))
            if d < 0:
                clashes.append(dict(a=p['name'], b='the cords of %s' % c['name'], apart_mm=round(d, 2), asked_mm=0.0,
                                    what='a unit in the cords\' way'))
        # the shaft of a paired drive nearer the joint lies across these cords: each cord runs from the rim of its
        # drum to its eyelet on the axis, so where it passes that shaft it stands off the axis in proportion
        for q in lay['cords']:
            at = q['guide_setback_mm'] + q['drum_setback_mm']
            if q is c or int(q.get('count') or 1) != 2 or not cor[1][0] < at < cor[1][1]:
                continue
            off = c['drum_radius_mm'] * (at - cor[1][0]) / c['drum_setback_mm']
            d = off - q['shaft_d_mm'] / 2
            passes.append(dict(cords_of=c['name'], shaft_of=q['name'], cord_off_axis_mm=round(off, 2),
                               shaft_d_mm=q['shaft_d_mm'], apart_mm=round(d, 2), asked_mm=K['cord_to_shaft_mm']))
            if d < K['cord_to_shaft_mm'] - 1e-9:
                clashes.append(dict(a='the shaft of %s' % q['name'], b='the cords of %s' % c['name'],
                                    apart_mm=round(d, 2), asked_mm=K['cord_to_shaft_mm'], what='a shaft in the cords\' way'))
    added = None
    if riding and all(x.get('mass_kg') is not None for x in riding):
        m = sum(x['mass_kg'] for x in riding)
        com = [sum(x['mass_kg'] * x['center_mm'][k] for x in riding) / m for k in range(3)]
        off = math.hypot(com[0], com[2]) / 1e3                       # of the common mass centre from the axis, m
        inertia = 0.0
        for x in riding:
            L, w = (x['length_mm'] / 1e3, x['across_mm'] / 1e3)
            la, lu = (L, w) if x['long_axis'] == 'a' else (w, L) if x['long_axis'] == 'u' else (w, w)
            inertia += x['mass_kg'] * ((la ** 2 + lu ** 2) / 12 + (x['center_mm'][0] / 1e3) ** 2
                                       + (x['center_mm'][2] / 1e3) ** 2)
        added = dict(joint=lay['carried_by'], riding_mass_kg=m, mass_centre_off_axis_mm=off * 1e3,
                     weight_torque_worst_nm=m * G * off, inertia_kg_m2=inertia,
                     basis='boxes as uniform bars of the stated mass (motors and gear stages only); the weight '
                           'torque is the common mass centre\'s, at the worst angle to gravity')
    masses = [x.get('mass_kg') for x in gantry]
    return dict(status='clear' if not clashes else 'clash', clashes=clashes,
                gantry_envelope_mm=dict(across=env[0][1] - env[0][0], back=env[1][1] - env[1][0],
                                        up=env[2][1] - env[2][0], ranges=[list(e) for e in env]),
                gantry_mass_kg=None if any(v is None for v in masses) else sum(masses), swing=swing,
                cords_passing_shafts=passes,
                added_to_joints=added)


def _view(boxes, extra, i, j, x0, y0, s, title, labels):
    """one view as SVG: bay direction i to the right, j up"""
    out = ['<text x="%.0f" y="%.0f" font-size="13" font-weight="bold">%s</text>' % (x0, y0 - 8, title)]
    lo = [min(_range(b, k)[0] for b in boxes) for k in (i, j)]
    hi = [max(_range(b, k)[1] for b in boxes) for k in (i, j)]
    for e in extra:
        lo, hi = [min(lo[0], e[0]), min(lo[1], e[1])], [max(hi[0], e[2]), max(hi[1], e[3])]
    X = lambda v: x0 + (v - lo[0]) * s                                   # noqa: E731
    Y = lambda v: y0 + (hi[1] - v) * s                                   # noqa: E731
    for b in boxes:
        (l0, l1), (m0, m1) = _range(b, i), _range(b, j)
        fill = '#cfe3f5' if b['rests_on'] == 'gantry' else '#f6d9b8'
        out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="#333"/>'
                   % (X(l0), Y(m1), (l1 - l0) * s, (m1 - m0) * s, fill))
        out.append('<text x="%.1f" y="%.1f" font-size="10" text-anchor="middle">%s</text>'
                   % (X((l0 + l1) / 2), Y((m0 + m1) / 2) + 3, labels[b['name']]))
    for e in extra:
        if len(e) > 4 and e[4] == 'circle':
            out.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="none" stroke="#c33" stroke-dasharray="5 4"/>'
                       % (X((e[0] + e[2]) / 2), Y((e[1] + e[3]) / 2), (e[2] - e[0]) / 2 * s))
        else:
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="none" stroke="#c33" '
                       'stroke-dasharray="5 4"/>' % (X(e[0]), Y(e[3]), (e[2] - e[0]) * s, (e[3] - e[1]) * s))
    out.append('<circle cx="%.1f" cy="%.1f" r="3" fill="#000"/>' % (X(0), Y(0)))
    return out, (hi[0] - lo[0]) * s, (hi[1] - lo[1]) * s


def svg(lay, chk, scale=0.45):
    """three views of the bay: from above (across, back), from the side (back, up), from the front (across, up)"""
    boxes = lay['boxes']
    labels = {b['name']: chr(65 + n) for n, b in enumerate(boxes)}
    sw = chk.get('swing')
    r, al = (sw['radius_mm'], sw['along_axis_mm']) if sw else (0.0, [0.0, 0.0])
    parts, x, hmax = [], 20.0, 0.0
    for i, j, title, extra in ((0, 1, 'From above: across / back', [(-r, al[0], r, al[1])] if sw else []),
                               (1, 2, 'From the side: back / up', [(al[0], -r, al[1], r)] if sw else []),
                               (0, 2, 'From the front: across / up', [(-r, -r, r, r, 'circle')] if sw else [])):
        p, w, h = _view(boxes, extra, i, j, x, 40.0, scale, title, labels)
        parts += p
        x += w + 40
        hmax = max(hmax, h)
    y = 40 + hmax + 30
    legend = ['%s  %s: %s, %.0f x %.0f mm, on %s' % (labels[b['name']], b['name'], b['drives'], b['length_mm'],
                                                    b['across_mm'], b['rests_on']) for b in boxes]
    legend += ['blue = rests on the gantry; orange = rides on the arm; red dashes = what the riding units sweep; '
               'dot = the first joint']
    for n, t in enumerate(legend):
        parts.append('<text x="20" y="%.0f" font-size="11">%s</text>' % (y + 15 * n, t))
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="%.0f" height="%.0f" font-family="sans-serif">'
            '<rect width="100%%" height="100%%" fill="#fff"/>%s</svg>' % (x, y + 15 * len(legend) + 10, ''.join(parts)))


def drive_bay(manager=None, arm='', layout='', units='', knobs='', save_as='', **_):
    """analysis mech-drive-bay"""
    arm = arm or 'mecharm-openarm-v2'
    row = A.row(manager, 'MechArmDefinition', arm)
    if row is None:
        return dict(ok=False, refusal='no MechArmDefinition %r' % arm)
    L = A.row(manager, 'MechDriveBayLayout', layout) if layout else next(
        (x for x in A.rows(manager, 'MechDriveBayLayout') if x.get('is_default')), None)
    if L is None or L.get('status') != 'built':
        return dict(ok=False, refusal='no built MechDriveBayLayout %r' % layout)
    if not units:
        return dict(ok=False, refusal='give the units to place (units): {joint1 {name, length_mm, across_mm, mass_kg}, '
                                      'joint2_half {...}, cords [{name, joint, lane_mm, length_mm, across_mm, mass_kg, '
                                      'cord_offset_mm, pulley_width_mm, guide_setback_mm, drum_setback_mm, '
                                      'drum_radius_mm}]}')
    U = A._j(units) if isinstance(units, str) else units
    K = {k: v['default'] for k, v in A._j(L['parameters_json']).items()}
    extra = A._j(knobs) if knobs else {}
    unknown = sorted(set(extra) - set(K))
    if unknown:
        return dict(ok=False, refusal='%s: not knobs of %s (%s)' % (unknown, L['name'], sorted(K)))
    K.update(extra)
    lay, why = A.call(L['layout_ref'])(row, U, K)
    if why:
        return dict(ok=False, refusal=why)
    chk = check(lay, K)
    picture = svg(lay, chk)
    out = dict(ok=True, status=chk['status'], arm=arm, layout=L['name'], knobs=K, frame=lay['frame'],
               boxes=lay['boxes'], final_pair_centres_mm=lay['final_pair_centres_mm'], svg=picture,
               not_modelled=A._j(L['not_modelled_json']), **{k: v for k, v in chk.items() if k != 'status'})
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        from mech_pulleys.objects.bay.MechDriveBay import MechDriveBay
        vals = dict(display_name='Drive bay of %s' % arm, description='Placed by %s: %s' % (L['name'], L['label']),
                    arm_ref=arm, layout_ref=L['name'], knobs_json=json.dumps(K), units_json=json.dumps(U),
                    boxes_json=json.dumps(lay['boxes']), check_json=json.dumps(chk), svg_text=picture,
                    status=chk['status'], is_prior=False, provenance_id='mpl-3',
                    notes='MODEL. Left out: ' + '; '.join(A._j(L['not_modelled_json'])))
        r = next((x for x in manager.objectTables.get('MechDriveBay', {}).values() if x.name == save_as), None)
        if r is None:
            MechDriveBay(name=save_as, manager=manager, **vals)
            out['written'] = 'created'
        else:
            for k, v in vals.items():
                setattr(r, k, v)
            out['written'] = 'updated'
    return out
