"""
@module shelving.custom.plywood_drawer

A drawer of printed_unit's outer size folded from ONE flat piece of thin plywood (Dustin 2026-12-30: "try to use the origami methods for plywood to optimize and so we can
test it"). Outside it is the printed drawer, so grooves and rails stay; the runners (flange and stop step) are strips glued on.

THE FOLD is the box maker's miter fold: a V of 90 degrees cut from the inside right through, tape outside as the hinge, glue in the V, folded shut and held until dry (woodcraft.com, Miter-Fold Veneer
Box, read 2026-12-30: veneered panel, V-groove bit, "a few layers of masking tape applied to the outside"; also DE3032180A1, 1981). What stays is a glued mitre, no bent wood. Dustin 2026-12-30: folds do
work for plywood; so this drawer and the finger-jointed one of plywood_unit are BOTH made and tested, and the better one is kept. The bend by parallel kerfs is another thing: its tightest measured radius is
50 mm (material_origami line-kerf-dense-linear), more than half this drawer's width. No strength of a folded corner in 3 mm plywood is held: test strips. A laser cuts no V: it needs the CNC with a V bit.

  net(u, t)                    -> dict(outline [(x, y)], folds [(name, (x0, y0), (x1, y1))], panels {name: (x0, x1, y0, y1)}, size_mm, area_mm2, inside_mm)
  folded(u, t)                 -> {panel: (x0, x1, y0, y1, z0, z1)}: where each panel's OUTER sizes end up; x across, y from the front (0) to the back, z up
  demands(u, t)                what the plywood, the folds and the runners' glue have to bear: numbers to compare with a test, no strength is claimed
  v_cuts(u, t)                 -> [(name, start, end)] every line the V bit runs along, folds and the four upright mitres at the front; its tip goes to the outer face
  dxf(u, t), strip(...)        the blank for the CNC, inner face up; a test strip with one fold across its middle
  runners(u)                   -> dict(volume_mm3 of the two strips)

mm, N, MPa; pure. All sizes of the net are of the OUTER face, which does not stretch when folded.
"""
from shelving.custom import printed_unit as P

FLOOR_E = 'the modulus of the sheet across its outer grain, MPa'


def _s(u, t):
    if not 0 < t < min(u['flange_t'], u['inside_w'] / 4.0):
        raise ValueError('plywood_drawer: a sheet thickness above 0 and thin beside the drawer')
    s = P.sizes(u)
    return s['box_w'], s['box_l'], s['box_h'], s['drawer_l']


def net(u, t):
    w, l, h, whole = _s(u, t)
    # the floor lies at x 0..w, y 0..l; the front folds up at y = 0, the rear wall at y = l, the sides at x = 0 and w and run on behind as the tail
    panels = {'floor': (0.0, w, 0.0, l), 'front': (0.0, w, -h, 0.0), 'rear wall': (t, w - t, l, l + h), 'side left': (-h, 0.0, 0.0, whole), 'side right': (w, w + h, 0.0, whole)}
    folds = [('front', (0.0, 0.0), (w, 0.0)), ('rear wall', (t, l), (w - t, l)), ('side left', (0.0, 0.0), (0.0, l)), ('side right', (w, 0.0), (w, l))]
    outline = [(0, -h), (w, -h), (w, 0), (w + h, 0), (w + h, whole), (w, whole), (w, l), (w - t, l), (w - t, l + h), (t, l + h), (t, l), (0, l), (0, whole), (-h, whole), (-h, 0), (0, 0)]
    area = sum((b - a) * (d - c) for a, b, c, d in panels.values())
    return dict(outline=[(float(a), float(b)) for a, b in outline], folds=folds, panels=panels, size_mm=(w + 2 * h, max(whole, l + h) + h), area_mm2=area, inside_mm=(w - 2 * t, l - 2 * t, h - t))


