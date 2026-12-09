"""
@module materialsScience.engines.cross_solver_axisym

Cross-solver validation of the axisymmetric magnetostatics (MULTIPHYSICS_ENGINE_PLAN weave points W1, W2, W14):
one Gmsh mesh with named regions (W1, hand-off H1), solved by
  - scikit-fem   our production solvers (fem_axisym_magnetostatic, fem_axisym_magnetostatic_nl), P1
  - FEniCSx      dolfinx, an independent implementation of the same weak form, P1 and P2 (W2; run in the
                 dolfinx/dolfinx Docker image, CPU- and memory-capped, no network)
  - GetDP        an independent code and formulation (BF_PerpendicularEdge, VolAxiSqu Jacobian) (W14)
and, where one exists, an exact answer.

Quantities compared (all converge with the mesh): flux linkage lambda = 2 pi integral J A r / I (Wb per A-turn
basis: L for a linear case), B_z near the axis (r = 0.2 mm) at stated heights, and the volume-mean |B| per iron
region (2 pi r weighted). Peak |B| is not compared (singular at iron corners).

Each solver runs on the shared mesh at two sizes (h, h/2). A comparison passes when the difference between two
solvers on the fine mesh is within the larger of their own h -> h/2 changes (the discretisation estimate) plus a
small floor; the P1-vs-P1 result on the same mesh is reported separately (it should agree far closer: same space,
different code).

Cases (CASES):
  air-solenoid   a thick finite solenoid in air: exact on-axis B_z (closed form for a uniform-J thick coil)
  iron-plunger   coil + iron plunger (mu_r 1000) part-inserted, linear
  iron-frohlich  the same plunger on the Frohlich B-H model (engines/bh_curves 'frohlich-iron', mu_ri 1000), at
                 1e-6 x and 1 x the stated current: at very low current it must equal the linear case (W2)

External engines are optional: a missing one is reported as skipped with the reason, never as a pass.
Licences: Gmsh GPL-2+, GetDP GPL-2+, FEniCSx (dolfinx) LGPL-3: all allow commercial use and derivatives.
"""
import json
import math
import os
import shutil
import subprocess

MU0 = 4e-7 * math.pi
R_PROBE = 2e-4                          # m: B_z "on the axis" is evaluated here (offset O(r^2) ~ 1e-4 rel. here)
DOLFINX_IMAGE = 'dolfinx/dolfinx:stable'
DOCKER_LIMITS = ['--cpus', '2', '--memory', '3g', '--network', 'none']

_COIL = dict(r0=0.012, z0=0.40, r1=0.020, z1=0.46)
CASES = {
    'air-solenoid': {
        'box': [0.4, 0.86], 'coil': _COIL, 'turns': 800, 'current': 1.0, 'regions': [],
        'probe_z': [0.40, 0.43, 0.46, 0.50], 'h_part': 1e-3,
        'note': 'exact on-axis B_z for a uniform-current thick solenoid (Montgomery; integral of the loop field '
                'over r and z, closed form)'},
    'iron-plunger': {
        'box': [0.4, 0.86], 'coil': _COIL, 'turns': 800, 'current': 1.0,
        'regions': [dict(name='plunger', r0=0.0, z0=0.33, r1=0.010, z1=0.41, mu_r=1000.0)],
        'probe_z': [0.36, 0.40, 0.43, 0.46], 'h_part': 1e-3},
    'iron-frohlich': {
        'box': [0.4, 0.86], 'coil': _COIL, 'turns': 800, 'current': 150.0,
        'regions': [dict(name='plunger', r0=0.0, z0=0.33, r1=0.010, z1=0.41, bh='frohlich-iron', mu_ri=1000.0)],
        'probe_z': [0.36, 0.40, 0.43, 0.46], 'h_part': 1e-3, 'low_current_factor': 1e-6},
}


def thick_solenoid_axis_bz(z, coil, turns, current):
    """Exact B_z on the axis of a uniform-current thick solenoid (inner a1, outer a2, ends z0, z1):
    B = mu0 J / 2 [ u ln((a2 + sqrt(a2^2 + u^2)) / (a1 + sqrt(a1^2 + u^2))) ]_{u = z - z1}^{u = z - z0}."""
    a1, a2 = coil['r0'], coil['r1']
    j = turns * current / ((a2 - a1) * (coil['z1'] - coil['z0']))

    def g(u):
        return u * math.log((a2 + math.hypot(a2, u)) / (a1 + math.hypot(a1, u))) if u else 0.0
    return MU0 * j / 2 * (g(z - coil['z0']) - g(z - coil['z1']))


