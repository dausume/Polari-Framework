"""
@module mech_fasteners.custom.fasteners

Screws and driver bits from rows (arc mfn, Dustin 2026-12-30): a row names a geometry and a material; the generator draws
it on request and nothing drawn is kept (definitions are kept, geometry is made again when asked for).

  screw_render   a MechPartVariant or a MechScrewBuild -> the solid, its mass, a glTF file
  bit_render     a MechDriverBit -> the same
  bit_torque     the twist a bit's tip carries in its material, for every material asked
  drive_match    does this bit turn this screw: same drive and size, gap, depth, twist against the torque wanted,
                 which of the two is harder

A figure a row does not state is never filled in: the answer names it. MODEL, NOT MEASURED.
"""
import base64
import hashlib
import json
import math

DRIVE_KINDS = ('hex', 'six-lobe', 'phillips')
NEEDS = {'hex': ('across_flats_mm',), 'six-lobe': ('across_points_mm', 'across_valleys_mm', 'lobe_radius_mm'),
         'phillips': ('g_mm', 'b_mm', 'flute_width_mm', 'base_flute_deg', 'side_flute_deg', 'milling_deg', 'wing_deg',
                      'point_deg')}
MISES = 1.0 / math.sqrt(3.0)


def _j(v):
    return json.loads(v) if isinstance(v, str) and v.strip() else (v or {})


def _f(v):
    return None if v in (None, '') else float(v)


def _g(row, key, default=None):
    v = row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)
    return default if v is None else v


def _rows(manager, cls):
    held = (getattr(manager, 'objectTables', None) or {}).get(cls)
    if held:
        return list(held.values()) if isinstance(held, dict) else list(held)
    from mech_fasteners import mech_fasteners_seed as S
    if cls in S.SEEDS:
        return S.SEEDS[cls]
    if cls == 'MechPartVariant':
        from mech.mech_catalog_seed import SEED_PART_VARIANTS
        return SEED_PART_VARIANTS
    return []


def row(manager, cls, name):
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None) if name else None


def settings(manager, generator='', detail=''):
    rows = _rows(manager, 'MechFastenerGenerator')
    g = row(manager, 'MechFastenerGenerator', generator) if generator else next(
        (r for r in rows if _g(r, 'is_default')), None)
    if g is None:
        return None, 'no MechFastenerGenerator %r' % (generator or 'marked as default')
    K = {k: v['default'] for k, v in _j(_g(g, 'parameters_json')).items()}
    detail = detail or K['detail']
    if detail not in K['details']:
        return None, 'no detail %r in %s: %s' % (detail, _g(g, 'name'), sorted(K['details']))
    return dict(K, name=_g(g, 'name'), detail=detail, **K['details'][detail]), None


def prop(manager, ref, key, condition=''):
    """(value, where from) of a material; (None, '') when nothing states it"""
    if not ref:
        return None, ''
    from composition.custom.data_refs import material_prop
    v, p = material_prop(manager, ref, key, condition)
    return (None, '') if v in (None, '', -1, -1.0) else (float(v), p)


def drive_dims(manager, ref, side='recess'):
    """(dims of one side, recess or driver, with the kind in it, None) | (None, why)"""
    r = row(manager, 'MechDriveGeometry', ref)
    if r is None:
        return None, 'no MechDriveGeometry %r' % ref
    kind = _g(r, 'kind')
    if kind not in DRIVE_KINDS:
        return None, '%s is of kind %r, not one of %s' % (ref, kind, list(DRIVE_KINDS))
    own = _j(_g(r, 'driver_dims_json')) if side == 'driver' else {}
    if side == 'driver' and kind == 'phillips' and not own:
        return None, '%s states no driver dimensions (a taper drive has no single gap to take off the recess)' % ref
    D = dict(own or _j(_g(r, 'dims_json')), kind=kind)
    miss = [k for k in NEEDS[kind] if D.get(k) is None]
    if miss:
        return None, '%s does not state %s' % (ref, miss)
    return D, None


