"""
@module assembly_orchestrator.custom.ao_surfaces

MOUNTING SURFACES AND MIXED CELLS (Dustin 2026-12-28). A gantry all round the orchestration space is one option, not
the rule. The space can also have WORK SURFACES WITH HOLES (threaded, or through holes bolted from behind): the
bottom surface and chosen vertical surfaces along the box's edges. On them go jigs, FIXED arms, sensors and cameras,
by a bolt pattern on the hole grid. So a cell is put together from options:

    surfaces         the floor, and any of the four sides, each a hole grid
    side gantries    on none, some or all of the sides (none / partial / full)
    top gantry       there or not; when there, as described before (XY, rotating plate, z hoists), because that is
                     what gives the most lift
    mounts           jigs, fixed arms, sensors, cameras bolted to the surfaces

and the same assembly is screened against several cells (compare()), each kept with its verdict, to find which mixes
can do it. The screening is ao_regions' level 0: a fixed arm is an arm whose shoulder is where its mount puts it.

Here too: where each hole is; whether a mount's bolt pattern fits the grid and collides with no other mount; and
what each bolt carries when a force and a moment act on the mount (an arm's reaction on a wall, a jig pressed
on), by the elastic bolt-group method:

    tension_i = F_n / N + beta a_i + gamma b_i                         (a, b: the bolt's place from the pattern's
    shear_i   = | F_in-plane / N + M_n x r_i / sum(r^2) |               centre, along the surface's u and v)

with beta, gamma such that the tensions balance the moment: sum(t b) = M_u, -sum(t a) = M_v. For a pattern symmetric
about u and v that is M_u b_i / sum(b^2) - M_v a_i / sum(a^2); otherwise the pattern's product sum(a b) is part of it.

with F_n the pull away from the surface, M_u / M_v the moments about u and v, M_n the twist about the normal. It
takes the pattern as rigid and turning about its centre: prying, the plate's own bending and the compressed contact
patch are NOT modelled, and that is said. A bolt's allowable tension and shear are stated with their basis or the
answer is unknown; nothing is assumed.

Positions in mm, z up; forces N, moments N m. Pure: numbers in, dicts out.
"""
import math

import numpy as np

from assembly_orchestrator.custom import ao_regions as R

EPS = 1e-9
HOLES = ('threaded', 'through')
MOUNT_KINDS = ('jig', 'vice', 'arm', 'sensor', 'camera', 'rail')
SIDES = ('x-', 'x+', 'y-', 'y+')
NOT_MODELLED = ('prying and the bending of the mounted plate', 'the compressed contact patch (the pattern is taken to turn '
                'about its centre)', 'bolt preload and friction between the faces')


def _fin(what, v):
    """A number, or numbers, that are finite -> as a float array. (A comparison with a NaN is always False, so a check
    written with `>` would pass it.)"""
    a = np.asarray(v, float)
    if not np.all(np.isfinite(a)):
        raise ValueError('%s: not a finite number (%r)' % (what, v))
    return a


def _unit(v):
    v = _fin('a direction', v)
    n = float(np.linalg.norm(v))
    if n < EPS:
        raise ValueError('a direction of zero length')
    return v / n


def _count(what, v):
    if isinstance(v, bool) or not isinstance(v, int) or v < 1:
        raise ValueError('%s: a whole number, 1 or more' % what)
    return v


def surface(name, origin_mm, u, v, cols, rows, pitch_mm, hole_kind, thread='', bolt_tension_n=None, bolt_shear_n=None, basis=''):
    """A flat surface with a square hole grid. origin_mm: hole (0, 0); u, v: the grid's two directions (at right
    angles); the mounting side is u x v (out of the surface, into the work space). hole_kind: threaded (a screw from
    the front) or through (bolted from behind). bolt_tension_n / bolt_shear_n: what ONE bolt in one hole may carry,
    with `basis` saying where that comes from; None = not known."""
    u, v = _unit(u), _unit(v)
    if abs(float(u @ v)) > 1e-9:
        raise ValueError("surface '%s': u and v are not at right angles" % name)
    if hole_kind not in HOLES:
        raise ValueError("surface '%s': hole_kind is one of %s" % (name, ', '.join(HOLES)))
    if not isinstance(pitch_mm, (int, float)) or isinstance(pitch_mm, bool) or not 0 < pitch_mm < float('inf'):
        raise ValueError("surface '%s': state the hole pitch (mm)" % name)
    _fin("surface '%s': origin_mm" % name, origin_mm)
    for k_, a_ in (('bolt_tension_n', bolt_tension_n), ('bolt_shear_n', bolt_shear_n)):
        if a_ is not None and (isinstance(a_, bool) or not float(_fin("surface '%s': %s" % (name, k_), a_)) >= 0):
            raise ValueError("surface '%s': %s is 0 or more, or None for not known" % (name, k_))
    n = np.cross(u, v)
    return dict(name=name, origin_mm=list(np.asarray(origin_mm, float)), u=u.tolist(), v=v.tolist(), normal=n.tolist(),
                cols=_count('cols', cols), rows=_count('rows', rows), pitch_mm=float(pitch_mm), hole_kind=hole_kind,
                thread=thread, bolt_tension_n=bolt_tension_n, bolt_shear_n=bolt_shear_n, basis=basis,
                face='floor' if n[2] > 1 - 1e-9 else 'ceiling' if n[2] < -1 + 1e-9 else 'wall' if abs(n[2]) < 1e-9 else 'inclined')


