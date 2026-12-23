"""
@module materialsScience.engines.mujoco_engine

mj-11 (suite AI-Notes/plans/MUJOCO_INTEGRATION_PLAN.md): the multibody engine family. A WORLD is a jinja-script MJCF
template (an annotated working file, polariFiles.jinja_script tag schema) plus the context it is rendered over; a
MultibodyModelDefinition row holds both (its `world` section) and how to run it (its `run` section). Two engines, one
calling convention (ENGINE_REGISTRY[key](inputs) -> {ok, ...}):

  multibody.mjcf-render   render the world's MJCF: {xml, provenance}. Needs nothing beyond Jinja2.
  multibody.mujoco-world  render it and RUN it in MuJoCo for duration_s; report every recorded body's start and end
                          pose, its displacement and turn, its contact normal sum against its weight. Needs mujoco
                          (capability(): importable here, or the mj-1 worker).

The engine interprets nothing: it says where the bodies went. Verdicts (seated, tips, ...) belong to the analysis that
derived the world (mech.custom.step_settle for assembly steps).

TRUST. The template is named by a row, and rows are editable through the API, so: the template path must resolve
inside a templates/mujoco/ folder of the framework (modules/*/templates/mujoco/ or materialsScience/templates/mujoco/),
end in .xml, and is rendered SANDBOXED; asset paths must be mesh files (.stl .obj .msh). The template's sha256, the
context's, the rendered MJCF's, and the jinja2 / mujoco versions travel on every result.

inputs (the template's section_map puts them there):
  template    'modules/mech/templates/mujoco/assembly_scene.xml' (relative to the framework root) or absolute
  context     {...} the keys the template needs (a missing one is refused by name)
  assets      {file name in the MJCF: path on disk}
  duration_s  seconds of simulated time (mujoco-world)
  record      [body name] to report; empty = every body with a free joint
  record_fps  frames per simulated second to RECORD (mj-12): the result's `recording`, which Polari's 3D views replay
"""
import glob
import hashlib
import json
import math
import os

ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))
MESH_SUFFIXES = ('.stl', '.obj', '.msh')
G0 = 9.80665


def template_roots():
    return sorted({os.path.realpath(p) for p in glob.glob(os.path.join(ROOT, 'modules', '*', 'templates', 'mujoco'))
                   + glob.glob(os.path.join(ROOT, 'materialsScience', 'templates', 'mujoco'))})


def capability():
    try:
        import mujoco
        return {'available': True, 'engine': 'mujoco', 'version': mujoco.__version__,
                'render': {'available': True}, 'run': {'available': True}}
    except ImportError:
        return {'available': False, 'engine': 'mujoco', 'render': {'available': True}, 'run': {'available': False},
                'suggestion': {'knob': 'engine host', 'action': 'run on the mj-1 MuJoCo worker, or in a scratch '
                               'container with mujoco-core installed (Apache-2.0)'}}


def _sha(b):
    return hashlib.sha256(b if isinstance(b, bytes) else b.encode()).hexdigest()


def _template_path(ref):
    if not ref or not isinstance(ref, str):
        return None, 'no template named'
    p = os.path.realpath(ref if os.path.isabs(ref) else os.path.join(ROOT, ref))
    if not p.endswith('.xml'):
        return None, 'a world template is an annotated MJCF (.xml): %s' % ref
    if not any(p.startswith(r + os.sep) for r in template_roots()):
        return None, ('template %s is outside the framework\'s templates/mujoco/ folders (%s): a row may only name '
                      'a template the framework ships' % (ref, ', '.join(os.path.relpath(r, ROOT) for r in template_roots())))
    if not os.path.isfile(p):
        return None, 'template %s not found' % ref
    return p, None


