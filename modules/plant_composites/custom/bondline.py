"""
@module plant_composites.custom.bondline

bpc-5: the bond line between plies as a cohesive zone, after Camanho & Davila, NASA/TM-2002-211737 (2002; work of
the US Government, public use permitted). Equation numbers are the TM's, read from the scanned report:
  onset, single mode (p. 8):  d3o = N / K,  d_shear_o = S / K                                     (30), (31)
  final, single mode (p. 8):  d3f = 2 G_Ic / N,  d_shear_f = 2 G_IIc / S
  law (24), damage (25):      tau = K d (before onset), (1 - d) K d (softening), 0 (after);
                              d = df (dmax - do) / (dmax (df - do)), in [0, 1]
  compression (26):           tau3 = K d3 for d3 <= 0 (penalty contact, no damage)
  onset, mixed (27):          (<tau3> / N)^2 + (tau2 / S)^2 + (tau1 / T)^2 = 1   (S = T assumed, as the TM does)
  mixity (32):                beta = d_shear / d3
  mixed onset (33):           dmo = d3o d1o sqrt((1 + beta^2) / (d1o^2 + (beta d3o)^2))  (d3 > 0), else d_shear_o
  B-K (35):                   G_c = G_Ic + (G_IIc - G_Ic) (G_shear / G_T)^eta
  mixed final, B-K (40):      dmf = 2 / (K dmo) [G_Ic + (G_IIc - G_Ic) (beta^2 / (1 + beta^2))^eta]  (d3 > 0),
                              else sqrt(d1f^2 + d2f^2) (= d_shear_f)
The penalty stiffness K is a stated value on the interface row: the TM cites D33 = E3 / t (its ref. [25]) as one
choice, and the law only needs K to be high compared with the plies; no K is assumed here.

Interlaminar shear in a bent layup (bondline_bending), composite beam [I]: plies as layers of a beam along x with
E_x of each ply from its rotated compliance (1/E_x = m^4/E1 + (1/G12 - 2 nu12/E1) m^2 n^2 + n^4/E2); neutral axis at
the modulus-weighted centroid; at an interface tau = V Q* / (b EI*) with Q* = sum over the plies above of
E_k ((z1-zn)^2 - (z0-zn)^2) / 2 and EI* = sum E_k ((z1-zn)^3 - (z0-zn)^3) / 3 (b cancels into per-width terms).
Three-point bending: V = P / 2. The beam carries no interlaminar normal traction, so (27) reduces to (tau / S)^2.
Not covered: free-edge interlaminar stresses, the bond line's own thickness and moisture / temperature dependence,
fatigue of the bond, propagation (needs the FEM decohesion element: the law rows here are its input).
"""
import math

from polariNoCode.analysis_calls import read_only

from plant_composites.custom.clt import _f, _g, ply_constants

TM = 'Camanho & Davila, NASA/TM-2002-211737 (2002), public domain'


def law(K, N, S, g_ic, g_iic, eta, beta):
    """The bilinear mixed-mode law at mode mixity beta (= d_shear / d3; None = pure shear). Returns a dict with the
    onset and final relative displacements, and which inputs were missing (then those values are None)."""
    out, missing = dict(beta=beta), []
    for k, v in (('penalty_K', K), ('normal_strength', N), ('shear_strength', S)):
        if not v or v <= 0:
            missing.append(k)
    if missing:
        return dict(out, missing=missing)
    d3o, dso = N / K, S / K
    out.update(d3_onset_mm=d3o, shear_onset_mm=dso)
    if beta is None:
        dmo = dso
    else:
        dmo = d3o * dso * math.sqrt((1 + beta ** 2) / (dso ** 2 + (beta * d3o) ** 2))
    out['mixed_onset_mm'] = dmo
    tough = [k for k, v in (('g_ic', g_ic), ('g_iic', g_iic)) if not v or v <= 0]
    if beta is not None and beta > 0 and (not eta or eta <= 0):
        tough.append('bk_eta')
    if tough:
        return dict(out, missing=tough)
    out.update(d3_final_mm=2 * g_ic / N, shear_final_mm=2 * g_iic / S)
    if beta is None:
        dmf = 2 * g_iic / S
    else:
        mix = (beta ** 2 / (1 + beta ** 2)) ** eta if beta > 0 else 0.0
        dmf = 2.0 / (K * dmo) * (g_ic + (g_iic - g_ic) * mix)
    out['mixed_final_mm'] = dmf
    out['missing'] = []
    return out


