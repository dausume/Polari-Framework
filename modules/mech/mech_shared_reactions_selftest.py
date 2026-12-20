"""
@module mech.mech_shared_reactions_selftest

cft-8 (CONTACT_AND_FASTENING_PLAN, level C1b): a redundant support set shared by part stiffness, through the seeded
analysis mech-assembly-reactions with stiffness_json, solved by materialsScience.engines.frame_engine. Stub manager;
every expected number is a printed formula (AWC Design Aid No. 6) or statics, with the arithmetic in the label.

  PYTHONPATH=.:modules python3 modules/mech/mech_shared_reactions_selftest.py
"""
import copy
import importlib
import json
import math
import sys
from types import SimpleNamespace as NS

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


def close(a, b, tol=1e-6):
    if isinstance(a, (list, tuple)):
        return len(a) == len(b) and all(close(x, y, tol) for x, y in zip(a, b))
    return abs(float(a) - float(b)) <= tol


from materialsScience.engines import frame_engine as fe  # noqa: E402
from mech import mech_reactions_seed as seed  # noqa: E402

ANALYSIS = next(a for a in seed.SEED_REACTIONS_ANALYSES if a['name'] == 'mech-assembly-reactions')
_mod, _fn = ANALYSIS['callable_ref'].split(':')
reactions = getattr(importlib.import_module(_mod), _fn)
G = 9.80665

print('== the frame engine reproduces its proofs ==')
pr = fe.proofs()
da6 = [p for p in pr['proofs'] if p['proof'].startswith('awc-da6')]
check('AWC Design Aid No. 6 Figures 1, 15, 23, 29: all %d printed values reproduced (reactions, moments, '
      'deflections; the two wl^4/185EI divisors within 184.5..185.5)' % len(da6),
      len(da6) == 18 and all(p['ok'] for p in da6), extra=str([p for p in da6 if not p['ok']]))
st = [p for p in pr['proofs'] if p['proof'].startswith('statics')]
check('statics proofs: symmetric four-support frame W/4 each; a determinate L cantilever gives the same reactions '
      'at E = 1000 and 200000 MPa; a load on a rigid offset gives r x F', len(st) == 3 and all(p['ok'] for p in st),
      extra=str([p for p in st if not p['ok']]))
check('the gate is the cached proof run and is ok', fe.gate()['ok'] and len(fe.gate()['proofs']) == 21)

print('\n== seed contract ==')
params = json.loads(ANALYSIS['params_json'])
check('mech-assembly-reactions takes stiffness_json (cft-8) and its row follows the code (_converge)',
      'stiffness_json' in params and 'params_json' in ANALYSIS['_converge'])
sol = seed.SEED_REACTIONS_SOLUTIONS[0]
check('the solution graph passes stiffness_json by name and follows the code (_converge definition)',
      'stiffness_json' in sol['definition'] and 'definition' in sol['_converge'])

# ---- fixtures (the cft-4 selftest's, plus stiffness) --------------------------------------------------------------
I = [1, 0, 0, 0]


def var(name, mass_g=-1.0, basis='undetermined'):
    return NS(name=name, mass_g=mass_g, mass_g_basis=basis)


def feat(name, origin, axis):
    return NS(name=name, variant_ref=name.split(':')[0], origin_json=json.dumps(origin), axis_json=json.dumps(axis))


def inst(asm, name, variant, rot=I, origin=(0, 0, 0), role='body'):
    return NS(name=name, assembly_ref=asm, variant_ref=variant, quantity_role=role, quantity=1,
              placement_json=json.dumps({'origin': list(origin), 'rotation': rot, 'placement_basis': 'given'}))


def joint(asm, name, kind, a, fa, b, fb=''):
    return NS(name=name, assembly_ref=asm, kind=kind, instance_a=a, feature_a=fa, instance_b=b, feature_b=fb,
              dof_json='', limits_json='{}', ratio=0.0, preload_json='{}', fastener_refs_json='[]', valid=True,
              invalid_reason='')


