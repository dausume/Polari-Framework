"""
@module plant_composites.custom.clt

bpc-3: classical laminate theory (CLT) estimates for a PlantCompositeLayup. Each ply reads its stiffness from the core
material named by its `material_ref` (material_view); the laminate's A, B, D matrices give the effective in-plane and
bending moduli, which are compared with the measured MOE (layup_results) as a ratio, never as a pass mark.

Plies:
- an oriented ply (or a face veneer) of wood reads E1 = E_L, E2 = E_T, G12 = G_LT, nu12 = mu_LT (a rotary veneer lies in
  the L-T plane); of another orthotropic material, the 1 / 2 / 12 keys. `orientation_deg` turns it about z.
- a random (not oriented) ply reads the isotropic E (youngsModulus, else flexuralModulus, stated) and poissonsRatio.
- a value counts only when it is held for the exact direction asked: material_view falls back to an undirected value,
  which would silently make an orthotropic ply isotropic.
- anything missing makes that ply, and the laminate, unknown (named); no default stiffness, no default Poisson ratio.

Mechanics (plane stress, Kirchhoff plate; Jones, Mechanics of Composite Materials, and any CLT text):
  Q11 = E1 / (1 - nu12 nu21), Q22 = E2 / (..), Q12 = nu12 E2 / (..), Q66 = G12, nu21 = nu12 E2 / E1
  Qbar = the standard rotation of Q by the ply angle
  A = sum Qbar (z_k - z_k-1), B = 1/2 sum Qbar (z_k^2 - z_k-1^2), D = 1/3 sum Qbar (z_k^3 - z_k-1^3), z from mid-plane
  [a b; b' d] = [A B; B D]^-1;  Ex = 1 / (h a11), Ey = 1 / (h a22), Gxy = 1 / (h a66), nu_xy = -a12 / a11
  bending: Ef_x = 12 / (h^3 d11), Ef_y = 12 / (h^3 d22)
Not covered (named): shear deformation through the thickness (thick or low-G_RT plies: the bending estimate is high),
the bond line, densification and moisture (the wood rows are clear wood at 12 % MC), lathe checks in veneer, and
strength (no failure criterion yet).
"""
import json
import math

from polariNoCode.analysis_calls import read_only

WOOD_KEYS = dict(E1=('youngsModulus', 'L'), E2=('youngsModulus', 'T'), G12=('shearModulus', 'LT'),
                 nu12=('poissonsRatio', 'LT'))
ORTHO_KEYS = dict(E1=('youngsModulus', '1'), E2=('youngsModulus', '2'), G12=('shearModulus', '12'),
                  nu12=('poissonsRatio', '12'))


def _g(r, k, d=''):
    return r.get(k, d) if isinstance(r, dict) else getattr(r, k, d)


