"""Native FreeCAD round-trip and adversarial equivalence checks.

Run inside FreeCAD Python; output directory argv[1] when run with Python, or
POLARI_COMPACT_TEST_OUTPUT env for FreeCADCmd. Uses independent kernel reference
solids (not vendor/source equivalence claims). Does not touch existing documents.
"""
import copy
import hashlib
import json
import math
import os
from pathlib import Path
import FreeCAD as A
import Part
from ..parametric_parts import family_schemas, compile_recipe, canonical_json
from .compact_parts import build, compare, regenerate_file


def run(output_dir):
    output=Path(output_dir);output.mkdir(parents=True,exist_ok=True)
    spacer=family_schemas()[0]['default'];plate=family_schemas()[1]['default']
    plate['features']=[dict(id='mount-A',kind='through-hole',x_mm=-10,y_mm=0,diameter_mm=3),
                       dict(id='mount-B',kind='through-hole',x_mm=10,y_mm=0,diameter_mm=3)]
    reports=[]
    file_regeneration=[]
    for recipe in [spacer,plate]:
        name=recipe['family']; c=compile_recipe(recipe);p=recipe['parameters'];t=p['thickness_mm']
        # Independent reference construction through the existing CAD kernel.
        if name=='annular-spacer':
            reference=Part.makeCylinder(p['outer_diameter_mm']/2,t).cut(Part.makeCylinder(p['inner_diameter_mm']/2,t))
            expected_volume=math.pi*(p['outer_diameter_mm']**2-p['inner_diameter_mm']**2)*t/4
        else:
            reference=Part.makeBox(p['width_mm'],p['height_mm'],t,A.Vector(-p['width_mm']/2,-p['height_mm']/2,0))
            for f in recipe['features']:
                reference=reference.cut(Part.makeCylinder(f['diameter_mm']/2,t,A.Vector(f['x_mm'],f['y_mm'],0)))
            expected_volume=(p['width_mm']*p['height_mm']-sum(math.pi*f['diameter_mm']**2/4 for f in recipe['features']))*t
        assert abs(reference.Volume-expected_volume)<1e-6
        refdoc=A.newDocument('Reference');refobj=refdoc.addObject('PartDesign::Feature','ReferenceSolid');refobj.Shape=reference
        refpath=output/(name+'-reference.FCStd');refdoc.recompute();refdoc.saveAs(str(refpath));A.closeDocument(refdoc.Name)
        recipe_path=output/(name+'.json');recipe_path.write_text(canonical_json(recipe)+'\n')
        doc=A.newDocument('Generated');obj=build(doc,json.loads(recipe_path.read_text()));object_name=obj.Name
        path=output/(name+'-generated.FCStd');doc.saveAs(str(path));A.closeDocument(doc.Name)
        refdoc=A.openDocument(str(refpath));doc=A.openDocument(str(path));doc.recompute()
        obj=doc.getObject(object_name);reference=refdoc.getObject('ReferenceSolid').Shape
        report=compare(reference,obj.Shape,reference_interfaces=c['interfaces'],candidate_interfaces=json.loads(obj.InterfacesJSON))
        assert report['equivalent'],report
        assert obj.GeometryRevision==c['revision']
        assert json.loads(obj.CompactRecipe)==c['recipe']
        # Rebuild a second time solely from the compact recipe carried by FCStd.
        second=A.newDocument('Regenerated');again=build(second,json.loads(obj.CompactRecipe))
        again_report=compare(reference,again.Shape,reference_interfaces=c['interfaces'],candidate_interfaces=json.loads(again.InterfacesJSON))
        assert again_report['equivalent'],again_report
        reports.append(dict(family=name,round_trip=report,second_generation=again_report,analytic_volume_mm3=expected_volume,
                            recipe_sha256=hashlib.sha256(recipe_path.read_bytes()).hexdigest(),
                            reference_sha256=hashlib.sha256(refpath.read_bytes()).hexdigest(),
                            generated_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
        A.closeDocument(second.Name);A.closeDocument(doc.Name);A.closeDocument(refdoc.Name)
        file_regeneration.append(regenerate_file(recipe_path,output/(name+'-from-json.FCStd')))
        try:
            regenerate_file(recipe_path,output/(name+'-from-json.FCStd'))
        except ValueError:
            pass
        else:
            raise AssertionError('Existing output must not be overwritten')
    baseline=A.newDocument('Baseline');a=build(baseline,plate);interfaces=json.loads(a.InterfacesJSON)
    changed=copy.deepcopy(plate);changed['features'][1]['x_mm']=12
    changed_doc=A.newDocument('MovedHole');b=build(changed_doc,changed)
    # Even dishonest copied interface metadata must not mask displaced material.
    bad=compare(a.Shape,b.Shape,reference_interfaces=interfaces,candidate_interfaces=interfaces)
    assert bad['volume_delta_mm3']<1e-6 and not bad['equivalent'],bad
    assert bad['reference_minus_candidate_mm3']>1 and bad['candidate_minus_reference_mm3']>1,bad
    renamed=copy.deepcopy(interfaces);renamed[-1]['id']='different-role'
    semantic=compare(a.Shape,a.Shape,reference_interfaces=interfaces,candidate_interfaces=renamed)
    assert not semantic['equivalent'] and not semantic['interfaces_equal']
    malformed=[]
    for invalid in [[],[{'id':'x'}],[dict(id='bottom',kind='plane',origin_mm=[0,0,0],axis=[0,0,0])]]:
        result=compare(a.Shape,a.Shape,reference_interfaces=invalid,candidate_interfaces=invalid)
        assert not result['equivalent'] and result.get('error'),result
        malformed.append(result)
    moved=a.Shape.copy();moved.translate(A.Vector(1,0,0))
    placement=compare(a.Shape,moved,reference_interfaces=interfaces,candidate_interfaces=interfaces)
    assert not placement['equivalent']
    A.closeDocument(changed_doc.Name);A.closeDocument(baseline.Name)
    result=dict(ok=True,freecad_version=A.Version(),scope='Independent ideal native reference fixtures, not imported vendor model certification',
                positives=reports,file_regeneration=file_regeneration,controls=dict(same_volume_moved_hole=bad,renamed_interface=semantic,wrong_frame=placement,malformed_interfaces=malformed))
    (output/'EQUIVALENCE.json').write_text(json.dumps(result,indent=2)+'\n')
    print('COMPACT_NATIVE_EQUIVALENCE_PASS',str(output/'EQUIVALENCE.json'))
    return result


if __name__=='__main__':run(os.environ['POLARI_COMPACT_TEST_OUTPUT'])