def force(instance, n, point, direction, frame='assembly'):
    return {'instance': instance, 'kind': 'force', 'value': n, 'basis': 'test',
            'point_json': {'x_mm': point[0], 'y_mm': point[1], 'z_mm': point[2], 'frame': frame,
                           'direction': direction}}


m = NS(objectTables={'MechAssembly': {}, 'MechPartInstance': {}, 'MechJoint': {}, 'MechLoadCase': {},
                     'MechPartVariant': {}, 'MechFeature': {}})
T = m.objectTables
for v in (var('wall-v'), var('beam-v', 2000.0, 'measured'), var('shelf-v', 3000.0, 'measured')):
    T['MechPartVariant'][v.name] = v
for f in (feat('wall-v:pinA', [0, 0, 0], [0, 1, 0]), feat('wall-v:rollerB', [900, 0, 0], [0, 0, 1]),
          feat('wall-v:face', [0, 0, 0], [1, 0, 0]),
          feat('wall-v:c00', [0, 0, 0], [0, 0, 1]), feat('wall-v:c10', [600, 0, 0], [0, 0, 1]),
          feat('wall-v:c01', [0, 300, 0], [0, 0, 1]), feat('wall-v:c11', [600, 300, 0], [0, 0, 1])):
    T['MechFeature'][f.name] = f


def add(asm, insts, joints, loads=None, params=None, ground='wall'):
    T['MechAssembly'][asm] = NS(name=asm, ground_instance=ground, kind='generic',
                                parameters_json=json.dumps(params or {}))
    for i in insts:
        T['MechPartInstance'][asm + '/' + i.name] = i
    for j in joints:
        T['MechJoint'][asm + '/' + j.name] = j
    if loads is not None:
        T['MechLoadCase'][asm + '-lc'] = NS(name=asm + '-lc', assembly_ref=asm, loads_json=json.dumps(loads))


def jr(out, name):
    return next(r for r in out['reactions'] if r['joint'] == name)


SEC = dict(E_MPa=3500.0, G_MPa=1300.0, A_mm2=200.0, Iy_mm4=4.0e4, Iz_mm4=4.0e4, J_mm4=6.0e4)


def grillage_members(a=600.0, b=300.0):
    """The shelf as a grillage in its part frame: the four edges and the two centre lines (as fe.grillage)."""
    xs, ys = (0.0, a / 2, a), (0.0, b / 2, b)
    mem = []
    for y in ys:
        mem.append(dict(from_mm=[0.0, y, 0.0], to_mm=[a, y, 0.0], **SEC))
    for x in xs:
        mem.append(dict(from_mm=[x, 0.0, 0.0], to_mm=[x, b, 0.0], **SEC))
    return mem


corners = ('c00', 'c10', 'c01', 'c11')
STIFF = {'shelf': {'members': grillage_members(), 'basis': 'test grillage (the engine proof section)'}}

# ---- 1. four supports, centre load --------------------------------------------------------------------------------
print('\n== shelf on four ball supports, 600 x 300 mm, 200 N at the centre ==')
add('shelf4', [inst('shelf4', 'wall', 'wall-v'), inst('shelf4', 'shelf', 'shelf-v')],
    [joint('shelf4', 'post-' + k, 'ball', 'wall', 'wall-v:' + k, 'shelf') for k in corners],
    loads=[force('shelf', 200.0, (300, 150, 0), [0, 0, -1])])
out0 = reactions(m, assembly='shelf4', load_case='shelf4-lc', self_weight=False)
check('without stiffness_json it is still refused as redundant (degree 6), with no numbers: cft-4 unchanged',
      out0.get('verdict') == 'redundant' and out0['reactions'] is None and 'stiffness_json' in out0['error'])
out = reactions(m, assembly='shelf4', load_case='shelf4-lc', self_weight=False, stiffness_json=json.dumps(STIFF))
check('with a stiffness model: verdict shared, ok, method frame (cft-8), degree 6 kept on the result',
      out.get('ok') and out['verdict'] == 'shared' and out['redundant_degree'] == 6 and 'frame' in out['method'],
      extra=str(out.get('error')))
