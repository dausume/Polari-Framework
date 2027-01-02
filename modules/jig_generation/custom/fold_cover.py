"""
@module jig_generation.custom.fold_cover

A SOFT FOLDING COVER for a gap that opens and closes round a joint (Dustin 2027-01-02: "a lightweight cover guard that is 3D printed ... which is flexible and collapses with it as needed").
One zigzag of thin leaves round the joint's axis, the same all along that axis, so it prints standing, without supports. A bead at each end slides into a groove of the part that carries it: no screws.

Drawn in mm round the axis z, angles in degrees from the fixed end. The leaves keep their length, so the outer folds move out a little as it closes; the inner folds stay at inner_r_mm.
It is a cover, not a lock: a hard push moves it aside. How many bends the folds last is NOT known and never said to pass: a test on the print decides.
"""
import json
import math

from jig_generation.custom.arm_tools import _box, _cut, _cyl, _fuse, _num, _prism, knobs
from polariNoCode.analysis_calls import read_only

VERSION = 'jgn-foldcover-1'
#: as drawn for the wrist of our arm: closes to 50 - and opens to 50 degrees beyond straight
FOLD_COVER = dict(inner_r_mm=25.75, outer_r_mm=33.0, long_mm=16.4, closed_deg=35.3, open_deg=135.3, leaves=10, leaf_mm=0.6, bead_r_mm=1.5, bead_at_mm=29.6, neck_deg=6.1, air_mm=0.3, groove_play_mm=0.25, slot_mm=1.3, holder_mm=[7.3, 4.6], material='tpu-mdi',
                  hinge_long_mm=1.5, holder_bar_mm=[30.0, 12.0])
NOT_MODELLED = ['how many bends the folds last', 'what a push from outside does', 'how the soft leaves bulge', 'the print: single thin walls of soft plastic']


def folds(k, deg):
    """-> (degrees a leaf, outer radius now, corner points) with the ends `deg` apart"""
    n, ri, rb = int(k['leaves']), k['inner_r_mm'], k['bead_at_mm']
    pol = lambda r, a: (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))  # noqa: E731
    each = lambda w: (w - 2 * k['neck_deg']) / n  # noqa: E731
    c0 = math.cos(math.radians(each(k['open_deg'])))
    leaf2 = ri ** 2 + k['outer_r_mm'] ** 2 - 2 * ri * k['outer_r_mm'] * c0
    d = each(deg)
    c = math.cos(math.radians(d))
    ro = ri * c + math.sqrt((ri * c) ** 2 - ri ** 2 + leaf2)
    return d, ro, [pol(rb, 0.0), pol(rb, k['neck_deg'])] + [pol(ro if i % 2 else ri, k['neck_deg'] + d * (i + .5)) for i in range(n)] + [pol(rb, deg - k['neck_deg']), pol(rb, deg)]


def band(P, t, n=6):
    """corners of a line of thickness 2 t through the points P: sharp inside each fold, round outside"""
    def side(Q):                                                                       # the left side, walking along Q
        o = []
        U = [((q[0] - p[0]) / math.dist(p, q), (q[1] - p[1]) / math.dist(p, q)) for p, q in zip(Q, Q[1:])]
        o.append((Q[0][0] - U[0][1] * t, Q[0][1] + U[0][0] * t))
        for p, u, v in zip(Q[1:], U, U[1:]):
            turn = math.atan2(u[0] * v[1] - u[1] * v[0], u[0] * v[0] + u[1] * v[1])
            if turn >= 0:                                                              # bends to the left: the two lines cut each other here
                m = t / math.cos(turn / 2)
                a = math.atan2(u[0], -u[1]) + turn / 2
                o.append((p[0] + m * math.cos(a), p[1] + m * math.sin(a)))
            else:
                a = math.atan2(u[0], -u[1])
                o += [(p[0] + t * math.cos(a + turn * i / n), p[1] + t * math.sin(a + turn * i / n)) for i in range(n + 1)]
        o.append((Q[-1][0] - U[-1][1] * t, Q[-1][1] + U[-1][0] * t))
        return o
    return side(P) + side(P[::-1])


def solid(k, deg):
    P, h = folds(k, deg)[2], k['long_mm']
    return _fuse([_prism(band(P, k['leaf_mm'] / 2), 0.0, h), _cyl(k['bead_r_mm'], h, (*P[0], 0.0)), _cyl(k['bead_r_mm'], h, (*P[-1], 0.0))])


