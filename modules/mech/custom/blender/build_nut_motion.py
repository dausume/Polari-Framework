"""Sample-supported WB screw/nut motion; continuous contact remains unverified."""
import sys,json,math,argparse
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from contracts import read,sha,verified
from build_scenes import setup,material,finish_view

def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);p.add_argument('--render',action='store_true')
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=args.root;out=args.out
    report=read(root/'econ-nut-phase/REPORT.json');manifest=read(root/'fasteners/MANIFEST.json')
    if report['best_sample']['overlap_mm3']>1e-6 or any(r['overlap_mm3']>1e-6 for r in report['helical_sign_probes'] if r['travel_sign']==1):raise ValueError('No supported sample path')
    for name,digest in report['source_hashes'].items():verified(root/'fasteners',name,digest)
    scene=setup('M3 nut engagement - sampled fit',.024,(0,0,-.005),(.025,-.04,.020))
    steel=material('Cosmetic brushed steel',(.3,.39,.46),.8,.3);gold=material('Nut inspection brass color',(.63,.35,.09),.75,.3)
    objects=[]
    for name,mat in [('iso7380-1-M3x12',steel),('iso4032-M3',gold)]:
        path=verified(root/'fasteners',name+'.stl',manifest['files'][name+'.stl']['sha256'])
        bpy.ops.import_mesh.stl(filepath=str(path));obj=bpy.context.object;obj.name=name
        for v in obj.data.vertices:v.co*=.001
        obj.data.update();obj.data.materials.append(mat);obj['PolariRow']='MechPartVariant:'+name;objects.append(obj)
    screw,nut=objects;nut.location.z=-.008
    for frame in range(1,97):
        angle=180*(frame-1)/95;screw.rotation_euler.z=math.radians(report['best_sample']['phase_degrees']+angle)
        screw.location.z=.001*.5*angle/360
        screw.keyframe_insert(data_path='location',frame=frame);screw.keyframe_insert(data_path='rotation_euler',frame=frame)
    for fc in screw.animation_data.action.fcurves:
        for k in fc.keyframe_points:k.interpolation='LINEAR'
    scene.frame_end=96;scene.render.fps=24;scene.frame_set(48)
    scene['evidence_sha256']=sha(root/'econ-nut-phase/REPORT.json');scene['scope']='Continuous prescribed interpolation; BRep checked only at discrete phase samples. No force/preload model.'
    finish_view(scene);bpy.ops.wm.save_as_mainfile(filepath=str(out/'nut-engagement-sampled.blend'))
    if args.render:
        scene.render.filepath=str(out/'nut-engagement-sampled.png');bpy.ops.render.render(write_still=True)
    print('NUT_MOTION_BUILD_PASS',flush=True)
if __name__=='__main__':main()
