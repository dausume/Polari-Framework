"""Render ONE segment job inside Blender (tested on 3.6.23; the API used also exists in 4.x).

blender -b --factory-startup -noaudio -t N --python-exit-code 1 --python blender_job.py -- JOB.json STORE OUT_DIR

Self-contained: reads only the job spec, the content-addressed meshes/assets in STORE, writes into OUT_DIR:
segment.mp4, stills/still_<frame>.png, result.json. No framework import, no database, no absolute paths in the spec,
no fonts (captions arrive as PNG assets). Rendering only: no Blender physics; every pose comes from the spec.

Engine: Workbench (flat studio light, object colours, outline, 8x AA): deterministic, no sampling noise, and a static
camera + flat background compress very well. 3-D frames whose state equals the previous frame are hard links, not
re-renders. The VSE composites the 3-D frames (left) with the overlay PNGs and encodes H.264 (MP4, yuv420p, no
B-frames, one keyframe at the segment start and every `gop` frames) so segments join without re-encoding.
"""
import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path

import bpy
import numpy as np


def srgb_to_linear(c):
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def load_stl(path):
    data = Path(path).read_bytes()
    n = int.from_bytes(data[80:84], 'little')
    rec = np.frombuffer(data, dtype=np.dtype([('n', '<f4', 3), ('v', '<f4', (3, 3)), ('a', '<u2')]), count=n, offset=84)
    flat = np.round(rec['v'].reshape(-1, 3).astype(np.float64), 4)
    verts, inv = np.unique(flat, axis=0, return_inverse=True)
    return verts.tolist(), inv.reshape(-1, 3).tolist()


