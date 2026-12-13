"""
@module motors.custom.axf_levels

Arc mrg (mrg-2): an axial-flux card per manufacturing level. Each level (D-mfl-12: P1 FDM, P1 resin, P2 bladed FDM)
names a process capability; its ManufacturingLimit 'dimensional_tol_mm' is the tolerance t the level holds. The
card is re-run at gap - t and gap + t, giving holding torque (and rated current) as a min-max band, and the two
manufacturing regime models are checked:
  - manufacturing.gap_tolerance:    t / g   (band above ~0.1, gap not held at 1)
  - manufacturing.winding_position: s / d   with s = t, a PROXY: the former's dimensional tolerance stands for the
                                            RMS wire position error (holds for pocketed / grooved formers only).
A limit whose basis is 'undetermined' gives no band and an unknown regime (unknown stays unknown, D-mfl-2).
Assumptions stated in the output: one tolerance applied to each gap at once (both gaps open or close together, the
worst case for torque); no stack-up of several parts (the T-tier work).
"""
import json

#: level -> process capability (D-mfl-12). Order = coarse to fine as currently believed.
LEVELS = (
    ('P1-fdm', 'process:fdm-print', 'FDM, as printed'),
    ('P1-resin', 'process:resin-print', 'UV resin, as printed'),
    ('P2-bladed-fdm', 'process:fdm-print-bladed', 'FDM refined by a warm doctor blade'),
)
LIMIT_KEY = 'dimensional_tol_mm'
MODELS = ('manufacturing.gap_tolerance', 'manufacturing.winding_position')


def _limits(manager):
    rows = list(((getattr(manager, 'objectTables', None) or {}).get('ManufacturingLimit') or {}).values())
    if rows:
        return [{k: getattr(r, k, None) for k in ('name', 'capability_ref', 'key', 'kind', 'value', 'low', 'high',
                                                    'unit', 'basis', 'source', 'notes')} for r in rows]
    from mech.mech_assembly_steps_seed import SEED_LEVEL_LIMITS        # seed fallback (tests, cold tables)
    return [dict(r) for r in SEED_LEVEL_LIMITS]


def level_tolerance(manager, capability):
    """(t_mm or None, limit dict or None). A range limit gives its HIGH end (the worst the level promises)."""
    for r in _limits(manager):
        if r.get('capability_ref') == capability and r.get('key') == LIMIT_KEY:
            if (r.get('basis') or 'undetermined') == 'undetermined':
                return None, r
            t = float(r['high']) if r.get('kind') == 'range' else float(r['value'])
            return (t if t > 0 else None), r
    return None, None


def _outputs(card):
    from motors.custom.axf_sensitivity import _out
    return {k: _out(card, k) for k in ('holding_torque_nm', 'rated_current_a', 'top_speed_rps')}


def level_bands(manager, design, levels=None):
    from model_regimes.custom.regime_check import check
    from motors.custom.axf_sensitivity import _design, _card
    from motors.custom.axf_srm import TOPOLOGY as SRM_TOP
    base = _design(manager, design)
    if base is None:
        return dict(error='no MotorDesignDefinition %r' % design)
    P0 = json.loads(base.params_json or '{}')
    srm = getattr(base, 'topology', '') == SRM_TOP
    g = float(P0['gap_mm'])
    nominal = _card(manager, base, P0, srm)
    if 'error' in nominal:
        return nominal
    wire_d = float(nominal['wire_d_mm'])
    out_nom = _outputs(nominal)
    rows = []
    for lv, cap, label in LEVELS:
        if levels and lv not in levels:
            continue
        t, lim = level_tolerance(manager, cap)
        row = dict(level=lv, label=label, capability=cap, limit=(lim or {}).get('name'),
                   basis=(lim or {}).get('basis', 'no row'), source=(lim or {}).get('source', ''))
        if t is None:
            inputs = {}
            row.update(tolerance_mm=None, band=None,
                       reading='%s: tolerance UNKNOWN (%s) - no band; measure it (coupon test)' % (
                           lv, row['basis']))
        else:
            inputs = {'manufacturing.gap_tolerance': dict(t=t * 1e-3, g=g * 1e-3),
                      'manufacturing.winding_position': dict(s=t * 1e-3, d=wire_d * 1e-3)}
            band = {}
            if t >= g:
                row['gap_not_held'] = True
                lo_card = None
            else:
                lo_card = _card(manager, base, dict(P0, gap_mm=g - t), srm)
            hi_card = _card(manager, base, dict(P0, gap_mm=g + t), srm)
            o_lo = _outputs(lo_card) if lo_card and 'error' not in lo_card else {}
            o_hi = _outputs(hi_card) if 'error' not in hi_card else {}
            for k, v0 in out_nom.items():
                vals = [v for v in (o_lo.get(k), v0, o_hi.get(k)) if v is not None]
                band[k] = dict(min=round(min(vals), 6), nominal=v0, max=round(max(vals), 6),
                               spread_pct=round(100.0 * (max(vals) - min(vals)) / v0, 1) if v0 else None) \
                    if vals else None
            ht = band['holding_torque_nm']
            row.update(tolerance_mm=t, gap_range_mm=[round(max(g - t, 0.0), 4), round(g + t, 4)], band=band,
                       reading='%s: gap %.2f +/- %.2f mm -> holding torque %.4g .. %.4g N*m (%s %%)%s' % (
                           lv, g, t, ht['min'], ht['max'], ht['spread_pct'],
                           ' - GAP NOT HELD (t >= g): rub risk' if row.get('gap_not_held') else ''))
        res = check(manager, inputs, models=MODELS, applied=['manufacturing.gap_tolerance'] if t else [])
        for r_ in res:
            if t is None:
                r_['note'] = 'the level\'s tolerance is unknown (%s): measure it' % row['basis']
            elif r_['model'] == 'manufacturing.winding_position':
                r_['note'] = 'proxy: the former\'s dimensional tolerance stands for the RMS wire position error ' \
                             '(pocketed / grooved formers only; a scramble winding has no position control)'
        row['regimes'] = [{k: r_.get(k) for k in ('model', 'pi', 'band', 'activation', 'decision', 'note')}
                          for r_ in res]
        rows.append(row)
    return dict(design=design, topology='srm' if srm else 'pm', gap_mm=g, wire_d_mm=wire_d, nominal=out_nom,
                levels=rows,
                assumptions=['one tolerance applied to each gap at once (both open or both close: worst case)',
                             'no stack-up of several parts (T-tier work, not here)',
                             'a range limit is taken at its high end'])


def axf_level_bands(manager, design='', levels='', **_):
    """analysis motors-axf-level-bands: the card as a band per manufacturing level (arc mrg, mrg-2)"""
    lv = [x.strip() for x in (levels or '').split(',') if x.strip()] or None
    return level_bands(manager, design or 'axf-v1909-iron3-2ph', lv)
