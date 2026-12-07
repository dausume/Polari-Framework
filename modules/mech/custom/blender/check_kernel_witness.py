"""Read-only strict-inside witness for known OCC false-empty intersection."""
import FreeCAD as A,Part,json,hashlib,sys,os
from pathlib import Path
root=Path(os.environ['CHASSIS_ROOT']);(root/'econ-kernel-crosscheck').mkdir(exist_ok=True);sys.path.insert(0,str(root/'fasteners/FastenersWB'));import FastenersCmd
paths=['prepared-beams/B200-bothends-M3-depth12-study.FCStd','fasteners/iso7380-1-M3x10.FCStd'];shapes=[]
for p,name in zip(paths,['PreparedBeam','Fastener']):
 d=A.openDocument(str(root/p));shapes.append(d.getObject(name).Shape.copy());A.closeDocument(d.Name)
b,s=shapes;s.Placement=A.Placement(A.Vector(0,0,101.4),A.Rotation(A.Vector(0,0,1),30));point=A.Vector(1.3,0,95.0625)
report=dict(FreeCAD=A.Version(),OCC=Part.OCC_VERSION,source_hashes={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in paths},point_mm=list(point),strict_inside_beam=b.isInside(point,1e-7,False),strict_inside_screw=s.isInside(point,1e-7,False),beam_boundary_distance_mm=Part.Vertex(point).distToShape(Part.makeCompound(b.Faces))[0],screw_boundary_distance_mm=Part.Vertex(point).distToShape(Part.makeCompound(s.Faces))[0],common_volume_mm3=b.common(s).Volume,fit_accepted=False)
(root/'econ-kernel-crosscheck/WITNESS.json').write_text(json.dumps(report,indent=2)+'\n');print('WITNESS',json.dumps(report),flush=True)
