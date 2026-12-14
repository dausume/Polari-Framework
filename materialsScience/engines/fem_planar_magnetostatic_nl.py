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
                                  force_bodies=None):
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
        regions = _rects_xy([dict(r, mu_r=r.get('mu_r', 1.0)) for r in regions or ()], 'regions')
    except (TypeError, ValueError) as e:
        return {'ok': False, 'error': str(e)}
    if depth <= 0:
        return {'ok': False, 'error': 'depth must be > 0 (m)'}
    if current == 0 or not coils:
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
    for c in coils:
        inside = (centres[0] >= c['x0']) & (centres[0] <= c['x1']) & (centres[1] >= c['y0']) & (centres[1] <= c['y1'])
        owner[inside] = -1
        j_vec[inside] = float(c.get('sign', 1.0)) * float(c.get('turns', turns)) * current / (
            (c['x1'] - c['x0']) * (c['y1'] - c['y0']))
    nu_lin = np.full(t.shape[1], 1.0 / MU0)
    mat = np.zeros(t.shape[1])
    for i, reg in enumerate(regions):
        inside = ((centres[0] >= reg['x0']) & (centres[0] <= reg['x1']) & (centres[1] >= reg['y0'])
                  & (centres[1] <= reg['y1']))
        owner[inside] = i
        mat[inside] = mat_of_region[i]
        nu_lin[inside] = 1.0 / (MU0 * float(reg['mu_r'])) if not mat_of_region[i] else \
            1.0 / (MU0 * curves[mat_of_region[i] - 1].mu_ri)
    w_nu_lin, w_mat, w_j = p0.interpolate(nu_lin), p0.interpolate(mat), p0.interpolate(j_vec)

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
        nu, dnu = material(w, dot(ga, ga))
        return nu * dot(grad(u), grad(v)) + 2.0 * dnu * dot(ga, grad(u)) * dot(ga, grad(v))

    @LinearForm
    def resid(v, w):
        ga = grad(w['a'])
        nu, _ = material(w, dot(ga, ga))
        return nu * dot(ga, grad(v)) - w['j'] * v

    @Functional
    def energy(w):
        ga = grad(w['a'])
        b = np.sqrt(dot(ga, ga))
        out = 0.5 * b * b * w['nul'].value
        m = w['mat'].value
        for k, c in enumerate(curves, start=1):
            sel = np.abs(m - k) < 0.5
            if np.any(sel):
                out[sel] = c.w(b[sel])
        return out

    @LinearForm
    def source(v, w):
        return w['j'] * v

    dirichlet = mesh.boundary_nodes()
    f = asm(source, basis, j=w_j)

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
        a = solve(*condense(asm(k_lin, basis, nul=w_nu_lin), f, D=dirichlet))
    e_old = total_energy(a)
    its, converged, history, flat, how = 0, False, [], 0, ''
    for its in range(1, max_newton + 1):
        fa = basis.interpolate(a)
        K = asm(jac, basis, a=fa, nul=w_nu_lin, mat=w_mat)
        R = asm(resid, basis, a=fa, nul=w_nu_lin, mat=w_mat, j=w_j)
        da = solve(*condense(K, -R, D=dirichlet))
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
    b_mag = np.hypot(b_x, b_y)
    area = 0.5 * np.abs(det)
    region_mean = [float((b_mag[owner == i] * area[owner == i]).sum() / area[owner == i].sum())
                   if np.any(owner == i) else None for i in range(len(regions))]
    flux = depth * float(f @ a) / current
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
    out = {'ok': True, 'fluxLinkageWb': flux, 'energyJ': w_field, 'bodyForceN': body_force,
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