# ---------------------------------------------------------------- mesh (W1)
def gmsh_mesh(case, h_part, path):
    """The case's section as a Gmsh mesh: physical surfaces 1 air, 2 coil, 3.. regions (in order); physical curves
    10 axis, 11 box (outer, bottom, top). Cells <= h_part over the parts' window, growing to box/20 outside; BOTH
    scale with h_part / case['h_part'] (refining only the window leaves the far-field error unchanged between the
    two meshes, and the mesh-change estimate then misses it: seen on the air solenoid, 0.1 % hidden).
    -> {'path', 'nodes', 'triangles'}"""
    import gmsh
    rmax, zmax = case['box']
    parts = [case['coil']] + list(case['regions'])
    gmsh.initialize(['-noenv'])
    try:
        gmsh.option.setNumber('General.Terminal', 0)
        gmsh.option.setNumber('General.NumThreads', 1)
        gmsh.model.add('section')
        occ = gmsh.model.occ
        box = occ.addRectangle(0, 0, 0, rmax, zmax)
        tags = [occ.addRectangle(p['r0'], p['z0'], 0, p['r1'] - p['r0'], p['z1'] - p['z0']) for p in parts]
        occ.fragment([(2, box)], [(2, t) for t in tags])
        occ.synchronize()
        surf = gmsh.model.getEntities(2)

        def owner(cx, cy):
            k = 0
            for i, p in enumerate(parts, start=1):
                if p['r0'] <= cx <= p['r1'] and p['z0'] <= cy <= p['z1']:
                    k = i
            return k
        groups = {}
        for dim, tag in surf:
            cx, cy, _ = occ.getCenterOfMass(dim, tag)
            groups.setdefault(owner(cx, cy), []).append(tag)
        for k, members in groups.items():
            gmsh.model.addPhysicalGroup(2, members, k + 1)
        axis, outer = [], []
        tol = 1e-6 * max(rmax, zmax)          # getBoundingBox pads OCC boxes by ~1e-7
        for dim, tag in gmsh.model.getEntities(1):
            xmin, ymin, _, xmax, ymax, _ = gmsh.model.getBoundingBox(dim, tag)
            if xmax < tol:
                axis.append(tag)
            elif abs(xmin - rmax) < tol or ymax < tol or abs(ymin - zmax) < tol:
                outer.append(tag)
        if not axis or len(outer) < 3:
            raise ValueError('boundary curves not found (axis %d, box %d)' % (len(axis), len(outer)))
        gmsh.model.addPhysicalGroup(1, axis, 10)
        gmsh.model.addPhysicalGroup(1, outer, 11)
        win = [min(p['r0'] for p in parts), min(p['z0'] for p in parts), max(p['r1'] for p in parts),
               max(p['z1'] for p in parts)]
        pad = 0.005
        f = gmsh.model.mesh.field
        b = f.add('Box')
        f.setNumber(b, 'VIn', h_part)
        f.setNumber(b, 'VOut', max(rmax, zmax) / 20 * h_part / float(case['h_part']))
        f.setNumber(b, 'XMin', 0.0)
        f.setNumber(b, 'XMax', win[2] + pad)
        f.setNumber(b, 'YMin', win[1] - pad)
        f.setNumber(b, 'YMax', win[3] + pad)
        f.setNumber(b, 'Thickness', 0.15)
        f.setAsBackgroundMesh(b)
        gmsh.option.setNumber('Mesh.MeshSizeExtendFromBoundary', 0)
        gmsh.option.setNumber('Mesh.MeshSizeFromPoints', 0)
        gmsh.option.setNumber('Mesh.MeshSizeFromCurvature', 0)
        gmsh.option.setNumber('Mesh.Algorithm', 6)
        gmsh.model.mesh.generate(2)
        gmsh.option.setNumber('Mesh.MshFileVersion', 4.1)
        gmsh.write(path)
        n = len(gmsh.model.mesh.getNodes()[0])
        types, elems, _ = gmsh.model.mesh.getElements(2)
        ntri = sum(len(e) for e in elems)
    finally:
        gmsh.finalize()
    return {'path': path, 'nodes': n, 'triangles': ntri}


def _skfem_mesh(path):
    """The Gmsh file as an skfem MeshTri (2-D coordinates)."""
    import meshio
    import numpy as np
    from skfem import MeshTri
    m = meshio.read(path)
    tri = np.vstack([c.data for c in m.cells if c.type == 'triangle'])
    return MeshTri(np.ascontiguousarray(m.points[:, :2].T), np.ascontiguousarray(tri.T))