def render(inputs):
    """multibody.mjcf-render (module doc)."""
    import jinja2
    from polariFiles import jinja_script as js
    path, err = _template_path(inputs.get('template'))
    if err:
        return {'ok': False, 'error': err, 'suggestion': {'knob': 'world.template'}}
    ctx = inputs.get('context')
    if not isinstance(ctx, dict):
        return {'ok': False, 'error': 'world.context must be an object (the keys the template needs)'}
    with open(path) as f:
        src = f.read()
    tmpl = js.extract(src, os.path.basename(path))
    try:
        xml = js.render(tmpl, ctx, sandboxed=True)
    except jinja2.UndefinedError as e:
        return {'ok': False, 'error': 'template %s: the context lacks a key (%s)' % (os.path.relpath(path, ROOT), e),
                'suggestion': {'knob': 'world.context'}}
    except jinja2.exceptions.SecurityError as e:
        return {'ok': False, 'error': 'template %s refused by the sandbox: %s' % (os.path.relpath(path, ROOT), e)}
    prov = dict(template=os.path.relpath(path, ROOT), template_sha256=_sha(src), extracted_sha256=_sha(tmpl),
                context_sha256=_sha(json.dumps(ctx, sort_keys=True)), mjcf_sha256=_sha(xml), **js.provenance())
    return {'ok': True, 'xml': xml, 'provenance': prov}


MAX_RECORDED_POSES = 2000000


def _pose(p, q):
    sg = -1.0 if q[0] < 0 else 1.0
    return [round(float(x), 9) for x in p] + [round(sg * float(x), 9) for x in q]


def _body_extent(m, bid):
    """[lo, hi] in the body's own frame over its geoms' boxes (MuJoCo geom_aabb, each turned by its geom_quat), for
    views that stand a box in for a body until its mesh loads; None for a body without geoms"""
    import mujoco
    import numpy as np
    lo, hi = None, None
    for g in range(m.ngeom):
        if m.geom_bodyid[g] != bid:
            continue
        c, h = m.geom_aabb[g][:3], m.geom_aabb[g][3:]
        R = np.zeros(9)
        mujoco.mju_quat2Mat(R, m.geom_quat[g])
        R = R.reshape(3, 3)
        for k in range(8):
            corner = c + np.array([h[i] if (k >> i) & 1 else -h[i] for i in range(3)])
            q = m.geom_pos[g] + R @ corner
            lo = q.copy() if lo is None else np.minimum(lo, q)
            hi = q.copy() if hi is None else np.maximum(hi, q)
    return None if lo is None else [[round(float(x), 9) for x in lo], [round(float(x), 9) for x in hi]]


def _rot_deg(R0, R1):
    import math
    import numpy as np
    c = (np.trace(np.asarray(R0).T @ np.asarray(R1)) - 1.0) / 2.0
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