def folded(u, t):
    w, l, h, whole = _s(u, t)
    return {'floor': (0.0, w, 0.0, l, 0.0, t), 'front': (0.0, w, 0.0, t, 0.0, h), 'rear wall': (t, w - t, l - t, l, 0.0, h), 'side left': (0.0, t, 0.0, whole, 0.0, h), 'side right': (w - t, w, 0.0, whole, 0.0, h)}


def runners(u):
    s = P.sizes(u)
    # flange all along, higher by the step behind the box: as custom/freecad/printed_unit_parts.py
    return dict(volume_mm3=2 * u['flange_out'] * (s['drawer_l'] * u['flange_t'] + (u['tail'] - u['mouth']) * u['step']))


def demands(u, t, floor_e_mpa=None):
    """The drawer full of steel and right out, as printed_unit.loads. The floor is taken as a strip held at its two sides only, which is on the safe side."""
    w, l, h, _ = _s(u, t)
    load = P.loads(u)
    a, d, _ = net(u, t)['inside_mm']
    q = load['contents_n'] / (a * d)
    out = dict(floor_bending_mpa=q * a ** 2 / 8.0 * 6.0 / t ** 2, side_bending_mpa=load['moment_nmm'] / 2.0 * 6.0 / (t * h ** 2),
               fold_n_per_mm=q * a / 2.0,                      # what the glued fold between floor and side hands on, for each mm of its length
               runner_glue_n=load['front_n'] / 2.0,            # on one runner, at the groove's front end, over a bearing's length
               runner_glue_mpa=load['front_n'] / 2.0 / (u['bearing'] * u['flange_t']), floor_sag_mm=None)
    if floor_e_mpa is not None:
        out['floor_sag_mm'] = 5.0 * q * a ** 4 / (384.0 * floor_e_mpa * t ** 3 / 12.0)
    out['floor_e_needed_mpa'] = 5.0 * q * a ** 4 / (384.0 * P.sag_limit(u) * t ** 3 / 12.0)
    return out


def v_cuts(u, t):
    w, l, h, _ = _s(u, t)
    return [(name, a, b) for name, a, b in net(u, t)['folds']] + [('mitre %s %s' % (p, side), a, b) for side, x, out in (('left', 0.0, -h), ('right', w, w + h)) for p, a, b in (('front', (x, -h), (x, 0.0)), ('side', (x, 0.0), (out, 0.0)))]


def _dxf(t, outline, vs):
    x, y = min(a for a, _ in outline), min(b for _, b in outline)
    out = ['999', 'units: mm; sheet as measured %.2f mm, inner face up; V_CUT: 90 degree V bit, tip on the line, %.2f deep, before CUT_OUTER' % (t, t), '0', 'SECTION', '2', 'ENTITIES']
    for _, a, b in vs:
        out += ['0', 'LINE', '8', 'V_CUT', '10', '%.4f' % (a[0] - x), '20', '%.4f' % (a[1] - y), '11', '%.4f' % (b[0] - x), '21', '%.4f' % (b[1] - y)]
    out += ['0', 'POLYLINE', '8', 'CUT_OUTER', '66', '1', '70', '1']
    for a, b in outline:
        out += ['0', 'VERTEX', '8', 'CUT_OUTER', '10', '%.4f' % (a - x), '20', '%.4f' % (b - y)]
    return '\n'.join(out + ['0', 'SEQEND', '8', 'CUT_OUTER', '0', 'ENDSEC', '0', 'EOF']) + '\n'


def dxf(u, t):
    return _dxf(t, net(u, t)['outline'], v_cuts(u, t))


def strip(t, wide, leg):
    """wide along the fold, each leg `leg` long; folded and glued it is the same corner as plywood_unit.strips makes with fingers"""
    return _dxf(t, [(-leg, 0.0), (leg, 0.0), (leg, wide), (-leg, wide)], [('fold', (0.0, 0.0), (0.0, wide))])