def _p1_probe(points, triangles, a, probes):
    """B_z = dA/dr + A/r at probe points (r, z) from a P1 field (A nodal)."""
    import numpy as np
    p, t, a = np.asarray(points)[:, :2], np.asarray(triangles), np.asarray(a)
    out = []
    v0, v1, v2 = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]
    det = (v1[:, 0] - v0[:, 0]) * (v2[:, 1] - v0[:, 1]) - (v2[:, 0] - v0[:, 0]) * (v1[:, 1] - v0[:, 1])
    for r, z in probes:
        l1 = ((r - v0[:, 0]) * (v2[:, 1] - v0[:, 1]) - (v2[:, 0] - v0[:, 0]) * (z - v0[:, 1])) / det
        l2 = ((v1[:, 0] - v0[:, 0]) * (z - v0[:, 1]) - (r - v0[:, 0]) * (v1[:, 1] - v0[:, 1])) / det
        l0 = 1 - l1 - l2
        k = np.where((l0 >= -1e-12) & (l1 >= -1e-12) & (l2 >= -1e-12))[0]
        if not len(k):
            out.append(None)
            continue
        k = k[0]
        av = a[t[k]]
        e1, e2 = v1[k] - v0[k], v2[k] - v0[k]
        d1, d2 = av[1] - av[0], av[2] - av[0]
        ga_r = (d1 * e2[1] - d2 * e1[1]) / det[k]
        a_pt = l0[k] * av[0] + l1[k] * av[1] + l2[k] * av[2]
        out.append(float(ga_r + a_pt / r))
    return out


# ---------------------------------------------------------------- solvers
def _regions_for(case, low=False):
    regs = []
    for r in case['regions']:
        q = dict(r)
        q.pop('name', None)
        regs.append(q)
    return regs


def solve_skfem(case, msh_path, current=None):
    """Our solvers on the shared mesh -> {'ok', 'lambda_Wb_per_A', 'probe_Bz_T', 'regionMeanBT', 'dofs'}"""
    from materialsScience.engines.fem_axisym_magnetostatic import solve_axisym_magnetostatic
    from materialsScience.engines.fem_axisym_magnetostatic_nl import solve_axisym_magnetostatic_nl
    mesh = _skfem_mesh(msh_path)
    cur = float(current if current is not None else case['current'])
    rmax, zmax = case['box']
    regs = _regions_for(case)
    probes = [(R_PROBE, z) for z in case['probe_z']]
    if any('bh' in r for r in regs):
        r = solve_axisym_magnetostatic_nl(rmax, zmax, [case['coil']], regs, turns=case['turns'], current=cur,
                                          mesh=mesh, include_field=True)
        if not r['ok']:
            return r
        lam = r['fluxLinkageWb'] / cur
    else:
        r = solve_axisym_magnetostatic(rmax, zmax, [case['coil']], regs, turns=case['turns'], current=cur,
                                       mesh=mesh, include_field=True)
        if not r['ok']:
            return r
        lam = r['inductanceH']
    fld = r['field']
    bz = _p1_probe(fld['points'], fld['triangles'], fld['aPhi'], probes)
    return {'ok': True, 'solver': 'scikit-fem P1 (production)', 'lambda_Wb_per_A': lam, 'probe_Bz_T': bz,
            'regionMeanBT': r['regionMeanBT'], 'dofs': r['dofs'], 'current_A': cur}


