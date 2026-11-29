"""
@module mech.mech_corner3_selftest

The three-way T-slot corner cube (custom/families/corner_cube_3way.py, a NEW design) and the open-frame generator's
corner='three-way' option. Stub manager (SimpleNamespace) over the core material rows of material_core_selftest, as
mech_furniture_selftest; every expected number is hand-computed and the arithmetic is in the label.

The FreeCAD probe (custom/freecad/corner3_probe.py, `~/opt/freecad/bin/freecadcmd <it>`) is NOT run here: this test
passes without FreeCAD. It asserts the probe's recorded results (custom/families/corner_cube_3way_probe.py), which
the probe regenerates, and that the record is of the current build (same build identity).

  PYTHONPATH=.:modules python3 -m mech.mech_corner3_selftest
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
from mech.custom import part_source as ps  # noqa: E402
from mech.custom.families import corner_cube as cc  # noqa: E402
from mech.custom.families import corner_cube_3way as c3  # noqa: E402
from mech.custom.families.extrusion_lattice import SYSTEMS  # noqa: E402
from mech.custom.material_core_selftest import M as CORE  # noqa: E402
from mech.mech_analysis_seed import SEED_MECH_ANALYSES  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_FAMILIES, SEED_PART_VARIANTS  # noqa: E402
from mech import mech_part_source_seed as pss  # noqa: E402
from mech.mech_furniture_seed import SEED_FURNITURE_ANALYSES  # noqa: E402


def _callable(ref):
    mod, fn = ref.split(':')
    return getattr(importlib.import_module(mod), fn)


part_from_source = _callable(next(a for a in pss.SEED_PART_SOURCE_ANALYSES
                                  if a['name'] == 'mech-part-from-source')['callable_ref'])
generate = _callable(next(a for a in SEED_FURNITURE_ANALYSES if a['name'] == 'mech-parametric-assembly')['callable_ref'])
assembly_dof = _callable(next(a for a in SEED_MECH_ANALYSES if a['name'] == 'mech-assembly-dof')['callable_ref'])

m = NS(objectTables={})
for cls, rows in CORE.objectTables.items():
    m.objectTables[cls] = dict(rows)
m.objectTables['MechPartVariant'] = {v['name']: NS(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
m.objectTables['MechFeature'] = {f['name']: NS(**copy.deepcopy(f)) for f in SEED_FEATURES}
ops.extrusion_refresh(m)
T = m.objectTables


def g(row, k, d=None):
    return row.get(k, d) if isinstance(row, dict) else getattr(row, k, d)


def V(name):
    return T['MechPartVariant'][name]


def short(name):
    return name.rsplit('/', 1)[-1]


print('== two-way cube untouched (snapshot taken before this slice) ==')
#: sha256 of json.dumps(corner_cube_rows(), sort_keys=True) and of corner_cube.definitions(), taken 2026-11-28
#: before the three-way cube existed.
TWO_WAY_ROWS_SHA = '37845993aec039776835f95b684aaefee4ccb5b4cc8a4361ace0d8fc77559eff'
TWO_WAY_DEFS_SHA = 'f9a953b54f4231cbb142587bfdb5666a99af21de46d3d0f685959ca64b0a3aa5'
rows2 = json.dumps(pss.corner_cube_rows(), sort_keys=True)
check('corner_cube_rows() (1 source, 1 family, 9 variants, 45 features) is byte-identical to the snapshot',
      hashlib.sha256(rows2.encode()).hexdigest() == TWO_WAY_ROWS_SHA and len(rows2) == 44521)
check('corner_cube.definitions() (configurations, FIXED, generator) is byte-identical to the snapshot',
      hashlib.sha256(json.dumps(cc.definitions(), sort_keys=True).encode()).hexdigest() == TWO_WAY_DEFS_SHA)
check('two-way pinned volumes unchanged: 2020 3474.42, 3030 15004.98 (9 entries)',
      ps.CUBE_NATIVE_VOLUME_MM3['2020'] == ('e7b9882d218ce20bcfef6d60', 3474.42)
      and ps.CUBE_NATIVE_VOLUME_MM3['3030'] == ('285d571675320685495f54bb', 15004.98)
      and len(ps.CUBE_NATIVE_VOLUME_MM3) == 9)

print('\n== the layout rule (corner_cube_3way.fit) ==')
fam = next(f for f in SEED_PART_FAMILIES if f['name'] == 'iso7380-1')
cat = json.loads(fam['dimension_table_json'])
check('screw dimensions are the catalogue ISO 7380-1 rows: M5 dk 9.5 k 2.75 s 3.05 da 5.7; M8 dk 14 k 4.4 s 5.05 da 9.2',
      all(c3.screw_dims(s)[a] == cat[s][b] for s in ('M5', 'M8') for a, b in (('dk', 'dk'), ('k', 'k'), ('s', 's_mean'),
                                                                               ('da', 'da')))
      and (cat['M5']['dk'], cat['M5']['k'], cat['M8']['dk'], cat['M8']['k']) == (9.5, 2.75, 14, 4.4))
cfg = c3.configurations()
r20, r30 = cfg['2020'], cfg['3030']
check('seeded sizes: exactly 2020 (lattice p20-s6) and 3030 (p30-s8)', sorted(cfg) == ['2020', '3030']
      and (r20['lattice_system'], r30['lattice_system']) == ('p20-s6', 'p30-s8'))
check('the screw is the beam end tap: p20-s6 end tap M5, p30-s8 end tap M8',
      (r20['screw'], r30['screw']) == (SYSTEMS['p20-s6']['end_tap'], SYSTEMS['p30-s8']['end_tap']) == ('M5', 'M8'))
check('2020 seat wall: limit P/2 - k - dk/2 - gap = 10 - 2.75 - 4.75 - 0.5 = 2.0; two-way linear wall 2.4; '
      'minimum 0.375 x 5 = 1.875 -> wall = min(max(2.4, 1.875), 2.0) = 2.0',
      abs(10 - 2.75 - 4.75 - 0.5 - 2.0) < 1e-12 and r20['seat_wall_mm'] == 2.0)
check('2020: seat plane at 10 - 2.0 = 8.0; head top at 8.0 - 2.75 = 5.25 = neighbour head radius 4.75 + 0.5',
      r20['head_gap_mm'] == 0.5 and 10 - r20['seat_wall_mm'] - 2.75 == 5.25)
check('2020 screw: shortest M5 length (catalogue 8..50) >= wall + 1.0 d = 2.0 + 5 = 7 -> M5x8; engagement 8 - 2 = 6.0 '
      '(1.2 d)', r20['screw_length_mm'] == 8.0 and r20['thread_engagement_mm'] == 6.0)
check('3030 seat wall: limit 15 - 4.4 - 7 - 0.5 = 3.1; linear 3.0; minimum 0.375 x 8 = 3.0 -> 3.0; head gap '
      '15 - 3 - 4.4 - 7 = 0.6', r30['seat_wall_mm'] == 3.0 and r30['head_gap_mm'] == 0.6)
check('3030 screw: shortest M8 length (12..80) >= 3.0 + 8 = 11 -> M8x12; engagement 12 - 3 = 9.0',
      r30['screw_length_mm'] == 12.0 and r30['thread_engagement_mm'] == 9.0)
check('counterbore = dk + 1.0: 9.5 + 1 = 10.5 and 14 + 1 = 15; clearance ISO 273 fine 5.3 and 8.4',
      (r20['counterbore_mm'], r30['counterbore_mm'], r20['clearance_mm'], r30['clearance_mm']) == (10.5, 15.0, 5.3, 8.4))
check('seat chamfer clears the underhead fillet: 5.3/2 + 0.3 = 2.95 >= 5.7/2 = 2.85; 8.4/2 + 0.6 = 4.8 >= 9.2/2 = 4.6',
      r20['hole_chamfer_mm'] == 0.3 and r30['hole_chamfer_mm'] == 0.6)
check('key width = slot opening - 0.4: 6 - 0.4 = 5.6 (p20-s6), 8 - 0.4 = 7.6 (p30-s8); key reach 4.5 < slot depth 6 / 9',
      (r20['key_width_mm'], r30['key_width_mm']) == (5.6, 7.6)
      and (r20['slot_width_mm'], r30['slot_width_mm']) == (6.0, 8.0) and 4.5 < 6.0 < 9.0)
ft = c3.fit_table()
check('does NOT fit at 2020 with M6 (the two-way source screw): limit 10 - 3.3 - 5.25 - 0.5 = 0.95 < 0.375 x 6 = 2.25',
      ft['2020-m6']['ok'] is False and 'heads collide' in ft['2020-m6']['problems'][0]
      and abs(10 - 3.3 - 5.25 - 0.5 - 0.95) < 1e-12)
check('does NOT fit at 4040 slot 10 with M12: limit 20 - 6.6 - 10.5 - 0.5 = 2.4 < 0.375 x 12 = 4.5',
      ft['4040-s10']['ok'] is False and abs(20 - 6.6 - 10.5 - 0.5 - 2.4) < 1e-12)
check('fits by the rule but NOT seeded (no probe run): 3030-s6, 4040-s8 (gap 20 - 3.6 - 4.4 - 7 = 5.0), 4545 and 5050 '
      '(M12, wall 4.5)', all(ft[k]['ok'] and not ft[k]['seeded'] for k in ('3030-s6', '4040-s8', '4545', '5050'))
      and ft['4040-s8']['head_gap_mm'] == 5.0 and ft['4545']['seat_wall_mm'] == ft['5050']['seat_wall_mm'] == 4.5
      and [k for k, v in ft.items() if v['seeded']] == ['2020', '3030'])
check('every row is a new design, never a source claim (status derived, new_design True, source names Polari)',
      all(r['status'] == 'derived' and r['new_design'] is True and r['source'].startswith('Polari design')
          for r in cfg.values()))

print('\n== the built cube: features ==')
D = {k: c3.build(c3.FAMILY, dict(units='mm', configuration=k), emit_equations=False) for k in cfg}
for k, d in D.items():
    kinds = [f['kind'] for f in d['features']]
    check('%s: 3 counterbored holes + 3 keys + 3 mating faces = 9 features' % k,
          kinds.count('counterbored-clearance-hole') == 3 and kinds.count('anti-rotation-key') == 3
          and kinds.count('mating-face') == 3 and len(kinds) == 9)
d20 = D['2020']
F = {f['id']: f for f in d20['features']}
check('keys: +X toward -Y, +Y toward -Z, +Z toward -X (cyclic, no two keys touch)',
      [(F['key-' + a]['face'], F['key-' + a]['side']) for a in 'xyz'] == [('+X', '-Y'), ('+Y', '-Z'), ('+Z', '-X')])
check('2020 key-x origin (10 + 2.5/2, -10 + (0.5 + 4.5)/2, 0) = (11.25, -7.5, 0)', F['key-x']['origin_mm'] == [11.25, -7.5, 0.0])
check('screws: seat at 8.0 on each axis, driven from the opposite back face; order z (-Z), x (-X), y (-Y)',
      [(F['screw-' + a]['seat_origin_mm'], F['screw-' + a]['access_from'], F['screw-' + a]['order']) for a in 'xyz']
      == [([8.0, 0.0, 0.0], '-X', 2), ([0.0, 8.0, 0.0], '-Y', 3), ([0.0, 0.0, 8.0], '-Z', 1)])
check('the cube is never a source claim: coverage new-design, source_equivalence False',
      d20['coverage']['kind'] == 'new-design' and d20['coverage']['source_equivalence'] is False)
check('build identities differ between sizes and from every two-way identity',
      D['2020']['identity'] != D['3030']['identity']
      and not {D[k]['identity'][:24] for k in D} & {v[0] for v in ps.CUBE_NATIVE_VOLUME_MM3.values()})
eq = c3.build(c3.FAMILY, dict(units='mm', configuration='3030'))
check('the existing equation emitter accepts the rows (field ref emitted)', eq['math_bundle'].get('field_ref', '').endswith('field'))
bad = []
for p in (dict(units='mm', configuration='2020-m6'), dict(units='mm', configuration='2020', overrides={}),
          dict(units='in', configuration='2020')):
    try:
        c3.build(c3.FAMILY, p, emit_equations=False)
        bad.append(p)
    except ValueError:
        pass
check('refused: an unseeded configuration (2020-m6), overrides (none allowed), non-mm units', not bad, extra=str(bad))

print('\n== the FreeCAD probe record (custom/families/corner_cube_3way_probe.py) ==')
from mech.custom.families.corner_cube_3way_probe import RECORD as rec  # noqa: E402
check('recorded by FreeCAD 1.1.4 on 2026-11-28, tolerance 1e-6 mm3, no failures',
      rec['engine_version'] == '1.1.4' and rec['date'] == '2026-11-28' and rec['tolerance_mm3'] == 1e-6
      and rec['failures'] == [] and sorted(rec['sizes']) == ['2020', '3030'])
check('the record is of the CURRENT build: recorded identities = build identities[:24]',
      all(rec['sizes'][k]['identity'] == D[k]['identity'][:24] for k in D))
check('the record\'s fit table is the current rule', rec['fit_table'] == json.loads(json.dumps(ft)))
TOL = rec['tolerance_mm3']
for k, (L_head_gap, bore, d_, eng, s_) in {'2020': (0.5, 4.2, 5.0, 6.0, 3.05), '3030': (0.6, 6.8, 8.0, 9.0, 5.05)}.items():
    s = rec['sizes'][k]
    P = cfg[k]['profile_mm']
    check('%s: one valid solid; pinned volume = the probe volume %.2f mm3 under the same identity' % (k, s['volume_mm3']),
          s['valid'] and s['solids'] == 1 and ps.CUBE3_NATIVE_VOLUME_MM3[k] == (s['identity'], s['volume_mm3']))
    check('%s: bounding box -P/2 .. P/2 + 2.5 (key depth) = %g .. %g on every axis' % (k, -P / 2, P / 2 + 2.5),
          s['bbox_mm'] == [-P / 2, P / 2 + 2.5] * 3)
    check('%s: screws pairwise common() = 0; closest gap = sqrt 2 x head gap %g = %.4f (head rims meet at 45 deg)'
          % (k, L_head_gap, math.sqrt(2) * L_head_gap),
          all(v['common_mm3'] <= TOL and abs(v['gap_mm'] - round(math.sqrt(2) * L_head_gap, 4)) < 1e-4
              for v in s['screw_pairs'].values()) and len(s['screw_pairs']) == 3)
    check('%s: each screw common() with the cube = 0 (plain clearance hole, %g > %g)' % (k, cfg[k]['clearance_mm'], d_),
          all(v['common_mm3'] <= TOL for v in s['screw_vs_cube'].values()))
    hand = math.pi / 4 * (d_ ** 2 - bore ** 2) * eng
    check('%s: each screw meets only its own beam, in the tapped bore: pi/4 x (%g^2 - %g^2) x %g = %.4f mm3' % (
          k, d_, bore, eng, hand),
          all(abs(s['screw_vs_beams'][a][a] - hand) < 1e-3 and all(s['screw_vs_beams'][a][b] <= TOL for b in 'xyz' if b != a)
              for a in 'xyz'))
    e = 2 * s_ / math.sqrt(3)
    check('%s: hex key %.4f mm (2 x %g / sqrt 3, circumscribed), straight from each head to 100 mm past the back face, '
          'misses the cube, the other two screws and all three beams; so does each screw\'s insertion sweep' % (k, e, s_),
          all(abs(x['hex_key_diameter_mm'] - round(e, 4)) < 1e-4 and x['key_vs_cube_mm3'] <= TOL
              and x['key_vs_all_other_screws_mm3'] <= TOL and x['key_vs_beams_mm3'] <= TOL
              and x['insert_sweep_vs_cube_mm3'] <= TOL and x['insert_sweep_vs_all_other_screws_mm3'] <= TOL
              and x['insert_sweep_vs_other_beams_mm3'] <= TOL for x in s['access'])
          and [(x['screw'], x['access_from']) for x in s['access']] == [('screw-z', '-Z'), ('screw-x', '-X'), ('screw-y', '-Y')])
    kw = cfg[k]['key_width_mm']
    check('%s: keys fit their slots: width %g < opening %g; cube common() with each beam = 0; B-rep gap = (%g - %g)/2 = %.1f'
          % (k, kw, cfg[k]['slot_width_mm'], cfg[k]['slot_width_mm'], kw, (cfg[k]['slot_width_mm'] - kw) / 2),
          all(v['key_vs_own_beam_mm3'] <= TOL and v['brep_gap_to_own_beam_mm'] == round((cfg[k]['slot_width_mm'] - kw) / 2, 4)
              for v in s['keys'].values()) and all(v <= TOL for v in s['cube_vs_beams_mm3'].values()))
    pr = s['print']
    sb = cfg[k]['bed_setback_mm']
    check('%s print on the (-,-,-) flat: bed triangle sqrt3/2 x %g^2 = %.2f mm2; flat faces lean asin(1/sqrt3) = 35.26 deg'
          % (k, sb, math.sqrt(3) / 2 * sb ** 2),
          abs(pr['bed_area_mm2'] - math.sqrt(3) / 2 * sb ** 2) < 0.01 and pr['bed_faces'] == 1
          and abs(pr['worst_plane_deg'] - math.degrees(math.asin(1 / math.sqrt(3)))) < 0.01)
    bores = [v for n, v in pr['over_45'].items() if n.startswith('Cylinder')]
    cones = [v for n, v in pr['over_45'].items() if n.startswith('Cone')]
    check('%s: over 45 deg only on the round bores (worst acos(1/sqrt3) = 54.74 deg) and the 3 seat-chamfer cones '
          '(80.26 deg, %.1f mm2); nothing else' % (k, sum(c['area_over_45_mm2'] for c in cones)),
          set(n.split()[0] for n in pr['over_45']) == {'Cylinder', 'Cone'}
          and all(abs(b['worst_deg'] - math.degrees(math.acos(1 / math.sqrt(3)))) < 0.02 for b in bores)
          and all(c['faces'] == 3 and c['worst_deg'] < 81 for c in cones))

print('\n== catalogue rows: seeded and through mech-part-from-source ==')
src3, fam3, var3, feat3 = pss.corner_cube3_rows()
check('corner_cube3_rows: 1 DimensionSource, 1 family tslot-corner-cube-3way, 2 variants, 2 x 9 = 18 features',
      len(src3) == 1 and [f['name'] for f in fam3] == ['tslot-corner-cube-3way'] and len(var3) == 2 and len(feat3) == 18)
check('seeded variants: generated, family tslot-corner-cube-3way, seeded mass -1 undetermined',
      all(v['source_kind'] == 'generated' and v['family_ref'] == c3.FAMILY and v['mass_g'] == -1.0 for v in var3)
      and [v['name'] for v in var3] == ['tslot-corner-cube-3way-2020', 'tslot-corner-cube-3way-3030'])
from mech.mech_part_source_seed import SEED_MECH_FEATURE_KINDS  # noqa: E402
check('every three-way feature kind (face, counterbore, key) has a MechFeatureKind row',
      {f['kind'] for f in feat3} == {'face', 'counterbore', 'key'} <= {k['name'] for k in SEED_MECH_FEATURE_KINDS})
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402
by = {}
for c, _k, rows in mech_seed_pairs():
    by.setdefault(c, []).append(rows)
check('mech_seed_pairs: still one entry per catalogue class, now carrying the three-way rows too',
      all(len(by[c]) == 1 for c in ('DimensionSource', 'MechPartFamily', 'MechPartVariant', 'MechFeature'))
      and {v['name'] for v in var3} <= {v['name'] for v in by['MechPartVariant'][0]}
      and c3.FAMILY in {f['name'] for f in by['MechPartFamily'][0]})
for k, vol, mass in (('2020', 4875.61, 6.05), ('3030', 16926.35, 20.99)):
    out = part_from_source(m, source='tslot-corner-cube-3way:' + k)
    check('part-from-source %s -> tslot-corner-cube-3way-%s: 3 faces + 3 counterbores + 3 keys' % (k, k),
          out.get('ok') and out['variant'] == 'tslot-corner-cube-3way-' + k
          and out['features_by_kind'] == {'face': 3, 'counterbore': 3, 'key': 3}, extra=str(out)[:300])
    check('%s mass: %.2f mm3 (FreeCAD, pinned) x 1240 kg/m3 (pla) / 1e6 = %.4f -> %.2f g' % (k, vol, vol * 1240 / 1e6, mass),
          out['mass_g'] == mass and round(vol * 1240 / 1e6, 2) == mass and out['mass_g_basis'] == 'derived',
          extra=str(out.get('mass_g')))
    seeded = next(v for v in var3 if v['name'] == out['variant'])
    check('%s: the run lands on the seeded row (same features; only mass filled)' % k,
          json.loads(V(out['variant'])['interfaces_json']) == json.loads(seeded['interfaces_json'])
          and {a: b for a, b in V(out['variant']).items() if a not in ('mass_g', 'mass_g_basis', 'notes')}
          == {a: b for a, b in seeded.items() if a not in ('mass_g', 'mass_g_basis', 'notes')})
cf = {g(f, 'name').split(':', 1)[1]: f for f in T['MechFeature'].values()
      if g(f, 'variant_ref') == 'tslot-corner-cube-3way-3030'}
check('3030 counterbores carry key M8x1.25 (the p30-s8 end tap thread) and the keys slot-8/30 (the beam slot key)',
      all(g(cf['screw-' + a], 'key') == 'M8x1.25' for a in 'xyz') and all(g(cf['key-' + a], 'key') == 'slot-8/30' for a in 'xyz'))
nope = part_from_source(m, source='tslot-corner-cube-3way:2020-m6')
check('an unseeded size refuses, lists the seeded ones and names why the others do not fit',
      nope['ok'] is False and nope['suggestion']['evidence'] == ['2020', '3030']
      and '2020-m6' in nope['suggestion']['not_seeded'] and '4040-s10' in nope['suggestion']['not_seeded'])

print('\n== open frame 400 x 300 x 350, profile 30, corner three-way ==')
F1 = dict(width_mm=400, depth_mm=300, height_mm=350, profile_mm=30)
r3 = generate(m, generator='open-frame', corner='three-way', **F1)
check('open-frame corner=three-way -> ok, created', r3.get('ok') and r3['created'], extra=str(r3)[:300])
A3 = r3['assembly']
check('beam lengths unchanged in form: the cube is still side P flush with the outer faces, L = outer - 2P: '
      '400 - 60 = 340, 300 - 60 = 240, 350 - 60 = 290', r3['beam_lengths_mm'] == {'x': 340.0, 'y': 240.0, 'z': 290.0})
insts = [i for i in T['MechPartInstance'].values() if g(i, 'assembly_ref') == A3]
joints = [j for j in T['MechJoint'].values() if g(j, 'assembly_ref') == A3]
byv = {}
for i in insts:
    byv[g(i, 'variant_ref')] = byv.get(g(i, 'variant_ref'), 0) + 1
check('parts: 12 beams, 8 cubes tslot-corner-cube-3way-3030, 8 x 3 = 24 screws iso7380-1-M8x12; 12 + 8 + 24 = 44',
      sum(byv[r3['beams'][a]] for a in 'xyz') == 12 and byv['tslot-corner-cube-3way-3030'] == 8
      and byv['iso7380-1-M8x12'] == 24 and len(insts) == 44 and r3['counts']['screws'] == 24)
check('joints: 8 cubes x 3 beam ends x (1 screw + 1 key) = 48; invalid 0; 24 sliders',
      len(joints) == 48 and not any(not g(j, 'valid') for j in joints) and r3['counts']['invalid_joints'] == 0
      and sum(g(j, 'kind') == 'slider' for j in joints) == 24 and r3['unfastened'] == [])
d3 = assembly_dof(m, assembly=A3)
check('hand count: 12 + 8 = 20 bodies. Every beam end is a screw (removes tx ty tz rx ry) + a key slider (removes '
      'tx ty rx ry rz): union = all 6, a full fix. 24 full fixes join the 20 bodies into 1 rigid group (a spanning tree '
      'needs 19; 24 - 19 = 5 close loops inside the group); the group holds the ground cube -> mobility 0',
      d3.get('ok') and d3['assembly_mobility'] == 0 and len(d3['groups']) == 1 and len(d3['groups'][0]) == 20
      and not d3['under_constrained'] and not d3['invalid_joints'] and d3['valid_joint_count'] == 48,
      extra=str({k: d3.get(k) for k in ('assembly_mobility', 'under_constrained')})[:300])
check('mass: 4 x 368.0 + 4 x 259.8 + 4 x 313.9 + 8 x 20.99 = 1472.0 + 1039.2 + 1255.6 + 167.92 = 3934.72 g '
      '(24 screws undetermined, excluded)', r3['mass_g'] == 3934.72 and len(r3['mass_undetermined']) == 24
      and abs(4 * 368.0 + 4 * 259.8 + 4 * 313.9 + 8 * 20.99 - 3934.72) < 1e-9, extra=str(r3.get('mass_g')))
check("parameters carry corner='three-way', so the name is a new hash; corner is in the result",
      r3['parameters']['corner'] == 'three-way' and r3['corner'] == 'three-way'
      and json.loads(T['MechAssembly'][A3]['parameters_json'])['corner'] == 'three-way')
pl = {short(g(i, 'name')): (json.loads(g(i, 'placement_json'))['origin'], g(i, 'variant_ref')) for i in insts}
check('cube-b00 at (15, 15, 15); its z screw seats at 15 + 12 = 27 on the post axis (the cube needs no turn there)',
      pl['cube-b00'][0] == [15.0, 15.0, 15.0] and pl['screw-b00-z'][0] == [15.0, 15.0, 27.0])
r20 = generate(m, generator='open-frame', corner='three-way', **dict(F1, profile_mm=20))
d20f = assembly_dof(m, assembly=r20['assembly'])
check('profile 20, three-way: beams 20x20-4 (end tap M5), cube 3way-2020, screws iso7380-1-M5x8; L = 400 - 40 = 360, '
      '300 - 40 = 260, 350 - 40 = 310; 24 screws, 0 invalid, mobility 0',
      r20.get('ok') and r20['cube'] == 'tslot-corner-cube-3way-2020' and r20['screw'] == 'iso7380-1-M5x8'
      and r20['beam_lengths_mm'] == {'x': 360.0, 'y': 260.0, 'z': 310.0} and r20['counts']['screws'] == 24
      and r20['counts']['invalid_joints'] == 0 and d20f['assembly_mobility'] == 0 and len(d20f['groups']) == 1,
      extra=str({k: r20.get(k) for k in ('error', 'counts')}))
check("unknown corner refuses and lists the corners (two cubes + the bracket corner slice's 'bracket' = 3)",
      generate(m, generator='open-frame', corner='four-way', **F1)
      ['suggestion']['evidence'] == ['bracket', 'three-way', 'two-way'])

print('\n== the two-way frame is unchanged ==')
r2 = generate(m, generator='open-frame', **F1)
params2 = dict(generator='open-frame', generator_version='pfp-1b-open-frame-1', width_mm=400.0, depth_mm=300.0,
               height_mm=350.0, profile_mm=30, kind='frame', beam_material='', cube_variant='')
check('default (no corner) -> the same name as before this slice: sha256 over the 9 earlier parameters, no corner key',
      r2['assembly'] == 'pa-open-frame@' + hashlib.sha256(json.dumps(params2, sort_keys=True, separators=(',', ':'))
                                                          .encode()).hexdigest()[:12] and 'corner' not in r2['parameters'])
r2b = generate(m, generator='open-frame', corner='two-way', **F1)
check("corner='two-way' spelled out is the same assembly (created False)", r2b['assembly'] == r2['assembly']
      and r2b['created'] is False)
d2 = assembly_dof(m, assembly=r2['assembly'])
check('two-way result unchanged: cube tslot-corner-cube-3030, 16 screws, 8 invalid post joints, mobility 3',
      r2['cube'] == 'tslot-corner-cube-3030' and r2['counts']['screws'] == 16 and r2['counts']['invalid_joints'] == 8
      and d2['assembly_mobility'] == 3, extra=str((r2['counts'], d2.get('assembly_mobility'))))
check('the three-way and two-way assemblies are different rows (different names)', A3 != r2['assembly'])

print('\n== FreeCAD was not needed ==')
check('the selftest imported no FreeCAD module (the probe is a separate script)',
      not any(k == 'FreeCAD' or k.startswith('FreeCAD.') or k == 'Part' for k in sys.modules))

n_, ok = len(_results), sum(_results)
print('\n%d/%d checks passed' % (ok, n_))
if ok != n_:
    sys.exit(1)
