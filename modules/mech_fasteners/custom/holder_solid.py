"""
@module mech_fasteners.custom.holder_solid

The devices that hold bits, as solids for the CAD worker (box, cylinder, prism, cone in mm): Dustin 2026-12-30, "we need to define the devices that hold these
bits and use them as well". Each follows its MechBitHolder row: what it takes, how deep, what closes it. The insides of bought holders are not open: every shape
beyond the row's own figures is our own design, and says so.

Frame: the bit goes in from the top along z; z = 0 is the holder's mouth, its body runs to -z. Threads are drawn as plain cylinders and named.
"""
import math

from mech_fasteners.custom import bit_solid as B
from mech_fasteners.custom.fasteners import _f, _g, _j, _rows, prop, row
from mech_fasteners.custom.holding import fit

SQ3 = math.sqrt(3.0)
FREE = 0.05                                                             # play a sliding fit is drawn with, mm on the size


def _cyl(r, z0, z1, x=0.0, y=0.0):
    return dict(kind='cylinder', r=round(r, 5), h=round(z1 - z0, 5), origin=[x, y, round(z0, 5)])


def _across(r, x0, x1, z, axis='x'):
    """a cylinder lying along x (or y) from x0 to x1 at height z"""
    o, a = ([round(x0, 5), 0, round(z, 5)], [1, 0, 0]) if axis == 'x' else ([0, round(x0, 5), round(z, 5)], [0, 1, 0])
    return dict(kind='cylinder', r=round(r, 5), h=round(x1 - x0, 5), origin=o, axis=a)


def _box(x0, x1, y0, y1, z0, z1):
    return dict(kind='box', origin=[round(v, 5) for v in (x0, y0, z0)], size=[round(v, 5) for v in (x1 - x0, y1 - y0, z1 - z0)])


def _poly(flats, sides, z0, z1):
    r = flats / 2.0 / math.cos(math.pi / sides)
    a0 = math.pi / sides                                                # a flat square to +x
    return dict(kind='prism', points=[[round(r * math.cos(a0 + i * 2 * math.pi / sides), 5), round(r * math.sin(a0 + i * 2 * math.pi / sides), 5)] for i in range(sides)],
                z0=round(z0, 5), h=round(z1 - z0, 5))


def _cone(d_top, d_low, z1, tail=0.01):
    """a cone from d_top at the very mouth, z = 0, down to d_low at z1 (below). The worker draws it upward, so it is given mirrored: see `down`"""
    return dict(kind='screw-iso7046', d=round(d_low, 5), L=round(abs(z1) + tail, 5), dk=round(d_top, 5), dk_theo=round(d_top, 5), k=round(abs(z1), 5))


def _fuse(q):
    out = q[0]
    for s in q[1:]:
        out = dict(kind='fuse', base=out, tool=s)
    return out


def _cut(a, *b):
    return dict(kind='cut', base=a, tool=_fuse(list(b)))


def _tail(z, body_r):
    """what the holder itself is held by: a quarter inch hexagon for small ones, else a plain spigot"""
    if body_r <= 12.0:
        return _poly(6.35, 6, z - 25.0, z + 0.01), 'a 1/4 inch hexagon shank, 25 mm'
    d = round(min(0.8 * 2 * body_r, 25.4), 1)
    return _cyl(d / 2.0, z - 1.6 * d, z + 0.01), 'a round spigot of %.3g mm' % d


def _shank(manager, h, name):
    """the MechBitShank this holder is drawn for: the one named, else the first held that goes in"""
    S = _rows(manager, 'MechBitShank')
    for r in ([row(manager, 'MechBitShank', name)] if name else S):
        if r is None:
            return None, 'no MechBitShank %r' % name
        s = shank_dims(r)
        ok, why = fit(s, h)
        if ok:
            return dict(s, row=_g(r, 'name')), None
        if name:
            return None, '%s does not go into %s: %s' % (name, _g(h, 'name'), why)
    return None, 'no shank held goes into %s' % _g(h, 'name')


def shank_dims(r):
    s = dict(shape=_g(r, 'shape'), size_mm=_f(_g(r, 'size_mm')), chamfer_mm=_f(_g(r, 'chamfer_mm')) or 0.0)
    for k in ('groove', 'flat', 'keyway'):
        q = _j(_g(r, k + '_json')) if _g(r, k + '_json') else None
        if q:
            s[k] = q
    s['length_mm'] = max(_f(_g(r, 'usual_length_mm')) or 0.0, 80.0)
    return s


