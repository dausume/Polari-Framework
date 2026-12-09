"""
@module materialsScience.engines.fem_axisym_eddy

Time-harmonic axisymmetric eddy currents (magnetoquasistatic, linear): the same (r, z) section, mesh, coils and
A_phi formulation as fem_axisym_magnetostatic, with electrically conducting regions. Phasors (peak values,
e^{j w t}); the coil is stranded (uniform N I over its section, no skin effect in the wire).

    curl(nu curl A) + j w sigma A = J_coil          (E_phi = -j w A, eddy current J_e = -j w sigma A)
    weak form   integral [ nu B(u).B(v) + j w sigma u v ] r = integral J v r,   B_r = -dA/dz,  B_z = dA/dr + A/r

Outputs (derived):
    lambda = 2 pi integral J A r / I (complex flux linkage),  Z_mag = j w lambda / I  (coil impedance less R_dc)
    R_eddy = Re Z_mag,  L(w) = Re(lambda) / I
    eddy loss P = 1/2 integral sigma w^2 |A|^2 2 pi r  (per region), and the energy check P = 1/2 |I|^2 R_eddy
    (Poynting: the power into the conductors equals the resistive part of the coil impedance), reported as
    powerBalanceRel.

Validity: LINEAR material (constant mu_r per region: at high flux the iron's effective mu falls and the field
penetrates deeper, so the loss differs; run at more than one mu_r to bracket), sigma constant (no temperature
dependence), solid (unlaminated) conductors; a laminated part is entered with sigma = 0 here and its classical sheet
loss handled separately (solenoid_actuator.lamination_eddy_loss). The mesh must resolve the skin depth
delta = sqrt(2 / (w mu sigma)) in the conductors: the result reports cells per skin depth and warns below 2.
"""
import math

from materialsScience.engines.fem_axisym_magnetostatic import MU0, _rects


def skin_depth(freq_hz, mu_r, sigma):
    return math.sqrt(2.0 / (2 * math.pi * freq_hz * MU0 * mu_r * sigma)) if freq_hz > 0 and sigma > 0 else math.inf


