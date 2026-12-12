"""
@module material_origami.material_origami_selftest

arc mor: the seeded rows are well formed (every pattern and joint has a basis and a source; excluded rows say why;
capabilities point at known keys), and the checks give the verdicts the data implies, including reproducing the
fold survey's hand-thickness table from the equation rows.

Run: PYTHONPATH=.:modules python3 -m material_origami.material_origami_selftest
"""
import json
import math
import sys
from types import SimpleNamespace

from material_origami.custom.origami_checks import basis_register, fold_check, fold_line_check, joint_options
from material_origami.material_origami_seed import (MATERIAL_ORIGAMI_SEED_PAIRS, SEED_FOLD_CAPABILITIES,
                                                    SEED_JOINT_CAPABILITIES, SEED_JOINT_TYPES, SEED_LINE_PATTERNS,
                                                    SEED_MOR_ANALYSES, SEED_MOR_SOLUTIONS)
from material_origami.objects.origami._shared import (BASIS_KINDS, BASIS_STATUSES, JOINT_FAMILIES,
                                                      LINE_PATTERN_KINDS, SOURCE_LABELS)

_results = []


def check(label, cond, detail=''):
    _results.append(bool(cond))
    print(('\033[92mPASS\033[0m' if cond else '\033[91mFAIL\033[0m') + ': ' + label + (('  [%s]' % (detail,)) if not cond else ''))


print('== seed rows ==')
check('names unique per class', all(len(rows) == len({r['name'] for r in rows}) for _, _, rows in MATERIAL_ORIGAMI_SEED_PAIRS))
based = SEED_LINE_PATTERNS + SEED_JOINT_TYPES
bad = [r['name'] for r in based if not (r['basis_kind'] in BASIS_KINDS and r['basis_status'] in BASIS_STATUSES
                                        and r['basis_ref'] and r['basis_note'] and r['source']
                                        and r['status_checked_on'] and r['source_label'] in SOURCE_LABELS)]
check('every pattern and joint has a known basis kind, a reference, a note, a source and a checked date', not bad, bad)
check('patent bases have a patent number (US...)', all('US' in r['basis_ref'] for r in based
                                                         if r['basis_kind'] == 'expired-patent'))
check('abandoned applications are excluded (D-msj-1)', all(r['basis_status'] == 'excluded' for r in based
                                                            if 'abandoned' in r['basis_note']))
check('no NC / ND licence anywhere', not [r['name'] for r in based if any(x in r['licence'].upper() for x in ('-NC', '-ND'))])
check('kinds and families from the vocabularies', all(r['kind'] in LINE_PATTERN_KINDS for r in SEED_LINE_PATTERNS)
      and all(r['family'] in JOINT_FAMILIES for r in SEED_JOINT_TYPES))
check('capability keys known, low <= high', all(r['key'] in ('min_radius_t', 'flow_stress_MPa', 'slots_allowed')
                                                and r['low'] <= r['high'] for r in SEED_FOLD_CAPABILITIES))
jt = {r['name'] for r in SEED_JOINT_TYPES}
check('joint data point at joint types, low <= value <= high where a value is given',
      all(c['joint_type_ref'] in jt and c['low'] <= c['high'] and (not c['value'] or c['low'] <= c['value'] <= c['high'])
          for c in SEED_JOINT_CAPABILITIES))
check('one solution per analysis', len(SEED_MOR_ANALYSES) == len(SEED_MOR_SOLUTIONS) == 8)

print('== fold survey §A.6 table reproduced (b = 300 mm, 0.5 m lever, 200 N, plain / slot phi 0.3) ==')
table = {('steel-dc01', 'annealed'): (1.7, 3.1), ('ss-304', 'annealed'): (1.5, 2.7), ('al-5052', 'H32'): (2.0, 3.6),
         ('al-6061', 'O'): (2.8, 5.2), ('cu-c110', 'soft'): (2.4, 4.4), ('brass-c260', 'H02'): (1.5, 2.8)}
for (mk, tp), (plain, slot) in table.items():
    got = [fold_check(None, mk, tp, 1.0, 10, 'line-plain', 300, phi, 'hand', 0.5)['checks']['hand_force']['max_hand_thickness_mm']
           for phi in (1.0, 0.3)]
    check('%s %s: %.1f / %.1f mm' % (mk, tp, plain, slot), abs(got[0] - plain) <= 0.06 and abs(got[1] - slot) <= 0.06, got)

