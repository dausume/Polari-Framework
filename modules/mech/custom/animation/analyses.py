"""
@module mech.custom.animation.analyses

AnalysisDefinition entry points (seeded by mech.mech_animation_seed). Rendering runs in Blender as an external
engine (one process per segment job); everything else is plain Python. Outputs go outside the repo (`out`).
Rows written (existing Render rows, no new classes):
  RenderSourceModel    one per motion script revision: geometry_ref = script path, part_refs_json = body ids
  RenderSession        one per tree node: mode 'record', motion_source 'motion-script replay', size/fps/frames
  RenderRecordingJob   one per node video and per aggregate: status, plan_json (shots + guarantee results),
                       completed_images (frames), artifact_manifest_json (video, segments, stills, sha256, bytes)
  RenderPartAsset      one per body: display mesh ref + hash, triangles; transform_group / visibility_group set to the
                       finished sub-assembly it belongs to (grouping_certified only for those rigid groups, asi-3);
                       physical_geometry_usable False always
"""
import hashlib
import json
from pathlib import Path

PRESETS = {
    # encoder settings chosen by measurement (ASSEMBLY_ANIMATION_R1.md): x264 'REALTIME' made 2.5x larger files for
    # no time saved; CRF LOW (26) with 'GOOD' keeps the panel text sharp at a third of the 'MEDIUM' (23) size
    # standard runs at 15 fps: assembly motions are slow; 24 -> 20 fps brought the cubby under 5 MB, and 15 fps the
    # shelf unit (with its mandatory nut / screw / jig close-ups) under 25 MB at r3; r6 (477 jig bodies) needed 12 fps
    'draft': dict(width=960, height=540, fps=12, aa='FXAA', crf='LOW', preset='GOOD', max_node_s=120.0),
    # r12/r13 (838-1123 steps): repeats x8, riser fit / remove x8, nodes fitted into 120 s, roll-calls capped at 10 s keep the
    # whole video near 24 min (bench turns never below 1.5 s of motion)
    'standard': dict(width=1280, height=720, fps=12, aa='8', crf='VERYLOW', preset='GOOD', max_node_s=120.0, repeat_speed=8.0,
                     kind_speed={'riser-fit': 8.0, 'riser-remove': 8.0}, roll_max_s=10.0),
    'final': dict(width=1920, height=1080, fps=24, aa='16', crf='MEDIUM', preset='GOOD', max_node_s=240.0),
}


def _settings(preset, **over):
    if preset not in PRESETS:
        raise ValueError('unknown preset %r (draft, standard, final)' % preset)
    s = dict(PRESETS[preset])
    s.update({k: v for k, v in over.items() if v not in (None, '')})
    return s


def validate_motion(manager=None, script='', **_):
    """mech-assembly-motion-validate: load + validate; the pose-chain errors; the tree."""
    from mech.custom.animation import script as sc, timeline as tl
    try:
        s, _f = sc.load(script)
    except sc.ScriptError as e:
        return dict(ok=False, refused=e.code, error=str(e))
    errors, _p = tl.check_chain(s)
    nodes = tl.node_tree(s)
    return dict(ok=True, assembly=s['assembly'], revision=s.get('revision'), bodies=len(s['bodies']), steps=len(s['steps']),
                script_errors=errors, nodes={k: dict(title=v['title'], parent=v['parent'], steps=v['steps'], copies=v['copies'])
                                             for k, v in nodes.items()})