def hole_mm(srf, i, j):
    if not (0 <= i < srf['cols'] and 0 <= j < srf['rows']):
        raise ValueError("surface '%s' has no hole (%d, %d): its grid is %d x %d" % (srf['name'], i, j, srf['cols'], srf['rows']))
    return (np.asarray(srf['origin_mm']) + i * srf['pitch_mm'] * np.asarray(srf['u']) + j * srf['pitch_mm'] * np.asarray(srf['v'])).tolist()


def mount(name, kind, surface_name, at, pattern, quarter_turns=0, basis=''):
    """Something bolted to a surface. at: the hole (i, j) its pattern starts from; pattern: the holes it uses, as
    (di, dj) steps of the grid; quarter_turns: the pattern turned by that many quarter turns about `at`."""
    if kind not in MOUNT_KINDS:
        raise ValueError("mount '%s': kind is one of %s" % (name, ', '.join(MOUNT_KINDS)))
    pat = [(int(a), int(b)) for a, b in pattern]
    if not pat or len(set(pat)) != len(pat):
        raise ValueError("mount '%s': state its bolt pattern, each hole once" % name)
    return dict(name=name, kind=kind, surface=surface_name, at=(int(at[0]), int(at[1])), pattern=pat,
                quarter_turns=int(quarter_turns) % 4, basis=basis)


def _holes(m):
    out = []
    for a, b in m['pattern']:
        for _ in range(m['quarter_turns']):
            a, b = -b, a
        out.append((m['at'][0] + a, m['at'][1] + b))
    return out


def layout(surfaces, mounts):
    """Do the mounts fit? -> dict(ok, placed {mount: dict(surface, kind, holes, positions_mm, centre_mm, normal)},
    conflicts [words]). A mount off its grid, on an unknown surface, or on a hole another mount uses is a conflict;
    the others are still placed."""
    by = {s['name']: s for s in surfaces}
    used, placed, conflicts = {}, {}, []
    twice = sorted({s['name'] for s in surfaces if sum(1 for x in surfaces if x['name'] == s['name']) > 1})
    if twice:
        raise ValueError('two surfaces share a name (%s): a mount could not say which it is on' % ', '.join(twice))
    twice = sorted({m['name'] for m in mounts if sum(1 for x in mounts if x['name'] == m['name']) > 1})
    if twice:
        raise ValueError('two mounts share a name (%s): one would take the place of the other' % ', '.join(twice))
    for m in mounts:
        s = by.get(m['surface'])
        if s is None:
            conflicts.append("mount '%s' names surface '%s', which this cell does not have" % (m['name'], m['surface']))
            continue
        hs = _holes(m)
        off = [h for h in hs if not (0 <= h[0] < s['cols'] and 0 <= h[1] < s['rows'])]
        if off:
            conflicts.append("mount '%s' needs hole %s, off the %d x %d grid of '%s'" % (m['name'], off[0], s['cols'], s['rows'], s['name']))
            continue
        taken = [(h, used[(s['name'], h)]) for h in hs if (s['name'], h) in used]
        if taken:
            conflicts.append("mount '%s' needs hole %s of '%s', which '%s' uses" % (m['name'], taken[0][0], s['name'], taken[0][1]))
            continue
        for h in hs:
            used[(s['name'], h)] = m['name']
        pos = [hole_mm(s, *h) for h in hs]
        placed[m['name']] = dict(surface=s['name'], kind=m['kind'], holes=hs, positions_mm=pos,
                                 centre_mm=np.mean(np.asarray(pos), axis=0).tolist(), normal=list(s['normal']))
    return dict(ok=not conflicts, placed=placed, conflicts=conflicts)


