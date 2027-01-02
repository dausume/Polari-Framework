"""
@module robot_mounts.custom.offset_head_cad

The flat head of offset_head drawn part by part in FreeCAD: body (back plate and rim in one), lid, three gears, bushes, the middle gear's pin, the short bar for the screwdriver's bit holder. Runs only where FreeCAD is: python offset_head_cad.py <folder> [M6 or M4] writes offset_head.FCStd and one STEP a part.
The screw's side looks down (-z), the screwdriver stands on +z at x = beside_mm. z 0 is the lid's outside. build() -> {name: (shape, material word)}; clashes(parts) -> pairs that cut each other.
The press on the bit goes into the body, which is one piece; the lid only holds the lower journals. Three screws: M4 through the middle gear's pin, two M3 in ears on the screwdriver's half, where there is room. size: the screw the bit and its cup are for. The cup turns freely on the bit's neck; a wire ring under it, another holds the bit in its gear. The stop: saddle on the body, three hooks, two pins; the ring is the front of the SCREWDRIVER's case, not the head's, with the loose plate, rods and cover of offset_head_guard in it. The fork of offset_head_rest, in which this head waits, is drawn in its grooves.
NOT drawn: slopes of the hooks' noses and of the cup's lip, chamfers, screws, grease hole, springs on the rods, sensors; the two wire rings as if closed and square.
"""
import math
import sys


