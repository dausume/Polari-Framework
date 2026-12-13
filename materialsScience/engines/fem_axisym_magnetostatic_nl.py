"""
@module materialsScience.engines.fem_axisym_magnetostatic_nl

Saturating (nonlinear) axisymmetric magnetostatics: the same (r, z) section, mesh, coils and A_phi formulation as
fem_axisym_magnetostatic, with regions whose material follows a B-H curve (engines/bh_curves) instead of a constant
mu_r. Solved by Newton's method on the field energy (derived):

    E(A) = 2 pi integral [ w(|B|) - J A ] r dr dz,   B = curl(A e_phi):  B_r = -dA/dz,  B_z = dA/dr + A/r
    residual   R(v)    = integral [ nu(|B|) B.B(v) - J v ] r
    Jacobian   K(u, v) = integral [ nu B(u).B(v) + 2 dnu/d(B^2) (B.B(u)) (B.B(v)) ] r
with nu = H/B and w(B) = integral_0^B H dB'. w is convex because H(B) increases, so E has one minimum; each Newton
step is damped (halved) until E decreases, so the iteration cannot run away. Start: the linear solve with each curve's
initial permeability. Converged when the update is < 1e-10 of max|A| and the energy change < 1e-12 relative.

Outputs differ from the linear cell in one way that matters: with saturation there is no single inductance. The
result gives the FLUX LINKAGE lambda = 2 pi integral J A r / I (for N turns spread over the coil section this is the
turn-averaged flux times N; in the linear case lambda / I is the energy inductance) and the stored field energy
W = 2 pi integral w(|B|) r. Force and the circuit come from lambda(x, I) tables (engines/lookup_tables
.saturating_flux_table) through the co-energy, not from L.

Boundary: A = 0 on the axis always; on the box edges by default (the linear cell's choice). dirichlet_edges can drop
outer/bottom/top, leaving the natural condition nu B_tangential = 0 there: with the coil and core running the full box
height and no outer Dirichlet edge this is the infinite solenoid, H = N I / height exactly inside, the hand
reference used by the selftest.
"""
import math

from materialsScience.engines.fem_axisym_magnetostatic import MU0, _rects


