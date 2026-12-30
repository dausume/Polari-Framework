"""
@module mech_fasteners.custom.screw_solid

A screw or a driver bit as rings (ring_solid), from plain dimensions in mm.

Screw frame, the same as the CAD worker's (mech.custom.freecad.assembly_worker): the head's bearing face is z = 0 with the
head above it at z < 0 and the shank along +z; a countersunk head has its flat top at z = 0 and its length includes the
head; a headless (set) screw starts at z = 0. The driver comes from -z.
Bit frame: the tip's end is z = 0 and the shank runs along -z, so a bit placed at a screw's drive face points the right way.

Thread: the 60 degree basic metric profile (crest flat P/8, root flat P/4, depth 5H/8), as mech.custom.threads.metric_basic;
no tolerance allowance and no root radius. The thread fades out over a stated number of pitches at the head end.
"""
import math

import numpy as np

from mech_fasteners.custom import profiles as PF
from mech_fasteners.custom.ring_solid import ring, uniform

SQ3 = math.sqrt(3.0)


def recess_section(drive, gap=0.0, x=0.0):
    """the cross-section of a drive grown by gap all round (mm; negative for a bit); a phillips one x mm behind the plane
    its wings start at (its source gives driver and recess their own sizes, so it takes no gap)"""
    k = drive['kind']
    if k == 'hex':
        return PF.hexagon(drive['across_flats_mm'] + 2 * gap)
    if k == 'six-lobe':
        return PF.six_lobe(drive['across_points_mm'] + 2 * gap, drive['across_valleys_mm'] + 2 * gap,
                           drive['lobe_radius_mm'] + gap)
    if k == 'phillips':
        return PF.phillips(drive, x)
    raise ValueError('no section for a drive of kind %r' % k)


def point_depth(drive):
    """how far the point of a phillips drive reaches past the plane its wings start at, mm"""
    return drive['g_mm'] / 2.0 * math.tan(math.radians(drive['point_deg']))


def phillips_depth(drive, mouth_d_mm):
    """depth of the recess whose wings are mouth_d_mm across at the head's surface, mm"""
    return (mouth_d_mm - drive['g_mm']) / 2.0 / math.tan(math.radians(drive['wing_deg'])) + point_depth(drive)


def drive_rings(drive, depth, z_mouth, down, n, gap=0.0):
    """rings from the mouth of the drive to its end, going `down` (+1 = +z), then a point on the axis. depth: for hex and
    six-lobe that of the straight walls (a cone of drive['end_cone_deg'], included angle, follows; none stated = flat);
    for phillips the whole depth to the point"""
    out = []
    if drive['kind'] == 'phillips':
        X = depth - point_depth(drive)
        if X <= 0:
            raise ValueError('a depth of %.4g mm is all point: the wings start %.4g mm up' % (depth, point_depth(drive)))
        tp = math.tan(math.radians(drive['point_deg']))
        for i in range(9):
            x = X * (1 - i / 8.0)
            th, r = PF.phillips(drive, x)(n)
            z = z_mouth + down * (X - x)
            out.append(ring(r, z if i < 8 else z + down * (drive['g_mm'] / 2.0 - r) * tp, n, th))
        out.append(ring(out[-1]['r'] * 0.02, z_mouth + down * depth * 1.0, n, out[-1]['th']))
        return out
    th, r = recess_section(drive, gap)(n)
    out += [ring(r, z_mouth, n, th), ring(r, z_mouth + down * depth, n, th)]
    cone = drive.get('end_cone_deg')
    rise = 0.0 if not cone else 1.0 / math.tan(math.radians(cone / 2.0))
    out.append(ring(r * 0.02, z_mouth + down * (depth + r.min() * rise), n, th))
    return out


def thread_cut(P, phase):
    """how far the basic profile lies inside the major radius at a phase (fraction of a pitch from a crest)"""
    H = SQ3 * P / 2
    p = np.mod(phase + 0.5, 1.0) - 0.5
    return np.clip(SQ3 * (np.abs(p) * P - P / 16.0), 0.0, 5 * H / 8.0)


