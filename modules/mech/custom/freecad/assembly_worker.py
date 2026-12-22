"""@module mech.custom.freecad.assembly_worker
The B-rep kernel side of the assembly-step proof (asi-2, EMBEDDED_PLAN_SET_REVIEW_R1 R-4 / R-5). Runs ONLY under
FreeCAD's bundled interpreter (custom/assembly_geometry.worker_command starts it):

    <FreeCAD's python> assembly_worker.py --server

and answers one JSON request per stdin line with one line `@@ASM <json>` on stdout (FreeCAD's own chatter on stdout
is ignored by the client). Generalised from chassis/native_pair_probe.py (the server-per-process pattern, the shape
cache) and chassis/final_pose_audit.py (bounding-box pre-filter, then B-rep common() volume): those are hard-wired to
the Voron chassis packages; this one takes generated part specs and poses as data.

Requests (`op`):
  build    {specs: {key: spec}, cache_dir}      build every variant solid ONCE (cached on disk as <key>.brep, plus a
                                                <key>.stl binary mesh for DISPLAY ONLY); -> per key the B-rep volume,
                                                centre of mass (part frame), bounding box, validity, face count
  place    {bodies: {id: {key, pos, rot}}}      world pose of each body (rot = 3x3 row-major, columns = part axes)
  pairs    {pairs: [[a, b]], vol_tol, contact_tol}   per pair: common() volume (exact B-rep), minimum distance,
                                                planar contact faces (antiparallel coplanar faces within contact_tol)
                                                with their common area
  sweep    {body, vec | rotation, obstacles, vol_tol}   EXACT swept volume of `body` from its placed (final) pose
                                                back along -vec (i.e. the path start = final - vec), as the union of
                                                the start solid, the final solid and every face extruded along the
                                                path (a translation's Minkowski sum with a segment); intersected with
                                                each obstacle after a bounding-box pre-filter (a box test only ever
                                                says "possibly touching"; the volume decides). Planar faces parallel
                                                to the path extrude to nothing and are skipped. rotation = {axis,
                                                origin, angle_deg}: each face revolved (Face.revolve) the same way.
  swept_volume {body, vec}                      the fused swept solid's volume (for the analytic check)
  spec_solid  {spec}                            build an unnamed spec, -> props (selftest)
Spec kinds: csg (MathShape rows + shape_ref, interpreted by corner_cube.native_shape, the existing interpreter),
mirror (a reflection of another spec through the plane x = y), screw-iso7380 (button head as a spherical cap of base
dk and height k with the hex socket s x t cut; shank = a plain cylinder of the NOMINAL diameter d and length L: the
thread is not modelled, its engagement is a fit_checks number), nut-hex (ISO 4035: hexagon s x m, bore = nominal d),
washer (ISO 7093: d2 x h, bore d1), box (selftests), screw-iso4017 (hexagon head s x k with the 30 degree top chamfer,
plain shank), screw-iso7046 (90 degree countersunk head from dk_theo, trimmed to dk; L includes the head; no recess).
"""
import json
import math
import os
import sys
import traceback

# FreeCAD's modules live in the lib folder next to the bin folder of the interpreter this runs under (an unpacked
# AppImage: usr/bin/python and usr/lib), so the place is read from the interpreter, never written here (iwd-7b).
sys.path.append(os.path.join(os.path.dirname(os.path.dirname(os.path.realpath(sys.executable))), 'lib'))
HERE = os.path.dirname(os.path.abspath(__file__))
FRAMEWORK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
for p in (FRAMEWORK, os.path.join(FRAMEWORK, 'modules')):
    if p not in sys.path:
        sys.path.insert(0, p)

import FreeCAD as A  # noqa: E402
import Part  # noqa: E402

SHAPES = {}      # key -> solid in the part frame
PLACED = {}      # body id -> solid in the world


def V(v):
    return A.Vector(float(v[0]), float(v[1]), float(v[2]))


