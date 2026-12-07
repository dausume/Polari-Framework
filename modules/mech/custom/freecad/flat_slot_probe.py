"""@module mech.custom.freecad.flat_slot_probe
~/opt/freecad/bin/freecadcmd this.py      (the record is always rewritten)

FreeCAD B-rep proof for the flat-printable slot (custom/flat_slot.py, extrusion_lattice FLAT-PRINTABLE SLOT), per
flat-printable system (p20-s6-flat, p30-s8-flat), on its two-slot profile (t-slots N and S, covered E and W):
  1 the section (extrusion_lattice.profile_tree with the 45 deg system values) prismatically extruded 40 mm through
    the emitted MathShape rows (extrusion_lattice._emit, interpreted by corner_cube.native_shape) is ONE valid solid;
    its volume against section area x 40 (section_properties, the grid integration);
  2 the matching T-nut (recipe tslot-nut-sloped from flat_slot.nut_design, compiled by parametric_parts) is one valid
    solid; its volume against the closed form (flat_slot.nut_volume);
  3 the nut seated in the N slot as designed (origin on the lip plane, centred): common() with the beam (0 = no
    intersection) and the B-rep distance between them (the design clearance c = 0.2 mm);
  4 bearing: the nut moved out of the beam (toward the face) by c / cos 45 closes the shoulder gap (distance 0, no
    volume); moved by a further e = 0.02 mm the shoulders overlap the lips, and the overlap volume / (e cos 45) is the
    contact area, compared with flat_slot.bearing_area; nothing else may overlap at that position;
  5 the captive ISO 4035 nut (catalogue s_nom, m, d: hexagonal prism with a d bore) in its pocket against the pocket
    top: common() with the printed body and with the beam;
  6 a bracket leg (the corner-bracket rule: t = screw d, width P - 2 x corner radius, ISO 273 medium hole) on the face
    and the ISO 7380-1 screw the bracket frame chooses (head dk x k, shank d x L, the thread envelope): common() of
    the screw with the beam, the printed nut body, the bracket leg and the steel nut's bore (all 0); the axial overlap
    of the shank with the steel nut (the thread engagement, = m) and the tip depth against the slot floor;
  7 the nut printed stem-down (build direction = the nut's -z): per face, the largest angle a downward face leans past
    vertical (90 = flat ceiling), from face normals at tessellation centroids (as corner3_probe); the bed face aside,
    every face must be <= 45 deg.
Writes custom/families/flat_slot_probe.py (RECORD, which mech_flat_slot_selftest asserts).
"""
import datetime
import hashlib
import json
import math
import sys
from pathlib import Path

import FreeCAD as A
import Part

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parents[3]
sys.path.insert(0, str(FRAMEWORK))
sys.path.insert(0, str(FRAMEWORK / 'modules'))
from mech.custom import flat_slot as fs  # noqa: E402
from mech.custom import parametric_parts as pp  # noqa: E402
from mech.custom.families import corner_cube as cc  # noqa: E402
from mech.custom.families import extrusion_lattice as el  # noqa: E402
from mech.custom.frame_brackets import _iso273_medium  # noqa: E402
from mech.mech_catalog_seed import SEED_PART_VARIANTS  # noqa: E402

TOL_MM3 = 1e-6
LENGTH = 40.0
EPS = 0.02
V = {v['name']: v for v in SEED_PART_VARIANTS}
CASES = (('p20-s6', 'M3'), ('p30-s8', 'M5'))


def dims(name):
    return json.loads(V[name]['dims_json'])


def lengths(thread):
    return sorted(dims(n)['L'] for n in V if n.startswith('iso7380-1-%sx' % thread))


def vol(a, b):
    return a.common(b).Volume


def tree_hash(tree):
    return hashlib.sha256(json.dumps(tree, sort_keys=True).encode()).hexdigest()[:24]


def overhang(shape, up):
    out = []
    for i, f in enumerate(shape.Faces):
        verts, tris = f.tessellate(0.02)
        worst, area = 0.0, 0.0
        for t in tris:
            p0, p1, p2 = (verts[k] for k in t)
            ar = (p1 - p0).cross(p2 - p0).Length / 2
            if ar < 1e-12:
                continue
            c = (p0 + p1 + p2) * (1.0 / 3)
            u, v = f.Surface.parameter(c)
            n = f.normalAt(u, v)
            worst = max(worst, math.degrees(math.asin(max(0.0, min(1.0, -n.dot(up))))))
            area += ar
        out.append(dict(face=i, surface=type(f.Surface).__name__, worst_deg=round(worst, 3), area_mm2=round(area, 4)))
    return out


