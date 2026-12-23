"""
@module mech.custom.animation.multibody_job

mj-12 (Dustin 2026-12-22): a multibody RECORDING (materialsScience.engines.mujoco_engine, multibody-recording/1)
rendered offline by the same Blender job the assembly animations use ('assembly-render-job/1', blender_job.py): one
frame per recorded frame, each body at its recorded pose with its own STL (the world's assets: the meshes the CAD
side exported), the camera of each frame from a RenderSession's camera SCHEDULE over its RenderCamera rows (one camera
throughout, or cameras switched while stepping).

  spec(recording, world, cameras, schedule, settings=None, colours=None) -> {ok, spec, job_sha256} | {ok False, ...}
  write(spec, store) -> job sha256 (store/jobs/<sha>/job.json, meshes copied to store/meshes/<sha>.stl)

Units: the job is in millimetres (the STL's own unit, as the assembly jobs); the recording is in metres, z-up.
"""
import hashlib
import json
import os
from pathlib import Path
from types import SimpleNamespace

from mech.custom.animation import appearance as ap
from mech.custom.animation import panels
from mech.custom.animation import plan as pl


def _refuse(msg, knob=None):
    out = {'ok': False, 'error': msg}
    if knob:
        out['suggestion'] = {'knob': knob}
    return out


def _binary_stl(p):
    """the bytes of p as a binary STL (the Blender loader reads binary only; an ASCII one is converted, as plan.py
    does for the assembly jobs)"""
    import struct
    import tempfile
    from mech.custom.animation.meshes import read_stl, write_stl
    raw = Path(p).read_bytes()
    if len(raw) >= 84 and 84 + 50 * struct.unpack('<I', raw[80:84])[0] == len(raw):
        return raw
    with tempfile.TemporaryDirectory() as d:
        t = Path(d) / 'm.stl'
        write_stl(t, read_stl(p))
        return t.read_bytes()


def _cam_at(t, schedule):
    """the camera whose range [t0_s, t1_s) holds t (half-open: at a switch time the next camera shows; the last
    range also holds its own end, so a schedule ending at the run's end covers its last frame)"""
    end = max(float(e['t1_s']) for e in schedule)
    for e in schedule:
        t0, t1 = float(e['t0_s']), float(e['t1_s'])
        if t0 - 1e-9 <= t < t1 - 1e-9 or (t1 == end and abs(t - end) <= 1e-9):
            return e['camera']
    return None


