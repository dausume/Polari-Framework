"""@module mech.custom.freecad.corner3_probe
~/opt/freecad/bin/freecadcmd this.py   (CORNER3_OUT=dir to also write STEP files; the record is always rewritten)

FreeCAD B-rep proof for the three-way corner cube (custom/families/corner_cube_3way.py), per seeded size:
  1 the cube is one valid solid; its volume (pinned in part_source.CUBE3_NATIVE_VOLUME_MM3 by build identity);
  2 three ISO 7380-1 screws (catalogue dk, k, d, L; head = cylinder dk x k, shank = cylinder d x L, the thread
    envelope) on their seats: pairwise common() volume, common() with the cube (the clearance hole is a plain
    clearance, so the expected value is 0), common() with the beams (only the own beam's tapped bore: the thread
    engagement, compared with pi/4 (d^2 - bore^2) x engagement);
  3 driver access: per screw, in the stated order, a straight cylinder of the hex key's circumscribed diameter
    (2 s / sqrt 3, s = catalogue s_mean) from the head socket outward along -axis to 100 mm past the back face, and
    the screw's straight insertion sweep (head cylinder from outside to the seat), against the cube, the other two
    seated screws and all three beams;
  4 each key in its beam's slot: key width vs slot opening, common() of the cube with each beam (0 = the key fits),
    and the B-rep clearance between each key and its beam;
  5 print overhang with the build direction (1,1,1)/sqrt 3 (bed flat down): per face, the largest angle by which a
    downward facing surface leans past vertical (90 = flat ceiling), from face normals at tessellation centroids.
Beams are the lattice profile the frame uses (extrusion_lattice.build, the system the configuration names), 40 mm
long, interpreted by the same corner_cube.native_shape. Zero means < TOL_MM3 (boolean noise).
Writes custom/families/corner_cube_3way_probe.py (RECORD, the record the selftest asserts).
"""
import datetime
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
from mech.custom.families import corner_cube as cc  # noqa: E402
from mech.custom.families import corner_cube_3way as c3  # noqa: E402
from mech.custom.families import extrusion_lattice as el  # noqa: E402

TOL_MM3 = 1e-6
KEY_REACH_OUT_MM = 100.0
UP = A.Vector(1, 1, 1).normalize()
AX = {'x': A.Vector(1, 0, 0), 'y': A.Vector(0, 1, 0), 'z': A.Vector(0, 0, 1)}
# beam local +Z (its axis, start face at z = 0) -> assembly +a
BEAM_ROT = {'x': A.Rotation(A.Vector(0, 1, 0), 90), 'y': A.Rotation(A.Vector(1, 0, 0), -90), 'z': A.Rotation()}


def vol(a, b):
    return a.common(b).Volume


def screw_solid(axis, seat, r):
    a = AX[axis]
    head = Part.makeCylinder(r['head_dk_mm'] / 2, r['head_k_mm'], a * (seat - r['head_k_mm']), a)
    shank = Part.makeCylinder(r['screw_d_mm'] / 2, r['screw_length_mm'], a * seat, a)
    return head.fuse(shank).removeSplitter()


def overhang(shape, bed_normal):
    faces = []
    for i, f in enumerate(shape.Faces):
        verts, tris = f.tessellate(0.02)
        worst, area45, area = 0.0, 0.0, 0.0
        for t in tris:
            p0, p1, p2 = (verts[k] for k in t)
            ar = (p1 - p0).cross(p2 - p0).Length / 2
            if ar < 1e-12:
                continue
            c = (p0 + p1 + p2) * (1.0 / 3)
            u, v = f.Surface.parameter(c)
            n = f.normalAt(u, v)
            beta = math.degrees(math.asin(max(0.0, min(1.0, -n.dot(UP)))))
            area += ar
            worst = max(worst, beta)
            if beta > 45 + 1e-6:
                area45 += ar
        kind = type(f.Surface).__name__
        is_bed = kind == 'Plane' and (f.normalAt(0, 0) - bed_normal).Length < 1e-6
        faces.append(dict(face=i, surface=kind, worst_deg=round(worst, 2), area_mm2=round(area, 3),
                          area_over_45_mm2=round(area45, 3), bed=is_bed,
                          radius_mm=round(f.Surface.Radius, 4) if hasattr(f.Surface, 'Radius') else None))
    return faces


