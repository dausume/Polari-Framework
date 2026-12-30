"""
@module materialsScience.engines.fem_planar_magnetostatic_nl

mpe-17 V5: saturating PLANAR (x, y) magnetostatics, the sibling of fem_axisym_magnetostatic_nl for flat
laminated C/D-frame stacks (Dustin 2026-12-06: "focus on using sheets laminated with epoxy, multiple shapes using
those"). The section is the sheet plane; the stack has a DEPTH d (sheets x thickness / SF) normal to it.

    E(A) = d integral [ w(|B|) - J A ] dx dy,   B = curl(A e_z):  B_x = dA/dy,  B_y = -dA/dx
    residual   R(v)    = integral [ nu(|B|) grad A . grad v - J v ]
    Jacobian   K(u, v) = integral [ nu grad u . grad v + 2 dnu/d(B^2) (grad A . grad u)(grad A . grad v) ]
(|grad A| = |B| in 2-D). Same Newton scheme as the axisymmetric solver: damped by energy decrease, linear start at
each curve's initial permeability, the same stagnation acceptance. Same B-H curves (engines/bh_curves; a laminated
stack uses bh_curves.stacked_curve(..., 'along'): in-plane flux runs along the sheets by construction).

Coils are go / return conductor pairs: rectangles with sign +1 (current out of the plane) and -1 (into it), each
with its own `turns` (or the global one). Flux linkage per circuit: lambda = d integral A J / I (= N (<A>_go -
<A>_return) d for one pair). END TURNS and the field beyond the stack ends are NOT modelled (2-D: the stack is
infinitely long in z): stated in the result; the depth-to-section ratio says how much that matters.

Force on a body (cells of given regions): the weighted Maxwell-stress shell in 2-D, per unit depth times d,
    F_i = - d integral_layer T_ij dg/dx_j dA  (+ the Lorentz term on coil cells inside the layer)
with g = 1 on the body's nodes, 0 elsewhere, T = (B B - B^2 I / 2) / mu0 in the non-magnetic layer around the body.
Boundary: A = 0 on every box edge (flux kept inside the box; make the box large, or use the warning).

Radial machines (arc srx, 2026-12-22): coords='log-polar' solves the r-theta cross-section of a radial machine
EXACTLY on the same rectangle mesh, by the conformal map x = ln(r / r_ref), y = theta. 2-D magnetostatics is
conformally invariant except for two metric factors, both applied here per quadrature point:
    |B| = |grad_xy A| / r          (the B-H curve sees the physical flux density)
    dA_phys = r^2 dx dy            (the energy density and the magnet term carry r^2 / r; J needs nothing: a coil's
                                    ampere-turns over its mapped area is J_phys r^2 averaged over the coil)
so an annular sector (r0..r1, theta0..theta1) is the rectangle (ln r0/r_ref .. ln r1/r_ref, theta0 .. theta1):
wedge (radial-sided) teeth, slots and gaps are exact rectangles. depth = the stack length. periodic_y=True ties the
y = 0 and y = height edges (height = 2 pi: the whole machine, any rotor angle) instead of A = 0 there.
Magnets: magnets=[{x0, y0, x1, y1, br_x, br_y, mu_r}] are linear (recoil mu_r) regions with remanence Br, the term
-integral nu B . Br in the energy; in log-polar the Br components are (radial, tangential).
Torque (log-polar): torque_band=(x0, x1), a band of air inside the gap: Arkkio's band integral
    T = depth / (mu0 (x1 - x0)) integral_band (dA/dy)(-dA/dx) dx dy   (= depth / mu0 closed-integral r^2 B_r B_theta)
on everything inside the band, in +theta. The Maxwell-shell body force is cartesian only (refused in log-polar).
"""
import math

MU0 = 4e-7 * math.pi


def _rects_xy(items, kind):
    out = []
    for i, it in enumerate(items or ()):
        try:
            x0, y0, x1, y1 = (float(it[k]) for k in ('x0', 'y0', 'x1', 'y1'))
        except (KeyError, TypeError, ValueError):
            raise ValueError('%s[%d] needs x0, y0, x1, y1 (m)' % (kind, i))
        if not (x1 > x0 and y1 > y0):
            raise ValueError('%s[%d] must have x0 < x1 and y0 < y1' % (kind, i))
        out.append(dict(it, x0=x0, y0=y0, x1=x1, y1=y1))
    return out