def _hexagon(af, z0, h):
    r = af / math.sqrt(3.0)
    pts = [A.Vector(r * math.cos(math.pi / 6 + i * math.pi / 3), r * math.sin(math.pi / 6 + i * math.pi / 3), z0)
           for i in range(6)]
    return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(A.Vector(0, 0, h))


def build_spec(spec):
    kind = spec['kind']
    if kind == 'voron-native':
        from mech.custom.voron.build_rows import asset_path
        path = str(asset_path(spec))
        if spec['format'] == 'STEP':
            return Part.read(path)
        doc = A.openDocument(path)
        try:
            return doc.getObject(spec['object_ref']).Shape.copy()
        finally:
            A.closeDocument(doc.Name)
    if kind == 'formed-steel':
        from mech.custom.families import formed_steel
        return formed_steel.native_shape(formed_steel.build(spec['family'], spec['parameters']))
    if kind == 'csg':
        from mech.custom.families import corner_cube as cc
        return cc.native_shape(dict(math_bundle=dict(rows=dict(MathShapeDefinition=spec['rows']),
                                                     shape_ref=spec['shape_ref'])))
    if kind == 'mirror':
        base = build_spec(spec['base'])
        return base.mirror(A.Vector(0, 0, 0), A.Vector(1, -1, 0))
    if kind == 'brep':                          # a solid already exported (the motion script's meshes/<key>.brep)
        sh = Part.Shape()
        sh.read(spec['path'])
        return sh
    if kind == 'cut':
        return build_spec(spec['base']).cut(build_spec(spec['tool'])).removeSplitter()
    if kind == 'fuse':
        return build_spec(spec['base']).fuse(build_spec(spec['tool'])).removeSplitter()
    if kind == 'box':
        return Part.makeBox(*spec['size'], V(spec.get('origin', [0, 0, 0])))
    if kind == 'cylinder':
        return Part.makeCylinder(spec['r'], spec['h'], V(spec.get('origin', [0, 0, 0])), V(spec.get('axis', [0, 0, 1])))
    if kind == 'prism':                         # a simple polygon (xy, mm) extruded along +z from z0 by h (jgn gauges)
        pts = [A.Vector(x, y, spec.get('z0', 0.0)) for x, y in spec['points']]
        return Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(A.Vector(0, 0, spec['h']))
    if kind == 'screw-iso4762':
        k = spec['k']
        head = Part.makeCylinder(spec['dk']/2,k,A.Vector(0,0,-k))
        socket = _hexagon(spec['s'],-k-0.01,spec['t']+0.01)
        return head.cut(socket).fuse(Part.makeCylinder(spec['d']/2,spec['L'])).removeSplitter()
    if kind == 'screw-iso4017':
        # hexagon head screw: a hexagon s across flats and k high above the bearing face (z = 0), its top corners cut
        # by the standard's 30 degree chamfer down to a circle of about 0.95 s; shank = a plain cylinder of the
        # nominal diameter d and length L (the thread is not modelled)
        d, L, s, k = spec['d'], spec['L'], spec['s'], spec['k']
        e = 2.0 * s / math.sqrt(3.0)
        head = _hexagon(s, -k, k)
        rc, rise = 0.95 * s / 2.0, (e / 2.0 - 0.95 * s / 2.0) * math.tan(math.radians(30.0))
        if 0 < rise < k:
            keep = Part.makeCylinder(e, k - rise, A.Vector(0, 0, -(k - rise))).fuse(
                Part.makeCone(rc, e / 2.0, rise, A.Vector(0, 0, -k)))
            head = head.common(keep)
        return head.fuse(Part.makeCylinder(d / 2.0, L, A.Vector(0, 0, 0))).removeSplitter()
    if kind == 'screw-iso7046':
        # countersunk flat head: z = 0 is the flat top, the screw runs along +z and L includes the head. The head is
        # the 90 degree cone from the theoretical sharp diameter dk_theo down to d over k, trimmed to the actual head
        # diameter dk; the cross recess is not modelled
        d, L, dk, dk_theo, k = spec['d'], spec['L'], spec['dk'], spec['dk_theo'], spec['k']
        cone = Part.makeCone(dk_theo / 2.0, d / 2.0, k, A.Vector(0, 0, 0))
        head = cone.common(Part.makeCylinder(dk / 2.0, k, A.Vector(0, 0, 0)))
        return head.fuse(Part.makeCylinder(d / 2.0, L, A.Vector(0, 0, 0))).removeSplitter()
    if kind == 'screw-iso7380':
        d, L, dk, k = spec['d'], spec['L'], spec['dk'], spec['k']
        R = ((dk / 2.0) ** 2 + k * k) / (2.0 * k)
        sphere = Part.makeSphere(R, A.Vector(0, 0, R - k))
        cap = sphere.common(Part.makeCylinder(dk, k, A.Vector(0, 0, -k)))
        if spec.get('s') and spec.get('t'):
            cap = cap.cut(_hexagon(spec['s'], -k - 0.01, spec['t'] + 0.01))
        shank = Part.makeCylinder(d / 2.0, L, A.Vector(0, 0, 0))
        return cap.fuse(shank).removeSplitter()
    if kind == 'nut-hex':
        return _hexagon(spec['s'], 0.0, spec['m']).cut(Part.makeCylinder(spec['d'] / 2.0, spec['m'] + 1,
                                                                          A.Vector(0, 0, -0.5))).removeSplitter()
    if kind == 'washer':
        return Part.makeCylinder(spec['d2'] / 2.0, spec['h']).cut(
            Part.makeCylinder(spec['d1'] / 2.0, spec['h'] + 1, A.Vector(0, 0, -0.5))).removeSplitter()
    raise ValueError('unknown spec kind %r' % kind)


