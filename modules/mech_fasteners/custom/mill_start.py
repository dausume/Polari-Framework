"""
@module mech_fasteners.custom.mill_start

Starting values for a milling cut from published open tables (rows MechMillStart), carried over to our cutter, spindle and kind of cut.

  mill_start(...)   analysis mech-mill-start

What is carried over: the THICKNESS OF THE CHIP. feed = rpm x flutes x f, and a cut narrower than half the cutter makes chips thinner than f by 2 sqrt(e (1 - e)), e the width as a share of the cutter. So a full slot
gets less feed than the table's side cut. A smaller cutter gets a thinner chip in proportion; a larger one keeps the table's. The edge never runs faster than in the table. Depth: the table's for its own kind of cut; for a slot
NOTHING is held, so a cautious share of the cutter is taken and said. To be tried on scrap.
"""
import math

from mech_fasteners.custom.fasteners import _f, _g, _rows
from polariNoCode.analysis_calls import read_only

VERSION = 'mms-1'
#: no source: a cautious depth of a full slot in one pass, as a share of the cutter, per kind of material
SLOT_DEEP_SHARE = 0.08


def thinning(e):
    return 1.0 if e >= 0.5 else 2.0 * math.sqrt(e * (1.0 - e))


@read_only
def mill_start(manager=None, material_kind='', cutter_mm='', flutes='', rpm_most='', wide_share='', deep_mm=''):
    rows = [r for r in _rows(manager, 'MechMillStart') if not material_kind or _g(r, 'material_kind') == material_kind]
    kinds = sorted({_g(r, 'material_kind') for r in _rows(manager, 'MechMillStart')})
    if not material_kind or not rows:
        return dict(ok=False, error='material_kind is one of: %s' % ', '.join(kinds))
    d, z, top, e = _f(cutter_mm), _f(flutes), _f(rpm_most), _f(wide_share)
    if None in (d, z, top, e) or min(d, z, top) <= 0 or not 0 < e <= 1:
        return dict(ok=False, error='state cutter_mm, flutes, rpm_most (of the spindle) and wide_share (how wide the cut is, 1 = a full slot)')
    r = min(rows, key=lambda q: (abs(_g(q, 'flutes') - z), abs(_g(q, 'cutter_mm') - d)))
    d0, n0, z0 = _g(r, 'cutter_mm'), _g(r, 'rpm'), _g(r, 'flutes')
    rpm = min(top, n0 * d0 / d)                                                   # edge no faster than in the table
    share = min(d / d0, 1.0)
    out = []
    for feed, w in ((_g(r, 'feed_low_mm_min', None), _g(r, 'wide_low_share')), (_g(r, 'feed_high_mm_min', None), _g(r, 'wide_high_share'))):
        if feed is None:
            out.append(None)
            continue
        chip = feed / (n0 * z0) * thinning(w)
        out.append(dict(chip_mm=round(chip * share, 4), feed_mm_min=round(chip * share / thinning(e) * rpm * z)))
    slot = e > max(_g(r, 'wide_high_share') * 1.5, 0.25)
    steel_slot = slot and material_kind != 'aluminium'
    a = _f(deep_mm)
    one = round(max(SLOT_DEEP_SHARE * d, 0.1), 2) if slot else round(_g(r, 'deep_mm') * min(d / d0, 1.0), 2)
    return dict(ok=True, version=VERSION, verdict='not backed' if steel_slot else 'a start', rpm=round(rpm), edge_m_min=round(math.pi * d * rpm / 1000.0), low=out[0], high=out[1], begin_with_mm_min=out[0]['feed_mm_min'] if out[0] else None,
                deep_each_pass_mm=one, deep_basis='NO source: %g of the cutter, chosen' % SLOT_DEEP_SHARE if slot else 'the table\'s, in proportion to the cutter', passes=math.ceil(a / one - 1e-9) if a else None, cooling=_g(r, 'cooling'), row=_g(r, 'name'),
                why='the table gives only narrow side cuts in this material; a full slot in it is not backed by any source held' if steel_slot else '', source=_g(r, 'source'), licence=_g(r, 'licence'),
                not_known=['whether our machine is as stiff as the one of the table', 'how long the cutter may stand out', 'the load on spindle and cutter: no cutting force is held for this material', 'the surface it leaves'])
