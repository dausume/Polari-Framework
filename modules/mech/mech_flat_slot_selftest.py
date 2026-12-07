"""
@module mech.mech_flat_slot_selftest

Flat-printable slot (Dustin 2026-11-28: "you can extend the profile rules to allow flat printable slots if they are
feasible in the real world"). The grammar value slot_lip_underside_deg (extrusion_lattice FLAT-PRINTABLE SLOT), the
helpers and T-nut of custom/flat_slot, the recipe tslot-nut-sloped (parametric_parts), the T-nut test
(frame_brackets.tnut_fit), and the carry-through into mech-lattice-print-rules, mech-part-feasibility and the bracket
frame. Stub managers only; FreeCAD is NOT run here (its record, custom/families/flat_slot_probe.py, is asserted and
tied to the current geometry by hash). Every expected number is by hand, arithmetic in the label.

Fixture limits (lattice rules / feasibility): nozzle 0.4 mm, max overhang 45 deg (Prusa Knowledge Base "Modeling with
3D printing in mind": 45-60 deg, nozzle- and settings-dependent), max bridge 10 mm (He et al., Polymers 2026 18(2)
261: "a practical limit of 10 mm for the span length" from industry data). Read 2026-11-28; see the evaluation
FLAT_PRINTABLE_SLOT_EVALUATION.md. Grid: columns 0.05 mm, rows 0.2 mm, spans +- 0.3 mm.

  PYTHONPATH=.:modules python3 -m mech.mech_flat_slot_selftest
"""
import contextlib
import copy
import hashlib
import importlib
import io
import json
import math
import sys
import types
from types import SimpleNamespace as NS

from polariNoCode.analysis_calls import call_analysis

from mech.custom import extrusion_rows as ops
from mech.custom import flat_slot as fs
from mech.custom import frame_brackets as fb
from mech.custom import parametric_parts as pp
from mech.custom.families import extrusion_lattice as el
from mech.custom.library_rows import _put
from mech import mech_extrusion_basis as xb
from mech.mech_capability_basis import ManufacturingCapability, ManufacturingLimit

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('%s: %s' % ('PASS' if cond else 'FAIL', label) + ('  [%s]' % extra if extra and not cond else ''))


def close(a, b, tol):
    return a is not None and b is not None and abs(a - b) <= tol


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


R2 = math.sqrt(2)
CITE = 'fixture, selftest only (limits: see module doc)'

# ---------------------------------------------------------------------------------------------------------------------
print('== 1. default value: every seeded profile is byte-identical to the module before the change ==')
# Recorded 2026-11-28 from extrusion_lattice.py as it stood before this slice (the uncommitted tree; the slice's edits
# removed): sha256[:32] over {tree, features, bounds, section, math bundle rows, identity, svg drawing}, plus area and
# mass per metre (section_properties at its default step).
PINNED = {
    '30-1-slot': ('8a68cd9312b9086f3331c1f4206506d2', 448.42, 1.2107, '029b8803f7417331'),
    '30-2-adjacent': ('1d50f690a86f2c958d7f55c233a7c158', 432.58, 1.168, '6bcdadc112549e0d'),
    '30-2-opposite': ('d500123f4a405741e3ad0af8214dc1ee', 432.58, 1.168, 'afdfecce1f4529a3'),
    '30-3-adjacent': ('81d53978d9db4cd6ba87838efadf99aa', 416.74, 1.1252, 'fdf846aece82c18d'),
    '30-4': ('f2885153db1affaa8d6794727bc43741', 400.9, 1.0824, '491b70d67eb27b52'),
    '30x60-6': ('c9b1f388769d739a077c4add9b8d67e4', 686.87, 1.8545, 'a8bec8d4c8c3f2da'),
    '60x60-8': ('d7a8766e13b75f8af5b8f20ca3be5cd2', 1141.38, 3.0817, 'd691b2c0eac4a3af'),
    '20x20-4': ('e61ad4aa4014669dbe226aad11637ec0', 181.19, 0.4892, 'c430541f3844c51a'),
    '20x40-6': ('d64b7109d57b4429bf911c8da94fe2a4', 317.35, 0.8568, '4d572dd02df715a5'),
    '120x30-s6': ('4ae3af06255a10bfa0b162bd3265b26f', 1449.74, 3.9143, '6791ddb44a1bac98'),
    '90x60-s6-light': ('eec88114f62211a5215a534ee5b6d92e', 1788.88, 4.83, '3e5fd9e1cd82dc34'),
    '120x80-s8': ('6cf8a5e933d2b8cdf9abf0d3a675441e', 3232.39, 8.7274, '422f00e9bd0281bd'),
    '120x120-s8-hollow': ('7af41786ae1a5f9861f2b78c5dd8f002', 4459.41, 12.0404, '10faf298fb9d94eb'),
    '45x45-4': ('0d3df35043e2d5acf5623f351c5e34c1', 1084.95, 2.9294, 'a28c218a2dce5a14'),
    '50x50-4': ('0de73c7f7e0fbf550845bf39984da788', 1385.72, 3.7414, 'e8646ccfeb67b006'),
    '40x40-4-s10': ('13a5d82c4d66698ea7edb158186cc45b', 773.4, 2.0882, '47b68f52f280450c'),
}