class World:
    """One compiled world held in memory: the recorded run (run) and the live runner (materialsScience.multibody_live)
    step it the same way, so a live frame k equals recorded frame k."""

    def __init__(self, m, d, ids, free, provenance, fps, mesh_files=None):
        import numpy as np  # noqa: F401  (mujoco brings numpy)
        self.m, self.d, self.ids, self.free, self.provenance, self.fps = m, d, ids, free, provenance, fps
        self.mesh_files = mesh_files or {}  # MJCF mesh name -> {file, scale [3]} (the rendered XML's <mesh>)
        self.start = {b: (d.xpos[i].copy(), d.xmat[i].reshape(3, 3).copy()) for b, i in ids.items()}
        self.k = 1

    def sample(self):
        """[t_s, pose per body]. mj_kinematics makes xpos / xquat those of qpos at d.time (mj_step leaves them a step
        behind); it changes nothing the next step integrates."""
        import mujoco
        mujoco.mj_kinematics(self.m, self.d)
        return [round(float(self.d.time), 9)] + [_pose(self.d.xpos[i], self.d.xquat[i]) for i in self.ids.values()]

    def step(self):
        """One mj_step; the frame when this step reaches the next 1/fps mark, else None."""
        import mujoco
        mujoco.mj_step(self.m, self.d)
        if self.fps and self.d.time >= self.k / self.fps - 1e-12:
            fr = self.sample()
            self.k = int(math.floor(self.d.time * self.fps + 1e-9)) + 1
            return fr
        return None

    def next_frame(self, until_s=None):
        """Step to the next 1/fps mark -> its frame; None when until_s comes first (the run's end)."""
        while until_s is None or self.d.time < until_s:
            fr = self.step()
            if fr is not None:
                return fr
        return None

    def summary(self):
        """Per-body result at d.time. After mj_step, xpos / xmat and the contacts are still those computed at the START
        of the last step (one step behind qpos and time); mj_forward recomputes them first."""
        import mujoco
        import numpy as np
        m, d = self.m, self.d
        mujoco.mj_forward(m, d)
        f6 = np.zeros(6)
        bodies = {}
        for b, i in self.ids.items():
            normal = 0.0
            for k in range(d.ncon):
                c = d.contact[k]
                if i in (m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]):
                    mujoco.mj_contactForce(m, d, k, f6)
                    normal += float(f6[0])
            p0, R0 = self.start[b]
            mg = float(m.body_mass[i]) * G0
            bodies[b] = dict(start_pos_m=[float(x) for x in p0], end_pos_m=[float(x) for x in d.xpos[i]],
                             displacement_mm=round(float(np.linalg.norm(d.xpos[i] - p0)) * 1000.0, 6),
                             rotation_deg=round(_rot_deg(R0, d.xmat[i].reshape(3, 3)), 6),
                             contact_normal_sum_n=round(normal, 6), m_g_n=round(mg, 6),
                             support_ratio=round(normal / mg, 6) if mg else None)
        return bodies

    def extents(self):
        return {b: _body_extent(self.m, i) for b, i in self.ids.items()}

    def mesh_placements(self):
        """{body: [{asset, scale, pos, quat}]}: where each mesh geom's RAW asset file sits in its body's frame, for views
        that draw the same file (simSpace3D). MuJoCo compiles a mesh into its own frame: the compiled vertex is
        R(mesh_quat)^T (scale * v_file - mesh_pos) (checked against MuJoCo's mesh_vert in the multibody selftest), and
        the geom places it: v_body = geom_pos + R(geom_quat) v_compiled. So v_body = pos + R(quat) (scale * v_file) with
        quat = geom_quat * conj(mesh_quat) and pos = geom_pos - R(quat) mesh_pos. Bodies without mesh geoms: []."""
        import mujoco
        import numpy as np
        m, out = self.m, {}
        for b, bid in self.ids.items():
            rows = []
            for g in range(m.ngeom):
                if m.geom_bodyid[g] != bid or m.geom_type[g] != mujoco.mjtGeom.mjGEOM_MESH:
                    continue
                k = int(m.geom_dataid[g])
                name = m.mesh(k).name
                f = self.mesh_files.get(name)
                if f is None:
                    continue
                qm_conj = np.zeros(4)
                mujoco.mju_negQuat(qm_conj, m.mesh_quat[k])
                q = np.zeros(4)
                mujoco.mju_mulQuat(q, m.geom_quat[g], qm_conj)
                R = np.zeros(9)
                mujoco.mju_quat2Mat(R, q)
                pos = m.geom_pos[g] - R.reshape(3, 3) @ m.mesh_pos[k]
                sg = -1.0 if q[0] < 0 else 1.0
                rows.append(dict(asset=f['file'], mesh=name, scale=[float(x) for x in f['scale']],
                                 pos=[round(float(x), 12) for x in pos], quat=[round(sg * float(x), 12) for x in q]))
            out[b] = rows
        return out


