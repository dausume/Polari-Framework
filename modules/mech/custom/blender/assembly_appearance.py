"""Apply explicit visual materials without changing geometry, animation or physics.
Blender 3.6: --python assembly_appearance.py -- PACKAGE [OUTPUT_BLEND]
Edit appearance/materials.json then rerun to change printed-part colors.
"""
import bpy, json, hashlib, sys
from pathlib import Path
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
try:
    from rendering_materials import validate_rendering_links
except ImportError:
    sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
    from mech.custom.rendering_materials import validate_rendering_links

def linear(c):
    return c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4

def apply(package,quality="source"):
    p=Path(package);config_path=p/'appearance/materials.json'
    config=json.loads(config_path.read_text())
    if hashlib.sha256((p/'bindings/occurrences.json').read_bytes()).hexdigest()!=config['source_bindings_sha256']:
        raise ValueError('appearance bindings belong to a different source revision')
    catalog=json.loads((p/config['physical_catalog_ref']).read_text())['materials']
    validate_rendering_links(config,catalog)
    assignments=config['assignments'];materials={} 
    for ref,spec in config['materials'].items():
        color=spec['base_color_srgb']
        if len(color)!=4 or any(not 0<=x<=1 for x in color):raise ValueError('invalid RGBA '+ref)
        for k in ('metallic','roughness','transmission'):
            if not 0<=spec[k]<=1:raise ValueError('invalid '+k+' '+ref)
        m=bpy.data.materials.get('Assembly appearance / '+ref) or bpy.data.materials.new('Assembly appearance / '+ref)
        m.use_nodes=True;m.diffuse_color=tuple(linear(c) for c in color[:3])+(color[3],)
        bsdf=m.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value=m.diffuse_color
        for k,name in [('metallic','Metallic'),('roughness','Roughness'),('transmission','Transmission'),('ior','IOR')]:bsdf.inputs[name].default_value=spec[k]
        bsdf.inputs['Alpha'].default_value=color[3]
        m.blend_method='BLEND' if color[3]<1 else 'OPAQUE'
        m.use_screen_refraction=color[3]<1;m.show_transparent_back=False
        m.shadow_method='NONE' if color[3]<1 else 'OPAQUE'
        if quality in ('low','balanced') and ref=='glass':
            bsdf.inputs['Transmission'].default_value=0;bsdf.inputs['Alpha'].default_value=.12
            m.blend_method='BLEND';m.shadow_method='NONE';m.use_screen_refraction=False
            m['optical_mode']='cheap-transparent-preview'
        m['appearance_ref']=ref;m['physical_material_verified']=False
        m['material_option_ref']=spec.get('material_option_ref') or '';m['formulation_ref']=spec.get('formulation_ref') or '';m['color_origin']=spec['color_origin']
        materials[ref]=m
    objects=[o for o in bpy.data.objects if o.get('instance_ref')]
    missing={o['instance_ref'] for o in objects}-assignments.keys()
    if missing:raise ValueError('missing appearance assignments: '+str(missing))
    seen=set();meshes=set()
    for o in objects:
        ref=o['instance_ref'];a=assignments[ref];m=materials[a['appearance_ref']]
        if o.data.as_pointer() not in meshes:
            o.data.materials.clear();o.data.materials.append(m);meshes.add(o.data.as_pointer())
        o['appearance_ref']=a['appearance_ref'];o['appearance_basis']=a['basis']
        o['material_option_ref']=config['physical_assignments'][ref]['material_option_ref'] or ''
        o['material_assignment_status']=config['physical_assignments'][ref]['status'];seen.add(ref)
    for s in bpy.data.scenes:
        s.render.engine='CYCLES';s.cycles.samples=64;s.cycles.preview_samples=8;s.cycles.use_denoising=True;s.cycles.device='CPU'
        s.eevee.use_gtao=True;s.eevee.gtao_distance=.025
        s.eevee.use_ssr=False;s.eevee.use_ssr_refraction=False;s.eevee.taa_render_samples=32
        s.view_settings.view_transform='Filmic';s.view_settings.look='Medium High Contrast';s.view_settings.exposure=0
        s.world.use_nodes=True;s.world.node_tree.nodes['Background'].inputs[0].default_value=(.12,.15,.19,1)
        s.world.node_tree.nodes['Background'].inputs[1].default_value=.5
        for name,position,power,size in [('Key',(.5,-.7,1.1),35,1),('Fill',(-.6,-.2,.5),20,.8),('Rim',(.2,.6,.8),40,.7)]:
            object_name='Appearance '+name+' / '+s.name
            light=bpy.data.objects.get(object_name)
            if light is None:
                data=bpy.data.lights.new(object_name,'AREA');light=bpy.data.objects.new(object_name,data);s.collection.objects.link(light)
            light.data.energy=power;light.data.shape='DISK';light.data.size=size;light.location=position
            light.rotation_euler=(Vector((0,0,.15))-light.location).to_track_quat('-Z','Y').to_euler()
        s['appearance_definition_sha256']=hashlib.sha256(config_path.read_bytes()).hexdigest()
        s['appearance_is_physical_validation']=False
        if quality in ('low','balanced'):
            s.render.engine='BLENDER_EEVEE';s.eevee.use_gtao=False;s.eevee.taa_render_samples=8
            s.render.resolution_percentage=50
            for light in s.objects:
                if light.type=='LIGHT':light.data.use_shadow=False
    # Captions need to remain legible under material-aware rendering.
    for o in bpy.data.objects:
        if o.type=='FONT':
            for m in o.data.materials:
                m.use_nodes=True;bsdf=m.node_tree.nodes.get('Principled BSDF')
                bsdf.inputs['Emission'].default_value=(.75,.82,.9,1);bsdf.inputs['Emission Strength'].default_value=.8
                if quality in ('low','balanced'):
                    emission=m.node_tree.nodes.new('ShaderNodeEmission');emission.inputs['Color'].default_value=(.8,.85,.9,1);emission.inputs['Strength'].default_value=1
                    output=m.node_tree.nodes.get('Material Output');m.node_tree.links.new(emission.outputs[0],output.inputs['Surface'])
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type=='VIEW_3D':
                area.spaces.active.shading.type='MATERIAL' if quality in ('low','balanced') else 'RENDERED'
                area.spaces.active.shading.use_scene_world=False
                area.spaces.active.shading.use_scene_lights=False
    text=bpy.data.texts.get('appearance/materials.json') or bpy.data.texts.new('appearance/materials.json');text.clear();text.write(config_path.read_text())
    return {'assigned_unique_units':len(seen),'assigned_objects':len(objects),'assigned_meshes':len(meshes),'source_bindings_sha256':config['source_bindings_sha256'],'appearance_sha256':hashlib.sha256(config_path.read_bytes()).hexdigest(),'physical_validation':False}

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:];p=Path(args[0]).resolve()
    result=apply(p)
    whole=bpy.data.scenes['00 Continuous assembly tree'];bpy.context.window.scene=whole
    whole.frame_set(0);bpy.context.view_layer.update();whole.frame_set(whole.frame_end);bpy.context.view_layer.update()
    output=Path(args[1]) if len(args)>1 else p/'demos/assembly-tree-materials.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(output))
    (p/'appearance/APPLIED.json').write_text(json.dumps(result,indent=2)+'\n')
    whole.render.filepath=str(p/'appearance/full-materials.png');bpy.ops.render.render(write_still=True)
    print('APPEARANCE_READY',json.dumps(result))