#: the ONE tessellation of every part (Dustin 2026-12-21: one mesh shared by FreeCAD, Blender and MuJoCo): OCC's
#: linear deflection bounds the distance between the mesh and the exact surface
TESS = dict(linear_mm=0.05, angular_rad=0.26, by='MeshPart.meshFromShape')


def props(shape):
    s = shape.Solids[0] if len(shape.Solids) == 1 else shape
    bb = shape.BoundBox
    com = s.CenterOfMass if hasattr(s, 'CenterOfMass') else bb.Center
    inertia = None
    if len(shape.Solids) == 1:                # mj-3: OCC's matrix of inertia about the centre of mass, unit density
        mi = shape.Solids[0].MatrixOfInertia   # (mm^5); times the density it is the inertia tensor
        inertia = [[mi.A11, mi.A12, mi.A13], [mi.A21, mi.A22, mi.A23], [mi.A31, mi.A32, mi.A33]]
    return dict(volume_mm3=shape.Volume, com_mm=[com.x, com.y, com.z], valid=shape.isValid(), solids=len(shape.Solids),
                faces=len(shape.Faces), area_mm2=shape.Area, inertia_unit_density_mm5=inertia,
                bbox_mm=[bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax])


def op_build(req):
    cache = req['cache_dir']
    os.makedirs(cache, exist_ok=True)
    out = {}
    for key, spec in req['specs'].items():
        brep, stl = os.path.join(cache, key + '.brep'), os.path.join(cache, key + '.stl')
        try:
            if key in SHAPES:
                shape, cached = SHAPES[key], 'memory'
            elif os.path.exists(brep):
                shape = Part.Shape()
                shape.read(brep)
                cached = 'disk'
            else:
                shape = build_spec(spec)
                shape.exportBrep(brep)
                cached = 'built'
            if not os.path.exists(stl):
                import MeshPart
                # Meshing attaches triangulation and can change OCC's validity result.
                # Keep the proof solid independent of whether the display STL was cached.
                mesh = MeshPart.meshFromShape(Shape=shape.copy(), LinearDeflection=TESS['linear_mm'],
                                              AngularDeflection=TESS['angular_rad'])
                mesh.write(stl)
            SHAPES[key] = shape
            out[key] = dict(props(shape), cached=cached, brep=brep, stl=stl, tessellation=TESS)
        except Exception as exc:              # a refused spec is named, never dropped
            out[key] = dict(error='%s: %s' % (type(exc).__name__, exc))
    return out


