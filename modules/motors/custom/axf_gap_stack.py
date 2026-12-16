"""
@module motors.custom.axf_gap_stack

Arc gdt (gdt-4) on arc mrg: the axial-flux air gap from a TOLERANCE STACK instead of one tolerance laid on the gap.
motors-axf-level-bands puts a level's dimensional tolerance t straight on each gap (gap +/- t) and says it does no
stack-up; here the gap is the closing dimension of a TolStack (tolerancing module): the parts that set it, each held
to the manufacturing level's tolerance, summed worst case and RSS. The card is re-run at the smallest and largest
gap, giving holding torque (and rated current, top speed) as a band per level and per method.

The seeded stack (tolerancing seed 'axf-v1909-n50-2ph:gap-pair') closes on the SUM of both gaps: magnet face to magnet
face, less the stator. Stated assumptions, in the output:
  - one gap = half the sum (the stator centred between the rotors; its axial offset is not a link)
  - both gaps change together (the worst case for torque, as level-bands)
  - links marked per_level are held to the level's tolerance; RSS takes each link's half range as its 3 sigma
A level whose tolerance is undetermined gives no band (unknown stays unknown, D-mfl-2); a stack whose nominal is not
twice the design's gap fails (the stack and the design disagree).
"""
import json

from motors.custom.axf_levels import LEVELS, _outputs, level_tolerance

DEFAULT_DESIGN = 'axf-v1909-n50-2ph'
DEFAULT_STACK = 'axf-v1909-n50-2ph:gap-pair'


def _band(base_out, cards):
    out = {}
    for k, v0 in base_out.items():
        vals = [v for v in [v0] + [c.get(k) for c in cards] if v is not None]
        out[k] = dict(min=round(min(vals), 6), nominal=v0, max=round(max(vals), 6),
                      spread_pct=round(100.0 * (max(vals) - min(vals)) / v0, 1) if v0 else None) if vals else None
    return out


def gap_stack_bands(manager, design=DEFAULT_DESIGN, stack=DEFAULT_STACK, levels=None):
    try:
        from tolerancing.custom.tol_checks import _row, _g, evaluate_stack
        from tolerancing.objects.tol._shared import loads
    except ImportError:
        return dict(verdict='unknown', error='the tolerancing module is not installed: no stack to read')
    from motors.custom.axf_sensitivity import _card, _design
    from motors.custom.axf_srm import TOPOLOGY as SRM_TOP
    base = _design(manager, design)
    if base is None:
        return dict(error='no MotorDesignDefinition %r' % design)
    row = _row(manager, 'TolStack', stack)
    if row is None:
        return dict(verdict='unknown', error='no TolStack %r' % stack)
    P0 = json.loads(base.params_json or '{}')
    srm = getattr(base, 'topology', '') == SRM_TOP
    g = float(P0['gap_mm'])
    nominal = _card(manager, base, P0, srm)
    if 'error' in nominal:
        return nominal
    out_nom = _outputs(nominal)
    caps = sorted({l.get('capability_ref') for l in loads(_g(row, 'links_json'), [])
                   if isinstance(l, dict) and l.get('per_level') and l.get('capability_ref')})
    cache, rows = {}, []

    def card_at(gap):
        if gap not in cache:
            c = _card(manager, base, dict(P0, gap_mm=gap), srm)
            cache[gap] = _outputs(c) if 'error' not in c else {}
        return cache[gap]

    for lv, cap, label in LEVELS:
        if levels and lv not in levels:
            continue
        t, lim = level_tolerance(manager, cap)
        r = dict(level=lv, label=label, capability=cap, tolerance_mm=t, basis=(lim or {}).get('basis', 'no row'))
        src = ('level %s: %s' % (lv, (lim or {}).get('name') or 'no row'))
        ev = evaluate_stack(manager, stack, {c: (t, src if t is not None else
                                                 '%s tolerance unknown (%s)' % (lv, r['basis'])) for c in caps})
        if not ev.get('ok'):
            r.update(verdict='unknown', why=ev.get('why'), reading='%s: no band - %s' % (lv, ev.get('why')))
            rows.append(r)
            continue
        if abs(ev['nominal_mm'] - 2 * g) > 1e-6:
            r.update(verdict='fails', why='the stack closes on %.4f mm, the design has 2 x %.4f mm of gap' % (
                ev['nominal_mm'], g))
            rows.append(r)
            continue
        methods = {}
        for m, lo, hi in (('worst-case', ev['worst_min_mm'], ev['worst_max_mm']),
                          ('rss', ev['rss_min_mm'], ev['rss_max_mm'])):
            glo, ghi = lo / 2.0, hi / 2.0
            closed = glo <= 0
            band = _band(out_nom, ([] if closed else [card_at(round(glo, 6))]) + [card_at(round(ghi, 6))])
            ht = band['holding_torque_nm']
            methods[m] = dict(gap_range_mm=[round(max(glo, 0.0), 4), round(ghi, 4)], gap_closes=closed, band=band,
                              reading='%s %s: gap %.3f .. %.3f mm -> holding torque %.4g .. %.4g N*m (%s %%)%s' % (
                                  lv, m, max(glo, 0.0), ghi, ht['min'], ht['max'], ht['spread_pct'],
                                  ' - GAP CLOSES: rub' if closed else ''))
        single = dict(gap_range_mm=[round(max(g - t, 0.0), 4), round(g + t, 4)],
                      note='motors-axf-level-bands lays t on each gap directly; the stack replaces that')
        r.update(verdict='fails' if methods['worst-case']['gap_closes'] else 'passes', methods=methods,
                 single_tolerance=single, link_sources=ev.get('link_sources'),
                 why='the worst-case stack closes the gap' if methods['worst-case']['gap_closes'] else '')
        rows.append(r)
    return dict(design=design, stack=stack, topology='srm' if srm else 'pm', gap_mm=g, nominal=out_nom, levels=rows,
                assumptions=['one gap = half the stack\'s closing sum (stator centred; its offset is not a link)',
                             'both gaps change together (worst case for torque)',
                             'per_level links held to the level\'s dimensional tolerance (a range at its high end)',
                             'RSS: independent, centred, each link\'s half range as 3 sigma (not a standard rule)'])


def axf_gap_stack(manager, design='', stack='', levels='', **_):
    """analysis motors-axf-gap-stack: the card as a band per level, the gap from a tolerance stack (arc gdt, gdt-4)"""
    lv = [x.strip() for x in (levels or '').split(',') if x.strip()] or None
    return gap_stack_bands(manager, design or DEFAULT_DESIGN, stack or DEFAULT_STACK, lv)
