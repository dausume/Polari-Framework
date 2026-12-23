"""
@module mech.custom.assembly_steps

asi-0 / asi-0a / asi-2a (EMBEDDED_PLAN_SET_REVIEW_R1 §4 J; ASSEMBLY_INSTRUCTIONS_PLAN §2a): an ordered, HIERARCHICAL
step list for a generated assembly, from its joint graph, by ASSEMBLY-BY-DISASSEMBLY: from the finished state,
repeatedly take away a unit that can leave along a free direction; the reverse is a build order. A unit is a single
part, a RUNG (a frame member with the corner nodes on its ends) or a PLANAR FRAME (the members whose axes lie in one
plane, their nodes, and the panels captured only by them); a multi-part unit that leaves as one becomes a
SUB-ASSEMBLY, planned the same way inside, built first in its own steps and later moved as one rigid body.

Which directions are free is decided by an ORACLE:
  joint oracle (asi-0a, no geometry: `joint_free`)  each valid joint between the unit and the rest gives the unit's
        allowed motions (axis directions only): a cube key in a member slot lets the member leave along its axis away
        from the cube or out through the slot opening (and the cube the opposite); a panel captured in a slot may run
        along the slot or leave through the opening, and never toward a named stop; a screw joint, once its fasteners
        are out, keeps face contact (the head side leaves against the screw axis, the threaded side along it, both
        may slide in the face). The unit's set = the intersection. Grade: "order proposed, paths unverified".
  geometry oracle (asi-2a, assembly_proof.GeometryOracle)  the same candidates, each checked by the exact B-rep
        SWEPT volume against every part still there (the joint oracle only pre-filters: R-5).
Rules kept in both: the base (the assembly's ground part, else the heaviest part) stays to the end; removal downward
(-down) is tried last (a part put in from below means lifting the work); singles before rungs before frames, so
the coarse units are the ones the order really needs; FASTENERS come out first and go back right after the step
that brings their two parts together (fasteners last per join), identical fasteners of one join in one step.

Rows (asi-0, R-1): each unit is a composition RoutingDefinition (per_unit 'assembly', name
'asm-steps:<assembly>/<unit>@<hash 12>'; the hash covers the unit's steps in its own frame and its children's hashes,
so identical sub-assemblies share one hash and one proof), each step a RoutingOperation (kind 'join'; a sub-assembly
move names the child set in join_inputs_json) plus its MechAssemblyOperation (insertion_path_json = the motions,
checks_json = the proof state; camera_json is left to the animation builder). Rows are written with manager= through
part_route._put_row; a re-run with the same inputs updates in place (no duplicates).

AnalysisCall `mech-assembly-steps` (seeded in mech_assembly_steps_seed).
"""
from mech.custom import fastener_choice as _fc
import json
import math
import re

from mech.custom.assembly_geometry import assembly_model, cross, mv, sha, unit
from mech.custom.library_rows import _all, _g

VERSION = 'asm-steps-1'
PROV = 'asi-0'
AXES = [(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)]
LEVEL_UNPROVEN = 'order proposed, paths unverified'
BEAM_FAMILY = 'tslot-extrusion-beam'


def _jl(t, d):
    try:
        return json.loads(t) if t else d
    except (TypeError, ValueError):
        return d


def snap(v):
    """the axis direction nearest to v (tuple), or None when v is not within 1e-6 of an axis."""
    i = max(range(3), key=lambda k: abs(v[k]))
    if abs(abs(v[i]) - 1) > 1e-6 or any(abs(v[k]) > 1e-6 for k in range(3) if k != i):
        return None
    out = [0, 0, 0]
    out[i] = 1 if v[i] > 0 else -1
    return tuple(out)


def neg(d):
    return tuple(-x for x in d)


def perp(d):
    return [a for a in AXES if sum(a[i] * d[i] for i in range(3)) == 0]


# ---- what the parts are -------------------------------------------------------------------------------------------

