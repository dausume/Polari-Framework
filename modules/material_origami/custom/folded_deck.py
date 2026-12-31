"""
@module material_origami.custom.folded_deck

STRENGTH TUNED BY FOLDING (Dustin 2026-12-31: "we should also be able to tune strengths by using origami folding ... that is how we start approaching a generator that adjusts to the requirement"). A floor
of thin metal sheet laid as PANS side by side, each with its two long edges turned down by a plain bend: the same sheet, but its metal stands where bending needs it. The generator tries sheet, depth of
fold and width of pan, and takes the lightest that meets the load.

  pan(t, wide, deep)                               section of one pan: area, second moment, moduli at the skin and at the edge turned down
  bears(t, wide, deep, q, span, e, yield_mpa)      stress and sag along the span, and of the skin between its two edges
  choose(q, span, width, material, stock, sag_mm, use)   -> the lightest, the lightest FLAT sheet beside it, and everything ruled out with its reason

THE FOLD LINES RUN ALONG THE SPAN and carry shear only, so a plain bend does; a line of slots there would let the edge go (origami_checks.fold_check). An edge turned down is pulled, not pressed, when the floor
is loaded from above; turned up it would be pressed and could buckle: not offered. NOT here: how pans are joined to one another and to the walls, a part on one spot, springback. For folded PLYWOOD see
folded_panel: there the glued corner decides. mm, N, MPa, kg/m3; pure; nothing has a default.
"""
import math


def pan(t, wide, deep):
    """deep: outer height of the edges turned down, 0 = flat sheet. Corners square."""
    if t <= 0 or wide <= 2 * t or (deep and deep <= t):
        raise ValueError('folded_deck: a sheet above 0, a pan wider than its two edges, edges deeper than the sheet or 0')
    legs = max(0.0, deep - t)
    area = wide * t + 2 * legs * t
    c = (wide * t * t / 2.0 + 2 * legs * t * (t + legs / 2.0)) / area                    # from the upper face down
    i = wide * t ** 3 / 12.0 + wide * t * (c - t / 2.0) ** 2 + 2 * (t * legs ** 3 / 12.0 + legs * t * (t + legs / 2.0 - c) ** 2)
    return dict(area_mm2=area, i_mm4=i, top_mm3=i / c, edge_mm3=i / (max(deep, t) - c), kg_m2_per_density=area / wide * 1e-3)


def bears(t, wide, deep, q, span, e, yield_mpa):
    s = pan(t, wide, deep)
    m = q * wide * span ** 2 / 8.0
    out = dict(mpa=m / min(s['top_mm3'], s['edge_mm3']), sag=5.0 * q * wide * span ** 4 / (384.0 * e * s['i_mm4']))
    if deep:                                                    # the skin as a strip from edge to edge, held at neither
        out['mpa'] = max(out['mpa'], 6.0 * q * wide ** 2 / 8.0 / t ** 2)
        out['sag'] += 5.0 * q * wide ** 4 / (384.0 * e * t ** 3 / 12.0)
    out['used'] = out['mpa'] / yield_mpa
    return out


def choose(q, span, width, material, stock, sag_mm, use):
    """q N/mm2 spread; width: of the whole floor; material dict(e, yield_mpa, kg_m3); stock dict(sheets [mm], depths [mm], pans [how many side by side], least_leg: the shortest edge the folding leaf can turn)"""
    if min(q, span, width, sag_mm, use) <= 0 or use > 1:
        raise ValueError('folded_deck: load, span, width, sag and use above 0, use at most 1')
    good, no = [], []
    for t in sorted(stock['sheets']):
        for deep, n in [(0.0, 1)] + [(d, n) for d in sorted(stock['depths']) for n in sorted(stock['pans'])]:
            wide = width / n
            row = dict(sheet_mm=t, deep_mm=deep, pans=n, bends=2 * n if deep else 0)
            if deep and deep < stock['least_leg']:
                no.append(dict(row, why='an edge of %g mm is shorter than the leaf can turn, %g' % (deep, stock['least_leg'])))
                continue
            b = bears(t, wide, deep, q, span, material['e'], material['yield_mpa'])
            row.update(b, kg_m2=pan(t, wide, deep)['kg_m2_per_density'] * material['kg_m3'])
            why = [w for w, x in (('sags %.2f mm, %.2f allowed' % (b['sag'], sag_mm), b['sag'] > sag_mm), ('bears %.0f %% of its yield point, %.0f allowed' % (100 * b['used'], 100 * use), b['used'] > use)) if x]
            (no if why else good).append(dict(row, why='; '.join(why)))
    pick = lambda rows: min(rows, key=lambda r: (r['kg_m2'], r['bends']), default=None)
    return dict(best=pick(good), flat=pick([r for r in good if not r['deep_mm']]), good=good, ruled_out=no)