print('== fold checks ==')
r = fold_check(None, 'steel-dc01', 'annealed', 2.0, 1.0, 'line-plain', 300, None, 'hand', 0.5)
check('2 mm mild steel plain, 0.5 m lever: hand force fails (> 200 N)', r['checks']['hand_force']['verdict'] == 'fails', r)
check('... the machine route is not hand-force limited', 'hand_force' not in
      fold_check(None, 'steel-dc01', 'annealed', 2.0, 1.0, 'line-plain', 300, None, 'machine')['checks'])
r = fold_check(None, 'al-6061', 'T6', 1.6, 1.0, 'line-slot-row', 300, 0.3, 'hand', 0.5)
check('6061-T6 slot row: slots not allowed, radius 1.0 < 2t fails', r['checks']['slots_allowed']['verdict'] == 'fails'
      and r['checks']['min_radius']['verdict'] == 'fails' and r['verdict'] == 'fails', r['checks'])
r = fold_check(None, 'al-6061', 'T4', 2.0, 4.0, 'line-plain', 300)
check('6061-T4 2.0 mm between table rows takes the worse neighbour (2t = 4.0 mm) and passes at 4.0',
      r['checks']['min_radius']['verdict'] == 'passes' and r['checks']['min_radius']['min_radius_mm'] == 4.0, r['checks'])
check('... no flow-stress row for T4: hand force unknown, never a pass', r['checks']['hand_force']['verdict'] == 'unknown')
check('outside the radius table -> unknown', fold_check(None, 'al-6061', 'T6', 6.0, 20, 'line-plain')['checks']
      ['min_radius']['verdict'] == 'unknown')
r = fold_check(None, 'al-5052', 'H32', 1.6, 0.5, 'line-smile-slit', 300, None, 'hand', 0.5,
               json.dumps({'jog_t': 0.3, 'kerf_t': 0.5, 'strap_t': 1.0, 'strap_angle_deg': 20}))
check('smile slit with kerf 0.5t > 0.3t fails its pattern rule', r['checks']['pattern_rules']['verdict'] == 'fails', r['checks'])
check('... and its patent basis passes with the USPTO check owed', r['checks']['basis']['verdict'] == 'passes'
      and 'USPTO' in r['checks']['basis']['owed'])
check('excluded J-section pattern is refused', fold_check(None, 'al-5052', 'H32', 1.0, 1.0,
                                                          'line-j-section-joinder')['verdict'] == 'refused')
check('missing thickness is an error, not a verdict', not fold_check(None, 'al-5052', 'H32', None)['ok'])

print('== stored fold line ==')
mgr = SimpleNamespace(objectTables={
    'OrigamiSheet': {'s1': SimpleNamespace(name='s1', material_key='steel-dc01', temper='annealed', thickness_mm=1.0)},
    'OrigamiFoldLine': {'f1': SimpleNamespace(name='f1', sheet_ref='s1', polyline_json='[[0,0],[300,0]]',
                                              inside_radius_mm=1.0, line_pattern_ref='line-plain', bridge_fraction=1.0,
                                              route='hand', lever_m=0.5, pattern_params_json='{}')}})
r = fold_line_check(mgr, 'f1')
check('fold line: width from its polyline (300 mm), 1 mm steel passes', r['verdict'] == 'passes'
      and r['checks']['hand_force']['force_N'] < 200, r)

print('== joints ==')
j = joint_options(None, 'al-6061', 'T6', 1.0, 'metal')
refused = {x['joint'] for x in j['refused']}
check('6061-T6: no clinch (cracks), no snap-lock (soft Al)', {'joint-round-clinch', 'joint-snap-lock'} <= refused, refused)
check('fold-formed joints listed before bought rivets (D-msj-2)', [u['fold_formed'] for u in j['usable']]
      == sorted([u['fold_formed'] for u in j['usable']], reverse=True))
j = joint_options(None, 'al-6061', 'O', 1.5, 'metal', demand_kN=1.0)
cl = next(u for u in j['usable'] if u['joint'] == 'joint-round-clinch')
check('6061-O clinch at 1 kN demand: low 1.0 kN < 2 kN -> fails (D-msj-3, LOW value)',
      cl['strength']['verdict'] == 'fails' and cl['strength']['needed_kN'] == 2.0, cl['strength'])
