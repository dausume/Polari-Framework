"""
@module mech_fasteners.custom.holding

What a bit can take, what holds it, and how big it has to be (Dustin 2026-12-30: "when we generate a bit, we should also be
getting the data about what its capabilities are and what devices it fits into and can be held securely by. And we also
need the opposite, which is ways to grab these bits in devices").

  capability(...)   the torque and the side force a bit takes at first yield, section by section, and how far its end bends
  fit(...)          does a shank go into a holder and reach deep enough
  grip(...)         the torque and the pull a holder keeps a shank against, by the way it holds:
      form        a hexagon or square in a socket: the flats crush. Turned hard, the pressure sits on the leading half of each
                  flat; with that half at the softer body's yield, T = p L s2 / 4 (hexagon), p L s2 / 2 (square). A detent
                  groove splits the length: what enters behind it must pass through its floor
      friction    jaws or a collet: T = mu N d / 2, pull = mu N, N the sum of the radial forces. N stated, or from a
                  collet nut's (or a chuck key's) torque: axial force through the thread, then N = F / tan(taper + friction
                  angle)
      set-screw   a screw on a flat: to turn, the shank must lift the screw over half the flat's width; F w / 2 + mu F d / 2
      key         a parallel key: sheared, or its side crushed on half its height, whichever comes first
  A figure a holder's row does not state leaves its grip unknown; a measured grip torque, when a row has one, goes first.

MODEL, NOT MEASURED. mm, N, N m, MPa.
"""
import json
import math

from mech_fasteners.custom import bit_solid as B, profiles as PF
from polariNoCode.row_values import value  # noqa: E402

MISES = 1.0 / math.sqrt(3.0)
GRIPS = ('form', 'friction', 'set-screw', 'key')


def _j(v):
    return json.loads(v) if isinstance(v, str) and v.strip() else (v or {})


def _g(row, key, default=None):
    v = value(row, key, default)
    return default if v is None else v


def _f(v):
    return None if v in (None, '') else float(v)


# ---------------------------------------------------------------- the bit

def sections(p):
    """[(name, section, from, to)]: the parts of a bit with their distance from its end, mm. A phillips tip grows from its
    point and takes its load along its wings: it counts half way up them"""
    t, s = p['tip'], p['shank']
    up = 0.0
    if t['kind'] == 'phillips':
        from mech_fasteners.custom.screw_solid import point_depth
        up = 0.5 * (t['length_mm'] - point_depth(t))
    out = [('tip', B.tip_section(t, up), 0.0, t['length_mm'])]
    x = t['length_mm']
    if p.get('neck_d_mm'):
        out.append(('neck', PF.circle(p['neck_d_mm']), x, x + (p.get('neck_length_mm') or 0.0)))
        x = out[-1][3]
    out.append(('shank', B.shank_section(s), x, x + s['length_mm']))
    for k in B.cuts_of(s):
        mid, w = x + s['length_mm'] - s[k]['from_end_mm'], s[k]['length_mm'] / 2.0
        out.append(('shank at its ' + k, B.shank_section(s, k), mid - w, mid + w))
    return out


def strength(p):
    """per section: torque and bending figures per unit stress (a section's own numbers, no material). `judge_mm3` is the
    torque figure a part is judged by: first yield, but the whole section yielding for a phillips tip, whose drawn inner
    corners are sharp and have no first-yield figure of their own"""
    out = []
    for n, f, a, b in sections(p):
        t = PF.twist(f)
        sharp = n == 'tip' and p['tip']['kind'] == 'phillips'
        out.append(dict(part=n, from_end_mm=a, to_mm=b, **t, judge_mm3=t['plastic_mm3' if sharp else 'elastic_mm3'],
                        judged_at='whole section yielding' if sharp else 'first yield',
                        **{k: v for k, v in PF.bending(f).items() if k != 'area_mm2'}))
    return out


