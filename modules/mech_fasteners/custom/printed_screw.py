"""
@module mech_fasteners.custom.printed_screw

What a screw printed in plastic holds (Dustin 2026-12-30: a small shelving unit in printed PLA only, "all screws and threads
printed", M6 or M8, "tolerances, infill amount, infill pattern and the specific PLA product accounted for").

A printed body is walls round an infill, in layers. Two ways to print a screw:
  lying      its axis in the layers: pulled along the strands
  standing   its axis across the layers: pulled layer from layer

Ways it gives way, each with its own figure; the lowest counts:
  core          the core at the thread's root pulls apart: strength in that direction x the area that is really there / the
                notch factor of the thread root
  strip         the thread shears off along the screw, over the engaged length (the weaker of screw and nut)
  head          the head shears off round the shank
  twist         tightening: the core turns off, or the recess is crushed by the driver
Short time is a pull test's few minutes. Long time uses the stress its material is known to carry for years; where nothing
states that, the long-time figure is unknown and never taken from the short one.

mm, N, N m, MPa. MODEL, NOT MEASURED: a test of one printed pair replaces it.
"""
import math

SQ3 = math.sqrt(3.0)
WAYS = ('lying', 'standing')


def thread_dims(d, pitch, gap):
    """the basic 60 degree profile with the gap taken half off the screw and half out of the nut (on the diameter)"""
    H = SQ3 / 2.0 * pitch
    if gap < 0 or gap >= H:
        raise ValueError('a gap of %.3g mm does not suit a pitch of %.3g mm' % (gap, pitch))
    d1 = d - 1.25 * H                                                    # minor diameter of the basic profile
    return dict(d=d - gap / 2.0, pitch=pitch, d2=d - 0.75 * H - gap / 2.0, root=d1 - gap / 2.0,
                nut_minor=d1 + gap / 2.0, nut_major=d + gap / 2.0, nut_d2=d - 0.75 * H + gap / 2.0)


def filled_area(d, walls, line_mm, infill, infill_share):
    """area that carries, of a round section printed with `walls` lines round an infill (0 to 1). infill_share: how much of
    its own share the infill carries, against solid (1 = all of it, 0 = nothing: the walls alone)"""
    ring = min(walls * line_mm, d / 2.0)
    inner = d - 2.0 * ring
    whole = math.pi / 4.0 * d * d
    core = math.pi / 4.0 * inner * inner
    fill = 1.0 if infill >= 1.0 else infill * infill_share
    return dict(area=whole - core + core * fill, whole=whole, solid_share=(whole - core + core * fill) / whole,
                ring_mm=ring)


def strip_areas(t, engaged):
    """shear areas of the screw's and the nut's thread over the engaged length (Machinery's Handbook form, as
    mech.custom.fastening.thread_strip_area, with the gap in it)"""
    n = engaged / t['pitch']
    tan30 = 1.0 / SQ3
    screw = math.pi * n * t['nut_minor'] * (t['pitch'] / 2.0 + tan30 * (t['d2'] - t['nut_minor']))
    nut = math.pi * n * t['d'] * (t['pitch'] / 2.0 + tan30 * (t['d'] - t['nut_d2']))
    return dict(screw=screw, nut=nut)


def torque_per_newton(t, mu_thread, mu_head, head_mean_d):
    """torque that raises one newton of clamp force, N mm: the thread's slope, its friction, the head's friction"""
    slope = t['pitch'] / (2.0 * math.pi)
    rub = mu_thread * t['d2'] / 2.0 / math.cos(math.radians(30.0))
    return dict(slope=slope, thread=rub, head=mu_head * head_mean_d / 2.0, all=slope + rub + mu_head * head_mean_d / 2.0)