def form(h, s, own):
    """a socket: flats around the shank, a round pocket for a magnet under it"""
    a, L, sides = s['size_mm'] + FREE, _f(_g(h, 'depth_mm')), {'hex': 6, 'square': 4}[s['shape']]
    corner = a / 2.0 / math.cos(math.pi / sides)
    wall = max(1.6, 0.22 * a)
    R = corner + wall
    m = 0.75 * a
    base = 3.0 + 2.5
    tail, held = _tail(-L - base, R)
    body = _fuse([_cyl(R, -L - base, 0.0), tail])
    own += ['wall %.3g mm, magnet pocket %.3g x 3 mm, tail' % (wall, m)]
    return dict(socket=_cut(body, _poly(a, sides, -L, 1.0), _cyl(m / 2.0, -L - 3.0, -L + 0.01))), dict(outside_mm=2 * R, held_by=held, magnet_mm=[m, 3.0], wall_mm=wall)


def ball_lock(h, s, own):
    """a socket with a ball that drops into the shank's groove, kept in by a sliding sleeve"""
    a, L, g = s['size_mm'] + FREE, _f(_g(h, 'depth_mm')), s['groove']
    ball = 3.0
    lip = 2.6                                                           # the hole's inner end, too small for the ball
    plane = a / 2.0
    out = math.sqrt((ball / 2.0) ** 2 - (lip / 2.0) ** 2)
    tip = plane + out - ball / 2.0                                      # how near the axis the ball comes
    if tip < g['d_mm'] / 2.0 - 1e-6:
        raise ValueError('a ball of %.3g mm would press on the groove\'s floor' % ball)
    R = plane + out + ball / 2.0                                        # the ball lies flush with the body when it holds
    zb = -L + g['from_end_mm']
    lift = a / 2.0 / math.cos(math.pi / 6) - tip                        # out of the way of the hexagon's corners
    relief, S = R + lift + 0.1, R + lift + 0.1 + 1.8
    base = 5.5
    tail, held = _tail(-L - base, R)
    body = _cut(_fuse([_cyl(R, -L - base, 0.0), tail]), _poly(a, 6, -L, 1.0), _across(ball / 2.0 + 0.05, plane, R + 2.0, zb), _across(lip / 2.0, 0.0, plane + 0.01, zb))
    stroke = 4.0
    half = ball / 2.0 + 0.6
    z0, z1 = zb - half - stroke - 3.0, min(-0.5, zb + half + 3.0)
    sleeve = _cut(_cyl(S, z0, z1), _cyl(R + 0.1, z0 - 1, z1 + 1), _cyl(relief, zb - half - stroke, zb - half))
    own += ['ball %.3g mm in a hole that narrows to %.3g, sleeve, tail; spring not drawn' % (ball, lip)]
    return dict(body=body, sleeve=sleeve), dict(outside_mm=2 * S, held_by=held, ball_mm=ball, ball_at_mm=zb, ball_reaches_mm=tip, groove_floor_mm=g['d_mm'] / 2.0, pull_sleeve_mm=stroke + 0.0, way='slide the sleeve towards '
                                                'the mouth: its hollow comes over the ball', spring='not stated')


def set_screw(h, s, own):
    d, L, C, f = s['size_mm'], _f(_g(h, 'depth_mm')), _j(_g(h, 'clamp_json')), s['flat']
    m = C['screw_d_mm']
    minor = m - 1.0825 * C['screw_pitch_mm']
    R = d / 2.0 + max(1.3 * m, 0.45 * d)
    zs = -L + f['from_end_mm']
    base = 0.4 * d + 3.0
    tail, held = _tail(-L - base, R)
    own += ['outside %.3g mm: 1.3 times the screw as wall, so that its thread holds' % (2 * R), 'tail']
    return dict(body=_cut(_fuse([_cyl(R, -L - base, 0.0), tail]), _cyl((d + FREE) / 2.0, -L, 1.0), _across(minor / 2.0, 0.0, R + 1.0, zs))), dict(
        outside_mm=2 * R, held_by=held, set_screw='M%g x %g, hole drawn at its %.3g mm core' % (m, C['screw_pitch_mm'], minor), set_screw_at_mm=zs, wall_mm=R - d / 2.0)


def keyed(h, s, own):
    d, L, k = s['size_mm'], _f(_g(h, 'depth_mm')), s['keyway']
    R = d / 2.0 + max(0.45 * d, 1.5 * k['key_height_mm'])
    top = d / 2.0 - k['depth_mm'] + k['key_height_mm']                  # the key's upper side from the axis
    own += ['outside %.3g mm; the key as long as the shaft\'s way' % (2 * R)]
    w = k['width_mm']
    z = -L + k['from_end_mm']
    return dict(hub=_cut(_cyl(R, -L, 0.0), _cyl((d + FREE) / 2.0, -L - 1, 1.0), _box(0.0, top + 0.1, -w / 2 - FREE / 2, w / 2 + FREE / 2, -L - 1, 1.0)),
                key=_box(top - k['key_height_mm'], top, -w / 2, w / 2, z - k['length_mm'] / 2, z + k['length_mm'] / 2)), dict(outside_mm=2 * R, key_mm=[w, k['key_height_mm'], k['length_mm']], wall_over_key_mm=R - top, held_by='the thing it is part of')


