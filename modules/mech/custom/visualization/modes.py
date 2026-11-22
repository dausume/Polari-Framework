"""Pure Python display planner. No simulation geometry or material property writes."""
import hashlib
import json
import math

MODES = ('realtime', 'record', 'playback')
AGGREGATIONS = ('none', 'rigid-material', 'instances', 'material-snapshot')


def number(value, name, minimum=0, integer=False):
    if isinstance(value, bool) or not isinstance(value, (float, int)) or not math.isfinite(value) or value < minimum:
        raise ValueError(f'{name} must be a finite number >= {minimum}')
    if integer and value != int(value):
        raise ValueError(f'{name} must be an integer')
    return value


def plan_session(session, levels, assets, overrides, cameras, source, recording=None):
    """Select actual assets, never predict triangle counts from target ratios.

    Batching reduces display shapes/draws only; source simulation bodies remain
    separate. Rigid grouping requires identical motion and visibility lifetimes.
    Instancing retains a per-occurrence transform/visibility slot.
    """
    s = dict(session)
    if s['mode'] not in MODES or s['aggregation'] not in AGGREGATIONS:
        raise ValueError('Unknown execution mode or aggregation')
    if s['mode'] == 'playback':
        if not recording or recording.get('status') != 'complete':
            raise ValueError('Select a completed recording for playback')
        manifest = json.loads(recording['artifact_manifest_json'])
        if not manifest:
            raise ValueError('The completed recording has no output frames')
        for key in ('fps','width','height'):
            number(s[key], key, 1, True)
        result = dict(schema='polari.render-plan.v1', session=s, recording_ref=recording['name'],
                      recording_sha256=recording['configuration_sha256'],
                      media_manifest_sha256=hashlib.sha256(recording['artifact_manifest_json'].encode()).hexdigest(),
                      assets=[], batches=[], cameras=[], steps=0, output_frames=len(manifest),
                      triangles=0, source_parts=0, render_shapes=0, draw_calls=0, geometry_bytes=0, download_bytes=0)
        result['configuration_sha256'] = hashlib.sha256(json.dumps(result,sort_keys=True,allow_nan=False).encode()).hexdigest()
        return result
    if s['motion_source'] not in ('simulation', 'prescribed'):
        raise ValueError('motion_source must be simulation or prescribed')
    if not s.get('model_ref') or len(s.get('source_sha256', '')) != 64:
        raise ValueError('A full source model reference and SHA256 are required')
    try:
        int(s['source_sha256'], 16)
    except ValueError:
        raise ValueError('Invalid source SHA256') from None
    for key in ('fps', 'width', 'height', 'frame_step', 'samples'):
        number(s[key], key, 1, True)
    for key in ('frame_start', 'frame_end'):
        number(s[key], key, 0, True)
    if s['frame_end'] < s['frame_start']:
        raise ValueError('Frame end precedes start')
    if s['aggregation'] == 'material-snapshot' and s['frame_start'] != s['frame_end']:
        raise ValueError('Material-only merging is restricted to a single static frame')
    level_map = {x['name']: x for x in levels}
    for level in levels:
        ratio = number(level['target_ratio'], 'target_ratio', 0)
        if not 0 < ratio <= 1 or level.get('physical_geometry_usable'):
            raise ValueError('Render levels are display-only policies with ratio (0, 1]')
    if s['level_ref'] not in level_map:
        raise ValueError('Unknown default fidelity level')
    choices = {}
    for o in overrides:
        if o['session_ref'] != s['name']:
            continue
        if o['part_ref'] in choices or o['level_ref'] not in level_map:
            raise ValueError('Duplicate override or unknown fidelity level')
        choices[o['part_ref']] = o['level_ref']
    available = {}
    for a in assets:
        if a['model_ref'] != s['model_ref'] or a['source_sha256'] != s['source_sha256']:
            continue
        key = (a['part_ref'], a['level_ref'])
        if key in available:
            raise ValueError('Duplicate render asset for occurrence/level')
        available[key] = a
    parts = sorted(json.loads(source['part_refs_json']))
    if source['name'] != s['model_ref'] or source['source_sha256'] != s['source_sha256'] or not source.get('geometry_ref'):
        raise ValueError('Session must reference the exact authoritative full model')
    if len(set(parts)) != len(parts):
        raise ValueError('Duplicate source occurrence IDs')
    if not parts:
        raise ValueError('No render assets registered for this exact source model')
    if set(choices) - set(parts):
        raise ValueError('Override references an unknown source occurrence')
    selected, groups = [], {}
    for part in parts:
        level = choices.get(part, s['level_ref'])
        a = available.get((part, level))
        if a is None:
            raise ValueError(f'{part}: {level} asset has not been built; generate from source first')
        if a.get('physical_geometry_usable') or not a.get('asset_ref'):
            raise ValueError('Display asset must be identified and excluded from physics inputs')
        for k in ('triangles', 'geometry_bytes', 'download_bytes'):
            number(a[k], k, 1, True)
        selected.append(dict(a))
        kind = s['aggregation']
        if kind == 'instances':
            key = ('instances', a['asset_ref'], a['material_ref'])
        elif kind == 'material-snapshot':
            key = ('snapshot', a['material_ref'])
        elif kind == 'rigid-material' and a.get('grouping_certified') and a.get('transform_group') and a.get('visibility_group'):
            key = ('rigid', a['transform_group'], a['visibility_group'], a['material_ref'])
        else:
            key = ('part', part)
        groups.setdefault(key, []).append(part)
    chosen_cameras = [dict(c) for c in cameras if c['session_ref'] == s['name'] and c['enabled']]
    if len({c['name'] for c in chosen_cameras}) != len(chosen_cameras):
        raise ValueError('Duplicate camera names')
    for c in chosen_cameras:
        for key in ('x_m','y_m','z_m','target_x_m','target_y_m','target_z_m'):
            number(c[key], key, -1e9)
        number(c['lens_mm'], 'lens_mm', 1)
        if all(c[k+'_m'] == c['target_'+k+'_m'] for k in ('x','y','z')):
            raise ValueError('Camera position and target must differ')
    if s['mode'] == 'record' and not chosen_cameras:
        raise ValueError('Position at least one camera before recording')
    frames = (s['frame_end'] - s['frame_start']) // s['frame_step'] + 1
    # Joining does not reduce triangles; instancing shares buffers only when the
    # same asset is explicitly referenced. Count every instance's rendered tris.
    unique = {a['asset_ref']: a for a in selected} if s['aggregation'] == 'instances' else {a['part_ref']: a for a in selected}
    result = {'schema':'polari.render-plan.v1', 'session':s, 'assets':selected,
              'batches':[{'kind':k[0], 'key':list(k[1:]), 'part_refs':v} for k,v in groups.items()],
              'cameras':sorted(chosen_cameras, key=lambda c:c['name']),
              'level_policies':[level_map[k] for k in sorted({a['level_ref'] for a in selected})],
              'steps':frames, 'capture_fps':s['fps']/s['frame_step'], 'output_frames':frames*len(chosen_cameras),
              'triangles':sum(a['triangles'] for a in selected), 'source_parts':len(parts),
              'render_shapes':len(groups), 'draw_calls':len(groups),
              'geometry_bytes':sum(a['geometry_bytes'] for a in unique.values()),
              'download_bytes':sum(a['download_bytes'] for a in unique.values()),
              'simulation_geometry':'authoritative-full-source', 'clearance_validation':'not_applicable',
              'recording_retention':'one-state-and-one-camera-frame-at-a-time'}
    result['configuration_sha256'] = hashlib.sha256(json.dumps(result, sort_keys=True, separators=(',',':'), allow_nan=False).encode()).hexdigest()
    return result


