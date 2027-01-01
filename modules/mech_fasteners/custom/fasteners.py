"""
@module mech_fasteners.custom.fasteners

Screws and driver bits from rows (arc mfn, Dustin 2026-12-30): a row names a geometry and a material; the generator draws
it on request and nothing drawn is kept (definitions are kept, geometry is made again when asked for).

  screw_render   a MechPartVariant or a MechScrewBuild -> the solid, its mass, a glTF file
  bit_render     a MechToolBit, or one made on the spot at any size -> the same, with what it can do and what holds it
  bit_torque     the twist a bit's tip carries in its material, for every material asked
  holder_check   a bit against the devices that hold bits (holding)
  bit_size_for   from a torque and a side force to the size, the material and the holders
  drive_match    does this bit turn this screw: same drive and size, gap, depth, twist against the torque wanted,
                 which of the two is harder

A figure a row does not state is never filled in: the answer names it. MODEL, NOT MEASURED.
"""
import base64
import hashlib
import json
import math
from polariNoCode.row_values import value  # noqa: E402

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
    v = value(row, key, default)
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


def _solid(rings, name, what, manager, material, condition, K, notes, want_file, through=False, form='glb'):
    from mech_fasteners.custom import ring_solid as R
    P, T = R.mesh_through(rings) if through else R.mesh(rings)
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
        raw = R.stl_bytes(P, T, name) if form == 'stl' else R.glb_bytes(P, T, name, extras=dict(partRef=name, material=material, condition=condition,
                                                  generator=K['name'], detail=K['detail']), crease_deg=K['crease_deg'])
        if len(raw) > K['file_limit_bytes']:
            return dict(ok=False, refusal='%s at detail %s is %.1f MB, over the %.1f MB one answer may carry: ask for a '
                        'coarser detail' % (name, K['detail'], len(raw) / 1e6, K['file_limit_bytes'] / 1e6))
        out['file'] = dict(format=form, filename='%s.%s' % (name.replace(':', '-'), form),
                           contentType='model/stl' if form == 'stl' else 'model/gltf-binary',
                           bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest(),
                           contentBase64=base64.b64encode(raw).decode(), units='mm' if form == 'stl' else 'm', kept=False)
    return out


def _yes(v, default=True):
    return default if v in (None, '') else str(v).lower() in ('yes', 'true', '1')


def screw_render(manager=None, screw='', material='', condition='', drive='', drive_depth_mm='', drive_mouth_d_mm='',
                 bed_flat_mm='', detail='', file='', generator='', **_):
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
                                        'drive_mouth_d_mm', 'bed_flat_mm')}
                 if b is not None else {}, name=screw, variant_ref=_g(v, 'name'))
        b['drive_ref'] = drive or b.get('drive_ref') or ''
        for k, x in (('drive_depth_mm', drive_depth_mm), ('drive_mouth_d_mm', drive_mouth_d_mm)):
            if x not in (None, ''):
                b[k] = _f(x)
    held = _Over(manager, 'MechScrewBuild', b) if isinstance(b, dict) else manager
    p, notes, why = screw_params(held, screw, K)
    if why:
        return dict(ok=False, refusal=why)
    flat = _f(bed_flat_mm) if bed_flat_mm not in (None, '') else _f(_g(b, 'bed_flat_mm')) if b is not None else None
    if flat:
        if not 0 < flat < p['d'] / 2.0:
            return dict(ok=False, refusal='a bed flat %.3g mm from the axis does not touch a thread of %.3g mm' % (flat, p['d']))
        p['flat'] = flat
        notes = notes + ['one flat along head and thread, %.3g mm from the axis' % flat]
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


def bit_row(manager, bit='', **say):
    """a MechToolBit row, or one made up on the spot from what is said (blank = the row's own, else the defaults)"""
    b = row(manager, 'MechToolBit', bit) if bit else None
    if bit and b is None:
        return None, 'no MechToolBit %r' % bit
    keys = ('drive_ref', 'cutter_ref', 'tip_gap_mm', 'tip_length_mm', 'neck_d_mm', 'neck_length_mm', 'shank_ref',
            'shank_size_mm', 'shank_length_mm', 'material_ref', 'material_condition')
    out = {k: _g(b, k) for k in keys} if b is not None else {}
    said = {k: v for k, v in say.items() if v not in (None, '')}
    if said.get('drive_ref'):
        out.update(cutter_ref='', tip_gap_mm=None)
    if said.get('cutter_ref'):
        out['drive_ref'] = ''
    if said.get('material_ref') and not said.get('material_condition'):
        out['material_condition'] = ''
    out.update({k: _f(v) if k.endswith('_mm') else v for k, v in said.items()}, name=bit or 'bit-as-asked')
    return out, None