tw = next(u for u in j['usable'] if u['joint'] == 'joint-twist-tab')
check('twist tab has no strength data: unknown, not a pass', tw['strength']['verdict'] == 'unknown')
p = joint_options(None, 'plywood', '', 18, 'plywood', demand_kN=3.0)
tie = next(u for u in p['usable'] if u['joint'] == 'joint-plywood-tie')
check('18 mm plywood TIE at 3 kN: low 6.36 kN >= 6 kN passes', tie['strength']['verdict'] == 'passes', tie['strength'])
print('== through the solution graph (blank params as a live solution passes them) ==')
from polariNoCode import graph_builder as _gb
_mgr = SimpleNamespace(idList=[], objectTables={'AnalysisDefinition': {a['name']: SimpleNamespace(**a) for a in SEED_MOR_ANALYSES}})
_sol = next(s for s in SEED_MOR_SOLUTIONS if s['name'] == 'mor-run-fold-check')
_ret = _gb.execute(json.loads(_sol['definition']), manager=_mgr, params={'material_key': 'steel-dc01', 'temper': 'annealed',
                                                                        'thickness_mm': 2.0, 'fold_width_mm': 300}).final_return_value
check('solution with route / lever / pattern not given: hand force still checked (2 mm steel fails), defaults listed',
      _ret['checks']['hand_force']['verdict'] == 'fails' and set(_ret['assumed_defaults']) == {'line_pattern', 'route', 'lever_m'},
      _ret.get('checks', {}).get('hand_force'))
b = basis_register()
check('basis register: every row listed, one excluded', len(b['rows']) == len(based) and b['excluded'] == 1, b['excluded'])

print('== mor-2: units, assemblies, wood damping, crush fuses ==')
import importlib  # noqa: E402
from material_origami.custom.assembly_checks import assembly_check, damping_check, fuse_check, unit_check  # noqa: E402
check('every mor-2 analysis resolves to a read-only callable',
      all(getattr(getattr(importlib.import_module(a['callable_ref'].split(':')[0]), a['callable_ref'].split(':')[1]),
                  '_polari_read_only', True) for a in SEED_MOR_ANALYSES))


def ns(rows):
    return {r['name']: SimpleNamespace(**r) for r in rows}


def sheet(name, kind, mk, temper, t):
    return dict(name=name, display_name='', sheet_kind=kind, material_key=mk, material_ref='', temper=temper,
                thickness_mm=t, grain_dir_json='[]', outline_shape_ref='', cut_route_refs_json='[]', fold_json='{}')


def fline(name, sheet_ref, r, order=1, pattern='line-kerf-dense-linear'):
    return dict(name=name, sheet_ref=sheet_ref, polyline_json='[[0, 0], [100, 0]]', assignment='V',
                fold_angle_deg=90.0, inside_radius_mm=r, line_pattern_ref=pattern,
                pattern_params_json='{}', bridge_fraction=1.0, fold_order=order, overbend_deg=0.0, relief_json='[]',
                route='machine')


def unit(name, role, sheets):
    return dict(name=name, display_name='', role=role, sheet_refs_json=json.dumps(sheets))


def ji(name, a, b, jt, **kw):
    d = dict(name=name, assembly_ref='asm:t', unit_a=a, port_a='', unit_b=b, port_b='', joint_type_ref=jt,
             constrained_dof=0, load_path='primary', attachment='fold-formed', fastener_material='', isolated=False,
             disc_spring_travel_mm=0.0, error_mm=0.1, params_json='{}')
    d.update(kw)
    return d


def asm(**kw):
    d = dict(name='asm:t', units_json=json.dumps([dict(id='F1', unit_ref='unit:frame'), dict(id='F2', unit_ref='unit:frame'),
                                                   dict(id='B', unit_ref='unit:bracket'), dict(id='D', unit_ref='unit:damper')]),
             datum_kind='grid', grid_ref='', allowed_error_mm=0.25, closure_unit='', intended_mobility=0,
             wood_mc_max_pct=12.0, max_temp_C=40.0, environment_class='indoor')
    d.update(kw)
    return d


SHEETS = [sheet('sheet:frame', 'metal', 'steel-dc01', 'annealed', 2.0), sheet('sheet:bracket', 'metal', 'al-6061', 'O', 1.5),
          sheet('sheet:ply', 'plywood', 'plywood-birch', 'pf-bonded', 3.0), sheet('sheet:ply-tight', 'plywood', 'plywood-birch', 'pf-bonded', 3.0)]