def capability(p, mat, held_mm, secs=None):
    """p: the bit's dimensions. mat: {yield_mpa, youngs_modulus_gpa}. held_mm: how deep the holder takes the shank; the bit
    sticks out by the rest"""
    secs = secs or strength(p)
    total = max(s['to_mm'] for s in secs)
    out_mm = total - held_mm
    y, E = mat.get('yield_mpa'), mat.get('youngs_modulus_gpa')
    parts, bend, behind = [], 0.0, []
    for s in secs:
        arm = min(s['to_mm'], out_mm)
        gone = s['from_end_mm'] >= out_mm and s['part'] != 'shank'            # inside the holder: carried there by its wall
        if s['part'] == 'shank at its groove' and (gone or not held_mm):
            behind.append(s['part'])                    # the flats ahead of it take the torque: see grip
            continue
        parts.append(dict(part=s['part'], torque_nm=None if y is None else s['judge_mm3'] * y * MISES * 1e-3,
                          judged_at=s['judged_at'],
                          full_yield_nm=None if y is None else s['plastic_mm3'] * y * MISES * 1e-3,
                          side_force_at_end_n=None if y is None or gone or arm <= 0 else y * s['z_mm3'] / arm))
        if s['part'] in ('tip', 'neck', 'shank') and E and arm > s['from_end_mm']:
            bend += (arm ** 3 - s['from_end_mm'] ** 3) / (3.0 * E * 1e3 * s['i_mm4'])
    T = [(q['torque_nm'], q['part']) for q in parts if q['torque_nm'] is not None]
    F = [(q['side_force_at_end_n'], q['part']) for q in parts if q['side_force_at_end_n'] is not None]
    return dict(sticks_out_mm=out_mm, torque_nm=min(T)[0] if T else None, torque_limited_by=min(T)[1] if T else None,
                side_force_n=min(F)[0] if F else None, side_force_limited_by=min(F)[1] if F else None,
                end_moves_um_per_n=bend * 1000.0 if E else None, parts=parts, not_in_the_way=behind,
                why=None if y is not None else 'nothing states a yield strength for its material in that condition')


def together(torque_nm, side_n, cap):
    """share of first yield used by a torque and a side force at once, on the section that is worst (von Mises)"""
    worst = 0.0
    for q in cap['parts']:
        if not q['torque_nm']:
            return None
        b = (side_n or 0.0) / q['side_force_at_end_n'] if q['side_force_at_end_n'] else 0.0
        worst = max(worst, math.hypot((torque_nm or 0.0) / q['torque_nm'], b))
    return worst


# ---------------------------------------------------------------- the holder

def fit(s, h):
    """(goes in and is taken where the holder needs it, why not)"""
    why = []
    take = [t for t in _j(_g(h, 'takes_json', '[]')) if t['shape'] == s['shape']]
    if not take:
        return False, 'it takes %s, not a %s shank' % (', '.join(sorted({t['shape'] for t in _j(_g(h, 'takes_json', '[]'))})) or
                                                       'nothing stated', s['shape'])
    size = [t for t in take if t['min_mm'] - 1e-9 <= s['size_mm'] <= t['max_mm'] + 1e-9]
    if not size:
        return False, 'it takes %s, the shank is %.4g mm' % (' or '.join('%.4g to %.4g mm' % (t['min_mm'], t['max_mm']) if
                                                             t['max_mm'] > t['min_mm'] else '%.4g mm' % t['min_mm'] for t in take),
                                                             s['size_mm'])
    need = size[0].get('needs')
    if need and not s.get(need):
        why.append('it needs a %s in the shank' % need)
    deep = _f(_g(h, 'depth_mm'))
    if deep is not None and s['length_mm'] < deep:
        why.append('the shank is %.4g mm long, it grips %.4g mm deep' % (s['length_mm'], deep))
    return not why, '; '.join(why)


