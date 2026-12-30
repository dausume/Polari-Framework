"""
@module motors.custom.spm_fem

Arc mdu (mdu-3): a 2-D saturating field check of the radial outer-rotor surface-PM card (motors.custom.spm_radial).
The analytic card takes the iron as ideal; this solves the r-theta section (fem_planar_magnetostatic_nl, log-polar)
with real B-H curves, so a thin rotor shell or narrow teeth show up.

- section: a whole number of repeats of the slot / pole pattern (gcd(slots, pole pairs); 24 / 28 repeats every half
  turn), periodic in theta. Stator yoke, tooth bodies, tooth shoes, tooth coils (half a slot each side), layered air
  gap, radially magnetised magnets, rotor back iron, air outside.
- no-load: each phase's linkage from the solved A at rotor steps over one electrical period; the fundamental gives
  K_t = 1.5 p lambda_1 per turn. With the turns fixed by the as-built K_t, RATIOS between magnets are the result.
- loaded: Arkkio torque with sinusoidal currents in phase with each phase's EMF, averaged over 60 electrical degrees.
- the tooth body width is NOT measurable from the published models (core and coil are one solid): it is a stated knob,
  to be swept. Blocks are taken as arc sectors. End effects are not modelled.

@consumers motors.spm_radial_seed (analysis motors-spm-field-check)
"""
import math

import numpy as np

MM = 1e-3
GAP_LAYERS = 4


def _wrap(lo, width, H):
    lo %= H
    hi = lo + width
    return [(lo, hi)] if hi <= H + 1e-12 else [(lo, H), (0.0, hi - H)]


def _call(ref):
    import importlib
    mod, fn = ref.split(':')
    return getattr(importlib.import_module(mod), fn)


def tooth_generator(name='', manager=None):
    """the MechanicalStatorToothGenerator row a design names (blank = the default one), as a dict; raises ValueError
    naming a row that is missing or not built"""
    from motors.custom import spm_radial as S
    from motors.drive_interconnect_seed import SEED_STATOR_TOOTH_GENERATORS
    name = name or next(r['name'] for r in SEED_STATOR_TOOTH_GENERATORS if r['is_default'])
    g = S.named(manager, 'MechanicalStatorToothGenerator', name)
    if g is None:
        raise ValueError('no MechanicalStatorToothGenerator %r' % name)
    if g['status'] != 'built':
        raise ValueError('stator tooth generator %s is %s: %s' % (g['name'], g['status'], g['basis']))
    return g


def tooth_prepared(P, manager=None):
    """the design's params with its tooth generator's own parameters settled"""
    g = tooth_generator(P.get('stator_tooth_generator') or '', manager)
    return _call(g['prepare_ref'])(P, g)


def tooth_prepare_parallel_shoe(P, gen):
    """prepare_ref of mst-parallel-shoe: body width and slot opening are the design's own"""
    if P.get('slot_opening_frac') is None:
        raise ValueError('%s needs slot_opening_frac' % gen['name'])
    return P


def tooth_prepare_straight_open(P, gen):
    """prepare_ref of mst-straight-open: no shoe, so the slot opening is whatever the tooth leaves"""
    return dict(P, slot_opening_frac=1.0 - P['fem_section']['tooth_width_frac'])


def tooth_regions_body_and_shoe(a, ph, sg, G):
    """regions_ref: one tooth at angle a as a body block (yoke to shoe radius, width wt) and a shoe block (shoe radius
    to the gap, width ws), with a coil side each side of the body. -> (iron regions, coil regions)"""
    X, H, iron = G['X'], G['H'], G['iron']
    regs, coils = [], []
    for lo, hi in _wrap(a - G['wt'] / 2, G['wt'], H):
        regs.append(dict(iron, x0=X(G['yoke']), x1=X(G['shoe']), y0=lo, y1=hi))
    for lo, hi in _wrap(a - G['ws'] / 2, G['ws'], H):
        regs.append(dict(iron, x0=X(G['shoe']), x1=X(G['tip']), y0=lo, y1=hi))
    for start, s in ((a - G['wt'] / 2 - G['side'], sg), (a + G['wt'] / 2, -sg)):
        for lo, hi in _wrap(start, G['side'], H):
            coils.append(dict(x0=X(G['yoke']), x1=X(G['shoe']), y0=lo, y1=hi, sign=s, frac=(hi - lo) / G['side'],
                              phase=ph))
    return regs, coils


