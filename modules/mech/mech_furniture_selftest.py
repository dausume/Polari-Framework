"""
@module mech.mech_furniture_selftest

pfp-1b (EMBEDDED_PLAN_SET_REVIEW_R1 §4): furniture families (panel, shelf-bracket), furniture assembly kinds, and
ParametricAssembly as a real generator (mech-parametric-assembly, first generator 'open-frame'). Stub manager
(SimpleNamespace) over the core material rows of material_core_selftest, as mech_part_source_selftest; every expected
number is hand-computed and the arithmetic is in the label.

  PYTHONPATH=.:modules python3 -m mech.mech_furniture_selftest
"""
import copy
import hashlib
import importlib
import json
import math
import sys
from types import SimpleNamespace as NS

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


from mech.custom import extrusion_rows as ops  # noqa: E402
from mech.custom import parametric_parts as pp  # noqa: E402
from mech.custom.dof_solver import joint_constraints  # noqa: E402
from mech.custom.material_core_selftest import M as CORE  # noqa: E402
from mech.custom.parametric_assembly import ParametricAssembly, revision  # noqa: E402
from mech.mech_analysis_seed import SEED_MECH_ANALYSES  # noqa: E402
from mech.mech_assembly_basis import MechAssembly  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS  # noqa: E402
from mech import mech_furniture_seed as seed  # noqa: E402
from mech.mech_part_source_seed import SEED_PART_SOURCE_ANALYSES  # noqa: E402
from mech.objects.assembly._shared import ASSEMBLY_KINDS, roles_pair  # noqa: E402


def _callable(ref):
    mod, fn = ref.split(':')
    return getattr(importlib.import_module(mod), fn)


ANALYSIS = next(a for a in seed.SEED_FURNITURE_ANALYSES if a['name'] == 'mech-parametric-assembly')
generate = _callable(ANALYSIS['callable_ref'])
part_from_source = _callable(SEED_PART_SOURCE_ANALYSES[0]['callable_ref'])
assembly_dof = _callable(next(a for a in SEED_MECH_ANALYSES if a['name'] == 'mech-assembly-dof')['callable_ref'])

m = NS(objectTables={})
for cls, rows in CORE.objectTables.items():
    m.objectTables[cls] = dict(rows)
