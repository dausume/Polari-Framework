"""BRep tool insertion into the explicitly provisional loose chassis screw.

CHASSIS_ARTIFACTS points to the source/corner and joint-fit artifact directory.
Roll alignment is measured by candidate envelopes; no torque/contact solver.
"""
import hashlib
import json
import math
import os
from pathlib import Path


def main():
    import FreeCAD as A
    import Part
    root=Path(os.environ['CHASSIS_ARTIFACTS']);out=root/'socket-access';out.mkdir(exist_ok=True)
    report_path=root/'joint-fit/CONTINUOUS_BOUND.json'
    report_bytes=report_path.read_bytes(); fit=json.loads(report_bytes)
    socket=fit['socket_target'];x,y,z=socket['socket_bottom_axis_point_mm']
    near=x+.05;far=socket['mouth_axis_point_mm'][0]+50
    screw_path=root/'joint-fit/WB_M3x10_loose_insertion_common_frame.step'
    screw=Part.Shape();screw.read(str(screw_path))
    src=A.openDocument(str(root/'source/corner/Source_rear_right_blind_corner.FCStd'))
    beams=[(name,src.getObject(name).Shape) for name in ('Part__Feature011','Part__Feature010','Part__Feature001')]
    def tool(af,roll):
        radius=af/math.sqrt(3)
        vv=[A.Vector(near,y+radius*math.cos(roll+i*math.pi/3),z+radius*math.sin(roll+i*math.pi/3)) for i in range(6)]
        return Part.Face(Part.makePolygon(vv+[vv[0]])).extrude(A.Vector(far-near,0,0))
    cases=[]
    for degrees in (0,15,30):
        shape=tool(2,math.radians(degrees));contacts=[{'object':n,'overlap_mm3':s.common(shape).Volume,'distance_mm':s.distToShape(shape)[0]} for n,s in beams+[('candidate-screw',screw)]]
        cases.append({'roll_degrees':degrees,'contacts':contacts,'total_overlap_mm3':sum(c['overlap_mm3'] for c in contacts)})
    best=min(cases,key=lambda c:c['total_overlap_mm3'])
    assert best['total_overlap_mm3']<1e-6,best
    wide=tool(2.1,math.radians(best['roll_degrees']));negative=screw.common(wide).Volume
    assert negative>1e-6,negative
    doc=A.newDocument('LooseScrewDriverAccess')
    for name,s in beams+[('CandidateScrew',screw),('AlignedDriver',tool(2,math.radians(best['roll_degrees'])))]:
        o=doc.addObject('PartDesign::Feature',name);o.Shape=s
    doc.recompute();doc.saveAs(str(out/'socket-access.FCStd'))
    result=dict(schema='polari.chassis-socket-access.v1',cases=cases,selected_roll_degrees=best['roll_degrees'],
                negative_2_1mm_AF_screw_overlap_mm3=negative,tool_across_flats_mm=2,
                axis_direction=[-1,0,0],near_x_mm=near,far_x_mm=far,
                socket_insertion_depth_mm=socket['mouth_axis_point_mm'][0]-near,
                source_fit_sha256=hashlib.sha256(report_bytes).hexdigest(),
                source_screw_sha256=hashlib.sha256(screw_path.read_bytes()).hexdigest(),
                script_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                limitations=['Provisional loose screw at 0.3mm setback, not final seating.',
                 'Tool end stops0.05mm before nominal socket bottom; chosen study parameter.',
                 'Convex straight shaft insertion envelope; no handle or rotating sweep.',
                 'Only three beams and candidate screw tested; no torque/preload/contact dynamics.'])
    (out/'REPORT.json').write_text(json.dumps(result,indent=2)+'\n')
    A.closeDocument(doc.Name);A.closeDocument(src.Name)


main()
