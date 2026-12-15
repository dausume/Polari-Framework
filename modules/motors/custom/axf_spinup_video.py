"""
@module motors.custom.axf_spinup_video

Arc mfv (mfv-12b): the SRM spin-up (MotorTransientRun) as a recorded video: the rotor turning to the simulated angle,
each coil glowing with its current, chevrons showing the current direction while a phase conducts, and a live panel
(speed over the whole run, the three phase currents oscilloscope-style around the moment, torque, time). Rendered
by the same batch machinery as the field videos (plan -> benchmark -> assess -> render, axf_field_video).

Time on screen (D-mfv-13): a spin-up has thousands of 30-degree strokes, so the video shows strokes, each with a fixed
number of frames (the phases always visibly hand over):
  the first strokes in full (the start, slow), then strokes sampled evenly in TIME through the run-up (time-lapse,
  every skip marked), then the settled strokes in full. The panel states the time scale of every frame.
"""
import json
import math
import os

import numpy as np

PHASE_RGB = {'A': (0.85, 0.15, 0.12), 'B': (0.10, 0.60, 0.20), 'C': (0.12, 0.35, 0.85)}


def frame_schedule(S, m, nr, frames_per_stroke=8, max_frames=1800, full_start=24, full_end=12):
    """-> list of frame dicts (t, theta, state ...) and the shown strokes"""
    t, th = S['t_s'], S['theta_rad']
    stroke = 2 * math.pi / (m * nr)
    th0 = float(th[0])
    n_str = int((float(th[-1]) - th0) // stroke)
    budget = max(1, max_frames // frames_per_stroke)
    if n_str <= budget:
        shown = list(range(n_str))
    else:
        a, b = min(full_start, budget // 3), min(full_end, budget // 6)
        mid_n = max(budget - a - b, 0)
        # middle strokes evenly spaced in TIME between the end of the start block and the start of the end block
        t_a = float(np.interp(th0 + a * stroke, th, t))
        t_b = float(np.interp(th0 + (n_str - b) * stroke, th, t))
        ts = np.linspace(t_a, t_b, mid_n + 2)[1:-1]
        mids = sorted(set(int((float(np.interp(x, t, th)) - th0) // stroke) for x in ts))
        shown = sorted(set(range(a)) | set(mids) | set(range(n_str - b, n_str)))
    cols = [k for k in S if k not in ('t_s', 'theta_rad')]
    frames = []
    prev = None
    for s in shown:
        for j in range(frames_per_stroke):
            thj = th0 + (s + j / frames_per_stroke) * stroke
            tj = float(np.interp(thj, th, t))
            st = {k: float(np.interp(tj, t, S[k])) for k in cols}
            st.update(t_s=tj, theta_rad=thj, stroke=s, skipped=(s - prev - 1) if (prev is not None and j == 0
                                                                                   and s - prev > 1) else 0)
            frames.append(st)
        prev = s
    return frames, shown, n_str


def panels(frames, S, summary, out_dir, W, H, fps, i_max, m):
    """one PNG per frame: speed over the whole run with a cursor, phase currents around the moment, the numbers"""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    os.makedirs(out_dir, exist_ok=True)
    pw, ph = int(W * 0.40), int(H * 0.40)
    dpi = 100
    fig = plt.figure(figsize=(pw / dpi, ph / dpi), dpi=dpi)
    fig.patch.set_alpha(0.86)
    fs = max(6.0, H / 110.0)                              # fonts scale with the frame
    ax1 = fig.add_axes([0.10, 0.62, 0.87, 0.28])
    ax2 = fig.add_axes([0.10, 0.22, 0.87, 0.28])
    t, w = S['t_s'], S['omega_rad_s'] / (2 * math.pi)
    ax1.plot(t, w, color='0.25', lw=1.2)
    ax1.axhline(summary['speed_cmd_rps'], color='0.5', ls='--', lw=0.8)
    ax1.set_ylabel('rev/s', fontsize=fs)
    ax1.tick_params(labelsize=fs * 0.85)
    ax1.set_xlim(0, float(t[-1]))
    dot, = ax1.plot([], [], 'o', color='k', ms=4)
    title = ax1.set_title('', fontsize=fs, loc='left')
    lines = [ax2.plot([], [], color=PHASE_RGB[p], lw=1.3, label='phase %s' % p)[0] for p in 'ABC'[:m]]
    cur = ax2.axvline(0, color='k', lw=0.8)
    ax2.set_ylim(-0.05 * i_max, 1.15 * i_max)
    ax2.set_ylabel('A', fontsize=fs)
    ax2.set_xlabel('ms around now (oscilloscope, 3 strokes)', fontsize=fs * 0.9)
    ax2.tick_params(labelsize=fs * 0.85)
    ax2.legend(fontsize=fs * 0.9, loc='upper right', ncol=3, frameon=False)
    txt = fig.text(0.10, 0.02, '', fontsize=fs)
    stroke_s = None
    names = []
    for k, f in enumerate(frames):
        tj = f['t_s']
        dot.set_data([tj], [f['omega_rad_s'] / (2 * math.pi)])
        # oscilloscope window: 3 strokes at the present speed (or 20 ms when slow)
        win = min(0.02, 3 * (2 * math.pi / 12) / max(f['omega_rad_s'], 1e-6))
        sel = (t >= tj - win) & (t <= tj + win * 0.25)
        for p, ln in zip('ABC'[:m], lines):
            ln.set_data((t[sel] - tj) * 1e3, S['i_%s_a' % p][sel])
        ax2.set_xlim(-win * 1e3, win * 0.25 * 1e3)
        cur.set_xdata([0, 0])
        dt_frame = (frames[k + 1]['t_s'] - tj) if k + 1 < len(frames) and frames[k + 1]['skipped'] == 0 else None
        if dt_frame is None and k > 0:
            dt_frame = tj - frames[k - 1]['t_s']
        scale = (dt_frame * fps) if dt_frame else 0.0
        on = ''.join(p for p in 'ABC'[:m] if f['on_%s' % p] > 0.5) or '-'
        title.set_text('t = %.4f s    speed %.1f rev/s    phase on: %s' % (tj, f['omega_rad_s'] / (2 * math.pi), on))
        skip = '   TIME-LAPSE: skipped %d strokes' % f['skipped'] if f['skipped'] else ''
        txt.set_text('torque %.4f N m   load %.4f N m\n1 s of video = %.2f ms of motor time%s' % (
            f['torque_e_nm'], f['torque_load_nm'], scale * 1e3, skip))
        nm = 'panel_%05d.png' % k
        fig.savefig(os.path.join(out_dir, nm), dpi=dpi, transparent=False)
        names.append(nm)
    plt.close(fig)
    return names, (pw, ph)


def plan_spinup_video(manager, run_name, store, preset='standard', frames_per_stroke=8, max_frames=1800,
                      segment_frames=48, position='aligned', **over):
    """a MotorTransientRun -> batched video jobs (the field-video job script, shot layer 'spinup')"""
    from motors.custom import axf_field_video as V
    from motors.custom.axf_field_render import prepare_scene, colourbars
    row = next((r for r in manager.objectTables.get('MotorTransientRun', {}).values()
                if getattr(r, 'name', None) == run_name), None)
    if row is None:
        raise ValueError('no MotorTransientRun %r' % run_name)
    path = os.path.join(row.series_dir, row.series_file)
    import hashlib
    if hashlib.sha256(open(path, 'rb').read()).hexdigest() != row.series_sha256:
        raise ValueError('the series file does not match the row hash')
    S = dict(np.load(path))
    summary = dict(json.loads(row.summary_json), speed_cmd_rps=json.loads(row.summary_json)['speed_cmd_rps'])
    spec = V.spec_of(row.design_ref, position=position, preset=preset, layers=['materials'], segment_frames=
                     segment_frames, **over)
    q = spec['quality']
    store = os.path.abspath(store)
    # the machine scene of this design (the field result supplies geometry + machine description)
    plan0 = V.plan_video(manager, dict(spec, layers=['materials']), store)
    scene_path = plan0['scene']
    sc = json.load(open(scene_path))
    mc = sc['machine']
    m, nr = int(mc['phases']), int(mc['rotor_poles'])
    frames, shown, n_str = frame_schedule(S, m, nr, frames_per_stroke, max_frames)
    i_max = max(float(S['i_%s_a' % p].max()) for p in 'ABC'[:m]) or 1.0
    W, H = q['width'], q['height']
    pdir = os.path.join(store, 'spinup', '%s-%dx%d-f%d-m%d' % (run_name, W, H, frames_per_stroke, max_frames))
    names, (pw, ph) = panels(frames, S, summary, pdir, W, H, q['fps'], i_max, m)
    sd = os.path.dirname(scene_path)
    ov = os.path.join(pdir, 'overlay_%dx%d.png' % (W, H))
    ld = json.loads(row.load_json)
    load_txt = 'free spin' if not (ld.get('load_torque_out_nm') or ld.get('load_viscous_out') or
                                    ld.get('load_inertia_out')) else \
        'gearbox %g:1 (%.0f %%), output load %g N m, output inertia %g kg m^2' % (
            ld['gear_ratio'], 100 * ld['gear_eff'], ld['load_torque_out_nm'], ld['load_inertia_out'])
    V._overlay(ov, W, H, 'Spin-up from standstill: phases fire A, C, B by rotor angle (rotor turns against the '
                         'stator order)', '%s  -  %s  -  %s' % (row.design_ref, load_txt, 'glow = phase current'),
               None, ['MODEL: ' + '; '.join(json.loads(row.gaps_json)[:2])])

    def put(p):
        h = V._sha(p)
        dst = os.path.join(store, 'assets', h)
        if not os.path.exists(dst):
            import shutil
            shutil.copyfile(p, dst)
        return h
    base = {k: v for k, v in json.loads(open(os.path.join(store, 'jobs', plan0['jobs'][0], 'job.json')).read())[
        'assets'].items() if not k.startswith('overlay_')}
    base[os.path.basename(ov)] = put(ov)
    rig = dict(az_step_deg=V.RIG_AZ_STEP, el0_deg=V.RIG_EL0, el_step_deg=V.RIG_EL_STEP, distance_r=7.4, lens_mm=50,
               shift_x=0.2)
    n = len(frames)
    keys = [(0.0, -25.0, 30.0), (1.0, 25.0, 30.0)]
    st_keys = ('theta_rad', 'omega_rad_s', 't_s') + tuple('i_%s_a' % p for p in 'ABC'[:m]) + \
        tuple('on_%s' % p for p in 'ABC'[:m])
    states = [{k: round(f[k], 7) for k in st_keys} for f in frames]
    shot = dict(layer='spinup', mode='orbit', n_frames=n, window_deg=70.0, flux_lines=False, explode_m=0.0,
                rig=rig, electric_3d=False, cut_follows_camera=False, director=[list(k) for k in keys],
                path=V.director_path(keys, n), states=states, i_glow_a=i_max,
                theta_scene_offset=0.0, panel_size=[pw, ph])
    jobs = []
    for f0 in range(0, n, segment_frames):
        f1 = min(n, f0 + segment_frames)
        assets = dict(base, **{names[k]: put(os.path.join(pdir, names[k])) for k in range(f0, f1)})
        job = dict(schema='motor-field-video-job/1', blender_min=[3, 2], size=[W, H], fps=q['fps'],
                   engine=q['engine'], samples=q['samples'], frames=[f0, f1], shot=shot, assets=assets,
                   overlay=os.path.basename(ov), panels=names[f0:f1], keep_still=(f0 <= n // 2 < f1),
                   encode=dict(crf=q['crf'], preset=q['preset'], gop=max(1, f1 - f0)))
        b = json.dumps(job, sort_keys=True, indent=1).encode()
        h = V._sha_bytes(b)
        d = os.path.join(store, 'jobs', h)
        os.makedirs(d, exist_ok=True)
        if not os.path.exists(os.path.join(d, 'job.json')):
            open(os.path.join(d, 'job.json'), 'wb').write(b)
        jobs.append(h)
    spec2 = dict(spec, layers=['spinup'], mode='orbit', run=run_name, frames_per_stroke=frames_per_stroke,
                 max_frames=max_frames)
    cfg = V._sha_bytes(json.dumps(dict(spec=spec2, jobs=jobs), sort_keys=True).encode())
    return dict(spec=spec2, configuration_sha256=cfg, field_result=run_name, scene=scene_path,
                output_frames=n, duration_s=n / q['fps'], shots=[dict(layer='spinup', frames=n, segments=jobs)],
                jobs=jobs, store=store, strokes_total=n_str, strokes_shown=len(shown),
                texture_px=plan0.get('texture_px'))


def axf_spinup_video(manager, run='', preset='standard', frames_per_stroke='', max_frames='', render='no',
                     max_hours='', blender='', **_):
    """analysis motors-axf-spinup-video: plan + benchmark + assess the spin-up video of a MotorTransientRun;
    render='yes' renders it when the assessment is feasible"""
    from motors.custom import axf_field_video as V
    from materialsScience import field_results as FR
    if not run:
        return {'error': 'pass run (a MotorTransientRun name)'}
    try:
        plan = plan_spinup_video(manager, run, os.path.join(FR.results_dir(), 'video-store'), preset=preset or
                                 'standard', frames_per_stroke=int(frames_per_stroke or 8),
                                 max_frames=int(max_frames or 1800))
        b = V.benchmark_video(manager, plan, blender=blender or None)
        a = V.assess_video(manager, plan, b, max_hours=max_hours)
        out = dict(frames=plan['output_frames'], duration_s=plan['duration_s'], strokes_total=plan['strokes_total'],
                   strokes_shown=plan['strokes_shown'], assessment={k: a[k] for k in (
                       'status', 'estimated_hours', 'serial_hours', 'ideal_parallel_hours', 'workers', 'reason')})
        if str(render).lower() in ('yes', 'true', '1'):
            path = os.path.join(FR.results_dir(), '%s-%s.mp4' % (run, plan['configuration_sha256'][:12]))
            out['manifest'] = V.render_video(manager, plan, a, path, blender=blender or None)
            out['video'] = path
        return out
    except ValueError as e:
        return {'error': str(e)}
