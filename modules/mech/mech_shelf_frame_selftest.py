"""
@module mech.mech_shelf_frame_selftest

cft-8b: the generated shelf unit solved as a 3-D frame standing on its floor (mech.custom.shelf_frame through
mech-assembly-reactions with stiffness_json, supports_json, joint_frames_json and rest_as_contact). The unit is the
three-way one with corner feet (asi-2), tiled and split for the CORE One as in mech_shelf_selftest. Every expected
number is statics that holds WHATEVER the stiffness (so it checks the model, not the stiffness values), with the
arithmetic in the label:

  floor      the four floor reactions sum to the whole weight (self weight + 10 kg on each of the 9 shelf beams)
  posts      a horizontal cut just above the bottom cubes crosses only the four posts, so the post compressions at
             their bottoms sum to the weight of everything above the cut: the whole, less the bottom level (the bodies
             placed below z = 100 mm, posts excepted) and its 3 x 10 kg
  feet       each foot is a free body: the cube pushes it down with (floor reaction - foot weight), compression,
             through the resting contact (rest_as_contact)
  sideways   the floor's horizontal reactions balance (no horizontal load)
  cft-8c     every fastened joint has a load (solved, or a proven lower bound from its redundant group); each bracket
             whose screws form a redundant group is a free body: the group's resultant on it + its other joints + its
             weight = 0

  PYTHONPATH=.:modules python3 -m mech.mech_shelf_frame_selftest
"""
import contextlib
import copy
import importlib
import io
import json
import os
import sys
import types

from polariNoCode.analysis_calls import call_analysis

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


def close(a, b, rel=1e-6, abs_=1e-9):
    return a is not None and b is not None and abs(a - b) <= max(abs_, rel * abs(b))


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


def manifest_seed_pairs(module):
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), module, 'polari-app.json')
    if not os.path.exists(path):
        return None
    ref = json.load(open(path)).get('seedPairs') or ''
    mod, _, attr = ref.partition(':')
    return list(getattr(importlib.import_module(mod), attr))


MACHINES = [manifest_seed_pairs(x) for x in ('voron', 'shopprofiles')]
if None in MACHINES:
    print('SKIP: the machine modules (voron, shopprofiles) are not present: the shelf is split and tiled for real '
          'machine rows')
    print('\n%d/%d checks passed' % (sum(_results), len(_results)))
    sys.exit(0)

with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom.material_core_selftest import M as CORE
from materialsScience.engines import frame_engine as fe  # noqa: E402
from mech.custom import extrusion_rows as ops  # noqa: E402
from mech.custom import shelf_frame as sf  # noqa: E402
from mech.custom.library_rows import _all, _g  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS  # noqa: E402
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402

m = types.SimpleNamespace(objectTables={}, idList=[])
for c, rows in CORE.objectTables.items():
    m.objectTables[c] = dict(rows)
