"""
@module mech.mech_mjcf_scene_selftest

mj-3: the MuJoCo scene builder (mech.custom.mjcf_scene) on a hand-made geometry whose every number is closed form: a
U-channel 20 x 20 x 40 mm with a 10 x 10 mm groove (volume (20 x 20 - 10 x 10) x 40 = 12000 mm^3, area 100 x 40 +
2 x 300 = 4600 mm^2) and an 8 mm cube (volume 512 mm^3, area 384 mm^2, matrix of inertia s^5 / 6 = 5461.333 mm^5 on
the diagonal). The meshes are written here with outward normals, as the FreeCAD worker writes them.

When mujoco is importable (a scratch container or the worker image) the built scene is also RUN: the cube dropped into
the groove must rest on its floor, centre at 10 + 4 = 14 mm (mj-0's groove gate, now through the builder); the convex
hull would give 24 mm. Without mujoco that part is reported NOT RUN.

  PYTHONPATH=.:modules python3 -m mech.mech_mjcf_scene_selftest
"""
import math
import os
import struct
import sys
import tempfile

import numpy as np

from mech.custom import mjcf_scene as ms

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


def write_stl(path, tris):
    with open(path, 'wb') as f:
        f.write(b'\0' * 80 + struct.pack('<I', len(tris)))
        for t in tris:
            f.write(struct.pack('<3f', 0, 0, 0) + b''.join(struct.pack('<3f', *v) for v in t) + b'\0\0')


def channel(L=40.0):
    P = [(-10, 0), (10, 0), (10, 20), (5, 20), (5, 10), (-5, 10), (-5, 20), (-10, 20)]
    tris, y0, y1 = [], -L / 2, L / 2
    for i in range(len(P)):
        a, b = P[i], P[(i + 1) % len(P)]
        A0, B0, A1, B1 = (a[0], y0, a[1]), (b[0], y0, b[1]), (a[0], y1, a[1]), (b[0], y1, b[1])
        tris += [(A0, B1, B0), (A0, A1, B1)]
    for (x0, z0), (x1, z1) in (((-10, 0), (10, 10)), ((-10, 10), (-5, 20)), ((5, 10), (10, 20))):
        for y, flip in ((y0, False), (y1, True)):
            q = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
            t1, t2 = (q[0], q[2], q[1]), (q[0], q[3], q[2])
            if not flip:
                t1, t2 = t1[::-1], t2[::-1]
            tris += [t1, t2]
    return tris