class Ctx:
    """The model plus what the planner reads from the rows (variants, features), computed once."""

    def __init__(self, manager, model, down=(0, 0, -1)):
        self.m, self.model, self.down = manager, model, tuple(down)
        self.up = neg(self.down)
        self.var = {_g(v, 'name'): v for v in _all(manager, 'MechPartVariant')
                    if _g(v, 'name') in {b['variant'] for b in model['bodies'].values()}}
        self.feat = {}
        self._box = {}
        self.bodies = model['bodies']
        self.fast = {k for k, b in self.bodies.items() if b['role'] == 'fastener'}
        #: temporary tools (locating jigs): never parts of the assembly, its order, mass or final checks
        self.tools = {k for k, b in self.bodies.items() if b['role'] == 'tool'}
        self.jigs_of, self.pin_of, self.saddle_of = {}, {}, {}
        for k in sorted(self.tools):
            if self.bodies[k].get('screw'):                 # a through-hole locating pin: its screw replaces it
                self.pin_of[self.bodies[k]['screw']] = k
            elif self.bodies[k].get('saddle_group'):        # r6: a pin-plate saddle (and its snap hooks)
                self.saddle_of.setdefault(self.bodies[k]['saddle_group'], []).append(k)
            elif self.bodies[k].get('face_out'):            # a bench slot comb: positions the member's nuts
                self.jigs_of.setdefault(self.bodies[k].get('member'), []).append(k)
            else:                                           # anything else is not stepped here (named)
                self.unstepped_tools = getattr(self, 'unstepped_tools', []) + [k]
        #: r8: a solid fastening jig serves the screws listed on it (no pins)
        self.solid_of = {}
        for gid, lst in self.saddle_of.items():
            for k in lst:
                for sc in self.bodies[k].get('screws') or []:
                    self.solid_of[sc] = gid
        self.parts = [k for k in self.bodies if k not in self.fast and k not in self.tools]
        self.joints = [j for j in model['joints'] if j['valid']]
        self.by_body = {}
        for j in self.joints:
            for s in (j['a'], j['b']):
                self.by_body.setdefault(s, []).append(j)
        for j in self.joints:                    # a capture is also a joint to each capture / stop member
            if j['limits'].get('capture'):
                mems = [c['member'] for c in j['limits']['capture']]
                stops = touching(self, j['a'], [b for b in self.parts if b != j['a'] and b not in mems])
                j['capture_members'] = mems
                j['stop_members'] = [s for s in stops if s not in mems]
                for o in set(mems + j['stop_members']):
                    if o != j['b']:
                        self.by_body.setdefault(o, []).append(j)
        self.fixed_parts = set()
        # parts that stand on the floor and carry another part resting on them (feet): support -> supported
        self.supports = {j['limits']['support']: j['limits']['supported'] for j in self.joints
                         if isinstance(j['limits'], dict) and j['limits'].get('rest')}

    def box(self, b):
        """The axis-aligned world box of a body from its ROW dimensions (beams: width x height x L; panels: width x
        height x thickness; cubes: the profile cube; else None). Rotations here are signed permutations."""
        if b in self._box:
            return self._box[b]
        bd = self.bodies[b]
        dims = _jl(_g(self.var.get(bd['variant']), 'dims_json'), {})
        k = self.kind(b)
        if k == 'member':
            lo, hi = [-dims.get('width', 30) / 2, -dims.get('height', 30) / 2, 0], [dims.get('width', 30) / 2,
                                                                                    dims.get('height', 30) / 2, dims['L']]
        elif k == 'panel':
            w, h, t = dims['width_mm'], dims['height_mm'], dims['thickness_mm']
            lo, hi = [-w / 2, -h / 2, 0], [w / 2, h / 2, t]
        elif k == 'node':
            P = float(dims.get('profile_mm', 30))
            lo, hi = [-P / 2] * 3, [P / 2] * 3
        else:
            self._box[b] = None
            return None
        R, p = bd['rot'], bd['pos']
        pts = [[p[r] + sum(R[r][c] * (lo, hi)[(i >> c) & 1][c] for c in range(3)) for r in range(3)] for i in range(8)]
        self._box[b] = ([min(q[r] for q in pts) for r in range(3)], [max(q[r] for q in pts) for r in range(3)])
        return self._box[b]

    def resting(self, gap=1.0):
        """mj-4 / settle finding (2026-12-22): {part: parts it RESTS ON} - its box's lower face lies on the other's
        upper face (within gap, the same 1 mm as touching()) with an overlap in plan. Row boxes only (members, panels,
        nodes); fasteners and feet are left out (feet have their own rule, supports)."""
        if getattr(self, '_resting', None) is not None:
            return self._resting
        ui = max(range(3), key=lambda i: abs(self.up[i]))
        sgn = 1.0 if self.up[ui] > 0 else -1.0
        feet = set(self.supports) | set(self.supports.values())
        bs = [b for b in self.parts if b not in self.fast and b not in feet and self.box(b) is not None]
        out = {}
        for r in bs:
            rb = self.box(r)
            r_low = rb[0][ui] if sgn > 0 else -rb[1][ui]
            for x in bs:
                if x == r:
                    continue
                xb = self.box(x)
                x_top = xb[1][ui] if sgn > 0 else -xb[0][ui]
                over = all(xb[0][k] < rb[1][k] - 1e-6 and rb[0][k] < xb[1][k] - 1e-6 for k in range(3) if k != ui)
                if over and abs(r_low - x_top) <= gap and self.centre(r)[ui] * sgn > self.centre(x)[ui] * sgn:
                    out.setdefault(r, set()).add(x)
        self._resting = out
        return out

    def feature(self, name):
        if name not in self.feat:
            self.feat[name] = next((f for f in _all(self.m, 'MechFeature') if _g(f, 'name') == name), None)
        return self.feat[name]

    def family(self, b):
        return _g(self.var.get(self.bodies[b]['variant']), 'family_ref') or ''

    def is_beam(self, b):
        return self.family(b) == BEAM_FAMILY

    def axis(self, b):
        R = self.bodies[b]['rot']
        return [R[i][2] for i in range(3)]

    def length(self, b):
        return float(_g(self.var.get(self.bodies[b]['variant']), 'length_mm') or 0.0)

    def centre(self, b):
        bd = self.bodies[b]
        if self.is_beam(b):
            return [bd['pos'][i] + self.axis(b)[i] * self.length(b) / 2 for i in range(3)]
        dims = _jl(_g(self.var.get(bd['variant']), 'dims_json'), {})
        t = float(dims.get('thickness_mm', 0.0) or 0.0)
        return [bd['pos'][i] + bd['rot'][i][2] * t / 2 for i in range(3)]

    def mass(self, b):
        return float(_g(self.var.get(self.bodies[b]['variant']), 'mass_g') or 0.0)

    def kind(self, b):
        if b in self.fast:
            return 'fastener'
        if self.is_beam(b):
            return 'member'
        f = self.family(b)
        if 'corner-cube' in f:
            return 'node'
        if f == 'panel':
            return 'panel'
        return 'part'

    def joined_to(self, b):
        out = set()
        for j in self.by_body.get(b, []):
            if j.get('capture_members') is not None and b != j['a']:
                out.add(j['a'])                  # a capture links the panel to each member, not members together
                continue
            for o in [j['a'], j['b']] + j.get('capture_members', []) + j.get('stop_members', []):
                if o != b and o not in self.fast:
                    out.add(o)
        return out


# ---- the joint oracle -----------------------------------------------------------------------------------------------

def _joint_allowed(ctx, j, me, rest=None):
    """Allowed motion directions (set of axis tuples) of body `me` against the other side of joint j, its fasteners
    already out. None = no restriction from this joint."""
    other = j['b'] if me == j['a'] else j['a']
    if j['limits'].get('capture'):
        if me != j['a'] and me not in j.get('capture_members', []) and me not in j.get('stop_members', []):
            return None
        panel = j['a']
        allowed = set(AXES)
        for c in j['limits']['capture']:
            mb = c['member']
            if mb not in ctx.bodies or (me == panel and rest is not None and mb not in rest):
                continue
            s = snap(ctx.axis(mb))
            f = snap(_face_vec(c['face']))
            if s is None or f is None:
                continue
            free = {s, neg(s), f}
            if me == panel:
                allowed &= free
            elif me == mb:
                allowed &= {neg(x) for x in free}
        for st in j.get('stop_members', []):
            d = _toward(ctx, panel, st)
            if d is None or (me == panel and rest is not None and st not in rest):
                continue
            if me == panel:
                allowed.discard(d)
            elif me == st:
                allowed.discard(neg(d))
        if me != panel and me not in j.get('capture_members', []) and me not in j.get('stop_members', []):
            return None
        return allowed
    rest = j['limits'] if isinstance(j['limits'], dict) and j['limits'].get('rest') else None
    if rest:                                      # a part resting on a support (a foot): face contact under gravity
        up = tuple(int(round(x)) for x in rest.get('up', ctx.up))
        if me == rest.get('supported'):
            return {up} | set(perp(up))
        if me == rest.get('support'):
            return {neg(up)} | set(perp(up))
        return None
    fa = ctx.feature(j['fa']) if j['fa'] else None
    fb = ctx.feature(j['fb']) if j['fb'] else None
    if j['kind'] == 'slider' and fa is not None and fb is not None and _g(fa, 'kind') == 'key' \
            and _g(fb, 'kind') == 'slot':
        cube, mem = j['a'], j['b']
        Rc, Rm = ctx.bodies[cube]['rot'], ctx.bodies[mem]['rot']
        e = snap([round(x, 9) for x in mv(Rc, _face_vec(_jl(_g(fa, 'dims_json'), {}).get('face', '+X')))])
        o = snap([round(x, 9) for x in mv(Rm, _jl(_g(fb, 'dims_json'), {}).get('outward', [0, 1, 0]))])
        if e is None or o is None:
            return set()
        mem_free = {e, neg(o)}
        return mem_free if me == mem else {neg(x) for x in mem_free}
    if j['fasteners']:
        ax = None
        for f in j['fasteners']:
            if ctx.bodies.get(f, {}).get('insert_axis'):
                ax = snap([round(x, 9) for x in ctx.bodies[f]['insert_axis']])
                break
        if ax is None:
            return set()
        head = j['b'] if (fb is not None and _g(fb, 'kind') == 'counterbore') else j['a']
        away = neg(ax) if me == head else ax
        return {away} | set(perp(ax))
    if j['kind'] == 'fixed':
        return set()                             # a fixed joint the rows give no geometry for: blocks (conservative)
    return None


