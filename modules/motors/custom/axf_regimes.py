"""
@module motors.custom.axf_regimes

Arc mrg (mrg-1): the axial-flux motor cards checked against the physics-model registry (model_regimes). Builds each
registry model's inputs from a live card, in the frame of the part it applies to (D-mrg-14): the coreless PM
stator wire sees the magnets' field at p x rev/s; the PM rotor back iron turns with the magnets and sees no
alternating flux; SRM steel sees the phase pulse rate N_r x rev/s. Evaluated at the card's highest reported speed
(the worst case for frequency effects) and rated current.

Inputs this cannot state yet stay missing and are reported 'not evaluated' (unknown stays unknown): winding position
error (it depends on the level: motors-axf-level-bands checks it per level, mrg-2), the slot field for SRM
proximity loss.
"""
import json
import math

MU0 = 4e-7 * math.pi
RHO_CU = 1.68e-8          # 20 C; the lower resistivity gives the larger skin ratio (conservative for this check)
ALPHA_CU = 0.00393
K_WINDING = 0.7           # W/mK, representative copper-enamel-air winding: UNSOURCED (D-mrg-10), flagged in output
MOTOR_MODELS = ('conductor.skin_effect.round_wire', 'conductor.proximity.round_wire',
                'magnetic.finite_core_permeability', 'magnetic.nonlinear_bh', 'magnetic.core_eddy_diffusion',
                'thermal.temperature_resistance', 'thermal.distributed_coil', 'geometry.gap_fringing',
                'manufacturing.winding_position')


def _design(manager, name):
    for r in ((getattr(manager, 'objectTables', None) or {}).get('MotorDesignDefinition') or {}).values():
        if getattr(r, 'name', None) == name:
            return r
    return None


def _top_speed(card):
    pts = [p for p in card['curve'] if p['torque_nm'] > 0]
    return max(p['speed_rps'] for p in pts) if pts else 0.0


def pm_inputs(card, P):
    rps = _top_speed(card)
    f = card['pole_pairs'] * rps
    dw = card['wire_d_mm'] * 1e-3
    ck = card['checks']
    bi = ck.get('back_iron') or {}
    G = (2 * float(P['gap_mm']) + float(P['stator_axial_mm'])) * 1e-3
    inputs = {
        'conductor.skin_effect.round_wire': dict(r=dw / 2, p=RHO_CU, f=f, u=MU0),
        'conductor.proximity.round_wire': dict(d=dw, w=2 * math.pi * f, B=ck['midplane_peak_t'], p=RHO_CU,
                                               I=card['rated_current_a']),
        'magnetic.core_eddy_diffusion': dict(_static_frame=True, _note='rotor back iron turns with the magnets: '
                                                                       'no alternating flux in its frame'),
        'thermal.temperature_resistance': dict(a=ALPHA_CU, T=card['t_winding_max_c'] - 20.0),
        'thermal.distributed_coil': dict(h=float(P.get('h_w_m2k', 10.0)),
                                         L=float(P['stator_axial_mm']) * 1e-3 / 2, k=K_WINDING),
        'geometry.gap_fringing': dict(g=G, w=float(P['magnet_d_mm']) * 1e-3),
        # the back disc carries flux one pole pitch across a magnetic gap of both magnets (mu_r ~1) plus the air gap
        'magnetic.finite_core_permeability': dict(
            l=2 * math.pi * float(P['magnet_pitch_radius_mm']) * 1e-3 / int(P['magnets_per_rotor']),
            g=G + 2 * float(P['magnet_h_mm']) * 1e-3, m=1000.0),
    }
    if bi.get('b_t') and bi.get('b_sat_t'):
        inputs['magnetic.nonlinear_bh'] = dict(B=bi['b_t'], S=bi['b_sat_t'])
    applied = ['thermal.temperature_resistance', 'geometry.gap_fringing']
    if ck.get('fem2d'):
        applied.append('magnetic.nonlinear_bh')
    notes = {'magnetic.nonlinear_bh': 'B is the ideal-iron estimate of the back-disc flux density',
             'thermal.distributed_coil': 'k_winding 0.7 W/mK is representative and unsourced',
             'magnetic.finite_core_permeability': 'coreless stator: the only iron is the back discs; mu_r 1000 '
                                                  'assumed (low-carbon steel, unsaturated)'}
    return inputs, applied, notes, dict(speed_rps=rps, frequency_hz=round(f, 3))


