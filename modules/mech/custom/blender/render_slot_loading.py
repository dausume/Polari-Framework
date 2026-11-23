"""Render only a reopened scene whose float32 display envelope was checked."""
import argparse,sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from display_bound import validate_display_files


def main():
    p=argparse.ArgumentParser();p.add_argument('root',type=Path);p.add_argument('out',type=Path);p.add_argument('--video',action='store_true');p.add_argument('--closeup',action='store_true');p.add_argument('--frame',type=int,default=29)
    args=p.parse_args(sys.argv[sys.argv.index('--')+1:]);root=args.root;out=args.out;blend=out/'square-slot-loading.blend'
    validate_display_files(root,out)
    if not 1<=args.frame<=144:raise ValueError('Frame outside checked range')
    bpy.ops.wm.open_mainfile(filepath=str(blend));scene=bpy.context.scene;scene.frame_set(args.frame)
    if args.video:
        if args.closeup:raise ValueError('Use unchanged overview camera for movie')
        scene.render.resolution_x=960;scene.render.resolution_y=720;scene.cycles.samples=4;scene.cycles.use_denoising=False
        scene.render.image_settings.file_format='FFMPEG';scene.render.ffmpeg.format='MPEG4';scene.render.ffmpeg.codec='H264';scene.render.filepath=str(out/'square-slot-loading.mp4');bpy.ops.render.render(animation=True)
    else:
        if args.closeup:
            target=bpy.data.objects['Slot study nut'].evaluated_get(bpy.context.evaluated_depsgraph_get()).location.copy()
            camera=scene.camera;camera.location=target+Vector((.025,-.04,.025));camera.rotation_euler=(target-camera.location).to_track_quat('-Z','Y').to_euler();camera.data.ortho_scale=.035
            # Caption objects inherit camera; scale the layout along with the view.
            for obj in scene.objects:
                if obj.type=='FONT' and obj.parent==camera:
                    obj.location.x*=.035/.25;obj.location.y*=.035/.25;obj.data.size*=.035/.25
        scene.cycles.use_denoising=True;scene.render.filepath=str(out/('loading-entry-closeup.png' if args.closeup else 'loading-overview.png'));bpy.ops.render.render(write_still=True)
    print('SLOT_RENDER_PASS',flush=True)
if __name__=='__main__':main()
