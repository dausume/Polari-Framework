"""
@module mech.custom.assembly_proof

asi-2 / asi-2a / cft-5 / cft-7 (EMBEDDED_PLAN_SET_REVIEW_R1 R-4, R-5; CONTACT_AND_FASTENING_PLAN K-1, K-4, K-5): every
step of a generated assembly PROVEN on the real B-rep solids (custom/assembly_geometry, FreeCAD headless) and its
physics evaluated by Polari's engines, woven as no-code solutions (one SolutionDefinition per step kind, seeded in
mech_assembly_steps_seed) over small analyses. The PRIMITIVES here are those analyses; each takes (assembly, step) and
reads the run's SESSION (the plan, the placed geometry: built once per run, cached by revision).

  mech-step-geometry       final pose: B-rep common() volume of each moved part with every part already there
                           (bounding-box pre-filter only says "possibly touching"); a screw's overlap with its tapped
                           part must equal the thread engagement pi/4 (d^2 - bore^2) e; planar contacts and their area
                           (cft-5); then the EXACT swept volume along the planned direction (insertion path, asi-2),
                           and when blocked every other axis direction, recording which worked and what blocked
  mech-step-mobility       dof_solver on the partial assembly (a view of the rows: present parts and joints only)
  mech-step-fit            fit_checks on the joints the step makes (check_fastened_joint, feature_pairing)
  mech-step-insertion-run  motion_engine.ghost_drive along the proven path: prescribed minimum-jerk hand motion,
                           friction from the resting normal force (contact_forces.sliding_insertion), seating on a
                           COMPLIANT stop (cft-6: k = E A / L of the moving part, E from the core material view), the
                           required push force vs time written as a MechMotionRun + MechMotionSimState rows; a
                           sub-assembly move adds the lift (weight) and its set-down on the stop
  mech-joint-fastening     (existing, cft-2) per screw joint: torque, clamp range, turns, the five joint checks
  mech-step-tightening-run fastening.tightening_run (F3, existing) driven at a prescribed driver speed: angle, torque,
                           clamp vs time, written as a MechMotionRun + rows (rotary coordinate)
  mech-step-stability      support polygon of the partial assembly (the real bottom faces on the ground, from the
                           B-rep) against the combined B-rep centre of mass, 'down' a stated parameter; does the newly
                           placed part stay put before it is fastened (resting contact under it, or no free direction
                           with a downward component by the joint oracle)
  mech-step-record         the MechAssemblyRun row (input hash; a re-run with unchanged inputs does not recompute)
Driver: mech-assembly-step-proof (order by assembly-by-disassembly with the GEOMETRY oracle, asi-2a; then each step
through its kind's solution; the motion script). Every physics value names the analysis that produced it
(`source_analysis`); what no allowed engine can compute is a structured gap {physics, handled_as, needs_engine_kind}.
"""
from mech.custom import fastener_choice as _fc
import hashlib
import json
import math
import os
import time

from mech.custom import assembly_geometry as ag
from mech.custom import assembly_steps as st
from mech.custom.assembly_motion import APPROACH_MM, extent_along, world_bbox
from mech.custom.library_rows import _all, _g

VERSION = 'asm-proof-1'
PROV = 'asi-2'
G = 9.80665
LEVELS = ('final geometry fits', 'a path is clear', 'an order is feasible', 'loads meet criteria')
#: stated knobs (each result that uses one says so; none is a cited value)
KNOBS = dict(contact_speed_mm_s=20.0, stop_damping_ns_m=0.0, hand_speed_mm_s=100.0, min_move_s=1.0,
             driver_speed_rev_s=1.0, record_samples=200, engine_dt_s=0.0005,
             thread_overlap_rel_tol=0.02, ground_tol_mm=0.05)
SESSION = {}


def _j(v):
    return json.dumps(v, sort_keys=True, separators=(',', ':'), default=str)


def _sha(v):
    return hashlib.sha256(_j(v).encode()).hexdigest()


GAP_IDS = (('axial push', 'G19'), ('locating error', 'G11'), ('clamp', 'G16'), ('missing nut', 'G10'),
           ('settling', 'G1'), ('jamming', 'G2'), ('tipping', 'G3'), ('impact between', 'G4'), ('flex', 'G5'),
           ('thread', 'G6'), ('torque, clamp', 'G6'), ('creep', 'G7'), ('carried', 'G8'), ('6-dof', 'G8'),
           ('timeline', 'G9'))


def gap(physics, handled_as, needs, note=''):
    """A structured physics gap; `id` = PHYSICS_ENGINE_GAPS.md G1-G9 where it matches one."""
    gid = next((g for k, g in GAP_IDS if k in physics.lower()), '')
    return dict(id=gid, physics=physics, handled_as=handled_as, needs_engine_kind=needs, note=note)


def check(name, verdict, value=None, limit=None, unit=None, note='', source='', **kw):
    return dict(name=name, verdict=verdict, value=value, limit=limit, unit=unit, note=note, source_analysis=source, **kw)


# ---- session: the plan and the placed geometry -----------------------------------------------------------------------

def exit_travel(geo, d):
    """Travel along d that takes any part fully out of the whole assembly's box: its extent along d + APPROACH_MM
    (removal to 'infinity', as assembly-by-disassembly needs; one value per direction, so sweeps are cacheable)."""
    key = tuple(d)
    cache = geo.setdefault('_exit', {})
    if key not in cache:
        cache[key] = extent_along(geo, list(geo['bodies']), d) + APPROACH_MM
    return cache[key]


class GeometryOracle:
    """asi-2a oracle: a unit may leave along d when the exact B-rep swept volume of each of its parts over the exit
    travel meets no part that stays (volume <= VOL_TOL_MM3). Every body sits at its final pose, so the swept
    volume of body b along d against obstacle o is cached per (b, d, o)."""

    def __init__(self, geo):
        self.geo, self.calls, self.seconds, self.cache, self.sweeps = geo, 0, 0.0, {}, 0

    def __call__(self, ub, rest, d):
        t0 = time.time()
        geo = self.geo
        moving = [b for b in ub if b in geo['bodies']]
        travel = exit_travel(geo, d)
        vec = [-x * travel for x in d]                 # removal along d == insertion from final + d*travel
        blocking, vols = [], {}
        w = ag.worker()
        for b in moving:
            env = _sweep_env(geo, [b], vec)
            obst = [r for r in rest if r in geo['bodies'] and _meet(world_bbox(geo, r), env)]
            todo = [o for o in obst if (b, tuple(d), o) not in self.cache]
            if todo:
                res = w('sweep', body=b, vec=vec, obstacles=todo, vol_tol=ag.VOL_TOL_MM3)
                self.sweeps += 1
                for o in todo:
                    # a sweep built with an unsplit curved face is not exact: it may never say "clear" (R-5 spirit)
                    self.cache[(b, tuple(d), o)] = res['volumes'].get(o, 0.0) if not res.get('inexact') else \
                        max(res['volumes'].get(o, 0.0), 1.0)
            for o in obst:
                v = self.cache[(b, tuple(d), o)]
                if v > ag.VOL_TOL_MM3:
                    vols['%s~%s' % (b, o)] = round(v, 4)
                    if o not in blocking:
                        blocking.append(o)
            if blocking:
                break
        self.calls += 1
        self.seconds += time.time() - t0
        return dict(clear=not blocking, blocking=blocking, volumes_mm3=vols, travel_mm=round(travel, 4),
                    by='B-rep swept volume (exact for a straight path)')


def _meet(a, b, pad=0.0):
    return all(a[i] <= b[i + 3] + pad and b[i] <= a[i + 3] + pad for i in range(3))


def _sweep_env(geo, bodies, vec):
    bbs = [world_bbox(geo, b) for b in bodies]
    lo = [min(bb[i] for bb in bbs) for i in range(3)]
    hi = [max(bb[i + 3] for bb in bbs) for i in range(3)]
    return [min(lo[i], lo[i] - vec[i]) for i in range(3)] + [max(hi[i], hi[i] - vec[i]) for i in range(3)]


def session(manager, assembly, out_dir='', down=(0, 0, -1), geometry_order=True, jigs='solid'):
    model = ag.assembly_model(manager, assembly)
    if model.get('parameters', {}).get('method_status') == 'source-checklist':
        return dict(ok=False, error='Source-checklist routing only; physical joint graph and step proofs pending')
    key = (assembly, tuple(down), bool(geometry_order), str(jigs))
    if jigs:                                         # jgn step 2: a jig knob / REGISTRY row edit gives a new session
        from mech.custom import assembly_jigs as aj
        aj.use_rows(manager)
        key += (_sha([aj.JIG, aj.FENCE, aj.PIN, aj.SADDLE, aj.PEG, aj.REGISTRY]),)
    s = SESSION.get(key)
    if s is not None:
        return s
    t0 = time.time()
    geo = ag.build_geometry(manager, assembly, out_dir, jigs=jigs)
    if not geo.get('ok'):
        raise ValueError(geo.get('error'))
    tg = time.time() - t0
    oracle = GeometryOracle(geo) if geometry_order else None
    t1 = time.time()
    pl = st.plan(manager, assembly, down, oracle=oracle, model=geo['model'])
    tp = time.time() - t1
    if not pl.get('ok'):
        s = dict(ok=False, error=pl.get('error'), geo=geo, plan=pl, seconds=dict(geometry=tg, order=tp))
        SESSION[key] = s
        return s
    present = _presence(pl)
    cands = geo['model'].get('saddle_cands')
    if cands:                                          # r6: each join's saddle chosen against what is there then
        from mech.custom.assembly_jigs import choose_saddles
        g_of = {p_: gid for gid, rec in cands.items() for p_ in rec['pins']}
        at = {}
        if jigs == 'solid':                            # r8: what is there when the join's screws are driven
            s_of = {}
            for gid, rec in cands.items():
                for _lb, opt in rec['options'][:1]:
                    for sc in opt[gid].get('screws') or []:
                        s_of[sc] = gid
            own = {}
            for sc, gid in s_of.items():
                own.setdefault(gid, set()).add(sc)
            for stp in pl['steps']:
                if stp['kind'] == 'fasten':
                    for f in stp['moved']:
                        if f in s_of and s_of[f] not in at:       # everything there except the join's own screws
                            at[s_of[f]] = [b for b in present[stp['id']] if b not in own[s_of[f]]] + [
                                b for b in stp['moved'] if _fc.is_washer((geo['model']['bodies'].get(b, {}).get('variant') or ''))]           # its washers go on before the jig
        else:
            for stp in pl['steps']:
                if stp['kind'] == 'jig-fit' and stp.get('pins'):
                    for p_ in stp['moved']:
                        if p_ in g_of and g_of[p_] not in at:
                            at[g_of[p_]] = present[stp['id']]
        geo['_manager'] = manager
        choose_saddles(ag.worker(), geo, cands, at, solid=(jigs == 'solid'))
        geo.pop('_manager', None)
        t1 = time.time()
        pl = st.plan(manager, assembly, down, oracle=oracle, model=geo['model'])
        tp += time.time() - t1
        if not pl.get('ok'):
            s = dict(ok=False, error=pl.get('error'), geo=geo, plan=pl, seconds=dict(geometry=tg, order=tp))
            SESSION[key] = s
            return s
        present = _presence(pl)
    sel = {}
    if jigs:
        from mech.custom.assembly_jigs import select_fastening
        sel = select_fastening(pl, geo, ag.worker(), present)
    pl['jig_selection'] = sel
    s = dict(ok=True, geo=geo, plan=pl, present=present, by_id={x['id']: x for x in pl['steps']}, jig_selection=sel,
             results={}, seconds=dict(geometry=round(tg, 2), order=round(tp, 2)),
             oracle=dict(calls=oracle.calls, seconds=round(oracle.seconds, 2)) if oracle else None, manager=manager)
    SESSION[key] = s
    return s


def _presence(pl):
    present, seen = {}, {}
    for stp in pl['steps']:                                # what is there before each step (in its own unit)
        u = stp['unit']
        present[stp['id']] = list(seen.get(u, []))
        bodies = list(stp['moved'])
        if stp.get('moved_unit'):
            bodies = list(pl['units'][stp['moved_unit']]['bodies']) + \
                [f for x in pl['steps'] if _in_unit(pl, x['unit'], stp['moved_unit']) and x['kind'] in ('fasten', 'insert-nuts')
                 for f in x['moved']]
        if stp['kind'] == 'jig-remove':                     # the jig leaves: it is not there for later steps
            seen[u] = [b for b in seen.get(u, []) if b not in bodies]
        else:
            seen.setdefault(u, []).extend(b for b in bodies if b not in seen.get(u, []))
        stp['all_moved'] = bodies
    return present


def _in_unit(pl, u, root):
    while u is not None:
        if u == root:
            return True
        u = pl['units'][u]['parent']
    return False


def _get(manager, assembly, step):
    for k, s in SESSION.items():
        if k[0] == assembly and s.get('ok'):
            return s, s['by_id'][step]
    s = session(manager, assembly)
    return s, s['by_id'][step]


# ---- step geometry -----------------------------------------------------------------------------------------------------

def _thread_partner(ctx, f):
    """(part with the female thread, bore diameter, engaged length) for one screw, or None."""
    for j in ctx.joints:
        if f not in j['fasteners']:
            continue
        for side, part in (('fa', j['a']), ('fb', j['b'])):
            ft = ctx.feature(j[side]) if j[side] else None
            if ft is not None and _g(ft, 'kind') == 'thread':
                dims = st._jl(_g(ft, 'dims_json'), {})
                other = ctx.feature(j['fb' if side == 'fa' else 'fa'])
                od = st._jl(_g(other, 'dims_json'), {}) if other is not None else {}
                e = od.get('thread_engagement_mm')
                return part, float(dims.get('bore_mm') or 0.0), float(e) if e else None
    return None


def _screw_d(ctx, f):
    return float(st._jl(_g(ctx.var.get(ctx.bodies[f]['variant']), 'dims_json'), {}).get('d', 0.0))


def step_geometry(manager, assembly='', step='', **_):
    """mech-step-geometry (module doc)."""
    s, stp = _get(manager, assembly, step)
    geo, ctx = s['geo'], s['plan']['ctx']
    w = ag.worker()
    moved = [b for b in stp['all_moved'] if b in geo['bodies']]
    pres = [b for b in s['present'][step] if b in geo['bodies'] and b not in moved]
    checks, contacts, expected = [], [], {}
    if not moved:
        return dict(geometry_checks=[check('final-pose interference', 'pass', 0.0, ag.VOL_TOL_MM3, 'mm3',
                                           'base step: nothing placed against', 'mech-step-geometry')],
                    path=dict(direction=None, travel_mm=0.0, alternatives=[]), contacts=[], geometry_ok=True,
                    path_ok=True)
    for f in moved:
        if f in ctx.fast:
            tp = _thread_partner(ctx, f)
            if tp:
                part, bore, e = tp
                d = _screw_d(ctx, f)
                if e:
                    expected[(f, part)] = math.pi / 4 * (d * d - bore * bore) * e
    # final pose: moved vs present (and moved vs moved for a fastener group / a fresh unit is proven inside it)
    pairs = []
    mb = {b: world_bbox(geo, b) for b in moved}
    for m in moved:
        for p in pres:
            if _meet(mb[m], world_bbox(geo, p), ag.CONTACT_TOL_MM):
                pairs.append([m, p])
    if stp['kind'] in ('fasten', 'insert-nuts'):
        for i, a in enumerate(moved):
            for b in moved[i + 1:]:
                if _meet(mb[a], mb[b], ag.CONTACT_TOL_MM):
                    pairs.append([a, b])
    res = w('pairs', pairs=pairs, vol_tol=ag.VOL_TOL_MM3, contact_tol=ag.CONTACT_TOL_MM) if pairs else []
    worst, bad = 0.0, []
    for r in res:
        exp = expected.get((r['a'], r['b'])) or expected.get((r['b'], r['a']))
        v = r['common_mm3']
        if exp is not None:
            rel = abs(v - exp) / exp
            checks.append(check('thread engagement volume %s in %s' % (r['a'], r['b']),
                                'pass' if rel <= KNOBS['thread_overlap_rel_tol'] else 'fail', round(v, 3),
                                round(exp, 3), 'mm3', 'nominal-diameter shank in the tapped bore: expected pi/4 (d^2 - '
                                'bore^2) x engaged length (stated thread simplification)', 'mech-step-geometry'))
            continue
        if v > ag.VOL_TOL_MM3:
            bad.append('%s overlaps %s by %.4g mm3' % (r['a'], r['b'], v))
        worst = max(worst, v)
        for c in r.get('contacts', []):
            contacts.append(dict(a=r['a'], b=r['b'], area_mm2=round(c['area_mm2'], 4), normal_a=[round(x, 6) for x in
                                                                                              c['normal_a']]))
    checks.insert(0, check('final-pose interference', 'fail' if bad else 'pass', round(worst, 6), ag.VOL_TOL_MM3, 'mm3',
                           '; '.join(bad) if bad else 'B-rep common() of %d candidate pair(s) after a box pre-filter' %
                           len(pairs), 'mech-step-geometry'))
    area = {}
    for c in contacts:
        k = '%s|%s' % (c['a'], c['b'])
        area[k] = round(area.get(k, 0.0) + c['area_mm2'], 4)
    checks.append(check('contact area (cft-5)', 'pass', round(sum(area.values()), 4), None, 'mm2',
                        'planar contacts within %g mm: %s' % (ag.CONTACT_TOL_MM, ', '.join(
                            '%s %g' % (k, v) for k, v in sorted(area.items())[:12]) or 'none'), 'mech-step-geometry'))
    # path
    path = _path(s, stp, moved, pres, expected)
    checks.append(path.pop('check'))
    checks += nut_checks(s, stp, moved, pres)
    return dict(geometry_checks=checks, contacts=contacts, contact_area_mm2=area, path=path,
                geometry_ok=not bad and all(c['verdict'] != 'fail' for c in checks[:-1]),
                path_ok=path['clear'])