def _screw(manager, name):
    b = row(manager, 'MechScrewBuild', name)
    v = row(manager, 'MechPartVariant', _g(b, 'variant_ref') if b is not None else name)
    if v is None:
        return None, None, 'no MechScrewBuild or MechPartVariant %r' % (_g(b, 'variant_ref') if b is not None else name)
    return b, v, None


def screw_params(manager, name, K):
    """the dimensions the generator needs, from the catalogue row and the build row -> (params, notes, None) |
    (None, None, why). Which column means what in a catalogue row is the generator row's `head_columns`."""
    b, v, why = _screw(manager, name)
    if why:
        return None, None, why
    D, X = _j(_g(v, 'dims_json')), _j(_g(v, 'axis_values_json'))
    form = X.get('head_form')
    cols = K['head_columns'].get(_g(v, 'family_ref')) or K['head_columns'].get(form)
    if form is None or cols is None:
        return None, None, '%s: no drawing rule for a head of form %r' % (_g(v, 'name'), form)
    notes = list(cols.get('notes') or [])

    def col(k):
        c = cols['dims'].get(k)
        x = D.get(c) if isinstance(c, str) else c
        return None if x in (None, -1, -1.0) else float(x)
    head = {'form': form}
    need = {'cap': ('dk', 'k'), 'button': ('dk', 'k'), 'countersunk': ('dk', 'dk_theo', 'k'), 'hex': ('s', 'k'),
            'none': ()}[form]
    for k in need:
        head[k] = col(k)
    d, P, L = _f(D.get('d')), _f(D.get('P')), _f(D.get('L'))
    miss = [k for k in need if head[k] is None] + [k for k, x in (('d', d), ('P', P), ('L', L)) if x is None]
    if miss:
        return None, None, '%s does not state %s' % (_g(v, 'name'), miss)
    if form == 'cap':
        head['chamfer'] = K['cap_chamfer_of_d'] * d
    if form == 'countersunk':                       # the cone from the sharp diameter; its depth to the shank at 90 deg
        head['k'] = (head['dk_theo'] - d) / 2.0 / math.tan(math.radians(K['countersunk_deg'] / 2.0))
    p = dict(d=d, P=P, L=L, head=head, fade_pitches=K['thread_fade_pitches'], drive=None)
    b_len = D.get('b')
    p['thread_length'] = L if b_len in (None, -1) else min(float(b_len), L)
    if b_len in (None, -1):
        notes.append('no thread length in the catalogue row: threaded up to the head')
    drive_ref = _g(b, 'drive_ref', '') if b is not None else ''
    depth = _f(_g(b, 'drive_depth_mm')) if b is not None else None
    mouth = _f(_g(b, 'drive_mouth_d_mm')) if b is not None else None
    if drive_ref:
        q, why = drive_dims(manager, drive_ref)
        if why:
            return None, None, why
        if depth is None and mouth is not None and q['kind'] == 'phillips':
            from mech_fasteners.custom.screw_solid import phillips_depth
            depth = phillips_depth(q, mouth)
        p['drive'], p['drive_depth'] = q, depth if depth is not None else _f(q.get('depth_mm'))
        if p['drive_depth'] is None:
            return None, None, '%s: neither the screw nor %s states how deep the recess is' % (name, drive_ref)
    elif col('socket_s') is not None:
        p['drive'] = dict(kind='hex', across_flats_mm=col('socket_s'), end_cone_deg=K['socket_end_cone_deg'])
        p['drive_depth'] = depth if depth is not None else col('socket_t')
        if p['drive_depth'] is None:
            return None, None, '%s states no socket depth' % _g(v, 'name')
    elif form != 'hex':
        notes.append('drawn without its recess: the catalogue row says only %r and no drive_ref is given'
                     % (X.get('drive') or 'nothing'))
    return p, notes, None


