"""
@module mech.custom.shared_reactions

cft-8 (CONTACT_AND_FASTENING_PLAN, level C1b): the reactions of a REDUNDANT support set, shared by part stiffness.
mech.custom.reactions (cft-4) calls this when rigid-body equilibrium finds the assembly statically indeterminate and
the caller gave a stiffness model. The solver is materialsScience.engines.frame_engine (K-2: structural analysis
stays in materialsScience; mech calls it by name), and its proofs must pass first.

THE STIFFNESS MODEL (`stiffness_json`, one entry per free body; no row holds part stiffness yet, so nothing is read
from rows and nothing is assumed):
  {instance: {"members": [{"from_mm": [x,y,z], "to_mm": [x,y,z],          part frame, mm
                           "E_MPa", "G_MPa", "A_mm2", "Iy_mm4", "Iz_mm4", "J_mm4",
                           "y_dir": [x,y,z] (optional, part frame: lies in the member's local x-y plane; Iz bends
                                     in that plane)}, ...],
              "weight": "com" (default: m*g at the centre of mass, as cft-4) | "members" (m*g spread uniformly
                        over the member length: right for a uniform beam, an assumption otherwise),
              "basis": "where the values come from"}
   or {instance: "rigid"}: the body is declared rigid; its attachment points are tied by rigid offsets.
Every free body must have an entry; a missing one is refused by name.

HOW A BODY IS ATTACHED. Every point where something acts on the body (each joint origin, each load point, the centre
of mass) is tied to the nearest point of its nearest member by a rigid offset (the frame engine's link), and the
member is split there. The offset lengths are reported: they are material treated as rigid. Members of one body
that meet or cross (within 1e-6 mm) are joined there, so a body's members form one frame.

JOINTS. Each joint is an exact constraint on the axes it transmits in its joint frame (the same axes and frames
cft-4 uses: dof_solver.joint_constraints and reactions._frame). Friction-held axes transmit in this model and are
reported apart as friction demand, as in cft-4. The joint force is what instance_a applies to instance_b at the
joint origin.

REFUSALS (from the engine): rigid redundancy AT THE GROUND (a support set whose share runs through rigid bodies or
offsets only depends on joint stiffness that no row holds) and mechanism. cft-8b: rigid redundancy between two parts
(two screws, or a screw and a key, joining the same pair) is solved with the engine's redundant='combine': every
member force and every ground reaction is unique; those joints are flagged not unique and their group resultant is
given (frame_engine.REDUNDANT_COMBINE). Read-only: writes no rows.
"""
import numpy as np

PROV = 'cft-8'
TOUCH_MM = 1e-6
LIMITS_C1B = ('C1b: linear elastic, small displacements, Euler-Bernoulli members (no shear deformation); joints are '
              'exact and bilateral on the axes they transmit (a seat that can only push reports tension as a '
              'negative axial force: lift-off); attachment offsets and bodies declared rigid are rigid; the shared '
              'reactions are as good as the stiffness model given, which is stated on the result')


class SharedRefusal(Exception):
    def __init__(self, payload):
        Exception.__init__(self, payload.get('error', ''))
        self.payload = payload


def _refuse(error, **kw):
    raise SharedRefusal(dict(ok=False, error=error, provenance=PROV, verdict='refused', **kw))


def _num(v, what):
    try:
        x = float(v)
    except (TypeError, ValueError):
        _refuse('%s is not a number: %r' % (what, v), knob='stiffness_json')
    if not np.isfinite(x) or x <= 0:
        _refuse('%s must be a positive number, got %r' % (what, v), knob='stiffness_json')
    return x


def _vec(v, what):
    try:
        a = np.array([float(x) for x in v], dtype=float)
    except (TypeError, ValueError):
        _refuse('%s is not a list of three numbers: %r' % (what, v), knob='stiffness_json')
    if a.shape != (3,) or not np.all(np.isfinite(a)):
        _refuse('%s is not a list of three finite numbers: %r' % (what, v), knob='stiffness_json')
    return a


