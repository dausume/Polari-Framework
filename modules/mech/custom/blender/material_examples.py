"""Render pinned existing-preview/FEM assets; no CAD or physics generation here.

Usage: blender -b -t 4 --python-exit-code 1 --python material_examples.py -- OUTPUT
"""
import bpy
import json
import math
import sys
from collections import Counter
from pathlib import Path
from mathutils import Vector
sys.path[:0]=[str(Path(__file__).resolve().parents[4]),str(Path(__file__).resolve().parents[4]/'modules')]
from mech.custom.material_finish_binding import binding

OUT = Path(sys.argv[sys.argv.index('--')+1])
REPORT = json.loads((OUT/'RESULTS.json').read_text())
SPACER = json.loads((OUT/'spacer-preview.json').read_text())
FIELDS = {name: json.loads((OUT/(name+'-fem.json')).read_text()) for name in REPORT['cases']}


def linear(hexcolor):
    c = [int(hexcolor[i:i+2], 16)/255 for i in (1, 3, 5)]
    return tuple(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in c)+(1.,)


def material(name, color, metal=0., rough=.4, emission=False):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nodes = m.node_tree.nodes; nodes.clear()
    out = nodes.new('ShaderNodeOutputMaterial')
    if emission:
        shader = nodes.new('ShaderNodeEmission'); shader.inputs['Color'].default_value = linear(color)
    else:
        shader = nodes.new('ShaderNodeBsdfPrincipled')
        shader.inputs['Base Color'].default_value = linear(color)
        shader.inputs['Metallic'].default_value = metal; shader.inputs['Roughness'].default_value = rough
    m.node_tree.links.new(shader.outputs[0], out.inputs[0]); return m


def pbr(binding):
    data = binding['render']; d = data['material']
    m = material(d['name'], d['color'], d['metalness'], d['roughness'])
    m['binding_json'] = json.dumps(binding, sort_keys=True)
    texture = data['texture']
    if texture:
        # Reproduce the existing 256px alternating-stripe albedo configuration.
        # This is not a measured normal/roughness map or an anisotropic BRDF.
        spec = json.loads(texture['procedural_params_json']); n = 256
        im = bpy.data.images.new(texture['name']+'-albedo', width=n, height=n)
        colors = [[int(spec[k][i:i+2],16)/255 for i in (1,3,5)]+[1.] for k in ('colorA','colorB')]
        pixels = []
        for y in range(n):
            for x in range(n): pixels.extend(colors[int(x*spec['stripes']/n)%2])
        im.pixels[:] = pixels; im.pack()
        nodes = m.node_tree.nodes; image = nodes.new('ShaderNodeTexImage'); image.image = im
        coord = nodes.new('ShaderNodeTexCoord'); m.node_tree.links.new(coord.outputs['UV'], image.inputs['Vector'])
        mix = nodes.new('ShaderNodeMixRGB'); mix.blend_type = 'MULTIPLY'; mix.inputs[0].default_value=1
        mix.inputs[2].default_value=linear(d['color'])
        m.node_tree.links.new(image.outputs['Color'], mix.inputs[1])
        shader = next(n for n in nodes if n.type=='BSDF_PRINCIPLED')
        m.node_tree.links.new(mix.outputs[0],shader.inputs['Base Color'])
    return m


def activate(scene):
    bpy.context.window.scene = scene


def setup(name, center, width, resolution):
    scene = bpy.data.scenes.new(name); activate(scene)
    scene.render.engine='CYCLES'; scene.cycles.samples=32; scene.cycles.use_denoising=True
    scene.render.resolution_x, scene.render.resolution_y=resolution; scene.render.resolution_percentage=100
    scene.unit_settings.system='METRIC'; scene.unit_settings.scale_length=.001
    scene.view_settings.view_transform='Standard'; scene.view_settings.look='Medium High Contrast'
    world=bpy.data.worlds.new(name+' studio'); world.use_nodes=True
    world.node_tree.nodes['Background'].inputs[0].default_value=(.5,.55,.65,1)
    world.node_tree.nodes['Background'].inputs[1].default_value=.8; scene.world=world
    camera=bpy.data.cameras.new(name+' camera'); obj=bpy.data.objects.new(name+' camera',camera); scene.collection.objects.link(obj)
    obj.location=(*center,300); obj.rotation_euler=(0,0,0); camera.type='ORTHO'; camera.ortho_scale=width; scene.camera=obj
    for loc,power,size in [((center[0]-55,center[1]+65,100),230000,100),((center[0]+60,center[1],80),170000,80)]:
        light=bpy.data.lights.new('Studio softbox','AREA'); light.energy=power; light.shape='DISK'; light.size=size
        ob=bpy.data.objects.new('Studio softbox',light); scene.collection.objects.link(ob); ob.location=loc
        ob.rotation_euler=(Vector((*center,0))-ob.location).to_track_quat('-Z','Y').to_euler()
    bpy.ops.mesh.primitive_plane_add(size=600, location=(*center,-5)); ground=bpy.context.object
    ground.name='Presentation background'; ground.data.materials.append(material('Backdrop','#101a29',rough=.8))
    return scene