_DOLFINX_SCRIPT = r'''
import json, math, sys
import numpy as np
from mpi4py import MPI
import ufl
from dolfinx import fem, mesh as dmesh, geometry
from dolfinx.fem.petsc import LinearProblem
try:
    from dolfinx.io import gmsh as gmshio
except ImportError:
    from dolfinx.io import gmshio
import dolfinx
spec = json.load(open(sys.argv[1]))
mu0 = 4e-7 * math.pi
res = gmshio.read_from_msh(spec['msh'], MPI.COMM_WORLD, 0, gdim=2)
msh, ct, ft = (res.mesh, res.cell_tags, res.facet_tags) if hasattr(res, 'mesh') else res[:3]
V = fem.functionspace(msh, ('Lagrange', spec['degree']))
x = ufl.SpatialCoordinate(msh)
r = x[0]
Q = fem.functionspace(msh, ('DG', 0))
nu_lin = fem.Function(Q)
jfun = fem.Function(Q)
nu_lin.x.array[:] = 1.0 / mu0
coil = spec['coil']
area = (coil['r1'] - coil['r0']) * (coil['z1'] - coil['z0'])
cur = spec['current']
jfun.x.array[ct.find(2)] = spec['turns'] * cur / area
nl_tags = []
for k, reg in enumerate(spec['regions'], start=3):
    if 'mu_r' in reg:
        nu_lin.x.array[ct.find(k)] = 1.0 / (mu0 * reg['mu_r'])
    else:
        nl_tags.append((k, reg))
fdim = 1
dofs = fem.locate_dofs_topological(V, fdim, np.concatenate([ft.find(10), ft.find(11)]))
bc = fem.dirichletbc(0.0, dofs, V)
dx = ufl.Measure('dx', domain=msh, subdomain_data=ct, metadata={'quadrature_degree': spec.get('quad') or 2 * spec['degree'] + 2})
u, v = ufl.TrialFunction(V), ufl.TestFunction(V)

def curl(w):
    return ufl.as_vector([-w.dx(1), w.dx(0) + w / r])

opts = {'ksp_type': 'preonly', 'pc_type': 'lu'}
kw = {'petsc_options': opts}
import inspect
if 'petsc_options_prefix' in inspect.signature(LinearProblem.__init__).parameters:
    kw['petsc_options_prefix'] = 'ms_'
a_form = nu_lin * ufl.inner(curl(u), curl(v)) * r * dx
L_form = jfun * v * r * dx
A = LinearProblem(a_form, L_form, bcs=[bc], **kw).solve()
newton = None
if nl_tags:
    # Frohlich: nu(B) = 2 H_k / (c + sqrt(c^2 + 4 mu0 B H_k)), c = mu0 H_k + J_s - B (no 0/0 at B = 0)
    from dolfinx.fem.petsc import NonlinearProblem
    try:
        from dolfinx.nls.petsc import NewtonSolver
    except ImportError:
        NewtonSolver = None
    w = fem.Function(V)
    w.x.array[:] = A.x.array
    vt = ufl.TestFunction(V)
    def bnorm(f):
        b = curl(f)
        return ufl.sqrt(ufl.inner(b, b) + 1e-30)
    resid = nu_lin * ufl.inner(curl(w), curl(vt)) * r * dx
    lin_tags = [k for k in range(1, 3 + len(spec['regions'])) if k not in [t for t, _ in nl_tags]]
    resid = sum(nu_lin * ufl.inner(curl(w), curl(vt)) * r * dx(k) for k in lin_tags)
    for k, reg in nl_tags:
        js, hk = reg['J_s_T'], reg['H_k']
        bb = bnorm(w)
        c = mu0 * hk + js - bb
        nu = 2 * hk / (c + ufl.sqrt(c * c + 4 * mu0 * bb * hk))
        resid = resid + nu * ufl.inner(curl(w), curl(vt)) * r * dx(k)
    resid = resid - jfun * vt * r * dx
    nkw = {}
    sig = inspect.signature(NonlinearProblem.__init__).parameters
    if 'petsc_options_prefix' in sig:
        nkw['petsc_options_prefix'] = 'nl_'
        nkw['petsc_options'] = {'snes_type': 'newtonls', 'snes_linesearch_type': 'bt', 'snes_rtol': 1e-12,
                                'snes_atol': 1e-14, 'snes_max_it': 60, 'ksp_type': 'preonly', 'pc_type': 'lu'}
        prob = NonlinearProblem(resid, w, bcs=[bc], **nkw)
        prob.solve()
        snes = prob.solver
        newton = {'iterations': int(snes.getIterationNumber()), 'reason': int(snes.getConvergedReason())}
    else:
        prob = NonlinearProblem(resid, w, bcs=[bc])
        solver = NewtonSolver(MPI.COMM_WORLD, prob)
        solver.rtol, solver.atol, solver.max_it = 1e-12, 1e-14, 60
        solver.convergence_criterion = 'incremental'
        n_it, conv = solver.solve(w)
        newton = {'iterations': int(n_it), 'converged': bool(conv)}
    A = w
lam = 2 * math.pi * fem.assemble_scalar(fem.form(jfun * A * r * dx)) / cur / cur
bvec = curl(A)
bmag = ufl.sqrt(ufl.inner(bvec, bvec))
means = []
for k in range(3, 3 + len(spec['regions'])):
    num = fem.assemble_scalar(fem.form(bmag * r * dx(k)))
    den = fem.assemble_scalar(fem.form(r * dx(k)))
    means.append(num / den)
# B_z at probe points: evaluate dA/dr + A/r by projecting nothing: point evaluation of A and its gradient
W = fem.functionspace(msh, ('DG', max(spec['degree'] - 1, 0), (2,)))
g = fem.Function(W)
ip = W.element.interpolation_points
g.interpolate(fem.Expression(ufl.grad(A), ip() if callable(ip) else ip))
pts = np.array([[p[0], p[1], 0.0] for p in spec['probes']])
tree = geometry.bb_tree(msh, msh.topology.dim)
cand = geometry.compute_collisions_points(tree, pts)
coll = geometry.compute_colliding_cells(msh, cand, pts)
bz = []
for i, p in enumerate(pts):
    cells = coll.links(i)
    if len(cells) == 0:
        bz.append(None)
        continue
    a_v = A.eval(p, cells[:1])[0]
    g_v = g.eval(p, cells[:1])
    bz.append(float(g_v[0] + a_v / p[0]))
print(json.dumps({'ok': True, 'solver': 'FEniCSx dolfinx %s P%d' % (dolfinx.__version__, spec['degree']),
                  'lambda_Wb_per_A': lam, 'probe_Bz_T': bz, 'regionMeanBT': means, 'dofs': V.dofmap.index_map.size_global,
                  'newton': newton, 'current_A': cur}))
'''


