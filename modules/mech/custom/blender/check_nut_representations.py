"""Independent native exterior membership versus the supplied final math field.

Corner/face probes avoid the unregistered thread phase. No fit is inferred.
"""
import os,sys,json,math
from pathlib import Path
import FreeCAD as A,Part
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,verified,sha
from nut_contracts import validate_nut_bundle,manager_from_rows,evaluate_equation

def main():
    root=Path(os.environ['CHASSIS_ROOT']);out=root/'econ-nut-comparison';out.mkdir(exist_ok=True)
    sys.path.insert(0,str(root/'fasteners/FastenersWB'));import FastenersCmd
    math_manifest=read(root/'nut-math/MANIFEST.json');records=[]
    for name,folder,example,alignment in [('iso4032-M3',root/'fasteners','ISO4032-M3-RH-basic.json',math.pi/6),('din562-M3',root/'fasteners/square-nut','DIN562-M3-RH-basic.json',0.)]:
        manifest=read(folder/'MANIFEST.json');native=verified(folder,name+'.FCStd',manifest['files'][name+'.FCStd']['sha256'])
        bundle_path=verified(root/'nut-math',example,math_manifest['files'][example]['sha256']);bundle=validate_nut_bundle(read(bundle_path))
        doc=A.openDocument(str(native));shape=doc.getObject('Fastener').Shape.copy();A.closeDocument(doc.Name)
        mgr=manager_from_rows(bundle['rows']);field=mgr.objectTables['MatrixEquationDefinition'][bundle['field_ref']]
        spec=bundle['nut_spec'];apothem=spec['af_mm']/2;corner=apothem/math.cos(math.pi/spec['sides']);points=[]
        # Polygon-corner ray in the native frame, kept away from the thread cavity.
        angle=spec['phase_rad']+math.pi/spec['sides']+alignment
        for inset in (.025,.1,.25):
            radius=corner-inset
            for z in (.025,.1,spec['height_mm']/2,spec['height_mm']-.1):
                x,y=radius*math.cos(angle),radius*math.sin(angle)
                local=[(x*math.cos(alignment)+y*math.sin(alignment))/10,(-x*math.sin(alignment)+y*math.cos(alignment))/10,z/10,1.]
                value=float(evaluate_equation(field,{'p':local},manager=mgr));point=A.Vector(x,y,z)
                points.append(dict(point_native_mm=[x,y,z],native_inside=shape.isInside(point,1e-7,False),math_inside=value<0,native_boundary_distance_mm=Part.Vertex(point).distToShape(Part.makeCompound(shape.Faces))[0]))
        records.append(dict(source=name,native_sha256=sha(native),math_sha256=sha(bundle_path),math_display_alignment_rad=alignment,points=points,disagreements=sum(p['native_inside']!=p['math_inside'] for p in points),thread_region_compared=False))
    report=dict(freecad_version=A.Version(),OCC=Part.OCC_VERSION,records=records,scope='Selected exterior corner membership only; no thread phase registration, fit or manufacturing acceptance',physical_completion_verified=False)
    (out/'NATIVE-MATH-EXTERIOR.json').write_text(json.dumps(report,indent=2)+'\n');print('NATIVE_MATH_COMPARISON',[(r['source'],r['disagreements']) for r in records],flush=True)
main()
