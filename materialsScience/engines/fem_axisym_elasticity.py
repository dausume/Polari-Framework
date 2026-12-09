"""
@module materialsScience.engines.fem_axisym_elasticity

mpe-3 (MULTIPHYSICS_ENGINE_PLAN.md §2.3, §2.4): linear elasticity of a SOLID OF REVOLUTION under axisymmetric loads
(pressure on the bore and the outside, an axial end load), solved on its (r, z) section with scikit-fem (tier T1).
Isotropic, small strain. The (linear-elasticity, 2d-axisymmetric) cell; reference: the Lame thick cylinder.

Derivation. With u = (u_r(r, z), 0, u_z(r, z)) the small strains are
    eps_rr = du_r/dr,  eps_tt = u_r / r,  eps_zz = du_z/dz,  gamma_rz = du_r/dz + du_z/dr,
the hoop strain eps_tt coming from the circumference 2 pi r growing to 2 pi (r + u_r). Isotropic Hooke's law:
    sigma_ii = lambda (eps_rr + eps_tt + eps_zz) + 2 mu eps_ii  (i = r, t, z),   sigma_rz = mu gamma_rz.
Virtual work over the body (dV = 2 pi r dr dz) and over loaded surfaces (dS = 2 pi r ds), the 2 pi cancelling:
    integral (sigma(u) : eps(v)) r dr dz = integral_(loaded edges) t . v r ds.
P2 elements (quadratic displacement, linear strain), so the 1/r^2 stress gradient of a thick cylinder is followed with
few elements; u_r / r is evaluated at interior quadrature points only.

Section. The rectangle [r_in, r_out] x [0, length] (m); r_in = 0 is a solid cylinder (then u_r = 0 on the axis).
Loads (Pa): p_inner on the bore r = r_in (pushes outward), p_outer on r = r_out (pushes inward).
Ends (z = 0 always carries a roller u_z = 0, which only removes the rigid axial translation for a free body):
    'open'          z = length is free: sigma_z = 0, the open-ended tube
    'closed'        z = length carries the end-cap thrust as a uniform axial traction
                    sigma_z = (p_inner r_in^2 - p_outer r_out^2) / (r_out^2 - r_in^2)  (force balance on the cap)
    'plane-strain'  z = length also on a roller: u_z = 0, a tube held between rigid platens
End rollers are frictionless, so they impose no radial restraint: for uniform pressure the Lame solution satisfies
them exactly, and the FEM must reproduce it (the selftest's AP2 reference).
"""
import math


ENDS = ('open', 'closed', 'plane-strain')


