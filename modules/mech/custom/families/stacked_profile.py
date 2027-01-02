"""
@module mech.custom.families.stacked_profile

GENERATOR 'stacked-profile': a part as a STACK OF FLAT LAYERS, each an outline of lines and circular arcs, LESS round holes (straight or tapered: countersinks, drill points, chamfered hole mouths) from any side, LESS cuts that are stacks themselves, from another side. Plates, blocks, brackets, rings, flanges, all that is milled or cut from above, pockets and steps too. Dustin 2027-01-01: as many parts as
possible as math shapes, a part being an instance, a generator's name and a few numbers; every generator gives FreeCAD; the original stays as a FreeCAD file to compare with.

  recipe   dict(schema, generator_version, family_id, name, units 'mm', frame dict(origin_mm, x, z), layers [dict(z0, z1, regions [[loop, ...], ...])], holes [dict(at, way, d, d_end, long)], cuts [dict(frame, layers)], source)
           frame: x and z unit vectors, y = z x x. A region's first loop is its outline, the rest are holes in it. holes in the part's frame: from `at` along `way`, d there, d_end at the other end. A cut has a frame of its own, in the part's space.
           loop    [['O', x, y, r]] a whole circle, or [[x, y], step, step, ...] from a start: ['L', x, y] a line to, ['A', x, y, cx, cy, s] an arc to, round cx, cy, s 1 left (counterclockwise), -1 right; it must end where it began
  normalize(recipe)          checks it, or says what is wrong             volume(recipe)   mm3, by formula, WITHOUT FreeCAD: of the layers alone, holes and cuts not taken off
  revision(recipe)           one name for one shape                       weigh(recipe)    bytes of the recipe, written short
  shape(recipe), build(doc, recipe)    FreeCAD: the exact solid; the same as native objects in a document (no Python needed to open it again)
  recognise(shape, name, source)       FreeCAD: READS the numbers off a solid -> (recipe, report). Tries every main direction, keeps the one that leaves least. report says what is left over, mm3 each way, by analytic_profile.compare; nothing is hidden
NOT held: threads, chamfers along an outline, rounded edges lying across the layers, curves that are neither line nor circle (then recognise says so and gives no recipe).
"""
import copy
import hashlib
import json
import math
import re

SCHEMA, VERSION, FAMILY = 'polari.stacked-profile.v1', 'stacked-profile-1', 'stacked-profile'
TOL = 1e-6
ROUND = 7


def _num(v, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or abs(v) > 1e5:
        raise ValueError('%s: a number of mm within 100 m' % what)
    return round(float(v), ROUND) + 0.0


def _vec(v, n, what):
    if not isinstance(v, (list, tuple)) or len(v) != n:
        raise ValueError('%s: %d numbers' % (what, n))
    return [_num(x, what) for x in v]


def _unit(v, what):
    if not isinstance(v, (list, tuple)) or len(v) != 3 or any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in v) or abs(math.hypot(*v) - 1) > 1e-9:
        raise ValueError('%s: a unit vector' % what)
    return [float(x) + 0.0 for x in v]


def _loop(loop, what):
    if not isinstance(loop, (list, tuple)) or not loop:
        raise ValueError('%s: an empty loop' % what)
    if loop[0][0] == 'O':
        x, y, r = _vec(loop[0][1:], 3, what)
        if len(loop) != 1 or r <= TOL:
            raise ValueError('%s: a whole circle stands alone and has a radius' % what)
        return [['O', x, y, r]]
    at = start = _vec(loop[0], 2, what)
    out = [at]
    for s in loop[1:]:
        if s[0] == 'L' and len(s) == 3:
            to = _vec(s[1:], 2, what)
            out.append(['L'] + to)
        elif s[0] == 'A' and len(s) == 6 and s[5] in (1, -1):
            x, y, cx, cy = _vec(s[1:5], 4, what)
            to = [x, y]
            if abs(math.dist(at, (cx, cy)) - math.dist(to, (cx, cy))) > 1e-5:
                raise ValueError('%s: an arc whose two ends are not equally far from its middle' % what)
            out.append(['A', x, y, cx, cy, s[5]])
        else:
            raise ValueError("%s: a step is ['L', x, y] or ['A', x, y, cx, cy, 1 or -1]" % what)
        if math.dist(at, to) <= TOL:
            raise ValueError('%s: a step of no length' % what)
        at = to
    if len(out) < 3 or math.dist(at, start) > 1e-5:
        raise ValueError('%s: a loop ends where it began' % what)
    return out