FOLDS = [fline('fl:frame', 'sheet:frame', 3.0, pattern='line-plain'),
         fline('fl:bracket', 'sheet:bracket', 3.0, pattern='line-plain'), fline('fl:ply-1', 'sheet:ply', 60.0), fline('fl:ply-2', 'sheet:ply', 50.0, 2), fline('fl:tight', 'sheet:ply-tight', 40.0)]
UNITS = [unit('unit:frame', 'structure', ['sheet:frame']), unit('unit:bracket', 'structure', ['sheet:bracket']),
         unit('unit:damper', 'damper', ['sheet:ply']), unit('unit:tight', 'crush-fuse', ['sheet:ply-tight'])]
JOINTS = [ji('j:f1', 'F1', 'datum', 'joint-pittsburgh-lock', error_mm=0.1), ji('j:f2', 'F2', 'datum', 'joint-pittsburgh-lock', error_mm=0.1),
          ji('j:b', 'B', 'F1', 'joint-standing-seam', error_mm=0.2),
          ji('j:d', 'D', 'F2', 'joint-plywood-tie', load_path='parallel', attachment='bearing',
             fastener_material='stainless-316', error_mm=0.25)]


def M(asm_row=None, joints=JOINTS, extra=None):
    t = {'OrigamiSheet': ns(SHEETS), 'OrigamiFoldLine': ns(FOLDS), 'OrigamiUnit': ns(UNITS),
         'OrigamiAssembly': ns([asm_row or asm()]), 'OrigamiJointInstance': ns(joints)}
    t.update(extra or {})
    return SimpleNamespace(idList=[], objectTables=t)


u = unit_check(M(), 'unit:damper')
check('3 mm birch kerf unit: radii 60 and 50 mm >= 50/3 t x 3 = 50 mm (Grasos 2026) -> passes',
      u['verdict'] == 'passes' and len(u['folds']) == 2, u)
check('40 mm kerf fold -> fails the measured minimum', unit_check(M(), 'unit:tight')['verdict'] == 'fails')
fc = fold_check(None, 'plywood-birch', 'pf-bonded', 3.0, 60.0, line_pattern='line-kerf-hinge', route='machine')
check('the kerf radius row holds only for its own pattern: another kerf pattern -> unknown',
      fc['checks']['min_radius']['verdict'] == 'unknown', fc['checks']['min_radius'])
a = assembly_check(M(), 'asm:t')
check('5 bodies (datum + 4), joints remove 6+6+6+6 = 24 = 6 x 4: mobility 0, exactly constrained',
      a['checks']['mobility']['mobility'] == 0 and a['checks']['mobility']['verdict'] == 'passes', a['checks']['mobility'])
check('grid datum: worst single joint 0.25 <= 0.25 mm passes (errors do not add)',
      a['checks']['error_budget']['verdict'] == 'passes' and a['checks']['error_budget']['worst_joint_mm'] == 0.25)
wm = a['checks']['wood_at_metal']['joints'][0]['checks']
check('plywood to steel joint: MC 12 <= 15, 40 <= 80 C, stainless, bearing -> passes; no galvanic check on steel',
      a['checks']['wood_at_metal']['verdict'] == 'passes' and 'galvanic' not in wm and len(a['checks']['wood_at_metal']['joints']) == 1, wm)
check('whole assembly passes', a['verdict'] == 'passes', {k: v['verdict'] for k, v in a['checks'].items()})
mech = assembly_check(M(joints=JOINTS[:3] + [dict(JOINTS[3], joint_type_ref='joint-round-clinch')]), 'asm:t')
check('the damper on one round clinch (5 DOF) leaves 1 DOF: a mechanism -> fails',
      mech['checks']['mobility']['mobility'] == 1 and mech['checks']['mobility']['verdict'] == 'fails')
loop = JOINTS + [ji('j:close', 'B', 'F2', 'joint-standing-seam', error_mm=0.1)]
lp = assembly_check(M(joints=loop), 'asm:t')
check('a joint closing a loop: over-constrained by 6 and no closure member -> needs-check',
      lp['checks']['mobility']['mobility'] == -6 and lp['checks']['error_budget']['loops']['verdict'] == 'needs-check'
      and lp['verdict'] == 'needs-check', lp['checks'])