def shank_dims(manager, b, K):
    """the dimensions of a bit's shank from its row, at the size the bit wants -> (dims, notes, None) | (None, None, why)"""
    from mech_fasteners.custom import holding as HD
    ref = _g(b, 'shank_ref', '') or next((_g(r, 'name') for r in _rows(manager, 'MechBitShank') if _g(r, 'is_default')), '')
    r = row(manager, 'MechBitShank', ref)
    if r is None:
        return None, None, 'no MechBitShank %r' % ref
    s = dict(shape=_g(r, 'shape'), size_mm=_f(_g(r, 'size_mm')), chamfer_mm=_f(_g(r, 'chamfer_mm')) or 0.0, row=ref)
    if s['size_mm'] is None:
        return None, None, '%s states no size' % ref
    notes = []
    need = {'groove': ('d_mm', 'length_mm', 'from_end_mm'), 'flat': ('depth_mm', 'length_mm', 'from_end_mm'),
            'keyway': ('width_mm', 'depth_mm', 'length_mm', 'from_end_mm')}
    for k, dims in need.items():
        q = _j(_g(r, k + '_json'))
        if q and any(q.get(x) is None for x in dims):
            notes.append('drawn without its %s: %s does not state %s' % (k, ref, [x for x in dims if q.get(x) is None]))
        elif q:
            s[k] = q
    want = _f(_g(b, 'shank_size_mm'))
    if want is not None and abs(want - s['size_mm']) > 1e-9:
        notes.append('held size %.4g mm at will (%s is %.4g mm)%s' % (want, ref, s['size_mm'], '; its %s grown with it' % ' and '.join(
            k for k in need if s.get(k)) if any(s.get(k) for k in need) else ''))
        s = HD.scaled(s, want)
    s['length_mm'] = _f(_g(b, 'shank_length_mm')) or _f(_g(r, 'usual_length_mm')) or max(
        K['shank_length_mm'], K['shank_length_of_size'] * s['size_mm'])
    return s, notes, None


def _tip_length(D, K):
    across = {'hex': D.get('across_flats_mm'), 'six-lobe': D.get('across_points_mm'), 'phillips': D.get('g_mm')}[D['kind']]
    return max(K['tip_length_of_size'] * across, (D.get('depth_mm') or 0.0) * 1.5)


def bit_params(manager, name, K, **say):
    b, why = bit_row(manager, name, **say)
    if why:
        return None, None, None, why
    if bool(_g(b, 'drive_ref')) == bool(_g(b, 'cutter_ref')):
        return None, None, None, '%s: name a drive_ref (it turns screws) or a cutter_ref (it cuts), one of them' % b['name']
    if _g(b, 'drive_ref'):
        D, why = drive_dims(manager, _g(b, 'drive_ref'), 'driver')
        if why:
            return None, None, None, why
        gap = _f(_g(b, 'tip_gap_mm'))
        tip = dict(D, end_cone_deg=D.get('tip_cone_deg'), gap_mm=gap if gap is not None else 0.0 if D['kind'] == 'hex' else
                   K['bit_gap_mm'])
        L = _f(_g(b, 'tip_length_mm'))
        if L is None:                                        # deep enough for the recess, by the rule in the settings
            L = _tip_length(D, K)
        tip['length_mm'] = L
    else:
        c = row(manager, 'MechCutterGeometry', _g(b, 'cutter_ref'))
        if c is None:
            return None, None, None, 'no MechCutterGeometry %r' % _g(b, 'cutter_ref')
        tip = dict(kind='cutter', length_mm=_f(_g(b, 'tip_length_mm')) or _f(_g(c, 'cut_length_mm')), point_deg=_f(_g(c, 'point_deg')),
                   **{k: _f(_g(c, k)) for k in ('d_mm', 'core_mm', 'flutes', 'helix_deg', 'land_share', 'face_share')})
        miss = [k for k in ('d_mm', 'core_mm', 'flutes', 'land_share', 'face_share', 'length_mm') if tip[k] is None]
        if miss:
            return None, None, None, '%s does not state %s' % (_g(c, 'name'), miss)
    s, notes, why = shank_dims(manager, b, K)
    if why:
        return None, None, None, why
    return b, dict(tip=tip, neck_d_mm=_f(_g(b, 'neck_d_mm')), neck_length_mm=_f(_g(b, 'neck_length_mm')), shank=s), notes, None