check('each post carries W/4 = 200 / 4 = 50 N up on the shelf (CONTACT_AND_FASTENING_PLAN cft-8 acceptance)',
      out.get('ok') and all(close(jr(out, 'post-' + k)['force_n'], [0, 0, 50.0], 1e-6) for k in corners),
      extra=str([jr(out, 'post-' + k)['force_n'] for k in corners] if out.get('ok') else ''))
check('ball joints carry no moment; axial (joint z = +z) +50 N compression at each post',
      out.get('ok') and all(close(jr(out, 'post-' + k)['moment_nm'], [0, 0, 0])
                            and close(jr(out, 'post-' + k)['joint_frame']['axial_n'], 50.0)
                            and jr(out, 'post-' + k)['joint_frame']['axial_sense'] == 'compression' for k in corners))
check('equilibrium of the whole: ground reactions plus the load sum to zero', out.get('ok') and out['equilibrium']['ok'])
check('the model is stated: shelf by 6 members (basis given), no offsets (every point lies on a member)',
      out.get('ok') and out['stiffness_model']['bodies']['shelf']['members'] == 6
      and out['stiffness_model']['offsets'] == [])

# ---- 2. off-centre load ---------------------------------------------------------------------------------------------
print('\n== the same shelf, 200 N on the front edge at x = 150 mm ==')
T['MechLoadCase']['shelf4-front'] = NS(name='shelf4-front', assembly_ref='shelf4',
                                       loads_json=json.dumps([force('shelf', 200.0, (150, 0, 0), [0, 0, -1])]))
out = reactions(m, assembly='shelf4', load_case='shelf4-front', self_weight=False, stiffness_json=json.dumps(STIFF))
Rz = {k: jr(out, 'post-' + k)['force_n'][2] for k in corners} if out.get('ok') else {}
check('statics: sum Fz = 200 N; moments about y = 0 line: R10 x 600 + R11 x 600 = 200 x 150 = 30000 N*mm; '
      'about x = 0 line: R01 x 300 + R11 x 300 = 200 x 0 = 0',
      out.get('ok') and close(sum(Rz.values()), 200.0, 1e-6)
      and close((Rz['c10'] + Rz['c11']) * 600, 30000.0, 1e-5) and close((Rz['c01'] + Rz['c11']) * 300, 0.0, 1e-5),
      extra=str(Rz))
nodes, beams, jts, lds = fe.grillage((0.25, 0.0), 200.0)
direct = fe.solve(nodes, beams, joints=jts, loads=lds)
want = {'c00': 'g00', 'c10': 'g20', 'c01': 'g02', 'c11': 'g22'}
check('the mech assembly gives the same corner reactions as the engine\'s own grillage model of it',
      out.get('ok') and all(close(Rz[k], direct['joints']['post-' + v]['force_n'][2], 1e-6) for k, v in want.items()),
      extra=str((Rz, {k: direct['joints']['post-' + v]['force_n'][2] for k, v in want.items()})))
check('the redundancy matters: the back posts lift (negative = tension, the shelf must be held down there) or carry '
      'less than W/4; the front-left post carries the most',
      out.get('ok') and Rz['c00'] == max(Rz.values()) and Rz['c01'] < 50.0 and Rz['c11'] < 50.0)

# ---- 3. a rigid shelf ------------------------------------------------------------------------------------------------
print('\n== the shelf declared rigid ==')
out = reactions(m, assembly='shelf4', load_case='shelf4-lc', self_weight=False,
                stiffness_json=json.dumps({'shelf': 'rigid'}))
check('refused as rigid redundancy: four rigid supports under a rigid shelf share by joint stiffness no row holds; '
      'no numbers, and the four posts are named',
      out['ok'] is False and out['verdict'] == 'rigid redundancy' and out['reactions'] is None
      and {d['name'] for d in out['dependent'] if d['kind'] == 'joint'} == {'post-' + k for k in corners},
      extra=str(out.get('error')))