class _Model:
    def __init__(self):
        self.nodes, self.beams, self.links, self.joints, self.loads, self.member_loads = {}, [], [], [], [], []
        self.keys = {}
        self.offsets = []

    def node(self, body, p, tag=''):
        key = (body, tag) + tuple(int(round(c / TOUCH_MM)) for c in p)
        if key not in self.keys:
            name = '%s#%d' % (body, len([k for k in self.keys if k[0] == body]))
            self.keys[key] = name
            self.nodes[name] = [float(c) for c in p]
        return self.keys[key]


def solve_shared(stiffness, bodies, ground, poses, joints, frames, point_loads, weights, down, g, tol):
    """-> dict (ok True with reactions) or a refusal dict. `point_loads` [(instance, F N, p mm)] excluding weights
    (a line load is (instance, F N, middle p mm, (p0, p1))); 
    `weights` {instance: (F N, com p mm, mass kg)}."""
    try:
        return _solve(stiffness, bodies, ground, poses, joints, frames, point_loads, weights, down, g, tol)
    except SharedRefusal as r:
        return dict(r.payload)


def _solve(stiffness, bodies, ground, poses, joints, frames, point_loads, weights, down, g, tol):
    from materialsScience.engines import frame_engine as fe
    gate = fe.gate()
    if not gate['ok']:
        _refuse('the frame engine does not reproduce its proofs, so it gives no numbers: %s' % '; '.join(
            '%s %s' % (p['proof'], p.get('quantity')) for p in gate['failed']), failed_proofs=gate['failed'])
    if not isinstance(stiffness, dict):
        _refuse('stiffness_json must be a JSON object {instance: {members: [...]} | "rigid"}', knob='stiffness_json')
    missing = [b for b in bodies if b not in stiffness]
    if missing:
        _refuse('shared reactions need a stiffness model of every free body; none given for %s (no row holds part '
                'stiffness: give stiffness_json members, or declare the body "rigid")' % ', '.join(missing),
                knob='stiffness_json', missing=missing)
    extra = [k for k in stiffness if k not in bodies]
    if extra:
        _refuse('stiffness_json names instances that are not free bodies of the assembly: %s' % ', '.join(extra),
                knob='stiffness_json', unknown=extra)

    # attachment points per body: joint origins, load points, the centre of mass (when the weight acts there)
    att = {b: [] for b in bodies}
    for j in joints:
        for side in ('a', 'b'):
            inst = j['instance_' + side]
            if inst != ground:
                att[inst].append(('joint', j['name'], side, frames[j['name']]['origin_mm']))
    lines = {}                                   # load index -> (instance, p0, p1): uniform along a member line
    for i, ld in enumerate(point_loads):
        inst, p = ld[0], ld[2]
        if len(ld) > 3 and stiffness.get(inst) != 'rigid':
            lines[i] = (inst, np.asarray(ld[3][0], float), np.asarray(ld[3][1], float))
            continue
        att[inst].append(('load', i, '', np.asarray(p, float)))   # a rigid body: the resultant is exact
    spec = {}
    for b in bodies:
        s = stiffness[b]
        if s == 'rigid':
            spec[b] = dict(kind='rigid', weight='com', basis='declared rigid (stiffness_json)')
            continue
        if not isinstance(s, dict) or not isinstance(s.get('members'), list) or not s['members']:
            _refuse('stiffness_json[%r] must be "rigid" or {members: [...]} with at least one member' % b,
                    knob='stiffness_json', instance=b)
        wmode = s.get('weight', 'com')
        if wmode not in ('com', 'members'):
            _refuse("stiffness_json[%r].weight must be 'com' or 'members', got %r" % (b, wmode), knob='stiffness_json')
        R, o = poses(b)
        segs = []
        for k, mbr in enumerate(s['members']):
            what = 'stiffness_json[%r].members[%d]' % (b, k)
            if not isinstance(mbr, dict):
                _refuse('%s is not an object' % what, knob='stiffness_json')
            p0 = R @ _vec(mbr.get('from_mm'), what + '.from_mm') + o
            p1 = R @ _vec(mbr.get('to_mm'), what + '.to_mm') + o
            if np.linalg.norm(p1 - p0) <= TOUCH_MM:
                _refuse('%s has zero length' % what, knob='stiffness_json')
            sec = {key: _num(mbr.get(src), '%s.%s' % (what, src)) for key, src in (
                ('E', 'E_MPa'), ('G', 'G_MPa'), ('A', 'A_mm2'), ('Iy', 'Iy_mm4'), ('Iz', 'Iz_mm4'), ('J', 'J_mm4'))}
            ref = R @ _vec(mbr['y_dir'], what + '.y_dir') if mbr.get('y_dir') is not None else None
            segs.append(dict(p0=p0, p1=p1, sec=sec, ref=ref, ts={0.0, 1.0}))
        spec[b] = dict(kind='members', segs=segs, weight=wmode, basis=s.get('basis', ''))
        for i, ln in list(lines.items()):
            if ln[0] != b:
                continue
            inst, q0, q1 = ln[:3]
            on = None
            for k, sg in enumerate(segs):
                d = sg['p1'] - sg['p0']
                ts = [float(np.dot(q - sg['p0'], d) / np.dot(d, d)) for q in (q0, q1)]
                if all(-1e-12 <= t <= 1 + 1e-12 and np.linalg.norm(sg['p0'] + t * d - q) <= TOUCH_MM
                       for t, q in zip(ts, (q0, q1))):
                    on = (k, min(max(min(ts), 0.0), 1.0), min(max(max(ts), 0.0), 1.0))
                    break
            if on is None:
                _refuse('load %d is a line load on %r that does not lie on one of its members (within %g mm): a '
                        'line load is carried along a member line' % (i, b, TOUCH_MM), knob='MechLoadCase.loads_json',
                        instance=b)
            segs[on[0]]['ts'] |= {on[1], on[2]}
            lines[i] = (inst, q0, q1, on)
        if b in weights and wmode == 'com':
            att[b].append(('com', b, '', np.asarray(weights[b][1], float)))
    for b in bodies:
        if spec[b]['kind'] == 'rigid' and b in weights:
            att[b].append(('com', b, '', np.asarray(weights[b][1], float)))

    M = _Model()
    where = {}                                   # attachment key -> node name
    for b in bodies:
        sp = spec[b]
        if sp['kind'] == 'rigid':
            if not att[b]:
                _refuse('rigid body %r has no attachment point' % b, instance=b)
            master = M.node(b, att[b][0][3], 'rigid')
            for a in att[b]:
                n = M.node(b, a[3], 'rigid')
                if n != master and not any(ln['slave'] == n for ln in M.links):
                    M.links.append(dict(name='%s:rigid:%s' % (b, n), master=master, slave=n))
                where[a[:3]] = n
            continue
        # members of one body that touch or cross are one material: split both there (Member ends that meet share a
        # node already; this also joins a member end lying on another member and two members crossing.)
        segs = sp['segs']
        for i in range(len(segs)):
            for k in range(i + 1, len(segs)):
                hit = _closest(segs[i], segs[k])
                if hit is not None:
                    segs[i]['ts'].add(hit[0])
                    segs[k]['ts'].add(hit[1])
        # nearest member point for each attachment
        plan = []
        for a in att[b]:
            p = np.asarray(a[3], float)
            best = None
            for k, sg in enumerate(sp['segs']):
                d = sg['p1'] - sg['p0']
                t = float(np.clip(np.dot(p - sg['p0'], d) / np.dot(d, d), 0.0, 1.0))
                q = sg['p0'] + t * d
                dist = float(np.linalg.norm(p - q))
                if best is None or dist < best[0] - 1e-9:
                    best = (dist, k, t, q)
            dist, k, t, q = best
            sp['segs'][k]['ts'].add(t)
            plan.append((a, k, t, q, dist))
        for k, sg in enumerate(sp['segs']):
            ts = sorted(sg['ts'])
            pts = [sg['p0'] + t * (sg['p1'] - sg['p0']) for t in ts]
            names = [M.node(b, p) for p in pts]
            for i in range(len(names) - 1):
                if names[i] == names[i + 1]:
                    continue
                bn = '%s:m%d.%d' % (b, k, i)
                M.beams.append(dict(name=bn, i=names[i], j=names[i + 1], ref=sg['ref'], **sg['sec']))
                for li, ln in lines.items():
                    if ln[0] == b and ln[3][0] == k and ts[i] >= ln[3][1] - 1e-12 and ts[i + 1] <= ln[3][2] + 1e-12:
                        f = np.asarray(point_loads[li][1], float) / float(np.linalg.norm(ln[2] - ln[1]))
                        M.member_loads.append(dict(beam=bn, w=list(f)))
                if sp['weight'] == 'members' and b in weights:
                    total = sum(float(np.linalg.norm(s2['p1'] - s2['p0'])) for s2 in sp['segs'])
                    w = np.asarray(weights[b][0], float) / total
                    M.member_loads.append(dict(beam=bn, w=list(w)))
        for a, k, t, q, dist in plan:
            qn = M.node(b, q)
            if dist <= TOUCH_MM:
                where[a[:3]] = qn
            else:
                pn = M.node(b, a[3], 'att')
                if not any(ln['slave'] == pn for ln in M.links):
                    M.links.append(dict(name='%s:offset:%s' % (b, pn), master=qn, slave=pn))
                where[a[:3]] = pn
                M.offsets.append(dict(instance=b, at=_label(a), offset_mm=round(dist, 6),
                                      note='rigid offset from the member line to the point'))

    for j in joints:
        fr = frames[j['name']]
        na = where.get(('joint', j['name'], 'a')) if j['instance_a'] != ground else None
        nb = where.get(('joint', j['name'], 'b')) if j['instance_b'] != ground else None
        M.joints.append(dict(name=j['name'], a=na, b=nb, frame=[fr['x'], fr['y'], fr['z']],
                             transmits=list(j['transmits']) + list(j.get('friction_axes', ()))))
    for i, ld in enumerate(point_loads):
        if i not in lines:
            M.loads.append(dict(node=where[('load', i, '')], F=list(map(float, ld[1]))))
    for b in bodies:
        if b in weights and (spec[b]['kind'] == 'rigid' or spec[b]['weight'] == 'com'):
            M.loads.append(dict(node=where[('com', b, '')], F=list(map(float, weights[b][0]))))

    res = fe.solve(M.nodes, M.beams, links=M.links, joints=M.joints, loads=M.loads, member_loads=M.member_loads,
                   redundant='combine')
    if not res.get('ok'):
        out = dict(res)
        out['provenance'] = PROV
        if res.get('verdict') == 'rigid redundancy':
            out['error'] = ('the redundancy is carried by rigid parts or rigid offsets only, so the shared reactions '
                            'depend on the stiffness of the joints, which no row holds: ' + res['error'])
        return out
    return dict(ok=True, engine_result=res, model=M, spec=spec,
                proofs=dict(ok=True, count=len(gate['proofs']), engine=fe.ENGINE, source=fe.DA6['source']))