def _solid(rings, name, what, manager, material, condition, K, notes, want_file):
    from mech_fasteners.custom import ring_solid as R
    P, T = R.mesh(rings)
    bad = R.open_edges(T)
    vol = R.volume_mm3(P, T)
    if bad or vol <= 0:
        return dict(ok=False, refusal='%s: the surface does not close (%d open edges, %.4g mm3)' % (name, bad, vol))
    lo, hi = R.box(P)
    rho, src = prop(manager, material, 'density_kg_m3', condition)
    c = R.centroid(P, T)
    out = dict(ok=True, name=name, what=what, volume_mm3=vol, box_mm=[lo, hi], centre_mm=[float(x) for x in c],
               triangles=int(len(T)), closed=True, material=material, material_condition=condition,
               mass_g=None if rho is None else vol * rho * 1e-6,
               mass_basis='volume of the drawn solid x %.6g kg/m3 (%s)' % (rho, src) if rho is not None else
               ('no material named' if not material else 'nothing states the density of %s' % material),
               turning_inertia_kg_m2=None if rho is None else R.inertia_about_axis(P, T) * rho * 1e-15,
               generator=K['name'], detail=K['detail'], notes=notes,
               not_modelled=['tolerances: every dimension is the nominal one its row states', 'root radius of the '
                             'thread', 'fillets under the head and in the corners of a recess', 'coating thickness'])
    if want_file:
        raw = R.glb_bytes(P, T, name, extras=dict(partRef=name, material=material, condition=condition,
                                                  generator=K['name'], detail=K['detail']), crease_deg=K['crease_deg'])
        if len(raw) > K['file_limit_bytes']:
            return dict(ok=False, refusal='%s at detail %s is %.1f MB, over the %.1f MB one answer may carry: ask for a '
                        'coarser detail' % (name, K['detail'], len(raw) / 1e6, K['file_limit_bytes'] / 1e6))
        out['file'] = dict(format='glb', filename='%s.glb' % name.replace(':', '-'), contentType='model/gltf-binary',
                           bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                           contentBase64=base64.b64encode(raw).decode(), units='m', kept=False)
    return out


def _yes(v, default=True):
    return default if v in (None, '') else str(v).lower() in ('yes', 'true', '1')


def screw_render(manager=None, screw='', material='', condition='', drive='', drive_depth_mm='', drive_mouth_d_mm='',
                 detail='', file='', generator='', **_):
    """analysis mech-screw-render"""
    from mech_fasteners.custom import screw_solid as W
    K, why = settings(manager, generator, detail)
    if why:
        return dict(ok=False, refusal=why)
    b, v, why = _screw(manager, screw)
    if why:
        return dict(ok=False, refusal=why)
    if drive or drive_depth_mm not in (None, '') or drive_mouth_d_mm not in (None, ''):
        b = dict({k: _g(b, k) for k in ('material_ref', 'material_condition', 'drive_ref', 'drive_depth_mm',
                                        'drive_mouth_d_mm')}
                 if b is not None else {}, name=screw, variant_ref=_g(v, 'name'))
        b['drive_ref'] = drive or b.get('drive_ref') or ''
        for k, x in (('drive_depth_mm', drive_depth_mm), ('drive_mouth_d_mm', drive_mouth_d_mm)):
            if x not in (None, ''):
                b[k] = _f(x)
    held = _Over(manager, 'MechScrewBuild', b) if isinstance(b, dict) else manager
    p, notes, why = screw_params(held, screw, K)
    if why:
        return dict(ok=False, refusal=why)
    material = material or (_g(b, 'material_ref', '') if b is not None else '')
    condition = condition or (_g(b, 'material_condition', '') if b is not None else '')
    try:
        rings = W.screw_rings(p, K['points_round'], K['rings_per_pitch'])
    except ValueError as e:
        return dict(ok=False, refusal='%s: %s' % (screw, e))
    out = _solid(rings, screw, 'screw', manager, material, condition, K, notes, _yes(file))
    if out.get('ok'):
        out.update(variant=_g(v, 'name'), parameters=p)
        if p['drive']:
            k = len(W.drive_rings(p['drive'], p['drive_depth'], 0.0, 1, K['points_round']))
            out['thinnest_wall_mm'] = W.thinnest_wall(rings[:k], rings[k:])
    return out