def _material(manager, ref, condition):
    return {k: prop(manager, ref, k, condition)[0] for k in ('yield_mpa', 'youngs_modulus_gpa', 'hardness_hrc')}


def _prop1(manager):
    return lambda ref, key, condition='': prop(manager, ref, key, condition)[0]


def what_it_can_do(manager, b, p, K, torque_nm=None, side_force_n=None, least_margin=None, secs=None):
    """a bit's own strength and every holder against it"""
    from mech_fasteners.custom import holding as HD
    mat = _material(manager, _g(b, 'material_ref', ''), _g(b, 'material_condition', ''))
    secs = secs or HD.strength(p)
    m = _f(least_margin) or K['least_margin']
    bare = HD.capability(p, mat, 0.0, secs)
    H = HD.held_by(p, _rows(manager, 'MechBitHolder'), _prop1(manager), mat, m, _f(torque_nm), _f(side_force_n), secs)
    return dict(material=_g(b, 'material_ref', ''), material_condition=_g(b, 'material_condition', ''), **mat), dict(
        torque_nm=bare['torque_nm'], torque_limited_by=bare['torque_limited_by'], parts=[{k: v for k, v in q.items() if k !=
                                                                                           'side_force_at_end_n'} for q in bare['parts']],
        why=bare['why'], basis='the weakest section, each judged as its judged_at says; side force depends on how far it sticks out of its holder: '
                               'see held_by'), H, m


_SAY = ('drive_ref', 'cutter_ref', 'tip_length_mm', 'neck_d_mm', 'neck_length_mm', 'shank_ref', 'shank_size_mm',
        'shank_length_mm')


def bit_render(manager=None, bit='', drive_ref='', cutter_ref='', tip_length_mm='', neck_d_mm='', neck_length_mm='', shank_ref='',
               shank_size_mm='', shank_length_mm='', material='', condition='', save_as='', detail='', file='', generator='', **_):
    """analysis mech-bit-render: a bit from its row, or made on the spot; with what it can do and what holds it"""
    from mech_fasteners.custom import bit_solid as BS
    K, why = settings(manager, generator, detail)
    if why:
        return dict(ok=False, refusal=why)
    say = dict(drive_ref=drive_ref, cutter_ref=cutter_ref, tip_length_mm=tip_length_mm, neck_d_mm=neck_d_mm,
               neck_length_mm=neck_length_mm, shank_ref=shank_ref, shank_size_mm=shank_size_mm, shank_length_mm=shank_length_mm,
               material_ref=material, material_condition=condition)
    b, p, notes, why = bit_params(manager, bit, K, **say)
    if why:
        return dict(ok=False, refusal=why)
    name = save_as or b['name']
    try:
        rings = BS.bit_rings(p, K['points_round'])
    except ValueError as e:
        return dict(ok=False, refusal='%s: %s' % (name, e))
    out = _solid(rings, name, 'bit', manager, _g(b, 'material_ref', ''), _g(b, 'material_condition', ''), K, notes, _yes(file))
    if not out.get('ok'):
        return out
    made_of, can, held, m = what_it_can_do(manager, b, p, K)
    out.update(parameters=p, made_of=made_of, can=can, held_by=held, least_margin=m,
               holders_that_fit=[h['holder'] for h in held if h['fits']])
    if save_as:
        if manager is None or not hasattr(manager, 'objectTables'):
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        if row(manager, 'MechToolBit', save_as) is not None:
            return dict(ok=False, refusal='a bit named %r is there already' % save_as)
        from mech_fasteners.objects.fastener.MechToolBit import MechToolBit
        MechToolBit(name=save_as, display_name=save_as, basis='made on the spot from %s' % (bit or 'the figures given'),
                    is_prior=True, provenance_id='mfn-2', manager=manager,
                    **{k: v for k, v in b.items() if k != 'name' and v is not None})
        out['saved_as'] = save_as
    return out