for n, _c, rows in mech_seed_pairs():
    if n in ('AnalysisDefinition', 'SolutionDefinition', 'MechMaterialOption', 'MechPartFamily', 'DimensionSource'):
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
m.objectTables['MechPartVariant'] = {v['name']: types.SimpleNamespace(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
m.objectTables['MechFeature'] = {f['name']: types.SimpleNamespace(**copy.deepcopy(f)) for f in SEED_FEATURES}
with contextlib.redirect_stdout(io.StringIO()):
    for n, cls, rows in MACHINES[0] + MACHINES[1]:
        if n in ('ManufacturingCapability', 'ManufacturingLimit', 'AccessProfile', 'ToolAccess'):
            m.objectTables.setdefault(n, {}).update({r['name']: cls(**r) for r in rows})
    ops.extrusion_refresh(m)
T = m.objectTables
G0 = 9.80665
C1 = 'novalabs-prusa-core-one-fdm'
BASIS = 'ruling, Dustin 2026-11-28: 10 kg per beam'

print('== the frame engine gate ==')
check('the frame engine reproduces its 21 proofs (the numbers are gated on them)', fe.gate()['ok'])

print('\n== the three-way unit WITHOUT corner feet ==')
bare = quiet(call_analysis, m, 'mech-parametric-assembly', dict(generator='shelf-unit', corner='three-way',
                                                                tile_capability=C1, split_capability=C1))
r0 = sf.shelf_frame(m, bare['assembly'], 10.0, BASIS)
check('refused: it stands on the screw heads under its bottom joist plates (asi-2), knob corner_feet, no numbers',
      r0['ok'] is False and r0['knob'] == 'corner_feet' and 'asi-2' in r0['error'] and 'bounds' not in r0,
      str(r0.get('error')))
check('a load basis is required; an assembly that is not a shelf unit is refused',
      sf.shelf_frame(m, bare['assembly'], 10.0, '')['knob'] == 'load_basis'
      and sf.shelf_frame(m, 'nope', 10.0, BASIS)['knob'] == 'assembly')

print('\n== the three-way unit WITH corner feet (corner_feet=yes), 10 kg on each shelf beam ==')
U = quiet(call_analysis, m, 'mech-parametric-assembly', dict(generator='shelf-unit', corner='three-way',
                                                             tile_capability=C1, split_capability=C1,
                                                             corner_feet='yes'))
A = U['assembly']
print('     %s: %s' % (A, U.get('counts')))
r = sf.shelf_frame(m, A, 10.0, BASIS)
check('solved at both ends of the GJ bracket (stiff, soft), no lift-off at any foot, equilibrium of the whole holds',
      r.get('ok') and set(r['bounds']) == {'stiff', 'soft'} and r['lift_off'] is False
      and all(b['equilibrium']['ok'] for b in r['bounds'].values()), str(r.get('error')))
if not r.get('ok'):
    print('\n%d/%d checks passed' % (sum(_results), len(_results)))
    sys.exit(1)

insts = {_g(i, 'name').rsplit('/part/', 1)[-1]: i for i in _all(m, 'MechPartInstance') if _g(i, 'assembly_ref') == A
         and _g(i, 'quantity_role', 'body') != 'fastener'}
variants = {_g(v, 'name'): v for v in _all(m, 'MechPartVariant')}


def mass_n(occ):
    return float(_g(variants[_g(insts[occ], 'variant_ref')], 'mass_g')) / 1000.0 * G0


def z0(occ):
    return json.loads(_g(insts[occ], 'placement_json'))['origin'][2]


beams = sorted(o for o in insts if o.startswith(sf.SHELF_BEAM_PREFIXES))
W_self = sum(mass_n(o) for o in insts)
W = W_self + len(beams) * 10.0 * G0
check('the whole weight by hand: %d bodies %.4f N + %d shelf beams x 10 kg x 9.80665 = %.4f N; the result says %.4f N'
      % (len(insts), W_self, len(beams), W, r['total_weight_n']),
      len(beams) == 9 and close(r['total_weight_n'], W, 1e-9))
for b, bv in r['bounds'].items():
    check('%s: the four floor reactions sum to it: %s = %.6f N' % (
        b, [round(f['vertical_n'], 4) for f in bv['feet']], bv['sum_vertical_n']),
        close(bv['sum_vertical_n'], W, 1e-8))

low = sorted(o for o in insts if z0(o) < 100.0 and not o.startswith('post-'))
low_live = len([o for o in beams if z0(o) < 100.0]) * 10.0 * G0
W_above = W - sum(mass_n(o) for o in low) - low_live
crossing = [j for j in _all(m, 'MechJoint') if _g(j, 'assembly_ref') == A and (
    ('/part/post-' in _g(j, 'instance_a')) != ('/part/post-' in _g(j, 'instance_b')))
    and any(_g(j, 'instance_' + s).rsplit('/part/', 1)[-1] in low for s in ('a', 'b'))]
bad = [j for j in crossing if not any(_g(j, 'instance_' + s).rsplit('/part/', 1)[-1].startswith('cube-0-')
                                      for s in ('a', 'b'))]
check('the cut: %d bodies below z = 100 mm (the bottom level, feet and bottom cubes); every joint between a post and '
      'one of them is at a bottom cube (%d joints), so the cut above the cubes crosses only the posts' % (
          len(low), len(crossing)), crossing and not bad, str([_g(j, 'name') for j in bad][:4]))
for b, bv in r['bounds'].items():
    tot = sum(x['compression_max_n'] for x in bv['posts'].values())
    check('%s: the post compressions sum to the weight above the cut: %.4f - %.4f (bottom bodies) - %.4f (3 x 10 kg) = '
          '%.6f N; the frame %.6f N (the quarter rule would put %.4f N on each post)' % (
              b, W, sum(mass_n(o) for o in low), low_live, W_above, tot, W / 4),
          close(tot, W_above, 1e-7))
check('the post load is the largest compression, %.4f N, below the quarter rule\'s %.4f N: the bottom level goes '
      'straight to the feet' % (r['P_post_max_n'], W / 4), r['P_post_max_n'] < W / 4
      and close(r['P_post_max_n'], max(x['compression_max_n'] for bv in r['bounds'].values()
                                       for x in bv['posts'].values()), 0, 1e-6))    # the result rounds to 1e-6

print('\n== the feet: resting contacts and the floor ==')
lc = next(x for x in _all(m, 'MechLoadCase') if _g(x, 'name') == r['load_case'])
lds = json.loads(_g(lc, 'loads_json'))
check('the ruled load is kept as a MechLoadCase row: 9 line loads of 10 kg, each along its beam\'s centroid line '
      '(point and to on the beam, 0 .. its length)', len(lds) == 9 and all(
          ld['kind'] == 'mass' and ld['value'] == 10.0 and 'to' in json.loads(ld['point_json']) for ld in lds))
for b in ('stiff',):
    feet = r['bounds'][b]['feet']
    check('%s: sideways the floor reactions balance (no horizontal load): sum Fx = %.2e, sum Fy = %.2e N' % (
        b, sum(f['force_n'][0] for f in feet), sum(f['force_n'][1] for f in feet)),
        abs(sum(f['force_n'][0] for f in feet)) <= 1e-6 * W and abs(sum(f['force_n'][1] for f in feet)) <= 1e-6 * W)
fn = {f['contact']: f for f in r['bounds']['stiff']['feet']}
rc = r['bounds']['stiff'].get('rest_contacts') or {}
check('each foot is a free body: the cube pushes it down through the resting contact with its floor reaction less '
      'its own weight (compression, no lift-off): %s' % {k: round(v['normal_n'], 4) for k, v in rc.items()},
      set(rc) == set(fn) and all(close(rc[k]['normal_n'], fn[k]['vertical_n'] - mass_n(k), 1e-7)
                                 and rc[k]['lift_off'] is False for k in fn), str(rc))
check('the floor friction the frame needs is reported per bound (%s) and its largest, %.4f; the post bending from '
      'frame action likewise (%.4f N*m)' % ({b: round(v['friction_needed'], 4) for b, v in r['bounds'].items()},
                                             r['friction_needed_max'], r['post_bending_max_nm']),
      close(r['friction_needed_max'], max(v['friction_needed'] for v in r['bounds'].values()), 0, 1e-6)
      and r['friction_needed_max'] > 0
      and r['post_bending_max_nm'] > 0)

print('\n== cft-8c: the joint loads for the fastening checks ==')
import numpy as np  # noqa: E402
fastened = {_g(j, 'name') for j in _all(m, 'MechJoint') if _g(j, 'assembly_ref') == A
            and json.loads(_g(j, 'fastener_refs_json') or '[]')}
env = r['joint_loads']['joints']
nd = sorted(n for n in fastened if env[n]['shear_n'] is None)
nsol = len([n for n in fastened if env[n]['basis'] == 'solved'])
nlow = len([n for n in fastened if env[n]['basis'].startswith('group lower bound')])
check('every fastened joint (%d) has a load: %d solved, %d a proven group lower bound, none undetermined' % (
    len(fastened), nsol, nlow), fastened and nsol + nlow == len(fastened) and not nd, str(nd[:4]))
fb, nfb = [], 0
for b, bv in r['bounds'].items():
    jl = bv['joint_loads']
    for o in sorted(x for x in insts if x.startswith('bracket-')):
        name = _g(insts[o], 'name')
        res = {tuple(x['resultant']['joints']): x['resultant'] for x in jl.values()
               if x.get('resultant') and x['resultant']['on'] == name}
        if not res:
            continue
        inres = {n for k in res for n in k}
        tot = sum((np.asarray(v['force_n'], float) for v in res.values()), np.zeros(3))
        for n, x in jl.items():
            if n in inres or name not in (x['instance_a'], x['instance_b']):
                continue
            f = np.asarray(x['force_n'], float) if x.get('force_n') is not None else np.full(3, np.nan)
            tot += f if x['instance_b'] == name else -f
        tot += np.array([0.0, 0.0, -mass_n(o)])
        nfb += 1
        fb.append(float(np.abs(tot).max()))
check('each bracket held by a redundant screw group is a free body (%d bracket-bounds): the group resultant on it + '
      'its other (solved) joints + its weight = 0, largest residual %.2e N' % (nfb, max(fb) if fb else float('nan')),
      nfb > 0 and max(fb) <= 1e-6, str(fb[:4]))
lb = [(n, x) for n, x in env.items() if x['basis'].startswith('group lower bound')]
n0, x0 = lb[0]
bv0 = r['bounds'][x0['shear_bound']]['joint_loads'][n0]
F0 = np.asarray(bv0['resultant']['force_n'], float)
check('a group lower bound is the resultant over the group\'s joints, resolved in the joint frame: %s shear %.6f N = '
      '|F_shear| / %d, and the force bound |F| / %d = %.6f N' % (
          n0.rsplit('/joint/', 1)[-1], bv0['shear_n'], len(bv0['resultant']['joints']),
          len(bv0['resultant']['joints']), bv0['force_lower_bound_n']),
      close(bv0['force_lower_bound_n'], float(np.linalg.norm(F0)) / len(bv0['resultant']['joints']), 1e-8)
      and bv0['shear_n'] <= bv0['force_lower_bound_n'] + 1e-9)
check('the rule is stated (lower bound: a fail is real, a pass proves nothing; no bolt-group split; no prying)',
      all(w in r['joint_loads']['rule'] for w in ('LOWER BOUND', 'pass proves nothing', 'bolt-group', 'prying')))

print('\n== the model is stated ==')
mem = {x['instance']: x for x in r['members']}
check('every post, rail and joist is one member with the integrator\'s section and the core E in its condition '
      '(posts printed-Z, lying beams printed-XY); the rest are rigid (%d members)' % len(mem),
      set(mem) == {o for o in insts if o.startswith(sf.BEAM_PREFIXES)}
      and all(x['condition'] == ('printed-Z' if o.startswith('post-') else 'printed-XY') for o, x in mem.items()))
nface = len([j for j in _all(m, 'MechJoint') if _g(j, 'assembly_ref') == A
             and (_g(j, 'feature_a') or '').endswith(sf.FACE_FEATURES)])
check('every joint on a panel face (%d) is re-pointed to its screw (a face gives no point)' % nface,
      r['repointed_joints']['count'] == nface > 0)
check('the limits are stated on the result (splices, rigid parts, the GJ bracket, the floor, centres of mass, no '
      'pattern loading)', all(w in r['limits'] for w in ('splices', 'rigid', 'GJ', 'floor', 'centre of mass', 'pattern')))

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
sys.exit(0 if all(_results) else 1)
