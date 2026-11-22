"""Restore visible feature detail from source, never from an already decimated mesh."""
import bpy,json,sys,hashlib
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from visualization_fidelity import compare
p=Path(sys.argv[sys.argv.index('--')+1]);out=p/'visualization';assets=out/'balanced';assets.mkdir(exist_ok=True)
source=p/json.loads((p/'index.json').read_text())['source_package_ref'];original=json.loads((p/'bindings/occurrences.json').read_text());low=json.loads((out/'low-bindings.json').read_text());bindings=json.loads(json.dumps(low['instances']));report={}
if low['source_bindings_sha256']!=hashlib.sha256((p/'bindings/occurrences.json').read_bytes()).hexdigest():raise ValueError('stale low-LOD source bindings')
scene=bpy.context.scene
objects={o['instance_ref']:o for o in scene.objects if o.get('instance_ref')}
for ref,o in objects.items():
    label=original[ref]['label'];critical=(('/ Skirts (1) / Printed Parts' in label) or ('/ Mini Stealthburner / Printed Parts' in label) or ('/ Hotend Assembly /' in label and '/ Hardware' not in label) or ('/ Build Plate /' in label))
    if not critical:continue
    asset_path=source/original[ref]['asset']['path']
    if hashlib.sha256(asset_path.read_bytes()).hexdigest()!=original[ref]['asset']['sha256']:raise ValueError('changed source mesh '+ref)
    bpy.ops.object.select_all(action='DESELECT');bpy.ops.import_mesh.stl(filepath=str(asset_path));temp=bpy.context.object
    for v in temp.data.vertices:v.co*=.001
    full=temp.data.copy();bpy.data.objects.remove(temp,do_unlink=True)
    before=compare(full,o.data);attempts=[];selected=None
    if before['passed']:selected=before
    else:
        for target in (1000,2500,5000,10000,len(full.polygons)):
            if target>len(full.polygons):target=len(full.polygons)
            old=o.data;o.data=full.copy()
            bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
            if target<len(full.polygons):
                mod=o.modifiers.new('Feature-aware preview','DECIMATE');mod.ratio=target/len(full.polygons);mod.use_collapse_triangulate=True;bpy.ops.object.modifier_apply(modifier=mod.name)
            result=compare(full,o.data);attempts.append({'target_triangles':target,'actual_triangles':len(o.data.polygons),**result})
            if old.users==0:bpy.data.meshes.remove(old)
            if result['passed']:selected=result;break
    if selected is None:raise ValueError('cannot preserve display features '+ref)
    bpy.ops.object.select_all(action='DESELECT');o.select_set(True);bpy.context.view_layer.objects.active=o
    path=assets/(ref+'.stl');bpy.ops.export_mesh.stl(filepath=str(path),use_selection=True,global_scale=1000,ascii=False)
    bindings[ref].update(asset={'path':str(path.relative_to(p)),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()},triangles=len(o.data.polygons),display_representation='feature-checked-source-surface')
    report[ref]={'label':label,'source_asset_sha256':original[ref]['asset']['sha256'],'display_asset_sha256':bindings[ref]['asset']['sha256'],'low':before,'balanced':selected,'attempts':attempts,'balanced_triangles':len(o.data.polygons)}
    bpy.data.meshes.remove(full)
    print('FEATURE',ref,len(o.data.polygons),selected['sampled_max_surface_error_mm'],selected['source_visible_holes'],flush=True)
    (out/'BALANCED-FIDELITY.partial.json').write_text(json.dumps(report,indent=2)+'\n')
for o in objects.values():
    o['visualization_lod']='balanced'
    # Smooth shading is angle limited; flat panel faces and hard edges remain sharp.
    o.data.use_auto_smooth=True;o.data.auto_smooth_angle=.5235987756
    for face in o.data.polygons:face.use_smooth=True
triangles=sum(r['triangles'] for r in bindings.values())
(out/'balanced-bindings.json').write_text(json.dumps({**low,'simplification_policy':'balanced-v1-feature-checked','instances':bindings},indent=2)+'\n')
(out/'BALANCED-FIDELITY.json').write_text(json.dumps({'validation_domain':'visual_appearance','clearance_validation':'not_applicable','physical_geometry_usable':False,'thresholds':{'sampled_max_surface_error_mm':.35,'silhouette_iou_min':.98,'hole_occlusion_max':.08,'visible_hole_counts_equal':True},'parts':report,'total_triangles':triangles,'scope':'only selected visible features tested; other parts reuse low LOD; thresholds are display criteria'},indent=2)+'\n')
bpy.data.orphans_purge(do_recursive=True)
bpy.ops.wm.save_as_mainfile(filepath=str(out/'voron-balanced.blend'))
groups={}
for ref,o in objects.items():groups.setdefault(o['appearance_ref'],[]).append(o)
for role,group in groups.items():
    bpy.ops.object.select_all(action='DESELECT');refs=[o['instance_ref'] for o in group]
    for o in group:o.select_set(True)
    bpy.context.view_layer.objects.active=group[0];bpy.ops.object.join();o=bpy.context.object;o['source_instance_refs']=refs;o['selection_scope']='material-group'
    for key in ('instance_ref','source_instance_ref','source_triangles','asset_sha256'):
        if key in o:del o[key]
bpy.ops.object.select_all(action='DESELECT')
for o in scene.objects:
    if o.type=='MESH':o.select_set(True)
bpy.ops.export_scene.gltf(filepath=str(out/'voron-balanced.glb'),export_format='GLB',use_selection=True,export_extras=True,export_animations=False,export_cameras=False,export_lights=False)
print('BALANCED_READY',triangles,len(report),flush=True)
