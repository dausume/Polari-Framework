"""Two static source/sharp/chamfered inspections, with offcenter datum inverses."""
import json,sys
from pathlib import Path
import bpy
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from build_scenes import setup,material
from display_labels import label
from spacer_profile_review import profile
ROOT=Path.home()/'collab/chassis-20261118';OUT=ROOT/'econ-axial-stack-review'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
def main():
 inputs={}
 def asset(folder,name):
  p=ROOT/folder;m=p/'MANIFEST.json';inputs[str(m)]=sha(m);row=read(m)['files'][name];f=verified(p,name,row if isinstance(row,str) else row['sha256']);inputs[str(f)]=sha(f);return f
 audit=read(asset('chamfered-spacer-math','REPORT.json'));comparison=read(asset('printed-spacer-representations','NATIVE-COMPARISON.json'));source=read(OUT/'SPACER-SOURCE-MESHES.json');inputs[str(OUT/'SPACER-SOURCE-MESHES.json')]=sha(OUT/'SPACER-SOURCE-MESHES.json');prepared=[]
 for ex,src,cmp in zip(audit['examples'],source,comparison['variants']):
  pd=ex['source_pd'];assert pd==src['pd']==cmp['pd'];assert sha(Path(src['source_step']))==src['source_sha256']==ex['source_geometry_sha256'];assert sha(Path(src['mesh_path']))==src['mesh_sha256'];inputs[src['source_step']]=src['source_sha256'];inputs[src['mesh_path']]=src['mesh_sha256']
  b=read(asset('chamfered-spacer-math',ex['field_asset']));vv,ff,probes=profile(b);sharp=asset('printed-spacer-representations',f'candidate-pd{pd}.stl')
  matrix=Matrix(ex['profile_mm_to_source_definition_matrix']);assert ex['profile_mm_to_source_definition_matrix']==cmp['candidate_to_source_definition'];matrix.translation*=.001;inverse=matrix.inverted();inverse.translation.x-=.009
  prepared.append(dict(pd=pd,source=src,sharp=str(sharp),bundle=b,vertices=vv,faces=ff,probes=probes,inverse=inverse,comparison=cmp))
 blend=OUT/'spacer-comparison.blend'
 if '--verify' not in sys.argv:
  bpy.ops.wm.read_factory_settings(use_empty=True);records=[]
  for data in prepared:
   pd=data['pd'];scene=setup('Spacer '+str(pd),.035,(0,0,.004),(.002,-.055,.04));scene.view_settings.exposure=-1.5;scene.cycles.samples=12
   mats=[material(str(pd)+' exact',(.18,.35,.55),0,.45),material(str(pd)+' sharp',(.7,.32,.08),0,.45),material(str(pd)+' field',(.13,.5,.3),0,.45)]
   for col,kind in enumerate(['source','sharp','chamfered']):
    if kind=='chamfered':
     mesh=bpy.data.meshes.new('Final field tessellation');mesh.from_pydata(data['vertices'],[],data['faces']);mesh.update();o=bpy.data.objects.new('Final field tessellation',mesh);scene.collection.objects.link(o)
    else:
     path=data['source']['mesh_path'] if kind=='source' else data['sharp'];bpy.ops.import_mesh.stl(filepath=path);o=bpy.context.object
     for v in o.data.vertices:v.co*=.001
     o.data.update()
    o.name=str(pd)+' '+kind;o.data.materials.append(mats[col]);o.matrix_world=data['inverse'] if kind=='source' else Matrix.Translation((0 if kind=='sharp' else .009,0,0));o['kind']=kind;o['source_pd_reference']=pd;o['unit_conversion_count']=1
    records.append(dict(name=o.name,pd=pd,kind=kind,digest=digest(o),matrix_world=[list(row) for row in o.matrix_world]))
   ID=data['bundle']['spec']['inner_diameter_mm'];surplus=data['comparison']['excess_ideal_volume_mm3']
   label(scene,f'PD{pd} | ID{ID} / OD7 / length9 mm; display-only datum alignment\nLEFT: exact STEP tessellation | CENTER: sharp annulus | RIGHT: final chamfered field\nSharp surplus {surplus:.6f} mm3. Four 0.4 mm chamfers; no source-equivalence or fit claim.',.035);scene.frame_start=scene.frame_end=1
  bpy.context.window.scene=bpy.data.scenes['Spacer 2452888'];bpy.ops.wm.save_as_mainfile(filepath=str(blend))
  (OUT/'SPACER-BUILD.json').write_text(json.dumps(dict(inputs=inputs,records=records,field_checks=[{'pd':d['pd'],'field_ref':d['bundle']['field_ref'],'probes':d['probes']} for d in prepared],native_comparison=comparison,datum_review=audit,blend_sha256=sha(blend),scope='Exact source tessellation versus two ideal representations, separate display transforms; no whole-printer binding or substitution.'),indent=2)+'\n');print('SPACER_BUILD_PASS')
 else:
  r=read(OUT/'SPACER-BUILD.json');assert r['inputs']==inputs and sha(blend)==r['blend_sha256'];bpy.ops.wm.open_mainfile(filepath=str(blend));assert len([o for o in bpy.data.objects if o.type=='MESH'])==6
  for data in prepared:
   for kind in ['source','sharp','chamfered']:
    o=bpy.data.objects[str(data['pd'])+' '+kind];assert o['source_pd_reference']==data['pd'] and o['unit_conversion_count']==1 and not o.animation_data and not o.modifiers and not o.parent
    expected=data['inverse'] if kind=='source' else Matrix.Translation((0 if kind=='sharp' else .009,0,0));assert max(abs(o.matrix_world[i][j]-expected[i][j]) for i in range(4) for j in range(4))<1e-6
    if kind=='chamfered':assert digest(o)==geometry_digest(data['vertices'],data['faces'])
    else:
     bpy.ops.import_mesh.stl(filepath=data['source']['mesh_path'] if kind=='source' else data['sharp']);ref=bpy.context.object
     for v in ref.data.vertices:v.co*=.001
     ref.data.update();assert digest(o)==digest(ref);bpy.data.objects.remove(ref,do_unlink=True)
    assert digest(o)==next(row['digest'] for row in r['records'] if row['name']==o.name)
  (OUT/'SPACER-REOPEN.json').write_text(json.dumps(dict(passed=True,blend_sha256=sha(blend),build_sha256=sha(OUT/'SPACER-BUILD.json'),native_source_and_sharp_reimports=4,final_fields_checked=2,final_field_probes=70,geometry_substitution=False),indent=2)+'\n');print('SPACER_REOPEN_PASS',flush=True)
  if '--render' in sys.argv:
   for pd in (2452888,2452915):
    scene=bpy.data.scenes['Spacer '+str(pd)];bpy.context.window.scene=scene;scene.cycles.use_denoising=True;scene.render.resolution_percentage=75;scene.render.filepath=str(OUT/(str(pd)+'-spacer-comparison.png'));bpy.ops.render.render(write_still=True)
if __name__=='__main__':main()
