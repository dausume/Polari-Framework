"""
@module mech_fasteners.custom.bit_solid

A tool bit as rings (ring_solid): a tip (a screw's drive, or a fluted cutter), an optional round neck, and a shank of any shape
and size (hexagon, round, square) with what a holder grips it by (a detent groove, a flat for a set screw, a keyway).

Frame: the tip's end is z = 0 and the shank runs along -z, so a bit placed at a screw's drive face points the right way.
"""
import math

import numpy as np

from mech_fasteners.custom import profiles as PF
from mech_fasteners.custom.ring_solid import ring, uniform
from mech_fasteners.custom.screw_solid import drive_rings, recess_section

SHANK_SHAPES = ('hex', 'round', 'square')


def shank_section(s, cut=''):
    """the section of a shank, or of one of its cuts: '' | groove | flat | keyway"""
    d = s['size_mm']
    if s['shape'] not in SHANK_SHAPES:
        raise ValueError('no shank of shape %r (%s)' % (s['shape'], ', '.join(SHANK_SHAPES)))
    if cut in ('flat', 'keyway') and s['shape'] != 'round':
        raise ValueError('a %s is cut in a round shank, not in a %s one' % (cut, s['shape']))
    if cut == 'flat':
        return PF.round_flat(d, s['flat']['depth_mm'])
    if cut == 'keyway':
        return PF.round_keyway(d, s['keyway']['width_mm'], s['keyway']['depth_mm'])
    base = {'hex': PF.hexagon, 'round': PF.circle, 'square': PF.square}[s['shape']](d)
    if cut == 'groove':
        g = s['groove']['d_mm'] / 2.0
        return lambda n: (base(n)[0], np.minimum(base(n)[1], g))
    return base


def cuts_of(s):
    return [k for k in ('groove', 'flat', 'keyway') if s.get(k)]


def shank_rings(s, z, n):
    """rings from z down to the shank's end"""
    th, r = shank_section(s)(n)
    z_end = z - s['length_mm']
    out, spans = [ring(r, z, n, th)], []
    for k in cuts_of(s):
        q = s[k]
        mid, w = z_end + q['from_end_mm'], q['length_mm'] / 2.0
        side = (r.max() - q['d_mm'] / 2.0) if k == 'groove' else 0.0     # a groove's sides are drawn at 45 degrees
        if side < 0:
            raise ValueError('a groove %.4g mm across leaves a %.4g mm shank whole' % (q['d_mm'], s['size_mm']))
        if mid + w + side > z + 1e-9 or mid - w - side < z_end - 1e-9:
            raise ValueError('the %s does not fit in a shank of %.4g mm' % (k, s['length_mm']))
        spans.append((mid + w + side, mid - w - side, k, mid, w))
    spans.sort(reverse=True)
    if any(a[1] < b[0] - 1e-9 for a, b in zip(spans, spans[1:])):
        raise ValueError('two cuts of the shank overlap: %s' % ', '.join(x[2] for x in spans))
    for hi, lo, k, mid, w in spans:
        tc, rc = shank_section(s, k)(n)
        if k == 'groove':
            out += [ring(r, hi, n, th), ring(rc, mid + w, n, tc), ring(rc, mid - w, n, tc), ring(r, lo, n, th)]
        else:                                                            # square ends; the round first sampled at the cut's angles
            full = np.full(n, s['size_mm'] / 2.0)
            out += [ring(r, hi, n, th), ring(full, hi, n, tc), ring(rc, hi, n, tc), ring(rc, lo, n, tc),
                    ring(full, lo, n, tc), ring(r, lo, n, th)]
    c = s.get('chamfer_mm') or 0.0
    if c:
        out += [ring(r, z_end + c, n, th), ring(np.minimum(r, r.max() - c), z_end, n, th)]
    else:
        out.append(ring(r, z_end, n, th))
    return out


def cutter_rings(t, n):
    """a fluted cutter from its shoulder (z = 0) to its end: the outline turned along the helix; the end flat, or a point of
    point_deg (included angle)"""
    f = PF.fluted(t['d_mm'], t['core_mm'], int(t['flutes']), t['land_share'], t['face_share'])
    th, r = f(n)
    L, R = t['length_mm'], t['d_mm'] / 2.0
    turn = math.tan(math.radians(t.get('helix_deg') or 0.0)) / R                    # rad per mm
    steps = max(1, int(math.ceil(abs(turn) * L / math.radians(360.0 / n))))
    cone = t.get('point_deg')
    tall = R / math.tan(math.radians(cone / 2.0)) if cone else 0.0
    if tall >= L:
        raise ValueError('the point is longer than the cutter')
    out = []
    for i in range(steps + 1):
        z = L * i / steps
        out.append(ring(r, np.minimum(z, L - tall * r / R) if cone else z, n, th + turn * z))
    out.append(ring(r * 0.02, L if not cone else L - 0.02 * tall, n, out[-1]['th']))
    return out


def tip_section(t, x=0.0):
    """the section of a tip: of a drive x mm behind its wing plane (phillips), or of a cutter"""
    if t['kind'] == 'cutter':
        return PF.fluted(t['d_mm'], t['core_mm'], int(t['flutes']), t['land_share'], t['face_share'])
    return recess_section(t, -abs(t.get('gap_mm') or 0.0), x)


def bit_rings(p, n):
    """p: tip {kind, ..., length_mm}, neck_d_mm, neck_length_mm, shank {shape, size_mm, length_mm, chamfer_mm, groove {d_mm,
    length_mm, from_end_mm}, flat {depth_mm, length_mm, from_end_mm}, keyway {width_mm, depth_mm, length_mm, from_end_mm}}"""
    t, s = p['tip'], p['shank']
    if t['kind'] == 'cutter':
        fwd = cutter_rings(t, n)
        for q in fwd:
            q['z'] = q['z'] - t['length_mm']
    else:
        fwd = drive_rings(t, t['length_mm'], -t['length_mm'], +1, n, gap=-abs(t.get('gap_mm') or 0.0))
    z, tip_r = -t['length_mm'], fwd[0]['r'].max()
    out = []
    nd, nl = p.get('neck_d_mm'), p.get('neck_length_mm') or 0.0
    th, rs = shank_section(s)(n)
    big = tip_r
    if nd:
        if nd / 2 < tip_r - 1e-9 and t['kind'] != 'cutter':
            raise ValueError('a neck of %.4g mm is thinner than the tip (%.4g mm across its points)' % (nd, 2 * tip_r))
        out += [ring(nd / 2, z, n), ring(nd / 2, z - nl, n)]
        z -= nl
        big = nd / 2
    if rs.max() > big + 1e-9:                               # a 45 degree shoulder up to the shank's corners
        out += [ring(np.minimum(rs, big), z, n, th), ring(rs, z - (rs.max() - big), n, th)]
        z -= rs.max() - big
    out += shank_rings(s, z, n)
    rings = out[::-1] + fwd                                 # from the shank's end (lowest z) to the tip
    reach = max(q['z'].max() for q in rings)                # an end cone belongs to the tip: its point is z = 0
    for q in rings:
        q['z'] = q['z'] - reach
    return rings