def digest(spec):
    tree, f, b = el.profile_tree(spec)
    d = el.build(el.FAMILY, spec, emit_equations=False)
    blob = json.dumps(dict(tree=tree, features=f, bounds=b, section=d['section'], bundle=d['math_bundle'],
                           identity=d['identity'], svg=el.svg(spec)), sort_keys=True, default=str)
    return (hashlib.sha256(blob.encode()).hexdigest()[:32], d['section']['area_mm2'], d['section']['mass_kg_per_m'],
            d['identity'][:16])


PS = el.presets()
now = {k: digest(PS[k]['spec']) for k in PINNED}
check('all 16 earlier presets: tree, features, section (area, centroid, I, W, mass), MathShape rows, identity and SVG '
      'drawing hash to the pinned pre-change values', all(now[k] == PINNED[k] for k in PINNED),
      extra=str({k: (now[k], PINNED[k]) for k in PINNED if now[k] != PINNED[k]})[:400])
OLD_SYS = ('p20-s6', 'p30-s6', 'p30-s8', 'p40-s8', 'p40-s10', 'p45-s10', 'p50-s10')
check('the 7 earlier systems hold no slot_lip_underside_deg key (so their identity hash is unchanged) and read 0 = flat',
      all('slot_lip_underside_deg' not in el.SYSTEMS[k] and el.lip_underside_deg(el.SYSTEMS[k]) == 0 for k in OLD_SYS))
check('presets: 16 earlier + 2 new (20x20-2-flat, 30-2-flat) = 18, appended in that order',
      list(PS)[:16] == list(PINNED) and list(PS)[16:] == ['20x20-2-flat', '30-2-flat'])

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 2. the grammar: undercut shape by hand ==')
S20, S30 = el.SYSTEMS['p20-s6-flat'], el.SYSTEMS['p30-s8-flat']
check('seeded systems = p20-s6 / p30-s8 in every geometry value, plus slot_lip_underside_deg 45, labelled new design',
      all(S[k] == el.SYSTEMS[b][k] for S, b in ((S20, 'p20-s6'), (S30, 'p30-s8'))
          for k in el.SYSTEMS[b] if k not in ('label', 'source'))
      and S20['slot_lip_underside_deg'] == S30['slot_lip_underside_deg'] == 45.0
      and 'new design' in S20['label'] and 'new design' in S30['source'])
u20, u30 = el.undercut_shape(S20), el.undercut_shape(S30)
check('p20-s6-flat: s* = w/2 + (d - lip)/(1 + tan 45) = 3 + 4/2 = 5 -> widest 10 (not the cited 12) at depth '
      'd + w/2 - s* = 6 + 3 - 5 = 4; cavity below the lip = 6 x 4 + 2 x (4 x 2 / 2) = 32 mm2',
      u20['widest_mm'] == 10.0 and u20['widest_depth_mm'] == [4.0, 4.0] and u20['area_mm2'] == 32.0, extra=str(u20))
check('p30-s8-flat: s* = 4 + 7/2 = 7.5 -> widest 15 (not 16.5) at depth 9 + 4 - 7.5 = 5.5; cavity 8 x 7 + 2 x (7 x 3.5 '
      '/ 2) = 56 + 24.5 = 80.5 mm2', u30['widest_mm'] == 15.0 and u30['widest_depth_mm'] == [5.5, 5.5]
      and u30['area_mm2'] == 80.5, extra=str(u30))
bad = dict(fs.flat_system(el.SYSTEMS['p20-s6'], 90.0))
el.SYSTEMS['fx-bad-angle'] = bad
try:
    probs = el.check(el.complete(dict(el.default_spec('p20-s6'), system='fx-bad-angle')))
finally:
    del el.SYSTEMS['fx-bad-angle']
check('a 90 deg lip underside (no undercut left) is refused by check(), naming the system',
      [p['rule'] for p in probs] == ['lip-underside'] and probs[0]['element'] == 'system fx-bad-angle', extra=str(probs))
sl = [f for f in el.profile_tree(PS['30-2-flat']['spec'])[1]['slots']]
check('30-2-flat: 2 open slots (N, S), each listing lip_underside_deg 45 and undercut_widest_mm 15; 2 covered channels',
      [(f['side'], f['lip_underside_deg'], f['undercut_widest_mm']) for f in sl] == [('N', 45.0, 15.0), ('S', 45.0, 15.0)]
      and len(el.profile_tree(PS['30-2-flat']['spec'])[1]['channels']) == 2)

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 3. print rules per orientation (mech-lattice-print-rules, 45 deg, 10 mm bridge, 0.4 mm nozzle) ==')
from mech.mech_lattice_rules_seed import lattice_rules_seed_pairs  # noqa: E402


def _row(cls, **kw):
    return quiet(cls, **kw)


def _lim(cap, group, key, value=0.0, unit='mm', text=''):
    return _row(ManufacturingLimit, name='%s:%s:%s%s' % (cap, group, key, '=' + text if text else ''),
                capability_ref=cap, group=group, key=key, kind='text' if text else 'value', value=value, text_value=text,
                unit=unit, basis='cited', source=CITE, provenance_id='flat-slot-selftest')


def _cap(name):
    return _row(ManufacturingCapability, name=name, label=name, operation_kind='shape', process='fdm-print',
                provenance_id='flat-slot-selftest')


lm = types.SimpleNamespace(objectTables={})
for n, _c, rows in lattice_rules_seed_pairs():
    lm.objectTables[n] = {r['name']: types.SimpleNamespace(**r) for r in rows}