def solve_axisym_elasticity(r_in, r_out, length, youngs_modulus, poisson_ratio, p_inner=0.0, p_outer=0.0,
                            ends='open', refine=4, include_field=False):
    """-> {'ok', 'uRInnerM', 'uROuterM', 'uZEndM', 'sigmaTInnerPa', 'sigmaVmMaxPa', 'sigmaZEndPa', 'dofs',
    'elements', 'warnings', 'method', 'validity', 'field'?: {'points', 'triangles', 'u_rz', 'stress_cell'
    [[s_rr, s_tt, s_zz, s_rz], ...], 'vm_cell'}} or {'ok': False, 'error'}."""
    import numpy as np
    try:
        from skfem import (Basis, BilinearForm, ElementTriP2, ElementVector, FacetBasis, LinearForm, MeshTri, asm,
                           condense, solve)
    except ImportError as exc:
        return {'ok': False, 'error': 'scikit-fem is not available (%s): no solve, no guessed number' % exc}
    try:
        r_in, r_out, length = float(r_in), float(r_out), float(length)
        e, nu, p_in, p_out = float(youngs_modulus), float(poisson_ratio), float(p_inner), float(p_outer)
    except (TypeError, ValueError) as ex:
        return {'ok': False, 'error': 'inputs must be numbers: %s' % ex}
    if not (0 <= r_in < r_out and length > 0):
        return {'ok': False, 'error': 'need 0 <= r_in < r_out and length > 0 (m)'}
    if not (e > 0 and -1 < nu < 0.5):
        return {'ok': False, 'error': "need Young's modulus > 0 and -1 < Poisson's ratio < 0.5"}
    if ends not in ENDS:
        return {'ok': False, 'error': 'ends must be one of %s' % ', '.join(ENDS)}
    if r_in == 0 and p_in:
        return {'ok': False, 'error': 'a solid cylinder (r_in = 0) has no bore to pressurise'}
    if p_in == 0 and p_out == 0:
        return {'ok': False, 'error': 'no load: give p_inner and/or p_outer (Pa)'}

    lam = e * nu / ((1 + nu) * (1 - 2 * nu))
    mu = e / (2 * (1 + nu))
    n_r = max(2, 2 * int(refine))
    n_z = max(2, int(math.ceil(n_r * length / (r_out - r_in))))
    n_z = min(n_z, 40 * int(refine))
    mesh = MeshTri.init_tensor(np.linspace(r_in, r_out, n_r + 1), np.linspace(0.0, length, n_z + 1))
    elem = ElementVector(ElementTriP2())
    basis = Basis(mesh, elem)

    @BilinearForm
    def stiffness(u, v, w):
        r = w.x[0]
        err, ezz, grz = u.grad[0][0], u.grad[1][1], u.grad[0][1] + u.grad[1][0]
        ett = u.value[0] / r
        vrr, vzz, vrz = v.grad[0][0], v.grad[1][1], v.grad[0][1] + v.grad[1][0]
        vtt = v.value[0] / r
        tr = err + ett + ezz
        s_rr, s_tt, s_zz, s_rz = lam * tr + 2 * mu * err, lam * tr + 2 * mu * ett, lam * tr + 2 * mu * ezz, mu * grz
        return (s_rr * vrr + s_tt * vtt + s_zz * vzz + s_rz * vrz) * r

    K = asm(stiffness, basis)
    f = np.zeros(basis.N)

    def traction(facets_fn, tr_r, tr_z):
        facets = mesh.facets_satisfying(facets_fn)
        fb = FacetBasis(mesh, elem, facets=facets)

        @LinearForm
        def load(v, w):
            return (tr_r * v.value[0] + tr_z * v.value[1]) * w.x[0]
        return asm(load, fb)

    if p_in:
        f += traction(lambda x: np.isclose(x[0], r_in), p_in, 0.0)          # sigma.n = -p n, n = -e_r  -> t = +p e_r
    if p_out:
        f += traction(lambda x: np.isclose(x[0], r_out), -p_out, 0.0)       # n = +e_r -> t = -p e_r
    sigma_z_cap = (p_in * r_in ** 2 - p_out * r_out ** 2) / (r_out ** 2 - r_in ** 2)
    if ends == 'closed' and sigma_z_cap:
        f += traction(lambda x: np.isclose(x[1], length), 0.0, sigma_z_cap)

    fixed = [basis.get_dofs(lambda x: np.isclose(x[1], 0.0)).all('u^2')]
    if ends == 'plane-strain':
        fixed.append(basis.get_dofs(lambda x: np.isclose(x[1], length)).all('u^2'))
    if r_in == 0:
        fixed.append(basis.get_dofs(lambda x: np.isclose(x[0], 0.0)).all('u^1'))
    u = solve(*condense(K, f, D=np.unique(np.concatenate(fixed))))

    # nodal displacements at the mesh vertices; stresses per cell (mean over the cell's quadrature points)
    ur_n, uz_n = u[basis.nodal_dofs[0]], u[basis.nodal_dofs[1]]
    ui = basis.interpolate(u)
    x_q = basis.mapping.F(basis.X)                    # (2, n_elems, n_q) quadrature point coordinates
    r_q = x_q[0]
    g = ui.grad
    e_rr, e_zz, g_rz, e_tt = g[0][0], g[1][1], g[0][1] + g[1][0], ui.value[0] / r_q
    tr = e_rr + e_tt + e_zz
    s = np.stack([lam * tr + 2 * mu * e_rr, lam * tr + 2 * mu * e_tt, lam * tr + 2 * mu * e_zz, mu * g_rz])
    wq = basis.dx                                    # (n_elems, n_q) weights
    s_cell = (s * wq).sum(axis=2) / wq.sum(axis=1)   # (4, n_elems)
    vm = np.sqrt(0.5 * ((s_cell[0] - s_cell[1]) ** 2 + (s_cell[1] - s_cell[2]) ** 2 + (s_cell[2] - s_cell[0]) ** 2)
                 + 3 * s_cell[3] ** 2)

    p = mesh.p
    mid_z = p[1][np.argmin(np.abs(p[1] - length / 2))]
    on_mid = np.isclose(p[1], mid_z)
    inner = on_mid & np.isclose(p[0], r_in)
    outer = on_mid & np.isclose(p[0], r_out)
    centres = p[:, mesh.t].mean(axis=1)
    near_in = np.argsort(np.abs(centres[0] - r_in) + np.abs(centres[1] - length / 2))[0]
    end = np.isclose(p[1], length)
    warnings = []
    strain_max = float(np.max(np.abs(np.stack([e_rr, e_tt, e_zz, g_rz]))))
    if strain_max > 0.01:
        warnings.append('peak strain %.3g exceeds 1 %%: the small-strain assumption no longer holds' % strain_max)
    if length < 2 * (r_out - r_in) and ends != 'plane-strain':
        warnings.append('the tube is short next to its wall: fine for uniform pressure (Lame holds), but end details '
                        'not modelled here (fillets, real cap stiffness) would matter')
    out = {'ok': True, 'uRInnerM': float(ur_n[inner][0]) if r_in > 0 else 0.0, 'uROuterM': float(ur_n[outer][0]),
           'uZEndM': float(np.mean(uz_n[end])), 'sigmaTInnerPa': float(s_cell[1][near_in]),
           'sigmaInnerCellCentre': [float(centres[0][near_in]), float(centres[1][near_in])],
           'sigmaVmMaxPa': float(vm.max()), 'sigmaZEndPa': sigma_z_cap if ends == 'closed' else (
               None if ends == 'plane-strain' else 0.0),
           'strainMax': strain_max, 'dofs': int(basis.N), 'elements': int(mesh.t.shape[1]), 'refine': int(refine),
           'ends': ends, 'warnings': warnings,
           'method': 'scikit-fem P2 (u_r, u_z) on the (r, z) section; virtual work with dV = 2 pi r dr dz; hoop strain '
                     'u_r / r; stresses averaged over each cell',
           'validity': 'LINEAR isotropic small-strain elasticity of a solid of revolution under axisymmetric loads '
                       '(no torsion, no off-axis features); frictionless end rollers.'}
    if include_field:
        out['field'] = {'points': p.T.tolist(), 'triangles': mesh.t.T.tolist(),
                        'u_rz': np.stack([ur_n, uz_n], axis=1).tolist(),
                        'stress_cell': s_cell.T.tolist(), 'vm_cell': vm.tolist()}
    return out
