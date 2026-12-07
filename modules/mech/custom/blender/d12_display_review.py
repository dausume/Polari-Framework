"""Inspect the explicitly approximate D12 display candidate without promotion."""
import json,sys
from pathlib import Path
import bpy,numpy as np
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from build_scenes import setup,material,curve,mesh_bounds
from engineering_display import caption,write
ROOT=Path.home()/'collab/chassis-20261118';SOURCE=ROOT/'native-D12-display-candidate';OUT=ROOT/'econ-D12-display-review';NATIVE=OUT/'D12-approximate-display.blend'
PIN='a7f8f5115f1ed7c2bea0e91541018db535c036cf48e9884f382725f83262222b'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
def triangles(path):
    raw=path.read_bytes();count=int.from_bytes(raw[80:84],'little');assert len(raw)==84+50*count
    dtype=np.dtype([('normal','<f4',(3,)),('points','<f4',(3,3)),('attribute','<u2')])
    return np.frombuffer(raw,offset=84,count=count,dtype=dtype)['points']
def load():
    assert sha(SOURCE/'MANIFEST.json')==PIN
    for name,pin in read(SOURCE/'MANIFEST.json')['files'].items():verified(SOURCE,name,pin)
    binding=read(SOURCE/'ASSET-BINDINGS.json')['assets'][0];patch=read(SOURCE/'PATCH.json');summary=read(SOURCE/'SUMMARY.json')
    assert all(binding[k] is False for k in ['collision_approved','physics_ready','automatic_replacement_allowed','source_equivalence_claimed'])
    assert summary['global_geometric_error_bound'] is None and binding['qualification']==summary['qualification']
    original=ROOT/'native-D-reverse-order/D200-exact-profile-tap-first-depth12-study.stl';assert sha(original)==patch['input_mesh_sha256']
    original_summary=read(original.parent/'SUMMARY.json');assert original_summary['depths']['12']['mesh_status']=='rejected-open-STL' and not original_summary['depths']['8']['assets_exported']
    candidate=verified(SOURCE,binding['path'],binding['sha256']);assert sha(candidate)==patch['candidate_sha256']==summary['candidate_sha256']
    before=triangles(original);after=triangles(candidate);assert len(before)==484878 and len(after)==484882
    assert before.tobytes()==after[:-4].tobytes()
    assert np.array_equal(after[-4:],np.array([r['points_mm'] for r in patch['patch_triangle_records']],dtype=np.float32))
    vertices_before=np.unique(before.reshape(-1,3),axis=0);vertices_after=np.unique(after.reshape(-1,3),axis=0)
    assert np.array_equal(vertices_before,vertices_after) and len(vertices_after)==242421
    return binding,patch,summary

def import_mesh(binding):
    bpy.ops.import_mesh.stl(filepath=str(SOURCE/binding['path']));o=bpy.context.object
    for v in o.data.vertices:v.co*=.001
    o.data.update();return o