refreshed = quiet(ops.extrusion_refresh, lm)
lm.objectTables['ManufacturingCapability'] = {'fx-fdm': _cap('fx-fdm')}
lm.objectTables['ManufacturingLimit'] = {l.name: l for l in (
    _lim('fx-fdm', 'scale', 'nozzle_diameter', 0.4), _lim('fx-fdm', 'scale', 'max_overhang_deg', 45.0, unit='deg'),
    _lim('fx-fdm', 'dimension', 'max_bridge_length', 10.0))}
check('mech-extrusion-refresh: 9 systems (7 + 2), 18 presets, all valid; the row p30-s8-flat holds the angle 45',
      refreshed['systems'] == 9 and refreshed['presets'] == 18 and refreshed['valid'] == 18
      and lm.objectTables['MechExtrusionSystem']['p30-s8-flat']['slot_lip_underside_deg'] == 45.0
      and 'slot_lip_underside_deg' not in lm.objectTables['MechExtrusionSystem']['p30-s8'])
PROF = lm.objectTables['MechExtrusionProfile']


def fixture_profile(name, system, spec):
    PROF[name] = dict(PROF['30-4'], name=name, system_ref=system, spec_json=json.dumps(spec, sort_keys=True),
                      editable='yes', status='valid')


fixture_profile('fx-20-4-flat', 'p20-s6-flat', fs.four_slot('p20-s6-flat'))
fixture_profile('fx-30-4-flat', 'p30-s8-flat', fs.four_slot('p30-s8-flat'))
vs = fs.four_slot('p20-s6-flat')
vs['sides'] = {k: 'v-slot' for k in vs['sides']}
fixture_profile('fx-20-4v-flat', 'p20-s6-flat', vs)
RULES = {}


def rules(profile):
    if profile not in RULES:
        RULES[profile] = call_analysis(lm, 'mech-lattice-print-rules', dict(profile=profile, capability='fx-fdm',
                                                                           orientation='flat', down_face='S'))
    return RULES[profile]


def summary(profile):
    return {k: v['result'] for k, v in rules(profile)['orientations'].items()}


def failing(profile, key):
    return [(f['kind'], round(f['span_mm'], 2), 'side face' in f['feature'], 'upper lip' in f['feature'])
            for f in rules(profile)['orientations'][key]['failing']]


PASS2 = {'standing': 'pass', 'flat-N': 'pass', 'flat-E': 'fail', 'flat-S': 'pass', 'flat-W': 'fail'}
for prof, w, lip in (('20x20-2-flat', 6.0, 2.0), ('30-2-flat', 8.0, 2.0)):
    r = rules(prof)
    br = [g for g in r['checks']['overhang']['regions'] if g['kind'] == 'bridge']
    check('%s: standing pass; lying on S or N pass (top slot: 45 deg roofs; bed slot: floor bridge); lying on E or W '
          'fail (the N and S slots become side slots)' % prof, summary(prof) == PASS2, extra=str(summary(prof)))
    check('%s lying on S: no cantilever, no island; longest bridge = the bed slot floor, w = %g + 0.2 grid = %g '
          '<= 10 mm; verdict printable, grade valid' % (prof, w, w + 0.2),
          r['verdict'] == 'printable' and r['grade'] == 'valid'
          and not [g for g in r['checks']['overhang']['regions'] if g['kind'] in ('cantilever', 'island')]
          and close(max(g['span_mm'] for g in br), w + 0.2, 1e-9) and r['checks']['bridge']['status'] == 'pass',
          extra=str([(g['kind'], g['span_mm']) for g in r['checks']['overhang']['regions']]))
    check('%s lying on E: exactly 2 failures, each an island of the upper lip of a side-face t-slot, lip %g + the 45 '
          'deg slope start 0.1 = 2.1 mm' % (prof, lip), failing(prof, 'flat-E') == [('island', 2.1, True, True)] * 2,
          extra=str(failing(prof, 'flat-E')))
r20 = call_analysis(lm, 'mech-lattice-print-rules', dict(profile='20x20-4', capability='fx-fdm', orientation='flat'))
f204 = sorted((f['kind'], round(f['span_mm'], 2)) for f in r20['orientations']['flat-S']['failing'])
check('flat lips (20x20-4) lying on S: 2 top-slot cantilevers (12 - 6)/2 = 3.0 mm + 2 side islands 2.0 mm',
      f204 == [('cantilever', 3.0), ('cantilever', 3.0), ('island', 2.0), ('island', 2.0)], extra=str(f204))
for prof in ('fx-20-4-flat', 'fx-30-4-flat'):
    check('%s (sloped, a t-slot on every face, fixture): the top cantilevers are GONE, but every lying orientation '
          'still fails on 2 side-slot upper-lip islands of 2.1 mm; standing passes -> not seeded' % prof,
          summary(prof) == {'standing': 'pass', 'flat-N': 'fail', 'flat-E': 'fail', 'flat-S': 'fail', 'flat-W': 'fail'}
          and all(failing(prof, k) == [('island', 2.1, True, True)] * 2 for k in ('flat-N', 'flat-E', 'flat-S', 'flat-W')),
          extra=str({k: failing(prof, k) for k in ('flat-S',)}))
check('fx-20-4v-flat (v-slot lead-in + slope: the side upper lip is a 90 deg downward wedge): the scan still finds its '
      'tip, a 0.2 mm (one row) island on each side slot -> refused; the tip starts in mid-air (flat_slot doc)',
      all(failing('fx-20-4v-flat', k) == [('island', 0.2, True, True)] * 2 for k in ('flat-S', 'flat-E')),
      extra=str(failing('fx-20-4v-flat', 'flat-S')))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 4. area, mass, second moments: flat lips vs 45 deg lips ==')
