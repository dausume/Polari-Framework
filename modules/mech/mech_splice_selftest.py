"""
@module mech.mech_splice_selftest

agg-1 (EMBEDDED_PLAN_SET_REVIEW_R1 §4; PART_AGGREGATION_PLAN §2): the two beam splices of custom/beam_splice (core
stud, splice plate), their joint models, the placement rule, the splice written by mech-beam-split onto its aggregate
node, and a named splice definition used by mech-beam-strategy-study in place of the knob joint.

Stub tree: the core material rows of material_core_selftest, the catalogue (screws, nuts, T-nuts), the extrusion
presets, and ONE fixture capability fx-300f: build 300 x 300 x 270 mm, nozzle 0.4 mm, overhang 45 deg, bridge 10 mm,
pla (fixture limits, cited as fixtures). EVERY MATERIAL VALUE IS READ FROM THE CORE IN THIS TEST and the expected
numbers are computed from it by the hand formula (the materials work is replacing priors with cited values while this
test is written, so no material number is a literal here). Every other expected number is by hand, arithmetic in the
label.

Hand geometry (30 mm systems):
  stud      end tap M8 (p30-s8 and p30-s8-flat), coarse pitch 1.25: A_s = pi/4 (8 - 0.9382 x 1.25)^2 = 36.6085 mm^2;
            L_e = ceil(1.5 x 8) = 12 mm per side, stud 24 mm; on the centreline of the 30 mm section: z = 30 - 15 = 15 mm
  plate     on a sloped-lip slot (p30-s8-flat): width b = 30 - 2 x 1.5 = 27 mm; t = 6; n = 2 per side, s = 20, e1 = 10,
            e2 = 8 -> L_p = 2 (10 + 20 + 8) = 76 mm; L_c = 2 (10 + 20 / 2) = 40 mm; d = 30 + 6 / 2 = 33 mm; holes ISO 273
            medium M5 = 5.5 mm -> A_net = (27 - 5.5) x 6 = 129 mm^2; screw M5: first ISO 7380-1 length in
            [t + 7, t + 9] = [13, 15] -> M5x14
  load      10 kg on 540 mm: w = 10 x 9.80665 / 540 = 0.181605 N/mm; M(x) = w x (L - x) / 2; m(x) = x / 2 (x <= L/2)

  PYTHONPATH=.:modules python3 -m mech.mech_splice_selftest
"""
import contextlib
import copy
import io
import json
import math
import sys
import types

from polariNoCode.analysis_calls import call_analysis

PASS = '\033[92mPASS\033[0m'
FAIL = '\033[91mFAIL\033[0m'
_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(f'{PASS if cond else FAIL}: {label}' + (f'  [{extra}]' if extra and not cond else ''))


def close(a, b, rel=1e-9, abs_=1e-9):
    """|a - b| <= max(abs_, rel |b|); results are rounded (forces to 1e-3 N, k_theta to 0.1), so the tolerance of
    each check is stated where it is used."""
    return a is not None and b is not None and abs(a - b) <= max(abs_, rel * abs(b))


def quiet(fn, *a, **k):
    with contextlib.redirect_stdout(io.StringIO()):
        return fn(*a, **k)


with contextlib.redirect_stdout(io.StringIO()):
    from mech.custom.material_core_selftest import M as CORE
from materialsScience import material_view as mv  # noqa: E402
from mech.custom import beam_mechanics as bm  # noqa: E402
from mech.custom import beam_splice as bs  # noqa: E402
from mech.custom import extrusion_rows as ops  # noqa: E402
from mech.mech_capability_basis import ManufacturingCapability, ManufacturingLimit  # noqa: E402
from mech.mech_catalog_seed import SEED_FEATURES, SEED_PART_VARIANTS  # noqa: E402
from mech.mech_motion_seed import mech_seed_pairs  # noqa: E402

CITE = 'fixture, selftest only'
G0 = 9.80665


def _row(cls, **kw):
    with contextlib.redirect_stdout(io.StringIO()):
        return cls(**kw)


def _lim(cap, group, key, value=0.0, unit='mm', text=''):
    return _row(ManufacturingLimit, name='%s:%s:%s%s' % (cap, group, key, '=' + text if text else ''), capability_ref=cap,
                group=group, key=key, kind='text' if text else 'value', value=value, text_value=text, unit=unit,
                basis='cited', source=CITE, provenance_id='agg-1-selftest')