def _stack(recipe, what):
    f = recipe['frame']
    x, z = _unit(f['x'], what + ' frame x'), _unit(f['z'], what + ' frame z')
    if abs(sum(a * b for a, b in zip(x, z))) > 1e-9:
        raise ValueError(what + ' frame: x square to z')
    layers, top = [], None
    for i, l in enumerate(recipe['layers']):
        z0, z1 = _num(l['z0'], '%s layer %d' % (what, i)), _num(l['z1'], '%s layer %d' % (what, i))
        if z1 - z0 <= TOL or (top is not None and z0 < top - TOL) or not l['regions']:
            raise ValueError('%s layer %d: has a height and a region, and begins where the one below ends or above' % (what, i))
        layers.append(dict(z0=z0, z1=z1, regions=[[_loop(c, '%s layer %d' % (what, i)) for c in r] for r in l['regions']]))
        top = z1
    if not layers:
        raise ValueError(what + ': no layer')
    return dict(frame=dict(origin_mm=_vec(f['origin_mm'], 3, what + ' frame origin'), x=x, z=z), layers=layers)


def normalize(recipe):
    keys = {'schema', 'generator_version', 'family_id', 'name', 'units', 'frame', 'layers', 'holes', 'cuts', 'source'}
    if not isinstance(recipe, dict) or set(recipe) != keys or (recipe['schema'], recipe['generator_version'], recipe['family_id'], recipe['units']) != (SCHEMA, VERSION, FAMILY, 'mm'):
        raise ValueError('stacked-profile: a recipe states %s' % ', '.join(sorted(keys)))
    if not isinstance(recipe['name'], str) or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_-]{0,79}', recipe['name']):
        raise ValueError('stacked-profile: a plain name')
    holes = []
    for h in recipe['holes']:
        d, e, long = _num(h['d'], 'hole'), _num(h['d_end'], 'hole'), _num(h['long'], 'hole')
        if min(d, e) < 0 or max(d, e) <= TOL or long <= TOL:
            raise ValueError('hole: a width and a length over 0')
        holes.append(dict(at=_vec(h['at'], 3, 'hole'), way=_unit(h['way'], 'hole way'), d=d, d_end=e, long=long))
    return dict(schema=SCHEMA, generator_version=VERSION, family_id=FAMILY, name=recipe['name'], units='mm', holes=holes, cuts=[_stack(c, 'cut %d' % i) for i, c in enumerate(recipe['cuts'])], source=copy.deepcopy(recipe['source']), **_stack(recipe, 'part'))


def short(recipe):
    return json.dumps(normalize(recipe), separators=(',', ':'), sort_keys=True, allow_nan=False)


def revision(recipe):
    """of the shape alone: its name and source do not count"""
    r = normalize(recipe)
    return hashlib.sha256(json.dumps({k: r[k] for k in ('frame', 'layers', 'holes', 'cuts')}, separators=(',', ':'), sort_keys=True).encode()).hexdigest()


def weigh(recipe):
    return len(short(recipe).encode())


def _area(loop):
    """signed, counterclockwise above 0; a circle always above 0"""
    if loop[0][0] == 'O':
        return math.pi * loop[0][3] ** 2
    a, at = 0.0, loop[0]
    for s in loop[1:]:
        to = s[1:3]
        a += (at[0] * to[1] - to[0] * at[1]) / 2.0
        if s[0] == 'A':
            c, r = s[3:5], math.dist(at, s[3:5])
            t0, t1 = math.atan2(at[1] - c[1], at[0] - c[0]), math.atan2(to[1] - c[1], to[0] - c[0])
            t = (t1 - t0) % (2 * math.pi) if s[5] == 1 else -((t0 - t1) % (2 * math.pi))
            a += r * r * (t - math.sin(t)) / 2.0
        at = to
    return a


