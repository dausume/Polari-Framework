"""
mj-12 selftest: a multibody recording as a Blender job (mech.custom.animation.multibody_job). Pure (no Blender).

  PYTHONPATH=modules:. python3 -m mech.mech_multibody_job_selftest
"""
import json
import struct
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

from mech.custom.animation import multibody_job as mj
from mech.custom.animation import plan as pl

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


tmp = Path(tempfile.mkdtemp())
(tmp / 'plate.stl').write_text('solid p\nfacet normal 0 0 1\nouter loop\nvertex 0 0 0\nvertex 10 0 0\nvertex 0 10 0\n'
                               'endloop\nendfacet\nendsolid p\n')
tri = struct.pack('<12fH', 0, 0, 1, 0, 0, 0, 5, 0, 0, 0, 5, 0, 0)
(tmp / 'peg.stl').write_bytes(b'MESH-' + b' ' * 75 + struct.pack('<I', 1) + tri)
WORLD = {'template': 'modules/mech/templates/mujoco/assembly_scene.xml', 'assets': {
    'plate.stl': str(tmp / 'plate.stl'), 'peg.stl': str(tmp / 'peg.stl')},
    'context': {'meshes': [{'name': 'm-plate', 'file': 'plate.stl', 'scale': '0.001 0.001 0.001'},
                           {'name': 'm-peg', 'file': 'peg.stl', 'scale': '0.001 0.001 0.001'}],
                'bodies': [{'name': 'plate', 'geom': {'mesh': 'm-plate'}}, {'name': 'peg', 'geom': {'mesh': 'm-peg'}}]}}
REC = {'format': 'multibody-recording/1', 'fps': 20.0, 'bodies': ['plate', 'peg'],
       'frames': [[k * 0.05, [0.0, 0.0, 0.1 - 0.001 * k, 1.0, 0.0, 0.0, 0.0],
                   [0.2, 0.3, 0.5, 1.0, 0.0, 0.0, 0.0]] for k in range(5)]}
cam = lambda **k: SimpleNamespace(**dict(dict(x_m=0.7, y_m=-0.7, z_m=0.5, target_x_m=0.0, target_y_m=0.0,
                                              target_z_m=0.15, lens_mm=50.0), **k))
CAMS = {'wide': cam(), 'close': cam(x_m=0.2, y_m=-0.2, z_m=0.2)}
SCHED = [{'t0_s': 0.0, 't1_s': 0.1, 'camera': 'wide'}, {'t0_s': 0.1, 't1_s': 1.0, 'camera': 'close'}]

r = mj.spec(REC, WORLD, CAMS, SCHED)
sp = r.get('spec') or {}
check('a job in the assembly-render-job/1 format: one frame per recorded frame, at the recording\'s fps, z-up',
      r['ok'] and sp['schema'] == 'assembly-render-job/1' and sp['n_frames'] == 5 and len(sp['frames']) == 5
      and sp['fps'] == 20.0 and sp['up'] == [0, 0, 1], extra=str(r.get('error')))
check('cameras switched while stepping: wide for t < 0.1 s, close from t = 0.1 s (frames 0-1 / 2-4), in mm',
      sp['meta']['cameras'] == ['wide', 'wide', 'close', 'close', 'close']
      and sp['frames'][0]['c'] == [[700.0, -700.0, 500.0], [0.0, 0.0, 150.0]]
      and sp['frames'][2]['c'][0] == [200.0, -200.0, 200.0])
check('stills at the first and last frame and at each camera switch', sp['stills'] == [0, 2, 4])
f3 = sp['frames'][3]['s'][0]
check('body poses in mm with their quaternion: the plate at z = 97 mm in frame 3',
      f3[:2] == [0, 1] and abs(f3[4] - 97.0) < 1e-6 and f3[5:9] == [1.0, 0.0, 0.0, 0.0], extra=str(f3))
check('an ASCII STL is stored binary (the loader reads binary only); a binary one is stored as it is',
      all(len(b) == 84 + 50 * struct.unpack('<I', b[80:84])[0] for b in r['mesh_bytes'].values())
      and (tmp / 'peg.stl').read_bytes() in r['mesh_bytes'].values())
store = tmp / 'store'
h = mj.write(r, store)
check('written content-addressed: store/jobs/<sha256 of the canonical spec>/job.json + store/meshes/<sha>.stl',
      h == r['job_sha256'] and (store / 'jobs' / h / 'job.json').read_bytes() == pl.canon(sp).encode()
      and all((store / 'meshes' / (s + '.stl')).exists() for s in sp['meshes'].values()))
check('the same recording, world and schedule give the same job id',
      mj.spec(REC, WORLD, CAMS, SCHED)['job_sha256'] == h)
check('cameras with different lenses in one schedule are refused (one job, one lens)',
      not mj.spec(REC, WORLD, dict(CAMS, close=cam(lens_mm=35.0)), SCHED)['ok'])
g = mj.spec(REC, WORLD, CAMS, SCHED[:1])
check('a frame no scheduled camera covers is refused, naming its time', not g['ok'] and '0.1' in g['error'])
check('no schedule is refused (an offline render needs a camera for every frame)',
      mj.spec(REC, WORLD, CAMS, [])['suggestion']['knob'] == 'RenderSession.camera_schedule_json')
check('a body without a mesh in the world\'s assets is refused',
      not mj.spec(REC, dict(WORLD, assets={'plate.stl': WORLD['assets']['plate.stl']}), CAMS, SCHED)['ok'])

NS = SimpleNamespace
M = NS(objectTables={
    'RenderSession': {'s': NS(name='s', model_ref='w', fps=20, width=1280, height=720, source_sha256='',
                              camera_schedule_json=json.dumps(SCHED))},
    'RenderCamera': {k: NS(name=k, session_ref='s', enabled=True, **vars(v)) for k, v in CAMS.items()},
    'MultibodyModelDefinition': {'w': NS(name='w', world_json=json.dumps(WORLD),
                                         last_result_json=json.dumps({'ok': True, 'recording': REC}))}})
fs = mj.from_session(M, 's')
check('a RenderSession bound to the run (model_ref, its cameras, its schedule) gives the same frames and cameras',
      fs['ok'] and fs['spec']['frames'] == sp['frames'] and fs['spec']['meta']['session'] == 's', extra=str(fs.get('error')))
M.objectTables['RenderSession']['s'].fps = 30
check('a session whose fps differs from the recording\'s is refused, naming run.record_fps',
      mj.from_session(M, 's').get('suggestion', {}).get('knob') == 'run.record_fps')

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