def _closest(s1, s2):
    """Parameters (t1, t2) where two segments touch (closest points within TOUCH_MM), else None."""
    p, q = s1['p0'], s2['p0']
    d1, d2 = s1['p1'] - p, s2['p1'] - q
    best = None
    cands = []
    a, b, c = float(d1 @ d1), float(d1 @ d2), float(d2 @ d2)
    r = p - q
    d, e = float(d1 @ r), float(d2 @ r)
    den = a * c - b * b
    if den > 1e-12 * a * c:
        t1 = (b * e - c * d) / den
        t2 = (a * e - b * d) / den
        cands.append((t1, t2))
    for t1 in (0.0, 1.0):                         # ends of one on the other (also covers parallel overlaps)
        cands.append((t1, float((p + t1 * d1 - q) @ d2 / c)))
    for t2 in (0.0, 1.0):
        cands.append((float((q + t2 * d2 - p) @ d1 / a), t2))
    for t1, t2 in cands:
        if -1e-12 <= t1 <= 1 + 1e-12 and -1e-12 <= t2 <= 1 + 1e-12:
            t1, t2 = min(max(t1, 0.0), 1.0), min(max(t2, 0.0), 1.0)
            dist = float(np.linalg.norm(p + t1 * d1 - q - t2 * d2))
            if dist <= TOUCH_MM and (best is None or dist < best[2]):
                best = (t1, t2, dist)
    return None if best is None else best[:2]


def _label(a):
    if a[0] == 'joint':
        return 'joint %s (side %s)' % (a[1], a[2])
    if a[0] == 'load':
        return 'load %d' % a[1]
    return 'centre of mass'