def solve_axisym_magnetostatic_nl(r_max, z_max, coils=(), regions=(), turns=1.0, current=1.0, refine=4,
                                  mesh_focus=None, include_field=False, dirichlet_edges=('outer', 'bottom', 'top'),
                                  a_start=None, max_newton=60, force_bodies=None, mesh=None):
    """regions: [{r0, z0, r1, z1, and mu_r OR bh: curve name (+ mu_ri for model curves)}] (last match wins).
    coils: [{r0, z0, r1, z1, sign?, turns?}]: a coil's own `turns` overrides the global one (mpe-17 concentric spools:
             several coils in SERIES carry the same current; the flux linkage returned is then the series circuit's,
             sum_i N_i <A>_i, because it is 2 pi integral A J r / I with each coil's own N_i in J).
    a_start: a previous solution on the SAME mesh (continuation in current or position-free restarts).
    force_bodies: optional {name: [region indices]}: the axial force on each by the weighted Maxwell shell
             (em_derived_fields.shell_force_z), returned as bodyForceZN {name: N or None} (+ refusals).
    -> {'ok', 'fluxLinkageWb', 'energyJ', 'peakBT', 'regionMeanBT', 'newtonIterations', 'dofs', 'elements',
        'warnings', 'method', 'validity', 'curves', 'a' (solution vector, for continuation), 'field'?} or a refusal."""
    import numpy as np
    try:
        from skfem import Basis, BilinearForm, ElementTriP0, ElementTriP1, Functional, LinearForm, asm, condense, solve
        from skfem.helpers import grad
    except ImportError as exc:
        return {'ok': False, 'error': 'scikit-fem is not available (%s): no solve, no guessed number' % exc}
    from materialsScience.engines.bh_curves import BHCurve
    from materialsScience.engines.fem_engine import _mesh_aligned_to_features
    try:
        r_max, z_max, turns, current = float(r_max), float(z_max), float(turns), float(current)
        coils, regions = _rects(coils, 'coils'), _rects([dict(r, mu_r=r.get('mu_r', 1.0)) for r in regions or ()],
                                                        'regions')
    except (TypeError, ValueError) as e:
        return {'ok': False, 'error': str(e)}
    if current == 0 or turns == 0:
        return {'ok': False, 'error': 'zero A-turns: the field is zero, nothing to solve (lambda(0) = 0 by symmetry)'}
    if not coils:
        return {'ok': False, 'error': 'no coil'}
    bad = set(dirichlet_edges) - {'outer', 'bottom', 'top'}
    if bad:
        return {'ok': False, 'error': 'dirichlet_edges are outer / bottom / top (the axis is always A = 0): %s' % bad}
    curves, mat_of_region = [], []
    for i, reg in enumerate(regions):
        if reg.get('bh'):
            try:
                c = BHCurve(reg['bh'], mu_ri=reg.get('mu_ri'), stack=reg.get('stack'))
            except ValueError as e:
                return {'ok': False, 'error': 'region %d: %s' % (i, e)}
            curves.append(c)
            mat_of_region.append(len(curves))         # 1.. = curve index + 1; 0 = linear
        else:
            if not float(reg['mu_r']) > 0:
                return {'ok': False, 'error': 'region %d: mu_r must be > 0' % i}
            mat_of_region.append(0)
    focus = None
    if mesh_focus:
        if not mesh_focus.get('cell_m') or float(mesh_focus['cell_m']) <= 0:
            return {'ok': False, 'error': 'mesh_focus needs cell_m > 0 (m)'}
        rs = coils + regions
        focus = {'x0': min([c['x0'] for c in rs] + [float(mesh_focus.get('r0', r_max))]),
                 'x1': max([c['x1'] for c in rs] + [float(mesh_focus.get('r1', 0.0))]),
                 'y0': min([c['y0'] for c in rs] + [float(mesh_focus.get('z0', z_max))]),
                 'y1': max([c['y1'] for c in rs] + [float(mesh_focus.get('z1', 0.0))]), 'cell': float(mesh_focus['cell_m'])}
    if mesh is not None:
        # a given skfem MeshTri (e.g. a Gmsh mesh shared with other solvers, engines/cross_solver_axisym); materials
        # still by cell centre in the rectangles
        if focus:
            return {'ok': False, 'error': 'give mesh or mesh_focus, not both'}
        lo, hi = mesh.p.min(axis=1), mesh.p.max(axis=1)
        if abs(lo[0]) > 1e-9 * r_max or abs(hi[0] - r_max) > 1e-9 * r_max or abs(lo[1]) > 1e-9 * z_max or \
                abs(hi[1] - z_max) > 1e-9 * z_max:
            return {'ok': False, 'error': 'the given mesh does not span [0, r_max] x [0, z_max]'}
    else:
        mesh = _mesh_aligned_to_features(r_max, z_max, regions + coils, refine, focus=focus)
    basis, p0 = Basis(mesh, ElementTriP1()), Basis(mesh, ElementTriP0())
    p, t = mesh.p, mesh.t
    centres = p[:, t].mean(axis=1)

    # per-cell owner (last match wins), linear reluctivity, curve id
    owner = np.full(t.shape[1], -2, dtype=np.int64)
    j_vec = np.zeros(t.shape[1])
    for c in coils:
        inside = (centres[0] >= c['x0']) & (centres[0] <= c['x1']) & (centres[1] >= c['y0']) & (centres[1] <= c['y1'])
        owner[inside] = -1
        j_vec[inside] = float(c.get('sign', 1.0)) * float(c.get('turns', turns)) * current / ((c['x1'] - c['x0']) * (c['y1'] - c['y0']))
    if not np.any(j_vec):
        return {'ok': False, 'error': 'no element centre falls inside a coil: raise refine'}
    nu_lin = np.full(t.shape[1], 1.0 / MU0)
    mat = np.zeros(t.shape[1])
    for i, reg in enumerate(regions):
        inside = ((centres[0] >= reg['x0']) & (centres[0] <= reg['x1']) & (centres[1] >= reg['y0'])
                  & (centres[1] <= reg['y1']))
        owner[inside] = i
        mat[inside] = mat_of_region[i]
        nu_lin[inside] = 1.0 / (MU0 * float(reg['mu_r'])) if not mat_of_region[i] else 1.0 / (MU0 * curves[mat_of_region[i] - 1].mu_ri)
    w_nu_lin, w_mat, w_j = p0.interpolate(nu_lin), p0.interpolate(mat), p0.interpolate(j_vec)

    def b_of(w):
        a = w['a']
        ar, az = grad(a)
        r = w.x[0]
        return -az, ar + a.value / r, r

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
        br, bz, r = b_of(w)
        nu, dnu = material(w, br * br + bz * bz)
        ur, uz = grad(u)
        vr, vz = grad(v)
        ubr, ubz, vbr, vbz = -uz, ur + u / r, -vz, vr + v / r
        return (nu * (ubr * vbr + ubz * vbz) + 2.0 * dnu * (br * ubr + bz * ubz) * (br * vbr + bz * vbz)) * r

    @LinearForm
    def resid(v, w):
        br, bz, r = b_of(w)
        nu, _ = material(w, br * br + bz * bz)
        vr, vz = grad(v)
        return (nu * (br * (-vz) + bz * (vr + v / r)) - w['j'] * v) * r

    @Functional
    def energy(w):
        br, bz, r = b_of(w)
        b = np.sqrt(br * br + bz * bz)
        out = 0.5 * b * b * w['nul'].value          # linear regions: nu B^2 / 2
        m = w['mat'].value
        for k, c in enumerate(curves, start=1):
            sel = np.abs(m - k) < 0.5
            if np.any(sel):
                out[sel] = c.w(b[sel])
        return out * r

    @LinearForm
    def source(v, w):
        return w['j'] * v * w.x[0]

    # Dirichlet: the axis always, chosen box edges
    tol = 1e-12 * max(r_max, z_max)
    sel = {'axis': lambda x: np.abs(x[0]) < tol, 'outer': lambda x: np.abs(x[0] - r_max) < tol,
           'bottom': lambda x: np.abs(x[1]) < tol, 'top': lambda x: np.abs(x[1] - z_max) < tol}
    bnodes = mesh.boundary_nodes()
    dirichlet = np.array(sorted({int(n) for n in bnodes for name in ('axis',) + tuple(dirichlet_edges)
                                 if sel[name](p[:, [n]])[0]}), dtype=np.int64)
    f = asm(source, basis, j=w_j)

    def assemble(a):
        fa = basis.interpolate(a)
        return (asm(jac, basis, a=fa, nul=w_nu_lin, mat=w_mat),
                asm(resid, basis, a=fa, nul=w_nu_lin, mat=w_mat, j=w_j))

    def total_energy(a):
        fa = basis.interpolate(a)
        return 2.0 * math.pi * (float(energy.assemble(basis, a=fa, nul=w_nu_lin, mat=w_mat)) - float(f @ a))

    if a_start is not None and len(a_start) == p.shape[1]:
        a = np.asarray(a_start, float).copy()
        a[dirichlet] = 0.0
    else:                                            # linear start with initial permeabilities
        from skfem import BilinearForm as _BF

        @_BF
        def k_lin(u, v, w):
            r = w.x[0]
            ur, uz = grad(u)
            vr, vz = grad(v)
            return w['nul'] * ((ur + u / r) * (vr + v / r) + uz * vz) * r
        a = solve(*condense(asm(k_lin, basis, nul=w_nu_lin), f, D=dirichlet))
    e_old = total_energy(a)
    its, converged, history, flat, how = 0, False, [], 0, ''
    for its in range(1, max_newton + 1):
        K, R = assemble(a)
        da = solve(*condense(K, -R, D=dirichlet))
        step, e_new = 1.0, None
        for _ in range(30):
            e_try = total_energy(a + step * da)
            if e_try <= e_old + 1e-14 * abs(e_old):
                e_new = e_try
                break
            step *= 0.5
        if e_new is None:
            return {'ok': False, 'error': 'Newton line search found no energy decrease (iteration %d)' % its,
                    'history': history}
        a = a + step * da
        change = step * float(np.max(np.abs(da))) / max(float(np.max(np.abs(a))), 1e-300)
        history.append({'step': step, 'update_rel': change, 'energy': e_new})
        de = abs(e_new - e_old) / max(abs(e_new), 1e-300)
        e_old = e_new
        if change < 1e-10 or (change < 1e-8 and de < 1e-13):
            converged, how = True, 'update'
            break
        # stagnation: near B = 0 a tabulated curve's tangent is inexact, Newton converges linearly and the update
        # creeps at ~1e-8 at the float floor of the energy (generated 24 V demo, 2026-12-06: 2e-8 after 60
        # iterations, energy flat to 1e-13). Accept once the energy has stopped changing for 3 iterations and the
        # update is far below the discretisation error; reported as such, never silent.
        flat = flat + 1 if de < 1e-13 else 0
        if flat >= 3 and change < 1e-6:
            converged, how = True, 'stagnation'
            break
    if not converged:
        return {'ok': False, 'error': 'Newton did not converge in %d iterations (last update %.2e of max |A|)'
                                      % (max_newton, history[-1]['update_rel']), 'history': history}

    # results
    e1, e2 = p[:, t[1]] - p[:, t[0]], p[:, t[2]] - p[:, t[0]]
    det = e1[0] * e2[1] - e1[1] * e2[0]
    d1, d2 = a[t[1]] - a[t[0]], a[t[2]] - a[t[0]]
    ga_r, ga_z = (d1 * e2[1] - d2 * e1[1]) / det, (e1[0] * d2 - e2[0] * d1) / det
    a_c, r_c = a[t].mean(axis=0), p[0, t].mean(axis=0)
    b_r, b_z = -ga_z, ga_r + a_c / r_c
    b_mag = np.hypot(b_r, b_z)
    vol = 0.5 * np.abs(det) * r_c
    region_mean = [float((b_mag[owner == i] * vol[owner == i]).sum() / vol[owner == i].sum())
                   if np.any(owner == i) else None for i in range(len(regions))]
    flux = 2.0 * math.pi * float(f @ a) / current
    w_field = 2.0 * math.pi * float(energy.assemble(basis, a=basis.interpolate(a), nul=w_nu_lin, mat=w_mat))
    mu_cell = np.full(t.shape[1], 1.0)
    for k, c in enumerate(curves, start=1):
        s = np.abs(mat - k) < 0.5
        mu_cell[s] = 1.0 / (MU0 * c.nu(b_mag[s]))
    lin = mat < 0.5
    mu_cell[lin] = 1.0 / (MU0 * nu_lin[lin])
    warnings = []
    if 'outer' in dirichlet_edges and r_max < 3 * max(c['x1'] for c in coils + regions):
        warnings.append('the box is tight around the parts (A = 0 on the outer edge squeezes the return flux)')
    body_force, body_refused = {}, {}
    if force_bodies:
        from materialsScience.em_derived_fields import shell_force_z
        mag_owners = [i for i, reg in enumerate(regions) if mat_of_region[i] or abs(float(reg['mu_r']) - 1) > 1e-12]
        for name, members in force_bodies.items():
            fz, why = shell_force_z(p.T, t.T, np.stack([b_r, b_z], axis=1), owner, j_vec, members, mag_owners)
            body_force[name] = fz
            if why:
                body_refused[name] = why
    out = {'ok': True, 'fluxLinkageWb': flux, 'bodyForceZN': body_force, 'bodyForceRefused': body_refused, 'secantInductanceH': flux / current, 'energyJ': w_field,
           'peakBT': float(b_mag.max()), 'regionMeanBT': region_mean, 'newtonIterations': its,
           'newtonStop': how, 'newtonFinalUpdateRel': history[-1]['update_rel'] if history else 0.0,
           'newtonHistory': history, 'dofs': int(a.shape[0]), 'elements': int(t.shape[1]), 'refine': int(refine),
           'meshFocus': focus, 'muRRange': [float(mu_cell.min()), float(mu_cell.max())], 'a': a,
           'curves': [c.describe() for c in curves], 'warnings': warnings,
           'method': 'scikit-fem P1 A_phi on the (r, z) section, Newton on the field energy with a halving line '
                     'search, linear start at the initial permeabilities; lambda = 2 pi integral J A r / I',
           'validity': 'NONLINEAR (anhysteretic B-H curves) axisymmetric magnetostatics: no hysteresis, no eddy '
                       'currents, no temperature dependence of the curves; a solid of revolution; the B-H curves '
                       'carry their own provenance labels'}
    if include_field:
        out['field'] = {'aPhi': a.tolist(), 'points': p.T.tolist(), 'triangles': t.T.tolist(),
                        'B_rz_cell': np.stack([b_r, b_z], axis=1).tolist(), 'owner_cell': owner.tolist()}
    return out