def cube(s=8.0):
    h = s / 2
    c = [(x, y, z) for x in (-h, h) for y in (-h, h) for z in (-h, h)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return [t for a, b, cc, d in faces for t in ((c[a], c[b], c[cc]), (c[a], c[cc], c[d]))]


tmp = tempfile.mkdtemp()
write_stl(os.path.join(tmp, 'chan.stl'), channel())
write_stl(os.path.join(tmp, 'cube.stl'), cube())
write_stl(os.path.join(tmp, 'cube_inside_out.stl'), [t[::-1] for t in cube()])
TESS = dict(linear_mm=0.05, angular_rad=0.26, by='hand-made (exact planar faces)')
RHO = 1240e-9 * 1000          # 1240 kg/m^3 in g/mm^3
Iu = 8.0 ** 5 / 6.0


def geometry(cube_stl='cube.stl', cube_volume=512.0):
    return dict(ok=True, assembly='hand-groove', revision='r0', gaps=[], variants=dict(
        chan=dict(stl=os.path.join(tmp, 'chan.stl'), volume_mm3=12000.0, area_mm2=4600.0, tessellation=TESS,
                  com_mm=[0, 0, 7.857], mass_g=None, inertia_unit_density_mm5=None, solids=1, how='hand',
                  density_basis='none (static)'),
        cube=dict(stl=os.path.join(tmp, cube_stl), volume_mm3=cube_volume, area_mm2=384.0, tessellation=TESS,
                  com_mm=[0, 0, 0], mass_g=512.0 * RHO, inertia_unit_density_mm5=np.diag([Iu] * 3).tolist(), solids=1,
                  how='hand', density_basis='PLA 1240 kg/m^3 (test input)')),
        bodies=dict(channel=dict(variant='chan', pos=[0, 0, 0], rot=np.eye(3).tolist()),
                    block=dict(variant='cube', pos=[0, 0, 40.0], rot=np.eye(3).tolist())))


MU = dict(mu=0.35, basis='test input (pla vs steel_carbon kinetic prior; PLA-on-PLA is not held)')

print('== the meshes are checked against their B-rep ==')
mc = ms.check_mesh(geometry()['variants']['chan'])
check('channel: positive signed volume %.6f mm^3 = (20 x 20 - 10 x 10) x 40 = 12000 within area x deflection = 4600 '
      'x 0.05 = 230 mm^3; %d triangles' % (mc['mesh_volume_mm3'], mc['triangles']),
      mc['ok'] and abs(mc['mesh_volume_mm3'] - 12000) < 1e-3 and mc['volume_tolerance_mm3'] == 230.0, str(mc))
r = ms.build_scene(geometry('cube_inside_out.stl'), free=['block'], friction=MU)
check('an inside-out mesh (signed volume -512 mm^3) is REFUSED by name: its SDF would be wrong',
      r['ok'] is False and r['knob'] == 'mesh' and 'inside out' in r['error'] and 'cube' in r['error'], str(r))
r = ms.build_scene(geometry(cube_volume=512.0 + 20.0), free=['block'], friction=MU)
check('a mesh whose volume differs from the B-rep by more than area x deflection (20 > 384 x 0.05 = 19.2 mm^3) is '
      'REFUSED', r['ok'] is False and r['knob'] == 'mesh' and 'differs' in r['error'], str(r))

print('\n== friction and mass are never defaults ==')
check('friction without a basis is refused; a floor without its own basis is refused',
      ms.build_scene(geometry(), free=['block'], friction=dict(mu=0.35))['knob'] == 'friction'
      and ms.build_scene(geometry(), free=['block'], friction=MU, floor=dict(mu=0.5))['knob'] == 'floor')
check('a free body with no B-rep mass is refused (the channel has no density here)',
      ms.build_scene(geometry(), free=['channel'], friction=MU)['knob'] == 'mass')

print('\n== the scene ==')
sc = ms.build_scene(geometry(), free=['block'], friction=MU)
b = sc.get('bodies', {}).get('block', {})
I_exp = Iu * RHO * 1e-9
check('the free cube: mass 512 x 1.24e-3 g = %.6f g; inertia s^5/6 x rho = %.6e kg m^2 on the diagonal (from the B-rep, '
      'never the mesh); its body has a free joint, the channel none' % (512 * RHO, I_exp),
      sc.get('ok') and math.isclose(b['mass_kg'], 512 * RHO / 1000, rel_tol=1e-12)
      and np.allclose(np.diag(b['inertia_kg_m2']), I_exp, rtol=1e-12)
      and sc['xml'].count('<freejoint/>') == 1 and sc['bodies']['channel']['free'] is False, str(sc.get('error')))
check('the meshes are the exported files themselves, scaled mm -> m in the MJCF (never rewritten), every part an SDF '
      'of its own mesh, friction %.2f stated with its basis' % MU['mu'],
      sc['assets'] == {'chan.stl': os.path.join(tmp, 'chan.stl'), 'cube.stl': os.path.join(tmp, 'cube.stl')}
      and sc['xml'].count('scale="0.001 0.001 0.001"') == 2 and sc['xml'].count('type="sdf"') == 2
      and sc['knobs']['friction']['basis'] == MU['basis'])
q = ms.quat([[0, -1, 0], [1, 0, 0], [0, 0, 1]])
check('a placement rotation of 90 deg about z becomes the quaternion (cos 45, 0, 0, sin 45)',
      np.allclose(q, [math.cos(math.pi / 4), 0, 0, math.sin(math.pi / 4)], atol=1e-12), str(q))


def _q2R(q):
    w, x, y, z = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


import itertools
_axis = [np.array(P) * np.array(S) for P in itertools.permutations(np.eye(3)) for S in itertools.product((1, -1), repeat=3)]
_rots = [R for R in _axis if np.linalg.det(R) > 0]
_rng = np.random.default_rng(20261222)
for _ in range(200):
    Q, _r = np.linalg.qr(_rng.normal(size=(3, 3)))
    _rots.append(Q * np.sign(np.linalg.det(Q)))
_err = max(np.abs(_q2R(ms.quat(R)) - R).max() for R in _rots)
check('every one of the 24 right-angle orientations (the half turns too, w = 0) and 200 random rotations come back '
      'from their quaternion: worst error %.1e (mj-4: the copysign form turned half-turned parts the wrong way)' % _err,
      len([R for R in _axis if np.linalg.det(R) > 0]) == 24 and _err < 1e-9)

print('\n== the MJCF is rendered from a jinja-script template (mj-11) ==')
import xml.etree.ElementTree as ET
_src = open(os.path.join(ms.TEMPLATES, ms.TEMPLATE)).read()
check('the working file assembly_scene.xml is valid XML as it stands (an empty MuJoCo world), and the scene names it '
      'with its sha256', ET.fromstring(_src).tag == 'mujoco' and sc['template']['name'] == ms.TEMPLATE
      and len(sc['template']['sha256']) == 64)
_x = ET.fromstring(sc['xml'])
check('the rendered scene holds the context: two bodies, the cube free with its inertial, the meshes and option from '
      'the context values', [b.get('name') for b in _x.iter('body')] == ['block', 'channel']
      and _x.find('.//body[@name="block"]/inertial') is not None and _x.find('option').get('timestep') == '0.0005'
      and sorted(m.get('file') for m in _x.iter('mesh')) == ['chan.stl', 'cube.stl'])
_bad = ms.render_template(ms.TEMPLATE, {k: v for k, v in sc['context'].items() if k != 'bodies'})
check('a context missing a key the template needs is refused by name (StrictUndefined), never rendered empty',
      not _bad['ok'] and 'bodies' in _bad['error'])
_dir = tempfile.mkdtemp()
with open(os.path.join(_dir, 'pendulum.xml'), 'w') as _f:
    _f.write('<mujoco model="pend">\n  <worldbody>\n    <!-- jinja-start -->\n    <!-- # {% for L in lengths %} -->\n'
             '    <!-- # <body name="p{{ loop.index }}" pos="0 0 {{ L }}"/> -->\n    <!-- # {% endfor %} -->\n'
             '    <!-- jinja-end -->\n  </worldbody>\n</mujoco>\n')
_p = ms.render_template('pendulum.xml', dict(lengths=['0.1', '0.2', '0.3']), templates_dir=_dir)
check('a template written after the code is loaded at call time from any folder (a new world kind is a new file)',
      _p['ok'] and [b.get('pos') for b in ET.fromstring(_p['xml']).iter('body')] == ['0 0 0.1', '0 0 0.2', '0 0 0.3'])

print('\n== run (when mujoco is present) ==')
try:
    import mujoco
except ImportError:
    mujoco = None
if mujoco is None:
    print('NOT RUN: the groove through the builder (mujoco is not installed here; the worker image or a scratch '
          'container runs it)')
else:
    assets = {k: open(p, 'rb').read() for k, p in sc['assets'].items()}
    m = mujoco.MjModel.from_xml_string(sc['xml'], assets)
    d = mujoco.MjData(m)
    while d.time < 1.0:
        mujoco.mj_step(m, d)
    z = float(d.xpos[m.body('block').id][2]) * 1000
    check('mujoco %s: the cube dropped into the groove rests on its floor, centre %.3f mm (10 + 4 = 14 mm, within '
          '0.5 mm; the convex hull would give 24 mm)' % (mujoco.__version__, z), abs(z - 14.0) <= 0.5)
    check('the compiled model carries the B-rep mass and inertia: body mass %.9g kg, inertia %s' % (
        float(m.body_mass[m.body('block').id]), list(m.body_inertia[m.body('block').id])),
        math.isclose(float(m.body_mass[m.body('block').id]), 512 * RHO / 1000, rel_tol=1e-9)
        and np.allclose(m.body_inertia[m.body('block').id], I_exp, rtol=1e-6))

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if __name__ == '__main__':            # imported by mech_step_settle_selftest for its meshes: that one exits
    sys.exit(0 if all(_results) else 1)