def touching(ctx, panel, others, gap=1.0):
    """Bodies whose row box touches the panel's box (within gap) across one of its IN-PLANE faces: its stops."""
    pb = ctx.box(panel)
    if pb is None:
        return []
    n = [ctx.bodies[panel]['rot'][i][2] for i in range(3)]
    out = []
    for o in others:
        ob = ctx.box(o)
        if ob is None:
            continue
        for a in range(3):
            if abs(n[a]) > 0.5:
                continue
            sep = max(ob[0][a] - pb[1][a], pb[0][a] - ob[1][a])
            over = all(ob[0][k] < pb[1][k] - 1e-6 and pb[0][k] < ob[1][k] - 1e-6 for k in range(3) if k != a)
            if -gap <= sep <= gap and over:
                out.append(o)
                break
    return out


def _face_vec(f):
    if isinstance(f, (list, tuple)):
        return list(f)
    s = str(f).strip()
    sign = -1 if s.startswith('-') else 1
    v = [0, 0, 0]
    v['xyz'.index(s[-1].lower())] = sign
    return v


def _toward(ctx, a, b):
    ca, cb = ctx.centre(a), ctx.centre(b)
    d = [cb[i] - ca[i] for i in range(3)]
    i = max(range(3), key=lambda k: abs(d[k]))
    if abs(d[i]) < 1e-9:
        return None
    v = [0, 0, 0]
    v[i] = 1 if d[i] > 0 else -1
    return tuple(v)


def joint_free(ctx, unit_bodies, rest):
    """Directions the unit may leave along, by the joint oracle (ordered: up first, down last)."""
    allowed = set(AXES)
    us, rs = set(unit_bodies), set(rest)
    blockers = {}
    for b in us:
        for j in ctx.by_body.get(b, []):
            sides = {j['a'], j['b']} | set(j.get('capture_members', [])) | set(j.get('stop_members', []))
            if not (sides & rs):
                continue
            if j['a'] in us and j['b'] in us and not j.get('capture_members'):
                continue
            if j.get('capture_members') and j['a'] in us and not ((set(j['capture_members']) | set(j['stop_members'])) & rs):
                continue
            al = _joint_allowed(ctx, j, b, rs)
            if al is None:
                continue
            for d in allowed - al:
                blockers.setdefault(d, set()).add(j['name'])
            allowed &= al
    return order_dirs(ctx, allowed), blockers


def order_dirs(ctx, dirs):
    up, down = ctx.up, ctx.down
    return sorted(dirs, key=lambda d: (d == down, d != up, AXES.index(d)))


# ---- units ----------------------------------------------------------------------------------------------------------

def planar_frames(ctx, scope):
    """Planes perpendicular to a world axis holding >= 3 members of the scope that are joined through nodes; each
    frame = its members, the nodes joined to >= 2 of them, the panels captured only by its members."""
    mem = [b for b in scope if ctx.kind(b) == 'member']
    out = []
    for ai in range(3):
        groups = {}
        for b in mem:
            ax = ctx.axis(b)
            if abs(ax[ai]) > 1e-6:
                continue
            c = round(ctx.bodies[b]['pos'][ai], 3)
            groups.setdefault(c, []).append(b)
        for c, ms in groups.items():
            if len(ms) < 3:
                continue
            nodes = [n for n in scope if ctx.kind(n) == 'node' and len(ctx.joined_to(n) & set(ms)) >= 2]
            panels = []
            for p in scope:
                if ctx.kind(p) != 'panel':
                    continue
                cj = next((j for j in ctx.by_body.get(p, []) if j.get('capture_members') and j['a'] == p), None)
                if cj and set(cj['capture_members']) <= set(ms):
                    panels.append(p)
            core = set(ms + nodes)
            extra = [p for p in scope if ctx.kind(p) in ('part', 'panel') and p not in panels and
                     structural_links(ctx, p) and structural_links(ctx, p) <= core]
            allb = set(ms + nodes + extra)
            # one frame per structurally connected piece of the plane holding >= 3 members
            seen = set()
            for start in sorted(allb):
                if start in seen:
                    continue
                comp, todo = {start}, [start]
                while todo:
                    b = todo.pop()
                    for o in structural_links(ctx, b):
                        if o in allb and o not in comp:
                            comp.add(o)
                            todo.append(o)
                seen |= comp
                cm = [b for b in comp if b in ms]
                if len(cm) < 3:
                    continue
                cp = [p for p in panels if any(j.get('capture_members') is not None and j['a'] == p and
                                               set(j['capture_members']) <= comp for j in ctx.by_body.get(p, []))]
                out.append(dict(axis='xyz'[ai], at=c, members=sorted(cm), bodies=sorted(comp | set(cp))))
    return out


def rungs(ctx, scope):
    out = []
    for b in scope:
        if ctx.kind(b) != 'member':
            continue
        nodes = sorted(n for n in ctx.joined_to(b) if n in scope and ctx.kind(n) == 'node')
        if nodes:
            out.append(sorted([b] + nodes))
    return out


# ---- disassembly ------------------------------------------------------------------------------------------------------

#: removal preference. 'coarse' (default): planar frames, then rungs, then single parts are taken away first, so a
#: person builds the frames as sub-assemblies and joins them last (two side frames joined by their rails); 'fine':
#: single parts first (a flat order, sub-assemblies only where a ring must close).
PREFER = {'coarse': {'frame': 0, 'rung': 1, 'part': 2}, 'fine': {'part': 0, 'rung': 1, 'frame': 2}}


class Refusal(Exception):
    pass


def structural_links(ctx, b):
    """bodies joined to b by a structural joint (key, screw, fixed), not by a panel capture or a stop."""
    out = set()
    for j in ctx.by_body.get(b, []):
        if j.get('capture_members') is not None:
            continue
        for o in (j['a'], j['b']):
            if o != b and o not in ctx.fast:
                out.add(o)
    return out


def connected(ctx, bodies, floor=None):
    """What stays must stand as one piece: the structural parts connected through structural joints, and every
    captured panel held by at least one of its capture members that is there (a panel never holds a member up).
    floor (2026-12-22, gravity order): the level, along up, of the bench (or floor) the unit is built on. Given it,
    pieces not yet joined may stand apart when each lies on that floor or rests on a part of another piece that is
    there (ctx.resting): parts laid out on the bench before the part that joins them, so a support can go in before
    what it carries. The finished unit is still one joined piece (the whole scope is checked without it)."""
    bs = set(bodies)
    panels = {b for b in bs if any(j.get('capture_members') is not None and j['a'] == b for j in ctx.by_body.get(b, []))}
    core = bs - panels - set(getattr(ctx, 'supports', {}))    # a foot stands on the floor by itself
    for p in panels:
        cj = next(j for j in ctx.by_body[p] if j.get('capture_members') is not None and j['a'] == p)
        if not (set(cj['capture_members']) & core) and core:
            return False
    if len(core) <= 1:
        return True
    comps, left = [], set(core)
    while left:
        start = left.pop()
        seen, todo = {start}, [start]
        while todo:
            b = todo.pop()
            for o in structural_links(ctx, b):
                if o in core and o not in seen:
                    seen.add(o)
                    todo.append(o)
        left -= seen
        comps.append(seen)
        if floor is None and len(comps) > 1:
            return False
    if len(comps) == 1:
        return True
    rests = ctx.resting()

    def stands(c):
        return any(on_floor(ctx, b, floor) or (set(rests.get(b, ())) & (bs - c)) for b in c)
    return all(stands(c) for c in comps)


def bottom(ctx, b):
    """a body's lowest level along up (row box), or None"""
    bx = ctx.box(b)
    if bx is None:
        return None
    ui = max(range(3), key=lambda i: abs(ctx.up[i]))
    return bx[0][ui] if ctx.up[ui] > 0 else -bx[1][ui]


