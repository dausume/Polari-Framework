"""
@module materialsScience.engines.fem_solid_elasticity

STRESS AND DEFLECTION OF A SOLID PART, any shape: linear elasticity in three dimensions on tetrahedra with quadratic displacements (scikit-fem), meshed from a STEP or BREP file by gmsh. Fills the gap beside the 2-D and axisymmetric engines here.

  mesh_file(path, size_m, fine=...)        the solid cut into tetrahedra, metres
  solve(mesh, E, nu, fixed, loads)         fixed: [where]; loads: [(where, force vector N)] spread evenly over those faces; where: a function of the face middles x (3 x n) -> yes or no
  rigid_motion(x, u)                       the shift and turn a set of points makes, by least squares: how a flange moves as a whole
  convergence(make, sizes, ...)            the same case on finer meshes: a stress at a sharp corner or at a clamped edge grows without end and is told as not settled

Small displacements, one elastic stiffness in all directions, parts glued where they were joined in the file. A printed part is weaker and softer across its layers: give it the lower values. NOT here: contact, screws let go, yielding, creep, fatigue.
SI: m, N, Pa.
"""
import importlib.util

import numpy as np


def capability():
    miss = [m for m in ('skfem', 'scipy', 'gmsh') if importlib.util.find_spec(m) is None]
    return dict(ok=not miss, missing=miss, engine='scikit-fem, quadratic tetrahedra', mesher='gmsh')


def mesh_file(path, size_m, fine=(), unit=1e-3, curved=12):
    """path: STEP or BREP in mm (unit). size_m: edge of a tetrahedron. fine: [((x, y, z), radius, size)] in metres, smaller ones near a place. curved: elements round a full circle"""
    import gmsh
    from skfem import MeshTet
    gmsh.initialize(interruptible=False)
    try:
        gmsh.option.setNumber('General.Terminal', 0)
        gmsh.model.occ.importShapes(str(path))
        gmsh.model.occ.synchronize()
        if len(gmsh.model.getEntities(3)) != 1:
            raise ValueError('%s holds %d solids, one is asked' % (path, len(gmsh.model.getEntities(3))))
        gmsh.option.setNumber('Mesh.MeshSizeMax', size_m / unit)
        gmsh.option.setNumber('Mesh.MeshSizeMin', size_m / unit / 8)
        gmsh.option.setNumber('Mesh.MeshSizeFromCurvature', curved)
        gmsh.option.setNumber('Mesh.Algorithm3D', 10)
        balls = []
        for (c, r, s) in fine:
            f = gmsh.model.mesh.field.add('Ball')
            for n, v in zip(('XCenter', 'YCenter', 'ZCenter', 'Radius', 'VIn', 'VOut'), [q / unit for q in c] + [r / unit, s / unit, size_m / unit]):
                gmsh.model.mesh.field.setNumber(f, n, v)
            balls.append(f)
        if balls:
            m = gmsh.model.mesh.field.add('Min')
            gmsh.model.mesh.field.setNumbers(m, 'FieldsList', balls)
            gmsh.model.mesh.field.setAsBackgroundMesh(m)
        gmsh.model.mesh.generate(3)
        tags, xyz, _ = gmsh.model.mesh.getNodes()
        kinds, _, nodes = gmsh.model.mesh.getElements(3)
        t = nodes[list(kinds).index(4)].reshape(-1, 4)
        vol = gmsh.model.occ.getMass(3, gmsh.model.getEntities(3)[0][1]) * unit ** 3
    finally:
        gmsh.finalize()
    at = np.zeros(int(tags.max()) + 1, int)
    at[tags.astype(int)] = np.arange(len(tags))
    t = at[t.astype(int)]
    used, t = np.unique(t, return_inverse=True)
    mesh = MeshTet((xyz.reshape(-1, 3)[used] * unit).T, t.reshape(-1, 4).T)
    return mesh, vol


