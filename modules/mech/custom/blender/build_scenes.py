"""Blender 3/4: source beam assets and catalogue-driven assembly playback.

blender -b -t 2 --python build_scenes.py -- INPUT_DIR OUTPUT_DIR [--render]
"""
import argparse
import json
import math
from pathlib import Path
import runpy
import sys
import bpy
from mathutils import Vector, Quaternion

sys.path.insert(0, str(Path(__file__).resolve().parent))
from contracts import beam_assets, bounds_check, fastener_plan, read, sha, geometry_digest, validate_fixture

REPO = Path(__file__).resolve().parents[4]
SHAPES = runpy.run_path(str(REPO/'modules/mathshapes/custom/shape_geometry.py'))


def material(name, color, metal=0, rough=.4):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=(*color,1)
    bs.inputs['Metallic'].default_value=metal;bs.inputs['Roughness'].default_value=rough
    m['purpose']='cosmetic only; no material density, stiffness or friction assignment'
    if metal:
        noise=m.node_tree.nodes.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=220
        bump=m.node_tree.nodes.new('ShaderNodeBump');bump.inputs['Strength'].default_value=.12
        bump.inputs['Distance'].default_value=.000015
        m.node_tree.links.new(noise.outputs['Fac'],bump.inputs['Height'])
        m.node_tree.links.new(bump.outputs['Normal'],bs.inputs['Normal'])
    return m


def setup(name, scale, target, camera):
    scene=bpy.data.scenes.new(name)
    bpy.context.window.scene=scene
    scene.unit_settings.system='METRIC';scene.unit_settings.scale_length=1
    scene.unit_settings.length_unit='MILLIMETERS'
    scene.render.engine='CYCLES';scene.cycles.samples=12
    scene.render.resolution_x=1200;scene.render.resolution_y=900;scene.render.resolution_percentage=100
    scene.render.threads_mode='FIXED';scene.render.threads=2
    scene.world=bpy.data.worlds.new(name+' world');scene.world.use_nodes=True
    scene.world.node_tree.nodes['Background'].inputs[0].default_value=(.12,.16,.22,1)
    scene.world.node_tree.nodes['Background'].inputs[1].default_value=.5
    scene.view_settings.view_transform='Filmic' if bpy.app.build_options.opencolorio else 'Standard'
    bpy.ops.object.camera_add(location=camera);cam=bpy.context.object
    cam.name=name+' camera';cam.rotation_euler=(Vector(target)-cam.location).to_track_quat('-Z','Y').to_euler()
    cam.data.type='ORTHO';cam.data.ortho_scale=scale;cam.data.clip_start=.00001;scene.camera=cam
    for loc,power,size in [((.15,-.15,.35),18,.25),((-.15,.05,.2),10,.2)]:
        bpy.ops.object.light_add(type='AREA',location=loc);light=bpy.context.object
        light.data.energy=power;light.data.shape='DISK';light.data.size=size
        light.rotation_euler=(Vector(target)-light.location).to_track_quat('-Z','Y').to_euler()
    return scene


def text(body, location, size, color=(.78,.87,.97), rotation=(0,0,0)):
    bpy.ops.object.text_add(location=location,rotation=rotation)
    o=bpy.context.object;o.data.body=body;o.data.size=size;o.data.extrude=0
    o.data.materials.append(material('Label '+body[:15],color))
    return o


def mesh_bounds(o):
    points=[v.co for v in o.data.vertices]
    return [min(p[i] for p in points)*1000 for i in range(3)]+[max(p[i] for p in points)*1000 for i in range(3)]


