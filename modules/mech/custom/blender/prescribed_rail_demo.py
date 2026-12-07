"""Build Blender demos from baked samples of explicit PrescribedMotion objects.

Run with Blender --background --python this.py -- OUTPUT_DIR [render].
No Blender dynamics solver or physical assembly completion is implied.
"""
import bpy,json,sys,math
from pathlib import Path
from mathutils import Matrix,Vector
R=Path(sys.argv[sys.argv.index('--')+1]);render='render' in sys.argv
geo=json.loads((R/'geometry.json').read_text());defs=json.loads((R/'consumer-interfaces.json').read_text());samples=json.loads((R/'motion-samples.json').read_text());motions=json.loads((R/'prescribed-motions.json').read_text())
COLORS={'rail':(.18,.5,.62,1),'body':(.63,.68,.72,1),'end-layer':(.95,.38,.08,1),'bearing-return':(.13,.18,.25,1),'carriage-screw':(.4,.44,.48,1)}

def material(name,color):
 m=bpy.data.materials.new(name);m.diffuse_color=color;return m

def text(scene,name,body,position,size=4,color=(.8,.88,.95,1),overlay=True):
 curve=bpy.data.curves.new(name,'FONT');curve.body=body;curve.size=size
 ob=bpy.data.objects.new(name,curve);scene.collection.objects.link(ob);ob.data.materials.append(material(name,color))
 if overlay:
  ob.parent=scene.camera;ob.location=position
 else:
  ob.location=position;ob.rotation_euler=scene.camera.rotation_euler
 return ob

def setup(name,scale):
 scene=bpy.data.scenes.new(name);bpy.context.window.scene=scene
 if 'Scene' in bpy.data.scenes:bpy.data.scenes.remove(bpy.data.scenes['Scene'])
 scene.render.engine='BLENDER_WORKBENCH';scene.render.resolution_x=960;scene.render.resolution_y=640;scene.render.resolution_percentage=100
 scene.render.fps=24;scene.world=bpy.data.worlds.new(name+' world');scene.world.color=(.025,.035,.055)
 shade=scene.display.shading;shade.light='STUDIO';shade.studiolight_rotate_z=.5;shade.color_type='MATERIAL';shade.show_shadows=True;shade.show_cavity=True;shade.cavity_type='BOTH';shade.show_specular_highlight=True
 shade.background_type='WORLD';shade.show_object_outline=True
 scene.display.render_aa='8';scene.view_settings.view_transform='Standard';scene.view_settings.look='Medium High Contrast'
 camera=bpy.data.objects.new('Camera',bpy.data.cameras.new('Camera'));scene.collection.objects.link(camera);scene.camera=camera
 camera.location=(0,-210,320);camera.rotation_euler=(Vector((0,0,3))-camera.location).to_track_quat('-Z','Y').to_euler();camera.data.type='ORTHO';camera.data.ortho_scale=scale;camera.data.clip_end=2000
 scene['motion_type']='PrescribedMotion';scene['simulation_result']=False;scene['workflow_step_ref']='prepare-rails';scene['physical_completion_verified']=False
 return scene

def make_pair(scene,i,offset,start=1,speed=1):
 d=defs[i];m=d['slider']['source_measurement'];tr=Matrix(m['rail']['local_native']['to_source_world'])
 display=Matrix(((0,0,1,offset[0]-75),(1,0,0,offset[1]),(0,1,0,8),(0,0,0,1)))
 controller=bpy.data.objects.new('PAIR_%d_PrescribedMotion'%(i+1),None);scene.collection.objects.link(controller)
 controller['motion_definition_json']=json.dumps(motions[i]);controller['motion_ref']=motions[i]['name'];controller['interface_revision']=d['revision'];controller['source_instance_ref']=m['carriage']['instance_ref']
 controller['presentation_transform']=json.dumps([list(row) for row in display@tr.inverted()]);controller['time_scale']=speed
 for entry in geo[i]['entries']:
  mesh=bpy.data.meshes.new(entry['identity']);mesh.from_pydata(entry['vertices'],[],entry['triangles']);mesh.update()
  ob=bpy.data.objects.new(entry['name']+' '+str(i+1)+' '+entry['identity'].split(':')[-1],mesh);scene.collection.objects.link(ob)
  ob.data.materials.append(material(entry['role'],COLORS.get(entry['role'],(.5,.5,.5,1))))
  ob['source_identity']=entry['identity'];ob['role']=entry['role'];ob['source_pair']=i;ob['geometry_basis']=geo[i]['rail_basis'] if entry['role']=='rail' else 'source CAD reference, not whole-carriage math'
  if entry['role']=='rail':ob.matrix_world=display
  else:ob.parent=controller;ob.matrix_parent_inverse=Matrix.Identity(4)
 for frame in range(1,scene.frame_end+1):
  source_frame=max(0,min(288,int((frame-start)*speed)))
  pose=Matrix(samples[i][source_frame]['moving_world_matrix'])
  controller.matrix_world=display@tr.inverted()@pose
  controller.keyframe_insert('location',frame=frame);controller.keyframe_insert('rotation_euler',frame=frame)
  controller['q_mm']=samples[i][source_frame]['q_mm'];controller.keyframe_insert(data_path='["q_mm"]',frame=frame)
 for fc in controller.animation_data.action.fcurves:
  for key in fc.keyframe_points:key.interpolation='LINEAR'
 return controller

