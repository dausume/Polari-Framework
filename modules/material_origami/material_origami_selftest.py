"""
@module material_origami.material_origami_selftest

arc mor: the seeded rows are well formed (every pattern and joint has a basis and a source; excluded rows say why;
capabilities point at known keys), and the checks give the verdicts the data implies, including reproducing the
fold survey's hand-thickness table from the equation rows.

Run: PYTHONPATH=.:modules python3 -m material_origami.material_origami_selftest
"""
import json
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
check('one solution per analysis', len(SEED_MOR_ANALYSES) == len(SEED_MOR_SOLUTIONS) == 4)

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

n = len(_results)
print('\n%d/%d checks passed' % (sum(_results), n))
sys.exit(0 if all(_results) else 1)