CAP = 'fx-300f'
m = types.SimpleNamespace(objectTables={}, idList=[])
for cls, rows in CORE.objectTables.items():
    m.objectTables[cls] = dict(rows)
for n, _c, rows in mech_seed_pairs():
    if n in ('AnalysisDefinition', 'SolutionDefinition', 'MechMaterialOption'):
        m.objectTables.setdefault(n, {}).update({r['name']: types.SimpleNamespace(**r) for r in rows})
m.objectTables['MechPartVariant'] = {v['name']: types.SimpleNamespace(**copy.deepcopy(v)) for v in SEED_PART_VARIANTS}
m.objectTables['MechFeature'] = {f['name']: types.SimpleNamespace(**copy.deepcopy(f)) for f in SEED_FEATURES}
quiet(ops.extrusion_refresh, m)
m.objectTables['ManufacturingCapability'] = {CAP: _row(ManufacturingCapability, name=CAP, label=CAP, operation_kind='shape',
                                                       process='fdm-print', provenance_id='agg-1-selftest')}
m.objectTables['ManufacturingLimit'] = {l.name: l for l in [
    _lim(CAP, 'dimension', 'build_x', 300.0), _lim(CAP, 'dimension', 'build_y', 300.0),
    _lim(CAP, 'dimension', 'build_z', 270.0), _lim(CAP, 'scale', 'nozzle_diameter', 0.4),
    _lim(CAP, 'scale', 'max_overhang_deg', 45.0, unit='deg'), _lim(CAP, 'dimension', 'max_bridge_length', 10.0),
    _lim(CAP, 'material', 'material', unit='', text='pla')]}


def core(material, prop, condition=''):
    """A core value in MPa (moduli, strengths) read now; the test's expected numbers are computed from it."""
    h = mv.value(m, material, prop, condition=condition)
    return None if h is None or h.get('value') is None else float(h['value']) * (1e-6 if h.get('unit') == 'Pa' else 1.0)


E_XY, E_Z, E_S = core('pla', 'youngsModulus', 'printed-XY'), core('pla', 'youngsModulus', 'printed-Z'), \
    core('carbon-steel', 'youngsModulus')
F_XY = core('pla', 'tensileStrength', 'printed-XY')
print('     core values read now: pla E printed-XY %s MPa, printed-Z %s MPa, tensile printed-XY %s MPa; carbon-steel E %s '
      'MPa' % (E_XY, E_Z, F_XY, E_S))
L, W = 540.0, 10 * G0
w = W / L
udl = dict(kind='udl', w=w)


def M_(x):
    return w * x * (L - x) / 2.0


def m_(x):
    return x / 2.0 if x <= L / 2 else (L - x) / 2.0


# ---------------------------------------------------------------------------------------------------------------------
print('== 1. an infinitely stiff splice returns the monolithic beam exactly ==')
sec4 = bs.section(m, '30-4', 'N')[0]
EI4 = E_Z * sec4['I']
mono = 5 * w * L ** 4 / (384 * EI4)
inf_ = bs.spliced_deflection(L, udl, EI4, [(180.0, math.inf), (360.0, math.inf)])
check('k_theta = inf at 180 and 360 mm: delta = 5 w L^4 / (384 E I) = 5 x %.6f x 540^4 / (384 x %.6g) = %.6f mm '
      'exactly (joint part 0)' % (w, EI4, mono), inf_['ok'] and close(inf_['delta'], mono, 1e-12) and inf_['joint_part'] == 0)
check('and a pinned splice (k_theta = 0) is a mechanism, never a number',
      bs.spliced_deflection(L, udl, EI4, [(180.0, 0.0)])['ok'] is False)

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 2. core stud: size from the core bore, stiffness and force by hand ==')
r = quiet(bs.splice_check, m, kind='core-stud', profile='30-4', material='pla', condition='printed-Z', span_mm=L,
          load_kg=10, joints_json='[180]')
d = r['definition']
As = math.pi / 4 * (8 - 0.9382 * 1.25) ** 2
k_ax = E_S * As / 12.0
kt_stud = k_ax * 15.0 ** 2
check('30-4 (p30-s8, bore 6.8 mm tapped M8): the stud is M8, A_s = pi/4 (8 - 0.9382 x 1.25)^2 = %.4f mm^2, L_e = '
      'ceil(1.5 x 8) = 12, 24 mm long, z = 15 mm' % As, r['ok'] and d['thread'] == 'M8' and close(d['A_s_mm2'], As, 1e-5)
      and d['L_e_mm'] == 12 and d['stud_length_mm'] == 24 and close(d['z_mm'], 15.0), str(d)[:300])