# hand check of the grid integration on a simple shape: a 20 x 20 square minus ONE N slot (opening + cavity), no
# corner rounding, no pockets, no bore; exact by the polygon (shoelace) formulas
for base in ('p20-s6', 'p30-s8'):
    P = el.SYSTEMS[base]['pitch_mm']
    for sd in (el.SYSTEMS[base], fs.flat_system(el.SYSTEMS[base])):
        fr = el._Frame(0.0, 0.0, 'N', P)
        tree = el._minus(('box', -P / 2, P / 2, -P / 2, P / 2), *el._slot_parts(fr, sd, 't-slot'))
        g = el.section_properties(tree, [-P / 2, P / 2, -P / 2, P / 2], step_mm=0.02)
        cav = fs.polygon_moments(fs.slot_cavity_polygon(sd, P))
        A = P * P - cav['area']
        cy = -cav['area'] * cav['centroid'][1] / A
        ixx = P ** 4 / 12 - cav['ixx0'] - A * cy * cy
        iyy = P ** 4 / 12 - cav['iyy0']
        th = el.lip_underside_deg(sd)
        check('%s, lip %g deg: square minus one slot by grid (step 0.02) = by polygon: A %.3f vs %.3f (P^2 - opening '
              'w x lip - cavity), Ixx %.0f vs %.0f, Iyy %.0f vs %.0f (within 0.05 %% / 0.2 %%; the grammar starts '
              'the undercut 0.01 mm above the lip plane)' % (base, th, g['area_mm2'], A, g['ixx_mm4'], ixx,
                                                            g['iyy_mm4'], iyy),
              close(g['area_mm2'], A, A * 5e-4) and close(g['ixx_mm4'], ixx, ixx * 2e-3)
              and close(g['iyy_mm4'], iyy, iyy * 2e-3) and close(g['centroid_mm'][1], cy, 0.01))
check('the cavity areas by hand: opening 6 x 2 = 12, plus the cavity below the lip: flat 2 x [6 x 1 + (6 + 3)/2 x 3] '
      '= 39 -> 51; sloped 32 (section 2) -> 44',
      close(fs.polygon_moments(fs.slot_cavity_polygon(el.SYSTEMS['p20-s6'], 20))['area'], 51.0, 1e-9)
      and close(fs.polygon_moments(fs.slot_cavity_polygon(S20, 20))['area'], 44.0, 1e-9))
PLA = 1.24                                        # g/cm3: the core's pla density (material_core, 1240 kg/m3)
CMP = {}
for flat_spec, slope_spec, tag in ((fs.two_slot('p20-s6'), PS['20x20-2-flat']['spec'], '20 two-slot'),
                                   (fs.two_slot('p30-s8'), PS['30-2-flat']['spec'], '30 two-slot'),
                                   (PS['20x20-4']['spec'], fs.four_slot('p20-s6-flat'), '20 four-slot'),
                                   (PS['30-4']['spec'], fs.four_slot('p30-s8-flat'), '30 four-slot')):
    a = el.section_properties(*el.profile_tree(flat_spec)[::2])
    b = el.section_properties(*el.profile_tree(slope_spec)[::2])
    CMP[tag] = (a, b)
EXP = {'20 two-slot': (205.01, 217.32, 7462, 7745, 9331, 9614), '30 two-slot': (432.58, 462.38, 36432, 38369, 42492, 44428),
       '20 four-slot': (181.19, 193.5, 7391, 7673, 7391, 7673), '30 four-slot': (400.9, 430.7, 36263, 38200, 36263, 38200)}
for tag, (a, b) in CMP.items():
    e = EXP[tag]
    check('%s (grid step 0.03): area %g -> %g mm2 (+%.1f %%), PLA %.4f -> %.4f kg/m; Ixx %d -> %d (+%.1f %%), Iyy %d -> '
          '%d (+%.1f %%): the sloped lips ADD material (less cavity), so both stiffnesses rise' % (
              tag, e[0], e[1], 100 * (e[1] / e[0] - 1), e[0] * PLA / 1000, e[1] * PLA / 1000, e[2], e[3],
              100 * (e[3] / e[2] - 1), e[4], e[5], 100 * (e[5] / e[4] - 1)),
          (a['area_mm2'], b['area_mm2'], a['ixx_mm4'], b['ixx_mm4'], a['iyy_mm4'], b['iyy_mm4']) == e,
          extra=str((a['area_mm2'], b['area_mm2'], a['ixx_mm4'], b['ixx_mm4'], a['iyy_mm4'], b['iyy_mm4'])))
fine = el.section_properties(*el.profile_tree(PS['30-2-flat']['spec'])[::2], step_mm=0.015)
check('30-2-flat at half the grid step (0.015): area 462.19 (-0.04 %) and Ixx 38343 (-0.07 %) of the step-0.03 values, '
      'within 0.1 % (the grid error of the comparison; the B-rep area 18489.469 / 40 = 462.237 lies between)',
      close(fine['area_mm2'], 462.38, 462.38 * 1e-3) and close(fine['ixx_mm4'], 38369, 38369 * 1e-3), extra=str(fine))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 5. the matching T-nut (recipe tslot-nut-sloped, new design) ==')
from mech.custom.material_core_selftest import M as CORE  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS  # noqa: E402

