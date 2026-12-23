"""
@module mech.custom.step_settle

mj-4 (suite AI-Notes/plans/MUJOCO_INTEGRATION_PLAN.md): does a part STAY where an assembly step puts it, before it
is fastened? For every 'place' step of a plan (mech.custom.assembly_steps.plan), the part is released at its placed
pose, at rest, under gravity, among the parts ALREADY THERE at that step, and MuJoCo says where it comes to rest.

THE SCENE FOLLOWS THE STEP ORDER (mj-3 lesson: a tile released into the finished unit was held up by its own screws
and the clamps fitted after it). The parts present at a step of unit u are the bodies every earlier step of u moved,
with the whole content of each sub-assembly already put in (its own steps, fasteners included). A sub-assembly is
built in the assembly's own orientation (its bodies keep their final relative poses; gravity is the plan's `down`).
Present parts are held fixed: they are taken as already fastened or held; that simplification is named on every
result so the review step (mj-10) can replay it.

ONLY NEIGHBOURS ARE IN THE SCENE, and that is exact for the verdict, not an approximation: while the part is within
its tolerance (pos_tol, rot_tol) no point of it moves more than reach = pos_tol + r x rot_tol, r the half diagonal of
its box; so every body it can touch while it is still 'seated' lies within reach of its box. A part that moves
farther than reach has already failed; what catches it then is not in the scene, and the verdict says so ('leaves').
Each unit is built standing on a SURFACE at the lowest point of its own content (the floor for a frame built where it
stands, the bench for a sub-assembly built in its own orientation); the surface is in the scene when the part's box
is within reach of it, and its material is the floor's (one named material: `floor_material`).

VERDICTS (R-5: mesh-based, it says 'seated' or not, never 'clear'):
  seated           at rest within pos_tol and rot_tol of the placed pose
  rests-elsewhere  at rest, in reach, but off the placed pose by more than a tolerance
  unsupported      it falls at the free-fall rate: nothing under it carries any of its weight (touching nothing, or
                   only a side face with nothing pressing it), so it must be held (a hand or a jig) until it is
                   fastened. Exact test: it passes reach no later than a free body would, n <= n_ff steps, with n_ff
                   the first step at which MuJoCo's semi-implicit Euler free fall, g dt^2 n(n+1)/2, exceeds reach
                   (positions read from the free joint's qpos: after mj_step, xpos is one step behind)
  leaves           moved farther than reach (falls, slides or tips away from where it was put)
  not-settled      still moving faster than rest_speed at settle_time
  not-run          a step this engine does not release yet (a rigid sub-assembly), or a part with no geometry

Every knob is stated with its basis and none has a default: pos_tol_mm, rot_tol_deg, settle_time_s, rest_speed_mm_s
(dict(value, basis) each), and the floor's material. FRICTION comes from the material model (Dustin 2026-12-22):
materialsScience.material_view.interaction(manager, a, b, 'friction', 'mu_static') for every pair of materials in the
geometry and the floor (a material on itself is its own frictionStaticSelf; two materials a MaterialInteraction row),
with its credibility; friction_from_core() builds the table. A result whose scene used a value that is not 'valid'
(a derived reference estimate, a prior) names it (`estimates`): its verdict rests on a stand-in, not a measurement.

jobs(plan, geometry, friction, floor_material, knobs, down=(0,0,-1), only_steps=None) -> dict(ok, jobs, skipped, ...)
    PURE (no mujoco): one MJCF scene per released step.
    Each job carries `world`: the step's scene as a MultibodyModelDefinition row (mjcf_scene.world_definition, mj-11),
    runnable through Polari's multibody engine family (model_execution) as well as by run() here.
run(jobs_out, mujoco=None) -> results; needs mujoco (the worker, mj-1, or a scratch container):
    python -m mech.custom.step_settle --run jobs.json results.json     (stdlib + numpy + mujoco only)
"""
import json
import math
import os
import sys

import numpy as np

from mech.custom import mjcf_scene as ms

PROV = 'mj-4'
VERSION = 'step-settle-1'
KNOBS = ('pos_tol_mm', 'rot_tol_deg', 'settle_time_s', 'rest_speed_mm_s')
HELD = ('present parts held fixed (taken as fastened or held when the part is released); released at rest at its '
        'placed pose')