def _matrix(pos, rot):
    m = A.Matrix(rot[0][0], rot[0][1], rot[0][2], pos[0], rot[1][0], rot[1][1], rot[1][2], pos[1],
                 rot[2][0], rot[2][1], rot[2][2], pos[2], 0, 0, 0, 1)
    return m


def op_place(req):
    out = {}
    for bid, b in req['bodies'].items():
        if b['key'] not in SHAPES:
            out[bid] = 'unknown key %s' % b['key']
            continue
        s = SHAPES[b['key']].copy()
        s.transformShape(_matrix(b['pos'], b['rot']))
        PLACED[bid] = s
        for k in [k for k in SWEEPS if k[0] == bid]:
            SWEEPS.pop(k)
        out[bid] = 'ok'
    return out


def _bb(s):
    b = s.BoundBox
    return [b.XMin, b.YMin, b.ZMin, b.XMax, b.YMax, b.ZMax]


def _boxes_meet(a, b, pad=0.0):
    return all(a[i] <= b[i + 3] + pad and b[i] <= a[i + 3] + pad for i in range(3))


def _plane(f):
    if type(f.Surface).__name__ != 'Plane':
        return None
    u0, u1, v0, v1 = f.ParameterRange
    n = f.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
    return n, f.Surface.Position


def contacts(a, b, tol):
    out = []
    fb = [(f, _plane(f), _bb(f)) for f in b.Faces]
    for f in a.Faces:
        pa = _plane(f)
        if pa is None:
            continue
        ba = _bb(f)
        for g, pb, bbg in fb:
            if pb is None or not _boxes_meet(ba, bbg, tol):
                continue
            if pa[0].dot(pb[0]) > -1 + 1e-9:
                continue
            if abs(pa[0].dot(pb[1] - pa[1])) > tol:
                continue
            c = f.common(g)
            if c.Area > 1e-6:
                out.append(dict(area_mm2=c.Area, normal_a=[pa[0].x, pa[0].y, pa[0].z],
                                centre_mm=[c.BoundBox.Center.x, c.BoundBox.Center.y, c.BoundBox.Center.z]))
    return out


def op_pairs(req):
    vt, ct = float(req.get('vol_tol', 1e-3)), float(req.get('contact_tol', 1e-3))
    out = []
    for a, b in req['pairs']:
        sa, sb = PLACED[a], PLACED[b]
        r = dict(a=a, b=b)
        if not _boxes_meet(_bb(sa), _bb(sb), ct):
            ba, bb_ = _bb(sa), _bb(sb)
            gap = max(max(ba[i] - bb_[i + 3], bb_[i] - ba[i + 3]) for i in range(3))
            # apart by their boxes: no contact; the exact distance only when the boxes are within 1 mm
            r.update(common_mm3=0.0, box_test='apart', box_gap_mm=gap,
                     dist_mm=sa.distToShape(sb)[0] if gap < 1.0 else None, contacts=[], contact_area_mm2=0.0)
            out.append(r)
            continue
        com = sa.common(sb)
        r['common_mm3'] = abs(com.Volume)
        if r['common_mm3'] > vt:
            cb = com.BoundBox
            r['common_bbox_mm'] = [cb.XMin, cb.YMin, cb.ZMin, cb.XMax, cb.YMax, cb.ZMax]
        r['dist_mm'] = sa.distToShape(sb)[0] if r['common_mm3'] <= vt else 0.0
        r['contacts'] = contacts(sa, sb, ct) if r['dist_mm'] is not None and r['dist_mm'] <= ct else []
        r['contact_area_mm2'] = sum(c['area_mm2'] for c in r['contacts'])
        out.append(r)
    return out


