"""Solid elasticity against answers known by hand: a pulled bar (exact), a cantilever (Timoshenko), a twisted round bar, a file meshed by gmsh. Run: python3 materialsScience/selftest_fem_solid_elasticity.py"""
import math
import os
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from materialsScience.engines import fem_solid_elasticity as F  # noqa: E402

_r = []


def check(says, ok, got=''):
    _r.append(bool(ok))
    print(('PASS' if ok else 'FAIL') + ': ' + says + ('' if ok else '  [%s]' % (got,)))


cap = F.capability()
if not cap['ok']:
    print('SKIP: %s not installed' % cap['missing'])
    sys.exit(0)
from skfem import MeshTet  # noqa: E402

E, nu, L, b, h = 70e9, 0.33, 0.1, 0.01, 0.012
bar = MeshTet.init_tensor(np.linspace(0, L, 13), np.linspace(0, b, 3), np.linspace(0, h, 3))
end = lambda x: np.isclose(x[0], L)  # noqa: E731
root = lambda x: np.isclose(x[0], 0)  # noqa: E731
r = F.solve(bar, E, 0.0, [root], [(end, (1200.0, 0, 0))])
x, u = r['moved'](end)
check('a pulled bar without cross strain: stress F / A and stretch F L / E A, exact', abs(r['mises'].min() / 1e7 - 1) < 1e-8 and abs(r['mises_most'] / 1e7 - 1) < 1e-8 and np.allclose(u[:, 0], 1e7 / E * L, rtol=1e-8), (r['mises'].min(), r['mises_most']))
check('what holds it pushes back as much as pulls', np.allclose(r['reaction'], (-1200, 0, 0), atol=1e-5) and np.allclose(r['applied'], (1200, 0, 0), atol=1e-6), r['reaction'])
r0 = F.solve(bar, E, 0.0, [root], [(end, (0, 0, -50.0))])
r = F.solve(bar, E, nu, [root], [(end, (0, 0, -50.0))])
x, u = r['moved'](end)
I, G = b * h ** 3 / 12, E / 2 / (1 + nu)
want = 50 * L ** 3 / 3 / E / I + 50 * L / (5 / 6 * E / 2 * b * h)
sunk = -r0['moved'](end)[1][:, 2].mean()
check('a cantilever without cross strain sinks by bending and shear (Timoshenko): %.4f mm' % (want * 1e3), abs(sunk / want - 1) < .005, sunk)
check('with cross strain its clamped root makes it up to 3 % stiffer, not softer', .97 < -u[:, 2].mean() / sunk < 1.0, -u[:, 2].mean() / sunk)
m = (r['at'][0] > .4 * L) & (r['at'][0] < .6 * L)
z = r['at'][2][m] - h / 2
check('its stress half way is M z / I', np.abs(r['principal'][m] - 0).max() < 1.06 * 50 * .6 * L * h / 2 / I and np.corrcoef(r['mises'][m], np.abs(z) * (L - r['at'][0][m]))[0, 1] > .99)
c, d, t, left = F.rigid_motion(x, u)
check('the turn of its end is F L2 / 2 E I', abs(abs(t[1]) / (50 * L ** 2 / 2 / E / I) - 1) < .02, t)
with tempfile.TemporaryDirectory() as tmp:
    import gmsh
    gmsh.initialize(interruptible=False)
    gmsh.option.setNumber('General.Terminal', 0)
    gmsh.model.occ.addCylinder(0, 0, 0, 0, 0, 60, 6)
    gmsh.model.occ.synchronize()
    f = os.path.join(tmp, 'rod.step')
    gmsh.write(f)
    gmsh.finalize()
    mesh, vol = F.mesh_file(f, 3.5e-3, curved=24)
    check('a STEP file in mm becomes a mesh in metres of the same volume', abs(vol / (math.pi * .006 ** 2 * .06) - 1) < 1e-6 and abs(mesh.params().shape[0] / mesh.nelements - 1) < 1e-9 and abs(sum(F.solve(mesh, E, nu, [lambda x: np.isclose(x[2], 0)], [(lambda x: np.isclose(x[2], .06), (0, 0, 1.0))])['weight'].ravel()) / vol - 1) < .02, vol)
    J = math.pi * .006 ** 4 / 2
    q = F.solve(mesh, E, nu, [lambda x: np.isclose(x[2], 0)], [(lambda x: np.isclose(x[2], .06), lambda x: (-5.0 * x[1] / J, 5.0 * x[0] / J, 0 * x[0]))])
    x, u = q['moved'](lambda x: np.isclose(x[2], .06))
    turn = F.rigid_motion(x, u)[2][2]
    check('a round bar under 5 N m turns by T L / G J', abs(turn / (5 * .06 / G / J) - 1) < .03, turn * G * J / .3)
bad = 0
for fixed, loads in (([], [(end, (1, 0, 0))]), ([root], [(lambda x: x[0] > 9, (1, 0, 0))])):
    try:
        F.solve(bar, E, nu, fixed, loads)
    except ValueError:
        bad += 1
check('nothing held, or a load on no face, is refused', bad == 2)
print('\n%d/%d checks passed' % (sum(_r), len(_r)))
sys.exit(0 if all(_r) else 1)
