"""@module mech.custom.freecad.solenoid_native
mpe-9: a generated solenoid -> native FreeCAD document (FCStd) + STEP, from the SAME MathShape rows the catalogue
variants carry (families/revolved_parts), interpreted by the existing corner_cube.native_shape. Runs ONLY under
FreeCAD's interpreter; mech.custom.solenoid_cad.export_native writes the plan and starts it:

    SOLENOID_PLAN=<plan.json> SOLENOID_OUT=<dir> ~/opt/freecad/bin/freecadcmd solenoid_native.py

The document: one App::Part per design holding one Part::Feature per solid part (placed at its study z0, mm, axis
+Z), each carrying PartRef / GeometryRevision / ClosedFormVolume / InterfacesJSON (read-only, group Polari), and a
'winding-wire' Part::Feature: the wire centreline as EXACT helices, one per layer (right-handed going up, left-handed
coming down, as helix_centreline traverses them), joined by the straight layer steps. Joints are recorded as
JointsJSON on the App::Part (the MechJoint rows are the authority; FreeCAD Assembly joints are not built here).

Report (<out>/report.json), all fail-closed:
  per part      one valid solid; |volume - closed form| / closed form; bounding box vs the generator's rect (mm)
  wire          the generator's crossover path (wire_pieces: arcs + B-spline ramps); max distance of the polyline
                points (every k-th) to it (< 1e-4 mm); its length vs the exact path length (< 1e-5 rel); the
                layout's n 2 pi r reported (the crossover ramps / climbs add ~0.02 %)
  round trip    FCStd saved, closed, reopened: the same volumes; STEP exported and re-imported: the same volumes
"""
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import FreeCAD as A
import Part

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parents[3]
sys.path.insert(0, str(FRAMEWORK))
sys.path.insert(0, str(FRAMEWORK / 'modules'))
from mech.custom.families.corner_cube import native_shape  # noqa: E402


def _ro(obj, key, value):
    obj.addProperty('App::PropertyString', key, 'Polari')
    setattr(obj, key, value)
    obj.setEditorMode(key, 1)


def _piece_edge(q):
    """One exact piece of the crossover path (mech.custom.solenoid_cad from solenoid_geometry.wire_pieces):
    an arc of a circle at constant z, or a B-spline interpolating a ramp's nodes."""
    if q['kind'] == 'arc':
        c = Part.Circle(A.Vector(0, 0, q['z_mm']), A.Vector(0, 0, 1), q['r_mm'])
        return Part.ArcOfCircle(c, q['theta0'], q['theta1']).toShape()
    bs = Part.BSplineCurve()
    bs.interpolate([A.Vector(*p) for p in q['points_mm']])
    return bs.toShape()


def wire_shape(wire):
    """The wire centreline, study frame mm: the generator's crossover path (circle arcs one OD apart + crossover /
    climb ramps), exact pieces; legacy plans without pieces are refused (the old helix overlapped its neighbours)."""
    if not wire.get('pieces'):
        raise SystemExit('plan has no wire pieces: regenerate it (solenoid_cad.native_plan)')
    return Part.Compound([_piece_edge(q) for q in wire['pieces']])


def groove_tools(g):
    """One tool per groove piece: the wire-radius circle profile in the r-z plane, cut off 0.05 mm outside the tube
    surface (neighbours never touch); REVOLVED about z along each arc (exact), SWEPT along each crossover ramp."""
    a, rc, r1, e = g['radius_mm'], g['rc_mm'], g['r_tube1_mm'], 0.05
    xc = r1 + e
    dz = math.sqrt(a * a - (xc - rc) ** 2)

    def profile(th, z, r=rc):
        w = Part.Wire([Part.Arc(A.Vector(xc - rc + r, 0, -dz), A.Vector(r - a, 0, 0),
                                A.Vector(xc - rc + r, 0, dz)).toShape(),
                       Part.LineSegment(A.Vector(xc - rc + r, 0, dz), A.Vector(xc - rc + r, 0, -dz)).toShape()])
        w.rotate(A.Vector(0, 0, 0), A.Vector(0, 0, 1), math.degrees(th))
        w.translate(A.Vector(0, 0, z))
        return w

    # coincident end faces between an arc tool and the next ramp tool break OCC's cut (measured 2026-12-07: 3.3 %
    # short, the body's B-rep volume 3.7 % off its own mesh); a single sweep along the whole path cut only 38 %.
    # So every arc tool reaches OVERLAP_DEG into its neighbouring ramps: the tools overlap instead of touching. The
    # ramp has risen od (1 - cos(pi d / (cf 360))) / 2 there: 0.36 um at 0.5 deg for cf = 1/12 (reported).
    OVERLAP_DEG = 0.5
    d = math.radians(OVERLAP_DEG)
    P = g['pieces']
    tools = []
    for i, q in enumerate(P):
        if q['kind'] == 'arc':
            t0 = q['theta0'] - (d if i > 0 and P[i - 1]['kind'] == 'ramp' else 0.0)
            t1 = q['theta1'] + (d if i + 1 < len(P) and P[i + 1]['kind'] == 'ramp' else 0.0)
            f = Part.Face(profile(t0, q['z_mm']))
            tools.append(f.revolve(A.Vector(0, 0, 0), A.Vector(0, 0, 1), math.degrees(t1 - t0)))
        else:
            p0 = q['points_mm'][0]
            th0, z0 = math.atan2(p0[1], p0[0]), p0[2]
            spine = Part.Wire([_piece_edge(q)])
            tools.append(spine.makePipeShell([profile(th0, z0)], True, True))
    cp = g['centroid_path']
    return tools, cp['analytic_mm3'], 2 * dz