def grip(s, h, bit_yield, holder_yield):
    """dict(torque_nm, pull_n, by, why): what the holder keeps the shank against; None where its row states too little"""
    kind, C = _g(h, 'grips', ''), _j(_g(h, 'clamp_json', '{}'))
    d, L, mu = s['size_mm'], _f(_g(h, 'depth_mm')), _f(_g(h, 'friction'))
    pull = C.get('detent_n')
    seen = [m for m in _j(_g(h, 'measured_json', '[]')) if m['shape'] == s['shape'] and abs(m['size_mm'] - d) < 0.02 * d]
    if seen:
        return dict(torque_nm=seen[0].get('torque_nm'), pull_n=seen[0].get('pull_n', pull), by='measured: ' + seen[0]['basis'],
                    why='')
    low = min([y for y in (bit_yield, holder_yield) if y is not None], default=None)

    def no(*names):
        return dict(torque_nm=None, pull_n=pull, by='', why='not stated: ' + ', '.join(names))
    if kind == 'form':
        gaps = [n for n, v in (('how deep it grips', L), ('the bit\'s yield strength', bit_yield),
                               ('the holder\'s yield strength', holder_yield)) if v is None]
        if gaps:
            return no(*gaps)
        k = {'hex': 0.25, 'square': 0.5}.get(s['shape'])
        if k is None:
            return dict(torque_nm=0.0, pull_n=pull, by='', why='a round shank turns in a plain socket')
        q = s.get('groove')
        if not q:
            return dict(torque_nm=k * low * L * d * d * 1e-3, pull_n=pull, by='the flats of the softer of the two crush', why='')
        floor = PF.twist(B.shank_section(s, 'groove'), 100, 480)['plastic_mm3'] * bit_yield * MISES
        ahead = max(0.0, L - q['from_end_mm'] - q['length_mm'] / 2.0)
        back = min(L, max(0.0, q['from_end_mm'] - q['length_mm'] / 2.0))
        return dict(torque_nm=(k * low * ahead * d * d + min(k * low * back * d * d, floor)) * 1e-3, pull_n=pull,
                    by='the flats crush, %.3g mm of them ahead of the groove' % ahead, why='')
    if kind == 'friction':
        N = C.get('radial_n')
        how = 'stated radial force'
        turn = C.get('nut_torque_nm')
        if turn is None and C.get('key_torque_nm') is not None:              # a bevel key turning the ring
            turn = C['key_torque_nm'] * C.get('key_ratio', 1.0) * C.get('key_efficiency', 1.0)
        if N is None and turn is not None:
            need = [n for n in ('nut_d_mm', 'nut_pitch_mm', 'nut_face_mean_d_mm', 'taper_half_deg') if C.get(n) is None]
            if need or mu is None:
                return no(*(need + ([] if mu is not None else ['friction'])))
            from mech.custom.fastening import preload_from_torque
            F = preload_from_torque(turn, C['nut_d_mm'] / 1000.0, C['nut_pitch_mm'] / 1000.0, mu, mu,
                                    C['nut_face_mean_d_mm'] / 1000.0)['value']
            N = F / math.tan(math.radians(C['taper_half_deg']) + math.atan(mu))
            how = 'nut or ring turned with %.4g N m: %.4g N along the axis' % (turn, F)
        if N is None or mu is None:
            return no(*([] if N is not None else ['clamping force']) + ([] if mu is not None else ['friction']))
        return dict(torque_nm=mu * N * d / 2.0 * 1e-3, pull_n=mu * N, by='friction %.3g under %.4g N (%s)' % (mu, N, how), why='')
    if kind == 'set-screw':
        F = C.get('screw_force_n')
        if F is None and mu is not None and all(C.get(n) is not None for n in ('screw_torque_nm', 'screw_d_mm', 'screw_pitch_mm',
                                                                               'screw_point_mean_d_mm')):
            from mech.custom.fastening import preload_from_torque
            F = preload_from_torque(C['screw_torque_nm'], C['screw_d_mm'] / 1000.0, C['screw_pitch_mm'] / 1000.0, mu, mu,
                                    C['screw_point_mean_d_mm'] / 1000.0)['value']
        if F is None or mu is None or not s.get('flat'):
            return no(*([] if F is not None else ['the set screw\'s force']) + ([] if mu is not None else ['friction'])
                      + ([] if s.get('flat') else ['a flat']))
        q = s['flat']['depth_mm']
        half = math.sqrt(d * d / 4.0 - (d / 2.0 - q) ** 2)
        return dict(torque_nm=F * (half + mu * d / 2.0) * 1e-3, pull_n=2 * mu * F, by='the screw\'s %.4g N on a flat %.3g mm '
                    'wide, and friction' % (F, 2 * half), why='')
    if kind == 'key':
        k = s.get('keyway')
        if not k or low is None:
            return no(*([] if k else ['a keyway']) + ([] if low is not None else ['yield strengths']))
        l_, tall = min(k['length_mm'], L or k['length_mm']), k.get('key_height_mm') or 2 * k['depth_mm']
        shear, crush = low * MISES * k['width_mm'] * l_ * d / 2.0 * 1e-3, low * tall / 2.0 * l_ * d / 2.0 * 1e-3
        return dict(torque_nm=min(shear, crush), pull_n=pull, by='the key shears' if shear < crush else 'the key\'s side crushes',
                    why='')
    return no('how it grips')