def coils_of(Q, p):
    """[(tooth angle, phase, sign)] by the star of slots, the layout the card's winding factor uses"""
    from motors.custom import axial_flux as AX
    lay, _ = AX.coil_layout({'coils': Q}, p)
    return [(a, ph, 1.0 if math.cos(p * a - math.radians(AX.STAR_PHASE_AXIS_DEG[ph])) >= 0 else -1.0)
            for a, ph in lay]


def section(P, F, phi, iron):
    """regions, magnets, coils of the repeat, in log-polar; the teeth by the design's stator tooth generator"""
    if P.get('stator_tooth_generator'):
        P = tooth_prepared(dict(P, fem_section=F))
    Q, p = int(P['slots']), int(P['pole_pairs'])
    rep = math.gcd(Q, p)
    H = 2 * math.pi / rep
    tip = P['stator_tip_radius_mm']
    r_face = tip + P['gap_mm']
    spoke = P.get('spoke')                           # {'radial_mm', 'magnet_frac'}: flux-concentrating rotor
    r_mag = r_face + (spoke['radial_mm'] if spoke else P['magnet_thickness_mm'])
    r_out = r_mag + (0.0 if spoke else P['rotor_back_iron_mm'])
    r0 = F['bore_radius_mm'] * 0.9
    X = lambda r: math.log(r / r0)  # noqa: E731
    ts = 2 * math.pi / Q
    regs = [dict(iron, x0=X(F['bore_radius_mm']), x1=X(F['yoke_radius_mm']), y0=0.0, y1=H)]
    coils = []
    wt, ws = F['tooth_width_frac'] * ts, (1 - P['slot_opening_frac']) * ts
    lay = [c for c in coils_of(Q, p) if c[0] < H - 1e-9]
    side = (ts - wt) / 2
    lay_tooth = _call(tooth_generator(P.get('stator_tooth_generator') or '')['regions_ref'])
    for a, ph, sg in lay:
        t_regs, t_coils = lay_tooth(a, ph, sg, dict(iron=iron, X=X, H=H, yoke=F['yoke_radius_mm'],
                                                    shoe=F['shoe_radius_mm'], tip=tip, wt=wt, ws=ws, side=side))
        regs += t_regs
        coils += t_coils
    for k in range(GAP_LAYERS):
        regs.append(dict(x0=X(tip + P['gap_mm'] * k / GAP_LAYERS), x1=X(tip + P['gap_mm'] * (k + 1) / GAP_LAYERS),
                         y0=0.0, y1=H, mu_r=1.0))
    mags, wm = [], P['magnet_width_mm'] / r_face
    if spoke:
        # tangential magnets between steel poles, nothing magnetic outside them (a steel shell would short them)
        pp = math.pi / p
        wm = spoke['magnet_frac'] * pp
        for k in range(2 * p // rep):
            for lo, hi in _wrap(phi + k * pp - (pp - wm) / 2, pp - wm, H):
                regs.append(dict(iron, x0=X(r_face), x1=X(r_mag), y0=lo, y1=hi))
            for lo, hi in _wrap(phi + (k + 0.5) * pp - wm / 2, wm, H):
                mags.append(dict(x0=X(r_face), x1=X(r_mag), y0=lo, y1=hi, s=1.0 if k % 2 == 0 else -1.0, tangential=True))
        return dict(H=H, rep=rep, regs=regs, mags=mags, coils=coils, r_ref=r0 * MM, width=X(r_out * 1.25),
                    band=(X(tip) + 1e-9, X(r_face) - 1e-9))
    regs.append(dict(iron, x0=X(r_mag), x1=X(r_out), y0=0.0, y1=H))
    for k in range(2 * p // rep):
        for lo, hi in _wrap(phi + k * math.pi / p - wm / 2, wm, H):
            mags.append(dict(x0=X(r_face), x1=X(r_mag), y0=lo, y1=hi, s=1.0 if k % 2 == 0 else -1.0))
    return dict(H=H, rep=rep, regs=regs, mags=mags, coils=coils, r_ref=r0 * MM, width=X(r_out * 1.1),
                band=(X(tip) + 1e-9, X(r_face) - 1e-9))


def solve(P, F, br, mu_r, iron, phi, currents=None, refine=12, keep=False):
    """one rotor position; keep adds the mesh, A and B (spm_iron samples them); currents {phase: ampere-turns per coil} or None -> phase linkage per turn, torque, peak B"""
    from materialsScience.engines.fem_planar_magnetostatic_nl import solve_planar_magnetostatic_nl as S
    s = section(P, F, phi, iron)
    coils = [dict(x0=c['x0'], x1=c['x1'], y0=c['y0'], y1=c['y1'], sign=c['sign'],
                  turns=c['frac'] * (currents[c['phase']] if currents else 1.0)) for c in s['coils']]
    mags = [dict(x0=m['x0'], x1=m['x1'], y0=m['y0'], y1=m['y1'], br_x=0.0 if m.get('tangential') else m['s'] * br,
                 br_y=m['s'] * br if m.get('tangential') else 0.0, mu_r=mu_r)
            for m in s['mags']]
    L = P['active_length_mm'] * MM
    r = S(s['width'], s['H'], L, coils=coils, regions=s['regs'], magnets=mags, turns=1.0,
          current=1.0 if currents else 0.0, refine=refine, coords='log-polar', r_ref=s['r_ref'], periodic_y=True,
          torque_band=s['band'], include_field=True)
    if not r.get('ok'):
        return None, r.get('error', 'solve refused')
    fld = r['field']
    bxy = np.asarray(fld['B_xy_cell'])
    pts, tri = np.asarray(fld['points']), np.asarray(fld['triangles'])
    if pts.shape[0] == 2 and pts.shape[1] != 2:
        pts = pts.T
    if tri.shape[0] == 3 and tri.shape[1] != 3:
        tri = tri.T
    a = np.asarray(r['a']).ravel()
    c, ac = pts[tri].mean(axis=1), a[tri].mean(axis=1)
    e1, e2 = pts[tri[:, 1]] - pts[tri[:, 0]], pts[tri[:, 2]] - pts[tri[:, 0]]
    ar = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    h_min, hh, ha = 0.0, [], []                     # least H along the magnetisation in any magnet cell (A/m)
    for m in mags:
        sel = (c[:, 0] > m['x0']) & (c[:, 0] < m['x1']) & (c[:, 1] > m['y0']) & (c[:, 1] < m['y1'])
        if sel.any() and br:
            bp = (bxy[sel, 0] * m['br_x'] + bxy[sel, 1] * m['br_y']) / br
            h = (bp - br) / (4e-7 * math.pi * mu_r)
            h_min = min(h_min, float(h.min()))
            hh.append(h)
            ha.append(ar[sel] * np.exp(2 * c[sel, 0]))       # physical area of each cell, up to r_ref^2
    lam = {}
    for q in s['coils']:
        sel = (c[:, 0] > q['x0']) & (c[:, 0] < q['x1']) & (c[:, 1] > q['y0']) & (c[:, 1] < q['y1'])
        lam[q['phase']] = lam.get(q['phase'], 0.0) + q['sign'] * q['frac'] * float(np.average(ac[sel], weights=ar[sel]))
    rm = r.get('regionMeanBT') or []
    return dict(lam={k: v * L * s['rep'] for k, v in lam.items()}, torque=float(r['torqueNm']) * s['rep'],
                peak_b=r['peakBT'], h_min=h_min, n=len(tri),
                magnet_h=np.concatenate(hh) if hh else np.zeros(0), magnet_area=np.concatenate(ha) if ha else np.zeros(0), newton=r.get('newtonIterations'),
                region_b=[None if b is None else float(b) for b in rm],
                **(dict(mesh=(pts, tri, a, bxy), section=s) if keep else {})), None


def demag_share(r, h_c):
    """share of the magnet area whose reverse field passes the coercivity h_c (A/m)"""
    a = r['magnet_area'].sum()
    return float(r['magnet_area'][r['magnet_h'] < -h_c].sum() / a) if a else 0.0


def no_load(P, F, br, mu_r, iron, steps=6, refine=12):
    """fundamental phase linkage per turn per coil series (Wb) over half an electrical period (half-wave symmetry)"""
    p = int(P['pole_pairs'])
    th = [math.pi / p * k / steps for k in range(steps)]
    rows = []
    for t in th:
        r, err = solve(P, F, br, mu_r, iron, t, None, refine)
        if err:
            return None, err
        rows.append(r)
    ph = {}
    for k in ('A', 'B', 'C'):
        z = 2.0 / steps * sum(r['lam'][k] * complex(math.cos(p * t), -math.sin(p * t)) for r, t in zip(rows, th))
        ph[k] = z
    return dict(lam1={k: abs(z) for k, z in ph.items()}, arg={k: math.atan2(z.imag, z.real) for k, z in ph.items()},
                peak_b=max(r['peak_b'] for r in rows), cogging=[r['torque'] for r in rows], elements=rows[0]['n']), None


def loaded(P, F, br, mu_r, iron, nl, at_peak, steps=2, refine=8):
    """mean torque with sinusoidal currents of at_peak ampere-turns per coil in phase with the EMF.

    The band torque carries a mesh bias that does not depend on the current (it is non-zero at no load in a position
    where symmetry makes it zero), so each step is solved at +i and -i and HALF THE DIFFERENCE is the torque; the bias
    is returned. Cross-check: the same solves' linkages, T = -sum_k i_k dlambda_k/dtheta with the fundamental, i.e.
    1.5 p lambda_q."""
    p = int(P['pole_pairs'])
    tq, bias, lq, hm = [], [], [], []
    for k in range(steps):
        t = math.pi / 3 / p * k / steps
        cur = {q: -at_peak * math.sin(p * t + nl['arg'][q]) for q in ('A', 'B', 'C')}
        a, err = solve(P, F, br, mu_r, iron, t, cur, refine)
        if err:
            return None, err
        b, err = solve(P, F, br, mu_r, iron, t, {q: -v for q, v in cur.items()}, refine)
        if err:
            return None, err
        tq.append(-(a['torque'] - b['torque']) / 2)          # the band gives the torque on the inside (the stator)
        bias.append(-(a['torque'] + b['torque']) / 2)
        hm.append(min(a['h_min'], b['h_min']))
        lq.append(2.0 / 3.0 * sum((a['lam'][q] + b['lam'][q]) / 2 * math.cos(p * t + nl['arg'][q])
                                  for q in ('A', 'B', 'C')))
    return dict(torque_nm=float(np.mean(tq)), bias_nm=float(np.mean(bias)),
                torque_from_linkage_nm=1.5 * p * float(np.mean(lq)) * at_peak, h_min_a_m=min(hm), steps=tq), None


def field_check(manager=None, design='', magnets='opt-ndfeb,opt-sintered-hexaferrite', thickness='1,3',
                tooth_width_fracs='0.45,0.35,0.55', load='yes', **_):
    """analysis motors-spm-field-check: K_t RATIOS to the as-built magnet from the saturating field, beside the
    analytic card's, for each stated tooth width; torque at the peak current at the first tooth width"""
    from motors.custom import spm_radial as S
    design = design or 'spm-yh-wk5515h-ref'
    P0, why = S._design_params(manager, design)
    if P0 is None:
        return dict(ok=False, refusal=why)
    G = P0.get('fem_section')
    if not G:
        return dict(ok=False, refusal='%r holds no fem_section (yoke and shoe radii, sheet curve)' % design)
    iron = dict(bh=G['bh'])
    lam_ref = P0['electrical']['kt_nm_a_peak'] / 1.5 / P0['pole_pairs']
    calib = S.card(manager, P0)['calibration']
    rows = []
    for j, tw in enumerate(float(v) for v in str(tooth_width_fracs).split(',')):
        g, turns = dict(G, tooth_width_frac=tw), None
        for ref in [P0['magnet']] + [m.strip() for m in magnets.split(',') if m.strip() != P0['magnet']]:
            mag, why = S.magnet_props(manager, ref)
            if mag is None:
                rows.append(dict(tooth_width_frac=tw, magnet=ref, status='unknown', why=why))
                continue
            for x in (float(v) for v in str(thickness).split(',')):
                P = dict(P0, magnet=ref, magnet_thickness_mm=P0['magnet_thickness_mm'] * x)
                mu = mag['mu_r'][0]
                nl, err = no_load(P, g, mag['b_r_t'], mu, iron, 6, 8)
                if err:
                    rows.append(dict(tooth_width_frac=tw, magnet=ref, thickness_x=x, status='error', why=err))
                    continue
                lam = sum(nl['lam1'].values()) / 3
                turns = turns or lam_ref / lam
                kt = 1.5 * P0['pole_pairs'] * lam * turns
                r = dict(tooth_width_frac=tw, magnet=ref, thickness_x=x, status='ok', turns_per_coil=round(turns, 2),
                         kt_nm_a_peak=round(kt, 5), kt_ratio=round(kt / P0['electrical']['kt_nm_a_peak'], 4),
                         analytic_ratio=round(S.card(manager, P, calib)['kt_nm_a_peak']
                                              / P0['electrical']['kt_nm_a_peak'], 4), peak_b_t=round(nl['peak_b'], 3))
                if str(load).lower() in ('yes', 'true', '1') and j == 0:
                    i = P0['electrical']['i_max_a_peak']
                    ld, err = loaded(P, g, mag['b_r_t'], mu, iron, nl, i * turns)
                    r['peak_load'] = dict(why=err) if err else dict(
                        {k: round(v, 4) for k, v in ld.items() if k != 'steps'}, linear_nm=round(kt * i, 4))
                rows.append(r)
    return dict(ok=True, design=design, rows=rows, iron=G['bh'],
                basis='MODEL, 2-D: sheet and shell curve assumed (%s), tooth width a knob; cogging NOT reported (the '
                      'mesh bias of the band torque is as large as the cogging looked for)' % G['bh'])


ROUTE_AXIS = 'spm-ferrite-route'


def _heat_figure(P, g, lam):
    """phase linkage per turn x sqrt(coil side area / mean turn): torque at equal copper heat and equal copper share,
    whatever the turns (the coil keeps 0.2 mm of liner, as the thermal card)"""
    ts = 2 * math.pi * P['stator_tip_radius_mm'] / P['slots']
    pitch = math.pi * (g['shoe_radius_mm'] + g['yoke_radius_mm']) / P['slots']
    w = pitch * (1 - g['tooth_width_frac']) / 2 - g.get('liner_mm', 0.2)
    return lam * math.sqrt(w * (g['shoe_radius_mm'] - g['yoke_radius_mm']) / (2 * P['active_length_mm'] + 2 * ts))


def ferrite_routes(manager=None, design='', routes='', load='yes', **_):
    """analysis motors-spm-ferrite-routes: each option of the spm-ferrite-route axis row (a patch: tooth_width_frac,
    stack_x, magnet_thickness_x, spoke, extra_stage) against the as-built magnet at EQUAL COPPER HEAT"""
    from gears.custom.planetary import planetary_ratio
    from motors.custom import spm_radial as S
    design = design or 'spm-yh-wk4310h-ref'
    P0, why = S._design_params(manager, design)
    if P0 is None or not P0.get('fem_section'):
        return dict(ok=False, refusal=why or '%r holds no fem_section' % design)
    ax = S.named(manager, 'MotorVariantAxis', ROUTE_AXIS)
    if ax is None:
        return dict(ok=False, refusal='no MotorVariantAxis %r' % ROUTE_AXIS)
    want = [x.strip() for x in str(routes or '').split(',') if x.strip()]
    g0 = dict(P0['fem_section'], tooth_width_frac=P0['fem_section'].get('tooth_width_frac', 0.45))
    iron, E = dict(bh=g0['bh']), P0['electrical']
    mag0, why = S.magnet_props(manager, P0['magnet'])
    if mag0 is None:
        return dict(ok=False, refusal=why)
    nl0, err = no_load(P0, g0, mag0['b_r_t'], mag0['mu_r'][0], iron, 6, 8)
    if err:
        return dict(ok=False, refusal=err)
    lam0 = nl0['lam1']['A']
    ref, turns = _heat_figure(P0, g0, lam0), E['kt_nm_a_peak'] / 1.5 / P0['pole_pairs'] / lam0
    rows = []
    for o in S._j(ax['options_json']):
        if want and o['value'] not in want:
            continue
        q = o['patch']
        mag, why = S.magnet_props(manager, q['magnet'])
        if mag is None:
            rows.append(dict(route=o['value'], status='unknown', why=why))
            continue
        P = dict(P0, active_length_mm=P0['active_length_mm'] * q.get('stack_x', 1.0),
                 magnet_thickness_mm=P0['magnet_thickness_mm'] * q.get('magnet_thickness_x', 1.0))
        if q.get('spoke'):
            P['spoke'] = q['spoke']
        g = dict(g0, tooth_width_frac=q.get('tooth_width_frac', g0['tooth_width_frac']))
        nl, err = no_load(P, g, mag['b_r_t'], mag['mu_r'][0], iron, 6, 8)
        if err:
            rows.append(dict(route=o['value'], status='error', why=err))
            continue
        rel = _heat_figure(P, g, nl['lam1']['A']) / ref
        depth = P['spoke']['radial_mm'] if q.get('spoke') else P['magnet_thickness_mm'] + P['rotor_back_iron_mm']
        r = dict(route=o['value'], label=o['label'], status='ok', torque_vs_as_built=round(rel, 3),
                 linkage_per_turn_vs_as_built=round(nl['lam1']['A'] / lam0, 3), peak_b_t=round(nl['peak_b'], 2),
                 stack_mm=P['active_length_mm'],
                 rotor_od_mm=round(2 * (P['stator_tip_radius_mm'] + P['gap_mm'] + depth), 1))
        st = q.get('extra_stage')
        if st:
            pr = planetary_ratio(st['sun_teeth'], st['ring_teeth'], 'ring-fixed', st['planets'])
            if not pr.get('buildable'):
                r.update(status='refused', why='the extra stage cannot be built')
            else:
                r.update(extra_ratio=pr['ratio'], output_torque_vs_as_built=round(rel * pr['ratio'], 3),
                         note='ideal gearing; the motor turns %.2f times faster for the same output speed'
                              % pr['ratio'])
        if str(load).lower() in ('yes', 'true', '1'):
            at = E['i_max_a_peak'] * turns
            ld, e1 = loaded(P, g, mag['b_r_t'], mag['mu_r'][0], iron, nl, at, 1, 8)
            cur = {k: -at * math.sin(nl['arg'][k]) for k in ('A', 'B', 'C')}
            s1, e2 = solve(P, g, mag['b_r_t'], mag['mu_r'][0], iron, 0.0, cur, 8)
            if e1 or e2:
                r['load_error'] = e1 or e2
            else:
                lin = 1.5 * P['pole_pairs'] * nl['lam1']['A'] * at
                share = demag_share(s1, mag['h_c_a_m'])
                r.update(loaded_over_linear=round(ld['torque_nm'] / lin, 3), demag_area_share=round(share, 4))
                if share > 0:
                    r['status'] = 'bound'
                    r['why'] = ('%.1f %% of the magnet passes its coercivity at the peak ampere-turns (sharp corners: '
                                'the peak grows with mesh refinement)' % (100 * share))
        rows.append(r)
    return dict(ok=True, design=design, rows=rows,
                basis='MODEL, 2-D, equal copper heat and copper share; loaded_over_linear is the band torque at one '
                      'rotor position over the no-saturation torque: multiply by it for the pessimistic figure. Iron '
                      'loss is not in it, and it grows with the speed an extra stage needs')