NUT_AXIS_TOL_MM = 0.2          # stated: radial offset of a nut's thread axis from its screw axis
NUT_AXIS_TOL_DEG = 0.5
NUT_FREE_PROBE_MM = 0.5        # stated: the small slide each way that a held nut must not be able to make


def _nut_screw(ctx, nut):
    for j in ctx.joints:
        if nut in j['fasteners']:
            sc = next((f for f in j['fasteners'] if _fc.is_headed_screw((ctx.bodies[f]['variant'] or ''))), None)
            if sc:
                return sc, j
    return None, None


def nut_checks(s, stp, moved, pres):
    """B (2026-11-29): a slid-in nut must END where its screw needs it, and the step says honestly what holds it."""
    geo, ctx = s['geo'], s['plan']['ctx']
    out = []
    if stp['kind'] == 'insert-nuts':
        worst_r, worst_a, n = 0.0, 0.0, 0
        for f in moved:
            if not (ctx.bodies[f]['variant'] or '').startswith('gen-tslot-nut'):
                continue
            sc, _j = _nut_screw(ctx, f)
            if sc is None:
                continue
            pn, dn = geo['bodies'][f]['pos'], [geo['bodies'][f]['rot'][i][2] for i in range(3)]
            ps, ds = geo['bodies'][sc]['pos'], [geo['bodies'][sc]['rot'][i][2] for i in range(3)]
            v = [pn[i] - ps[i] for i in range(3)]
            cr = ag.cross(v, ds)
            worst_r = max(worst_r, math.sqrt(sum(x * x for x in cr)))
            worst_a = max(worst_a, math.degrees(math.acos(min(1.0, abs(sum(dn[i] * ds[i] for i in range(3)))))))
            n += 1
        out.append(check('nut on its screw axis at the end pose', 'pass' if worst_r <= NUT_AXIS_TOL_MM and
                         worst_a <= NUT_AXIS_TOL_DEG else 'fail', round(worst_r, 6), NUT_AXIS_TOL_MM, 'mm',
                         '%d T-nut(s): thread axis vs screw axis, worst radial offset %.4g mm, angle %.3g deg (limits '
                         '%g mm, %g deg, stated)' % (n, worst_r, worst_a, NUT_AXIS_TOL_MM, NUT_AXIS_TOL_DEG),
                         'mech-step-geometry'))
        jig = [k for k in ctx.jigs_of.get(stp.get('member'), [])]
        out.append(check('nut held at its station', 'gap', None, None, None,
                         'the nuts are free along the slot (joint oracle: +/- the slot axis; dof_solver does not '
                         'count fasteners as bodies) until held: %s' % (
                             'located next by the bench jig %s; by friction while the member goes in; from the start '
                             'of its join by a locating pin through its screw hole, until its screw replaces it' %
                             ', '.join(jig) if jig else 'no jig: by hand'), 'mech-step-geometry -> assembly_steps.joint_free',
                         level_cap='approximately placed'))
    if stp['kind'] == 'jig-fit' and stp.get('pins'):
        held, free = [], []
        moved = [b for b in moved if ctx.bodies[b].get('screw')]      # the pins / pegs (not the saddle)
        for pn in moved:
            tn = ctx.bodies[pn]['tnut']
            ok_ = _held_by(geo, ctx, tn, ctx.bodies[pn]['member'], pn)
            (held if ok_ else free).append(tn)
        out.append(check('with the pins in, the nuts cannot slide (slot DOF removed)', 'pass' if not free else 'fail',
                         len(held), len(moved), 'nuts held', 'each T-nut swept %g mm each way along the slot meets its '
                         'pin (B-rep)%s' % (NUT_FREE_PROBE_MM, '; free: %s' % ', '.join(free) if free else ''),
                         'mech-step-geometry'))
    elif stp['kind'] == 'jig-fit' and not stp.get('solid'):
        w = ag.worker()
        jg = moved[0]
        held, free = 0, []
        for f in ctx.bodies[jg].get('nuts', []):
            mem = ctx.bodies[jg]['member']
            ax = [geo['bodies'][mem]['rot'][i][2] for i in range(3)]
            ok = True
            for sg in (1, -1):
                r = w('sweep', body=f, vec=[sg * NUT_FREE_PROBE_MM * x for x in ax], obstacles=[jg],
                      vol_tol=ag.VOL_TOL_MM3, full=True)
                if r['volumes'].get(jg, 0.0) <= ag.VOL_TOL_MM3:
                    ok = False
            held += ok
            if not ok:
                free.append(f)
        out.append(check('with the jig fitted the nuts cannot slide (slot DOF removed)', 'pass' if not free else 'fail',
                         held, len(ctx.bodies[jg].get('nuts', [])), 'nuts held',
                         'each nut swept %g mm each way along the slot meets the jig (B-rep)%s' % (
                             NUT_FREE_PROBE_MM, '; free: %s' % ', '.join(free) if free else ''), 'mech-step-geometry'))
        out += go_no_go(geo, ctx, jg)
    if stp['kind'] == 'jig-fit' and stp.get('solid'):
        out += solid_checks(s, stp, moved)
    elif stp['kind'] == 'jig-fit' and stp.get('saddle'):
        out += saddle_checks(s, stp, moved)
    if stp['kind'] == 'fasten' and stp.get('through_jig'):
        out.append(check('nuts of this join at fastening', 'gap', None, None, None,
                         'NOT held and NOT verified here: the solid jig (%s) guides each screw to its station relative '
                         'to the jig\'s external references; it does not reach the nut under the mating part. The nut\'s '
                         'position rests on the bench go / no-go check at loading plus friction during the carry (G8: a '
                         'named gap)' % ', '.join(stp['through_jig'][:1]), 'mech-step-geometry'))
        out += nut_drop_check(s, stp, moved)
    if stp['kind'] == 'fasten' and stp.get('group') and any(f in ctx.pin_of for f in stp['group']):
        out += nut_drop_check(s, stp, moved)
        # held DURING this screw: the nut it drives into is held by this screw's shank in the T-nut stem hole, every
        # nut of the join still to be fastened by its pin, the ones already fastened by their screws
        here = set(s['present'][stp['id']]) | set(moved)
        rows, free = [], []
        for f in stp['group']:
            tn = next((x for x in [ctx.bodies[ctx.pin_of[f]]['tnut']] if f in ctx.pin_of), None)
            if tn is None:
                continue
            mem = ctx.bodies[ctx.pin_of[f]]['member']
            holder = f if (f in moved or f in here) else (ctx.pin_of[f] if ctx.pin_of[f] in here else None)
            ok_ = holder is not None and _held_by(geo, ctx, tn, mem, holder)
            rows.append('%s by %s' % (tn, holder or 'nothing'))
            if not ok_:
                free.append(tn)
        out.append(check('nuts of this join held along the slot while this screw is driven',
                         'pass' if not free else 'fail', len(rows) - len(free), len(rows), 'nuts held',
                         '; '.join(rows) + ('; FREE: %s' % ', '.join(free) if free else '') +
                         ' (each swept %g mm each way along the slot meets its holder, B-rep)' % NUT_FREE_PROBE_MM,
                         'mech-step-geometry'))
        return out
    if stp['kind'] == 'fasten' and any((ctx.bodies[f]['variant'] or '').startswith('gen-tslot-nut') for f in moved):
        out.append(check('what holds the nut while this screw is driven', 'gap', None, None, None,
                         'its T-nut rides loose in the slot: turning is stopped by the slot (the nut is wider than '
                         'the opening both ways); along the slot it is held by friction only (its jig, if used, was '
                         'withdrawn on the bench before the member went in)', 'mech-step-geometry'))
    if stp['kind'] == 'fasten' and not any((ctx.bodies[f]['variant'] or '').startswith('gen-tslot-nut') for f in moved):
        ins = [f for f in moved if _fc.is_headed_screw((ctx.bodies[f]['variant'] or ''))]
        held_by = set()
        for f in ins:
            for j in ctx.joints:
                if f in j['fasteners']:
                    held_by |= {x for x in j['fasteners'] if (ctx.bodies[x]['variant'] or '').startswith('gen-tslot-nut')}
        if held_by:
            out.append(check('what holds the nut while this screw is driven', 'gap', None, None, None,
                             'its T-nut(s) %s ride in the slot: turning stopped by the slot; along the slot held by '
                             'friction only (the jig, if used, was withdrawn on the bench)' % ', '.join(sorted(held_by)),
                             'mech-step-geometry'))
    return out


MISPLACE_OVER_MM = 0.2        # stated: how far past the tooth clearance the negative case displaces a nut
BAND_MM = 0.05                # stated: the saddle's go / no-go is tested this far either side of its threshold


def _shift(w, geo, b, vec, name):
    bd = geo['bodies'][b]
    w('place', bodies={name: dict(key=geo['variants'][bd['variant']]['key'],
                                  pos=[bd['pos'][i] + vec[i] for i in range(3)], rot=bd['rot'])})
    return name


def _hit(w, a, b):
    return w('pairs', pairs=[[a, b]], vol_tol=ag.VOL_TOL_MM3, contact_tol=ag.CONTACT_TOL_MM)[0]['common_mm3'] > ag.VOL_TOL_MM3


def saddle_checks(s, stp, moved):
    """r6: the pin-plate saddle as a go / no-go gauge, by B-rep at its seated pose.
      go       saddle + pegs at the in-use pose: no interference (step_geometry), the plate bearing on the mating
               part, every peg bottomed on its captive nut (contact), arm A on the beam side face (the datum)
      no-go    a nut displaced along the slot by (threshold + BAND) with its peg moved the same way by its upper
               clearance (the most the mating hole lets it follow): the peg meets the T-nut, it cannot seat; and the control at
               (threshold - BAND): it seats. threshold = the peg's clearance stack (upper + lower)
      missing  captive nut missing (T-nut there), and the whole T-nut missing: the peg sinks (sight gap - BAND) further,
               to the plate: the collar shows it; with the nut there it cannot sink BAND (it rests on the nut)
      clamp    hooks under the far face with their stated gap (lift: form closure after the gap); the snap arm's
               spreading force and root strain from contact_forces.snap_fit_cantilever with the core PLA modulus"""
    from mech.custom.assembly_jigs import SADDLE
    geo, ctx = s['geo'], s['plan']['ctx']
    w = ag.worker()
    out = []
    sad = stp['saddle'][0]
    sb = ctx.bodies[sad]
    mem, mate = sb['member'], sb.get('mate')
    pegs = [b for b in moved if ctx.bodies[b].get('screw')]
    ax_m = [geo['bodies'][mem]['rot'][i][2] for i in range(3)]
    present = set(s['present'][stp['id']]) | set(moved)
    # go: bearing, pegs bottomed, datum
    dat = sad if 'side face' in sb['design']['datum'] else None
    pr = [[sad, mate]] + [[p, ctx.bodies[p]['nut']] for p in pegs] + ([[dat, mem]] if dat else [])
    r = w('pairs', pairs=pr, vol_tol=ag.VOL_TOL_MM3, contact_tol=ag.CONTACT_TOL_MM)
    wash = [f for f in present if _fc.is_washer((ctx.bodies.get(f, {}).get('variant') or ''))]
    rw = w('pairs', pairs=[[sad, x] for x in wash], vol_tol=ag.VOL_TOL_MM3, contact_tol=ag.CONTACT_TOL_MM) if wash else []
    bear = (r[0].get('contact_area_mm2') or 0) + sum(x.get('contact_area_mm2') or 0 for x in rw)
    bottomed = sum(1 for x in r[1:1 + len(pegs)] if (x.get('contact_area_mm2') or 0) > 0 or
                   (x.get('dist_mm') is not None and x['dist_mm'] <= ag.CONTACT_TOL_MM))
    datum = r[-1] if dat else None
    ok = bear > 0 and bottomed == len(pegs) and (datum is None or (datum.get('contact_area_mm2') or 0) > 0)
    out.append(check('go: saddle seated (plate bearing, every peg bottomed on its nut, datum face in contact)',
                     'pass' if ok else 'fail', bottomed, len(pegs), 'pegs bottomed',
                     'plate on %s%s: %.4g mm2; datum: %s%s' % (mate, ' and its washers' if rw else '', bear,
                                                              sb['design']['datum'],
                                                              '' if datum is None else ' (arm A contact %.4g mm2)' %
                                                              (datum.get('contact_area_mm2') or 0)),
                     'mech-step-geometry'))
    # no-go and its control
    blocked, tested, ctrl_ok, thr = 0, 0, 0, None
    for p in pegs:
        dz = ctx.bodies[p]['design']
        thr = dz['stack_mm']
        tn = ctx.bodies[p]['tnut']
        nut = ctx.bodies[p]['nut']
        for sg in (1, -1):
            for off, want in ((thr + BAND_MM, True), (max(thr - BAND_MM, 0.0), False)):
                _shift(w, geo, tn, [sg * off * x for x in ax_m], 'X:tn')
                _shift(w, geo, nut, [sg * off * x for x in ax_m], 'X:nut')
                _shift(w, geo, p, [sg * (dz['clear_upper_mm'] - 1e-3) * x for x in ax_m], 'X:peg')   # toward it
                hit = _hit(w, 'X:peg', 'X:tn') or _hit(w, 'X:peg', 'X:nut')
                if want:
                    tested += 1
                    blocked += hit
                else:
                    ctrl_ok += not hit
    out.append(check('no-go: a nut displaced past the threshold stops its peg (the saddle cannot seat)',
                     'pass' if blocked == tested else 'fail', blocked, tested, 'cases blocked',
                     'threshold = the peg clearance stack %.3g mm (upper hole + T-nut stem hole, PEG knob); each nut '
                     'displaced %.3g mm each way with its peg moved the same way by its upper clearance (the most the holes '
                     'allow); control at '
                     '%.3g mm: %d of %d seat; the screw needs the nut on its axis within %g mm, its radial freedom in '
                     'the hole is %.3g mm' % (thr, thr + BAND_MM, max(thr - BAND_MM, 0), ctrl_ok, tested,
                                             NUT_AXIS_TOL_MM, ctx.bodies[pegs[0]]['design']['screw_free_mm']),
                     'mech-step-geometry', threshold_mm=thr,
                     stack_basis=ctx.bodies[pegs[0]]['design'].get('stack_basis'),
                     washer_floats=bool(ctx.bodies[pegs[0]]['design'].get('washer_floats'))))
    # missing nut: sink test
    gap = SADDLE['sight_gap_mm']
    rest_ok, det_c, det_t = 0, 0, 0
    for p in pegs:
        ax = ctx.bodies[p]['insert_axis']
        obst = [b for b in present if b in geo['bodies'] and b not in pegs and b not in stp['saddle']]
        # by pairs at displaced poses (a moved copy: the worker's sweep cache is keyed by body name, not pose)
        _shift(w, geo, p, [BAND_MM * x for x in ax], 'X:sink')
        rest_ok += _hit(w, 'X:sink', ctx.bodies[p]['nut'])
        d = gap - BAND_MM
        for miss, cnt in (([ctx.bodies[p]['nut']], 'c'), ([ctx.bodies[p]['nut'], ctx.bodies[p]['tnut']], 't')):
            ob = [b for b in obst if b not in miss]
            free = True
            for f_ in (1 / 3.0, 2 / 3.0, 1.0):              # along the sink: a third, two thirds, all the way
                _shift(w, geo, p, [d * f_ * x for x in ax], 'X:sink')
                rr = w('pairs', pairs=[['X:sink', o] for o in ob], vol_tol=ag.VOL_TOL_MM3,
                       contact_tol=ag.CONTACT_TOL_MM) if ob else []
                free = free and not any(x['common_mm3'] > ag.VOL_TOL_MM3 for x in rr)
            if cnt == 'c':
                det_c += free
            else:
                det_t += free
    out.append(check('missing nut detected: with no nut the peg sinks to the plate (collar flush), with the nut it '
                     'rests %g mm proud' % gap, 'pass' if rest_ok == det_c == det_t == len(pegs) else 'fail',
                     min(rest_ok, det_c, det_t), len(pegs), 'pegs',
                     'B-rep at displaced poses: with the nut there the peg cannot sink %g mm (%d/%d); captive nut missing: '
                     'it sinks %.3g mm free, checked at a third, two thirds and the full sink (%d/%d); whole T-nut '
                     'missing: %d/%d. A missing WASHER is not detected (the peg passes the '
                     'mating hole either way)' % (BAND_MM, rest_ok, len(pegs), gap - BAND_MM, det_c, len(pegs), det_t,
                                                  len(pegs)), 'mech-step-geometry'))
    # clamp
    hooks = [b for b in stp['saddle'] if ctx.bodies[b].get('snap')]
    if hooks:
        tgt = mate if 'U-clip' in sb['design']['clamp'] else mem      # what the hooks hold
        rh = w('pairs', pairs=[[h, tgt] for h in hooks], vol_tol=ag.VOL_TOL_MM3, contact_tol=ag.CONTACT_TOL_MM)
        clear = all(x['common_mm3'] <= ag.VOL_TOL_MM3 for x in rh)
        lift = []
        for h in hooks:
            _shift(w, geo, h, [-(SADDLE['hook_gap_mm'] + BAND_MM) * x for x in ctx.bodies[h]['insert_axis']], 'X:hk')
            lift.append(_hit(w, 'X:hk', tgt))
        out.append(check('clamp: hooks engaged (lift is form-closed after the stated gap): %s' % sb['design']['clamp'],
                         'pass' if clear and all(lift) else 'fail', sum(lift), len(hooks), 'hooks engage',
                         'at the clamped pose the hooks clear what they hold (%s) by the %g mm hook gap; lifted %g mm '
                         'they meet it' % (ctx.bodies[hooks[0]]['design']['datum'][:120], SADDLE['hook_gap_mm'],
                                           SADDLE['hook_gap_mm'] + BAND_MM), 'mech-step-geometry'))
        out.append(snap_check(s['manager'], sb['design']['arm']))
    return out