def spec(recording, world, cameras, schedule, settings=None, colours=None, meta=None):
    """recording: multibody-recording/1. world: the MultibodyModelDefinition's world {template, context, assets}.
    cameras: {name: RenderCamera-like (x_m .. target_z_m, lens_mm)}. schedule: [{t0_s, t1_s, camera}] covering every
    recorded frame. colours: {body: (r, g, b) sRGB} (default: the structure colour)."""
    if not recording or recording.get('format') != 'multibody-recording/1':
        return _refuse('no multibody-recording/1 to render', 'run.record_fps')
    if not schedule:
        return _refuse('the session has no camera schedule: an offline render needs a camera for every frame',
                       'RenderSession.camera_schedule_json')
    missing = sorted({e['camera'] for e in schedule} - set(cameras))
    if missing:
        return _refuse('the schedule names cameras the session does not hold: %s' % ', '.join(missing), 'RenderCamera')
    lenses = {float(cameras[e['camera']].lens_mm) for e in schedule}
    if len(lenses) > 1:
        return _refuse('the scheduled cameras have different lenses (%s mm): one job has one lens; split the '
                       'session or give the cameras one lens' % ', '.join('%g' % x for x in sorted(lenses)),
                       'RenderCamera.lens_mm')
    ctx, assets = world.get('context') or {}, world.get('assets') or {}
    mesh_file = {m['name']: m['file'] for m in ctx.get('meshes') or []}
    body_mesh = {b['name']: (b.get('geom') or {}).get('mesh') for b in ctx.get('bodies') or []}
    meshes, bodies, palette, pal_ix, blobs = {}, [], [], {}, {}
    for b in recording['bodies']:
        f = mesh_file.get(body_mesh.get(b))
        p = assets.get(f) if f else None
        if not p or not os.path.isfile(p):
            return _refuse('body %s has no mesh file in the world\'s assets (%s)' % (b, f), 'world.assets')
        data = _binary_stl(p)
        sha = hashlib.sha256(data).hexdigest()
        meshes[sha[:16]] = sha
        blobs[sha] = data
        c = tuple((colours or {}).get(b) or ap.resolve(None, 'structure')[0])
        if c not in pal_ix:
            pal_ix[c] = len(palette)
            palette.append(list(c))
        bodies.append([b, sha[:16]])
    frames, n = [], len(recording['frames'])
    for k, fr in enumerate(recording['frames']):
        cam = _cam_at(fr[0], schedule)
        if cam is None:
            return _refuse('no scheduled camera at t = %s s (frame %d)' % (fr[0], k), 'RenderSession.camera_schedule_json')
        c = cameras[cam]
        s = [[i, 1] + [round(v * 1000.0, 6) for v in pose[:3]] + [round(v, 9) for v in pose[3:]]
             + [pal_ix[tuple((colours or {}).get(b) or ap.resolve(None, 'structure')[0])]]
             for i, (b, pose) in enumerate(zip(recording['bodies'], fr[1:]))]
        frames.append(dict(c=[[round(float(c.x_m) * 1000, 6), round(float(c.y_m) * 1000, 6), round(float(c.z_m) * 1000, 6)],
                              [round(float(c.target_x_m) * 1000, 6), round(float(c.target_y_m) * 1000, 6),
                               round(float(c.target_z_m) * 1000, 6)]], s=s, cam=cam))
    cfg = dict(pl.SETTINGS, fps=recording['fps'], **(settings or {}))
    fake = SimpleNamespace(cfg=cfg, size=(panels.view_w(cfg['width']), cfg['height']), up=(0, 0, 1))
    sp = pl.Planner.base_spec(fake, 'multibody', n, dict(meta or {}, by='mech.custom.animation.multibody_job'))
    sp['render']['lens_mm'] = lenses.pop()
    sp.update(meshes=meshes, bodies=bodies, palette=palette,
              frames=[{k: v for k, v in f.items() if k != 'cam'} for f in frames],
              stills=sorted({0, n - 1} | {k for k in range(1, n) if frames[k]['cam'] != frames[k - 1]['cam']}))
    sp['meta']['cameras'] = [f['cam'] for f in frames]
    return {'ok': True, 'spec': sp, 'job_sha256': hashlib.sha256(pl.canon(sp).encode()).hexdigest(),
            'mesh_bytes': blobs}


def write(result, store):
    """Write a spec() result into a Blender job store: store/jobs/<sha>/job.json + store/meshes/<sha>.stl."""
    store = Path(store)
    for sha, data in result['mesh_bytes'].items():
        dst = store / 'meshes' / (sha + '.stl')
        if not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
    data = pl.canon(result['spec']).encode()
    j = store / 'jobs' / result['job_sha256'] / 'job.json'
    j.parent.mkdir(parents=True, exist_ok=True)
    j.write_bytes(data)
    return result['job_sha256']


def from_session(manager, session):
    """A RenderSession bound to a multibody run -> spec(): session.model_ref names the MultibodyModelDefinition (its
    last result's recording, its world), the session's RenderCamera rows (session_ref) are the cameras, its
    camera_schedule_json the schedule, its fps / width / height the job's."""
    t = getattr(manager, 'objectTables', {}) or {}
    s = next((r for r in (t.get('RenderSession') or {}).values() if getattr(r, 'name', '') == session), None)
    if s is None:
        return _refuse("no RenderSession named '%s'" % session)
    w = next((r for r in (t.get('MultibodyModelDefinition') or {}).values()
              if getattr(r, 'name', '') == getattr(s, 'model_ref', '')), None)
    if w is None:
        return _refuse("session %s: model_ref '%s' is not a MultibodyModelDefinition" % (session, s.model_ref),
                       'RenderSession.model_ref')
    rec = json.loads(getattr(w, 'last_result_json', '') or '{}').get('recording')
    if rec and float(getattr(s, 'fps', 0) or 0) and float(s.fps) != float(rec['fps']):
        return _refuse('session %s plays at %s fps but run %s was recorded at %s fps: record at the session\'s fps'
                       % (session, s.fps, w.name, rec['fps']), 'run.record_fps')
    cams = {c.name: c for c in (t.get('RenderCamera') or {}).values()
            if getattr(c, 'session_ref', '') == session and getattr(c, 'enabled', True)}
    return spec(rec, json.loads(w.world_json or '{}'), cams, json.loads(getattr(s, 'camera_schedule_json', '') or '[]'),
                settings=dict(width=int(s.width), height=int(s.height)),
                meta=dict(session=session, model=w.name, source_sha256=getattr(s, 'source_sha256', '')))
