"""
@module motors.custom.spm_search

Arc mdu (mdu-7, Dustin 2026-12-27: "experiment with direct swap of materials and optimization search a bit ... to see
what we can squeeze out if anything"): re-shape the motor of a drive unit for a magnet, inside the SAME ENVELOPE
(rotor outside diameter, bore, stack, gap, bus, output speed, hot-spot limit, cooling).

The score is the continuous OUTPUT torque at the as-built output speed with the pessimistic steel loss
(spm_iron.operating_point). The space is a row (MotorVariantAxis 'spm-shape-space'): ranges and choices with their
basis. An extra gear stage is one of the choices FOR EVERY MAGNET, so gearing is never counted as a gain of ferrite.
Method: scrambled Sobol points, then mutations around the best few (seeded, repeatable); no surrogate, no gradient.
Every point evaluated is returned with its status; a point whose magnet passes its coercivity over more than the
stated share is kept as 'bound' and cannot win.

@consumers motors.spm_radial_seed (analysis motors-spm-shape-search)
"""
import math

import numpy as np

SPACE = 'spm-shape-space'


def space(manager):
    from motors.custom import spm_radial as S
    return {o['value']: o['patch'] for o in S._j(S.named(manager, 'MotorVariantAxis', SPACE)['options_json'])}


def decode(P0, sp, u):
    """unit-cube point -> design params in the as-built envelope, or (None, why)"""
    v = {}
    for (k, d), x in zip(sorted((k, d) for k, d in sp.items() if 'low' in d or 'choices' in d), u):
        v[k] = d['choices'][min(int(x * len(d['choices'])), len(d['choices']) - 1)] if 'choices' in d else \
            d['low'] + x * (d['high'] - d['low'])
    od = P0['stator_tip_radius_mm'] + P0['gap_mm'] + P0['magnet_thickness_mm'] + P0['rotor_back_iron_mm']
    F0, spoke = P0['fem_section'], v['rotor'] == 'spoke'
    depth = v['spoke_depth_mm'] if spoke else v['magnet_mm'] + v['back_iron_mm']
    tip = od - depth - P0['gap_mm']
    Q, p = v['slots_pole_pairs']
    yoke, shoe = F0['bore_radius_mm'] + v['yoke_mm'], tip - v['shoe_mm']
    if shoe - yoke < 2.0:
        return None, v, 'coil height under 2 mm'
    arc = 2 * math.pi * (tip + P0['gap_mm']) / (2 * p)
    P = dict(P0, slots=Q, pole_pairs=p, n_magnets=2 * p, stator_tip_radius_mm=tip,
             magnet_thickness_mm=v['magnet_mm'], rotor_back_iron_mm=0.0 if spoke else v['back_iron_mm'],
             magnet_width_mm=v['magnet_arc'] * arc,
             fem_section=dict(F0, yoke_radius_mm=yoke, shoe_radius_mm=shoe, tooth_width_frac=v['tooth_width_frac']))
    if spoke:
        P['spoke'] = {'radial_mm': depth, 'magnet_frac': v['spoke_magnet_frac']}
    return P, v, None


def evaluate(ctx, magnet, u, steps=4, refine=4):
    from motors.custom import spm_iron as I
    P, v, why = decode(ctx['P0'], ctx['space'], u)
    row = dict(params=v, u=[float(x) for x in u])
    if P is None:
        return dict(row, status='refused', why=why, score=0.0)
    st = v['extra_stage']
    k = 1.0 + st[1] / st[0] if st else 1.0
    eta = ctx['space']['stage_efficiency']['value'] if st else 1.0
    try:
        r = I.operating_point(P, magnet, ctx['T'], ctx['cool'], ctx['w'] * k, ctx['phi'], ctx['cond'], ctx['volts'],
                              ctx['i_max'], 'high', steps, refine)
    except Exception as e:                           # noqa: BLE001 - a point the mesh cannot hold stays a row
        return dict(row, status='error', why='%s: %s' % (type(e).__name__, e), score=0.0)
    if 'shaft_torque_nm' not in r:
        return dict(row, score=0.0, **{q: r.get(q) for q in ('status', 'why')})
    out = float(r['shaft_torque_nm'] * k * eta * ctx['ratio'])
    ok = r['demag_area_share'] <= ctx['space']['demag_share']['max'] and r['driver_ok']
    keep = {q: (float(r[q]) if not isinstance(r[q], bool) else r[q]) for q in (
        'at_peak', 'shaft_torque_nm', 'copper_w', 'steel_w', 'rotor_w', 'f_hz', 'turns_max', 'current_a_peak',
        'driver_ok', 'efficiency', 'demag_area_share')}
    return dict(row, status='ok' if ok else 'bound', output_torque_nm=out, extra_ratio=k, score=out if ok else 0.0,
                hysteresis_domain=r['losses']['hysteresis_domain'],
                rotor_loss_counted=r['losses']['rotor_shell_max_w'] is not None,
                magnet_kg=_magnet_kg(P, magnet), **keep)