def solid_checks(s, stp, moved):
    """r8 (Dustin 2026-11-30: one solid jig, holes "slightly larger than the head of the screw" present from the moment
    it is fitted, located "at external surface references"), by B-rep:
      seat         the jig bears on what it rests on (the mating part / washers / the beam) and its datum faces touch
      holes        at each screw's DRIVEN pose: no interference between the screw (head and shank) and the jig
      driver       each screw's own approach sweep along its axis meets nothing of the jig
      clamp        where one was proven at choice: hooks engaged, snap arm strain (as r6)
    The lift-off over the driven heads is proven on the jig-remove step (its swept path with every screw in)."""
    from mech.custom.assembly_jigs import SADDLE
    geo, ctx = s['geo'], s['plan']['ctx']
    w = ag.worker()
    out = []
    sad = stp['saddle'][0]
    sb = ctx.bodies[sad]
    mem, mate = sb['member'], sb.get('mate')
    present = [b for b in set(s['present'][stp['id']]) if b in geo['bodies']]
    on = [b for b in (sb.get('joins_to') or []) if b in geo['bodies']]
    r = w('pairs', pairs=[[sad, b] for b in on], vol_tol=ag.VOL_TOL_MM3, contact_tol=ag.CONTACT_TOL_MM) if on else []
    touch = {b: round(x.get('contact_area_mm2') or 0, 3) for b, x in zip(on, r)}
    ok = bool(touch) and all(v > 0 for v in touch.values())
    out.append(check('seat: the jig rests on its references (contact)', 'pass' if ok else 'fail', len([v for v in
                     touch.values() if v > 0]), len(touch), 'references in contact',
                     'contact areas %s; located by: %s; clamp: %s' % (touch, sb['design']['datum'], sb['design']['clamp']),
                     'mech-step-geometry'))
    screws = [f for f in (sb.get('screws') or []) if f in geo['bodies']]
    rr = w('pairs', pairs=[[f, sad] for f in screws], vol_tol=ag.VOL_TOL_MM3, contact_tol=ag.CONTACT_TOL_MM)
    bad = [f for f, x in zip(screws, rr) if x['common_mm3'] > ag.VOL_TOL_MM3]
    out.append(check('screw holes: every screw at its driven pose passes the jig (head and shank: zero interference)',
                     'pass' if not bad else 'fail', len(screws) - len(bad), len(screws), 'screws clear',
                     'hole %g mm across = head dk + 2 x %g (knob); %s' % (sb['design']['bore_d_mm'],
                                                                         SADDLE['bore_clear_mm'],
                                                                         'blocked: ' + ', '.join(bad) if bad else
                                                                         'nothing of the jig under any head'),
                     'mech-step-geometry'))
    blocked = []
    for f in screws:
        ax = ctx.bodies[f].get('insert_axis')
        travel = extent_along(geo, [f], ax) + APPROACH_MM
        res = w('sweep', body=f, vec=[x * travel for x in ax], obstacles=[sad], vol_tol=ag.VOL_TOL_MM3, full=True)
        if res['volumes'].get(sad, 0.0) > ag.VOL_TOL_MM3:
            blocked.append(f)
    out.append(check('driver: each screw\'s approach along its axis (its swept B-rep) clears the jig',
                     'pass' if not blocked else 'fail', len(screws) - len(blocked), len(screws), 'screws clear',
                     'the hex key is not modelled as a body: its tip is inside the head\'s socket, inside the hole%s' % (
                         '; blocked: ' + ', '.join(blocked) if blocked else ''), 'mech-step-geometry'))
    if sb.get('clamp_hooks'):                          # r8b: the hooks are part of the ONE jig solid
        tgt = mate if 'U-clip' in sb['design']['clamp'] else mem
        clear = w('pairs', pairs=[[sad, tgt]], vol_tol=ag.VOL_TOL_MM3,
                  contact_tol=ag.CONTACT_TOL_MM)[0]['common_mm3'] <= ag.VOL_TOL_MM3
        _shift(w, geo, sad, [-(SADDLE['hook_gap_mm'] + BAND_MM) * x for x in sb['insert_axis']], 'X:hk')
        lift = _hit(w, 'X:hk', tgt)
        out.append(check('clamp: integral hooks engaged (lift is form-closed after the stated gap): %s' %
                         sb['design']['clamp'], 'pass' if clear and lift else 'fail', int(lift), 1, 'engaged',
                         'one solid jig (hooks fused); at the clamped pose it clears %s, lifted %g mm its hooks meet it; '
                         'fitting and removing flex the arms: snap_fit_cantilever below' % (
                             tgt, SADDLE['hook_gap_mm'] + BAND_MM), 'mech-step-geometry'))
        out.append(snap_check(s['manager'], sb['design']['arm']))
    out.append(retention_check(s, stp, sb, mem))
    out.append(check('nut verification by this jig', 'gap', None, None, None, 'not done: a solid jig with open screw '
                     'holes does not reach the nut under the mating part; no solid-jig feature can verify it without '
                     'occupying the screw hole or reaching through the slot beside the mating part (r5: covered on '
                     'every join)', 'mech-step-geometry'))
    return out


def retention_check(s, stp, sb, mem):
    """r10: a rigid straight-edge jig has no retention; how it stays put while the screws are driven, in order:
      gravity    its face points up in the work's orientation (the jig lies on it)
      re-oriented  a bench sub-assembly turned so the face is up, its stability re-proven (assembly_proof.stability)
      fence      a fence below it carries its weight (gravity into the lip / tab); the driver's side load is not
                 computed (G15)
      hand-held  named"""
    geo, ctx = s['geo'], s['plan']['ctx']
    out_w = [-x for x in sb['insert_axis']]
    down = list(ctx.down)
    up = sum(out_w[i] * -down[i] for i in range(3))
    if up > 0.5:
        return check('jig stays put: gravity (its face is up)', 'pass', round(up, 3), 0.5, 'cos to up',
                     'the jig lies on its face; the driver pushes it down onto it', 'mech-step-geometry', held_by='gravity')
    if stp['unit'] != 'main':
        dn = [-x for x in out_w]
        bodies = [b for b in set(s['present'][stp['id']]) | set(stp['moved']) if b in geo['bodies']
                  and b not in ctx.tools]
        try:
            r2 = stability(geo, bodies, dn)
        except Exception as exc:                       # noqa: BLE001
            r2 = dict(stable=False, error=str(exc)[:120])
        if r2 and r2.get('stable'):
            return check('jig stays put: the bench sub-assembly re-oriented so the jig face is up', 'pass',
                         r2.get('margin_mm'), 0.0, 'mm stability margin',
                         'sub-assembly %s turned with %s down on the bench (stability re-proven: margin %s mm); the jig '
                         'then lies on its face' % (stp['unit'], [round(x, 3) for x in dn], r2.get('margin_mm')),
                         'mech-step-stability', held_by='re-oriented', bench_down=dn)
    Rm = geo['bodies'][mem]['rot']
    loc = [sum(Rm[i][k] * down[i] for i in range(3)) for k in range(3)]     # gravity in the member frame
    dz = sb['design']
    holds = []
    if 'start-end lip' in dz.get('option', '') and loc[2] > 0.5:
        holds.append('the start-end lip')
    if 'end-end lip' in dz.get('option', '') and loc[2] < -0.5:
        holds.append('the far-end lip')
    if 'side tab' in dz.get('option', ''):
        ai = 0 if abs(sum(out_w[i] * Rm[i][0] for i in range(3))) > 0.5 else 1
        if loc[1 - ai] > 0.5:
            holds.append('the side tab')
    if holds and up > -0.5:
        return check('jig stays put: resting on a fence (%s)' % ', '.join(holds), 'pass', None, None, None,
                     'gravity bears it into %s; the driver\'s side load is not computed (G15)' % ', '.join(holds),
                     'mech-step-geometry', held_by='fence')
    return check('jig stays put', 'gap', None, None, None, 'hand-held (named): its face points %s and no fence carries '
                 'it%s' % ('down' if up < -0.5 else 'sideways', '' if stp['unit'] == 'main' else
                       '; turning the bench sub-assembly face-up is not stable'), 'mech-step-geometry',
                 held_by='hand-held')


def snap_check(manager, arm):
    """The snap arm over the beam edge: spreading force P and root strain from contact_forces.snap_fit_cantilever
    (constant section; P and the strain do not depend on mu or the lead-in, which are passed as 0 and whose push-on
    force W is NOT used: the arms are spread by hand, the hook flank is square). E = the core PLA youngsModulus; the
    allowable strain = yieldStrength / E (linear-elastic, stated)."""
    from mech.custom import contact_forces as cf
    E = mprop(manager, 'pla', 'youngsModulus')
    Y = mprop(manager, 'pla', 'yieldStrength')
    if E['value'] is None:
        return check('snap arm spreading force and strain', 'gap', None, None, None, 'no PLA modulus held',
                     'contact_forces.snap_fit_cantilever')
    allow = Y['value'] / E['value'] if Y['value'] else None
    r = cf.snap_fit_cantilever(E['value'], arm['w_mm'] / 1000, arm['t_mm'] / 1000, arm['length_mm'] / 1000,
                               arm['deflection_mm'] / 1000, 0.0, 0.0, allowable_strain=allow)
    out = r.get('outputs') or r
    P = out.get('P_n', out.get('deflection_force_n', out.get('P')))
    eps = out.get('strain', out.get('peak_strain', out.get('epsilon')))
    ok = eps is not None and allow is not None and eps <= allow
    return check('snap arm spreading force and strain (fit and release by hand)', 'pass' if ok else 'gap',
                 None if eps is None else round(eps, 6), None if allow is None else round(allow, 5), 'strain',
                 'arm %g x %g x %g mm spread %g mm: P = %s N, root strain %s vs allowable %s (yieldStrength / E, %s); '
                 'the push-on force W is not used (mu not held, the hooks are spread by hand)' % (
                     arm['length_mm'], arm['w_mm'], arm['t_mm'], arm['deflection_mm'],
                     None if P is None else round(P, 3), None if eps is None else round(eps, 5),
                     None if allow is None else round(allow, 5), E['credibility']),
                 'contact_forces.snap_fit_cantilever', spreading_force_n=None if P is None else round(P, 4),
                 inputs=dict(E_pa=E['value'], E_credibility=E['credibility'], yield_pa=Y['value'], arm=arm))


def nut_drop_check(s, stp, moved):
    """G19 (2026-11-30): under the driver's push before the thread starts, the T-nut (with its captive nut) can drop
    toward the slot floor. B-rep: the drop = the free travel of the T-nut + nut deeper along the screw axis until they
    meet the member (bisection to 0.05 mm, up to 20 mm). Then (a) does the screw still reach the thread: its length
    against the dropped nut's top (screw frame), and (b) is the nut still held along the slot: the dropped T-nut swept
    0.5 mm each way meets the screw at the pose where its tip meets the nut."""
    geo, ctx = s['geo'], s['plan']['ctx']
    w = ag.worker()
    out = []
    for f in moved:
        pn = ctx.pin_of.get(f)
        if pn is not None:
            tn, nut, mem = ctx.bodies[pn]['tnut'], ctx.bodies[pn]['nut'], ctx.bodies[pn]['member']
            top = ctx.bodies[pn]['design']['nut_top_mm']
        else:                                          # r8: no pin: the joint's own T-nut, nut and member
            jn = next((j for j in ctx.joints if f in j['fasteners']), None)
            if jn is None:
                continue
            tn = next((x for x in jn['fasteners'] if (ctx.bodies[x]['variant'] or '').startswith('gen-tslot-nut')), None)
            nut = next((x for x in jn['fasteners'] if _fc.is_nut((ctx.bodies[x]['variant'] or ''))), None)
            if not (tn and nut and _fc.is_headed_screw((ctx.bodies[f]['variant'] or ''))):
                continue
            mem = jn['b']
            axf = ctx.bodies[f]['insert_axis']
            nb = geo['bodies'][nut]
            mN = float(ag.variant_spec(s['manager'], nb['variant'])['spec']['m'])
            topw = [nb['pos'][i] + nb['rot'][i][2] * mN for i in range(3)]
            top = sum((topw[i] - geo['bodies'][f]['pos'][i]) * axf[i] for i in range(3))
        ax = ctx.bodies[f]['insert_axis']
        lo, hi = 0.0, None
        for d in (0.5, 1, 2, 4, 8, 20):
            _shift(w, geo, tn, [d * x for x in ax], 'D:tn')
            if _hit(w, 'D:tn', mem):
                hi = d
                break
            lo = d
        if hi is None:
            out.append(check('G19 nut drop under the driver\'s push', 'gap', None, None, 'mm', 'the T-nut meets nothing '
                             'within 20 mm deeper', 'mech-step-geometry'))
            continue
        while hi - lo > 0.05:
            mid = (lo + hi) / 2
            _shift(w, geo, tn, [mid * x for x in ax], 'D:tn')
            if _hit(w, 'D:tn', mem):
                hi = mid
            else:
                lo = mid
        drop = lo
        from mech.custom.assembly_geometry import variant_spec
        sp = variant_spec(s['manager'], ctx.bodies[f]['variant'])['spec']
        reach = sp['L'] - (top + drop)
        back = max(reach, 0.0)
        _shift(w, geo, tn, [drop * x for x in ax], 'D:tn')
        _shift(w, geo, f, [-back * x for x in ax], 'D:sc')
        held = True
        for sg in (1, -1):
            _shift(w, geo, tn, [drop * ax[i] + sg * NUT_FREE_PROBE_MM * geo['bodies'][mem]['rot'][i][2]
                                for i in range(3)], 'D:tn2')
            held = held and _hit(w, 'D:tn2', 'D:sc')
        out.append(check('G19 nut drop under the driver\'s push: the screw still reaches the thread and the nut is still '
                         'held', 'pass' if reach > 0 and held else 'fail', round(reach, 3), 0.0, 'mm reach',
                         '%s can drop %.2f mm to the slot floor (B-rep); the screw (L %g) then reaches the nut top with '
                         '%.3f mm to spare; at that pose the dropped T-nut swept %g mm each way along the slot %s the '
                         'screw shank' % (tn, drop, sp['L'], reach, NUT_FREE_PROBE_MM, 'meets' if held else 'MISSES'),
                         'mech-step-geometry', drop_mm=round(drop, 3)))
    return out


