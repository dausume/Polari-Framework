"""
@module shelving.custom.freecad.printed_unit_parts

The solid parts of shelving.custom.printed_unit, and the checks that need real solids. Runs INSIDE FreeCAD's python; it reads the
sizes from a file and holds none of its own:

    python printed_unit_parts.py sizes.json out_dir      (sizes.json: {"unit": {...}, "screw": {...}, "room_mm": [x, y, z]})

Unit frame, mm: x forward (0 = front face, the unit lies behind it), y across (0 = middle), z up from the table. Writes one STL a
part, laid as it is printed, the assembly as STEP, and report.json. Threads are not here: the screw is a plain cylinder with its head.
"""
import json
import math
import os
import sys

import FreeCAD as App
import MeshPart
import Part

V = App.Vector


def box(x0, x1, y0, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(x, y, z0, z1, d):
    return Part.makeCylinder(d / 2.0, z1 - z0, V(x, y, z0))


def mirror(s):
    return s.mirror(V(0, 0, 0), V(0, 1, 0))


def build(u, w):
    """All columns: one column's parts set side by side, each pair of neighbours' sides made one middle. -> as column()"""
    one, bolts, at = column(u, w)
    n, step = int(u['columns']), u['inside_w'] + 2 * (u['drawer_wall'] + u['play_side'] + u['side_t'])
    parts, screws = {}, []
    move = lambda s, k: (lambda c: (c.translate(V(0, (k - (n - 1) / 2.0) * step, 0)), c)[1])(s.copy())
    for k in range(n):
        for name, s in one.items():
            if not name.startswith('side'):
                parts['%s, column %d' % (name, k + 1)] = move(s, k)
        screws += [move(s, k) for s in bolts]
        if k:
            parts['middle %d' % k] = move(one['side left'], k - 1).fuse(move(one['side right'], k)).removeSplitter()
    parts['side right'], parts['side left'] = move(one['side right'], 0), move(one['side left'], n - 1)
    return parts, screws, at


def dovetail(f, y0, y1, zc, grow):
    """The rail on a drawer's front (grow 0) or the groove for it in the plate (grow = play): narrow at the drawer, wide in front, 45 degrees."""
    a, b, x = f['rail_mouth'] / 2.0 + grow, f['rail_wide'] / 2.0 + grow, f['rail_out'] + grow
    wire = Part.makePolygon([V(-0.01, y0, zc - a), V(x, y0, zc - b), V(x, y0, zc + b), V(-0.01, y0, zc + a), V(-0.01, y0, zc - a)])
    return Part.Face(wire).extrude(V(0, y1 - y0, 0))


def front_plate(f, zc):
    """A framed front with a sunk middle and a bar pull, its back at x = 0."""
    w, h, t = f['plate_w'] / 2.0, f['plate_h'] / 2.0, f['plate_t']
    p = box(0, t, -w, w, zc - h, zc + h).cut(box(t - f['sunk'], t + 1, -w + f['frame'], w - f['frame'], zc - h + f['frame'], zc + h - f['frame']))
    for sy in (1, -1):                                      # the mitre lines of the frame, corner to corner
        for sz in (1, -1):
            m = box(t - f['mitre'], t + 1, -1, f['frame'] * math.sqrt(2) + 1, -f['mitre'] / 2, f['mitre'] / 2)
            m.rotate(V(0, 0, 0), V(1, 0, 0), {(1, 1): 225, (1, -1): 135, (-1, 1): -45, (-1, -1): 45}[(sy, sz)])
            m.translate(V(0, sy * w, zc + sz * h))
            p = p.cut(m)
    inner, outer, bh = f['bar_long'] / 2.0, f['bar_long'] / 2.0 + f['post'], f['bar_h'] / 2.0
    out = t + f['clear']
    pull = box(t - f['sunk'], out + f['bar_t'], -outer, outer, zc - bh, zc + bh).cut(box(0, out, -inner, inner, zc - bh - 1, zc + bh + 1))
    return p.fuse(pull).cut(dovetail(f, -w - 1, w + 1, zc, f['rail_play'])).removeSplitter()


def column(u, w):
    """-> (parts {name: solid in place, everything shut}, screws [solids], places). w: the screw and nut as stated."""
    f = u.get('front')
    box_w = u['inside_w'] + 2 * u['drawer_wall']
    box_l = u['inside_d'] + u['drawer_front'] + u['drawer_wall']
    box_h = u['inside_h'] + u['drawer_floor']
    pitch, length = box_h + 2 * u['play_up'], box_l + u['tail']
    depth = length + u['end_gap'] + u['back_t'] + u['back_play'] + u['back_rim']
    side_h = u['land_t'] + u['drawers'] * pitch
    yi = box_w / 2.0 + u['play_side']                       # inner face of a side
    yo, yg = yi + u['side_t'], yi + u['flange_out']         # outer face, bottom of the groove
    zs, zt = u['sole_t'], u['sole_t'] + side_h              # bottom and top of the sides
    hb = box_w / 2.0
    parts = {}
    # ---- side, with grooves, the mouth, the channel for the back, nut slots and holes
    side = box(-depth, 0, yi, yo, zs, zt)
    tall, plain = u['flange_t'] + u['step'] + 2 * u['play_up'], u['flange_t'] + 2 * u['play_up']
    lows = [zs + u['land_t'] + i * pitch for i in range(int(u['drawers']))]
    held = u['stop'] == 'fixed'
    if not held:                                            # no stop: the groove runs out at the front as high as it is behind
        plain = tall = u['flange_t'] + 2 * u['play_up']
    for z in lows:
        side = side.cut(box(-depth, -u['mouth'], yi - 1, yg, z, z + tall)).cut(box(-u['mouth'] - 1, 1, yi - 1, yg, z, z + plain))
    xb = -(length + u['end_gap'])                           # front face of the channel
    side = side.cut(box(xb - u['back_t'] - u['back_play'], xb, yi - 1, yg, zs - 1, zt + 1))
    ny = yi + w['slot_af'] / 2.0                            # the nut lies flush with the side's inner face
    below = [dict(x=x, sole=sole) for x, sole in w['sole_screws']]
    holes = [(p['x'], 'low') for p in below] + [(x, 'high') for x in w['top_screws']]
    for x, end in holes:
        a, b = ((zs + w['ledge'], zs + w['ledge'] + w['slot_h']) if end == 'low' else (zt - w['ledge'] - w['slot_h'], zt - w['ledge']))
        half = w['slot_af'] / 2.0
        side = side.cut(box(x - half, x + half, yi - 1, yi + w['slot_af'], a, b))
        if w.get('crush'):
            proud, wide, long_, back = w['crush']
            p, r = (b - proud, b + 0.01) if end == 'low' else (a - 0.01, a + proud)
            side = side.fuse(box(x - wide / 2.0, x + wide / 2.0, yi + back - long_ / 2.0, yi + back + long_ / 2.0, p, r))
        side = side.cut(cyl(x, ny, zs - 1, zs + w['reach'], w['hole_d']) if end == 'low' else cyl(x, ny, zt - w['reach'], zt + 1, w['hole_d']))
    parts['side left'], parts['side right'] = side, mirror(side)
    # ---- soles and top
    front, rear = box(-u['foot_lap'], u['foot'], -yo, yo, 0, zs), box(-depth, -u['foot_lap'], -yo, yo, 0, zs)
    if u['rib_t']:                                          # ribs inside each side and a lug before it; clear of the back's channel
        assert u['rib_h'] < w['ledge'], 'the ribs would stand before the nut slots'
        lap, back_x, rh, p = u['foot_lap'], xb - u['back_t'] - u['back_play'], zs + u['rib_h'], u['rib_play']
        for sy in (1, -1):
            a, b = sorted((sy * (yi - p), sy * (yi - p - u['rib_t'])))
            front = front.fuse(box(-lap, 0, a, b, zs - 1, rh))
            rear = rear.fuse(box(xb + p, -lap, a, b, zs - 1, rh))
            a, b = sorted((sy * (yi - p - u['rib_t']), sy * yo))
            front = front.fuse(box(p, p + u['rib_t'], a, b, zs - 1, rh))
        front, rear = front.removeSplitter(), rear.removeSplitter()
    top = box(-depth, f['top_over'] if f else 0, -yo, yo, zt, zt + u['top_t'])
    screws = []
    for x, end in holes:
        for sy in (1, -1):
            y = sy * ny
            if end == 'low':
                hole = cyl(x, y, -1, zs + 1, w['hole_d']).fuse(cyl(x, y, -1, u['head_h'], w['sink_d']))
                front, rear = (front.cut(hole), rear) if x > -u['foot_lap'] else (front, rear.cut(hole))
                screws.append(cyl(x, y, 0, u['head_h'], u['head_d']).fuse(cyl(x, y, 0, u['head_h'] + w['length'], w['d'])))
            else:
                h = zt + u['top_t']
                top = top.cut(cyl(x, y, zt - 1, h + 1, w['hole_d']).fuse(cyl(x, y, h - u['head_h'], h + 1, w['sink_d'])))
                screws.append(cyl(x, y, h - u['head_h'], h, u['head_d']).fuse(cyl(x, y, h - u['head_h'] - w['length'], h, w['d'])))
    parts.update({'front sole': front, 'rear sole': rear, 'top': top})
    parts['back'] = box(xb - u['back_t'] - u['back_play'] / 2.0, xb - u['back_play'] / 2.0, -hb - u['flange_out'] + u['play_side'] / 2.0,
                        hb + u['flange_out'] - u['play_side'] / 2.0, zs, zt - u['play_up'])
    # ---- drawers: box, tail walls, flange all along, higher by the step on the tail
    for i, z in enumerate(lows):
        z0 = z + u['play_up']
        d = box(-box_l, 0, -hb, hb, z0, z0 + box_h)
        d = d.cut(box(-box_l + u['drawer_wall'], -u['drawer_front'], -hb + u['drawer_wall'], hb - u['drawer_wall'], z0 + u['drawer_floor'], z0 + box_h + 1))
        if u['grip_long']:
            mid, top_z = -u['drawer_front'] - u['inside_d'] / 2.0, z0 + box_h - u['grip_strap']
            d = d.cut(box(mid - u['grip_long'] / 2.0, mid + u['grip_long'] / 2.0, -hb - 1, hb + 1, top_z - u['grip_high'], top_z))
        for sy in (1, -1):
            a, b = sorted((sy * hb, sy * (hb - u['drawer_wall'])))
            d = d.fuse(box(-length, -box_l + 1, a, b, z0, z0 + box_h))
            a, b = sorted((sy * (hb - 1), sy * (hb + u['flange_out'])))
            d = d.fuse(box(-length, 0, a, b, z0, z0 + u['flange_t']))
            if held:
                d = d.fuse(box(-length, -box_l - u['mouth'], a, b, z0, z0 + u['flange_t'] + u['step']))
        if u['fin_t']:
            d = d.fuse(box(-length, -box_l + 1, -u['fin_t'] / 2.0, u['fin_t'] / 2.0, z0, z0 + u['fin_h']))
        if f:
            zc = z0 + box_h - f['plate_h'] / 2.0
            d = d.fuse(dovetail(f, -hb, hb, zc, 0.0))
            parts['front %d' % (i + 1)] = front_plate(f, zc)
        parts['drawer %d' % (i + 1)] = d.removeSplitter()
    return parts, screws, dict(box_l=box_l, length=length, depth=depth, height=zt + u['top_t'], lows=lows, box_h=box_h)


def overlap(a, b):
    return a.common(b).Volume


def lay(name, s):
    """As it is printed: turned and set down at 0, 0, 0."""
    s = s.copy()
    if name.startswith(('side', 'middle')):
        s.rotate(V(0, 0, 0), V(0, 1, 0), 90)                # front edge down, the drawer's way up
    elif name.startswith('back'):
        s.rotate(V(0, 0, 0), V(0, 1, 0), 90)
    elif name.startswith('front ') and 'sole' not in name:
        s.rotate(V(0, 0, 0), V(0, 1, 0), -90)               # on its back, the bar on top
    b = s.BoundBox
    s.translate(V(-b.XMin, -b.YMin, -b.ZMin))
    return s


def main(sizes, out):
    os.makedirs(out, exist_ok=True)
    with open(sizes) as f:
        given = json.load(f)
    u, w, room = given['unit'], given['screw'], given['room_mm']
    parts, screws, at = build(u, w)
    names = sorted(parts)
    rep = dict(places={k: v for k, v in at.items()}, parts={}, checks={})
    for n in names:
        s = lay(n, parts[n])
        b = s.BoundBox
        mesh = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.05, AngularDeflection=0.2)
        mesh.write('%s/%s.stl' % (out, n.replace(',', '').replace(' ', '_')))
        x, y = sorted((b.XLength, b.YLength), reverse=True)
        rep['parts'][n] = dict(size_mm=[b.XLength, b.YLength, b.ZLength], volume_mm3=s.Volume, valid=s.isValid(), solids=len(s.Solids), closed_mesh=mesh.isSolid(),
                               fits=x <= room[0] + 1e-6 and y <= room[1] + 1e-6 and b.ZLength <= room[2] + 1e-6)
    c = rep['checks']
    c['shut: parts overlap'] = {'%s | %s' % (a, b): overlap(parts[a], parts[b]) for i, a in enumerate(names) for b in names[i + 1:] if overlap(parts[a], parts[b]) > 1e-6}
    if u['rib_t']:
        def pushed(dx, dy):
            s = parts['side left'].copy()
            s.translate(V(dx, dy, 0))
            return sum(overlap(s, parts[n]) for n in names if 'sole' in n)
        c['side held by the ribs'] = {'pushed 1 mm forward': pushed(1.0, 0), 'pushed 1 mm inward': pushed(0, -1.0)}
    c['screws overlap plates'] = {n: sum(overlap(parts[n], s) for s in screws) for n in names if sum(overlap(parts[n], s) for s in screws) > 1e-6}
    fronts = [n for n in names if n.startswith('front ') and 'sole' not in n]
    still = Part.makeCompound([parts[n] for n in names if not n.startswith('drawer') and n not in fronts])
    nob = Part.makeCompound([parts[n] for n in names if not n.startswith('drawer') and not n.startswith(('back', 'top')) and n not in fronts])
    for n in [n for n in names if n.startswith('drawer')]:
        mate = n.replace('drawer', 'front')
        def moved(dx, dz=0.0, dy=0.0, whole=False):
            s = Part.makeCompound([parts[n], parts[mate]]) if whole and mate in parts else parts[n].copy()
            s.translate(V(dx, dy, dz))
            return s
        go = at['box_l']
        c[n] = {
            'slides out freely, worst overlap': max(overlap(moved(go * k / 20.0, whole=True), still) for k in range(21)),
            'overlap 1 mm past the stop': overlap(moved(go + 1.0), still),
            'overlap lifted 1 mm when out': overlap(moved(go, 1.0), still), 'overlap dropped 1 mm when out': overlap(moved(go, -1.0), still),
            'overlap pushed 1 mm sideways when out': overlap(moved(go, 0, 1.0), still),
            'overlap pushed 3 mm back when shut': overlap(moved(-3.0), still),
            'goes in from behind, worst overlap': max(overlap(moved(-at['depth'] * k / 20.0), nob) for k in range(21))}
        # the same drawer pulled out drooping as far as its play lets it: does the step still catch?
        s = moved(go + 1.0)
        s.rotate(V(0, 0, at['lows'][int(n.split()[1].strip(',')) - 1]), V(0, 1, 0), math.degrees(math.atan2(2 * u['play_up'], u['tail'])))
        c[n]['overlap 1 mm past the stop, drooping'] = overlap(s, still)
    wrong = [n for n, p in rep['parts'].items() if not (p['valid'] and p['solids'] == 1 and p['closed_mesh'] and p['fits'])]
    wrong += [k for k in ('shut: parts overlap', 'screws overlap plates') if c[k]]
    for n in [n for n in names if n.startswith('drawer')]:
        wrong += ['%s: %s' % (n, k) for k, v in c[n].items() if (v > 1e-6) == (k.endswith('worst overlap') or (u['stop'] == 'none' and 'past the stop, drooping' not in k and 'past the stop' in k))
                  and not (u['stop'] == 'none' and 'drooping' in k)]      # free ways are free, stops stop
    wrong += ['side not held: %s' % k for k, v in c.get('side held by the ribs', {}).items() if v <= 1e-6]
    rep['wrong'] = wrong
    comp = Part.makeCompound([parts[n] for n in names] + screws)
    comp.exportStep(out + '/unit.step')
    shown = {n: parts[n] for n in names}
    for k, n in enumerate([n for n in names if n.startswith('drawer')]):      # one of the top layer right out, one of the lower half way
        share = {len(at['lows']) * int(u['columns']) - 1: 1.0, 0: 0.5}.get(k, 0.0)
        s = parts[n].copy()
        s.translate(V(at['box_l'] * share, 0, 0))
        shown[n] = s
        mate = n.replace('drawer', 'front')
        if mate in parts:
            q = parts[mate].copy()
            q.translate(V(at['box_l'] * share, 0, 0))
            shown[mate] = q
    for n, s in shown.items():
        MeshPart.meshFromShape(Shape=s, LinearDeflection=0.1, AngularDeflection=0.3).write('%s/shown_%s.stl' % (out, n.replace(',', '').replace(' ', '_')))
    with open(out + '/report.json', 'w') as f:
        json.dump(rep, f, indent=1)
    print('wrong: %s' % wrong if wrong else 'all %d parts and their checks pass' % len(names))
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