def dolfinx_available():
    if not shutil.which('docker'):
        return False, 'docker not on PATH'
    r = subprocess.run(['docker', 'image', 'inspect', DOLFINX_IMAGE], capture_output=True, text=True)
    return (r.returncode == 0, None if r.returncode == 0 else 'image %s not present (docker pull it)' % DOLFINX_IMAGE)


def solve_dolfinx(case, msh_path, degree=1, current=None, timeout=1800, quad=None):
    """dolfinx in its Docker image (2 CPUs, 3 GB, no network, one MPI rank, BLAS threads 1). quad: quadrature degree
    (default 2 degree + 2; quad = 2 with degree 1 is scikit-fem's default rule, for an identical-discretisation check:
    the u/r terms are not integrated exactly, so the rule matters at O(h^2))."""
    ok, why = dolfinx_available()
    if not ok:
        return {'ok': False, 'skipped': True, 'error': why}
    from materialsScience.engines.bh_curves import curve
    work = os.path.dirname(os.path.abspath(msh_path))
    regs = []
    for reg in case['regions']:
        if 'bh' in reg:
            c = curve(reg['bh'], mu_ri=reg.get('mu_ri'))
            if c.spec['kind'] != 'frohlich':
                return {'ok': False, 'error': 'the dolfinx cross-check carries the Frohlich model only'}
            regs.append({'J_s_T': c.J_s, 'H_k': c.H_k})
        else:
            regs.append({'mu_r': reg['mu_r']})
    spec = {'msh': '/work/' + os.path.basename(msh_path), 'degree': int(degree), 'coil': case['coil'],
            'turns': case['turns'], 'current': float(current if current is not None else case['current']),
            'regions': regs, 'probes': [[R_PROBE, z] for z in case['probe_z']], 'quad': quad}
    tag = '%s-p%d-%x' % (os.path.splitext(os.path.basename(msh_path))[0], degree,
                         abs(hash(json.dumps(spec, sort_keys=True))) % (1 << 32))
    with open(os.path.join(work, tag + '.json'), 'w') as f:
        json.dump(spec, f)
    with open(os.path.join(work, 'solve_dolfinx.py'), 'w') as f:
        f.write(_DOLFINX_SCRIPT)
    cmd = ['docker', 'run', '--rm'] + DOCKER_LIMITS + [
        '-u', '%d:%d' % (os.getuid(), os.getgid()), '-e', 'HOME=/work', '-e', 'XDG_CACHE_HOME=/work/.cache',
        '-e', 'OMP_NUM_THREADS=1', '-e', 'OPENBLAS_NUM_THREADS=1', '-e', 'MKL_NUM_THREADS=1',
        '-v', '%s:/work' % work, '-w', '/work', DOLFINX_IMAGE, 'python3', 'solve_dolfinx.py', tag + '.json']
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {'ok': False, 'error': 'dolfinx run exceeded %d s' % timeout}
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith('{')]
    if p.returncode != 0 or not lines:
        return {'ok': False, 'error': 'dolfinx run failed (exit %d): %s' % (p.returncode, (p.stderr or p.stdout)[-1500:])}
    return json.loads(lines[-1])


# ---------------------------------------------------------------- GetDP (W14)
def getdp_path():
    env = os.environ.get('GETDP')
    if env and os.path.isfile(env):
        return env
    w = shutil.which('getdp')
    if w:
        return w
    base = os.path.expanduser('~/opt/getdp')
    if os.path.isdir(base):
        for d in sorted(os.listdir(base), reverse=True):
            cand = os.path.join(base, d, 'bin', 'getdp')
            if os.path.isfile(cand) and os.access(cand, os.X_OK):
                return cand
    return None