def _unused_marker():
    pass


def go_no_go(geo, ctx, jg):
    """The beam jig as a go / no-go gauge (Dustin 2026-11-30: it "does not fit all the way into the beam if the nuts
    are not slotted in correctly"), by B-rep at its SEATED pose:
      go      every nut at its station: no interference, the seating face (lip on the start end face) in contact;
      no-go   one nut displaced along the slot by the tooth clearance + MISPLACE_OVER_MM: interference with a tooth
              (the jig cannot seat); a nut MISSING: whether the jig still seats (it does: a tooth-gap gauge cannot
              see an absent nut); a nut turned end for end: the sloped T-nut is symmetric, so no case exists.
    Detection threshold = the tooth clearance each side (assembly_jigs JIG['clearance_mm'], a knob)."""
    from mech.custom.assembly_jigs import JIG
    w = ag.worker()
    mem = ctx.bodies[jg]['member']
    nuts = list(ctx.bodies[jg].get('nuts', []))
    ax = [geo['bodies'][mem]['rot'][i][2] for i in range(3)]
    out = []
    r = w('pairs', pairs=[[jg, mem]] + [[jg, n] for n in nuts], vol_tol=ag.VOL_TOL_MM3, contact_tol=ag.CONTACT_TOL_MM)
    seat_ok = all(x['common_mm3'] <= ag.VOL_TOL_MM3 for x in r) and r[0].get('contact_area_mm2', 0) > 0
    out.append(check('go: with every nut at its station the jig seats (no interference, seating face in contact)',
                     'pass' if seat_ok else 'fail', round(r[0].get('contact_area_mm2', 0), 3), None, 'mm2 seat contact',
                     'datums: the start end face of %s (lip) and its slot opening (teeth); placed straight on from the '
                     'side, normal to the face' % mem, 'mech-step-geometry'))
    off = JIG['clearance_mm'] + MISPLACE_OVER_MM
    blocked, tested = 0, 0
    for n in nuts[:4]:                          # up to four nuts per design (identical stations repeat)
        b = geo['bodies'][n]
        key = geo['variants'][b['variant']]['key']
        for sg in (1, -1):
            w('place', bodies={'X:' + n: dict(key=key, pos=[b['pos'][i] + sg * off * ax[i] for i in range(3)],
                                              rot=b['rot'])})
            rr = w('pairs', pairs=[[jg, 'X:' + n]], vol_tol=ag.VOL_TOL_MM3, contact_tol=ag.CONTACT_TOL_MM)[0]
            tested += 1
            blocked += rr['common_mm3'] > ag.VOL_TOL_MM3
    out.append(check('no-go: a nut displaced %g mm along the slot stops the jig seating' % off,
                     'pass' if blocked == tested else 'fail', blocked, tested, 'cases blocked',
                     'detection threshold = the tooth clearance %g mm each side (knob): a nut off its station by more '
                     'than that meets a tooth; compare the screw\'s need (nut on axis within %g mm, its lateral freedom '
                     'in the hole about 0.25 mm)' % (JIG['clearance_mm'], NUT_AXIS_TOL_MM), 'mech-step-geometry',
                     threshold_mm=JIG['clearance_mm']))
    out.append(check('no-go: a missing nut', 'gap', None, None, None, 'a tooth-gap gauge seats with a nut absent (the '
                     'teeth never touch the nut): a missing nut is NOT detected by seating; it needs a presence feature '
                     '(e.g. a prong that must bottom on the nut stem), not built', 'mech-step-geometry'))
    out.append(check('no-go: a nut turned end for end', 'pass', None, None, None, 'not a case: the sloped T-nut is '
                     'symmetric end for end (and cannot enter the slot turned 90 degrees)', 'mech-step-geometry'))
    return out


def _held_by(geo, ctx, nut, member, holder):
    """True when the nut, swept NUT_FREE_PROBE_MM each way along the member's axis, meets the holder (B-rep)."""
    w = ag.worker()
    ax = [geo['bodies'][member]['rot'][i][2] for i in range(3)]
    for sg in (1, -1):
        r = w('sweep', body=nut, vec=[sg * NUT_FREE_PROBE_MM * x for x in ax], obstacles=[holder],
              vol_tol=ag.VOL_TOL_MM3, full=True)
        if r['volumes'].get(holder, 0.0) <= ag.VOL_TOL_MM3:
            return False
    return True


def _path(s, stp, moved, pres, expected):
    geo, ctx = s['geo'], s['plan']['ctx']
    w = ag.worker()
    if stp['kind'] == 'fasten' or stp.get('pins') or stp.get('solid'):   # a screw, a pin, a solid jig on the axis
        per, blocked = {}, []
        # within one group the nuts and washers go on before their screws: each body is checked against what is
        # there and against the group's bodies that went in before it, never against a screw still to come
        moved = sorted(moved, key=lambda x: _fc.is_headed_screw((ctx.bodies[x]['variant'] or '')))
        for n_, f in enumerate(moved):
            if ctx.bodies[f].get('snap'):                  # a snap hook passes the edge by its arm flexing (proven
                per[f] = dict(direction=None, travel_mm=0.0, blocking=[],   # by snap_check), not by a rigid sweep
                              note='snap hook: passes the beam edge by the arm spreading (snap_check)')
                continue
            ax = ctx.bodies[f].get('insert_axis') or stp.get('direction')
            ax = list(ax)
            travel = extent_along(geo, [f], ax) + APPROACH_MM
            vec = [x * travel for x in ax]
            env = _sweep_env(geo, [f], vec)
            obst = [p for p in pres + moved[:n_] if _meet(world_bbox(geo, p), env)]
            body = f                                       # r10: the WHOLE solid, exactly as rendered: no sub-solid
            if ctx.bodies[f].get('rigid_variant'):         # (a flex contract is not enabled in r10)
                blocked.append('%s carries a rigid_variant (a sub-solid sweep): refused (r10 rule)' % f)
            r = w('sweep', body=body, vec=vec, obstacles=obst, vol_tol=ag.VOL_TOL_MM3, full=True) if obst else dict(volumes={})
            hits = []
            for o, v in r['volumes'].items():
                exp = expected.get((f, o))
                if exp is not None:
                    if abs(v - exp) > KNOBS['thread_overlap_rel_tol'] * exp + 0.5:
                        hits.append('%s (%.4g mm3 swept vs the %.4g mm3 thread engagement)' % (o, v, exp))
                elif v > ag.VOL_TOL_MM3:
                    hits.append('%s (%.4g mm3)' % (o, v))
            per[f] = dict(direction=[round(x, 9) for x in ax], travel_mm=round(travel, 4), blocking=hits)
            if hits:
                blocked.append('%s blocked by %s' % (f, ', '.join(hits)))
        c = check('insertion path (swept B-rep)', 'fail' if blocked else 'pass', len(blocked), 0, 'blocked screws',
                  '; '.join(blocked) or 'each screw along its axis over its travel: clear (its own thread engagement '
                  'excepted, equal to the formula)', 'mech-step-geometry')
        return dict(clear=not blocked, per_body=per, direction=stp.get('direction'), check=c, alternatives=[])
    planned = stp.get('direction')
    tried = []
    dirs = [tuple(planned)] + [d for d in st.AXES if list(d) != list(planned)]
    chosen = None
    for d in dirs:
        travel = exit_travel(geo, d)
        vec = [x * travel for x in d]
        env = _sweep_env(geo, moved, vec)
        obst = [p for p in pres if _meet(world_bbox(geo, p), env)]
        hits = {}
        for b in moved:
            if not obst:
                break
            r = w('sweep', body=b, vec=vec, obstacles=obst, vol_tol=ag.VOL_TOL_MM3)
            for o, v in r['volumes'].items():
                if v > ag.VOL_TOL_MM3 or (r.get('inexact') and o in r['volumes']):
                    hits[o] = max(hits.get(o, 0.0), round(v, 4))   # an inexact sweep never says clear
        tried.append(dict(direction=list(d), travel_mm=round(travel, 4), clear=not hits, blocking=hits))
        if not hits:
            chosen = tried[-1]
            break
    if chosen is None:
        c = check('insertion path (swept B-rep)', 'fail', None, None, None, 'no clear straight path along any axis: '
                  + '; '.join('%s blocked by %s' % (t['direction'], ', '.join(sorted(t['blocking']))) for t in tried),
                  'mech-step-geometry')
        return dict(clear=False, direction=None, travel_mm=None, alternatives=tried, check=c)
    note = 'clear along %s over %.1f mm' % (chosen['direction'], chosen['travel_mm'])
    if chosen['direction'] != list(planned):
        note += ' (the planned %s was blocked by %s)' % (list(planned), ', '.join(sorted(tried[0]['blocking'])))
    c = check('insertion path (swept B-rep)', 'pass', chosen['travel_mm'], None, 'mm', note, 'mech-step-geometry')
    return dict(clear=True, direction=chosen['direction'], travel_mm=chosen['travel_mm'], alternatives=tried, check=c)


# ---- mobility ------------------------------------------------------------------------------------------------------

def _view(manager, assembly, bodies):
    """A read-only view of the rows: the assembly's instances in `bodies` and the joints among them (fasteners
    included when present). dof_solver reads it like the tree."""
    from types import SimpleNamespace
    pref = assembly + '/part/'
    keep = {pref + b for b in bodies}
    tables = {}
    for cls in ('MechPartInstance', 'MechJoint', 'MechAssembly'):
        rows = {}
        for r in _all(manager, cls):
            if _g(r, 'assembly_ref', _g(r, 'name')) != assembly and cls != 'MechAssembly':
                continue
            if cls == 'MechPartInstance' and _g(r, 'name') not in keep:
                continue
            if cls == 'MechJoint':
                if _g(r, 'instance_a') not in keep or _g(r, 'instance_b') not in keep:
                    continue
                fr = st._jl(_g(r, 'fastener_refs_json'), [])
                if any(f not in keep for f in fr):
                    continue
            rows[_g(r, 'name')] = r
        tables[cls] = rows
    for cls in ('MechFeature', 'MechPartVariant'):
        tables[cls] = {_g(r, 'name'): r for r in _all(manager, cls)}
    return SimpleNamespace(objectTables=tables, idList=[])


def step_mobility(manager, assembly='', step='', **_):
    """mech-step-mobility: dof_solver (mxc-2, existing) on the partial assembly after the step."""
    from mech.custom.dof_solver import solve_dof
    s, stp = _get(manager, assembly, step)
    ctx = s['plan']['ctx']
    after = list(dict.fromkeys(s['present'][step] + stp['all_moved']))
    view = _view(manager, assembly, after)
    asm = next(a for a in _all(manager, 'MechAssembly') if _g(a, 'name') == assembly)
    from types import SimpleNamespace
    ground = s['plan']['units'][stp['unit']]['base']
    a2 = SimpleNamespace(name=assembly, ground_instance='%s/part/%s' % (assembly, ground))
    r = solve_dof(a2, view)
    parts = [b for b in after if b not in ctx.fast]
    moved_parts = [b for b in stp['all_moved'] if b not in ctx.fast]
    free = {b: r['instances'].get('%s/part/%s' % (assembly, b), {}).get('free', []) for b in moved_parts}
    note = 'mobility %s over %d part(s); ' % (r.get('assembly_mobility'), len(parts))
    if stp['kind'] == 'fasten':
        pair = stp.get('pair', [])
        g = [x for x in r['groups'] if all('%s/part/%s' % (assembly, p) in x for p in pair)]
        ok = bool(g)
        note += 'after the screws %s and %s are one rigid group' % tuple(pair) if ok else \
            'after the screws %s and %s are NOT one rigid group' % tuple(pair)
        verdict = 'pass' if ok else 'fail'
        if not ok:
            un = [u for u in r['under_constrained'] if u['instance'].split('/part/')[-1] in pair]
            if un and all(set(u['unintended']) <= {'rz', 'rx', 'ry'} for u in un):
                verdict, note = 'gap', note + ' (%s)' % '; '.join(u['why'] for u in un)[:300]
    else:
        verdict = 'pass'
        note += 'free before fastening: %s' % ', '.join('%s %s' % (b, f or 'none') for b, f in free.items())
    return dict(mobility_check=check('mobility after the join (dof_solver)', verdict, r.get('assembly_mobility'),
                                     None, 'dof', note, 'mech-step-mobility -> dof_solver.solve_dof'),
                mobility=r.get('assembly_mobility'), moved_free=free)


# ---- fit -------------------------------------------------------------------------------------------------------------

#: r8: Dustin ruled (2026-11-30) to KEEP the engagement check ("if the threading size is wrong just change out the
#: screws"): 'engagement-1d' is the default. 'proof-load' (a screw in a standard steel nut checked by nut strength,
#: proof load vs bolt load, the proof load a named data gap when not held) stays as a non-default option.
NUT_RULE = 'engagement-1d'          # default (Dustin 2026-11-30 reversed the relaxation); 'proof-load' = option


def _nut_rule(manager, c, fr, insts, assembly):
    """Replace a thread-engagement finding on a screw in a standard nut by the nut-strength check (NUT_RULE)."""
    kind = c.get('kind') if isinstance(c, dict) else _g(c, 'kind')
    if NUT_RULE != 'proof-load' or kind != 'thread_engagement_short':
        return c
    nuts = [f for f in fr if (_g(insts.get('%s/part/%s' % (assembly, f)), 'variant_ref') or '').startswith(_fc.role_prefixes(None, 'nut'))]
    if not nuts:
        return c                                        # tapped into a part: the engagement rule stands
    vn = _g(insts.get('%s/part/%s' % (assembly, nuts[0])), 'variant_ref')
    dims = st._jl(_g(next((v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == vn), None), 'dims_json'), {})
    proof = next((dims[k] for k in ('proof_load_n', 'proof_load_kn', 'proof_load') if k in dims), None)
    if proof is None:
        return dict(kind='thin_nut_proof_load_not_held', severity='warning',
                    detail='%s in %s: the screw is in a standard steel nut, so the nut-strength rule applies (proof '
                           'load vs bolt load; r8 default, awaiting Dustin): the proof load of %s is not held from an '
                           'acceptable source (data gap); the 1 x d engagement finding (%s) is kept as information' % (
                               nuts[0], vn, vn, str(c.get('detail_json', c.get('detail', '')))[:120]))
    return dict(kind='nut_proof_load', severity='warning', detail='%s: proof load %s held; the joint bolt load is not '
                'computed here (G6)' % (vn, proof))


