"""Render ONE segment of a motor field video inside Blender (arc mfv, mfv-9).

blender -b --factory-startup -noaudio -t N --python-exit-code 1 --python axf_field_video_bpy.py -- JOB.json STORE OUT

The same contract as the assembly segment job (mech/custom/animation/blender_job.py), so the batch machinery
(mech.custom.animation.executor: run_jobs, verify, retries, reuse, and a cluster executor later) runs it unchanged:
reads only the job spec and the content-addressed assets it names in STORE/assets, writes OUT/segment.mp4 (H.264,
encoded by Blender), OUT/result.json (job_sha256, file hashes, timings). No framework import, no database, no
absolute paths in the spec.

A segment is a frame range of one SHOT: one field layer seen by a camera orbiting the excited tooth (eased), the
window facing the tooth cut at r_mean, the rest of the motor whole. A VIEW-GRID shot (shot.mode 'view-grid') is one
full ring instead: frame i = azimuth az_from + i x az_step at a fixed elevation, linear, with the cut window rebuilt
to face the camera at every view, so a player can map a drag angle to a frame. Quality comes from the job: engine (Workbench /
EEVEE / Cycles), samples, resolution, texture texel (set when the assets were made). The field sheet is EMISSIVE so
the colour map reads true under any lighting; parts get steel / copper materials. The overlay (title, colour bar,
labels) is a full-frame PNG composited in the sequencer, as the assembly job does.
"""
import hashlib
import json
import math
import os
import shutil
import sys
import time
from pathlib import Path

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import axf_field_scene_bpy as S  # noqa: E402


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def materials(eng):
    """steel / copper / rotor materials on the part objects; emissive field sheet; dark flux lines"""
    for o in bpy.context.scene.objects:
        if o.type != 'MESH' or not o.active_material:
            continue
        m = o.active_material
        nt = m.node_tree
        bsdf = nt.nodes.get('Principled BSDF')
        kind = o.get('part_kind')
        if kind in ('stator', 'rotor'):
            c = (0.36, 0.38, 0.41) if kind == 'stator' else (0.42, 0.37, 0.28)
            bsdf.inputs['Base Color'].default_value = (*c, 1.0)
            bsdf.inputs['Metallic'].default_value = 0.6
            bsdf.inputs['Roughness'].default_value = 0.38
        elif kind == 'coil':
            bsdf.inputs['Base Color'].default_value = (0.80, 0.42, 0.22, 1.0)
            bsdf.inputs['Metallic'].default_value = 1.0
            bsdf.inputs['Roughness'].default_value = 0.30
        elif o.name.startswith('field-') or o.name.startswith('arrows-'):
            # the colour map must read true: emission = the texture (or vertex colour), no lit base colour
            src = next((n for n in nt.nodes if n.type in ('TEX_IMAGE', 'VERTEX_COLOR')), None)
            for ln in list(bsdf.inputs['Base Color'].links):     # a linked input ignores its default value
                nt.links.remove(ln)
            bsdf.inputs['Base Color'].default_value = (0.0, 0.0, 0.0, 1.0)
            if src is not None:
                nt.links.new(src.outputs['Color'], bsdf.inputs['Emission'])
            bsdf.inputs['Emission Strength'].default_value = 1.0
            bsdf.inputs['Roughness'].default_value = 1.0
            bsdf.inputs['Specular'].default_value = 0.0
        elif o.name.startswith('flux-'):
            bsdf.inputs['Base Color'].default_value = (0.01, 0.01, 0.01, 1.0)
            bsdf.inputs['Roughness'].default_value = 0.9


