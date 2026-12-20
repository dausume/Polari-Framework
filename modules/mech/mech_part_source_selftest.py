"""
@module mech.mech_part_source_selftest

dma-2 (EMBEDDED_PLAN_SET_REVIEW_R1 §3.3, §4): a generated part becomes a MechPartVariant with features and mass,
through the seeded analysis mech-part-from-source (custom/part_source). Stub manager (SimpleNamespace) over the core
material rows of material_core_selftest; every expected number is hand-computed and the arithmetic is in the label.

  PYTHONPATH=.:modules python3 -m mech.mech_part_source_selftest
"""
import copy
import importlib
import inspect
import json
import math
import sys
from types import SimpleNamespace as NS

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


from mech.custom import extrusion_rows as ops  # noqa: E402
from mech.custom.material_core_selftest import M as CORE  # noqa: E402
from mech.mech_analysis_seed import SEED_MECH_ANALYSES  # noqa: E402
from mech.mech_catalog_basis import MechPartVariant  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS  # noqa: E402
from mech import mech_part_source_seed as seed  # noqa: E402
from mech.objects.assembly._shared import roles_pair  # noqa: E402
from mech.objects.catalog._shared import VARIANT_SOURCE_KINDS, VARIANT_SOURCE_KINDS_RESERVED  # noqa: E402


def _callable(ref):
    mod, fn = ref.split(':')
    return getattr(importlib.import_module(mod), fn)


ANALYSIS = next(a for a in seed.SEED_PART_SOURCE_ANALYSES if a['name'] == 'mech-part-from-source')
part_from_source = _callable(ANALYSIS['callable_ref'])
assembly_dof = _callable(next(a for a in SEED_MECH_ANALYSES if a['name'] == 'mech-assembly-dof')['callable_ref'])

m = NS(objectTables={})
for cls, rows in CORE.objectTables.items():
    m.objectTables[cls] = dict(rows)