def bolt_loads(srf, placed, force_n, moment_nm):
    """What each bolt of one placed mount carries. force_n: the force ON the mount (world axes); moment_nm: the moment
    on it about the pattern's centre (world axes). -> dict(verdict ok | overloaded | cannot | unknown, bolts [dict(hole,
    tension_n, shear_n)], worst_tension_n, worst_shear_n, why, method, not_modelled). Tension below 0 is a bolt pressed
    onto the surface (it carries none)."""
    u, v, n = (np.asarray(srf[k], float) for k in ('u', 'v', 'normal'))
    base = dict(method='elastic bolt group about the pattern\'s centre', not_modelled=list(NOT_MODELLED))
    F, M = np.asarray(force_n, float), np.asarray(moment_nm, float)
    if not (np.all(np.isfinite(F)) and np.all(np.isfinite(M))):
        return dict(base, verdict='unknown', bolts=[], worst_tension_n=None, worst_shear_n=None,
                    why='the force or moment on the mount is not a finite number: nothing is known of its bolts')
    for k_ in ('bolt_tension_n', 'bolt_shear_n'):
        if srf.get(k_) is not None:
            _fin("surface '%s': %s" % (srf.get('name'), k_), srf[k_])
    P = _fin('the bolts\' positions', placed['positions_mm']) / 1000.0
    c = P.mean(axis=0)
    a, b = (P - c) @ u, (P - c) @ v
    N = len(P)
    saa, sbb, sab = float(a @ a), float(b @ b), float(a @ b)
    Mu, Mv, Mn, Fn = float(M @ u), float(M @ v), float(M @ n), float(F @ n)
    why = []
    # tension as a plane over the pattern, t = Fn / N + beta a + gamma b, in balance with the moment: sum(t b) = Mu and
    # -sum(t a) = Mv. The pattern's product sum(a b) is part of it: left out, a pattern that is not symmetric about u and v
    # gets tensions that are not in balance, and bolts on one slanted line seem to carry any moment with no load at all.
    A2 = np.array([[sab, sbb], [-saa, -sab]])
    rhs = np.array([Mu, Mv])
    bg, *_ = np.linalg.lstsq(A2, rhs, rcond=None)
    if float(np.linalg.norm(A2 @ bg - rhs)) > 1e-9 * max(1.0, float(np.linalg.norm(rhs))):
        why.append('the bolts lie on one line (or there is one bolt): they cannot carry this moment across that line')
    if abs(Mn) > EPS and saa + sbb < EPS:
        why.append('one bolt cannot carry a twist about the normal')
    if why:
        return dict(base, verdict='cannot', bolts=[], worst_tension_n=None, worst_shear_n=None, why='; '.join(why))
    bolts = []
    for k in range(N):
        t = Fn / N + bg[0] * a[k] + bg[1] * b[k]
        sh = np.array([float(F @ u), float(F @ v)]) / N
        if saa + sbb > EPS:
            sh = sh + Mn * np.array([-b[k], a[k]]) / (saa + sbb)
        bolts.append(dict(hole=placed['holes'][k], tension_n=float(t), shear_n=float(np.linalg.norm(sh))))
    wt, ws = max(max(x['tension_n'] for x in bolts), 0.0), max(x['shear_n'] for x in bolts)
    at, as_ = srf.get('bolt_tension_n'), srf.get('bolt_shear_n')
    if (wt > EPS and at is None) or (ws > EPS and as_ is None):
        verdict, w = 'unknown', 'what one bolt in this surface may carry is not stated'
    elif (at is not None and wt > at) or (as_ is not None and ws > as_):
        verdict, w = 'overloaded', 'worst bolt: %.1f N tension (allowed %s), %.1f N shear (allowed %s)' % (wt, at, ws, as_)
    else:
        verdict, w = 'ok', ''
    return dict(base, verdict=verdict, bolts=bolts, worst_tension_n=wt, worst_shear_n=ws, why=w)


def cell(name, surfaces=(), mounts=(), side_gantries=None, top_gantry=None, others=(), basis=''):
    """One mix of options. side_gantries: {side (x-, x+, y-, y+): [ao_regions elements on that side's track]};
    top_gantry: its ao_regions elements (gantry, hoists) or None; others: further elements (lifts from below)."""
    sg = dict(side_gantries or {})
    wrong = sorted(set(sg) - set(SIDES))
    if wrong:
        raise ValueError("cell '%s': a side is one of %s (not %s)" % (name, ', '.join(SIDES), ', '.join(wrong)))
    return dict(name=name, surfaces=list(surfaces), mounts=list(mounts), side_gantries=sg,
                top_gantry=list(top_gantry) if top_gantry else None, others=list(others), basis=basis)


