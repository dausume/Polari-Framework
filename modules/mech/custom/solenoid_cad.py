"""
@module mech.custom.solenoid_cad

mpe-9: native CAD (FreeCAD FCStd + STEP) of a generated solenoid, from the same rows as its catalogue variants.

  native_plan(design, winding_model)  pure: per solid part the revolved_parts MathShape rows (the SAME rows
                                      part_source('solenoid:...') stores in the variant's dims_json), placement z0,
                                      closed-form volume, expected box; the winding layout + the generator's polyline
                                      (helix_centreline); the joints of the solenoid-actuator generator
  export_native(design, out_dir, ...) writes plan.json, runs freecad/solenoid_native.py under freecadcmd, reads its
                                      report and, given a study.glb, adds the cross-renderer check: every FreeCAD part
                                      box vs the glTF node box (study (x, y, z) -> glTF (x, z, -y), metres). The glTF
                                      lathe is a 96-gon inscribed in the circle, so radial extents agree to
                                      r (1 - cos(pi/96)) (plus the slot's wedge vs box); axial extents agree exactly.
"""
import json
import math
import os
import subprocess
from pathlib import Path

FREECADCMD = os.path.expanduser('~/opt/freecad/bin/freecadcmd')
SCRIPT = Path(__file__).resolve().parent / 'freecad' / 'solenoid_native.py'


def native_plan(design, winding_model='pack', pts_per_turn=24):
    from materialsScience import solenoid_geometry as sg
    from mech.custom.families import revolved_parts as rp
    from mech.custom.part_source import solenoid_part
    from mech.custom.solenoid_assembly import FIXED
    gen = sg.generate(design, winding_model=winding_model)
    if not gen.get('ok'):
        raise ValueError(gen.get('error'))
    parts = []
    for p in gen['parts']:
        if not p.get('rect'):
            continue
        _g, _p, rev, ident = solenoid_part(design, p['id'], winding_model)
        built = rp.rows('%s-%s' % (p['id'], ident[:12]), rev)
        r = p['rect']
        z0, z1, r1 = r['z0'] * 1e3, r['z1'] * 1e3, r['r1'] * 1e3
        xmax = r1
        for s in rev['slots']:                         # the slot at +X cuts the rim back to the chord
            xmax = math.sqrt(r1 * r1 - (s['width_mm'] / 2) ** 2)
        parts.append(dict(id=p['id'], partRef=p['partRef'], identity=ident, rows=built['rows'],
                          shape_ref=built['shape_ref'], interfaces=built['interfaces'], z0_mm=z0,
                          volume_mm3=rp.volume_mm3(rev), box_mm=[-r1, -r1, z0, xmax, r1, z1], rect_m=r))
    od = gen['params']['wire_od_m']
    line = sg.helix_centreline(gen['winding'], od, pts_per_turn)
    wp = sg.wire_pieces(gen['winding'], od)
    wire = dict(partRef=gen['ref'] + '/winding#wire', wire_od_mm=od * 1e3,
                layers=[dict(r_mm=L['r_m'] * 1e3, n=L['n'], z_first_mm=L['z_first_m'] * 1e3)
                        for L in gen['winding']['layers']],
                # the crossover path as exact pieces (solenoid_geometry.wire_pieces: arcs + ramps to interpolate)
                pieces=[_mm_piece(q) for q in wp['pieces']], path_length_mm=wp['length_m'] * 1e3,
                crossover_fraction=wp['crossoverFraction'],
                polyline_mm=[[c * 1e3 for c in q] for q in line], layout_length_mm=gen['winding']['length_m'] * 1e3)
    joints = [dict(child=c, child_feature=fc, parent=pp, parent_feature=fp, kind='fixed', contact=k)
              for c, fc, pp, fp, k in FIXED]
    joints.append(dict(child='plunger', child_feature='axis', parent='bottom-plate', parent_feature='axis',
                       kind='slider', axis=[0, 0, 1], travel_mm=[0.0, gen['params']['stroke_m'] * 1e3]))
    plan = dict(design=design, winding_model=winding_model, title=gen['params']['title'],
                name='solenoid-%s-%s' % (design, winding_model), parts=parts, wire=wire, joints=joints)
    sp = gen['params'].get('spool') or {}
    if sp.get('kind') == 'fdm':                       # printable bodies (solenoid_spool_fdm)
        tube = next(p for p in gen['parts'] if p['id'] == 'spool-tube')
        gf = tube['features'][0]
        pr = dict(body=['spool-tube', 'spool-flange-lower'], cap=['spool-flange-upper'],
                  bed_z_mm=tube['rect']['z0'] * 1e3, material=sp['material'], coating=sp.get('coating'),
                  printer=sp['printer'])
        if gf.get('printable'):
            a = gf['radius_m'] * 1e3
            rc = tube['rect']['r1'] - gf['depth_m'] + gf['radius_m']
            # the groove follows the FIRST wire layer's crossover path (a one-layer path: it ends at n - crossover)
            one = lambda r: sg.wire_pieces({'layers': [{'r_m': r, 'n': gf['turns'], 'z_first_m': gf['z_first_m']}]},
                                           gf['pitch_m'], gf.get('crossoverFraction') or sg.CROSSOVER_FRACTION)
            pr['groove'] = dict(radius_mm=a, depth_mm=gf['depth_m'] * 1e3, pitch_mm=gf['pitch_m'] * 1e3,
                                turns=gf['turns'], z_first_mm=gf['z_first_m'] * 1e3,
                                r_tube1_mm=tube['rect']['r1'] * 1e3, rc_mm=rc * 1e3,
                                pieces=[_mm_piece(q) for q in one(rc)['pieces']],
                                centroid_path=lambda_free(one, tube['rect']['r1'] * 1e3, a, gf['depth_m'] * 1e3))
        plan['print'] = pr
    return plan


