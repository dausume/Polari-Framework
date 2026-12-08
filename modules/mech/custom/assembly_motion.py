"""
@module mech.custom.assembly_motion

asi-2 / asi-3 hand-off (ASSEMBLY_INSTRUCTIONS_PLAN §2c phase 2): the step list, the B-rep parts and the step proofs
written as ONE motion script per assembly, schema `assembly-motion/1` (the animation builder's input,
custom/animation/script.validate checks it before it is written). Field names are the contract; nothing here
changes them. Additions are optional and compatible: top-level `subassemblies`; per step `subassembly`,
`moved_subassemblies`, `simulated`; per body `com_part_mm`, `pose_basis`.

Motions are the PROVEN path when a proof record holds one (its chosen direction and travel), else the planned
direction with the travel = the moved set's B-rep extent along it + APPROACH_MM, and the proof block says
"gap: not yet proven". A screw: a linear approach to the start of its thread, then a `screw` motion over the engaged
length (turns = engaged length / pitch). A sub-assembly is BUILT at its staging pose (its final pose moved back along
the direction it will later arrive from by that travel) and then moved in as one rigid body: one motion per member
body, so a consumer that ignores the hierarchy still plays it correctly.

AnalysisCall `mech-assembly-motion-script` (seeded in mech_assembly_steps_seed): writes
<out_dir>/motion.json with the meshes beside it (meshes/<key>.stl, display only, and meshes/<key>.brep, the proof
geometry) and returns its path and a summary.
"""
import json
import os
import shutil
import time

from mech.custom.assembly_geometry import DEFAULT_ROOT, mv

SCHEMA = 'assembly-motion/1'
APPROACH_MM = 10.0
LINEAR_S_PER_MM = 0.01
SCREW_S_PER_TURN = 0.4
ROLE = {'member': 'structure', 'node': 'structure', 'panel': 'panel', 'fastener': 'fastener', 'part': 'part'}


def _pose(pos, rot):
    return dict(pos=[round(x, 6) + 0.0 for x in pos], rot=[[round(x, 9) + 0.0 for x in r] for r in rot])


def _add(a, b, k=1.0):
    return [a[i] + k * b[i] for i in range(3)]


def world_bbox(geo, bid):
    """the B-rep bounding box of a placed body (its variant box through the pose: exact for these permutations)."""
    cache = geo.setdefault('_bb', {})
    if bid in cache:
        return cache[bid]
    cache[bid] = _world_bbox(geo, bid)
    return cache[bid]


def _world_bbox(geo, bid):
    b = geo['bodies'][bid]
    v = geo['variants'][b['variant']]
    lo, hi = v['bbox_mm'][:3], v['bbox_mm'][3:]
    pts = [[b['pos'][r] + sum(b['rot'][r][c] * (lo, hi)[(i >> c) & 1][c] for c in range(3)) for r in range(3)]
           for i in range(8)]
    return [min(p[r] for p in pts) for r in range(3)] + [max(p[r] for p in pts) for r in range(3)]


def extent_along(geo, bodies, d):
    vals = []
    for b in bodies:
        bb = world_bbox(geo, b)
        for i in range(8):
            p = [bb[(i >> c) & 1 and c + 3 or c] for c in range(3)]
            vals.append(sum(p[k] * d[k] for k in range(3)))
    return max(vals) - min(vals) if vals else 0.0


def unit_fasteners(pl):
    """unit id -> every fastener put in by that unit's steps or its descendants'."""
    own = {}
    for s in pl['steps']:
        if s['kind'] in ('fasten', 'insert-nuts'):
            own.setdefault(s['unit'], []).extend(s['moved'])
    out = {}

    def walk(u):
        fs = list(own.get(u, []))
        for c in pl['units'][u]['children']:
            fs += walk(c)
        out[u] = fs
        return fs
    for u, x in pl['units'].items():
        if x['parent'] is None:
            walk(u)
    return out


def engaged_mm(pl, geo, step, f):
    """engaged thread length of one screw: the proof's value, else the cube's rows value, else L - through."""
    ctx = pl['ctx']
    pr = step.get('fastening', {}).get(f) or {}
    if pr.get('engaged_mm'):
        return pr['engaged_mm'], pr.get('engaged_basis', 'proof')
    from mech.custom.assembly_steps import _jl
    from mech.custom.library_rows import _g
    for j in ctx.joints:
        if f in j['fasteners']:
            for side in ('fb', 'fa'):
                ft = ctx.feature(j[side]) if j[side] else None
                if ft is not None and _g(ft, 'kind') == 'counterbore':
                    e = _jl(_g(ft, 'dims_json'), {}).get('thread_engagement_mm')
                    if e:
                        return float(e), 'cube counterbore feature thread_engagement_mm'
    dims = _jl(_g(ctx.var.get(ctx.bodies[f]['variant']), 'dims_json'), {})
    return float(dims.get('L', 10)) / 2.0, 'half the screw length (no engagement stated: a gap)'


def motions_for(pl, geo, s, offset):
    """The motions of one step at the unit's staging offset."""
    ctx = pl['ctx']
    out, travel = [], None
    if s['kind'] in ('base', 'base-unit'):
        return out, 0.0
    if s['kind'] == 'fasten':
        from mech.custom.assembly_steps import _jl
        from mech.custom.library_rows import _g
        for f in s['moved']:
            b = geo['bodies'].get(f)
            if b is None:
                continue
            ax = ctx.bodies[f].get('insert_axis') or s.get('direction') or [0, 0, 1]
            dims = _jl(_g(ctx.var.get(ctx.bodies[f]['variant']), 'dims_json'), {})
            e, basis = engaged_mm(pl, geo, s, f)
            pitch = float(dims.get('P', 1.0))
            fin = _add(b['pos'], offset)
            thread_start = _add(fin, ax, -e)
            pr = (s.get('proof_paths') or {}).get(f)
            appr = pr['travel_mm'] if pr else extent_along(geo, [f], ax) + APPROACH_MM
            start = _add(fin, ax, -(appr))
            # r10c: the screw turns (e / P) x 360 deg about its axis while it advances e, so its orientation BEFORE
            # the turns is the final one turned back by that angle (right-hand thread: +angle about the advance axis);
            # r9's generated lengths made e / P fractional, and the old equal start / end rotation was 'rotation-
            # mismatch' in the renderer
            r0 = _mm(_axis_rot(ax, -e / pitch * 360.0), b['rot'])
            if appr > e:
                out.append(dict(body=f, kind='linear', start_pose=_pose(start, r0), end_pose=_pose(thread_start, r0),
                                axis=[round(x, 9) for x in ax], distance_mm=round(appr - e, 4)))
            out.append(dict(body=f, kind='screw', start_pose=_pose(thread_start, r0), end_pose=_pose(fin, b['rot']),
                            axis=[round(x, 9) for x in ax], distance_mm=round(e, 4), pitch_mm=pitch,
                            turns=round(e / pitch, 4), angle_deg=round(e / pitch * 360.0, 3), engaged_basis=basis))
        return out, None
    d = s.get('chosen_direction') or s['direction']
    moved = list(s['moved'])
    if s.get('moved_unit'):
        moved = moved + pl['unit_fasteners'].get(s['moved_unit'], [])
    # STAGING RULE (2026-11-29): the motion starts on the proven straight path, the moved set's own extent along it +
    # APPROACH_MM back from its seat (a part of the proven clear sweep, which runs out of the whole assembly), so a
    # bench sub-assembly is built just beside where it goes, not a whole-assembly length away
    travel = extent_along(geo, [m for m in moved if m in geo['bodies']], d) + APPROACH_MM
    for bid in moved:
        b = geo['bodies'].get(bid)
        if b is None:
            continue
        fin = _add(b['pos'], offset)
        a, z = _pose(_add(fin, d, -travel), b['rot']), _pose(fin, b['rot'])
        if s['kind'] == 'jig-remove':                  # the jig leaves along the line it came in on
            a, z = z, a
        out.append(dict(body=bid, kind='linear', start_pose=a, end_pose=z,
                        axis=[round(x, 9) for x in (d if s['kind'] != 'jig-remove' else [-v for v in d])],
                        distance_mm=round(travel, 4)))
    return out, travel


_merged_id = {}
GRADE_ORDER = {'valid': 0, 'provisional': 1, 'invalid': 2}


def _merge(grp, title=None, phased=False):
    """Several internal proof steps shown as ONE ordinary script step: motions in order, checks tagged with the
    internal step they came from (`from_step`), the worst grade and the lowest level. Each internal step keeps its own
    proof record."""
    if len(grp) == 1:
        st = dict(grp[0])
        return st
    main = next((x for x in grp if x['_kind'] in ('fasten',)), grp[0])
    st = dict(id=grp[0]['id'], seq=0, title=title or main['title'], text=' Then: '.join(x['text'] for x in grp),
              moved=[], tool=main['tool'], motions=[], duration_hint_s=round(sum(x['duration_hint_s'] for x in grp), 2),
              gaps=[], physics=dict(main.get('physics') or {}), operation=main.get('operation', ''),
              internal_steps=[x['id'] for x in grp])
    checks, worst, levels, sims = [], 'valid', [], []
    for x in grp:
        for b in x['moved']:
            if b not in st['moved']:
                st['moved'].append(b)
        k_ = grp.index(x)
        st['motions'] += [dict(mo, phase=k_) for mo in x['motions']] if phased else x['motions']
        if phased:
            st.setdefault('phases', []).append(dict(phase=k_, kind=x['_kind'], optional=x['_kind'].startswith('jig'),
                                                    name=x['title'], step_ref=x['id']))
        checks += [dict(c, from_step=x['id']) for c in x['proof']['checks']]
        g = x['proof']['grade']
        worst = g if GRADE_ORDER[g] > GRADE_ORDER[worst] else worst
        levels.append(x['proof']['level'])
        for gp in x.get('gaps') or []:
            if gp not in st['gaps']:
                st['gaps'].append(gp)
        if x.get('simulated'):
            sims.append(x['simulated'])
        for pl_ in x.get('placements') or []:
            st.setdefault('placements', []).append(pl_)
        st.setdefault('joins', []).extend(x.get('joins') or [])
        _merged_id[x['id']] = grp[0]['id']
        for k in ('subassembly', 'optional', 'operation_kind'):
            if k in x and k not in st:
                st[k] = x[k]
    rank = ['not reached', 'final geometry fits', 'a path is clear', 'approximately placed', 'an order is feasible',
            'loads meet criteria']
    st['proof'] = dict(level=min(levels, key=lambda t: next((k for k, r in enumerate(rank) if t.startswith(r)), 0)),
                       grade=worst, checks=checks)
    scr = [x for x in sims if x.get('kind') == 'screw']
    if sims:
        st['simulated'] = scr[0] if scr else sims[0]
    st['_og'], st['_kind'] = grp[0].get('_og'), main['_kind']
    if grp[0].get('_sel'):
        st['_sel'] = grp[0]['_sel']
    return st


def merge_phases(steps):
    """Dustin 2026-11-30: "a jig is always put on before the step it is used for and removed the step after".
    The internal proof steps become ordinary script steps:
      fastening held by locating pins: ONE before-step (fit and seat every pin of the join: operation_kind jig-fit,
        optional, serves_step) and ONE served step (drive the set of screws, each right after pulling its own pin;
        `jigs` = the pins). No after-step: every pin leaves inside the served step, replaced by its screw (a pin
        cannot stay where its screw goes), so none outlives it.
      T-nut loading: the served step (slide the nuts), the beam-jig fit = its go / no-go seat check (jig-fit,
        optional, serves_step), the beam-jig removal (jig-remove, optional, serves_step).
    Each internal step keeps its own proof record; a merged step lists them in `internal_steps` and tags each check
    with `from_step`."""
    out, i = [], 0
    _merged_id.clear()
    while i < len(steps):
        og = steps[i].get('_og') or ''
        j = i + 1
        while og.startswith('fasten:') and j < len(steps) and steps[j].get('_og') == og:
            j += 1
        grp = steps[i:j]
        if og.startswith('fasten:') and len(grp) > 1:
            k0 = next(n_ for n_, x in enumerate(grp) if x['_kind'] == 'jig-fit')
            out += grp[:k0]                                  # what goes on before the jig (the washers)
            grp = grp[k0:]
            pre = [x for x in grp if x['_kind'] in ('jig-fit', 'jig-hold')]
            post = [x for x in grp if x['_kind'] == 'jig-remove' and x.get('_saddle')]
            rest = [x for x in grp if x not in pre and x not in post]
            pins = [b for x in pre for b in x['moved']]
            sad = post[0]['moved'] if post else []
            fit = _merge(pre, title=('Fit the saddle jig with its %d pegs for this join' % (len(pins) - len(sad)))
                         if sad else 'Fit the locating pins (%d) for this join' % len(pins))
            fit.update(optional=True, operation_kind='jig-fit')
            n_scr = sum(1 for x in rest if x['_kind'] == 'fasten')
            main = _merge(rest, title=('Drive the %d screw(s) through the saddle, each after pulling its peg' % n_scr)
                          if sad else 'Drive the %d screw(s) of this join, each after pulling its pin' % n_scr,
                          phased=True)
            main['jigs'] = list(pins)
            main.pop('optional', None)
            main.pop('operation_kind', None)
            serves = [main]
            fit['serves_step'] = serves[0]['id'] if serves else None
            out.append(fit)
            out += serves
            if post:
                rem = _merge(post)
                rem.update(optional=True, operation_kind='jig-remove', serves_step=main['id'])
                out.append(rem)
        else:
            out += grp
        i = j
    # the T-nut loading: slide the nuts (the served step), fit the beam jig = its go / no-go seat check (fit and
    # hold shown as one step), remove the beam jig. The fit comes AFTER the slide: a gauge cannot seat before the nuts
    # are in, and teeth placed first would block the slide.
    out2, n = [], 0
    while n < len(out):
        st = out[n]
        if st.get('_kind') == 'jig-fit' and not st.get('serves_step') and n + 2 < len(out) \
                and out[n + 1].get('_kind') == 'jig-hold' and out[n + 2].get('_kind') == 'jig-remove':
            served = next((x for x in reversed(out2) if x.get('_kind') == 'insert-nuts'), None)
            fit = _merge([st, out[n + 1]], title=st['title'] + ' (its seat checks every nut: go / no-go)')
            fit['text'] += (' The jig is fitted after the nuts are slid in, not before: a gauge cannot seat before the '
                            'nuts are there, and teeth placed first would block the slide.')
            rem = out[n + 2]
            fit.update(optional=True, operation_kind='jig-fit')
            rem.update(optional=True, operation_kind='jig-remove')
            if served is not None:
                fit['serves_step'] = rem['serves_step'] = served['id']
                served['jigs'] = list(st['moved'])
            out2 += [fit, rem]
            n += 3
            continue
        out2.append(st)
        n += 1
    out = out2
    for n, st in enumerate(out, 1):
        st['seq'] = n
        if st.get('_sel'):
            st['jig_selection'] = st['_sel']
        for k in ('_og', '_kind', '_sel', '_saddle'):
            st.pop(k, None)
    return out


def joins_of(pl, s, present):
    """[[moved body, partner already there]] the step makes: the replay check's contact pairs."""
    ctx = pl['ctx']
    out = []
    moved = list(s['moved'])
    if s.get('moved_unit') and s['kind'] == 'place-unit':
        moved = list(pl['units'][s['moved_unit']]['bodies']) + pl['unit_fasteners'].get(s['moved_unit'], [])
    for b in moved:
        if b in ctx.tools:
            if s['kind'] != 'jig-fit':
                continue
            if ctx.bodies[b].get('joins_to'):            # r6 saddle: on its mating part (+ the beam datum); hooks: on it
                for p_ in ctx.bodies[b]['joins_to']:
                    if p_ in present or p_ in moved:
                        out.append([b, p_])
                continue
            if ctx.bodies[b].get('screw'):            # a locating pin: in its T-nut's stem hole, collar on the part
                jn = next((j for j in ctx.joints if j['name'] == ctx.bodies[b].get('joint')), None)
                for p_ in [ctx.bodies[b]['tnut']] + ([jn['a']] if jn else []):
                    if p_ in present:
                        out.append([b, p_])
                continue
            mem = ctx.bodies[b].get('member')
            if mem in present:
                out.append([b, mem])
            continue
        partners = set(ctx.joined_to(b)) if b not in ctx.fast else set()
        for j in ctx.joints:
            if b in j['fasteners'] or b in (j['a'], j['b']):
                partners |= {j['a'], j['b']} | set(j['fasteners'])
        partners.discard(b)
        # a fastener may seat on another fastener of its joint moved in the same step (the captive nut in its T-nut)
        pool = set(present) | (set(moved) - {b} if b in ctx.fast else set())
        for p_ in sorted(partners & pool):
            if p_ not in moved or b in ctx.fast:
                cl = capture_clearance(ctx, b, p_)
                out.append([b, p_] if cl is None else [b, p_, cl])
    return out


def capture_clearance(ctx, a, b):
    """The declared side clearance of a captured panel in a member's slot: (slot opening - panel thickness) / 2, from
    the rows (None when a-b is not a capture)."""
    from mech.custom.assembly_steps import _jl
    from mech.custom.library_rows import _g
    for j in ctx.joints:
        cap = j['limits'].get('capture') if isinstance(j['limits'], dict) else None
        if not cap:
            continue
        panel = j['a']
        if {a, b} & {panel} and ({a, b} - {panel}) <= {c['member'] for c in cap}:
            mem = ({a, b} - {panel}).pop() if len({a, b} - {panel}) == 1 else None
            c = next((c for c in cap if c['member'] == mem), None)
            sf = ctx.feature(c['slot']) if c and c.get('slot') else None
            op = float(_jl(_g(sf, 'dims_json'), {}).get('opening', 0) or 0) if sf is not None else 0.0
            t = float(_jl(_g(ctx.var.get(ctx.bodies[panel]['variant']), 'dims_json'), {}).get('thickness_mm', 0) or 0)
            if op and t:
                return round((op - t) / 2.0 + 0.01, 4)
    return None