check('naming the closure member clears the loop check',
      assembly_check(M(asm(closure_unit='B'), joints=loop), 'asm:t')['checks']['error_budget']['loops']['verdict'] == 'passes')
_es = [0.1, 0.1, 0.2, 0.25]                     # longest run B-F1-datum-F2-D uses all four joints
_wc, _rss = sum(_es), math.sqrt(sum(e * e for e in _es))
for allowed, want in ((0.7, 'passes'), (0.4, 'needs-check'), (0.3, 'fails')):
    ch = assembly_check(M(asm(datum_kind='chain', allowed_error_mm=allowed)), 'asm:t')['checks']['error_budget']
    check('chain datum, allowed %.2f mm: worst case %.2f, RSS %.4f -> %s' % (allowed, _wc, _rss, want),
          ch['verdict'] == want and abs(ch['worst_case_mm'] - _wc) < 1e-9 and abs(ch['rss_mm'] - _rss) < 1e-6, ch)
al = assembly_check(M(joints=JOINTS[:3] + [dict(JOINTS[3], unit_b='B')]), 'asm:t')['checks']['wood_at_metal']
check('plywood on aluminium, not isolated -> galvanic fails', al['joints'][0]['checks']['galvanic']['verdict'] == 'fails')
check('isolated -> galvanic passes', assembly_check(M(joints=JOINTS[:3] + [dict(JOINTS[3], unit_b='B', isolated=True)]),
                                                    'asm:t')['checks']['wood_at_metal']['joints'][0]['checks']['galvanic']['verdict'] == 'passes')
sh = assembly_check(M(joints=JOINTS[:3] + [dict(JOINTS[3], load_path='primary', attachment='friction-clamp')]), 'asm:t')
check('plywood clamped by friction in the primary metal path (the shim case) -> refused',
      sh['checks']['wood_at_metal']['joints'][0]['checks']['load_path']['verdict'] == 'refused')
check('wood MC 18 % at a metal joint -> fails (corrosion above 15 %)',
      assembly_check(M(asm(wood_mc_max_pct=18.0)), 'asm:t')['checks']['wood_at_metal']['joints'][0]['checks']['moisture']['verdict'] == 'fails')
check('service MC not stated -> unknown, never a pass',
      assembly_check(M(asm(wood_mc_max_pct=0.0)), 'asm:t')['checks']['wood_at_metal']['verdict'] == 'unknown')
check('galvanised fastener -> needs-check', assembly_check(M(joints=JOINTS[:3] + [dict(JOINTS[3], fastener_material='galvanised')]),
                                                           'asm:t')['checks']['wood_at_metal']['joints'][0]['checks']['fastener']['verdict'] == 'needs-check')


def damper(**kw):
    # band values as stated test inputs: spruce damping ratio 0.0048-0.0090 (Merhar 2024, Polymers 16:1313, CC BY)
    # -> eta = 2 zeta; steel 6e-4..1e-3 (Aggogeri 2017, Materials 10:297, CC BY)
    d = dict(name='damper:t', assembly_ref='asm:t', unit_ref='D', placement='parallel', mode_label='frame bending 1',
             strain_energy_fraction=0.0, k_element_N_per_mm=200.0, k_metal_N_per_mm=1800.0, eta_low=0.0096,
             eta_high=0.018, eta_source='Merhar 2024', eta_mc_range_json='[7.2, 19.1]', eta_temp_range_json='[20, 25]',
             eta_metal_low=0.0006, eta_metal_high=0.001, eta_metal_source='Aggogeri 2017', target_eta=0.0,
             stress_amplitude_MPa=5.0, mor_MPa=80.0, service_cycles=1e7)
    d.update(kw)
    return d


def D(asm_row=None, **kw):
    return damping_check(M(asm_row, extra={'OrigamiDampingElement': ns([damper(**kw)])}), 'damper:t')


d = D(asm(max_temp_C=22.0))
lf = d['checks']['loss_factor']
check('parallel element k 200 vs 1800: f = 0.1; eta = 0.1 x 0.0096 + 0.9 x 0.0006 = 0.0015 .. 0.0027 (MSE, hand)',
      abs(lf['strain_energy_fraction'] - 0.1) < 1e-12 and abs(lf['eta_mode_low'] - 0.0015) < 1e-9
      and abs(lf['eta_mode_high'] - 0.0027) < 1e-9 and lf['gain_over_metal'] == [2.5, 2.7], lf)