def _getdp_pro(case, current):
    coil = case['coil']
    area = (coil['r1'] - coil['r0']) * (coil['z1'] - coil['z0'])
    js = case['turns'] * current / area
    nreg = len(case['regions'])
    iron = ', '.join(str(3 + i) for i in range(nreg))
    nu_lines = ''.join('  nu[Region[%d]] = 1/(mu0*%r);\n' % (3 + i, float(r['mu_r']))
                       for i, r in enumerate(case['regions']))
    probes = ''.join('    Print[ bz, OnPoint {%r, %r, 0}, Format SimpleTable, File > "probe.txt" ];\n' % (R_PROBE, z)
                     for z in case['probe_z'])
    means = ''.join('    Print[ bmagr[Region[%d]], OnGlobal, Format Table, File > "means.txt" ];\n'
                    '    Print[ vol[Region[%d]], OnGlobal, Format Table, File > "means.txt" ];\n' % (k, k)
                    for k in range(3, 3 + nreg))
    return """// generated by materialsScience.engines.cross_solver_axisym (W14); units SI
Group {
  Air = Region[1]; Coil = Region[2];%s
  Domain = Region[{1, 2%s}];
  Dir = Region[{10, 11}];
}
Function {
  mu0 = 4e-7*Pi;
  nu[Region[{1, 2}]] = 1/mu0;
%s  js[] = Vector[0, 0, %r];
}
Constraint { { Name a0; Case { { Region Dir; Value 0; } } } }
Jacobian {
  { Name Vol; Case { { Region All; Jacobian VolAxiSqu; } } }
}
Integration {
  { Name I1; Case { { Type Gauss; Case { { GeoElement Triangle; NumberOfPoints 6; } } } } }
}
FunctionSpace {
  { Name Ha; Type Form1P;
    BasisFunction { { Name se; NameOfCoef ae; Function BF_PerpendicularEdge; Support Domain; Entity NodesOf[All]; } }
    Constraint { { NameOfCoef ae; EntityType NodesOf; NameOfConstraint a0; } }
  }
}
Formulation {
  { Name MS; Type FemEquation;
    Quantity { { Name a; Type Local; NameOfSpace Ha; } }
    Equation {
      Galerkin { [ nu[] * Dof{d a}, {d a} ]; In Domain; Jacobian Vol; Integration I1; }
      Galerkin { [ -js[], {a} ]; In Coil; Jacobian Vol; Integration I1; }
    }
  }
}
Resolution {
  { Name MS; System { { Name S; NameOfFormulation MS; } }
    Operation { Generate[S]; Solve[S]; SaveSolution[S]; } }
}
PostProcessing {
  { Name MS; NameOfFormulation MS;
    Quantity {
      // out-of-plane a in the (x = r, y = z) plane: {d a} = (d_y a, -d_x a), so B_z = -CompY (measured: sign only)
      { Name bz; Value { Local { [ -CompY[{d a}] ]; In Domain; Jacobian Vol; } } }
      { Name flux; Value { Integral { [ CompZ[js[]] * CompZ[{a}] / %r ]; In Coil; Jacobian Vol; Integration I1; } } }
      { Name energy; Value { Integral { [ nu[] * SquNorm[{d a}] / 2 ]; In Domain; Jacobian Vol; Integration I1; } } }
      { Name bmagr; Value { Integral { [ Norm[{d a}] ]; In Domain; Jacobian Vol; Integration I1; } } }
      { Name vol; Value { Integral { [ 1 ]; In Domain; Jacobian Vol; Integration I1; } } }
    }
  }
}
PostOperation {
  { Name Post; NameOfPostProcessing MS;
    Operation {
    Print[ flux[Coil], OnGlobal, Format Table, File "flux.txt" ];
    Print[ energy[Domain], OnGlobal, Format Table, File "energy.txt" ];
    Print[ vol[Coil], OnGlobal, Format Table, File "volcoil.txt" ];
%s%s    }
  }
}
""" % ((' Iron = Region[{%s}];' % iron) if nreg else '', (', ' + iron) if nreg else '', nu_lines, js, current,
       probes, means)


def _last_number(path):
    with open(path) as f:
        vals = [ln.split() for ln in f if ln.strip()]
    return [float(v[-1]) for v in vals]