def on_floor(ctx, b, floor, gap=1.0):
    z = bottom(ctx, b)
    return z is not None and floor is not None and abs(z - floor) <= gap


def choose_base(ctx, scope, ground=''):
    if ground and ground in scope:
        # the ground part, or the frame / rung it sits in, stays
        return ground
    # a structural part (member, node) before a panel or other part, then the lowest (it stands on the floor), then
    # the heaviest
    rank = {'member': 2, 'node': 1}
    return max(scope, key=lambda b: (rank.get(ctx.kind(b), 0), -round(sum(ctx.centre(b)[i] * ctx.up[i] for i in range(3)), 3),
                                     ctx.mass(b), b))


def disassemble(ctx, scope, oracle, ground='', depth=0, tag='main', log=None, budget=None, scope_kind='main'):
    """-> dict(id, bodies, base, base_unit, removals [(unit dict, direction, alternatives)], children).
    Depth-first with backtracking over dead states (memoised), within a node budget; raises Refusal naming the parts
    with no clear removal at the deepest dead end."""
    log = log if log is not None else []
    budget = budget if budget is not None else dict(nodes=0, max=4000, cache={}, verdicts={})
    parts = [b for b in scope if b not in ctx.fast]
    base = choose_base(ctx, parts, ground)
    children, unit_n = {}, [0]
    dead, worst = set(), dict(n=10 ** 9, why='')
    cb = ctx.centre(base)

    def sub(bodies, kind):
        key = frozenset(bodies)
        if key in budget['cache']:
            return budget['cache'][key]
        unit_n[0] += 1
        uid = '%s/%s-%d' % (tag, kind, unit_n[0])
        g = ground if ground in bodies else ''
        child = disassemble(ctx, bodies, oracle, g, depth + 1, uid, log, budget, scope_kind=kind)
        child['kind'] = kind
        budget['cache'][key] = child
        return child

    def verdict(ub, rest, d):
        k = (frozenset(ub), frozenset(rest), d)
        if k not in budget['verdicts']:
            budget['verdicts'][k] = oracle(ub, rest, d) if oracle is not None else dict(clear=True, by='joints')
        return budget['verdicts'][k]

    def far(c):
        pts = [ctx.centre(x) for x in c[1]]
        return -max(sum((p[i] - cb[i]) ** 2 for i in range(3)) for p in pts)

    # r13 (general): a work that stands on the floor cannot be reached from below. When the scope is the main
    # assembly and the planar frame holding its base carries joins approached from BELOW (a screw driven upward),
    # that frame is kept whole and built as a bench sub-assembly (it can be turned there), then set onto its feet.
    under = set()
    if scope_kind == 'main':
        upv = [-x for x in ctx.down]
        for j in ctx.joints:
            for f in j['fasteners']:
                ax = ctx.bodies[f].get('insert_axis')
                if ax and sum(ax[i] * upv[i] for i in range(3)) > 0.5:
                    under |= {j['a'], j['b']}
    base_frame = None
    if under:
        dn_i = max(range(3), key=lambda i: abs(ctx.down[i]))
        cand_f = [f for f in planar_frames(ctx, parts) if f['axis'] == 'xyz'[dn_i] and base in f['bodies']
                  and set(f['bodies']) & under]                # the horizontal frame the work stands on
        if cand_f:
            base_frame = set(max(cand_f, key=lambda f: len(set(f['bodies']) & under))['bodies'])
    feet_all = set(ctx.supports)
    lows = [z for z in (bottom(ctx, b) for b in parts) if z is not None]
    floor = min(lows) if lows else None              # the bench (or floor) this unit is built on

    def search(state):
        if len(state) <= 1:
            return []
        if set(state) <= feet_all:                       # only feet left: they go down first, on the floor
            return [('remove', 'part', [b], list(ctx.up), [dict(direction=list(ctx.up), clear=True,
                                                                by='a foot on the floor')]) for b in sorted(state)[1:]]
        feet_of_base = {f for f, sp in ctx.supports.items() if sp == base}
        if base in state and len(state) > 1 and set(state) - {base} <= feet_of_base:
            # the base stands on its foot: the foot goes down first and the base onto it
            return [('remove', 'part', [base], list(ctx.up), [dict(direction=list(ctx.up), clear=True,
                                                                     by='rests on its foot')])]
        key = frozenset(state)
        if key in dead:
            return None
        budget['nodes'] += 1
        if budget['nodes'] > budget['max']:
            raise Refusal('search budget of %d states exhausted in %s' % (budget['max'], tag))
        if len(state) < len(parts) and len(state) > 2:
            kind = 'frame' if scope_kind == 'main' and any(set(f['bodies']) == set(state)
                                                            for f in planar_frames(ctx, state)) else \
                'rung' if scope_kind in ('main', 'frame') and any(set(r) == set(state) for r in rungs(ctx, state)) \
                else None
            if kind:
                return [('base-unit', kind, list(state))]
        keep = base_frame if base_frame and base_frame <= set(state) else set()
        cands = [('part', [b]) for b in state if b != base and ctx.supports.get(b) not in state and b not in keep]
        if scope_kind in ('main', 'frame'):
            cands += [('rung', r) for r in rungs(ctx, state) if base not in r and len(r) < len(state)
                      and not (set(r) & keep)]
        if scope_kind == 'main':
            cands += [('frame', f['bodies']) for f in planar_frames(ctx, state)
                      if base not in f['bodies'] and len(f['bodies']) < len(state) and not (set(f['bodies']) & keep)]
            if keep and len(keep) < len(state) and set(state) - keep <= feet_all:
                cands.append(('frame', sorted(keep)))     # last off (first on): only its feet stay
        order = PREFER[budget.get('prefer', 'coarse')]
        footed = set(ctx.supports) | set(ctx.supports.values())
        # parts on feet (and the feet) are taken away last, so they go in first: the build stands on its feet early
        # GRAVITY (2026-12-22, the settle trial: corner tiles were placed before two of their four supports and
        # tipped): a unit that a part still there rests on comes off AFTER that part, so a support goes in before
        # what it carries. A preference, first in the order: when every candidate is held up the search still goes
        # on, and the removal says what rested on it ('held_up').
        rests = ctx.resting()
        stay = set(state)

        def held_up(c):
            u = set(c[1])
            return sorted(r for r in stay - u for x in rests.get(r, ()) if x in u)
        cands.sort(key=lambda c: (bool(held_up(c)), any(x in footed for x in c[1]), order[c[0]], far(c), c[1]))
        tried = []
        for kind, ub in cands:
            rest = [x for x in state if x not in ub]
            if not connected(ctx, rest, floor) and not set(rest) <= feet_all:
                continue
            dirs, blockers = joint_free(ctx, ub, rest)
            alts, ok_dir = [], None
            for d in dirs:
                v = verdict(ub, rest, d)
                alts.append(dict(direction=list(d), **{k: x for k, x in v.items() if k != 'direction'}))
                if v['clear']:
                    ok_dir = d
                    break
            tried.append((ub, dirs, blockers, alts))
            if ok_dir is None:
                continue
            tail = search(rest)
            if tail is None:
                continue
            hu = held_up((kind, ub))
            if hu:
                alts = alts + [dict(held_up=hu, note='taken off while %s still rest on it: no order found that '
                                                     'avoids it' % ', '.join(hu))]
            return [('remove', kind, list(ub), list(ok_dir), alts)] + tail
        dead.add(key)
        if len(state) < worst['n']:
            worst['n'] = len(state)
            worst['why'] = 'no clear removal in %s for any of %s (base %s): %s' % (
                tag, ', '.join(sorted(state)), base, '; '.join(
                    '%s: joint-free %s%s' % ('+'.join(t[0]), [list(d) for d in t[1]] or 'none',
                                            ''.join(' / %s blocked by %s' % (a['direction'], ', '.join(
                                                a.get('blocking', [])[:3])) for a in t[3] if not a.get('clear')))
                    for t in tried[:8]))
        return None

    path = search(parts)
    if path is None:
        raise Refusal(worst['why'] or 'no order found in %s' % tag)
    removals, kids, base_unit, final = [], [], None, None
    for item in path:
        if item[0] == 'base-unit':
            ch = sub(item[2], item[1])
            kids.append(ch)
            base_unit = ch['id']
            continue
        _, kind, ub, d, alts = item
        u = dict(kind=kind, bodies=ub)
        if kind != 'part':
            ch = sub(ub, kind)
            kids.append(ch)
            u['child'] = ch['id']
        removals.append((u, d, alts))
    if base_unit is None:
        gone = {b for u, _d, _a in removals for b in u['bodies']}
        final = next(b for b in parts if b not in gone)
    return dict(id=tag, bodies=list(scope), base=final or base, base_unit=base_unit, removals=removals,
                children=kids, states=budget['nodes'])


