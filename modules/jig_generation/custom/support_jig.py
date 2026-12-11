"""
@module jig_generation.custom.support_jig

Work supports, generated (Dustin 2026-12-10: jigs clamp to a table or bolt to a stand; the stands that prop things up
during assembly belong with the jigs). Own designs (D-plw-14), MathShape box / cylinder rows like the other jig
generators, named by the hash of the generator version, the knob set and the geometry.

Frame: floor at z = 0, stand centred on x = y = 0; the fold axis of a carried fold jig runs along x.
  assembly-stand  top plate (bolt holes matching the jig's land holes), four legs, two foot rails along y that reach
                  past the top by foot_reach to widen the footprint against tipping
  sawhorse        a pair of trestles (top beam, two legs, two feet along y), spaced top_y apart; one trestle design
  roller-stand    a cross foot, a post and a roller (cylinder along x) whose top is at the stated height

Checks [I: rigid-body statics]:
  tipping   W c >= M_tip about the far foot edge, in the y-z plane (the swing plane of the jig's leaf).
            hand variant: the person lifts the lever round with the fold check's hand force F, perpendicular to the
            lever; M_tip is the largest moment over the swing from flat to the fold angle (default 90 deg, the tip
            rises as the leaf turns). machine variant: the motor reacts against the jig itself (internal), so it adds
            no tipping moment; the check is the weight alone.
            W = (stand + carried jig) mass x g, both masses from the boxes' volumes x the core density of the knob
            material (unknown when the material has no density row).
  fit       the stand top covers the jig footprint; the bolt holes are generated at the jig's land-hole positions.
Not covered (named): racking of the legs under a horizontal push (no brace designed), leg buckling, top plate
deflection, floor friction (sliding), the person's own reaction.
"""
import json
import math

from polariNoCode.analysis_calls import read_only

from jig_generation.jig_generation_seed import SUPPORT, SUPPORT_VERSION
from jig_generation.objects.jig._shared import loads

G = 9.80665


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _knobs(manager):
    for r in (((getattr(manager, 'objectTables', None) or {}).get('JigKnobSet') or {}).values() if manager else []):
        if _g(r, 'name') == 'knobs:SUPPORT@' + SUPPORT_VERSION:
            k = loads(_g(r, 'knobs_json', '{}'), {})
            if k:
                return dict(SUPPORT, **k), 'live JigKnobSet row'
    return dict(SUPPORT), 'seed knob set'


def _B(x0, x1, y0, y1, z0, z1):
    return ([round(x0, 4), round(y0, 4), round(z0, 4)], [round(x1, 4), round(y1, 4), round(z1, 4)])


def _vol(b):
    return (b[1][0] - b[0][0]) * (b[1][1] - b[0][1]) * (b[1][2] - b[0][2])


def _cyl_vol(c):
    return math.pi * c['r'] ** 2 * c['h']


def _fold_jig_load(manager, fold):
    """the carried fold jig: footprint, land holes (stand frame), mass volume, hand force and lever tip."""
    from jig_generation.custom.fold_jig import fold_clamp_leaf
    j = fold_clamp_leaf(manager, **fold)
    if not j.get('ok'):
        return j
    dj = j['design_json']
    fx, fy = dj['base_footprint_mm']
    b = dj['fold_width_mm']
    # the jig frame: fold line y = 0, base y in [-base_w, 0], x from -(margin+land) to b+margin+land.
    x_c = b / 2.0
    y_c = -fy / 2.0
    holes = [[round(p['origin'][0] - x_c, 4), round(p['origin'][1] - y_c, 4), p['r']]
             for p in _leaves(j['parts']['base']['spec']['tool']) if p.get('kind') == 'cylinder']
    vol = 0.0
    for name, part in j['parts'].items():
        vol += _spec_volume(part['spec'])
    hand = next(v for v in j['variants'] if v['route'] == 'hand')
    return dict(ok=True, design=j['design'], footprint=(fx, fy), holes=holes, volume_mm3=vol,
                material=j['material'], hand_force_N=hand['demand'].get('force_N'),
                hinge_y_mm=round(-y_c, 4), lever_mm=dj['lever_end_mm'],
                torque_Nm=next(v for v in j['variants'] if v['route'] == 'machine')['demand'].get('torque_Nm'))