def swept_pieces(s, vec=None, rotation=None, with_ends=True):
    """Pieces whose union is the EXACT swept volume of solid s (at its final pose) over the path that ends there.
    Translation by vec (start = final - vec): a point is swept iff the segment from it toward the start meets s, i.e.
    it lies on the extrusion, toward the start, of a face of s that faces the start (n . vec < 0) or of a curved face;
    so the union of those extrusions plus s itself is the swept set, and planar faces facing away (or parallel) are
    skipped (half the work, still exact). with_ends adds s and the start solid (op_swept_volume)."""
    pieces = []
    if vec is not None:
        v = V(vec) * -1.0
        if v.Length < 1e-12:
            return [s]
        if with_ends:
            start = s.copy()
            start.translate(v)
            pieces += [s, start]
        for f in s.Faces:
            pl = _plane(f)
            if pl is not None:
                if pl[0].dot(v) <= 1e-12 * max(1.0, v.Length):
                    continue
                parts = [f]
            else:
                parts = _front_parts(f, v)
            for g in parts:
                try:
                    pr = g.extrude(v)
                except Exception:
                    continue
                # a face swept along itself (a cylinder parallel to the path) adds nothing; its degenerate zero-volume
                # prism would poison common(), so it is kept out
                for so in pr.Solids:
                    if abs(so.Volume) > 1e-9:
                        pieces.append(so)
    else:
        ax, org, ang = V(rotation['axis']), V(rotation['origin']), -float(rotation['angle_deg'])
        if with_ends:
            start = s.copy()
            start.rotate(org, ax, ang)
            pieces += [s, start]
        for f in s.Faces:
            try:
                pr = f.revolve(org, ax, ang)
            except Exception:
                continue
            if abs(pr.Volume) > 1e-9:
                pieces.append(pr)
    return pieces


INEXACT = []


def _front_parts(f, v):
    """The parts of a curved face that face along v (n . v > 0), split exactly at the silhouette for the surfaces
    these parts use: a cylinder or cone by the plane through its axis normal to v's component across the axis (a
    path along the axis: the face is parallel to it and adds nothing, or faces one way for a cone), a sphere by the
    plane through its centre normal to v. Any other surface is extruded unsplit and recorded in INEXACT (the sweep
    result then says it is not exact)."""
    su = f.Surface
    kind = type(su).__name__
    cut = None
    if kind in ('Cylinder', 'Cone'):
        a = su.Axis
        vp = v - a * v.dot(a)
        if vp.Length < 1e-9 * max(1.0, v.Length):
            if kind == 'Cylinder':
                return []
        else:
            cut = (su.Center if kind == 'Cylinder' else su.Apex, vp.normalize())
    elif kind == 'Sphere':
        cut = (su.Center, A.Vector(v).normalize())
    else:
        INEXACT.append(kind)
        return [f]
    parts = [f]
    if cut is not None:
        bb = f.BoundBox
        size = bb.DiagonalLength * 4 + 10
        n = cut[1]
        u = n.cross(A.Vector(0, 0, 1)) if abs(n.z) < 0.9 else n.cross(A.Vector(1, 0, 0))
        u.normalize()
        w = n.cross(u)
        o = cut[0] - u * (size / 2) - w * (size / 2)
        pts = [o, o + u * size, o + u * size + w * size, o + w * size, o]
        plane = Part.Face(Part.makePolygon(pts))
        try:
            sp = f.generalFuse([plane])[0]
            parts = [g for g in sp.Faces if type(g.Surface).__name__ == kind]
        except Exception:
            INEXACT.append(kind + ' (split failed)')
            parts = [f]
    out = []
    for g in parts:
        u0, u1, v0, v1 = g.ParameterRange
        nrm = g.normalAt((u0 + u1) / 2, (v0 + v1) / 2)
        if nrm.dot(v) > 1e-9:
            out.append(g)
    return out


SWEEPS = {}