def holds(s, m, engaged):
    """s: the screw {d, pitch, gap, way, walls, line_mm, infill, infill_share, head_d, head_h, hole_d, recess {kind: hex, s, depth}}.
    m: strengths in MPa, None where nothing states them: pull (in the screw's own direction), shear_axis (along the screw:
    the thread and the head's rim), shear_twist (across it: the core turned off), crush, long_share (what part of the
    strength is carried for years), notch (>= 1), mu.
    -> each way it gives way with its force or torque, and the lowest"""
    if s['way'] not in WAYS:
        raise ValueError('a screw is printed %s, not %r' % (' or '.join(WAYS), s['way']))
    t = thread_dims(s['d'], s['pitch'], s['gap'])
    A = filled_area(t['root'], s['walls'], s['line_mm'], s['infill'], s['infill_share'])
    strip = strip_areas(t, engaged)
    mul = lambda *v: None if any(x is None for x in v) else math.prod(v)  # noqa: E731
    inv = lambda x: None if not x else 1.0 / x  # noqa: E731
    force = {'core': mul(A['area'], m.get('pull'), inv(m.get('notch'))),
             'strip': mul(min(strip.values()), m.get('shear_axis')),
             'head': mul(math.pi * t['root'] * _head_left(s), m.get('shear_axis'))}
    k = None if m.get('mu') is None else torque_per_newton(t, m['mu'], m['mu'], (s['head_d'] + s['hole_d']) / 2.0)
    r = t['root'] / 2.0
    ri = max(0.0, r - A['ring_mm'])
    fill = 1.0 if s['infill'] >= 1.0 else s['infill'] * s['infill_share']
    polar = math.pi / 2.0 * (r ** 4 - ri ** 4 * (1.0 - fill)) / r             # J / r of walls round the infill
    twist = {'core turns off': mul(polar, m.get('shear_twist'), inv(m.get('notch')), 1e-3)}
    if s.get('recess'):                                                  # none: turned by a wrench on the head
        twist['recess is crushed'] = mul(m.get('crush'), _recess(s), 1e-3)
    lowest = lambda q: (None, None) if any(v is None for v in q.values()) else min((v, n) for n, v in q.items())  # noqa: E731
    F, why_f = lowest(force)
    out = dict(thread=t, core=A, strip_mm2=strip, short_n=F, gives_way=why_f, forces=force, twists=twist,
               not_stated=sorted(n for n in ('pull', 'shear_axis', 'shear_twist', 'crush', 'notch', 'mu', 'long_share') if m.get(n) is None))
    out['long_n'] = mul(F, m.get('long_share'))
    if k is not None and F is not None:
        # tightening twists the core while it pulls: the torque that reaches the core is all but the head's rub
        into = (k['slope'] + k['thread'])
        off = twist['core turns off']
        limit = None
        if off is not None:
            limit = 1.0 / math.sqrt((1.0 / F) ** 2 + (into * 1e-3 / off) ** 2)
        T_f = None if limit is None else limit * k['all'] * 1e-3
        both = dict({k_: v for k_, v in twist.items() if k_ == 'recess is crushed'}, **{'the screw gives way as it is tightened': T_f})
        T, why_t = lowest(both)
        out.update(torque_per_n_nmm=k, breaking_torque_nm=T, torque_limited_by=why_t, clamp_at_break_n=limit)
    else:
        out.update(torque_per_n_nmm=k, breaking_torque_nm=None, torque_limited_by=None, clamp_at_break_n=None)
    return out


def _head_left(s):
    """height of head that must shear for the head to come off round the shank: all of it, or only the floor under a recess
    whose corners reach past the shank"""
    q = s.get('recess')
    if q and q['s'] * 2.0 / SQ3 >= s['d'] - 1.25 * SQ3 / 2.0 * s['pitch']:
        return max(0.0, s['head_h'] - q['depth'])
    return s['head_h']


def _recess(s):
    """torque per MPa of crushing on the leading half of every flat of a hexagon recess, mm3 (as holding.grip)"""
    q = s.get('recess')
    return None if not q else q['s'] ** 2 * q['depth'] / 4.0


def least_engagement(s, m):
    """the engaged length at which the thread is as strong as the core, mm, and in turns"""
    a, b = holds(s, m, 1.0), holds(s, m, 2.0)
    core, one = a['forces']['core'], a['forces']['strip']
    if core is None or one is None:
        return None
    per = b['forces']['strip'] - one
    return dict(mm=core / per, turns=core / per / s['pitch'], of_size=core / per / s['d'])