def lights_and_world(scene, eng, samples):
    world = bpy.data.worlds.new('w')
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (0.92, 0.93, 0.95, 1.0)
    bg.inputs['Strength'].default_value = 0.3
    R = S.sc['ring']['r_outer_m']
    for name, loc, energy, size in (('key', (3 * R, -4 * R, 5 * R), 0.6, 6 * R),
                                    ('fill', (-5 * R, -2 * R, 2 * R), 0.4, 8 * R),
                                    ('rim', (0.0, 5 * R, 4 * R), 0.8, 6 * R)):
        ld = bpy.data.lights.new(name, 'AREA')
        # scale-free: watts ~ irradiance x 4 pi d^2, so `energy` is roughly W/m^2 at the motor (~1-3 = soft studio)
        d2 = loc[0] ** 2 + loc[1] ** 2 + loc[2] ** 2
        ld.energy = energy * 4 * math.pi * d2
        ld.size = size
        lo = bpy.data.objects.new(name, ld)
        scene.collection.objects.link(lo)
        lo.location = loc
        tgt = bpy.data.objects.new(name + '-t', None)
        scene.collection.objects.link(tgt)
        c = lo.constraints.new('TRACK_TO')
        c.target, c.track_axis, c.up_axis = tgt, 'TRACK_NEGATIVE_Z', 'UP_Y'
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    if eng == 'BLENDER_EEVEE':
        e = scene.eevee
        e.taa_render_samples = int(samples)
        e.use_gtao = True
        e.gtao_distance = 0.4 * R
        e.use_soft_shadows = True
        e.shadow_cube_size = '2048'
        e.shadow_cascade_size = '2048'
    elif eng == 'CYCLES':
        scene.cycles.device = 'CPU'
        scene.cycles.samples = int(samples)
        scene.cycles.use_denoising = True
        scene.cycles.max_bounces = 6


def orbit(cam, frame, n_total, az0, az1, el, dist):
    """eased orbit: azimuth az0 -> az1 over the whole shot (smoothstep), looking at the motor centre"""
    t = frame / max(n_total - 1, 1)
    t = t * t * (3 - 2 * t)
    az = az0 + (az1 - az0) * t
    cam.location = (dist * math.cos(el) * math.cos(az), dist * math.cos(el) * math.sin(az), dist * math.sin(el))