check('k_theta = E_s A_s z^2 / L_e = %.0f x %.4f x 225 / 12 = %.6g N mm/rad, labelled an UPPER bound (printed '
      'thread compliance not held, named as a gap)' % (E_S, As, kt_stud),
      close(r['k_theta'], kt_stud, 1e-6) and 'upper' in r['k_theta_bound']
      and any('printed thread axial stiffness' in x for x in r['gaps']['missing']), str((r['k_theta'], r['k_theta_bound'])))
T = M_(180) / 15.0
st = next(c for c in r['checks'] if c['check'] == 'stud tension')
check('stud tension at 180 mm: T = M / z = %.4f / 15 = %.4f N; sigma = T / A_s = %.4f MPa against 8.8 S_p 580 MPa '
      '(ISO 898-1, fastener_classes): pass' % (M_(180), T, T / As),
      close(st['force_n'], T, 1e-5) and close(st['demand'], T / As, 1e-4) and st['capacity'] == 580.0
      and st['status'] == 'pass', str(st))
check('the stud adds no bending stiffness (it is on the neutral axis: said in the result); pull-out and the contact '
      'are not-evaluated, naming the missing printed shear strength and the missing contact model',
      'does not stiffen the beam' in d['stud_EI_share']['words']
      and next(c for c in r['checks'] if 'pull-out' in c['check'])['status'] == 'not-evaluated'
      and 'shearStrength' in next(c for c in r['checks'] if 'pull-out' in c['check'])['missing']
      and 'contact model' in next(c for c in r['checks'] if 'contact' in c['check'])['missing'])

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 3. splice plate: plate force F = M / d, screw shear and k_theta by hand ==')
rp = quiet(bs.splice_check, m, kind='splice-plate', profile='30-2-flat', material='pla', condition='printed-XY',
           span_mm=L, load_kg=10, joints_json='[180]')
dp = rp['definition']
check('30-2-flat (p30-s8-flat, sloped lips): plate 27 x 76 x 6 mm on the S (tension) face, 2 x M5x14 per side into the '
      'sloped T-nut; d = 30 + 6/2 = 33 mm, L_c = 40 mm, hole 5.5, A_net = (27 - 5.5) x 6 = 129 mm^2',
      rp['ok'] and dp['width_mm'] == 27 and dp['length_mm'] == 76 and dp['screw'] == 'iso7380-1-M5x14'
      and dp['nut'].startswith('gen-tslot-nut-sloped@') and close(dp['d_mm'], 33.0) and dp['L_c_mm'] == 40
      and dp['hole_mm'] == 5.5 and close(dp['A_net_mm2'], 129.0), str({k: dp.get(k) for k in ('width_mm', 'length_mm', 'screw', 'nut', 'd_mm', 'L_c_mm')}))
F = M_(180) / 33.0
pt = next(c for c in rp['checks'] if c['check'] == 'plate tension')
ss = next(c for c in rp['checks'] if c['check'] == 'screw shear')
check('M(180) = w x 180 x 360 / 2 = %.4f N mm; F = M / 33 = %.4f N; V_s = F / 2 = %.4f N per screw; plate stress '
      'F / 129 = %.5f MPa against pla printed-XY tensile (read from the core)' % (M_(180), F, F / 2, F / 129),
      close(pt['force_n'], F, 1e-5) and close(ss['per_screw_n'], F / 2, 1e-5) and close(pt['demand'], F / 129, 1e-4)
      and close(pt['capacity'], F_XY, 1e-4), str((pt, ss)))
check('screw shear is not-evaluated (ISO 7380-1 has no class list: knob screw_class) and so are the bearing, the lip '
      'shear and the no-slip check, each naming what is missing',
      ss['status'] == 'not-evaluated' and 'screw_class' in ss['missing']
      and all(c['status'] == 'not-evaluated' for c in rp['checks'] if c['check'] != 'plate tension'))
kp = E_XY * 27 * 6 / 40.0
kt_p = kp * 33.0 ** 2
check('no slip modulus held: k_theta = (E_p b t / L_c) d^2 = (%.1f x 27 x 6 / 40) x 33^2 = %.6g N mm/rad, the NO-SLIP '
      'UPPER BOUND, the slip modulus named as missing' % (E_XY, kt_p),
      close(rp['k_theta'], kt_p, 1e-6) and 'no-slip' in rp['k_theta_bound']
      and any('slip modulus' in x for x in rp['gaps']['missing']))