def _magnet_kg(P, mag):
    if not mag.get('density_kg_m3'):
        return None
    rf = P['stator_tip_radius_mm'] + P['gap_mm']
    if P.get('spoke'):
        a = P['spoke']['magnet_frac'] * math.pi * ((rf + P['spoke']['radial_mm']) ** 2 - rf ** 2)
    else:
        a = P['n_magnets'] * P['magnet_width_mm'] * P['magnet_thickness_mm']
    return a * P['active_length_mm'] * 1e-9 * mag['density_kg_m3']


def context(manager, unit):
    from motors.custom import spm_iron as I
    U, T, P0, cond, phi, ratio = I.base(manager, unit)
    E = P0['electrical']
    return dict(unit=U['name'], T=T, P0=P0, cond=cond, phi=phi, ratio=ratio, cool=T['cooling'][1],
                w=E['rated_rad_s'], volts=E['v_limit_ratio'] * E['bus_v'], i_max=E['i_max_a_peak'], space=space(manager))


def as_built_u(ctx):
    """the as-built shape as a point of the space (None when it is outside)"""
    P0, F = ctx['P0'], ctx['P0']['fem_section']
    arc = math.pi * (P0['stator_tip_radius_mm'] + P0['gap_mm']) / P0['pole_pairs']
    v = dict(slots_pole_pairs=[P0['slots'], P0['pole_pairs']], rotor='surface', extra_stage=None,
             magnet_mm=P0['magnet_thickness_mm'], back_iron_mm=P0['rotor_back_iron_mm'],
             yoke_mm=F['yoke_radius_mm'] - F['bore_radius_mm'], shoe_mm=P0['stator_tip_radius_mm'] - F['shoe_radius_mm'],
             tooth_width_frac=F['tooth_width_frac'], magnet_arc=P0['magnet_width_mm'] / arc)
    u = []
    for k, d in sorted((k, d) for k, d in ctx['space'].items() if 'low' in d or 'choices' in d):
        if 'choices' in d:
            u.append((d['choices'].index(v[k]) + 0.5) / len(d['choices']))
        else:
            u.append((v.get(k, (d['low'] + d['high']) / 2) - d['low']) / (d['high'] - d['low']))
    return u if all(-1e-9 <= x <= 1 + 1e-9 for x in u) else None


def search(manager=None, unit='', magnet='', extra_stage='any', n_start='24', n_refine='40', seed='1', mapper=map, **_):
    """analysis motors-spm-shape-search. extra_stage: any | none"""
    from functools import partial
    from scipy.stats import qmc
    from motors.custom import spm_radial as S
    try:
        ctx = context(manager, unit or 'mdu-yh-jm1')
    except ValueError as e:
        return dict(ok=False, refusal=str(e))
    if 'sheet_mm' not in ctx['T']:
        return dict(ok=False, refusal='%s states no sheet thickness' % ctx['unit'])
    mag, why = S.magnet_props(manager, magnet or 'opt-sintered-hexaferrite')
    if mag is None:
        return dict(ok=False, refusal=why)
    if extra_stage == 'none':
        ctx['space'] = dict(ctx['space'], extra_stage={'choices': [None]})
    d = sum(1 for v in ctx['space'].values() if 'low' in v or 'choices' in v)
    pts = list(qmc.Sobol(d, seed=int(seed)).random(int(n_start)))
    u0 = as_built_u(ctx)
    f = partial(evaluate, ctx, mag)
    rows = list(mapper(f, ([u0] if u0 else []) + pts))
    rng = np.random.default_rng(int(seed))
    left, batch = int(n_refine), 8
    while left > 0:
        top = sorted(rows, key=lambda r: -r['score'])[:4]
        width = 0.25 * left / int(n_refine) + 0.05
        new = []
        for j in range(min(batch, left)):
            u = np.array(top[j % len(top)]['u'])
            m = rng.random(d) < 0.5
            new.append(np.clip(u + m * rng.normal(0, width, d), 0, 1 - 1e-9))
        rows += list(mapper(f, new))
        left -= len(new)
    best = max(rows, key=lambda r: r['score'])
    return dict(ok=True, unit=ctx['unit'], magnet=mag['ref'], cooling=ctx['cool']['name'], n=len(rows), rows=rows,
                as_built_shape=rows[0] if u0 else None, best=best if best['score'] > 0 else None,
                basis='MODEL, 2-D, coarse mesh (check the best on a fine one); same envelope as the as-built motor '
                      'except the length an extra stage adds')