def text(body,x,y,size=2.3,color='#dce7f3'):
    curve=bpy.data.curves.new(body[:35],'FONT'); curve.body=body; curve.size=size; curve.space_line=1.2
    ob=bpy.data.objects.new(body[:35],curve); bpy.context.scene.collection.objects.link(ob); ob.location=(x,y,10)
    curve.materials.append(material('Text '+color,color,emission=True)); return ob


def mesh_object(name,points,triangles,mat=None):
    mesh=bpy.data.meshes.new(name); mesh.from_pydata(points,[],triangles); mesh.update()
    ob=bpy.data.objects.new(name,mesh); bpy.context.scene.collection.objects.link(ob)
    if mat: mesh.materials.append(mat)
    uv=mesh.uv_layers.new(name='Planar definition UV')
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            v=mesh.vertices[mesh.loops[li].vertex_index].co
            uv.data[li].uv=(v.x/40+.5,v.y/20+.5)
    return ob


def plate(name,field,mat,x,y,deform=0.,thickness=2.):
    f=field['tensorField']; points=[]
    for p,u in zip(f['nodes'],f['displacement']):
        points.append(((p[0]+deform*u[0])*1000-20,(p[1]+deform*u[1])*1000-10,0))
    # FEM cell connectivity is not an oriented display surface. Normalize winding
    # before Solidify, otherwise alternating normals extrude in opposite directions.
    triangles=[]
    for a,b,c in f['triangles']:
        p,q,r=points[a],points[b],points[c]
        cross=(q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
        triangles.append((a,b,c) if cross>0 else (a,c,b))
    ob=mesh_object(name,points,triangles,mat); ob.location=(x,y,0)
    if thickness:
        solid=ob.modifiers.new('Display thickness only','SOLIDIFY'); solid.thickness=thickness; solid.offset=1
    ob['purpose']='FEM-derived display mesh; not source CAD'; ob['deformation_scale']=deform
    return ob


def polyline(name,pts,mat,width=.15):
    data=bpy.data.curves.new(name,'CURVE'); data.dimensions='3D'; data.bevel_depth=width; data.bevel_resolution=1
    spline=data.splines.new('POLY'); spline.points.add(len(pts)-1)
    for p,xyz in zip(spline.points,pts): p.co=(*xyz,1)
    ob=bpy.data.objects.new(name,data); bpy.context.scene.collection.objects.link(ob); data.materials.append(mat)
    return ob


def appearance():
    scene=setup('01 Material and finish comparison',(82,20),232,(1792,1120))
    text('MATERIAL / FINISH',-20,82,5.2)
    text('One geometry. Separate bulk properties and surface appearance.',-20,75,2.7,'#87a9c7')
    names=['6061-T6 aluminium','304 stainless steel','6061-T6 aluminium','Unknown finish']
    descriptions=['Brushed / approximate','Brushed / approximate','Black anodised / approximate','Visible fallback / magenta']
    field=FIELDS['al6061-t6-reference']
    for i,b in enumerate(REPORT['appearance_examples']):
        x=i*55; mat=pbr(b)
        ob=plate('plate-finish-'+str(i),field,mat,x,39); ob.rotation_euler=(math.radians(28),math.radians(-12),math.radians(-8))
        ob['geometry_revision']=REPORT['plate_local_recipe_digest']; ob['render_revision']=b['render_revision']
        pts=[[v*10 for v in p] for p in SPACER['mesh']['points']]
        spacer_binding=binding(SPACER['revision'],b['material_option_ref'],b['property_profile_ref'],
                               b['finish_ref'],dict(model='uniform axial compression',force_n=100.,temperature_c=20.))
        spacer=mesh_object('spacer-finish-'+str(i),pts,SPACER['mesh']['triangles'],pbr(spacer_binding))
        spacer.location=(x,3,0); spacer.scale=(2.5,2.5,2.5); spacer.rotation_euler=(math.radians(28),math.radians(-12),0)
        spacer['geometry_revision']=SPACER['revision']; spacer['display_scale']=2.5
        spacer['render_revision']=spacer_binding['render_revision']
        text(names[i],x-20,61,2.65)
        text(descriptions[i],x-20,56,2.05,'#87a9c7')
        text('Plate 40 x 20 x 2 mm',x-20,20,2.1)
        text('Spacer 7 / 3 / 2 mm',x-20,-12,2.1)
        text('Spacer shown at 2.5x',x-20,-17,1.9,'#87a9c7')
        if i<3:
            case=REPORT['cases'][b['property_profile_ref']]
            text(f"Plate mass: {case['plate_mass_g']:.3f} g",x-20,-27,2.4)
            text(f"E: {b['physical']['youngs_modulus_pa']/1e9:g} GPa",x-20,-33,2.4)
        else:
            text('No exact visual match',x-20,-27,2.3,'#ff88d2')
            text('Bulk profile unchanged',x-20,-33,2.1)
    text('Procedural PBR previews, not measured surface scans. Finish does not establish strength or friction.',-20,-43,2.05,'#87a9c7')
    text('Existing Polari metal-steel / brushed-stripes reused. Black finish changes appearance, not this bulk model.',-20,-48,2.05,'#87a9c7')
    return scene


def physics():
    scene=setup('02 Material physics comparison',(42,17),164,(1440,1400))
    text('SAME LOAD / DIFFERENT RESPONSE',-23,86,3.7)
    text('40 N in-plane tension | 40 x 20 x 2 mm plate | 4 mm central hole',-23,79,2.1,'#87a9c7')
    palette=['#283a82','#285da0','#2081ae','#1caaad','#35bd8b','#80ca66','#c2cf4c','#efc64b','#f7983f','#e75632','#c9283f']
    mats=[material('Stress band '+str(i),c,emission=True) for i,c in enumerate(palette)]
    outline=material('Original outline','#b6cee0',emission=True)
    arrow=material('Load arrows','#f1c46d',emission=True)
    for i,(name,case) in enumerate(REPORT['cases'].items()):
        x=8+i*70; field=FIELDS[name]
        text(case['binding']['physical']['label'],x-20,69,2.8)
        ob=plate('stress-'+name,field,None,x,50,thickness=0)
        for mat in mats: ob.data.materials.append(mat)
        for poly,value in zip(ob.data.polygons,field['field']['vonMises']):
            poly.material_index=min(len(mats)-1,int(value/3.5e6*len(mats)))
        for yy in (44,50,56):
            polyline('40N distributed traction',[(x+21,yy,1),(x+28,yy,1)],arrow,.17)
            polyline('Arrow head',[(x+26,yy+1,1),(x+28,yy,1),(x+26,yy-1,1)],arrow,.17)
        polyline('Left x restraint',[(x-22,40,1),(x-22,60,1)],outline,.23)
        text('Left: ux = 0; one uy pin',x-20,35,1.9,'#87a9c7')
        last=case['plate_refinement'][-1]
        text(f"Peak von Mises: {last['peak_vm_mpa']:.3f} MPa",x-20,29,2.2)
        mat=material('Deformed '+name,'#6abfc8' if i==0 else '#b2bac8',metal=.45)
        ob=plate('deformed-'+name,field,mat,x,6,deform=5000,thickness=1.)
        # Undeformed boundary from solver connectivity, including the hole.
        edges=Counter(tuple(sorted((a,b))) for t in field['tensorField']['triangles'] for a,b in zip(t,t[1:]+t[:1]))
        pts=field['tensorField']['nodes']
        for edge,count in edges.items():
            if count==1:
                polyline('Undeformed mesh outline',[(pts[v][0]*1000-20+x,pts[v][1]*1000-10+6,2) for v in edge],outline,.07)
        text('Deformation magnified 5000x',x-20,-11,2.15,'#f1c46d')
        text(f"Right-edge extension: {last['mean_right_extension_um']:.3f} um",x-20,-17,2.1)
        text(f"Spacer shortening / 100 N: {case['spacer']['shortening_um']:.4f} um",x-20,-26,1.9)
        text(f"Free growth / +20 C / 40 mm: {case['thermal_40mm_20_to_40c']['delta_length_um']:.2f} um",x-20,-32,1.9)
    text('Common stress scale (MPa)',-23,-42,1.9)
    for i,mat in enumerate(mats):
        bpy.ops.mesh.primitive_plane_add(size=1,location=(26+i*5,-41,4)); ob=bpy.context.object
        ob.scale=(5,2,1); ob.data.materials.append(mat)
    text('0',23,-47,1.8); text('3.5',74,-47,1.8)
    text('Linear elastic / plane stress. No contact, preload, plasticity or strength certification.',-23,-54,1.85,'#87a9c7')
    text('FEM: scikit-fem 10.0.2. Refined mesh: 20,736 triangles. Outlines show undeformed geometry.',-23,-59,1.85,'#87a9c7')
    return scene


scenes=[appearance(),physics()]
for scene in scenes:
    scene['report_json']=json.dumps(REPORT,sort_keys=True)
activate(scenes[0])
bpy.ops.wm.save_as_mainfile(filepath=str(OUT/'material-comparisons.blend'))
if '--no-render' not in sys.argv:
    for scene,filename in zip(scenes,['material-finishes.png','material-physics.png']):
        activate(scene); scene.render.filepath=str(OUT/filename); bpy.ops.render.render(write_still=True)
    print('MATERIAL_EXAMPLES_RENDERED')