def probe(config):
    d = c3.build(c3.FAMILY, dict(units='mm', configuration=config), emit_equations=False)
    r = d['configuration']
    P, h = r['profile_mm'], r['profile_mm'] / 2
    seat = h - r['seat_wall_mm']
    cube = c3.native_shape(d)
    bb = cube.BoundBox
    out = dict(identity=d['identity'][:24], valid=cube.isValid(), solids=len(cube.Solids),
               volume_mm3=round(cube.Volume, 2),
               bbox_mm=[round(v, 4) for v in (bb.XMin, bb.XMax, bb.YMin, bb.YMax, bb.ZMin, bb.ZMax)],
               screw='ISO 7380-1 %sx%g' % (r['screw'], r['screw_length_mm']),
               screw_dims=dict(dk=r['head_dk_mm'], k=r['head_k_mm'], d=r['screw_d_mm'], L=r['screw_length_mm'],
                               s=r['hex_key_s_mm']), seat_mm=seat)
    # orientation sanity for the normal convention: the -X back face normal must be (-1, 0, 0)
    back = [f for f in cube.Faces if type(f.Surface).__name__ == 'Plane' and abs(f.CenterOfMass.x + h) < 1e-6]
    assert back and all((f.normalAt(0, 0) - A.Vector(-1, 0, 0)).Length < 1e-9 for f in back), 'face normal convention'

    screws = {a: screw_solid(a, seat, r) for a in 'xyz'}
    sysd = el.SYSTEMS[r['lattice_system']]
    bdef = el.build(el.FAMILY, el.default_spec(r['lattice_system'], length_mm=40.0), emit_equations=False)
    beam0 = cc.native_shape(bdef)
    beams = {}
    for a in 'xyz':
        b = beam0.copy()
        b.Placement = A.Placement(AX[a] * h, BEAM_ROT[a])
        beams[a] = b
    out['beam'] = dict(system=r['lattice_system'], length_mm=40.0, valid=beam0.isValid(), volume_mm3=round(beam0.Volume, 2),
                       bore_mm=sysd['bore_mm'], end_tap=sysd['end_tap'])

    pairs = {}
    for a, b in (('x', 'y'), ('y', 'z'), ('z', 'x')):
        pairs['%s-%s' % (a, b)] = dict(common_mm3=vol(screws[a], screws[b]),
                                       gap_mm=round(screws[a].distToShape(screws[b])[0], 4))
    out['screw_pairs'] = pairs
    eng = r['screw_length_mm'] - r['seat_wall_mm']
    expect_thread = math.pi / 4 * (r['screw_d_mm'] ** 2 - sysd['bore_mm'] ** 2) * eng
    out['screw_vs_cube'] = {a: dict(common_mm3=vol(screws[a], cube)) for a in 'xyz'}
    out['screw_vs_beams'] = {a: {b: round(vol(screws[a], beams[b]), 4) for b in 'xyz'} for a in 'xyz'}
    out['thread_overlap_expected_mm3'] = round(expect_thread, 4)

    access = []
    e = 2 * r['hex_key_s_mm'] / math.sqrt(3)
    seated = []
    for sid, frm in c3.ASSEMBLY_ORDER:
        a = sid[-1]
        ax = AX[a]
        top = seat - r['head_k_mm']
        far = -h - KEY_REACH_OUT_MM
        key = Part.makeCylinder(e / 2, top - far, ax * far, ax)
        sweep = Part.makeCylinder(r['head_dk_mm'] / 2, seat - far, ax * far, ax).fuse(
            Part.makeCylinder(r['screw_d_mm'] / 2, h - far, ax * far, ax))
        others = [b for b in 'xyz' if b != a]
        access.append(dict(
            screw=sid, access_from=frm, order=len(seated) + 1, already_seated=['screw-' + b for b in seated],
            hex_key_diameter_mm=round(e, 4),
            key_vs_cube_mm3=vol(key, cube), key_vs_seated_mm3=sum(vol(key, screws[b]) for b in seated),
            key_vs_all_other_screws_mm3=sum(vol(key, screws[b]) for b in others),
            key_vs_beams_mm3=sum(vol(key, beams[b]) for b in 'xyz'),
            key_min_gap_to_other_screws_mm=round(min(key.distToShape(screws[b])[0] for b in others), 4),
            insert_sweep_vs_cube_mm3=vol(sweep, cube),
            insert_sweep_vs_all_other_screws_mm3=sum(vol(sweep, screws[b]) for b in others),
            insert_sweep_vs_other_beams_mm3=sum(vol(sweep, beams[b]) for b in others)))
        seated.append(a)
    out['access'] = access

    keys = {}
    for f in d['features']:
        if f['kind'] != 'anti-rotation-key':
            continue
        a = f['face'][1].lower()
        ks = c3.native_shape(d, shape_ref=f['csg_ref'])
        keys[a] = dict(face=f['face'], side=f['side'], width_mm=f['width_mm'], slot_opening_mm=sysd['slot_opening_mm'],
                       side_clearance_mm=round((sysd['slot_opening_mm'] - f['width_mm']) / 2, 4),
                       key_vs_own_beam_mm3=vol(ks, beams[a]),
                       brep_gap_to_own_beam_mm=round(ks.distToShape(beams[a])[0], 4))
    out['keys'] = keys
    out['cube_vs_beams_mm3'] = {a: vol(cube, beams[a]) for a in 'xyz'}

    faces = overhang(cube, A.Vector(-1, -1, -1).normalize())
    nonbed = [f for f in faces if not f['bed']]
    over = [f for f in nonbed if f['worst_deg'] > 45 + 1e-6]
    groups = {}
    for f in over:
        key = '%s r%s' % (f['surface'], f['radius_mm']) if f['radius_mm'] else f['surface']
        g = groups.setdefault(key, dict(faces=0, worst_deg=0.0, area_over_45_mm2=0.0))
        g['faces'] += 1
        g['worst_deg'] = max(g['worst_deg'], f['worst_deg'])
        g['area_over_45_mm2'] = round(g['area_over_45_mm2'] + f['area_over_45_mm2'], 3)
    bed = [f for f in faces if f['bed']]
    out['print'] = dict(build_direction='(1,1,1)/sqrt(3)', bed_faces=len(bed),
                        bed_area_mm2=round(sum(f['area_mm2'] for f in bed), 3),
                        worst_plane_deg=max(f['worst_deg'] for f in nonbed if f['surface'] == 'Plane'),
                        worst_deg=max(f['worst_deg'] for f in nonbed), over_45=groups,
                        total_area_mm2=round(sum(f['area_mm2'] for f in faces), 2))
    if os.environ.get('CORNER3_OUT'):
        o = Path(os.environ['CORNER3_OUT'])
        o.mkdir(parents=True, exist_ok=True)
        cube.exportStep(str(o / ('corner-cube-3way-%s.step' % config)))
    return out