# ---- the assembly order: units -> steps ------------------------------------------------------------------------------

def fastener_groups(ctx):
    """join -> fasteners, grouped per body pair and variant (one step each)."""
    groups = {}
    taken = set()                                  # a fastener shared by two joints goes in once, with the first
    for j in ctx.joints:
        if not j['fasteners']:
            continue
        pair = tuple(sorted((j['a'], j['b'])))
        fb = ctx.feature(j['fb']) if j['fb'] else None
        slot_member = j['b'] if fb is not None and _g(fb, 'kind') == 'slot' else None
        for f in j['fasteners']:
            if f in taken:
                g0 = next((g for g in groups.values() if f in g['fasteners']), None)
                if g0 is not None and j['name'] not in g0['joints']:
                    g0['joints'].append(j['name'])
                    g0.setdefault('extra_pairs', []).append(list(pair))
                continue
            taken.add(f)
            v = ctx.bodies[f]['variant']
            if slot_member and (v.startswith('gen-tslot-nut') or _fc.is_nut(v)):
                # a T-nut (and its captive nut) goes into the member's slot right after the member, before anything
                # closes the slot ends; it rides loose there until its screw comes
                key = (('nuts', slot_member), 'tslot-nut')
                g = groups.setdefault(key, dict(pair=[slot_member], variant='T-nuts', fasteners=[], joints=[],
                                                nuts=True, member=slot_member))
            else:
                g = groups.setdefault((pair, v), dict(pair=list(pair), variant=v, fasteners=[], joints=[]))
            if f not in g['fasteners']:
                g['fasteners'].append(f)
            if j['name'] not in g['joints']:
                g['joints'].append(j['name'])
    return list(groups.values())


def _title(ctx, b):
    return {'member': 'member', 'node': 'corner cube', 'panel': 'panel', 'part': 'part', 'fastener': 'fastener'}[
        ctx.kind(b)]


