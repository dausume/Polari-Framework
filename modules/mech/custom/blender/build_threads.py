"""Show true FreeCAD thread meshes alongside canonical MathShapes boundaries."""
import argparse
import json
import math
from pathlib import Path
import sys
import bpy

sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.path.insert(0,str(Path(__file__).resolve().parents[4]/'modules'))
from contracts import read,sha,verified,bounds_check,geometry_digest
from build_scenes import setup,material,text,finish_view,mesh_bounds
from mech.custom.threads.metric_basic import boundary_radius_mm


def boundary_mesh(spec,segments=96,levels=96):
    vertices=[];faces=[]
    for j in range(levels+1):
        z=spec['length_mm']*j/levels
        for i in range(segments):
            angle=2*math.pi*i/segments;r=boundary_radius_mm(spec,angle,z)
            vertices.append((r*math.cos(angle)*.001,r*math.sin(angle)*.001,z*.001))
    for j in range(levels):
        for i in range(segments):
            a=j*segments+i;b=j*segments+(i+1)%segments
            faces.append((a,b,b+segments,a+segments))
    faces.append(tuple(reversed(range(segments))))
    faces.append(tuple(levels*segments+i for i in range(segments)))
    return vertices,faces


def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);p.add_argument('--render',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=args.root;out=args.out;out.mkdir(parents=True,exist_ok=True)
    manifest=read(root/'fasteners/MANIFEST.json')
    report=read(verified(root/'fasteners','REPORT.json',manifest['files']['REPORT.json']['sha256']))
    if report['units']!='mm':raise ValueError('Hardware units must be mm')
    scene=setup('FreeCAD and MathShapes thread references',.065,(0,0,-.002),(.035,-.07,.045))
    steel=material('Machined hardware cosmetic finish',(.25,.32,.39),.8,.3)
    gold=material('Basic math reference - not manufacturing fit',(.7,.32,.07),.6,.35)
    records=[]
    for name,x in [('iso7380-1-M3x12',-.022),('iso7380-1-M3x10',-.010),('iso4032-M3',.002)]:
        file=name+'.stl';path=verified(root/'fasteners',file,manifest['files'][file]['sha256'])
        if bpy.app.version>=(4,0,0):bpy.ops.wm.stl_import(filepath=str(path))
        else:bpy.ops.import_mesh.stl(filepath=str(path))
        obj=bpy.context.object;obj.name=name
        for v in obj.data.vertices:v.co*=.001
        obj.data.update();obj.location.x=x;obj.data.materials.append(steel)
        error=bounds_check(mesh_bounds(obj),report['items'][name]['bounds_mm'])
        obj['PolariRow']='MechPartVariant:'+name;obj['source_mesh_sha256']=manifest['files'][file]['sha256']
        obj['source_report_sha256']=manifest['files']['REPORT.json']['sha256'];obj['geometry_kind']='FreeCAD manufactured-profile reference'
        obj['geometry_digest']=geometry_digest([tuple(v.co) for v in obj.data.vertices],[tuple(p.vertices) for p in obj.data.polygons])
        obj['bounds_error_mm']=error
        records.append(dict(name=name,geometry_digest=obj['geometry_digest'],bound_error_mm=error,mesh_sha256=obj['source_mesh_sha256']))
        text(name.replace('iso7380-1-','').replace('iso4032-','nut '),(x-.003,-.008,-.014),.0017)
    for hand,x in [('rh',.014),('lh',.023)]:
        path=root/'threads/examples'/('m3-external-'+hand+'-basic.json');bundle=read(path)
        if bundle['shape_units']!='cm' or bundle['mm_per_shape_unit']!=10:raise ValueError('MathShapes unit mismatch')
        spec=bundle['spec'];verts,faces=boundary_mesh(spec)
        data=bpy.data.meshes.new('basic-'+hand);data.from_pydata(verts,[],faces);data.update()
        obj=bpy.data.objects.new('MathShapes M3 '+hand.upper(),data);scene.collection.objects.link(obj)
        obj.location=(x,0,0);obj.data.materials.append(gold)
        obj['MathShapes_field_ref']=bundle['field_ref'];obj['shape_rows_json']=json.dumps(bundle['rows'],sort_keys=True)
        obj['spec_json']=json.dumps(spec,sort_keys=True);obj['source_bundle_sha256']=sha(path)
        obj['geometry_kind']='sampled basic 60deg flat reference; no fit allowance'
        obj['geometry_digest']=geometry_digest(verts,faces)
        records.append(dict(name=obj.name,geometry_digest=obj['geometry_digest'],source_bundle_sha256=sha(path)))
        text('M3 '+hand.upper(),(x-.003,-.008,-.014),.0014)
    scene['scope']='Separate manufactured FreeCAD and basic mathematical profiles; not interchangeable fit geometry'
    text('ACTUAL THREADS / SHARED MATH',(-.025,0,.013),.0023,rotation=(math.pi/2,0,0))
    text('FreeCAD references                 MathShapes basic fields',(-.025,0,.009),.0013,rotation=(math.pi/2,0,0))
    finish_view(scene)
    if args.render:
        scene.render.filepath=str(out/'thread-references.png');bpy.ops.render.render(write_still=True)
    path=out/'thread-references.blend';bpy.ops.wm.save_as_mainfile(filepath=str(path))
    (out/'THREADS-BUILD.json').write_text(json.dumps(dict(blender_version=bpy.app.version_string,
        script_sha256=sha(__file__),objects=records,blend_sha256=sha(path),physical_fit_verified=False),indent=2)+'\n')
    print('THREAD_BUILD_PASS',path,flush=True)


if __name__=='__main__':main()