def _f(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


def _exact(manager, ref, key, direction):
    """a value held for exactly this direction (material_view would fall back to an undirected one)."""
    from materialsScience import material_view as mv
    try:
        h = mv.value(manager, ref, key, direction=direction)
    except KeyError:
        return None
    if not h or h.get('value') is None or (h.get('direction') or '') != direction:
        return None
    return h


def ply_constants(manager, ply):
    """{ok, E1, E2, G12, nu12 (MPa), model, basis} or {ok False, missing}."""
    ref = _g(ply, 'material_ref')
    if not ref:
        return dict(ok=False, missing=['material_ref (no core material named for this ply)'])
    oriented = bool(_g(ply, 'oriented', False)) or _g(ply, 'role') == 'face-veneer'
    if oriented:
        keys = WOOD_KEYS if _exact(manager, ref, 'youngsModulus', 'L') else ORTHO_KEYS
        got, basis, missing = {}, {}, []
        for k, (prop, d) in keys.items():
            h = _exact(manager, ref, prop, d)
            if h is None:
                missing.append('%s:%s' % (prop, d))
                continue
            got[k] = float(h['value']) / (1e6 if prop != 'poissonsRatio' else 1.0)
            basis[k] = '%s:%s %s' % (prop, d, h.get('basis') or '')
        if missing:
            return dict(ok=False, missing=['%s holds no %s' % (ref, m) for m in missing])
        return dict(ok=True, model='orthotropic' + (' (wood L-T)' if keys is WOOD_KEYS else ''), basis=basis, **got)
    from materialsScience import material_view as mv
    E = mv.value(manager, ref, 'youngsModulus')
    src = 'youngsModulus'
    if not E or E.get('value') is None or E.get('direction'):
        E, src = mv.value(manager, ref, 'flexuralModulus'), 'flexuralModulus (used as E)'
    nu = mv.value(manager, ref, 'poissonsRatio')
    missing = [x for x, h in (('youngsModulus', E), ('poissonsRatio', nu))
               if not h or h.get('value') is None or h.get('direction')]
    if missing:
        return dict(ok=False, missing=['%s holds no isotropic %s' % (ref, m) for m in missing])
    Ev, nv = float(E['value']) / 1e6, float(nu['value'])
    return dict(ok=True, model='isotropic', E1=Ev, E2=Ev, nu12=nv, G12=Ev / (2 * (1 + nv)),
                basis=dict(E1=src + ' ' + (E.get('basis') or ''), nu12='poissonsRatio ' + (nu.get('basis') or ''),
                           G12='E / 2(1 + nu)'))


def q_matrix(E1, E2, G12, nu12):
    nu21 = nu12 * E2 / E1
    den = 1.0 - nu12 * nu21
    return [[E1 / den, nu12 * E2 / den, 0.0], [nu12 * E2 / den, E2 / den, 0.0], [0.0, 0.0, G12]]


def q_bar(Q, theta_deg):
    m, n = math.cos(math.radians(theta_deg)), math.sin(math.radians(theta_deg))
    Q11, Q12, Q22, Q66 = Q[0][0], Q[0][1], Q[1][1], Q[2][2]
    m2, n2 = m * m, n * n
    a = Q11 * m2 * m2 + 2 * (Q12 + 2 * Q66) * m2 * n2 + Q22 * n2 * n2
    b = Q11 * n2 * n2 + 2 * (Q12 + 2 * Q66) * m2 * n2 + Q22 * m2 * m2
    c = (Q11 + Q22 - 4 * Q66) * m2 * n2 + Q12 * (m2 * m2 + n2 * n2)
    d = (Q11 + Q22 - 2 * Q12 - 2 * Q66) * m2 * n2 + Q66 * (m2 * m2 + n2 * n2)
    e = (Q11 - Q12 - 2 * Q66) * m2 * m * n + (Q12 - Q22 + 2 * Q66) * m * n2 * n
    f = (Q11 - Q12 - 2 * Q66) * m * n2 * n + (Q12 - Q22 + 2 * Q66) * m2 * m * n
    return [[a, c, e], [c, b, f], [e, f, d]]


def abd(plies):
    """plies: [(thickness_mm, angle_deg, (E1, E2, G12, nu12) MPa)] bottom to top -> (A, B, D, h)."""
    h = sum(t for t, _a, _c in plies)
    A = [[0.0] * 3 for _ in range(3)]
    B = [[0.0] * 3 for _ in range(3)]
    D = [[0.0] * 3 for _ in range(3)]
    z0 = -h / 2.0
    for t, ang, (E1, E2, G12, nu12) in plies:
        z1 = z0 + t
        Qb = q_bar(q_matrix(E1, E2, G12, nu12), ang)
        for i in range(3):
            for j in range(3):
                A[i][j] += Qb[i][j] * (z1 - z0)
                B[i][j] += Qb[i][j] * (z1 * z1 - z0 * z0) / 2.0
                D[i][j] += Qb[i][j] * (z1 ** 3 - z0 ** 3) / 3.0
        z0 = z1
    return A, B, D, h


def effective(A, B, D, h):
    import numpy as np
    M = np.block([[np.array(A), np.array(B)], [np.array(B), np.array(D)]])
    inv = np.linalg.inv(M)
    a, d = inv[:3, :3], inv[3:, 3:]
    return dict(Ex_MPa=1.0 / (h * a[0, 0]), Ey_MPa=1.0 / (h * a[1, 1]), Gxy_MPa=1.0 / (h * a[2, 2]),
                nu_xy=-a[0, 1] / a[0, 0], Ef_x_MPa=12.0 / (h ** 3 * d[0, 0]), Ef_y_MPa=12.0 / (h ** 3 * d[1, 1]))


def _composipy(layup, rows, stack, A, B, D):
    """the same stack through composipy (laminate_mechanics' engine) as a cross-check, and the laminate_mechanics rows
    this layup would be (a preview: this analysis writes nothing). ({max_rel_diff, ...} or {available False}, rows)."""
    mats, plies = {}, []
    for r, (t, _ang, (E1, E2, G12, nu12)) in zip(rows, stack):
        key = 'lam-mat:%s-%gmm' % (r['material'] or 'ply', t)
        mats.setdefault(key, dict(name=key, e1=E1, e2=E2, v12=nu12, g12=G12, thickness=t, t1=0.0, c1=0.0, t2=0.0,
                                  c2=0.0, s=0.0, source_material_ref=r['material'],
                                  source_plane='L-T' if 'wood' in (r['model'] or '') else '1-2',
                                  basis_json=json.dumps(r['basis'] or {}, sort_keys=True)))
        plies.append(key)
    lam = dict(name='lam:%s' % layup.split(':', 1)[-1], stacking_json=json.dumps([a for _t, a, _c in stack]),
               plies_json=json.dumps(plies), source_layup_ref=layup)
    preview = dict(LaminateOrthotropicMaterial=list(mats.values()), LaminateProperty=[lam],
                   note='rows to create in laminate_mechanics (allowables 0 = not held); then lmc-plate-buckling / '
                        'lmc-strength-case')
    try:
        import composipy as cp
    except ImportError as e:
        return dict(available=False, why=str(e)), preview
    objs = [cp.OrthotropicMaterial(E1, E2, nu12, G12, t, t1=0, c1=0, t2=0, c2=0, s=0) for t, _a, (E1, E2, G12, nu12) in stack]
    lp = cp.LaminateProperty([a for _t, a, _c in stack], objs)
    scale = max(1.0, max(abs(x) for X in (A, B, D) for row in X for x in row))
    diff = max(abs(float(Y[i][j]) - X[i][j]) for X, Y in ((A, lp.A), (B, lp.B), (D, lp.D)) for i in range(3)
               for j in range(3)) / scale
    return dict(available=True, engine='composipy', max_rel_diff=diff, agrees=diff < 1e-9), preview


@read_only
def layup_clt(manager=None, layup=''):
    """bpc-3: the CLT estimate of a layup (A, B, D, effective moduli) and its ratio to the measured MOE."""
    from plant_composites.custom.composite_checks import _by_name, _plies, layup_results
    L = _by_name(manager, 'PlantCompositeLayup').get(layup)
    if L is None:
        return dict(layup=layup, verdict='unknown', why='no PlantCompositeLayup %r' % layup)
    plies = _plies(manager, layup)
    if not plies:
        return dict(layup=layup, verdict='unknown', why='the layup has no plies')
    rows, stack, missing = [], [], []
    for p in plies:
        t = _f(_g(p, 'thickness_mm'))
        c = ply_constants(manager, p)
        miss = list(c.get('missing', [])) + ([] if t and t > 0 else ['thickness_mm'])
        rows.append(dict(ply=_g(p, 'name'), order=_g(p, 'order'), material=_g(p, 'material_ref'), thickness_mm=t,
                         angle_deg=_f(_g(p, 'orientation_deg')) or 0.0, model=c.get('model'),
                         constants_MPa=None if not c['ok'] else {k: round(c[k], 4) for k in ('E1', 'E2', 'G12', 'nu12')},
                         basis=c.get('basis'), missing=miss))
        if miss:
            missing.extend('%s: %s' % (_g(p, 'name'), m) for m in miss)
        else:
            stack.append((t, rows[-1]['angle_deg'], (c['E1'], c['E2'], c['G12'], c['nu12'])))
    if missing:
        return dict(layup=layup, plies=rows, status='incomplete', missing=missing, verdict='unknown',
                    why='every ply needs a thickness and its stiffness held; nothing is assumed')
    A, B, D, h = abd(stack)
    eff = effective(A, B, D, h)
    cross, lam_rows = _composipy(layup, rows, stack, A, B, D)
    bmax = max(abs(x) for r in B for x in r)
    amax = max(abs(x) for r in A for x in r)
    symmetric = bmax <= 1e-9 * amax * h
    Lt = _f(_g(L, 'thickness_mm'))
    meas = layup_results(manager, layup).get('properties', {}).get('moe')
    compared = None
    if meas:
        compared = dict(measured_moe_MPa=meas['mean'], specimens=meas['specimens'],
                        ratio_to_Ef_x=round(meas['mean'] / eff['Ef_x_MPa'], 3),
                        ratio_to_Ef_y=round(meas['mean'] / eff['Ef_y_MPa'], 3),
                        note='the test direction is not held on the result rows: compared with both axes; a ratio, '
                             'never a pass mark')
    return dict(layup=layup, plies=rows, status='estimated', thickness_mm=round(h, 4),
                layup_thickness_mm=Lt, thickness_agrees=None if not Lt else abs(Lt - h) <= 0.01 * Lt,
                A_N_per_mm=[[round(x, 3) for x in r] for r in A], B_N=[[round(x, 3) for x in r] for r in B],
                D_N_mm=[[round(x, 3) for x in r] for r in D], symmetric=symmetric,
                warnings=[] if symmetric else ['B != 0: bending-stretching coupling, the panel warps on cooling or '
                                               'moisture change; the effective moduli assume free coupling'],
                effective={k: round(v, 4) for k, v in eff.items()}, measured=compared, verdict='unknown',
                composipy_cross_check=cross, laminate_rows=lam_rows,
                not_covered=['through-thickness shear (bending estimate is high for thick or low-G_RT plies)',
                             'bond line', 'densification and moisture (wood rows: clear wood, 12 % MC)',
                             'lathe checks', 'strength / failure'],
                method='classical laminate theory (Kirchhoff plate, plane stress)')


# ---- bpc-4: moisture movement of a layup (hygral CLT) ---------------------------------------------------------------
MOISTURE_CONDITION = 'moisture-6-14'      # Wood Handbook ch. 13 Table 13-5: coefficients valid between 6 and 14 % MC


def ply_hygral(manager, ply):
    """(ok, b1 [low, high], b2, why) per 1 % MC for an oriented wood ply: b1 along the grain (L, a range), b2 across
    in the veneer plane (T). Exact direction and condition only."""
    from materialsScience import material_view as mv
    ref = _g(ply, 'material_ref')
    oriented = bool(_g(ply, 'oriented', False)) or _g(ply, 'role') == 'face-veneer'
    if not ref or not oriented:
        return False, None, None, 'a hygral coefficient pair is held only for oriented wood plies (L, T)'
    got = {}
    for d in ('L', 'T'):
        try:
            v = mv.value(manager, ref, 'moistureExpansion', direction=d, condition=MOISTURE_CONDITION)
        except KeyError:
            v = None
        if not v or v.get('direction') != d or (v.get('condition') or '') != MOISTURE_CONDITION:
            return False, None, None, '%s holds no moistureExpansion:%s @%s' % (ref, d, MOISTURE_CONDITION)
        got[d] = [float(v['low']), float(v['high'])] if 'low' in v else [float(v['value'])] * 2
    return True, got['L'], got['T'][0], ''


def _hygral_resultants(stack, betas, dmc):
    """N^H, M^H for a moisture change dmc (% MC): sum Qbar beta_bar dmc over the plies (z from the mid-plane)."""
    h = sum(t for t, _a, _c in stack)
    N, M, z0 = [0.0] * 3, [0.0] * 3, -h / 2.0
    for (t, ang, (E1, E2, G12, nu12)), (b1, b2) in zip(stack, betas):
        z1 = z0 + t
        m, n = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        bb = [b1 * m * m + b2 * n * n, b1 * n * n + b2 * m * m, 2 * (b1 - b2) * m * n]   # engineering shear term
        Qb = q_bar(q_matrix(E1, E2, G12, nu12), ang)
        for i in range(3):
            s = sum(Qb[i][j] * bb[j] for j in range(3)) * dmc
            N[i] += s * (z1 - z0)
            M[i] += s * (z1 * z1 - z0 * z0) / 2.0
        z0 = z1
    return N, M


@read_only
def layup_moisture(manager=None, layup='', delta_mc_pct=None, span_mm=None, allowed_mm=None):
    """bpc-4: free in-plane moisture strain and curvature of a layup for a change of moisture content."""
    import numpy as np
    from plant_composites.custom.composite_checks import _by_name, _plies
    dmc = _f(delta_mc_pct)
    if dmc is None:
        return dict(layup=layup, verdict='unknown', why='delta_mc_pct (the moisture content change, %) is required')
    L = _by_name(manager, 'PlantCompositeLayup').get(layup)
    plies = _plies(manager, layup) if L is not None else []
    if not plies:
        return dict(layup=layup, verdict='unknown', why='no PlantCompositeLayup %r with plies' % layup)
    stack, hyg, missing = [], [], []
    for p in plies:
        t, c = _f(_g(p, 'thickness_mm')), ply_constants(manager, p)
        ok, b1, b2, why = ply_hygral(manager, p)
        miss = list(c.get('missing', [])) + ([] if t and t > 0 else ['thickness_mm']) + ([] if ok else [why])
        if miss:
            missing.extend('%s: %s' % (_g(p, 'name'), m) for m in miss)
            continue
        stack.append((t, _f(_g(p, 'orientation_deg')) or 0.0, (c['E1'], c['E2'], c['G12'], c['nu12'])))
        hyg.append((b1, b2))
    if missing:
        return dict(layup=layup, status='incomplete', missing=missing, verdict='unknown',
                    why='every ply needs its stiffness and both hygral coefficients held; nothing is assumed')
    A, B, D, h = abd(stack)
    K = np.block([[np.array(A), np.array(B)], [np.array(B), np.array(D)]])
    out = {}
    for bound, i in (('low', 0), ('high', 1)):
        N, M = _hygral_resultants(stack, [(b1[i], b2) for b1, b2 in hyg], dmc)
        x = np.linalg.solve(K, np.array(N + M))
        out[bound] = dict(strain_x=float(x[0]), strain_y=float(x[1]), shear_xy=float(x[2]),
                          curvature_x_per_mm=float(x[3]), curvature_y_per_mm=float(x[4]), twist_per_mm=float(x[5]))
    S = _f(span_mm)
    move = cup = None
    if S:
        move = max(abs(o[k]) for o in out.values() for k in ('strain_x', 'strain_y')) * S
        cup = max(abs(o[k]) for o in out.values() for k in ('curvature_x_per_mm', 'curvature_y_per_mm')) * S * S / 8.0
    lim = _f(allowed_mm)
    verdict = 'unknown'
    if lim is not None and move is not None:
        verdict = 'passes' if max(move, cup) <= lim else 'fails'
    warn = []
    if not (0 < abs(dmc) <= 8):
        warn.append('the coefficients hold between 6 and 14 % MC: a change of %g %% MC leaves that range' % dmc)
    return dict(layup=layup, status='estimated', delta_mc_pct=dmc, thickness_mm=round(h, 4),
                strain={k: {kk: round(vv, 8) for kk, vv in v.items()} for k, v in out.items()},
                movement_mm=None if move is None else round(move, 4), cup_sagitta_mm=None if cup is None else round(cup, 4),
                span_mm=S, allowed_mm=lim, verdict=verdict, warnings=warn,
                method='hygral CLT: N^H = sum Qbar beta dMC t, M^H = sum Qbar beta dMC (z1^2 - z0^2)/2, '
                       '[eps; kappa] = [A B; B D]^-1 [N^H; M^H] (Jones; any CLT text) [I]',
                coefficients='Wood Handbook FPL-GTR-282 ch. 13 Table 13-5 (R, T per 1 % MC, 6-14 % MC); L from the '
                             'ch. 4 longitudinal shrinkage range (both bounds run)',
                not_covered=['moisture gradients through the thickness (uniform change assumed)', 'the bond line',
                             'mechano-sorptive creep', 'restraint by fasteners or the frame'])