def open_world(inputs):
    """Render + compile + checks -> {'ok': True, 'world': World} or the refusal run() would give."""
    cap = capability()
    if not cap['available']:
        return {'ok': False, 'error': 'mujoco is not importable here', 'suggestion': cap['suggestion']}
    import mujoco
    r = render(inputs)
    if not r['ok']:
        return r
    assets = {}
    for name, p in (inputs.get('assets') or {}).items():
        if not str(p).lower().endswith(MESH_SUFFIXES) or not os.path.isfile(p):
            return {'ok': False, 'error': 'asset %s -> %s is not a mesh file on disk (%s)' % (
                name, p, ', '.join(MESH_SUFFIXES)), 'suggestion': {'knob': 'world.assets'}}
        with open(p, 'rb') as f:
            assets[name] = f.read()
    try:
        m = mujoco.MjModel.from_xml_string(r['xml'], assets)
    except Exception as e:                                  # MuJoCo's own words on a bad world
        return {'ok': False, 'error': 'MuJoCo refused the rendered world: %s' % e, 'provenance': r['provenance']}
    d = mujoco.MjData(m)
    mujoco.mj_forward(m, d)
    free = [m.body(m.jnt_bodyid[j]).name for j in range(m.njnt) if m.jnt_type[j] == mujoco.mjtJoint.mjJNT_FREE]
    record = list(inputs.get('record') or free)
    missing = [b for b in record if b not in [m.body(i).name for i in range(m.nbody)]]
    if missing:
        return {'ok': False, 'error': 'record names bodies the world does not hold: %s' % ', '.join(missing)}
    fps = float(inputs.get('record_fps') or 0.0)
    if fps < 0:
        return {'ok': False, 'error': 'record_fps %s is negative' % fps, 'suggestion': {'knob': 'run.record_fps'}}
    ids = {b: m.body(b).id for b in record}
    prov = dict(r['provenance'], mujoco=mujoco.__version__, timestep_s=float(m.opt.timestep))
    return {'ok': True, 'world': World(m, d, ids, free, prov, fps, mesh_files=_mesh_files(r['xml']))}


def _mesh_files(xml):
    """The rendered MJCF's <mesh name file scale> -> {name: {file, scale [3]}} (MJCF: a mesh's name defaults to its
    file name without the extension; scale defaults to 1 1 1)."""
    import xml.etree.ElementTree as ET
    out = {}
    for el in ET.fromstring(xml).iter('mesh'):
        f = el.get('file')
        if not f:
            continue
        name = el.get('name') or os.path.splitext(os.path.basename(f))[0]
        sc = [float(x) for x in (el.get('scale') or '1 1 1').split()]
        out[name] = dict(file=f, scale=(sc * 3)[:3] if len(sc) == 1 else sc)
    return out


def run(inputs):
    """multibody.mujoco-world (module doc)."""
    o = open_world(inputs)
    if not o['ok']:
        return o
    w = o['world']
    T = float(inputs.get('duration_s') or 0.0)
    fps = w.fps
    if fps and (T * fps + 1) * len(w.ids) > MAX_RECORDED_POSES:
        return {'ok': False, 'error': 'record_fps %s over %s s for %d bodies exceeds %d recorded poses' % (
            fps, T, len(w.ids), MAX_RECORDED_POSES), 'suggestion': {'knob': 'run.record_fps'}}
    frames = [w.sample()] if fps else []
    while w.d.time < T:
        fr = w.step()
        if fr is not None:
            frames.append(fr)
    out = {'ok': True, 'time_s': round(float(w.d.time), 6), 'bodies': w.summary(), 'free_bodies': w.free,
           'nbody': int(w.m.nbody), 'provenance': w.provenance}
    if fps:
        # mj-12: the RECORDING every Polari view replays (simSpace rows, the Blender job, ...): one frame per
        # 1/record_fps s of simulated time (the first step at or past it), each [t_s, [x y z qw qx qy qz] per body
        # in `bodies` order]; metres, unit quaternion with w >= 0
        out['recording'] = {'format': 'multibody-recording/1', 'fps': fps, 'bodies': list(w.ids), 'frames': frames,
                            'extent_m': w.extents(), 'meshes_m': w.mesh_placements()}
    return out