def solve(mesh, E, nu, fixed, loads, held_dirs=(0, 1, 2)):
    """-> dict(u_at(points on facets), stress, ...): see the keys. Loads act on facets, evenly over their area"""
    from scipy.sparse.linalg import splu
    from skfem import Basis, BilinearForm, ElementTetP2, ElementVector, FacetBasis, Functional, LinearForm, asm
    from skfem.helpers import ddot, eye, sym_grad, trace
    lam, mu = E * nu / (1 + nu) / (1 - 2 * nu), E / 2 / (1 + nu)
    e = ElementVector(ElementTetP2())
    B = Basis(mesh, e, intorder=2)
    K = asm(BilinearForm(lambda u, v, w: lam * trace(sym_grad(u)) * trace(sym_grad(v)) + 2 * mu * ddot(sym_grad(u), sym_grad(v))), B)
    edge = mesh.boundary_facets()
    mid = mesh.p[:, mesh.facets[:, edge]].mean(1)
    pick = lambda where: edge[np.asarray(where(mid), bool)]  # noqa: E731
    f, areas = np.zeros(K.shape[0]), []
    one = Functional(lambda w: 1.0 + 0 * w.x[0])
    for where, F in loads:
        fb = FacetBasis(mesh, e, facets=pick(where))
        if not len(pick(where)):
            raise ValueError('a load acts on no face')
        A = one.assemble(fb)
        areas.append(float(A))
        if callable(F):                                                             # a pressure field: traction vector as a function of x
            f += asm(LinearForm(lambda v, w: sum(c * v[i] for i, c in enumerate(F(w.x)))), fb)
        else:
            f += asm(LinearForm(lambda v, w: sum(F[i] / A * v[i] for i in range(3))), fb)
    hold = np.unique(np.concatenate([pick(w) for w in fixed])) if fixed else np.array([], int)
    if not len(hold):
        raise ValueError('nothing is held')
    d = B.get_dofs(hold)
    D = np.unique(np.concatenate([d.all('u^%d' % (i + 1)) for i in held_dirs]))
    free = np.setdiff1d(np.arange(K.shape[0]), D)
    u = np.zeros(K.shape[0])
    Kf = K.tocsc()[free][:, free]
    u[free] = splu(Kf, permc_spec='MMD_AT_PLUS_A', diag_pivot_thresh=0.0, options=dict(SymmetricMode=True)).solve(f[free])
    back = K @ u - f
    g = sym_grad(B.interpolate(u))
    s = lam * eye(trace(g), 3) + 2 * mu * g
    dev = s - eye(trace(s) / 3, 3)
    vm = np.sqrt(1.5 * ddot(dev, dev))
    S = np.moveaxis(np.array(s), (0, 1), (2, 3))
    first = np.linalg.eigvalsh(S)[..., -1]
    X = np.array(B.global_coordinates())
    w = np.array(B.dx)

    def moved(where):
        """(points, displacements) of the mesh corners on the faces picked"""
        n = np.unique(mesh.facets[:, pick(where)])
        return mesh.p[:, n].T, u[B.nodal_dofs[:, n]].T
    i, j = np.unravel_index(int(vm.argmax()), vm.shape)
    return dict(u=u, moved=moved, mises=vm, principal=first, at=X, weight=w, mises_most=float(vm.max()), mises_at=X[:, i, j], principal_most=float(first.max()), energy=float(f @ u) / 2, dofs=K.shape[0], elements=mesh.nelements, reaction=np.array([back[d.all('u^%d' % (i + 1))].sum() for i in range(3)]), applied=np.array([f[B.nodal_dofs[i]].sum() + f[B.edge_dofs[i]].sum() for i in range(3)]), load_areas=areas)


def beyond(r, share=0.999):
    """the von Mises stress that `share` of the part's volume stays under: says more than the single highest point, which sits in a corner"""
    o = np.argsort(r['mises'].ravel())
    c = np.cumsum(r['weight'].ravel()[o])
    return float(r['mises'].ravel()[o][np.searchsorted(c, share * c[-1])])


def rigid_motion(x, u):
    """-> (middle, shift there, turn vector in rad, what is left over at most)"""
    c = x.mean(0)
    A = np.zeros((3 * len(x), 6))
    for i, (a, b, d) in enumerate(x - c):
        A[3 * i:3 * i + 3] = [[1, 0, 0, 0, d, -b], [0, 1, 0, -d, 0, a], [0, 0, 1, b, -a, 0]]
    q, *_ = np.linalg.lstsq(A, u.ravel(), rcond=None)
    return c, q[:3], q[3:], float(np.abs(A @ q - u.ravel()).max())


def convergence(make, sizes, run):
    """make(size) -> mesh, run(mesh) -> dict(name: number); -> per name the values and whether the last two differ by less than 5 %"""
    rows = [dict(run(make(s)), size_m=s) for s in sizes]
    return {n: dict(values=[r[n] for r in rows], settled=abs(rows[-1][n] - rows[-2][n]) < 0.05 * abs(rows[-1][n])) for n in rows[0] if n != 'size_m'}