rk = quiet(bs.splice_check, m, kind='splice-plate', profile='30-2-flat', material='pla', condition='printed-XY',
           span_mm=L, load_kg=10, joints_json='[180]', knobs_json=json.dumps(dict(slip_modulus_n_per_mm=2000.0)))
k_slip = 2 * 2000.0 / 2
k_ax2 = 1.0 / (1.0 / kp + 1.0 / k_slip)
check('with a stated K = 2000 N/mm per screw: k_slip = n K / 2 = 2000 N/mm, 1/k_ax = 1/%.1f + 1/2000 -> k_ax = %.4f '
      'N/mm; k_theta = k_ax x 33^2 = %.6g N mm/rad (the stated K is a knob, recorded)' % (kp, k_ax2, k_ax2 * 33 ** 2),
      close(rk['k_theta'], k_ax2 * 33 ** 2, 1e-6) and rk['k_theta_bound'] == 'with slip'
      and any('slip_modulus' in x for x in rk['gaps']['knobs']))
rb = quiet(bs.splice_check, m, kind='splice-plate', profile='30-2-flat', material='pla', condition='printed-XY',
           span_mm=L, load_kg=10, joints_json='[180]', knobs_json=json.dumps(dict(plate_faces='both')))
check("plate_faces 'both': d = 30 + 6 = 36 mm, F = M / 36 = %.4f N per plate, k_theta = k_ax d^2 / 2 = %.6g, 2 plates "
      "+ 8 screws + 8 T-nuts + 8 captive nuts per joint" % (M_(180) / 36, kp * 36 ** 2 / 2),
      close(rb['definition']['d_mm'], 36.0) and close(rb['k_theta'], kp * 36 ** 2 / 2, 1e-6)
      and close(next(c for c in rb['checks'] if c['check'] == 'plate tension')['force_n'], M_(180) / 36, 1e-5)
      and [(p['role'], p['count']) for p in rb['definition']['parts']] ==
      [('plate', 2), ('screw', 8), ('tnut', 8), ('captive nut', 8)])

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 4. spliced deflection by the unit-load method, one splice at the third point ==')
secf = bs.section(m, '30-2-flat', 'N')[0]
EIf = E_XY * secf['I']
hand = 5 * w * L ** 4 / (384 * EIf) + M_(180) * m_(180) / kt_p
check('S at 180 mm (= L/3, outside the middle fifth 216..324): delta = 5 w L^4 / (384 E I) + M(180) m(180) / k_theta '
      '= %.6f + %.4f x 90 / %.6g = %.6f mm (E I = %.1f x %.0f, I from the existing integrator)' % (
          5 * w * L ** 4 / (384 * EIf), M_(180), kt_p, hand, E_XY, secf['I']),
      close(rp['deflection']['splice_mm'], hand, 1e-6) and close(rp['deflection']['rigid_mm'],
                                                                   5 * w * L ** 4 / (384 * EIf), 1e-6),
      str(rp['deflection']))
check('the knob path is kept for comparison: k = E I / 30 -> delta_knob = %.6f mm, labelled the stand-in' % (
      5 * w * L ** 4 / (384 * EIf) + M_(180) * 90 / (EIf / 30)),
      close(rp['deflection']['knob_mm'], 5 * w * L ** 4 / (384 * EIf) + M_(180) * 90 / (EIf / 30), 1e-6)
      and 'stand-in' in rp['deflection']['words'])

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 5. placement rule: the middle fifth ==')
r5 = quiet(bs.splice_check, m, kind='core-stud', profile='30-4', material='pla', condition='printed-Z', span_mm=L,
           load_kg=10, joints_json='[270]')
check('a splice at 270 mm (inside 0.4 x 540 .. 0.6 x 540 = 216..324) is REFUSED by default, naming the zone and the '
      'override knob', not r5['ok'] and r5['knob'] == 'joints_json / allow_middle_fifth' and '216..324' in r5['error'])
r6 = quiet(bs.splice_check, m, kind='core-stud', profile='30-4', material='pla', condition='printed-Z', span_mm=L,
           load_kg=10, joints_json='[270]', allow_middle_fifth='test: an override stated on purpose')
check('with allow_middle_fifth=<reason> it is evaluated and the override is recorded on the result',
      r6['ok'] and r6['middle_fifth_override'] == 'test: an override stated on purpose' and r6['placement'][0]['middle_fifth'])
