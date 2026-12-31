"""
@module material_origami.custom.folded_deck

STRENGTH TUNED BY FOLDING (Dustin 2026-12-31: "we should also be able to tune strengths by using origami folding ... that is how we start approaching a generator that adjusts to the requirement"). A floor
of thin metal sheet laid as PANS side by side, each with its two long edges turned down by a plain bend: the same sheet, but its metal stands where bending needs it. The generator tries sheet, depth of
fold and width of pan, and takes the lightest that meets the load.

  pan(t, wide, deep)                               section of one pan: area, second moment, moduli at the skin and at the edge turned down
  bears(t, wide, deep, q, span, e, yield_mpa)      stress and sag along the span, and of the skin between its two edges
  choose(q, span, width, material, stock, sag_mm, use)   -> the lightest, the lightest FLAT sheet beside it, and everything ruled out with its reason

THE FOLD LINES RUN ALONG THE SPAN and carry shear only, so a plain bend does; a line of slots there would let the edge go (origami_checks.fold_check). An edge turned down is pulled, not pressed, when the floor
is loaded from above; turned up it would be pressed and could buckle: not offered. NOT here: how pans are joined to one another and to the walls, a part on one spot, springback.

PLYWOOD, folded along a V groove and glued, or with ribs finger-jointed and glued under a flat floor (the same section, cut on the laser alone): a material may state e_across, yield_across_mpa (the skin bends
across its outer grain, which runs along the span) and glue_mpa (what a glued corner may bear in sliding). The corner of a pan has ONE task here, to stop skin and edge from sliding past one another; the
skin is taken as if the corner did not hold it against turning at all, so no stiffness against turning is needed and none is claimed. slides() gives that load, and it is judged like the others (Dustin's
document of 2026-12-31 was right that the corner need not decide). Corners that are only slotted together, unglued, slip: how much is not held, so they are not offered.
mm, N, MPa, kg/m3; pure; nothing has a default.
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


def slides(t, wide, deep, q, span):
    """the sliding stress in the corner at the supports, where it is largest, MPa on a glue line as wide as the sheet is thick (a mitre has 1.4 times that: on the safe side)"""
    s = pan(t, wide, deep)
    c = s['i_mm4'] / s['top_mm3']
    leg = deep - t
    return q * wide * span / 2.0 * (leg * t * (t + leg / 2.0 - c)) / s['i_mm4'] / t


def slip_needed(t, wide, deep, q, span, e, sag_mm):
    """HOW STIFF THE CORNERS MUST BE, which is not how strong they are (Dustin's document of 2026-12-31): the least stiffness against sliding, N of shear per mm of length for each mm of slip, both corners of
    a pan together, that keeps its sag along the span to sag_mm. By the rule for parts joined by yielding fasteners (EN 1995-1-1 Annex B). 0: even loose it holds; None: not even without any slip. No glue's
    stiffness is held here, so this is what a slip test has to show."""
    a1, a2, legs = wide * t, 2 * (deep - t) * t, deep - t
    own = wide * t ** 3 / 12.0 + 2 * t * legs ** 3 / 12.0
    apart = t / 2.0 + legs / 2.0

    def sag(k):
        g = 1.0 / (1.0 + math.pi ** 2 * e * a1 / (k * span ** 2)) if k else 0.0
        x2 = g * a1 * apart / (g * a1 + a2)
        return 5.0 * q * wide * span ** 4 / (384.0 * e * (own + g * a1 * (apart - x2) ** 2 + a2 * x2 ** 2))

    if sag(0.0) <= sag_mm:
        return 0.0
    lo, hi = 0.0, 1e12
    if sag(hi) > sag_mm:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2.0
        lo, hi = (lo, mid) if sag(mid) <= sag_mm else (mid, hi)
    return hi


def bears(t, wide, deep, q, span, e, yield_mpa, e_across=None, yield_across_mpa=None):
    s = pan(t, wide, deep)
    m = q * wide * span ** 2 / 8.0
    out = dict(mpa=m / min(s['top_mm3'], s['edge_mm3']), sag=5.0 * q * wide * span ** 4 / (384.0 * e * s['i_mm4']))
    if deep:                                                    # the skin as a strip from edge to edge, held at neither
        skin = 6.0 * q * wide ** 2 / 8.0 / t ** 2
        out['sag'] += 5.0 * q * wide ** 4 / (384.0 * (e_across or e) * t ** 3 / 12.0)
        out['used'] = max(out['mpa'] / yield_mpa, skin / (yield_across_mpa or yield_mpa))
        out['mpa'] = max(out['mpa'], skin)
    else:
        out['used'] = out['mpa'] / yield_mpa
    return out


def choose(q, span, width, material, stock, sag_mm, use):
    """q N/mm2 spread; width: of the whole floor; material dict(e, yield_mpa, kg_m3, and for plywood e_across, yield_across_mpa, glue_mpa); stock dict(sheets [mm], depths [mm], pans [how many side by side], least_leg: the shortest edge the folding leaf can turn)"""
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
            b = bears(t, wide, deep, q, span, material['e'], material['yield_mpa'], material.get('e_across'), material.get('yield_across_mpa'))
            glue = slides(t, wide, deep, q, span) / material['glue_mpa'] if deep and material.get('glue_mpa') else 0.0
            row.update(b, glue_used=glue, kg_m2=pan(t, wide, deep)['kg_m2_per_density'] * material['kg_m3'])
            why = [w for w, x in (('sags %.2f mm, %.2f allowed' % (b['sag'], sag_mm), b['sag'] > sag_mm), ('bears %.0f %% of its yield point, %.0f allowed' % (100 * b['used'], 100 * use), b['used'] > use),
                                  ('its corners bear %.0f %% of what glue may, %.0f allowed' % (100 * glue, 100 * use), glue > use)) if x]
            (no if why else good).append(dict(row, why='; '.join(why)))
    pick = lambda rows: min(rows, key=lambda r: (r['kg_m2'], r['bends']), default=None)
    return dict(best=pick(good), flat=pick([r for r in good if not r['deep_mm']]), good=good, ruled_out=no)