def volume(recipe):
    return sum((l['z1'] - l['z0']) * sum(abs(_area(g[0])) - sum(abs(_area(h)) for h in g[1:]) for g in l['regions']) for l in normalize(recipe)['layers'])


# ---------------------------------------------------------------- FreeCAD
def _place(frame):
    import FreeCAD as A
    x, z = A.Vector(*frame['x']), A.Vector(*frame['z'])
    y, o = z.cross(x), frame['origin_mm']
    return A.Matrix(x.x, y.x, z.x, o[0], x.y, y.y, z.y, o[1], x.z, y.z, z.z, o[2], 0, 0, 0, 1)


def _wire(loop, z):
    import FreeCAD as A
    import Part
    if loop[0][0] == 'O':
        return Part.Wire([Part.makeCircle(loop[0][3], A.Vector(loop[0][1], loop[0][2], z))])
    edges, at, first = [], loop[0], loop[0]
    for k, s in enumerate(loop[1:]):
        to = first if k == len(loop) - 2 else s[1:3]                   # ends exactly where it began
        p, q = A.Vector(at[0], at[1], z), A.Vector(to[0], to[1], z)
        if s[0] == 'L':
            edges.append(Part.makeLine(p, q))
        else:
            c, r = s[3:5], math.dist(at, s[3:5])
            t0, t1 = math.atan2(at[1] - c[1], at[0] - c[0]), math.atan2(to[1] - c[1], to[0] - c[0])
            t = (t1 - t0) % (2 * math.pi) if s[5] == 1 else -((t0 - t1) % (2 * math.pi))
            m = t0 + t / 2.0
            edges.append(Part.Arc(p, A.Vector(c[0] + r * math.cos(m), c[1] + r * math.sin(m), z), q).toShape())
        at = to
    return Part.Wire(edges)


def _faces(layer):
    import Part
    out = []
    for g in layer['regions']:
        f = Part.Face(_wire(g[0], layer['z0']))
        if len(g) > 1:
            f = f.cut([Part.Face(_wire(h, layer['z0'])) for h in g[1:]])
        out += f.Faces
    return out


def _hole(h):
    import FreeCAD as A
    import Part
    a, w = A.Vector(*h['at']), A.Vector(*h['way'])
    return Part.makeCylinder(h['d'] / 2.0, h['long'], a, w) if h['d'] == h['d_end'] else Part.makeCone(h['d'] / 2.0, h['d_end'] / 2.0, h['long'], a, w)


def _stacked(r):
    """the layers as they stand in space, one shape or several"""
    import FreeCAD as A
    s = [f.extrude(A.Vector(0, 0, l['z1'] - l['z0'])) for l in r['layers'] for f in _faces(l)]
    s = (s[0] if len(s) == 1 else s[0].fuse(s[1:]).removeSplitter()).copy()
    s.transformShape(_place(r['frame']), True)
    return s


def shape(recipe):
    import FreeCAD as A
    r = normalize(recipe)
    s, m = _stacked(r), _place(r['frame'])
    tools = []
    for h in r['holes']:
        t = _hole(h)
        t.transformShape(m, True)
        tools.append(t)
    tools += [_stacked(c) for c in r['cuts']]
    if tools:
        s = s.cut(tools)
    if not s.isValid() or len(s.Solids) != 1:
        raise ValueError('stacked-profile: these layers give %d solids, one is asked' % len(s.Solids))
    return s.Solids[0]