def thread_rings(d, P, z0, z1, per_pitch, n, fade0=0.0, chamfer1=True, chamfer0=False):
    """threaded length from z0 to z1 (right hand, going +z). fade0: length at the z0 end over which the cut grows from
    nothing; chamfer: 45 degrees from the root radius outwards at that end"""
    th = uniform(n)
    count = max(2, int(math.ceil((z1 - z0) / P * per_pitch)))
    zs = z0 + (z1 - z0) * np.arange(count + 1) / count
    H = SQ3 * P / 2
    r_root = d / 2 - 5 * H / 8
    out = []
    for z in zs:
        cut = thread_cut(P, (z / P) - th / (2 * math.pi))
        if fade0 > 0 and z < z0 + fade0:
            cut = cut * (z - z0) / fade0
        r = d / 2 - cut
        if chamfer1:
            r = np.minimum(r, r_root + (z1 - z))
        if chamfer0:
            r = np.minimum(r, r_root + (z - z0))
        out.append(ring(r, z, n))
    return out


def screw_rings(p, n, per_pitch):
    """p: d, P, L, thread_length (mm), head {form, ...}, drive {...} or None, drive_depth, fade_pitches"""
    d, P, L = p['d'], p['P'], p['L']
    head, drive = p['head'], p.get('drive')
    form = head['form']
    th = uniform(n)
    top, up = [], 0.0                                        # rings of the head, from its rim inwards, then its underside
    if form == 'cap':
        k, R, c = head['k'], head['dk'] / 2, head.get('chamfer') or 0.0
        up = -k
        side = [ring(R - c, -k, n)] + ([ring(R, -k + c, n)] if c > 0 else []) + [ring(R, 0, n)]
        start = 0.0
    elif form == 'button':
        k, R = head['k'], head['dk'] / 2
        up, S = -k, (R * R + k * k) / (2 * k)                # the ball whose cap is dk wide and k high
        r_in = _mouth_radius(drive, n, p.get('drive_depth'))
        z_in = S - k - math.sqrt(S * S - r_in ** 2)
        up = z_in
        side = [ring(r, S - k - math.sqrt(max(S * S - r * r, 0.0)), n) for r in np.linspace(r_in, R, 13)]
        start = 0.0
    elif form == 'countersunk':
        k, R, Rt = head['k'], head['dk'] / 2, head['dk_theo'] / 2
        up = 0.0
        flank = (Rt - d / 2) / k                              # radius lost per mm of depth
        side = [ring(R, 0, n), ring(R, (Rt - R) / flank, n), ring(d / 2, k, n)]
        start = k
    elif form == 'hex':
        k, s = head['k'], head['s']
        _t, rh = PF.hexagon(s)(n)
        rc = head.get('top_circle_ratio', 0.95) * s / 2
        t30 = math.tan(math.radians(30.0))
        up = -k
        side = [ring(rc, -k, n), ring(rh, -k + (rh - rc) * t30, n), ring(rh, 0, n)]
        start = 0.0
    elif form == 'none':
        up, side, start = 0.0, [], 0.0
    else:
        raise ValueError('no head of form %r' % form)
    inner = []
    if drive:
        depth = p['drive_depth']
        inner = drive_rings(drive, depth, up, +1, n)[::-1]
        if form not in ('none',) and depth >= abs(up) + (start or 0) + L:
            raise ValueError('the drive is deeper than the screw')
        if side and (inner[-1]['r'] >= side[0]['r'] + 1e-9).any():
            raise ValueError('the drive is wider than the top of the head')
    b = min(p.get('thread_length') or L, L - start)
    z_t = L - b
    fade = min((p.get('fade_pitches') or 0.0) * P, 0.5 * b) if form != 'none' else 0.0
    shank = []
    if side:
        shank.append(ring(d / 2, start, n))
        if z_t > start + 1e-9:
            shank.append(ring(d / 2, z_t, n))
    shank += thread_rings(d, P, z_t, L, per_pitch, n, fade0=fade, chamfer1=True, chamfer0=form == 'none')
    if form == 'none' and inner and (inner[-1]['r'] >= shank[0]['r']).any():
        raise ValueError('the drive is wider than the end of the screw')
    if inner:
        wall = thinnest_wall(inner, side + shank)
        if wall <= 0:
            raise ValueError('the drive breaks through the screw: %.3g mm of wall at its thinnest' % wall)
    return inner + side + shank


