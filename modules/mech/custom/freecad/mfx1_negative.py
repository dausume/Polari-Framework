"""@module mech.custom.freecad.mfx1_negative
CX-035 deliberate M5 shaft in the generated M4 bracket clearance hole.
Local mating control: isolate clearance from the baseline placement errors.
CX035_NEGATIVE_OUT=dir FreeCADCmd this.py
"""
import json,os,hashlib,platform
from pathlib import Path
from datetime import datetime,timezone


def main():
    import FreeCAD as A,Part
    root=Path(__file__).resolve().parents[1]/'reference/mfx-1'
    source=root/'mfx-1.FCStd';inputs=json.loads((root/'INPUT.json').read_text())
    out=Path(os.environ['CX035_NEGATIVE_OUT']);out.mkdir(parents=True,exist_ok=True)
    doc=A.openDocument(str(source));part=doc.getObject('bracket_1');shape=part.Group[-1].Shape
    dims=inputs['variants']['bracket-inner-20']['variant']['dims_json']
    measurements=[]
    for diameter in [4,5]:
        shaft=Part.makeCylinder(diameter/2,dims['thickness'],A.Vector(dims['screw_offset_a'],dims['slot_w']/2,0))
        overlap=shape.common(shaft).Volume
        measurements.append({'shaft_diameter_mm':diameter,'bracket_clearance_mm':dims['screw_d']+.5,
                             'freecad_interference_mm3':overlap,'tolerance_mm3':1e-8,
                             'verdict':'interference' if overlap>1e-8 else 'clear'})
    result={'scope':'local shaft/hole clearance control using the actual mfx-1 native bracket solid; not the baseline world-space placement',
            'measurements':measurements,'expected':'M4 clear; M5 interferes','passed':measurements[0]['verdict']=='clear' and measurements[1]['verdict']=='interference'}
    (out/'COMPARE.json').write_text(json.dumps(result,indent=2)+'\n')
    h=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    ref={'engine_version':A.Version(),'machine':platform.node(),'date':datetime.now(timezone.utc).isoformat(),'script_sha256':h(Path(__file__)),
         'model_sha256':h(source),'inputs_sha256':h(root/'INPUT.json'),
         'files':{'COMPARE.json':{'sha256':h(out/'COMPARE.json'),'bytes':(out/'COMPARE.json').stat().st_size}}}
    (out/'REFERENCE.json').write_text(json.dumps(ref,indent=2)+'\n');A.closeDocument(doc.Name)
    if not result['passed']:raise RuntimeError('Negative fit control failed')

if os.environ.get('CX035_NEGATIVE_OUT'):main()