def build(doc, recipe):
    """as native objects: an outline and its extrusion for each layer, their union, holes and cuts taken off; the recipe and its revision are written on the result"""
    import FreeCAD as A
    import Part
    r = normalize(recipe)

    def stack(q, n):
        parts = []
        for i, l in enumerate(q['layers']):
            face = doc.addObject('Part::Feature', '%sOutline%d' % (n, i))
            face.Shape = Part.makeCompound(_faces(l))
            body = doc.addObject('Part::Extrusion', '%sLayer%d' % (n, i))
            body.Base, body.DirMode, body.Dir, body.LengthFwd, body.Solid = face, 'Custom', A.Vector(0, 0, 1), l['z1'] - l['z0'], True
            parts.append(body)
        if len(parts) == 1:
            return parts[0]
        u = doc.addObject('Part::MultiFuse', n + 'Layers')
        u.Shapes, u.Refine = parts, True
        return u
    out, tools = stack(r, ''), []
    here = A.Placement(_place(r['frame']))
    for i, h in enumerate(r['holes']):
        c = doc.addObject('Part::Cylinder' if h['d'] == h['d_end'] else 'Part::Cone', 'Hole%d' % i)
        if h['d'] == h['d_end']:
            c.Radius = h['d'] / 2.0
        else:
            c.Radius1, c.Radius2 = h['d'] / 2.0, h['d_end'] / 2.0
        c.Height = h['long']
        c.Placement = A.Placement(A.Vector(*h['at']), A.Rotation(A.Vector(0, 0, 1), A.Vector(*h['way'])))
        tools.append(c)
    for i, c in enumerate(r['cuts']):
        t = stack(c, 'Cut%d' % i)
        t.Placement = here.inverse().multiply(A.Placement(_place(c['frame'])))      # the cut is made in the part's own frame, which is then placed
        tools.append(t)
    if tools:
        t = tools[0]
        if len(tools) > 1:
            t = doc.addObject('Part::MultiFuse', 'TakenOff')
            t.Shapes = tools
        cut = doc.addObject('Part::Cut', 'Cut')
        cut.Base, cut.Tool, cut.Refine = out, t, True
        out = cut
    out.Placement = here
    out.Label = r['name']
    for k, v in (('PolariRecipe', short(r)), ('GeometryRevision', revision(r))):
        out.addProperty('App::PropertyString', k, 'Polari')
        setattr(out, k, v)
        out.setEditorMode(k, 1)
    doc.recompute()
    if not out.Shape.isValid() or len(out.Shape.Solids) != 1:
        raise ValueError('stacked-profile: FreeCAD gives %d solids, one is asked' % len(out.Shape.Solids))
    return out


def _read_wire(w, z):
    """a flat wire at height z -> loop, or ValueError at a curve we do not hold"""
    es = [e for e in w.OrderedEdges if e.Length > 1e-5]
    kinds = [type(e.Curve).__name__ for e in es]
    bad = sorted(set(kinds) - {'Line', 'Circle'})
    if bad:
        raise ValueError('a curve that is neither line nor circle: %s' % ', '.join(bad))
    p0 = lambda e: (e.valueAt(e.FirstParameter), e.valueAt(e.LastParameter))
    c0 = es[0].Curve
    if all(k == 'Circle' for k in kinds) and all(e.Curve.Center.distanceToPoint(c0.Center) < TOL and abs(e.Curve.Radius - c0.Radius) < TOL for e in es) and abs(sum(e.LastParameter - e.FirstParameter for e in es) - 2 * math.pi) < 1e-6:
        return [['O', c0.Center.x, c0.Center.y, c0.Radius]]
    a, b = p0(es[0])
    n = p0(es[1])
    at = a if min(b.distanceToPoint(q) for q in n) <= min(a.distanceToPoint(q) for q in n) else b
    if len(es) == 2 and max(min(b.distanceToPoint(q) for q in n), min(a.distanceToPoint(q) for q in n)) < 1e-5:
        at = a
    loop = [[at.x, at.y]]
    for e in es:
        a, b = p0(e)
        to = b if a.distanceToPoint(at) <= b.distanceToPoint(at) else a
        if type(e.Curve).__name__ == 'Line':
            loop.append(['L', to.x, to.y])
        else:
            c, m = e.Curve.Center, e.valueAt((e.FirstParameter + e.LastParameter) / 2.0)
            # left or right: does the middle of the arc come, going left, before its end?
            ang = lambda q: math.atan2(q.y - c.y, q.x - c.x)
            left = (ang(m) - ang(at)) % (2 * math.pi) < ((ang(to) - ang(at)) % (2 * math.pi) or 2 * math.pi)
            loop.append(['A', to.x, to.y, c.x, c.y, 1 if left else -1])
        at = to
    loop[-1][1:3] = loop[0]
    return loop