def build_steps(ctx, tree):
    """Reverse the disassembly into steps: a unit's own steps come before the parent step that moves it."""
    steps = []
    units = {}
    placed_unit = {}                       # body -> unit id it was put in (innermost)
    groups = fastener_groups(ctx)

    def emit(unit_tree, parent):
        uid = unit_tree['id']
        bodies = [b for b in unit_tree['bodies'] if b not in ctx.fast]
        units[uid] = dict(id=uid, kind=unit_tree.get('kind', 'main'), parent=parent, bodies=sorted(bodies),
                          base=unit_tree['base'], children=[c['id'] for c in unit_tree['children']])
        kids = {c['id']: c for c in unit_tree['children']}
        present = []
        if unit_tree.get('base_unit'):
            emit(kids[unit_tree['base_unit']], uid)
            present += [b for b in kids[unit_tree['base_unit']]['bodies'] if b not in ctx.fast]
            steps.append(dict(kind='base-unit', unit=uid, moved=[], moved_unit=unit_tree['base_unit'],
                              direction=None, alternatives=[], bodies=[b for b in present]))
        else:
            present.append(unit_tree['base'])
            steps.append(dict(kind='base', unit=uid, moved=[unit_tree['base']], moved_unit=None, direction=None,
                              alternatives=[], bodies=[unit_tree['base']]))
        _fasten_after(steps[-1], present)
        for u, d, alts in reversed(unit_tree['removals']):
            if u.get('child'):
                emit(kids[u['child']], uid)
                steps.append(dict(kind='place-unit', unit=uid, moved=list(u['bodies']), moved_unit=u['child'],
                                  direction=[-x for x in d], alternatives=alts, bodies=list(u['bodies'])))
            else:
                b = u['bodies'][0]
                ng = [g for g in groups if g.get('nuts') and g['member'] == b and not g.get('done')]
                if ng:
                    # T-nuts go into the member's slots on the bench, both ends open, BEFORE the member goes in
                    # (once it is between two parts its slot ends may be closed): a small sub-assembly
                    sid = '%s/preload-%s' % (uid, b)
                    units[sid] = dict(id=sid, kind='preload', parent=uid, bodies=[b], base=b, children=[])
                    units[uid]['children'].append(sid)
                    steps.append(dict(kind='base', unit=sid, moved=[b], moved_unit=None, direction=None,
                                      alternatives=[], bodies=[b]))
                    for g in ng:
                        g['done'] = True
                        steps.append(dict(kind='insert-nuts', unit=sid, moved=list(g['fasteners']), moved_unit=None,
                                          direction=[-x for x in ctx.axis(b)], alternatives=[],
                                          bodies=list(g['fasteners']), joints=g['joints'], pair=g['pair'],
                                          variant=g['variant'], member=b, op_group='load:%s:%s' % (sid, b)))
                    jig_steps(steps, sid, b)
                    steps.append(dict(kind='place-unit', unit=uid, moved=[b], moved_unit=sid,
                                      direction=[-x for x in d], alternatives=alts, bodies=[b]))
                else:
                    steps.append(dict(kind='place', unit=uid, moved=list(u['bodies']), moved_unit=None,
                                      direction=[-x for x in d], alternatives=alts, bodies=list(u['bodies'])))
            present += u['bodies']
            _fasten_after(steps[-1], present)

    jigs_done = set()

    def jig_steps(steps, unit, b):
        """optional: fit the jig (it locates every nut at its screw station), hold it, withdraw it"""
        for jg in sorted(ctx.jigs_of.get(b, [])):
            if jg in jigs_done:
                continue
            jigs_done.add(jg)
            into = [-x for x in ctx.bodies[jg]['face_out']]
            og = steps[-1].get('op_group') if steps and steps[-1]['kind'] == 'insert-nuts' else None
            steps.append(dict(kind='jig-fit', unit=unit, moved=[jg], moved_unit=None, direction=into, alternatives=[],
                              bodies=[jg], optional=True, member=b, nuts=ctx.bodies[jg]['nuts'], op_group=og))
            steps.append(dict(kind='jig-hold', unit=unit, moved=[], moved_unit=None, direction=None, alternatives=[],
                              bodies=[], optional=True, member=b, jig=jg, op_group=og))
            steps.append(dict(kind='jig-remove', unit=unit, moved=[jg], moved_unit=None, direction=into,
                              alternatives=[], bodies=[jg], optional=True, member=b, nuts=ctx.bodies[jg]['nuts'],
                              op_group=og))

    def _fasten_after(step, present):
        ps = set(present)
        step['seq_tmp'] = len(steps)
        # T-nuts first, then washers, then the screws that pass through them
        for g in sorted(groups, key=lambda g: (not g.get('nuts'), _fc.is_headed_screw((g.get('variant') or '')))):
            if g.get('done') or not (set(g['pair']) | {b for pr in g.get('extra_pairs', []) for b in pr}) <= ps:
                continue
            g['done'] = True
            axis = None
            for f in g['fasteners']:
                if ctx.bodies[f].get('insert_axis'):
                    axis = [round(x, 9) + 0.0 for x in ctx.bodies[f]['insert_axis']]
                    break
            if g.get('nuts'):
                steps.append(dict(kind='insert-nuts', unit=step['unit'], moved=list(g['fasteners']), moved_unit=None,
                                  direction=[-x for x in ctx.axis(g['member'])], alternatives=[],
                                  bodies=list(g['fasteners']), joints=g['joints'], pair=g['pair'],
                                  variant=g['variant'], member=g['member'],
                                  op_group='load:%s:%s' % (step['unit'], g['member'])))
                jig_steps(steps, step['unit'], g['member'])
                continue
            pins = [ctx.pin_of[f] for f in g['fasteners'] if f in ctx.pin_of]
            mem = ctx.bodies[pins[0]]['member'] if pins else None
            sgs = sorted({ctx.bodies[p_]['saddle_group'] for p_ in pins if ctx.bodies[p_].get('saddle_group')})
            sad = [b_ for sg in sgs for b_ in ctx.saddle_of.get(sg, [])]
            og = 'fasten:%s:%s:%d:%s' % (step['unit'], mem, step['seq_tmp'], '+'.join(map(str, g['pair']))) \
                if pins else None
            if pins:
                # r6: the washers go on first (the saddle bears on them and its pegs pass their holes)
                wsh = [f for f in g['fasteners'] if _fc.is_washer((ctx.bodies[f]['variant'] or ''))
                       and f not in ctx.pin_of]
                for f in wsh:
                    steps.append(dict(kind='fasten', unit=step['unit'], moved=[f], moved_unit=None,
                                      direction=axis, alternatives=[], bodies=[f], joints=g['joints'],
                                      pair=g['pair'], variant=g['variant'], group=list(g['fasteners']), op_group=og))
                # fastening-time holder: every nut of the join is pinned on its screw axis first (r6: by the pegs of
                # a pin-plate saddle, fitted with it); then each pin is pulled and its screw driven, one at a time,
                # the other nuts still pinned; the saddle comes off after the last screw
                steps.append(dict(kind='jig-fit', unit=step['unit'], moved=sad + list(pins), moved_unit=None,
                                  direction=axis, alternatives=[], bodies=sad + list(pins), optional=True,
                                  member=mem, pins=True, joints=g['joints'], op_group=og, saddle=sad))
                steps.append(dict(kind='jig-hold', unit=step['unit'], moved=[], moved_unit=None, direction=None,
                                  alternatives=[], bodies=[], optional=True, member=mem, jig=', '.join(pins),
                                  pins=True, op_group=og))
                for f in [f_ for f_ in g['fasteners'] if f_ not in wsh]:
                    pn = ctx.pin_of.get(f)
                    if pn:
                        steps.append(dict(kind='jig-remove', unit=step['unit'], moved=[pn], moved_unit=None,
                                          direction=axis, alternatives=[], bodies=[pn], optional=True,
                                          member=mem, pins=True, screw=f, op_group=og))
                    steps.append(dict(kind='fasten', unit=step['unit'], moved=[f], moved_unit=None,
                                      direction=axis, alternatives=[], bodies=[f], joints=g['joints'],
                                      pair=g['pair'], variant=g['variant'], group=list(g['fasteners']), op_group=og))
                if sad:
                    steps.append(dict(kind='jig-remove', unit=step['unit'], moved=list(sad), moved_unit=None,
                                      direction=axis, alternatives=[], bodies=list(sad), optional=True, member=mem,
                                      pins=True, saddle=sad, op_group=og))
                continue
            sgs = sorted({ctx.solid_of[f] for f in g['fasteners'] if f in ctx.solid_of})
            if sgs and not pins:
                # r8: ONE solid jig with screw-head holes: washers first, fit the jig (before), drive the screws through
                # its holes (the served step), remove the jig (after)
                sad = [b_ for sg in sgs for b_ in ctx.saddle_of.get(sg, [])]
                og = 'fasten:%s:%s:%d:%s' % (step['unit'], ctx.bodies[sad[0]].get('member'), step['seq_tmp'],
                                              '+'.join(map(str, g['pair'])))
                wsh = [f for f in g['fasteners'] if _fc.is_washer((ctx.bodies[f]['variant'] or ''))]
                for f in wsh:
                    steps.append(dict(kind='fasten', unit=step['unit'], moved=[f], moved_unit=None, direction=axis,
                                      alternatives=[], bodies=[f], joints=g['joints'], pair=g['pair'],
                                      variant=g['variant'], group=list(g['fasteners']), op_group=og))
                steps.append(dict(kind='jig-fit', unit=step['unit'], moved=list(sad), moved_unit=None, direction=axis,
                                  alternatives=[], bodies=list(sad), optional=True, member=ctx.bodies[sad[0]].get('member'),
                                  solid=True, saddle=sad, joints=g['joints'], op_group=og))
                rest = [f for f in g['fasteners'] if f not in wsh]
                steps.append(dict(kind='fasten', unit=step['unit'], moved=rest, moved_unit=None, direction=axis,
                                  alternatives=[], bodies=rest, joints=g['joints'], pair=g['pair'],
                                  variant=g['variant'], group=list(g['fasteners']), op_group=og, through_jig=sad))
                steps.append(dict(kind='jig-remove', unit=step['unit'], moved=list(sad), moved_unit=None,
                                  direction=axis, alternatives=[], bodies=list(sad), optional=True,
                                  member=ctx.bodies[sad[0]].get('member'), solid=True, saddle=sad, op_group=og))
                continue
            steps.append(dict(kind='fasten', unit=step['unit'], moved=list(g['fasteners']), moved_unit=None,
                              direction=axis, alternatives=[], bodies=list(g['fasteners']), joints=g['joints'],
                              pair=g['pair'], variant=g['variant']))
    emit(tree, None)
    for n, s in enumerate(steps, 1):
        s['seq'] = n
    left = [g for g in groups if not g.get('done')]
    return steps, units, left