def _leaves(spec):
    """the parts of a fuse chain (mech assembly_jigs._fuse nests base / tool)."""
    if spec.get('kind') == 'fuse':
        return _leaves(spec['base']) + _leaves(spec['tool'])
    return [spec]


def _z_extent(spec):
    zs = []
    for p in _leaves(spec):
        if p.get('kind') == 'csg':
            for r in p['rows']:
                if r.get('family') == 'primitive':
                    q = json.loads(r['parameters_json'])
                    zs += [(q['center'][2] - q['size'][2] / 2) * 10, (q['center'][2] + q['size'][2] / 2) * 10]
    return (min(zs), max(zs)) if zs else (0.0, 0.0)


def _spec_volume(spec):
    """volume (mm3) of the MathShape spec kinds the jig generators use: csg unions of non-overlapping axis boxes (rows
    in cm), cylinders, fuse chains, cuts by through-holes. Exact for these generators except where a fused cylinder
    overlaps a box: the clamp-bar nose, whose quarter inside the bar is subtracted. The selftest checks every part
    against the FreeCAD solid's volume."""
    k = spec.get('kind')
    if k == 'csg':
        tot = 0.0
        for r in spec['rows']:
            if r.get('family') == 'primitive' and r.get('primitive_kind') == 'box':
                sz = json.loads(r['parameters_json'])['size']
                tot += sz[0] * sz[1] * sz[2] * 1000.0
        return tot
    if k == 'cylinder':
        return _cyl_vol(spec)
    if k == 'fuse':
        parts = _leaves(spec)
        v = sum(_spec_volume(p) for p in parts)
        if any(p.get('kind') == 'cylinder' for p in parts) and any(p.get('kind') == 'csg' for p in parts):
            v -= sum(_cyl_vol(c) / 4.0 for c in parts if c.get('kind') == 'cylinder')
        return v
    if k == 'cut':                                   # vertical through-holes: clip each to the base's z extent
        z0, z1 = _z_extent(spec['base'])
        cut = 0.0
        for p in _leaves(spec['tool']):
            if p.get('kind') == 'cylinder' and p.get('axis') == [0, 0, 1]:
                lo, hi = max(p['origin'][2], z0), min(p['origin'][2] + p['h'], z1)
                cut += math.pi * p['r'] ** 2 * max(0.0, hi - lo)
            else:
                cut += _spec_volume(p)
        return _spec_volume(spec['base']) - cut
    return 0.0