def tip_twist(p, x=0.0):
    """what the tip's section carries. A phillips tip grows from its point: the section x mm behind the plane its wings
    start at (0 = the thinnest, the low side)"""
    from mech_fasteners.custom import bit_solid as BS, profiles as PF
    return PF.twist(BS.tip_section(p['tip'], x))


def carries(manager, sec, material, condition):
    """the torque a section carries in a material: yield in shear = yield strength / sqrt 3 (von Mises)"""
    y, src = prop(manager, material, 'yield_mpa', condition)
    out = dict(material=material, material_condition=condition, yield_mpa=y, yield_source=src)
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
                not_modelled=['the wedge load a cross recess puts on its wings', 'brittle breaking before yield: a hard bit is '
                              'judged by first yield', 'wear', 'the push the recess corners take (see mech-drive-match for '
                              'which side is softer)'],
                notes=notes)


def holder_check(manager=None, bit='', holder='', torque_nm='', side_force_n='', least_margin='', generator='', **say):
    """analysis mech-bit-holder-check: one bit against one holder, or all; what it is secure for"""
    K, why = settings(manager, generator)
    if why:
        return dict(ok=False, refusal=why)
    if holder and row(manager, 'MechBitHolder', holder) is None:
        return dict(ok=False, refusal='no MechBitHolder %r' % holder)
    b, p, notes, why = bit_params(manager, bit, K, **{k: say.get(k) for k in _SAY + ('material_ref', 'material_condition')})
    if why:
        return dict(ok=False, refusal=why)
    made_of, can, held, m = what_it_can_do(manager, b, p, K, torque_nm, side_force_n, least_margin)
    held = [h for h in held if not holder or h['holder'] == holder]
    return dict(ok=True, bit=b['name'], made_of=made_of, can=can, least_margin=m, torque_nm=_f(torque_nm),
                side_force_n=_f(side_force_n), holders=held, secure_in=[h['holder'] for h in held if h.get('secure')],
                unknown_in=[h['holder'] for h in held if h['fits'] and h.get('good_for_nm') is None], notes=notes,
                basis='MODEL: the smaller of what the bit takes and what the grip holds, over the margin; a grip whose holder '
                      'states too little is unknown, not secure')


