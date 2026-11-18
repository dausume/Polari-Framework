"""Independent exact BRep bounds for outside roll and complete shaft travel."""
import os, json, math, hashlib
from pathlib import Path
import FreeCAD as A
import Part

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    root=Path(os.environ['CHASSIS_ROOT']); out=root/'econ-loose-tool'; out.mkdir(exist_ok=True)
    plan_path=root/'assembly/LOOSE-STUDY.json'; plan=json.loads(plan_path.read_text())
    t=plan['animation_plan']['tools_separate'][0]; length=25.0
    source=root/'source/corner/Source_rear_right_blind_corner.FCStd'
    doc=A.openDocument(str(source)); datum=json.loads((root/'source/corner/DATUMS.json').read_text())
    shapes=[(r['name'],doc.getObject(r['name']).Shape) for r in datum['source_objects']]
    screw=root/'joint-fit/WB_M3x10_loose_insertion_common_frame.step'
    shapes.append(('candidate-screw',Part.read(str(screw))))
    near,far=t['near_x_mm'],t['far_x_mm']; y,z=t['axis_yz_mm']; radius=t['across_flats_mm']/math.sqrt(3)
    def prism(roll):
        vertices=[A.Vector(near,y+radius*math.cos(math.radians(roll)+i*math.pi/3),z+radius*math.sin(math.radians(roll)+i*math.pi/3)) for i in range(6)]
        return Part.Face(Part.makePolygon(vertices+[vertices[0]])).extrude(A.Vector(far+length-near,0,0))
    cases=[('outside-roll-bound',Part.makeCylinder(radius,length,A.Vector(far,y,z),A.Vector(1,0,0))),('complete-translation',prism(t['roll_degrees'])),('wrong-roll-negative',prism(0))]
    reports=[]; result=A.newDocument('IndependentLooseTool')
    for name,shape in shapes+cases:
        obj=result.addObject('PartDesign::Feature',name.replace('-','_')); obj.Shape=shape
    for name,shape in cases:
        contacts=[dict(object=n,overlap_mm3=s.common(shape).Volume,distance_mm=s.distToShape(shape)[0]) for n,s in shapes]
        reports.append(dict(case=name,contacts=contacts,total_overlap_mm3=sum(c['overlap_mm3'] for c in contacts)))
    passed=all(r['total_overlap_mm3']<1e-6 for r in reports[:2]) and reports[2]['total_overlap_mm3']>1e-6
    report=dict(schema='polari.blender-loose-tool-bound/1',passed=passed,shaft_length_mm=length,cases=reports,study_sha256=digest(plan_path),source_sha256=digest(source),screw_sha256=digest(screw),script_sha256=digest(Path(__file__)),freecad_version=A.Version(),limits=['Only three beams and loose candidate screw','No handle, tightening, torque or force simulation','Outside roll cylinder is conservative; insertion uses full convex swept prism'])
    result.recompute();result.saveAs(str(out/'tool-bounds.FCStd'));(out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
    print('LOOSE_TOOL_BOUND',passed,flush=True)
    if not passed: raise ValueError('Tool envelope controls failed')
main()
