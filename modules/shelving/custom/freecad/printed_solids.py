"""
@module shelving.custom.freecad.printed_solids

Solids of shelving.custom.bar_parts, laid as they are printed. Runs INSIDE FreeCAD's python and holds no size of its own:

    python printed_solids.py parts.json out_dir

Checks: every part one valid closed solid that goes into the printer; none in another where they stand; every screw passes the parts it goes through. Alike parts are written once, with their number.
Writes one STL a shape, assembly.step, and report.json. Exit 1 when anything is wrong.
"""
import json
import os
import sys

import FreeCAD as App
import MeshPart
import Part

V = App.Vector
BIG = 200.0


def axis(k):
    return V(*[1.0 if i == k else 0.0 for i in range(3)])


def region(tree, length):
    """an outline tree of mech.custom.families.extrusion_lattice as a prism along z"""
    k = tree[0]
    if k == 'hp':                                               # nx x + ny y + d <= 0
        s = Part.makeBox(BIG, 2 * BIG, length, V(-BIG, -BIG, 0))
        s = s.copy()
        s.rotate(V(0, 0, 0), V(0, 0, 1), App.Vector(1, 0, 0).getAngle(V(tree[1], tree[2], 0)) * 57.29577951308232 * (1 if tree[2] >= 0 else -1))
        s.translate(V(-tree[1] * tree[3], -tree[2] * tree[3], 0))
        return s
    if k == 'box':
        return Part.makeBox(tree[2] - tree[1], tree[4] - tree[3], length, V(tree[1], tree[3], 0))
    if k == 'circle':
        return Part.makeCylinder(tree[3], length, V(tree[1], tree[2], 0))
    if k == 'not-circle':
        return Part.makeBox(2 * BIG, 2 * BIG, length, V(-BIG, -BIG, 0)).cut(Part.makeCylinder(tree[3], length, V(tree[1], tree[2], 0)))
    out = region(tree[1][0], length)
    for c in tree[1][1:]:
        s = region(c, length)
        if s is None:                                          # nothing there: None stands for an empty region
            if k == 'and':
                return None
            continue
        if out is None:
            if k == 'or':
                out = s
            continue
        try:
            out = out.common(s) if k == 'and' else out.fuse(s) if k == 'or' else out.cut(s)
        except ValueError as exc:                               # FreeCAD says 'Null shape' when nothing is left; bar() checks the area of the whole
            if 'Null shape' not in str(exc):
                raise
            out = None
            continue
        if out.isNull() or not out.Solids:
            out = None
    return out


def bar(q, made):
    lo, hi, k = q['lo'], q['hi'], q['axis']
    length = hi[k] - lo[k]
    key = round(length, 4)
    if key not in made:
        made[key] = region(q['tree'], length).removeSplitter()
        got = made[key].Volume / length
        if abs(got / q['area_mm2'] - 1) > 0.002:
            raise ValueError('outline: %.2f mm2, the section says %.2f' % (got, q['area_mm2']))
    s = made[key].copy()
    if k == 0:
        s.rotate(V(0, 0, 0), V(0, 1, 0), 90)
    if k == 1:
        s.rotate(V(0, 0, 0), V(1, 0, 0), 90)
    b = s.BoundBox
    s.translate(V(lo[0] - b.XMin, lo[1] - b.YMin, lo[2] - b.ZMin))
    return s


def boxes(bx):
    out = None
    for (a, b), (c, d), (e, f) in bx:
        s = Part.makeBox(b - a, d - c, f - e, V(a, c, e))
        out = s if out is None else out.fuse(s)
    return out.removeSplitter()


def cyl(at, k, d, lo, hi):
    p = [0.0 if i == k else at[i] for i in range(3)]
    p[k] = lo
    return Part.makeCylinder(d / 2.0, hi - lo, V(*p), axis(k))


def cut_of(c):
    if c[0] == 'cyl':
        return cyl(c[1], c[2], c[3], c[4], c[5])
    _, at, thin, long_, w, l, lo, hi = c
    ends = []
    for s in (-1, 1):
        p = list(at)
        p[long_] += s * (l - w) / 2.0
        ends.append(cyl(p, thin, w, lo, hi))
    r = [None] * 3
    r[thin], r[long_], r[3 - thin - long_] = (lo, hi), (at[long_] - (l - w) / 2.0, at[long_] + (l - w) / 2.0), (at[3 - thin - long_] - w / 2.0, at[3 - thin - long_] + w / 2.0)
    return boxes([r]).fuse(ends)


