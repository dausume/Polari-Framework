"""
@module materialsScience.engines.fem_axisym_magnetostatic

mpe-3 (MULTIPHYSICS_ENGINE_PLAN.md §2.3, §2.4): linear magnetostatics of a SOLID OF REVOLUTION, solved on its (r, z)
section with scikit-fem (tier T1). The first cell of the (magnetostatics, 2d-axisymmetric) slot, and the engine the
solenoid actuator (mpe-9) builds on.

Derivation. With the current purely azimuthal, J = J_phi(r, z) e_phi, the vector potential is A = A_phi(r, z) e_phi
(write A for A_phi) and B = curl A has
    B_r = -dA/dz,   B_z = (1/r) d(r A)/dr = dA/dr + A/r.
The weak form is the virtual-work statement integral nu B(A) . B(v) dV = integral J v dV with dV = 2 pi r dr dz; the
2 pi cancels, leaving on the (r, z) section
    integral nu [ (dA/dr + A/r)(dv/dr + v/r) + dA/dz dv/dz ] r dr dz  =  integral J_phi v r dr dz.
Boundary conditions: A = 0 on the axis (symmetry) and on the outer box, which CONFINES the flux (a modelling choice:
grow the box and watch L settle, as in the planar solver). P1 elements, evaluated at interior quadrature points only.

Why A and not psi = r A. Near the axis A ~ B0 r / 2 is LINEAR, which P1 represents exactly, so the axis field is as
accurate as the rest; psi ~ r^2 is not, and a psi formulation was measured here 38 % low on the axis of a test
solenoid (2 psi / r^2 at the first node column) while its energy was still close. Kept out for that reason.

Energy and inductance. W = 1/2 integral nu |B|^2 dV = pi * a^T K a (K the form above), L = 2 W / I^2. (Flux linkage,
lambda = N <2 pi r A>_coil, equals the same number for a linear system, a^T K a = a^T f, so it is not an independent
check and is not reported as one. The independent checks are analytic: the finite solenoid's centre field and
Wheeler's inductance, in selftest_axisym_magnetostatic.)

Field evaluation. Per cell, B_r = -dA/dz and B_z = dA/dr + A(c)/r(c) at the centroid c: exact for a uniform axial
field (A = B0 r / 2), including the cells touching the axis. On-axis B_z = 2 dA/dr at r = 0, reported from the first
off-axis node column as 2 A(r1, z) / r1.

Geometry. The section box is [0, r_max] x [0, z_max]; regions and coils are rectangles {r0, z0, r1, z1} in metres
(the mesh lines fall on every rectangle edge, so no element straddles two materials). Coils carry N I spread
uniformly over their section (positive = +phi, i.e. counter-clockwise seen from +z).
"""
import math

MU0 = 4e-7 * math.pi


def _rects(items, kind):
    out = []
    for i, it in enumerate(items or ()):
        try:
            r0, z0, r1, z1 = (float(it[k]) for k in ('r0', 'z0', 'r1', 'z1'))
        except (KeyError, TypeError, ValueError):
            raise ValueError('%s[%d] needs r0, z0, r1, z1 (m)' % (kind, i))
        if not (r1 > r0 >= 0 and z1 > z0):
            raise ValueError('%s[%d] must have 0 <= r0 < r1 and z0 < z1' % (kind, i))
        out.append(dict(it, x0=r0, y0=z0, x1=r1, y1=z1))
    return out


