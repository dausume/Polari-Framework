"""Motor field VIDEOS rendered on the backend as batched Blender jobs (arc mfv, mfv-9).

Dustin 2026-12-13: comprehensive still / video renders run on the backend "with much higher evaluated limits ... as a
recorded video ... with the highest grade textures it can handle ... based on whatever the maximum cluster resources
of the isle are"; "a kind of batched job since it would consume a lot of resources"; "give estimate on how long videos
should take based on requirements"; "look at the simpler three js views that can real time render on the browser
budget, and then be able to pick and choose higher budget options to render and check if it is viable with those
options chosen before we run it".

Flow (nothing heavy runs until the configuration is assessed feasible):
  1. plan_video(spec)      the requirements -> shots (one per field layer) -> segments (frame ranges) -> content-
                           addressed jobs in a store; deterministic: the same spec gives the same job hashes.
  2. benchmark_video(...)  renders representative frames of the FIRST job at exactly the planned settings on this
                           device (>= 30 frames, the existing render rule) and measures seconds per frame, peak RAM,
                           encoded bytes per frame -> a RenderBenchmark row.
  3. assess_video(...)     measured evidence only: parallel workers that fit this device's free RAM (with headroom)
                           and cores, estimated wall-clock hours, disk, against a RenderResourceBudget -> status
                           feasible-on-measured-device / not-recommended / unassessed -> a RenderAssessment row.
                           Other isle devices are listed with what they lack (no benchmark = no estimate).
  4. render_video(...)     refuses unless the latest assessment of THIS configuration is feasible; runs every job
                           through mech.custom.animation.executor.run_jobs (verify, retries, reuse of rendered
                           segments) and joins them with mech.custom.animation.mp4.concat -> a RenderRecordingJob row.
Reuses the existing render rows and batch machinery; the LocalExecutor runs N Blender processes on this device, and
a cluster executor (same five calls) spreads the same jobs over econ / pol / isle when it exists.
"""
import hashlib
import json
import math
import os
import shutil
from pathlib import Path

from motors.custom import axf_field_render as FV

JOB_SCRIPT = Path(__file__).with_name('blender') / 'axf_field_video_bpy.py'

#: quality presets: the three.js views are the realtime tier; these are the recorded tiers
PRESETS = {
    'preview': dict(width=960, height=540, fps=24, engine='BLENDER_WORKBENCH', samples=8, texel_mm=0.08,
                    crf='LOW', preset='GOOD'),
    'standard': dict(width=1280, height=720, fps=24, engine='BLENDER_EEVEE', samples=32, texel_mm=0.04,
                     crf='VERYLOW', preset='GOOD'),
    'final': dict(width=1920, height=1080, fps=30, engine='BLENDER_EEVEE', samples=64, texel_mm=0.03,
                  crf='HIGH', preset='GOOD'),
    'max': dict(width=3840, height=2160, fps=30, engine='CYCLES', samples=96, texel_mm=0.02, crf='HIGH',
                preset='SLOWEST'),
}
DEFAULT_LAYERS = ('B_mag', 'B_axial', 'B_circ', 'mu_r', 'J_z', 'arrows_B')
TITLES = {'B_mag': '|B|  flux density magnitude', 'B_axial': 'B axial component (along the shaft)',
          'B_circ': 'B circumferential component (around the ring)', 'H_mag': '|H|  field strength',
          'mu_r': 'relative permeability (saturation)', 'J_z': 'coil current density',
          'regions': 'solved regions', 'arrows_B': 'B vectors (direction; length ~ sqrt |B|)'}
BENCH_MIN_FRAMES = 30          # the existing render rule (mech visualization modes.assess)
TITLES.update({'materials': 'what is where: steel, coils, rotor (materials view)',
               'labelled': 'the parts, labelled (stators opened up axially)',
               'V_wind': 'winding potential at turn-on (electric; MODEL: winding order assumed)',
               'E_wire': 'electric field along the wire (drives the current)',
               'p_cu': 'copper loss density I^2 R (where the winding heats)'})
MACHINE_LAYERS = ('materials', 'labelled')
#: electric layers drawn ON the 3-D phase-A coils when the result carries the machine (mfv-10)
ELECTRIC_3D = ('V_wind', 'E_wire', 'p_cu')
FLUX_LAYERS = ('B_mag', 'B_axial', 'B_circ', 'H_mag', 'mu_r', 'regions')