@read_only
def work_support(manager=None, kind='', top_height_mm=None, top_x_mm=None, top_y_mm=None, material_key='', temper='',
                 thickness_mm=None, fold_width_mm=None, inside_radius_mm=None, flange_mm=None, lever_m=None,
                 fold_angle_deg=None):
    from mech.custom.assembly_geometry import sha
    from mech.custom.assembly_jigs import _fuse, _rows
    from mech.custom.part_source import _density
    assumed = [n for n, v in (('kind', kind), ('top_height_mm', top_height_mm), ('fold_angle_deg', fold_angle_deg))
               if v in (None, '')]
    kind = kind or 'assembly-stand'
    if kind not in ('assembly-stand', 'sawhorse', 'roller-stand'):
        return dict(ok=False, error='kind must be assembly-stand, sawhorse or roller-stand (a bench is any table)')
    k, k_src = _knobs(manager)
    H = _num(top_height_mm) or k['top_height_mm']
    jig = None
    if material_key and _num(thickness_mm) and _num(fold_width_mm):
        jig = _fold_jig_load(manager, dict(material_key=material_key, temper=temper, thickness_mm=thickness_mm,
                                           fold_width_mm=fold_width_mm, inside_radius_mm=inside_radius_mm,
                                           flange_mm=flange_mm, lever_m=lever_m))
        if not jig.get('ok'):
            return jig
    fx, fy = jig['footprint'] if jig else (0.0, 0.0)
    X = max(_num(top_x_mm) or 0.0, fx + 2 * k['top_margin_mm'], k['min_top_mm'])
    Y = max(_num(top_y_mm) or 0.0, fy + 2 * k['top_margin_mm'], k['min_top_mm'])
    L, t, fr = k['leg_mm'], k['top_t_mm'], k['foot_reach_mm']
    boxes, cyls, holes, qty = {}, {}, [], {}
    if kind == 'assembly-stand':
        boxes['top'] = [_B(-X / 2, X / 2, -Y / 2, Y / 2, H - t, H)]
        boxes['legs'] = [_B(sx * X / 2 - (L if sx > 0 else 0), sx * X / 2 + (0 if sx > 0 else L),
                            sy * Y / 2 - (L if sy > 0 else 0), sy * Y / 2 + (0 if sy > 0 else L), k['foot_t_mm'], H - t)
                         for sx in (-1, 1) for sy in (-1, 1)]
        boxes['feet'] = [_B(sx * X / 2 - (L if sx > 0 else 0), sx * X / 2 + (0 if sx > 0 else L), -Y / 2 - fr,
                            Y / 2 + fr, 0, k['foot_t_mm']) for sx in (-1, 1)]
        holes = [dict(kind='cylinder', r=hh[2], h=round(t + 2, 4), origin=[hh[0], hh[1], round(H - t - 1, 4)],
                      axis=[0, 0, 1]) for hh in (jig['holes'] if jig else [])]
        for grp in ('legs', 'feet'):                    # disjoint boxes: one part each (one valid solid per part)
            for n_, b_ in enumerate(boxes.pop(grp)):
                boxes['%s-%d' % (grp[:-1] if grp == 'legs' else 'foot', n_ + 1)] = [b_]
        qty = {p_: 1 for p_ in boxes}
    elif kind == 'sawhorse':
        bw, bh = k['beam_w_mm'], k['beam_h_mm']
        boxes['trestle'] = [_B(-X / 2, X / 2, -bw / 2, bw / 2, H - bh, H)] + \
                           [_B(sx * X / 2 - (L if sx > 0 else 0), sx * X / 2 + (0 if sx > 0 else L), -L / 2, L / 2,
                               k['foot_t_mm'], H - bh) for sx in (-1, 1)] + \
                           [_B(sx * X / 2 - (L if sx > 0 else 0), sx * X / 2 + (0 if sx > 0 else L), -bw / 2 - fr,
                               bw / 2 + fr, 0, k['foot_t_mm']) for sx in (-1, 1)]
        qty = dict(trestle=2)                         # spaced so the pair's tops span Y
    else:
        r = k['roller_d_mm'] / 2
        rf = k['roller_foot_mm'] / 2
        boxes['base'] = [_B(-rf, rf, -L / 2, L / 2, 0, k['foot_t_mm']),          # the cross: one bar along x and
                         _B(-L / 2, L / 2, -rf, -L / 2, 0, k['foot_t_mm']),       # two half-bars along y (no overlap)
                         _B(-L / 2, L / 2, L / 2, rf, 0, k['foot_t_mm']),
                         _B(-L / 2, L / 2, -L / 2, L / 2, k['foot_t_mm'], H - 2 * r)]
        cyls['roller'] = dict(kind='cylinder', r=round(r, 4), h=round(X, 4), origin=[round(-X / 2, 4), 0, round(H - r, 4)],
                              axis=[1, 0, 0])
        qty = dict(base=1, roller=1)
    geo = dict(boxes=boxes, cyls=cyls, holes=holes, qty=qty)
    h = sha(dict(v=SUPPORT_VERSION, kind=kind, k=k, geo=geo))[:12]
    parts = {}
    for p, bl in boxes.items():
        parts[p] = dict(spec=dict(kind='csg', rows=_rows('sup-%s-%s' % (p, h), bl), shape_ref='sup-%s-%s' % (p, h)),
                        quantity=qty[p])
    for p, c in cyls.items():
        parts[p] = dict(spec=c, quantity=qty[p])
    if holes:
        parts['top']['spec'] = dict(kind='cut', base=parts['top']['spec'], tool=_fuse(holes))
    vol = sum(_spec_volume(p['spec']) * p['quantity'] for p in parts.values())
    rho, rho_nm, rho_status = _density(manager, k['material'])
    mass_stand = vol * rho * 1e-9 if rho else None
    mass_jig = jig['volume_mm3'] * rho * 1e-9 if (jig and rho and jig['material'] == k['material']) else None
    # footprint in y (the swing plane): the feet's reach
    ys = [b[0][1] for bl in boxes.values() for b in bl if b[0][2] == 0] + [b[1][1] for bl in boxes.values() for b in bl
                                                                          if b[0][2] == 0]
    if kind == 'sawhorse':
        half = Y / 2 + k['beam_w_mm'] / 2 + fr        # the pair, trestles at y = +-Y/2
    else:
        half = max(abs(v) for v in ys) if ys else 0.0
    checks = {}
    if jig and kind == 'roller-stand':
        checks['height'] = dict(verdict='passes', roller_top_mm=H, note='set top_height_mm to the jig\'s sheet level '
                                '(stand top + jig base): the roller holds the free end of a long sheet level with it')
    elif jig:
        W = None if (mass_stand is None or (jig and mass_jig is None)) else (mass_stand + (mass_jig or 0.0)) * G
        F = jig['hand_force_N']
        if W is None or F is None:
            checks['tipping_hand'] = dict(verdict='unknown', reason='no density for %s (%s)' % (k['material'], rho_status)
                                          if W is None else 'no hand force from the fold check')
        else:
            # the leaf + lever turn about the fold line (stand frame y_h, z = H); the person's force F stays
            # perpendicular to the lever (it lifts the lever round), so at angle th the tip is at
            # (y_h + Lv cos th, H + Lv sin th) and F = F (-sin th, cos th). Moment about the far foot edge (y = -half,
            # z = 0) tending to lift the near feet: F [cos th (tip_y + half) + sin th tip_z].
            y_h, Lv = jig['hinge_y_mm'], jig['lever_mm']
            fa = _num(fold_angle_deg) or 90.0
            worst = max(((F * (math.cos(a) * (y_h + Lv * math.cos(a) + half) + math.sin(a) * (H + Lv * math.sin(a)))
                          / 1000.0, math.degrees(a)) for a in [math.radians(fa * i / 90.0) for i in range(91)]))
            m_tip, th = worst
            m_res = W * half / 1000.0
            need = max(0.0, (m_tip - m_res) / (G * half / 1000.0)) if half else None
            checks['tipping_hand'] = dict(
                verdict='passes' if m_res >= m_tip else 'fails', tipping_Nm=round(m_tip, 2), restoring_Nm=round(m_res, 2),
                worst_angle_deg=round(th, 1), fold_angle_deg=fa, force_N=F, lever_mm=Lv, hinge_y_mm=y_h,
                footprint_half_mm=round(half, 1), weight_N=round(W, 1),
                model='force perpendicular to the lever through the swing 0..fold angle; tipping about the far foot edge',
                remedy='' if m_res >= m_tip else 'bolt the feet to the floor, or add %.1f kg of ballast on the feet, or '
                                                 'widen foot_reach' % need)
        checks['tipping_machine'] = dict(verdict='passes' if W is not None else 'unknown',
                                         reason='the motor reacts against the jig (internal): no tipping moment, the '
                                                'weight alone rests on the feet' if W is not None else 'no density')
        checks['fit'] = dict(verdict='passes' if (kind == 'sawhorse' or (X >= fx and Y >= fy)) else 'fails',
                             top_mm=[round(X, 1), round(Y, 1)], jig_footprint_mm=[fx, fy],
                             bolt_holes=len(holes), note='holes generated at the jig land-hole positions'
                             if holes else 'sawhorse / roller: clamp the jig lands to the beams')
    from jig_generation.objects.jig._shared import VERDICTS
    verdict = min((c['verdict'] for c in checks.values()), key=VERDICTS.index) if checks else 'unknown'
    return dict(ok=True, design='jig:%s' % h, strategy='jig:support-%s' % kind, kind=kind,
                knob_set='knobs:SUPPORT@' + SUPPORT_VERSION, knob_source=k_src, generator_version=SUPPORT_VERSION,
                material=k['material'], parts=parts, assumed_defaults=assumed,
                design_json=dict(top_height_mm=H, top_mm=[round(X, 1), round(Y, 1)], footprint_half_y_mm=round(half, 1),
                                 volume_mm3=round(vol, 1), mass_kg=None if mass_stand is None else round(mass_stand, 3),
                                 density_basis='%s %s kg/m3 (%s)' % (rho_nm, rho, rho_status) if rho else rho_status),
                carries=None if not jig else dict(design=jig['design'], mass_kg=None if mass_jig is None else
                                                  round(mass_jig, 3)),
                checks=checks, verdict=verdict,
                not_covered=['racking of the legs under a horizontal push (no brace designed)', 'leg buckling',
                             'top plate deflection', 'floor friction (sliding)', 'the person\'s own reaction'])