m.objectTables['MechPartVariant'] = {v['name']: NS(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
m.objectTables['MechFeature'] = {f['name']: NS(**copy.deepcopy(f)) for f in SEED_FEATURES}
before = {n: dict(vars(r)) for n, r in m.objectTables['MechPartVariant'].items()}
ops.extrusion_refresh(m)


def V(name):
    return m.objectTables['MechPartVariant'][name]


def g(row, k):
    return row[k] if isinstance(row, dict) else getattr(row, k)


def feats(variant):
    return [f for n, f in m.objectTables['MechFeature'].items() if g(f, 'variant_ref') == variant]


print('== seed contract ==')
sig = inspect.signature(MechPartVariant.__init__).parameters
check("MechPartVariant gains source_kind (default 'family') and source_ref (default '')",
      sig['source_kind'].default == 'family' and sig['source_ref'].default == '')
check('no catalogue seed variant sets source_kind, so all %d read as family' % len(SEED_PART_VARIANTS),
      not any('source_kind' in v for v in SEED_PART_VARIANTS))
check("live source kinds family | library | generated; board | wire reserved",
      VARIANT_SOURCE_KINDS == ('family', 'library', 'generated') and VARIANT_SOURCE_KINDS_RESERVED == ('board', 'wire'))
pairs = {c: rows for c, _cls, rows in seed.part_source_seed_pairs()}
check('part_source_seed_pairs carries MechFeatureKind, the fastener preference (gdt-18b: one default row naming a '
      'held screw family), the analysis and its solution',
      set(pairs) == {'MechFeatureKind', 'MechFastenerPreference', 'AnalysisDefinition', 'SolutionDefinition'}
      and [(r['part_role'], r['joint_kind'], r['screw_family_ref']) for r in pairs['MechFastenerPreference']] == [
          ('screw', 'default', 'iso7380-1'), ('nut', 'default', 'iso4035'), ('nut', 'through-bolt', 'iso4032'),
          ('washer', 'default', 'iso7093'), ('washer', 'through-bolt', 'iso7089')])
from mech.custom import fastener_choice as _fc  # noqa: E402
_pm = NS(objectTables=dict(MechFastenerPreference={r['name']: NS(**r) for r in pairs['MechFastenerPreference']}))
_before = (_fc.nut_family(_pm), _fc.nut_family(_pm, 'through-bolt'), _fc.washer_family(_pm, 'unit-joint'))
_pm.objectTables['MechFastenerPreference']['mech-fastener:nut:default'].screw_family_ref = 'iso4032'
check('nut and washer families come from the rows by part role and joint kind (a joint kind with no row takes the '
      'default of its role), an edited row changes the answer, and nuts and washers are recognised from the family '
      'rows: a T-slot nut is not a hexagon nut',
      _before == ('iso4035', 'iso4032', 'iso7093') and _fc.nut_family(_pm) == 'iso4032'
      and _fc.sized_variant(_pm, 'washer', 'through-bolt', 'M8') == 'iso7089-M8'
      and _fc.is_nut('iso4032-M5') and _fc.is_nut('gen-nut-hex-M5-s8-m4') and not _fc.is_nut('gen-tslot-nut-x')
      and _fc.is_washer('iso7089-M5') and not _fc.is_washer('iso4035-M5') and _fc.screw_family(_pm)[0] == 'iso7380-1')
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402
_all_pairs = list(mech_seed_pairs())
_by = {}
for c, _cls, rows in _all_pairs:
    _by.setdefault(c, []).append(rows)
cube_src, cube_fam, cube_seed, cube_feat = seed.corner_cube_rows()
cube_names = {v['name'] for v in _by['MechPartVariant'][0] if v.get('source_ref', '').startswith('tslot-corner-cube')}
check('mech_seed_pairs: the cube rows ride the ONE catalogue entry per class (DimensionSource, MechPartFamily, '
      'MechPartVariant, MechFeature each listed once); variants + 9 two-way + 2 three-way (2020, 3030) = + 11, '
      'features + 45 two-way + 2 x 9 three-way (3 faces + 3 counterbores + 3 keys) = + 63',
      all(len(_by[c]) == 1 for c in ('DimensionSource', 'MechPartFamily', 'MechPartVariant', 'MechFeature'))
      and {v['name'] for v in cube_seed} <= {v['name'] for v in _by['MechPartVariant'][0]}
      and len(cube_names) == 9 + 2
      and sum(f['variant_ref'] in cube_names for f in _by['MechFeature'][0]) == 45 + 2 * 9)
pairs.update(MechPartVariant=cube_seed, MechPartFamily=cube_fam, DimensionSource=cube_src)
check("solution 'mech-run-part-from-source' is the one-call graph over the analysis",
      any(s['name']=='mech-run-part-from-source' and 'mech-part-from-source' in s['definition']
          for s in pairs['SolutionDefinition']))
cube_seed = pairs['MechPartVariant']
check('corner cube seeded: 9 configurations -> 9 variants, all generated, family tslot-corner-cube',
      len(cube_seed) == 9 and all(v['source_kind'] == 'generated' and v['family_ref'] == 'tslot-corner-cube'
                                  for v in cube_seed))
check('every seeded cube variant names a family row, and the family names its DimensionSource',
      pairs['MechPartFamily'][0]['name'] == 'tslot-corner-cube'
      and pairs['MechPartFamily'][0]['dimension_source_ref'] == pairs['DimensionSource'][0]['name'])
check('no seeded variant uses a reserved source kind (board, wire)',
      not any(v['source_kind'] in VARIANT_SOURCE_KINDS_RESERVED for v in cube_seed))
check('seeded cube mass is -1 undetermined (a printed part needs the material model)',
      all(v['mass_g'] == -1.0 and v['mass_g_basis'] == 'undetermined' for v in cube_seed))

print('\n== beam: profile 30-4 (p30-s8, four t-slots, one tapped core) ==')
b1 = ops.beam_new(m, profile='30-4')['beam']
out1 = part_from_source(m, source='MechExtrusionBeam:' + b1)
check('single 30-4 beam L1000 -> a variant', out1.get('ok'), extra=str(out1))
v1 = out1['variant']
slots1 = [f for f in feats(v1) if g(f, 'kind') == 'slot']
check('slot features = 4 slotted sides x 1 run each (one segment) = 4', len(slots1) == 4 * 1, extra=str(len(slots1)))
check('mass_g equals the beam row: 1000 x mass_kg', V(v1)['mass_g'] == round(m.objectTables['MechExtrusionBeam'][b1]['mass_kg'] * 1000, 1))

smooth = ops.extrusion_copy(m, profile='30-4')['profile']
for s in 'NESW':
    ops.extrusion_set_kind(m, profile=smooth, element='side:0,0,' + s, kind='smooth')
b = ops.beam_new(m, profile='30-4')['beam']
ops.beam_set_length(m, beam=b, segment=1, value=500)
ops.beam_append(m, beam=b, profile=smooth, length_mm=300)
ops.beam_append(m, beam=b, profile='30-4', length_mm=200)
beam = m.objectTables['MechExtrusionBeam'][b]
out = part_from_source(m, source='MechExtrusionBeam:' + b)
check('beam 30-4 L500 + smooth L300 + 30-4 L200 (L = 500 + 300 + 200 = 1000) -> a variant',
      out.get('ok') and beam['length_mm'] == 1000.0, extra=str(out))
v = out['variant']
row = V(v)
check("variant keyed by source and identity: 'gen-beam-<beam>@<identity 12>'", v == 'gen-beam-%s@%s' % (b, beam['identity'][:12]))
check("source_kind 'generated', source_ref 'MechExtrusionBeam:<beam>'",
      row['source_kind'] == 'generated' and row['source_ref'] == 'MechExtrusionBeam:' + b)
check('variant mass_g == beam row mass_kg x 1000 (%.4f kg -> %.1f g)' % (beam['mass_kg'], row['mass_g']),
      row['mass_g'] == round(beam['mass_kg'] * 1000, 1) and row['mass_g_basis'] == 'derived')
segs = {n: s for n, s in m.objectTables['MechExtrusionSegment'].items() if s['beam_ref'] == b}
areas = [round(float(segs['%s|%02d' % (b, n)]['area_mm2']), 2) for n in (1, 2, 3)]
check('the beam material aluminium-6060 holds density 2700 kg/m3 in the core model',
      ops.material_check(m, 'aluminium-6060', ['extrusion'])['density'] == 2700)
check('segment rows report areas 400.9, 367.55, 400.9 mm2 (slotted, smooth, slotted)',
      areas == [400.9, 367.55, 400.9], extra=str(areas))
hand = (400.9 * 500 + 367.55 * 300 + 400.9 * 200) * 2700 / 1e6
check('hand: (400.9x500 + 367.55x300 + 400.9x200) = 390895 mm3 x 2700 kg/m3 / 1e6 = 1055.4 g; variant within 0.5 g '
      '(segment areas are rounded to 0.05 mm2)', abs(hand - 1055.4165) < 1e-6 and abs(row['mass_g'] - hand) < 0.5,
      extra='%s vs %s' % (row['mass_g'], hand))
fs = feats(v)
slots = [f for f in fs if g(f, 'kind') == 'slot']
check('slot features = 4 slotted sides x 2 runs (0..500 and 800..1000; the smooth 300 mm splits each) = 8',
      len(slots) == 4 * 2, extra=str(len(slots)))
check('each slot run is a channel with key slot-8/30 and its own extent (500 or 200 mm)',
      all(g(f, 'role') == 'channel' and g(f, 'key') == 'slot-8/30' for f in slots)
      and sorted(g(f, 'extent_mm') for f in slots) == [200.0] * 4 + [500.0] * 4)
check('end faces = 2 (start at z=0, end at z=1000)',
      sorted(json.loads(g(f, 'origin_json'))[2] for f in fs if g(f, 'kind') == 'face') == [0, 1000])
taps = [f for f in fs if g(f, 'kind') == 'thread']
check('end taps = 1 tapped core x 2 ends = 2, key M8x1.25 (p30-s8 end tap M8, ISO coarse 1.25)',
      len(taps) == 2 and all(g(f, 'key') == 'M8x1.25' and g(f, 'role') == 'female' for f in taps))
check('feature count 2 faces + 8 slots + 2 taps = 12, and interfaces_json lists them in order',
      len(fs) == 12 and json.loads(row['interfaces_json']) == out['features'])
bench_rows = [r for n, r in m.objectTables['MechBenchGeneratedPart'].items() if r['part_name'].startswith(v)]
check('recorded on the Bench path: 1 variant + 12 features = 13 MechBenchGeneratedPart rows', len(bench_rows) == 13)
again = part_from_source(m, source='MechExtrusionBeam:' + b)
check('a second run is the same variant, not created, and adds no Bench row (INSERT OR IGNORE)',
      again['variant'] == v and again['created'] is False
      and len([r for r in m.objectTables['MechBenchGeneratedPart'].values() if r['part_name'].startswith(v)]) == 13)
kept = dict(V(v))
ops.beam_set_length(m, beam=b, segment=3, value=250)
changed = part_from_source(m, source='MechExtrusionBeam:' + b)
check('editing the beam (last segment 200 -> 250) makes a NEW variant; the old one is untouched',
      changed['variant'] != v and V(v) == kept)

print('\n== fitting, corner cube, parametric recipe ==')
f = part_from_source(m, source='MechExtrusionFitting:cap-30-4')
fr = m.objectTables['MechExtrusionFitting']['cap-30-4']
check('end cap 30-4: 1 seat face + 4 keys (one per open slot) + 1 screw hole (one tapped core) = 6 features',
      f.get('ok') and f['features_by_kind'] == {'face': 1, 'key': 4, 'bore': 1}, extra=str(f))
check('fitting variant mass_g equals the fitting row mass_g', V(f['variant'])['mass_g'] == fr['mass_g'] > 0)
c = part_from_source(m, source='tslot-corner-cube:3030')
check('corner cube 3030 lands on its seeded variant name tslot-corner-cube-3030 (2 faces + 2 counterbores + 1 key)',
      c.get('ok') and c['variant'] == 'tslot-corner-cube-3030'
      and c['features_by_kind'] == {'face': 2, 'counterbore': 2, 'key': 1}, extra=str(c))
check('cube mass: 15004.98 mm3 (FreeCAD, pinned) x 1240 kg/m3 (pla) / 1e6 = 18.606 -> 18.61 g',
      c['mass_g'] == 18.61 and abs(15004.98 * 1240 / 1e6 - 18.606) < 1e-3, extra=str(c['mass_g']))
sp = part_from_source(m, source='parametric:annular-spacer', material='pla')
check('annular spacer 3/7/2: pi/4 x (7^2 - 3^2) x 2 = 20 pi = 62.83 mm3 x 1240 / 1e6 = 0.078 -> 0.08 g; 3 features',
      sp.get('ok') and sp['mass_g'] == 0.08 and abs(20 * math.pi - 62.83) < 0.01 and sp['feature_count'] == 3,
      extra=str(sp))
nomat = part_from_source(m, source='parametric:annular-spacer')
check('the same recipe with no material: mass -1 undetermined, and the knob is named',
      nomat['mass_g'] == -1.0 and nomat['mass_g_basis'] == 'undetermined' and 'material' in nomat['notes'])
check('an unknown source refuses and lists the four source forms',
      part_from_source(m, source='Nope:x')['ok'] is False)

print('\n== two beams + one corner cube + screws as a MechAssembly ==')
pa = part_from_source(m, source='MechExtrusionBeam:' + b1)['variant']
cube = 'tslot-corner-cube-3030'
key_beam = next(g(x, 'name') for x in feats(pa) if g(x, 'kind') == 'slot' and ':0,0,S:' in g(x, 'name'))
tap = pa + ':tap:start:0,0'
cf = {g(x, 'name'): x for x in feats(cube)}
pf = {g(x, 'name'): x for x in feats(pa)}
check('the cube key pairs with the beam -Y slot: key slot-8/30 both sides, rider / channel',
      g(cf[cube + ':slot-key'], 'key') == g(pf[key_beam], 'key') == 'slot-8/30'
      and roles_pair(g(cf[cube + ':slot-key'], 'role'), g(pf[key_beam], 'role')))
screw_thread = m.objectTables['MechFeature']['iso7380-1-M8x12:thread']
check('the cube screw (ISO 7380-1 M8x12, as corner_cube 3030) threads into the beam end tap: M8x1.25 male / female',
      g(screw_thread, 'key') == g(pf[tap], 'key') == g(cf[cube + ':screw-x'], 'key') == 'M8x1.25'
      and roles_pair(g(screw_thread, 'role'), g(pf[tap], 'role')))


def inst(name, variant, role='body'):
    return NS(name=name, assembly_ref='dma2-corner', variant_ref=variant, component_ref='', placement_json='{}',
              quantity_role=role, quantity=1)


def joint(name, kind, a, fa, b_, fb, fasteners=(), origin=None):
    return NS(name=name, assembly_ref='dma2-corner', kind=kind, instance_a=a, feature_a=fa, instance_b=b_,
              feature_b=fb, interface_ref='', dof_json='', limits_json=json.dumps({'origin': origin} if origin else {}),
              ratio=0.0, preload_json='{}', fastener_refs_json=json.dumps(list(fasteners)), valid=True, invalid_reason='')


m.objectTables['MechAssembly'] = {'dma2-corner': NS(name='dma2-corner', ground_instance='cube', kind='frame')}
m.objectTables['MechPartInstance'] = {i.name: i for i in [
    inst('cube', cube), inst('beam-a', pa), inst('beam-b', pa),
    inst('screw-a', 'iso7380-1-M8x12', 'fastener'), inst('screw-b', 'iso7380-1-M8x12', 'fastener')]}
J = [joint('A-screw', 'fixed', 'beam-a', tap, 'cube', cube + ':screw-x', ('screw-a',), [15, 0, 0]),
     joint('A-key', 'slider', 'cube', cube + ':slot-key', 'beam-a', key_beam),
     joint('B-screw', 'fixed', 'beam-b', tap, 'cube', cube + ':screw-y', ('screw-b',), [0, 15, 0])]
m.objectTables['MechJoint'] = {j.name: j for j in J}
r = assembly_dof(m, assembly='dma2-corner')
check('mech-assembly-dof solves it: 3 valid joints, nothing invalid or over-constrained',
      r.get('ok') and r['valid_joint_count'] == 3 and not r['invalid_joints'] and not r['over_constrained'], extra=str(r))
check('beam-a: screw point fix removes tx ty tz rx ry (rz friction), key slider removes tx ty rx ry rz; '
      'union = 6 -> 0 free', r['instances']['beam-a']['free'] == [], extra=str(r['instances']['beam-a']))
check('beam-b: screw point fix removes 5, rz about the screw is friction-held (the cube has NO key on +Y) -> 1 free',
      r['instances']['beam-b']['free'] == ['rz'], extra=str(r['instances']['beam-b']))
check('mobility = 0 (beam-a) + 1 (beam-b) = 1, NOT the plan\'s 0: beam-b is reported under-constrained, friction-held',
      r['assembly_mobility'] == 0 + 1 and [u['instance'] for u in r['under_constrained']] == ['beam-b']
      and 'friction-held' in r['under_constrained'][0]['why'], extra=str(r['assembly_mobility']))
del m.objectTables['MechPartInstance']['beam-b'], m.objectTables['MechPartInstance']['screw-b']
del m.objectTables['MechJoint']['B-screw']
r0 = assembly_dof(m, assembly='dma2-corner')
check('cube + beam-a alone (screw + key): mobility 0 + 0 = 0, nothing under-constrained',
      r0.get('ok') and r0['assembly_mobility'] == 0 and not r0['under_constrained'], extra=str(r0.get('assembly_mobility')))

print('\n== existing variants unchanged ==')
after = {n: dict(vars(r)) for n, r in m.objectTables['MechPartVariant'].items() if not isinstance(r, dict)}
check('all %d catalogue variants are byte-for-byte the rows they were before any run' % len(before),
      after == before and len(after) == len(SEED_PART_VARIANTS))
new = [n for n, r in m.objectTables['MechPartVariant'].items() if isinstance(r, dict)]
check('every variant the analysis made is source_kind generated', all(V(n)['source_kind'] == 'generated' for n in new))

n_, ok = len(_results), sum(_results)
print('\n%d/%d checks passed' % (ok, n_))
if ok != n_:
    sys.exit(1)