def shell_force_xy(p, t, b, owner, j, members, magnetic_owners):
    """In-plane force per unit depth on the body of cells whose owner is in `members` (weighted Maxwell shell).
    -> ((fx, fy), None) or (None, refusal)."""
    import numpy as np
    e1, e2 = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    area = 0.5 * np.abs(det)
    in_body = np.isin(owner, list(members))
    if not np.any(in_body):
        return None, 'no cells of this body in the mesh'
    nonmag = ~np.isin(owner, list(magnetic_owners))
    g = np.zeros(len(p))
    g[np.unique(t[in_body])] = 1.0
    gt = g[t]
    inv = 1.0 / det
    gx = (gt[:, 0] * (e1[:, 1] - e2[:, 1]) + gt[:, 1] * e2[:, 1] - gt[:, 2] * e1[:, 1]) * inv
    gy = (gt[:, 0] * (e2[:, 0] - e1[:, 0]) - gt[:, 1] * e2[:, 0] + gt[:, 2] * e1[:, 0]) * inv
    layer = (~in_body) & ((np.abs(gx) + np.abs(gy)) > 0)
    if np.any(layer & ~nonmag):
        return None, 'the body touches other iron (no air layer around it): merge the touching parts into one body'
    b2 = (b ** 2).sum(axis=1)
    txx = (b[:, 0] ** 2 - 0.5 * b2) / MU0
    tyy = (b[:, 1] ** 2 - 0.5 * b2) / MU0
    txy = b[:, 0] * b[:, 1] / MU0
    fx = -float(((txx[layer] * gx[layer] + txy[layer] * gy[layer]) * area[layer]).sum())
    fy = -float(((txy[layer] * gx[layer] + tyy[layer] * gy[layer]) * area[layer]).sum())
    # coil cells inside the layer: their Lorentz force J e_z x B acts on the conductor, not the body: remove the
    # share the shell attributed (as the axisymmetric shell does)
    wl = layer & (j != 0)
    fx -= float((gt[wl].mean(axis=1) * (-j[wl] * b[wl, 1]) * area[wl]).sum())
    fy -= float((gt[wl].mean(axis=1) * (j[wl] * b[wl, 0]) * area[wl]).sum())
    return (fx, fy), None