def run():
    record = dict(probe='flat_slot_probe', freecad=' '.join(A.Version()[:4]), date=datetime.date.today().isoformat(),
                  length_mm=LENGTH, eps_mm=EPS, systems={})
    for base, thread in CASES:
        sysd = fs.flat_system(el.SYSTEMS[base])
        P = sysd['pitch_mm']
        spec = fs.two_slot(base)
        tree, _features, bounds = el.profile_tree(spec, system=sysd)
        props = el.section_properties(tree, bounds)
        bcm = [[bounds[0] / 10 - 0.1, bounds[1] / 10 + 0.1], [bounds[2] / 10 - 0.1, bounds[3] / 10 + 0.1],
               [-0.1, LENGTH / 10 + 0.1]]
        rows, ref = el._emit(tree, LENGTH, 'flatslot-' + base, bcm)
        beam = cc.native_shape(dict(math_bundle=dict(rows=dict(MathShapeDefinition=rows), shape_ref=ref)))
        r = dict(base=base, thread=thread, profile='two-slot (N, S t-slot; E, W covered)', tree_sha=tree_hash(tree),
                 beam_valid=beam.isValid(), beam_solids=len(beam.Solids), beam_volume_mm3=round(beam.Volume, 3),
                 section_area_mm2=props['area_mm2'], section_volume_mm3=round(props['area_mm2'] * LENGTH, 3))
        # ---- the nut --------------------------------------------------------------------------------------------
        thin = dims('iso4035-%s' % thread)
        d = float(thread[1:])
        p, words = fs.nut_design(sysd, thin, lengths(thread), d, thread)
        recipe = fs.nut_recipe(p)
        comp = pp.compile_recipe(recipe)
        nut0 = cc.native_shape(dict(math_bundle=dict(rows=comp['rows'], shape_ref=comp['shape_ref'])))
        r.update(nut_revision=comp['revision'], nut_parameters=p, nut_valid=nut0.isValid(), nut_solids=len(nut0.Solids),
                 nut_volume_mm3=round(nut0.Volume, 4), nut_closed_form_mm3=round(fs.nut_volume(p), 4))
        # nut local (x across, y along the slot, z out of the beam, origin on the lip plane) -> beam frame
        # (x, y up = the N face outward, z the beam axis): x -> -x, y -> +z, z -> +y; origin (0, P/2 - lip, L/2)
        lip = sysd['slot_lip_mm']
        rot = A.Rotation(A.Matrix(-1, 0, 0, 0, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 1))

        def placed(shape, rise=0.0):
            s = shape.copy()
            s.Placement = A.Placement(A.Vector(0, P / 2 - lip + rise, LENGTH / 2), rot).multiply(s.Placement)
            return s
        nut = placed(nut0)
        r.update(seated_common_mm3=round(vol(nut, beam), 6), seated_distance_mm=round(nut.distToShape(beam)[0], 6))
        # the design rise c / cos 45; the grammar's undercut starts 0.01 mm above the lip plane (n >= lip - 0.01,
        # extrusion_lattice._slot_parts), so the measured gap left after it is added to reach contact
        co = math.cos(math.radians(45))
        delta = p['clearance_mm'] / co
        up1 = placed(nut0, delta)
        left = up1.distToShape(beam)[0]
        contact = delta + left / co
        up2 = placed(nut0, contact + EPS)
        ov = vol(up2, beam)
        r.update(pulled_rise_mm=round(delta, 6), pulled_common_mm3=round(vol(up1, beam), 6),
                 pulled_distance_mm=round(left, 6), contact_rise_mm=round(contact, 6),
                 contact_common_mm3=round(vol(placed(nut0, contact), beam), 6), overlap_eps_mm3=round(ov, 6),
                 contact_area_mm2=round(ov / (EPS * co), 3), bearing_area_closed_mm2=round(fs.bearing_area(p), 3),
                 stem_top_at_contact_mm=round(p['slot_lip_mm'] - p['stem_height_mm'] - contact, 6))
        # ---- captive steel nut against the pocket top (nut local, then placed) ------------------------------------
        s_nom, m = float(thin['s_nom']), float(thin['m'])
        pts = [A.Vector(s_nom / math.sqrt(3) * math.cos(math.radians(30 + 60 * k)),
                        s_nom / math.sqrt(3) * math.sin(math.radians(30 + 60 * k)), 0) for k in range(6)]
        # vertices at 30 + 60 k deg: flats face +-x and the corners point +-y, as the pocket (parametric_parts)
        hexa = Part.Face(Part.makePolygon(pts + [pts[0]])).extrude(A.Vector(0, 0, m))
        hexa = hexa.cut(Part.makeCylinder(d / 2, m))
        z_top = lip - p['nut_top_mm']
        hexa.translate(A.Vector(0, 0, z_top - m))
        steel = placed(hexa)
        r.update(steel_common_body_mm3=round(vol(steel, nut), 6), steel_common_beam_mm3=round(vol(steel, beam), 6),
                 steel_nut=dict(row='iso4035-%s' % thread, s_nom=s_nom, m=m, d=d))
        # ---- bracket leg and screw (beam frame; face at y = P/2) --------------------------------------------------
        t = d
        width = P - 2 * sysd['corner_radius_mm']
        hole = _iso273_medium(d)
        leg = Part.makeBox(width, t, 30.0, A.Vector(-width / 2, P / 2, LENGTH / 2 - 15.0))
        leg = leg.cut(Part.makeCylinder(hole / 2, t, A.Vector(0, P / 2, LENGTH / 2), A.Vector(0, 1, 0)))
        head = dims('iso7380-1-%sx%g' % (thread, lengths(thread)[0]))
        lo, hi = t + p['nut_top_mm'] + p['nut_height_mm'], t + sysd['slot_depth_mm']
        L = next(x for x in lengths(thread) if lo - 1e-9 <= x <= hi + 1e-9)
        top = P / 2 + t
        shank = Part.makeCylinder(d / 2, L, A.Vector(0, top - L, LENGTH / 2), A.Vector(0, 1, 0))
        headc = Part.makeCylinder(head['dk'] / 2, head['k'], A.Vector(0, top, LENGTH / 2), A.Vector(0, 1, 0))
        screw = shank.fuse(headc).removeSplitter()
        steel_span = (P / 2 - lip + z_top - m, P / 2 - lip + z_top)        # beam y of the steel nut
        engage = max(0.0, min(steel_span[1], top) - max(steel_span[0], top - L))
        r.update(screw='iso7380-1-%sx%g' % (thread, L), screw_rule='first L in [t + pocket bottom, t + depth] = '
                 '[%g, %g]' % (lo, hi), bracket_leg=dict(t=t, width=width, hole=hole),
                 screw_common_beam_mm3=round(vol(screw, beam), 6), screw_common_body_mm3=round(vol(screw, nut), 6),
                 screw_common_leg_mm3=round(vol(screw, leg), 6), screw_common_steel_mm3=round(vol(screw, steel), 6),
                 leg_common_beam_mm3=round(vol(leg, beam), 6), leg_common_nut_mm3=round(vol(leg, nut), 6),
                 engagement_mm=round(engage, 6), tip_depth_mm=round(L - t, 6),
                 floor_depth_mm=sysd['slot_depth_mm'])
        # ---- the nut printed stem-down -------------------------------------------------------------------------------
        faces = overhang(nut0, A.Vector(0, 0, -1))
        zmax = max(v.Point.z for v in nut0.Vertexes)
        bed = [f['face'] for f in faces if f['surface'] == 'Plane'
               and abs(nut0.Faces[f['face']].BoundBox.ZMin - zmax) < 1e-6
               and abs(nut0.Faces[f['face']].BoundBox.ZMax - zmax) < 1e-6]
        r.update(nut_print=dict(build_direction='nut -z (stem on the bed)', bed_faces=bed,
                                worst_off_bed_deg=max(f['worst_deg'] for f in faces if f['face'] not in bed),
                                faces=faces))
        r['nut_design_words'] = words
        record['systems'][base + '-flat'] = r
    return record


def main():
    rec = run()
    text = json.dumps(rec, sort_keys=True, indent=1)
    path = FRAMEWORK / 'modules' / 'mech' / 'custom' / 'families' / 'flat_slot_probe.py'
    path.write_text('"""@module mech.custom.families.flat_slot_probe\n\nRecorded by custom/freecad/flat_slot_probe.py '
                    '(FreeCAD headless). Do not edit by hand; rerun the probe.\n"""\n'
                    'import json\n\nRECORD = json.loads(r\'\'\'\n' + text + '\n\'\'\')\n')
    for k, r in rec['systems'].items():
        print(k, {x: r[x] for x in r if not isinstance(r[x], (dict, list))})


main()
