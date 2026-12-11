"""
@module jig_generation.custom.fold_jig

The fold-clamp-leaf jig (own design, D-plw-14), generated from math definitions the same way mech's assembly jigs are:
MathShape primitive rows (boxes, cylinders) for the existing FreeCAD interpreter, named by the hash of the generator
version, the knob set and the geometry, so identical folds share one design.

Sheet frame (the OrigamiFoldLine frame): fold line along +x from 0 to b at y = 0; fixed side y < 0, flange y > 0; sheet
top face at z = t.
  base     x [-m-land, b+m+land], y [-base_w, 0], z [-base_t, 0]  the fixed side lies on it; the ends past the leaf
           are CLAMP LANDS (clear of the leaf's swing), each with a bolt hole at its centre for a stand
  clamp    x [-m, b+m], y [-clamp_w, -r_n], z [t, t + clamp_h]    clamps the fixed side; its nose is the bend die
  nose     cylinder r_n along x at (y = -r_n, z = t + r_n)        r_n = max(inside radius, nose_r_min): sets the radius
  leaf     x [-m, b+m], y [0, leaf_w], z [-leaf_t, 0]             hinged on the fold axis, turns the flange (flat pose)
  lever    x centred, lever_w wide, y [leaf_w, L], z [-leaf_t, 0]  hand variant only (L = lever length)
Hinge: two bought bolts on the fold axis (knob text). Variants (D-plw-12): hand = the lever, force = M / L from the
origami fold check; machine = a motor on the hinge axis supplying M (drive not designed: the torque is the demand).

Mounting (Dustin 2026-12-10: the jig clamps to a table or bolts to a stand): the fold torque M reacts on the base;
held at the land centres, a distance d = base_w / 2 from either base edge (the pivot), the clamps or bolts must supply
F = M / (n d) each [I: statics, the base tipping about an edge]. The rating of a clamp or bolt counts only from that
part's own data (part-scoped); with none the mount verdict is unknown.

Not covered (named): jig stiffness / leaf deflection, clamp slip, springback (overbend is a fold-line field).
"""
import json
import math

from polariNoCode.analysis_calls import read_only

from jig_generation.jig_generation_seed import FOLD_LEAF, FOLD_LEAF_VERSION
from jig_generation.objects.jig._shared import loads


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _knobs(manager):
    """the live FOLD-LEAF knob row when present, else the seed's."""
    for r in (((getattr(manager, 'objectTables', None) or {}).get('JigKnobSet') or {}).values() if manager else []):
        if _g(r, 'name') == 'knobs:FOLD-LEAF@' + FOLD_LEAF_VERSION:
            k = loads(_g(r, 'knobs_json', '{}'), {})
            if k:
                return k, 'live JigKnobSet row'
    return dict(FOLD_LEAF), 'seed knob set'