def assess(plan, budget, benchmarks):
    """Measured configuration/device evidence wins; missing evidence stays unknown.

    Budgets are tunable policy, not a universal average-computer guarantee. Offline
    recording removes the realtime deadline, not RAM/GPU/disk requirements.
    """
    s = plan['session']; mode = s['mode']; blockers = []; missing = []; advice = []
    for key in ('ram_available_mib','gpu_available_mib','disk_available_mib','max_hours'):
        number(budget[key], key, -1)
    for key in ('max_triangles','max_draw_calls','max_pixels','max_download_mib'):
        number(budget[key], key, 1)
    h = number(budget['headroom'], 'headroom', 0)
    if h >= 1:
        raise ValueError('Headroom must be less than one')
    matching = [b for b in benchmarks if b['configuration_sha256'] == plan['configuration_sha256'] and b['resource_ref'] == budget['name'] and b.get('observed_at')]
    b = max(matching, key=lambda b:b['observed_at']) if matching else {}
    count=b.get('frame_count',0)
    if not b or isinstance(count,bool) or not isinstance(count,(int,float)) or not math.isfinite(count) or count < 30 or count!=int(count):
        b = {}; missing.append('Measure at least 30 representative frames on the target device')
    if not s.get('renderer_revision'):
        missing.append('Pin the renderer revision before measuring')
    if mode!='playback':
        if not s.get('rendering_materials_revision'):missing.append('Pin the rendering material revision before measuring')
        if s['motion_source']=='simulation' and (not s.get('simulation_ref') or not s.get('simulation_revision')):
            missing.append('Bind the full-fidelity simulation and its input revision')
    def measured(key):
        v = b.get(key, -1)
        return isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v) and v >= 0
    def memory(metric, capacity):
        if not measured(metric) or budget[capacity] < 0:
            missing.append(f'Missing {metric} or available memory budget')
        elif b[metric] > budget[capacity]*(1-h):
            blockers.append(f'{metric} exceeds available memory with {h:.0%} headroom')
    if mode == 'playback':
        memory('playback_peak_ram_mib', 'ram_available_mib');memory('playback_peak_gpu_mib','gpu_available_mib')
        if not measured('playback_p95_ms'):
            missing.append('Measure decoding/display of the finished recording')
        elif b['playback_p95_ms'] > 1000/s['fps']*(1-h):
            blockers.append('Recorded playback misses the frame deadline with headroom')
        advice.append('Playback reads finished media; it does not load the simulation or render meshes')
    else:
        memory('peak_ram_mib', 'ram_available_mib');memory('peak_gpu_mib','gpu_available_mib')
    hours = disk = -1
    if mode == 'realtime':
        for metric, limit in [('triangles','max_triangles'),('draw_calls','max_draw_calls')]:
            if plan[metric] > budget[limit]:blockers.append(f'{metric} exceeds realtime policy budget')
        if s['width']*s['height'] > budget['max_pixels']:blockers.append('Output resolution exceeds realtime pixel budget')
        if plan['download_bytes']/1024**2 > budget['max_download_mib']:blockers.append('Download exceeds realtime asset budget')
        if not measured('realtime_p95_ms'):
            missing.append('Measure end-to-end p95, including full simulation work when enabled')
        elif b['realtime_p95_ms'] > 1000/s['fps']*(1-h):
            blockers.append('Realtime p95 misses the frame deadline with headroom')
        advice.append('Reduce display level/resolution, instance repeats, or batch certified rigid groups; if the full solver is too slow, record offline')
    elif mode == 'record':
        if measured('render_seconds_per_frame') and (s['motion_source']=='prescribed' or measured('simulation_seconds_per_step')):
            hours = (plan['output_frames']*b['render_seconds_per_frame'] + plan['steps']*(b.get('simulation_seconds_per_step',0) if s['motion_source']=='simulation' else 0))/3600
            if budget['max_hours'] >= 0 and hours > budget['max_hours']:blockers.append('Estimated recording time exceeds the configured time allowance')
        else:missing.append('Measure render time per camera frame and full solver time per output step')
        if measured('bytes_per_image'):
            disk = plan['output_frames']*b['bytes_per_image']/1024**2
            if budget['disk_available_mib'] < 0:missing.append('Available output disk space is unknown')
            elif disk > budget['disk_available_mib']*(1-h):blockers.append('Image sequence exceeds available disk with headroom')
        else:missing.append('Measure output image size for disk estimate')
        advice.append('Render every preset camera from one state, write frames, then release that state; no full animation geometry cache')
    if b.get('context_losses',0)>0:blockers.append('Benchmark lost its graphics context')
    status = 'not-recommended' if blockers else ('unassessed' if missing else 'feasible-on-measured-device')
    return dict(mode=mode,status=status,triangles=plan['triangles'],draw_calls=plan['draw_calls'],source_parts=plan['source_parts'],render_shapes=plan['render_shapes'],output_frames=plan['output_frames'],estimated_hours=hours,estimated_disk_mib=disk,reason='; '.join(blockers+missing) or 'Within configured budgets and measured deadlines with headroom',advice='; '.join(advice),evidence=b.get('name','No matching device/configuration benchmark'))


def recording_steps(plan):
    """Lazy schedule: the consumer holds at most one full simulation state."""
    if plan['session']['mode'] != 'record':raise ValueError('Not a recording plan')
    s=plan['session']
    for frame in range(s['frame_start'], s['frame_end']+1, s['frame_step']):
        yield {'frame':frame, 'time_s':frame/s['fps'], 'cameras':plan['cameras']}