r7 = quiet(bs.splice_check, m, kind='core-stud', profile='30-4', material='pla', condition='printed-Z', span_mm=L,
           load_kg=10, joints_json='[216]')
check('the zone edge 216 mm is allowed (open interval, as beam_split forbids)', r7['ok'])


def split(**p):
    return quiet(call_analysis, m, 'mech-beam-split', p)


def new_beam(length, profile):
    b = quiet(ops.beam_new, m, profile=profile)['beam']
    quiet(ops.beam_set_length, m, beam=b, segment=1, value=length)
    quiet(ops.beam_set_material, m, beam=b, material='pla')
    return b


Mx = 300 * math.sqrt(2) - 30
b540 = new_beam(540.0, '30-2-flat')
s0 = split(beam=b540, capability=CAP, material='pla')
check('agg-0 path unchanged without a splice: 30-2-flat 540 mm lying on fx-300f, max piece = 300 sqrt 2 - 30 = %.3f '
      '-> ceil(540 / %.3f) = 2 equal pieces, joint at 270 (in the middle fifth: agg-0 does not apply the rule); '
      'interface kind unspecified' % (Mx, Mx), s0['ok'] and s0['joints_mm'] == [270.0]
      and s0['interfaces'][0]['retention_scheme'] == '' and s0['splice'] is None, str(s0.get('joints_mm')))
s1 = split(beam=b540, capability=CAP, material='pla', splice='splice-plate')
check('with splice=splice-plate the middle fifth 216..324 is forbidden: greedy reach %.3f (allowed) -> 2 pieces; '
      'earliest joint 540 - %.3f = %.3f; the equal position 270 is inside, its edges 216 / 324 are both 54 mm away, the '
      'lower wins -> pieces 216 + 324 (324 <= %.3f)' % (Mx, Mx, L - Mx, Mx),
      s1['ok'] and s1['joints_mm'] == [216.0] and s1['lengths_mm'] == [216.0, 324.0], str(s1.get('error') or s1.get('lengths_mm')))
T_ = m.objectTables


def rowf(cls, name, k):
    r = T_[cls][name]
    return r[k] if isinstance(r, dict) else getattr(r, k)


iface = s1['interfaces'][0]['name']
check('the splice interface carries the kind: retention_scheme fastener, display "splice 1 at 216 mm (splice-plate)", '
      'the parts per joint, the joint model and k_theta in the notes',
      rowf('InterfaceDefinition', iface, 'retention_scheme') == 'fastener'
      and rowf('InterfaceDefinition', iface, 'display_name') == 'splice 1 at 216 mm (splice-plate)'
      and json.loads(rowf('InterfaceDefinition', iface, 'retention_material_requirements_json'))['kind'] == 'splice-plate'
      and 'plate_rotational_stiffness' in rowf('InterfaceDefinition', iface, 'equation_refs_json')
      and 'k_theta' in rowf('InterfaceDefinition', iface, 'notes'))
mem = json.loads(rowf('CompositionNode', s1['node'], 'members_json'))
hw = {h['role']: h['quantity'] for h in s1['splice']['hardware']}
check('the node members are the 2 pieces + the splice parts of 1 joint: plate x 1, M5x14 x 4, sloped T-nut x 4, '
      'ISO 4035 M5 x 4 (2 per side x 2 sides); 6 members, quantities 1, 1, 1, 4, 4, 4',
      len(mem) == 6 and [x['quantity'] for x in mem] == [1, 1, 1, 4, 4, 4]
      and hw == {'plate': 1, 'screw': 4, 'tnut': 4, 'captive nut': 4}
      and all(x['ref'] in T_['PartComponentDefinition'] for x in mem), str((mem, hw)))
s2 = split(beam=b540, capability=CAP, material='pla', splice='splice-plate',
           middle_fifth_override='test: a joint at mid-span stated on purpose')
check('with middle_fifth_override the equal joint 270 is kept and the override is recorded on the result and on the '
      'interface notes', s2['ok'] and s2['joints_mm'] == [270.0]
      and s2['splice']['rule']['override'] == 'test: a joint at mid-span stated on purpose'
      and 'INSIDE the middle fifth' in rowf('InterfaceDefinition', s2['interfaces'][0]['name'], 'notes'))