def _mm_piece(q):
    if q['kind'] == 'arc':
        return dict(kind='arc', r_mm=q['r_m'] * 1e3, z_mm=q['z_m'] * 1e3, theta0=q['theta0'], theta1=q['theta1'])
    return dict(kind='ramp', points_mm=[[c * 1e3 for c in p] for p in q['points_m']], length_mm=q['length_m'] * 1e3)


def lambda_free(one, r1_mm, a_mm, depth_mm):
    """The groove cross-section (circular segment of depth `depth` of the radius-a tool) and the exact length of the
    path its CENTROID follows (the same crossover path at the centroid radius) -> analytic removed volume (Pappus)."""
    d = a_mm - depth_mm
    th = 2 * math.acos(d / a_mm)
    seg = a_mm * a_mm / 2 * (th - math.sin(th))
    cdist = 4 * a_mm * math.sin(th / 2) ** 3 / (3 * (th - math.sin(th)))
    rc = r1_mm - depth_mm + a_mm
    r_cent = rc - cdist
    L = one(r_cent / 1e3)['length_m'] * 1e3
    return dict(segment_mm2=seg, centroid_r_mm=r_cent, centroid_length_mm=L, analytic_mm3=seg * L)


def glb_crosscheck(plan, report, glb_path):
    """FreeCAD part boxes (mm, study frame) vs the study.glb node boxes (m, glTF frame)."""
    import numpy as np
    from materialsScience.solenoid_study_export import world_boxes
    boxes = world_boxes(glb_path)
    out, worst_axial, worst_radial, problems = {}, 0.0, 0.0, []
    for p in plan['parts']:
        if p['id'] not in boxes:
            problems.append('%s not in the glb' % p['id'])
            continue
        b = report['parts'][p['id']]['box_mm']
        lo = np.array([b[0], b[2], -b[4]]) * 1e-3          # study (x, y, z) -> glTF (x, z, -y)
        hi = np.array([b[3], b[5], -b[1]]) * 1e-3
        glo, ghi = boxes[p['id']]
        axial = max(abs(lo[1] - glo[1]), abs(hi[1] - ghi[1]))
        radial = max(abs(lo[0] - glo[0]), abs(hi[0] - ghi[0]), abs(lo[2] - glo[2]), abs(hi[2] - ghi[2]))
        allow = p['rect_m']['r1'] * (1 - math.cos(math.pi / 96)) + 1e-7
        out[p['id']] = dict(axial_m=float(axial), radial_m=float(radial), radial_allow_m=allow)
        worst_axial, worst_radial = max(worst_axial, axial), max(worst_radial, radial)
        if axial > 1e-7 or radial > allow:
            problems.append('%s: axial %.2e m, radial %.2e m (allow %.2e)' % (p['id'], axial, radial, allow))
    return dict(ok=not problems, glb=str(glb_path), worst_axial_m=float(worst_axial),
                worst_radial_m=float(worst_radial), parts=out, problems=problems)


def export_native(design, out_dir, winding_model='pack', study_glb=None, timeout=900):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    plan = native_plan(design, winding_model)
    pp = out / 'plan.json'
    pp.write_text(json.dumps(plan, sort_keys=True))
    env = dict(os.environ, SOLENOID_PLAN=str(pp), SOLENOID_OUT=str(out))
    proc = subprocess.run([FREECADCMD, str(SCRIPT)], env=env, capture_output=True, text=True, timeout=timeout)
    rp = out / 'report.json'
    if not rp.exists():
        return dict(ok=False, error='FreeCAD wrote no report', stdout=proc.stdout[-3000:], stderr=proc.stderr[-3000:])
    report = json.loads(rp.read_text())
    if study_glb:
        report['glb'] = glb_crosscheck(plan, report, study_glb)
        report['ok'] = report['ok'] and report['glb']['ok']
        rp.write_text(json.dumps(report, indent=1, sort_keys=True))
    return report