def _num(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


@read_only
def fold_clamp_leaf(manager=None, fold_line='', material_key='', temper='', thickness_mm=None, fold_width_mm=None,
                    inside_radius_mm=None, flange_mm=None, lever_m=None, line_pattern='', support='', mount=''):
    from mech.custom.assembly_geometry import sha
    from mech.custom.assembly_jigs import _fuse, _rows
    from material_origami.custom.origami_checks import fold_check, fold_line_check
    if fold_line:
        fc = fold_line_check(manager, fold_line)
        if not fc.get('ok'):
            return fc
        t, b = fc['thickness_mm'], None
        fl = next((r for r in (((getattr(manager, 'objectTables', None) or {}).get('OrigamiFoldLine') or {}).values()
                               if manager else []) if _g(r, 'name') == fold_line), None)
        pts = loads(_g(fl, 'polyline_json', '[]'), [])
        b = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)) if len(pts) > 1 else None
        r_in = _num(_g(fl, 'inside_radius_mm'))
        L = _num(_g(fl, 'lever_m')) or 0.5
    else:
        t, b, r_in = _num(thickness_mm), _num(fold_width_mm), _num(inside_radius_mm)
        L = _num(lever_m) or 0.5
        if not material_key or not t or not b:
            return dict(ok=False, error='give a fold_line, or material_key, thickness_mm and fold_width_mm')
        fc = fold_check(manager, material_key, temper, t, r_in, line_pattern or 'line-plain', b, None, 'hand', L)
    k, k_src = _knobs(manager)
    m = k['end_margin_mm']
    r_n = max(r_in or 0.0, k['nose_r_min_mm'])
    leaf_w = max(k['leaf_w_mm'], (_num(flange_mm) or 0.0) + k['flange_clear_mm'])
    lever_end = max(L * 1000.0, leaf_w + k['lever_w_mm'])
    B = lambda x0, x1, y0, y1, z0, z1: ([round(x0, 4), round(y0, 4), round(z0, 4)], [round(x1, 4), round(y1, 4), round(z1, 4)])
    land = k['land_len_mm']
    boxes = dict(base=B(-m - land, b + m + land, -k['base_w_mm'], 0, -k['base_t_mm'], 0),
                 clamp=B(-m, b + m, -k['clamp_w_mm'], -r_n, t, t + k['clamp_h_mm']),
                 leaf=B(-m, b + m, 0, leaf_w, -k['leaf_t_mm'], 0),
                 lever=B(b / 2 - k['lever_w_mm'] / 2, b / 2 + k['lever_w_mm'] / 2, leaf_w, lever_end, -k['leaf_t_mm'], 0))
    nose = dict(kind='cylinder', r=round(r_n, 4), h=round(b + 2 * m, 4), origin=[-m, -r_n, round(t + r_n, 4)],
                axis=[1, 0, 0])
    holes = [dict(kind='cylinder', r=round(k['bolt_hole_d_mm'] / 2, 4), h=round(k['base_t_mm'] + 2, 4),
                  origin=[round(x, 4), round(-k['base_w_mm'] / 2, 4), round(-k['base_t_mm'] - 1, 4)], axis=[0, 0, 1])
             for x in (-m - land / 2, b + m + land / 2)]
    h = sha(dict(v=FOLD_LEAF_VERSION, k=k, boxes=boxes, nose=nose, holes=holes))[:12]
    parts = {}
    for p in ('base', 'clamp', 'leaf'):
        parts[p] = dict(spec=dict(kind='csg', rows=_rows('fold-%s-%s' % (p, h), [boxes[p]]),
                                  shape_ref='fold-%s-%s' % (p, h)))
    parts['base']['spec'] = dict(kind='cut', base=parts['base']['spec'], tool=_fuse(holes))  # the stand bolt holes
    parts['clamp']['spec'] = _fuse([parts['clamp']['spec'], nose])         # the nose: the same cylinder spec the jig holes use
    parts['lever'] = dict(spec=dict(kind='csg', rows=_rows('fold-lever-%s' % h, [boxes['lever']]),
                                    shape_ref='fold-lever-%s' % h), variant='hand')
    checks = fc.get('checks', {})
    hf = checks.get('hand_force', {})
    torque = hf.get('torque_Nm')
    variants = [
        dict(route='hand', drive=dict(lever_m=L, lever_end_mm=round(lever_end, 1)),
             demand=dict(force_N=hf.get('force_N'), limit_N=hf.get('limit_N')),
             within_limit={'passes': 'yes', 'fails': 'no'}.get(hf.get('verdict'), 'unknown')),
        dict(route='machine', drive=dict(kind='motor on the hinge axis through a reducer', designed=False),
             demand=dict(torque_Nm=torque), within_limit='unknown',
             note='pick the motor + reducer with mech drivetrain rows (mgt-2) against this torque')]
    mounting = _mounting(manager, support or 'support:bench-edge', mount or 'mount:clamp-edge', k, torque,
                         footprint=(round(b + 2 * m + 2 * land, 1), k['base_w_mm']))
    return dict(ok=True, design='jig:%s' % h, strategy='jig:fold-clamp-leaf', knob_set='knobs:FOLD-LEAF@' + FOLD_LEAF_VERSION,
                knob_source=k_src, generator_version=FOLD_LEAF_VERSION, material=k['material'], parts=parts,
                design_json=dict(fold_width_mm=b, thickness_mm=t, nose_radius_mm=r_n, leaf_w_mm=leaf_w,
                                 base_footprint_mm=[round(b + 2 * m + 2 * land, 1), k['base_w_mm']],
                                 lands=dict(count=2, len_mm=land, bolt_hole_d_mm=k['bolt_hole_d_mm']),
                                 lever_end_mm=round(lever_end, 1), hinge=k['hinge']),
                fold_check=dict(verdict=fc.get('verdict'), checks={kk: v.get('verdict') for kk, v in checks.items()}),
                variants=variants, mounting=mounting,
                not_covered=['jig stiffness / leaf deflection under the fold torque', 'clamp slip',
                             'springback (overbend is a fold-line field)', 'machine drive not designed'])


def _row(manager, cls, name):
    from jig_generation.custom.jig_checks import _rows
    return next((r for r in _rows(manager, cls) if _g(r, 'name') == name), None)


def _mounting(manager, support, mount, k, torque_Nm, footprint):
    """the force each clamp / bolt must hold, the support fit, and verdicts from part-scoped ratings only."""
    sup, mnt = _row(manager, 'JigWorkSupport', support), _row(manager, 'JigMountInterface', mount)
    if sup is None or mnt is None:
        return dict(verdict='unknown', reason='unknown support %r or mount %r' % (support, mount))
    offered = loads(_g(sup, 'mount_refs_json', '[]'), [])
    if mount not in offered:
        return dict(verdict='fails', support=support, mount=mount,
                    reason='%s does not offer %s (offers %s)' % (support, mount, offered))
    n = 2 * int(k.get('clamps_per_end', 1))
    d = k['base_w_mm'] / 2.0 / 1000.0
    per = None if torque_Nm is None else round(torque_Nm / (n * d), 1)
    rating = _num(_g(mnt, 'clamp_rating_N')) or None
    hold = (dict(verdict='unknown', reason='no fold torque (fold check incomplete)') if per is None else
            dict(verdict='unknown', force_per_point_N=per, points=n, lever_mm=d * 1000,
                 reason='no rating for this clamp / bolt (part-scoped data only)') if rating is None else
            dict(verdict='passes' if per <= rating else 'fails', force_per_point_N=per, points=n, lever_mm=d * 1000,
                 rating_N=rating, source=_g(mnt, 'clamp_rating_source')))
    top = loads(_g(sup, 'top_size_json', '{}'), {})
    fit = (dict(verdict='unknown', footprint_mm=list(footprint), reason='support top size not stated')
           if not top.get('x_mm') or not top.get('y_mm') else
           dict(verdict='passes' if footprint[0] <= top['x_mm'] and footprint[1] <= top['y_mm'] else 'fails',
                footprint_mm=list(footprint), top_mm=[top['x_mm'], top['y_mm']]))
    from jig_generation.objects.jig._shared import VERDICTS
    v = min((hold['verdict'], fit['verdict']), key=VERDICTS.index)
    return dict(verdict=v, support=support, mount=mount, hold=hold, fit=fit,
                note='a deeper base (larger base_w) lowers the force per point; a stand bolt pattern uses the land '
                     'holes', model='[I] F = M / (n d), base tipping about an edge')
