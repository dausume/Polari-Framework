"""@module mech.custom.freecad.regenerate_geometry_compare
Run with FreeCADCmd by regenerate_reference: GEOM_A, GEOM_B = two FCStd files, GEOM_OUT = json. Every shape-bearing
object is compared by name: volume, area, face / edge / vertex counts, bounding box, placement (relative 1e-6)."""
import json, os
import FreeCAD as A
def one(s, name, typ, place):
    bb = s.BoundBox
    try: vol = s.Volume
    except Exception: vol = 0.0
    return dict(type=typ, vol=vol, area=s.Area, faces=len(s.Faces), edges=len(s.Edges), verts=len(s.Vertexes),
                bb=[bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax], place=place)
def sig(path):
    if path.lower().endswith('.step'):  # a STEP is compared as one shape plus its solids in volume order
        import Part
        s = Part.Shape(); s.read(path)
        out = {'whole': one(s, 'whole', 'step', [])}
        for i, x in enumerate(sorted(s.Solids, key=lambda x: (x.Volume, x.Area))):
            out['solid-%d' % i] = one(x, '', 'solid', [])
        return out, len(out)
    d = A.openDocument(path); out = {}
    for o in d.Objects:
        s = getattr(o, 'Shape', None)
        if s is None or s.isNull():
            continue
        bb = s.BoundBox
        try: vol = s.Volume
        except Exception: vol = 0.0
        out[o.Name] = dict(type=o.TypeId, vol=vol, area=s.Area, faces=len(s.Faces), edges=len(s.Edges), verts=len(s.Vertexes),
                           bb=[bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax],
                           place=[round(x, 9) for x in list(o.Placement.Base) + list(o.Placement.Rotation.Q)] if hasattr(o, 'Placement') else [])
    n = len(d.Objects); A.closeDocument(d.Name); return out, n
a, na = sig(os.environ['GEOM_A']); b, nb = sig(os.environ['GEOM_B'])
def close(x, y, tol=1e-6): return abs(x - y) <= tol * max(1.0, abs(x), abs(y))
diff = []
for k in sorted(set(a) | set(b)):
    if k not in a or k not in b:
        diff.append([k, 'only in ' + ('reference' if k in a else 'regenerated')]); continue
    x, y = a[k], b[k]
    bad = [f for f in ('vol', 'area') if not close(x[f], y[f])] + [f for f in ('faces', 'edges', 'verts', 'type') if x[f] != y[f]]
    if not all(close(p, q) for p, q in zip(x['bb'], y['bb'])): bad.append('bbox')
    if len(x['place']) != len(y['place']) or not all(close(p, q, 1e-7) for p, q in zip(x['place'], y['place'])): bad.append('placement')
    if bad: diff.append([k, bad, {f: [x[f], y[f]] for f in bad if f in x and f not in ('bb', 'place')}])
json.dump(dict(objects_ref=na, objects_new=nb, shapes_ref=len(a), shapes_new=len(b), same=not diff and na == nb, diff=diff[:12]),
          open(os.environ['GEOM_OUT'], 'w'))
