"""Native reference comparisons; explicit local reference root, no live worker.

Existing CAD references are read only. Equality is scoped to the Nop profile;
fastener studies and the distinct Voron profile retain measured differences.
"""
import copy
import hashlib
import json
import math
from pathlib import Path
import FreeCAD as A
import Part
from . import fasteners,extrusions
from ..threads.metric_basic import manager_from_rows
from mathshapes.custom.shape_anchor import offset_field


def run(output_dir,reference_root):
    out=Path(output_dir);out.mkdir(parents=True,exist_ok=True);root=Path(reference_root)
    pins={}
    def load(relative):
        path=root/relative;pins[relative]=hashlib.sha256(path.read_bytes()).hexdigest()
        shape=Part.Shape();shape.read(str(path))
        if not shape.isValid() or len(shape.Solids)!=1:raise AssertionError('Invalid reference '+relative)
        return shape
    def field(definition):
        b=definition['math_bundle'];built=offset_field(manager_from_rows(b['rows']),b['offset_ref'])
        if not built.get('ok'):raise AssertionError(built)
        return lambda point:built['composed'](*[v/10 for v in point])<=0
    extrusion_reports=[]
    for length in [80,100,200]:
        definition=extrusions.build(extrusions.FAMILY,dict(length_mm=length,units='mm'))
        doc=A.newDocument('FamilyExtrusion');obj=extrusions.build_native(doc,definition['parameters']);doc.recompute()
        generated=obj.Shape.copy();obj_name=obj.Name;path=out/('nop-makerbeam-xl-'+str(length)+'.FCStd')
        doc.saveAs(str(path));A.closeDocument(doc.Name)
        reopened=A.openDocument(str(path));reopened.recompute();saved=reopened.getObject(obj_name).Shape.copy();A.closeDocument(reopened.Name)
        nop=load('makerbeam-20261118/native/makerbeam-xl-L'+str(length)+'.step')
        voron=load('makerbeam-20261118/review/voron-profile/Voron_reference_1515_'+str(length)+'mm.step')
        symmetric=generated.cut(nop).Volume+nop.cut(generated).Volume
        roundtrip=generated.cut(saved).Volume+saved.cut(generated).Volume
        distinct=generated.cut(voron).Volume+voron.cut(generated).Volume
        assert symmetric<1e-6 and roundtrip<1e-6,(length,symmetric,roundtrip)
        assert distinct>1,(length,distinct)
        contains=field(definition);mismatches=[];count=0
        for x in [-7.4,-6.465,-5.175,-2.49,-1.29,0,1.29,2.49,5.175,6.465,7.4]:
            for y in [-7.4,-5.175,-.4,0,.4,5.175,7.4]:
                point=[x,y,length/2];math_inside=contains(point);native_inside=generated.isInside(A.Vector(*point),1e-8,True)
                count+=1
                if math_inside!=native_inside:mismatches.append(dict(point_mm=point,math_inside=math_inside,native_inside=native_inside))
        assert not mismatches,mismatches
        extrusion_reports.append(dict(length_mm=length,nop_reference_symmetric_difference_mm3=symmetric,
            saved_roundtrip_symmetric_difference_mm3=roundtrip,voron_reference_symmetric_difference_mm3=distinct,
            nop_section_area_mm2=generated.Volume/length,voron_section_area_mm2=voron.Volume/length,
            native_regeneration_equivalent_to_retained_nop=True,voron_equivalent=False,
            math_native_sample_count=count,math_native_sample_mismatches=mismatches,math_native_global_equivalence_proven=False))
    defaults={d['family_id']:d['default_parameters'] for d in fasteners.definitions()};fastener_reports=[]
    for size in ['M2','M3']:
        p=dict(defaults['polygon-nut-basic'],size=size,phase_rad=math.pi/6)
        d=fasteners.build('polygon-nut-basic',p);s=d['math_bundle']['nut_spec'];r=s['af_mm']/2/math.cos(math.pi/6)-.02
        rel='chassis-20261118/fasteners/'+('additions/' if size=='M2' else '')+'iso4032-'+size+'.step'
        native=load(rel);contains=field(d);witnesses=[]
        for angle in [i*math.pi/3 for i in range(6)]:
            for z in [.025,s['height_mm']/2,s['height_mm']-.025]:
                point=[r*math.cos(angle),r*math.sin(angle),z]
                m=contains(point);n=native.isInside(A.Vector(*point),1e-8,True)
                if m!=n:witnesses.append(dict(point_mm=point,math_inside=m,native_inside=n))
        assert witnesses,'Chamfer omission control must distinguish '+size
        fastener_reports.append(dict(family_id=d['family_id'],parameters=p,reference=rel,native_equivalent=False,
            tested_points=18,mismatch_witnesses=witnesses,scope='Exterior chamfer witnesses; no thread fit claim'))
    # Compare explicit omitted whole-part details without silently aligning phase.
    for family,rel,points,translation in [
        ('button-screw-basic-study','chassis-20261118/fasteners/m3x30/iso7380-1-M3x30.step',
            [[r*math.cos(i*math.pi/6),r*math.sin(i*math.pi/6),z] for r in [2,2.4,2.8] for i in range(12) for z in [1.4,1.6]], [0,0,0]),
        ('iut-insert-basic','chassis-20261118/heat-insert-representations/assets/M3x5x4-IUT-style-candidate.step',
            [[r*math.cos(i*math.pi/12),r*math.sin(i*math.pi/12),z] for r in [2.25,2.4,2.48] for i in range(24) for z in [.2,1,2,3,3.8]], [0,0,-4]),
    ]:
        d=fasteners.build(family,defaults[family]);native=load(rel);contains=field(d);mismatches=[]
        for point in points:
            native_point=[point[i]+translation[i] for i in range(3)]
            m=contains(point);n=native.isInside(A.Vector(*native_point),1e-8,True)
            if m!=n:mismatches.append(dict(math_point_mm=point,native_point_mm=native_point,math_inside=m,native_inside=n))
        assert mismatches,'Omitted-detail control must distinguish '+family
        fastener_reports.append(dict(family_id=family,parameters=defaults[family],reference=rel,native_equivalent=False,
            math_to_native_translation_mm=translation,tested_points=len(points),mismatch_count=len(mismatches),
            mismatch_witnesses=mismatches[:12],scope='Bounded omitted-detail witnesses, not full surface/error/fit qualification'))
    report=dict(ok=True,engine=dict(name='FreeCAD',version=A.Version()),extrusions=extrusion_reports,fasteners=fastener_reports,
        source_pins=pins,scope='Existing source-defined CAD comparisons; no tolerance relaxation, no material or thread-fit qualification')
    (out/'NATIVE-COMPARISON.json').write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print('PRIORITY_1_2_NATIVE_PASS',str(out/'NATIVE-COMPARISON.json'))
    return report