def step_fit(manager, assembly='', step='', **_):
    """mech-step-fit: fit_checks (existing) on the joints this step makes."""
    from mech.custom import fit_checks as fc
    s, stp = _get(manager, assembly, step)
    ctx = s['plan']['ctx']
    after = set(s['present'][step] + stp['all_moved'])
    moved = set(stp['all_moved'])
    insts = {_g(i, 'name'): i for i in _all(manager, 'MechPartInstance') if _g(i, 'assembly_ref') == assembly}
    out, made, capture_fits = [], [], []
    for jr in _all(manager, 'MechJoint'):
        if _g(jr, 'assembly_ref') != assembly or not _g(jr, 'valid', True):
            continue
        a, b = _g(jr, 'instance_a').split('/part/')[-1], _g(jr, 'instance_b').split('/part/')[-1]
        fr = [x.split('/part/')[-1] for x in st._jl(_g(jr, 'fastener_refs_json'), [])]
        if not ({a, b} <= after and ({a, b} & moved or set(fr) & moved)):
            continue
        if fr and not set(fr) <= after:
            continue
        jname = _g(jr, 'name').split('/joint/')[-1]
        made.append(jname)
        lim = st._jl(_g(jr, 'limits_json'), {})
        if _g(jr, 'kind') == 'fixed' and fr:
            for c in fc.check_fastened_joint(jr, insts, manager, assembly):
                out.append(_nut_rule(manager, c, fr, insts, assembly))
            continue
        if lim.get('capture'):                      # a captured panel: its thickness against each slot opening
            pv = next((v for v in _all(manager, 'MechPartVariant') if _g(v, 'name') == _g(insts[_g(jr, 'instance_a')],
                                                                                       'variant_ref')), None)
            t = float(st._jl(_g(pv, 'dims_json'), {}).get('thickness_mm', 0) or 0)
            for c in lim['capture']:
                sf = next((f for f in _all(manager, 'MechFeature') if _g(f, 'name') == c.get('slot')), None)
                op = float(st._jl(_g(sf, 'dims_json'), {}).get('opening', 0) or 0) if sf is not None else 0
                if op and t:
                    cl = (op - t) / 2.0
                    capture_fits.append('%s in %s: (%g - %g) / 2 = %.3g mm a side' % (jname, c['member'], op, t, cl))
                    if cl < 0:
                        out.append(dict(kind='capture', severity='error', detail='%s: panel %g mm thicker than the '
                                        '%g mm slot opening of %s' % (jname, t, op, c['member'])))
            continue
        fa = next((f for f in _all(manager, 'MechFeature') if _g(f, 'name') == _g(jr, 'feature_a')), None)
        fb = next((f for f in _all(manager, 'MechFeature') if _g(f, 'name') == _g(jr, 'feature_b')), None)
        if fa is not None and fb is not None:          # a direct mate (a key in a slot): the pairing rule
            pr = fc.feature_pairing(fa, fb)
            if pr.get('ok') is False:
                out.append(dict(kind='wrong_pairing', severity='error', detail=dict(pr, joint=jname)))
    # r8: the thread size against the tool x material junction limit (min_thread_d_mm) of the printed parts in the
    # stack (fastener_variants.thread_limit: the largest governs; machine from the route, else the process class)
    from mech.custom.fastener_variants import thread_limit
    from mech.custom.assembly_geometry import variant_spec
    tl_notes = []
    for jr in _all(manager, 'MechJoint'):
        jn = (_g(jr, 'name') or '').split('/joint/')[-1]
        if _g(jr, 'assembly_ref') != assembly or jn not in made:
            continue
        frs = st._jl(_g(jr, 'fastener_refs_json'), [])
        vs = [_g(insts.get(f), 'variant_ref') or '' for f in frs]
        scr = next((v for v in vs if _fc.is_headed_screw(v)), None)
        if not scr:
            continue
        d = float(variant_spec(manager, scr)['spec']['d'])
        parts = vs + [_g(insts.get(_g(jr, 'instance_a')), 'variant_ref'), _g(insts.get(_g(jr, 'instance_b')),
                                                                               'variant_ref')]
        tl = thread_limit(manager, [p for p in parts if p])
        if tl['value'] is None:
            if tl['gaps']:
                out.append(dict(kind='min_thread_not_held', severity='warning', detail='%s: %s' % (jn, '; '.join(
                    tl['gaps']))))
            continue
        tl_notes.append('%s M%g vs min %g (%s)' % (jn, d, tl['value'], tl['governing_part']))
        if d < tl['value'] - 1e-9:
            out.append(dict(kind='thread_below_junction_minimum', severity='error', detail='%s: M%g < the minimum '
                            'feasible thread %g mm of %s (tool x material junction limit)' % (
                                jn, d, tl['value'], tl['governing_part'])))
    errs = [c for c in out if (c.get('severity') if isinstance(c, dict) else _g(c, 'severity')) == 'error']
    warns = [c for c in out if c not in errs]
    verdict = 'fail' if errs else ('gap' if warns else 'pass')
    note = '%d joint(s) checked (%s)' % (len(made), ', '.join(made[:6]))
    if capture_fits:
        note += '; capture clearance ' + '; '.join(capture_fits[:4])
    if tl_notes:
        note += '; thread size (tool x material): ' + '; '.join(tl_notes[:3])
    if out:
        note += '; ' + '; '.join('%s %s' % (c.get('kind', ''), str(c.get('detail', c.get('detail_json', '')))[:220])
                                 for c in out[:3])
    return dict(fit_check=check('fit numbers (fit_checks)', verdict, len(errs), 0, 'errors', note,
                                'mech-step-fit -> fit_checks.check_fastened_joint / feature_pairing'),
                joints_made=made)


# ---- physics: insertion run ------------------------------------------------------------------------------------------

def _core_e(manager, material, condition='printed-XY'):
    from materialsScience import material_view as mvw
    for cond in (condition, ''):
        try:
            v = mvw.value(manager, material, 'youngsModulus', condition=cond)
        except Exception:
            v = None
        if v and v.get('value'):
            return float(v['value']), '%s youngsModulus %s (%s%s)' % (material, cond or '-', v.get('basis'),
                                                                    ', prior' if v.get('is_prior') else '')
    return None, 'no youngsModulus for %s' % material


def _mu(manager, a, b):
    """(mu_s, mu_k, basis) from MechMaterialOption friction rows (either order), or (None, None, why)."""
    for x, y in ((a, b), (b, a)):
        row = next((r for r in _all(manager, 'MechMaterialOption') if _g(r, 'name') == x), None)
        if row is None:
            continue
        tab = st._jl(_g(row, 'properties_json'), {}).get('friction_json', {})
        tab = tab.get('value', tab) if isinstance(tab, dict) else {}
        hit = tab.get(y) if isinstance(tab, dict) else None
        if isinstance(hit, dict) and hit.get('mu_static') is not None:
            return float(hit['mu_static']), float(hit.get('mu_kinetic', hit['mu_static'])), \
                'MechMaterialOption %s friction_json[%s] (%s)' % (x, y, hit.get('basis', 'basis not stated'))
    return None, None, 'no friction row for %s on %s' % (a, b)


# ---- inputs with their credibility (Dustin 2026-11-29: physics inputs come from material properties, graded by the
# existing credibility system) -------------------------------------------------------------------------------------
HAND_CAP = 'hand-assembly'


def credibility(held, reasons):
    """The coverage system's own words (materialsScience.material_coverage): a held value whose basis is in TRUSTED,
    not a prior, in the asked condition -> valid; held otherwise (derived / knob / prior / stand-in / default
    condition) -> provisional; not held -> invalid."""
    return 'invalid' if not held else ('provisional' if reasons else 'valid')


def mprop(manager, material, prop, condition=''):
    """One core material value (materialsScience.material_view.value) with its provenance and credibility."""
    from materialsScience import material_view as mvw
    from materialsScience.material_coverage import TRUSTED
    try:
        v = mvw.value(manager, material, prop, condition=condition) if material else None
    except Exception as exc:
        v, err = None, str(exc)[:160]
    else:
        err = ''
    if not v or (v.get('value') is None and v.get('text') is None):
        return dict(property=prop, material=material or '?', condition=condition, value=None, unit=None, basis='missing',
                    source=err or 'not held in the core material model', credibility='invalid',
                    reasons=['not held'])
    reasons = []
    if v.get('basis') not in TRUSTED:
        reasons.append('basis %s' % v.get('basis'))
    if v.get('is_prior'):
        reasons.append('prior (verify)')
    if condition and v.get('condition') != condition:
        reasons.append('condition %r not held; default used' % condition)
    return dict(property=prop, material=material, condition=v.get('condition') or '', value=v.get('value', v.get('text')),
                unit=v.get('unit'), basis=v.get('basis'), source=v.get('source'), credibility=credibility(True, reasons),
                reasons=reasons)


def friction_pair(manager, a, b, condition=''):
    """mu for a on b. Reads materialsScience.material_view.interaction(manager, a, b, 'friction') when it exists (the
    core reader being built: a material against itself = its inherent property, two materials = a relational
    interaction row); until then the existing place: the core frictionTable mirror of MechMaterialOption.friction_json
    (either way round), and for a material against ITSELF its inherent frictionCoefficient (the coverage system's own
    stand-in for frictionTable, graded provisional). Never a default. -> (mu_static, mu_kinetic, [input])."""
    from materialsScience import material_view as mvw
    if hasattr(mvw, 'interaction'):
        try:
            r = mvw.interaction(manager, a, b, 'friction', condition_a=condition, condition_b=condition)
        except Exception as exc:
            r = dict(value=None, gaps=[str(exc)[:160]])
        val = r.get('value')
        cred = r.get('credibility') or r.get('grade') or ('invalid' if val is None else 'provisional')
        rec = dict(property='friction (interaction)', material='%s on %s' % (a, b), condition=condition,
                   value=val, unit=r.get('unit', '-'), basis=r.get('basis', 'missing' if val is None else ''),
                   source='%s (%s)' % (r.get('source', ''), r.get('source_row', '')), credibility=cred,
                   reasons=list(r.get('gaps') or []), self_interaction=r.get('self'), derived=r.get('derived'))
        if val is None:
            return None, None, [rec]
        mu_s = val.get('mu_static', val.get('value')) if isinstance(val, dict) else float(val)
        mu_k = val.get('mu_kinetic', mu_s) if isinstance(val, dict) else float(val)
        return float(mu_s), float(mu_k), [rec]
    names = {'steel': ('steel', 'steel_carbon'), 'pla': ('pla',)}
    for x, y in ((a, b), (b, a)):
        t = mprop(manager, x, 'frictionTable', condition)
        if t['value'] is None:
            continue
        try:
            tab = json.loads(t['value']) if isinstance(t['value'], str) else dict(t['value'])
        except (TypeError, ValueError):
            tab = {}
        for yn in names.get(y, (y,)):
            hit = tab.get(yn)
            if isinstance(hit, dict) and hit.get('mu_static') is not None:
                t = dict(t, property='frictionTable[%s] (pair, existing reader)' % yn, material='%s on %s' % (x, y),
                         value=dict(mu_static=hit['mu_static'], mu_kinetic=hit.get('mu_kinetic')), self_interaction=False)
                if hit.get('basis') and hit['basis'] not in ('measured', 'cited'):
                    t['reasons'] = t['reasons'] + ['pair basis %s' % hit['basis']]
                    t['credibility'] = 'provisional'
                return float(hit['mu_static']), float(hit.get('mu_kinetic', hit['mu_static'])), [t]
    if a == b:                                   # a material against itself: its inherent property
        st_ = mprop(manager, a, 'frictionCoefficient', condition)
        if st_['value'] is not None:
            st_ = dict(st_, material='%s on itself' % a, self_interaction=True, reasons=st_['reasons'] + [
                'stand-in: the inherent frictionCoefficient for %s on itself (no self entry in frictionTable)' % a],
                credibility='provisional')
            return float(st_['value']), float(st_['value']), [st_]
    return None, None, [dict(property='friction', material='%s on %s' % (a, b), condition=condition, value=None,
                             unit='-', basis='missing', source='no interaction held (pair) in the core material model',
                             credibility='invalid', reasons=['not held'], self_interaction=a == b)]


def hand_limit(manager, key, unit):
    """A human-side input from the hand-assembly capability's limit rows (capability_coverage.limit_view), graded by
    capability_coverage.uncited_reasons. Missing -> invalid (a named gap)."""
    from mech.custom.capability_coverage import limit_view, uncited_reasons
    rows = [limit_view(r) for r in _all(manager, 'ManufacturingLimit') if _g(r, 'capability_ref') == HAND_CAP
            and _g(r, 'key') == key]
    if not rows or rows[0]['value'] is None:
        return dict(property=key, material=HAND_CAP, condition='', value=None, unit=unit, basis='missing',
                    source='no %s limit row on the %s capability' % (key, HAND_CAP), credibility='invalid',
                    reasons=['not held'])
    lim = rows[0]
    why = uncited_reasons(lim)
    return dict(property=key, material=HAND_CAP, condition='', value=lim['value'], unit=lim['unit'], basis=lim['basis'],
                source='%s (%s)' % (lim['name'], lim['source'] or 'no source'), credibility=credibility(True, why),
                reasons=why)


def push_key(along_gravity):
    """G14: which hand push limit a path needs, by its direction against gravity (cos of the angle to 'down'):
    within 45 degrees of down -> push_down_force_n, of up -> push_up_force_n, else push_force_n (the person faces
    the work). Unknown direction -> the weakest of the three, push_up_force_n."""
    if along_gravity is None:
        return 'push_up_force_n', 'path direction unknown: the weakest push limit'
    c = math.sqrt(0.5)
    if along_gravity >= c:
        return 'push_down_force_n', 'the path runs within 45 degrees of down'
    if along_gravity <= -c:
        return 'push_up_force_n', 'the path runs within 45 degrees of up'
    return 'push_force_n', 'the path runs within 45 degrees of horizontal; the person faces the work'


def weakest(inputs):
    order = {'valid': 0, 'provisional': 1, 'invalid': 2}
    return max((i['credibility'] for i in inputs), key=lambda g: order[g], default='valid')


def derived(name, value, unit, how, inputs):
    return dict(property=name, material='derived', condition='', value=value, unit=unit, basis='derived',
                source='derived from %s: %s' % (', '.join(i['property'] for i in inputs), how),
                credibility='provisional' if weakest(inputs) == 'valid' else weakest(inputs),
                reasons=['derived'] + sorted({r for i in inputs for r in i.get('reasons', [])}))


def downsample(ts, cols, n):
    """At most n samples, uniform in index, every column's peak |value| sample kept (the stated rule)."""
    m = len(ts)
    if m <= n:
        return list(range(m))
    keep = set(int(round(i * (m - 1) / (n - 1))) for i in range(n))
    for c in cols:
        if c:
            keep.add(max(range(m), key=lambda i: abs(c[i] or 0.0)))
    return sorted(keep)


def _write_run(manager, name, steps, coord, report, inputs_sha, engine, drive_source='ghost'):
    from mech.custom.library_rows import _persist, _put
    from mech.mech_motion_basis import MechMotionRun, MechMotionSimState
    ts = [x['t_s'] for x in steps]
    idx = downsample(ts, [[x.get('drive') for x in steps], [x.get('stop_force', 0.0) for x in steps]],
                     KNOBS['record_samples'])
    _put(manager, MechMotionRun, dict(name=name, motion_case_ref='', load_case_ref='', engine='polari',
                                      engine_version=engine, worker='framework', ok=True,
                                      report_json=_j(report), provenance_json=_j(dict(provenance=PROV, analysis=report.get(
                                          'analysis'))), inputs_sha256=inputs_sha, drive_source=drive_source,
                                      started=time.strftime('%Y-%m-%dT%H:%M:%S'), finished=time.strftime('%Y-%m-%dT%H:%M:%S')))
    for k, i in enumerate(idx):
        x = steps[i]
        _put(manager, MechMotionSimState, dict(name='%s/state/%04d' % (name, k), simulation_run_ref='', run_ref=name,
                                               step=k, time=x['t_s'], t_s=x['t_s'], q=x.get('q', 0.0),
                                               q_dot=x.get('q_dot', 0.0), q_ddot=x.get('q_ddot', 0.0),
                                               drive=x.get('drive', 0.0), friction=x.get('friction', 0.0),
                                               normal=x.get('normal', 0.0), power_w=x.get('power_w', 0.0),
                                               at_limit=bool(x.get('at_limit', False)),
                                               stop_force=x.get('stop_force', 0.0)))
    _persist(manager, 'mech-assembly-step-proof')
    return idx