def solve_axisym_magnetostatic(r_max, z_max, coils=(), regions=(), turns=1.0, current=1.0, background_mu_r=1.0,
                               refine=4, include_field=False, mesh_focus=None, mesh=None):
    """Linear axisymmetric magnetostatics on the section [0, r_max] x [0, z_max] (m). See the module docstring.

    coils:   [{r0, z0, r1, z1, sign?}]  conductor sections; each carries turns x current (A-turns) uniformly
    regions: [{r0, z0, r1, z1, mu_r}]   magnetic materials (last match wins), e.g. an iron plunger
    mesh_focus: optional {cell_m, r0?, z0?, r1?, z1?}: graded mesh, cells <= cell_m inside the window (always widened
             to hold every coil and region, so every edge stays a mesh line), growing outward to the refine size.
             None = the uniform mesh. The uniform mesh on a large box is coarse at the parts: a 1 m box at refine 12
             understated an iron-plunger L by ~27 % (MULTIPHYSICS_ENGINE_PLAN mpe-9 frame comparison).
    mesh:    optional skfem MeshTri on [0, r_max] x [0, z_max] (e.g. a Gmsh mesh shared with other solvers,
             engines/cross_solver_axisym); materials still by cell centre in the rectangles, so region edges should be
             mesh lines. A = 0 on every boundary node (axis and box). axisBz is then None (no node column on an
             unstructured mesh: evaluate the returned field instead).
    -> {'ok', 'inductanceH', 'energyJ', 'peakBT', 'regionMeanBT', 'axisBz': [[z, Bz], ...], 'dofs', 'elements', 'warnings',
        'method', 'validity', 'field'?: {'aPhi', 'points', 'triangles', 'B_rz_cell', 'owner_cell'}} or a refusal.
    regionMeanBT: per input region, the volume-weighted mean |B| (T); owner_cell: region index per cell, -1 coil,
    -2 background. peakBT is the largest cell |B| and is mesh-dependent at iron corners."""
    import numpy as np
    try:
        from skfem import Basis, BilinearForm, ElementTriP0, ElementTriP1, LinearForm, asm, condense, solve
        from skfem.helpers import dot, grad
    except ImportError as exc:
        return {'ok': False, 'error': 'scikit-fem is not available (%s): no solve, no guessed number' % exc}
    from materialsScience.engines.fem_engine import _mesh_aligned_to_features, _region_nu
    try:
        r_max, z_max, turns, current = float(r_max), float(z_max), float(turns), float(current)
        coils, regions = _rects(coils, 'coils'), _rects(regions, 'regions')
    except (TypeError, ValueError) as e:
        return {'ok': False, 'error': str(e)}
    if not (r_max > 0 and z_max > 0):
        return {'ok': False, 'error': 'r_max and z_max must be > 0 (m)'}
    if current == 0 or turns == 0:
        return {'ok': False, 'error': 'inductance is defined from the energy at a stated current; zero A-turns give 0/0'}
    if not coils:
        return {'ok': False, 'error': 'no coil: with no source A is identically zero'}
    for c in coils + regions:
        if c['x1'] > r_max + 1e-12 or c['y1'] > z_max + 1e-12 or c['y0'] < -1e-12:
            return {'ok': False, 'error': 'every coil / region must lie inside the box [0, r_max] x [0, z_max]'}

    focus = None
    if mesh_focus:
        try:
            cell = float(mesh_focus['cell_m'])
        except (KeyError, TypeError, ValueError):
            return {'ok': False, 'error': 'mesh_focus needs cell_m (m)'}
        if not cell > 0:
            return {'ok': False, 'error': 'mesh_focus.cell_m must be > 0'}
        rs = coils + regions
        focus = {'x0': min([c['x0'] for c in rs] + [float(mesh_focus.get('r0', r_max))]),
                 'x1': max([c['x1'] for c in rs] + [float(mesh_focus.get('r1', 0.0))]),
                 'y0': min([c['y0'] for c in rs] + [float(mesh_focus.get('z0', z_max))]),
                 'y1': max([c['y1'] for c in rs] + [float(mesh_focus.get('z1', 0.0))]), 'cell': cell}
    given_mesh = mesh is not None
    if given_mesh:
        if focus:
            return {'ok': False, 'error': 'give mesh or mesh_focus, not both'}
        lo, hi = mesh.p.min(axis=1), mesh.p.max(axis=1)
        if abs(lo[0]) > 1e-9 * r_max or abs(hi[0] - r_max) > 1e-9 * r_max or abs(lo[1]) > 1e-9 * z_max or \
                abs(hi[1] - z_max) > 1e-9 * z_max:
            return {'ok': False, 'error': 'the given mesh does not span [0, r_max] x [0, z_max]'}
    else:
        mesh = _mesh_aligned_to_features(r_max, z_max, regions + coils, refine, focus=focus)
    basis, p0 = Basis(mesh, ElementTriP1()), Basis(mesh, ElementTriP0())
    nu_vec, mu_r_vec = _region_nu(mesh, regions, background_mu_r)
    centres = mesh.p[:, mesh.t].mean(axis=1)
    j_vec = np.zeros(mesh.t.shape[1])
    for c in coils:
        inside = ((centres[0] >= c['x0']) & (centres[0] <= c['x1']) & (centres[1] >= c['y0']) & (centres[1] <= c['y1']))
        area = (c['x1'] - c['x0']) * (c['y1'] - c['y0'])
        j_vec[inside] = float(c.get('sign', 1.0)) * float(c.get('turns', turns)) * current / area
    if not np.any(j_vec):
        return {'ok': False, 'error': 'no element centre falls inside a coil: raise refine'}

    @BilinearForm
    def stiffness(u, v, w):
        r = w.x[0]
        ur, uz = grad(u)
        vr, vz = grad(v)
        return w['nu'] * ((ur + u / r) * (vr + v / r) + uz * vz) * r

    @LinearForm
    def source(v, w):
        return w['j'] * v * w.x[0]

    K = asm(stiffness, basis, nu=p0.interpolate(nu_vec))
    f = asm(source, basis, j=p0.interpolate(j_vec))
    a = solve(*condense(K, f, D=basis.get_dofs()))          # A = 0 on the axis and the box
    energy = math.pi * float(a @ (K @ a))
    inductance = 2.0 * energy / current ** 2

    # B per cell (module docstring)
    p, t = mesh.p, mesh.t
    e1, e2 = p[:, t[1]] - p[:, t[0]], p[:, t[2]] - p[:, t[0]]
    det = e1[0] * e2[1] - e1[1] * e2[0]
    d1, d2 = a[t[1]] - a[t[0]], a[t[2]] - a[t[0]]
    ga_r, ga_z = (d1 * e2[1] - d2 * e1[1]) / det, (e1[0] * d2 - e2[0] * d1) / det
    a_c, r_c = a[t].mean(axis=0), p[0, t].mean(axis=0)
    b_r, b_z = -ga_z, ga_r + a_c / r_c
    b_mag = np.hypot(b_r, b_z)

    # on-axis B_z = 2 dA/dr at r = 0, from the first off-axis column: 2 A(r1, z) / r1
    if given_mesh:
        r1, axis_bz = None, None
    else:
        r1 = np.unique(np.round(p[0], 15))[1]
        col = np.where(np.abs(p[0] - r1) <= 1e-12 * max(1.0, r_max))[0]
        order = col[np.argsort(p[1, col])]
        axis_bz = [[float(p[1, i]), float(2.0 * a[i] / r1)] for i in order]

    # which input rectangle owns each cell (same last-match-wins rule as the reluctivity); -1 = coil, -2 = background
    owner = np.full(t.shape[1], -2, dtype=np.int64)
    for c in coils:
        owner[(centres[0] >= c['x0']) & (centres[0] <= c['x1']) & (centres[1] >= c['y0']) & (centres[1] <= c['y1'])] = -1
    for i, reg in enumerate(regions):
        owner[(centres[0] >= reg['x0']) & (centres[0] <= reg['x1']) & (centres[1] >= reg['y0'])
              & (centres[1] <= reg['y1'])] = i
    # volume-weighted (2 pi r dA) mean |B| per region: unlike the peak cell |B| (singular at re-entrant iron corners,
    # it grows without bound as the mesh is refined) this converges, so it is the measure to set against a knee
    vol = 0.5 * np.abs(det) * r_c
    region_mean = [float((b_mag[owner == i] * vol[owner == i]).sum() / vol[owner == i].sum())
                   if np.any(owner == i) else None for i in range(len(regions))]
    warnings = []
    peak = float(b_mag.max())
    if peak > 1.2 and float(mu_r_vec.max()) > 1:
        warnings.append('peak |B| is %.2f T, at or past the knee of most soft magnetic materials; this solver is LINEAR '
                        'and so overstates flux and inductance there' % peak)
    span = max(c['x1'] for c in coils + regions), max(c['y1'] for c in coils + regions)
    if r_max < 3 * span[0] or z_max - span[1] < 2 * span[0]:
        warnings.append('the box is tight around the parts (r_max < 3 x the outer radius or < 2 x it above them): A = 0 '
                        'on the box squeezes the return flux, adding reluctance and LOWERING L; grow the box and watch L settle')
    out = {'ok': True, 'inductanceH': inductance, 'energyJ': energy, 'peakBT': peak, 'axisBz': axis_bz,
           'axisColumnRadiusM': None if r1 is None else float(r1), 'givenMesh': given_mesh, 'dofs': int(a.shape[0]), 'elements': int(t.shape[1]),
           'refine': int(refine), 'meshFocus': focus,
           'regionMeanBT': region_mean, 'muRRange': [float(mu_r_vec.min()), float(mu_r_vec.max())], 'warnings': warnings,
           'method': 'scikit-fem P1 on the (r, z) section for A_phi (weak form of curl nu curl A = J with '
                     'dV = 2 pi r dr dz); L from stored energy pi a.K.a',
           'validity': 'LINEAR axisymmetric magnetostatics: a solid of revolution (no slots, flats or off-axis '
                       'features), azimuthal currents only, no saturation, eddy currents or hysteresis; A = 0 on the '
                       'box confines the flux.'}
    if include_field:
        out['field'] = {'aPhi': a.tolist(), 'points': p.T.tolist(), 'triangles': t.T.tolist(),
                        'B_rz_cell': np.stack([b_r, b_z], axis=1).tolist(), 'owner_cell': owner.tolist()}
    return out