def srm_inputs(card, P):
    from motors.custom.axf_srm import geometry
    g = geometry(P)
    rps = _top_speed(card)
    f = card['rotor_segments'] * rps
    dw = card['wire_d_mm'] * 1e-3
    ck = card['checks']
    l_core = 4 * g['ht'] + 2 * g['tr'] + 2 * math.pi * g['rm']
    t_thick = max(g['bs'] * g['rm'], g['tb'], min(g['br'] * g['rm'], g['tr']))
    if P.get('steel_lamination_mm'):
        t_thick = float(P['steel_lamination_mm']) * 1e-3
    st = ck.get('steel') or {}
    mu = MU0 * float(st.get('sheet_mu_r') or P.get('steel_mu_ri', 1000.0))
    rho_fe = float(st.get('resistivity_ohm_m') or 1.0 / 8.41e6)
    inputs = {
        'conductor.skin_effect.round_wire': dict(r=dw / 2, p=RHO_CU, f=f, u=MU0),
        'magnetic.finite_core_permeability': dict(l=l_core, g=4 * g['gap'], m=float(P.get('steel_mu_ri', 1000.0))),
        'magnetic.nonlinear_bh': dict(B=float(ck['peak_b_t']), S=2.0),
        'magnetic.core_eddy_diffusion': dict(t=t_thick, p=rho_fe, f=f, u=mu),
        'thermal.temperature_resistance': dict(a=ALPHA_CU, T=card['t_winding_max_c'] - 20.0),
        'thermal.distributed_coil': dict(h=float(P.get('h_w_m2k', 10.0)), L=g['cw'] / 2, k=K_WINDING),
        'geometry.gap_fringing': dict(g=g['gap'], w=g['bs'] * g['rm']),
    }
    applied = ['thermal.temperature_resistance', 'magnetic.finite_core_permeability', 'magnetic.nonlinear_bh',
               'geometry.gap_fringing', 'magnetic.core_eddy_diffusion']
    notes = {'magnetic.core_eddy_diffusion': 'the card curve already ends at this edge (mrg-0)',
             'magnetic.nonlinear_bh': 'peak steel B from the FEM; B_sat 2.0 T low-carbon steel (representative)',
             'thermal.distributed_coil': 'k_winding 0.7 W/mK is representative and unsourced',
             'conductor.proximity.round_wire': 'slot field not extracted from the FEM yet: not evaluated'}
    return inputs, applied, notes, dict(speed_rps=rps, frequency_hz=round(f, 4))


def axf_regime_check(manager, design='', **_):
    """analysis motors-axf-regime-check: which physics models this axial-flux card needs (arc mrg)"""
    from model_regimes.custom.regime_check import check, summary
    from motors.custom import axial_flux as AX
    from motors.custom import axf_srm as SR
    name = design or 'axf-v1909-n50-2ph'
    d = _design(manager, name)
    if d is None:
        return dict(error='no MotorDesignDefinition %r' % name)
    P = json.loads(getattr(d, 'params_json', '{}') or '{}')
    if getattr(d, 'topology', '') == SR.TOPOLOGY:
        card = SR.srm_card(manager, name)
        build = srm_inputs
    else:
        card = AX.pm_card(manager, name, fem=True)
        build = pm_inputs
    if 'error' in card:
        return card
    inputs, applied, notes, at = build(card, P)
    res = check(manager, inputs, models=MOTOR_MODELS, applied=applied)
    for r_ in res:
        if r_['model'] in notes:
            r_['note'] = notes[r_['model']]
    return dict(design=name, model_ref=card['model_ref'], evaluated_at=at, results=res, summary=summary(res),
                contribution='copper loss only is modelled: the shares of core, eddy, proximity and mechanical '
                             'losses are UNKNOWN, not zero (D-mrg-7)',
                note='activation selects or escalates models; it is not a contribution weight')
