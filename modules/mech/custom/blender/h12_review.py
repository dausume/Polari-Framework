"""Separate, static inspection of the pinned H12 engineering study."""
import json, sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read, sha, verified, geometry_digest
from build_scenes import setup, material, mesh_bounds
from display_labels import label
ROOT=Path.home()/'collab/chassis-20261118'
SOURCE=ROOT/'native-H-reverse-order'; OUT=ROOT/'econ-H12-review'
PIN='b103829b175545efadd68c60cb928f6f87f1be5ee02b34b968ddcd76803fe0fe'
NATIVE=OUT/'H12-engineering-inspection.blend'
def write(name,data): (OUT/name).write_text(json.dumps(data,indent=2)+'\n')
def digest(obj): return geometry_digest([tuple(v.co) for v in obj.data.vertices],[tuple(p.vertices) for p in obj.data.polygons])
def contract():
    assert sha(SOURCE/'MANIFEST.json')==PIN
    files=read(SOURCE/'MANIFEST.json')['files']
    for name,pin in files.items(): verified(SOURCE,name,pin)
    summary=read(SOURCE/'SUMMARY.json'); bindings=read(SOURCE/'ASSET-BINDINGS.json')['assets']
    assert summary['depths']['8']['usable_native_or_exchange_assets_exported'] is False
    assert summary['depths']['8']['shape_itself_valid'] is True
    assert summary['thread']['manufactured_tapdepth'] is None and summary['thread']['usable_engagement'] is None
    assert len(bindings)==3 and {b['format'] for b in bindings}=={'native','STEP','STL'}
    for b in bindings:
        assert files[b['path']]==b['sha256'] and b['source_pd']==2452810 and b['study_depth_mm']==12
        assert b['coordinates']=='source-definition-local' and b['units']=='mm'
        assert b['automatic_source_replacement_allowed'] is False and b['collision_approved'] is False
    return next(b for b in bindings if b['format']=='STL'),summary,bindings

def import_study(asset):
    bpy.ops.import_mesh.stl(filepath=str(SOURCE/asset['path']))
    obj=bpy.context.object
    for vertex in obj.data.vertices: vertex.co*=.001
    obj.data.update();return obj