def step_insertion_run(manager, assembly='', step='', path_json='', contacts_json='', **_):
    """mech-step-insertion-run (module doc). path / contacts from mech-step-geometry (flow through the solution)."""
    from mech.custom import contact_forces as cf
    from mech.custom import motion_engine as me
    s, stp = _get(manager, assembly, step)
    geo, ctx = s['geo'], s['plan']['ctx']
    path = path_json if isinstance(path_json, dict) else st._jl(path_json, {})
    contacts = contacts_json if isinstance(contacts_json, list) else st._jl(contacts_json, [])
    gaps, out = [], {}
    moved = [b for b in stp['all_moved'] if b in geo['bodies']]
    if not path.get('clear') or not path.get('direction'):
        return dict(insertion=dict(verdict='gap', note='no proven path: not simulated'), simulated=None,
                    insertion_gaps=[gap('insertion motion', 'named gap', 'none (needs a clear path first)')])
    d = path['direction']
    if path.get('travel_mm') is None and path.get('per_body'):      # bodies on their own axes (locating pins)
        L = max(float(v['travel_mm']) for v in path['per_body'].values())
    else:
        L = float(path['travel_mm'])
    m_g = sum(geo['bodies'][b]['mass_g'] or 0.0 for b in moved)
    M = m_g / 1000.0
    lead = next((b for b in moved if b not in ctx.fast), moved[0])
    mat = geo['variants'][geo['bodies'][lead]['variant']].get('material') or ''
    inputs = [dict(mprop(manager, m_, 'density'), used_for='mass = B-rep volume x density')
              for m_ in sorted({geo['variants'][geo['bodies'][b]['variant']].get('material') or '' for b in moved})]
    # resting normal: the moved set rests on a present part when a contact face of it points down
    down = list(ctx.down)
    rests = [c for c in contacts if c['a'] in moved and sum(c['normal_a'][i] * down[i] for i in range(3)) > 0.999]
    along_g = sum(d[i] * down[i] for i in range(3))
    N = M * G * math.sqrt(max(0.0, 1 - along_g ** 2)) if rests else 0.0
    others = sorted({c['b'] for c in rests})
    om = geo['variants'][geo['bodies'][others[0]]['variant']].get('material') if others else ''
    mu_basis = 'no resting contact on the path: carried by hand (no sliding friction)'
    mu_s = mu_k = 0.0
    if rests:
        mu_s, mu_k, fin = friction_pair(manager, mat, om)
        inputs += [dict(x, used_for='sliding friction on %s' % ', '.join(others)) for x in fin]
        mu_basis = fin[0]['source']
        if mu_s is None:
            gaps.append(gap('sliding friction %s on %s' % (mat, om), 'named gap: friction not computed',
                            'a friction value in the core material model (data, not an engine)', fin[0]['source']))
    fr = cf.sliding_insertion(N, mu_s, mu_k) if mu_s is not None else None
    # the seating stop: k = E A / L of the moving part along the path (it is a long part pushed end-on: the bar
    # compliance dominates a flat end face; Hertz applies to curved contacts, which these flat seats are not)
    # a printed part's modulus depends on how it was printed: printed-XY is asked for (no part route states the build
    # orientation of these parts, so that is itself a reason the value is provisional)
    e_in = mprop(manager, mat, 'youngsModulus', 'printed-XY' if mat in ('pla', 'petg', 'abs', 'asa') else '')
    if mat in ('pla', 'petg', 'abs', 'asa'):
        e_in = dict(e_in, reasons=e_in['reasons'] + ['no part route states the build orientation: printed-XY asked'],
                    credibility='provisional' if e_in['value'] is not None else 'invalid')
    inputs.append(dict(e_in, used_for='seating stop stiffness'))
    ext = extent_along(geo, [lead], d)
    vol = geo['variants'][geo['bodies'][lead]['variant']]['volume_mm3']
    stops, k_in = None, None
    if e_in['value'] and ext > 0:
        A = vol / ext
        k = float(e_in['value']) * (A * 1e-6) / (ext * 1e-3)
        k_in = derived('stop stiffness k', k, 'N/m', 'k = E A / L of %s along the path, A = V / L = %.1f mm2, L %.1f '
                       'mm (the part as a bar; contact compliance not modelled)' % (lead, A, ext), [e_in])
        stops = {'max': dict(stiffness=k, damping=0.0, stiffness_basis=k_in['source'],
                             damping_basis='no damping / loss property in the material vocabulary (a named gap)')}
    damp_in = dict(property='damping (loss factor)', material=mat, condition='', value=None, unit='-',
                   basis='missing', source='material_vocabulary has no damping or mechanical loss property',
                   credibility='invalid', reasons=['not held'])
    speed_in = hand_limit(manager, 'hand_speed_mm_s', 'mm/s')
    inputs.append(dict(speed_in, used_for='prescribed hand motion'))
    if speed_in['value'] is None:
        return dict(insertion=dict(verdict='gap', note='no hand speed held on the hand-assembly capability'),
                    simulated=None, insertion_gaps=gaps + [gap('hand insertion motion', 'not computed (no hand speed '
                                                                'limit row)', 'none (capability data)')],
                    insertion_inputs=inputs)
    T = max(KNOBS['min_move_s'], L / float(speed_in['value']))
    formula = '%r*(10*(time/%r)^3-15*(time/%r)^4+6*(time/%r)^5)' % (L, T, T, T)
    base_model = dict(coord='linear', inertia=max(M, 1e-6), q0=0.0, v0=0.0, gravity_component=-M * G * along_g)
    if fr and fr.get('status') == 'evaluated':
        base_model['friction'] = dict(static=fr['static_force_n'], kinetic=fr['kinetic_force_n'])
    travel_model = dict(base_model, limits=(-1e6, L + 1.0))
    try:
        rd = me.ghost_drive(travel_model, dict(kind='position', formula=formula), T, KNOBS['engine_dt_s'])
    except Exception as exc:
        return dict(insertion=dict(verdict='gap', note='engine refused: %s' % exc), simulated=None,
                    insertion_gaps=gaps + [gap('insertion run', 'named gap', '1-DOF engine input', str(exc))])
    steps = rd['result']['steps']
    # seating impact: needs the stop's damping, a material property the core does not hold, so it is NOT computed
    # (Dustin 2026-11-29: no physics number without its material provenance); the stiffness is derived and shown
    seat, closed, seat_steps, conv = None, None, [], None
    settle = dict(verdict='not-evaluated', basis='seating impact not computed: no damping / loss property held')
    gaps.append(gap('seating impact (material damping / loss factor not in the material vocabulary)',
                    'not computed', 'a damping property in the core material model (data), then the cft-6 stop',
                    'stop stiffness derived: %s' % (k_in['source'] if k_in else e_in['source'])))
    inputs.append(dict(damp_in, used_for='seating stop damping'))
    if k_in:
        inputs.append(dict(k_in, used_for='seating stop'))
    steps = steps + seat_steps
    run_inputs = dict(kind='insertion', moved=[geo['bodies'][b]['variant'] for b in moved], d=d, L=round(L, 4),
                      M=round(M, 6), N=round(N, 6), mu=[mu_s, mu_k], T=T, inputs=[(i['property'], i['value'])
                                                                                   for i in inputs],
                      engine=me.ENGINE_VERSION)
    ih = _sha(run_inputs)
    run = 'asm-run:insert@%s' % ih[:16]
    ex = next((r for r in _all(manager, 'MechMotionRun') if _g(r, 'name') == run), None)
    report = dict(analysis='mech-step-insertion-run', engine='mech.motion_engine.ghost_drive + integrate (cft-6 stop)',
                  peak_drive_n=rd['peak'], peak_t=rd['peak_t'], seating_peak_n=seat, seating_closed_form_n=closed,
                  label=me.GHOST_LABEL, inputs=run_inputs, provenance=inputs)
    cols = [[x.get('drive', 0.0) for x in steps], [x.get('stop_force', 0.0) for x in steps]]
    idx = _write_run(manager, run, steps, 'linear', report, ih, me.ENGINE_VERSION) if ex is None else \
        downsample([x['t_s'] for x in steps], cols, KNOBS['record_samples'])
    grade = weakest([i for i in inputs if i['property'] != 'damping (loss factor)'])   # the run does not use it
    ins_list = [{k: i.get(k) for k in ('property', 'material', 'condition', 'value', 'unit', 'basis', 'credibility',
                                       'source', 'used_for')} for i in inputs]
    sim = dict(engine='polari:mech.motion_engine.ghost_drive (mech-step-insertion-run)',
               run_ref=run, reused=ex is not None, kind='linear', dt_s=KNOBS['engine_dt_s'],
               t_s=[round(steps[i]['t_s'], 6) for i in idx], s=[round(steps[i]['q'], 6) for i in idx],
               drive_force_n=[round(steps[i].get('drive', 0.0), 5) for i in idx], torque_nm=None, clamp_n=None,
               peak=dict(force_n=round(rd['peak'], 5), torque_nm=None, seating_force_n=None,
                         drive_force_n=round(rd['peak'], 5), drive_force_t_s=rd['peak_t'], stop_force_n=None),
               grade=grade, gaps=gaps, label=me.GHOST_LABEL,
               analysis='mech-step-insertion-run', inputs_sha256=ih, inputs=ins_list,
               path=dict(kind='line', param='s_mm', of_step_path=True), record_dt_s=None,
               signals=dict(drive_force_n=[round(steps[i].get('drive', 0.0), 5) for i in idx],
                            friction_n=[round(steps[i].get('friction', 0.0), 5) for i in idx]),
               drive=dict(kind='ghost-position', formula=formula, ghost_label=me.GHOST_LABEL),
               settle=settle, convergence=conv,
               provisional_inputs=['%s %s: %s' % (i['property'], i['material'], ', '.join(i.get('reasons') or []))
                                   for i in inputs if i['credibility'] != 'valid'],
               never='clear',
               downsample='uniform in index to <= %d samples, each column\'s peak |value| sample kept' % KNOBS['record_samples'],
               basis='physics along the proven path: prescribed minimum-jerk hand motion over %.1f mm in %.2f s (hand '
                     'speed %s mm/s, %s), %s; mass from the B-rep x core density; seating impact not computed (no '
                     'damping property held)' % (L, T, speed_in['value'], speed_in['source'],
                                                  'friction ' + (mu_basis if rests else 'none (carried)')))
    rng = [round(fr['kinetic_force_n'], 4), round(fr['static_force_n'], 4)] if fr and fr.get('status') == 'evaluated' else None
    out = dict(insertion=dict(verdict='pass', mass_g=round(m_g, 3), normal_n=round(N, 4), friction_range_n=rng,
                              peak_drive_n=round(rd['peak'], 4), seating_force_n=None, seating_closed_form_n=None,
                              stop_stiffness_n_m=k_in['value'] if k_in else None, run_ref=run, grade=grade,
                              inputs=ins_list),
               simulated=sim, insertion_gaps=gaps)
    out['insertion']['along_gravity'] = round(along_g, 6)
    if stp['kind'] == 'place-unit':
        out['insertion']['lift_n'] = round(M * G, 4)
    return out


# ---- physics: tightening run -----------------------------------------------------------------------------------------

def step_tightening_run(manager, assembly='', step='', **_):
    """mech-step-tightening-run: per screw group, mech-joint-fastening (existing) then fastening.tightening_run
    (existing, F3) at a prescribed driver speed -> angle / torque / clamp vs time (rows)."""
    from mech.custom import fastening as fx
    from polariNoCode.analysis_calls import call_analysis
    s, stp = _get(manager, assembly, step)
    ctx = s['plan']['ctx']
    jn = stp.get('joints') or []
    gaps, results = [], []
    if not jn:
        return dict(fastening=None, simulated_fastening=None, fastening_gaps=[])
    jf = call_analysis(manager, 'mech-joint-fastening', dict(joint='%s/joint/%s' % (assembly, jn[0])))
    scr = (jf.get('joints') or [{}])[0].get('screws', [{}])[0] if jf.get('ok') else {}
    inp = scr.get('inputs', {})
    v = lambda k: (inp.get(k) or {}).get('value')
    d, p, le = v('d'), v('pitch'), v('engaged_length')
    T = scr.get('torque_nm')
    pre = scr.get('preload_n') or {}
    kinfo = scr.get('stiffness') or {}
    turns_run_in = le / p if le and p else None
    spd_in = hand_limit(manager, 'driver_speed_rev_s', 'rev/s')
    spd = float(spd_in['value']) if spd_in['value'] is not None else None
    jf_inputs = [dict(property=k, material='(mech-joint-fastening)', condition='', value=x.get('value'), unit='',
                      basis=x.get('basis'), credibility='invalid' if x.get('value') is None else
                      ('provisional' if x.get('provisional') else 'valid'), source=x.get('basis'),
                      used_for=x.get('why') or 'joint fastening') for k, x in inp.items()]
    f_inputs = jf_inputs + [dict(spd_in, used_for='driver speed (tightening time history)')]
    if spd is None:
        return dict(fastening=dict(verdict='gap', note='no driver speed on the hand-assembly capability',
                                   turns=round(turns_run_in, 4) if turns_run_in else None, joint=jn[0]),
                    simulated_fastening=None, fastening_gaps=[gap('tightening time history', 'not computed (no '
                                                                  'driver speed limit row)', 'none (capability data)')])
    omega = 2 * math.pi * spd
    states, sim_gaps = [], []
    if T is not None and pre.get('max') and kinfo.get('k_b'):
        dm = fx.mean_bearing_diameter(v('head_bearing_diameter') * 1e-3, v('hole_diameter') * 1e-3)['value']
        run = fx.tightening_run(d * 1e-3, p * 1e-3, v('mu_thread'), v('mu_head'), dm, kinfo['k_b'], kinfo['k_c'],
                                le * 1e-3, 0.0, target_preload=pre['max'], n_run_in=40, n_tighten=60)
        states = run['states']
    else:
        why = scr.get('why') or jf.get('error') or 'joint fastening gave no torque'
        sim_gaps.append(gap('tightening torque and clamp vs angle', 'run-in kinematics only (angle, advance); '
                            'torque and clamp not computed', 'none (data): ' + why[:200]))
        if turns_run_in:
            n = 40
            for i in range(n + 1):
                a = 2 * math.pi * turns_run_in * i / n
                states.append(dict(phase='run-in', angle=a, advance=p * 1e-3 * a / (2 * math.pi), preload=None,
                                   torque=None))
    if not states:
        return dict(fastening=dict(verdict='gap', note='no engagement length'), simulated_fastening=None,
                    fastening_gaps=sim_gaps)
    t = [x['angle'] / omega for x in states]
    inputs = dict(kind='tightening', joint_variant=[ctx.bodies[f]['variant'] for f in stp['moved']], d=d, p=p, le=le,
                  T=T, pre=pre.get('max'), k=kinfo.get('k_b'), speed=spd, engine=fx.ENGINE_VERSION)
    ih = _sha(inputs)
    run = 'asm-run:tighten@%s' % ih[:16]
    ex = next((r for r in _all(manager, 'MechMotionRun') if _g(r, 'name') == run), None)
    rows = [dict(t_s=t[i], q=states[i]['angle'], drive=states[i]['torque'] or 0.0, normal=states[i]['preload'] or 0.0)
            for i in range(len(states))]
    if ex is None:
        _write_run(manager, run, rows, 'rotary', dict(analysis='mech-step-tightening-run',
                                                      engine='mech.fastening.tightening_run', inputs=inputs), ih,
                   fx.ENGINE_VERSION, drive_source='ghost')
    sim = dict(engine='polari:mech.fastening.tightening_run (mech-step-tightening-run, after mech-joint-fastening)',
               run_ref=run, reused=ex is not None, kind='screw', dt_s=None, t_s=[round(x, 5) for x in t],
               s=[round(x['angle'] / (2 * math.pi), 5) for x in states], drive_force_n=None,
               torque_nm=[None if x['torque'] is None else round(x['torque'], 5) for x in states],
               clamp_n=[None if x['preload'] is None else round(x['preload'], 3) for x in states],
               peak=dict(force_n=None, torque_nm=T, seating_force_n=None),
               grade=weakest(f_inputs) if T is not None else 'invalid', gaps=sim_gaps,
               analysis='mech-step-tightening-run', inputs_sha256=ih,
               path=dict(kind='screw', param='turns', of_step_path=True), record_dt_s=None,
               signals=dict(torque_nm=[None if x['torque'] is None else round(x['torque'], 5) for x in states],
                            clamp_n=[None if x['preload'] is None else round(x['preload'], 3) for x in states]),
               inputs=[{k: i.get(k) for k in ('property', 'material', 'condition', 'value', 'unit', 'basis',
                                              'credibility', 'source', 'used_for')} for i in f_inputs],
               drive=dict(kind='ghost-velocity', formula='%g rev/s' % spd,
                          ghost_label='Ghost actuation: ideal drive, not a real motor or firmware'),
               settle=dict(verdict='not-evaluated', basis='tightening'),
               checks=[dict(analysis='mech-joint-fastening', grade=scr.get('grade'), why=sorted(
                   (scr.get('missing') or {}).keys()) if isinstance(scr.get('missing'), dict) else scr.get('missing'))],
               provisional_inputs=['%s: %s' % (i['property'], i['credibility']) for i in f_inputs
                                   if i['credibility'] != 'valid'], never='clear',
               basis='s = turns from first thread engagement; driver at %g rev/s (knob); applies to every screw of '
                     'the step (identical joints)' % spd)
    fast = dict(verdict='pass' if T is not None and scr.get('status') == 'pass' else ('fail' if scr.get('status') == 'fail'
                                                                                      else 'gap'),
                torque_nm=T, clamp_n=[pre.get('min'), pre.get('max')] if pre else None,
                turns=round((scr.get('turns') or {}).get('total') or turns_run_in or 0, 4) or None,
                turns_run_in=round(turns_run_in, 4) if turns_run_in else None, grade=scr.get('grade'),
                status=scr.get('status'), why=scr.get('why', ''), torque_control=scr.get('torque_control'),
                missing=sorted((scr.get('missing') or {}).keys()) if isinstance(scr.get('missing'), dict) else
                scr.get('missing'), joint=jn[0], screws=len(stp['moved']), run_ref=run)
    return dict(fastening=fast, simulated_fastening=sim, fastening_gaps=sim_gaps)


