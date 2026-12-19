"""
@module mech.mech_bracket_frame_selftest

Bracket corner (EMBEDDED_PLAN_SET_REVIEW_R1 §8; Dustin 2026-11-28: the box-frame corner two ways, "so we have two
structural options"): the open-frame generator's corner='bracket' option (custom/frame_brackets.py), the
corner-bracket recipe (parametric_parts, a NEW design), and the comparison analysis mech-frame-corner-comparison
(custom/frame_corner_compare.py). Stub manager (SimpleNamespace) over the core material rows of
material_core_selftest, as mech_corner3_selftest; every expected number is hand-computed and the arithmetic is in the
label.

The FreeCAD probe (custom/freecad/corner_bracket_probe.py, `~/opt/freecad/bin/freecadcmd <it>`) is NOT run here: this
test passes without FreeCAD. It asserts the probe's recorded results (custom/families/corner_bracket_probe.py) and
that the record is of the current recipe (same revision).

A HYPOTHETICAL T-nut row (test-only, never seeded, not a catalogue claim) is added to a SEPARATE stub manager to show
what the generator does once a T-nut that fits the lattice slot exists; the real-row results are asserted first and
on their own.

  PYTHONPATH=.:modules python3 -m mech.mech_bracket_frame_selftest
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
from mech.custom import frame_brackets as fb  # noqa: E402
from mech.custom import parametric_parts as pp  # noqa: E402
from mech.custom.families.extrusion_lattice import SYSTEMS  # noqa: E402
from mech.custom.material_core_selftest import M as CORE  # noqa: E402
from mech.mech_analysis_seed import SEED_MECH_ANALYSES  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS  # noqa: E402
from mech.mech_furniture_seed import SEED_FURNITURE_ANALYSES  # noqa: E402
from mech import mech_frame_corner_seed as seed  # noqa: E402


def _callable(ref):
    mod, fn = ref.split(':')
    return getattr(importlib.import_module(mod), fn)


generate = _callable(next(a for a in SEED_FURNITURE_ANALYSES if a['name'] == 'mech-parametric-assembly')['callable_ref'])
assembly_dof = _callable(next(a for a in SEED_MECH_ANALYSES if a['name'] == 'mech-assembly-dof')['callable_ref'])
compare = _callable(next(a for a in seed.SEED_FRAME_CORNER_ANALYSES
                         if a['name'] == 'mech-frame-corner-comparison')['callable_ref'])


def _manager():
    mm = NS(objectTables={})
    for cls, rows in CORE.objectTables.items():
        mm.objectTables[cls] = dict(rows)
    mm.objectTables['MechPartVariant'] = {v['name']: NS(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
    mm.objectTables['MechFeature'] = {f['name']: NS(**copy.deepcopy(f)) for f in SEED_FEATURES}
    ops.extrusion_refresh(mm)
    return mm


m = _manager()
T = m.objectTables
before_v = {v['name']: dict(vars(T['MechPartVariant'][v['name']])) for v in SEED_PART_VARIANTS}
before_f = {f['name']: dict(vars(T['MechFeature'][f['name']])) for f in SEED_FEATURES}


def g(row, k, d=None):
    return row.get(k, d) if isinstance(row, dict) else getattr(row, k, d)


def short(name):
    return name.rsplit('/', 1)[-1]


def rows_of(mm, assembly):
    insts = {short(g(i, 'name')): i for i in mm.objectTables['MechPartInstance'].values()
             if g(i, 'assembly_ref') == assembly}
    joints = {short(g(j, 'name')): j for j in mm.objectTables['MechJoint'].values() if g(j, 'assembly_ref') == assembly}
    return insts, joints


print('== seed contract ==')
pairs = {c: rows for c, _k, rows in seed.frame_corner_seed_pairs()}
check('frame_corner_seed_pairs: one AnalysisDefinition mech-frame-corner-comparison and its one-call solution '
      'mech-run-frame-corner-comparison', [a['name'] for a in pairs['AnalysisDefinition']] == ['mech-frame-corner-comparison']
      and [s['name'] for s in pairs['SolutionDefinition']] == ['mech-run-frame-corner-comparison'])
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402
_all = list(mech_seed_pairs())
check('mech_seed_pairs carries the comparison exactly once; the catalogue classes still once each',
      sum(1 for c, _k, rows in _all if c == 'AnalysisDefinition'
          and any(r['name'] == 'mech-frame-corner-comparison' for r in rows)) == 1
      and all(sum(1 for c, _k, _r in _all if c == k) == 1
              for k in ('DimensionSource', 'MechPartFamily', 'MechPartVariant', 'MechFeature')))
check('mech_analysis_seed is untouched: still 12 analyses (9 + the 3 mech-parametric-* door reads, 2026-12-09), not the comparison',
      len(SEED_MECH_ANALYSES) == 12 and not any(a['name'] == 'mech-frame-corner-comparison' for a in SEED_MECH_ANALYSES))

print('\n== the corner-bracket recipe (parametric_parts, a new design) ==')
check('family_schemas: corner-bracket appended after shelf-bracket (8 earlier + 1 = 9), then the flat-printable '
      'slot\'s tslot-nut-sloped (9 + 1 = 10), then mpm-4\'s angle-section (10 + 1 = 11), then voron steel\'s '
      'hex-nut-carrier (11 + 1 = 12)',
      [s['id'] for s in pp.family_schemas()][-6:] == ['panel', 'shelf-bracket', 'corner-bracket', 'tslot-nut-sloped',
                                                      'angle-section', 'hex-nut-carrier']
      and len(pp.family_schemas()) == 12 and pp.FAMILY_GENERATORS['corner-bracket'] == 'compact-corner-bracket-1')
sys30 = dict(SYSTEMS['p30-s8'], name='p30-s8')
sys20 = dict(SYSTEMS['p20-s6'], name='p20-s6')
h6, h5 = fb.screw_head(m, 'M6'), fb.screw_head(m, 'M5')
check('screw heads are the catalogue ISO 7380-1 rows: M6 dk 10.5 k 3.3 s 4.05; M5 dk 9.5 k 2.75 s 3.05',
      (h6['dk'], h6['k'], h6['s'], h5['dk'], h5['k'], h5['s']) == (10.5, 3.3, 4.05, 9.5, 2.75, 3.05))
rec30, der30 = fb.design(30, sys30, h6)
rec20, der20 = fb.design(20, sys20, h5)
p30, p20 = rec30['parameters'], rec20['parameters']
check('30 design: t = d = 6; width = 30 - 2 x 1.5 = 27; hole = ISO 273 medium M6 = 6.6; hole 1 = t + k + dk/2 + 0.5 = '
      '6 + 3.3 + 5.25 + 0.5 = 15.05; pitch = P = 30; leg = 15.05 + 30 + 5.25 + 1 = 51.3; no tab',
      (p30['thickness_mm'], p30['width_mm'], p30['hole_diameter_mm'], p30['hole_pitch_mm'], p30['tab_depth_mm'])
      == (6.0, 27.0, 6.6, 30.0, 0.0) and abs(p30['hole_first_mm'] - 15.05) < 1e-9
      and abs(p30['leg_a_mm'] - 51.3) < 1e-9 and p30['leg_a_mm'] == p30['leg_b_mm'], extra=str(p30))
check('20 design: t = 5; width = 20 - 2 x 1 = 18; hole M5 medium 5.5; hole 1 = 5 + 2.75 + 4.75 + 0.5 = 13; pitch 20; '
      'leg = 13 + 20 + 4.75 + 1 = 38.75',
      (p20['thickness_mm'], p20['width_mm'], p20['hole_diameter_mm'], p20['hole_first_mm'], p20['hole_pitch_mm'],
       p20['leg_a_mm']) == (5.0, 18.0, 5.5, 13.0, 20.0, 38.75), extra=str(p20))
check('the recipe default IS the 30 design (same revision)', pp.revision(rec30) ==
      pp.revision(next(s['default'] for s in pp.family_schemas() if s['id'] == 'corner-bracket')))
V30 = 6 * 27 * (51.3 + 51.3 - 6) - 4 * math.pi / 4 * 6.6 ** 2 * 6
check('closed-form volume 30: t w (a + b - t) - 4 pi/4 d^2 t = 6 x 27 x 96.6 - pi x 43.56 x 6 = 15649.2 - 821.0866 = '
      '14828.1134 mm3', abs(pp.closed_form_volume(rec30) - V30) < 1e-9 and abs(V30 - 14828.1134) < 1e-4)
tab05 = copy.deepcopy(rec30)
tab05['parameters'].update(tab_width_mm=7.6, tab_depth_mm=0.5)
V30t = V30 + 0.5 * 7.6 * (51.3 + 51.3) - 4 * math.pi / 4 * 6.6 ** 2 * 0.5
check('with a 0.5 mm tab 7.6 wide: + td tw (a + b) - 4 pi/4 d^2 td = + 389.88 - 68.4239 = 15149.5695 mm3',
      abs(pp.closed_form_volume(tab05) - V30t) < 1e-9 and abs(V30t - 15149.5695) < 1e-4)
c30 = pp.compile_recipe(rec30)
ct = pp.compile_recipe(tab05)
check('interfaces: 2 mount faces + 4 holes (+ 2 slot tabs with a tab); holes on X = 0 at 15.05 and 45.05 on each leg',
      [i['id'] for i in c30['interfaces']] == ['leg-a-mount', 'leg-b-mount', 'hole-a1', 'hole-a2', 'hole-b1', 'hole-b2']
      and [i['id'] for i in ct['interfaces']][-2:] == ['tab-a', 'tab-b']
      and [i['origin_mm'] for i in c30['interfaces'][2:]] == [[0, 0, 15.05], [0, 0, 45.05], [0, 15.05, 0], [0, 45.05, 0]])
bad = []
for k, v in (('hole_first_mm', 9.0), ('hole_pitch_mm', 6.0), ('leg_a_mm', 48.0), ('tab_width_mm', 5.0)):
    r = copy.deepcopy(tab05)
    r['parameters'][k] = v
    try:
        pp.normalize(r)
        bad.append(k)
    except ValueError:
        pass
check('refused: hole 1 into the other leg (9 - 3.3 - 6 < 0.01), holes touching (pitch 6 < d 6.6), hole 2 past the '
      'leg end (15.05 + 30 + 3.3 > 48), a tab narrower than the hole (5 < 6.6)', not bad, extra=str(bad))

print('\n== the FreeCAD probe record (custom/families/corner_bracket_probe.py) ==')
from mech.custom.families.corner_bracket_probe import RECORD as rec  # noqa: E402
check('recorded by FreeCAD 1.1.4 on 2026-11-28, tolerance 1e-6 mm3, no failures, 4 cases (20, 30, each without and '
      'with a 1.5 mm tab)', rec['engine_version'] == '1.1.4' and rec['date'] == '2026-11-28'
      and rec['tolerance_mm3'] == 1e-6 and rec['failures'] == [] and sorted(rec['cases']) == ['20', '20-tab1.5', '30',
                                                                                              '30-tab1.5'])
for key, P, sysd, head in (('30', 30, sys30, h6), ('20', 20, sys20, h5)):
    for tab in (0.0, 1.5):
        k = key + ('-tab1.5' if tab else '')
        r_ = fb.design(P, sysd, head, tab)[0]
        c = rec['cases'][k]
        check('%s: the record is of the CURRENT recipe (revision[:24]); one valid solid; FreeCAD volume = closed form '
              '%.4f mm3' % (k, pp.closed_form_volume(r_)),
              c['revision'] == pp.compile_recipe(r_)['revision'][:24] and c['valid'] and c['solids'] == 1
              and abs(c['volume_mm3'] - pp.closed_form_volume(r_)) < 1e-3)
for key, sysd, head, L, t in (('30', sys30, h6, 14.0, 6.0), ('20', sys20, h5, 10.0, 5.0)):
    c = rec['cases'][key]
    check('%s: screws at the longest length with the tip off the slot floor: L <= t + depth = %g + %g -> %s x %g '
          '(tip %g deep < %g)' % (key, t, sysd['slot_depth_mm'], head['size'], L, L - t, sysd['slot_depth_mm']),
          c['screw']['L'] == L and c['screw']['tip_depth_mm'] == L - t)
    check('%s: post, rail and bracket pairwise common() = 0; every screw common() with the bracket, post and rail = 0'
          % key, all(v == 0 or v <= 1e-6 for kk, v in c['beams'].items() if kk.endswith('_mm3'))
          and all(v <= 1e-6 for v in c['screw_vs_bracket_mm3'].values())
          and all(x <= 1e-6 for v in c['screw_vs_beams_mm3'].values() for x in v.values()))
    check('%s: the two corner heads (hole-a1, hole-b1) clear: gap sqrt 2 x 0.5 = 0.7071 (each stands t + k off its '
          'leg; hole 1 sits 0.5 beyond that); the in-line heads on a leg 30/20 - dk apart' % key,
          c['screw_pairs']['hole-a1|hole-b1']['gap_mm'] == 0.7071
          and all(v['common_mm3'] <= 1e-6 for v in c['screw_pairs'].values())
          and c['screw_pairs']['hole-a1|hole-a2']['gap_mm'] == round(float(key) - head['dk'], 4))
    check('%s: hex key (2 x %g / sqrt 3 = %.4f) straight out 100 mm and each insertion sweep miss the bracket, the other '
          'screws and both beams' % (key, head['s'], 2 * head['s'] / math.sqrt(3)),
          all(all(x <= 1e-6 for kk, x in v.items() if kk.endswith('_mm3'))
              and abs(v['hex_key_diameter_mm'] - round(2 * head['s'] / math.sqrt(3), 4)) < 1e-4
              for v in c['access'].values()))
    ct_ = rec['cases'][key + '-tab1.5']['tabs']
    check('%s tab: width = opening - 0.4 = %g; common() with its beam 0; B-rep gap (%g - %g)/2 = 0.2' % (
          key, sysd['slot_opening_mm'] - 0.4, sysd['slot_opening_mm'], sysd['slot_opening_mm'] - 0.4),
          all(v['vs_beam_mm3'] <= 1e-6 and v['brep_gap_mm'] == 0.2 for v in ct_.values()) and len(ct_) == 2)

print('\n== which bracket: the catalogue, checked from its rows ==')
cat30, cat20 = fb.catalogue_fit(m, 30, sys30), fb.catalogue_fit(m, 20, sys20)
check('30: no catalogue bracket fits (all 4 refused). bracket-corner-40: leg 35 > 30, M8 not in what slot-B8/30 takes '
      '(M4, M5, M6), hole 8.4 < ISO 273 medium 9; bracket-corner-20: series 20',
      sorted(cat30) == ['bracket-corner-20', 'bracket-corner-40', 'bracket-inner-20', 'bracket-inner-40']
      and all(cat30.values())
      and any('leg width 35' in x for x in cat30['bracket-corner-40'])
      and any('M8 screw/nut' in x for x in cat30['bracket-corner-40'])
      and any('hole 8.4 mm is below the ISO 273 medium clearance 9' in x for x in cat30['bracket-corner-40'])
      and any('series 20' in x for x in cat30['bracket-corner-20']))
check('20: bracket-corner-20 matches the series and the face (20 <= 20) but its hole 4.4 < ISO 273 medium 4.5 for M4 '
      'and it has 1 screw per leg (a pivot); bracket-inner-20 rides inside the slot (integrated grub) and its leg '
      '10 x 3.7 hits the 45 deg flank: 2 + 3.7 + 5 = 10.7 > 6 + 3 = 9',
      len(cat20['bracket-corner-20']) == 2 and 'hole 4.4' in cat20['bracket-corner-20'][0]
      and '1 screw per leg' in cat20['bracket-corner-20'][1]
      and any('10.7 > 9' in x for x in cat20['bracket-inner-20']) and all(cat20.values()))

print('\n== what the screws thread into: the T-nut rows against the lattice slot ==')
tn30 = {c['variant']: c for c in fb.tnut_candidates(m, sys30)}
check('p30-s8 slot (opening 8, lip 2, depth 9, undercut 16.5): the two 8 mm T-nut rows, neither fits',
      sorted(tn30) == ['tnut-sliding-slot8-M6', 'tnut-sliding-slot8-M8'] and not any(c['ok'] for c in tn30.values()))
check('tnut-sliding-slot8-M8 (ball): M8 is not one an 8 mm opening at 30 pitch takes (M4, M5, M6); body corner '
      '2 + 6.7 + 13.5/2 = 15.45 > 9 + 8/2 = 13 (body 13.5 <= 16.5 and 6.7 <= 9 - 2 = 7 do fit)',
      len(tn30['tnut-sliding-slot8-M8']['problems']) == 2
      and 'takes M4, M5, M6' in tn30['tnut-sliding-slot8-M8']['problems'][0]
      and '= 15.45 > ' in tn30['tnut-sliding-slot8-M8']['problems'][1])
check('tnut-sliding-slot8-M6: body 18.6 > undercut 16.5; corner 2 + 6.6 + 9.3 = 17.9 > 13 (M6 itself is allowed)',
      len(tn30['tnut-sliding-slot8-M6']['problems']) == 2
      and 'body 18.6 mm wider than the 16.5 mm undercut' in tn30['tnut-sliding-slot8-M6']['problems'][0]
      and '= 17.9 > ' in tn30['tnut-sliding-slot8-M6']['problems'][1])
tn20 = {c['variant']: c for c in fb.tnut_candidates(m, sys20)}
check('p20-s6 slot (opening 6, lip 2, depth 6, undercut 12; flank limit 6 + 3 = 9): all five 6 mm rows fit every other '
      'check but hit the flank: sliding M3 2 + 3 + 5 = 10, M4 / M5 2 + 3.7 + 5 = 10.7, hammer M3 2 + 2.75 + 5 = 9.75, '
      'M4 2 + 3.25 + 5 = 10.25',
      {k: (v['flank_mm']['corner'], v['flank_mm']['limit'], len(v['problems'])) for k, v in tn20.items()}
      == {'tnut-sliding-slot6-M3': (10.0, 9.0, 1), 'tnut-sliding-slot6-M4': (10.7, 9.0, 1),
          'tnut-sliding-slot6-M5': (10.7, 9.0, 1), 'tnut-hammer-slot6-M3': (9.75, 9.0, 1),
          'tnut-hammer-slot6-M4': (10.25, 9.0, 1)}
      and all('45 deg undercut flank' in v['problems'][0] for v in tn20.values()),
      extra=str({k: v['problems'] for k, v in tn20.items()})[:400])

print('\n== open frame 400 x 300 x 350, profile 30, corner bracket (the real rows) ==')
F1 = dict(width_mm=400, depth_mm=300, height_mm=350, profile_mm=30)
rb = generate(m, generator='open-frame', corner='bracket', **F1)
check('open-frame corner=bracket -> ok, created; the bracket is the corner-bracket recipe (new design)',
      rb.get('ok') and rb['created'] and rb['bracket_source'].startswith('recipe corner-bracket')
      and rb['bracket'].startswith('gen-corner-bracket@'), extra=str(rb)[:300])
AB = rb['assembly']
check('beam lengths: posts full height L_post = H = 350; rails between the post faces L_x = 400 - 2 x 30 = 340, '
      'L_y = 300 - 2 x 30 = 240', rb['beam_lengths_mm'] == {'x': 340.0, 'y': 240.0, 'z': 350.0})
IB, JB = rows_of(m, AB)
byv = {}
for i in IB.values():
    byv[g(i, 'variant_ref')] = byv.get(g(i, 'variant_ref'), 0) + 1
check('parts: 4 posts + 4 x-rails + 4 y-rails = 12 beams; 8 corners x 2 rail ends = 16 brackets; 0 screws and 0 T-nuts '
      'placed (none can be fastened); 12 + 16 = 28 instances',
      [byv[rb['beams'][a]] for a in 'xyz'] == [4, 4, 4] and byv[rb['bracket']] == 16 and len(IB) == 28
      and rb['counts']['screws'] == 0 and rb['counts']['tnuts'] == 0
      and not any(g(i, 'quantity_role') == 'fastener' for i in IB.values()))
check('needed: 16 brackets x 2 legs x 2 screws = 64 screws and 64 T-nuts; written as 64 joints, ALL invalid, each with '
      'the reason (no catalogue T-nut fits the p30-s8 slot)',
      rb['fastening']['required'] == {'screws': 64, 'tnuts': 64} and len(JB) == 64
      and all(not g(j, 'valid') and g(j, 'invalid_reason').startswith('no catalogue T-nut fits the p30-s8 slot')
              for j in JB.values()) and rb['counts']['invalid_joints'] == 64 and len(rb['unfastened']) == 64
      and rb['fastening']['threads_into'].startswith('nothing'))
mb = T['MechPartVariant'][rb['bracket']]
check('bracket mass 14828.1134 mm3 x 1240 kg/m3 (pla) / 1e6 = 18.3869 -> 18.39 g',
      g(mb, 'mass_g') == 18.39 and round(V30 * 1240 / 1e6, 2) == 18.39)
check('frame mass: 4 x 368.0 + 4 x 259.8 + 4 x 378.9 + 16 x 18.39 = 1472.0 + 1039.2 + 1515.6 + 294.24 = 4321.04 g; no '
      'part of unknown mass placed (the 128 missing fasteners are in neither number)',
      rb['mass_g'] == 4321.04 and rb['mass_undetermined'] == []
      and abs(4 * 368.0 + 4 * 259.8 + 4 * 378.9 + 16 * 18.39 - 4321.04) < 1e-9, extra=str(rb.get('mass_g')))
db = assembly_dof(m, assembly=AB)
check('mobility hand count: no valid joint, so 28 bodies stay 28 rigid groups; the ground post-00 is reached, nothing '
      'else; the solver counts mobility 0 over the reached part and lists the other 27 bodies as floating (27 x 6 = 162 '
      'free DOF it does not add); 64 invalid joints; no friction-held joint',
      db['ok'] and db['assembly_mobility'] == 0 and len(db['groups']) == 28 and len(db['invalid_joints']) == 64
      and len(db['under_constrained']) == 27
      and all('floating' in u['why'] for u in db['under_constrained']), extra=str(db.get('assembly_mobility')))
pl = {k: (json.loads(g(i, 'placement_json'))['origin'], g(i, 'variant_ref')) for k, i in IB.items()}
check('placements: post-00 at (15, 15, 0) (full height from the floor); beam-x-b0 starts at x = P = 30; '
      'bracket-b00-x at the corner line (30, 15, 30); bracket-t11-y at (400 - 15, 300 - 30, 350 - 30) = (385, 270, 320)',
      pl['post-00'][0] == [15.0, 15.0, 0.0] and pl['beam-x-b0'][0] == [30.0, 15.0, 15.0]
      and pl['bracket-b00-x'][0] == [30.0, 15.0, 30.0] and pl['bracket-t11-y'][0] == [385.0, 270.0, 320.0])
j1, j2 = JB['bracket-b00-x-post-hole-a1'], JB['bracket-b00-x-rail-hole-b1']
check('joint geometry: the post-leg hole 1 sits on the post +X face at (30, 15, 30 + 15.05) in the post E slot; the '
      'rail-leg hole 1 on the rail top at (30 + 15.05, 15, 30) in the rail W slot (rail local -X = assembly +Z)',
      json.loads(g(j1, 'limits_json'))['origin'] == [30.0, 15.0, 45.05] and g(j1, 'feature_b').endswith(':slot:0,0,E:0')
      and short(g(j1, 'instance_b')) == 'post-00'
      and json.loads(g(j2, 'limits_json'))['origin'] == [45.05, 15.0, 30.0] and g(j2, 'feature_b').endswith(':slot:0,0,W:0')
      and short(g(j2, 'instance_b')) == 'beam-x-b0')
check('assembly order: the rail T-nuts slide in before the rail goes between two posts; post nuts from the post ends',
      'BEFORE the rail goes between two posts' in rb['assembly_order'][0] and 'post' in rb['assembly_order'][1])
check("parameters carry corner='bracket' and what was chosen from the rows (resolved bracket, no T-nut, no screw)",
      rb['parameters']['corner'] == 'bracket' and rb['parameters']['resolved'] == dict(bracket=rb['bracket'], tnut='',
                                                                                         screw=''))
rb2 = generate(m, generator='open-frame', corner='bracket', **F1)
check('the same parameters again -> the same assembly, created False', rb2['assembly'] == AB and rb2['created'] is False)

print('\n== profile 20, corner bracket (the real rows) ==')
r20 = generate(m, generator='open-frame', corner='bracket', **dict(F1, profile_mm=20))
check('profile 20: recipe bracket (M5, 38.75 legs); L_post 350, L_x = 400 - 40 = 360, L_y = 300 - 40 = 260; 64 invalid '
      'joints (no 6 mm T-nut row clears the flank)',
      r20.get('ok') and r20['bracket_source'].startswith('recipe') and r20['beam_lengths_mm'] == {
          'x': 360.0, 'y': 260.0, 'z': 350.0} and r20['counts']['invalid_joints'] == 64
      and r20['fastening']['problems'][0].startswith('no catalogue T-nut fits the p20-s6 slot'), extra=str(r20)[:300])
check('profile 20 mass: bracket 6049.8341 mm3 x 1240 / 1e6 = 7.50 g; 4 x 176.1 + 4 x 127.2 + 4 x 171.2 + 16 x 7.5 = '
      '704.4 + 508.8 + 684.8 + 120.0 = 2018.0 g', r20['mass_g'] == 2018.0
      and round(pp.closed_form_volume(rec20) * 1240 / 1e6, 2) == 7.5
      and abs(pp.closed_form_volume(rec20) - (5 * 18 * (38.75 * 2 - 5) - math.pi * 5.5 ** 2 * 5)) < 1e-9)

print('\n== refusals ==')
check("unknown corner refuses and lists all three", generate(m, generator='open-frame', corner='four-way', **F1)
      ['suggestion']['evidence'] == ['bracket', 'three-way', 'two-way'])
check("cube_variant with corner='bracket' refuses (it has no cube)", generate(
      m, generator='open-frame', corner='bracket', cube_variant='tslot-corner-cube-3030', **F1)['ok'] is False)
low = generate(m, generator='open-frame', corner='bracket', **dict(F1, height_mm=160))
check('height 160 refuses: the post brackets meet unless H >= 2 x (P + leg) = 2 x (30 + 51.3) = 162.6',
      low['ok'] is False and '162.6' in low['error'])
check('screws_per_leg 3 refuses (two holes per leg)', generate(m, generator='open-frame', corner='bracket',
                                                               screws_per_leg=3, **F1)['ok'] is False)

print('\n== HYPOTHETICAL: once a T-nut row that fits exists (test-only row, separate manager, never seeded) ==')
m2 = _manager()
HV = 'test-hypothetical-tnut-slot8-M6'
m2.objectTables['MechPartVariant'][HV] = NS(
    name=HV, family_ref='tnut-sliding', size_key='slot8-M6', designation='HYPOTHETICAL test-only T-nut', mass_g=-1.0,
    dims_json=json.dumps(dict(d=6, P=1.0, slot_w=8, series=30, thickness=5.0, height=6.5, length=16, width_bottom=11.0,
                              width_top=8, ball=0)),
    axis_values_json=json.dumps(dict(thread='M6', slot_type='B8', insertion='slide')),
    interfaces_json=json.dumps([HV + ':thread', HV + ':slot']), notes='HYPOTHETICAL: not a catalogue row')
for tag, kind, key, role, ext in (('thread', 'thread', 'M6x1', 'female', 6.5), ('slot', 'slot', 'slot-B8/30', 'rider', 16)):
    m2.objectTables['MechFeature'][HV + ':' + tag] = NS(name=HV + ':' + tag, variant_ref=HV, kind=kind, key=key, role=role,
                                                        origin_json='[0, 0, 0]', axis_json='[0, 0, 1]', extent_mm=ext,
                                                        dims_json='{}')
fit = fb.tnut_fit(m2.objectTables['MechPartVariant'][HV], sys30)
check('the hypothetical M6 nut fits by every check: M6 allowed; stem 8 <= 8; body 11 <= 16.5; 5 <= 9 - 2 = 7; stem '
      '6.5 - 5 = 1.5 <= lip 2; corner 2 + 5 + 5.5 = 12.5 <= 13', fit['ok'] and fit['stem_mm'] == 1.5, extra=str(fit))
rh = generate(m2, generator='open-frame', corner='bracket', **F1)
AH = rh['assembly']
check('the generator picks it; screw = shortest ISO 7380-1 M6 in [t + lip + nut thickness, t + depth] = [6 + 2 + 5, '
      '6 + 9] = [13, 15] (catalogue 10, 12, 14, 16 ...) -> M6x14; two 16 mm nuts fit end to end at the 30 mm pitch',
      rh['tnut'] == HV and rh['screw'] == 'iso7380-1-M6x14' and rh['fastening']['problems'] == [], extra=str(rh)[:300])
check('a NEW assembly name (the chosen T-nut and screw are hashed), not the real-row bracket frame',
      AH != AB and rh['parameters']['resolved'] == dict(bracket=rb['bracket'], tnut=HV, screw='iso7380-1-M6x14'))

print('== the screw family is an option: flat-seat families only ==')
_alt = {fam: generate(m2, generator='open-frame', corner='bracket', screw_family=fam, **F1)
        for fam in ('iso4762', 'iso4017', 'iso7046-1', 'iso7380-1')}
print('   ', {f: (r.get('ok'), r.get('screw'), (r.get('fastening') or {}).get('problems'), r.get('error'))
              for f, r in _alt.items()})
check('the same frame with a cap screw is its own assembly (new name, the family in its parameters), fastened by '
      'iso4762-M6x14; with a hexagon head screw it is built but not fastened, and says why: ISO 4017 has no M6 '
      'length between 13 and 15 mm (12 and 16 are the neighbours); the default family gives the same assembly as '
      'before; a countersunk family is refused, naming the flat-seat families',
      _alt['iso4762']['ok'] and _alt['iso4762']['screw'] == 'iso4762-M6x14'
      and _alt['iso4762']['assembly'] != rh['assembly'] and _alt['iso4762']['parameters']['screw_family'] == 'iso4762'
      and _alt['iso4762']['fastening']['problems'] == []
      and _alt['iso4017']['ok'] and _alt['iso4017']['screw'] == ''
      and 'no ISO 4017 M6 length' in _alt['iso4017']['fastening']['problems'][0]
      and _alt['iso4017']['assembly'] not in (rh['assembly'], _alt['iso4762']['assembly'])
      and _alt['iso7380-1']['assembly'] == rh['assembly'] and 'screw_family' not in _alt['iso7380-1']['parameters']
      and not _alt['iso7046-1']['ok'] and 'iso4017' in str(_alt['iso7046-1'].get('suggestion')),
      extra=str({f: (r.get('ok'), r.get('screw'), r.get('error')) for f, r in _alt.items()})[:400])
print('== the screw family comes from rows, not from the builder ==')
from mech.custom import fastener_choice as _fc  # noqa: E402
from mech.mech_part_source_seed import SEED_MECH_FASTENER_PREFERENCES as _SFP  # noqa: E402
from mech.mech_catalog_seed import SEED_PART_FAMILIES as _SPF  # noqa: E402
_m3 = _manager()
for _k, _v in m2.objectTables.items():
    _m3.objectTables[_k] = dict(_v)
_m3.objectTables['MechPartFamily'] = {f['name']: NS(**f) for f in _SPF}
_m3.objectTables['MechFastenerPreference'] = {r['name']: NS(**r) for r in _SFP}
_r_def = generate(_m3, generator='open-frame', corner='bracket', **F1)
_m3.objectTables['MechFastenerPreference']['mech-fastener:bracket-to-slot'] = NS(
    name='mech-fastener:bracket-to-slot', joint_kind='bracket-to-slot', screw_family_ref='iso4762')
_r_row = generate(_m3, generator='open-frame', corner='bracket', **F1)
_m3.objectTables['MechFastenerPreference']['mech-fastener:bracket-to-slot'].screw_family_ref = 'iso10642'
_r_csk = generate(_m3, generator='open-frame', corner='bracket', **F1)
check('with the seeded preference row the frame is the same assembly as before; a MechFastenerPreference row for '
      'joint kind bracket-to-slot naming the cap screw changes the screw with no parameter given; a row naming a '
      'countersunk family is refused from that family row\'s stated seat, and the families offered are the ones '
      'whose rows state a flat seat',
      _r_def['assembly'] == rh['assembly'] and _r_def['screw'] == 'iso7380-1-M6x14'
      and _r_row['ok'] and _r_row['screw'] == 'iso4762-M6x14'
      and not _r_csk['ok'] and 'countersunk-90' in _r_csk['error']
      and _r_csk['suggestion']['evidence'] == ['iso4017', 'iso4762', 'iso7380-1']
      and _fc.families_with_seat(_m3, 'countersunk-90') == ['iso10642', 'iso7046-1']
      and _fc.screw_family(NS(objectTables=dict(MechFastenerPreference={})), 'x')[0] == '',
      extra=str((_r_def.get('screw'), _r_row.get('screw'), _r_csk.get('error'), _r_csk.get('suggestion')))[:400])
_tc = {f: _alt[f].get('tolerance_coverage') or {} for f in ('iso7380-1', 'iso4762')}
print('   ', {f: (c.get('verdict'), c.get('share'), c.get('weighted'), [x['variant'] for x in c.get('lowest', [])])
              for f, c in _tc.items()})
check('each frame states how much of its parts list rests on open tolerances: the cap screw frame scores higher '
      'than the button head one, whose lowest-covered parts include the button head screw with the cap screw named '
      'as a fully covered alternative; the score does not pass or fail the frame',
      all(c.get('verdict') in ('scored', 'unknown') for c in _tc.values())
      and (_tc['iso4762'].get('verdict') != 'scored' or (
          _tc['iso4762']['share'] > _tc['iso7380-1']['share']
          and any(x['variant'] == 'iso7380-1-M6x14' and 'iso4762-M6x14' in x['fully_covered_alternatives']
                  for x in _tc['iso7380-1']['lowest'])
          and 'does not pass or fail' in _tc['iso4762']['rule'])), extra=str(_tc)[:500])
IH, JH = rows_of(m2, AH)
check('parts: 12 beams + 16 brackets + 64 screws + 64 T-nuts = 156 instances; 64 screw joints, all valid, each '
      'listing its screw and nut',
      len(IH) == 156 and rh['counts']['screws'] == 64 and rh['counts']['tnuts'] == 64 and len(JH) == 64
      and all(g(j, 'valid') and len(json.loads(g(j, 'fastener_refs_json'))) == 2 for j in JH.values()))
ph = {k: json.loads(g(i, 'placement_json'))['origin'] for k, i in IH.items()}
check('screw b00-x-post-hole-a1 seats on the leg inner face (30 + 6, 15, 45.05) = (36, 15, 45.05); its nut under the '
      'lip at (30 - 2, 15, 45.05) = (28, 15, 45.05)',
      ph['screw-b00-x-post-hole-a1'] == [36.0, 15.0, 45.05] and ph['tnut-b00-x-post-hole-a1'] == [28.0, 15.0, 45.05])
dh = assembly_dof(m2, assembly=AH)
check('mobility hand count: 28 bodies; each of the 32 bracket-beam pairs has two screws at distinct positions -> a '
      'full fix (dof_solver: 2+ point fixes fix rz too); the 32 full pairs join all 28 bodies into 1 rigid group '
      '(a spanning tree needs 27; 32 - 27 = 5 close loops) -> mobility 0; none friction-held, none floating',
      dh['assembly_mobility'] == 0 and len(dh['groups']) == 1 and len(dh['groups'][0]) == 28
      and not dh['under_constrained'] and not dh['invalid_joints'] and not dh['over_constrained'],
      extra=str({k: dh.get(k) for k in ('assembly_mobility', 'under_constrained')})[:300])
check('mass: the same 4321.04 g of beams and brackets; 64 screws (catalogue mass -1) + 64 hypothetical nuts (-1) = '
      '128 undetermined, excluded and named', rh['mass_g'] == 4321.04 and len(rh['mass_undetermined']) == 128)
r1 = generate(m2, generator='open-frame', corner='bracket', screws_per_leg=1, **F1)
d1 = assembly_dof(m2, assembly=r1['assembly'])
from mech.custom.frame_corner_compare import frame_facts  # noqa: E402
f1 = frame_facts(m2, r1['assembly'], r1)
check('one screw per leg: 32 screws; each pair is ONE point fix -> rz about the screw is friction-held, not a full fix; '
      '28 groups; spanning tree 27 edges x 1 free axis -> mobility 27; all 32 joints friction-held; 27 bodies '
      'under-constrained with the friction note',
      r1['counts']['screws'] == 32 and d1['assembly_mobility'] == 27 and len(d1['groups']) == 28
      and len(f1['friction_held_joints']) == 32 and len(d1['under_constrained']) == 27
      and all('friction-held' in u['why'] for u in d1['under_constrained']), extra=str(d1.get('assembly_mobility')))
rt = generate(m2, generator='open-frame', corner='bracket', screws_per_leg=1, bracket_tab_mm=0.5, **F1)
dt = assembly_dof(m2, assembly=rt['assembly'])
check('one screw + a 0.5 mm slot tab per leg (tab room = lip 2 - nut stem 1.5 = 0.5): screw (removes tx ty tz rx ry) '
      '+ tab slider (removes tx ty rx ry rz) = all six per pair -> 1 group, mobility 0 with 32 screws, 32 nuts; '
      'bracket 15149.5695 x 1.24e-3 = 18.79 g; 1472.0 + 1039.2 + 1515.6 + 16 x 18.79 = 4327.44 g',
      rt['counts']['screws'] == 32 and rt['counts']['joints'] == 64 and dt['assembly_mobility'] == 0
      and len(dt['groups']) == 1 and not dt['over_constrained'] and rt['mass_g'] == 4327.44
      and abs(1472.0 + 1039.2 + 1515.6 + 16 * 18.79 - 4327.44) < 1e-9, extra=str((rt.get('counts'), rt.get('mass_g'))))
check('a 1.0 mm tab refuses: it would sit on the nut stem (room 0.5)', generate(
      m2, generator='open-frame', corner='bracket', bracket_tab_mm=1.0, **F1)['ok'] is False)

print('\n== mech-frame-corner-comparison ==')
cmp_ = compare(m, **F1)
fr3, frb = cmp_['frames']['three-way'], cmp_['frames']['bracket']
check('returns both options, ok, no score / winner key', cmp_['ok'] and cmp_['options'] == ['three-way', 'bracket']
      and not any(k in json.dumps(cmp_) for k in ('"score"', '"winner"', '"best"')))
r3 = generate(m, generator='open-frame', corner='three-way', **F1)
d3 = assembly_dof(m, assembly=r3['assembly'])
check('three-way column = its own frame: same assembly, 12 beams / 8 cubes / 24 screws, 24 fasteners, 3934.72 g with '
      'iso7380-1-M8x12 x 24 named unknown, lengths 340/240/290, mobility 0, 0 invalid, none friction-held, printed '
      '12 + 8 = 20, bought 24',
      fr3['assembly'] == r3['assembly'] and fr3['parts_by_kind'] == {'beam': 12, 'corner cube': 8, 'screw': 24}
      and fr3['fasteners'] == 24 and fr3['mass_g'] == r3['mass_g'] == 3934.72
      and fr3['mass_unknown'] == {'iso7380-1-M8x12': 24} and fr3['beam_lengths_mm'] == r3['beam_lengths_mm']
      and fr3['mobility'] == d3['assembly_mobility'] == 0 and fr3['invalid_joints'] == 0
      and fr3['friction_held_joints'] == [] and (fr3['printed_parts'], fr3['bought_parts']) == (20, 24), extra=str(fr3)[:400])
check('bracket column = its own frame: same assembly (read, created False), 12 beams / 16 brackets, 0 fasteners, '
      '4321.04 g, nothing unknown, 64 screws + 64 T-nuts not placed, lengths 340/240/350, mobility 0 with 27 bodies '
      'unconnected (162 DOF), 64 invalid, none friction-held, printed 28, bought 0',
      frb['assembly'] == AB and frb['created'] is False and frb['parts_by_kind'] == {'beam': 12, 'bracket': 16}
      and frb['fasteners'] == 0 and frb['mass_g'] == rb['mass_g'] == 4321.04 and frb['mass_unknown'] == {}
      and frb['parts_not_placed'] == {'screws': 64, 'tnuts': 64} and frb['beam_lengths_mm'] == rb['beam_lengths_mm']
      and frb['mobility'] == db['assembly_mobility'] == 0 and frb['unconnected_bodies'] == 27
      and frb['unconnected_free_dof'] == 162 and frb['invalid_joints'] == 64 and frb['friction_held_joints'] == []
      and (frb['printed_parts'], frb['bought_parts']) == (28, 0), extra=str(frb)[:400])
cmp2 = compare(m2, **F1)
fb2 = cmp2['frames']['bracket']
check('with the hypothetical nut: bracket column 12 + 16 + 64 + 64, 128 fasteners, mobility 0, nothing unconnected, '
      'printed 28, bought 128, unknown iso7380-1-M6x14 x 64 and the test nut x 64',
      fb2['assembly'] == AH and fb2['fasteners'] == 128 and fb2['mobility'] == 0 and fb2['unconnected_bodies'] == 0
      and (fb2['printed_parts'], fb2['bought_parts']) == (28, 128)
      and fb2['mass_unknown'] == {'iso7380-1-M6x14': 64, HV: 64} and fb2['parts_not_placed'] == {'screws': 0, 'tnuts': 0})

print('\n== the two-way and three-way frames are unchanged ==')
r2 = generate(m, generator='open-frame', **F1)
params2 = dict(generator='open-frame', generator_version='pfp-1b-open-frame-1', width_mm=400.0, depth_mm=300.0,
               height_mm=350.0, profile_mm=30, kind='frame', beam_material='', cube_variant='')
H12 = lambda p: hashlib.sha256(json.dumps(p, sort_keys=True, separators=(',', ':')).encode()).hexdigest()[:12]  # noqa
d2 = assembly_dof(m, assembly=r2['assembly'])
check('two-way: the same name as before (hash over the 9 earlier parameters, no corner key), mobility 3, 8 invalid',
      r2['assembly'] == 'pa-open-frame@' + H12(params2) and d2['assembly_mobility'] == 3
      and r2['counts']['invalid_joints'] == 8 and len(d2['invalid_joints']) == 8)
check("three-way: the same name as before (the 9 parameters + corner='three-way'), mobility 0, 0 invalid",
      r3['assembly'] == 'pa-open-frame@' + H12(dict(params2, corner='three-way')) and d3['assembly_mobility'] == 0
      and r3['counts']['invalid_joints'] == 0)
check('the bracket assembly is a different row from both', AB not in (r2['assembly'], r3['assembly']))

print('\n== catalogue untouched; FreeCAD not needed ==')
check('every seeded catalogue variant and feature is unchanged after all the runs (%d variants, %d features)' % (
      len(before_v), len(before_f)),
      all(dict(vars(T['MechPartVariant'][n])) == v for n, v in before_v.items())
      and all(dict(vars(T['MechFeature'][n])) == f for n, f in before_f.items()))
check('the selftest imported no FreeCAD module (the probe is a separate script)',
      not any(k == 'FreeCAD' or k.startswith('FreeCAD.') or k == 'Part' for k in sys.modules))

n_, ok = len(_results), sum(_results)
print('\n%d/%d checks passed' % (ok, n_))
if ok != n_:
    sys.exit(1)