def lay(s, up):
    s = s.copy()
    turn = {'+z': None, '-z': (V(1, 0, 0), 180), '+x': (V(0, 1, 0), -90), '-x': (V(0, 1, 0), 90), '+y': (V(1, 0, 0), 90), '-y': (V(1, 0, 0), -90)}[up]
    if turn:
        s.rotate(V(0, 0, 0), *turn)
    b = s.BoundBox
    if b.YLength > b.XLength:
        s.rotate(V(0, 0, 0), V(0, 0, 1), 90)
        b = s.BoundBox
    s.translate(V(-b.XMin, -b.YMin, -b.ZMin))
    return s


def alike(a, b):
    if abs(a.Volume - b.Volume) > 0.01 * a.Volume ** 0.5 or any(abs(getattr(a.BoundBox, k) - getattr(b.BoundBox, k)) > 0.1 for k in ('XLength', 'YLength', 'ZLength')):
        return False
    b = b.copy()
    for _ in range(2):
        if abs(a.common(b).Volume - a.Volume) < 1e-3 * a.Volume:
            return True
        b.rotate(V(0, 0, 0), V(0, 0, 1), 180)                      # turned half round on the plate it is the same part
        c = b.BoundBox
        b.translate(V(-c.XMin, -c.YMin, -c.ZMin))
    return False


def main(given, out):
    os.makedirs(out, exist_ok=True)
    with open(given) as f:
        g = json.load(f)
    made, solid, wrong, groups = {}, {}, [], []
    for p in g['parts']:
        s = bar(p['bar'], made) if 'bar' in p else boxes(p['boxes'])
        for c in p['cuts']:
            s = s.cut(cut_of(c))
        s = s.removeSplitter()
        solid[p['name']] = s
        if not s.isValid() or (len(s.Solids) != 1 and p['kind'] != 'pad'):
            wrong.append('%s: %d solids, valid %s' % (p['name'], len(s.Solids), s.isValid()))
        for one in (s.Solids if p['kind'] == 'pad' else [s]):
            q = lay(one, p['up'])
            hit = next((h for h in groups if h['kind'] == p['kind'] and alike(h['shape'], q)), None)
            if hit:
                hit['names'].append(p['name'])
            else:
                groups.append(dict(kind=p['kind'], shape=q, names=[p['name']]))
    names = sorted(solid)
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            if solid[a].BoundBox.intersect(solid[b].BoundBox):
                v = solid[a].common(solid[b]).Volume
                if v > 0.01:
                    wrong.append('%s in %s, %.2f mm3' % (a, b, v))
    for s in g['screws']:
        c = cyl(s['at'], s['axis'], s['d'], s['lo'] - 0.5, s['hi'] + 0.5)
        for n in s['through']:
            v = solid[n].common(c).Volume
            if v > 0.01:
                wrong.append('a screw at %s is stopped by %s, %.2f mm3' % (s['at'], n, v))
    rep, count = [], {}
    for h in groups:
        b, room = h['shape'].BoundBox, g['room_mm']
        x, y = sorted((b.XLength, b.YLength), reverse=True)
        if x > room[0] or y > room[1] or b.ZLength > room[2]:
            wrong.append('%s does not go into the printer: %.1f x %.1f x %.1f' % (h['kind'], x, y, b.ZLength))
        mesh = MeshPart.meshFromShape(Shape=h['shape'], LinearDeflection=0.05, AngularDeflection=0.3)
        if not mesh.isSolid():
            wrong.append('%s: open mesh' % h['kind'])
        count[h['kind']] = count.get(h['kind'], 0) + 1
        f = '%s_%d__print_%d.stl' % (h['kind'].replace(' ', '_'), count[h['kind']], len(h['names']))
        mesh.write('%s/%s' % (out, f))
        rep.append(dict(file=f, count=len(h['names']), size_mm=[round(v, 2) for v in (b.XLength, b.YLength, b.ZLength)], volume_mm3=round(h['shape'].Volume, 1), names=h['names']))
    Part.makeCompound([solid[n] for n in names]).exportStep(out + '/assembly.step')
    with open(out + '/report.json', 'w') as f:
        json.dump(dict(files=rep, wrong=wrong, parts=len(names), screws=len(g['screws'])), f, indent=1)
    print('%d parts, %d shapes, %d screws; %s' % (sum(r['count'] for r in rep), len(rep), len(g['screws']), 'WRONG: ' + '; '.join(wrong[:12]) if wrong else 'all checks pass'))
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