def print_bodies(plan, built, out, report):
    """The printable spool: body (tube + lower flange, groove cut) and cap (upper flange ring), STEP + STL, in the
    print frame (bed at z = 0, axis vertical)."""
    import Mesh
    import MeshPart
    pr = plan['print']
    z0 = pr['bed_z_mm']
    shapes = {}
    for pid in pr['body'] + pr['cap']:
        s = built[pid].Shape.copy()
        s.Placement = built[pid].Placement
        shapes[pid] = s
    body = shapes[pr['body'][0]].fuse([shapes[x] for x in pr['body'][1:]]).removeSplitter()
    rec = {'bodyBeforeGroove_mm3': body.Volume}
    if pr.get('groove'):
        tools, analytic, width = groove_tools(pr['groove'])
        cut = body.cut(tools)
        if cut.isValid():
            cut = cut.removeSplitter()
        removed = body.Volume - cut.Volume
        rec.update(groove_turns=pr['groove']['turns'], groove_removed_mm3=removed, groove_analytic_mm3=analytic,
                   groove_rel=abs(removed - analytic) / analytic, groove_width_at_tool_mm=width)
        if not (cut.isValid() and len(cut.Solids) == 1) or rec['groove_rel'] > 1e-3:
            report['problems'].append('groove cut: valid %s solids %d removed %.4g vs analytic %.4g mm3'
                                      % (cut.isValid(), len(cut.Solids), removed, analytic))
        body = cut
    cap = shapes[pr['cap'][0]]
    for label, s in (('spool-body', body), ('spool-cap', cap)):
        s = s.copy()
        s.translate(A.Vector(0, 0, -z0 if label == 'spool-body' else -(s.BoundBox.ZMin)))
        ok = s.isValid() and len(s.Solids) == 1
        stp = out / ('%s-%s.step' % (plan['name'], label))
        stl = out / ('%s-%s.stl' % (plan['name'], label))
        s.exportStep(str(stp))
        mesh = MeshPart.meshFromShape(Shape=s, LinearDeflection=0.01, AngularDeflection=0.35, Relative=False)
        mesh.write(str(stl))
        m2 = Mesh.Mesh(str(stl))
        rec[label] = dict(valid_one_solid=ok, volume_mm3=s.Volume, bbox_mm=[s.BoundBox.XLength, s.BoundBox.YLength,
                                                                           s.BoundBox.ZLength],
                          stl_triangles=m2.CountFacets, stl_volume_mm3=m2.Volume, stl_closed=m2.isSolid(),
                          stl_volume_rel=abs(m2.Volume - s.Volume) / s.Volume,
                          files={str(stp): hashlib.sha256(stp.read_bytes()).hexdigest(),
                                 str(stl): hashlib.sha256(stl.read_bytes()).hexdigest()})
        # a tessellation within LinearDeflection (0.01 mm, a tenth of the 0.10 mm print layer) can lose at most
        # deflection x area of volume: that is the bound, not a fixed percentage
        bound = 0.01 * s.Area / s.Volume
        rec[label].update(stl_linear_deflection_mm=0.01, stl_volume_rel_bound=bound)
        if not ok or not m2.isSolid() or rec[label]['stl_volume_rel'] > bound:
            report['problems'].append('%s: one valid solid %s, STL closed %s, STL volume rel %.2e'
                                      % (label, ok, m2.isSolid(), rec[label]['stl_volume_rel']))
    report['print'] = rec