def plan_animation(manager=None, script='', out='', preset='standard', **_):
    """mech-assembly-animation-plan: timelines, shots and guarantee results, render jobs written (nothing rendered)."""
    from mech.custom.animation import script as sc
    from mech.custom.animation.plan import Planner
    from mech.custom.animation.tree import DEFAULT_OUT
    try:
        s, f = sc.load(script)
    except sc.ScriptError as e:
        return dict(ok=False, refused=e.code, error=str(e))
    pl = Planner(s, f, Path(out or DEFAULT_OUT), _settings(preset), script_path=script, manager=manager)
    plan = pl.plan()
    return dict(ok=True, jobs=len(pl.jobs), nodes={nid: dict(
        title=nd['title'], duration_s=round(nd['duration_s'], 2), grade=nd['grade'],
        shots=[dict(segment=g['id'], type=(g.get('shot') or {}).get('type'), guarantee=(g.get('shot') or {}).get('guarantee'),
                    cutaway=(g.get('shot') or {}).get('cutaway')) for g in nd['segments'] if g.get('shot')])
        for nid, nd in plan.items()})


def assembly_animation(manager=None, script='', out='', preset='standard', workers=2, max_node_s=None, **_):
    """mech-assembly-animation: script -> per-node videos (segments, stills) + rows."""
    from mech.custom.animation import script as sc
    from mech.custom.animation import tree
    try:
        sc.load(script)
    except sc.ScriptError as e:
        return dict(ok=False, refused=e.code, error=str(e))
    try:
        idx = tree.run(script, out or None, _settings(preset, max_node_s=max_node_s), workers=int(workers or 2), manager=manager)
    except RuntimeError as e:
        return dict(ok=False, error=str(e))
    rows = write_rows(manager, idx) if manager is not None else []
    root = Path(idx['root'])
    vids = {}
    for nid, n in idx['nodes'].items():
        nj = json.loads((root / n['dir'] / 'node.json').read_text())
        vids[nid] = dict(video=str(root / n['dir'] / 'video.mp4'), stills=str(root / n['dir'] / 'stills'),
                         bytes=nj['video']['bytes'], duration_s=nj['video']['duration_s'], frames=nj['video']['n_frames'], grade=nj['grade'],
                         guarantee_failures=[g['id'] for g in nj['segments'] if g.get('shot') and not (g['shot'].get('guarantee') or {}).get('ok', True)])
    return dict(ok=True, index=str(root / 'index.json'), nodes=vids, nodes_built=idx['nodes_built'], nodes_reused=idx['nodes_reused'],
                jobs=idx['jobs'], rows=rows, note='Replay of the recorded motion; display meshes only.')


def video_aggregate(manager=None, index='', out='', node='', descendants=True, steps='', step_range='', states='',
                    fastening_only=False, **_):
    """mech-assembly-video-aggregate: one video from any selection of the tree, by stream copy of segments."""
    from mech.custom.animation import mp4, tree

    def lst(v):
        if isinstance(v, (list, tuple)):
            return list(v)
        v = str(v or '').strip()
        if not v:
            return None
        return json.loads(v) if v.startswith('[') else [x.strip() for x in v.split(',') if x.strip()]
    rng = lst(step_range)
    try:
        r = tree.aggregate(index, out or str(Path(index).parent / 'aggregate.mp4'), node=node or None,
                           descendants=descendants not in (False, 'false', '0', 0), steps=lst(steps),
                           step_range=tuple(int(x) for x in rng) if rng else None, states=lst(states),
                           fastening_only=fastening_only in (True, 'true', '1', 1))
    except (tree.AggregateError, mp4.ConcatError) as e:
        return dict(ok=False, refused=e.code, error=str(e))
    if manager is not None:
        from mech import mech_visualization_basis as rows
        from mech.custom.visualization.engine import save
        idx = json.loads(Path(index).read_text())
        sess = 'anim:%s@%s:main' % (idx['assembly'], str(idx['revision'])[:12])
        save(manager, rows.RenderRecordingJob, dict(name=sess + ':aggregate:' + r['sha256'][:16], session_ref=sess,
                                                     configuration_sha256=r['sha256'], status='complete',
                                                     plan_json=json.dumps(dict(title=r['title'], segments=r['segments'])),
                                                     completed_images=r['info']['n_frames'],
                                                     artifact_manifest_json=json.dumps([dict(file=r['file'], sha256=r['sha256'], bytes=r['info']['bytes'])]),
                                                     error=''))
    return dict(ok=True, **r)