def solve_axisym_eddy(r_max, z_max, coils=(), regions=(), turns=1.0, current=1.0, freq_hz=50.0, refine=4,
                      mesh_focus=None, include_field=False, dirichlet_edges=('outer', 'bottom', 'top')):
    """regions: [{r0, z0, r1, z1, mu_r, sigma_S_m (0 = non-conducting)}] (last match wins). freq_hz = 0 gives the
    magnetostatic solution (lambda real, no loss).
    -> {'ok', 'fluxLinkageWb' (complex as [re, im]), 'inductanceH', 'eddyResistanceOhm', 'eddyLossW', 'regionLossW',
        'powerBalanceRel', 'skinDepthM', 'cellsPerSkinDepth', 'warnings', 'method', 'validity', 'field'?}"""
    import numpy as np
    from scipy.sparse.linalg import spsolve
    try:
        from skfem import Basis, BilinearForm, ElementTriP0, ElementTriP1, LinearForm, asm
        from skfem.helpers import grad
    except ImportError as exc:
        return {'ok': False, 'error': 'scikit-fem is not available (%s): no solve, no guessed number' % exc}
    from materialsScience.engines.fem_engine import _mesh_aligned_to_features
    try:
        r_max, z_max, turns, current, freq_hz = float(r_max), float(z_max), float(turns), float(current), \
            float(freq_hz)
        coils = _rects(coils, 'coils')
        regions = _rects([dict(r, mu_r=r.get('mu_r', 1.0)) for r in regions or ()], 'regions')
    except (TypeError, ValueError) as e:
        return {'ok': False, 'error': str(e)}
    if not coils or current == 0 or turns == 0:
        return {'ok': False, 'error': 'need a coil with nonzero A-turns'}
    if freq_hz < 0:
        return {'ok': False, 'error': 'freq_hz must be >= 0'}
    for i, reg in enumerate(regions):
        if not float(reg['mu_r']) > 0 or float(reg.get('sigma_S_m', 0.0)) < 0:
            return {'ok': False, 'error': 'region %d: mu_r > 0 and sigma_S_m >= 0 required' % i}
    bad = set(dirichlet_edges) - {'outer', 'bottom', 'top'}
    if bad:
        return {'ok': False, 'error': 'dirichlet_edges are outer / bottom / top: %s' % bad}
    focus = None
    if mesh_focus:
        if not mesh_focus.get('cell_m') or float(mesh_focus['cell_m']) <= 0:
            return {'ok': False, 'error': 'mesh_focus needs cell_m > 0 (m)'}
        rs = coils + regions
        focus = {'x0': min([c['x0'] for c in rs] + [float(mesh_focus.get('r0', r_max))]),
                 'x1': max([c['x1'] for c in rs] + [float(mesh_focus.get('r1', 0.0))]),
                 'y0': min([c['y0'] for c in rs] + [float(mesh_focus.get('z0', z_max))]),
                 'y1': max([c['y1'] for c in rs] + [float(mesh_focus.get('z1', 0.0))]), 'cell': float(mesh_focus['cell_m'])}
    mesh = _mesh_aligned_to_features(r_max, z_max, regions + coils, refine, focus=focus)
    basis, p0 = Basis(mesh, ElementTriP1()), Basis(mesh, ElementTriP0())
    p, t = mesh.p, mesh.t
    centres = p[:, t].mean(axis=1)
    owner = np.full(t.shape[1], -2, dtype=np.int64)
    j_vec = np.zeros(t.shape[1])
    for c in coils:
        inside = (centres[0] >= c['x0']) & (centres[0] <= c['x1']) & (centres[1] >= c['y0']) & (centres[1] <= c['y1'])
        owner[inside] = -1
        j_vec[inside] = float(c.get('sign', 1.0)) * float(c.get('turns', turns)) * current / ((c['x1'] - c['x0']) * (c['y1'] - c['y0']))
    if not np.any(j_vec):
        return {'ok': False, 'error': 'no element centre falls inside a coil: raise refine'}
    nu = np.full(t.shape[1], 1.0 / MU0)
    sig = np.zeros(t.shape[1])
    for i, reg in enumerate(regions):
        inside = ((centres[0] >= reg['x0']) & (centres[0] <= reg['x1']) & (centres[1] >= reg['y0'])
                  & (centres[1] <= reg['y1']))
        owner[inside] = i
        nu[inside] = 1.0 / (MU0 * float(reg['mu_r']))
        sig[inside] = float(reg.get('sigma_S_m', 0.0))

    @BilinearForm
    def k_form(u, v, w):
        r = w.x[0]
        ur, uz = grad(u)
        vr, vz = grad(v)
        return w['nu'] * ((ur + u / r) * (vr + v / r) + uz * vz) * r

    @BilinearForm
    def m_form(u, v, w):
        return w['sig'] * u * v * w.x[0]

    @LinearForm
    def source(v, w):
        return w['j'] * v * w.x[0]

    w_nu, w_sig, w_j = p0.interpolate(nu), p0.interpolate(sig), p0.interpolate(j_vec)
    K = asm(k_form, basis, nu=w_nu)
    M = asm(m_form, basis, sig=w_sig)
    f = asm(source, basis, j=w_j)
    omega = 2 * math.pi * freq_hz
    tol = 1e-12 * max(r_max, z_max)
    sel = {'axis': lambda x: abs(x[0]) < tol, 'outer': lambda x: abs(x[0] - r_max) < tol,
           'bottom': lambda x: abs(x[1]) < tol, 'top': lambda x: abs(x[1] - z_max) < tol}
    dset = {int(n) for n in mesh.boundary_nodes() for name in ('axis',) + tuple(dirichlet_edges) if sel[name](p[:, n])}
    free = np.array([i for i in range(p.shape[1]) if i not in dset], dtype=np.int64)
    S = (K + 1j * omega * M).tocsr()
    a = np.zeros(p.shape[1], dtype=complex)
    a[free] = spsolve(S[free][:, free].tocsc(), f[free].astype(complex))

    lam = 2 * math.pi * complex(f @ a) / current
    z_mag = 1j * omega * lam / current
    # per-cell loss 1/2 sigma w^2 |A|^2 with A at the cell (P1 mass-lumped by the exact P1 mass on each cell)
    e1, e2 = p[:, t[1]] - p[:, t[0]], p[:, t[2]] - p[:, t[0]]
    det = e1[0] * e2[1] - e1[1] * e2[0]
    area = 0.5 * np.abs(det)
    loss_total = 0.5 * omega ** 2 * 2 * math.pi * float(np.real(np.conj(a) @ (M @ a)))
    a_c = a[t].mean(axis=0)
    r_c = p[0, t].mean(axis=0)
    q_cell = 0.5 * sig * omega ** 2 * np.abs(a_c) ** 2                 # W/m^3 (cell-centre value, for output)
    vol = 2 * math.pi * r_c * area
    region_loss = []
    for i in range(len(regions)):
        s = owner == i
        if not np.any(s) or not np.any(sig[s]):
            region_loss.append(0.0)
            continue
        # exact P1 mass on this region's cells
        Mi = asm(m_form, basis, sig=p0.interpolate(np.where(s, sig, 0.0)))
        region_loss.append(0.5 * omega ** 2 * 2 * math.pi * float(np.real(np.conj(a) @ (Mi @ a))))
    p_imp = 0.5 * abs(current) ** 2 * z_mag.real
    balance = abs(p_imp - loss_total) / max(abs(loss_total), 1e-300) if loss_total > 0 else 0.0
    # skin-depth resolution per conducting region
    cell_h = np.sqrt(2 * area)
    skin, cps, warnings = [], [], []
    for i, reg in enumerate(regions):
        d = skin_depth(freq_hz, float(reg['mu_r']), float(reg.get('sigma_S_m', 0.0)))
        skin.append(None if math.isinf(d) else d)
        s = owner == i
        if math.isinf(d) or not np.any(s):
            cps.append(None)
            continue
        c = float(d / cell_h[s].max())
        cps.append(c)
        if c < 2.0:
            warnings.append('region %d: %.2f cells per skin depth (%.3g mm) at %g Hz: the eddy currents are under-'
                            'resolved (refine the mesh)' % (i, c, d * 1e3, freq_hz))
    out = {'ok': True, 'freqHz': freq_hz, 'fluxLinkageWb': [lam.real, lam.imag], 'inductanceH': lam.real / current,
           'eddyResistanceOhm': z_mag.real, 'eddyLossW': loss_total, 'regionLossW': region_loss,
           'impedanceLossW': p_imp, 'powerBalanceRel': balance, 'skinDepthM': skin, 'cellsPerSkinDepth': cps,
           'dofs': int(p.shape[1]), 'elements': int(t.shape[1]), 'meshFocus': focus, 'warnings': warnings,
           'method': 'scikit-fem P1 A_phi on the (r, z) section, time-harmonic (K + j w M_sigma) A = f, direct '
                     'complex solve; lambda = 2 pi integral J A r / I',
           'validity': 'LINEAR time-harmonic eddy currents (constant mu_r and sigma per region; solid conductors; '
                       'stranded coil): bracket mu_r for saturated iron'}
    if include_field:
        out['field'] = {'points': p.T.tolist(), 'triangles': t.T.tolist(), 'owner_cell': owner.tolist(),
                        'q_eddy_W_m3': q_cell.tolist(), 'aPhi_re': a.real.tolist(), 'aPhi_im': a.imag.tolist(),
                        'J_eddy_peak_A_m2': (omega * sig * np.abs(a_c)).tolist()}
    return out