def friction_from_core(manager, materials):
    """{pairs: {'a|b': {mu, basis, grade, source}}, gaps} for every pair of `materials` (and each with itself), read
    through the material model's one reader, material_view.interaction(). A pair it does not hold is left out and
    named in gaps (a step that needs it is not run)."""
    from materialsScience import material_view as mvw
    mats = sorted({str(m) for m in materials if m})
    pairs, gaps = {}, []
    for i, a in enumerate(mats):
        for b in mats[i:]:
            r = mvw.interaction(manager, a, b, 'friction', 'mu_static')
            k = ms.pair_key(a, b)
            if r.get('value') is None:
                gaps.append('%s: %s' % (k, '; '.join(r.get('gaps') or ['not held'])))
                continue
            pairs[k] = dict(mu=float(r['value']), grade=r['credibility'], reasons=list(r.get('reasons') or []),
                            basis='%s (%s%s): %s' % (r['basis'], r['credibility'],
                                                     ', derived' if r['basis'] == 'derived' else '', r.get('source')),
                            source_row=r.get('source_row'))
    return dict(pairs=pairs, gaps=gaps, read='materialsScience.material_view.interaction (mu_static)')


def _refuse(error, knob, **k):
    return dict(ok=False, provenance=PROV, error=error, knob=knob, **k)


# ---------- which parts are there at each step ----------

def presence(plan):
    """{step id: (unit, bodies present before the step)}, and each unit's whole content (module doc)."""
    steps = sorted(plan['steps'], key=lambda s: s['seq'])
    by_unit = {}
    for s in steps:
        by_unit.setdefault(s['unit'], []).append(s)
    content = {}

    def unit_content(u):
        if u not in content:
            got = []
            for s in by_unit.get(u, []):
                if s.get('moved_unit'):
                    got += unit_content(s['moved_unit'])
                got += [b for b in s.get('moved') or [] if b not in got]
            content[u] = list(dict.fromkeys(got))
        return content[u]

    before = {}
    for u, ss in by_unit.items():
        there = []
        for s in ss:
            before[s['id']] = (u, list(dict.fromkeys(there)))
            if s.get('moved_unit'):
                there += unit_content(s['moved_unit'])
            there += list(s.get('moved') or [])
    for u in by_unit:
        unit_content(u)
    return before, content


# ---------- boxes ----------

def _corners(geometry, cache, bid):
    b = geometry['bodies'][bid]
    vn = b['variant']
    if vn not in cache:
        tris = ms.read_stl(geometry['variants'][vn]['stl'])
        pts = np.asarray(tris, float).reshape(-1, 3)
        cache[vn] = (pts.min(0), pts.max(0))
    lo, hi = cache[vn]
    box = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
    R = np.asarray(b['rot'], float)
    w = box @ R.T + np.asarray(b['pos'], float)
    return w.min(0), w.max(0)


def _gap(a, b):
    """distance between two axis-aligned boxes (0 when they touch or overlap)"""
    d = np.maximum(0.0, np.maximum(a[0] - b[1], b[0] - a[1]))
    return float(np.linalg.norm(d))


# ---------- the jobs ----------