m.objectTables['MechPartVariant'] = {v['name']: NS(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
m.objectTables['MechFeature'] = {f['name']: NS(**copy.deepcopy(f)) for f in SEED_FEATURES}
before = {n: dict(vars(r)) for n, r in m.objectTables['MechPartVariant'].items()}
ops.extrusion_refresh(m)
T = m.objectTables


def g(row, k, d=None):
    return row.get(k, d) if isinstance(row, dict) else getattr(row, k, d)


def V(name):
    return T['MechPartVariant'][name]


def feats(variant):
    return {g(f, 'name'): f for f in T['MechFeature'].values() if g(f, 'variant_ref') == variant}


def short(name):
    return name.rsplit('/', 1)[-1]


print('== seed contract ==')
pairs = {c: rows for c, _cls, rows in seed.furniture_seed_pairs()}
check('furniture_seed_pairs: one AnalysisDefinition mech-parametric-assembly and its one-call solution '
      'mech-run-parametric-assembly', [a['name'] for a in pairs['AnalysisDefinition']] == ['mech-parametric-assembly']
      and [s['name'] for s in pairs['SolutionDefinition']] == ['mech-run-parametric-assembly']
      and 'mech-parametric-assembly' in pairs['SolutionDefinition'][0]['definition'])
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402
_all = list(mech_seed_pairs())
check('mech_seed_pairs carries the furniture pairs exactly once',
      sum(1 for c, _k, rows in _all if c == 'AnalysisDefinition'
          and any(r['name'] == 'mech-parametric-assembly' for r in rows)) == 1)
check('mech_analysis_seed is untouched: still 12 analyses (9 + the 3 mech-parametric-* door reads, 2026-12-09), none of them mech-parametric-assembly',
      len(SEED_MECH_ANALYSES) == 12 and not any(a['name'] == 'mech-parametric-assembly' for a in SEED_MECH_ANALYSES))

print('\n== families: panel and shelf-bracket (parametric_parts recipes) ==')
schemas = {s['id']: s for s in pp.family_schemas()}
check('family_schemas: the 6 earlier families first and in order, then panel, shelf-bracket, then the bracket-corner '
      'slice\'s corner-bracket, then the flat-printable slot\'s tslot-nut-sloped, then mpm-4\'s angle-section '
      ', then voron steel\'s hex-nut-carrier (6 + 2 + 1 + 1 + 1 + 1 = 12)',
      [s['id'] for s in pp.family_schemas()] == ['annular-spacer', 'drilled-plate', 'solid-round-rod',
                                                 'rectangular-tube', 'voron-deck-panel', 'voron-mgn7-rail',
                                                 'panel', 'shelf-bracket', 'corner-bracket', 'tslot-nut-sloped',
                                                 'angle-section', 'hex-nut-carrier'])
check('earlier recipe revisions unchanged (spacer / plate hashes pinned in parametric_parts_selftest)',
      pp.revision(schemas['annular-spacer']['default']) ==
      '12789c4c2d6025c43a6876643b548b88d448ba07ba22c05bdb08dfbe1963b2ef'
      and pp.revision(schemas['drilled-plate']['default']) ==
      '04fb685d08570b77271f1dde02f864fcd83096a95119dd391a5db20a3c5c1f73')
check('PLA density in the core model is 1240 kg/m3 (every mass below uses it)',
      ops.material_check(m, 'pla', ['fdm-print'])['density'] == 1240)

plain = copy.deepcopy(schemas['panel']['default'])
pl = part_from_source(m, source='parametric:panel', recipe=json.dumps(plain), material='pla')
check('plain panel 300 x 240 x 4: volume 300 x 240 x 4 = 288000 mm3; mass 288000 x 1240 / 1e6 = 357.12 g',
      pl.get('ok') and json.loads(V(pl['variant'])['dims_json'])['volume_mm3'] == 288000.0 and pl['mass_g'] == 357.12,
      extra=str(pl))
check('plain panel features: bottom + top + 4 edge mount faces = 6 faces, no holes',
      pl['features_by_kind'] == {'face': 6} and pl['feature_count'] == 6, extra=str(pl.get('features_by_kind')))
pf = feats(pl['variant'])
edge = pf[pl['variant'] + ':edge-xp']
check('edge-xp mount face sits at x = 300/2 = 150, mid-thickness z = 4/2 = 2, normal +X, key plane',
      json.loads(g(edge, 'origin_json')) == [150.0, 0.0, 2.0] and json.loads(g(edge, 'axis_json')) == [1.0, 0.0, 0.0]
      and g(edge, 'key') == 'plane')

bracket = copy.deepcopy(schemas['shelf-bracket']['default'])
br = part_from_source(m, source='parametric:shelf-bracket', recipe=json.dumps(bracket), material='pla')
hand_b = 4 * (20 * (40 + 40 - 4) - math.pi * 3.4 ** 2)
check('shelf bracket w20 legs 40/40 t4 d3.4: t x (w x (a + b - t) - 4 x pi/4 d^2) = 4 x (20 x 76 - pi x 11.56) '
      '= 4 x (1520 - 36.317) = 5934.73 mm3', abs(hand_b - 5934.73) < 0.01
      and abs(json.loads(V(br['variant'])['dims_json'])['volume_mm3'] - 5934.733) < 1e-3, extra=str(br))
check('bracket mass 5934.73 x 1240 / 1e6 = 7.359 -> 7.36 g', br['mass_g'] == 7.36, extra=str(br.get('mass_g')))
check('bracket features: leg-a-back + leg-b-top mount faces (2) + 2 holes per leg x 2 legs (4) = 6',
      br['features_by_kind'] == {'face': 2, 'bore': 4}, extra=str(br.get('features_by_kind')))
bf = feats(br['variant'])
check('bracket holes at x = +/-(20/2 - 5) = +/-5; leg B holes at y = (40 + 4)/2 = 22, leg A holes at z = 22',
      sorted(json.loads(g(bf[br['variant'] + ':' + h], 'origin_json')) for h in ('hole-b1', 'hole-b2')) ==
      [[-5.0, 22.0, 0.0], [5.0, 22.0, 0.0]]
      and sorted(json.loads(g(bf[br['variant'] + ':' + h], 'origin_json')) for h in ('hole-a1', 'hole-a2')) ==
      [[-5.0, 0.0, 22.0], [5.0, 0.0, 22.0]])

drilled = copy.deepcopy(plain)
drilled['features'] = (pp.panel_holes_for_bracket(bracket, 0, -100, facing=1, prefix='b')
                       + pp.panel_holes_for_bracket(bracket, 0, 100, facing=-1, prefix='c'))
dp = part_from_source(m, source='parametric:panel', recipe=json.dumps(drilled), material='pla')
hand_dp = (300 * 240 - 4 * math.pi / 4 * 3.4 ** 2) * 4
check('drilled panel (two brackets, 2 holes each = 4 holes d3.4): (72000 - 4 x pi/4 x 11.56) x 4 = '
      '(72000 - 36.317) x 4 = 287854.73 mm3; mass x 1240 / 1e6 = 356.94 g',
      dp.get('ok') and abs(hand_dp - 287854.73) < 0.01 and dp['mass_g'] == 356.94, extra=str(dp))
check('drilled panel features: 6 faces + 4 bores = 10', dp['features_by_kind'] == {'face': 6, 'bore': 4})
df = feats(dp['variant'])
# bracket 1 at panel (0, -100), leg B along +Y: hole (x, y) -> (x, y - 100); bracket 2 at (0, 100) turned 180 deg:
# (x, y) -> (-x, 100 - y)
pair_ok = []
for prefix, (ox, oy, s) in (('b', (0, -100, 1)), ('c', (0, 100, -1))):
    for hid in ('hole-b1', 'hole-b2'):
        ph, bh = df[dp['variant'] + ':%s-%s' % (prefix, hid)], bf[br['variant'] + ':' + hid]
        bo = json.loads(g(bh, 'origin_json'))
        po = json.loads(g(ph, 'origin_json'))
        pair_ok.append(g(ph, 'key') == g(bh, 'key') == 'bore-3.4' and roles_pair(g(ph, 'role'), g(bh, 'role'))
                       and po[:2] == [ox + s * bo[0], oy + s * bo[1]])
check('every panel hole pairs with the bracket hole under it: key bore-3.4 both sides, socket / socket, and the '
      'same XY (b-hole-b1 at (0 - 5, -100 + 22) = (-5, -78); c-hole-b1 at (0 + 5, 100 - 22) = (5, 78))',
      len(pair_ok) == 4 and all(pair_ok), extra=str(pair_ok))
seat_p, seat_b = df[dp['variant'] + ':bottom'], bf[br['variant'] + ':leg-b-top']
check('panel bottom face seats on bracket leg-b-top: plane / plane, opposite normals (0,0,-1) and (0,0,1)',
      g(seat_p, 'key') == g(seat_b, 'key') == 'plane' and roles_pair(g(seat_p, 'role'), g(seat_b, 'role'))
      and [a + b for a, b in zip(json.loads(g(seat_p, 'axis_json')), json.loads(g(seat_b, 'axis_json')))] == [0, 0, 0])
bad = []
for change in (dict(leg_b_mm=7.4), dict(hole_inset_mm=1.7), dict(width_mm=13.4)):
    r = copy.deepcopy(bracket)
    r['parameters'].update(change)
    try:
        pp.normalize(r)
        bad.append(change)
    except ValueError:
        pass
r = copy.deepcopy(plain)
r['features'] = [dict(id='edge-xp', kind='through-hole', x_mm=0, y_mm=0, diameter_mm=3)]
try:
    pp.normalize(r)
    bad.append('reserved id')
except ValueError:
    pass
check('refused: leg 7.4 (7.4 - 4 = 3.4 < 3.4 + 0.02), inset 1.7 (= d/2, no edge), width 13.4 (13.4 - 10 - 3.4 = 0, '
      'holes touch), and a panel hole named edge-xp (reserved)', not bad, extra=str(bad))

print('\n== open frame 400 x 300 x 350, profile 30 (beam 30-4 + corner cube 3030) ==')
P = 30
F1 = dict(width_mm=400, depth_mm=300, height_mm=350, profile_mm=P)
r1 = generate(m, generator='open-frame', **F1)
check('mech-parametric-assembly open-frame -> ok, created', r1.get('ok') and r1['created'], extra=str(r1)[:400])
A1 = r1['assembly']
params1 = dict(generator='open-frame', generator_version='pfp-1b-open-frame-1', width_mm=400.0, depth_mm=300.0,
               height_mm=350.0, profile_mm=30, kind='frame', beam_material='', cube_variant='')
check("name = 'pa-open-frame@' + first 12 hex of sha256 over the parameters",
      A1 == 'pa-open-frame@' + hashlib.sha256(json.dumps(params1, sort_keys=True, separators=(',', ':')).encode())
      .hexdigest()[:12] and A1 == 'pa-open-frame@' + revision(params1)[:12])
check('beam lengths L = outer - 2P: L_x = 400 - 60 = 340, L_y = 300 - 60 = 240, L_z = 350 - 60 = 290',
      r1['beam_lengths_mm'] == {'x': 340.0, 'y': 240.0, 'z': 290.0})
check('each beam variant has its formula length (length_mm 340 / 240 / 290)',
      [V(r1['beams'][a])['length_mm'] for a in 'xyz'] == [340.0, 240.0, 290.0])
insts = [i for i in T['MechPartInstance'].values() if g(i, 'assembly_ref') == A1]
joints = [j for j in T['MechJoint'].values() if g(j, 'assembly_ref') == A1]
by_v = {}
for i in insts:
    by_v[g(i, 'variant_ref')] = by_v.get(g(i, 'variant_ref'), 0) + 1
check('parts: 4 + 4 + 4 = 12 beams, 8 corner cubes, 16 screws (8 cubes x 2 counterbored holes, one per screw '
      'joint); 12 + 8 + 16 = 36 instances',
      [by_v[r1['beams'][a]] for a in 'xyz'] == [4, 4, 4] and by_v['tslot-corner-cube-3030'] == 8
      and by_v['iso7380-1-M8x12'] == 16 and len(insts) == 36 and r1['counts']['screws'] == 16)
check('16 screw instances are fasteners, 20 are bodies',
      sum(g(i, 'quantity_role') == 'fastener' for i in insts) == 16 and sum(g(i, 'quantity_role') == 'body'
                                                                             for i in insts) == 20)
check('joints per cube: 2 screws + 1 key + 1 post end = 4; 8 x 4 = 32, of which 8 (the post ends) are invalid',
      len(joints) == 32 and sum(not g(j, 'valid') for j in joints) == 8
      and sum(g(j, 'kind') == 'slider' for j in joints) == 8)
seg = [round(float(s['area_mm2']), 2) for n, s in T['MechExtrusionSegment'].items() if n.startswith('pa-beam-30-4-L')]
check('the 30-4 section is 400.9 mm2 in each of the three beam rows', seg == [400.9] * 3, extra=str(seg))
hand_m = {L: round(round(400.9 * L * 2700 / 1e9, 4) * 1000, 1) for L in (340, 240, 290)}
check('beam mass 400.9 mm2 x L x 2700 kg/m3: L340 -> 0.3680 kg = 368.0 g, L240 -> 0.2598 kg = 259.8 g, '
      'L290 -> 0.3139 kg = 313.9 g', hand_m == {340: 368.0, 240: 259.8, 290: 313.9}
      and [V(r1['beams'][a])['mass_g'] for a in 'xyz'] == [368.0, 259.8, 313.9], extra=str(hand_m))
check('corner cube 3030 mass 15004.98 mm3 x 1240 / 1e6 = 18.61 g', V('tslot-corner-cube-3030')['mass_g'] == 18.61)
hand_total = 4 * 368.0 + 4 * 259.8 + 4 * 313.9 + 8 * 18.61
check('total mass 4 x 368.0 + 4 x 259.8 + 4 x 313.9 + 8 x 18.61 = 1472.0 + 1039.2 + 1255.6 + 148.88 = 3915.68 g; '
      'the 16 screws are excluded and named (catalogue ISO 7380-1 M8x12 mass_g -1, undetermined)',
      abs(hand_total - 3915.68) < 1e-9 and r1['mass_g'] == 3915.68 and len(r1['mass_undetermined']) == 16
      and V('iso7380-1-M8x12').mass_g == -1, extra=str(r1['mass_g']))
pl_ = {short(g(i, 'name')): json.loads(g(i, 'placement_json'))['origin'] for i in insts}
check('placements: cube-b00 centre (15, 15, 15) = P/2 in; beam-x-b0 starts at (30, 15, 15) = on the cube +X face; '
      'post-11 starts at (400 - 15, 300 - 15, 30) = (385, 285, 30)',
      pl_['cube-b00'] == [15.0, 15.0, 15.0] and pl_['beam-x-b0'] == [30, 15.0, 15.0]
      and pl_['post-11'] == [385.0, 285.0, 30])
arow = T['MechAssembly'][A1]
check("MechAssembly row: kind frame, generator open-frame, ground cube-b00, parameters_json = the hashed parameters",
      arow['kind'] == 'frame' and arow['generator'] == 'open-frame' and short(arow['ground_instance']) == 'cube-b00'
      and json.loads(arow['parameters_json']) == params1)

print('\n== mobility (mech-assembly-dof) and the corner cube finding ==')
cube_feat = feats('tslot-corner-cube-3030')
check('the seeded cube has features on +X and +Y only: screw-x (axis +X), screw-y (axis +Y), slot-key (face +X); '
      'nothing on +-Z (a two-way corner)',
      sorted(n.split(':')[-1] for n, f in cube_feat.items() if g(f, 'kind') in ('counterbore', 'key'))
      == ['screw-x', 'screw-y', 'slot-key']
      and json.loads(g(cube_feat['tslot-corner-cube-3030:slot-key'], 'dims_json'))['face'] == '+X')
d1 = assembly_dof(m, assembly=A1)
check('solver: 32 joints, 24 valid; the 8 invalid are the post ends, each naming the cube face +Z or -Z',
      d1.get('ok') and d1['joint_count'] == 32 and d1['valid_joint_count'] == 24 and len(d1['invalid_joints']) == 8
      and all(short(x['joint']).endswith(('+Z', '-Z')) and 'no counterbored screw hole and no key' in x['why']
              for x in d1['invalid_joints']), extra=str(d1.get('invalid_joints'))[:300])
check('bottom ring: beam-x-b0 is screw + key at both ends -> one rigid group {cube-b00, beam-x-b0, cube-b10} '
      '(ground); likewise {cube-b01, beam-x-b1, cube-b11}',
      sorted(short(x) for x in d1['instances'][A1 + '/part/cube-b00']['group']) == ['beam-x-b0', 'cube-b00', 'cube-b10']
      and sorted(short(x) for x in d1['instances'][A1 + '/part/cube-b11']['group']) == ['beam-x-b1', 'cube-b01', 'cube-b11'])
jc = joint_constraints(arow, m)
fr = sorted(short(j) for f in jc['friction'] for j in f['joints'])
check('friction-held (rz about ONE screw, no key on +Y): the 8 y-beam end screws cube-{b,t}{00,01,10,11}-+Y-screw',
      fr == sorted('cube-%s%s-+Y-screw' % (r, c) for r in 'bt' for c in ('00', '01', '10', '11')), extra=str(fr))
check('mobility hand count: the ground ring has 4 rigid groups (2 keyed x-groups, beam-y-b0, beam-y-b1) joined by '
      '4 friction-held edges; a spanning tree uses 3 of them, each 1 free axis -> 3 x 1 = 3; the 4th closes a loop '
      '(listed, not counted)', d1['assembly_mobility'] == 3 and len(d1['loops']) >= 1 and not d1['over_constrained'],
      extra=str(d1['assembly_mobility']))
U = {short(u['instance']): u for u in d1['under_constrained']}
check('under-constrained 17 = 5 in the ground ring (beam-y-b0, beam-y-b1, cube-b01, beam-x-b1, cube-b11: rz, '
      'friction-held) + 8 top-ring bodies not connected + 4 posts floating',
      len(U) == 17 and all(U[n]['free'] == ['rz'] and 'friction-held' in U[n]['why']
                           for n in ('beam-y-b0', 'beam-y-b1', 'cube-b01', 'beam-x-b1', 'cube-b11'))
      and all('not connected' in U[n]['why'] for n in U if n.endswith(('t0', 't1')) or n.startswith('cube-t'))
      and all('floating' in U['post-%s' % c]['why'] for c in ('00', '01', '10', '11')), extra=str(sorted(U)))
_parent = {g(i, 'name'): g(i, 'name') for i in insts if g(i, 'quantity_role') == 'body'}


def _find(x):
    while _parent[x] != x:
        x = _parent[x]
    return x


for j in joints:
    if g(j, 'valid'):
        _parent[_find(g(j, 'instance_a'))] = _find(g(j, 'instance_b'))
pieces = {}
for b_ in _parent:
    pieces.setdefault(_find(b_), []).append(short(b_))
check('so the frame the cube allows is NOT one structure: connected pieces over the valid joints = bottom ring '
      '(8 bodies) + top ring (8) + 4 loose posts = 6; rigid groups = 4 per ring + 4 posts = 12',
      sorted(len(v) for v in pieces.values()) == [1, 1, 1, 1, 8, 8] and len(d1['groups']) == 12
      and len(r1['unfastened']) == 8, extra=str(sorted(len(v) for v in pieces.values())))

# What would make it 0: a hypothetical feature set (NOT a cube design; corner_cube.py is unchanged): the same cube
# with a key on +Y, and a third counterbored screw hole + key on +Z.
hv = 'hypothetical-3way-keyed-3030'
T['MechPartVariant'][hv] = dict(vars(copy.deepcopy(V('tslot-corner-cube-3030'))) if not isinstance(
    V('tslot-corner-cube-3030'), dict) else copy.deepcopy(V('tslot-corner-cube-3030')), name=hv)
for n, f in list(cube_feat.items()):
    row = dict(vars(f)) if not isinstance(f, dict) else dict(f)
    T['MechFeature'][hv + ':' + n.split(':', 1)[1]] = dict(row, name=hv + ':' + n.split(':', 1)[1], variant_ref=hv)
key0 = dict(T['MechFeature'][hv + ':slot-key'])
T['MechFeature'][hv + ':key-y'] = dict(key0, name=hv + ':key-y', origin_json='[-12.5, 16.25, 0]',
                                       axis_json='[0.0, 1.0, 0.0]', dims_json=json.dumps(dict(face='+Y')))
T['MechFeature'][hv + ':key-z'] = dict(key0, name=hv + ':key-z', origin_json='[0, -12.5, 16.25]',
                                       axis_json='[0.0, 0.0, 1.0]', dims_json=json.dumps(dict(face='+Z')))
sz = dict(T['MechFeature'][hv + ':screw-x'])
T['MechFeature'][hv + ':screw-z'] = dict(sz, name=hv + ':screw-z', origin_json='[0, 0, 9.0]', axis_json='[0.0, 0.0, 1.0]')
rh = generate(m, generator='open-frame', cube_variant=hv, **F1)
dh = assembly_dof(m, assembly=rh['assembly'])
check('hypothetical three-way keyed cube (screw + key on +X, +Y, +Z; features only): each corner turns its +X/+Y/+Z '
      'to the three beams -> 8 x 3 = 24 screws, 8 x 3 x 2 = 48 joints, none invalid',
      rh.get('ok') and rh['counts']['screws'] == 24 and rh['counts']['joints'] == 48
      and rh['counts']['invalid_joints'] == 0, extra=str(rh.get('counts')))
check('... and every beam end is screw + key = a full fix: one rigid group of 20 bodies, mobility 0, nothing '
      'under-constrained', dh.get('ok') and dh['assembly_mobility'] == 0 and not dh['under_constrained']
      and len(dh['groups']) == 1 and len(dh['groups'][0]) == 20, extra=str(dh.get('assembly_mobility')))

print('\n== regenerate with width 500 ==')


def snapshot(asm):
    out = {}
    for cls in ('MechPartInstance', 'MechJoint'):
        out[cls] = {n: copy.deepcopy(r) for n, r in T[cls].items() if g(r, 'assembly_ref') == asm}
    out['MechAssembly'] = copy.deepcopy(T['MechAssembly'][asm])
    out['beams'] = {n: copy.deepcopy(r) for n, r in T['MechExtrusionBeam'].items() if n.startswith('pa-beam-')}
    out['variants'] = {v: copy.deepcopy(V(v)) for v in r1['beams'].values()}
    return out


snap1 = snapshot(A1)
r2 = generate(m, generator='open-frame', **dict(F1, width_mm=500))
A2 = r2['assembly']
check('width 500 -> a NEW assembly name (the parameter hash changed)', r2.get('ok') and r2['created'] and A2 != A1)
check('new beam lengths: L_x = 500 - 60 = 440; L_y = 300 - 60 = 240 and L_z = 350 - 60 = 290 unchanged',
      r2['beam_lengths_mm'] == {'x': 440.0, 'y': 240.0, 'z': 290.0})
check('the y and z beams reuse the same variants; the x beam is a new variant of length 440',
      r2['beams']['y'] == r1['beams']['y'] and r2['beams']['z'] == r1['beams']['z']
      and r2['beams']['x'] != r1['beams']['x'] and V(r2['beams']['x'])['length_mm'] == 440.0)
check('new x beam mass 400.9 x 440 x 2700 / 1e9 = 0.4763 kg = 476.3 g; total 3915.68 + 4 x (476.3 - 368.0) = '
      '3915.68 + 433.2 = 4348.88 g', V(r2['beams']['x'])['mass_g'] == 476.3 and r2['mass_g'] == 4348.88,
      extra=str(r2.get('mass_g')))
snap1_after = snapshot(A1)
check('the earlier assembly rows (1 MechAssembly, 36 instances, 32 joints), its beam rows and beam variants are '
      'unchanged', snap1_after['MechAssembly'] == snap1['MechAssembly']
      and snap1_after['MechPartInstance'] == snap1['MechPartInstance'] and snap1_after['MechJoint'] == snap1['MechJoint']
      and all(snap1_after['beams'][n] == b for n, b in snap1['beams'].items())
      and snap1_after['variants'] == snap1['variants'] and len(snap1['MechJoint']) == 32)
n_rows = sum(len(T[c]) for c in ('MechAssembly', 'MechPartInstance', 'MechJoint'))
again = generate(m, generator='open-frame', **F1)
check('the same parameters again -> the same name, created False, no row added',
      again['assembly'] == A1 and again['created'] is False
      and sum(len(T[c]) for c in ('MechAssembly', 'MechPartInstance', 'MechJoint')) == n_rows)
check('the width-500 frame has the same topology: mobility 3, 8 invalid post joints',
      assembly_dof(m, assembly=A2)['assembly_mobility'] == 3 and r2['counts']['invalid_joints'] == 8)

print('\n== assembly kinds ==')
check('ASSEMBLY_KINDS keeps the six earlier kinds in order and adds cubby, shelf_unit, cabinet (6 + 3 = 9)',
      ASSEMBLY_KINDS == ('desk', 'drawer_cassette', 'frame', 'clock_movement', 'printer', 'generic',
                         'cubby', 'shelf_unit', 'cabinet'))
check('MechAssembly(kind=cubby / shelf_unit / cabinet) keeps the kind; kind=wardrobe still falls back to generic',
      [MechAssembly(name='k', kind=k).kind for k in ('cubby', 'shelf_unit', 'cabinet', 'wardrobe')]
      == ['cubby', 'shelf_unit', 'cabinet', 'generic'])
rc = generate(m, generator='open-frame', kind='cubby', **F1)
rw = generate(m, generator='open-frame', kind='wardrobe', **F1)
rg = generate(m, generator='open-frame', kind='generic', **F1)
check('generator kind=cubby -> a cubby MechAssembly (new name, the kind is a parameter)',
      rc['kind'] == 'cubby' and T['MechAssembly'][rc['assembly']]['kind'] == 'cubby' and rc['assembly'] != A1)
check('generator kind=wardrobe -> generic, the same assembly as kind=generic, and the note names the fallback',
      rw['kind'] == 'generic' and rw['assembly'] == rg['assembly'] and 'became generic' in rw['notes'])

print('\n== refusals and the old builder API ==')
check('unknown generator refuses and lists the generators (sorted: cubby, open-frame, shelf-unit, solenoid-actuator; '
      'cubby and shelf-unit added by pfp-2 / pfp-3, solenoid-actuator by mpe-9)',
      generate(m, generator='nope')['suggestion']['evidence'] == ['cubby', 'open-frame', 'shelf-unit',
                                                                  'solenoid-actuator'])
small = generate(m, generator='open-frame', **dict(F1, height_mm=60))
check('height 60 = 2P leaves L_z = 0: refused, naming z', small['ok'] is False and "along z" in small['error'])
check('profile 25 has no profile + cube pair: refused with the sizes that exist (20, 30)',
      generate(m, generator='open-frame', **dict(F1, profile_mm=25))['suggestion']['evidence'] == [20, 30])
old = ParametricAssembly('legacy', 'Legacy')
old.part('a', 'drilled-plate', {'w': 1}, 'src', placement=(1, 2, 3), rotation_deg=90)
q = old.design['parts'][0]['placement']['rotation']
check('ParametricAssembly.part(rotation_deg=90) still gives [cos 45, 0, 0, sin 45] and registers the variant',
      all(abs(a - b) < 1e-12 for a, b in zip(q, [math.cos(math.pi / 4), 0, 0, math.sin(math.pi / 4)]))
      and len(old.variants) == 1 and old.roles == {'a': 'body'})

print('\n== existing variants unchanged ==')
after = {n: dict(vars(r)) for n, r in T['MechPartVariant'].items() if not isinstance(r, dict)}
check('all %d catalogue variants are byte-for-byte the rows they were before any run' % len(before),
      after == before and len(after) == len(SEED_PART_VARIANTS))

n_, ok = len(_results), sum(_results)
print('\n%d/%d checks passed' % (ok, n_))
if ok != n_:
    sys.exit(1)