def main():
    OUT.mkdir(exist_ok=True); asset,summary,bindings=contract()
    if '--verify' not in sys.argv and '--render' not in sys.argv:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        whole=setup('Whole H12 study',.35,(0,0,0),(.24,-.34,.15))
        obj=import_study(asset);obj.name='H12 engineering study - NOT canonical replacement'
        obj['asset_binding_json']=json.dumps(asset,sort_keys=True);obj['unit_conversion_count']=1
        obj['source_units']='mm';obj['mesh_units']='m';obj['collision_approved']=False
        obj['scope']='12mm study qualified only; 8mm edit UNQUALIFIED; no general editability or fit approval'
        obj.data.materials.append(material('Study aluminum - cosmetic only',(.42,.49,.57),.65,.32))
        scenes=[whole]
        for name,target,camera in [
            ('Upper end detail',(0,0,.094),(.004,-.050,.120)),
            ('Lower end detail',(0,0,-.094),(.004,-.050,-.120))]:
            scene=setup(name,.039,target,camera);scene.collection.objects.link(obj);scenes.append(scene)
            if name=='Lower end detail':
                for light in [o for o in scene.objects if o.type=='LIGHT']:
                    light.location.z=-light.location.z
                    light.rotation_euler=(Vector(target)-light.location).to_track_quat('-Z','Y').to_euler()
        for scene in scenes:
            scene.view_settings.exposure=-1.5;scene.cycles.samples=8;scene.cycles.use_denoising=True;scene.render.resolution_percentage=75
            scale=scene.camera.data.ortho_scale
            body=scene.name+' | H / source PD2452810 (label C)\n12 mm tap study only | RH, pitch 0.5 mm | crossholes at Z +/-92.5 mm\n8 mm edit UNQUALIFIED | no fit, usable engagement or general edit approval\nDefinition-local geometry; canonical source parts unchanged'
            caption=label(scene,body,scale)
            panel=bpy.data.curves.new('Caption background','CURVE');panel.dimensions='2D';panel.fill_mode='BOTH'
            spline=panel.splines.new('POLY');spline.points.add(3)
            for point,xy in zip(spline.points,[(-.46,-.372),(.47,-.372),(.47,-.295),(-.46,-.295)]):point.co=(xy[0]*scale,xy[1]*scale,0,1)
            spline.use_cyclic_u=True
            backing=bpy.data.objects.new('Caption background',panel);scene.collection.objects.link(backing)
            backing.parent=scene.camera;backing.location=(0,0,-.02001)
            mat=material('Caption panel',(.008,.012,.02),0,1);nodes=mat.node_tree.nodes;nodes.clear()
            emission=nodes.new('ShaderNodeEmission');emission.inputs['Color'].default_value=(.008,.012,.02,1)
            output=nodes.new('ShaderNodeOutputMaterial');mat.node_tree.links.new(emission.outputs[0],output.inputs['Surface']);backing.data.materials.append(mat)
            scene.frame_start=scene.frame_end=1
            scene['study_depth_mm']=12;scene['failed_edit_depth_mm']=8
        bpy.context.window.scene=whole
        for scene in list(bpy.data.scenes):
            if scene not in scenes:bpy.data.scenes.remove(scene)
        bounds=mesh_bounds(obj)
        assert max(abs(a-b) for a,b in zip(bounds,[-7.5,-7.5,-100,7.5,7.5,100]))<.00002,bounds
        assert len(obj.data.polygons)==read(SOURCE/'MESH-RELOAD.json')['12']['triangles']==513078
        bpy.ops.wm.save_as_mainfile(filepath=str(NATIVE))
        write('BUILD.json',dict(manifest_sha256=PIN,asset_bindings=bindings,source_summary=summary,
            blend_sha256=sha(NATIVE),geometry_digest=digest(obj),bounds_mm=bounds,
            dimensions_mm=[bounds[i+3]-bounds[i] for i in range(3)],triangles=len(obj.data.polygons),
            source_object_count=1,scene_names=[s.name for s in scenes],canonical_replacements=0,
            scope='Static inspection of qualified12 study only;8 edit remains UNQUALIFIED; no physical assembly or fit approval'))
        print('H12_BUILD_PASS',flush=True)
    else:
        build=read(OUT/'BUILD.json');assert sha(NATIVE)==build['blend_sha256'] and build['manifest_sha256']==PIN
        bpy.ops.wm.open_mainfile(filepath=str(NATIVE))
        if '--verify' in sys.argv:
            objects=[o for o in bpy.data.objects if o.type=='MESH'];assert len(objects)==1
            obj=objects[0];assert json.loads(obj['asset_binding_json'])==asset
            assert tuple(obj.location)==(0,0,0) and tuple(obj.scale)==(1,1,1) and tuple(obj.rotation_euler)==(0,0,0)
            assert not obj.modifiers and not obj.constraints and not obj.animation_data and not obj.parent
            assert digest(obj)==build['geometry_digest'] and mesh_bounds(obj)==build['bounds_mm']
            fresh=import_study(asset);assert digest(fresh)==digest(obj);bpy.data.objects.remove(fresh,do_unlink=True)
            assert set(s.name for s in bpy.data.scenes)==set(build['scene_names'])
            for scene in bpy.data.scenes:
                assert [o for o in scene.objects if o.type=='MESH']==[obj]
                captions=[o.data.body for o in scene.objects if o.type=='FONT']
                assert len(captions)==1 and '8 mm edit UNQUALIFIED' in captions[0]
            write('REOPEN.json',dict(passed=True,blend_sha256=sha(NATIVE),build_sha256=sha(OUT/'BUILD.json'),
                mesh_sha256=asset['sha256'],fresh_mesh_reimports=1,geometry_digest=build['geometry_digest'],
                dimensions_mm=build['dimensions_mm'],scene_count=3,unique_mesh_objects=1,canonical_replacements=0,
                verification_scope='Blender native reopen and fresh STL import; FreeCAD regeneration qualification remains delivered root evidence'))
            print('H12_REOPEN_PASS',flush=True)
        if '--render' in sys.argv:
            gate=read(OUT/'REOPEN.json');assert gate['passed'] and gate['blend_sha256']==sha(NATIVE) and gate['build_sha256']==sha(OUT/'BUILD.json')
            name=sys.argv[sys.argv.index('--render')+1];scene=bpy.data.scenes[name];bpy.context.window.scene=scene
            scene.render.filepath=str(OUT/(name.replace(' ','-')+'.png'));bpy.ops.render.render(write_still=True)
            print('H12_RENDER_PASS',name,flush=True)
if __name__=='__main__':main()