def quat_mat(q):
    w, x, y, z = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def look_at(pos, tgt, up):
    f = [t - p for p, t in zip(pos, tgt)]
    n = math.sqrt(sum(c * c for c in f))
    f = [c / n for c in f]
    r = [f[1] * up[2] - f[2] * up[1], f[2] * up[0] - f[0] * up[2], f[0] * up[1] - f[1] * up[0]]
    n = math.sqrt(sum(c * c for c in r)) or 1
    r = [c / n for c in r]
    u = [r[1] * f[2] - r[2] * f[1], r[2] * f[0] - r[0] * f[2], r[0] * f[1] - r[1] * f[0]]
    from mathutils import Matrix
    return Matrix(((r[0], u[0], -f[0], pos[0]), (r[1], u[1], -f[1], pos[1]), (r[2], u[2], -f[2], pos[2]), (0, 0, 0, 1)))


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    job_path, store, out = Path(a[0]), Path(a[1]), Path(a[2])
    job = json.loads(job_path.read_text())
    if job.get('schema') != 'assembly-render-job/1':
        raise SystemExit('not a render job')
    if tuple(bpy.app.version[:2]) < tuple(job['blender_min']):
        raise SystemExit('Blender %s is older than the job needs (%s)' % (bpy.app.version_string, job['blender_min']))
    out.mkdir(parents=True, exist_ok=True)
    (out / 'stills').mkdir(exist_ok=True)
    W, H = job['size']
    VW, VH = job['view']
    fps = job['fps']
    t_start = time.time()
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    ed = bpy.context.scene          # the context scene: render(scene=...) takes the frame from it
    ed.name = 'edit'
    view = bpy.data.scenes.new('view')
    frames = job.get('frames') or []
    frame_dir = out / 'frames'
    render3d = 0.0
    if frames:
        frame_dir.mkdir(exist_ok=True)
        rs = job['render']
        view.render.engine = 'BLENDER_WORKBENCH'
        view.render.resolution_x, view.render.resolution_y, view.render.resolution_percentage = VW, VH, 100
        view.render.film_transparent = False
        view.display.render_aa = rs['aa']
        sh = view.display.shading
        sh.light, sh.color_type = 'STUDIO', 'OBJECT'
        sh.show_object_outline = rs['outline']
        sh.object_outline_color = srgb_to_linear(rs['outline_color'])
        sh.show_cavity, sh.show_shadows, sh.show_specular_highlight = False, False, False
        view.view_settings.view_transform, view.view_settings.look = 'Standard', 'None'
        view.view_settings.exposure, view.view_settings.gamma = 0.0, 1.0
        if view.world is None:
            view.world = bpy.data.worlds.new('bg')
        view.world.color = srgb_to_linear(rs['background'])
        view.render.image_settings.file_format = 'PNG'
        view.render.image_settings.color_mode = 'RGB'
        view.render.image_settings.compression = 0
        meshes = {}
        for key, digest in job['meshes'].items():
            p = store / 'meshes' / (digest + '.stl')
            if sha(p) != digest:
                raise SystemExit('mesh hash mismatch ' + key)
            v, f = load_stl(p)
            me = bpy.data.meshes.new(key)
            me.from_pydata(v, [], f)
            me.update()
            meshes[key] = me
        objs = []
        for bid, mkey in job['bodies']:
            o = bpy.data.objects.new(bid, meshes[mkey])       # shared mesh datablock = instancing
            o.rotation_mode = 'QUATERNION'
            view.collection.objects.link(o)
            o.hide_render = True
            objs.append(o)
        gr = job.get('ground')
        if gr:
            # bench / floor plane: one matte quad; Workbench shadows give a soft contact shadow under the work
            gm = bpy.data.meshes.new('ground')
            (x0, y0), (x1, y1), z = gr['lo'], gr['hi'], gr['z']
            gm.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
            gm.update()
            go = bpy.data.objects.new('ground', gm)
            go.color = srgb_to_linear(gr['color']) + [1.0]
            view.collection.objects.link(go)
            sh.show_shadows = True
            sh.shadow_intensity = 0.35
            view.display.light_direction = (0.25, 0.35, 0.9)
            view.display.shadow_shift = 0.1
            view.display.shadow_focus = 0.6
        pal = [srgb_to_linear(c) + [1.0] for c in job['palette']]
        cd = bpy.data.cameras.new('cam')
        cd.lens, cd.sensor_width, cd.sensor_fit = rs['lens_mm'], rs['sensor_mm'], 'HORIZONTAL'
        cd.clip_start, cd.clip_end = rs['clip'][0], rs['clip'][1]
        cam = bpy.data.objects.new('cam', cd)
        view.collection.objects.link(cam)
        view.camera = cam
        up = job.get('up') or [0, 0, 1]
        t0 = time.time()
        prev = None
        for i, fr in enumerate(frames):
            dst = frame_dir / ('f_%05d.png' % i)
            if fr.get('same') and prev is not None:
                if dst.exists():
                    dst.unlink()
                os.link(prev, dst)
                continue
            if 'c' in fr:
                c = fr['c']
                cam.matrix_world = look_at(c[0:3], c[3:6], up)
            for e in fr.get('s', []):
                if e[0] == 'g':
                    # bench plane shown / hidden (hidden only for a view from under the bench, named on the card)
                    if gr:
                        go.hide_render = not e[1]
                    continue
                o = objs[e[0]]
                o.hide_render = not e[1]
                if e[1]:
                    o.location = e[2:5]
                    o.rotation_quaternion = e[5:9]
                    o.color = pal[e[9]]
            view.render.filepath = str(dst)
            bpy.ops.render.render(write_still=True, scene=view.name)
            prev = dst
        render3d = time.time() - t0
    # ---------------- composite + encode in the sequencer
    ed.render.resolution_x, ed.render.resolution_y, ed.render.resolution_percentage = W, H, 100
    ed.render.fps, ed.render.fps_base = fps, 1.0
    ed.frame_start, ed.frame_end = 1, job['n_frames']
    ed.view_settings.view_transform, ed.view_settings.look = 'Standard', 'None'
    ed.sequence_editor_create()
    seqs = ed.sequence_editor.sequences
    if frames:
        names = ['f_%05d.png' % i for i in range(len(frames))]
        st = seqs.new_image('view', str(frame_dir / names[0]), 1, 1, fit_method='ORIGINAL')
        for nm in names[1:]:
            st.elements.append(nm)
        st.transform.offset_x = -(W - VW) / 2.0
    for k, ov in enumerate(job.get('overlays') or []):
        p = store / 'assets' / (ov['png'] + '.png')
        if sha(p) != ov['png']:
            raise SystemExit('asset hash mismatch')
        s = seqs.new_image('ov%d' % k, str(p), 2 + (k % 2), ov['f0'] + 1, fit_method='ORIGINAL')
        s.frame_final_duration = ov['f1'] - ov['f0']
        s.blend_type = 'ALPHA_OVER'
    t1 = time.time()
    ed.render.image_settings.file_format = 'PNG'
    ed.render.image_settings.color_mode = 'RGB'
    stills = {}
    for f in job.get('stills') or []:
        ed.frame_set(f + 1)
        p = out / 'stills' / ('still_%05d.png' % f)
        ed.render.filepath = str(p)
        bpy.ops.render.render(write_still=True, scene=ed.name)
        stills['stills/' + p.name] = p
    enc = job['encode']
    ed.render.image_settings.file_format = 'FFMPEG'
    ff = ed.render.ffmpeg
    ff.format, ff.codec = 'MPEG4', 'H264'
    ff.constant_rate_factor, ff.ffmpeg_preset = enc['crf'], enc['preset']
    ff.gopsize = enc['gop']
    ff.use_max_b_frames, ff.max_b_frames = True, 0
    ff.audio_codec = 'NONE'
    ed.render.use_file_extension = False
    ed.render.threads_mode = 'FIXED'
    ed.render.threads = int(enc.get('threads') or 1)
    mp4 = out / 'segment.mp4'
    if mp4.exists():
        mp4.unlink()
    ed.render.filepath = str(mp4)
    bpy.ops.render.render(animation=True, scene=ed.name)
    encode = time.time() - t1
    # determinism across hosts: the muxer writes the encoding wall-clock date into the '\xa9day' tag; overwrite it
    # in place (same length) so the same job gives the same bytes anywhere (the H.264 payload already is identical)
    import re
    data = bytearray(mp4.read_bytes())
    k = data.rfind(b'\xa9day')
    if k >= 0:
        m = re.compile(rb'\d{4}/\d\d/\d\d \d\d:\d\d:\d\d').search(bytes(data), k, k + 64)
        if m:
            data[m.start():m.end()] = b'2000/01/01 00:00:00'
            mp4.write_bytes(bytes(data))
    files = {'segment.mp4': mp4}
    files.update(stills)
    unique = sum(1 for fr in frames if not fr.get('same'))
    res = dict(schema='assembly-render-result/1', job_sha256=sha(job_path), n_frames=job['n_frames'],
               blender=bpy.app.version_string, rendered_3d_frames=unique,
               files={k: dict(sha256=sha(p), bytes=p.stat().st_size) for k, p in files.items()},
               timings=dict(render3d_s=round(render3d, 3), encode_s=round(encode, 3), total_s=round(time.time() - t_start, 3)))
    if not job.get('keep_frames') and frame_dir.exists():
        for p in frame_dir.iterdir():
            p.unlink()
        frame_dir.rmdir()
    (out / 'result.json').write_text(json.dumps(res, indent=1, sort_keys=True))
    print('ASSEMBLY_RENDER_JOB_DONE', res['job_sha256'][:12], flush=True)


main()
