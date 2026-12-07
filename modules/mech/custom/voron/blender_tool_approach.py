"""Render measured tool approach cases from a source-bound reference scene.
Blender --background --python this.py -- reference.blend cad-extract output-dir.
Geometry-only illustration; the BRep report, not Blender, supplies clearance.
"""
import bpy,json,hashlib,sys
from pathlib import Path
from mathutils import Vector
base,cad,out=map(Path,sys.argv[sys.argv.index('--')+1:]);out.mkdir(parents=True,exist_ok=True)
hashes={line.split()[1]:line.split()[0] for line in (cad/'TOOL_SHA256SUMS').read_text().splitlines()}
def verified(name):
 p=cad/name
 if hashlib.sha256(p.read_bytes()).hexdigest()!=hashes[name]:raise ValueError('Tool evidence hash mismatch: '+name)
 return p
report=json.loads(verified('TOOL_APPROACH.json').read_text())
bpy.ops.wm.open_mainfile(filepath=str(base))
source=[o for o in bpy.data.objects if o.get('PolariRow')]
assert len(source)==13 and all(o['source_step_sha256']==report['source_step_sha256'] for o in source)
scene=bpy.context.scene;scene.frame_set(1);scene.render.resolution_x=1200;scene.render.resolution_y=1000
center=Vector((266.4,147,254))*.001
cam=next(o for o in source if o['PolariRow']=='MechPartInstance:source-Part__Feature002')
focus=Vector((0,.020,.008))
scene.camera.location=focus+Vector((.080,.130,.070))
scene.camera.rotation_euler=(focus-scene.camera.location).to_track_quat('-Z','Y').to_euler()
scene.camera.data.ortho_scale=.13
cases=[('installed-cam-blocked',0,False),('cam-absent-clear',0,True),('offset-blocked',1,True)]
outputs=[]
for name,index,hide_cam in cases:
 result=report['results'][index]
 mesh=result['name']+'_sweep.stl'
 bpy.ops.wm.stl_import(filepath=str(verified(mesh)));tool=bpy.context.object
 tool.name='Swept driver envelope - '+name
 for v in tool.data.vertices:v.co=v.co*.001-center
 tool.data.update()
 collisions=result['cam_removed']['swept_intersections'] if hide_cam and 'cam_removed' in result else result['swept_intersections']
 clear=not any(c['interferes'] for c in collisions if not (hide_cam and c['occurrence']=='Part__Feature002'))
 material=bpy.data.materials.new(name);material.diffuse_color=(.08,.8,.25,1) if clear else (.9,.08,.04,1)
 tool.data.materials.append(material)
 tool['evidence_sha256']=hashes['TOOL_APPROACH.json'];tool['scope']='swept geometric envelope, not physical driver or contact dynamics'
 cam.hide_render=hide_cam;cam.hide_set(hide_cam)
 scene['tool_case']=name;scene['tool_evidence_sha256']=hashes['TOOL_APPROACH.json']
 scene['limitations']='50mm shaft; stop0.1mm before socket; no handle, engagement, torque or tolerance simulation'
 for area in bpy.context.screen.areas:
  if area.type=='VIEW_3D':
   area.spaces.active.region_3d.view_location=focus
   area.spaces.active.region_3d.view_distance=.18
   area.spaces.active.region_3d.view_rotation=scene.camera.rotation_euler.to_quaternion()
 bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+'.blend')))
 scene.render.filepath=str(out/(name+'.png'));bpy.ops.render.render(write_still=True)
 outputs.append({'case':name,'cam_absent':hide_cam,'clear':clear,'render':name+'.png','blend':name+'.blend'})
 bpy.data.objects.remove(tool,do_unlink=True)
(out/'REPORT.json').write_text(json.dumps({'source_step_sha256':report['source_step_sha256'],'evidence_sha256':hashes['TOOL_APPROACH.json'],'cases':outputs,'scope':'visualization of independently computed BRep sweep; not a Blender collision simulation'},indent=2)+'\n')
