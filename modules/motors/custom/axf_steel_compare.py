"""
@module motors.custom.axf_steel_compare

Review 2026-12-15 item 4: the FIRST steel comparison on the axial-flux 6/4 SRM. A documented commercial grade
(M400-50A, pyleecan data) against one genuinely locally sourceable candidate (low-carbon mild steel sheet), on the
SAME geometry, sheet thickness, stacking factor, anneal state, winding and cooling, at MATCHED operating points (one
current, one set of speeds). Uncertainty (what each number rests on) and sourcing (how each steel is obtained) are
reported separately, never folded into one score.

Matched current: the lower of the two thermal ratings, so neither steel is run past its own rating. Torque at that
current comes from each steel's FEM psi(i) tables (stroke-mean co-energy). Iron losses at that current are scaled from
the card's rated-current field by the aligned flux-linkage ratio (eddy as B^2, hysteresis as B^alpha): an
approximation, labelled. A missing loss term stays missing: the total is then a LOWER bound and is not compared as if
it were complete.
"""
import json
import math

import numpy as np

COMMERCIAL = dict(steel_bh='M400-50A', steel_mu_ri=None)
LOCAL = dict(steel_bh='frohlich-iron', steel_mu_ri=1000.0)


def _coenergy(cur, psi, i):
    cs = np.asarray(cur, float)
    ps = np.asarray(psi, float)
    ig = np.linspace(0.0, i, 200)
    return float(np.trapz(np.interp(ig, cs, ps), ig))


def _variant_mgr(manager, base, label, patch):
    """the base design with only the steel changed, as a design row the card can read"""
    from types import SimpleNamespace as NS
    from motors.custom.axf_srm import _named, _g
    d = _named(manager, 'MotorDesignDefinition', base)
    P = json.loads(_g(d, 'params_json') or '{}')
    P.update(patch)
    P['curve_model'] = 'flat-top'
    row = NS(**{k: _g(d, k) for k in ('topology', 'drive_json', 'display_name')},
             name='%s--steel-%s' % (base, label), params_json=json.dumps(P))
    tables = dict(manager.objectTables)
    tables['MotorDesignDefinition'] = dict(tables.get('MotorDesignDefinition') or {}, **{row.name: row})
    return NS(objectTables=tables, idList=getattr(manager, 'idList', [])), row.name


