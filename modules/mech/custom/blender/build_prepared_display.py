"""Indexed PLY approximation display alongside unchanged source occurrences."""
import sys,json,argparse,math
from pathlib import Path
import numpy as np
import bpy
from mathutils import Quaternion,Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from display_labels import label
from contracts import read,verified,sha,geometry_digest,bounds_check
from stage_contracts import load_frame,validate_prepared_binding
from build_chassis import mesh
from build_scenes import setup,material,finish_view,mesh_bounds


def read_ply(path):
    with open(path,'rb') as f:
        header=[]
        while True:
            line=f.readline()
            if not line:raise ValueError('Truncated PLY header')
            header.append(line.decode('ascii').strip())
            if line==b'end_header\n':break
        if 'format binary_little_endian 1.0' not in header or [s for s in header if s.startswith('property ')]!=['property double x','property double y','property double z','property list uchar uint vertex_indices']:raise ValueError('PLY layout/precision changed')
        nv=int(next(l for l in header if l.startswith('element vertex ')).split()[-1]);nf=int(next(l for l in header if l.startswith('element face ')).split()[-1])
        vertices=np.frombuffer(f.read(nv*24),dtype='<f8').reshape(nv,3)
        faces=np.frombuffer(f.read(nf*13),dtype=np.dtype([('count','u1'),('indices','<u4',(3,))]))
        if len(faces)!=nf or f.read(1) or np.any(faces['count']!=3) or not np.isfinite(vertices).all() or faces['indices'].max()>=nv:raise ValueError('Invalid indexed PLY')
        return vertices,faces['indices']


def digest(obj):return geometry_digest([tuple(v.co) for v in obj.data.vertices],[tuple(f.vertices) for f in obj.data.polygons])