def build(h=None, size='M6'):
    import FreeCAD as A
    import Part
    from robot_mounts.custom import offset_head as H
    from robot_mounts.custom import offset_head_guard as W
    from robot_mounts.custom import offset_head_rest as E
    from robot_mounts.custom import open_driver_tilt as T
    h = dict(H.HEAD, **(h or {}))
    q, V, Z = H.lay_out(h), A.Vector, A.Vector(0, 0, 1)
    a, b = q['between_mm'], q['beside_mm']
    lo, hi = h['plate_mm'], q['high_mm'] - h['plate_mm']
    top = q['high_mm']
    cyl = lambda r, z0, z1, x=0.0, y=0.0: Part.makeCylinder(r, z1 - z0, V(x, y, z0), Z)

    def case(z0, z1, less=0.0):
        e, m = q['end_r'] - less, q['middle_r'] - less
        return Part.makeBox(b, 2 * e, z1 - z0, V(0, -e, z0)).fuse([cyl(e, z0, z1), cyl(e, z0, z1, b), cyl(m, z0, z1, a)]).removeSplitter()

    def hexagon(z0, z1, x, flats=6.35, more=0.0):
        r = (flats + more) / 3 ** 0.5
        w = Part.makePolygon([V(x + r * c, r * s, z0) for c, s in ((1, 0), (0.5, 0.75 ** 0.5), (-0.5, 0.75 ** 0.5), (-1, 0), (-0.5, -0.75 ** 0.5), (0.5, -0.75 ** 0.5), (1, 0))])
        return Part.Face(w).extrude(V(0, 0, z1 - z0))

    ears, bush_r = [(b - H.EAR[0], H.EAR[1]), (b - H.EAR[0], -H.EAR[1])], h['journal_d'] / 2.0 + 1.5
    solid = lambda z0, z1: case(z0, z1).fuse([cyl(H.EAR[2], z0, z1, x, y) for x, y in ears] + [Part.makeBox(2 * H.EAR[2], 2 * H.EAR[1], z1 - z0, V(b - H.EAR[0] - H.EAR[2], -H.EAR[1], z0))]).removeSplitter()
    body = solid(lo, top).cut(case(lo, hi, h['wall_mm']))
    lid = solid(0.0, lo)
    for x in (0.0, b):
        body = body.cut(cyl(bush_r, hi, top, x))
        lid = lid.cut(cyl(bush_r, 0.0, lo, x))
    # the output gear's back journal ends under a shoulder left in the body, so that the press on the bit stays inside
    body = body.fuse(cyl(bush_r, top - 1.0, top).cut(cyl(1.5, top - 1.0, top)))
    for x, y in ears:
        body, lid = body.cut(cyl(1.25, lo, top - 3.0, x, y)), lid.cut(cyl(1.7, 0.0, lo, x, y))
    body, lid = body.cut(cyl(2.2, hi, top, a)), lid.cut(cyl(2.2, 0.0, lo, a))
    out = {'body': (body, 'steel'), 'lid': (lid, 'steel')}
    face0 = lo + h['play_mm']
    for i, (name, x, line) in enumerate(H.outlines(h)):
        pts = [V(p[0], p[1], face0) for p in line]
        g = Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(V(0, 0, h['face_mm']))
        if name == 'middle':
            out['gear middle'] = (g.cut(cyl(h['pin_d'] / 2.0 + 1.5, lo, hi, x)), 'gear steel')
            continue
        back = top - 1.0 if i == 0 else top
        g = g.fuse([cyl(h['journal_d'] / 2.0, 0.0, face0, x), cyl(h['journal_d'] / 2.0, face0 + h['face_mm'], back, x)])
        g = g.cut(hexagon(0.0, h['bit_in'], x, more=0.06).fuse(cyl(1.5, 0.0, top, x))) if i == 0 else g.cut(hexagon(0.0, top, x, more=0.06))
        out['gear at the screw' if i == 0 else 'gear at the screwdriver'] = (g, 'gear steel')
        out['bush lid %d' % (i // 2 + 1)] = (cyl(bush_r, 0.0, lo, x).cut(cyl(h['journal_d'] / 2.0 + 0.02, 0.0, lo, x)), 'bronze')
        out['bush body %d' % (i // 2 + 1)] = (cyl(bush_r, hi, back, x).cut(cyl(h['journal_d'] / 2.0 + 0.02, hi, back, x)), 'bronze')
    out['bush middle'] = (cyl(h['pin_d'] / 2.0 + 1.5, face0, face0 + h['face_mm'], a).cut(cyl(h['pin_d'] / 2.0 + 0.02, lo, hi, a)), 'bronze')
    out['pin'] = (cyl(h['pin_d'] / 2.0, lo, hi, a).cut(cyl(2.2, lo, hi, a)), 'steel')
    # bit, cup and their two rings
    c, k = H.CUP, H.cup(size, 20.0, h=h)
    tube = lambda r0, r1, z0, z1, x=0.0: cyl(r1, z0, z1, x).cut(cyl(r0, z0, z1, x))
    n, zb, zg = c['neck_d'] / 2.0, -k['root_mm'], -k['root_mm'] - 0.1 - c['wire_mm'] - 0.1
    bit = hexagon(-c['off_lid_mm'], h['bit_in'], 0.0).fuse([cyl(n, zg - 0.4, -c['off_lid_mm']), hexagon(-q['bit_out_mm'], zg - 0.4, 0.0, H.SCREWS[size]['s'])])
    hold = (h['bit_in'] - 4.0, h['bit_in'] - 3.2)
    bit = bit.cut(tube(n - c['groove_mm'], 9.0, zg, zb - 0.1)).cut(tube(3.1, 9.0, *hold))
    out['bit'] = (bit, 'bit')
    out['wire ring under the cup'] = (tube(n - c['groove_mm'] + 0.02, n + 0.25, zg + 0.05, zb - 0.15), 'spring steel')
    g, m = out['gear at the screw']
    out['gear at the screw'] = (g.cut(cyl(3.85, hold[0], hold[1])), m)
    out['wire ring of the bit'] = (tube(3.15, 3.8, hold[0] + 0.05, hold[1] - 0.05), 'spring steel')
    cup = tube(n + 0.05, k['r_out'], zb, -c['off_lid_mm']).fuse([tube(k['r_in'], k['r_out'], -k['lip_mm'], zb), tube(k['bore_r'], k['r_out'], -k['lip_mm'], -k['lip_mm'] + c['lip_mm'])]).removeSplitter()
    e, w = c['flare_mm'], c['wall_mm']
    cup = cup.fuse(Part.makeCone(k['flare_r'], k['r_out'], e, V(0, 0, -k['lip_mm'] - e), Z).cut(Part.makeCone(k['flare_r'] - w, k['r_out'] - w, e, V(0, 0, -k['lip_mm'] - e), Z))).removeSplitter()
    slit = Part.makeBox(2 * k['flare_r'], c['slit_mm'], k['lip_mm'] + e - k['root_mm'], V(0, -c['slit_mm'] / 2.0, -k['lip_mm'] - e))
    for j in range(c['fingers']):
        t = slit.copy()
        t.rotate(V(0, 0, 0), Z, 360.0 * j / c['fingers'])
        cup = cup.cut(t)
    out['cup'] = (cup, 'spring steel')
    # the stop
    s, up, fix = H.STOP, top + H.STOP['plate_mm'], [(b + 7.07, 7.07), (b + 7.07, -7.07), (b - 16.0, 8.0), (b - 16.0, -8.0)]
    sink = lambda x, y, z, d: cyl(1.7, z, z + d, x, y)
    body = out['body'][0]
    saddle = cyl(s['plate_r'], top, up, b).cut(cyl(6.0, top, up, b)).cut(cyl(4.5, top, up, a))
    for x, y in fix:
        body = body.cut(cyl(1.25, hi, top, x, y))
        saddle = saddle.cut(sink(x, y, top, s['plate_mm'])).cut(Part.makeCone(1.5, 3.1, 1.6, V(x, y, up - 1.6), Z))
    out['body'] = (body, 'steel')
    ring = tube(s['ring_bore_r'], s['ring_r'], up, up + s['ring_mm'], b).cut(tube(s['ring_r'] - s['groove_mm'] - 0.1, 40.0, up + s['groove_at_mm'] - 0.6, up + s['groove_at_mm'] + 0.6, b))
    for j in range(s['pin_holes']):
        w = 2.0 * math.pi * j / s['pin_holes']
        ring = ring.cut(cyl(s['pin_d'] / 2.0 + 0.05, up, up + W.GUARD['face_mm'], b + s['pin_r'] * math.cos(w), s['pin_r'] * math.sin(w)))
    # the loose plate in the ring, its rods to the third sliding ring (past the spindle's bearings, whose length of 40 is a guess), the cover behind; drawn with the head ON
    u, (p0, p1) = W.GUARD, W.GUARD['plate_r']
    ring = ring.cut(tube(p0 - u['side_mm'], p1 + u['side_mm'], up + u['face_mm'], up + s['ring_mm'], b))
    plate, cover = tube(p0, p1, up + s['pin_in'], up + s['pin_in'] + u['plate_mm'], b), tube(p0 - u['side_mm'], p1 + u['side_mm'], up + s['ring_mm'] - u['cover_mm'], up + s['ring_mm'], b)
    for j in range(u['rods']):
        w = math.radians(30.0 + 360.0 * j / u['rods'])
        x, y = b + u['rod_r'] * math.cos(w), u['rod_r'] * math.sin(w)
        plate = plate.fuse(cyl(u['rod_d'] / 2.0, up + s['pin_in'] + u['plate_mm'], up + s['ring_mm'] + W.rod_mm(T.balance()['nose_mm']), x, y))
        cover = cover.cut(cyl(u['rod_d'] / 2.0 + 0.1, up, up + 20, x, y))
    out['loose plate with rods'], out['cover of the ring'] = (plate.removeSplitter(), 'steel'), (cover, 'steel')
    for w in (45, 135, 225, 315):
        x, y = b + 28.2 * math.cos(math.radians(w)), 28.2 * math.sin(math.radians(w))
        ring = ring.cut(sink(x, y, up, s['ring_mm'])).cut(Part.makeCone(3.1, 1.5, 1.6, V(x, y, up), Z))
    for j, y in enumerate((s['pin_r'], -s['pin_r'])):
        saddle = saddle.cut(cyl(s['pin_d'] / 2.0, top, up, b, y))
        out['pin of the stop %d' % (j + 1)] = (cyl(s['pin_d'] / 2.0, top, up + s['pin_in'], b, y), 'steel')
    r0, half = s['ring_r'] + 0.1, s['leaf_wide'] / 2.0
    nose = tube(s['ring_r'] - s['groove_mm'], s['ring_r'] + 0.3, up + s['groove_at_mm'] - 0.5, up + s['groove_at_mm'] + 0.5).common(Part.makeBox(9, 2 * half, 30, V(s['ring_r'] - 4, -half, up)))
    leaf = Part.makeBox(s['leaf_mm'], 2 * half, s['leaf_mm'] + s['plate_mm'] + s['groove_at_mm'] + 1.0, V(r0, -half, top - s['leaf_mm']))
    foot = Part.makeBox(s['foot_mm'], 2 * half, s['leaf_mm'], V(r0 - s['foot_mm'], -half, top - s['leaf_mm']))
    hook = leaf.fuse([foot, nose]).cut(cyl(1.3, top - 2, top, r0 - s['foot_mm'] / 2.0)).removeSplitter()
    for j, w in enumerate(s['hooks_deg']):
        t, flat, hole = hook.copy(), Part.makeBox(5, 2 * half + 0.4, s['plate_mm'], V(r0 - 0.02, -half - 0.2, top)), cyl(1.0, top, up, r0 - s['foot_mm'] / 2.0)
        for o in (t, flat, hole):
            o.rotate(V(0, 0, 0), Z, w)
            o.translate(V(b, 0, 0))
        saddle = saddle.cut(flat).cut(hole)
        out['hook %d' % (j + 1)] = (t, 'spring steel')
    # the grooves of this head's place in the rack, and the fork of that place standing in them
    f = E.FORK
    low, long = top + f['low_mm'][size], math.sqrt(s['plate_r'] ** 2 - f['from_axis_mm'] ** 2)
    tz, (tw, th), x0, x1 = low + (f['wide_mm'] - f['tine_mm']) / 2.0, f['outer_mm'], b - f['reach_mm'], b + f['web_at_mm']
    y0, y1, mid = f['from_axis_mm'] + f['floor_gap_mm'], s['plate_r'] + f['rim_gap_mm'], top + s['plate_mm'] / 2.0
    fork = [Part.makeBox(f['web_mm'], 2 * (y1 + tw), th, V(x1, -y1 - tw, mid - th / 2.0))]
    for side in (1, -1):
        bar = lambda a0, a1, z0, h, xa, xb: Part.makeBox(xb - xa, a1 - a0, h, V(xa, a0 if side > 0 else -a1, z0))
        saddle = saddle.cut(bar(f['from_axis_mm'], 40.0, low, f['wide_mm'], b - long - 1, b + long + 1))
        fork += [bar(y0, y1 + 0.1, tz, f['tine_mm'], x0, x1), bar(y1, y1 + tw, mid - th / 2.0, th, x0, x1 + 0.1)]
    out['fork of its place'] = (fork[0].fuse(fork[1:]).removeSplitter(), 'steel')
    out['saddle'], out['ring on the screwdriver'] = (saddle, 'aluminium'), (ring, 'steel')
    out['bar'] = (hexagon(0.0, top + 20.0, b), 'bit')
    return out


def clashes(parts):
    n = sorted(parts)
    return [(a, b, round(v, 3)) for i, a in enumerate(n) for b in n[i + 1:] for v in [parts[a][0].common(parts[b][0]).Volume] if v > 0.01]


def write(folder, h=None, size='M6'):
    import FreeCAD as A
    parts, d = build(h, size), A.newDocument('offset_head')
    for n, (s, m) in parts.items():
        o = d.addObject('Part::Feature', n.replace(' ', '_'))
        o.Label, o.Shape = n, s
        o.addProperty('App::PropertyString', 'MaterialWord').MaterialWord = m
        s.exportStep('%s/%s.step' % (folder, n.replace(' ', '_')))
    d.recompute()
    d.saveAs(folder + '/offset_head.FCStd')
    return parts


if __name__ == '__main__':
    import json
    from robot_mounts.custom import offset_head_guard as W
    got = write(sys.argv[1], size=(sys.argv + ['M6'])[2])
    rho = {'steel': 7850.0, 'gear steel': 7850.0, 'bronze': 8800.0, 'bit': 7850.0, 'spring steel': 7850.0, 'aluminium': 2680.0}
    bad = [n for n, (s, _) in got.items() if not s.isValid() or len(s.Solids) != 1]
    print('parts', len(got), 'not one sound solid:', bad, 'clashes:', clashes(got), 'g: %.0f' % sum(s.Volume * rho[m] * 1e-6 for n, (s, m) in got.items() if n not in W.ON_TOOL and n != 'fork of its place'), 'on the screwdriver %.0f' % sum(got[n][0].Volume * rho['steel'] * 1e-6 for n in W.ON_TOOL))
    json.dump({n: dict(v=[[round(c, 3) for c in p] for p in s.tessellate(0.1)[0]], f=s.tessellate(0.1)[1], m=m) for n, (s, m) in got.items()}, open(sys.argv[1] + '/tri.json', 'w'))
    sys.exit(1 if bad or clashes(got) else 0)