class _Over:
    """a manager with one row standing in front of a table (an answer for a row nobody has saved)"""

    def __init__(self, manager, cls, r):
        t = {('r%d' % i): x for i, x in enumerate(_rows(manager, cls)) if _g(x, 'name') != _g(r, 'name')}
        t['over'] = r
        self.objectTables = dict(getattr(manager, 'objectTables', None) or {}, **{cls: t})


def bit_params(manager, name, K):
    b = row(manager, 'MechDriverBit', name)
    if b is None:
        return None, None, None, 'no MechDriverBit %r' % name
    D, why = drive_dims(manager, _g(b, 'drive_ref'), 'driver')
    if why:
        return None, None, None, why
    s = row(manager, 'MechBitShank', _g(b, 'shank_ref'))
    if s is None:
        return None, None, None, '%s: no MechBitShank %r' % (name, _g(b, 'shank_ref'))
    notes = []
    sh = dict(across_flats_mm=_f(_g(s, 'across_flats_mm')), length_mm=_f(_g(b, 'shank_length_mm')),
              groove_d_mm=_f(_g(s, 'groove_d_mm')), groove_width_mm=_f(_g(s, 'groove_width_mm')),
              groove_from_end_mm=_f(_g(s, 'groove_from_end_mm')), chamfer_mm=_f(_g(s, 'chamfer_mm')))
    if None in (sh['groove_d_mm'], sh['groove_width_mm'], sh['groove_from_end_mm']):
        sh['groove_d_mm'] = None
        notes.append('drawn without its detent groove: %s does not state it in full' % _g(s, 'name'))
    tip = dict(D, length_mm=_f(_g(b, 'tip_length_mm')), end_cone_deg=D.get('tip_cone_deg'),
               gap_mm=K['bit_gap_mm'] if _g(b, 'tip_gap_mm') is None else _f(_g(b, 'tip_gap_mm')))
    miss = [k for k, x in (('tip_length_mm', tip['length_mm']), ('shank_length_mm', sh['length_mm']),
                           ('across_flats_mm of the shank', sh['across_flats_mm'])) if x is None]
    if miss:
        return None, None, None, '%s does not state %s' % (name, miss)
    return b, dict(tip=tip, neck_d_mm=_f(_g(b, 'neck_d_mm')), neck_length_mm=_f(_g(b, 'neck_length_mm')), shank=sh), \
        notes, None


def bit_render(manager=None, bit='', material='', condition='', detail='', file='', generator='', **_):
    """analysis mech-bit-render"""
    from mech_fasteners.custom import screw_solid as W
    K, why = settings(manager, generator, detail)
    if why:
        return dict(ok=False, refusal=why)
    b, p, notes, why = bit_params(manager, bit, K)
    if why:
        return dict(ok=False, refusal=why)
    try:
        rings = W.bit_rings(p, K['points_round'])
    except ValueError as e:
        return dict(ok=False, refusal='%s: %s' % (bit, e))
    out = _solid(rings, bit, 'driver bit', manager, material or _g(b, 'material_ref', ''),
                 condition or _g(b, 'material_condition', ''), K, notes, _yes(file))
    return dict(out, parameters=p) if out.get('ok') else out


def tip_twist(p, x=0.0):
    """what the tip's section carries. A phillips tip grows from its point: the section x mm behind the plane its wings
    start at (0 = the thinnest, the low side)"""
    from mech_fasteners.custom import profiles as PF, screw_solid as W
    t = p['tip']
    return PF.twist(W.recess_section(t, -abs(t.get('gap_mm') or 0.0), x))