def banner(scene,body,begin,end,y,scale):
 ob=text(scene,body,body,(-scale*.46,y,-35),scale*.022,(.35,.85,.95,1))
 for frame,hide in [(1,begin>1),(begin,False),(end+1,True)]:
  ob.hide_render=hide;ob.hide_viewport=hide;ob.keyframe_insert('hide_render',frame=frame);ob.keyframe_insert('hide_viewport',frame=frame)
 for fc in ob.animation_data.action.fcurves:
  for k in fc.keyframe_points:k.interpolation='CONSTANT'

for multi in (False,True):
 name='02 Four matched pairs' if multi else '01 Rail carriage prescribed motion';scale=390 if multi else 205
 scene=setup(name,scale);scene.frame_start=1;scene.frame_end=577 if multi else 289
 if multi:
  for i,offset in enumerate([(-90,50),(90,50),(-90,-50),(90,-50)]):
   make_pair(scene,i,offset,1+i*144,2)
   text(scene,'Pair label '+str(i),['Y rail / pair 1','Y rail / pair 2','Z rail / pair 3','Z rail / pair 4'][i],(offset[0]-60,offset[1]-24,15),7,overlay=False)
   scene.timeline_markers.new('REVIEW pair '+str(i+1),frame=1+i*144)
   banner(scene,'REVIEW %d / 4   -   keep each carriage with its rail'%(i+1),1+i*144,(i+1)*144+(1 if i==3 else 0),scale*.235,scale)
 else:
  make_pair(scene,0,(0,0))
  for body,begin,end in [('01   Identify the matched pair',1,36),('02   Command translation along the rail axis',37,216),('03   Return to the source pose',217,289)]:
   banner(scene,body,begin,end,scale*.235,scale);scene.timeline_markers.new(body,frame=begin)
 text(scene,'Title','VORON 0.2  /  '+('MATCHED-PAIR REVIEW' if multi else 'RAIL + CARRIAGE'),(-scale*.46,scale*.285,-35),scale*.028)
 text(scene,'Type','PRESCRIBED MOTION  |  not physics simulation',(-scale*.46,-scale*.22,-35),scale*.022,(1,.64,.22,1))
 text(scene,'Qualification','Study travel only. Operating limits and physical contact remain unqualified.',(-scale*.46,-scale*.265,-35),scale*.015)
 text(scene,'Geometry','Rail 1: generated recipe. Carriages: pinned CAD. Orange: source Rail End solids.',(-scale*.46,-scale*.295,-35),scale*.014)
 scene.frame_set(1)
 for screen in bpy.data.screens:
  for area in screen.areas:
   if area.type=='VIEW_3D':
    area.spaces.active.region_3d.view_perspective='CAMERA';area.spaces.active.overlay.show_overlays=False;area.spaces.active.shading.type='SOLID';area.spaces.active.shading.color_type='MATERIAL'
 filename='four-pair-review' if multi else 'rail-carriage-prescribed'
 for title,file in [('PrescribedMotion definitions','prescribed-motions.json'),('Assembly approach','assembly-approach.json')]:
  block=bpy.data.texts.get(title) or bpy.data.texts.new(title);block.clear();block.write((R/file).read_text())
 bpy.ops.wm.save_as_mainfile(filepath=str(R/(filename+'.blend')))
 scene.frame_set(72 if not multi else 200);scene.render.image_settings.file_format='PNG';scene.render.filepath=str(R/(filename+'.png'));bpy.ops.render.render(write_still=True)
 scene.frame_set(1)
 if render:
  scene.render.resolution_percentage=75;scene.render.image_settings.file_format='FFMPEG';scene.render.ffmpeg.format='MPEG4';scene.render.ffmpeg.codec='H264';scene.render.ffmpeg.constant_rate_factor='MEDIUM';scene.render.filepath=str(R/(filename+'.mp4'));bpy.ops.render.render(animation=True)
 # Each saved file has its own foreground scene; other scenes remain accessible.
print('DEMO_BUILD_COMPLETE')
