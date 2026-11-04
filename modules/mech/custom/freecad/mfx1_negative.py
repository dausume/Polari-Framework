"""@module mech.custom.freecad.mfx1_negative
CX-035 deliberate M5 shaft in a standalone 4.5-mm clearance coupon.
Legacy local clearance control, not the corrected threaded inner bracket.
CX035_NEGATIVE_OUT=dir FreeCADCmd this.py
"""
import json,os,hashlib,platform
from pathlib import Path
from datetime import datetime,timezone


def main():
    import FreeCAD as A,Part
    root=Path(__file__).resolve().parents[1]/'reference/mfx-1'
    inputs=json.loads((root/'INPUT.json').read_text())
    out=Path(os.environ['CX035_NEGATIVE_OUT']);out.mkdir(parents=True,exist_ok=True)
    dims=inputs['variants']['bracket-inner-20']['variant']['dims_json']
    doc=A.newDocument('ClearanceControl')
    blank=doc.addObject('Part::Box','Coupon');blank.Length=blank.Width=10;blank.Height=dims['thickness']
    hole=doc.addObject('Part::Cylinder','Clearance');hole.Radius=(dims['screw_d']+.5)/2;hole.Height=dims['thickness'];hole.Placement.Base=A.Vector(5,5,0)
    cut=doc.addObject('Part::Cut','DrilledCoupon');cut.Base=blank;cut.Tool=hole
    for o in [blank,hole,cut]:
        o.addProperty('App::PropertyString','PolariRow','Polari');o.PolariRow='reference:legacy-clearance-control'
        if o.ViewObject:o.ViewObject.Visibility=o==cut
    doc.recompute();shape=cut.Shape;assert shape.isValid() and len(shape.Solids)==1
    doc.saveAs(str(out/'clearance-control.FCStd'))
    measurements=[]
    for diameter in [4,5]:
        shaft=Part.makeCylinder(diameter/2,dims['thickness'],A.Vector(5,5,0))
        overlap=shape.common(shaft).Volume
        measurements.append({'shaft_diameter_mm':diameter,'bracket_clearance_mm':dims['screw_d']+.5,
                             'freecad_interference_mm3':overlap,'tolerance_mm3':1e-8,
                             'verdict':'interference' if overlap>1e-8 else 'clear'})
    result={'scope':'standalone 10x10 clearance coupon; 4.5-mm hole is the legacy nominal+0.5 knob, not the corrected inner-bracket thread',
            'measurements':measurements,'expected':'M4 clear; M5 interferes','passed':measurements[0]['verdict']=='clear' and measurements[1]['verdict']=='interference'}
    (out/'COMPARE.json').write_text(json.dumps(result,indent=2)+'\n')
    h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    ref={'engine_version':A.Version(),'machine':platform.node(),'date':datetime.now(timezone.utc).isoformat(),'script_sha256':h(Path(__file__)),
         'model_sha256':h(out/'clearance-control.FCStd'),'inputs_sha256':h(root/'INPUT.json'),
         'files':{'COMPARE.json':{'sha256':h(out/'COMPARE.json'),'bytes':(out/'COMPARE.json').stat().st_size}}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2)+'\n');A.closeDocument(doc.Name)
    if not result['passed']:raise RuntimeError('Negative fit control failed')

if os.environ.get('CX035_NEGATIVE_OUT'):main()