def _along(s, z, x, name, source, find_holes=True):
    import FreeCAD as A
    import Part
    frame = dict(origin_mm=[0.0, 0.0, 0.0], x=list(x), z=list(z))
    t = s.copy()
    t.transformShape(_place(frame).inverse(), True)
    b = t.BoundBox
    # every round hole, straight or tapered: filled for the cut through the layers, taken off again at the end
    holes, seen = [], set()
    round_ = [f for f in t.Faces if type(f.Surface).__name__ in ('Cylinder', 'Cone')] if find_holes else []

    def ends(f):
        """(axis, its foot, lo, hi along it, radius there) of a hollow round face, or None"""
        ax = f.Surface.Axis
        ax = ax * -1 if (round(ax.x, 7), round(ax.y, 7), round(ax.z, 7)) < (0, 0, 0) else ax
        u0, u1, v0, v1 = f.ParameterRange
        u, c = (u0 + u1) / 2.0, f.Surface.Center
        foot = c - ax * c.dot(ax)
        q = f.valueAt(u, (v0 + v1) / 2)
        if (q - foot - ax * q.dot(ax)).dot(f.normalAt(u, (v0 + v1) / 2)) > 0:
            return None
        e = sorted((f.valueAt(u, v).dot(ax), (f.valueAt(u, v) - foot - ax * f.valueAt(u, v).dot(ax)).Length) for v in (v0, v1))
        return ax, foot, e[0][0], e[1][0], e[0][1], e[1][1], u1 - u0
    found = [e for e in map(ends, round_) if e]
    for ax, foot, lo, hi, r0, r1, _ in found:
        key = tuple(round(w, 4) + 0.0 for w in (ax.x, ax.y, ax.z, foot.x, foot.y, foot.z, lo, hi, r0, r1))
        if key in seen:
            continue
        seen.add(key)
        turn = sum(g[6] for g in found if g[0].cross(ax).Length < 1e-7 and (g[1] - foot).Length < 1e-4 and max(abs(g[2] - lo), abs(g[3] - hi), abs(g[4] - r0), abs(g[5] - r1)) < 1e-4)
        if turn < 2 * math.pi - 1e-3 or hi - lo < 1e-5:
            continue                                                   # part of a round: a fillet, not a hole
        if abs(r0 - r1) < 1e-7:
            r1 = r0
        holes.append(dict(at=list(foot + ax * lo), way=list(ax), d=round(2 * r0, ROUND), d_end=round(2 * r1, ROUND), long=hi - lo))
    solid = t.fuse([_hole(h) for h in holes]).removeSplitter() if holes else t
    zs = sorted({round(v, 7) for f in solid.Faces if type(f.Surface).__name__ == 'Plane' and abs(abs(f.Surface.Axis.z) - 1) < 1e-7 for v in (f.Vertexes[0].Point.z,)} | {round(b.ZMin, 7), round(b.ZMax, 7)})
    zs = [v for i, v in enumerate(zs) if i == 0 or v - zs[i - 1] > 1e-5]
    layers = []
    big = max(b.XLength, b.YLength) + 20.0
    for z0, z1 in zip(zs, zs[1:]):
        m = (z0 + z1) / 2.0
        cut = Part.makePlane(big, big, A.Vector((b.XMin + b.XMax - big) / 2, (b.YMin + b.YMax - big) / 2, m)).common(solid)
        regions = []
        for f in cut.Faces:
            outer = f.OuterWire
            regions.append([_read_wire(outer, m)] + [_read_wire(w, m) for w in f.Wires if not w.isSame(outer)])
        if regions:
            layers.append(dict(z0=z0, z1=z1, regions=regions))
    # layers that go on unchanged are one
    flat = lambda l: json.dumps([[[[round(v, 5) if isinstance(v, float) else v for v in s] for s in c] for c in g] for g in l['regions']])
    one = []
    for l in layers:
        if one and abs(one[-1]['z1'] - l['z0']) < 1e-5 and flat(one[-1]) == flat(l):
            one[-1]['z1'] = l['z1']
        else:
            one.append(l)
    for l in one:
        for g in l['regions']:
            for c in g:
                for k in c:
                    for i, v in enumerate(k):
                        if isinstance(v, float):
                            k[i] = round(v, ROUND) + 0.0
    return normalize(dict(schema=SCHEMA, generator_version=VERSION, family_id=FAMILY, name=name, units='mm', frame=frame, layers=one, holes=holes, cuts=[], source=source))