def import_beam(row, position, mat):
    if bpy.app.version >= (4,0,0):
        bpy.ops.wm.stl_import(filepath=row['path'])
    else:
        bpy.ops.import_mesh.stl(filepath=row['path'])
    o=bpy.context.object;o.name=row['id']
    for v in o.data.vertices:v.co*=.001
    o.data.update();bpy.context.view_layer.update()
    error=bounds_check(mesh_bounds(o),row['bounds_mm'])
    o.location=position;o.data.materials.append(mat)
    o['asset_id']=row['id'];o['source_metadata']=json.dumps(row,sort_keys=True)
    o['source_units']='mm';o['mesh_units']='m';o['unit_conversion_count']=1
    o['expected_bounds_mm']=row['bounds_mm'];o['bounds_error_mm']=error
    o['PolariRow']=row['row_ref'];o['mesh_sha256']=row['mesh_sha256']
    o['geometry_digest']=geometry_digest([tuple(v.co) for v in o.data.vertices],[tuple(p.vertices) for p in o.data.polygons])
    return o


def copy_object(o, name, scene, loc=(0,0,0)):
    new=o.copy();new.data=o.data.copy();new.name=name;scene.collection.objects.link(new);new.location=loc
    return new


def primitive(name, radius_mm, height_mm, z_mm, mat, sides=64):
    # Use the existing MathShapes engine in its documented cm convention.
    params={'radius':radius_mm/10,'height':height_mm/10,'center':[0,0,z_mm/10],'axis':'z'}
    points,faces=SHAPES['axial_mesh']('cylinder',params,n_lon=sides,cap_base=True,cap_top=True)
    mesh=bpy.data.meshes.new(name);mesh.from_pydata([[c*.01 for c in p] for p in points],[],faces);mesh.update()
    o=bpy.data.objects.new(name,mesh);bpy.context.scene.collection.objects.link(o);o.data.materials.append(mat)
    o['MathShapeDefinition']=json.dumps(dict(family='primitive',primitive_kind='cylinder',parameters_json=json.dumps(params)))
    o['shape_units']='cm';o['scope']='nominal display envelope; actual part contours/contact unverified'
    if sides==6:o['MathShapeDefinition']='Regular hex prism; circumradius=AF/sqrt(3); axial_mesh n_lon=6'
    return o


def subtract(obj, cutter):
    bpy.context.view_layer.objects.active=obj
    mod=obj.modifiers.new('nominal opening','BOOLEAN');mod.operation='DIFFERENCE';mod.object=cutter
    bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(cutter,do_unlink=True)


def curve(name, points_mm, radius_mm, mat):
    data=bpy.data.curves.new(name,'CURVE');data.dimensions='3D';data.bevel_depth=radius_mm*.001;data.bevel_resolution=2
    spline=data.splines.new('POLY');spline.points.add(len(points_mm)-1)
    for p,co in zip(spline.points,points_mm):p.co=(*[c*.001 for c in co],1)
    o=bpy.data.objects.new(name,data);bpy.context.scene.collection.objects.link(o);o.data.materials.append(mat)
    return o