def judge(rec):
    """The pass conditions; a failure is reported, never relaxed."""
    bad = []
    if not (rec['valid'] and rec['solids'] == 1):
        bad.append('cube is not one valid solid')
    bad += ['screws %s overlap' % k for k, v in rec['screw_pairs'].items() if v['common_mm3'] > TOL_MM3]
    bad += ['screw-%s overlaps the cube' % k for k, v in rec['screw_vs_cube'].items() if v['common_mm3'] > TOL_MM3]
    for a, row in rec['screw_vs_beams'].items():
        bad += ['screw-%s overlaps beam %s' % (a, b) for b, v in row.items() if b != a and v > TOL_MM3]
        if abs(row[a] - rec['thread_overlap_expected_mm3']) > 1e-3 * max(1.0, rec['thread_overlap_expected_mm3']):
            bad.append('screw-%s thread overlap %g != expected %g' % (a, row[a], rec['thread_overlap_expected_mm3']))
    for x in rec['access']:
        for k in ('key_vs_cube_mm3', 'key_vs_all_other_screws_mm3', 'key_vs_beams_mm3', 'insert_sweep_vs_cube_mm3',
                  'insert_sweep_vs_all_other_screws_mm3', 'insert_sweep_vs_other_beams_mm3'):
            if x[k] > TOL_MM3:
                bad.append('%s: %s = %g' % (x['screw'], k, x[k]))
    for a, k in rec['keys'].items():
        if not k['width_mm'] < k['slot_opening_mm'] or k['key_vs_own_beam_mm3'] > TOL_MM3:
            bad.append('key on +%s does not fit its slot' % a.upper())
    bad += ['cube overlaps beam %s' % a for a, v in rec['cube_vs_beams_mm3'].items() if v > TOL_MM3]
    return bad


def main():
    record = dict(engine_version='.'.join(A.Version()[:3]), engine_revision=A.Version()[3] if len(A.Version()) > 3 else '',
                  date=datetime.date.today().isoformat(), family=c3.FAMILY, generator_version=c3.VERSION, tolerance_mm3=TOL_MM3,
                  script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  family_sha256=hashlib.sha256(Path(c3.__file__).read_bytes()).hexdigest(),
                  fit_table=c3.fit_table(), sizes={})
    failures = []
    for config in sorted(c3.configurations()):
        rec = probe(config)
        rec['failures'] = judge(rec)
        failures += ['%s: %s' % (config, f) for f in rec['failures']]
        record['sizes'][config] = rec
    record['failures'] = failures
    # a .py module, not .json: the framework .gitignore drops *.json, and the selftest must find the record
    path = FRAMEWORK / 'modules/mech/custom/families/corner_cube_3way_probe.py'
    text = json.dumps(record, indent=1, sort_keys=True)
    assert "'''" not in text and '\\' not in text
    path.write_text('"""@module mech.custom.families.corner_cube_3way_probe\n'
                    'GENERATED by custom/freecad/corner3_probe.py (FreeCAD, headless); do not edit. The recorded '
                    'B-rep checks of\nthe three-way corner cube, asserted by mech_corner3_selftest.\n"""\n'
                    'import json\n\nRECORD = json.loads(r\'\'\'\n' + text + '\n\'\'\')\n')
    print('CORNER3_PROBE', 'FAIL' if failures else 'PASS', json.dumps({k: (v['identity'], v['volume_mm3'])
                                                                      for k, v in record['sizes'].items()}))
    for f in failures:
        print('  FAIL', f)


main()
