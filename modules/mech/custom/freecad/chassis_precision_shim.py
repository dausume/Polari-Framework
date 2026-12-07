"""Editable ideal annular shim, with source-cited chosen dimensions.

Run FreeCADCmd with CHASSIS_SHIM_OUT set. No external workbench, material,
standard certification, edge profile, manufacturing tolerance or load is assumed.
"""
import hashlib
import json
import math
import os
from pathlib import Path


def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def run(out):
    import FreeCAD as A
    import Part
    import MeshPart
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    doc=A.newDocument('PrecisionShimCandidate')
    dims=doc.addObject('App::FeaturePython','Parameters')
    for name,value in [('InnerDiameter',3.),('OuterDiameter',6.),('Thickness',.5)]:
        dims.addProperty('App::PropertyLength',name,'Geometry');setattr(dims,name,value)
    outer=doc.addObject('Part::Cylinder','Outer');bore=doc.addObject('Part::Cylinder','Bore')
    outer.setExpression('Radius','Parameters.OuterDiameter / 2');bore.setExpression('Radius','Parameters.InnerDiameter / 2')
    for obj in (outer,bore):obj.setExpression('Height','Parameters.Thickness')
    result=doc.addObject('Part::Cut','Shim');result.Base=outer;result.Tool=bore
    result.addProperty('App::PropertyString','Qualification','Evidence')
    result.Qualification='Ideal sharp3x6x0.5mm annulus from selected BOM dimensions; no manufactured-edge, tolerance, material, load or washer-standard equivalence'
    records=[]
    for thickness,name in [(.5,'shim-3x6x0.5'),(1.,'shim-3x6x1-edit')]:
        dims.Thickness=thickness;doc.recompute()
        r,R,t=dims.InnerDiameter.Value/2,dims.OuterDiameter.Value/2,dims.Thickness.Value
        if not 0<r<R or t<=0:raise ValueError('Invalid annular dimensions')
        s=result.Shape
        assert s.isValid() and len(s.Solids)==1
        volume=math.pi*(R*R-r*r)*t;iz=math.pi*t*(R**4-r**4)/2;ix=iz/2+volume*t*t/12
        assert abs(s.Volume-volume)<1e-8
        inertia=s.Solids[0].MatrixOfInertia
        assert max(abs(a-b) for a,b in zip([inertia.A11,inertia.A22,inertia.A33],[ix,ix,iz]))<1e-7
        fc=out/(name+'.FCStd');doc.saveAs(str(fc));step=out/(name+'.step');Part.export([result],str(step))
        mesh=MeshPart.meshFromShape(Shape=s,LinearDeflection=.005,AngularDeflection=.1,Relative=False)
        assert mesh.isSolid();mesh.write(str(out/(name+'.stl')))
        restored=Part.Shape();restored.read(str(step));assert restored.isValid() and len(restored.Solids)==1
        assert abs(restored.Volume-volume)<1e-7
        records.append(dict(name=name,thickness_mm=t,volume_mm3=volume,volume_inertia_centroid_mm5=[ix,ix,iz],
                            step_volume_error_mm3=abs(restored.Volume-volume),mesh_triangles=mesh.CountFacets,mesh_watertight=True,
                            mesh_relative_volume_error=abs(mesh.Volume-volume)/volume))
        assert records[-1]['mesh_relative_volume_error']<.005
    A.closeDocument(doc.Name)
    for rec in records:
        d=A.openDocument(str(out/(rec['name']+'.FCStd')))
        for obj in d.Objects:obj.touch()
        d.recompute();s=d.getObject('Shim').Shape
        assert s.isValid() and abs(s.Volume-rec['volume_mm3'])<1e-8
        rec['native_reopen_volume_error_mm3']=abs(s.Volume-rec['volume_mm3']);A.closeDocument(d.Name)
    report=dict(schema='polari.annular-spacer-native.v1',units='mm',FreeCAD=A.Version(),OCC=Part.OCC_VERSION,
                examples=records,parameters=dict(inner_diameter_mm=3,outer_diameter_mm=6),
                datum='XY concentric; bottomZ0; height+Z',material=None,mass=None,fit_verified=False,
                limitation='Thickness1mm is an editable demonstration, not a second manual requirement. Sharp ideal annulus, not exact source washer geometry or certified DIN988.')
    (out/'REPORT.json').write_text(json.dumps(report,indent=2)+'\n')
    (out/'MANIFEST.json').write_text(json.dumps({'generator_sha256':sha(__file__),'files':{p.name:{'sha256':sha(p),'bytes':p.stat().st_size} for p in out.iterdir() if p.suffix.lower() in ('.fcstd','.step','.stl') or p.name=='REPORT.json'}},indent=2)+'\n')
    print('CHASSIS_SHIM_PASS',json.dumps(records),flush=True)


if os.environ.get('CHASSIS_SHIM_OUT'):run(os.environ['CHASSIS_SHIM_OUT'])
