"""Pinned native nut tessellations versus actual polygon/thread math fields."""
import sys,json,math,argparse
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest,bounds_check
from nut_contracts import nut_mesh,probe_final_field
from build_scenes import setup,material,text,finish_view,mesh_bounds
from display_labels import label


def digest(obj):return geometry_digest([tuple(v.co) for v in obj.data.vertices],[tuple(f.vertices) for f in obj.data.polygons])
def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);p.add_argument('--render',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=args.root;out=args.out;out.mkdir(parents=True,exist_ok=True)
    md=root/'nut-math';manifest=read(md/'MANIFEST.json')
    for name,item in manifest['files'].items():verified(md,name,item['sha256'])
    examples=read(md/'EXAMPLES.json');records=[];hashes={'math_manifest':sha(md/'MANIFEST.json')}
    scene=setup('Nut source and math comparison - no slot fit',.047,(0,0,0),(0,-.05,.055))
    mats=[material('Source nut appearance',(.18,.3,.4),.7,.35),material('RH math appearance',(.65,.3,.07),.65,.4),material('LH scenario appearance',(.3,.12,.5),.45,.45)]
    for name,folder,y in [('iso4032-M3',root/'fasteners',.007),('din562-M3',root/'fasteners/square-nut',-.007)]:
        fm=read(folder/'MANIFEST.json');report=read(verified(folder,'REPORT.json',fm['files']['REPORT.json']['sha256']))
        path=verified(folder,name+'.stl',fm['files'][name+'.stl']['sha256'])
        if report['units']!='mm' or report['items'][name]['right_handed'] is not True:raise ValueError('Source nut units/hand mismatch')
        bpy.ops.import_mesh.stl(filepath=str(path));obj=bpy.context.object;obj.name=name+' source RH'
        for v in obj.data.vertices:v.co*=.001
        obj.data.update();obj.location=(-.013,y,0);obj.data.materials.append(mats[0]);error=bounds_check(mesh_bounds(obj),report['items'][name]['bounds_mm'])
        obj['catalogue_variant_ref']='iso4032-M3' if name=='iso4032-M3' else '';obj['physical_quantity_assigned']=False
        obj['geometry_basis']='Pinned native FreeCAD tessellation; RH';obj['source_sha256']=sha(path)
        records.append(dict(name=obj.name,digest=digest(obj),position=list(obj.location),rotation_z=0,source_sha256=sha(path),bounds_error_mm=error,catalogue_variant_ref=obj['catalogue_variant_ref'],physical_quantity=None))
        hashes[name+'_manifest']=sha(folder/'MANIFEST.json');hashes[name+'_report']=sha(folder/'REPORT.json')
    for entry in examples['examples']:
        bundle=read(verified(md,entry['path'],entry['sha256']));probe=probe_final_field(bundle)
        vertices,faces=nut_mesh(bundle);data=bpy.data.meshes.new(entry['path']);data.from_pydata(vertices,[],faces);data.update()
        obj=bpy.data.objects.new(entry['path'].replace('.json',''),data);scene.collection.objects.link(obj)
        square=bundle['nut_spec']['profile']=='square';lh=bundle['spec']['handedness']=='LH'
        obj.location=(.013 if lh else 0,-.007 if square else .007,0);obj.rotation_euler.z=0 if square else math.pi/6;data.materials.append(mats[2 if lh else 1])
        obj['field_ref']=bundle['field_ref'];obj['rows_json']=json.dumps(bundle['rows'],sort_keys=True);obj['source_sha256']=entry['sha256'];obj['physical_asset']=False
        obj['scope']='Basic polygon/internal thread; LH scenario only; no geometry equivalence or slot fit'
        obj['phase_policy']='Hex visual +30deg aligns flats only; thread phase remains unregistered' if not square else 'Square visual phase0; thread phase remains unregistered'
        records.append(dict(name=obj.name,digest=digest(obj),position=list(obj.location),rotation_z=float(obj.rotation_euler.z),field_probe=probe,source_sha256=entry['sha256'],physical_asset=False,phase_policy=obj['phase_policy'],sampled_vertices=len(vertices),sampled_faces=len(faces)))
    for body,x in [('FreeCAD RH',-.017),('Math RH',-.0035),('Math LH only',.0095)]:text(body,(x,.013,0),.0012)
    for body,y in [('Hex | 2.4mm',.002),('Square | 1.8mm',-.012)]:text(body,(-.019,y,0),.001)
    label(scene,'SOURCE / BASIC MATH | no slot fit or torque claim\nHex math +30deg for flats; thread phase unregistered; LH has no physical asset',.047)
    scene['scope']='Two source RH nuts and four math scenarios. Sharp polygons omit chamfers/rounded profiles. Not an installed assembly.'
    scene['physical_quantity_assigned']=False;finish_view(scene)
    target=out/'nut-source-math-comparison.blend';bpy.ops.wm.save_as_mainfile(filepath=str(target));bpy.ops.wm.open_mainfile(filepath=str(target))
    for r in records:
        obj=bpy.data.objects[r['name']]
        if digest(obj)!=r['digest'] or list(obj.location)!=r['position'] or abs(obj.rotation_euler.z-r['rotation_z'])>1e-8:raise ValueError('Nut display changed on reopen')
    result=dict(source_hashes=hashes,objects=records,blend_sha256=sha(target),reopened=True,physical_completion_verified=False,display_precision='float32; mathematical surface sampling not physical qualification',phase_policy='Native thread phase not registered to mathematical examples',square_catalogue_status='uncatalogued candidate; no new canonical family')
    (out/'COMPARISON.json').write_text(json.dumps(result,indent=2)+'\n')
    if args.render:
        bpy.context.scene.render.filepath=str(out/'nut-source-math.png');bpy.ops.render.render(write_still=True)
    print('NUT_COMPARISON_PASS',len(records),flush=True)
if __name__=='__main__':main()