def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);p.add_argument('--no-render',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=args.root;out=args.out;out.mkdir(parents=True,exist_ok=True)
    package,_=load_frame(root);directory=root/'mesh-prepared-variants';manifest=read(directory/'MANIFEST.json')
    bindings=read(verified(directory,'ASSET-BINDINGS.json',manifest['files']['ASSET-BINDINGS.json']['sha256']))
    verified(root,manifest['input_manifest']['path'],manifest['input_manifest']['sha256'])
    source_hashes={'frame_rows':sha(root/'frame-source/ROWS.json'),'mesh_manifest':sha(directory/'MANIFEST.json'),'asset_bindings':sha(directory/'ASSET-BINDINGS.json')};records=[];scenes=[]
    for designation in ['D','H']:
        row=bindings['variants'][designation];asset=row['assets']['indexed_ply'];binding=row['binding']
        matches=[b for b in package['geometry_bindings'] if b['source_occurrence_key']==binding['occurrence_key']]
        if len(matches)!=1:raise ValueError('Ambiguous source occurrence')
        occurrence=matches[0];validate_prepared_binding(asset,binding,occurrence,designation)
        report_path=verified(directory,designation+'/REPORT.json',manifest['files'][designation+'/REPORT.json']['sha256']);report=read(report_path)
        if report['candidate_id']!=row['candidate_id'] or report['units']!='mm' or report['common_frame']!='source-definition-local' or report['recipe']['source_binding']!=binding:raise ValueError('Candidate report identity/frame mismatch')
        path=verified(root,asset['path'],asset['sha256'])
        if report['exports']['indexed_ply']['sha256']!=asset['sha256']:raise ValueError('PLY report binding mismatch')
        vertices,faces=read_ply(path);scaled=(vertices*.001).astype(np.float32);loss=float(np.max(np.abs(scaled.astype(np.float64)*1000-vertices)))
        q=Quaternion(occurrence['source_pose_as_mech_convention']['rotation']);origin=Vector(occurrence['source_pose_as_mech_convention']['origin'])*.001
        focus=origin+q@Vector((0,0,.098));camera=focus+q@Vector((.025,-.035,.028))
        scene=setup(designation+' source / mesh prepared - display only',.038,focus,camera);scenes.append(scene.name)
        source_mat=material(designation+' exact source appearance',(.16,.27,.34),.65,.4);approx_mat=material(designation+' mesh approximation appearance',(.65,.24,.06),.65,.4)
        adapter=dict(occurrence,final_pose=dict(origin_mm=[0,0,0],quaternion_wxyz=[1,0,0,0]),status='unaltered exact source tessellation')
        source=mesh(root/'frame-source',adapter,source_mat,designation+' exact source occurrence')
        data=bpy.data.meshes.new(designation+' indexed PLY');data.from_pydata(scaled.tolist(),[],faces.tolist());data.update()
        prepared=bpy.data.objects.new(designation+' prepared mesh approximation',data);scene.collection.objects.link(prepared);data.materials.append(approx_mat)
        prepared.location=origin;prepared.rotation_mode='QUATERNION';prepared.rotation_quaternion=q
        prepared['units_conversion']='mm to m once';prepared['source_pose_applications']=1;prepared['candidate_id']=row['candidate_id'];prepared['source_mesh_sha256']=asset['sha256'];prepared['qualification']='Blender float32 display only; does not inherit Mesh64 qualification; BRep failed; no fit/tightening approval'
        local_error=bounds_check(mesh_bounds(prepared),report['checks']['result_bounds_mm'])
        bpy.context.view_layer.update()
        world=[prepared.matrix_world@v.co for v in prepared.data.vertices]
        actual=[min(v[i] for v in world)*1000 for i in range(3)]+[max(v[i] for v in world)*1000 for i in range(3)]
        world_error=bounds_check(actual,occurrence['bounds_global_mm'])
        for frame in (1,2):
            source.hide_render=source.hide_viewport=frame==2;prepared.hide_render=prepared.hide_viewport=frame==1
            for obj in (source,prepared):obj.keyframe_insert(data_path='hide_render',frame=frame);obj.keyframe_insert(data_path='hide_viewport',frame=frame)
        scene.frame_end=2;scene.timeline_markers.new('Exact source - unchanged',frame=1);scene.timeline_markers.new('Prepared approximation - NO FIT CLAIM',frame=2)
        scene['scope']='Same final source occurrence pose. Frame1 source, frame2 approximate prepared mesh. Not stationary-frame substitution.'
        for target_frame,body in [(1,designation+' unchanged source tessellation'),(2,designation+' prepared PLY approximation | NO FIT CLAIM')]:
            caption=label(scene,body+'\nFloat32 display; no BRep or contact qualification',.038)
            for frame in (1,2):
                caption.hide_render=caption.hide_viewport=frame!=target_frame
                caption.keyframe_insert(data_path='hide_render',frame=frame);caption.keyframe_insert(data_path='hide_viewport',frame=frame)
        scene.frame_set(2);finish_view(scene);scene.cycles.use_denoising=False
        for obj in (source,prepared):
            records.append(dict(name=obj.name,scene=scene.name,digest=digest(obj),location=list(obj.location),quaternion_wxyz=list(obj.rotation_quaternion)))
        source_hashes[designation+'_ply']=asset['sha256'];source_hashes[designation+'_report']=sha(report_path)
        records[-1].update(float32_max_vertex_error_mm=loss,local_bounds_error_mm=local_error,world_bounds_error_mm=world_error,vertex_count=len(vertices),triangle_count=len(faces),source_occurrence=occurrence['instance_ref'],qualification_inherited=False)
    target=out/'prepared-D-H-display.blend';bpy.ops.wm.save_as_mainfile(filepath=str(target));bpy.ops.wm.open_mainfile(filepath=str(target))
    for r in records:
        obj=bpy.data.objects[r['name']]
        if digest(obj)!=r['digest'] or list(obj.location)!=r['location'] or list(obj.rotation_quaternion)!=r['quaternion_wxyz']:raise ValueError('Reopened prepared display changed')
    for name in scenes:
        bpy.context.window.scene=bpy.data.scenes[name];scene=bpy.context.scene
        for frame in (1,2):
            scene.frame_set(frame);designation=name[0]
            for r in records:
                if r['scene']!=name:continue
                obj=bpy.data.objects[r['name']].evaluated_get(bpy.context.evaluated_depsgraph_get())
                expected=frame==2 if 'exact source' in obj.name else frame==1
                if obj.hide_render!=expected:raise ValueError('Comparison visibility mismatch')
            if not args.no_render:
                scene.render.filepath=str(out/(designation+('-source.png' if frame==1 else '-prepared.png')));bpy.ops.render.render(write_still=True)
    (out/'DISPLAY-REOPEN.json').write_text(json.dumps(dict(source_hashes=source_hashes,objects=records,blend_sha256=sha(target),reopened=True,physical_completion_verified=False,blender_precision='float32 display; source indexed PLY float64 qualification not inherited'),indent=2)+'\n')
    print('PREPARED_DISPLAY_PASS',flush=True)
if __name__=='__main__':main()