check('MC 12 and 22 C inside the measured band; 5 MPa <= 0.28 x 80; 1e7 cycles: all pass', d['verdict'] == 'passes', d['checks'])
check('target eta 0.002 lies inside the band -> needs-check; 0.003 above it -> fails',
      D(asm(max_temp_C=22.0), target_eta=0.002)['checks']['loss_factor']['verdict'] == 'needs-check'
      and D(asm(max_temp_C=22.0), target_eta=0.003)['checks']['loss_factor']['verdict'] == 'fails')
check('service at 40 C, band measured at 20-25 C -> needs-check (damping drifts with temperature)',
      D()['checks']['band_conditions']['verdict'] == 'needs-check')
check('series placement -> refused', D(placement='series')['verdict'] == 'refused')
check('shear layer with no stated strain-energy fraction -> unknown (RKU / FE not built)',
      D(placement='shear-layer')['checks']['loss_factor']['verdict'] == 'unknown')
check('stated fraction overrides the stiffness ratio', D(strain_energy_fraction=0.3)['checks']['loss_factor']['strain_energy_fraction'] == 0.3)
check('25 MPa > 0.28 x 80 = 22.4 -> fatigue fails', D(stress_amplitude_MPa=25.0)['checks']['fatigue']['verdict'] == 'fails')
check('6e7 cycles: past the 30e6 the table covers -> needs-check', D(service_cycles=6e7)['checks']['fatigue']['verdict'] == 'needs-check')
check('no metal band -> unknown', D(eta_metal_low=0.0)['checks']['loss_factor']['verdict'] == 'unknown')


def fuse(**kw):
    d = dict(name='fuse:t', assembly_ref='asm:t', unit_ref='unit:damper', fault='press over-closure',
             plateau_force_low_N=4000.0, plateau_force_high_N=5000.0, plateau_source='fixture (crush test owed)',
             stroke_mm=20.0, event_energy_J=50.0, normal_max_force_N=2000.0, margin=1.5, protected_capacity_N=8000.0,
             protected_member='platen guide', detection='both', coded_resistance_ohm=4700.0, in_enable_loop=True,
             geometry_lock_note='the closed-height switch sits on the fuse: a short fuse never reaches it',
             state='intact', inspected_on='2026-12-11')
    d.update(kw)
    return d


def Z(**kw):
    return fuse_check(M(extra={'OrigamiCrushFuse': ns([fuse(**kw)])}), 'fuse:t')


z = Z()
check('fuse: 4000 >= 1.5 x 2000, 5000 < 8000, 4000 N x 20 mm = 80 J >= 50 J, both channels, intact -> passes',
      z['verdict'] == 'passes' and z['checks']['energy']['absorbs_J'] == 80.0, z['checks'])
check('no detection channel -> refused', Z(detection='none')['verdict'] == 'refused')
check('break-wire with no coded resistance (a jumper would pass) -> fails',
      Z(detection='break-wire', coded_resistance_ohm=0.0)['checks']['detection']['verdict'] == 'fails')
check('break-wire not in the hardware enable loop -> fails',
      Z(detection='break-wire', in_enable_loop=False)['checks']['detection']['verdict'] == 'fails')
check('geometry lock with no note -> fails', Z(detection='geometry-lock', geometry_lock_note='')['checks']['detection']['verdict'] == 'fails')
check('crushed -> fails: replace before running', Z(state='crushed')['checks']['state']['verdict'] == 'fails')
check('normal force 3000 x 1.5 = 4500 > 4000: would trip in normal running -> fails',
      Z(normal_max_force_N=3000.0)['checks']['no_trip']['verdict'] == 'fails')
check('member capacity 4500 < plateau high 5000: member yields first -> fails',
      Z(protected_capacity_N=4500.0)['checks']['protects']['verdict'] == 'fails')
check('event 100 J > 80 J -> bottoms out, fails', Z(event_energy_J=100.0)['checks']['energy']['verdict'] == 'fails')
check('no crush-test source -> plateau unknown (no folded-wood crush data held)',
      Z(plateau_source='')['checks']['plateau']['verdict'] == 'unknown')
check('a fuse on a unit whose fold is below the minimum radius -> fails', Z(unit_ref='unit:tight')['verdict'] == 'fails')

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
