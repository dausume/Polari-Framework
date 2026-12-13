"""
@module motors.custom.axf_sensitivity

Arc mrg (mrg-1b, D-mrg-11): numeric log-sensitivities S = d ln y / d ln x of an axial-flux model card's outputs to
its design parameters, by central differences on the card itself: each parameter is scaled by (1 +- h) in a
temporary copy of the design row, the card recomputed (nothing written), and
    S = (ln y+ - ln y-) / (ln(1 + h) - ln(1 - h)).
Two step sizes are run when asked (check='yes'); a parameter whose two estimates disagree by more than 0.1 is flagged
'noisy' (FEM meshes move with the geometry, turns are whole numbers). A parameter the design does not use gives
S = 0 and is reported 'not used'.

Ranking (D-mrg-11): parameters are ordered by |S| on the chosen output. Which manufacturing improvement each
parameter stands for is stated (gap -> machining / printing precision; fill -> winding method; lamination ->
sheet stacking; mu_r -> steel grade) so the ranking reads as "what to improve first". Sensitivity is local: it says
what a small change does at this design point, not what a large one would.
"""
import json
import math
from types import SimpleNamespace

#: parameter -> what improving it means in manufacturing terms
LEVERS = {
    'gap_mm': 'air gap: printing / machining / assembly precision (the manufacturing level)',
    'fill': 'copper fill: winding method (hand scramble, grooved spool, bladed groove)',
    'wire_d_mm': 'wire diameter (at fixed window: turns vs resistance)',
    'steel_mu_ri': 'steel initial permeability: steel grade / annealing',
    'back_iron_t_mm': 'back-disc thickness: steel stock',
    'magnet_h_mm': 'magnet thickness: magnet stock',
    'stator_axial_mm': 'stator plate thickness: thinner printed coil plates (resin / bladed FDM) narrow the magnetic gap',
    'h_w_m2k': 'cooling coefficient: airflow / heat sinking',
    'tooth_axial_mm': 'tooth height: coil window',
    'segment_axial_mm': 'rotor segment thickness',
    'back_disc_mm': 'SRM back-disc thickness',
    'steel_lamination_mm': 'lamination thickness: sheet stacking',
    't_winding_max_c': 'winding temperature limit: insulation / body material (NOT a lever we pull: designs stay '
                       'within safe limits and run cool)',
}
DEFAULT_PM = ('gap_mm', 'fill', 'magnet_h_mm', 'back_iron_t_mm', 'stator_axial_mm', 'h_w_m2k', 't_winding_max_c')
DEFAULT_SRM = ('gap_mm', 'fill', 'steel_mu_ri', 'tooth_axial_mm', 'back_disc_mm', 'h_w_m2k', 't_winding_max_c')
OUTPUTS = ('holding_torque_nm', 'rated_current_a', 'mass_kg')


def _design(manager, name):
    for r in ((getattr(manager, 'objectTables', None) or {}).get('MotorDesignDefinition') or {}).values():
        if getattr(r, 'name', None) == name:
            return r
    return None


def _card(manager, base, P, srm):
    from motors.custom import axf_srm as SR
    from motors.custom import axial_flux as AX
    tmp = 'axf-sens-tmp'
    row = SimpleNamespace(**{k: getattr(base, k, None) for k in ('topology', 'drive_json', 'description',
                                                                  'build_requirements_json', 'ladder_rung',
                                                                  'tolerance_tier', 'display_name')})
    row.name, row.params_json = tmp, json.dumps(P)
    table = manager.objectTables['MotorDesignDefinition']
    table[tmp] = row
    try:
        return SR.srm_card(manager, tmp) if srm else AX.pm_card(manager, tmp, fem=True)
    finally:
        table.pop(tmp, None)


def _out(card, key):
    if key == 'top_speed_rps':
        pts = [p for p in card['curve'] if p['torque_nm'] > 0]
        return max(p['speed_rps'] for p in pts) if pts else None
    return card.get(key)


def sensitivities(manager, design, params=None, outputs=OUTPUTS, h=0.02, check_h=None):
    from motors.custom.axf_srm import TOPOLOGY as SRM_TOP
    base = _design(manager, design)
    if base is None:
        return dict(error='no MotorDesignDefinition %r' % design)
    P0 = json.loads(base.params_json or '{}')
    srm = getattr(base, 'topology', '') == SRM_TOP
    params = list(params or (DEFAULT_SRM if srm else DEFAULT_PM))
    outputs = list(outputs) + ['top_speed_rps']
    c0 = _card(manager, base, P0, srm)
    if 'error' in c0:
        return c0
    rows, unused = [], []
    for k in params:
        if not isinstance(P0.get(k), (int, float)) or P0.get(k) in (0, None):
            unused.append(dict(param=k, why='not a positive number in this design (absent, zero or fixed by another '
                                            'param)'))
            continue
        est = {}
        for step in [h] + ([check_h] if check_h else []):
            cs = []
            for sgn in (1, -1):
                P = dict(P0)
                P[k] = P0[k] * (1 + sgn * step)
                cs.append(_card(manager, base, P, srm))
            if any('error' in c for c in cs):
                est[step] = dict(error=[c.get('error') for c in cs if 'error' in c][0])
                continue
            den = math.log(1 + step) - math.log(1 - step)
            s_ = {}
            for o in outputs:
                yp, ym = _out(cs[0], o), _out(cs[1], o)
                s_[o] = round((math.log(yp) - math.log(ym)) / den, 3) if yp and ym and yp > 0 and ym > 0 else None
            est[step] = s_
        main = est.get(h, {})
        if 'error' in main:
            rows.append(dict(param=k, lever=LEVERS.get(k, ''), error=main['error']))
            continue
        noisy = []
        if check_h and check_h in est and 'error' not in est[check_h]:
            noisy = [o for o in outputs if main.get(o) is not None and est[check_h].get(o) is not None
                     and abs(main[o] - est[check_h][o]) > 0.1]
        used = any(v not in (None, 0.0) for v in main.values())
        rows.append(dict(param=k, value=P0[k], lever=LEVERS.get(k, ''), S=main, noisy=noisy,
                         note='' if used else 'no output moved: not used by this design'))
    return dict(design=design, model=c0['model_ref'], step=h, check_step=check_h, rows=rows, unused=unused,
                base={o: _out(c0, o) for o in outputs})


def axf_sensitivity(manager, design='', params='', output='holding_torque_nm', step='', check='no', **_):
    """analysis motors-axf-sensitivity: rank design parameters (manufacturing levers) by |d ln y / d ln x|"""
    ps = [p.strip() for p in str(params or '').split(',') if p.strip()] or None
    h = float(step) if step not in (None, '') else 0.02
    r = sensitivities(manager, design or 'axf-v1909-n50-2ph', ps, h=h,
                      check_h=(h * 2.5 if str(check).lower() in ('yes', 'true', '1') else None))
    if 'error' in r:
        return r
    key = output or 'holding_torque_nm'
    ranked = sorted([x for x in r['rows'] if 'S' in x and x['S'].get(key) is not None],
                    key=lambda x: -abs(x['S'][key]))
    r['ranking'] = [dict(param=x['param'], S=x['S'][key], lever=x['lever'],
                         reading='1 %% more %s -> %+.2f %% %s' % (x['param'], x['S'][key], key)) for x in ranked]
    r['note'] = ('local log-sensitivity at this design point (central differences, step %g); not a contribution '
                 'weight and not valid for large changes (D-mrg-7/11)' % h)
    return r