def carries(manager, sec, material, condition):
    """the torque a section carries in a material: yield in shear = yield strength / sqrt 3 (von Mises)"""
    y, src = prop(manager, material, 'yield_mpa', condition)
    hv, _s = prop(manager, material, 'hardness_hv', condition)
    out = dict(material=material, material_condition=condition, yield_mpa=y, yield_source=src, hardness_hv=hv)
    if y is None:
        out.update(first_yield_nm=None, full_yield_nm=None,
                   why='nothing states a yield strength for %s%s' % (material or 'the part (no material named)',
                                                                     ' in condition %r' % condition if condition else ''))
    else:
        out.update(first_yield_nm=sec['elastic_mm3'] * y * MISES * 1e-3, full_yield_nm=sec['plastic_mm3'] * y * MISES * 1e-3)
    return out


def bit_torque(manager=None, bit='', materials='', generator='', **_):
    """analysis mech-bit-torque. materials: JSON [[material, condition], ...]; empty = the bit's own"""
    K, why = settings(manager, generator)
    if why:
        return dict(ok=False, refusal=why)
    b, p, notes, why = bit_params(manager, bit, K)
    if why:
        return dict(ok=False, refusal=why)
    M = _j(materials) or [[_g(b, 'material_ref', ''), _g(b, 'material_condition', '')]]
    sec = tip_twist(p)
    return dict(ok=True, bit=bit, section=sec, answers=[carries(manager, sec, *(list(m) + [''])[:2]) for m in M],
                basis='MODEL: the tip\'s section in pure twist; first yield from the steepest stress (St Venant), full '
                      'yield with the whole section yielding; shear yield = yield strength / sqrt 3',
                not_modelled=['bending from a bit held off the screw\'s axis', 'the wedge load a cross recess puts on its '
                              'wings', 'brittle breaking before yield: a hard bit is judged by first yield', 'wear',
                              'the push the recess corners take (see mech-drive-match for which side is softer)'],
                notes=notes)


def drive_match(manager=None, bit='', screw='', torque_nm='', least_margin='', generator='', **_):
    """analysis mech-drive-match"""
    K, why = settings(manager, generator)
    if why:
        return dict(ok=False, refusal=why)
    b, p, _n, why = bit_params(manager, bit, K)
    if why:
        return dict(ok=False, refusal=why)
    sb, v, why = _screw(manager, screw)
    if why:
        return dict(ok=False, refusal=why)
    q, _n, why = screw_params(manager, screw, K)
    if why:
        return dict(ok=False, refusal=why)
    D = q['drive']
    if D is None:
        return dict(ok=False, refusal='%s states no recess to put a bit in (%r)' % (
            screw, _j(_g(v, 'axis_values_json')).get('drive')))
    from mech_fasteners.custom import screw_solid as W
    checks, t = [], p['tip']

    def add(what, ok, **more):
        checks.append(dict(check=what, ok=ok, **more))
    add('same kind of drive', D['kind'] == t['kind'], screw=D['kind'], bit=t['kind'])
    x = 0.0
    if D['kind'] == t['kind'] == 'phillips':
        seat = seat_back(D, t, q['drive_depth'])
        add('the tip goes in', seat is not None, stands_back_mm=seat,
            meaning='how far the tip stops short of the recess\'s own point plane, wedged on the flutes')
        if seat is not None:
            X = q['drive_depth'] - W.point_depth(D)
            x = X - seat
            add('the tip reaches past half the recess', x >= 0.5 * X, engaged_mm=x, recess_mm=X)
            play = _play_rad(*_pair(D, t, 0.5 * x + seat, 0.5 * x))
            add('the tip is held from turning', play is not None and play <= math.radians(K['most_play_deg']),
                play_deg=None if play is None else math.degrees(play), most_deg=K['most_play_deg'])
            add('the tip reaches the head\'s surface', t['length_mm'] - W.point_depth(t) >= x,
                tip_length_mm=t['length_mm'])
    elif D['kind'] == t['kind']:
        th, rs, rb = _pair(D, t, 0.0, 0.0)
        gap = float((rs - rb).min())
        add('the tip goes in', gap >= 0, least_gap_mm=gap)
        play = _play_rad(th, rs, rb)
        add('the tip is held from turning', play is not None and play <= math.radians(K['most_play_deg']),
            play_deg=None if play is None else math.degrees(play), most_deg=K['most_play_deg'])
        add('the tip reaches the floor of the recess', t['length_mm'] >= q['drive_depth'],
            tip_length_mm=t['length_mm'], recess_depth_mm=q['drive_depth'])
    m = _f(least_margin) or K['least_margin']
    T = _f(torque_nm)
    c = carries(manager, tip_twist(p, max(x, 0.0)), _g(b, 'material_ref', ''), _g(b, 'material_condition', ''))
    add('the bit carries the torque', None if T is None or c['first_yield_nm'] is None else c['first_yield_nm'] >= m * T,
        torque_nm=T, margin=None if not T or c['first_yield_nm'] is None else c['first_yield_nm'] / T, wanted=m, **c)
    own = (_g(sb, 'material_ref', ''), _g(sb, 'material_condition', '')) if sb is not None else ('', '')
    held = [(key, prop(manager, _g(b, 'material_ref', ''), key, _g(b, 'material_condition', ''))[0],
             prop(manager, own[0], key, own[1])[0]) for key in ('hardness_hrc', 'hardness_hv', 'yield_mpa')]
    both = next((h for h in held if h[1] is not None and h[2] is not None), None)
    add('the bit is harder than the screw', None if both is None else both[1] > both[2],
        compared_by=None if both is None else both[0], bit=None if both is None else both[1],
        screw=None if both is None else both[2])
    unknown = [k['check'] for k in checks if k['ok'] is None]
    failed = [k['check'] for k in checks if k['ok'] is False]
    return dict(ok=True, bit=bit, screw=screw, fits=not failed and not unknown, failed=failed, unknown=unknown, checks=checks,
                basis='MODEL: sections compared at every half degree; a check nothing gives a figure for is unknown, '
                      'not passed')