def fastener_scene(out):
    plan=fastener_plan(REPO)
    scene=setup('03 Fastener motion study',.060,(0,0,.015),(.025,-.055,.040))
    scene.render.fps=24;scene.frame_end=168
    dark=material('Blackened hardware appearance',(.07,.09,.12),.8,.3)
    steel=material('Steel appearance',(.48,.58,.67),.85,.27)
    gold=material('Pitch annotation',(.98,.47,.06),.55,.25)
    blue=material('Driver appearance',(.08,.46,.6),.7,.3)
    s,n=plan['screw'],plan['nut']
    bpy.ops.object.empty_add();screw=bpy.context.object;screw.name='Screw datum (head underside)'
    screw['PolariRow']=plan['row_refs']['screw'];screw['motion']='prescribed pitch-coupled kinematics; not dynamics'
    shaft=primitive('Screw nominal shank',s['d']/2,s['L'],-s['L']/2,dark)
    head=primitive('Button head envelope',s['dk']/2,s['k'],s['k']/2,dark)
    socket=primitive('Hex socket cutter',s['s_mean']/math.sqrt(3),s['t_min']*2,s['k'],dark,6)
    subtract(head,socket)
    for o in (shaft,head):o.parent=screw
    turns=s['L']/s['P'];points=[]
    for i in range(int(turns*48)+1):
        t=i/(int(turns*48));angle=2*math.pi*turns*t
        points.append(((s['d']/2+.03)*math.cos(angle),(s['d']/2+.03)*math.sin(angle),-s['L']+s['L']*t))
    helix=curve('Pitch guide - not physical thread',points,.025,gold);helix.parent=screw
    helix['scope']='analytic helix annotation only; not ISO thread flank geometry'
    nut=primitive('M3 hex nut nominal envelope',n['s_nom']/math.sqrt(3),n['m'],n['m']/2,steel,6)
    bore=primitive('Nut nominal bore cutter',n['d']/2,n['m']+1,n['m']/2,steel)
    subtract(nut,bore);nut['PolariRow']=plan['row_refs']['nut']
    bpy.ops.object.empty_add();tool=bpy.context.object;tool.name='2 mm hex driver datum'
    driver=primitive('Hex driver shaft',plan['driver_af_mm']/math.sqrt(3),9,4.5,blue,6);driver.parent=tool
    grip=primitive('Driver handle envelope',2,5,11.5,blue);grip.parent=tool
    # A thin ring with a cut opening makes nominal wrench size legible.
    wrench=primitive('5.5 mm wrench nominal ring',5,1.2,n['m']/2,steel)
    hole=primitive('Wrench hex opening',n['s_nom']/math.sqrt(3),3,n['m']/2,steel,6);subtract(wrench,hole)
    handle=curve('Wrench handle',[(4,0,n['m']/2),(12,0,n['m']/2)],.8,steel)
    wrench['tool_across_flats_mm']=plan['spanner_af_mm']
    for state in plan['states']:
        frame=state['frame'];screw.location.z=state['head_z_mm']*.001;screw.rotation_euler.z=state['angle_rad']
        tool.location.z=(state['head_z_mm']+s['k']-s['t_min']*.5+state['driver_gap_mm'])*.001
        tool.rotation_euler.z=state['angle_rad']
        for obj in (screw,tool):
            obj.keyframe_insert(data_path='location',frame=frame)
            obj.keyframe_insert(data_path='rotation_euler',frame=frame)
    for obj in (screw,tool):
        for fc in obj.animation_data.action.fcurves:
            for key in fc.keyframe_points:key.interpolation='LINEAR'
    for step in plan['steps']:scene.timeline_markers.new(step['name'],frame=step['frames'][0])
    scene['playback_json']=json.dumps(plan,sort_keys=True)
    scene['scope']=plan['scope'];scene['physics_validated']=False
    scene.frame_set(96)
    (out/'fastener-plan.json').write_text(json.dumps(plan,indent=2)+'\n')
    return scene


def finish_view(scene):
    for area in bpy.context.screen.areas:
        if area.type=='VIEW_3D':
            space=area.spaces.active;space.clip_start=.00001
            space.region_3d.view_perspective='CAMERA'
            space.shading.type='MATERIAL'