def traction(K, dmo, dmf, dmax, d):
    """eq. (24) / (25) along the mixed-mode path: traction at relative displacement d with history dmax."""
    dmax = max(dmax, d)
    if dmax <= dmo:
        return K * d, 0.0
    if dmax >= dmf:
        return 0.0, 1.0
    dmg = dmf * (dmax - dmo) / (dmax * (dmf - dmo))
    return (1 - dmg) * K * d, dmg


def _iface_values(manager, row):
    """N, S (MPa) and their sources for an interface row: the row's fields, or the layup's pooled results."""
    src = (_g(row, 'strength_source') or 'row')
    if src == 'results':
        from plant_composites.custom.composite_checks import layup_results
        props = layup_results(manager, _g(row, 'layup_ref')).get('properties', {})
        n, s = props.get('ib'), props.get('face-bond')
        return ((n or {}).get('mean'), (s or {}).get('mean'),
                dict(N='layup IB mean (EN 319), %s specimens' % (n or {}).get('specimens') if n else 'no IB result',
                     S='layup face-bond mean (EN 314-2), %s specimens' % (s or {}).get('specimens') if s
                     else 'no face-bond result'))
    return (_f(_g(row, 'normal_strength_MPa')) or None, _f(_g(row, 'shear_strength_MPa')) or None,
            dict(N='interface row', S='interface row'))


def _interfaces(manager, layup):
    from plant_composites.custom.composite_checks import _by_name
    return {int(_f(_g(r, 'below_order')) or 0): r for r in _by_name(manager, 'PlantCompositeInterface').values()
            if _g(r, 'layup_ref') == layup}


@read_only
def bondline_law(manager=None, interface='', beta=None, points=None):
    """bpc-5: the cohesive law of one interface at mode mixity beta (default: pure mode I and pure shear both)."""
    from plant_composites.custom.composite_checks import _by_name
    row = _by_name(manager, 'PlantCompositeInterface').get(interface)
    if row is None:
        return dict(interface=interface, verdict='unknown', why='no PlantCompositeInterface %r' % interface)
    N, S, src = _iface_values(manager, row)
    K = _f(_g(row, 'penalty_K_N_per_mm3')) or None
    gi, gii = _f(_g(row, 'g_ic_N_per_mm')) or None, _f(_g(row, 'g_iic_N_per_mm')) or None
    eta = _f(_g(row, 'bk_eta')) or None
    b = _f(beta)
    cases = {'mode-I': law(K, N, S, gi, gii, eta, 0.0), 'shear': law(K, N, S, gi, gii, eta, None)}
    if b is not None:
        cases['beta=%g' % b] = law(K, N, S, gi, gii, eta, b)
    npts = int(_f(points) or 0)
    curves = {}
    for k, c in cases.items():
        if npts > 1 and c.get('mixed_final_mm'):
            dmo, dmf = c['mixed_onset_mm'], c['mixed_final_mm']
            ds = [dmf * 1.1 * i / (npts - 1) for i in range(npts)]
            curves[k] = [[round(d, 8), round(traction(K, dmo, dmf, 0.0, d)[0], 6)] for d in ds]
    missing = sorted({m for c in cases.values() for m in c.get('missing', [])})
    return dict(interface=interface, layup=_g(row, 'layup_ref'), below_order=_g(row, 'below_order'),
                normal_strength_MPa=N, shear_strength_MPa=S, strength_sources=src, penalty_K_N_per_mm3=K,
                g_ic_N_per_mm=gi, g_iic_N_per_mm=gii, bk_eta=eta,
                cases={k: {kk: (round(vv, 8) if isinstance(vv, float) else vv) for kk, vv in c.items()}
                       for k, c in cases.items()},
                curves=curves, status='complete' if not missing else 'incomplete', missing=missing,
                verdict='unknown', basis=TM,
                note='the law is the input of a decohesion element; it is not a check (verdict unknown)')