def angle(P, i):
    a, b = (math.atan2(P[j][1] - P[i][1], P[j][0] - P[i][0]) for j in (i - 1, i + 1))
    w = abs(math.degrees(a - b)) % 360
    return min(w, 360 - w)


@read_only
def fold_cover(manager=None, inner_r_mm='', outer_r_mm='', long_mm='', closed_deg='', open_deg='', leaves='', leaf_mm='', material='', knobs_json=''):
    """analysis jgn-fold-cover"""
    try:
        given = json.loads(knobs_json) if isinstance(knobs_json, str) and knobs_json.strip() else dict(knobs_json or {})
    except ValueError:
        return dict(ok=False, error='knobs_json is a JSON object')
    if set(given) - set(FOLD_COVER):
        return dict(ok=False, error='no such knob: %s' % sorted(set(given) - set(FOLD_COVER)))
    k = dict(knobs(manager, 'FOLD-COVER', FOLD_COVER, VERSION), **given)
    k.update({n: v for n, v in (('inner_r_mm', _num(inner_r_mm)), ('outer_r_mm', _num(outer_r_mm)), ('long_mm', _num(long_mm)), ('closed_deg', _num(closed_deg)), ('open_deg', _num(open_deg)), ('leaves', _num(leaves)), ('leaf_mm', _num(leaf_mm))) if v is not None})
    k['material'] = material or k['material']
    if not (0 < k['inner_r_mm'] < k['bead_at_mm'] < k['outer_r_mm']) or k['leaf_mm'] <= 0 or k['long_mm'] <= 0:
        return dict(ok=False, error='the beads (bead_at_mm) must lie between the inner and the outer folds, and sizes be above 0')
    if k['leaves'] < 2 or k['leaves'] % 2 or not 2 * k['neck_deg'] < k['closed_deg'] < k['open_deg'] <= 300:
        return dict(ok=False, error='an even number of leaves, and closed_deg (more than both necks, %.3g) below open_deg (300 at most)' % (2 * k['neck_deg']))
    shut, wide, mid = (folds(k, a) for a in (k['closed_deg'], k['open_deg'], (k['closed_deg'] + k['open_deg']) / 2))
    room = k['inner_r_mm'] * math.radians(shut[0])
    air = room - k['leaf_mm']
    i = len(mid[2]) // 2
    A = max(([angle(f[2], j) for f in (shut, mid, wide)] for j in (i, i + 1)), key=lambda q: q[2] - q[0])          # the outer folds open further than the inner ones
    bend = math.radians(max(abs(A[2] - A[1]), abs(A[1] - A[0])))
    strain = k['leaf_mm'] * bend / (2 * k['hinge_long_mm'])
    fits = 'passes' if air >= k['air_mm'] else 'fails'
    a, b = k['holder_bar_mm']
    g, s, (deep, thick) = k['bead_r_mm'] + k['groove_play_mm'], k['slot_mm'] / 2, k['holder_mm']
    holder = _cut(_box(-deep / 2, deep / 2 + a, -thick / 2, thick / 2, 0.0, k['long_mm'] + 2.0), _cyl(g, k['long_mm'] + 5.0, (0, 0, 2.0)), _box(-s, s, 0.0, thick, 2.0, k['long_mm'] + 5.0))
    return dict(ok=True, version=VERSION, verdict='fails' if fits == 'fails' else 'unknown', knobs=k,
                checks=dict(folds_up=dict(verdict=fits, leaves_apart_mm=room, air_mm=air, why='inside, where the leaves come nearest'),
                            life=dict(verdict='unknown', strain_in_the_fold=strain, bends_deg=[round(v, 1) for v in A], why='strain worked out for a fold %.3g mm long, ASSUMED; nothing states how many such bends printed %s lasts: bend a print by hand or machine until it cracks' % (k['hinge_long_mm'], k['material']))),
                leaf_long_mm=math.dist(*wide[2][2:4]), outer_r_mm=dict(closed=shut[1], open=wide[1]),
                parts=dict(cover=dict(quantity=1, material=k['material'], spec=solid(k, (k['closed_deg'] + k['open_deg']) / 2)), **{'test holder': dict(quantity=2, material='petg', spec=holder)}), made='standing on its edge, no supports, half open, so that the folds are bent equally far both ways', not_modelled=NOT_MODELLED)
