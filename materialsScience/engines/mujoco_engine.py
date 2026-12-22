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
"""
import glob
import hashlib
import json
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


def _rot_deg(R0, R1):
    import math
    import numpy as np
    c = (np.trace(np.asarray(R0).T @ np.asarray(R1)) - 1.0) / 2.0
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def run(inputs):
    """multibody.mujoco-world (module doc)."""
    cap = capability()
    if not cap['available']:
        return {'ok': False, 'error': 'mujoco is not importable here', 'suggestion': cap['suggestion']}
    import mujoco
    import numpy as np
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
    ids = {b: m.body(b).id for b in record}
    start = {b: (d.xpos[i].copy(), d.xmat[i].reshape(3, 3).copy()) for b, i in ids.items()}
    T = float(inputs.get('duration_s') or 0.0)
    while d.time < T:
        mujoco.mj_step(m, d)
    # after mj_step, xpos / xmat and the contacts are still those computed at the START of the last step (one step
    # behind qpos and time); recompute them so every reported pose and force is the state at time_s
    mujoco.mj_forward(m, d)
    f6 = np.zeros(6)
    bodies = {}
    for b, i in ids.items():
        normal = 0.0
        for k in range(d.ncon):
            c = d.contact[k]
            if i in (m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]):
                mujoco.mj_contactForce(m, d, k, f6)
                normal += float(f6[0])
        p0, R0 = start[b]
        mg = float(m.body_mass[i]) * G0
        bodies[b] = dict(start_pos_m=[float(x) for x in p0], end_pos_m=[float(x) for x in d.xpos[i]],
                         displacement_mm=round(float(np.linalg.norm(d.xpos[i] - p0)) * 1000.0, 6),
                         rotation_deg=round(_rot_deg(R0, d.xmat[i].reshape(3, 3)), 6),
                         contact_normal_sum_n=round(normal, 6), m_g_n=round(mg, 6),
                         support_ratio=round(normal / mg, 6) if mg else None)
    prov = dict(r['provenance'], mujoco=mujoco.__version__, timestep_s=float(m.opt.timestep))
    return {'ok': True, 'time_s': round(float(d.time), 6), 'bodies': bodies, 'free_bodies': free,
            'nbody': int(m.nbody), 'provenance': prov}