def elements(c, arms=None, fixtures=None):
    """The cell as ao_regions elements, for the feasibility ladder. arms: {mount name: dict(shoulder_offset_mm (how far
    out of the surface, along its normal, the shoulder sits), r_out_mm, pitch_rating_nm, and optionally r_in_mm,
    z_min_mm, rating_kind, tools, basis)} for every mount of kind arm; fixtures: {mount name: dict(size_mm (along u, v,
    out of the surface), tools, basis)} for every jig or vice. A mount whose figures are not given is refused, never
    guessed. -> dict(ok, elements, summary, conflicts)"""
    lay = layout(c['surfaces'], c['mounts'])
    by = {s['name']: s for s in c['surfaces']}
    out = []
    kinds = {m['name']: m['kind'] for m in c['mounts']}
    # figures for a name this cell does not have are left alone (one set of figures serves several cells in compare());
    # figures of the WRONG KIND for a mount it does have are a mistake
    stray = sorted([k for k in (arms or {}) if k in kinds and kinds[k] != 'arm'] + [k for k in (fixtures or {}) if k in kinds and kinds[k] not in ('jig', 'vice')])
    if stray:
        raise ValueError('figures given for %s, which this cell has as another kind of mount' % ', '.join(stray))
    for m in c['mounts']:
        p = lay['placed'].get(m['name'])
        if p is None:
            continue
        s = by[p['surface']]
        centre, n = np.asarray(p['centre_mm'], float), np.asarray(s['normal'], float)
        if m['kind'] == 'arm':
            a = (arms or {}).get(m['name'])
            if a is None:
                raise ValueError("arm mount '%s': its arm's figures are not given" % m['name'])
            for k in ('shoulder_offset_mm', 'r_out_mm'):
                if a.get(k) is None:
                    raise ValueError("arm mount '%s' does not state %s" % (m['name'], k))
            for k in ('shoulder_offset_mm', 'r_out_mm', 'pitch_rating_nm', 'r_in_mm', 'z_min_mm'):
                if a.get(k) is not None:
                    _fin("arm mount '%s': %s" % (m['name'], k), a[k])
            out.append(R.arm(m['name'], (centre + a['shoulder_offset_mm'] * n).tolist(), a['r_out_mm'], a.get('pitch_rating_nm'),
                             a.get('r_in_mm', 0.0), a.get('z_min_mm'), a.get('rating_kind', ''), a.get('tools', ()),
                             a.get('basis', '') or 'fixed on %s (%s)' % (s['name'], s['face'])))
        elif m['kind'] in ('jig', 'vice'):
            f = (fixtures or {}).get(m['name'])
            if f is None or f.get('size_mm') is None:
                raise ValueError("%s mount '%s': its size is not given" % (m['kind'], m['name']))
            su, sv, sn = _fin("%s mount '%s': size_mm" % (m['kind'], m['name']), f['size_mm'])
            corners = [centre + x * np.asarray(s['u']) + y * np.asarray(s['v']) + z * n
                       for x in (-su / 2.0, su / 2.0) for y in (-sv / 2.0, sv / 2.0) for z in (0.0, sn)]
            out.append(R.fixture(m['name'], m['kind'], np.min(corners, axis=0).tolist(), np.max(corners, axis=0).tolist(),
                                 f.get('tools', ()), f.get('basis', '') or 'bolted to %s' % s['name']))
    for side in SIDES:
        out += [dict(e) for e in c['side_gantries'].get(side, ())]
    out += [dict(e) for e in (c['top_gantry'] or ())] + [dict(e) for e in c['others']]
    with_g = [s for s in SIDES if c['side_gantries'].get(s)]
    summary = dict(side_gantry='none' if not with_g else 'full' if len(with_g) == len(SIDES) else 'partial', sides_with_gantry=with_g,
                   top_gantry=bool(c['top_gantry']), surfaces={s['name']: s['face'] for s in c['surfaces']},
                   fixed_arms=sorted(m['name'] for m in c['mounts'] if m['kind'] == 'arm' and m['name'] in lay['placed']),
                   jigs=sorted(m['name'] for m in c['mounts'] if m['kind'] in ('jig', 'vice') and m['name'] in lay['placed']))
    return dict(ok=lay['ok'], elements=out, summary=summary, conflicts=lay['conflicts'], placed=lay['placed'])


def compare(actions, cells, arms=None, fixtures=None, factor=R.STATIC):
    """The same assembly screened against several cells (ao_regions level 0), every result kept. arms / fixtures:
    {cell name: the dicts elements() takes}. A cell whose mounts do not fit is not screened: its conflicts are its
    answer. -> [dict(cell, summary, verdict, infeasible, unknown, conflicts)]"""
    rows = []
    for c in cells:
        e = elements(c, (arms or {}).get(c['name']), (fixtures or {}).get(c['name']))
        if not e['ok']:
            rows.append(dict(cell=c['name'], summary=e['summary'], verdict='does-not-fit', infeasible=[], unknown=[], conflicts=e['conflicts']))
            continue
        sc = R.screen_assembly(actions, e['elements'], factor)
        rows.append(dict(cell=c['name'], summary=e['summary'], verdict=sc['verdict'], infeasible=sc['infeasible'],
                         unknown=sc['unknown'], conflicts=[], screen=sc))
    return rows