def thinnest_wall(inner, outer):
    """the least radial distance between a recess and the outside at the same height, mm (taking the outside's smallest
    radius at each height: the safe side for a thread or a hexagon)"""
    z = np.array([q['z'].mean() for q in outer])
    r = np.array([q['r'].min() for q in outer])
    best = math.inf
    for q in inner[1:-1]:                                   # not the point on the axis, nor the mouth (it is the head's edge)
        zi, ri = q['z'].mean(), q['r'].max()
        for i in range(len(z) - 1):
            lo, hi = min(z[i], z[i + 1]), max(z[i], z[i + 1])
            if lo - 1e-9 <= zi <= hi + 1e-9 and hi > lo:
                best = min(best, r[i] + (r[i + 1] - r[i]) * (zi - z[i]) / (z[i + 1] - z[i]) - ri)
    return float(best)


def _mouth_radius(drive, n, depth):
    if not drive:
        return 0.02
    if drive['kind'] == 'phillips':
        return depth_mouth(drive, depth) * 1.0001
    return float(recess_section(drive)(n)[1].max()) * 1.0001


def depth_mouth(drive, depth):
    """radius of the wings at the mouth of a phillips recess of this whole depth, mm"""
    return drive['g_mm'] / 2.0 + (depth - point_depth(drive)) * math.tan(math.radians(drive['wing_deg']))


def bit_rings(p, n):
    """p: tip {drive..., gap_mm, length_mm}, neck_d_mm, neck_length_mm, shank {across_flats_mm, length_mm,
    groove_d_mm, groove_width_mm, groove_from_end_mm, chamfer_mm}. z runs from 0 at the tip's end to -length"""
    t, s = p['tip'], p['shank']
    L_tip = t['length_mm']
    fwd = drive_rings(t, L_tip, -L_tip, +1, n, gap=-abs(t.get('gap_mm') or 0.0))      # shoulder -> tip end
    z = -L_tip
    tip_r = fwd[0]['r'].max()
    out = []
    nd, nl = p.get('neck_d_mm'), p.get('neck_length_mm') or 0.0
    _th, hexr = PF.hexagon(s['across_flats_mm'])(n)
    if nd:
        if nd / 2 < tip_r - 1e-9:
            raise ValueError('a neck of %.4g mm is thinner than the tip (%.4g mm across its points)' % (nd, 2 * tip_r))
        out += [ring(nd / 2, z, n), ring(nd / 2, z - nl, n)]
        z -= nl
        slope = (hexr.max() - nd / 2) * (1.0 if nd / 2 < hexr.max() else 0.0)
    else:
        slope = max(hexr.max() - tip_r, 0.0)
        if tip_r > hexr.max():
            slope = 0.0
    if slope > 0:                                           # a 45 degree shoulder up to the shank's corners
        r0 = (nd / 2) if nd else None
        base = np.full(n, r0) if r0 else fwd[0]['r']
        out.append(ring(np.minimum(hexr, base.max()), z, n) if not nd else ring(np.minimum(hexr, r0), z, n))
        out.append(ring(np.minimum(hexr, base.max() + slope), z - slope, n))
        z -= slope
    z_end = z - s['length_mm']
    gd, gw, ge = s.get('groove_d_mm'), s.get('groove_width_mm'), s.get('groove_from_end_mm')
    out.append(ring(hexr, z - 1e-6, n))
    if gd:
        mid = z_end + ge
        side = (hexr.max() - gd / 2)                        # 45 degree sides, so the groove is wider at the corners
        if mid + gw / 2 + side > z or mid - gw / 2 - side < z_end:
            raise ValueError('the detent groove does not fit in a shank of %.4g mm' % s['length_mm'])
        out += [ring(hexr, mid + gw / 2 + side, n), ring(np.minimum(hexr, gd / 2), mid + gw / 2, n),
                ring(np.minimum(hexr, gd / 2), mid - gw / 2, n), ring(hexr, mid - gw / 2 - side, n)]
    c = s.get('chamfer_mm') or 0.0
    if c:
        out += [ring(hexr, z_end + c, n), ring(np.minimum(hexr, hexr.max() - c), z_end, n)]
    else:
        out.append(ring(hexr, z_end, n))
    rings = out[::-1] + fwd                                 # from the shank's end (lowest z) to the tip
    reach = max(q['z'].max() for q in rings)                # an end cone belongs to the tip: its point is z = 0
    for q in rings:
        q['z'] = q['z'] - reach
    return rings