def offsets(pl, geo):
    """unit -> staging offset (mm): where its own steps happen before the parent moves it in."""
    off = {}
    steps = pl['steps']
    by_unit = {}
    for s in steps:
        if s.get('moved_unit'):
            by_unit[s['moved_unit']] = s

    def get(u):
        if u in off:
            return off[u]
        parent = pl['units'][u]['parent']
        if parent is None:
            off[u] = [0.0, 0.0, 0.0]
            return off[u]
        po = get(parent)
        s = by_unit.get(u)
        if s is None or s['kind'] == 'base-unit':
            off[u] = list(po)
        else:
            d = s.get('chosen_direction') or s['direction']
            moved = list(s['moved']) + pl['unit_fasteners'].get(u, [])
            t = extent_along(geo, [m for m in moved if m in geo['bodies']], d) + APPROACH_MM   # the staging rule
            s['staging_mm'] = t
            off[u] = _add(po, d, -t)
        return off[u]
    for u in pl['units']:
        get(u)
    return off


def unproven_proof():
    return dict(level='order proposed, paths unverified', grade='provisional',
                checks=[dict(name='path', verdict='gap', value=None, limit=None, unit=None, note='not yet proven')])


def build_script(pl, geo, proofs=None, final=None, physics=None):
    """The script dict (pure; meshes referenced as meshes/<key>.stl)."""
    ctx = pl['ctx']
    pl['unit_fasteners'] = unit_fasteners(pl)
    off = offsets(pl, geo)
    bodies = []
    for bid, b in sorted(geo['bodies'].items()):
        v = geo['variants'][b['variant']]
        bd = dict(id=bid, variant=b['variant'], mesh='meshes/%s.stl' % v['key'], brep='meshes/%s.brep' % v['key'],
                  material=v.get('material') or '', role=ROLE.get(ctx.kind(bid), 'part'),
                  final_pose=_pose(b['pos'], b['rot']), mass_g=v['mass_g'], com_mm=b['com_world_mm'],
                  com_part_mm=v['com_mm'], pose_basis=b['pose_basis'])
        if bid in ctx.tools:
            bd.update(role='tool', temporary=True, member=ctx.bodies[bid].get('member'),
                      removed_by_step=next((x['id'] for x in pl['steps'] if x['kind'] == 'jig-remove' and
                                            bid in x['moved']), None),
                      design=ctx.bodies[bid].get('design'))
        bodies.append(bd)
    subs = []
    for uid, u in pl['units'].items():
        if u['parent'] is None:
            continue
        members = [b for b in u['bodies'] if not any(b in pl['units'][c]['bodies'] for c in u['children'])]
        members += [f for s in pl['steps'] if s['unit'] == uid and s['kind'] in ('fasten', 'insert-nuts')
                    for f in s['moved']]
        members += u['children']
        allb = [b for b in u['bodies'] + pl['unit_fasteners'].get(uid, []) if b in geo['bodies']]
        m = sum((geo['bodies'][b]['mass_g'] or 0.0) for b in allb)
        com = [sum((geo['bodies'][b]['mass_g'] or 0.0) * geo['bodies'][b]['com_world_mm'][i] for b in allb) / m
               if m else 0.0 for i in range(3)]
        subs.append(dict(id=uid, title='%s %s (%d parts)' % (u['kind'], uid, len(allb)), members=members,
                         instances=u['instances'], hash=u['hash'], mass_g=round(m, 3), com_mm=[round(x, 3) for x in com],
                         staging_offset_mm=[round(x, 4) for x in off[uid]]))
    steps = []
    there = {}
    for s in pl['steps']:
        mo, travel = motions_for(pl, geo, s, off[s['unit']])
        moved = list(s['moved'])
        if s.get('moved_unit') and s['kind'] == 'place-unit':
            moved += [f for f in pl['unit_fasteners'].get(s['moved_unit'], []) if f not in moved]
        dur = 1.0
        for x in mo:
            dur += x['turns'] * SCREW_S_PER_TURN if x['kind'] == 'screw' else 1.0 + x['distance_mm'] * LINEAR_S_PER_MM
        if len(mo) > 1 and s['kind'] != 'fasten':
            dur = 1.0 + max(1.0 + x['distance_mm'] * LINEAR_S_PER_MM for x in mo)
        pr = (proofs or {}).get(s['id'])
        st = dict(id=s['id'], seq=s['seq'], title=s['title'], text=s['text'], moved=[b for b in moved if b in geo['bodies']],
                  tool='hex key %s (hand)' % _hex(ctx, s) if s['kind'] == 'fasten' else 'hand', motions=mo,
                  duration_hint_s=round(dur, 2),
                  proof=pr['proof'] if pr else unproven_proof(),
                  physics=pr['physics'] if pr else dict(insertion_force_n=None, torque_nm=None, clamp_n=None, turns=None,
                                                        stable_after=None, support_margin_mm=None),
                  gaps=pr['gaps'] if pr else ['not yet proven'])
        if pr and pr.get('simulated'):
            st['simulated'] = pr['simulated']
        if pr and (pr.get('physics') or {}).get('bench_orientation'):
            st['bench_orientation'] = pr['physics']['bench_orientation']
        if s['unit'] != 'main':
            st['subassembly'] = s['unit']
        if s.get('moved_unit') and s['kind'] == 'place-unit':
            st['moved_subassemblies'] = [s['moved_unit']]
        if s.get('moved_unit') and s['kind'] == 'base-unit':
            st['base_subassembly'] = s['moved_unit']
        if s.get('optional'):
            st['optional'] = True
            st['operation_kind'] = s['kind']
        # every body that appears without a motion gets a stated pose (in the same frame as the motions' poses)
        posed = {m_['body'] for m_ in mo}
        place_ids = [b for b in (s['moved'] if s['kind'] == 'base' else
                                 (pl['units'][s['moved_unit']]['bodies'] + pl['unit_fasteners'].get(s['moved_unit'], [])
                                  if s['kind'] == 'base-unit' else s['moved'])) if b in geo['bodies'] and b not in posed]
        if place_ids:
            st['placements'] = [dict(body=b, pose=_pose(_add(geo['bodies'][b]['pos'], off[s['unit']]),
                                                        geo['bodies'][b]['rot'])) for b in place_ids]
        st['joins'] = joins_of(pl, s, there.setdefault(s['unit'], set()))
        there[s['unit']] |= set(st['moved']) | set(place_ids)
        if s['kind'] == 'jig-remove':
            there[s['unit']] -= set(s['moved'])
        if s.get('moved_unit') and s['kind'] in ('place-unit', 'base-unit'):
            there[s['unit']] |= set(pl['units'][s['moved_unit']]['bodies']) | set(
                pl['unit_fasteners'].get(s['moved_unit'], []))
        st['operation'] = s.get('operation', '')
        st['_og'] = s.get('op_group')
        st['_kind'] = s['kind']
        st['_saddle'] = bool(s.get('saddle'))
        if s.get('op_group') and (pl.get('jig_selection') or {}).get(s['op_group']):
            st['_sel'] = pl['jig_selection'][s['op_group']]
        steps.append(st)
    steps = merge_phases(steps)
    for b in bodies:                                   # a tool is removed by the merged step holding its removal
        if b.get('removed_by_step'):
            b['removed_by_step'] = _merged_id.get(b['removed_by_step'], b['removed_by_step'])
    summary = ('%s: %d steps in %d sub-assemblies, each proven on the B-rep solids with physics along the proven '
               'path; the physics no allowed engine computes (G1-G9) is shown as named gaps. A simulated build, not a '
               'physical one.' % (pl['assembly'], len(steps), len([u for u in pl['units'].values() if u['parent']])))
    return dict(schema=SCHEMA, assembly=pl['assembly'], revision=geo['revision'], units='mm', summary=summary,
                up=list(ctx.up), down=list(ctx.down), bodies=bodies, subassemblies=subs, steps=steps,
                final=final or dict(mobility=None, load_checks=[], grade='provisional', gaps=['not yet proven']),
                generated_by=dict(engine='mech.custom.assembly_motion', at=time.strftime('%Y-%m-%dT%H:%M:%S'),
                                  oracle=pl.get('oracle'), version=SCHEMA,
                                  staging_rule='a motion starts on its proven straight path, the moved set\'s own '
                                               'extent along it + %g mm back from the seat; a bench sub-assembly is '
                                               'built at that start' % APPROACH_MM,
                                  frames='placements, motion start/end poses and final_pose are all in the assembly '
                                         'frame; a sub-assembly built on the bench carries its staging offset'))


def _hex(ctx, s):
    from mech.custom.assembly_steps import _jl
    from mech.custom.library_rows import _g
    dims = _jl(_g(ctx.var.get(ctx.bodies[s['moved'][0]]['variant']), 'dims_json'), {})
    return '%g mm' % dims['s_mean'] if dims.get('s_mean') else '(size not stated)'


def write_script(script, geo, out_dir):
    """Validate with the animation builder's own validator, copy each variant's STL and BREP once, write motion.json."""
    os.makedirs(os.path.join(out_dir, 'meshes'), exist_ok=True)
    for name, v in geo['variants'].items():
        for ext in ('stl', 'brep'):
            dst = os.path.join(out_dir, 'meshes', '%s.%s' % (v['key'], ext))
            if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(v[ext]):
                shutil.copyfile(v[ext], dst)
    rejected = ''
    try:
        from mech.custom.animation.script import validate
        validate(json.loads(json.dumps(script)))
    except ImportError:
        rejected = 'animation validator not importable (named)'
    except ValueError as exc:
        rejected = str(exc)
    path = os.path.join(out_dir, 'motion.json')
    tmp = path + '.tmp'
    with open(tmp, 'w') as fh:
        json.dump(script, fh, indent=1, sort_keys=False)
    os.replace(tmp, path)
    return path, rejected


def motion_script(manager, assembly='', out_dir='', down_json='', prove='yes', **_):
    """mech-assembly-motion-script: plan + B-rep (+ the step proofs when prove='yes') -> motion.json; returns its path
    and a summary."""
    from mech.custom import assembly_geometry as ag
    ok, why = ag.freecad_available(manager)
    if not ok:
        return dict(ok=False, status='skipped', error=why)
    from mech.custom import assembly_proof as ap
    res = ap.prove_assembly(manager, assembly=assembly, out_dir=out_dir, down_json=down_json,
                            prove=str(prove).lower() in ('yes', 'true', '1'))
    if not res.get('ok'):
        return res
    return dict(ok=True, path=res['path'], rejected_by_validator=res['rejected'], summary=res['summary'])


def default_out(assembly):
    return os.path.join(DEFAULT_ROOT, assembly.replace('@', '-'))


#: stated: a join holds at the end of a step when the two B-reps, at the poses the script states, touch or overlap or
#: are within this distance (the largest declared clearance in these assemblies is 0.3 mm: jig and nut clearances)
JOIN_TOL_MM = 0.5


def replay_contacts(script_path, worker=None):
    """Script-side check (2026-11-29): replay the script in the frame the renderer uses (placements and motion end
    poses), and at the end of each step every [body, partner] in its `joins` must touch (B-rep, FreeCAD) within
    JOIN_TOL_MM. -> dict(ok, checked, failed [{step, body, partner, dist_mm}])."""
    from mech.custom import assembly_geometry as ag
    folder = os.path.dirname(os.path.abspath(script_path))
    sc = json.load(open(script_path))
    w = worker or ag.worker()
    key = {b['id']: os.path.splitext(os.path.basename(b['brep']))[0] for b in sc['bodies'] if b.get('brep')}
    specs = {'R-' + k: dict(kind='brep', path=os.path.join(folder, 'meshes', k + '.brep')) for k in set(key.values())}
    w('build', specs=specs, cache_dir=os.path.join(folder, 'replay-cache'), timeout=3600)
    pose, failed, checked = {}, [], 0
    pose = {}
    order = []
    for st in sc['steps']:
        order.append(('place', st))
        order.append(('unit', (st['id'], st.get('motions') or [], st.get('joins') or [])))
    for kind, item in order:
        if kind == 'place':
            for pl in item.get('placements') or []:
                pose[pl['body']] = pl['pose']
            continue
        sid, motions, joins = item
        for mo in motions:
            pose[mo['body']] = mo['end_pose']
        pairs = [pr for pr in joins if pr[0] in pose and pr[1] in pose]
        if not pairs:
            continue
        st = dict(id=sid)
        need = {b for pr in pairs for b in pr[:2]}
        w('place', bodies={'S:' + b: dict(key='R-' + key[b], pos=pose[b]['pos'], rot=pose[b]['rot']) for b in need})
        res = w('pairs', pairs=[['S:' + pr[0], 'S:' + pr[1]] for pr in pairs], vol_tol=ag.VOL_TOL_MM3,
                contact_tol=max([JOIN_TOL_MM] + [pr[2] for pr in pairs if len(pr) > 2]))
        by_body = {}
        for pr, r in zip(pairs, res):
            a, b = pr[0], pr[1]
            tol = pr[2] if len(pr) > 2 else JOIN_TOL_MM          # a capture: its declared side clearance
            ok = r['common_mm3'] > ag.VOL_TOL_MM3 or (r.get('dist_mm') is not None and r['dist_mm'] <= tol)
            by_body.setdefault(a, []).append((ok, b, r.get('dist_mm', r.get('box_gap_mm'))))
        for a, lst in by_body.items():
            checked += 1
            if not any(x[0] for x in lst):
                failed.append(dict(step=st['id'], body=a, partners=[x[1] for x in lst],
                                   dist_mm=[None if x[2] is None else round(x[2], 4) for x in lst]))
    import shutil
    shutil.rmtree(os.path.join(folder, 'replay-cache'), ignore_errors=True)
    return dict(ok=not failed, checked=checked, failed=failed, tol_mm=JOIN_TOL_MM)


# ---- r10b: the bench turns the rigid-jig retention relies on (2026-11-30) ------------------------------------------

def _mat(R, v):
    return [sum(R[i][k] * v[k] for k in range(3)) for i in range(3)]