# ---- 4. missing and bad stiffness --------------------------------------------------------------------------------
print('\n== refusals on the stiffness model ==')
out = reactions(m, assembly='shelf4', load_case='shelf4-lc', self_weight=False, stiffness_json='{}')
check("an empty object is the same as none: refused as redundant (no stiffness given)",
      out['ok'] is False and out['verdict'] == 'redundant')
out = reactions(m, assembly='shelf4', load_case='shelf4-lc', self_weight=False,
                stiffness_json=json.dumps({'other': 'rigid'}))
check('a model naming no free body: refused naming the body without one (shelf)',
      out['ok'] is False and out.get('missing') == ['shelf'], extra=str(out.get('error')))
bad = copy.deepcopy(STIFF)
bad['shelf']['members'][0]['E_MPa'] = -5
out = reactions(m, assembly='shelf4', load_case='shelf4-lc', self_weight=False, stiffness_json=json.dumps(bad))
check('a negative E is refused naming the member and the field', out['ok'] is False and 'E_MPa' in out['error'],
      extra=str(out.get('error')))
out = reactions(m, assembly='shelf4', load_case='shelf4-lc', self_weight=False, stiffness_json='[1, 2]')
check('stiffness_json that is not an object is refused', out['ok'] is False and 'stiffness_json' in out['error'])

# ---- 5. propped cantilever under its own weight -----------------------------------------------------------------
print('\n== propped cantilever: fixed at the wall (x = 0), a vertical support at x = 900 mm, own weight 2 kg ==')
add('prop', [inst('prop', 'wall', 'wall-v'), inst('prop', 'beam', 'beam-v')],
    [joint('prop', 'wall-fix', 'fixed', 'wall', 'wall-v:face', 'beam'),
     joint('prop', 'roller', 'distance', 'wall', 'wall-v:rollerB', 'beam')])
BEAM = {'beam': {'members': [dict(from_mm=[0, 0, 0], to_mm=[900, 0, 0], **SEC)], 'weight': 'members',
                 'basis': 'test beam'}}
out = reactions(m, assembly='prop', gravity_direction=[0, 0, -1], com_json={'beam': [450, 0, 0]},
                stiffness_json=json.dumps(BEAM))
wl = 2.0 * G                  # w l = the beam weight, N
check('C1 sees 6 + 1 = 7 unknowns, rank 6: redundant degree 1; shared by the frame', out.get('ok')
      and out['redundant_degree'] == 1 and out['verdict'] == 'shared', extra=str(out.get('error')))
check('Figure 15 "R1 = V1 = 3wl/8": the support at the free end carries 3 x %.6f / 8 = %.6f N' % (wl, 3 * wl / 8),
      out.get('ok') and close(jr(out, 'roller')['force_n'][2], 3 * wl / 8, 1e-9))
check('Figure 15 "R2 = V2 = 5wl/8": the wall carries 5 x %.6f / 8 = %.6f N' % (wl, 5 * wl / 8),
      out.get('ok') and close(jr(out, 'wall-fix')['force_n'][2], 5 * wl / 8, 1e-9))
check('Figure 15 "Mmax = wl^2/8" at the fixed end: %.6f x 0.9 / 8 = %.6f N*m (about y)' % (wl, wl * 0.9 / 8),
      out.get('ok') and close(abs(jr(out, 'wall-fix')['moment_nm'][1]), wl * 0.9 / 8, 1e-9)
      and close(jr(out, 'wall-fix')['moment_nm'][0], 0) and close(jr(out, 'wall-fix')['moment_nm'][2], 0))
out_c = reactions(m, assembly='prop', gravity_direction=[0, 0, -1], com_json={'beam': [450, 0, 0]},
                  stiffness_json=json.dumps({'beam': dict(BEAM['beam'], weight='com')}))
check('the same beam with its weight at the centre of mass (a point load at mid-span) gives a different share: '
      'the weight model is stated and it matters (Figure 15 is for a spread load)',
      out_c.get('ok') and not close(jr(out_c, 'roller')['force_n'][2], 3 * wl / 8, 1e-6)
      and out_c['stiffness_model']['bodies']['beam']['weight'] == 'com')
