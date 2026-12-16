"""
@module mech.mech_reactions_selftest

cft-4 (CONTACT_AND_FASTENING_PLAN §4, level C1): joint reactions by rigid-body equilibrium, through the seeded
analysis mech-assembly-reactions (custom/reactions). Stub manager (SimpleNamespace); every fixture assembly is built
here and every expected number is hand-computed with the arithmetic in the label.

Joint kinds used for the beam on two supports: the pin is a 'revolute' with its axis along assembly +y (transmits the
three forces and the two moments off its axis); the roller is a 'distance' joint with its axis along +z (transmits
the one force along z). 5 + 1 = 6 unknowns against 6 equations: determinate.

  PYTHONPATH=.:modules python3 -m mech.mech_reactions_selftest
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


from mech import mech_reactions_seed as seed  # noqa: E402
from mech.mech_analysis_seed import SEED_MECH_ANALYSES  # noqa: E402

ANALYSIS = next(a for a in seed.SEED_REACTIONS_ANALYSES if a['name'] == 'mech-assembly-reactions')
_mod, _fn = ANALYSIS['callable_ref'].split(':')
reactions = getattr(importlib.import_module(_mod), _fn)
G = 9.80665
S = math.sqrt(0.5)

print('== seed contract ==')
check("analysis 'mech-assembly-reactions' -> mech.custom.reactions:assembly_reactions, provenance cft-4",
      ANALYSIS['callable_ref'] == 'mech.custom.reactions:assembly_reactions' and ANALYSIS['provenance_id'] == 'cft-4')
check("solution 'mech-run-assembly-reactions' is the one-call graph over the analysis",
      [s['name'] for s in seed.SEED_REACTIONS_SOLUTIONS] == ['mech-run-assembly-reactions']
      and 'mech-assembly-reactions' in seed.SEED_REACTIONS_SOLUTIONS[0]['definition'])
check('mech_analysis_seed is untouched: still 12 analyses (9 + the 3 mech-parametric-* door reads, 2026-12-09), none of them the reactions one',
      len(SEED_MECH_ANALYSES) == 12 and 'mech-assembly-reactions' not in [a['name'] for a in SEED_MECH_ANALYSES])
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402
_names = [r['name'] for c, _cls, rows in mech_seed_pairs() if c == 'AnalysisDefinition' for r in rows]
check('mech_seed_pairs carries mech-assembly-reactions exactly once', _names.count('mech-assembly-reactions') == 1)

# ---- fixtures ---------------------------------------------------------------------------------------------------
I = [1, 0, 0, 0]


def var(name, mass_g=-1.0, basis='undetermined'):
    return NS(name=name, mass_g=mass_g, mass_g_basis=basis)


def feat(name, origin, axis):
    return NS(name=name, variant_ref=name.split(':')[0], origin_json=json.dumps(origin), axis_json=json.dumps(axis))


def inst(asm, name, variant, rot=I, origin=(0, 0, 0), role='body'):
    return NS(name=name, assembly_ref=asm, variant_ref=variant, quantity_role=role, quantity=1,
              placement_json=json.dumps({'origin': list(origin), 'rotation': rot, 'placement_basis': 'given'}))


def joint(asm, name, kind, a, fa, b, fb='', fasteners=(), dof_json=''):
    return NS(name=name, assembly_ref=asm, kind=kind, instance_a=a, feature_a=fa, instance_b=b, feature_b=fb,
              dof_json=dof_json, limits_json='{}', ratio=0.0, preload_json='{}',
              fastener_refs_json=json.dumps(list(fasteners)), valid=True, invalid_reason='')


def force(instance, n, point, direction, frame='assembly'):
    return {'instance': instance, 'kind': 'force', 'value': n, 'basis': 'test',
            'point_json': {'x_mm': point[0], 'y_mm': point[1], 'z_mm': point[2], 'frame': frame,
                           'direction': direction}}


m = NS(objectTables={'MechAssembly': {}, 'MechPartInstance': {}, 'MechJoint': {}, 'MechLoadCase': {},
                     'MechPartVariant': {}, 'MechFeature': {}})
T = m.objectTables
for v in (var('wall-v'), var('beam-v', 2000.0, 'measured'), var('beam-nomass'), var('plate-v'),
          var('bracket-v', 50.0, 'measured'), var('screw-v', 4.0, 'cited'), var('shelf-v', 3000.0, 'measured')):
    T['MechPartVariant'][v.name] = v
for f in (feat('wall-v:pinA', [0, 0, 0], [0, 1, 0]), feat('wall-v:rollerB', [900, 0, 0], [0, 0, 1]),
          feat('wall-v:face', [0, 0, 0], [1, 0, 0]), feat('plate-v:tap', [0, 0, 0], [0, 0, 1]),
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


def residuals_ok(out, label):
    check('%s: residuals within tolerance on every body (|sum F| and |sum M| <= %.1e N, N*m)' % (
        label, out['residual_tolerance']['value']),
        out['residuals_ok'] and all(r['residual_force_n'] <= out['residual_tolerance']['value']
                                    and r['residual_moment_nm'] <= out['residual_tolerance']['value']
                                    for r in out['residuals']), extra=str(out.get('residuals')))




# ---- 1. beam on two supports ------------------------------------------------------------------------------------
print('\n== beam on a pin and a roller, W = 90 N at L/3 (L = 900 mm) ==')
W, L = 90.0, 900.0
add('ss', [inst('ss', 'wall', 'wall-v'), inst('ss', 'beam', 'beam-v')],
    [joint('ss', 'pin', 'revolute', 'wall', 'wall-v:pinA', 'beam'),
     joint('ss', 'roller', 'distance', 'wall', 'wall-v:rollerB', 'beam')],
    loads=[force('beam', W, (L / 3, 0, 0), [0, 0, -1])])
out = reactions(m, assembly='ss', load_case='ss-lc', self_weight=False)
check('determinate: 5 (revolute) + 1 (distance) = 6 unknowns, 6 equations, rank 6',
      out.get('verdict') == 'determinate' and out['unknowns'] == 6 and out['equations'] == 6 and out['rank'] == 6,
      extra=str(out.get('error') or out.get('verdict')))
pin, rol = jr(out, 'pin'), jr(out, 'roller')
check('moments about the pin: R_B x 900 = 90 x 300 -> R_B = 27000 / 900 = 30 N = W/3 (force on the beam, +z)',
      close(rol['force_n'], [0, 0, 30.0]) and close(30.0, W / 3))
check('vertical sum: R_A = 90 - 30 = 60 N = 2W/3 (force on the beam, +z)',
      close(pin['force_n'], [0, 0, 60.0]) and close(60.0, 2 * W / 3))
check('the pin carries no moment (its off-axis moments come out 0 N*m) and the magnitudes are 60 and 30 N',
      close(pin['moment_nm'], [0, 0, 0]) and close(pin['force_magnitude_n'], 60) and close(rol['force_magnitude_n'], 30))
check('roller in its own frame (z = +z): axial +30 N, compression (the support pushes the beam); shear 0',
      close(rol['joint_frame']['axial_n'], 30) and rol['joint_frame']['axial_sense'] == 'compression'
      and close(rol['joint_frame']['shear_n'], 0))
check('pin frame z = +y (hinge axis), x by convention = +x, y = z x x = (0,1,0) x (1,0,0) = (0,0,-1): '
      'the 60 N is shear, ty = -60, axial 0',
      close(pin['frame']['z'], [0, 1, 0]) and close(pin['frame']['x'], [1, 0, 0]) and close(pin['frame']['y'], [0, 0, -1])
      and close(pin['joint_frame']['components']['ty'], -60) and close(pin['joint_frame']['shear_n'], 60)
      and close(pin['joint_frame']['axial_n'], 0))
check('units stated on the result (force N, moment N*m, origin mm) and the gravity direction is not needed '
      '(no weight, the force carries its own direction)',
      out['units']['force_n'] == 'N' and out['units']['moment_nm'] == 'N*m' and out['gravity']['direction'] is None)
residuals_ok(out, 'beam')

# ---- 2. cantilever ----------------------------------------------------------------------------------------------
print('\n== cantilever: one fixed joint, L = 500 mm, tip W = 100 N down (-z) ==')
q = [S, 0, S, 0]          # +90 deg about y: the part's long axis +z -> assembly +x
cant_insts = lambda v: [inst('cant', 'wall', 'wall-v'), inst('cant', 'beam', v, rot=q)]  # noqa: E731
add('cant', cant_insts('beam-v'), [joint('cant', 'wall-fix', 'fixed', 'wall', 'wall-v:face', 'beam')],
    loads=[force('beam', 100.0, (0, 0, 500), [0, 0, -1], frame='instance')])
out = reactions(m, assembly='cant', load_case='cant-lc', self_weight=False)
c = jr(out, 'wall-fix') if out.get('ok') else {}
check('determinate: 6 unknowns (fixed), 6 equations', out.get('verdict') == 'determinate', extra=str(out.get('error')))
check('tip load placed in the part frame (0,0,500) mm -> rotation [cos45, 0, sin45, 0] -> assembly (500,0,0) mm',
      close(out['loads'][0]['position_mm'], [500, 0, 0]))
check('wall force on the beam = (0, 0, +100) N: sum Fz = F - 100 = 0', close(c['force_n'], [0, 0, 100]))
check('wall moment on the beam: M + r x F_tip = 0, r x F = (0.5,0,0) x (0,0,-100) = (0, +50, 0) -> M = (0, -50, 0) N*m '
      '= W*L = 100 x 0.5', close(c['moment_nm'], [0, -50, 0]) and close(c['moment_magnitude_nm'], 100 * 0.5))
check('joint frame z = +x, x by convention = +y, y = (1,0,0) x (0,1,0) = (0,0,1): shear 100 N (ty = +100), '
      'axial 0; bending 50 N*m (rx = -50), torsion 0',
      close(c['frame']['x'], [0, 1, 0]) and close(c['joint_frame']['components']['ty'], 100)
      and close(c['joint_frame']['shear_n'], 100) and close(c['joint_frame']['axial_n'], 0)
      and c['joint_frame']['axial_sense'] == 'none' and close(c['joint_frame']['components']['rx'], -50)
      and close(c['joint_frame']['bending_nm'], 50) and close(c['joint_frame']['torsion_nm'], 0))
residuals_ok(out, 'cantilever')

print('\n== the same cantilever with self-weight: m = 2000 g, centre of mass (0,0,250) mm part frame ==')
out = reactions(m, assembly='cant', load_case='cant-lc', gravity_direction=[0, 0, -1],
                com_json={'beam': [0, 0, 250]})
c = jr(out, 'wall-fix') if out.get('ok') else {}
mg = 2.0 * G
check('weight m*g = 2 x 9.80665 = 19.6133 N at assembly (250,0,0) mm; g from standard gravity',
      out.get('ok') and close(out['weights'][0]['weight_n'], [0, 0, -19.6133]) and close(mg, 19.6133)
      and close(out['weights'][0]['com_mm'], [250, 0, 0]) and out['gravity']['g_m_s2'] == G,
      extra=str(out.get('error')))
check('force = 100 + 19.6133 = 119.6133 N (+z on the beam)', close(c['force_n'], [0, 0, 119.6133]))
check('moment = -(100 x 0.5 + 19.6133 x 0.25) = -(50 + 4.903325) = -54.903325 N*m about y',
      close(c['moment_nm'], [0, -54.903325, 0]))
check('the centre of mass source is stated: input com_json, the rows hold none',
      'com_json' in out['weights'][0]['com_source'] and 'rows hold no centre of mass' in out['weights'][0]['com_source']
      and 'mass_g 2000' in out['weights'][0]['mass_basis'])
residuals_ok(out, 'cantilever + weight')

out = reactions(m, assembly='cant', load_case='cant-lc', com_json={'beam': [0, 0, 250]})
check('no gravity direction stated and the assembly row defines no "down": refuses naming the knob',
      out['ok'] is False and 'gravity_direction' in out['knob'] and 'part weight' in out['needs'], extra=str(out))
T['MechAssembly']['cant'].parameters_json = json.dumps({'gravity_direction': [0, 0, -1]})
out = reactions(m, assembly='cant', load_case='cant-lc', com_json={'beam': [0, 0, 250]})
check('with parameters_json gravity_direction on the assembly row, it is the default: the same -54.903325 N*m',
      out.get('ok') and close(jr(out, 'wall-fix')['moment_nm'], [0, -54.903325, 0])
      and 'parameters_json' in out['gravity']['direction_source'], extra=str(out.get('error')))
out = reactions(m, assembly='cant', load_case='cant-lc')
check('weight with no centre of mass: refuses naming the part (beam), never the origin',
      out['ok'] is False and out['parts'] == ['beam'] and 'centre of mass' in out['error'], extra=str(out))

# ---- 3. unknown mass --------------------------------------------------------------------------------------------
print('\n== a part with unknown mass ==')
add('cant-nm', [inst('cant-nm', 'wall', 'wall-v'), inst('cant-nm', 'beam', 'beam-nomass', rot=q)],
    [joint('cant-nm', 'wall-fix', 'fixed', 'wall', 'wall-v:face', 'beam')])
out = reactions(m, assembly='cant-nm', gravity_direction=[0, 0, -1], com_json={'beam': [0, 0, 250]})
check('variant beam-nomass has mass_g -1: refuses naming the part beam and its variant, no numbers',
      out['ok'] is False and [p['instance'] for p in out['parts']] == ['beam']
      and out['parts'][0]['variant'] == 'beam-nomass' and 'reactions' not in out, extra=str(out))

# ---- 4. four supports -------------------------------------------------------------------------------------------
print('\n== shelf on four supports, 600 x 300 mm, 200 N at the centre ==')
corners = ('c00', 'c10', 'c01', 'c11')
add('shelf4', [inst('shelf4', 'wall', 'wall-v'), inst('shelf4', 'shelf', 'shelf-v')],
    [joint('shelf4', 'post-' + k, 'ball', 'wall', 'wall-v:' + k, 'shelf') for k in corners],
    loads=[force('shelf', 200.0, (300, 150, 0), [0, 0, -1])])
out = reactions(m, assembly='shelf4', load_case='shelf4-lc', self_weight=False)
check('four ball supports: 4 x 3 = 12 force unknowns, 6 equations, rank 6 -> redundant degree 12 - 6 = 6',
      out.get('verdict') == 'redundant' and out['unknowns'] == 12 and out['rank'] == 6
      and out['redundant_degree'] == 6, extra=str(out.get('verdict')))
check('names all four supports as the redundant set and says shared reactions need part stiffness (cft-8)',
      out['redundant_joints'] == ['post-c00', 'post-c10', 'post-c01', 'post-c11'] and 'cft-8' in out['error']
      and 'stiffness' in out['error'])
check('returns no numbers: reactions None, and no component is proven unique by the null space',
      out['ok'] is False and out['reactions'] is None and out['uniquely_determined_components'] == [])
add('shelf4v', [inst('shelf4v', 'wall', 'wall-v'), inst('shelf4v', 'shelf', 'shelf-v')],
    [joint('shelf4v', 'post-' + k, 'distance', 'wall', 'wall-v:' + k, 'shelf') for k in corners],
    loads=[force('shelf', 200.0, (300, 150, 0), [0, 0, -1])])
out = reactions(m, assembly='shelf4v', load_case='shelf4v-lc', self_weight=False)
check('four vertical-only (distance) supports: 4 unknowns against sum Fz, sum Mx, sum My -> degree 4 - 3 = 1, '
      'refused with no numbers',
      out.get('verdict') == 'redundant' and out['redundant_degree'] == 1 and out['reactions'] is None
      and len(out['redundant_joints']) == 4, extra=str(out.get('verdict')))

# ---- 5. mechanism -----------------------------------------------------------------------------------------------
print('\n== under-constrained: a beam on one ball joint, 100 N down at (500,0,0) mm ==')
add('one-ball', [inst('one-ball', 'wall', 'wall-v'), inst('one-ball', 'beam', 'beam-v')],
    [joint('one-ball', 'ball', 'ball', 'wall', 'wall-v:c00', 'beam')],
    loads=[force('beam', 100.0, (500, 0, 0), [0, 0, -1])])
out = reactions(m, assembly='one-ball', load_case='one-ball-lc', self_weight=False)
mo = (out.get('free_motion') or [{}])[0]
check('refuses as a mechanism: 3 unknowns, 6 equations, rank 3; no reaction numbers',
      out.get('verdict') == 'mechanism' and out['rank'] == 3 and out['reactions'] is None, extra=str(out.get('verdict')))
check('names the free motion: beam rotates about +y through the ball (0,0,0) mm (load moment (0.5,0,0) x (0,0,-100) '
      '= (0, +50, 0) N*m)', mo.get('instance') == 'beam' and mo.get('kind') == 'rotation'
      and close(mo['axis'], [0, 1, 0]) and close(mo['point_on_axis_mm'], [0, 0, 0], 1e-6)
      and 'beam rotates about' in out['error'], extra=str(mo))

# ---- 6. friction-held axis --------------------------------------------------------------------------------------
print('\n== a bracket on ONE screw (rz friction-held), 50 N along +y at (100,0,0) mm ==')
add('fric', [inst('fric', 'plate', 'plate-v'), inst('fric', 'bracket', 'bracket-v'),
             inst('fric', 'screw', 'screw-v', role='fastener')],
    [joint('fric', 'bolt', 'fixed', 'plate', 'plate-v:tap', 'bracket', fasteners=('screw',))],
    loads=[force('bracket', 50.0, (100, 0, 0), [0, 1, 0])], ground='plate')
out = reactions(m, assembly='fric', load_case='fric-lc', self_weight=False)
check('determinate with the friction unknown: 5 joint components + 1 friction = 6', out.get('verdict') == 'determinate'
      and out['unknowns'] == 6, extra=str(out.get('error')))
b = jr(out, 'bolt') if out.get('ok') else {}
fd = (out.get('friction_demand') or [{}])[0]
check('the bolt transmits tx ty tz rx ry and NOT rz (dof_solver: one fastener = a pivot)',
      b['transmits'] == ['tx', 'ty', 'tz', 'rx', 'ry'] and b['released'] == ['rz'])
check('bolt force on the bracket (0, -50, 0) N = shear 50 N, no moment in the joint',
      close(b['force_n'], [0, -50, 0]) and close(b['joint_frame']['shear_n'], 50) and close(b['moment_nm'], [0, 0, 0]))
check('friction must carry 0.1 m x 50 N = 5 N*m about the screw axis (demand -5 N*m on the bracket about +z), '
      'reported apart from the joint reaction', fd.get('axis') == 'rz' and close(fd['demand_nm'], -5.0)
      and close(fd['demand_magnitude_nm'], 5.0) and fd['unit'] == 'N*m' and close(fd['axis_vector'], [0, 0, 1])
      and 'cft-2' in fd['note'])
residuals_ok(out, 'friction')

# ---- 7. other refusals ------------------------------------------------------------------------------------------
print('\n== other refusals ==')
add('cpl', [inst('cpl', 'wall', 'wall-v'), inst('cpl', 'beam', 'beam-v')],
    [joint('cpl', 'lead', 'screw', 'wall', 'wall-v:face', 'beam')])
out = reactions(m, assembly='cpl', self_weight=False)
check('a coupled joint (screw) refuses by name', out['ok'] is False and out['joints'] == ['lead (screw)'])
add('asym', [inst('asym', 'wall', 'wall-v'), inst('asym', 'beam', 'beam-v')],
    [joint('asym', 'half', 'fixed', 'wall', 'wall-v:face', 'beam', dof_json='["tx"]')])
out = reactions(m, assembly='asym', self_weight=False)
check('a joint transmitting ty but not tx needs an explicit x axis: refuses naming the joint and joint_frames_json',
      out['ok'] is False and out.get('joint') == 'half' and out['knob'] == 'joint_frames_json', extra=str(out))
T['MechLoadCase']['ss-motion'] = NS(name='ss-motion', assembly_ref='ss', loads_json=json.dumps(
    [{'instance': 'beam', 'kind': 'mass', 'value': 1.0, 'point_json': {'x_mm': -125.0, 'y_mm': 0, 'z_mm': 10}}]))
out = reactions(m, assembly='ss', load_case='ss-motion', gravity_direction=[0, 0, -1], self_weight=False)
check('a load in the motion convention (no point_json.frame) refuses naming the load, nothing assumed',
      out['ok'] is False and 'frame' in out['knob'], extra=str(out))

print('\n== read-only ==')
def _snap():
    return copy.deepcopy({c: {k: dict(vars(r)) for k, r in t.items()} for c, t in T.items()})


before = _snap()
for a in list(T['MechAssembly']):
    lc = a + '-lc' if a + '-lc' in T['MechLoadCase'] else ''
    reactions(m, assembly=a, load_case=lc, gravity_direction=[0, 0, -1], com_json={'beam': [0, 0, 250]})
    reactions(m, assembly=a, load_case=lc, self_weight=False)
check('read-only: running every fixture again (with and without weight) leaves every table byte-for-byte as it was '
      '(%d tables, no row added, changed or removed)' % len(T), _snap() == before)

n_, ok = len(_results), sum(_results)
print('\n%d/%d checks passed' % (ok, n_))
if ok != n_:
    sys.exit(1)