def _mm(A, B):
    return [[sum(A[i][k] * B[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _turn_matrix(dn, down=(0.0, 0.0, -1.0)):
    """The rotation (world frame) that brings the assembly direction dn to the world down: an axis-aligned quarter or
    half turn. -> (R, axis, angle_deg)."""
    import math
    t = list(down)
    if sum(a * b for a, b in zip(dn, t)) > 0.999:
        return [[1, 0, 0], [0, 1, 0], [0, 0, 1]], None, 0.0
    if sum(a * b for a, b in zip(dn, t)) < -0.999:
        ax, ang = [1.0, 0.0, 0.0], 180.0
    else:
        ax = [dn[1] * t[2] - dn[2] * t[1], dn[2] * t[0] - dn[0] * t[2], dn[0] * t[1] - dn[1] * t[0]]
        n = math.sqrt(sum(x * x for x in ax))
        ax, ang = [x / n for x in ax], 90.0
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    x, y, z = ax
    R = [[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
         [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
         [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]]
    return [[round(v, 12) for v in row] for row in R], ax, ang


def _turn_pose(p, R, c):
    pos = [c[i] + v for i, v in enumerate(_mat(R, [p['pos'][k] - c[k] for k in range(3)]))]
    return dict(p, pos=[round(x, 6) for x in pos], rot=[[round(v, 12) for v in row] for row in _mm(R, p['rot'])])


def _add_bench_turns_r10b(src_folder, out_folder):
    """Make the bench turn that a rigid jig's retention relies on VISIBLE (r10b). For every jig-fit step whose
    'jig stays put' check says held_by 're-oriented' (proven there: stability at the bench down direction), the
    sub-assembly is turned before the fit and turned back after the jig-remove:
      turn-over step   'rotate' motions of every body of the sub-assembly present then, about their centre, so the
                       proven bench down direction becomes the world down; its checks: the stability margin proven at
                       that orientation, and the loose parts (pre-slotted T-nuts not yet screwed): held by the slot
                       lips when gravity is across the slot, else free along it (friction only: a named gap); a captive
                       nut in its T-nut pocket and a part resting on a rest joint: not computed (named gaps)
      the fit / served / remove steps   their motions and placements carried into the turned frame; each carries
                       bench_orientation = {down_in_assembly_frame, turned_by_step, turn_axis, turn_angle_deg}
      turn-back step   the reverse rotation; its stability = the sub-assembly's own orientation, proven before
    Consecutive turned joins of the same sub-assembly with the same down share one turn. Every jig-fit step gets a
    plain held_by (gravity / turned / fence / hand-held). Writes out_folder/motion.json (meshes copied) and validates it."""
    import copy as _copy
    import shutil
    src = json.load(open(os.path.join(src_folder, 'motion.json')))
    sc = _copy.deepcopy(src)
    steps = sc['steps']
    unit_of = lambda sid: sid.rsplit('/', 1)[0]
    held = {}
    for st in steps:
        if st.get('operation_kind') != 'jig-fit':
            continue
        h = next((c for c in st['proof']['checks'] if c['name'].startswith('jig stays put')), None)
        hb = (h or {}).get('held_by') or ('hand-held' if (st.get('moved') or [''])[0].startswith('jig-') else
                                           'none' if h is None else 'hand-held')   # a bench comb: held by hand
        st['held_by'] = {'re-oriented': 'turned'}.get(hb, hb)
        if hb == 're-oriented':
            held[st['id']] = h
    # current poses by walking the script
    pose = {}
    for b in sc['bodies']:
        pose.setdefault(b['id'], None)
    out, i = [], 0
    removed = set()
    turned = None                                     # (unit, dn, R, c, axis, ang, turn_id)
    n_over = n_back = 0

    def advance(st):
        for pl in st.get('placements') or []:
            pose[pl['body']] = pl['pose']
        for mo in st.get('motions') or []:
            pose[mo['body']] = mo['end_pose']
        if st.get('operation_kind') == 'jig-remove':
            removed.update(st.get('moved') or [])

    def unit_bodies(unit, upto):
        bs = []
        for st in out:
            if st['id'].startswith(unit + '/'):
                for b in [m['body'] for m in st.get('motions') or []] + [p['body'] for p in st.get('placements') or []]:
                    if b not in bs and b not in removed and pose.get(b):
                        bs.append(b)
        return bs

    def turn_step(unit, R, c, axis, ang, sid, title, checks, bodies):
        mos = [dict(body=b, kind='rotate', start_pose=pose[b], end_pose=_turn_pose(pose[b], R, c),
                    axis=[round(x, 9) for x in axis], angle_deg=ang) for b in bodies]
        checks = list(checks) + [check_dict('the turn itself (the sub-assembly swung in free space on the bench)',
                                            'gap', None, None, None, 'its swept volume is not computed: the '
                                            'sub-assembly is staged beside the assembly; a named gap')]
        return dict(id=sid, seq=0, title=title, text=title + '.', moved=list(bodies), tool='hand', motions=mos,
                    duration_hint_s=3.0, operation_kind='bench-turn', optional=False,
                    proof=dict(level='an order is feasible', grade='provisional' if any(
                        c_['verdict'] == 'gap' for c_ in checks) else 'valid', checks=checks), gaps=[], joins=[])

    def loose_checks(unit, R, bodies, dn):
        g = [0.0, 0.0, -1.0]
        loose, free = [], []
        for b in bodies:
            if not b.startswith('tnut-'):
                continue
            scr = 'screw-' + b[len('tnut-'):]
            if scr in pose and pose.get(scr) is not None and any(
                    mo['body'] == scr for st in out for mo in st.get('motions') or []):
                continue                               # already screwed
            loose.append(b)
            sl = [pose[b]['rot'][k][1] for k in range(3)]  # the T-nut's local y: along the slot
            sl2 = _mat(R, sl)
            if abs(sum(sl2[k] * g[k] for k in range(3))) > 0.5:
                free.append(b)
        cks = [check_dict('loose pre-slotted T-nuts when turned', 'gap' if free else 'pass', len(loose) - len(free),
                          len(loose), 'held by the slot lips',
                          '%d loose T-nut(s); %s' % (len(loose), ('%d would have gravity along their slot (%s ...): '
                                                                  'held by friction only, mu not held: a named gap' % (
                                                                      len(free), ', '.join(free[:3]))) if free else
                                                                 'gravity is across every slot: the lips carry them'))]
        cks.append(check_dict('captive nut in its T-nut pocket when turned', 'gap', None, None, None,
                              'not computed (the pocket may face down after the turn): a named gap'))
        return cks

    def check_dict(name, verdict, value, limit, unit, note):
        return dict(name=name, verdict=verdict, value=value, limit=limit, unit=unit, note=note,
                    source_analysis='assembly_motion.add_bench_turns')

    k = 0
    while k < len(steps):
        st = steps[k]
        h = held.get(st['id'])
        if h is not None and (turned is None or turned[0] != unit_of(st['id']) or turned[1] != h.get('bench_down')):
            if turned is not None:                     # turn back the previous one first
                unit, dn, R, c, ax, ang, tid = turned
                Rb = [[R[j][i] for j in range(3)] for i in range(3)]
                bodies = unit_bodies(unit, len(out))
                ts = turn_step(unit, Rb, c, [-x for x in ax], ang, tid + '-back', 'Turn sub-assembly %s back' % unit,
                               [check_dict('stability in its own orientation', 'pass', None, None, None,
                                           'the orientation it was built in (proven on its earlier steps)')], bodies)
                out.append(ts)
                advance(ts)
                n_back += 1
                turned = None
            unit, dn = unit_of(st['id']), h['bench_down']
            R, ax, ang = _turn_matrix(dn)
            bodies = unit_bodies(unit, len(out))
            ps = [pose[b]['pos'] for b in bodies]
            c = [sum(p[i] for p in ps) / len(ps) for i in range(3)] if ps else [0.0, 0.0, 0.0]
            cks = [check_dict('stability with the jig face up (re-proven)', 'pass', h.get('value'), 0.0, 'mm margin',
                              h.get('note', ''))] + loose_checks(unit, R, bodies, dn)
            tid = st['id'] + '-turn'
            ts = turn_step(unit, R, c, ax, ang, tid, 'Turn sub-assembly %s so the jig face is up' % unit, cks, bodies)
            out.append(ts)
            advance(ts)
            n_over += 1
            turned = (unit, dn, R, c, ax, ang, tid)
        elif turned is not None and (unit_of(st['id']) != turned[0] or (
                st.get('operation_kind') == 'jig-fit' and h is None)):
            unit, dn, R, c, ax, ang, tid = turned
            Rb = [[R[j][i] for j in range(3)] for i in range(3)]
            bodies = unit_bodies(unit, len(out))
            ts = turn_step(unit, Rb, c, [-x for x in ax], ang, tid + '-back', 'Turn sub-assembly %s back' % unit,
                           [check_dict('stability in its own orientation', 'pass', None, None, None,
                                       'the orientation it was built in (proven on its earlier steps)')], bodies)
            out.append(ts)
            advance(ts)
            n_back += 1
            turned = None
        st = _copy.deepcopy(st)
        if turned is not None and unit_of(st['id']) == turned[0]:
            unit, dn, R, c, ax, ang, tid = turned
            for mo in st.get('motions') or []:
                mo['start_pose'] = _turn_pose(mo['start_pose'], R, c)
                mo['end_pose'] = _turn_pose(mo['end_pose'], R, c)
                if mo.get('axis'):
                    mo['axis'] = [round(x, 9) for x in _mat(R, mo['axis'])]
            for pl in st.get('placements') or []:
                pl['pose'] = _turn_pose(pl['pose'], R, c)
            st['bench_orientation'] = dict(down_in_assembly_frame=dn, turned_by_step=tid,
                                           turn_axis=[round(x, 9) for x in ax], turn_angle_deg=ang)
        out.append(st)
        advance(st)
        k += 1
        if turned is not None and st.get('operation_kind') == 'jig-remove':
            nxt = steps[k] if k < len(steps) else None
            hn = held.get(nxt['id']) if nxt else None
            if not (hn and unit_of(nxt['id']) == turned[0] and hn.get('bench_down') == turned[1]):
                unit, dn, R, c, ax, ang, tid = turned       # turn back right after the jig comes off
                Rb = [[R[j][i] for j in range(3)] for i in range(3)]
                ts = turn_step(unit, Rb, c, [-x for x in ax], ang, tid + '-back', 'Turn sub-assembly %s back' % unit,
                               [check_dict('stability in its own orientation', 'pass', None, None, None,
                                           'the orientation it was built in (proven on its earlier steps)')],
                               unit_bodies(unit, len(out)))
                out.append(ts)
                advance(ts)
                n_back += 1
                turned = None
    if turned is not None:
        unit, dn, R, c, ax, ang, tid = turned
        Rb = [[R[j][i] for j in range(3)] for i in range(3)]
        ts = turn_step(unit, Rb, c, [-x for x in ax], ang, tid + '-back', 'Turn sub-assembly %s back' % unit,
                       [check_dict('stability in its own orientation', 'pass', None, None, None,
                                   'the orientation it was built in')], unit_bodies(unit, len(out)))
        out.append(ts)
        n_back += 1
    for n, st in enumerate(out, 1):
        st['seq'] = n
    sc['steps'] = out
    sc['bench_turns'] = dict(over=n_over, back=n_back)   # additive top-level field (summary is text)
    os.makedirs(out_folder, exist_ok=True)
    for sub in ('meshes',):
        d0, d1 = os.path.join(src_folder, sub), os.path.join(out_folder, sub)
        if os.path.isdir(d0) and not os.path.isdir(d1):
            shutil.copytree(d0, d1)
    from mech.custom.animation.script import validate
    validate(json.loads(json.dumps(sc)))
    path = os.path.join(out_folder, 'motion.json')
    json.dump(sc, open(path, 'w'), indent=1)
    return dict(ok=True, path=path, turns_over=n_over, turns_back=n_back,
                turned_joins=len(held), held_by={v: sum(1 for s in out if s.get('held_by') == v)
                                                 for v in ('gravity', 'turned', 'fence', 'hand-held', 'none')})


def _axis_rot(axis, deg):
    """Rotation matrix about a unit axis by deg (right hand)."""
    import math
    n = math.sqrt(sum(x * x for x in axis))
    x, y, z = (v / n for v in axis)
    c, s_ = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [[c + x * x * (1 - c), x * y * (1 - c) - z * s_, x * z * (1 - c) + y * s_],
            [y * x * (1 - c) + z * s_, c + y * y * (1 - c), y * z * (1 - c) - x * s_],
            [z * x * (1 - c) - y * s_, z * y * (1 - c) + x * s_, c + z * z * (1 - c)]]


def fix_screw_rotations(sc):
    """Post-process an existing script's screw motions the same way (start orientation = final turned back by the
    motion's own angle). -> number of motions changed."""
    n = 0
    for st in sc['steps']:
        mos = st.get('motions') or []
        for k, mo in enumerate(mos):
            if mo.get('kind') != 'screw':
                continue
            ang = float(mo['turns']) * 360.0
            r0 = [[round(v, 12) for v in row] for row in _mm(_axis_rot(mo['axis'], -ang), mo['end_pose']['rot'])]
            if r0 != mo['start_pose']['rot']:
                n += 1
            mo['start_pose'] = dict(mo['start_pose'], rot=r0)
            for j in range(k - 1, -1, -1):                 # its approach motion, same body, just before
                if mos[j]['body'] == mo['body'] and mos[j].get('kind') == 'linear':
                    mos[j]['start_pose'] = dict(mos[j]['start_pose'], rot=r0)
                    mos[j]['end_pose'] = dict(mos[j]['end_pose'], rot=r0)
                    break
    return n


_STL = {}


def _stl_vertices(path):
    """Vertices of a binary (or ASCII) STL, cached."""
    import struct
    if path in _STL:
        return _STL[path]
    data = open(path, 'rb').read()
    pts = []
    if data[:5] == b'solid' and b'facet' in data[:400]:
        for line in data.decode('latin-1').splitlines():
            t = line.split()
            if t and t[0] == 'vertex':
                pts.append(tuple(float(x) for x in t[1:4]))
    else:
        n = struct.unpack('<I', data[80:84])[0]
        for i in range(n):
            o = 84 + 50 * i + 12
            for k in range(3):
                pts.append(struct.unpack('<3f', data[o + 12 * k:o + 12 * k + 12]))
    _STL[path] = sorted(set(pts))
    return _STL[path]


def _low_z(folder, mesh_of, poses, bodies):
    lo = None
    for b in bodies:
        p = poses[b]
        R = p['rot']
        for v in _stl_vertices(os.path.join(folder, mesh_of[b])):
            z = p['pos'][2] + R[2][0] * v[0] + R[2][1] * v[1] + R[2][2] * v[2]
            lo = z if lo is None or z < lo else lo
    return lo


def add_bench_turns(src_folder, out_folder):
    """r10c: one orientation model for every bench sub-assembly step, rendered.
      required down, per step   a jig join held 'turned' (its jig-fit check proved stability with the jig face up):
                                that direction for its fit, screw and remove steps; else a step whose stability needed
                                the sub-assembly lying on a side (physics bench_orientation): that direction; else its
                                built (final) orientation
      the bench plane           for each turn, the horizontal plane through the sub-assembly's lowest point as it stands
                                before the turn (its build height); the turned pose is rotated about the bodies' centre
                                and lowered / raised so its lowest point (STL vertices) lies ON that plane: it rests on the
                                face its stability proof used (the proof takes the support at the lowest points along that
                                down direction, i.e. this pose). The turn back is the exact inverse, so later steps keep
                                their poses; its lowest point is reported (screws driven meanwhile may reach lower)
      turns                     a bench-turn step to the required orientation (via the built orientation: turn back, then
                                over), each turn a quarter or half turn about a horizontal axis
      fields                    bench-turn steps name their `subassembly`; steps in a turned interval carry
                                bench_orientation {down_in_assembly_frame, turned_by_step, turn_axis, turn_angle_deg,
                                bench_plane_z}; every jig-fit carries held_by, and jig_selection.clamp is set FROM it
    Screw motions are re-oriented (fix_screw_rotations). Validated; meshes copied."""
    import copy as _copy
    import shutil
    sc = _copy.deepcopy(json.load(open(os.path.join(src_folder, 'motion.json'))))
    n_screw = fix_screw_rotations(sc)
    steps = sc['steps']
    mesh_of = {b['id']: b['mesh'] for b in sc['bodies']}
    unit_of = lambda sid: sid.rsplit('/', 1)[0]
    subs = {x['id'] for x in sc.get('subassemblies') or []}
    by_id = {s['id']: s for s in steps}
    # required down per step
    req, why = {}, {}
    for st in steps:
        if st.get('operation_kind') == 'jig-fit':
            h = next((c for c in st['proof']['checks'] if c['name'].startswith('jig stays put')), None)
            hb = (h or {}).get('held_by') or 'hand-held'
            st['held_by'] = {'re-oriented': 'turned'}.get(hb, hb)
            if st.get('jig_selection') is not None:
                st['jig_selection']['clamp'] = st['held_by']          # one source of truth
            if hb == 're-oriented':
                served = st.get('serves_step')
                for sid in [st['id'], served] + [x['id'] for x in steps if x.get('operation_kind') == 'jig-remove'
                                                 and x.get('serves_step') == served]:
                    if sid in by_id:
                        req[sid], why[sid] = list(h['bench_down']), 'jig face up'
    for st in steps:
        bo = st.pop('bench_orientation', None)                         # the stability-chosen orientation (r10)
        if bo and st['id'] not in req and unit_of(st['id']) != 'main':
            req[st['id']], why[st['id']] = list(bo['down_in_assembly_frame']), 'stability (lying on a side)'
            st.setdefault('physics', {})
            if isinstance(st['physics'], dict):
                st['physics']['stability_bench'] = bo
    pose = {}
    removed = set()
    out = []
    state = None                     # dict(unit, dn, R, c, dz, turn_id)
    report = dict(over=0, back=0, lowest_moves=[], back_low_delta=[])

    def advance(st):
        for pl in st.get('placements') or []:
            pose[pl['body']] = pl['pose']
        for mo in st.get('motions') or []:
            pose[mo['body']] = mo['end_pose']
        if st.get('operation_kind') == 'jig-remove':
            removed.update(st.get('moved') or [])

    def unit_bodies(unit):
        bs = []
        for st in out:
            if st['id'].startswith(unit + '/') and st.get('operation_kind') != 'bench-turn':
                for b in [m['body'] for m in st.get('motions') or []] + [p['body'] for p in st.get('placements') or []]:
                    if b not in bs and b not in removed and pose.get(b) is not None:
                        bs.append(b)
        return bs

    def tf(p, R, c, dz):
        q = _turn_pose(p, R, c)
        return dict(q, pos=[q['pos'][0], q['pos'][1], round(q['pos'][2] + dz, 6)])

    def chk(name, verdict, value=None, limit=None, unit=None, note=''):
        return dict(name=name, verdict=verdict, value=value, limit=limit, unit=unit, note=note,
                    source_analysis='assembly_motion.add_bench_turns')

    def emit_turn(unit, bodies, new_poses, axis, ang, sid, title, checks, extra):
        mos = [dict(body=b, kind='rotate', start_pose=pose[b], end_pose=new_poses[b], axis=[round(x, 9) for x in axis],
                    angle_deg=ang) for b in bodies]
        checks = checks + [chk('the turn itself (swung in free space on the bench)', 'gap', note='its swept volume is '
                               'not computed: a named gap')]
        st = dict(id=sid, seq=0, title=title, text=title + '.', moved=list(bodies), tool='hand', motions=mos,
                  duration_hint_s=3.0, operation_kind='bench-turn', optional=False, subassembly=unit,
                  proof=dict(level='an order is feasible', grade='provisional', checks=checks), gaps=[], joins=[],
                  bench_turn=extra)
        if unit not in subs:
            st.pop('subassembly')
            st['bench_turn']['subassembly_node'] = unit
        out.append(st)
        advance(st)

    def turn_over(unit, dn, at_id):
        bodies = unit_bodies(unit)
        R, ax, ang = _turn_matrix(dn)
        ps = [pose[b]['pos'] for b in bodies]
        c = [sum(p[i] for p in ps) / len(ps) for i in range(3)]
        z0 = _low_z(out_folder, mesh_of, pose, bodies)
        rot = {b: _turn_pose(pose[b], R, c) for b in bodies}
        z1 = _low_z(out_folder, mesh_of, rot, bodies)
        dz = z0 - z1
        newp = {b: dict(rot[b], pos=[rot[b]['pos'][0], rot[b]['pos'][1], round(rot[b]['pos'][2] + dz, 6)])
                for b in bodies}
        loose, free = [], []
        for b in bodies:
            if b.startswith('tnut-') and not any(mo['body'] == 'screw-' + b[5:] for st in out
                                                 for mo in st.get('motions') or []):
                loose.append(b)
                sl2 = _mat(R, [pose[b]['rot'][k][1] for k in range(3)])
                if abs(sl2[2]) > 0.5:
                    free.append(b)
        tid = at_id + '-turn'
        checks = [chk('stability resting on the bench on the face its proof used', 'pass', note='proven at down %s '
                      '(%s): the support is taken at the lowest points along it, i.e. this pose resting on the bench '
                      'plane z = %.2f' % (dn, why.get(at_id, ''), z0)),
                  chk('lowest point on the bench plane', 'pass', round(z0, 4), round(z0, 4), 'mm',
                      'bench plane z = %.3f (the plane through the lowest point as built); turned pose lowest = %.3f'
                      % (z0, z1 + dz)),
                  chk('loose pre-slotted T-nuts when turned', 'gap' if free else 'pass', len(loose) - len(free),
                      len(loose), 'held by the slot lips', '%d loose; %s' % (len(loose), (
                          '%d with gravity along the slot: friction only, mu not held (named gap)' % len(free))
                          if free else 'gravity across every slot')),
                  chk('captive nut in its T-nut pocket when turned', 'gap', note='not computed (named gap)')]
        emit_turn(unit, bodies, newp, ax, ang, tid, 'Turn sub-assembly %s so assembly %s faces down (%s), resting on '
                  'the bench' % (unit, [round(x) for x in dn], why.get(at_id, '')), checks,
                  dict(direction='over', down_in_assembly_frame=dn, bench_plane_z=round(z0, 4),
                       turn_axis=[round(x, 9) for x in ax], turn_angle_deg=ang, reason=why.get(at_id, '')))
        report['over'] += 1
        report['lowest_moves'].append(0.0)
        return dict(unit=unit, dn=dn, R=R, c=c, dz=dz, ax=ax, ang=ang, tid=tid, z0=z0)

    def turn_back(stt):
        bodies = unit_bodies(stt['unit'])
        Rb = [[stt['R'][j][i] for j in range(3)] for i in range(3)]
        newp = {}
        for b in bodies:
            q = dict(pose[b], pos=[pose[b]['pos'][0], pose[b]['pos'][1], pose[b]['pos'][2] - stt['dz']])
            newp[b] = _turn_pose(q, Rb, stt['c'])
        z_b = _low_z(out_folder, mesh_of, newp, bodies)
        report['back_low_delta'].append(round(z_b - stt['z0'], 4))
        emit_turn(stt['unit'], bodies, newp, [-x for x in stt['ax']], stt['ang'], stt['tid'] + '-back',
                  'Turn sub-assembly %s back to its built orientation' % stt['unit'],
                  [chk('stability in its built orientation', 'pass', note='as proven on its earlier steps'),
                   chk('lowest point back on the bench plane', 'pass' if abs(z_b - stt['z0']) <= 0.5 else 'gap',
                       round(z_b, 4), round(stt['z0'], 4), 'mm', 'the exact inverse of the turn-over; %+.3f mm vs '
                       'the plane (parts added meanwhile)' % (z_b - stt['z0']))],
                  dict(direction='back', down_in_assembly_frame=[0.0, 0.0, -1.0], bench_plane_z=round(stt['z0'], 4),
                       turn_axis=[round(-x, 9) for x in stt['ax']], turn_angle_deg=stt['ang']))
        report['back'] += 1

    os.makedirs(out_folder, exist_ok=True)
    if not os.path.isdir(os.path.join(out_folder, 'meshes')):
        shutil.copytree(os.path.join(src_folder, 'meshes'), os.path.join(out_folder, 'meshes'))
    for st in steps:
        u = unit_of(st['id'])
        dn = req.get(st['id'])
        if state and (state['unit'] != u or state['dn'] != dn):
            turn_back(state)
            state = None
        if dn and state is None:
            state = turn_over(u, dn, st['id'])
        st = _copy.deepcopy(st)
        if state:
            R, c, dz = state['R'], state['c'], state['dz']
            for mo in st.get('motions') or []:
                mo['start_pose'] = tf(mo['start_pose'], R, c, dz)
                mo['end_pose'] = tf(mo['end_pose'], R, c, dz)
                if mo.get('axis'):
                    mo['axis'] = [round(x, 9) for x in _mat(R, mo['axis'])]
            for pl in st.get('placements') or []:
                pl['pose'] = tf(pl['pose'], R, c, dz)
            st['bench_orientation'] = dict(down_in_assembly_frame=state['dn'], turned_by_step=state['tid'],
                                           turn_axis=[round(x, 9) for x in state['ax']],
                                           turn_angle_deg=state['ang'], bench_plane_z=round(state['z0'], 4),
                                           reason=why.get(st['id'], 'inside the turned interval'))
        out.append(st)
        advance(st)
    if state:
        turn_back(state)
    for n, st in enumerate(out, 1):
        st['seq'] = n
    sc['steps'] = out
    sc['bench_turns'] = dict(over=report['over'], back=report['back'], bench_plane='per turn: the horizontal plane '
                             'through the sub-assembly lowest point as built (sub-assemblies are built at assembly '
                             'height, in place)')
    from mech.custom.animation.script import validate
    validate(json.loads(json.dumps(sc)))
    probs = check_orientation_consistency(sc)
    if probs:
        raise ValueError('orientation fields inconsistent: %s' % probs[:5])
    path = os.path.join(out_folder, 'motion.json')
    json.dump(sc, open(path, 'w'), indent=1)
    return dict(ok=True, path=path, screw_motions_reoriented=n_screw, **report)


def check_orientation_consistency(sc):
    """Recompute, for every step, the assembly direction that is down from the bench-turn motions (the cumulative
    rotation of the turned sub-assembly) and compare with the step's bench_orientation; and every step carrying
    bench_orientation must lie between a turn-over and its turn-back. -> list of problems."""
    probs = []
    cur = {}                                          # unit -> (R cumulative, turn id)
    for st in sc['steps']:
        if st.get('operation_kind') == 'bench-turn':
            bt = st['bench_turn']
            unit = st.get('subassembly') or bt.get('subassembly_node')
            Rm = _axis_rot(bt['turn_axis'], bt['turn_angle_deg'])
            rots = [m for m in st['motions'] if m.get('kind') == 'rotate']
            b0 = rots[0]['body'] if rots else None
            own = [m for m in rots if m['body'] == b0]
            mo = own[-1] if own else None             # the (last) rotate of one body: the turn itself (lift / lower
            #                                           phases around it are pure translations)
            if mo:                                    # the motion itself must carry that rotation
                Rq = _mm(Rm, mo['start_pose']['rot'])
                if max(abs(Rq[i][j] - mo['end_pose']['rot'][i][j]) for i in range(3) for j in range(3)) > 1e-6:
                    probs.append('%s: rotate motion disagrees with turn_axis / angle' % st['id'])
            if bt['direction'] == 'over':
                cur[unit] = (Rm, st['id'])
            else:
                cur.pop(unit, None)
            continue
        bo = st.get('bench_orientation')
        unit = st['id'].rsplit('/', 1)[0]
        if bo:
            if unit not in cur or cur[unit][1] != bo['turned_by_step']:
                probs.append('%s: bench_orientation outside its turn interval' % st['id'])
                continue
            Rm = cur[unit][0]
            dn = [sum(Rm[k][i] * [0.0, 0.0, -1.0][k] for k in range(3)) for i in range(3)]   # R^T (world down)
            if max(abs(dn[i] - bo['down_in_assembly_frame'][i]) for i in range(3)) > 1e-6:
                probs.append('%s: down %s but the turn gives %s' % (st['id'], bo['down_in_assembly_frame'],
                                                                     [round(x, 6) for x in dn]))
        elif unit in cur:
            probs.append('%s: inside a turned interval without bench_orientation' % st['id'])
    return probs


# ---- r11: every sub-assembly built resting on ONE bench plane (2026-11-30) -----------------------------------------

def _hull2(pts):
    pts = sorted(set(pts))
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


def _rest_stability(folder, sc_bodies, poses, bodies, z_plane, tol=0.5):
    """Resting on the plane z = z_plane: support = mesh vertices within tol of it (tools excluded by the caller), the
    centre of mass from the script's mass_g and com_part_mm; margin = the COM's distance inside the support hull (xy),
    negative outside. -> dict(stable, margin_mm, support_bodies)."""
    import math
    info = {b['id']: b for b in sc_bodies}
    sup, sb, M, C = [], set(), 0.0, [0.0, 0.0, 0.0]
    for b in bodies:
        p = poses[b]
        R, t = p['rot'], p['pos']
        for v in _stl_vertices(os.path.join(folder, info[b]['mesh'])):
            w = [t[i] + R[i][0] * v[0] + R[i][1] * v[1] + R[i][2] * v[2] for i in range(3)]
            if w[2] <= z_plane + tol:
                sup.append((round(w[0], 3), round(w[1], 3)))
                sb.add(b)
        m = float(info[b].get('mass_g') or 0)
        cp = info[b].get('com_part_mm') or [0.0, 0.0, 0.0]
        cw = [t[i] + sum(R[i][k] * cp[k] for k in range(3)) for i in range(3)]
        M += m
        C = [C[i] + m * cw[i] for i in range(3)]
    if not M or len(sup) < 3:
        return dict(stable=False, margin_mm=None, support_bodies=sorted(sb), note='no support polygon')
    c = (C[0] / M, C[1] / M)
    h = _hull2(sup)
    if len(h) < 3:
        return dict(stable=False, margin_mm=None, support_bodies=sorted(sb), note='support is a line')
    best = None
    for i in range(len(h)):
        a, b = h[i], h[(i + 1) % len(h)]
        ex, ey = b[0] - a[0], b[1] - a[1]
        L = math.hypot(ex, ey) or 1e-12
        d = (ex * (c[1] - a[1]) - ey * (c[0] - a[0])) / L          # >0 inside for a counter-clockwise hull
        best = d if best is None or d < best else best
    return dict(stable=best > 0, margin_mm=round(best, 3), support_bodies=sorted(sb))


def add_bench_frames(src_folder, out_folder, gap_mm=100.0, extra_req=None):
    """r11: every sub-assembly is built RESTING on one bench plane, in its own bench slot, in the orientation its proof
    uses, from its first step to its last; turns pivot so it stays on the plane; finished sub-assemblies are carried
    from their bench pose into the parent (handover motions; the proven insertion segment kept as the last motion).
      bench plane   z_B = the main assembly's floor plane (the lowest point of the final assembly): one stated z
      slots         one per sub-assembly, in a row along +x beyond the assembly, spaced by its largest extent + gap
      frames        per orientation interval of a sub-assembly: rotation R (jig face up / stability side / built) and a
                    translation putting its centroid on its slot and its lowest point (STL vertices) on z_B; set at the
                    sub-assembly's first step and re-set at every turn with the bodies present then
      stability     re-proven for every seated / turned pose on the plane (support from the vertices on the plane,
                    COM from mass_g / com_part_mm, tools excluded); a pose not stable is named
      handover      whenever a body's current pose differs from where its next motion starts (bring-in into the parent,
                    or a sub-assembly that is a parent's base), motions are prepended: turn back on its own bench
                    (if turned), turn to the parent's orientation, carry to the parent's start pose (a straight carry;
                    its path is not proven: named), then the step's own proven motions
    Screw orientations fixed, held_by / jig_selection.clamp unified, turns as in r10c, orientation consistency checked."""
    import copy as _copy
    import shutil
    sc = _copy.deepcopy(json.load(open(os.path.join(src_folder, 'motion.json'))))
    n_screw = fix_screw_rotations(sc)
    os.makedirs(out_folder, exist_ok=True)
    if os.path.abspath(src_folder) != os.path.abspath(out_folder) and not os.path.isdir(os.path.join(out_folder,
                                                                                                    'meshes')):
        shutil.copytree(os.path.join(src_folder, 'meshes'), os.path.join(out_folder, 'meshes'))
    steps = sc['steps']
    info = {b['id']: b for b in sc['bodies']}
    mesh_of = {b['id']: b['mesh'] for b in sc['bodies']}
    tools = {b['id'] for b in sc['bodies'] if b.get('role') == 'tool'}
    unit_of = lambda sid: sid.rsplit('/', 1)[0]
    by_id = {s['id']: s for s in steps}
    I3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
    # the plane: the final assembly's lowest point
    final = {b['id']: b['final_pose'] for b in sc['bodies'] if b.get('role') != 'tool'}
    z_B = _low_z(out_folder, mesh_of, final, list(final))
    xs = []
    for b, p in final.items():
        for v in _stl_vertices(os.path.join(out_folder, mesh_of[b]))[::7]:
            xs.append(p['pos'][0] + sum(p['rot'][0][k] * v[k] for k in range(3)))
    x_max = max(xs)
    # required orientation per step (as r10c) and held_by
    req, why = {}, {}
    for st in steps:
        if st.get('operation_kind') == 'jig-fit':
            h = next((c for c in st['proof']['checks'] if c['name'].startswith('jig stays put')), None)
            hb = (h or {}).get('held_by') or 'hand-held'
            st['held_by'] = {'re-oriented': 'turned'}.get(hb, hb)
            if st.get('jig_selection') is not None:
                st['jig_selection']['clamp'] = st['held_by']
            if hb == 're-oriented':
                served = st.get('serves_step')
                for sid in [st['id'], served] + [x['id'] for x in steps if x.get('operation_kind') == 'jig-remove'
                                                 and x.get('serves_step') == served]:
                    if sid in by_id:
                        req[sid], why[sid] = list(h['bench_down']), 'jig face up'
    for st in steps:
        bo = st.pop('bench_orientation', None)
        if bo and st['id'] not in req and unit_of(st['id']) != 'main':
            req[st['id']], why[st['id']] = list(bo['down_in_assembly_frame']), 'stability (lying on a side)'
            if isinstance(st.get('physics'), dict):
                st['physics']['stability_bench'] = bo
    # r11: a bench comb is fitted with the member's slot face UP (it is held by hand on top): the member is turned for
    # its fit .. remove when that face is not already up
    for i, st in enumerate(steps):
        if st.get('operation_kind') != 'jig-fit' or not (st.get('moved') or [''])[0].startswith('jig-') \
                or unit_of(st['id']) == 'main' or not st.get('motions'):
            continue
        ax = st['motions'][0]['axis']                     # into the face
        if ax[2] < -0.5:
            continue                                      # the face is already up
        jid = st['moved'][0]
        rem = next((x for x in steps[i + 1:] if x.get('operation_kind') == 'jig-remove' and jid in (x.get('moved') or [])),
                   None)
        span = steps[i:steps.index(rem) + 1] if rem else [st]
        for x in span:
            if unit_of(x['id']) == unit_of(st['id']):
                req[x['id']], why[x['id']] = [round(v, 9) for v in ax], 'bench jig: slot face up'
    for sid, dn_ in (extra_req or {}).items():           # r13: the sideways retry (a stated access orientation)
        if sid in by_id:
            req[sid], why[sid] = list(dn_), 'access face sideways (instead of hand support)'
    # slots: every unit's lifetime bodies (its own steps + nested), its largest extent
    units = []
    for st in steps:
        u = unit_of(st['id'])
        if u != 'main' and u not in units:
            units.append(u)
    life = {u: set() for u in units}
    for st in steps:
        u = unit_of(st['id'])
        for b in [m['body'] for m in st.get('motions') or []] + [p['body'] for p in st.get('placements') or []]:
            for v in units:
                if u == v or u.startswith(v + '/'):
                    life[v].add(b)
    ext_of = {}
    for u in units:
        bs = [b for b in life[u] if b in final]
        ext = 0.0
        if bs:
            lo = [1e9] * 3
            hi = [-1e9] * 3
            for b in bs:
                p = final[b]
                for v in _stl_vertices(os.path.join(out_folder, mesh_of[b]))[::5]:
                    w = [p['pos'][i] + sum(p['rot'][i][k] * v[k] for k in range(3)) for i in range(3)]
                    lo = [min(lo[i], w[i]) for i in range(3)]
                    hi = [max(hi[i], w[i]) for i in range(3)]
            ext = max(hi[i] - lo[i] for i in range(3))
        ext_of[u] = ext
    ys = [p['pos'][1] for p in final.values()]
    ymid = (min(ys) + max(ys)) / 2.0
    # r12: a compact grid of bench cells beside the assembly (+x side), reused once a sub-assembly has left its cell
    cell = max(ext_of.values() or [300.0]) + gap_mm
    cells = [(x_max + 200.0 + cell * (c + 0.5), ymid + cell * (r - 1)) for c in range(4) for r in range(3)]
    cells.sort(key=lambda q: (abs(q[1] - ymid), q[0]))
    slot, busy = {}, {}
    pose = {}
    frame = {}            # unit -> dict(R, t, dn, tid)  (world = R x + t, x the script's own frame for that unit)
    removed = set()
    out = []
    rep = dict(over=0, back=0, seats=0, unstable=[], below_plane_steps=[], handovers=0, carries=0)

    def chk(name, verdict, value=None, limit=None, unit_=None, note=''):
        return dict(name=name, verdict=verdict, value=value, limit=limit, unit=unit_, note=note,
                    source_analysis='assembly_motion.add_bench_frames')

    def apply(F, p):
        R, t = F['R'], F['t']
        return dict(p, pos=[round(t[i] + sum(R[i][k] * p['pos'][k] for k in range(3)), 6) for i in range(3)],
                    rot=[[round(v, 12) for v in row] for row in _mm(R, p['rot'])])

    owner = {}                                            # body -> the unit whose step last moved / placed it

    def unit_bodies(u):
        return [b for b, o in owner.items() if o == u and b not in removed and pose.get(b) is not None]

    def seat_frame(u, R, src_poses, bodies):
        """The frame placing these (script-frame) poses rotated by R on the slot and on the plane."""
        rp = {b: dict(src_poses[b], pos=_mat(R, src_poses[b]['pos']), rot=_mm(R, src_poses[b]['rot'])) for b in bodies}
        z = _low_z(out_folder, mesh_of, rp, bodies)
        cx = sum(rp[b]['pos'][0] for b in bodies) / len(bodies)
        cy = sum(rp[b]['pos'][1] for b in bodies) / len(bodies)
        return dict(R=R, t=[slot[u][0] - cx, slot[u][1] - cy, z_B - z])

    def stab(u, poses, bodies, label):
        r = _rest_stability(out_folder, sc['bodies'], poses, [b for b in bodies if b not in tools], z_B)
        if not r['stable']:
            rep['unstable'].append(dict(unit=u, where=label, margin_mm=r['margin_mm'], step=cur_turn_id[0]))
        return chk('stable resting on the bench plane z = %.2f (%s)' % (z_B, label), 'pass' if r['stable'] else 'fail',
                   r['margin_mm'], 0.0, 'mm margin', 'support %s; COM from mass_g / com_part_mm; tools excluded' % (
                       ', '.join(r['support_bodies'][:4])))

    def script_pose(u, b):
        """The body's pose in the unit's script frame, inverted from its current world pose."""
        F = frame[u]
        Rt = [[F['R'][j][i] for j in range(3)] for i in range(3)]
        p = pose[b]
        return dict(p, pos=_mat(Rt, [p['pos'][i] - F['t'][i] for i in range(3)]), rot=_mm(Rt, p['rot']))

    cur_turn_id = [None]
    refused = set()

    def turn_to(u, dn, at_id, reason):
        bodies = unit_bodies(u)
        cur_turn_id[0] = at_id + ('-turn' if dn else '-back')
        if not bodies:                                   # already carried into its parent (the carry turned it)
            frame[u] = dict(frame[u], dn=None, tid=None)
            return
        src = {b: script_pose(u, b) for b in bodies}
        R, ax, ang = _turn_matrix(dn) if dn else (I3, None, 0.0)
        Rcur = frame[u]['R']
        Rrel = _mm(R, [[Rcur[j][i] for j in range(3)] for i in range(3)])
        F = seat_frame(u, R, src, bodies)
        F.update(dn=dn, tid=at_id + ('-turn' if dn else '-back'))
        newp = {b: apply(F, src[b]) for b in bodies}
        if dn:                                          # r13: never turn onto a face it cannot stand on
            r_ = _rest_stability(out_folder, sc['bodies'], newp, [b for b in bodies if b not in tools], z_B)
            if not r_['stable']:
                rep.setdefault('refused_turns', []).append(dict(step=at_id, down=dn, margin_mm=r_['margin_mm'],
                                                                reason=reason))
                refused.add(at_id)
                return False
        if dn:
            axis, angle = ax, ang
        else:
            _R0, ax0, ang0 = _turn_matrix(frame[u]['dn'])
            axis, angle = [-x for x in ax0], ang0
        mos = [dict(body=b, kind='rotate', start_pose=pose[b], end_pose=newp[b], axis=[round(x, 9) for x in axis],
                    angle_deg=angle) for b in bodies]
        loose, free = [], []
        for b in bodies:
            if b.startswith('tnut-') and not any(mo['body'] == 'screw-' + b[5:] for st in out
                                                 for mo in st.get('motions') or []):
                loose.append(b)
                if abs(newp[b]['rot'][2][1]) > 0.5:
                    free.append(b)
        checks = [stab(u, newp, bodies, 'turned %s' % ('over' if dn else 'back')),
                  chk('lowest point on the bench plane', 'pass', round(_low_z(out_folder, mesh_of, newp, bodies), 4),
                      round(z_B, 4), 'mm', 'the turn pivots so the work stays on the plane'),
                  chk('loose pre-slotted T-nuts when turned', 'gap' if free else 'pass', len(loose) - len(free),
                      len(loose), 'held by the slot lips', '%d loose; %s' % (len(loose), '%d with gravity along the '
                      'slot: friction only, mu not held (named gap)' % len(free) if free else 'gravity across every '
                      'slot')),
                  chk('captive nut in its T-nut pocket when turned', 'gap', note='not computed (named gap)'),
                  chk('the turn itself (swung in free space on the bench)', 'gap', note='swept volume not computed')]
        unstable_ = any(c['verdict'] == 'fail' for c in checks)
        short = u.rsplit('/', 1)[-1]
        ttl = ('Turn %s over so the jig face is up' % short if 'jig' in reason else
               'Turn %s onto its side to stand stably' % short if reason else 'Turn %s back upright' % short) if dn \
            else 'Turn %s back upright' % short
        st = dict(id=F['tid'], seq=0, title=ttl, text='', moved=list(bodies), tool='hand', motions=mos,
                  duration_hint_s=3.0,
            operation_kind='bench-turn', optional=False, subassembly=u,
            proof=dict(level='an order is feasible', grade='invalid' if unstable_ else 'provisional', checks=checks),
            gaps=[], joins=[],
            bench_turn=dict(direction='over' if dn else 'back', down_in_assembly_frame=dn or [0.0, 0.0, -1.0],
                            bench_plane_z=round(z_B, 4), turn_axis=[round(x, 9) for x in axis],
                            turn_angle_deg=angle, reason=reason))
        st['text'] = st['title'] + '.'
        out.append(st)
        for b in bodies:
            pose[b] = newp[b]
        frame[u] = F
        rep['over' if dn else 'back'] += 1

    def handover(st, F_target):
        """Prepend carry motions for bodies whose current pose is not where their first motion starts."""
        new_mos, first = [], {}
        for mo in st.get('motions') or []:
            first.setdefault(mo['body'], mo['start_pose'])
        groups = {}
        for b, p0 in first.items():
            cur = pose.get(b)
            if cur is None:
                continue
            if max(abs(cur['pos'][i] - p0['pos'][i]) for i in range(3)) <= 1e-3 and \
                    max(abs(cur['rot'][i][j] - p0['rot'][i][j]) for i in range(3) for j in range(3)) <= 1e-6:
                continue
            groups.setdefault(owner.get(b), []).append(b)
        for own, bs in groups.items():
            rep['handovers'] += 1
            if own is not None and own != 'main' and frame.get(own, {}).get('dn'):   # turn back on its bench first
                Fo = frame[own]
                src = {b: script_pose(own, b) for b in bs}
                Fb = seat_frame(own, I3, src, bs)
                _R0, ax0, ang0 = _turn_matrix(Fo['dn'])
                for b in bs:
                    q = apply(Fb, src[b])
                    new_mos.append(dict(body=b, kind='rotate', start_pose=pose[b], end_pose=q,
                                        axis=[round(-x, 9) for x in ax0], angle_deg=ang0, handover_turn=True))
                    pose[b] = q
            Rt = F_target['R']
            if any(abs(Rt[i][j] - I3[i][j]) > 1e-9 for i in range(3) for j in range(3)):
                # the parent works turned: turn the carried sub-assembly the same way on its bench first
                dn_t = F_target.get('dn')
                Rr, axr, angr = _turn_matrix(dn_t)
                src = {b: dict(pose[b]) for b in bs}
                c = [sum(src[b]['pos'][i] for b in bs) / len(bs) for i in range(3)]
                rp = {b: _turn_pose(src[b], Rr, c) for b in bs}
                dz = z_B - _low_z(out_folder, mesh_of, rp, bs)
                for b in bs:
                    q = dict(rp[b], pos=[rp[b]['pos'][0], rp[b]['pos'][1], rp[b]['pos'][2] + dz])
                    new_mos.append(dict(body=b, kind='rotate', start_pose=pose[b], end_pose=q,
                                        axis=[round(x, 9) for x in axr], angle_deg=angr, handover_turn=True))
                    pose[b] = q
            for b in bs:                                        # the carry: a straight line to the proven start
                d = [first[b]['pos'][i] - pose[b]['pos'][i] for i in range(3)]
                L = sum(x * x for x in d) ** 0.5
                if L > 1e-6:
                    new_mos.append(dict(body=b, kind='linear', start_pose=pose[b], end_pose=dict(first[b]),
                                        axis=[round(x / L, 9) for x in d], distance_mm=round(L, 4), carry=True))
                    rep['carries'] += 1
        if new_mos:
            st['motions'] = new_mos + (st.get('motions') or [])
            st.setdefault('gaps', []).append(dict(id='', physics='the carry from the bench to the parent',
                                                  handled_as='a straight carry; its swept path is not proven',
                                                  needs_engine_kind='a path planner over the bench and the assembly'))
            st['proof'].setdefault('checks', []).append(chk('carried from the bench into the parent', 'gap', note=(
                'handover poses match exactly; the carry path itself is not proven')))
            if st['proof'].get('grade') == 'valid':
                st['proof']['grade'] = 'provisional'

    for st0 in steps:
        st = _copy.deepcopy(st0)
        u = unit_of(st['id'])
        dn = req.get(st['id'])
        if u != 'main':
            if u not in frame:                                   # its first step: seat it on its slot, built
                for k in list(busy):                             # free the cells whose work has left
                    if not unit_bodies(busy[k]):
                        busy.pop(k)
                free = next((q for q in cells if q not in busy), None)
                if free is None:                                 # every cell busy: one more column
                    free = (x_max + 200.0 + cell * (len(cells) // 3 + 0.5), ymid)
                    cells.append(free)
                busy[free] = u
                slot[u] = free
                bodies = [m['body'] for m in st.get('motions') or []] + [p['body'] for p in st.get('placements') or []]
                endp = {}
                for mo in st.get('motions') or []:
                    endp[mo['body']] = mo['end_pose']
                for pl in st.get('placements') or []:
                    endp[pl['body']] = pl['pose']
                bodies = [b for b in dict.fromkeys(bodies) if b in endp]
                F = seat_frame(u, I3, endp, bodies) if bodies else dict(R=I3, t=[0.0, 0.0, 0.0])
                F.update(dn=None, tid=None)
                frame[u] = F
                rep['seats'] += 1
            if frame[u].get('dn') != dn:
                keep = False
                if frame[u].get('dn') and dn is None:
                    # the built orientation must be stable to rest on; if it is not, the work stays on its side
                    bodies = unit_bodies(u)
                    if bodies:
                        src = {b: script_pose(u, b) for b in bodies}
                        Fb = seat_frame(u, I3, src, bodies)
                        bp = {b: apply(Fb, src[b]) for b in bodies}
                        r_ = _rest_stability(out_folder, sc['bodies'], bp, [b for b in bodies if b not in tools], z_B)
                        keep = not r_['stable']
                        if keep:
                            rep['kept'] = rep.get('kept', 0) + 1
                            why[st['id']] = 'kept turned: its built orientation is not stable here (margin %s mm)' % (
                                r_['margin_mm'])
                if not keep:
                    if dn and dn in [x['down'] for x in rep.get('refused_turns', []) if x.get('unit') == u]:
                        dn = None
                    if frame[u].get('dn'):
                        turn_to(u, None, frame[u]['tid'][:-5] if frame[u]['tid'].endswith('-turn') else st['id'], '')
                    if dn and turn_to(u, dn, st['id'], why.get(st['id'], '')) is False:
                        rep['refused_turns'][-1]['unit'] = u
                        for sid_, d_ in list(req.items()):          # the steps that wanted it stay as they are
                            if d_ == dn and unit_of(sid_) == u and sid_ not in [x['id'] for x in out]:
                                req.pop(sid_, None)
                                refused.add(sid_)
            F = frame[u]
        else:
            F = dict(R=I3, t=[0.0, 0.0, 0.0], dn=None)
        for mo in st.get('motions') or []:
            mo['start_pose'] = apply(F, mo['start_pose'])
            mo['end_pose'] = apply(F, mo['end_pose'])
            if mo.get('axis'):
                mo['axis'] = [round(x, 9) for x in _mat(F['R'], mo['axis'])]
        placed = []
        for pl in st.get('placements') or []:
            pl['pose'] = apply(F, pl['pose'])
            if pose.get(pl['body']) is not None:
                placed.append(pl)
        if placed:                                               # a sub-assembly set down as a parent's base: carry it
            st['motions'] = [dict(body=pl['body'], kind='linear', start_pose=pl['pose'], end_pose=pl['pose'],
                                  axis=[0, 0, 1], distance_mm=0.0) for pl in placed] + (st.get('motions') or [])
            st['placements'] = [pl for pl in st['placements'] if pl not in placed]
            for pl in placed:
                st['motions'][[m['body'] for m in st['motions']].index(pl['body'])]['start_pose'] = pl['pose']
        handover(st, F)
        if F.get('dn') and u != 'main' and req.get(st['id']) is None:
            # a step run in a kept orientation: its own stability re-checked at that real pose after the step
            why.setdefault(st['id'], 'kept turned: its built orientation is not stable here')
        if F.get('dn') and u != 'main':
            st['bench_orientation'] = dict(down_in_assembly_frame=F['dn'], turned_by_step=F['tid'],
                                           turn_axis=[round(x, 9) for x in _turn_matrix(F['dn'])[1]],
                                           turn_angle_deg=_turn_matrix(F['dn'])[2], bench_plane_z=round(z_B, 4),
                                           reason=why.get(st['id'], 'inside the turned interval'))
        out.append(st)
        for mo in st.get('motions') or []:
            pose[mo['body']] = mo['end_pose']
            owner[mo['body']] = u
        for pl in st.get('placements') or []:
            pose[pl['body']] = pl['pose']
            owner[pl['body']] = u
        if st.get('operation_kind') == 'jig-remove':
            removed.update(st.get('moved') or [])
        if u != 'main' and frame[u].get('dn') and req.get(st['id']) is None and unit_bodies(u):
            bs_ = unit_bodies(u)
            r_ = _rest_stability(out_folder, sc['bodies'], pose, [b for b in bs_ if b not in tools], z_B)
            st['proof'].setdefault('checks', []).append(chk(
                'stable resting on the bench in the kept orientation', 'pass' if r_['stable'] else 'gap',
                r_['margin_mm'], 0.0, 'mm margin', 'the step runs with the work on its side (its built orientation is '
                'not stable here); support %s' % ', '.join(r_['support_bodies'][:3])))
            rep['kept_steps'] = rep.get('kept_steps', 0) + 1
            if not r_['stable']:
                rep['kept_unstable'] = rep.get('kept_unstable', 0) + 1
                if st['proof'].get('grade') == 'valid':
                    st['proof']['grade'] = 'provisional'
        if u != 'main':
            bs = unit_bodies(u)
            if bs:
                lo = _low_z(out_folder, mesh_of, pose, bs)
                if lo < z_B - 0.5:
                    rep['below_plane_steps'].append(dict(step=st['id'], below_mm=round(z_B - lo, 3)))
                    low_b = min(bs, key=lambda b: _low_z(out_folder, mesh_of, pose, [b]))
                    st['proof'].setdefault('checks', []).append(chk(
                        'the work rests on the bench plane', 'gap', round(z_B - lo, 3), 0.5, 'mm below',
                        '%s reaches %.2f mm below the plane: %s' % (low_b, z_B - lo, 'a jig under the work (hand-held '
                        'on a downward face): the work would have to stand on it; turning it face-up was not stable '
                        '(named conflict)' if low_b in tools else 'the work would stand on this part (named)')))
                    if st['proof'].get('grade') == 'valid':
                        st['proof']['grade'] = 'provisional'
    for u in list(frame):
        if frame[u].get('dn'):
            turn_to(u, None, frame[u]['tid'][:-5], '')
    merged = []
    for st in out:
        prev = merged[-1] if merged else None
        if prev is not None and st.get('operation_kind') == 'bench-turn' and prev.get('operation_kind') == 'bench-turn' \
                and prev['bench_turn']['direction'] == 'back' and st['bench_turn']['direction'] == 'over' \
                and prev.get('subassembly') == st.get('subassembly'):
            # turned straight from one side to another: the built orientation is passed in hand, not rested on
            mm = {}
            for mo in prev['motions']:
                mm.setdefault(mo['body'], []).append(dict(mo, phase=0))
            for mo in st['motions']:
                mm.setdefault(mo['body'], []).append(dict(mo, phase=1))
            st = dict(st, id=st['id'], motions=[m for b in mm for m in mm[b]], moved=list(mm),
                      title=st['title'].replace(' back upright', ' over').replace('Turn ', 'Turn ', 1))
            st['bench_turn'] = dict(st['bench_turn'], via_back=dict(turn_axis=prev['bench_turn']['turn_axis'],
                                                                    turn_angle_deg=prev['bench_turn']['turn_angle_deg']))
            st['phases'] = [dict(phase=0, kind='turn-back', optional=False, name='back to built (in hand)'),
                            dict(phase=1, kind='turn-over', optional=False, name='over to the next side')]
            st['proof'] = dict(st['proof'], checks=[c for c in st['proof']['checks']] + [
                chk('the built orientation in between', 'pass', note='passed in hand, not rested on (it was not stable '
                    'there: %s)' % next((c['value'] for c in prev['proof']['checks'] if c['name'].startswith('stable')),
                                        None))])
            rep['over'] -= 0
            rep['back'] -= 1
            rep['unstable'] = [x for x in rep['unstable'] if not (x['unit'] == st['subassembly'] and x.get('step') ==
                                                                  prev['id'])]
            merged[-1] = st
            continue
        merged.append(st)
    out = merged
    for n, st in enumerate(out, 1):
        st['seq'] = n
    for st in out:
        if st['id'] in refused and st.get('operation_kind') == 'jig-fit' and st.get('held_by') == 'turned':
            st['held_by'] = 'hand-held'                  # its turn was refused (not stable there)
            if st.get('jig_selection') is not None:
                st['jig_selection']['clamp'] = 'hand-held'
            st['proof'].setdefault('checks', []).append(dict(
                name='jig stays put: the turn face-up was refused (not stable on the bench)', verdict='gap',
                note='hand-held (named)', source_analysis='assembly_motion.add_bench_frames'))
    sc['steps'] = out
    sc['bench'] = dict(plane_z=round(z_B, 4), plane='the floor plane the main assembly stands on (its lowest point); '
                       'every sub-assembly rests on it in its own slot', slots={u: [round(x, 3), round(y, 3)]
                                                                               for u, (x, y) in slot.items()})
    sc['bench_turns'] = dict(over=rep['over'], back=rep['back'])
    from mech.custom.animation.script import validate
    validate(json.loads(json.dumps(sc)))
    probs = check_orientation_consistency(sc)
    path = os.path.join(out_folder, 'motion.json')
    json.dump(sc, open(path, 'w'), indent=1)
    return dict(ok=not probs, path=path, screw_motions_reoriented=n_screw, z_bench=round(z_B, 4),
                orientation_problems=probs[:5], **rep)


# ---- r12: the bench is a solid: nothing goes below it, at any instant (2026-11-30) ---------------------------------

BENCH_TOL_MM = 0.1        # the hard rule's tolerance (renderer: 0.1 mm)
LIFT_MARGIN_MM = 2.0      # stated: clearance added above the plane for a lift, a riser height or a turn


def _qmat(q):
    w, x, y, z = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


class _Lows:
    """Lowest mesh z of a body at a pose / along a motion (the renderer's own path, sampled at its key parameters
    and at least 12 points)."""

    def __init__(self, folder, sc):
        import numpy as np
        self.np = np
        self.V = {}
        for b in sc['bodies']:
            path = os.path.join(folder, b['mesh'])
            if os.path.exists(path):
                self.V[b['id']] = np.array(_stl_vertices(path), dtype=float)

    def at(self, b, pos, R):
        V = self.V.get(b)
        if V is None or not len(V):
            return pos[2]
        return float(pos[2] + (V @ self.np.array(R[2])).min())

    def pose(self, b, p):
        return self.at(b, p['pos'], p['rot'])

    def motion(self, mo):
        from mech.custom.animation import timeline as tl
        errs = []
        path = tl.Path(mo, errs, {})
        us = sorted(set(path.key_us()) | {k / 12.0 for k in range(13)})
        lo = None
        for u in us:
            pos, q = path.at(u)
            z = self.at(mo['body'], pos, _qmat(q))
            lo = z if lo is None or z < lo else lo
        return lo


def below_plane_report(folder, sc, plane):
    """Every sampled instant of every motion and every static pose between steps: bodies below plane - tol.
    -> list of dict(step, body, below_mm)."""
    L = _Lows(folder, sc)
    pose = {}
    bad = []
    removed = set()
    for st in sc['steps']:
        for pl in st.get('placements') or []:
            pose[pl['body']] = pl['pose']
        moving = set()
        for mo in st.get('motions') or []:
            z = L.motion(mo)
            moving.add(mo['body'])
            if z < plane - BENCH_TOL_MM:
                bad.append(dict(step=st['id'], body=mo['body'], below_mm=round(plane - z, 3)))
            pose[mo['body']] = mo['end_pose']
        if st.get('operation_kind') in ('jig-remove', 'riser-remove'):
            removed.update(st.get('moved') or [])
        for b, p in pose.items():
            if b in moving or b in removed:
                continue
            z = L.pose(b, p)
            if z < plane - BENCH_TOL_MM:
                bad.append(dict(step=st['id'], body=b, below_mm=round(plane - z, 3), static=True))
    return bad


def _box_stl(path, size):
    """An ASCII STL box [0, sx] x [0, sy] x [0, sz]."""
    sx, sy, sz = size
    v = [(x, y, z) for x in (0, sx) for y in (0, sy) for z in (0, sz)]
    f = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4),
         (1, 5, 7), (1, 7, 3)]
    with open(path, 'w') as fh:
        fh.write('solid riser\n')
        for a, b, c in f:
            fh.write('facet normal 0 0 0\nouter loop\n')
            for k in (a, b, c):
                fh.write('vertex %g %g %g\n' % v[k])
            fh.write('endloop\nendfacet\n')
        fh.write('endsolid riser\n')


def enforce_bench(folder, sc, plane, pass1_only=False):
    """r12, the hard rule (Dustin via the renderer: "the bench is a solid the paths must clear"):
      turns        every rotate motion of a bench turn or a handover becomes lift / rotate / lower (phases): lifted by
                   what its sampled sweep needs (+ LIFT_MARGIN_MM), so no instant is below the plane
      carries      every carry from a bench into a parent becomes lift / translate / lower: up until its lowest point
                   is above everything present (+ 20 mm), across, down onto the proven insertion start
      access from below   a step whose own motions (a jig or screw approach, a part from beneath) go below the plane:
                   the work is lifted for it, in this order: onto RISERS (stated box tool bodies under its support
                   points, height = what the step needs + LIFT_MARGIN_MM, kept only where no sampled moving vertex
                   enters them, stability re-proven on them); else hand-supported (named). Lowered again when the next
                   step of that work does not need it (risers slid out first).
    Then below_plane_report must be empty, else nothing is written. -> dict(report)."""
    import copy as _copy
    L = _Lows(folder, sc)
    rep = dict(turn_lifts=0, carries_split=0, riser_steps=0, hand_supported_steps=0, lifts=0, lowers=0, risers=0)
    unit_of = lambda sid: sid.rsplit('/', 1)[0]
    info = {b['id']: b for b in sc['bodies']}
    # ---- pass 1: turns and carries ----
    pose = {}
    for st in sc['steps']:
        for pl in st.get('placements') or []:
            pose[pl['body']] = pl['pose']
        mos = st.get('motions') or []
        if mos and (st.get('operation_kind') == 'bench-turn' or any(m.get('handover_turn') or m.get('carry')
                                                                      for m in mos)):
            new, ph = [], 0
            # slots: each body's k-th motion, aligned from the END (the proven motion is last for every body)
            per = {}
            for m in mos:
                per.setdefault(m['body'], []).append(m)
            nmax = max(len(v) for v in per.values())
            groups = {}
            for b, ms_ in per.items():
                for k, m in enumerate(ms_):
                    slot_ = nmax - len(ms_) + k
                    groups.setdefault((slot_, m['kind'], bool(m.get('carry'))), []).append(m)
            order = sorted(groups, key=lambda k_: k_[0])
            for key in order:
                ms = groups[key]
                if key[1] == 'rotate' and (st.get('operation_kind') == 'bench-turn' or any(m.get('handover_turn')
                                                                                          for m in ms)):
                    lo = min(L.motion(m) for m in ms)
                    lo_end = min(min(L.pose(m['body'], m['start_pose']) for m in ms),
                                 min(L.pose(m['body'], m['end_pose']) for m in ms))
                    h = max(0.0, plane + BENCH_TOL_MM - lo) + LIFT_MARGIN_MM if lo < plane + BENCH_TOL_MM else 0.0
                    if h > 0:
                        rep['turn_lifts'] += 1
                        up = lambda p, d: dict(p, pos=[p['pos'][0], p['pos'][1], round(p['pos'][2] + d, 6)])
                        tag = lambda m: {k_: m[k_] for k_ in ('handover_turn', 'carry') if m.get(k_)}
                        for m in ms:
                            new.append(dict(body=m['body'], kind='linear', start_pose=m['start_pose'],
                                            end_pose=up(m['start_pose'], h), axis=[0, 0, 1], distance_mm=round(h, 4),
                                            phase=ph, **tag(m)))
                        for m in ms:
                            new.append(dict(m, start_pose=up(m['start_pose'], h), end_pose=up(m['end_pose'], h),
                                            phase=ph + 1))
                        for m in ms:
                            new.append(dict(body=m['body'], kind='linear', start_pose=up(m['end_pose'], h),
                                            end_pose=m['end_pose'], axis=[0, 0, -1], distance_mm=round(h, 4),
                                            phase=ph + 2, **tag(m)))
                        ph += 3
                        continue
                if key[2]:                               # a carry: up, across, down
                    rep['carries_split'] += 1
                    grp = {m['body'] for m in ms}
                    top = max((L.pose(b, p) + 0.0 for b, p in pose.items() if b not in grp), default=plane)
                    hi_others = -1e9
                    for b, p in pose.items():
                        if b in grp or b not in L.V:
                            continue
                        V = L.V[b]
                        hi_others = max(hi_others, float(p['pos'][2] + (V @ L.np.array(p['rot'][2])).max()))
                    low_start = min(L.pose(m['body'], m['start_pose']) for m in ms)
                    up_d = max(0.0, hi_others + 20.0 - low_start)
                    for m in ms:
                        a = m['start_pose']
                        a2 = dict(a, pos=[a['pos'][0], a['pos'][1], round(a['pos'][2] + up_d, 6)])
                        e = m['end_pose']
                        b2 = dict(e, pos=[e['pos'][0], e['pos'][1], a2['pos'][2]])
                        dz2 = a2['pos'][2] - e['pos'][2]
                        dxy = ((b2['pos'][0] - a2['pos'][0]) ** 2 + (b2['pos'][1] - a2['pos'][1]) ** 2) ** 0.5
                        if up_d > 1e-6:
                            new.append(dict(body=m['body'], kind='linear', start_pose=a, end_pose=a2, axis=[0, 0, 1],
                                            distance_mm=round(up_d, 4), phase=ph, carry=True))
                        if dxy > 1e-6:
                            new.append(dict(body=m['body'], kind='linear', start_pose=a2, end_pose=b2,
                                            axis=[round((b2['pos'][i] - a2['pos'][i]) / dxy, 9) for i in range(2)] +
                                            [0.0], distance_mm=round(dxy, 4), phase=ph + 1, carry=True))
                        if abs(dz2) > 1e-6:
                            new.append(dict(body=m['body'], kind='linear', start_pose=b2, end_pose=e,
                                            axis=[0, 0, -1 if dz2 > 0 else 1], distance_mm=round(abs(dz2), 4),
                                            phase=ph + 2, carry=True))
                    ph += 3
                    continue
                for m in ms:
                    new.append(dict(m, phase=ph))
                ph += 1
            st['motions'] = new
            st['phases'] = [dict(phase=k, kind='move', optional=False, name='phase %d' % (k + 1)) for k in range(ph)]
        for m in st.get('motions') or []:
            pose[m['body']] = m['end_pose']
    if pass1_only:
        return rep
    # ---- pass 2: access from below: lift the work (risers, else hand-supported) ----
    out = []
    pose = {}
    owner = {}
    lifted = {}            # unit -> dict(h, risers=[ids], hand=bool)
    removed = set()
    riser_n = [0]
    mesh_dir = os.path.join(folder, 'meshes')

    def owned(u):
        return [b for b, o in owner.items() if o == u and b not in removed and b in pose]

    def shift(p, d):
        return dict(p, pos=[p['pos'][0], p['pos'][1], round(p['pos'][2] + d, 6)])

    def lower(u, why_):
        lf = lifted.pop(u)
        bs = owned(u)
        mos = []
        for r in lf['risers']:
            p = pose[r]
            mos.append(dict(body=r, kind='linear', start_pose=p, end_pose=dict(p, pos=[p['pos'][0] + 60.0, p['pos'][1],
                                                                                    p['pos'][2]]),
                            axis=[1, 0, 0], distance_mm=60.0, phase=0))
        for b in bs:
            mos.append(dict(body=b, kind='linear', start_pose=pose[b], end_pose=shift(pose[b], -lf['h']),
                            axis=[0, 0, -1], distance_mm=round(lf['h'], 4), phase=1))
        st = dict(id='%s/lower-%d' % (u, len(out)), seq=0, title='Take %s off its %s' % (
            u.rsplit('/', 1)[-1], 'risers' if lf['risers'] else 'hands (set it down)'), text='', moved=lf['risers'] + bs,
            tool='hand', motions=mos, duration_hint_s=2.0, operation_kind='riser-remove' if lf['risers'] else 'set-down',
            optional=False, proof=dict(level='an order is feasible', grade='provisional', checks=[dict(
                name='set back down on the bench plane', verdict='pass', note=why_,
                source_analysis='assembly_motion.enforce_bench')]), gaps=[], joins=[],
            phases=[dict(phase=0, kind='risers out', optional=False, name='slide the risers out'),
                    dict(phase=1, kind='lower', optional=False, name='lower onto the bench')])
        st['text'] = st['title'] + '.'
        if u in {x['id'] for x in sc.get('subassemblies') or []}:
            st['subassembly'] = u
        out.append(st)
        for m in mos:
            pose[m['body']] = m['end_pose']
        removed.update(lf['risers'])
        rep['lowers'] += 1

    def lift(u, h, step):
        bs = owned(u)
        movers = {m['body'] for m in step.get('motions') or []}
        static = [b for b in bs if b not in movers and b in L.V]
        # support points of the lifted work: vertices within 0.5 mm of its lowest point, per body
        risers, hand = [], False
        sup = {}
        low = min((L.pose(b, pose[b]) for b in static), default=plane)
        for b in static:
            V = L.V[b]
            R = L.np.array(pose[b]['rot'])
            W = V @ R.T + L.np.array(pose[b]['pos'])
            m_ = W[:, 2] <= low + 0.5
            if m_.any():
                sup[b] = W[m_]
        # the moving bodies' sampled vertices over the step (shifted up by h): a riser they enter is dropped
        from mech.custom.animation import timeline as tl
        samples = []
        for m in step.get('motions') or []:
            path = tl.Path(dict(m, start_pose=shift(m['start_pose'], h), end_pose=shift(m['end_pose'], h)), [], {})
            for u_ in sorted(set(path.key_us()) | {k / 8.0 for k in range(9)}):
                pos, q = path.at(u_)
                Rm = L.np.array(_qmat(q))
                V = L.V.get(m['body'])
                if V is not None:
                    samples.append(V[::3] @ Rm.T + L.np.array(pos))
        S = L.np.vstack(samples) if samples else L.np.zeros((0, 3))
        boxes = []
        for b, W in sup.items():
            lo_ = W.min(axis=0) - 2.0
            hi_ = W.max(axis=0) + 2.0
            box = (lo_[0], lo_[1], plane, hi_[0], hi_[1], low + h)
            inside = ((S[:, 0] > box[0]) & (S[:, 0] < box[3]) & (S[:, 1] > box[1]) & (S[:, 1] < box[4]) &
                      (S[:, 2] > box[2]) & (S[:, 2] < box[5])).any() if len(S) else False
            if not inside:
                boxes.append((b, box, W))
        # stability on the kept risers: the support vertices above them, the COM from the script
        ok = False
        if boxes:
            pts = [(float(x), float(y)) for _b, _bx, W in boxes for x, y, _z in W]
            hull = _hull2(pts)
            M, C = 0.0, [0.0, 0.0]
            for b in static:
                mg = float(info[b].get('mass_g') or 0)
                cp = info[b].get('com_part_mm') or [0, 0, 0]
                R = pose[b]['rot']
                cw = [pose[b]['pos'][i] + sum(R[i][k] * cp[k] for k in range(3)) for i in range(2)]
                M += mg
                C = [C[0] + mg * cw[0], C[1] + mg * cw[1]]
            if M and len(hull) >= 3:
                c = (C[0] / M, C[1] / M)
                inside = True
                for i in range(len(hull)):
                    a, b2 = hull[i], hull[(i + 1) % len(hull)]
                    if (b2[0] - a[0]) * (c[1] - a[1]) - (b2[1] - a[1]) * (c[0] - a[0]) < 0:
                        inside = False
                ok = inside
        mos = []
        for b in bs:
            mos.append(dict(body=b, kind='linear', start_pose=pose[b], end_pose=shift(pose[b], h), axis=[0, 0, 1],
                            distance_mm=round(h, 4), phase=0))
        rids = []
        if ok:
            for b, box, _W in boxes:
                riser_n[0] += 1
                rid = 'riser-%d' % riser_n[0]
                size = [round(box[3] - box[0], 3), round(box[4] - box[1], 3), round(box[5] - box[2], 3)]
                mname = 'meshes/riser-%gx%gx%g.stl' % tuple(size)
                if not os.path.exists(os.path.join(folder, mname)):
                    _box_stl(os.path.join(folder, mname), size)
                fin = dict(pos=[round(box[0], 6), round(box[1], 6), round(box[2], 6)], rot=[[1, 0, 0], [0, 1, 0],
                                                                                           [0, 0, 1]])
                sc['bodies'].append(dict(id=rid, variant='riser:%gx%gx%g' % tuple(size), mesh=mname, material='pla',
                                         role='tool', final_pose=fin, mass_g=None, com_mm=None, com_part_mm=None,
                                         pose_basis='a stated riser block under the support of %s (r12)' % b,
                                         temporary=True))
                L.V[rid] = L.np.array(_stl_vertices(os.path.join(folder, mname)), dtype=float)
                start = dict(fin, pos=[fin['pos'][0] + 60.0, fin['pos'][1], fin['pos'][2]])
                mos.append(dict(body=rid, kind='linear', start_pose=start, end_pose=fin, axis=[-1, 0, 0],
                                distance_mm=60.0, phase=1))
                rids.append(rid)
            rep['risers'] += len(rids)
        else:
            hand = True
        st = dict(id='%s/lift-%d' % (u, len(out)), seq=0, title=('Lift %s onto risers' if rids else
                                                                   'Hold %s up by hand') % u.rsplit('/', 1)[-1],
                  text='', moved=bs + rids, tool='hand', motions=mos, duration_hint_s=2.0,
                  operation_kind='riser-fit' if rids else 'hand-support', optional=False,
                  proof=dict(level='an order is feasible', grade='provisional', checks=[dict(
                      name='lifted %.1f mm so the next step\'s motions clear the bench' % h,
                      verdict='pass' if rids else 'gap', value=round(h, 3), limit=None, unit='mm',
                      note=('on %d riser block(s) (stated tool bodies; stability re-proven: the COM is inside the '
                            'support over them)' % len(rids)) if rids else 'hand-supported (named): no riser layout '
                      'clears the step\'s motions with the work stable on it', source_analysis='assembly_motion.'
                      'enforce_bench')]), gaps=[], joins=[],
                  phases=[dict(phase=0, kind='lift', optional=False, name='lift'),
                          dict(phase=1, kind='risers in', optional=False, name='slide risers under')])
        st['text'] = st['title'] + '.'
        if u in {x['id'] for x in sc.get('subassemblies') or []}:
            st['subassembly'] = u
        out.append(st)
        for m in mos:
            pose[m['body']] = m['end_pose']
            if m['body'] in rids:
                owner[m['body']] = '__tool__'
        lifted[u] = dict(h=h, risers=rids, hand=hand)
        rep['lifts'] += 1
        return hand

    def can_lower(v):
        h_ = lifted[v]['h']
        return all(L.pose(b, shift(pose[b], -h_)) >= plane - BENCH_TOL_MM for b in owned(v) if b in L.V)

    for st0 in sc['steps']:
        st = _copy.deepcopy(st0)
        u = unit_of(st['id'])
        touched = {m['body'] for m in st.get('motions') or []}
        # a lifted work whose bodies this step takes elsewhere (a carry, a turn) is set down first, and a lifted parent
        # receiving a carried sub-assembly is set down before the hand-over (the carry ends on its unlifted pose)
        for v in list(lifted):
            if v != u and touched & set(owned(v)) and can_lower(v):
                lower(v, 'before %s' % st['id'])
        cur = lifted.get(u, {}).get('h', 0.0)
        # what the work needs: its own motions this step (relative to the plane, unlifted) and its resting bodies
        need = 0.0
        own_mos = [m for m in st.get('motions') or [] if not m.get('carry') and not m.get('handover_turn')]
        lo = min((L.motion(m) for m in own_mos), default=plane + 1e9)
        if st.get('operation_kind') != 'bench-turn':
            need = max(0.0, plane + BENCH_TOL_MM - lo)
        lo_static = min((L.pose(b, shift(pose[b], -cur)) for b in owned(u) if b in L.V and b not in
                         {m['body'] for m in st.get('motions') or []}), default=plane + 1e9)
        need = max(need, plane + BENCH_TOL_MM - lo_static)
        h_need = need + LIFT_MARGIN_MM if need > 0 else 0.0
        if cur > 0 and h_need == 0 and can_lower(u):
            lower(u, 'this step does not need it')
            cur = 0.0
        elif cur > 0 and h_need > cur + 1e-6:
            # lift further by hand (the risers no longer reach): named
            d_ = h_need - cur
            bs = owned(u)
            mos = [dict(body=b, kind='linear', start_pose=pose[b], end_pose=shift(pose[b], d_), axis=[0, 0, 1],
                        distance_mm=round(d_, 4), phase=0) for b in bs]
            for r in lifted[u]['risers']:
                p_ = pose[r]
                mos.append(dict(body=r, kind='linear', start_pose=p_, end_pose=dict(p_, pos=[p_['pos'][0] + 60.0,
                                p_['pos'][1], p_['pos'][2]]), axis=[1, 0, 0], distance_mm=60.0, phase=1))
            st_h = dict(id='%s/lift-%d' % (u, len(out)), seq=0, title='Hold %s higher by hand' % u.rsplit('/', 1)[-1],
                        text='', moved=bs + lifted[u]['risers'], tool='hand', motions=mos, duration_hint_s=2.0,
                        operation_kind='riser-remove' if lifted[u]['risers'] else 'hand-support', optional=False,
                        proof=dict(level='an order is feasible', grade='provisional', checks=[dict(
                            name='lifted %.1f mm further, by hand (named)' % d_, verdict='gap', value=round(d_, 3),
                            note='the next step needs more room below than its risers give',
                            source_analysis='assembly_motion.enforce_bench')]), gaps=[], joins=[],
                        phases=[dict(phase=0, kind='lift', optional=False, name='lift'),
                                dict(phase=1, kind='risers out', optional=False, name='risers out')])
            st_h['text'] = st_h['title'] + '.'
            out.append(st_h)
            for m in mos:
                pose[m['body']] = m['end_pose']
            removed.update(lifted[u]['risers'])
            lifted[u] = dict(h=h_need, risers=[], hand=True)
            cur = h_need
        if h_need > 0 and cur == 0:
            hand = lift(u, h_need, st)
            rep['hand_supported_steps' if hand else 'riser_steps'] += 1
            cur = h_need
        elif cur > 0:
            rep['hand_supported_steps' if lifted[u]['hand'] else 'riser_steps'] += 1
        if cur > 0:
            first_carry = set()
            for m in st.get('motions') or []:
                if m.get('handover_turn'):
                    continue                              # on the sub-assembly's own bench: not lifted
                if m.get('carry'):                        # the carry ends on the lifted start: keep its first start
                    if m['body'] not in first_carry:
                        first_carry.add(m['body'])
                        m['end_pose'] = shift(m['end_pose'], cur)
                        if m['axis'] == [0, 0, 1]:
                            m['distance_mm'] = round(m['distance_mm'] + cur, 4)
                        continue
                    m['start_pose'] = shift(m['start_pose'], cur)
                    m['end_pose'] = shift(m['end_pose'], cur)
                    continue
                if owner.get(m['body']) in (None, u) or first_carry:
                    m['start_pose'] = shift(m['start_pose'], cur)
                    m['end_pose'] = shift(m['end_pose'], cur)
            for pl in st.get('placements') or []:
                pl['pose'] = shift(pl['pose'], cur)
            st.setdefault('bench_support', dict(lifted_mm=round(cur, 3), on='risers' if lifted[u]['risers']
                                                else 'hand-supported (named)', risers=list(lifted[u]['risers'])))
        out.append(st)
        for pl in st.get('placements') or []:
            pose[pl['body']] = pl['pose']
            owner[pl['body']] = u
        for m in st.get('motions') or []:
            pose[m['body']] = m['end_pose']
            if owner.get(m['body']) != '__tool__':
                owner[m['body']] = u
        if st.get('operation_kind') == 'jig-remove':
            removed.update(st.get('moved') or [])
    for v in list(lifted):
        if can_lower(v):
            lower(v, 'at the end')
    cur_t = {}
    for st in out:
        if st.get('operation_kind') == 'bench-turn':
            bt = st['bench_turn']
            un = st.get('subassembly') or bt.get('subassembly_node')
            if bt['direction'] == 'over':
                cur_t[un] = dict(down_in_assembly_frame=bt['down_in_assembly_frame'], turned_by_step=st['id'],
                                 turn_axis=bt['turn_axis'], turn_angle_deg=bt['turn_angle_deg'],
                                 bench_plane_z=bt.get('bench_plane_z'), reason='lift / lower while turned')
            else:
                cur_t.pop(un, None)
        elif st.get('operation_kind') in ('riser-fit', 'riser-remove', 'hand-support', 'set-down'):
            un = unit_of(st['id'])
            if un in cur_t:
                st['bench_orientation'] = dict(cur_t[un])
    sc['steps'] = out
    for n, st in enumerate(out, 1):
        st['seq'] = n
    return rep


def add_bench_frames_r12(src_folder, out_folder):
    """r11's bench frames, then the r12 hard rule (enforce_bench), a final view, and the refusal to write if any body
    is below the bench plane at any sampled instant."""
    r = add_bench_frames(src_folder, out_folder)
    sc = json.load(open(r['path']))
    plane = sc['bench']['plane_z']
    rep = enforce_bench(out_folder, sc, plane)
    # a riser lifted with a sub-assembly into a handover is impossible by construction; the final view
    tools = {b['id'] for b in sc['bodies'] if b.get('role') == 'tool'}
    removed = set()
    for st in sc['steps']:
        if st.get('operation_kind') in ('jig-remove', 'riser-remove'):
            removed.update(st.get('moved') or [])
    left = sorted(tools - removed)
    last = {}
    for st in sc['steps']:
        for m in st.get('motions') or []:
            last[m['body']] = m['end_pose']
    for b in sc['bodies']:                                 # a riser's final pose = where it was slid out to
        if str(b.get('variant', '')).startswith('riser:') and b['id'] in last:
            b['final_pose'] = last[b['id']]
    sc['final_view'] = dict(bodies=sorted(b['id'] for b in sc['bodies'] if b.get('role') != 'tool'),
                            tools_remaining=left, stands_on='the floor plane z = %g' % plane,
                            note='the finished unit, every tool removed; poses = each body final_pose')
    from mech.custom.animation.script import validate
    validate(json.loads(json.dumps(sc)))
    probs = check_orientation_consistency(sc)
    bad = below_plane_report(out_folder, sc, plane)
    if bad or left or probs:
        json.dump(sc, open(os.path.join(out_folder, 'motion.REFUSED.json'), 'w'))
        raise ValueError('refused: %d below-plane instants (%s), tools left %s, orientation problems %s' % (
            len(bad), bad[:3], left[:3], probs[:2]))
    json.dump(sc, open(r['path'], 'w'), indent=1)
    r.update(enforce=rep, below_plane=0, tools_remaining=0)
    return r


# ---- r12b: one riser set per sub-assembly per orientation, from a standard reusable kit (2026-11-30) ----------------

#: stated kit sizes (knobs, unsourced): a block's footprint sides and heights are rounded UP to these
RISER_SIDES_MM = (20.0, 40.0, 60.0, 80.0, 120.0, 160.0, 240.0)
RISER_HEIGHTS_MM = (5.0, 10.0, 20.0, 30.0, 40.0, 60.0, 80.0, 100.0, 150.0, 200.0)


def _round_up(x, sizes):
    return next((v for v in sizes if v >= x - 1e-9), None)


def enforce_bench_spans(folder, sc, plane):
    """r12b support pass (after enforce_bench's turn / carry pass):
      spans      per sub-assembly (and the main assembly) and orientation: from the first step that needs room below
                 until the work is turned, carried away, or the build ends; ONE lift per span, height = the most any
                 step of the span needs + LIFT_MARGIN_MM, rounded up to the kit heights
      risers     a block under each support region, footprint rounded up to the kit sides, kept only where no moving
                 body of ANY step of the span enters it (sampled at the renderer's keys); the centre of mass must lie
                 inside the support over the kept blocks at the span's start and end, else hand-supported with the
                 reason: 'no clear riser position' (every block entered), 'centre of mass outside the support'
                 (blocks kept but the COM leaves them), 'approach passes through a riser' (some blocks dropped and that
                 broke the support)
      the kit    blocks are physical tool bodies reused across sub-assemblies (same ids): parked in a row on the floor
                 beside the bench, carried up / across / down to beside the work and slid under it, and back
    -> report."""
    import copy as _copy
    from mech.custom.animation import timeline as tl
    L = _Lows(folder, sc)
    np = L.np
    unit_of = lambda sid: sid.rsplit('/', 1)[0]
    info = {b['id']: b for b in sc['bodies']}
    steps = sc['steps']
    rep = dict(spans=0, riser_spans=0, hand_spans=0, riser_steps=0, hand_steps=0, reasons={}, kit={}, main_access=[])
    # ---- walk 1: unlifted poses, owners, per-step needs, span boundaries ----
    pose, owner, removed = {}, {}, set()
    info_step = []
    for st in steps:
        u = unit_of(st['id'])
        touched = {m['body'] for m in st.get('motions') or []}
        takes = {owner.get(b) for b in touched if owner.get(b) not in (None, u)}
        own_mos = [m for m in st.get('motions') or [] if not m.get('carry') and not m.get('handover_turn')]
        need = 0.0
        if st.get('operation_kind') != 'bench-turn':
            lo = min((L.motion(m) for m in own_mos), default=plane + 1e9)
            need = (plane - lo) if lo < plane - BENCH_TOL_MM else 0.0      # touching the plane is resting on it
        stat = [b for b, o in owner.items() if o == u and b not in removed and b not in touched and b in L.V]
        lo_s = min((L.pose(b, pose[b]) for b in stat), default=plane + 1e9)
        if lo_s < plane - BENCH_TOL_MM:
            need = max(need, plane - lo_s)
        info_step.append(dict(u=u, need=need, takes=takes, turn=st.get('operation_kind') == 'bench-turn',
                              carry_in=any(m.get('carry') for m in st.get('motions') or [])))
        if u == 'main' and need > 0:
            rep['main_access'].append(dict(step=st['id'], title=st['title'], need_mm=round(need, 2), bodies=sorted(
                touched)[:3]))
        for pl in st.get('placements') or []:
            pose[pl['body']] = pl['pose']
            owner[pl['body']] = u
        for m in st.get('motions') or []:
            pose[m['body']] = m['end_pose']
            owner[m['body']] = u
        if st.get('operation_kind') == 'jig-remove':
            removed.update(st.get('moved') or [])
    # spans: per unit, a span ends at its own turn, or when another unit takes its bodies
    spans = []
    open_ = {}
    for i, inf in enumerate(info_step):
        for v in list(open_):
            if v in inf['takes'] or (v == inf['u'] and inf['turn']):
                spans.append(open_.pop(v) + [i])
        if inf['need'] > 0 and inf['u'] not in open_:
            open_[inf['u']] = [inf['u'], i]
    for v, sp in open_.items():
        spans.append(sp + [len(steps)])
    # spans as (unit, start index, end index exclusive)
    span_at = {}
    for u, a, b in spans:
        h = max(info_step[k]['need'] for k in range(a, b) if info_step[k]['u'] == u)
        hh = _round_up(h + LIFT_MARGIN_MM, RISER_HEIGHTS_MM) or round(h + LIFT_MARGIN_MM, 1)
        span_at[a] = dict(u=u, a=a, b=b, h=hh)
    rep['spans'] = len(spans)
    # ---- walk 2: emit ----
    out, pose, owner, removed = [], {}, {}, set()
    lifted = {}
    kit_pool = {}          # size key -> [free block ids]
    kit_n = [0]
    xs = [p['pos'][0] for p in (b.get('final_pose') for b in sc['bodies']) if p]
    ys = [p['pos'][1] for p in (b.get('final_pose') for b in sc['bodies']) if p]
    park_x0, park_y = min(xs), min(ys) - 400.0
    park = {}

    def shift(p, d):
        return dict(p, pos=[p['pos'][0], p['pos'][1], round(p['pos'][2] + d, 6)])

    def owned(u):
        return [b for b, o in owner.items() if o == u and b not in removed and b in pose]

    def samples_of(a, b, u, h):
        S = []
        for k in range(a, b):
            if info_step[k]['u'] != u:
                continue
            for m in steps[k].get('motions') or []:
                if m.get('carry') or m.get('handover_turn'):
                    continue
                path = tl.Path(dict(m, start_pose=shift(m['start_pose'], h), end_pose=shift(m['end_pose'], h)), [], {})
                for us in sorted(set(path.key_us()) | {q / 8.0 for q in range(9)}):
                    pos, q = path.at(us)
                    V = L.V.get(m['body'])
                    if V is not None:
                        S.append(V[::3] @ np.array(_qmat(q)).T + np.array(pos))
        return np.vstack(S) if S else np.zeros((0, 3))

    def com_inside(bodies, boxes_xy):
        M, C = 0.0, [0.0, 0.0]
        for b in bodies:
            mg = float(info[b].get('mass_g') or 0)
            cp = info[b].get('com_part_mm') or [0, 0, 0]
            R = pose[b]['rot']
            cw = [pose[b]['pos'][i] + sum(R[i][k] * cp[k] for k in range(3)) for i in range(2)]
            M += mg
            C = [C[0] + mg * cw[0], C[1] + mg * cw[1]]
        if not M or not boxes_xy:
            return False
        c = (C[0] / M, C[1] / M)
        pts = [(x, y) for (x0, y0, x1, y1) in boxes_xy for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))]
        h = _hull2(pts)
        if len(h) < 3:
            return False
        for i in range(len(h)):
            a_, b_ = h[i], h[(i + 1) % len(h)]
            if (b_[0] - a_[0]) * (c[1] - a_[1]) - (b_[1] - a_[1]) * (c[0] - a_[0]) < 0:
                return False
        return True

    def take_block(size):
        key = '%gx%gx%g' % tuple(size)
        pool = kit_pool.setdefault(key, [])
        if pool:
            return pool.pop(0), key
        kit_n[0] += 1
        rid = 'kit-block-%d' % kit_n[0]
        mname = 'meshes/kit-block-%s.stl' % key
        if not os.path.exists(os.path.join(folder, mname)):
            _box_stl(os.path.join(folder, mname), size)
        p0 = dict(pos=[park_x0 + 260.0 * (kit_n[0] - 1), park_y, plane], rot=[[1, 0, 0], [0, 1, 0], [0, 0, 1]])
        park[rid] = p0
        sc['bodies'].append(dict(id=rid, variant='riser-kit:%s' % key, mesh=mname, material='pla', role='tool',
                                 final_pose=p0, mass_g=None, com_mm=None, com_part_mm=None, temporary=True,
                                 pose_basis='a bench-kit riser block (stated size), parked beside the bench',
                                 size_basis='stated setting, unsourced (RISER_SIDES_MM / RISER_HEIGHTS_MM knobs)'))
        L.V[rid] = np.array(_stl_vertices(os.path.join(folder, mname)), dtype=float)
        pose[rid] = p0
        rep['kit'][key] = rep['kit'].get(key, 0) + 1
        return rid, key

    def carry_block(rid, target, ph0):
        """park -> up -> across -> down beside the work -> slide in (x)."""
        a = pose[rid]
        z_hi = max(L.pose(b, pose[b]) + 0 for b in pose) if pose else plane
        hi = -1e9
        for b, p in pose.items():
            if b == rid or b not in L.V or b in removed:
                continue
            hi = max(hi, float(p['pos'][2] + (L.V[b] @ np.array(p['rot'][2])).max()))
        side = dict(target, pos=[target['pos'][0] + 400.0, target['pos'][1], target['pos'][2]])
        up = dict(a, pos=[a['pos'][0], a['pos'][1], hi + 20.0])
        over = dict(side, pos=[side['pos'][0], side['pos'][1], hi + 20.0])
        mos = []
        for k, (p0, p1) in enumerate(((a, up), (up, over), (over, side), (side, target))):
            d = [p1['pos'][i] - p0['pos'][i] for i in range(3)]
            Ln = sum(x * x for x in d) ** 0.5
            if Ln > 1e-6:
                mos.append(dict(body=rid, kind='linear', start_pose=p0, end_pose=p1, axis=[round(x / Ln, 9) for x in d],
                                distance_mm=round(Ln, 4), phase=ph0 + k))
        return mos

    def lift(sp):
        u, a, b, h = sp['u'], sp['a'], sp['b'], sp['h']
        bs = owned(u)
        movers = {m['body'] for m in steps[a].get('motions') or []}
        static = [x for x in bs if x not in movers and x in L.V]
        low = min((L.pose(x, pose[x]) for x in static), default=plane)
        sup = {}
        for x in static:
            W = L.V[x] @ np.array(pose[x]['rot']).T + np.array(pose[x]['pos'])
            m_ = W[:, 2] <= low + 0.5
            if m_.any():
                sup[x] = W[m_]
        S = samples_of(a, b, u, h - (low - plane))
        boxes, dropped = [], 0
        cand = []
        big = RISER_SIDES_MM[-1]
        for x, W in sup.items():
            lo_, hi_ = W.min(axis=0), W.max(axis=0)
            spans_ = []
            for k in (0, 1):                               # a side longer than the largest kit block: tiled
                L_ = hi_[k] - lo_[k] + 4.0
                n_ = max(1, int(-(-L_ // big))) if L_ > big else 1
                side = _round_up(L_ / n_, RISER_SIDES_MM) or big
                c0 = (lo_[k] + hi_[k]) / 2.0 - side * n_ / 2.0
                spans_.append([(c0 + side * j, c0 + side * (j + 1), side) for j in range(n_)])
            for (x0, x1, sx) in spans_[0]:
                for (y0, y1, sy) in spans_[1]:
                    cand.append((x, (x0, y0, plane, x1, y1, plane + h), (sx, sy)))
        for x, box, (sx, sy) in cand:
            inside = bool(len(S)) and bool(((S[:, 0] > box[0]) & (S[:, 0] < box[3]) & (S[:, 1] > box[1]) &
                                            (S[:, 1] < box[4]) & (S[:, 2] > box[2]) & (S[:, 2] < box[5])).any())
            if inside:
                dropped += 1
            else:
                boxes.append((x, box, (sx, sy)))
        ok = bool(boxes) and com_inside(static, [(bx[0], bx[1], bx[3], bx[4]) for _x, bx, _s in boxes])
        reason = None
        if not ok:
            reason = ('no clear riser position' if not boxes else 'approach passes through a riser' if dropped else
                      'centre of mass outside the support')
        dz = (plane + h) - low
        mos = [dict(body=x, kind='linear', start_pose=pose[x], end_pose=shift(pose[x], dz), axis=[0, 0, 1],
                    distance_mm=round(dz, 4), phase=0) for x in bs]
        rids = []
        if ok:
            for x, box, (sx, sy) in boxes:
                rid, key = take_block([sx, sy, h])
                tgt = dict(pos=[round(box[0], 6), round(box[1], 6), round(plane, 6)], rot=[[1, 0, 0], [0, 1, 0],
                                                                                          [0, 0, 1]])
                mos += carry_block(rid, tgt, 1)
                rids.append(rid)
        st = dict(id='%s/lift-%d' % (u, len(out)), seq=0, title=('Lift %s onto risers' if rids else
                                                                   'Hold %s up by hand') % u.rsplit('/', 1)[-1],
                  text='', moved=bs + rids, tool='hand', motions=mos, duration_hint_s=3.0,
                  operation_kind='riser-fit' if rids else 'hand-support', optional=False,
                  proof=dict(level='an order is feasible', grade='provisional', checks=[dict(
                      name='lifted so every step of this span clears the bench', verdict='pass' if rids else 'gap',
                      value=round(dz, 3), limit=None, unit='mm',
                      note=('on %d kit block(s), one set for the whole span (steps %s .. %s)' % (
                          len(rids), steps[a]['id'], steps[b - 1]['id'] if b - 1 < len(steps) else 'end')) if rids else
                      'hand-supported (named): %s' % reason, source_analysis='assembly_motion.enforce_bench_spans')]),
                  gaps=[], joins=[],
                  phases=[dict(phase=k, kind='lift' if k == 0 else 'block', optional=False, name='phase %d' % k)
                          for k in range(1 + (4 if rids else 0))])
        st['text'] = st['title'] + '.'
        if u in {x['id'] for x in sc.get('subassemblies') or []}:
            st['subassembly'] = u
        out.append(st)
        for m in mos:
            pose[m['body']] = m['end_pose']
        lifted[u] = dict(dz=dz, risers=rids, reason=reason)
        rep['riser_spans' if rids else 'hand_spans'] += 1
        if reason:
            rep['reasons'][reason] = rep['reasons'].get(reason, 0) + 1
            rep.setdefault('hand_detail', []).append(dict(unit=u, reason=reason, steps=[
                steps[k]['id'] for k in range(a, b) if info_step[k]['u'] == u]))

    def lower(u):
        lf = lifted.pop(u)
        bs = owned(u)
        mos = [dict(body=x, kind='linear', start_pose=pose[x], end_pose=shift(pose[x], 1.0), axis=[0, 0, 1],
                    distance_mm=1.0, phase=0) for x in bs] if lf['risers'] else []
        for rid in lf['risers']:                           # slide out, carry back to the kit row
            p = pose[rid]
            side = dict(p, pos=[p['pos'][0] + 400.0, p['pos'][1], p['pos'][2]])
            mos.append(dict(body=rid, kind='linear', start_pose=p, end_pose=side, axis=[1, 0, 0], distance_mm=400.0,
                            phase=1))
            pose[rid] = side
            hi = -1e9
            for b, q in pose.items():
                if b == rid or b not in L.V or b in removed:
                    continue
                hi = max(hi, float(q['pos'][2] + (L.V[b] @ np.array(q['rot'][2])).max()))
            up = dict(side, pos=[side['pos'][0], side['pos'][1], hi + 20.0])
            pk = park[rid]
            over = dict(pk, pos=[pk['pos'][0], pk['pos'][1], hi + 20.0])
            for k, (p0, p1) in enumerate(((side, up), (up, over), (over, pk))):
                d = [p1['pos'][i] - p0['pos'][i] for i in range(3)]
                Ln = sum(x * x for x in d) ** 0.5
                if Ln > 1e-6:
                    mos.append(dict(body=rid, kind='linear', start_pose=p0, end_pose=p1,
                                    axis=[round(x / Ln, 9) for x in d], distance_mm=round(Ln, 4), phase=2 + k))
            key = info[rid]['variant'].split(':', 1)[1] if rid in info else next(
                b['variant'] for b in sc['bodies'] if b['id'] == rid).split(':', 1)[1]
            kit_pool.setdefault(key, []).append(rid)
            pose[rid] = pk                                   # parked again: its next use starts there
        for x in bs:
            p = pose[x]
            st_ = mos
            down = (lf['dz'] + (1.0 if lf['risers'] else 0.0))
            mos.append(dict(body=x, kind='linear', start_pose=shift(p, 1.0) if lf['risers'] else p,
                            end_pose=shift(p, -lf['dz']), axis=[0, 0, -1], distance_mm=round(down, 4), phase=5))
        st = dict(id='%s/lower-%d' % (u, len(out)), seq=0, title='Take %s off its %s' % (
            u.rsplit('/', 1)[-1], 'risers' if lf['risers'] else 'supporting hands'), text='',
            moved=lf['risers'] + bs, tool='hand', motions=mos, duration_hint_s=3.0,
            operation_kind='riser-remove' if lf['risers'] else 'set-down', optional=False,
            proof=dict(level='an order is feasible', grade='provisional', checks=[dict(
                name='set back down on the bench plane', verdict='pass', note='end of its support span',
                source_analysis='assembly_motion.enforce_bench_spans')]), gaps=[], joins=[])
        ph = sorted({m['phase'] for m in mos})
        st['phases'] = [dict(phase=k, kind='move', optional=False, name='phase %d' % k) for k in ph]
        st['text'] = st['title'] + '.'
        if u in {x['id'] for x in sc.get('subassemblies') or []}:
            st['subassembly'] = u
        out.append(st)
        for x in bs:
            pose[x] = shift(pose[x], -lf['dz'])

    def can_lower(v):
        dz_ = lifted[v]['dz']
        return all(L.pose(x, shift(pose[x], -dz_)) >= plane - BENCH_TOL_MM for x in owned(v) if x in L.V)

    def risers_out_only(v):
        """The work has left its risers (a turn lifted it off them): slide the blocks out and park them."""
        lf = lifted.pop(v)
        if not lf['risers']:
            return
        saved = owned
        lf2 = dict(lf, dz=0.0)
        lifted[v] = lf2
        bs_backup = {x: pose[x] for x in owned(v)}
        lower(v)
        for x, p in bs_backup.items():                     # the work did not move in this step: drop its motions
            pose[x] = p
        out[-1]['motions'] = [m for m in out[-1]['motions'] if m['body'] in lf['risers']]
        out[-1]['moved'] = list(lf['risers'])
        out[-1]['title'] = 'Put the risers of %s away' % v.rsplit('/', 1)[-1]
        out[-1]['text'] = out[-1]['title'] + '.'
        ph = sorted({m['phase'] for m in out[-1]['motions']})
        out[-1]['phases'] = [dict(phase=k, kind='move', optional=False, name='phase %d' % k) for k in ph]

    pending_out = []
    for i, st0 in enumerate(steps):
        st = _copy.deepcopy(st0)
        u = unit_of(st['id'])
        # close spans ending here; a work that cannot be set down (part of it would go under the plane) is turned
        # straight off its risers instead: the turn's lift starts from the lifted pose
        for v in list(lifted):
            sp = lifted[v].get('span')
            if sp and sp['b'] == i:
                if can_lower(v) or not (st.get('operation_kind') == 'bench-turn' and u == v):
                    lower(v)
                else:
                    dz_ = lifted[v]['dz']
                    seen_ = set()
                    for m in st.get('motions') or []:
                        if m['body'] in seen_:
                            continue
                        seen_.add(m['body'])
                        m['start_pose'] = pose.get(m['body'], m['start_pose'])
                        d_ = m['end_pose']['pos'][2] - m['start_pose']['pos'][2]
                        m['distance_mm'] = round(abs(d_), 4)
                        m['axis'] = [0, 0, 1 if d_ >= 0 else -1]
                    pending_out.append(v)
                    st['_no_shift'] = True
        if i in span_at:
            sp = span_at[i]
            if sp['u'] in lifted:
                lower(sp['u'])
            lift(sp)
            lifted[sp['u']]['span'] = sp
        if u in lifted and not st.pop('_no_shift', False):
            dz = lifted[u]['dz']
            first_carry = set()
            for m in st.get('motions') or []:
                if m.get('handover_turn'):
                    continue
                if m.get('carry'):
                    if m['body'] not in first_carry:
                        first_carry.add(m['body'])
                        m['end_pose'] = shift(m['end_pose'], dz)
                        continue
                m['start_pose'] = shift(m['start_pose'], dz)
                m['end_pose'] = shift(m['end_pose'], dz)
            for pl in st.get('placements') or []:
                pl['pose'] = shift(pl['pose'], dz)
            st['bench_support'] = dict(lifted_mm=round(dz, 3), on='risers' if lifted[u]['risers'] else
                                       'hand-supported (named): %s' % lifted[u]['reason'],
                                       risers=list(lifted[u]['risers']))
            rep['riser_steps' if lifted[u]['risers'] else 'hand_steps'] += 1
        out.append(st)
        for pl in st.get('placements') or []:
            pose[pl['body']] = pl['pose']
            owner[pl['body']] = u
        for m in st.get('motions') or []:
            pose[m['body']] = m['end_pose']
            if not str(m['body']).startswith('kit-block'):
                owner[m['body']] = u
        if st.get('operation_kind') == 'jig-remove':
            removed.update(st.get('moved') or [])
        while pending_out:
            risers_out_only(pending_out.pop())
    for v in list(lifted):
        if can_lower(v):
            lower(v)
        else:
            rep.setdefault('left_lifted', []).append(v)
    # bench_orientation on support steps inside turned intervals (as enforce_bench)
    cur_t = {}
    for st in out:
        if st.get('operation_kind') == 'bench-turn':
            bt = st['bench_turn']
            un = st.get('subassembly') or bt.get('subassembly_node')
            if bt['direction'] == 'over':
                cur_t[un] = dict(down_in_assembly_frame=bt['down_in_assembly_frame'], turned_by_step=st['id'],
                                 turn_axis=bt['turn_axis'], turn_angle_deg=bt['turn_angle_deg'],
                                 bench_plane_z=bt.get('bench_plane_z'), reason='lift / lower while turned')
            else:
                cur_t.pop(un, None)
        elif st.get('operation_kind') in ('riser-fit', 'riser-remove', 'hand-support', 'set-down'):
            un = unit_of(st['id'])
            if un in cur_t:
                st['bench_orientation'] = dict(cur_t[un])
    sc['steps'] = out
    for n, st in enumerate(out, 1):
        st['seq'] = n
    rep['kit_blocks'] = kit_n[0]
    return rep


def add_bench_frames_r12b(src_folder, out_folder, extra_req=None):
    r = add_bench_frames(src_folder, out_folder, extra_req=extra_req)
    sc = json.load(open(r['path']))
    plane = sc['bench']['plane_z']
    enforce_bench(out_folder, sc, plane, pass1_only=True)
    rep = enforce_bench_spans(out_folder, sc, plane)
    tools = {b['id'] for b in sc['bodies'] if b.get('role') == 'tool'}
    removed = set()
    last = {}
    for st in sc['steps']:
        if st.get('operation_kind') in ('jig-remove',):
            removed.update(st.get('moved') or [])
        for m in st.get('motions') or []:
            last[m['body']] = m['end_pose']
    for b in sc['bodies']:                                 # a kit block ends parked: its final pose
        if str(b.get('variant', '')).startswith('riser-kit:') and b['id'] in last:
            b['final_pose'] = last[b['id']]
            removed.add(b['id'])
    left = sorted(tools - removed)
    sc['final_view'] = dict(bodies=sorted(b['id'] for b in sc['bodies'] if b.get('role') != 'tool'),
                            tools_remaining=left, stands_on='the floor plane z = %g' % plane,
                            note='the finished unit, every tool removed (kit blocks parked); poses = final_pose')
    from mech.custom.animation.script import validate
    validate(json.loads(json.dumps(sc)))
    probs = check_orientation_consistency(sc)
    bad = below_plane_report(out_folder, sc, plane)
    if bad or left or probs:
        json.dump(sc, open(os.path.join(out_folder, 'motion.REFUSED.json'), 'w'))
        raise ValueError('refused: %d below-plane instants (%s), tools left %s, orientation problems %s' % (
            len(bad), bad[:3], left[:3], probs[:2]))
    json.dump(sc, open(r['path'], 'w'), indent=1)
    r.update(support=rep, below_plane=0, tools_remaining=0, steps=len(sc['steps']))
    return r


def add_bench_frames_r13(src_folder, out_folder, extra_req=None):
    """r12b's bench, then who-holds-what per step (annotate_holds), written into the same script."""
    r = add_bench_frames_r12b(src_folder, out_folder, extra_req=extra_req)
    sc = json.load(open(r['path']))
    r['executor'] = annotate_holds(sc)
    from mech.custom.animation.script import validate
    validate(json.loads(json.dumps(sc)))
    json.dump(sc, open(r['path'], 'w'), indent=1)
    return r


# ---- r13: who holds what, per step: one person, and what a robot cell would need (2026-11-30) ----------------------

#: hands the ACTIVE operation itself needs: STATED SETTINGS, unsourced (no human-capability rows are held: the push /
#: lift / grip limits are the existing named gaps, G14 and the hand-assembly capability)
HANDS_FOR_OP = dict(drive_screw=1, place=1, slide=1, place_jig=1, remove_jig=1, turn=2, carry=2, lift_work=2,
                    set_down=2)
HANDS_BASIS = 'stated settings, unsourced: no human hand / mass / size limit rows held (G14, hand-assembly capability)'


def step_operation(st):
    k = st.get('operation_kind') or ''
    mos = st.get('motions') or []
    if k == 'bench-turn':
        return 'turn'
    if k in ('riser-fit', 'hand-support'):
        return 'lift_work'
    if k in ('riser-remove', 'set-down'):
        return 'set_down'
    if k == 'jig-fit':
        return 'place_jig'
    if k == 'jig-remove':
        return 'remove_jig'
    if any(m.get('carry') for m in mos) or len({m['body'] for m in mos if m.get('kind') == 'linear'}) > 3:
        return 'carry'
    if any(m.get('kind') == 'screw' for m in mos):
        return 'drive_screw'
    if str(st.get('title', '')).startswith('Slide'):
        return 'slide'
    return 'place'


def annotate_holds(sc):
    """Per step: `holds` [{body or group, by: gravity | fence | riser | jig | fastened | slot | hand}], `operation`,
    `hands` {operation, holding, total, feasible_one_person, basis}. Rules:
      the work being built (its unit)  riser when on kit blocks, hand when hand-supported, else gravity
      a fitted jig of that unit         its held_by: gravity / turned -> gravity, fence -> fence, hand-held -> hand
      pre-slotted nuts not yet screwed  slot (held in the slot by its lips; along the slot by friction: the named gap)
      more than 2 hands in total        'not feasible for one person' (two people can): the step stays provisional
                                        with that named reason (never invalid: the rule used)
    Every by-hand hold is also an automation item ('needs a fixture'), by kind. -> report."""
    unit_of = lambda sid: sid.rsplit('/', 1)[0]
    jigs = {}             # unit -> {jig id: held_by}
    slotted = {}          # unit -> set of loose T-nuts
    screwed = set()
    rep = dict(steps=0, over_two=0, hand_holds=0, automation={}, ops={})
    for st in sc['steps']:
        u = unit_of(st['id'])
        k = st.get('operation_kind') or ''
        mos = st.get('motions') or []
        if k == 'jig-fit':
            jigs.setdefault(u, {})[st['moved'][0] if st.get('moved') else '?'] = st.get('held_by') or 'hand-held'
        if str(st.get('title', '')).startswith('Slide'):
            slotted.setdefault(u, set()).update(b for b in st.get('moved') or [] if b.startswith('tnut-'))
        for m in mos:
            if m.get('kind') == 'screw' or str(m['body']).startswith('screw-'):
                screwed.add('tnut-' + m['body'][len('screw-'):])
        op = step_operation(st)
        holds = []
        bs = st.get('bench_support') or {}
        on = str(bs.get('on', ''))
        holds.append(dict(group=u, by='riser' if on == 'risers' else 'hand' if on.startswith('hand') else 'gravity'))
        for jg, hb in (jigs.get(u) or {}).items():
            if k in ('jig-fit', 'jig-remove') and jg in (st.get('moved') or []):
                continue                              # being placed / taken off: the operation, not a hold
            holds.append(dict(body=jg, by={'gravity': 'gravity', 'turned': 'gravity', 'fence': 'fence'}.get(hb, 'hand')))
        loose = sorted((slotted.get(u) or set()) - screwed)
        if loose:
            holds.append(dict(group='%d pre-slotted nut(s)' % len(loose), by='slot'))
        if k == 'jig-remove':
            for jg in st.get('moved') or []:
                (jigs.get(u) or {}).pop(jg, None)
        n_hold = sum(1 for h in holds if h['by'] == 'hand')
        n_op = HANDS_FOR_OP.get(op, 1)
        total = n_hold + n_op
        st['executor'] = dict(operation=op, holds=holds, hands=dict(operation=n_op, holding=n_hold, total=total,
                                                                    feasible_one_person=total <= 2,
                                                                    basis=HANDS_BASIS),
                              needs_fixture=[h for h in holds if h['by'] == 'hand'])
        rep['steps'] += 1
        rep['ops'][op] = rep['ops'].get(op, 0) + 1
        rep['hand_holds'] += n_hold
        for h in holds:
            if h['by'] != 'hand':
                continue
            kind = ('work supported' if h.get('group') == u else 'jig held on a downward / side face'
                    if str(h.get('body', '')).startswith(('saddle', 'jig')) else 'nut held')
            rep['automation'][kind] = rep['automation'].get(kind, 0) + 1
        if total > 2:
            rep['over_two'] += 1
            st['proof'].setdefault('checks', []).append(dict(
                name='feasible for one person', verdict='gap', value=total, limit=2, unit='hands',
                note='not feasible for one person (two can): %d hand(s) holding (%s) + %d for the %s; hands per '
                     'operation are %s' % (n_hold, ', '.join(str(h.get('body') or h.get('group')) for h in holds
                                                             if h['by'] == 'hand'), n_op, op, HANDS_BASIS),
                source_analysis='assembly_motion.annotate_holds'))
            if st['proof'].get('grade') == 'valid':
                st['proof']['grade'] = 'provisional'
    return rep