def main():
    a = sys.argv[sys.argv.index('--') + 1:]
    job_path, store, out = Path(a[0]), Path(a[1]), Path(a[2])
    job = json.loads(job_path.read_text())
    if job.get('schema') != 'motor-field-video-job/1':
        raise SystemExit('not a motor field video job')
    if tuple(bpy.app.version[:2]) < tuple(job['blender_min']):
        raise SystemExit('Blender %s is older than the job needs (%s)' % (bpy.app.version_string, job['blender_min']))
    t_start = time.time()
    out.mkdir(parents=True, exist_ok=True)
    work = out / '_scene'
    work.mkdir(exist_ok=True)
    for name, h in job['assets'].items():        # content-addressed assets -> their working names
        src = store / 'assets' / h
        if sha(src) != h:
            raise SystemExit('asset %s does not match its hash' % name)
        shutil.copyfile(src, work / name)
    S.init(str(work / 'scene.json'), str(out), stills=False, window_w_deg=job['shot']['window_deg'])
    shot = job['shot']
    W, H = job['size']
    f0, f1 = job['frames']
    eng, fps = job['engine'], job['fps']
    # ---- 3-D frames
    S.clear()
    scene = bpy.context.scene
    spin = shot['layer'] == 'spinup'
    machine_view = shot['layer'] in ('materials', 'labelled', 'spinup') or shot.get('electric_3d')
    R = S.sc['ring']['r_outer_m']

    def build(window_c):
        """what this shot shows for a camera facing window_c; tagged 'dyn' so a camera change can rebuild it"""
        before = set(bpy.data.objects)
        S.WINDOW_C = math.atan2(math.sin(window_c), math.cos(window_c))   # (-pi, pi]: what the cut code expects
        if machine_view:
            S.machine_objects(explode=shot.get('explode_m', 0.0),
                              electric=shot['layer'] if shot.get('electric_3d') else None, chevrons_all=spin)
        else:
            S.part_objects('window')
            if shot['layer'] == 'arrows_B':
                S.sheet_object(next(x for x in S.sc['layers'] if x['id'] == 'regions'), window=True)
                S.arrow_object()
            else:
                S.sheet_object(next(x for x in S.sc['layers'] if x['id'] == shot['layer']), window=True)
            if shot.get('flux_lines'):
                S.flux_ribbons(window=True)
        new = [o for o in bpy.data.objects if o not in before]
        for o in new:
            o['dyn'] = 1
        if eng != 'BLENDER_WORKBENCH':
            materials(eng)
        return new

    def clear_dyn(tag='dyn'):
        for o in [o for o in bpy.data.objects if o.get(tag)]:
            me = o.data
            bpy.data.objects.remove(o, do_unlink=True)
            if me is not None and getattr(me, 'users', 1) == 0:
                if isinstance(me, bpy.types.Mesh):
                    bpy.data.meshes.remove(me)
                elif isinstance(me, bpy.types.Curve):
                    bpy.data.curves.remove(me)
        for m in [m for m in bpy.data.materials if m.users == 0]:
            bpy.data.materials.remove(m)

    def labels(cam):
        if shot['layer'] != 'labelled':
            return
        clear_dyn('lab')
        mc = S.sc['machine']
        _, anchors = None, {}
        ex = shot.get('explode_m', 0.0)
        # anchors on the side facing this camera
        az = math.atan2(cam.location.y, cam.location.x)
        def near(th):
            return abs(math.atan2(math.sin(th - az), math.cos(th - az)))
        teeth = sorted(mc['teeth'], key=lambda t_: near(t_['theta_c']))
        ri, ro = mc['r_inner_m'], mc['r_outer_m']
        co = mc['coil']
        rc = ro + co['clearance_m'] + co['width_m'] / 2
        parts = S.sc['parts']
        zr = next(p for p in parts if p['kind'] == 'rotor')
        zb_up = next(p for p in parts if p['name'] == 'stator-back-disc-upper')
        zb_lo = next(p for p in parts if p['name'] == 'stator-back-disc-lower')
        tu = next(p for p in parts if p['name'].startswith('stator-tooth-upper'))
        cl = next((p for p in parts if p['kind'] == 'coil' and p['name'].endswith('lower')), tu)
        cu = next((p for p in parts if p['kind'] == 'coil' and p['name'].endswith('upper')), tu)
        def P(r, th, z):
            return (r * math.cos(th), r * math.sin(th), z)
        mats = mc.get('materials') or {}
        items = []
        thA = next(t_ for t_ in teeth if t_['phase'] == 'A')
        items.append((P(ro, az + 0.55, zb_up['z1'] + ex - 0.3 * (zb_up['z1'] - zb_up['z0'])),
                      'upper stator: %s' % mats.get('stator', 'steel')))
        items.append((P(ro, az + 0.55, zb_lo['z0'] - ex + 0.3 * (zb_lo['z1'] - zb_lo['z0'])),
                      'lower stator: %s' % mats.get('stator', 'steel')))
        tl = next(p for p in parts if p['name'].startswith('stator-tooth-lower'))
        thl = sorted((t_ for t_ in mc['teeth']), key=lambda t_: near(t_['theta_c']))[1]
        items.append((P(0.5 * (ri + ro), thl['theta_c'], tl['z1'] - ex),
                      'stator tooth (pole): the coil is wound round it'))
        items.append((P(rc, thA['theta_c'], 0.5 * (cu['z0'] + cu['z1']) + ex),
                      'phase A coil: energised, %.2f A, %d turns' % (abs(thA['current_a']), co['turns'])))
        for ph in ('B', 'C'):
            tb = next((t_ for t_ in teeth if t_['phase'] == ph), None)
            if tb is not None and near(tb['theta_c']) < 1.6:
                items.append((P(rc, tb['theta_c'], 0.5 * (cl['z0'] + cl['z1']) - ex),
                              'phase %s coil: off in this solve (drawn, not solved)' % ph))
        rs = sorted(mc['rotor'], key=lambda r_: near(r_['theta_c']))[0]
        items.append((P(ro, rs['theta_c'], 0.5 * (zr['z0'] + zr['z1'])),
                      'rotor pole: %s (hub not modelled)' % mats.get('rotor', 'steel')))
        if ex > 0:
            items.append((P(ro, rs['theta_c'] - 0.15, zr['z1'] + 0.5 * ex),
                          'air gap: %.1f mm (opened up %.0f mm here)' % (
                              (tu['z0'] - zr['z1']) * 1000, ex * 1000)))
        before = set(bpy.data.objects)
        S.label_objects(items, cam, R)
        for o in [o for o in bpy.data.objects if o not in before]:
            o['lab'] = 1

    def spin_state(stt):
        """spin-up frame (mfv-12b): rotor to the simulated angle; each coil glows with its phase current; the
        current-direction chevrons show while the phase conducts"""
        th = stt['theta_rad'] + shot.get('theta_scene_offset', 0.0)
        ig = max(shot.get('i_glow_a', 1.0), 1e-9)
        for o in bpy.context.scene.objects:
            k = o.get('part_kind')
            if k == 'rotor':
                o.rotation_euler = (0.0, 0.0, th)
            elif k == 'coil' and o.get('phase'):
                i = stt.get('i_%s_a' % o['phase'], 0.0)
                b = o.active_material.node_tree.nodes.get('Principled BSDF')
                b.inputs['Emission'].default_value = (1.0, 0.30, 0.02, 1.0)
                b.inputs['Emission Strength'].default_value = 0.9 * i / ig      # glows, the wire still reads
            elif k == 'coil-field' and o.get('phase'):
                o.hide_render = stt.get('i_%s_a' % o['phase'], 0.0) < 0.02 * ig

    rig, path = shot['rig'], shot['path']
    focus = S.WINDOW_C
    follows = shot.get('cut_follows_camera', False)
    build(focus)
    S.camera_and_light(scene)              # light, render settings and the track target (its camera is unused)
    tgt = scene.camera.constraints[0].target
    if eng != 'BLENDER_WORKBENCH':
        scene.render.engine = eng
        lights_and_world(scene, eng, job['samples'])
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = W, H, 100
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = 'PNG'
    # the camera rig (D-mfv-11): one camera per (azimuth, elevation) node of the rig, defined in full; the nodes
    # this segment's path visits are instantiated (Blender evaluates every object every frame, so idle cameras are
    # not free); exactly one is the active camera at any frame
    cams = {}
    d = rig['distance_r'] * R
    lens = rig.get('lens_mm', 50)
    for f in range(f0, f1):
        ai, ei = path[f]
        if (ai, ei) in cams:
            continue
        az = focus + math.radians(ai * rig['az_step_deg'])
        el = math.radians(rig['el0_deg'] + ei * rig['el_step_deg'])
        cd = bpy.data.cameras.new('rig')
        cd.lens = lens
        cd.shift_x = rig.get('shift_x', 0.0)              # frames the motor off-centre (room for a panel)
        co = bpy.data.objects.new('rig-az%d-el%d' % (ai, ei), cd)
        scene.collection.objects.link(co)
        co.location = (d * math.cos(el) * math.cos(az), d * math.cos(el) * math.sin(az), d * math.sin(el))
        c = co.constraints.new('TRACK_TO')
        c.target, c.track_axis, c.up_axis = tgt, 'TRACK_NEGATIVE_Z', 'UP_Y'
        co['rig_node'] = [ai, ei]
        cams[(ai, ei)] = co
    frame_dir = out / '_frames'
    frame_dir.mkdir(exist_ok=True)
    t0 = time.time()
    active, track = None, []
    for i, f in enumerate(range(f0, f1)):
        node = tuple(path[f])
        if node != active:
            cam = cams[node]
            scene.camera = cam
            bpy.context.view_layer.update()
            if follows and (active is None or node[0] != active[0]):
                clear_dyn()
                build(focus + math.radians(node[0] * rig['az_step_deg']))
            labels(cam)
            active = node
        track.append(list(node))
        if spin:
            spin_state(shot['states'][f])
        scene.render.filepath = str(frame_dir / ('f_%05d.png' % i))
        bpy.ops.render.render(write_still=True)
    render3d = time.time() - t0
    n = f1 - f0
    # ---- composite (frames + overlay) and encode in the sequencer
    t1 = time.time()
    ed = bpy.data.scenes.new('edit')
    ed.render.resolution_x, ed.render.resolution_y, ed.render.resolution_percentage = W, H, 100
    ed.render.fps, ed.render.fps_base = fps, 1.0
    ed.frame_start, ed.frame_end = 1, n
    ed.view_settings.view_transform, ed.view_settings.look = 'Standard', 'None'
    ed.sequence_editor_create()
    seqs = ed.sequence_editor.sequences
    names = ['f_%05d.png' % i for i in range(n)]
    st = seqs.new_image('view', str(frame_dir / names[0]), 1, 1, fit_method='ORIGINAL')
    for nm in names[1:]:
        st.elements.append(nm)
    if job.get('overlay'):
        ov = seqs.new_image('overlay', str(work / job['overlay']), 2, 1, fit_method='ORIGINAL')
        ov.frame_final_duration = n
        ov.blend_type = 'ALPHA_OVER'
    if job.get('panels'):
        # the live panel (one image per frame), lower right
        pn = job['panels']
        ps = seqs.new_image('panel', str(work / pn[0]), 3, 1, fit_method='ORIGINAL')
        for nm in pn[1:]:
            ps.elements.append(nm)
        pw, ph = shot.get('panel_size', [W // 3, H // 3])
        ps.transform.offset_x = (W - pw) / 2 - W * 0.01
        ps.transform.offset_y = -(H - ph) / 2 + H * 0.06
        ps.blend_type = 'ALPHA_OVER'
    enc = job['encode']
    ed.render.image_settings.file_format = 'FFMPEG'
    ff = ed.render.ffmpeg
    ff.format, ff.codec = 'MPEG4', 'H264'
    ff.constant_rate_factor, ff.ffmpeg_preset = enc['crf'], enc['preset']
    ff.gopsize = enc['gop']
    ff.use_max_b_frames, ff.max_b_frames = True, 0
    ff.audio_codec = 'NONE'
    ed.render.use_file_extension = False
    mp4 = out / 'segment.mp4'
    if mp4.exists():
        mp4.unlink()
    ed.render.filepath = str(mp4)
    bpy.ops.render.render(animation=True, scene=ed.name)
    encode = time.time() - t1
    import re
    data = bytearray(mp4.read_bytes())
    k = data.rfind(b'\xa9day')
    if k >= 0:
        m = re.compile(rb'\d{4}/\d\d/\d\d \d\d:\d\d:\d\d').search(bytes(data), k, k + 64)
        if m:
            data[m.start():m.end()] = b'2000/01/01 00:00:00'
            mp4.write_bytes(bytes(data))
    files = {'segment.mp4': mp4}
    if job.get('keep_still'):
        still = out / 'still.png'
        shutil.copyfile(frame_dir / names[len(names) // 2], still)
        files['still.png'] = still
    res = dict(schema='motor-field-video-result/1', job_sha256=sha(job_path), n_frames=n,
               blender=bpy.app.version_string, engine=eng, camera_track=dict(frames=[f0, f1], nodes=track),
               files={k: dict(sha256=sha(p), bytes=p.stat().st_size) for k, p in files.items()},
               timings=dict(render3d_s=round(render3d, 3), encode_s=round(encode, 3),
                            total_s=round(time.time() - t_start, 3),
                            render_s_per_frame=round(render3d / max(n, 1), 4)))
    shutil.rmtree(frame_dir, ignore_errors=True)
    shutil.rmtree(work, ignore_errors=True)
    (out / 'result.json').write_text(json.dumps(res, indent=1, sort_keys=True))
    print('MOTOR_FIELD_VIDEO_JOB_DONE', res['job_sha256'][:12], flush=True)


main()