V = {v['name']: v for v in SEED_PART_VARIANTS}


def dims(n):
    return json.loads(V[n]['dims_json'])


def lengths(t):
    return sorted(dims(n)['L'] for n in V if n.startswith('iso7380-1-%sx' % t))


p30, w30 = fs.nut_design(S30, dims('iso4035-M5'), lengths('M5'), 5.0, 'M5')
p20, w20 = fs.nut_design(S20, dims('iso4035-M3'), lengths('M3'), 3.0, 'M3')
check('ISO 4035 rows: M5 s 8 m 2.7, M3 s 5.5 m 1.8 (catalogue)', (dims('iso4035-M5')['s_nom'], dims('iso4035-M5')['m'],
                                                                 dims('iso4035-M3')['s_nom'], dims('iso4035-M3')['m'])
      == (8, 2.7, 5.5, 1.8))
check('30: pocket 8 + 0.2 = 8.2 x (2.7 + 0.1 = 2.8); walls need half-width >= 4.1 + 0.8 = 4.9: shoulder line '
      '4 + (n - 2 - 0.2 sqrt2) >= 4.9 -> n >= 3.1828, flank 13 - 0.2 sqrt2 - n >= 4.9 -> n <= 7.8172; screw tips '
      'L - t = L - 5 in [3.1828 + 2.8, min(7.8172, 9 - 0.5)] = [5.98, 7.82] -> 7 (M5x12): pocket 4.2 .. 7.0; '
      'length 2 x 8.2 / sqrt3 + 1.6 = 11.07 -> 11.5; stem 2 - 0.5 = 1.5; hole M5 medium 5.5',
      p30 and (p30['nut_af_mm'], p30['nut_height_mm'], p30['nut_top_mm'], p30['length_mm'], p30['stem_height_mm'],
               p30['hole_diameter_mm']) == (8.2, 2.8, 4.2, 11.5, 1.5, 5.5), extra=str(p30))
check('20: pocket 5.7 x 1.9; half-width >= 2.85 + 0.8 = 3.65: n in [2.9328, 5.0672]; tips L - 3 in [4.83, 5.07] -> 5 '
      '(M3x8): pocket 3.1 .. 5.0; length 2 x 5.7 / sqrt3 + 1.6 = 8.18 -> 8.5; hole M3 medium 3.4',
      p20 and (p20['nut_af_mm'], p20['nut_height_mm'], p20['nut_top_mm'], p20['length_mm'],
               p20['hole_diameter_mm']) == (5.7, 1.9, 3.1, 8.5, 3.4), extra=str(p20))
no = [fs.nut_design(S30, dims('iso4035-M6'), lengths('M6'), 6.0, 'M6')[0],
      fs.nut_design(S30, dims('iso4032-M5'), lengths('M5'), 5.0, 'M5')[0],
      fs.nut_design(S20, dims('iso4035-M4'), lengths('M4'), 4.0, 'M4')[0],
      fs.nut_design(S20, dims('iso4032-M3'), lengths('M3'), 3.0, 'M3')[0]]
check('refused, by the wall rule: M6 thin in 30 (n in [4.1828, 6.8172] = 2.63 < 3.3), M5 regular in 30 (4.63 < 4.8), '
      'M4 thin in 20 (0.63 < 2.3), M3 regular in 20 (2.13 < 2.5)', no == [None] * 4)
check('the recipe default IS the 30 design', pp.revision(fs.nut_recipe(p30)) == pp.revision(
    next(s['default'] for s in pp.family_schemas() if s['id'] == 'tslot-nut-sloped')))
# body section, half: (0, .5) (3.8, .5) (3.8, 2.0828) (7.2172, 5.5) (5.7172, 7) (0, 7)
A30 = 2 * 0.5 * abs(-1.9 + 3.8 * (2 + 0.2 * (R2 - 1) - 0.5) + (3.8 * 5.5 - (7.5 - 0.2 * R2) * (2 + 0.2 * (R2 - 1)))
                    + ((7.5 - 0.2 * R2) * 7 - (6 - 0.2 * R2) * 5.5) + (6 - 0.2 * R2) * 7)
V30 = 11.5 * A30 - math.pi / 4 * 5.5 ** 2 * (4.2 - 0.5) - math.sqrt(3) / 2 * 8.2 ** 2 * 2.8
check('30 nut section by shoelace: vertices (0,0.5) (3.8,0.5) (3.8, 2 + 0.2(sqrt2 - 1)) (7.5 - 0.2 sqrt2, 5.5) '
      '(6 - 0.2 sqrt2, 7) (0,7): A = 69.0784 mm2; volume = 11.5 x 69.0784 - pi/4 x 5.5^2 x 3.7 - sqrt3/2 x 8.2^2 x 2.8 '
      '= 794.402 - 87.906 - 163.048 = 543.448 mm3',
      close(fs.section_area(p30), A30, 1e-9) and close(A30, 69.0784, 1e-4) and close(pp.closed_form_volume(
          fs.nut_recipe(p30)), V30, 1e-9) and close(V30, 543.448, 1e-3), extra=str((A30, V30)))
check('20 nut: volume 8.5 x 31.7098 - pi/4 x 3.4^2 x 2.6 - sqrt3/2 x 5.7^2 x 1.9 = 269.533 - 23.606 - 53.461 = '
      '192.467 mm3', close(fs.nut_volume(p20), 8.5 * fs.section_area(p20) - math.pi / 4 * 3.4 ** 2 * 2.6
                           - math.sqrt(3) / 2 * 5.7 ** 2 * 1.9, 1e-9) and close(fs.nut_volume(p20), 192.467, 1e-3))