def main():
    p=argparse.ArgumentParser();p.add_argument('input',type=Path);p.add_argument('output',type=Path);p.add_argument('--render',action='store_true')
    p.add_argument('--input-lock',type=Path,required=True,help='Previously adopted source manifest, including fixture SHA256')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);out=args.output.resolve();out.mkdir(parents=True,exist_ok=True)
    assets=beam_assets(args.input)
    lock=read(args.input_lock)
    for rel,digest in lock.items():
        if sha(args.input/rel)!=digest:raise ValueError('Input lock mismatch: '+rel)
    bpy.ops.object.select_all(action='SELECT');bpy.ops.object.delete(use_global=False)
    overview=setup('01 Beam source comparison',.40,(0,0,.105),(0,-.52,.32))
    silver=material('NopSCADlib silver appearance',(.43,.55,.64),.8,.32)
    orange=material('Voron reference copper appearance',(.72,.29,.10),.8,.32)
    imported={}
    for i,row in enumerate(assets):
        loc=((i-2.5)*.043,0,0)
        imported[row['id']]=import_beam(row,loc,silver if i<3 else orange)
        text(str(row['length_mm'])+' mm',(loc[0]-.012,loc[1]-.018,-.002),.007)
    text('SOURCE GEOMETRY / 80 - 100 - 200 mm',(-.10,-.05,.235),.010,rotation=(math.pi/2,0,0))
    text('Silver: NopSCADlib   |   Copper: Voron CAD',(-.10,-.05,.219),.006,rotation=(math.pi/2,0,0))
    overview['scope']='Distinct source identities; appearance only. No alloy or physical fit assertion.'
    section=setup('02 Cross-section comparison',.058,(0,0,0),(0,0,.35))
    for key,x,mat in [('nop-L80',-.011,silver),('voron-L80',.011,orange)]:
        obj=copy_object(imported[key],key+' end view',section,(x,0,0))
    text('NOPSCADLIB',(-.019,-.013,.09),.0022)
    text('VORON CAD',(.003,-.013,.09),.0022)
    text('109.7409 mm2',(-.019,-.017,.09),.0018)
    text('112.7802 mm2',(.003,-.017,.09),.0018)
    text('Corner bores: +/-5.175 mm versus +/-5.000 mm',(-.025,.015,.09),.0017)
    fixture=read(args.input/'native/corner-fixture.json')
    validate_fixture(fixture,lock['native/corner-fixture.json'],args.input/'native/corner-fixture.json',assets)
    corner=setup('04 Ideal corner fixture',.5,(.07,0,.11),(.4,-.5,.4))
    for row in fixture['rows']['MechPartInstance']:
        source=next(a for a in assets if a['row_ref']=='MechPartVariant:'+row['variant_ref'])
        placement=json.loads(row['placement_json'])
        obj=copy_object(imported[source['id']],row['name'],corner,[c*.001 for c in placement['origin']])
        obj.rotation_mode='QUATERNION';obj.rotation_quaternion=Quaternion(placement['rotation'])
        obj['PolariRow']='MechPartInstance:'+row['name'];obj['fixture_placement']=json.dumps(placement)
    corner['scope']=fixture['assumption'];corner['fixture_sha256']=sha(args.input/'native/corner-fixture.json')
    text('IDEAL FIXED FIXTURE',(-.06,-.03,.25),.011,rotation=(math.pi/2,0,0))
    labels=[r['variant_ref'].rsplit('-',1)[-1] for r in fixture['rows']['MechPartInstance']]
    text('Canonical rows: '+ ' / '.join(labels)+'. Retention unmodeled.',(-.06,-.03,.23),.006,rotation=(math.pi/2,0,0))
    motion=fastener_scene(out)
    for scene in (overview,section,corner,motion):
        bpy.context.window.scene=scene;finish_view(scene)
        if args.render:
            scene.render.filepath=str(out/(scene.name[:2]+'.png'));bpy.ops.render.render(write_still=True)
    bpy.context.window.scene=overview;finish_view(overview)
    blend=out/'voron-assembly-studies.blend';bpy.ops.wm.save_as_mainfile(filepath=str(blend))
    manifest=dict(blender_version=bpy.app.version_string,assets=assets,
        script_sha256=sha(__file__),contracts_sha256=sha(Path(__file__).with_name('contracts.py')),
        source_manifest_sha256=sha(args.input/'native/ASSETS.json'),
        input_lock=lock,input_lock_sha256=sha(args.input_lock),
        geometry_digests={key:o['geometry_digest'] for key,o in imported.items()},
        scenes=[s.name for s in (overview,section,corner,motion)],
        outputs={p.name:sha(p) for p in out.iterdir() if p.suffix in ('.blend','.png','.json') and p.name!='MANIFEST.json'},
        limitations=['No physical contact solve','Nominal fastener envelopes, not reconstructed ISO flanks'],
        render_requested=args.render,preview_acceptance='requires visual inspection')
    (out/'MANIFEST.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print('BLENDER_BUILD_PASS',blend,flush=True)


if __name__=='__main__':main()