#: the camera rig (D-mfv-11, Dustin 2026-12-13): every camera is a node of one rig, defined in code (azimuth from the
#: excited tooth in AZ_STEP steps, elevation in EL_STEP steps from EL0), at a shot distance. View-grids visit whole
#: rings of it; fixed-camera videos follow a director path through it; one node is the active camera per frame.
RIG_AZ_STEP, RIG_EL0, RIG_EL_STEP = 0.25, -10.0, 1.0


def rig_node(az_deg, el_deg):
    return [int(round(az_deg / RIG_AZ_STEP)), int(round((el_deg - RIG_EL0) / RIG_EL_STEP))]


def director_path(keys, n):
    """keys [(t 0..1, az_deg, el_deg)] -> n rig nodes, smoothstep between consecutive keys, snapped to the rig"""
    keys = sorted(keys)
    out = []
    for f in range(n):
        t = f / max(n - 1, 1)
        k = max(i for i in range(len(keys)) if keys[i][0] <= t + 1e-12) if t >= keys[0][0] else 0
        a, b = keys[k], keys[min(k + 1, len(keys) - 1)]
        u = 0.0 if b[0] == a[0] else (t - a[0]) / (b[0] - a[0])
        u = u * u * (3 - 2 * u)
        out.append(rig_node(a[1] + (b[1] - a[1]) * u, a[2] + (b[2] - a[2]) * u))
    return out


#: default director keys per kind of shot (orbit mode)
DIRECTOR = {'field': [(0.0, -50.0, 24.0), (1.0, 50.0, 24.0)],
            'materials': [(0.0, 0.0, 28.0), (0.5, 180.0, 18.0), (1.0, 360.0, 28.0)],
            'labelled': [(0.0, -18.0, 22.0), (0.15, -18.0, 22.0), (0.85, 18.0, 22.0), (1.0, 18.0, 22.0)]}
LEGEND = [((0.38, 0.40, 0.44), 'stator steel (both stators: back disc + teeth)'),
          ((0.45, 0.38, 0.27), 'rotor steel (same steel, tinted to tell apart)'),
          ((0.80, 0.42, 0.20), 'copper coil (stripes = turns, drawn larger than life)'),
          ((0.85, 0.15, 0.12), 'phase A tag'), ((0.10, 0.60, 0.20), 'phase B tag'),
          ((0.12, 0.35, 0.85), 'phase C tag')]


def _sha_bytes(b):
    return hashlib.sha256(b).hexdigest()


def _sha(p):
    return _sha_bytes(Path(p).read_bytes())


def spec_of(design, position='aligned', preset='standard', layers=None, seconds_per_layer=6.0, orbit_deg=100.0,
            segment_frames=48, mode='orbit', az_step_deg=5.0, elevations_deg=(10.0, 30.0, 55.0), grid_gop=4,
            director=None, **over):
    """mode 'orbit' = fixed-camera video (one eased orbit per layer, chosen angles at chosen times);
    mode 'view-grid' = navigable playback (Dustin 2026-12-13): per layer, one full 360 degree ring per elevation, one
    frame per az_step_deg, the cut window turning with the camera; a player maps a drag to (ring, frame). Short GOPs
    (grid_gop) keep seeking quick."""
    if mode not in ('orbit', 'view-grid'):
        raise ValueError('mode is orbit or view-grid')
    if mode == 'view-grid' and (az_step_deg <= 0 or 360.0 % float(az_step_deg) > 1e-9):
        raise ValueError('az_step_deg must divide 360')
    if mode == 'view-grid' and abs(az_step_deg / RIG_AZ_STEP - round(az_step_deg / RIG_AZ_STEP)) > 1e-9:
        raise ValueError('az_step_deg must be a multiple of the rig step (%g deg)' % RIG_AZ_STEP)
    if preset not in PRESETS:
        raise ValueError('unknown preset %r (%s)' % (preset, ', '.join(PRESETS)))
    q = dict(PRESETS[preset])
    q.update({k: v for k, v in over.items() if k in q and v not in (None, '')})
    for k in ('width', 'height', 'fps', 'samples'):
        q[k] = int(q[k])
    q['texel_mm'] = float(q['texel_mm'])
    return dict(design=design, position=position, preset=preset, quality=q,
                layers=list(layers or DEFAULT_LAYERS), seconds_per_layer=float(seconds_per_layer),
                orbit_deg=float(orbit_deg), segment_frames=int(segment_frames), mode=mode,
                az_step_deg=float(az_step_deg), elevations_deg=[float(e) for e in elevations_deg],
                grid_gop=int(grid_gop), director=[list(map(float, k)) for k in director] if director else None)