def jobs(plan, geometry, friction=None, floor_material=None, knobs=None, down=(0, 0, -1), only_steps=None, timestep_s=0.0005,
         manager=None):
    """One MJCF scene per released 'place' step (module doc). PURE."""
    if not plan or not plan.get('ok', True) or not plan.get('steps'):
        return _refuse('no plan (mech-assembly-steps did not run or refused)', 'plan')
    if not geometry or not geometry.get('ok'):
        return _refuse('no geometry (mech-assembly-geometry did not run or refused)', 'geometry')
    for k in KNOBS:
        v = (knobs or {}).get(k) or {}
        if v.get('value') is None or not str(v.get('basis') or '').strip():
            return _refuse('%s needs a value and its basis (no default)' % k, k)
    if not str(floor_material or '').strip():
        return _refuse('the floor\'s (bench\'s) material is required (its friction pairs come from the table)',
                       'floor_material')
    if friction is None:
        if manager is None:
            return _refuse('friction comes from the material model: pass manager (or a stated table)', 'friction')
        friction = friction_from_core(manager, [v.get('material') for v in geometry['variants'].values()]
                                      + [floor_material])
    if not (friction or {}).get('pairs'):
        return _refuse('the friction table by material pair is required ({pairs: {"a|b": {mu, basis}}})', 'friction')
    if tuple(float(x) for x in down) != (0.0, 0.0, -1.0):
        return _refuse('only down = (0, 0, -1) is built (MuJoCo gravity along -z)', 'down')
    pos_tol = float(knobs['pos_tol_mm']['value'])
    rot_tol = math.radians(float(knobs['rot_tol_deg']['value']))
    before, content = presence(plan)
    bodies = geometry['bodies']
    cache = {}
    boxes = {}

    def box(b):
        if b not in boxes:
            boxes[b] = _corners(geometry, cache, b)
        return boxes[b]

    floor_z = min(box(b)[0][2] for b in bodies)
    out, skipped = [], []
    for s in sorted(plan['steps'], key=lambda s: s['seq']):
        if only_steps is not None and s['id'] not in only_steps:
            continue
        if s['kind'] == 'place-unit':
            skipped.append(dict(step=s['id'], kind=s['kind'], verdict='not-run',
                                why='a rigid sub-assembly release is not built yet (mj-4 releases single parts)'))
            continue
        if s['kind'] != 'place' or len(s.get('moved') or []) != 1:
            continue
        part = s['moved'][0]
        if part not in bodies:
            skipped.append(dict(step=s['id'], kind=s['kind'], part=part, verdict='not-run',
                                why='the part has no geometry'))
            continue
        unit, there = before[s['id']]
        no_geo = [b for b in there if b not in bodies]
        there = [b for b in there if b in bodies and b != part]
        lo, hi = box(part)
        r = 0.5 * float(np.linalg.norm(hi - lo))
        reach = pos_tol + r * rot_tol
        near = [b for b in there if _gap(box(b), (lo, hi)) <= reach]
        cz = [box(b)[0][2] for b in content.get(unit, []) if b in bodies]
        unit_z = min(cz) if cz else floor_z
        floor = dict(z_mm=unit_z, material=floor_material) if (lo[2] - unit_z) <= reach else None
        sc = ms.build_scene(geometry, free=[part], friction=friction, floor=floor, only=[part] + near,
                            timestep_s=timestep_s, name=s['id'])
        if not sc['ok']:
            if sc.get('knob') == 'friction' and sc.get('pair'):     # a pair with no source: this step is not run
                skipped.append(dict(step=s['id'], kind=s['kind'], part=part, verdict='not-run',
                                    why='no stated friction for %s' % sc['pair'], pair=sc['pair']))
                continue
            return dict(sc, step=s['id'])
        b = bodies[part]
        out.append(dict(step=s['id'], seq=s['seq'], unit=unit, part=part, title=s.get('title'),
                        direction=s.get('direction'), present=len(there), near=near, floor=floor,
                        no_geometry=no_geo, reach_mm=reach, half_diagonal_mm=r,
                        placed=dict(pos_mm=list(map(float, b['pos'])), rot=np.asarray(b['rot'], float).tolist()),
                        mass_kg=sc['bodies'][part]['mass_kg'], pairs_used=sc['pairs_used'],
                        estimates=sorted(k for k, v in sc['pairs_used'].items() if v.get('grade') != 'valid'),
                        xml=sc['xml'], assets=sc['assets'],
                        world=ms.world_definition(sc, 'settle:%s' % s['id'], knobs['settle_time_s']['value'],
                                                  record=[part], derived_from=dict(step=s['id'], unit=unit, part=part,
                                                                                   analysis=VERSION))['row']))
    return dict(ok=True, provenance=PROV, version=VERSION, assembly=geometry.get('assembly'),
                revision=geometry.get('revision'), jobs=out, skipped=skipped, knobs=dict(knobs),
                friction=friction, floor_material=floor_material, floor_z_mm=floor_z, held=HELD,
                timestep_s=timestep_s, engine_geometry=geometry.get('engine'),
                gaps=list(geometry.get('gaps') or []))


# ---------- the run (needs mujoco) ----------