s3 = split(beam=b540, capability=CAP, material='pla', splice='splice-plate', stagger_json='[216]')
check('stagger from a parallel member\'s splice at 216 (+-60 mm): zones 156..276 + 216..324 = 156..324; window '
      '[%.3f, %.3f]; edges 156 (114 away) / 324 (54) -> 324: pieces 324 + 216' % (L - Mx, Mx),
      s3['ok'] and s3['joints_mm'] == [324.0] and s3['splice']['rule']['stagger_zones'] == [[156.0, 276.0]],
      str(s3.get('joints_mm')))
b4 = new_beam(540.0, '30-4')
s5 = split(beam=b4, capability=CAP, material='pla', splice='splice-plate')
check('a splice plate on the standard four-slot 30-4 is REFUSED with the reason: no T-nut row fits the p30-s8 slot '
      '(each catalogue nut named with its problem)', not s5['ok'] and 'no T-nut fits the p30-s8 slot' in s5['error']
      and 'tnut-sliding-slot8' in s5['error'], str(s5.get('error'))[:300])
s6 = split(beam=b4, capability=CAP, material='pla', splice='core-stud')
check('the same 30-4 beam with a core stud prints standing (lying is refused): max piece = build_z 270; ceil(540 / '
      '270) = 2 puts the joint at 270, inside the zone; greedy reach 270 -> 216, 486, 540 = 3 pieces; earliest 54 / '
      '324; joints nearest 180 / 360 in windows [54, 216] / [324, 450] -> 180 / 360: 3 x 180 mm, 2 studs',
      s6['ok'] and s6['joints_mm'] == [180.0, 360.0] and s6['lengths_mm'] == [180.0, 180.0, 180.0]
      and {h['role']: h['quantity'] for h in s6['splice']['hardware']} == {'stud': 2}, str(s6.get('error') or s6.get('lengths_mm')))

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 6. a named splice definition in the beam strategy study ==')
so = quiet(call_analysis, m, 'mech-beam-strategy-study', dict(
    study='agg1-shelf', span_mm=L, material='pla', profile='30-4', capability=CAP, load_kg=10.0,
    load_basis='ruling 2026-11-28: 10 kg per beam', strategies='S2',
    splice_json=json.dumps(dict(kind='splice-plate'))))
det = so.get('details', {}).get('S2', {})
stf = det.get('stiffness', {})
check('the study accepts splice_json: S2 (30-2-flat lying) on fx-300f is 2 pieces with its joint at 270 (the study '
      'applies only the forbidden zones it is given); its headline delta is the unit-load value with the plate k_theta '
      '(%.6g): 5 w L^4 / (384 E I) + M(270) x 135 / k_theta; the knob delta is kept, labelled the stand-in' % kt_p,
      so.get('ok') and stf.get('splice', {}).get('ok') and close(stf['splice']['k_theta'], kt_p, 1e-6)
      and close(stf['delta_splice_mm'], 5 * w * L ** 4 / (384 * EIf) + M_(270) * m_(270) / kt_p, 1e-3)
      and stf.get('delta_knob_mm') is not None and 'no-slip' in stf['splice']['bound']
      and close(det['delta_mm'], stf['delta_splice_mm'], 1e-9), str(stf)[:400])
check('and the parts list names the splice parts (plate, screws, T-nuts, captive nuts) instead of "kind not chosen"',
      any('splice splice-plate' in i['item'] for i in det['parts']['items'])
      and not any('kind not chosen' in i['item'] for i in det['parts']['items']))
so2 = quiet(call_analysis, m, 'mech-beam-strategy-study', dict(
    study='agg1-shelf', span_mm=L, material='pla', profile='30-4', capability=CAP, load_kg=10.0,
    load_basis='ruling 2026-11-28: 10 kg per beam', strategies='S2'))
check('without splice_json the study is the knob path as before (headline = the knob delta; a different revision)',
      so2.get('ok') and so2['revision'] != so['revision']
      and close(so2['details']['S2']['delta_mm'], so2['details']['S2']['stiffness']['delta_knob_mm'], 1e-9)
      and 'splice' not in so2['details']['S2']['stiffness'])

# ---------------------------------------------------------------------------------------------------------------------
print('\n== 7. FEM comparison of a plated splice ==')
fem = rp['fem']
check('not run, and the result says why: solve_elasticity_2d meshes one rectangle (one optional circular hole) of one '
      'material; a plated butt splice is a multi-body, non-rectangular domain', fem['run'] is False
      and 'ONE rectangle' in fem['why'] and 'hole_radius' in fem['parameters'])

print('\n%d/%d checks passed' % (sum(_results), len(_results)))
if not all(_results):
    sys.exit(1)
