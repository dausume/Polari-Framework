"""Offline BRep sweep of a 2mm AF driver through source chassis access hole.

Run with freecad.cmd; CHASSIS_CORNER_DIR and CHASSIS_ACCESS_OUT are required.
This checks a straight shaft envelope with screw absent, not socket engagement.
"""
import hashlib
import json
import math
import os
from pathlib import Path


def main():
    import FreeCAD as A
    import Part
    root = Path(os.environ['CHASSIS_CORNER_DIR'])
    out = Path(os.environ['CHASSIS_ACCESS_OUT']); out.mkdir(parents=True, exist_ok=True)
    datum_bytes = (root/'DATUMS.json').read_bytes()
    datum = json.loads(datum_bytes)
    source = root/'Source_rear_right_blind_corner.FCStd'
    doc = A.openDocument(str(source))
    shapes = [(row['name'], doc.getObject(row['name']).Shape) for row in datum['source_objects']]
    x, y, z = datum['datum_contact_boundary_mm']
    # Single convex swept volume = union of all translated shaft positions along X.
    # 50mm free length +15mm beam crossing; no handle or unmodeled screw included.
    near = x + .1
    far = datum['driver_ray_start_mm'][0]
    radius = 2 / math.sqrt(3)
    def envelope(offset):
        vertices = [A.Vector(near, y+offset+radius*math.cos(i*math.pi/3),
                             z+radius*math.sin(i*math.pi/3)) for i in range(6)]
        vertices.append(vertices[0])
        return Part.Face(Part.makePolygon(vertices)).extrude(A.Vector(far-near, 0, 0))
    reports = []
    output = A.newDocument('ChassisDriverAccess')
    for name, shape in shapes:
        obj = output.addObject('PartDesign::Feature', name); obj.Shape = shape
    for name, offset in [('coaxial', 0), ('offset_2mm_negative_control', 2)]:
        sweep = envelope(offset)
        obj = output.addObject('PartDesign::Feature', name); obj.Shape = sweep
        contacts = [{'source_object': n, 'intersection_volume_mm3': s.common(sweep).Volume,
                     'minimum_distance_mm': s.distToShape(sweep)[0]} for n, s in shapes]
        volume = sum(c['intersection_volume_mm3'] for c in contacts)
        reports.append(dict(case=name, transverse_offset_mm=offset, contacts=contacts,
                            intersects=volume > 1e-6, summed_intersection_volume_mm3=volume))
    assert not reports[0]['intersects'], reports[0]
    assert reports[1]['intersects'], reports[1]
    output.recompute(); output.saveAs(str(out/'driver-access.FCStd'))
    report = dict(schema='polari.chassis-tool-access.v1', cases=reports,
                  source_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                  datum_sha256=hashlib.sha256(datum_bytes).hexdigest(),
                  script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  freecad_version=A.Version(), tool=dict(shaft_across_flats_mm=2,
                    length_mm=far-near, near_x_mm=near, far_x_mm=far,
                    basis='manual 2mm driver; shaft length and 0.1mm stop are explicit study choices'),
                  limits=['Screw absent; socket seating and screw sweep not checked.',
                    'Only three neighboring source beams checked; no driver handle.',
                    'No tightening, torque, preload, material or friction model.',
                    'Exact BRep convex translation envelope; no time discretization.'])
    (out/'TOOL_ACCESS.json').write_text(json.dumps(report, indent=2)+'\n')
    print('CHASSIS_TOOL_ACCESS_PASS', json.dumps(reports), flush=True)
    A.closeDocument(output.Name); A.closeDocument(doc.Name)


main()