def compare(manager, base='axf-srm-6s4r-lam05-mild', n_speeds=5):
    from motors.custom.axf_srm import srm_card
    from motors.custom.axf_variants import SEED_AXF_VARIANT_AXES
    steel_axis = {o['value']: o for o in json.loads(next(a for a in SEED_AXF_VARIANT_AXES
                                                         if a['axis_key'] == 'steel')['options_json'])}
    cards = {}
    for label, patch in (('commercial', COMMERCIAL), ('local', LOCAL)):
        mgr, name = _variant_mgr(manager, base, label, patch)
        c = srm_card(mgr, name)
        if c.get('error'):
            return dict(ok=False, error='%s steel: %s' % (label, c['error']))
        cards[label] = c
    i_op = min(c['rated_current_a'] for c in cards.values())
    w_top = min(c['valid_speed_max_rps'] for c in cards.values())
    speeds = [w_top * k / (n_speeds - 1) for k in range(n_speeds)]
    out = {}
    for label, c in cards.items():
        ck = c['checks']
        cur, pa, pu = ck['currents_a'], ck['psi_aligned_wb'], ck['psi_unaligned_wb']
        stroke = 2 * math.pi / (int(c['phases']) * int(c['rotor_segments']))
        t_op = (_coenergy(cur, pa, i_op) - _coenergy(cur, pu, i_op)) / stroke
        scale_b = float(np.interp(i_op, cur, pa)) / float(np.interp(c['rated_current_a'], cur, pa))
        st = ck['steel']
        rec = st['record']
        alpha = st['hysteresis'].get('alpha') or 2.0
        pts = []
        for s_ in speeds:
            ed = float(np.interp(s_, [p['speed_rps'] for p in c['curve']], [p['eddy_loss_w_est'] for p in c['curve']]))
            hy_known = st['hysteresis']['status'] != 'unknown'
            hy = float(np.interp(s_, [p['speed_rps'] for p in c['curve']],
                                 [p['hysteresis_loss_w'] or 0.0 for p in c['curve']])) if hy_known else None
            p_cu = i_op ** 2 * c['phase_resistance_ohm_hot']
            iron = ed * scale_b ** 2 + (hy * scale_b ** alpha if hy is not None else 0.0)
            p_out = t_op * 2 * math.pi * s_
            pts.append(dict(speed_rps=round(s_, 4), torque_nm=round(t_op, 6), out_w=round(p_out, 4),
                            copper_loss_w=round(p_cu, 4), eddy_loss_w=round(ed * scale_b ** 2, 5),
                            hysteresis_loss_w=None if hy is None else round(hy * scale_b ** alpha, 5),
                            loss_total_w=round(p_cu + iron, 4),
                            loss_total_basis='complete (excess loss not modelled for either)' if hy is not None
                            else 'LOWER BOUND: hysteresis missing',
                            efficiency=round(p_out / (p_out + p_cu + iron), 4) if s_ > 0 else 0.0,
                            efficiency_basis='estimate' if hy is not None else 'UPPER BOUND'))
        props = rec['properties']
        ax = steel_axis.get('m400' if label == 'commercial' else 'mild', {})
        out[label] = dict(
            grade=rec['grade'], material=rec['material'], processing=rec['processing'],
            rated_current_a=round(c['rated_current_a'], 4), valid_speed_max_rps=c['valid_speed_max_rps'],
            k_steel_stack_w_mk=round((props['thermal_conductivity'] or {}).get('k_stack_along_w_mk') or float('nan'),
                                     3),
            points=pts,
            uncertainty=dict(
                bh_curve=props['bh_curve']['status'], resistivity=props['resistivity']['status'],
                thermal_conductivity=props['thermal_conductivity'].get('status'),
                hysteresis=props['hysteresis']['status'], excess_loss=props['excess_loss']['status'],
                eddy='estimate from FEM region-mean B (peak-B upper bound on the card)',
                matched_current_losses='scaled from the rated-current field by the aligned psi ratio %.3f' % scale_b),
            sourcing=dict(availability=ax.get('availability'), basis=ax.get('basis'), source=ax.get('source'),
                          notes=ax.get('notes'), difficulty=ax.get('difficulty')))
    a, b = out['commercial'], out['local']
    return dict(
        ok=True, base_design=base, matched=dict(current_a=round(i_op, 4), speeds_rps=[round(x, 4) for x in speeds],
                                                same=['geometry', 'sheet thickness', 'stacking factor', 'anneal',
                                                      'winding', 'cooling path', 'bus voltage']),
        commercial=a, local=b,
        reading=('at %.3f A both steels give %.4f vs %.4f N m; at %.2f rev/s total loss %.3f W (%s) vs %.3f W (%s)'
                 % (i_op, a['points'][0]['torque_nm'], b['points'][0]['torque_nm'], speeds[-1],
                    a['points'][-1]['loss_total_w'], a['points'][-1]['loss_total_basis'],
                    b['points'][-1]['loss_total_w'], b['points'][-1]['loss_total_basis'])),
        not_a_ranking=('uncertainty and sourcing are separate: a lower-bound loss is not compared as complete, and '
                       'a commercial grade is not a local one'))


def axf_steel_comparison(manager, base='', n_speeds='', **_):
    """analysis motors-axf-steel-comparison"""
    r = compare(manager, base or 'axf-srm-6s4r-lam05-mild', int(n_speeds or 5))
    return r if r.get('ok') else {'error': r.get('error')}