def describe(ctx, s, units):
    ub = units.get(s.get('moved_unit') or '', {})
    if s['kind'] == 'base':
        b = s['moved'][0]
        return 'Set down %s' % b, 'Put the %s %s on the work surface as the base of %s.' % (_title(ctx, b), b, s['unit'])
    if s['kind'] == 'base-unit':
        return 'Start from %s' % s['moved_unit'], 'Set the finished sub-assembly %s down as the base of %s.' % (
            s['moved_unit'], s['unit'])
    d = s.get('direction')
    dn = _dir_words(d)
    if s['kind'] == 'jig-fit' and s.get('solid'):
        sb = ctx.bodies[s['saddle'][0]]
        dz = sb['design']
        return ('Fit the %s on %s' % (dz['form'].split(' (')[0], s['member']),
                'Optional: place the printed %s %s straight on from the side, along the face normal (it does not slide '
                'along the beam). It is one solid part with a hole %g mm across at each of its %d screw stations (the '
                'screw head %s plus clearance), so each screw passes and its head seats on the part inside the hole. '
                'Located by: %s. %s.' % (dz['form'], s['saddle'][0], dz['bore_d_mm'], dz['screws'],
                                         'diameter', dz['datum'], dz['clamp'][0].upper() + dz['clamp'][1:]))
    if s['kind'] == 'jig-remove' and s.get('solid'):
        return ('Remove the jig from %s' % s['member'], 'Optional: %slift the jig %s straight off along the face normal; '
                'its holes clear the driven screw heads.' % ('spread the two clamp arms to free their hooks, then '
                                                            if ctx.bodies[s['saddle'][0]].get('clamp_hooks') else '', s['saddle'][0]))
    if s['kind'] == 'jig-fit' and s.get('saddle'):
        sb = ctx.bodies[s['saddle'][0]]
        dz = sb['design']
        return ('Fit the saddle jig on %s over %s' % (s['member'], sb.get('mate')),
                'Optional: place the printed saddle %s straight on from the side, along the face normal, over %s with '
                'its %d pegs in their bores (it does not slide along the beam). Each peg goes down through its screw hole '
                'into its T-nut and rests on the nut: a peg that will not go down means its nut is off station; a peg '
                'whose collar sinks to the plate means its nut is missing. Datum: %s. Clamp: %s. Every nut of the join '
                'is now held on its screw axis.' % (s['saddle'][0], sb.get('mate'), len(s['moved']) - len(s['saddle']),
                                                     dz['datum'], dz['clamp']))
    if s['kind'] == 'jig-remove' and s.get('saddle'):
        sb = ctx.bodies[s['saddle'][0]]
        return ('Remove the saddle jig from %s' % s['member'],
                'Optional: %slift the saddle %s straight off along the face normal; its bores clear the driven screw '
                'heads.' % ('spread the two clamp arms to free their hooks, then ' if ctx.bodies[s['saddle'][0]].get('clamp_hooks') else
                            'release it (hand-held), then ', s['saddle'][0]))
    if s['kind'] == 'jig-hold' and s.get('pins') and any(ctx.bodies[b].get('saddle_group') for b in
                                                         ctx.pin_of.values() if b in (s.get('jig') or '')):
        return ('Leave the saddle on', 'Optional: the saddle stays clamped; each peg comes out only for its screw.')
    if s['kind'] == 'jig-remove' and s.get('pins') and ctx.bodies[s['moved'][0]].get('saddle_group'):
        return ('Pull the peg for %s' % s['screw'], 'Optional: pull the peg %s up out of its saddle bore and drive %s '
                                                    'through the same bore right away; the other nuts stay pegged.' % (
                                                        s['moved'][0], s['screw']))
    if s['kind'] == 'jig-fit' and s.get('pins'):
        return ('Pin the nuts of %s' % ' + '.join(s.get('joints', [])[:1]),
                'Optional: push a printed locating pin through each screw hole (%d) into its T-nut\'s stem hole: each '
                'nut is now held on its screw axis.' % len(s['moved']))
    if s['kind'] == 'jig-hold' and s.get('pins'):
        return ('Leave the pins in', 'Optional: the pins stay in by their collars resting on the mating part (gravity '
                                     'and a 0.15 mm clearance fit, no fastener); each comes out only for its screw.')
    if s['kind'] == 'jig-remove' and s.get('pins'):
        return ('Pull the pin for %s' % s['screw'], 'Optional: pull the pin %s straight out and drive %s in its place '
                                                    'right away; the other nuts stay pinned.' % (s['moved'][0], s['screw']))
    if s['kind'] == 'jig-fit':
        return ('Fit the jig on %s' % s['member'],
                'Optional: lay the printed jig %s on the slot face of %s, its lip hooked over the start end face and '
                'its teeth down into the slot opening between the T-nuts: each nut is pushed to its screw station.' % (
                    s['moved'][0], s['member']))
    if s['kind'] == 'jig-hold':
        return ('Hold the jig', 'Optional: hold the jig %s down by hand (lip on the end face, teeth in the slot, a '
                                'clearance fit, no fastener) while checking each nut sits under its station.' % s['jig'])
    if s['kind'] == 'jig-remove':
        return ('Withdraw the jig from %s' % s['member'],
                'Optional: lift the jig %s straight off the slot face before %s goes in (its lip covers the end face '
                'that seats on the corner part). It was the positioning aid; at fastening each nut is held by a '
                'locating pin through its screw hole.' % (
                    s['moved'][0], s['member']))
    if s['kind'] == 'insert-nuts':
        n = len(s['moved'])
        return ('Slide %d T-nut parts into %s' % (n, s['member']),
                'Slide the %d T-nuts (with their captive nuts) into the slots of %s from its open end, %s, and leave '
                'them loose until their screws come.' % (n, s['member'], dn))
    if s['kind'] == 'fasten':
        n = len(s['moved'])
        return ('Fit the %d screw%s of %s' % (n, 's' if n > 1 else '', ' + '.join(s['pair'])),
                'Drive %d x %s %s to join %s and %s (fasteners after their parts).' % (
                    n, s['variant'], dn, s['pair'][0], s['pair'][1]))
    if s['kind'] == 'place-unit' and ub.get('kind') == 'preload':
        b = s['moved'][0]
        return ('Fit %s with its T-nuts' % b, 'Slide the %s %s, its T-nuts already in its slots, %s into place.' % (
            _title(ctx, b), b, dn))
    if s['kind'] == 'place-unit':
        return ('Fit sub-assembly %s' % s['moved_unit'],
                'Bring the finished sub-assembly %s (%d parts) %s onto the work as one piece.' % (
                    s['moved_unit'], len(ub.get('bodies', s['moved'])), dn))
    b = s['moved'][0]
    return 'Fit %s' % b, 'Slide the %s %s %s into place.' % (_title(ctx, b), b, dn)


def _dir_words(d):
    if not d:
        return ''
    names = {(1, 0, 0): 'along +x', (-1, 0, 0): 'along -x', (0, 1, 0): 'along +y (to the back)',
             (0, -1, 0): 'along -y (to the front)', (0, 0, 1): 'upward (+z)', (0, 0, -1): 'downward (-z)'}
    sd = snap([round(x, 9) for x in d])
    return names.get(sd, 'along [%s]' % ', '.join('%.3g' % x for x in d))


def plan(manager, assembly, down=(0, 0, -1), oracle=None, model=None, prefer='coarse'):
    """The hierarchical plan. oracle(unit_bodies, rest, direction) -> {clear, ...} (None = joint oracle only)."""
    model = model or assembly_model(manager, assembly)
    if not model.get('ok'):
        return dict(ok=False, error=model.get('error'))
    if model.get('parameters', {}).get('method_status') == 'source-checklist':
        return dict(ok=False, refused=True, error='Source-checklist routing only; physical joint graph and step proofs pending')
    ctx = Ctx(manager, model, down)
    log = []
    if model['ground'] in ctx.supports:          # a foot named as ground: plan from the part that stands on it
        model = dict(model, ground=ctx.supports[model['ground']])
    try:
        tree = disassemble(ctx, ctx.parts, oracle, model['ground'], log=log,
                           budget=dict(nodes=0, max=4000, cache={}, verdicts={}, prefer=prefer))
    except Refusal as exc:
        return dict(ok=False, refused=True, error=str(exc), ctx=ctx)
    steps, units, left = build_steps(ctx, tree)
    for s in steps:
        s['title'], s['text'] = describe(ctx, s, units)
    sign_units(ctx, units, steps)
    for s in steps:
        s['id'] = '%s/%03d' % (s['unit'], s['seq'])
    return dict(ok=True, assembly=assembly, ctx=ctx, tree=tree, steps=steps, units=units,
                unjoined_fasteners=[g['fasteners'] for g in left], oracle='geometry' if oracle else 'joints')