def ply_ex(E1, E2, G12, nu12, ang):
    m, n = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    return 1.0 / (m ** 4 / E1 + (1.0 / G12 - 2 * nu12 / E1) * m * m * n * n + n ** 4 / E2)


@read_only
def bondline_bending(manager=None, layup='', load_N=None, width_mm=None):
    """bpc-5: interlaminar shear at every interface of a layup in three-point bending (V = P / 2), against each
    interface's shear strength by the TM's quadratic onset criterion (no normal traction in a beam)."""
    from plant_composites.custom.composite_checks import _plies
    P, b = _f(load_N), _f(width_mm)
    if not P or not b or P <= 0 or b <= 0:
        return dict(layup=layup, verdict='unknown', why='load_N and width_mm (positive) are required')
    plies = sorted(_plies(manager, layup), key=lambda p: _f(_g(p, 'order')) or 0)
    if len(plies) < 2:
        return dict(layup=layup, verdict='unknown', why='a layup with at least two plies is needed')
    stack, missing = [], []
    for p in plies:
        t, c = _f(_g(p, 'thickness_mm')), ply_constants(manager, p)
        if not c['ok'] or not t:
            missing += ['%s: %s' % (_g(p, 'name'), m) for m in c.get('missing', []) + ([] if t else ['thickness_mm'])]
            continue
        stack.append((int(_f(_g(p, 'order')) or 0), t, ply_ex(c['E1'], c['E2'], c['G12'], c['nu12'],
                                                              _f(_g(p, 'orientation_deg')) or 0.0)))
    if missing:
        return dict(layup=layup, status='incomplete', missing=missing, verdict='unknown')
    h = sum(t for _o, t, _e in stack)
    z, zs = -h / 2.0, []
    for o, t, E in stack:
        zs.append((o, z, z + t, E))
        z += t
    zn = sum(E * t * (z0 + z1) / 2 for (_o, z0, z1, E), (_o2, t, _e) in zip(zs, stack)) / sum(E * t for _o, t, E in stack)
    EI = sum(E * ((z1 - zn) ** 3 - (z0 - zn) ** 3) / 3.0 for _o, z0, z1, E in zs)
    V = P / 2.0
    ifaces = _interfaces(manager, layup)
    rows, verdicts = [], []
    for i in range(len(zs) - 1):
        o = zs[i][0]
        Q = sum(E * ((z1 - zn) ** 2 - (z0 - zn) ** 2) / 2.0 for _o, z0, z1, E in zs[i + 1:])
        tau = abs(V * Q / (b * EI))
        r = ifaces.get(o)
        S = _iface_values(manager, r)[1] if r is not None else None
        if S:
            idx = (tau / S) ** 2
            v = 'passes' if idx < 1.0 else 'fails'
        else:
            idx, v = None, 'unknown'
        verdicts.append(v)
        rows.append(dict(below_order=o, z_mm=round(zs[i][2], 4), tau_MPa=round(tau, 4),
                         interface=_g(r, 'name') if r is not None else None, shear_strength_MPa=S,
                         onset_index=None if idx is None else round(idx, 4), verdict=v,
                         why=None if S else ('no interface row' if r is None else 'interface shear strength not held')))
    worst = min(verdicts, key=('fails', 'unknown', 'passes').index)
    return dict(layup=layup, load_N=P, width_mm=b, shear_force_N=V, thickness_mm=round(h, 4),
                neutral_axis_mm=round(zn, 5), interfaces=rows, verdict=worst, basis=TM + ' eq. (27); composite beam [I]',
                not_covered=['free-edge interlaminar stresses', 'propagation (FEM decohesion element)',
                             'bond-line moisture / temperature dependence', 'bond fatigue'])