stiffer = {'beam': dict(BEAM['beam'], members=[dict(BEAM['beam']['members'][0], E_MPa=200000.0)])}
out_s = reactions(m, assembly='prop', gravity_direction=[0, 0, -1], com_json={'beam': [450, 0, 0]},
                  stiffness_json=json.dumps(stiffer))
check('a uniform beam: the share does not depend on E (only the ratio of stiffnesses matters), so E = 200000 MPa '
      'gives the same 3wl/8', out_s.get('ok') and close(jr(out_s, 'roller')['force_n'][2], 3 * wl / 8, 1e-9))

# ---- 6. a determinate assembly: the frame repeats equilibrium ----------------------------------------------------
print('\n== beam on a pin and a roller (determinate), 90 N at L/3 ==')
add('ss', [inst('ss', 'wall', 'wall-v'), inst('ss', 'beam', 'beam-v')],
    [joint('ss', 'pin', 'revolute', 'wall', 'wall-v:pinA', 'beam'),
     joint('ss', 'roller', 'distance', 'wall', 'wall-v:rollerB', 'beam')],
    loads=[force('beam', 90.0, (300, 0, 0), [0, 0, -1])])
out = reactions(m, assembly='ss', load_case='ss-lc', self_weight=False,
                stiffness_json=json.dumps({'beam': {'members': [dict(from_mm=[0, 0, 0], to_mm=[900, 0, 0], **SEC)]}}))
check('determinate: the cft-4 answer stands (30 N at the roller) and the frame check agrees with it',
      out.get('verdict') == 'determinate' and close(jr(out, 'roller')['force_n'], [0, 0, 30.0])
      and out['frame_check']['agrees'] is True, extra=str(out.get('frame_check')))

# ---- 7. an offset attachment ---------------------------------------------------------------------------------------
print('\n== the shelf frame lifted 20 mm above the supports: rigid offsets ==')
lifted = {'shelf': {'members': [dict(mm, from_mm=[mm['from_mm'][0], mm['from_mm'][1], 20.0],
                                         to_mm=[mm['to_mm'][0], mm['to_mm'][1], 20.0]) for mm in grillage_members()],
                    'basis': 'test grillage 20 mm up'}}
out = reactions(m, assembly='shelf4', load_case='shelf4-lc', self_weight=False, stiffness_json=json.dumps(lifted))
check('each support and the load point attach by a 20 mm rigid offset, reported; the centre load still gives 50 N '
      'per post', out.get('ok') and len(out['stiffness_model']['offsets']) == 5
      and all(close(o['offset_mm'], 20.0) for o in out['stiffness_model']['offsets'])
      and all(close(jr(out, 'post-' + k)['force_n'][2], 50.0, 1e-6) for k in corners), extra=str(out.get('error')))

# ---- 8. the gate ------------------------------------------------------------------------------------------------------
print('\n== the proofs gate the numbers ==')
saved = fe._GATE.get('r')
fe._GATE['r'] = dict(ok=False, proofs=[], failed=[dict(proof='awc-da6:fig-15', quantity='reaction')])
out = reactions(m, assembly='shelf4', load_case='shelf4-lc', self_weight=False, stiffness_json=json.dumps(STIFF))
fe._GATE['r'] = saved
check('with a failing proof the shared reactions are refused, naming the proof; no numbers',
      out['ok'] is False and out['reactions'] is None and 'fig-15' in out['error'], extra=str(out.get('error')))

print('\n== read-only ==')


def _snap():
    return copy.deepcopy({c: {k: dict(vars(r)) for k, r in t.items()} for c, t in T.items()})


before = _snap()
reactions(m, assembly='shelf4', load_case='shelf4-front', self_weight=False, stiffness_json=json.dumps(STIFF))
reactions(m, assembly='prop', gravity_direction=[0, 0, -1], com_json={'beam': [450, 0, 0]},
          stiffness_json=json.dumps(BEAM))
check('read-only: running the shared fixtures again leaves every table as it was', _snap() == before)

n_, ok = len(_results), sum(_results)
print('\n%d/%d checks passed' % (ok, n_))
if ok != n_:
    sys.exit(1)