def solve_getdp(case, msh_path, current=None, timeout=1800):
    """GetDP on the shared mesh (linear cases). The axisymmetric Jacobian's integration convention (per radian or
    the full turn) is MEASURED on the coil's volume against 2 pi integral r dr dz, and the integrals scaled by it."""
    exe = getdp_path()
    if not exe:
        return {'ok': False, 'skipped': True, 'error': 'getdp not found (GETDP env, PATH or ~/opt/getdp/*/bin)'}
    if any('bh' in r for r in case['regions']):
        return {'ok': False, 'skipped': True, 'error': 'GetDP cross-check is linear only here'}
    cur = float(current if current is not None else case['current'])
    work = os.path.join(os.path.dirname(os.path.abspath(msh_path)), 'getdp-' +
                        os.path.splitext(os.path.basename(msh_path))[0])
    os.makedirs(work, exist_ok=True)
    for fn in ('probe.txt', 'means.txt'):
        if os.path.exists(os.path.join(work, fn)):
            os.remove(os.path.join(work, fn))
    shutil.copy(msh_path, os.path.join(work, 'mesh.msh'))
    with open(os.path.join(work, 'ms.pro'), 'w') as f:
        f.write(_getdp_pro(case, cur))
    env = dict(os.environ, OMP_NUM_THREADS='1', OPENBLAS_NUM_THREADS='1')
    try:
        p = subprocess.run([exe, 'ms.pro', '-msh', 'mesh.msh', '-solve', 'MS', '-pos', 'Post', '-v', '2'],
                           cwd=work, capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return {'ok': False, 'error': 'getdp exceeded %d s' % timeout}
    if p.returncode != 0:
        return {'ok': False, 'error': 'getdp failed (exit %d): %s' % (p.returncode, (p.stderr or p.stdout)[-1500:])}
    coil = case['coil']
    vol_exact = math.pi * (coil['r1'] ** 2 - coil['r0'] ** 2) * (coil['z1'] - coil['z0'])
    vol_g = _last_number(os.path.join(work, 'volcoil.txt'))[0]
    scale = vol_exact / vol_g                    # 1 if GetDP integrates the full turn, 2 pi if per radian
    flux = _last_number(os.path.join(work, 'flux.txt'))[0] * scale
    energy = _last_number(os.path.join(work, 'energy.txt'))[0] * scale
    bz = _last_number(os.path.join(work, 'probe.txt'))
    means = []
    if case['regions']:
        mv = _last_number(os.path.join(work, 'means.txt'))
        means = [mv[2 * i] / mv[2 * i + 1] for i in range(len(case['regions']))]
    lam = flux / cur
    return {'ok': True, 'solver': 'GetDP (%s)' % os.path.basename(os.path.dirname(os.path.dirname(exe))),
            'lambda_Wb_per_A': lam, 'energyInductanceH': 2 * energy / cur ** 2, 'probe_Bz_T': bz,
            'regionMeanBT': means, 'jacobianScale': scale, 'current_A': cur}


# ---------------------------------------------------------------- comparison
def _rel(a, b):
    return abs(a - b) / max(abs(b), 1e-300)


def _quantities(r):
    q = {'lambda': r['lambda_Wb_per_A']}
    for z, b in zip(r.get('probe_z', []), r['probe_Bz_T']):
        q['Bz@%.3f' % z] = b
    for i, b in enumerate(r.get('regionMeanBT') or []):
        q['meanB[%d]' % i] = b
    return q


def compare(results, floor=1e-3):
    """results: {solver: {'coarse': r, 'fine': r}} -> per quantity: fine values, each solver's h -> h/2 change, the
    pairwise fine differences and pass/fail against max(own changes) + floor."""
    est, vals = {}, {}
    for s, rr in results.items():
        if not (rr.get('fine') or {}).get('ok'):
            continue
        qf = _quantities(rr['fine'])
        qc = _quantities(rr['coarse']) if (rr.get('coarse') or {}).get('ok') else {}
        vals[s] = qf
        est[s] = {k: (_rel(qf[k], qc[k]) if k in qc and qc[k] is not None and qf[k] is not None else None) for k in qf}
    names = sorted(vals)
    rows = []
    for k in (next(iter(vals.values())) if vals else {}):
        row = {'quantity': k, 'values': {s: vals[s].get(k) for s in names},
               'meshChange': {s: est[s].get(k) for s in names}, 'pairs': []}
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                va, vb = vals[a].get(k), vals[b].get(k)
                if va is None or vb is None:
                    continue
                tol = max([e for e in (est[a].get(k), est[b].get(k)) if e is not None] + [0.0]) + floor
                d = _rel(va, vb)
                row['pairs'].append({'a': a, 'b': b, 'rel': d, 'tol': tol, 'pass': d <= tol})
        rows.append(row)
    return {'rows': rows, 'pass': all(p['pass'] for r in rows for p in r['pairs']),
            'pairsCompared': sum(len(r['pairs']) for r in rows)}


def run_case(name, work_dir, h_part=None, engines=('skfem', 'dolfinx-p1', 'dolfinx-p2', 'getdp'), current=None):
    """One case on two shared meshes (h, h/2) by every available engine -> results + comparison (+ exact)."""
    case = CASES[name]
    h = float(h_part or case['h_part'])
    os.makedirs(work_dir, exist_ok=True)
    meshes = {lvl: gmsh_mesh(case, hh, os.path.join(work_dir, '%s-%s.msh' % (name, lvl)))
              for lvl, hh in (('coarse', h), ('fine', h / 2))}
    results, skipped = {}, {}
    for eng in engines:
        res = {}
        for lvl, m in meshes.items():
            if eng == 'skfem':
                r = solve_skfem(case, m['path'], current=current)
            elif eng.startswith('dolfinx'):
                r = solve_dolfinx(case, m['path'], degree=int(eng[-1]), current=current)
            elif eng == 'getdp':
                r = solve_getdp(case, m['path'], current=current)
            else:
                raise ValueError(eng)
            if r.get('skipped'):
                skipped[eng] = r['error']
                break
            if r.get('ok'):
                r['probe_z'] = case['probe_z']
            res[lvl] = r
        if eng not in skipped:
            results[eng] = res
    cmp = compare(results)
    exact = None
    if name == 'air-solenoid':
        cur = float(current if current is not None else case['current'])
        ex = {'Bz@%.3f' % z: thick_solenoid_axis_bz(z, case['coil'], case['turns'], cur) for z in case['probe_z']}
        exact = {'values': ex, 'rel': {s: {k: _rel(_quantities(rr['fine'])[k], v) for k, v in ex.items()}
                                       for s, rr in results.items() if (rr.get('fine') or {}).get('ok')},
                 'note': case['note'] + '; probe at r = %g m (O(r^2) offset from the axis)' % R_PROBE}
    errors = {s: {lvl: r.get('error') for lvl, r in rr.items() if not r.get('ok')} for s, rr in results.items()}
    return {'ok': True, 'case': name, 'meshes': meshes, 'results': results, 'comparison': cmp, 'exact': exact,
            'skipped': skipped, 'errors': {s: e for s, e in errors.items() if e}}


def run_validation(out_dir, cases=None, engines=('skfem', 'dolfinx-p1', 'dolfinx-p2', 'getdp')):
    """Every case (default all), plus the W2 identity: the Frohlich case at low_current_factor x its current equals
    the linear iron case (same mu_ri) per engine. Writes cross-solver-report.json -> the report."""
    os.makedirs(out_dir, exist_ok=True)
    names = list(cases or CASES)
    out = {'ok': True, 'cases': {}, 'skipped': {}, 'errors': {}}
    for name in names:
        o = run_case(name, os.path.join(out_dir, name), engines=engines)
        out['cases'][name] = {k: o[k] for k in ('meshes', 'comparison', 'exact', 'skipped', 'errors')}
        out['cases'][name]['fine'] = {s: {k: v for k, v in rr['fine'].items() if k != 'probe_z'}
                                      for s, rr in o['results'].items() if (rr.get('fine') or {}).get('ok')}
        out['skipped'].update(o['skipped'])
        if o['errors']:
            out['errors'][name] = o['errors']
    if 'iron-frohlich' in names and 'iron-plunger' in names:
        c = CASES['iron-frohlich']
        low = run_case('iron-frohlich', os.path.join(out_dir, 'iron-frohlich-low'), engines=engines,
                       current=c['current'] * c['low_current_factor'])
        ident = {}
        for s, rr in low['results'].items():
            lin = out['cases']['iron-plunger']['fine'].get(s)
            if lin and (rr.get('fine') or {}).get('ok'):
                ident[s] = _rel(rr['fine']['lambda_Wb_per_A'], lin['lambda_Wb_per_A'])
        out['lowCurrentEqualsLinear'] = {'relDiffLambda': ident, 'pass': bool(ident) and max(ident.values()) < 1e-6,
                                         'current_A': c['current'] * c['low_current_factor']}
    out['pass'] = all(v['comparison']['pass'] for v in out['cases'].values()) and \
        out.get('lowCurrentEqualsLinear', {}).get('pass', True) and not out['errors']
    out['engines'] = {'requested': list(engines), 'skipped': out['skipped']}
    out['method'] = __doc__.split('Quantities compared')[0].strip().split('\n', 2)[-1]
    with open(os.path.join(out_dir, 'cross-solver-report.json'), 'w') as f:
        json.dump(out, f, indent=1, default=str)
    return out


def cross_solver_analysis(manager, out_dir='', cases='', engines=''):
    """AnalysisDefinition entry point (msci-cross-solver-axisym)."""
    from materialsScience.field_results import results_dir
    return run_validation(out_dir or os.path.join(results_dir(), 'cross-solver-axisym'),
                          cases=[c.strip() for c in cases.split(',') if c.strip()] or None,
                          engines=tuple(e.strip() for e in engines.split(',') if e.strip()) or
                          ('skfem', 'dolfinx-p1', 'dolfinx-p2', 'getdp'))