def held_by(p, holders, prop, mat, margin, torque_nm=None, side_n=None, secs=None):
    """every holder against one bit. prop(ref, key, condition) looks a material up"""
    secs = secs or strength(p)
    out = []
    for h in holders:
        ok, why = fit(p['shank'], h)
        r = dict(holder=_g(h, 'name'), what=_g(h, 'display_name'), grips=_g(h, 'grips'), fits=ok, why=why)
        if ok:
            c = capability(p, mat, _f(_g(h, 'depth_mm')) or 0.0, secs)
            g = grip(p['shank'], h, mat.get('yield_mpa'), prop(_g(h, 'material_ref', ''), 'yield_mpa',
                                                               _g(h, 'material_condition', '')))
            both = [(v, n) for v, n in ((c['torque_nm'], 'the bit (%s)' % c['torque_limited_by']), (g['torque_nm'], 'the grip'))]
            known = all(v is not None for v, _n in both)
            use = min(both)[0] / margin if known else None
            secure = None if torque_nm is None or not known else use >= torque_nm
            if secure and side_n:
                share = together(torque_nm, side_n, c)
                secure = None if share is None else share * margin <= 1.0
            needs = None
            if torque_nm is not None and _g(h, 'grips') == 'friction' and _f(_g(h, 'friction')):
                needs = 2e3 * margin * torque_nm / (_f(_g(h, 'friction')) * p['shank']['size_mm'])
            r.update(radial_force_needed_n=needs, grip_torque_nm=g['torque_nm'], pull_n=g['pull_n'], holds_by=g['by'], sticks_out_mm=c['sticks_out_mm'],
                     side_force_n=c['side_force_n'], end_moves_um_per_n=c['end_moves_um_per_n'], good_for_nm=use,
                     limited_by=min(both)[1] if known else None, secure=secure,
                     why=g['why'] or c['why'] or '')
        out.append(r)
    return sorted(out, key=lambda r: (not r['fits'], r.get('good_for_nm') is None, -(r.get('good_for_nm') or 0.0)))


def least_size(shape_dims, need_nm, side_n, arm_mm, yield_mpa, cuts):
    """the smallest size of a shank of this shape, at will, that takes the torque and the side force at first yield. Its cuts
    grow with it, so torque goes with size cubed and side force with size cubed: solved by halving"""
    def share(size):
        k = size / shape_dims['size_mm']
        s = scaled(shape_dims, size)
        w = 0.0
        for c in [''] + cuts:
            f = B.shank_section(s, c)
            t, b = PF.twist(f, 60, 240), PF.bending(f, 240)
            w = max(w, math.hypot((need_nm or 0.0) * 1e3 / (t['elastic_mm3'] * yield_mpa * MISES),
                                  (side_n or 0.0) * arm_mm / (b['z_mm3'] * yield_mpa)))
        return w, k
    w0, _k = share(shape_dims['size_mm'])
    return shape_dims['size_mm'] * w0 ** (1.0 / 3.0)


def scaled(s, size_mm):
    """the same shank at another size: its cuts keep their proportions across, and their places along it"""
    k = size_mm / s['size_mm']
    out = dict(s, size_mm=size_mm, chamfer_mm=(s.get('chamfer_mm') or 0.0) * k)
    for c, across in (('groove', ('d_mm', 'length_mm')), ('flat', ('depth_mm',)), ('keyway', ('width_mm', 'depth_mm', 'key_height_mm'))):
        if s.get(c):
            out[c] = dict(s[c], **{a: s[c][a] * k for a in across if s[c].get(a) is not None})
    return out
