"""Camera-facing scope labels that travel with inspectable native scenes."""
import bpy

def label(scene,body,scale):
    data=bpy.data.curves.new('Display scope','FONT');data.body=body;data.size=scale*.014
    obj=bpy.data.objects.new('Display scope label',data);scene.collection.objects.link(obj)
    obj.parent=scene.camera;obj.location=(-scale*.45,-scale*.31,-.02)
    mat=bpy.data.materials.new('Scope label emission');mat.use_nodes=True
    nodes=mat.node_tree.nodes;nodes.clear();surface=nodes.new('ShaderNodeEmission');surface.inputs['Color'].default_value=(.85,.9,1,1)
    output=nodes.new('ShaderNodeOutputMaterial');mat.node_tree.links.new(surface.outputs[0],output.inputs['Surface']);data.materials.append(mat)
    return obj
