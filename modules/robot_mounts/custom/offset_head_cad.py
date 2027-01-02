"""
@module robot_mounts.custom.offset_head_cad

The flat head of offset_head drawn part by part in FreeCAD: body (back plate and rim in one), lid, three gears, bushes, the middle gear's pin, the short bar for the screwdriver's bit holder. Runs only where FreeCAD is: python offset_head_cad.py <folder> writes offset_head.FCStd and one STEP a part.
The screw's side looks down (-z), the screwdriver stands on +z at x = beside_mm. z 0 is the lid's outside. build() -> {name: (shape, material word)}; clashes(parts) -> pairs that cut each other.
The press on the bit goes into the body, which is one piece; the lid only holds the lower journals. Three screws: M4 through the middle gear's pin, two M3 in ears on the screwdriver's half, where there is room. NOT drawn: the stop on the screwdriver's nose, chamfers, grease hole.
"""
import sys


def build(h=None):
    import FreeCAD as A
    import Part
    from robot_mounts.custom import offset_head as H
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
    out['bit'] = (hexagon(-q['bit_out_mm'], h['bit_in'], 0.0), 'bit')
    out['bar'] = (hexagon(0.0, top + 20.0, b), 'bit')
    return out


def clashes(parts):
    n = sorted(parts)
    return [(a, b, round(v, 3)) for i, a in enumerate(n) for b in n[i + 1:] for v in [parts[a][0].common(parts[b][0]).Volume] if v > 0.01]


def write(folder, h=None):
    import FreeCAD as A
    parts, d = build(h), A.newDocument('offset_head')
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
    got = write(sys.argv[1])
    rho = {'steel': 7850.0, 'gear steel': 7850.0, 'bronze': 8800.0, 'bit': 7850.0}
    bad = [n for n, (s, _) in got.items() if not s.isValid() or len(s.Solids) != 1]
    print('parts', len(got), 'not one sound solid:', bad, 'clashes:', clashes(got), 'g: %.0f' % sum(s.Volume * rho[m] * 1e-6 for s, m in got.values()))
    json.dump({n: dict(v=[[round(c, 3) for c in p] for p in s.tessellate(0.1)[0]], f=s.tessellate(0.1)[1], m=m) for n, (s, m) in got.items()}, open(sys.argv[1] + '/tri.json', 'w'))
    sys.exit(1 if bad or clashes(got) else 0)
