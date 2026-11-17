"""Blender4 source CAD viewer + Polari result playback. No fabricated dynamics.
Run blender --background --python this.py -- inventory.json run.json output.blend.
STLs are pretransformed common-frame mm; one explicit mm->m conversion.
"""
import bpy
import json
import hashlib
import math
from pathlib import Path
import sys
from mathutils import Vector, Quaternion

inventory_path, run_path, output_path=map(Path,sys.argv[sys.argv.index('--')+1:])
inventory=json.loads(inventory_path.read_text());run=json.loads(run_path.read_text())
binding=run['source_binding']
assert binding=={'step_sha256':inventory['source_sha256'],'component':'Part__Feature003','q_units':'rad'}, 'Unrelated source/run'
assert run['named_analysis']['units']['q']=='rad', 'Angular state units required'
assert all(math.isfinite(s['q']) and math.isfinite(s['time']) for s in run['states']), 'Nonfinite playback'
bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
scene=bpy.context.scene;scene.unit_settings.system='METRIC';scene.unit_settings.length_unit='MILLIMETERS'
scene.render.engine='BLENDER_WORKBENCH';scene.render.resolution_x=1400;scene.render.resolution_y=1000;scene.render.resolution_percentage=100
scene.display.shading.light='STUDIO';scene.display.shading.color_type='MATERIAL'
scene.display.shading.show_shadows=True;scene.display.shading.show_cavity=True
scene.display.shading.background_type='WORLD';scene.world.color=(0.035,0.045,0.06)
scene.render.fps=100

def mat(name,color):
 m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);return m
plastic=mat('Source printed housings — material unspecified',(0.07,0.32,0.52))
cam=mat('Cam — material unspecified',(0.95,0.33,0.05))
steel=mat('Hardware — appearance only',(0.55,0.59,0.65))
rotor=mat('Outer-ring reduced physics target',(0.95,0.65,0.12))
objects={};center=Vector((266.4,147,254))*0.001
for row in inventory['occurrences']:
 path=inventory_path.parent/row['mesh']['path']
 assert hashlib.sha256(path.read_bytes()).hexdigest()==row['mesh']['sha256'], 'Mesh hash mismatch: '+str(path)
 bpy.ops.wm.stl_import(filepath=str(path))
 o=bpy.context.object;o.name=row['name']+' — '+row['label']
 # bake conversion and center into mesh, keeping canonical world-centred origin
 for v in o.data.vertices:v.co=v.co*0.001-center
 o.data.update();bpy.context.view_layer.update()
 o['PolariRow']='MechPartInstance:source-'+row['name'];o['source_step_sha256']=inventory['source_sha256']
 o['source_revision']='a4d02db92a7dd71e8f2c72d6f74f6bc3b9d020c8';o['source_units']='mm -> m'
 o['mesh_sha256']=row['mesh']['sha256'];o['physics']='display only'
 o.data.materials.append(rotor if row['name']=='Part__Feature003' else cam if 'Cam' in row['label'] else plastic if 'Idler' in row['label'] else steel)
 objects[row['name']]=o
 # Blender bound verification independently checks imported common coordinates.
 box=[Vector(v) for v in o.bound_box]
 expected=row['bounds_global_mm']
 for axis in range(3):
  low=min(v[axis] for v in box)+center[axis];high=max(v[axis] for v in box)+center[axis]
  if low*1000 < expected[axis]-0.2 or high*1000 > expected[axis+3]+0.2:raise RuntimeError('Mesh outside source bound '+row['name'])
ring=objects['Part__Feature003'];r=next(r for r in inventory['occurrences'] if r['name']=='Part__Feature003')
origin=Vector(r['center_of_mass_global_mm'])*0.001-center
for v in ring.data.vertices:v.co-=origin
ring.location=origin;ring.rotation_mode='QUATERNION'
ring['physics']='single outer-ring reduced model; prescribed playback from Polari run; no Blender contact solve'
for state in run['states']:
 ring.rotation_quaternion=Quaternion(Vector((0,1,0)),state['q'])
 ring.keyframe_insert(data_path='rotation_quaternion',frame=round(state['time']*100)+1)
scene.frame_end=101;scene.frame_set(1)
# Camera only: all source geometry placements are retained relative to one origin.
bpy.ops.object.camera_add(location=(0.095,-0.115,0.085));camera=bpy.context.object
camera.rotation_euler=(-camera.location).to_track_quat('-Z','Y').to_euler();camera.data.type='ORTHO';camera.data.ortho_scale=0.092
scene.camera=camera
scene['description']='Voron V0.2 A-idler source CAD; gold outer ring plays Polari ideal torque response. 13 solids / 11 physical occurrences. No assembly/contact certification.'
scene['source_inventory']=str(inventory_path);scene['polari_run']=str(run_path)
for area in bpy.context.screen.areas:
 if area.type=='VIEW_3D':
  area.spaces.active.region_3d.view_distance=0.11
  area.spaces.active.region_3d.view_location=Vector((0,0,0))
  area.spaces.active.region_3d.view_rotation=camera.rotation_euler.to_quaternion()
  area.spaces.active.clip_start=0.0001
bpy.ops.wm.save_as_mainfile(filepath=str(output_path))
scene.render.filepath=str(output_path.with_suffix('.png'));bpy.ops.render.render(write_still=True)
report={'blender_version':bpy.app.version_string,'objects':len(objects),'source_step_sha256':inventory['source_sha256'],
        'source_coordinate_check':'all imported mesh bounds contained in source BRep bounds within0.2mm',
        'animation':'prescribed Polari angular states; not independent dynamics','frames':101}
output_path.with_suffix('.json').write_text(json.dumps(report,indent=2)+'\n')