def main():
    plan = json.loads(Path(os.environ['SOLENOID_PLAN']).read_text())
    out = Path(os.environ['SOLENOID_OUT'])
    out.mkdir(parents=True, exist_ok=True)
    fc, step = out / (plan['name'] + '.FCStd'), out / (plan['name'] + '.step')
    for f in (fc, step):
        if f.exists():
            raise SystemExit('refusing to overwrite %s' % f)
    report = dict(design=plan['design'], name=plan['name'], freecad_version=A.Version(), parts={}, ok=True,
                  problems=[], plan_sha256=hashlib.sha256(Path(os.environ['SOLENOID_PLAN']).read_bytes()).hexdigest())
    doc = A.newDocument('Solenoid')
    asm = doc.addObject('App::Part', 'Assembly')
    asm.Label = plan['title']
    _ro(asm, 'Design', plan['design'])
    _ro(asm, 'JointsJSON', json.dumps(plan['joints'], sort_keys=True))
    built = {}
    for p in plan['parts']:
        shape = native_shape(dict(math_bundle=dict(rows=p['rows'], shape_ref=p['shape_ref'])))
        obj = doc.addObject('Part::Feature', p['id'].replace('-', '_'))
        obj.Label = p['id']
        obj.Shape = shape
        obj.Placement = A.Placement(A.Vector(0, 0, p['z0_mm']), A.Rotation())
        asm.addObject(obj)
        for k in ('partRef', 'identity'):
            _ro(obj, {'partRef': 'PartRef', 'identity': 'GeometryRevision'}[k], p[k])
        _ro(obj, 'ClosedFormVolume', repr(p['volume_mm3']))
        _ro(obj, 'InterfacesJSON', json.dumps(p['interfaces'], sort_keys=True))
        built[p['id']] = obj
    doc.recompute()
    for p in plan['parts']:
        s = built[p['id']].Shape
        bb = s.BoundBox
        rel = abs(s.Volume - p['volume_mm3']) / p['volume_mm3']
        want = p['box_mm']
        got = [bb.XMin, bb.YMin, bb.ZMin, bb.XMax, bb.YMax, bb.ZMax]
        dbox = max(abs(a - b) for a, b in zip(got, want))
        ok = s.isValid() and len(s.Solids) == 1 and rel < 1e-6 and dbox < 1e-6
        report['parts'][p['id']] = dict(ok=ok, valid=s.isValid(), solids=len(s.Solids), volume_mm3=s.Volume,
                                        closed_form_mm3=p['volume_mm3'], volume_rel=rel, box_mm=got,
                                        box_diff_mm=dbox)
        if not ok:
            report['problems'].append('part %s: valid %s solids %d volume rel %.2e box %.2e mm'
                                      % (p['id'], s.isValid(), len(s.Solids), rel, dbox))
    if plan.get('print'):
        print_bodies(plan, built, out, report)
    w = plan['wire']
    ws = wire_shape(w)
    wobj = doc.addObject('Part::Feature', 'winding_wire')
    wobj.Label = 'winding-wire'
    wobj.Shape = ws
    asm.addObject(wobj)
    _ro(wobj, 'PartRef', w['partRef'])
    pts = w['polyline_mm'][::w.get('sample_every', 7)]
    worst = 0.0
    for q in pts:
        d = ws.distToShape(Part.Vertex(A.Vector(*q)))[0]
        worst = max(worst, d)
    length = sum(e.Length for e in ws.Edges)
    report['wire'] = dict(edges=len(ws.Edges), helices=len(w['layers']), points_checked=len(pts),
                          polyline_to_helix_max_mm=worst, length_mm=length, layout_length_mm=w['layout_length_mm'],
                          length_rel_over_layout=(length - w['layout_length_mm']) / w['layout_length_mm'])
    # the polyline points lie ON the path (arc points exactly; ramp points at the interpolation nodes or between them)
    exact = w['path_length_mm']
    report['wire'].update(path_length_mm=exact, path_length_rel=(length - exact) / exact, pieces=len(w['pieces']),
                          crossover_fraction=w['crossover_fraction'],
                          path_over_layout_rel=(exact - w['layout_length_mm']) / w['layout_length_mm'])
    if worst > 1e-4:
        report['problems'].append('wire polyline points are %.3g mm off the exact path' % worst)
    if abs(report['wire']['path_length_rel']) > 1e-5:
        report['problems'].append('wire length %.6g mm vs exact %.6g mm' % (length, exact))
    doc.recompute()
    doc.saveAs(str(fc))
    vols = {pid: built[pid].Shape.Volume for pid in built}
    A.closeDocument(doc.Name)
    re = A.openDocument(str(fc))
    re.recompute()
    back = {o.Label: o.Shape.Volume for o in re.Objects if o.TypeId == 'Part::Feature' and o.Label in vols}
    worst_rt = max(abs(back.get(k, -1) - v) for k, v in vols.items())
    solids = [o for o in re.Objects if o.TypeId == 'Part::Feature' and o.Label in vols]
    shapes = []
    for o in solids:
        s = o.Shape.copy()
        s.Placement = o.getGlobalPlacement()
        shapes.append(s)
    Part.Compound(shapes).exportStep(str(step))
    A.closeDocument(re.Name)
    imp = Part.Shape()
    imp.read(str(step))
    step_total = sum(s.Volume for s in imp.Solids)
    report['roundtrip'] = dict(fcstd_volume_max_diff_mm3=worst_rt, step_solids=len(imp.Solids),
                               step_total_volume_mm3=step_total, total_volume_mm3=sum(vols.values()),
                               step_volume_rel=abs(step_total - sum(vols.values())) / sum(vols.values()))
    if worst_rt > 1e-9 or len(imp.Solids) != len(vols) or report['roundtrip']['step_volume_rel'] > 1e-6:
        report['problems'].append('round trip: FCStd %.2e mm3, STEP %d solids rel %.2e'
                                  % (worst_rt, len(imp.Solids), report['roundtrip']['step_volume_rel']))
    report['files'] = {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in (fc, step)}
    report['ok'] = not report['problems']
    (out / 'report.json').write_text(json.dumps(report, indent=1, sort_keys=True))
    print('@@SOLENOID ' + json.dumps(dict(ok=report['ok'], problems=report['problems'])))


main()
