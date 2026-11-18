"""Static ideal envelope layouts taken directly from root SCENARIOS matrices."""
import sys,json
from pathlib import Path
import bpy
from mathutils import Matrix
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified,geometry_digest
from stack_layout_contracts import load,annulus
from build_scenes import setup,material
from display_labels import label
ROOT=Path.home()/'collab/chassis-20261118';OUT=ROOT/'econ-axial-stack-review'
def digest(o):return geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(f.vertices) for f in o.data.polygons])
def matrix(layer,x):
 m=Matrix([layer['envelope_to_stack_rowmajor'][i:i+4] for i in range(0,16,4)]);m.translation*=.001;m.translation.x+=x;return m

def main():
 OUT.mkdir(exist_ok=True);c=load(ROOT);env=ROOT/'flanged-bearing';native=verified(env,'F623-source-dimension-envelope.stl',read(env/'MANIFEST.json')['files']['F623-source-dimension-envelope.stl']);path=OUT/'axial-stack-layouts.blend'
 if '--verify' not in sys.argv:
  bpy.ops.wm.read_factory_settings(use_empty=True);scene=setup('Ideal envelope stacks',.043,(0,0,.0045),(.001,-.08,.037));scene.cycles.samples=12;scene.view_settings.exposure=-1
  steel=material('Solid bearing envelope cosmetic',(.32,.43,.55),.55,.38);amber=material('Observed washer envelope',(.65,.34,.06),.55,.4);green=material('Hypothetical shim envelope',(.12,.65,.36),.45,.4);records=[]
  for col,s in enumerate(c['scenarios']):
   x=(-.011,.011)[col]
   for layer in s['layers']:
    if layer['kind']=='bearing-envelope':
     bpy.ops.import_mesh.stl(filepath=str(native));o=bpy.context.object
     for v in o.data.vertices:v.co*=.001
     o.data.update();mat=steel
    else:
     vertices,faces=annulus(layer);mesh=bpy.data.meshes.new(layer['id']);mesh.from_pydata(vertices,[],faces);mesh.update();o=bpy.data.objects.new(layer['id'],mesh);scene.collection.objects.link(o);mat=amber if col==0 else green
    o.name=str(col)+' '+layer['id'];o.data.materials.append(mat);o.matrix_world=matrix(layer,x);o['scenario_id']=s['scenario_id'];o['layer_json']=json.dumps(layer,sort_keys=True);o['display_offset_mm']=[x*1000,0,0];o['representation']='IDEAL ENVELOPE ONLY';o['unit_conversion_count']=1
    records.append(dict(name=o.name,scenario_id=s['scenario_id'],layer_id=layer['id'],digest=digest(o),display_offset_mm=[x*1000,0,0]))
  label(scene,'IDEAL ENVELOPE STACKS | layouts only; no source correction or installed quantity\nLEFT: observed dimensions, 9.0 mm | 2 washers 3.2 x 7 x 0.5 mm\nRIGHT: hypothetical manual interpretation, 9.5 mm | 3 shims 3 x 6 x 0.5 mm\nBoth: 2 solid bearing envelopes, outward flanges. No motion, fit, preload or physics.',.043)
  scene.frame_start=scene.frame_end=1;bpy.ops.wm.save_as_mainfile(filepath=str(path))
  (OUT/'BUILD.json').write_text(json.dumps(dict(scenarios=c,scenario_sha256=sha(ROOT/'idler-stack-plans/SCENARIOS.json'),signed_datum_addendum_sha256=sha(ROOT/'idler-stack-plans/SIGNED-DATUM-VALIDATION-ADDENDUM.json'),bearing_mesh_sha256=sha(native),blend_sha256=sha(path),objects=records,annular_representation='128-sided polygon annular approximation; explicit ID/OD/thickness, not exact source mesh',scope='Ideal envelopes only; not actual ring material, no source-world binding, procurement count, trajectory or physical assembly claim.'),indent=2)+'\n');print('STACK_BUILD_PASS')
 else:
  report=read(OUT/'BUILD.json');assert report['scenarios']==c and report['blend_sha256']==sha(path) and report['bearing_mesh_sha256']==sha(native)
  bpy.ops.wm.open_mainfile(filepath=str(path));assert len([o for o in bpy.data.objects if o.type=='MESH'])==9
  bpy.ops.import_mesh.stl(filepath=str(native));reference=bpy.context.object
  for v in reference.data.vertices:v.co*=.001
  reference.data.update();native_digest=digest(reference);bpy.data.objects.remove(reference,do_unlink=True);checks=[];max_matrix_error=0
  for col,s in enumerate(c['scenarios']):
   x=(-.011,.011)[col];intervals=[];flanges=[]
   for layer in s['layers']:
    o=bpy.data.objects[str(col)+' '+layer['id']];expected=matrix(layer,x)
    assert json.loads(o['layer_json'])==layer and o['scenario_id']==s['scenario_id'] and o['unit_conversion_count']==1
    assert not o.parent and not o.animation_data and not o.constraints and not o.modifiers and not o.hide_render
    matrix_error=max(abs(o.matrix_world[i][j]-expected[i][j]) for i in range(4) for j in range(4));max_matrix_error=max(max_matrix_error,matrix_error);assert matrix_error<1e-6
    record=next(r for r in report['objects'] if r['name']==o.name);assert digest(o)==record['digest']
    if layer['kind']=='bearing-envelope':assert digest(o)==native_digest
    else:
     vv,ff=annulus(layer);assert digest(o)==geometry_digest(vv,ff)
     radii=[(v.co.x*v.co.x+v.co.y*v.co.y)**.5*1000 for v in o.data.vertices];assert abs(min(radii)-layer['dimensions_mm']['ID']/2)<1e-5 and abs(max(radii)-layer['dimensions_mm']['OD']/2)<1e-5
    z=[(o.matrix_world@v.co).z*1000 for v in o.data.vertices];interval=[min(z),max(z)];assert max(abs(interval[i]-layer['interval_mm'][i]) for i in range(2))<1e-5;intervals.append(interval)
    if layer['kind']=='bearing-envelope':
     z=[(o.matrix_world@v.co).z*1000 for v in o.data.vertices if (v.co.x*v.co.x+v.co.y*v.co.y)**.5*1000>5.5];f=[min(z),max(z)];expected_f=[layer['interval_mm'][0],layer['interval_mm'][0]+1] if layer['orientation']=='forward' else [layer['interval_mm'][1]-1,layer['interval_mm'][1]];assert max(abs(f[i]-expected_f[i]) for i in range(2))<1e-5;flanges.append(f)
   total=max(i[1] for i in intervals)-min(i[0] for i in intervals);assert abs(total-s['total_thickness_mm'])<1e-5
   checks.append(dict(scenario=s['scenario_id'],total_mm=total,intervals_mm=intervals,outward_flange_intervals_mm=flanges))
  assert bpy.context.scene.frame_start==bpy.context.scene.frame_end==1
  (OUT/'REOPEN.json').write_text(json.dumps(dict(passed=True,blend_sha256=sha(path),build_sha256=sha(OUT/'BUILD.json'),layers_checked=9,max_matrix_element_error=max_matrix_error,matrix_tolerance=1e-6,interval_tolerance_mm=1e-5,native_mesh_reimported=True,checks=checks,motion_present=False),indent=2)+'\n');print('STACK_REOPEN_PASS',flush=True)
  if '--render' in sys.argv:
   scene=bpy.context.scene;scene.cycles.use_denoising=True;scene.render.filepath=str(OUT/'stack-comparison.png');bpy.ops.render.render(write_still=True)
if __name__=='__main__':main()