def _ways(s):
    """[(area of flat faces, direction)], most first"""
    import FreeCAD as A
    ways = []
    for f in s.Faces:
        if type(f.Surface).__name__ == 'Plane':
            n = f.Surface.Axis
            n = n * -1 if (round(n.x, 7), round(n.y, 7), round(n.z, 7)) < (0, 0, 0) else n
            w = next((w for w in ways if w[1].cross(n).Length < 1e-7), None)
            if w:
                w[0] += f.Area
            else:
                ways.append([f.Area, n])
    return sorted(ways, key=lambda w: -w[0])


def _level(ways, n):
    import FreeCAD as A
    side = next((w[1] for w in ways if abs(w[1].dot(n)) < 1e-9), None) or n.cross(A.Vector(0, 0, 1) if abs(n.z) < 0.9 else A.Vector(1, 0, 0))
    return A.Vector(side).normalize()


def _second_side(s, r, most):
    """what the recipe leaves too much of, read as cuts from other sides -> recipe with cuts (only those that are met closely)"""
    full, m = s, _place(r['frame'])                                    # holes filled: one that runs through a pocket would spoil the pocket's form
    if r['holes']:
        tools = [_hole(h) for h in r['holes']]
        for t in tools:
            t.transformShape(m, True)
        full = s.fuse(tools)
    over, cuts = _stacked(r).cut(full), []
    for q in sorted(over.Solids, key=lambda q: -q.Volume)[:most]:
        ways = _ways(q)
        for _, n in ways[:3]:
            try:
                c = _along(q, n, _level(ways, n), 'cut', None, find_holes=False)
                t, tol = _stacked(c), 1e-5 * q.Volume + 1e-4
                # as a milling cutter: it takes all of what is too much, may reach out into the air, and does not touch the part
                if t.Volume > q.Volume - tol and q.cut(t).Volume < tol and t.common(full).Volume < tol:
                    cuts.append(dict(frame=c['frame'], layers=c['layers']))
                    break
            except Exception:
                continue
    return normalize(dict(r, cuts=r['cuts'] + cuts)) if cuts else None


def recognise(s, name, source, directions=3, most_cuts=40):
    from .analytic_profile import compare
    if len(s.Solids) != 1:
        return None, dict(ok=False, why='%d solids, one is asked' % len(s.Solids))
    s = s.Solids[0]
    ways = _ways(s)
    if not ways:
        return None, dict(ok=False, why='no flat face')
    best, why = None, []
    judge = lambda q: compare(s, shape(q), length_tolerance_mm=1e-4, volume_tolerance_mm3=max(1e-3, 1e-7 * s.Volume))
    left = lambda c: max(c.get('reference_minus_candidate_mm3', 1e99) + c.get('candidate_minus_reference_mm3', 1e99), c.get('volume_delta_mm3', 1e99))
    for _, n in ways[:directions]:
        try:
            r = _along(s, n, _level(ways, n), name, source)
            c = judge(r)
            if not c['equivalent'] and most_cuts:
                r2 = _second_side(s, r, most_cuts)
                c2 = judge(r2) if r2 else c
                if left(c2) < left(c):
                    r, c = r2, c2
        except Exception as e:
            why.append('%s: %s' % ([round(v, 3) for v in n], str(e)[:160]))
            continue
        if best is None or left(c) < best[2]:
            best = (r, c, left(c))
        if c['equivalent']:
            break
    if best is None:
        return None, dict(ok=False, why='; '.join(why))
    r, c, rest = best
    return r, dict(ok=True, exact=c['equivalent'], left_over_mm3=rest, left_over_share=rest / s.Volume, compare=c, layers=len(r['layers']), holes=len(r['holes']), cuts=len(r['cuts']), recipe_bytes=weigh(r), tried=why)