def _pair(D, t, xs, xb, n=720):
    """(angles, recess radii, tip radii) at the same angles, the recess xs and the tip xb behind their wing planes"""
    import numpy as np
    from mech_fasteners.custom import screw_solid as W
    ts, rs = W.recess_section(D, 0.0, xs)(n)
    tb, rb = W.recess_section(t, -abs(t.get('gap_mm') or 0.0), xb)(n)
    th = np.unique(np.concatenate([ts, tb]))
    ring = lambda a, r: np.interp(th, np.append(a, a[0] + 2 * math.pi), np.append(r, r[0]))
    return th, ring(ts, rs), ring(tb, rb)


def seat_back(D, t, depth, steps=5):
    """how far a phillips tip stands back from its recess's wing plane when pushed home, mm: the least at which every
    section of the tip lies inside the recess | None when it never does within the recess"""
    from mech_fasteners.custom import screw_solid as W
    X = depth - W.point_depth(D)

    def inside(s):
        for i in range(steps + 1):
            x = (X - s) * i / steps
            _th, rs, rb = _pair(D, t, x + s, x)
            if (rs - rb).min() < -1e-4:
                return False
        return True
    if inside(0.0):
        return 0.0
    lo, hi = 0.0, 0.98 * X
    if not inside(hi):
        return None
    for _ in range(18):
        mid = 0.5 * (lo + hi)
        lo, hi = (lo, mid) if inside(mid) else (mid, hi)
    return hi


def _play_rad(th, rs, rb, steps=600):
    """how far the tip turns inside the recess before it touches (half a repeat of the section at most) | None when it
    never touches"""
    import numpy as np
    A = np.append(th, th[0] + 2 * math.pi)
    B = np.append(rs, rs[0])
    span = math.pi / 4
    for i in range(1, steps + 1):
        a = span * i / steps
        if (np.interp(np.mod(th + a, 2 * math.pi), A, B) - rb).min() < 0:
            return span * (i - 1) / steps
    return None
