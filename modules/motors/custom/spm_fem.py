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


def coils_of(Q, p):
    """[(tooth angle, phase, sign)] by the star of slots, the layout the card's winding factor uses"""
    from motors.custom import axial_flux as AX
    lay, _ = AX.coil_layout({'coils': Q}, p)
    return [(a, ph, 1.0 if math.cos(p * a - math.radians(AX.STAR_PHASE_AXIS_DEG[ph])) >= 0 else -1.0)
            for a, ph in lay]


def section(P, F, phi, iron):
    """regions, magnets, coils of the repeat, in log-polar"""
    Q, p = int(P['slots']), int(P['pole_pairs'])
    rep = math.gcd(Q, p)
    H = 2 * math.pi / rep
    tip = P['stator_tip_radius_mm']
    r_face = tip + P['gap_mm']
    r_mag = r_face + P['magnet_thickness_mm']
    r_out = r_mag + P['rotor_back_iron_mm']
    r0 = F['bore_radius_mm'] * 0.9
    X = lambda r: math.log(r / r0)  # noqa: E731
    ts = 2 * math.pi / Q
    regs = [dict(iron, x0=X(F['bore_radius_mm']), x1=X(F['yoke_radius_mm']), y0=0.0, y1=H)]
    coils = []
    wt, ws = F['tooth_width_frac'] * ts, (1 - P['slot_opening_frac']) * ts
    lay = [c for c in coils_of(Q, p) if c[0] < H - 1e-9]
    side = (ts - wt) / 2
    for a, ph, sg in lay:
        for lo, hi in _wrap(a - wt / 2, wt, H):
            regs.append(dict(iron, x0=X(F['yoke_radius_mm']), x1=X(F['shoe_radius_mm']), y0=lo, y1=hi))
        for lo, hi in _wrap(a - ws / 2, ws, H):
            regs.append(dict(iron, x0=X(F['shoe_radius_mm']), x1=X(tip), y0=lo, y1=hi))
        for start, s in ((a - wt / 2 - side, sg), (a + wt / 2, -sg)):
            for lo, hi in _wrap(start, side, H):
                coils.append(dict(x0=X(F['yoke_radius_mm']), x1=X(F['shoe_radius_mm']), y0=lo, y1=hi, sign=s,
                                  frac=(hi - lo) / side, phase=ph))
    for k in range(GAP_LAYERS):
        regs.append(dict(x0=X(tip + P['gap_mm'] * k / GAP_LAYERS), x1=X(tip + P['gap_mm'] * (k + 1) / GAP_LAYERS),
                         y0=0.0, y1=H, mu_r=1.0))
    regs.append(dict(iron, x0=X(r_mag), x1=X(r_out), y0=0.0, y1=H))
    mags, wm = [], P['magnet_width_mm'] / r_face
    for k in range(2 * p // rep):
        for lo, hi in _wrap(phi + k * math.pi / p - wm / 2, wm, H):
            mags.append(dict(x0=X(r_face), x1=X(r_mag), y0=lo, y1=hi, s=1.0 if k % 2 == 0 else -1.0))
    return dict(H=H, rep=rep, regs=regs, mags=mags, coils=coils, r_ref=r0 * MM, width=X(r_out * 1.1),
                band=(X(tip) + 1e-9, X(r_face) - 1e-9))


def solve(P, F, br, mu_r, iron, phi, currents=None, refine=12):
    """one rotor position; currents {phase: ampere-turns per coil} or None -> phase linkage per turn, torque, peak B"""
    from materialsScience.engines.fem_planar_magnetostatic_nl import solve_planar_magnetostatic_nl as S
    s = section(P, F, phi, iron)
    coils = [dict(x0=c['x0'], x1=c['x1'], y0=c['y0'], y1=c['y1'], sign=c['sign'],
                  turns=c['frac'] * (currents[c['phase']] if currents else 1.0)) for c in s['coils']]
    mags = [dict(x0=m['x0'], x1=m['x1'], y0=m['y0'], y1=m['y1'], br_x=m['s'] * br, br_y=0.0, mu_r=mu_r)
            for m in s['mags']]
    L = P['active_length_mm'] * MM
    r = S(s['width'], s['H'], L, coils=coils, regions=s['regs'], magnets=mags, turns=1.0,
          current=1.0 if currents else 0.0, refine=refine, coords='log-polar', r_ref=s['r_ref'], periodic_y=True,
          torque_band=s['band'], include_field=True)
    if not r.get('ok'):
        return None, r.get('error', 'solve refused')
    fld = r['field']
    pts, tri = np.asarray(fld['points']), np.asarray(fld['triangles'])
    if pts.shape[0] == 2 and pts.shape[1] != 2:
        pts = pts.T
    if tri.shape[0] == 3 and tri.shape[1] != 3:
        tri = tri.T
    a = np.asarray(r['a']).ravel()
    c, ac = pts[tri].mean(axis=1), a[tri].mean(axis=1)
    e1, e2 = pts[tri[:, 1]] - pts[tri[:, 0]], pts[tri[:, 2]] - pts[tri[:, 0]]
    ar = np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0])
    lam = {}
    for q in s['coils']:
        sel = (c[:, 0] > q['x0']) & (c[:, 0] < q['x1']) & (c[:, 1] > q['y0']) & (c[:, 1] < q['y1'])
        lam[q['phase']] = lam.get(q['phase'], 0.0) + q['sign'] * q['frac'] * float(np.average(ac[sel], weights=ar[sel]))
    rm = r.get('regionMeanBT') or []
    return dict(lam={k: v * L * s['rep'] for k, v in lam.items()}, torque=float(r['torqueNm']) * s['rep'],
                peak_b=r['peakBT'], n=len(tri), newton=r.get('newtonIterations'),
                region_b=[None if b is None else float(b) for b in rm]), None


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
    tq, bias, lq = [], [], []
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
        lq.append(2.0 / 3.0 * sum((a['lam'][q] + b['lam'][q]) / 2 * math.cos(p * t + nl['arg'][q])
                                  for q in ('A', 'B', 'C')))
    return dict(torque_nm=float(np.mean(tq)), bias_nm=float(np.mean(bias)),
                torque_from_linkage_nm=1.5 * p * float(np.mean(lq)) * at_peak, steps=tq), None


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