def _rot_deg(R0, R1):
    c = (np.trace(np.asarray(R0).T @ np.asarray(R1)) - 1.0) / 2.0
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def run_job(job, knobs, mujoco, read=None):
    """Release the part and say where it rests (module doc)."""
    read = read or (lambda p: open(p, 'rb').read())
    m = mujoco.MjModel.from_xml_string(job['xml'], {k: read(p) for k, p in job['assets'].items()})
    d = mujoco.MjData(m)
    bid = m.body(job['part']).id
    p0 = np.asarray(job['placed']['pos_mm']) / 1000.0
    R0 = np.asarray(job['placed']['rot'])
    T = float(knobs['settle_time_s']['value'])
    v_rest = float(knobs['rest_speed_mm_s']['value']) / 1000.0
    reach = job['reach_mm'] / 1000.0
    mujoco.mj_forward(m, d)
    at_release = sorted({'floor' if o == 0 else m.body(o).name for o in
                         (m.geom_bodyid[d.contact[i].geom1] if m.geom_bodyid[d.contact[i].geom2] == bid else
                          m.geom_bodyid[d.contact[i].geom2] for i in range(d.ncon)
                          if bid in (m.geom_bodyid[d.contact[i].geom1], m.geom_bodyid[d.contact[i].geom2]))})
    left = False
    dt = float(m.opt.timestep)
    n_ff = 1
    while 9.80665 * dt * dt * n_ff * (n_ff + 1) / 2.0 <= reach:
        n_ff += 1
    qa = int(m.jnt_qposadr[m.body_jntadr[bid]])          # the free joint: qpos[qa:qa+3] is the body origin
    n = 0
    while d.time < T:
        mujoco.mj_step(m, d)
        n += 1
        if np.linalg.norm(d.qpos[qa:qa + 3] - p0) > reach:
            left = True
            break
    mujoco.mj_forward(m, d)               # xpos / contacts at the reached state (mj_step leaves them a step behind)
    disp = float(np.linalg.norm(d.xpos[bid] - p0)) * 1000.0
    rot = _rot_deg(R0, d.xmat[bid].reshape(3, 3))
    vel = np.zeros(6)
    mujoco.mj_objectVelocity(m, d, mujoco.mjtObj.mjOBJ_BODY, bid, vel, 0)
    speed = float(np.linalg.norm(vel[3:])) * 1000.0
    r_mm = job['half_diagonal_mm']
    point_speed = speed + float(np.linalg.norm(vel[:3])) * r_mm     # the fastest point of the part, mm/s
    f6, normal, touching = np.zeros(6), 0.0, set()
    for i in range(d.ncon):
        c = d.contact[i]
        b1, b2 = m.geom_bodyid[c.geom1], m.geom_bodyid[c.geom2]
        if bid not in (b1, b2):
            continue
        mujoco.mj_contactForce(m, d, i, f6)
        normal += float(f6[0])
        o = b2 if b1 == bid else b1
        touching.add('floor' if o == 0 else m.body(o).name)
    mg = float(m.body_mass[bid]) * 9.80665
    pos_tol, rot_tol = float(knobs['pos_tol_mm']['value']), float(knobs['rot_tol_deg']['value'])
    if left:
        verdict = 'unsupported' if n <= n_ff else 'leaves'
    elif point_speed > float(knobs['rest_speed_mm_s']['value']):
        verdict = 'not-settled'
    elif disp <= pos_tol and rot <= rot_tol:
        verdict = 'seated'
    else:
        verdict = 'rests-elsewhere'
    return dict(step=job['step'], part=job['part'], verdict=verdict, time_s=round(float(d.time), 6),
                displacement_mm=round(disp, 4), rotation_deg=round(rot, 4),
                rest_pos_mm=[round(float(x) * 1000.0, 4) for x in d.xpos[bid]],
                fastest_point_mm_s=round(point_speed, 4), touching=sorted(touching), touching_at_release=at_release,
                steps=n, free_fall_steps=n_ff,
                contact_normal_sum_n=round(normal, 5), m_g_n=round(mg, 5),
                support_ratio=round(normal / mg, 4) if mg else None, near=len(job['near']),
                friction_pairs={k: v['mu'] for k, v in job.get('pairs_used', {}).items()},
                estimates=job.get('estimates', []),
                floor=job['floor'] is not None, mujoco=mujoco.__version__)


def run(jobs_out, mujoco=None, read=None, log=None):
    if mujoco is None:
        import mujoco                                       # noqa: F811  (the worker / a scratch container)
    res = []
    for j in jobs_out['jobs']:
        r = run_job(j, jobs_out['knobs'], mujoco, read)
        res.append(r)
        if log:
            log(r)
    return dict(ok=True, provenance=PROV, version=VERSION, results=res, skipped=jobs_out['skipped'],
                knobs=jobs_out['knobs'], held=jobs_out['held'], friction=jobs_out['friction'],
                on_estimates=[r['step'] for r in res if r.get('estimates')],
                counts={v: sum(r['verdict'] == v for r in res) for v in
                        ('seated', 'rests-elsewhere', 'unsupported', 'leaves', 'not-settled')})


if __name__ == '__main__' and len(sys.argv) == 4 and sys.argv[1] == '--run':
    J = json.load(open(sys.argv[2]))
    remap = J.get('asset_dir')
    rd = (lambda p: open(os.path.join(remap, os.path.basename(p)), 'rb').read()) if remap else None
    out = run(J, read=rd, log=lambda r: print(r['step'], r['part'], r['verdict'], r['displacement_mm'], 'mm',
                                              r['rotation_deg'], 'deg', flush=True))
    json.dump(out, open(sys.argv[3], 'w'), indent=1)
    print('counts', out['counts'])
