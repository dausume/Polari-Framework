"""Presentation helpers; curves and labels carry no physical qualification."""
import json
import bpy
from contracts import read,sha,verified
from display_labels import label

def caption(scene,body,scale):
    text=label(scene,body,scale)
    data=bpy.data.curves.new('Caption background','CURVE');data.dimensions='2D';data.fill_mode='BOTH'
    spline=data.splines.new('POLY');spline.points.add(3)
    for point,xy in zip(spline.points,[(-.46,-.372),(.47,-.372),(.47,-.295),(-.46,-.295)]):point.co=(xy[0]*scale,xy[1]*scale,0,1)
    spline.use_cyclic_u=True
    obj=bpy.data.objects.new('Caption background',data);scene.collection.objects.link(obj);obj.parent=scene.camera;obj.location=(0,0,-.02001)
    mat=bpy.data.materials.new('Caption background');mat.use_nodes=True;nodes=mat.node_tree.nodes;nodes.clear()
    emission=nodes.new('ShaderNodeEmission');emission.inputs['Color'].default_value=(.008,.012,.02,1)
    output=nodes.new('ShaderNodeOutputMaterial');mat.node_tree.links.new(emission.outputs[0],output.inputs['Surface']);obj.data.materials.append(mat)
    return text

def frozen_inventory(root):
    folders=['econ-canonical123','econ-canonical131','econ-frame-staging','econ-drive-half-planning','econ-H12-review']
    result={}
    for name in folders:
        folder=root/name;files=read(folder/'ARTIFACTS.json')['files'];result[name]={'ARTIFACTS.json':sha(folder/'ARTIFACTS.json')}
        for path,record in files.items():
            pin=record['sha256'] if isinstance(record,dict) else record
            verified(folder,path,pin);result[name][path]=pin
    return result

def write(path,data):path.write_text(json.dumps(data,indent=2)+'\n')

def manifest(folder,names):
    write(folder/'ARTIFACTS.json',{'files':{name:{'sha256':sha(folder/name),'bytes':(folder/name).stat().st_size} for name in names}})
