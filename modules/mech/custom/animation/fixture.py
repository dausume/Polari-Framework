"""
@module mech.custom.animation.fixture

A small assembly-motion/1 script with generated STLs, for building and testing without the step engine:
  base plate (never moved), post (linear insertion), flap (rotate 90 deg about a hinge line, provisional),
  sub-assembly 'bracket' (pin inserted into a block at a staging spot, then carried in as one piece),
  screw (5 turns at pitch 0.8 = 4.0 mm advance), screw-2 (same variant, FAILED step: blocked by a failing check).
All numbers are fixture values, not physics results.
"""
import json
import math
from pathlib import Path

from mech.custom.animation import meshes

I3 = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]


def rz(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]]


def P(pos, rot=I3):
    return dict(pos=[float(x) for x in pos], rot=rot)


def build_fixture(folder):
    f = Path(folder)
    f.mkdir(parents=True, exist_ok=True)
    meshes.write_stl(f / 'base.stl', meshes.box(120, 80, 6))
    meshes.write_stl(f / 'post.stl', meshes.box(10, 10, 40))
    meshes.write_stl(f / 'flap.stl', meshes.box(40, 4, 30))
    meshes.write_stl(f / 'screw.stl', meshes.cylinder(2.0, 6.0, 20, z0=0.0))
    meshes.write_stl(f / 'block.stl', meshes.box(30, 12, 20))
    meshes.write_stl(f / 'pin.stl', meshes.cylinder(3.0, 26.0, 20, z0=-13.0))
    S = [100.0, 40.0, 0.0]                                    # bracket staging offset
    blk_f, pin_f = [0.0, 30.0, 13.0], [0.0, 30.0, 19.0]
    blk_s, pin_s = [a + b for a, b in zip(blk_f, S)], [a + b for a, b in zip(pin_f, S)]
    hinge = [10.0, 20.0]
    flap_f = [30.0, 20.0, 18.0]
    r = rz(-90)
    v = [flap_f[0] - hinge[0], flap_f[1] - hinge[1]]
    flap_s = [hinge[0] + r[0][0] * v[0] + r[0][1] * v[1], hinge[1] + r[1][0] * v[0] + r[1][1] * v[1], 18.0]
    body = lambda i, var, mesh, mat, role, pos, mass: dict(id=i, variant=var, mesh=mesh, brep=mesh.replace('.stl', '.step'),
                                                         material=mat, role=role, final_pose=P(pos), mass_g=mass, com_mm=pos)
    bodies = [body('base', 'plate-120x80', 'base.stl', 'wood-pe-composite', 'structure', [0, 0, 0], 61.4),
              body('post', 'post-10x40', 'post.stl', 'petg', 'structure', [-30, 0, 23], 5.1),
              body('flap', 'flap-40x30', 'flap.stl', 'petg', 'panel', flap_f, 4.6),
              body('block', 'block-30x20', 'block.stl', 'petg', 'structure', blk_f, 9.0),
              body('pin', 'pin-d6', 'pin.stl', 'stainless-304', 'fastener', pin_f, 5.8),
              body('screw', 'M4x6', 'screw.stl', 'stainless-304', 'fastener', [0, -25, -2.5], 0.6),
              body('screw-2', 'M4x6', 'screw.stl', 'stainless-304', 'fastener', [40, -25, -2.5], 0.6)]
    ok = lambda name, v, lim, unit: dict(name=name, verdict='pass', value=v, limit=lim, unit=unit, note='')
    steps = [
        dict(id='s-post', seq=1, title='Insert the post', text='Push the post straight down into the socket in the plate.',
             moved=['post'], tool='hand', duration_hint_s=2.0,
             motions=[dict(body='post', kind='linear', start_pose=P([-30, 0, 63]), end_pose=P([-30, 0, 23]), axis=[0, 0, -1], distance_mm=40.0)],
             proof=dict(level='L2 contact', grade='valid', checks=[ok('clearance', 0.15, 0.1, 'mm'), dict(ok('insertion force', 18.5, 40, 'N'), inputs=[
                 dict(property='friction coefficient', materials=['petg', 'wood-pe-composite'], condition='dry', level='prior', source='fixture'),
                 dict(property='youngsModulus', material='petg', condition='', level='cited', source='fixture')])]),
             physics=dict(insertion_force_n=[12.0, 18.5], torque_nm=None, clamp_n=None, turns=None, stable_after=True, support_margin_mm=4.0), gaps=[]),
        dict(id='s-pin', seq=2, title='Press the pin into the block', text='Press the steel pin into the bore of the block.',
             moved=['pin'], tool='hand', subassembly='bracket', duration_hint_s=1.5,
             motions=[dict(body='pin', kind='linear', start_pose=P([pin_s[0], pin_s[1], pin_s[2] + 30]), end_pose=P(pin_s), axis=[0, 0, -1], distance_mm=30.0)],
             proof=dict(level='L2 contact', grade='valid', checks=[ok('interference', 0.02, 0.05, 'mm')]),
             physics=dict(insertion_force_n=[60.0, 95.0], stable_after=True), gaps=[]),
        dict(id='s-flap', seq=3, title='Swing the flap closed', text='Turn the flap a quarter turn about its hinge until it is square.',
             moved=['flap'], tool='hand', duration_hint_s=2.0,
             motions=[dict(body='flap', kind='rotate', start_pose=P(flap_s, r), end_pose=P(flap_f), axis=[0, 0, 1], angle_deg=90.0)],
             proof=dict(level='L1 kinematic', grade='provisional', checks=[dict(name='swept volume clear', verdict='gap', value=None, limit=None, unit='', note='not yet checked on B-rep')]),
             physics=dict(torque_nm=0.05), gaps=['hinge friction not modelled']),
        dict(id='s-carry', seq=4, title='Set the bracket on the plate', text='Lift the finished bracket and set it on the plate.',
             moved=['block', 'pin'], moved_subassemblies=['bracket'], tool='hand', duration_hint_s=2.5,
             motions=[dict(body='block', kind='linear', start_pose=P(blk_s), end_pose=P(blk_f), distance_mm=round(math.hypot(*S), 3)),
                      dict(body='pin', kind='linear', start_pose=P(pin_s), end_pose=P(pin_f), distance_mm=round(math.hypot(*S), 3))],
             proof=dict(level='L2 contact', grade='valid', checks=[ok('seated', 0.0, 0.05, 'mm')]),
             physics=dict(stable_after=True, support_margin_mm=6.0), gaps=[]),
        dict(id='s-screw', seq=5, title='Drive the screw', text='Drive the M4x6 screw five turns into the plate.',
             moved=['screw'], tool='hex key 2.5', duration_hint_s=3.0,
             motions=[dict(body='screw', kind='screw', start_pose=P([0, -25, 1.5]), end_pose=P([0, -25, -2.5]), axis=[0, 0, -1], pitch_mm=0.8, turns=5)],
             proof=dict(level='L3 fastening', grade='valid', checks=[ok('thread engagement', 4.0, 3.0, 'mm'), ok('tightening torque', 0.9, 1.2, 'N·m')]),
             physics=dict(torque_nm=0.9, clamp_n=[310.0, 420.0], turns=5, stable_after=True), gaps=[]),
        dict(id='s-screw2', seq=6, title='Drive the second screw', text='Drive the second M4x6 screw into the plate.',
             moved=['screw-2'], tool='hex key 2.5', duration_hint_s=3.0,
             motions=[dict(body='screw-2', kind='screw', start_pose=P([40, -25, 1.5]), end_pose=P([40, -25, -2.5]), axis=[0, 0, -1], pitch_mm=0.8, turns=5)],
             proof=dict(level='L3 fastening', grade='invalid', checks=[dict(name='thread engagement', verdict='fail', value=1.2, limit=3.0, unit='mm', note='pilot hole too shallow')]),
             physics=dict(torque_nm=None, turns=1.5, stable_after=False), gaps=[]),
    ]
    script = dict(schema='assembly-motion/1', assembly='fixture-plate', revision='f1x7ure0000000000000000000000000', units='mm',
                  up=[0, 0, 1], down=[0, 0, -1], bodies=bodies, steps=steps,
                  subassemblies=[dict(id='bracket', title='bracket', members=['block', 'pin'], instances=[], mass_g=14.8, com_mm=blk_f)],
                  final=dict(mobility=0, grade='provisional',
                             load_checks=[dict(name='plate on table, 2 kg on post', verdict='pass', value=1.8, limit=1.0, unit='safety factor', note='')],
                             gaps=['screw-2 not seated (step 6 failed)']))
    (f / 'motion.json').write_text(json.dumps(script, indent=1))
    return f / 'motion.json'