# ---- stability -------------------------------------------------------------------------------------------------------

def _hull(pts):
    pts = sorted(set((round(x, 6), round(y, 6)) for x, y in pts))
    if len(pts) < 3:
        return pts

    def cr(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cr(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cr(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def support_margin(hull, c):
    """signed distance of point c to the convex polygon's boundary: > 0 inside."""
    if len(hull) < 3:
        return -1e9
    best = 1e18
    n = len(hull)
    for i in range(n):
        a, b = hull[i], hull[(i + 1) % n]
        ex, ey = b[0] - a[0], b[1] - a[1]
        L = math.hypot(ex, ey) or 1.0
        dist = ((c[0] - a[0]) * ey - (c[1] - a[1]) * ex) / L      # > 0 right of a->b; the hull is counter-clockwise
        best = min(best, -dist)
    return best


def _basis(down):
    z = ag.unit([-x for x in down])
    R = ag.frame_z(z)
    return [R[i][0] for i in range(3)], [R[i][1] for i in range(3)], z


def stability(geo, bodies, down, w=None):
    """-> dict(stable, margin_mm, com, support bodies, hull) for the parts as they sit, the lowest faces on the ground."""
    w = w or ag.worker()
    bs = [b for b in bodies if b in geo['bodies'] and geo['bodies'][b]['mass_g']]
    if not bs:
        return None
    level = max(max(sum(world_bbox(geo, b)[(i >> c) & 1 and c + 3 or c] * down[c] for c in range(3)) for i in range(8))
                for b in bs)
    fp = w('footprint', bodies=bs, down=list(down), level=level, tol=KNOBS['ground_tol_mm'])
    ex, ey, _z = _basis(down)
    pts = [(sum(p[i] * ex[i] for i in range(3)), sum(p[i] * ey[i] for i in range(3))) for v in fp.values() for p in v]
    m = sum(geo['bodies'][b]['mass_g'] for b in bs)
    com = [sum(geo['bodies'][b]['mass_g'] * geo['bodies'][b]['com_world_mm'][i] for b in bs) / m for i in range(3)]
    c2 = (sum(com[i] * ex[i] for i in range(3)), sum(com[i] * ey[i] for i in range(3)))
    hull = _hull(pts)
    marg = support_margin(hull, c2) if len(hull) >= 3 else None
    return dict(stable=bool(marg is not None and marg > 0), margin_mm=round(marg, 3) if marg is not None else None,
                com_mm=[round(x, 3) for x in com], mass_g=round(m, 3), support=sorted(fp), hull=[list(p) for p in hull])


def step_stability(manager, assembly='', step='', contacts_json='', **_):
    """mech-step-stability (module doc)."""
    s, stp = _get(manager, assembly, step)
    geo, ctx = s['geo'], s['plan']['ctx']
    contacts = contacts_json if isinstance(contacts_json, list) else st._jl(contacts_json, [])
    after = [b for b in dict.fromkeys(s['present'][step] + stp['all_moved']) if b not in ctx.tools]
    # r10c: a temporary jig is never a support of the work (it was counted in r10: 'support: jig-...')
    r = stability(geo, after, list(ctx.down))
    bench = None
    if stp['unit'] != 'main' and r is not None and not r['stable']:
        # a sub-assembly is built on the bench and may be turned over for it: keep the orientation chosen for this
        # unit while it holds, else try the others (lying on a side first), each re-proven by the same check
        cache = s['results'].setdefault('_bench_down', {})
        tries = ([cache[stp['unit']]] if stp['unit'] in cache else []) + \
            [list(d) for d in st.AXES if list(d) != list(ctx.down) and list(d) != list(ctx.up)] + [list(ctx.up)]
        for dn in tries:
            r2 = stability(geo, after, dn)
            if r2 is not None and r2['stable']:
                cache[stp['unit']] = dn
                bench = dict(down_in_assembly_frame=dn, margin_mm=r2['margin_mm'], support=r2['support'],
                             note='built lying with assembly %s down (on its side) on the bench: stable, margin %.1f '
                                  'mm; in its final orientation the margin is %s mm' % (
                                      dn, r2['margin_mm'], r['margin_mm']))
                r = dict(r2, final_orientation_margin_mm=r['margin_mm'])
                break
    checks = []
    if r is None:
        checks.append(check('statically stable as it sits', 'gap', None, None, None, 'no masses', 'mech-step-stability'))
    else:
        checks.append(check('statically stable as it sits', 'pass' if r['stable'] else 'fail', r['margin_mm'], 0.0, 'mm',
                            'support polygon of the bottom faces of %s on the ground (down %s); combined B-rep centre '
                            'of mass %s of %.1f g; margin = distance of its projection inside the polygon%s' % (
                                ', '.join(r['support'][:6]) + (' ...' if len(r['support']) > 6 else ''),
                                bench['down_in_assembly_frame'] if bench else list(ctx.down), r['com_mm'], r['mass_g'],
                                ('; ' + bench['note']) if bench else ''), 'mech-step-stability'))
    stays = None
    if stp['kind'] in ('place', 'place-unit'):
        moved = [b for b in stp['moved'] if b not in ctx.fast]
        down = list(ctx.down)
        rests = [c for c in contacts if c['a'] in stp['all_moved'] and sum(c['normal_a'][i] * down[i] for i in range(3)) > 0.999]
        dirs, _b = st.joint_free(ctx, moved, [b for b in s['present'][step] if b not in ctx.fast])
        falls = [d for d in dirs if sum(d[i] * down[i] for i in range(3)) > 0.5]
        stays = bool(rests) or not falls
        checks.append(check('stays put before fastening', 'pass' if stays else 'gap', len(rests), None, 'resting contacts',
                            ('rests on %s' % ', '.join(sorted({c['b'] for c in rests}))) if rests else
                            ('held by its joints (no free direction with a downward component)' if not falls else
                             'free to drop along %s until fastened: HOLD IT by hand until the next fastening step' % (
                                 [list(d) for d in falls])), 'mech-step-stability -> assembly_steps.joint_free'))
    return dict(stability_checks=checks, stable_after=r['stable'] if r else None, bench_orientation=bench,
                support_margin_mm=r['margin_mm'] if r else None, stays_put=stays,
                com_after_mm=r['com_mm'] if r else None)


# ---- record ----------------------------------------------------------------------------------------------------------

def step_inputs_hash(s, stp):
    """The step's canonical inputs in the frame of its first moved part: the moved variants and poses, the parts
    around its path (variants and relative poses), the planned direction, the step kind, the engine versions."""
    geo, ctx = s['geo'], s['plan']['ctx']
    moved = [b for b in stp['all_moved'] if b in geo['bodies']]
    if not moved:
        return _sha(dict(kind=stp['kind'], v=VERSION))
    ref = moved[0]
    d = stp.get('direction') or [0, 0, 0]
    env = _sweep_env(geo, moved, [x * (extent_along(geo, moved, d) + APPROACH_MM) for x in d]) if any(d) else \
        world_bbox(geo, ref)
    near = [b for b in s['present'][stp['id']] if b in geo['bodies'] and _meet(world_bbox(geo, b), env, 1.0)]
    Rb = geo['bodies'][ref]['rot']
    Rt = [[Rb[k][i] for k in range(3)] for i in range(3)]

    def rel(b):
        rp, rr = st._rel_pose(ctx, ref, b)
        return [geo['bodies'][b]['variant'], rp, rr]
    return _sha(dict(kind=stp['kind'], v=VERSION, knobs=KNOBS, moved=sorted(rel(b) for b in moved),
                     near=sorted(rel(b) for b in near), d=[round(x, 6) + 0.0 for x in ag.mv(Rt, d)],
                     down=[round(x, 6) + 0.0 for x in ag.mv(Rt, list(ctx.down))]))


def find_record(manager, ih):
    """The stored record an answer reuses for these inputs: the one made by this process's FreeCAD when there is one,
    else the latest by another; a held recompute is never served (proof_recompute)."""
    from mech.custom import proof_recompute as rc
    return rc.pick(rc.records_of(manager, ih), ag.freecad_known().get('freecad', ''))[0]


def grade_of(checks):
    vs = [c['verdict'] for c in checks]
    return 'invalid' if 'fail' in vs else ('provisional' if 'gap' in vs else 'valid')


def level_of(checks, order_ok):
    names = {c['name']: c['verdict'] for c in checks}
    fits = names.get('final-pose interference') == 'pass' and all(
        v != 'fail' for k, v in names.items() if k.startswith('thread engagement'))
    path = names.get('insertion path (swept B-rep)', 'pass') == 'pass'
    loads = all(v == 'pass' for k, v in names.items())
    if not fits:
        return 'not reached: final geometry does not fit'
    if not path:
        return LEVELS[0]
    if not order_ok:
        return LEVELS[1]
    return LEVELS[3] if loads else LEVELS[2]


def step_record(manager, assembly='', step='', inputs_sha='', checks_json='', physics_json='', simulated_json='',
                path_json='', gaps_json='', runs_json='', solution='', seconds=0.0, **_):
    """mech-step-record: the MechAssemblyRun row (module doc)."""
    from mech.custom.library_rows import _persist, _put
    from mech.mech_route_basis import MechAssemblyRun
    s, stp = _get(manager, assembly, step)
    L = lambda x, d: x if isinstance(x, (list, dict)) else st._jl(x, d)
    checks = L(checks_json, [])
    order_ok = s['results'].get('_order_ok', True)
    lev = level_of(checks, order_ok)
    if any(c.get('level_cap') for c in checks) and not lev.startswith('not reached'):
        lev = 'approximately placed (free along the slot until held)'
    gr = grade_of(checks)
    from mech.custom import proof_recompute as rc
    name = 'asm-proof:%s' % inputs_sha[:24]
    ex = find_record(manager, inputs_sha)
    again, extra = '', {}
    if ex is not None and getattr(rc.MODE, 'version', ''):      # a lazy recompute: a new row BESIDE the stored one
        again, extra = rc.recompute_fields(manager, name, ex, gr, rc.MODE.version)
    if ex is None or again:
        name = again or name
        _put(manager, MechAssemblyRun, dict(
            name=name, assembly_ref=assembly, operation_ref=stp.get('operation', ''), step_kind=stp['kind'],
            inputs_sha256=inputs_sha, level=lev, grade=gr, checks_json=_j(checks), physics_json=_j(L(physics_json, {})),
            simulated_json=_j(L(simulated_json, {})), path_json=_j(L(path_json, {})), gaps_json=_j(L(gaps_json, [])),
            motion_run_refs_json=_j(L(runs_json, [])), solution_ref=solution, reused_by_json='[]',
            seconds=float(seconds or 0.0),
            engine_versions_json=_j(dict(ag.freecad_known(), proof=VERSION, geometry=ag.VERSION, **extra)),
            is_prior=True, provenance_id=PROV, notes='simulated proof (dry run on B-rep solids), never a physical build'))
        _persist(manager, 'mech-assembly-step-proof')
    elif not getattr(rc.MODE, 'version', ''):               # a reuse is noted on the record; a recompute notes nothing
        rb = st._jl(_g(ex, 'reused_by_json'), [])
        op = stp.get('operation', '') or stp['id']
        if op not in rb and op != _g(ex, 'operation_ref'):
            rb.append(op)
            setattr(ex, 'reused_by_json', _j(rb)) if not isinstance(ex, dict) else ex.update(reused_by_json=_j(rb))
    return dict(record=name, level=lev, step_grade=gr, created=ex is None or bool(again), held=extra.get('held', ''),
                step_checks=checks,
                step_physics=L(physics_json, {}), step_simulated=L(simulated_json, {}) or None,
                step_gaps=L(gaps_json, []), path=L(path_json, {}))


# ---- the driver ------------------------------------------------------------------------------------------------------

SOLUTION_OF = {'base': 'mech-run-step-base', 'base-unit': 'mech-run-step-base', 'place': 'mech-run-step-slide',
               'place-unit': 'mech-run-step-subassembly', 'fasten': 'mech-run-step-fasten',
               'insert-nuts': 'mech-run-step-slide', 'jig-fit': 'mech-run-step-slide',
               'jig-remove': 'mech-run-step-slide', 'jig-hold': 'mech-run-step-base'}


def run_solution(manager, name, params):
    """Execute a seeded step-kind SolutionDefinition through the no-code engine (the tree's row if loaded, else the
    seed module's definition: the same dict)."""
    from polariNoCode import graph_builder as gb
    row = next((r for r in _all(manager, 'SolutionDefinition') if _g(r, 'name') == name), None)
    if row is not None:
        sol = json.loads(_g(row, 'definition'))
    else:
        from mech.mech_assembly_steps_seed import STEP_SOLUTION_GRAPHS
        sol = STEP_SOLUTION_GRAPHS[name]
    trace = gb.execute(sol, manager=manager, params=params, record_context=False)
    if getattr(trace, 'status', '') != 'completed':
        raise RuntimeError('solution %s %s: %s' % (name, getattr(trace, 'status', '?'),
                                                    str(getattr(trace, 'error_summary', trace))[:900]))
    out = trace.final_return_value
    if isinstance(out, dict):
        out = dict(out, trace_id=getattr(trace, 'execution_id', ''), trace_steps=len(getattr(trace, 'steps', [])))
    return out


def compose_step(manager, assembly='', step='', geometry=None, mobility=None, fit=None, insertion=None,
                 fastening=None, stability=None, **_):
    """mech-step-compose: the step's checks, physics, simulated block and gaps from the woven results (pure)."""
    s, stp = _get(manager, assembly, step)
    geometry, mobility, fit = geometry or {}, mobility or {}, fit or {}
    insertion, fastening, stability = insertion or {}, fastening or {}, stability or {}
    checks = list(geometry.get('geometry_checks', []))
    if stp['kind'] in ('base', 'base-unit', 'jig-hold'):
        checks.append(check('final-pose interference', 'pass', 0.0, ag.VOL_TOL_MM3, 'mm3', 'base: nothing there yet' if
                            stp['kind'] == 'base' else ('the jig %s as proven at its fit step; nothing moves' %
                                                        stp.get('jig') if stp['kind'] == 'jig-hold' else
                                                        'the finished sub-assembly %s, proven in its own steps' %
                                                        stp.get('moved_unit')), 'mech-step-compose'))
    for c in (mobility.get('mobility_check'), fit.get('fit_check')):
        if c:
            checks.append(c)
    gaps = []
    phys = dict(insertion_force_n=None, torque_nm=None, clamp_n=None, turns=None, stable_after=stability.get('stable_after'),
                support_margin_mm=stability.get('support_margin_mm'))
    if stability.get('bench_orientation'):
        phys['bench_orientation'] = stability['bench_orientation']
    sim = None
    runs = []
    ins = insertion.get('insertion')
    if ins:
        if ins.get('verdict') == 'pass':
            fr = ins.get('friction_range_n')
            phys['insertion_force_n'] = fr if fr else [0.0, round(ins['peak_drive_n'], 4)]
            phys['peak_push_n'] = ins['peak_drive_n']
            phys['seating_force_n'] = ins.get('seating_force_n')
            phys['stop_stiffness_n_m'] = ins.get('stop_stiffness_n_m')
            phys['inputs'] = ins.get('inputs')
            if 'lift_n' in ins:
                phys['lift_n'] = ins['lift_n']
            runs.append(ins['run_ref'])
            pkey, pwhy = push_key(ins.get('along_gravity'))
            push = hand_limit(manager, pkey, 'N')
            checks.append(check('insertion force within the hand limit', 'gap' if push['value'] is None else (
                'pass' if ins['peak_drive_n'] <= float(push['value']) else 'fail'), ins['peak_drive_n'], push['value'],
                'N', 'required push along the proven path (ghost drive) peak %.3g N, input grade %s; hand push limit '
                '(%s, %s): %s%s' % (ins['peak_drive_n'], ins.get('grade'), pkey, pwhy, push['source'],
                          '; lift %.3g N against no lifting limit row' % ins['lift_n'] if 'lift_n' in ins else ''),
                'mech-step-insertion-run -> motion_engine.ghost_drive, contact_forces.sliding_insertion',
                inputs=ins.get('inputs')))
            if push['value'] is None:
                gaps.append(gap('hand push capability', 'named gap', 'none (data: a cited %s limit row)' % pkey))
            if 'lift_n' in ins:
                gaps.append(gap('hand lift capability', 'named gap', 'none (data: a cited lifting limit row)'))
        else:
            checks.append(check('insertion force within the hand limit', 'gap', None, None, 'N', ins.get('note', ''),
                                'mech-step-insertion-run'))
        sim = insertion.get('simulated')
        gaps += insertion.get('insertion_gaps', [])
    fa = fastening.get('fastening')
    if fa:
        phys.update(torque_nm=fa.get('torque_nm'), clamp_n=fa.get('clamp_n'), turns=fa.get('turns'))
        checks.append(check('fastening (joint_fastening five checks)', fa['verdict'], fa.get('torque_nm'), None, 'N*m',
                            '%s; %s; missing %s' % (fa.get('status'), fa.get('torque_control'), fa.get('missing')),
                            'mech-joint-fastening -> mech-step-tightening-run'))
        if fa['verdict'] != 'pass':
            gaps.append(gap('screw torque, clamp and the five joint checks', 'named gap (inputs missing on the rows)',
                            'none (data)', (fa.get('why') or '')[:240]))
        if fa.get('run_ref'):
            runs.append(fa['run_ref'])
        sim = fastening.get('simulated_fastening')
        gaps += fastening.get('fastening_gaps', [])
    checks += stability.get('stability_checks', [])
    if stp['kind'] in ('place', 'place-unit'):
        gaps.append(gap('off-axis jamming and multi-contact settling during the insertion', 'quasi-static bound '
                        '(1-DOF slide along the proven axis)', 'multi-body contact dynamics on non-convex B-rep / meshes'))
    sel = (s.get('jig_selection') or {}).get(stp.get('op_group') or '')
    if sel and sel.get('chosen') == 'solid-jig' and stp['kind'] in ('fasten', 'jig-fit', 'jig-remove'):
        if stp['kind'] == 'fasten':
            gaps.append(gap('nut position at fastening (G8)', 'NOT held or verified by the solid jig: it rests on the '
                            'bench go / no-go check at loading plus friction during the carry', 'a fastening-time nut '
                            'holder that leaves the screw hole free (none fits: the mating part covers the slot)'))
        gaps.append(gap('jig location: print size variation (G11)', 'stated-knob arithmetic only: %s' %
                        sel['locating_error']['basis'], 'a PLA print-tolerance row (G11)'))
        if 'hand-held' in sel['clamp'] or 'resting' in sel['clamp']:
            gaps.append(gap('clamp of the jig (G16)', sel['clamp'], 'clamp requirement and supply roll-up (G16)'))
        sel = None
    if sel and stp['kind'] in ('fasten', 'jig-fit', 'jig-remove'):
        le = sel['locating_error']
        sad = sel.get('saddle')
        if not sad:
            gaps.append(gap('axial push of the screw on the nut before the thread engages', 'not resisted by the %s (%s)'
                            % (sel['chosen'], sel['physics']['axial_push']), 'contact settling of the nut in the slot '
                            '(G1) or a holder bearing on the nut'))
        if le['verdict'] != 'within':
            gaps.append(gap('locating error stack against the screw\'s lateral freedom', 'stated: %s mm radial stack '
                            'vs %s mm free (%s); the thread lead-in is not modelled' % (
                                le['radial_stack_mm'], le['screw_lateral_free_mm'], le['verdict']),
                            'a thread lead-in / start model (data)'))
        else:
            gaps.append(gap('locating error stack: print size variation', 'stated-knob arithmetic only (%s mm stack '
                            'within %s mm free); the PLA print tolerance is not held' % (
                                le['radial_stack_mm'], le['screw_lateral_free_mm']), 'a PLA print-tolerance row (G11)'))
        gaps.append(gap('%s jamming on fit and withdrawal (L/D against friction)' % ('peg' if sad else 'pin'),
                        'not computed: no PLA friction value is held', 'a held friction value, then a closed-form jam '
                        'check (G2)'))
        if sad and 'hand-held' not in sel['clamp']:
            gaps.append(gap('clamp requirement roll-up', 'the supply side is computed (snap arm spreading force and '
                            'strain, form-closed hooks); the disturbing loads per direction are not summed; along the '
                            'slot after the last peg the saddle rides by friction (mu not held)', 'clamp requirement '
                            'roll-up (G16)'))
        else:
            gaps.append(gap('clamp of the holder against the driving loads', '%s; the requirement roll-up is not '
                            'computed' % sel['clamp'], 'clamp requirement and supply roll-up (G16)'))
    if stp['kind'] in ('jig-fit', 'jig-remove') and not stp.get('pins') and not stp.get('solid'):
        gaps.append(gap('finger wedging on fit and withdrawal (tooth depth 1.8 / width 7.4 = 0.24 against mu)',
                        'not computed: wedging is possible if mu >= 0.24 and no PLA friction value is held',
                        'a held friction value, then the jam / wedge rule from a checked source (G2)'))
        gaps.append(gap('clamp of the beam jig', 'hand-held while it checks the nuts on the bench, the slot face '
                        'turned up (a jig on a downward face needs a clamp: none is built)', 'clamp roll-up (G16)'))
        gaps.append(gap('missing nut not detected by seating (go / no-go)', 'stated per design: a tooth-gap gauge seats '
                        'with a nut absent', 'a presence feature (depth-step peg) and the fault-state proof (G10)'))
        gaps.append(gap('locating error of the teeth along the slot from the end-face datum',
                        'stated-knob arithmetic only: tooth clearance %g mm each side at every station; print size '
                        'variation over the distance from the datum is not held' % 0.3,
                        'a PLA print-tolerance row and the stack (G11)'))
    if stp['kind'] == 'place-unit':
        gaps.append(gap('sub-assembly flex while carried', 'rigid-body assumption', 'flexible multi-body / FEM of the '
                        'carried frame (materialsScience)'))
        gaps.append(gap('carried 6-DOF pose (lift, turn, set down)', '1-DOF straight path, lift = weight',
                        '6-DOF inverse dynamics of a prescribed pose'))
    if stp['kind'] in ('place', 'place-unit', 'base', 'base-unit'):
        gaps.append(gap('tipping dynamics beyond the static margin', 'static support-polygon margin',
                        'rigid multi-body dynamics with floor contact'))
    return dict(step_checks=checks, step_physics=phys, step_simulated=sim, step_gaps=gaps, step_runs=runs)


def prove_assembly(manager, assembly='', out_dir='', down_json='', prove=True, geometry_order=True, max_steps=0,
                   jigs='solid', **_):
    """mech-assembly-step-proof: geometry, order by geometric disassembly, each step through its kind's solution,
    the final checks, the motion script. -> dict(ok, path, summary, ...)."""
    from mech.custom import assembly_motion as am
    t0 = time.time()
    down = tuple(st._jl(down_json, [0, 0, -1])) if down_json else (0, 0, -1)
    out_dir = out_dir or am.default_out(assembly)
    s = session(manager, assembly, out_dir, down, geometry_order, jigs)
    if not s.get('ok'):
        return dict(ok=False, error=s.get('error'), refused=True, seconds=s.get('seconds'))
    pl, geo = s['plan'], s['geo']
    from mech.custom import proof_recompute as rc
    fc = ag.freecad_install()['version']        # the worker of this session says its version: records name it, and
    stale, disagree = [], []                    # a stored step made by another is reused and queued for a recompute
    st.write_rows(manager, assembly, pl)
    proofs, timings, reused, computed = {}, [], 0, 0
    order_ok = True
    for k, stp in enumerate(pl['steps']):
        if max_steps and k >= max_steps:
            break
        if not prove:
            break
        t1 = time.time()
        ih = step_inputs_hash(s, stp)
        rec, is_stale, against = rc.pick(rc.records_of(manager, ih), fc)
        s['results']['_order_ok'] = order_ok
        if rec is not None:
            pr = dict(proof=dict(level=_g(rec, 'level'), grade=_g(rec, 'grade'), checks=st._jl(_g(rec, 'checks_json'), []),
                                 reused_record=_g(rec, 'name'), made_by_freecad=rc.made_by(rec)),
                      physics=st._jl(_g(rec, 'physics_json'), {}), gaps=st._jl(_g(rec, 'gaps_json'), []),
                      simulated=st._jl(_g(rec, 'simulated_json'), {}) or None, path=st._jl(_g(rec, 'path_json'), {}))
            step_record(manager, assembly, stp['id'], inputs_sha=ih)
            reused += 1
            if is_stale:
                stale.append(stp['id'])
            if against is not None:             # a recompute under this FreeCAD came out worse and is held
                pr['proof']['disagrees'] = dict(record=_g(against, 'name'), grade=_g(against, 'grade'),
                                                why=rc.held(against))
                disagree.append(stp['id'])
        else:
            try:
                out = run_solution(manager, SOLUTION_OF[stp['kind']], dict(assembly=assembly, step=stp['id'],
                                                                           inputs_sha=ih))
                pr = dict(proof=dict(level=out.get('level'), grade=out.get('step_grade'),
                                     checks=out.get('step_checks', []), record=out.get('record'),
                                     trace=out.get('trace_id')),
                          physics=out.get('step_physics') or {}, gaps=out.get('step_gaps') or [],
                          simulated=out.get('step_simulated'), path=out.get('path') or {})
            except Exception as exc:              # an engine error is a named failure of that step, never a pass
                pr = dict(proof=dict(level='not reached: engine error', grade='invalid', checks=[check(
                    'step solution ran', 'fail', None, None, None, str(exc)[:400], SOLUTION_OF[stp['kind']])]),
                    physics={}, gaps=[gap('step solution error', 'named failure', 'none', str(exc)[:200])],
                    simulated=None, path={})
            computed += 1
        path = pr.get('path') or {}
        if path.get('direction') and stp['kind'] != 'fasten':
            stp['chosen_direction'] = path['direction']
            stp['travel_mm'] = path.get('travel_mm')
        if stp['kind'] == 'fasten' and path.get('per_body'):
            stp['proof_paths'] = path['per_body']
        if not path.get('clear', True):
            order_ok = False
        pr['proof']['solution'] = SOLUTION_OF[stp['kind']]
        proofs[stp['id']] = pr
        stp['level'], stp['grade'], stp['checks'] = pr['proof']['level'], pr['proof']['grade'], pr['proof']['checks']
        stp['motions'] = []
        timings.append(dict(step=stp['id'], kind=stp['kind'], seconds=round(time.time() - t1, 3),
                            reused=rec is not None))
    final = final_checks(manager, assembly, s, proofs)
    script = am.build_script(pl, geo, proofs, final)
    byid = {x['id']: x for x in pl['steps']}
    for st_ in script['steps']:
        for iid in st_.get('internal_steps') or [st_['id']]:     # a merged script step: each internal step keeps
            x = byid.get(iid)                                     # the motions of the bodies it moves
            if x is not None:
                x['motions'] = [mo for mo in st_['motions'] if mo['body'] in x['moved']] \
                    if st_.get('internal_steps') else st_['motions']
    st.write_rows(manager, assembly, pl)
    path, rejected = am.write_script(script, geo, out_dir)
    replay = am.replay_contacts(path)
    total = round(time.time() - t0, 2)
    summ = dict(assembly=assembly, steps=len(pl['steps']), script_steps=len(script['steps']),
                script_grades=_count(x['proof']['grade'] for x in script['steps']),
                units=len(pl['units']), bodies=len(geo['bodies']),
                proven=sum(1 for p in proofs.values() if p['proof']['grade'] != 'invalid'),
                computed=computed, reused=reused, not_reached=len(pl['steps']) - len(proofs),
                freecad=fc, reused_from_another_freecad=len(stale) + len(disagree), disagreements=disagree,
                recompute=rc.schedule(manager, assembly, down, geometry_order, jigs, stale, fc) if stale else None,
                levels=_count(p['proof']['level'] for p in proofs.values()),
                grades=_count(p['proof']['grade'] for p in proofs.values()),
                seconds=dict(total=total, **s['seconds'], steps=round(sum(t['seconds'] for t in timings), 2)),
                oracle=s.get('oracle'), worker_calls=ag.worker().calls, final=final, replay=replay,
                jigs=dict(bodies=len(getattr(pl['ctx'], 'tools', [])), designs=len({pl['ctx'].bodies[j]['variant']
                                                                                   for j in pl['ctx'].tools})),
                failures=[dict(step=k, checks=[c for c in p['proof']['checks'] if c['verdict'] == 'fail'])
                          for k, p in proofs.items() if p['proof']['grade'] == 'invalid'])
    return dict(ok=True, path=path, rejected=rejected, summary=summ, timings=timings, script=script)


def _count(it):
    out = {}
    for x in it:
        out[x] = out.get(x, 0) + 1
    return out


def final_checks(manager, assembly, s, proofs):
    """After the last step: whole-assembly mobility (dof_solver) and the floor panel under load (mech-panel-load-check
    by name); every physics gap totalled."""
    from mech.custom.dof_solver import solve_dof
    from polariNoCode.analysis_calls import call_analysis
    asm = next(a for a in _all(manager, 'MechAssembly') if _g(a, 'name') == assembly)
    r = solve_dof(asm, manager)
    loads = []
    try:
        panel = 'bottom' if any(b == 'panel-bottom' for b in s['geo']['bodies']) else 'governing'
        pc = call_analysis(manager, 'mech-panel-load-check', dict(assembly=assembly, panel=panel))
        loads.append(dict(analysis='mech-panel-load-check', panel=panel, ok=pc.get('ok'), grade=pc.get('grade'),
                          allowable_kg=pc.get('allowable_udl_kg'), words=pc.get('words'),
                          governing=pc.get('governing'), error=pc.get('error')))
    except Exception as exc:
        loads.append(dict(analysis='mech-panel-load-check', error=str(exc)[:300]))
    # joint reactions under self-weight (cft-4, existing analysis by name) with the B-rep centres of mass
    geo = s['geo']
    ctx = s['plan']['ctx']
    com = {'%s/part/%s' % (assembly, b): geo['variants'][geo['bodies'][b]['variant']]['com_mm']
           for b in ctx.parts if b in geo['bodies']}
    try:
        rx = call_analysis(manager, 'mech-assembly-reactions', dict(
            assembly=assembly, gravity_direction=json.dumps(list(ctx.down)), com_json=json.dumps(com)))
        loads.append(dict(analysis='mech-assembly-reactions', ok=rx.get('ok'), verdict=rx.get('verdict'),
                          degree=rx.get('degree', rx.get('redundancy')), grade=rx.get('grade'),
                          error=(rx.get('error') or '')[:300] or None, note='self-weight with the B-rep centres of mass; ground = the '
                                                      'assembly ground part (no floor-contact joints exist)'))
    except Exception as exc:
        loads.append(dict(analysis='mech-assembly-reactions', error=str(exc)[:300]))
    tot = {}
    for p in proofs.values():
        for g in p['gaps']:
            k = g['physics'] if isinstance(g, dict) else str(g)
            e = tot.setdefault(k, dict(id=g.get('id', '') if isinstance(g, dict) else '', physics=k,
                                       handled_as=g.get('handled_as') if isinstance(g, dict) else '',
                                       needs_engine_kind=g.get('needs_engine_kind') if isinstance(g, dict) else '',
                                       steps=0))
            e['steps'] += 1
    grades = [p['proof']['grade'] for p in proofs.values()]
    mob = r.get('assembly_mobility')
    rests = len(getattr(ctx, 'supports', {}))
    mob_ok = mob == rests                   # each foot resting under gravity leaves its lift-off by design
    grade = 'invalid' if 'invalid' in grades or not mob_ok else ('provisional' if 'provisional' in grades
                                                                 else 'valid')
    return dict(mobility=mob, mobility_check='pass' if mob_ok else 'fail', rest_joints=rests,
                mobility_note='mobility %s = %d rest joint(s) (a foot under a cube: lift-off along z by design, '
                              'sideways held by friction, a named gap)' % (mob, rests) if rests else '',
                load_checks=loads, grade=grade,
                gaps=sorted(tot.values(), key=lambda x: -x['steps']), steps_proven=len(proofs),
                steps_total=len(s['plan']['steps']))


def assembly_step_proof(manager, assembly='', out_dir='', down_json='', geometry_order='yes', jigs='yes', **_):
    """AnalysisCall mech-assembly-step-proof."""
    ok, why = ag.freecad_available(manager)
    if not ok:
        return dict(ok=False, status='skipped', error=why)
    r = prove_assembly(manager, assembly, out_dir, down_json, True, str(geometry_order).lower() in ('yes', 'true', '1'),
                       jigs=str(jigs).lower() in ('yes', 'true', '1'))
    if r.get('ok'):
        r = dict(r, engine=ag.freecad_install())        # iwd-7e: the FreeCAD of this run (a reused step: its record)
        r.pop('script', None)
    return r