def op_sweep(req):
    s = PLACED[req['body']]
    vt = float(req.get('vol_tol', 1e-3))
    key = (req['body'], json.dumps(req.get('vec')), json.dumps(req.get('rotation'), sort_keys=True))
    if key not in SWEEPS:
        del INEXACT[:]
        pieces = [p for p in swept_pieces(s, req.get('vec'), req.get('rotation'), with_ends=False) if p.Solids]
        SWEEPS[key] = (pieces, [_bb(p) for p in pieces], sorted(set(INEXACT)))
        if len(SWEEPS) > 4000:
            SWEEPS.pop(next(iter(SWEEPS)))
    pieces, allb, inexact = SWEEPS[key]
    if not pieces:
        return dict(volumes={}, envelope_mm=_bb(s), pieces=0, inexact=inexact)
    env = [min(b[i] for b in allb) for i in range(3)] + [max(b[i + 3] for b in allb) for i in range(3)]
    out = {}
    for ob in req['obstacles']:
        so = PLACED[ob]
        bo = _bb(so)
        if not _boxes_meet(env, bo, 0.0):
            continue
        vol = 0.0
        for p, bp in zip(pieces, allb):
            if not _boxes_meet(bp, bo, 0.0):
                continue
            c = p.common(so)
            vol = max(vol, abs(c.Volume))
            if vol > vt and not req.get('full'):
                break
        out[ob] = vol
    return dict(volumes=out, envelope_mm=env, pieces=len(pieces), inexact=inexact)


def op_swept_volume(req):
    s = PLACED[req['body']]
    pieces = swept_pieces(s, req.get('vec'), req.get('rotation'))
    solid = s.multiFuse([p for p in pieces if p.Solids]).removeSplitter()
    return dict(volume_mm3=solid.Volume, valid=solid.isValid())


def op_spec_solid(req):
    return props(build_spec(req['spec']))


def op_footprint(req):
    """Vertices of the planar faces of each body whose outward normal is `down` and that lie on the support plane
    (down . p = level within tol): the parts' real bottom faces on the ground."""
    dn, level, tol = V(req['down']), float(req['level']), float(req.get('tol', 0.05))
    out = {}
    for bid in req['bodies']:
        pts = []
        for f in PLACED[bid].Faces:
            pl = _plane(f)
            if pl is None or pl[0].dot(dn) < 1 - 1e-6 or abs(pl[1].dot(dn) - level) > tol:
                continue
            pts += [[v.Point.x, v.Point.y, v.Point.z] for v in f.Vertexes]
        if not pts:
            # no flat face on the support plane: a curved bottom (a screw's domed head) touches it at its lowest
            # point, the exact closest point to the plane
            sh = PLACED[bid]
            bb = sh.BoundBox
            size = bb.DiagonalLength * 2 + 10
            c = bb.Center
            o = c - dn * (c.dot(dn) - level)
            u = dn.cross(A.Vector(1, 0, 0)) if abs(dn.x) < 0.9 else dn.cross(A.Vector(0, 1, 0))
            u.normalize()
            w = dn.cross(u)
            corner = o - u * (size / 2) - w * (size / 2)
            plane = Part.Face(Part.makePolygon([corner, corner + u * size, corner + u * size + w * size,
                                                corner + w * size, corner]))
            dist, prs, _info = sh.distToShape(plane)
            if dist <= tol:
                pts = [[p[0].x, p[0].y, p[0].z] for p in prs]
        if pts:
            out[bid] = pts
    return out


OPS = dict(footprint=op_footprint, build=op_build, place=op_place, pairs=op_pairs, sweep=op_sweep, swept_volume=op_swept_volume,
           spec_solid=op_spec_solid, version=lambda req: dict(version=list(A.Version()[:4])))


def serve():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            if req.get('op') == 'shutdown':
                print('@@ASM ' + json.dumps(dict(id=req.get('id'), result='bye')), flush=True)
                return
            res = OPS[req['op']](req)
            msg = dict(id=req.get('id'), result=res)
        except Exception as exc:
            msg = dict(id=None if not isinstance(locals().get('req'), dict) else req.get('id'),
                       error='%s: %s' % (type(exc).__name__, exc), trace=traceback.format_exc()[-1500:])
        print('@@ASM ' + json.dumps(msg), flush=True)


if __name__ == '__main__' or '--server' in sys.argv:
    serve()