check('bearing area (shoulder on lip, both sides): 2 L (x_b - w/2) sqrt2: 30: 2 x 11.5 x (7.2172 - 4) x 1.41421 = '
      '104.644 mm2; 20: 2 x 8.5 x (4.7172 - 3) x 1.41421 = 41.283 mm2',
      close(fs.bearing_area(p30), 104.644, 1e-3) and close(fs.bearing_area(p20), 41.283, 1e-3))

nm = NS(objectTables={})
for cls, rows in CORE.objectTables.items():
    nm.objectTables[cls] = dict(rows)
nm.objectTables['MechPartVariant'] = {v['name']: NS(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
nm.objectTables['MechFeature'] = {f['name']: NS(**copy.deepcopy(f)) for f in SEED_FEATURES}
quiet(ops.extrusion_refresh, nm)
from mech.custom.part_source import part_from_source  # noqa: E402
made = quiet(part_from_source, nm, source='parametric:tslot-nut-sloped', recipe=json.dumps(fs.nut_recipe(p30)),
             material='pla')
made20 = quiet(part_from_source, nm, source='parametric:tslot-nut-sloped', recipe=json.dumps(fs.nut_recipe(p20)),
               material='pla')
NV = nm.objectTables['MechPartVariant'][made['variant']]
check('mech-part-from-source: variant gen-tslot-nut-sloped@<rev>~pla, 4 features (stem top, 2 shoulders, thread bore), '
      'mass 543.448 mm3 x 1.24 g/cm3 = 0.674 -> 0.67 g (printed body; the steel nut is separate)',
      made['ok'] and made['variant'].startswith('gen-tslot-nut-sloped@') and made['feature_count'] == 4
      and made['mass_g'] == 0.67, extra=str(made)[:300])
sys30, sys20 = fb.system_row(nm, 'p30-s8-flat'), fb.system_row(nm, 'p20-s6-flat')
f30 = fb.tnut_fit(NV, sys30)
f20 = fb.tnut_fit(nm.objectTables['MechPartVariant'][made20['variant']], sys20)
check('frame_brackets.tnut_fit: the 30 nut fits p30-s8-flat (M5 allowed for slot-B8/30; every body vertex >= 0.2 '
      'from the cavity; shoulders 45 = lip 45; stem 1.5 <= lip 2; pocket walls >= 0.8), slides in from a beam end; the '
      '20 nut fits p20-s6-flat (M3 allowed for slot-B6/20)',
      f30['ok'] and f30['thread'] == 'M5' and f30['flank_mm']['min_clearance'] == 0.2 and f30['insertion'].startswith(
          'slide') and f30['screw_min_depth_mm'] == 7.0 and f20['ok'] and f20['thread'] == 'M3', extra=str((f30, f20)))
flatfit = fb.tnut_fit(NV, fb.system_row(nm, 'p30-s8'))
check('the same nut in the FLAT p30-s8 slot is refused: 45 deg shoulders on a 0 deg lip bear on a line',
      not flatfit['ok'] and any('bear on a line' in x for x in flatfit['problems']), extra=str(flatfit['problems']))
cat = {c['variant']: c for c in fb.tnut_candidates(nm, sys30)}
check('catalogue T-nuts in the sloped slot are refused, naming the edge contact; the sloped nut is the first candidate',
      fb.tnut_candidates(nm, sys30)[0]['variant'] == made['variant']
      and all(not c['ok'] and any('edge' in x for x in c['problems']) for k, c in cat.items() if k.startswith('tnut-')))
check('the earlier flat systems read as before through system_row (no angle key)',
      'slot_lip_underside_deg' not in fb.system_row(nm, 'p30-s8') and 'slot_lip_underside_deg' not in
      fb.system_row(nm, 'p20-s6'))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 6. FreeCAD B-rep probe (recorded; custom/freecad/flat_slot_probe.py) ==')
from mech.custom.families.flat_slot_probe import RECORD  # noqa: E402
for key, base, p, thread, L in (('p20-s6-flat', 'p20-s6', p20, 'M3', 8), ('p30-s8-flat', 'p30-s8', p30, 'M5', 12)):
    r = RECORD['systems'][key]
    sd = fs.flat_system(el.SYSTEMS[base])
    tsha = hashlib.sha256(json.dumps(el.profile_tree(fs.two_slot(base), system=sd)[0], sort_keys=True).encode()
                          ).hexdigest()[:24]
    check('%s: the record is of the current geometry (section tree hash, nut recipe revision)' % key,
          r['tree_sha'] == tsha and r['nut_revision'] == pp.revision(fs.nut_recipe(p)))
    check('%s: the two-slot section extruded 40 mm is ONE valid solid; B-rep volume %.3f vs grid area x 40 = %.3f '
          '(within 0.05 %%)' % (key, r['beam_volume_mm3'], r['section_volume_mm3']),
          r['beam_valid'] and r['beam_solids'] == 1 and close(r['beam_volume_mm3'], r['section_volume_mm3'],
                                                              r['section_volume_mm3'] * 5e-4))
    check('%s: the nut is one valid solid, B-rep volume = closed form %.4f mm3' % (key, r['nut_closed_form_mm3']),
          r['nut_valid'] and r['nut_solids'] == 1 and close(r['nut_volume_mm3'], r['nut_closed_form_mm3'], 1e-3)
          and close(r['nut_closed_form_mm3'], fs.nut_volume(p), 1e-3))
    check('%s: seated, the nut does not intersect the beam (common 0) and is 0.2 mm (= c) from it; pulled out by '
          'c / cos 45 = 0.2828 (+ 0.01 for the grammar\'s 0.01 mm undercut overlap) it touches with no overlap' % key,
          r['seated_common_mm3'] == 0 and close(r['seated_distance_mm'], 0.2, 1e-6) and r['contact_common_mm3'] == 0
          and close(r['contact_rise_mm'], 0.2 * R2 + 0.01, 1e-6))
    check('%s: contact area from the overlap at +0.02 mm = %.3f mm2 vs closed form %.3f (within 0.5 %%); the stem top '
          'stays under the face (%.3f mm)' % (key, r['contact_area_mm2'], r['bearing_area_closed_mm2'],
                                              r['stem_top_at_contact_mm']),
          close(r['contact_area_mm2'], fs.bearing_area(p), fs.bearing_area(p) * 5e-3)
          and r['stem_top_at_contact_mm'] > 0)
    check('%s: captive ISO 4035 %s in its pocket clears body and beam; screw iso7380-1-%sx%d clears beam, nut body, '
          'bracket leg and the nut bore (all common 0); engages the full nut height m = %g; tip at depth %g < floor %g'
          % (key, thread, thread, L, r['steel_nut']['m'], r['tip_depth_mm'], r['floor_depth_mm']),
          r['steel_common_body_mm3'] == 0 and r['steel_common_beam_mm3'] == 0 and r['screw'] == 'iso7380-1-%sx%d' % (
              thread, L) and all(r[k] == 0 for k in ('screw_common_beam_mm3', 'screw_common_body_mm3',
                                                     'screw_common_leg_mm3', 'screw_common_steel_mm3',
                                                     'leg_common_beam_mm3', 'leg_common_nut_mm3'))
          and close(r['engagement_mm'], r['steel_nut']['m'], 1e-6) and r['tip_depth_mm'] < r['floor_depth_mm'])
    check('%s: the nut printed stem-down: every face off the bed <= 45 deg (the shoulders are exactly 45)' % key,
          r['nut_print']['worst_off_bed_deg'] <= 45.0 + 1e-6)

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 7. carry-through: mech-part-feasibility, 1200 mm beam, 350 x 350 x 345 fixture ==')
from mech.mech_route_seed import route_seed_pairs  # noqa: E402


def _printer(cap, max_piece):
    return [_lim(cap, 'dimension', 'build_x', 350.0), _lim(cap, 'dimension', 'build_y', 350.0),
            _lim(cap, 'dimension', 'build_z', 345.0), _lim(cap, 'scale', 'nozzle_diameter', 0.4),
            _lim(cap, 'material', 'material', unit='', text='pla'), _lim(cap, 'dimension', 'max_piece_length', max_piece),
            _lim(cap, 'scale', 'max_overhang_deg', 45.0, unit='deg'), _lim(cap, 'dimension', 'max_bridge_length', 10.0)]


def _beam(L, series, w, profile):
    name = 'fx-beam-%s-L%g' % (profile, L)
    v = NS(name=name, family_ref='tslot-extrusion-beam', size_key='%s-L%g' % (series, L), designation=name,
           length_mm=float(L), axis_values_json=json.dumps({'series': series}),
           dims_json=json.dumps({'L': float(L), 'width': w, 'height': w, 'process': 'printed'}), source_kind='generated',
           source_ref='MechExtrusionBeam:fx-src-%s' % profile)
    src = NS(name='fx-src-%s' % profile, beam_json=json.dumps({'units': 'mm', 'process': 'printed', 'segments': [
        {'profile_ref': profile, 'length_mm': float(L)}]}))
    return v, src


BEAMS = [_beam(1200, 'p30-s8-flat', 30.0, '30-2-flat'), _beam(1200, 'p20-s6-flat', 20.0, '20x20-2-flat'),
         _beam(1200, 'p30-s8', 30.0, '30-4')]
fm = NS(idList=[], objectTables={n: {r['name']: NS(**r) for r in rows} for n, c, rows in route_seed_pairs()
                                 if n in ('AnalysisDefinition', 'SolutionDefinition')})
fm.objectTables.update({k: dict(v) for k, v in lm.objectTables.items() if k.startswith('MechExtrusion')})
fm.objectTables['MechExtrusionBeam'] = {s.name: s for _v, s in BEAMS}
fm.objectTables['MechPartVariant'] = {v.name: v for v, _s in BEAMS}
fm.objectTables['ManufacturingCapability'] = {c: _cap(c) for c in ('fx-350', 'fx-350-free')}
fm.objectTables['ManufacturingLimit'] = {l.name: l for l in _printer('fx-350', 345.0) + _printer('fx-350-free', 1200.0)}


def feas(variant, cap):
    return call_analysis(fm, 'mech-part-feasibility', dict(variant=variant, material='pla', capability=cap))


S2 = 350 * R2
a = feas(BEAMS[0][0].name, 'fx-350-free')
pz = a['checks']['pieces']
check('30-2-flat on fx-350-free (stated max piece 1200, so the envelope decides): chosen lying-S, printed-XY; max '
      'piece = 350 sqrt2 - 30 = 494.975 - 30 = 464.975 mm; ceil(1200 / 464.975) = ceil(2.581) = 3 pieces of 400 mm; '
      'each 400 + 30 = 430 <= 494.975 fits the diagonal; verdict feasible-in-3-pieces',
      a['checks']['print_rules']['chosen'] == 'lying-S' and pz['count'] == 3 and pz['lengths_mm'] == [400.0] * 3
      and close(pz['max_piece_length_mm'], S2 - 30, 1e-3) and pz['basis'] == 'orientation'
      and pz['material_condition'] == 'printed-XY' and pz['status'] == 'pass' and a['verdict'] == 'feasible-in-3-pieces',
      extra=str((a['verdict'], pz))[:400])
st = next(o for o in a['checks']['envelope'].get('orientations', []) if o['orientation'] == 'z-up')
check('standing would be ceil(1200 / 345) = 4 pieces (3 x 345 = 1035 < 1200): lying flat saves one piece',
      math.ceil(1200 / 345) == 4 and math.ceil(1200 / (S2 - 30)) == 3 and st['vertical_mm'] == 1200)
b = feas(BEAMS[1][0].name, 'fx-350-free')
check('20x20-2-flat: 494.975 - 20 = 474.975 -> ceil(1200 / 474.975) = ceil(2.526) = 3 x 400 mm lying-S, printed-XY',
      b['checks']['print_rules']['chosen'] == 'lying-S' and b['checks']['pieces']['count'] == 3
      and b['checks']['pieces']['material_condition'] == 'printed-XY', extra=str(b['checks']['pieces'])[:300])
c = feas(BEAMS[0][0].name, 'fx-350')
check('on fx-350 (stated max piece 345): still lying-S, printed-XY (the longest passing piece), but the stated 345 '
      'binds: ceil(1200 / 345) = 4 x 300 mm, basis stated',
      c['checks']['print_rules']['chosen'] == 'lying-S' and c['checks']['pieces']['count'] == 4
      and c['checks']['pieces']['basis'] == 'stated' and c['checks']['pieces']['material_condition'] == 'printed-XY')
d = feas(BEAMS[2][0].name, 'fx-350-free')
check('the flat-lip 30-4 on fx-350-free stays STANDING (lying is refused): 4 x 300 mm, printed-Z',
      d['checks']['print_rules']['chosen'] == 'standing' and d['checks']['pieces']['count'] == 4
      and d['checks']['pieces']['material_condition'] == 'printed-Z', extra=str(d['checks']['pieces'])[:300])

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 8. the bracket frame fastens on the sloped slot ==')
from mech.mech_analysis_seed import SEED_MECH_ANALYSES  # noqa: E402
from mech.mech_furniture_seed import SEED_FURNITURE_ANALYSES  # noqa: E402


def _callable(ref):
    mod, fn = ref.split(':')
    return getattr(importlib.import_module(mod), fn)


generate = _callable(next(x for x in SEED_FURNITURE_ANALYSES if x['name'] == 'mech-parametric-assembly')['callable_ref'])
assembly_dof = _callable(next(x for x in SEED_MECH_ANALYSES if x['name'] == 'mech-assembly-dof')['callable_ref'])
row = quiet(_put, nm, xb.MechExtrusionProfile, dict(name='fx-30-4-flat', label='fixture: 30x30 four sloped slots',
                                                    like='', listed='no', editable='no',
                                                    spec_json=json.dumps(fs.four_slot('p30-s8-flat'), sort_keys=True)))
quiet(ops._evaluate_row, nm, row)
F1 = dict(width_mm=400, depth_mm=300, height_mm=350, profile_mm=30)
r4 = quiet(generate, nm, generator='open-frame', corner='bracket', profile='fx-30-4-flat', **F1)
d4 = quiet(assembly_dof, nm, assembly=r4['assembly'])
check('open-frame 400 x 300 x 350, corner bracket, profile fx-30-4-flat (fixture: sloped slot on every face): the '
      'generator picks the sloped nut, screw M5: first ISO 7380-1 length in [t + pocket bottom, t + depth] = [5 + 7, '
      '5 + 9] = [12, 14] -> M5x12; 16 brackets x 4 = 64 screws + 64 nuts, 0 invalid joints; mobility 0, one group of 28',
      r4['ok'] and r4['tnut'] == made['variant'] and r4['screw'] == 'iso7380-1-M5x12' and r4['counts']['screws'] == 64
      and r4['counts']['invalid_joints'] == 0 and d4['assembly_mobility'] == 0 and len(d4['groups']) == 1,
      extra=str((r4.get('counts'), r4.get('fastening'), d4.get('assembly_mobility')))[:400])
r2 = quiet(generate, nm, generator='open-frame', corner='bracket', profile='30-2-flat', **F1)
check('profile 30-2-flat (slots on N and S only): the 8 y-direction brackets fasten (32 screws), the 8 x-direction '
      'ones land on a covered post face and a covered rail face: 8 x 4 = 32 invalid joints, named "no slot". A box '
      'frame needs slotted ADJACENT post faces, which no lying-flat print gives',
      r2['ok'] and r2['counts']['screws'] == 32 and r2['counts']['invalid_joints'] == 32
      and all(u['why'].startswith('no slot on the') for u in r2['unfastened']), extra=str(r2.get('counts')))
check('the profile knob is hashed only when given: the default bracket frame name is unchanged by the new knob',
      'profile' not in quiet(generate, nm, generator='open-frame', corner='bracket', **F1)['parameters'])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if not all(_results):
    sys.exit(1)