def collet(h, s, own):
    """a slit cone drawn into its seat by a nut. Drawn with z reversed for the cone: the mouth at z = 0, the body to +z"""
    d, L, C = s['size_mm'], _f(_g(h, 'depth_mm')), _j(_g(h, 'clamp_json'))
    nd, t = C['nut_d_mm'], math.tan(math.radians(C['taper_half_deg']))
    big = nd - 2.0 * 1.3                                                # leaves a wall under the nut's thread
    small = big - 2.0 * t * L
    if small < d + 1.6:
        raise ValueError('a collet of %.3g mm bore leaves %.3g mm of wall at its thin end' % (d, (small - d) / 2.0))
    rim, slit, nut_h = 2.0, 1.0, 0.5 * nd + 3.0
    cone = _cone(big, small, L)
    plug = _fuse([cone, _cyl(big / 2.0, -rim, 0.01)])
    cuts = [_cyl(d / 2.0, -rim - 1, L + 2)] + [q for q in (_box(-nd, nd, -slit / 2, slit / 2, -rim - 1, 0.8 * L), _box(-slit / 2, slit / 2, -nd, nd, -rim - 1, 0.8 * L))]
    seat = _cone(big, small, L)
    back = L + 0.3 * nd
    spig = 0.8 * nd
    body = _cut(_fuse([_cyl(nd / 2.0, 0.6, back), _cyl(spig / 2.0, back - 0.01, back + 1.5 * spig)]), seat, _cyl(small / 2.0, L - 0.01, L + 0.15 * nd))
    minor = nd - 1.0825 * C['nut_pitch_mm']
    flats = 1.45 * nd
    nut = _cut(_poly(flats, 6, -rim - 3.0, nut_h - 3.0), _cyl(minor / 2.0, 0.3, nut_h), _cyl(big / 2.0 + 0.1, -rim, 0.31), _cyl((big - 3.0) / 2.0, -rim - 4.0, 0.0))
    own += ['cone %.3g to %.3g mm, four slits of 1 mm, nut %.3g across flats, spigot' % (big, small, flats), 'one collet per size']
    return dict(collet=_cut(plug, *cuts), nut=nut, body=body), dict(outside_mm=flats * 2 / SQ3, cone_mm=[big, small], closes_by_mm='slits: %.3g' % (2 * slit / math.pi), nut='M%g x %g, drawn at its core' % (nd, C['nut_pitch_mm']),
                                                                 held_by='a round spigot of %.3g mm' % spig, frame='mouth at z = 0, body towards +z')


def holder(manager=None, holder='', shank='', **_):
    """analysis mech-holder"""
    h = row(manager, 'MechBitHolder', holder)
    if h is None:
        return dict(ok=False, refusal='no MechBitHolder %r: %s' % (holder, ', '.join(_g(x, 'name') for x in _rows(manager, 'MechBitHolder'))))
    if 'chuck_key' in _j(_g(h, 'clamp_json')) or _j(_g(h, 'clamp_json')).get('key_torque_nm') is not None:
        return dict(ok=False, refusal='%s is a bought part: no open source gives its inside, and its slanting jaws are not worth designing anew' % _g(h, 'display_name'))
    s, why = _shank(manager, h, shank)
    if why:
        return dict(ok=False, refusal=why)
    own, kind = [], _g(h, 'grips')
    try:
        need = (_j(_g(h, 'takes_json')) or [{}])[0].get('needs')
        make = ball_lock if kind == 'form' and need == 'groove' else dict(form=form, friction=collet, key=keyed)[kind] if kind != 'set-screw' else set_screw
        parts, dims = make(h, s, own)
    except (ValueError, KeyError) as e:
        return dict(ok=False, refusal='%s cannot be drawn: %s' % (_g(h, 'name'), e))
    y, src = prop(manager, _g(h, 'material_ref', ''), 'yieldStrength', _g(h, 'material_condition', ''))
    return dict(ok=True, name=_g(h, 'name'), size=_g(h, 'display_name'), drawn_for=s['row'], shank=dict(shape=s['shape'], size_mm=s['size_mm']), depth_mm=_f(_g(h, 'depth_mm')), dims=dims,
                parts={k: dict(spec=v, quantity=1) for k, v in parts.items()}, material=_g(h, 'material_ref', ''), material_condition=_g(h, 'material_condition', ''), yield_mpa=None if y is None else y / 1e6 if y > 1e5 else y,
                own_design=own, grip='what it holds: mech-bit-holder-check', not_drawn=['threads (named, drawn at their core or outside)', 'springs, magnets and rings', 'fillets'], not_stated=_j(_g(h, 'not_stated_json')) or [])
