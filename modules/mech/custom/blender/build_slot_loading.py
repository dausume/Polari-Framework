"""Canonical fixed-orientation square loading; native scene before rendering."""
import sys,json,argparse
from pathlib import Path
import bpy
from mathutils import Quaternion
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from slot_adapter import canonical_helper,timeline,refusal_checks
from build_scenes import setup,material,finish_view
from display_labels import label
from mech.custom.chassis.process import replay


def digest(obj):return geometry_digest([tuple(v.co) for v in obj.data.vertices],[tuple(f.vertices) for f in obj.data.polygons])
def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);p.add_argument('--canonical-helper',type=Path)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=args.root.resolve();out=args.out.resolve();out.mkdir(parents=True,exist_ok=True)
    contract=read(root/'assembly/SLOT-LOADING.json');helper=canonical_helper(args.canonical_helper);evidence=helper.validate_contract(contract,root)
    negative=refusal_checks(contract,root,helper,evidence);states=replay(contract['recipe'],verified_evidence=evidence);frames=timeline(contract,helper,evidence)
    source=contract['animation_plan']['bounded_translation']['source_definition_to_world'];center=[x*.001 for x in source['origin_mm']]
    scene=setup('Square slot loading - isolated source',.25,center,(center[0]+.025,center[1]-.30,center[2]+.16))
    metal=material('Source beam cosmetic',(.15,.25,.31),.7,.4);nutmat=material('Square candidate cosmetic',(.7,.26,.04),.65,.3)
    objects={};records=[]
    for binding in contract['geometry_bindings']:
        asset=binding['asset'];path=verified(root,asset['path'],asset['sha256']);bpy.ops.import_mesh.stl(filepath=str(path));obj=bpy.context.object
        role='beam' if asset['coordinates']=='world' else 'nut';obj.name='Slot study '+role;objects[role]=obj
        for v in obj.data.vertices:v.co*=.001
        obj.data.update();obj.data.materials.append(metal if role=='beam' else nutmat);obj.rotation_mode='QUATERNION';obj.rotation_quaternion=Quaternion((1,0,0,0));obj.location=(0,0,0)
        obj['Polari_instance_ref']=binding['instance_ref'];obj['source_asset_json']=json.dumps(asset,sort_keys=True);obj['mm_to_m_conversions']=1
        obj['scope']=binding['quantity_scope'];records.append(dict(name=obj.name,role=role,source_asset=asset,instance_ref=binding['instance_ref'],geometry_digest=digest(obj)))
    nut=objects['nut']
    for row in frames:
        pose=row['pose'];nut.location=[x*.001 for x in pose['origin']];nut.rotation_quaternion=Quaternion(pose['rotation'])
        nut.keyframe_insert(data_path='location',frame=row['frame']);nut.keyframe_insert(data_path='rotation_quaternion',frame=row['frame'])
    for fc in nut.animation_data.action.fcurves:
        for key in fc.keyframe_points:key.interpolation='LINEAR'
    for index,op in enumerate(contract['recipe']['operations']):
        start=1 if index==0 else 25;scene.timeline_markers.new(op['id'],frame=start)
        caption=label(scene,op['id']+' | fixed orientation, isolated beam\nNo adjacent parts, end blockers, forces or installed-quantity claim',.25)
        for f in (1,25):
            caption.hide_render=caption.hide_viewport=(f==1)!=(index==0)
            caption.keyframe_insert(data_path='hide_render',frame=f);caption.keyframe_insert(data_path='hide_viewport',frame=f)
    scene.frame_end=144;scene.render.fps=24;scene.frame_set(60);scene['canonical_contract_sha256']=sha(root/'assembly/SLOT-LOADING.json')
    scene['physical_completion_verified']=False;scene['scope']=json.dumps(contract['qualification']['scope']);finish_view(scene)
    target=out/'square-slot-loading.blend';bpy.ops.wm.save_as_mainfile(filepath=str(target))
    result=dict(contract_sha256=sha(root/'assembly/SLOT-LOADING.json'),canonical_helper_sha256=sha(helper.__file__),canonical_helper_file=str(helper.__file__),source_records=records,frames=frames,canonical_states=states,negative_controls=negative,blend_sha256=sha(target),physical_completion_verified=False)
    (out/'LOADING-BUILD.json').write_text(json.dumps(result,indent=2)+'\n');print('SLOT_BUILD_PASS',len(frames),flush=True)
if __name__=='__main__':main()