def _overlay(path, W, H, title, design, colourbar, labels, legend=None):
    """full-frame RGBA overlay: title top-left, colour bar bottom, the honesty label bottom-left"""
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype('DejaVuSans.ttf', max(14, H // 34))
        small = ImageFont.truetype('DejaVuSans.ttf', max(10, H // 70))
    except OSError:
        font = small = ImageFont.load_default()
    pad = H // 40
    d.rectangle([0, 0, W, pad * 2 + H // 30], fill=(255, 255, 255, 200))
    d.text((pad, pad // 2), title, fill=(10, 10, 10, 255), font=font)
    d.text((pad, pad // 2 + H // 26), design, fill=(60, 60, 60, 255), font=small)
    if colourbar and os.path.exists(colourbar):
        cb = Image.open(colourbar).convert('RGBA')
        w = int(W * 0.42)
        cb = cb.resize((w, int(cb.height * w / cb.width)))
        im.alpha_composite(cb, (W - w - pad, H - cb.height - pad))
    if legend:
        sw = max(10, H // 40)
        lh = int(sw * 1.5)
        x0 = W - int(W * 0.27) - pad
        y0 = H - pad - lh * len(legend) - pad // 2
        d.rectangle([x0 - pad // 2, y0 - pad // 2, W - pad // 2, H - pad // 2], fill=(255, 255, 255, 215))
        for k, (rgb, text) in enumerate(legend):
            yy = y0 + k * lh
            d.rectangle([x0, yy, x0 + sw, yy + sw], fill=tuple(int(255 * c) for c in rgb) + (255,),
                        outline=(30, 30, 30, 255))
            d.text((x0 + sw + pad // 2, yy), text, fill=(20, 20, 20, 255), font=small)
    import textwrap
    lines = [w_ for ln in labels[:2] if ln for w_ in textwrap.wrap(ln, 80)][:4]
    lh_ = H // 60 + 3
    y = H - pad - len(lines) * lh_
    for ln in lines:
        d.text((pad, y), ln, fill=(40, 40, 40, 255), font=small)
        y += lh_
    im.save(path)


def plan_video(manager, spec, store):
    """requirements -> shots -> segment jobs in `store` (assets content-addressed). -> plan dict"""
    from materialsScience import field_results as FR
    from motors.custom.axf_srm import srm_field_study
    q = spec['quality']
    store = Path(store)
    from motors.custom.axf_srm import srm_field_result_name
    fr_name = srm_field_result_name(manager, spec['design'], spec['position'])   # identity, not display name
    row = next((r for r in manager.objectTables.get('FieldResultSet', {}).values()
                if (r.get('name') if isinstance(r, dict) else getattr(r, 'name', '')) == fr_name), None)
    mpath = (row.get('manifest_ref') if isinstance(row, dict) else getattr(row, 'manifest_ref', '')) if row else ''
    if not mpath or not os.path.exists(mpath):
        st = srm_field_study(manager, spec['design'])
        if not st.get('ok'):
            raise ValueError(st.get('error'))
        mpath = next(x['manifest'] for x in st['results'] if x['name'] == fr_name)
    scene_dir = store / 'scenes' / ('%s-texel%g' % (fr_name, q['texel_mm']))
    prep = FV.prepare_scene(mpath, str(scene_dir), texel_mm=q['texel_mm'])
    if not prep.get('ok'):
        raise ValueError(prep.get('error'))
    FV.colourbars(prep['scene'])
    sc = json.load(open(prep['scene']))
    have = {x['id'] for x in sc['layers']} | {'arrows_B'} | (set(MACHINE_LAYERS) if sc.get('machine') else set())
    missing = [x for x in spec['layers'] if x not in have]
    if missing:
        raise ValueError('layers not in this field result: %s' % missing)
    (store / 'assets').mkdir(parents=True, exist_ok=True)
    (store / 'jobs').mkdir(parents=True, exist_ok=True)

    def put(path):
        h = _sha(path)
        dst = store / 'assets' / h
        if not dst.exists():
            shutil.copyfile(path, dst)
        return h
    base_assets = {'scene.json': put(prep['scene']), 'arrays.npz': put(os.path.join(scene_dir, 'arrays.npz'))}
    for ly in sc['layers']:
        base_assets[ly['texture']] = put(os.path.join(scene_dir, ly['texture']))
    if sc.get('wire_texture'):
        base_assets[sc['wire_texture']] = put(os.path.join(scene_dir, sc['wire_texture']))
    grid = spec.get('mode') == 'view-grid'
    n_shot = int(round(360.0 / spec['az_step_deg'])) if grid else int(round(spec['seconds_per_layer'] * q['fps']))
    jobs, shots = [], []
    W, H = q['width'], q['height']
    for li, lid in enumerate(spec['layers']):
        ov = os.path.join(scene_dir, 'overlay_%s_%dx%d.png' % (lid, W, H))
        cbar = os.path.join(scene_dir, 'colourbar_%s.png' % ('B_mag' if lid == 'arrows_B' else lid))
        electric_3d = lid in ELECTRIC_3D and bool(sc.get('machine'))
        machine = lid in MACHINE_LAYERS or electric_3d
        sub = '%s, rotor %s, %s' % (spec['design'], spec['position'], sc['labels'][0] if sc['labels'] else '')
        if electric_3d:
            el = sc.get('electric') or {}
            notes = ['%s; bus %g V, %.3f V per turn, at most %.2f V between adjacent layers' % (
                'model: winding order and turn layout assumed', el.get('bus_v', 0), el.get('volts_per_turn', 0),
                el.get('max_adjacent_layer_v', 0)) if lid == 'V_wind' else
                'DC: uniform along the wire (%.3g V/m); chevrons = direction of the current' % el.get('e_wire_v_m', 0)
                if lid == 'E_wire' else 'DC copper loss, uniform in the winding; heat leaves through the stator']
            _overlay(ov, W, H, TITLES.get(lid, lid) + ' - on the phase A coils', sub, cbar, notes)
        elif machine:
            notes = [(sc.get('machine') or {}).get('drawn_not_solved', '')]
            # the labelled view names the materials on its labels; a legend there would cover them
            _overlay(ov, W, H, TITLES.get(lid, lid), sub, None, notes, legend=LEGEND if lid == 'materials' else None)
        else:
            _overlay(ov, W, H, TITLES.get(lid, lid), sub, cbar if lid != 'regions' else None, [sc['wrap_label']])
        assets = dict(base_assets, **{os.path.basename(ov): put(ov)})
        flux = lid in FLUX_LAYERS
        explode = 0.6 * (sc.get('machine') or {}).get('coil', {}).get('height_m', 0.0) if lid == 'labelled' else 0.0
        dist = 9.0 if lid == 'labelled' else 6.6 if machine else 5.2
        rig = dict(az_step_deg=RIG_AZ_STEP, el0_deg=RIG_EL0, el_step_deg=RIG_EL_STEP, distance_r=dist, lens_mm=50)
        common = dict(layer=lid, window_deg=70.0, flux_lines=flux, explode_m=explode, rig=rig,
                      electric_3d=electric_3d)
        if grid:
            variants = [dict(common, mode='view-grid', n_frames=n_shot, az_step_deg=spec['az_step_deg'],
                             elevation_deg=e, cut_follows_camera=not machine,
                             path=[rig_node(k * spec['az_step_deg'], e) for k in range(n_shot)])
                        for e in spec['elevations_deg']]
        else:
            keys = spec.get('director') or DIRECTOR['labelled' if lid == 'labelled' else
                                                    'materials' if machine else 'field']
            if not spec.get('director') and not machine:
                keys = [(0.0, -spec['orbit_deg'] / 2, 24.0), (1.0, spec['orbit_deg'] / 2, 24.0)]
            variants = [dict(common, mode='orbit', n_frames=n_shot, elevation_deg=keys[0][2],
                             cut_follows_camera=False, director=[list(k) for k in keys],
                             path=director_path(keys, n_shot))]
        for shot in variants:
            seg_ids = []
            for f0 in range(0, n_shot, spec['segment_frames']):
                f1 = min(n_shot, f0 + spec['segment_frames'])
                gop = min(spec.get('grid_gop', 4), f1 - f0) if grid else f1 - f0
                job = dict(schema='motor-field-video-job/1', blender_min=[3, 2], size=[W, H], fps=q['fps'],
                           engine=q['engine'], samples=q['samples'], frames=[f0, f1], shot=shot, assets=assets,
                           overlay=os.path.basename(ov), keep_still=(f0 <= n_shot // 2 < f1),
                           encode=dict(crf=q['crf'], preset=q['preset'], gop=max(1, gop)))
                b = json.dumps(job, sort_keys=True, indent=1).encode()
                h = _sha_bytes(b)
                d = store / 'jobs' / h
                d.mkdir(parents=True, exist_ok=True)
                if not (d / 'job.json').exists():
                    (d / 'job.json').write_bytes(b)
                jobs.append(h)
                seg_ids.append(h)
            shots.append(dict(layer=lid, frames=n_shot, segments=seg_ids, elevation_deg=shot['elevation_deg'],
                              az_step_deg=shot.get('az_step_deg')))
    frames = n_shot * len(shots)
    cfg = _sha_bytes(json.dumps(dict(spec=spec, jobs=jobs), sort_keys=True).encode())
    return dict(spec=spec, configuration_sha256=cfg, field_result=fr_name, scene=prep['scene'],
                texture_px=prep.get('texture_px'), output_frames=frames, duration_s=frames / q['fps'],
                shots=shots, jobs=jobs, store=str(store))


def _executor(store, workers=1, threads=None, blender=None, manager=None):
    from mech.custom.animation.executor import LocalExecutor
    return LocalExecutor(store, workers=workers, blender=blender, threads=threads or max(1, (os.cpu_count() or 2) //
                                                                                     max(workers, 1)),
                         manager=manager, script=JOB_SCRIPT, timeout_s=6 * 3600)


def _save(manager, cls_name, rec):
    """the existing mech render rows (RenderBenchmark, RenderAssessment, RenderRecordingJob, RenderResourceBudget)"""
    try:
        from mech.custom.visualization import engine as VE
        from mech import mech_visualization_basis as VR
    except ImportError:
        return False
    VE.save(manager, getattr(VR, cls_name), rec)
    return True


def benchmark_video(manager, plan, frames=BENCH_MIN_FRAMES, blender=None, resource='this-device'):
    """render `frames` representative frames (the first shot at the planned settings) on this device and measure.
    -> RenderBenchmark record (also saved as a row)"""
    import datetime
    q = plan['spec']['quality']
    store = Path(plan['store'])
    first = json.loads((store / 'jobs' / plan['jobs'][0] / 'job.json').read_text())
    n = max(int(frames), 1)
    pth = first['shot']['path']
    shot = dict(first['shot'], n_frames=max(first['shot']['n_frames'], n),
                path=(pth * (n // max(len(pth), 1) + 1))[:max(len(pth), n)])
    # the benchmark keeps the planned GOP for view-grids (short GOPs cost bytes; that is what must be measured)
    gop = first['encode']['gop'] if first['shot'].get('mode') == 'view-grid' else n
    bench = dict(first, frames=[0, n], shot=shot, keep_still=True, encode=dict(first['encode'], gop=gop))
    b = json.dumps(bench, sort_keys=True, indent=1).encode()
    h = _sha_bytes(b)
    (store / 'jobs' / h).mkdir(parents=True, exist_ok=True)
    (store / 'jobs' / h / 'job.json').write_bytes(b)
    from mech.custom.animation.executor import run_jobs, result_dir
    ex = _executor(store, workers=1, blender=blender, manager=manager)
    if not ex.blender:
        raise ValueError('no Blender on this device (tool lookup)')
    import time as _t
    t_wall = _t.time()
    if (result_dir(store, h) / 'result.json').exists():          # a re-benchmark must measure, not reuse
        shutil.rmtree(result_dir(store, h))
    rr = run_jobs(store, [h], ex, retries=0)
    wall = _t.time() - t_wall
    if rr.get('failed'):
        raise ValueError('benchmark render failed: %s' % rr['failed'])
    res = json.loads((result_dir(store, h) / 'result.json').read_text())
    st = (rr.get('stats') or {}).get(h) or {}
    cap = ex.capabilities()
    rec = dict(name='%s:%s' % (plan['field_result'], plan['configuration_sha256'][:16]),
               session_ref='motor-field-video:%s' % plan['field_result'],
               configuration_sha256=plan['configuration_sha256'], resource_ref=resource,
               observed_at=datetime.datetime.now(datetime.timezone.utc).isoformat(), frame_count=n,
               render_seconds_per_frame=float(res['timings']['render_s_per_frame']),
               peak_ram_mib=float(st.get('peak_mib') or -1),
               bytes_per_image=float(res['files']['segment.mp4']['bytes']) / n,
               context_losses=0)
    _save(manager, 'RenderBenchmark', rec)
    # fixed cost of one job: Blender start, asset copy, scene build, encoder start (wall minus per-frame work)
    overhead = max(0.0, wall - res['timings']['render3d_s'] - res['timings']['encode_s'])
    return dict(rec, encode_s_per_frame=res['timings']['encode_s'] / n, job_overhead_s=round(overhead, 3),
                threads=ex.threads, capabilities=cap,
                still=str(result_dir(store, h) / 'still.png'), reused=bool(rr.get('reused')))


def _budget(manager, resource):
    try:
        from mech.custom.visualization import engine as VE
        return VE.get(manager, 'RenderResourceBudget', resource)
    except Exception:
        return None


def assess_video(manager, plan, bench, resource='this-device', max_hours=None, headroom=0.2):
    """estimate wall-clock time, disk and memory on this device from the measured benchmark; list the other isle
    devices and what they lack. -> RenderAssessment record (also saved)"""
    import datetime
    blockers, missing, advice = [], [], []
    q = plan['spec']['quality']
    cap = bench.get('capabilities') or {}
    budget = _budget(manager, resource) or {}
    free = float(budget.get('ram_available_mib', -1)) if budget else -1
    if free < 0:
        free = float(cap.get('free_mib') or -1)
    disk = float(budget.get('disk_available_mib', -1)) if budget else -1
    if disk < 0:
        try:
            disk = shutil.disk_usage(plan['store']).free / 2 ** 20
        except OSError:
            disk = -1
    h = float(budget.get('headroom', headroom)) if budget else headroom
    mh = float(max_hours) if max_hours not in (None, '') else (float(budget.get('max_hours', -1)) if budget else -1)
    if bench['frame_count'] < BENCH_MIN_FRAMES:
        missing.append('benchmark measured %d frames; at least %d needed' % (bench['frame_count'], BENCH_MIN_FRAMES))
    peak = bench['peak_ram_mib']
    cpus = int(cap.get('cpus') or 1)
    if peak <= 0 or free <= 0:
        missing.append('peak RAM or free RAM unknown')
        workers = 1
    else:
        workers = max(0, min(cpus, int(free * (1 - h) // peak)))
        if workers == 0:
            blockers.append('one Blender job needs %.0f MiB; %.0f MiB free with %d %% headroom' % (
                peak, free, 100 * h))
    threads_per = max(1, cpus // max(workers, 1))
    # per-frame time as measured (one job using every core); parallel jobs split the cores between them
    spf = bench['render_seconds_per_frame'] + bench.get('encode_s_per_frame', 0)
    frames = plan['output_frames']
    # each job pays its fixed overhead once. Bounds: SERIAL (one job at a time: measured work, no contention
    # assumption) and IDEAL PARALLEL (`workers` jobs with no contention). Parallel jobs share memory bandwidth and,
    # for Workbench / EEVEE, one graphics context, so the truth sits between; the serial bound is the one judged
    # unless runs on this device have calibrated it (actual / serial estimate, per engine).
    n_jobs = len(plan['jobs'])
    work_s = frames * spf + n_jobs * bench.get('job_overhead_s', 0.0)
    serial_h = work_s / 3600
    parallel_h = work_s / max(workers, 1) / 3600 if workers else -1
    ratios = []
    for r in (manager.objectTables.get('RenderRecordingJob', {}) or {}).values():
        g = (lambda k, d=None: r.get(k, d)) if isinstance(r, dict) else (lambda k, d=None: getattr(r, k, d))
        if not str(g('name', '')).startswith('motor-field-video:') or g('status') != 'complete':
            continue
        for a_ in json.loads(g('artifact_manifest_json', '[]') or '[]'):
            if a_.get('engine') == q['engine'] and a_.get('serial_estimate_s') and a_.get('wall_s'):
                ratios.append(a_['wall_s'] / a_['serial_estimate_s'])
    calib = sorted(ratios)[len(ratios) // 2] if ratios else None
    hours = serial_h * calib if calib else serial_h if workers else -1
    disk_mib = frames * bench['bytes_per_image'] / 2 ** 20 * 1.1
    if mh >= 0 and hours > mh:
        blockers.append('estimated %.2f h exceeds the %.2f h allowance' % (hours, mh))
    if disk >= 0 and disk_mib > disk * (1 - h):
        blockers.append('the video needs %.0f MiB; %.0f MiB free with headroom' % (disk_mib, disk))
    others = []
    for r in (manager.objectTables.get('PolariNodeMachine', {}) or {}).values():
        nm = r.get('name') if isinstance(r, dict) else getattr(r, 'name', '')
        others.append(dict(device=nm, estimate=None, needs='a Blender 3.2+ NodeInstalledTool row and a benchmark of '
                                                           'this configuration there (no extrapolation)'))
    advice.append('the cluster executor (same five calls as LocalExecutor) is not built: jobs run on this device '
                  'only; with econ, pol and isle clustered the same jobs spread over every benchmarked device')
    status = 'not-recommended' if blockers else ('unassessed' if missing else 'feasible-on-measured-device')
    rec = dict(name='motor-field-video:%s' % plan['field_result'], session_ref='motor-field-video:%s' % plan[
        'field_result'], configuration_sha256=plan['configuration_sha256'], mode='record', status=status,
               output_frames=frames, estimated_hours=round(hours, 4) if hours >= 0 else -1,
               estimated_disk_mib=round(disk_mib, 2),
               reason='; '.join(blockers + missing) or 'within this device\'s free RAM, disk and time allowance '
                                                       'with %d %% headroom (measured)' % (100 * h),
               advice='; '.join(advice), evidence=bench['name'],
               created_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
    _save(manager, 'RenderAssessment', rec)
    return dict(rec, workers=workers, threads_per_job=threads_per, seconds_per_frame_effective=round(spf, 4),
                serial_hours=round(serial_h, 4), ideal_parallel_hours=round(parallel_h, 4),
                calibration=dict(factor=round(calib, 3), runs=len(ratios)) if calib else
                'none yet: the estimate is the serial bound; each completed render on this device calibrates it',
                free_ram_mib=free, free_disk_mib=round(disk, 1), headroom=h, devices=[dict(
                    device='this device', cpus=cpus, blender=cap.get('blender'), measured=True)] + others)


def render_video(manager, plan, assessment, out_path, blender=None):
    """run the planned jobs (batched, verified, reusable) and join them; refuses without a feasible assessment of
    this exact configuration"""
    if assessment.get('status') != 'feasible-on-measured-device':
        raise ValueError('not assessed feasible: %s' % assessment.get('reason'))
    if assessment.get('configuration_sha256') != plan['configuration_sha256']:
        raise ValueError('the assessment is for another configuration; plan, benchmark and assess this one')
    from mech.custom.animation.executor import run_jobs, result_dir
    from mech.custom.animation import mp4
    store = Path(plan['store'])
    ex = _executor(store, workers=max(1, assessment['workers']), threads=assessment['threads_per_job'],
                   blender=blender, manager=manager)
    import time as _t
    t0 = _t.time()
    rr = run_jobs(store, plan['jobs'], ex, retries=2)
    wall = _t.time() - t0
    if rr.get('failed'):
        raise ValueError('segments failed: %s' % rr['failed'])
    segs = [result_dir(store, j) / 'segment.mp4' for j in plan['jobs']]
    Path(out_path).parent.mkdir(parents=True, exist_ok=True)
    stills = [str(result_dir(store, j) / 'still.png') for j in plan['jobs']
              if (result_dir(store, j) / 'still.png').exists()]
    if plan['spec'].get('mode') == 'view-grid':
        # one video per ring + a manifest: (layer, elevation, azimuth) -> (file, frame). out_path is the manifest
        rings, total = [], 0
        stem = os.path.splitext(out_path)[0]
        if stem.endswith('.viewgrid'):
            stem = stem[:-len('.viewgrid')]
        for sh in plan['shots']:
            fn = '%s-%s-el%02d.mp4' % (os.path.basename(stem), sh['layer'], int(round(sh['elevation_deg'])))
            inf = mp4.concat([result_dir(store, j) / 'segment.mp4' for j in sh['segments']],
                             os.path.join(os.path.dirname(out_path), fn))
            total += inf['bytes']
            rings.append(dict(layer=sh['layer'], elevation_deg=sh['elevation_deg'], file=fn, frames=sh['frames'],
                              az_step_deg=sh['az_step_deg'], fps=inf['fps'], keyframes=inf['keyframes'],
                              sha256=_sha(os.path.join(os.path.dirname(out_path), fn)), bytes=inf['bytes']))
        grid = dict(format='polari-view-grid/1', design=plan['spec']['design'], field_result=plan['field_result'],
                    layers=plan['spec']['layers'], elevations_deg=plan['spec']['elevations_deg'],
                    az_step_deg=plan['spec']['az_step_deg'], size=[plan['spec']['quality']['width'],
                                                                    plan['spec']['quality']['height']],
                    azimuth_zero='the excited tooth (focus_theta); frame i = azimuth i x az_step, counter-clockwise '
                                 'seen from +z; seek time = (i + 0.5) / fps',
                    rings=rings, configuration_sha256=plan['configuration_sha256'])
        Path(out_path).write_text(json.dumps(grid, indent=1))
        info = dict(rings=len(rings), bytes=total, size=grid['size'])
    else:
        info = mp4.concat(segs, out_path)
    man = dict(video=os.path.basename(out_path), sha256=_sha(out_path), bytes=os.path.getsize(out_path),
               info=info, stills=stills, segments=len(segs), rendered=len(rr.get('rendered') or []),
               mode=plan['spec'].get('mode', 'orbit'),
               reused=len(rr.get('reused') or []), engine=plan['spec']['quality']['engine'], wall_s=round(wall, 2),
               serial_estimate_s=round(assessment['serial_hours'] * 3600, 2) if not rr.get('reused') else None,
               estimated_s=round(assessment['estimated_hours'] * 3600, 2))
    _save(manager, 'RenderRecordingJob', dict(
        name='motor-field-video:%s:%s' % (plan['field_result'], plan['configuration_sha256'][:16]),
        session_ref='motor-field-video:%s' % plan['field_result'], configuration_sha256=plan['configuration_sha256'],
        status='complete', plan_json=json.dumps(dict(spec=plan['spec'], shots=plan['shots'])),
        completed_images=plan['output_frames'], artifact_manifest_json=json.dumps([man]), error=''))
    return man


# ---------------------------------------------------------------------------------------------- analysis entries
def _spec_from_args(design, position, preset, layers, seconds_per_layer, width, height, fps, engine, samples,
                    texel_mm, orbit_deg, mode='', az_step_deg='', elevations_deg=''):
    return spec_of(design, position or 'aligned', preset or 'standard',
                   layers=[x.strip() for x in (layers or '').split(',') if x.strip()] or None,
                   seconds_per_layer=float(seconds_per_layer or 6.0), orbit_deg=float(orbit_deg or 100.0),
                   width=width, height=height, fps=fps, engine=engine, samples=samples, texel_mm=texel_mm,
                   mode=mode or 'orbit', az_step_deg=float(az_step_deg or 5.0),
                   elevations_deg=[float(x) for x in str(elevations_deg).split(',') if x.strip()] or (10.0, 30.0, 55.0))


def _store(design):
    from materialsScience import field_results as FR
    return os.path.join(FR.results_dir(), 'video-store')


def axf_field_video_plan(manager, design='', position='aligned', preset='standard', layers='', seconds_per_layer='',
                         width='', height='', fps='', engine='', samples='', texel_mm='', orbit_deg='',
                         benchmark='yes', max_hours='', blender='', mode='', az_step_deg='', elevations_deg='', **_):
    """analysis motors-axf-field-video-plan: plan, benchmark and assess a recorded field video; renders nothing but
    the benchmark frames"""
    if not design:
        return {'error': 'pass design'}
    try:
        spec = _spec_from_args(design, position, preset, layers, seconds_per_layer, width, height, fps, engine,
                               samples, texel_mm, orbit_deg, mode, az_step_deg, elevations_deg)
        plan = plan_video(manager, spec, _store(design))
        out = dict(configuration_sha256=plan['configuration_sha256'], quality=spec['quality'],
                   layers=spec['layers'], output_frames=plan['output_frames'], duration_s=plan['duration_s'],
                   jobs=len(plan['jobs']), texture_px=plan['texture_px'])
        if str(benchmark).lower() in ('yes', 'true', '1'):
            b = benchmark_video(manager, plan, blender=blender or None)
            a = assess_video(manager, plan, b, max_hours=max_hours)
            out.update(benchmark={k: b[k] for k in ('frame_count', 'render_seconds_per_frame', 'peak_ram_mib',
                                                    'bytes_per_image', 'still')},
                       assessment={k: a[k] for k in ('status', 'estimated_hours', 'estimated_disk_mib', 'workers',
                                                     'threads_per_job', 'reason', 'advice', 'devices')})
        return out
    except ValueError as e:
        return {'error': str(e)}


def axf_field_video_render(manager, design='', position='aligned', preset='standard', layers='',
                           seconds_per_layer='', width='', height='', fps='', engine='', samples='', texel_mm='',
                           orbit_deg='', max_hours='', blender='', mode='', az_step_deg='', elevations_deg='', **_):
    """analysis motors-axf-field-video-render: re-plans the same configuration, requires its feasible assessment
    (benchmarking if none matches), then renders every segment and joins the video"""
    if not design:
        return {'error': 'pass design'}
    try:
        spec = _spec_from_args(design, position, preset, layers, seconds_per_layer, width, height, fps, engine,
                               samples, texel_mm, orbit_deg, mode, az_step_deg, elevations_deg)
        plan = plan_video(manager, spec, _store(design))
        b = benchmark_video(manager, plan, blender=blender or None)
        a = assess_video(manager, plan, b, max_hours=max_hours)
        out = os.path.join(os.path.dirname(_store(design)), '%s-%s-%s.%s' % (
            plan['field_result'], spec['preset'], plan['configuration_sha256'][:12],
            'viewgrid.json' if spec['mode'] == 'view-grid' else 'mp4'))
        man = render_video(manager, plan, a, out, blender=blender or None)
        return dict(ok=True, video=out, assessment={k: a[k] for k in ('status', 'estimated_hours', 'workers')},
                    manifest=man)
    except ValueError as e:
        return {'error': str(e)}