def bit_size_for(manager=None, torque_nm='', side_force_n='', reach_mm='', drive_kind='', shank_shape='', materials='',
                 least_margin='', generator='', **_):
    """analysis mech-bit-size-for: from the load to the size, the material and the holders"""
    from mech_fasteners.custom import bit_solid as BS, holding as HD, profiles as PF
    K, why = settings(manager, generator)
    if why:
        return dict(ok=False, refusal=why)
    T, F, reach = _f(torque_nm), _f(side_force_n) or 0.0, _f(reach_mm)
    if T is None:
        return dict(ok=False, refusal='torque_nm not stated: what must the bit turn with?')
    if F and reach is None:
        return dict(ok=False, refusal='reach_mm not stated: a side force bends the bit by how far it sticks out')
    if drive_kind and drive_kind not in DRIVE_KINDS:
        return dict(ok=False, refusal='no drive of kind %r (%s)' % (drive_kind, ', '.join(DRIVE_KINDS)))
    m = _f(least_margin) or K['least_margin']
    M = [tuple((list(x) + [''])[:2]) for x in (_j(materials) or K['bit_materials'])]
    shanks = [r for r in _rows(manager, 'MechBitShank') if not shank_shape or _g(r, 'shape') == shank_shape]
    holders = _rows(manager, 'MechBitHolder')
    sect = {}                                                              # strength of every standard shank, once
    for r in shanks:
        s, _n, w = shank_dims(manager, dict(shank_ref=_g(r, 'name')), K)
        if not w:
            cuts = [''] + [c for c in BS.cuts_of(s) if c != 'groove']        # a groove sits behind the flats that turn it
            sect[_g(r, 'name')] = (r, s, [(PF.twist(f, 100, 480), PF.bending(f)) for f in (BS.shank_section(s, c) for c in cuts)])
    tips = {}
    for r in _rows(manager, 'MechDriveGeometry') if drive_kind else []:
        if _g(r, 'kind') != drive_kind:
            continue
        D, w = drive_dims(manager, _g(r, 'name'), 'driver')
        if not w:
            t = dict(D, gap_mm=0.0 if drive_kind == 'hex' else K['bit_gap_mm'], length_mm=_tip_length(D, K))
            tips[_g(r, 'name')] = HD.strength(dict(tip=t, shank=dict(shape='round', size_mm=20.0, length_mm=1.0)))[0]
    out = []
    for ref, cond in M:
        mat = _material(manager, ref, cond)
        y = mat['yield_mpa']
        if y is None:
            out.append(dict(material=ref, material_condition=cond, ok=None, why='nothing states its yield strength in that condition'))
            continue
        fits = []
        for n, (r, s, S) in sect.items():
            share = max(math.hypot(T * 1e3 / (t['elastic_mm3'] * y * MISES), F * (reach or 0.0) / (q['z_mm3'] * y)) for t, q in S)
            if share * m <= 1.0:
                g = [(_g(h, 'name'), HD.grip(s, h, y, prop(manager, _g(h, 'material_ref', ''), 'yield_mpa',
                                                           _g(h, 'material_condition', ''))[0])) for h in holders if HD.fit(s, h)[0]]
                fits.append(dict(shank=n, shape=s['shape'], size_mm=s['size_mm'], margin=1.0 / share, is_default=bool(_g(r, 'is_default')),
                                 uses=_j(_g(r, 'uses_json', '[]')) or [],
                                 holders_secure=[h for h, q in g if q['torque_nm'] is not None and q['torque_nm'] >= m * T],
                                 holders_too_weak=[h for h, q in g if q['torque_nm'] is not None and q['torque_nm'] < m * T],
                                 holders_unknown=[h for h, q in g if q['torque_nm'] is None]))
        fits.sort(key=lambda x: (x['size_mm'], -x['margin']))
        usual = next((x for x in fits if x['is_default']), None)
        held = next((x for x in fits if x['holders_secure']), None)
        pick = usual or held or (fits[0] if fits else None)
        why_pick = '' if not fits else 'the usual size is enough' if usual else (
            'the usual size is not of that shape' if shank_shape and not any(_g(r, 'is_default') for r in shanks) else
            'the usual size is too weak') + (': the smallest standard one that is enough and has a holder that keeps it' if held else
                                             ': the smallest standard one that is enough, but no holder is known to keep it')
        exact = {}
        for shape in sorted({s['shape'] for _r, s, _S in sect.values()}):
            exact[shape] = m ** (1 / 3.0) * HD.least_size(dict(shape=shape, size_mm=10.0), T, F, reach or 0.0, y, [])
        ok_tips = sorted((q['judge_mm3'] * y * MISES * 1e-3 / T, n) for n, q in tips.items()
                         if q['judge_mm3'] * y * MISES * 1e-3 >= m * T)
        out.append(dict(material=ref, material_condition=cond, ok=bool(fits) and (bool(ok_tips) or not drive_kind), yield_mpa=y,
                        least_plain_size_mm=exact, smallest_shank=fits[0]['shank'] if fits else None,
                        take=pick and pick['shank'], take_in=pick['holders_secure'] if pick else [], take_why=why_pick, shanks=fits,
                        smallest_tip=ok_tips[0][1] if ok_tips else None,
                        tips={n: x for x, n in ok_tips}, why='' if fits else 'no standard shank is enough: see least_plain_size_mm'))
    return dict(ok=True, torque_nm=T, side_force_n=F, reach_mm=reach, least_margin=m, by_material=out,
                basis='MODEL: twist and bending together at first yield (von Mises) on every section of the shank; a drive tip in '
                      'twist alone. least_plain_size_mm is the exact size of a shank with no groove, flat or keyway',
                not_modelled=['how much load a job makes: state it', 'what a side force and shock do to a grip', 'chatter, wear, heat', 'a hard bit breaking before it yields'])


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
    if p['tip']['kind'] == 'cutter':
        return dict(ok=False, refusal='%s cuts, it does not turn screws' % bit)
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
    at = 'full_yield_nm' if t['kind'] == 'phillips' else 'first_yield_nm'       # sharp corners have no first yield of their own
    add('the bit carries the torque', None if T is None or c[at] is None else c[at] >= m * T, judged_by=at,
        torque_nm=T, margin=None if not T or c[at] is None else c[at] / T, wanted=m, **c)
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