def main():
    OUT.mkdir(exist_ok=True);binding,patch,summary=load()
    if '--verify' not in sys.argv and '--render' not in sys.argv:
        bpy.ops.wm.read_factory_settings(use_empty=True);whole=setup('Whole D12 display candidate',.35,(0,0,0),(.24,-.34,.15));obj=import_mesh(binding);obj.name='D12 approximate DISPLAY ONLY'
        obj['asset_binding_json']=json.dumps(binding,sort_keys=True);obj['unit_conversion_count']=1;obj['source_units']='mm';obj['mesh_units']='m';obj['collision_approved']=False
        obj.data.materials.append(material('Display aluminum only',(.25,.33,.43),.45,.4));obj.data.materials.append(material('Four approximate patch triangles',(.95,.25,.025),0,.5))
        expected={tuple(sorted(tuple(Vector(p)*.001) for p in record['points_mm'])):record for record in patch['patch_triangle_records']};found=[]
        for polygon in obj.data.polygons:
            key=tuple(sorted(tuple(obj.data.vertices[i].co) for i in polygon.vertices))
            if key in expected:polygon.material_index=1;found.append(dict(polygon_index=polygon.index,native_face_index=expected[key]['native_face_index']))
        assert len(found)==4
        marker_mat=material('Patch location leader only',(.95,.3,.025),0,.4);markers=[];centers={}
        for face in [226,251]:
            points={tuple(p) for r in patch['patch_triangle_records'] if r['native_face_index']==face for p in r['points_mm']};center=sum((Vector(p) for p in points),Vector())/len(points);centers[str(face)]=list(center)
            tail=center+Vector((-12,8 if face==226 else -8,3))
            marker=curve('Patch face %s location only'%face,[list(tail),list(center)],.12,marker_mat);marker['patch_face_index']=face;marker['annotation_only']=True;markers.append(marker)
        detail=setup('D12 patch location detail',.045,(0,0,.093),(-.045,-.008,.12));detail.collection.objects.link(obj)
        for marker in markers:detail.collection.objects.link(marker)
        for scene in [whole,detail]:
            scene.view_settings.exposure=-1.5;scene.cycles.samples=8;scene.cycles.use_denoising=True;scene.render.resolution_percentage=75;scene.frame_start=scene.frame_end=1
            caption(scene,'D12 approximate DISPLAY ONLY | 4 triangles close two native-face gaps\nLocal normals ~30 deg off; curved face area ~20% low | NOT contact/fit ready\nSampled face 1.068 um / edge 1.670 um are NOT global bounds\nOriginal STL remains rejected; 8 mm edit UNQUALIFIED; no canonical replacement',scene.camera.data.ortho_scale)
        bpy.context.window.scene=whole
        for scene in list(bpy.data.scenes):
            if scene not in [whole,detail]:bpy.data.scenes.remove(scene)
        bounds=mesh_bounds(obj);assert max(abs(a-b) for a,b in zip(bounds,[-7.5,-7.5,-100,7.5,7.5,100]))<.00002
        bpy.ops.wm.save_as_mainfile(filepath=str(NATIVE))
        write(OUT/'BUILD.json',dict(blend_sha256=sha(NATIVE),manifest_sha256=PIN,binding=binding,qualification=summary,geometry_digest=digest(obj),bounds_mm=bounds,patch_polygons=found,patch_centroids_mm=centers,original_triangles_byte_exact=True,original_triangle_count=484878,candidate_triangle_count=484882,unique_vertices_unchanged=242421,canonical_replacements=0,marker_scope='Curve leaders indicate patch locations; their thickness/length is not geometry error or physical size'))
        print('D12_DISPLAY_BUILD_PASS',flush=True)
    else:
        build=read(OUT/'BUILD.json');assert sha(NATIVE)==build['blend_sha256'] and build['binding']==binding and build['qualification']==summary;bpy.ops.wm.open_mainfile(filepath=str(NATIVE))
        if '--verify' in sys.argv:
            objects=[o for o in bpy.data.objects if o.type=='MESH'];assert len(objects)==1;obj=objects[0]
            assert json.loads(obj['asset_binding_json'])==binding and digest(obj)==build['geometry_digest'] and mesh_bounds(obj)==build['bounds_mm']
            assert tuple(obj.location)==(0,0,0) and tuple(obj.rotation_euler)==(0,0,0) and tuple(obj.scale)==(1,1,1)
            assert not obj.constraints and not obj.modifiers and not obj.animation_data and not obj.parent
            assert {p.index for p in obj.data.polygons if p.material_index==1}=={r['polygon_index'] for r in build['patch_polygons']}
            fresh=import_mesh(binding);assert digest(fresh)==digest(obj);bpy.data.objects.remove(fresh,do_unlink=True)
            markers=[o for o in bpy.data.objects if o.get('annotation_only')];assert len(markers)==2
            for marker in markers:
                center=build['patch_centroids_mm'][str(marker['patch_face_index'])];point=marker.data.splines[0].points[-1]
                assert max(abs(point.co[i]*1000-center[i]) for i in range(3))<.00002
            for scene in bpy.data.scenes:
                assert [o for o in scene.objects if o.type=='MESH']==[obj]
                body=next(o.data.body for o in scene.objects if o.type=='FONT');assert 'NOT contact/fit ready' in body and '8 mm edit UNQUALIFIED' in body and 'NOT global bounds' in body
            write(OUT/'REOPEN.json',dict(passed=True,blend_sha256=sha(NATIVE),build_sha256=sha(OUT/'BUILD.json'),fresh_mesh_reimports=1,geometry_digest=build['geometry_digest'],four_patch_faces_only_colored=True,two_patch_leaders_verified=True,original_vertex_and_triangle_geometry_preserved=True,canonical_replacements=0,physical_fit_approved=False))
            print('D12_DISPLAY_REOPEN_PASS',flush=True)
        if '--render' in sys.argv:
            gate=read(OUT/'REOPEN.json');assert gate['passed'] and gate['blend_sha256']==sha(NATIVE) and gate['build_sha256']==sha(OUT/'BUILD.json')
            name=sys.argv[sys.argv.index('--render')+1];scene=bpy.data.scenes[name];bpy.context.window.scene=scene;scene.render.filepath=str(OUT/(name.replace(' ','-')+'.png'));bpy.ops.render.render(write_still=True)
            print('D12_DISPLAY_RENDER_PASS',flush=True)
if __name__=='__main__':main()