def write_rows(manager, idx):
    from mech import mech_visualization_basis as rows
    from mech.custom.visualization.engine import save
    from mech.custom.animation import script as sc
    root = Path(idx['root'])
    s, f = sc.load(idx['script'])
    rev = str(idx['revision'])[:12]
    model = 'anim:%s@%s' % (idx['assembly'], rev)
    written = []
    save(manager, rows.RenderSourceModel, dict(name=model, geometry_ref=idx['script'],
                                                source_sha256=hashlib.sha256(Path(idx['script']).read_bytes()).hexdigest(),
                                                part_refs_json=json.dumps([b['id'] for b in s['bodies']])))
    written.append('RenderSourceModel:' + model)
    group = {}
    subs = {x['id']: x for x in s.get('subassemblies') or []}
    from mech.custom.animation.timeline import _members
    for sid in subs:
        for m in _members(subs, sid):
            group.setdefault(m, sid)   # innermost listed first wins only if listed first; outer groups overwrite below
    from mech.custom.animation.meshes import MeshCache
    cache = MeshCache(f)
    for b in s['bodies']:
        m = cache.get(b['mesh'])
        g = group.get(b['id'], '')
        save(manager, rows.RenderPartAsset, dict(name=model + ':' + b['id'], model_ref=model, source_sha256=m['sha256'], part_ref=b['id'],
                                                  level_ref='full', asset_ref=str(Path(idx['store']) / 'meshes' / (m['sha256'] + '.stl')),
                                                  triangles=int(len(m['tris'])), geometry_bytes=int(m['tris'].nbytes), download_bytes=0,
                                                  material_ref=str(b.get('material') or ''), transform_group=g, visibility_group=g,
                                                  grouping_certified=bool(g), physical_geometry_usable=False))
    written.append('RenderPartAsset x %d' % len(s['bodies']))
    for nid, n in idx['nodes'].items():
        nj = json.loads((root / n['dir'] / 'node.json').read_text())
        sess = model + ':' + nid
        job = sess + ':' + nj['node_sha256'][:16]
        st = nj['settings']
        save(manager, rows.RenderSession, dict(name=sess, model_ref=model, source_sha256=nj['node_sha256'], simulation_ref='',
                                                recording_ref=job, simulation_revision=str(idx['revision']),
                                                renderer_revision='blender %s workbench' % (next(iter(nj['segments']))['render'].get('blender', '3.6')),
                                                rendering_materials_revision='core-material appearance sections', mode='record',
                                                motion_source='motion-script replay', level_ref='full', aggregation='instances',
                                                resource_ref='conservative-desktop', fps=st['fps'], width=st['width'], height=st['height'],
                                                frame_start=1, frame_end=nj['video']['n_frames'], frame_step=1, samples=0, enabled=True))
        arts = [dict(kind='video', file=str(root / n['dir'] / 'video.mp4'), sha256=nj['video']['sha256'], bytes=nj['video']['bytes'])]
        arts += [dict(kind='segment', id=g['id'], file=str(root / n['dir'] / g['file']), sha256=g['result_sha256'], bytes=g['bytes']) for g in nj['segments']]
        shots = [dict(segment=g['id'], shot=g.get('shot')) for g in nj['segments'] if g.get('shot')]
        save(manager, rows.RenderRecordingJob, dict(name=job, session_ref=sess, configuration_sha256=nj['node_sha256'], status='complete',
                                                     plan_json=json.dumps(dict(node=nid, grade=nj['grade'], shots=shots), default=str),
                                                     completed_images=nj['video']['n_frames'], artifact_manifest_json=json.dumps(arts), error=''))
        written += ['RenderSession:' + sess, 'RenderRecordingJob:' + job]
    return written