def solve_planar_magnetostatic_nl(width, height, depth, coils=(), regions=(), turns=1.0, current=1.0, refine=6,
                                  mesh_focus=None, include_field=False, a_start=None, max_newton=60,
                                  force_bodies=None, coords='cartesian', r_ref=None, periodic_y=False, magnets=(),
                                  torque_band=None):
    """width x height box (m) in the sheet plane, stack depth (m). regions: [{x0, y0, x1, y1, mu_r | bh (+ mu_ri, stack)}]
    (last match wins); coils: [{x0, y0, x1, y1, sign: +1 | -1, turns?}].
    -> {'ok', 'fluxLinkageWb' (whole depth), 'energyJ', 'bodyForceN' {name: (fx, fy)}, 'peakBT', 'regionMeanBT',
        'newtonIterations', 'dofs', 'elements', 'warnings', 'method', 'validity', 'a', 'field'?} or a refusal."""
    import numpy as np
    try:
        from skfem import Basis, BilinearForm, ElementTriP0, ElementTriP1, Functional, LinearForm, asm, condense, solve
        from skfem.helpers import dot, grad
    except ImportError as exc:
        return {'ok': False, 'error': 'scikit-fem is not available (%s)' % exc}
    from materialsScience.engines.bh_curves import BHCurve
    from materialsScience.engines.fem_engine import _mesh_aligned_to_features
    try:
        width, height, depth = float(width), float(height), float(depth)
        turns, current = float(turns), float(current)
        coils = _rects_xy(coils, 'coils')
        magnets = _rects_xy(magnets, 'magnets')
        regions = _rects_xy([dict(r, mu_r=r.get('mu_r', 1.0)) for r in regions or ()], 'regions')
        for m in magnets:
            m['br_x'], m['br_y'], m['mu_r'] = float(m.get('br_x', 0.0)), float(m.get('br_y', 0.0)), float(m['mu_r'])
    except (TypeError, ValueError, KeyError) as e:
        return {'ok': False, 'error': 'magnets need x0, y0, x1, y1, br_x, br_y, mu_r: %s' % e
                if isinstance(e, KeyError) else str(e)}
    if coords not in ('cartesian', 'log-polar'):
        return {'ok': False, 'error': "coords must be 'cartesian' or 'log-polar'"}
    polar = coords == 'log-polar'
    if polar and not (r_ref and float(r_ref) > 0):
        return {'ok': False, 'error': 'log-polar needs r_ref > 0 (m): x = ln(r / r_ref)'}
    if force_bodies and polar:
        return {'ok': False, 'error': 'the Maxwell-shell body force is cartesian only; use torque_band in log-polar'}
    # torque_band: one (x0, x1) band, or several (x0, x1[, weight]) summed with their weights (an axial machine's
    # rotor force = lower-gap band - upper-gap band: each band gives the force on everything beyond it). In
    # log-polar it gives the torque (N m); in cartesian the same Maxwell-stress band integral gives the force along
    # y on everything at larger x than the band (N), reported as bandForceN (srx-4: the unrolled axial machine)
    bands = None
    if torque_band:
        tb_ = list(torque_band)
        bands = [tuple(float(v) for v in b) for b in tb_] if tb_ and isinstance(tb_[0], (list, tuple)) else \
            [tuple(float(v) for v in tb_)]
        bands = [(b[0], b[1], b[2] if len(b) > 2 else 1.0) for b in bands]
    r_ref = float(r_ref) if polar else 1.0
    n_mag_regions = len(magnets)
    # magnets are linear regions too (last match wins: they are laid after the iron)
    regions = regions + [dict(x0=m['x0'], y0=m['y0'], x1=m['x1'], y1=m['y1'], mu_r=m['mu_r'], magnet=True)
                         for m in magnets]
    if depth <= 0:
        return {'ok': False, 'error': 'depth must be > 0 (m)'}
    if (current == 0 or not coils) and not magnets:
        return {'ok': False, 'error': 'no coil current'}
    if abs(sum(float(c.get('sign', 1.0)) * float(c.get('turns', turns)) for c in coils)) > 1e-9:
        return {'ok': False, 'error': 'planar coils must close: sum of sign x turns over the coil sides is not 0 '
                                      '(each turn goes out of the plane on one side and back on the other)'}
    curves, mat_of_region = [], []
    for i, reg in enumerate(regions):
        if reg.get('bh'):
            try:
                curves.append(BHCurve(reg['bh'], mu_ri=reg.get('mu_ri'), stack=reg.get('stack')))
            except ValueError as e:
                return {'ok': False, 'error': 'region %d: %s' % (i, e)}
            mat_of_region.append(len(curves))
        else:
            if not float(reg['mu_r']) > 0:
                return {'ok': False, 'error': 'region %d: mu_r must be > 0' % i}
            mat_of_region.append(0)
    focus = None
    if mesh_focus:
        rs = coils + regions
        focus = {'x0': min(c['x0'] for c in rs), 'x1': max(c['x1'] for c in rs), 'y0': min(c['y0'] for c in rs),
                 'y1': max(c['y1'] for c in rs), 'cell': float(mesh_focus['cell_m'])}
    mesh = _mesh_aligned_to_features(width, height, regions + coils, refine, focus=focus)
    basis, p0 = Basis(mesh, ElementTriP1()), Basis(mesh, ElementTriP0())
    p, t = mesh.p, mesh.t
    centres = p[:, t].mean(axis=1)
    owner = np.full(t.shape[1], -2, dtype=np.int64)
    j_vec = np.zeros(t.shape[1])
    j_dir = np.zeros(t.shape[1])                       # turns density with sign (the linkage weight, no current)
    for c in coils:
        inside = (centres[0] >= c['x0']) & (centres[0] <= c['x1']) & (centres[1] >= c['y0']) & (centres[1] <= c['y1'])
        owner[inside] = -1
        j_dir[inside] = float(c.get('sign', 1.0)) * float(c.get('turns', turns)) / (
            (c['x1'] - c['x0']) * (c['y1'] - c['y0']))
        j_vec[inside] = j_dir[inside] * current
    nu_lin = np.full(t.shape[1], 1.0 / MU0)
    mat = np.zeros(t.shape[1])
    for i, reg in enumerate(regions):
        inside = ((centres[0] >= reg['x0']) & (centres[0] <= reg['x1']) & (centres[1] >= reg['y0'])
                  & (centres[1] <= reg['y1']))
        owner[inside] = i
        mat[inside] = mat_of_region[i]
        nu_lin[inside] = 1.0 / (MU0 * float(reg['mu_r'])) if not mat_of_region[i] else \
            1.0 / (MU0 * curves[mat_of_region[i] - 1].mu_ri)
    br_x, br_y, nu_mag = np.zeros(t.shape[1]), np.zeros(t.shape[1]), np.zeros(t.shape[1])
    for k, m in enumerate(magnets):
        inside = ((centres[0] >= m['x0']) & (centres[0] <= m['x1']) & (centres[1] >= m['y0'])
                  & (centres[1] <= m['y1']))
        br_x[inside], br_y[inside], nu_mag[inside] = m['br_x'], m['br_y'], 1.0 / (MU0 * m['mu_r'])
    w_nu_lin, w_mat, w_j = p0.interpolate(nu_lin), p0.interpolate(mat), p0.interpolate(j_vec)
    w_brx, w_bry, w_num = p0.interpolate(br_x), p0.interpolate(br_y), p0.interpolate(nu_mag)

    def r2_of(w):
        return (r_ref * np.exp(w.x[0])) ** 2 if polar else 1.0

    def material(w, b2):
        nu = w['nul'].value.copy()
        dnu = np.zeros_like(nu)
        m = w['mat'].value
        for k, c in enumerate(curves, start=1):
            sel = np.abs(m - k) < 0.5
            if np.any(sel):
                bb = np.sqrt(b2[sel])
                nu[sel] = c.nu(bb)
                dnu[sel] = c.dnu_db2(bb)
        return nu, dnu

    @BilinearForm
    def jac(u, v, w):
        ga = grad(w['a'])
        r2 = r2_of(w)
        nu, dnu = material(w, dot(ga, ga) / r2)
        return nu * dot(grad(u), grad(v)) + 2.0 * dnu / r2 * dot(ga, grad(u)) * dot(ga, grad(v))

    @LinearForm
    def resid(v, w):
        ga = grad(w['a'])
        nu, _ = material(w, dot(ga, ga) / r2_of(w))
        return nu * dot(ga, grad(v)) - w['j'] * v

    @Functional
    def energy(w):
        ga = grad(w['a'])
        r2 = r2_of(w)
        b_w = np.sqrt(dot(ga, ga))
        out = 0.5 * b_w * b_w * w['nul'].value
        m = w['mat'].value
        b = b_w / np.sqrt(r2) if polar else b_w
        for k, c in enumerate(curves, start=1):
            sel = np.abs(m - k) < 0.5
            if np.any(sel):
                out[sel] = c.w(b[sel]) * (r2[sel] if polar else 1.0)
        return out

    @LinearForm
    def source(v, w):
        return w['j'] * v

    @LinearForm
    def magnet_source(v, w):
        # integral nu B . Br dA: B = (dA/dy, -dA/dx) [/ r], dA [r^2]  ->  nu r^k (br_x dv/dy - br_y dv/dx), k = 1 polar
        gv = grad(v)
        rk = np.sqrt(r2_of(w)) if polar else 1.0
        return w['num'] * rk * (w['brx'] * gv[1] - w['bry'] * gv[0])

    @LinearForm
    def link(v, w):
        return w['jd'] * v

    f = asm(source, basis, j=w_j)
    if magnets:
        f = f + asm(magnet_source, basis, num=w_num, brx=w_brx, bry=w_bry)
    f_link = asm(link, basis, jd=p0.interpolate(j_dir))
    # boundary: A = 0 on every edge, or on the x edges only with the y edges tied (periodic)
    n_full = p.shape[1]
    if periodic_y:
        import scipy.sparse as sp
        tol = 1e-12 * max(height, 1.0)
        bot = np.where(np.abs(p[1] - 0.0) < tol)[0]
        top = np.where(np.abs(p[1] - height) < tol)[0]
        bot, top = bot[np.argsort(p[0, bot])], top[np.argsort(p[0, top])]
        if len(bot) != len(top) or np.max(np.abs(p[0, bot] - p[0, top])) > 1e-9 * max(width, 1.0):
            return {'ok': False, 'error': 'periodic_y needs matching nodes on y = 0 and y = height'}
        keep = np.ones(n_full, bool)
        keep[top] = False
        red = -np.ones(n_full, np.int64)
        red[keep] = np.arange(int(keep.sum()))
        red[top] = red[bot]
        P = sp.csr_matrix((np.ones(n_full), (np.arange(n_full), red)), shape=(n_full, int(keep.sum())))
        xb = np.where((np.abs(p[0]) < 1e-12 * max(width, 1.0)) | (np.abs(p[0] - width) < 1e-12 * max(width, 1.0)))[0]
        dirichlet_red = np.unique(red[xb])
    else:
        P = None
        dirichlet_red = mesh.boundary_nodes()

    def _solve(K, rhs):
        if P is None:
            return solve(*condense(K, rhs, D=dirichlet_red))
        return P @ solve(*condense((P.T @ K @ P).tocsr(), P.T @ rhs, D=dirichlet_red))
    dirichlet = mesh.boundary_nodes() if P is None else np.where(np.isin(np.arange(n_full), xb))[0]

    def total_energy(a):
        fa = basis.interpolate(a)
        return depth * (float(energy.assemble(basis, a=fa, nul=w_nu_lin, mat=w_mat)) - float(f @ a))

    if a_start is not None and len(a_start) == p.shape[1]:
        a = np.asarray(a_start, float).copy()
        a[dirichlet] = 0.0
    else:
        @BilinearForm
        def k_lin(u, v, w):
            return w['nul'] * dot(grad(u), grad(v))
        a = _solve(asm(k_lin, basis, nul=w_nu_lin), f)
    e_old = total_energy(a)
    its, converged, history, flat, how = 0, False, [], 0, ''
    for its in range(1, max_newton + 1):
        fa = basis.interpolate(a)
        K = asm(jac, basis, a=fa, nul=w_nu_lin, mat=w_mat)
        R = asm(resid, basis, a=fa, nul=w_nu_lin, mat=w_mat, j=w_j)
        if magnets:
            R = R - asm(magnet_source, basis, num=w_num, brx=w_brx, bry=w_bry)
        da = _solve(K, -R)
        step, e_new = 1.0, None
        for _ in range(30):
            e_try = total_energy(a + step * da)
            if e_try <= e_old + 1e-14 * abs(e_old):
                e_new = e_try
                break
            step *= 0.5
        if e_new is None:
            return {'ok': False, 'error': 'Newton line search found no energy decrease (iteration %d)' % its}
        a = a + step * da
        change = step * float(np.max(np.abs(da))) / max(float(np.max(np.abs(a))), 1e-300)
        history.append({'step': step, 'update_rel': change, 'energy': e_new})
        de = abs(e_new - e_old) / max(abs(e_new), 1e-300)
        e_old = e_new
        if change < 1e-10 or (change < 1e-8 and de < 1e-13):
            converged, how = True, 'update'
            break
        flat = flat + 1 if de < 1e-13 else 0
        if flat >= 3 and change < 1e-6:
            converged, how = True, 'stagnation'
            break
    if not converged:
        return {'ok': False, 'error': 'Newton did not converge in %d iterations' % max_newton, 'history': history}
    # per-cell B
    tt = t.T
    pp = p.T
    e1, e2 = pp[tt[:, 1]] - pp[tt[:, 0]], pp[tt[:, 2]] - pp[tt[:, 0]]
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    d1, d2 = a[tt[:, 1]] - a[tt[:, 0]], a[tt[:, 2]] - a[tt[:, 0]]
    ga_x, ga_y = (d1 * e2[:, 1] - d2 * e1[:, 1]) / det, (e1[:, 0] * d2 - e2[:, 0] * d1) / det
    b_x, b_y = ga_y, -ga_x
    area = 0.5 * np.abs(det)
    if polar:                                       # physical (B_r, B_theta) and area
        r_cell = r_ref * np.exp(centres[0])
        b_x, b_y = b_x / r_cell, b_y / r_cell
        area = area * r_cell ** 2
    b_mag = np.hypot(b_x, b_y)
    region_mean = [float((b_mag[owner == i] * area[owner == i]).sum() / area[owner == i].sum())
                   if np.any(owner == i) else None for i in range(len(regions))]
    flux = depth * float(f_link @ a)
    torque = band_force = None
    if bands:
        tot = 0.0
        for u0, u1, wt in bands:
            band = (centres[0] > u0) & (centres[0] < u1) & (j_vec == 0) & (mat == 0) & \
                (np.abs(nu_lin * MU0 - 1.0) < 1e-12)
            tot += wt * depth / (MU0 * (u1 - u0)) * float(np.sum(ga_y[band] * (-ga_x[band]) * 0.5 * np.abs(det[band])))
        if polar:
            torque = tot
        else:
            band_force = tot
    w_field = depth * float(energy.assemble(basis, a=basis.interpolate(a), nul=w_nu_lin, mat=w_mat))
    warnings = ['2-D: end turns and the field beyond the stack ends are not modelled (stack infinitely long)']
    allr = coils + regions
    if min(min(c['x0'] for c in allr), width - max(c['x1'] for c in allr),
           min(c['y0'] for c in allr), height - max(c['y1'] for c in allr)) < \
            max(max(c['x1'] for c in allr) - min(c['x0'] for c in allr),
                max(c['y1'] for c in allr) - min(c['y0'] for c in allr)):
        warnings.append('the box is tight around the parts (A = 0 on the edges squeezes the leakage flux)')
    body_force, body_refused = {}, {}
    if force_bodies:
        mag_owners = [i for i, reg in enumerate(regions) if mat_of_region[i] or abs(float(reg['mu_r']) - 1) > 1e-12]
        for name, members in force_bodies.items():
            fxy, why = shell_force_xy(pp, tt, np.stack([b_x, b_y], axis=1), owner, j_vec, members, mag_owners)
            body_force[name] = None if fxy is None else (fxy[0] * depth, fxy[1] * depth)
            if why:
                body_refused[name] = why
    if polar:
        warnings.append('log-polar: the section is r-theta (x = ln(r / %.6g m), y = theta); depth = stack length' % r_ref)
    out = {'ok': True, 'fluxLinkageWb': flux, 'energyJ': w_field, 'bodyForceN': body_force, 'torqueNm': torque,
           'bandForceN': band_force,
           'coords': coords,
           'bodyForceRefused': body_refused, 'peakBT': float(b_mag.max()), 'regionMeanBT': region_mean,
           'newtonIterations': its, 'newtonStop': how, 'dofs': int(a.shape[0]), 'elements': int(t.shape[1]),
           'a': a, 'curves': [c.describe() for c in curves], 'warnings': warnings, 'depthM': depth,
           'method': 'scikit-fem P1 A_z on the (x, y) sheet plane x depth, Newton on the field energy with a halving '
                     'line search; lambda = d integral J A / I; force by the 2-D weighted Maxwell shell x depth',
           'validity': 'NONLINEAR planar magnetostatics: no end turns, no 3-D fringing at the stack ends, no '
                       'hysteresis / eddy currents / temperature dependence'}
    if include_field:
        # reluctivity at the solved |B| per cell (linear regions keep 1/(mu0 mu_r)), and the source J_z per cell:
        # the exporter derives H = nu B and mu_r = 1 / (mu0 nu) from these (arc mfv, mfv-1)
        nu_cell = nu_lin.copy()
        for k, c in enumerate(curves, start=1):
            sel = np.abs(mat - k) < 0.5
            if np.any(sel):
                nu_cell[sel] = c.nu(b_mag[sel])
        out['field'] = {'aZ': a.tolist(), 'points': pp.tolist(), 'triangles': tt.tolist(),
                        'B_xy_cell': np.stack([b_x, b_y], axis=1).tolist(), 'owner_cell': owner.tolist(),
                        'nu_cell': nu_cell.tolist(), 'J_z_cell': j_vec.tolist()}
    return out
