"""Independent nominal WB solid overlap study, not torque/contact dynamics."""
import os,json,hashlib
from pathlib import Path
import FreeCAD as A
import Part

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
    root=Path(os.environ['CHASSIS_ROOT']);out=root/'econ-nut-phase';out.mkdir(exist_ok=True)
    manifest=json.loads((root/'fasteners/MANIFEST.json').read_text());names=['iso7380-1-M3x12.step','iso4032-M3.step'];shapes=[]
    for name in names:
        path=root/'fasteners'/name
        if sha(path)!=manifest['files'][name]['sha256']:raise ValueError('Untrusted solid')
        s=Part.read(str(path))
        if not s.isValid() or len(s.Solids)!=1:raise ValueError('Invalid source solid')
        shapes.append(s)
    screw,nut=shapes;nut.translate(A.Vector(0,0,-8))
    records=[]
    # Nut occupies z[-8,-5.6], away from screw head and tip/runout.
    for angle in range(0,360,30):
        s=screw.copy();s.rotate(A.Vector(),A.Vector(0,0,1),angle)
        records.append(dict(phase_degrees=angle,overlap_mm3=s.common(nut).Volume))
    best=min(records,key=lambda r:r['overlap_mm3']); motions=[]
    # Both signs tested as geometric hypotheses; do not label a fit from handedness alone.
    for sign in (-1,1):
        for delta in (45,90,135,180):
            s=screw.copy();s.rotate(A.Vector(),A.Vector(0,0,1),best['phase_degrees']+delta)
            dz=sign*.5*delta/360;s.translate(A.Vector(0,0,dz))
            motions.append(dict(travel_sign=sign,delta_degrees=delta,travel_mm=dz,overlap_mm3=s.common(nut).Volume))
    report=dict(schema='polari.blender-nut-phase-probe/1',source_hashes={n:sha(root/'fasteners'/n) for n in names},script_sha256=sha(Path(__file__)),freecad_version=A.Version(),nut_translation_mm=[0,0,-8],phase_samples=records,best_sample=best,helical_sign_probes=motions,limitations=['Coarse phase search; no tolerance or fit certificate','Nominal source BRep, not measured hardware','Opposite travel sign is a kinematic negative control, not a manufactured left-hand nut','No friction, force, torque or preload'],physical_completion_verified=False)
    (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n');print('NUT_PHASE_COMPLETE',json.dumps(best),flush=True)
main()