def _rel_pose(ctx, base, b):
    """pose of b in the frame of base (rounded), for instance hashing."""
    Rb, pb = ctx.bodies[base]['rot'], ctx.bodies[base]['pos']
    R, p = ctx.bodies[b]['rot'], ctx.bodies[b]['pos']
    Rt = [[Rb[k][i] for k in range(3)] for i in range(3)]
    rp = mv(Rt, [p[i] - pb[i] for i in range(3)])
    rr = [[sum(Rt[i][k] * R[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return [round(x, 4) + 0.0 for x in rp], [[round(x, 6) + 0.0 for x in row] for row in rr]


def sign_units(ctx, units, steps):
    """Each unit's hash in its own base frame (variants, relative poses, step structure, child hashes): identical
    sub-assemblies (a repeated rung, a mirrored-free twin frame) get one hash and share their proofs."""
    order = sorted(units, key=lambda u: -u.count('/'))
    for uid in order:
        u = units[uid]
        base = u['base']
        own = [s for s in steps if s['unit'] == uid]

        def body_sig(b):
            return [ctx.bodies[b]['variant'], *_rel_pose(ctx, base, b)]
        Rb = ctx.bodies[base]['rot']
        Rt = [[Rb[k][i] for k in range(3)] for i in range(3)]
        sig = dict(version=VERSION, steps=[dict(kind=s['kind'], moved=[body_sig(b) for b in s['moved']],
                                                unit=units[s['moved_unit']]['hash'] if s.get('moved_unit') else '',
                                                d=[round(x, 6) + 0.0 for x in mv(Rt, s['direction'])] if s.get('direction')
                                                else None) for s in own])
        u['hash'] = sha(sig)[:12]
    groups = {}
    for uid, u in units.items():
        groups.setdefault(u['hash'], []).append(uid)
    for uid, u in units.items():
        u['instances'] = sorted(groups[u['hash']])
        u['proof_owner'] = u['instances'][0]


# ---- rows ----------------------------------------------------------------------------------------------------------

def routing_name(assembly, unit, h):
    return 'asm-steps:%s/%s@%s' % (assembly, unit, h)


def write_rows(manager, assembly, pl, level=LEVEL_UNPROVEN, extra_checks=None):
    """RoutingDefinition per unit, RoutingOperation + MechAssemblyOperation per step (R-1). -> names written."""
    from composition.routing_basis import RoutingDefinition, RoutingOperation
    from mech.custom.library_rows import _persist
    from mech.custom.part_route import _put_row
    from mech.mech_route_basis import MechAssemblyOperation
    units, steps = pl['units'], pl['steps']
    written = dict(routings=[], operations=[])
    for uid, u in units.items():
        rn = routing_name(assembly, uid, u['hash'])
        u['routing'] = rn
        _put_row(manager, RoutingDefinition, dict(
            name=rn, display_name='Assembly steps of %s / %s' % (assembly, uid), variant_ref=assembly, per_unit='assembly',
            is_prior=True, provenance_id=PROV,
            notes=json.dumps(dict(unit=uid, kind=u['kind'], parent=u['parent'], bodies=u['bodies'], base=u['base'],
                                  children=[routing_name(assembly, c, units[c]['hash']) for c in u['children']],
                                  instances=u['instances'], proof_owner=u['proof_owner'], hash=u['hash'],
                                  version=VERSION), sort_keys=True)))
        written['routings'].append(rn)
    for s in steps:
        u = units[s['unit']]
        on = '%s/%03d-%s' % (u['routing'], s['seq'], s['kind'])
        s['operation'] = on
        tool = 'hand' if s['kind'] != 'fasten' else 'hex key (hand)'
        chk = dict(level=s.get('level', level), grade=s.get('grade', 'provisional'),
                   checks=s.get('checks', [dict(name='path', verdict='gap', note='not yet proven')]))
        if extra_checks:
            chk.update(extra_checks)
        _put_row(manager, RoutingOperation, dict(
            name=on, display_name='%d. %s' % (s['seq'], s['title']), routing_ref=u['routing'], sequence=s['seq'],
            kind='join', summary=s['text'], capability_rung_ref='', purpose_class='physics',
            join_inputs_json=json.dumps(s['moved'] if not s.get('moved_unit') else
                                        [routing_name(assembly, s['moved_unit'], units[s['moved_unit']]['hash'])]),
            join_output_node_ref=s['unit'], join_method={'fasten': 'screw', 'place-unit': 'set-subassembly'}.get(
                s['kind'], 'slide'),
            tool_use_json=json.dumps(dict(method=s['kind'], tool_refs=[tool], approach=s.get('direction'),
                                          workholding='the work on the bench, base down', acceptance=s.get('level', level))),
            is_prior=True, provenance_id=PROV,
            notes='Planned operation (asi-0a); capability: none stated (hand-assembly capability rows hold no '
                  'cited limit). %s' % s.get('level', level)))
        _put_row(manager, MechAssemblyOperation, dict(
            name=on, routing_operation_ref=on, build_orientation='',
            insertion_path_json=json.dumps(s.get('motions', []), sort_keys=True),
            checks_json=json.dumps(chk, sort_keys=True), proof_ref=s.get('proof_ref', ''), is_prior=True,
            provenance_id=PROV, notes='asi-0 extension of %s' % on))
        written['operations'].append(on)
    _persist(manager, 'mech-assembly-steps')
    return written


def summary(pl):
    return [dict(seq=s['seq'], id=s['id'], unit=s['unit'], kind=s['kind'], title=s['title'], moved=s['moved'],
                 moved_unit=s.get('moved_unit'), direction=s.get('direction'), pair=s.get('pair'),
                 joints=s.get('joints')) for s in pl['steps']]


def assembly_steps(manager, assembly='', down_json='', write='yes', prefer='coarse', **_):
    """mech-assembly-steps: the hierarchical step list by the joint oracle (asi-0a), written as rows (asi-0)."""
    down = tuple(_jl(down_json, [0, 0, -1])) if down_json else (0, 0, -1)
    pl = plan(manager, assembly, down, prefer=prefer)
    if not pl.get('ok'):
        return dict(ok=False, error=pl.get('error'), refused=pl.get('refused', False),
                    suggestion=dict(knob='assembly joints'))
    written = write_rows(manager, assembly, pl) if str(write).lower() in ('yes', 'true', '1') else {}
    return dict(ok=True, assembly=assembly, level=LEVEL_UNPROVEN, oracle='joints', steps=summary(pl),
                units={k: {x: v[x] for x in ('kind', 'parent', 'bodies', 'base', 'children', 'hash', 'instances')}
                       for k, v in pl['units'].items()},
                step_count=len(pl['steps']), unit_count=len(pl['units']), written=written,
                unjoined_fasteners=pl['unjoined_fasteners'])
