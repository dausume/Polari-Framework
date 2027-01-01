"""Selftest of the Structural Shelving case studies.  From modules/: PYTHONPATH=.:.. python3 -m shelving.structural_shelving_selftest"""
import json
import sys

from shelving.custom import case_studies as C
from shelving.custom import wire_unit as S

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


cases, samples, ranges = C.case_rows(), C.sample_rows(), C.range_rows()
names = {c['name'] for c in cases}
P_ = lambda n: {p['what']: p for p in json.loads(next(c for c in cases if c['name'] == n)['predicted_json'])}
check('%d CASES, %d TEST PIECES, %d SEARCH RANGES: every name once, every state known, every test piece belongs to a case' % (len(cases), len(samples), len(ranges)), len(names) == len(cases) and len({s['name'] for s in samples}) == len(samples)
      and len({r['name'] for r in ranges}) == len(ranges) and all(c['state'] in C.STATES for c in cases + samples) and all(s['case_ref'] in names for s in samples), [s['name'] for s in samples])
check('NOTHING IS PASSED OFF AS MEASURED: no measurement in any row, no case or piece called made or tested', all(c['measured_json'] == '[]' for c in cases) and all(s['measured_value'] is None for s in samples)
      and not [r for r in cases + samples if r['state'] in ('made', 'tested')])
check('a case that is only planned has no figures, one that is drawn names its design, and every case says what is open', all((json.loads(c['predicted_json']) == []) == (c['state'] == 'planned') and (c['design_ref'] or c['state'] == 'planned')
      and json.loads(c['open_json']) for c in cases))
over = {c['name']: [p['what'] for p in json.loads(c['predicted_json']) if p['value'] is not None and p['limit'] and (p['value'] < p['limit'] if p['unit'] == 'times' else p['value'] > p['limit'])] for c in cases}
bad = {k for k, v in over.items() if v}
check('the drawn shelves meet the task by calculation; the hollow print fails and is kept; plywood laid the wrong way would sag too far, and that is shown', bad == {'case-shelf-printed-hollow', 'case-shelf-plywood-layers', 'case-shelf-plywood-folded'}
      and over['case-shelf-plywood-layers'] == ['sag if the floor were cut the other way'], over)
f = lambda text: {c['name'] for c in C.find(cases, text)}
check('SEARCH: by material, by way of making, by behaviour, by two words at once', f('al-5052 bent') == {'case-shelf-aluminium-bent'} and f('die formed') == {'case-shelf-steel-die-formed'} and f('origami') == {'case-shelf-plywood-folded'}
      and f('anisotropic') == {'case-shelf-printed-solid', 'case-shelf-plywood-layers', 'case-shelf-plywood-folded'} and 'case-shelf-steel-wire' in f('wire') and not f('unobtainium'), (f('origami'), f('anisotropic'), f('die formed')))
al, an = (next(s for s in samples if s['name'] == 'sample-strip-plywood-' + k) for k in ('along', 'across'))
check('ANISOTROPY AS TWO TEST PIECES: %.0f g along the grain and %.0f g across it for the same 3 mm of sag, a ratio of %.1f' % (al['predicted_value'], an['predicted_value'], al['predicted_value'] / an['predicted_value']),
      abs(al['predicted_value'] / an['predicted_value'] - 14750 / 1300) < 0.01)
r = C.strip_result(grams='800', sag_mm='3', width_mm='50', thickness_mm='3', span_mm='300', sample='sample-strip-plywood-along')
check('A MEASUREMENT TURNS INTO A STIFFNESS: 800 g gives %.0f MPa, %.0f %% off the figure in use; by hand F L3 / (4 b t3 s)' % (r['modulus_mpa'], r['off_percent']), abs(r['modulus_mpa'] - 0.8 * 9.80665 * 300 ** 3 / (4 * 50 * 27 * 3)) < 0.06
      and abs(r['off_percent'] - (r['modulus_mpa'] / 14750 - 1) * 100) < 0.1 and not C.strip_result(grams='', sag_mm='3')['ok'] and C.strip_result(grams='159', sag_mm='3', width_mm='50', thickness_mm='1', sample='sample-strip-aluminium-along')['used_in_searches_mpa'] == 70000.0, r)
check('comparing: nothing before it is measured; then how far off, and passed or not', C.compare(al) is None and abs(C.compare(dict(al, measured_value=al['predicted_value'] * 0.9))['off_percent'] + 10) < 1e-6
      and C.compare(dict(next(s for s in samples if s['name'] == 'sample-corner-finger'), measured_value=9.0)) == dict(ratio=None, off_percent=None, passed=True))
low = {(x['material_ref'], x['direction'], x['span_mm']): x for x in ranges}
check('RANGES: each needs more thickness for a wider floor; across the grain plywood needs %.1f times as much; at 300 mm across the grain one laser pass is not enough' % (14750 / 1300.0) ** (1 / 3.0),
      all(a['low'] < b['low'] or (a['low'] == b['low'] and 'grains' in a['set_by'] and 'grains' in b['set_by']) for a, b in zip(ranges, ranges[1:]) if a['name'].rsplit('-', 1)[0] == b['name'].rsplit('-', 1)[0]) and low['birch-plywood', 'across the outer grain', 300.0]['reachable'] == 'no'
      and abs(low['birch-plywood', 'across the outer grain', 82.4]['low'] / low['birch-plywood', 'along the outer grain', 82.4]['low'] - (14750 / 1300.0) ** (1 / 3.0)) < 2e-3)
k = S.need(55.0, 4)
w = S.search(k, (1.6, 2.0, 2.5, 3.0, 4.0, 5.0), (5.0, 8.0, 10.0, 15.0, 20.0), 210000.0, 105.0)
check('WIRE: floor of %.1f mm wire every %.0f mm, rails of %.0f, feet of %.0f; every floor kept meets sag and stress, every other says why not' % (w['floor']['d'], w['floor']['pitch'], w['rail']['d'], w['foot']['d']),
      len(w['floors']) + len(w['ruled_out']) == 30 and all(x['sag'] <= k['sag'] and x['mpa'] <= 105 for x in w['floors']) and all(x[2] for x in w['ruled_out']) and all(x['kg'] >= w['floor']['kg'] for x in w['floors'])
      and S.foot(k, 4.0, 210000.0)['mpa'] > 105 and not S.search(k, (0.5,), (20.0,), 210000.0, 105.0)['floor'], w['ruled_out'])
pair = {c['name']: c['twin_ref'] for c in cases}
bars = [n for n in pair if any(w in n for w in ('t-slot', 'v-slot', 'angle'))]
check('PAIRS: every shelf of standard bars has its printed and its metal twin, each naming the other; every other case names a twin or says why there is none', len(bars) == 6 and all(pair[pair[n]] == n for n in bars)
      and all(c['twin_note'] and (not c['twin_ref'] or c['twin_ref'] in names) for c in cases), pair)
pl = [x for x in samples if x['name'].startswith('sample-plate-')]
q6 = C.P.loads(C.P.unit(**C.P.FIRST))['contents_n'] / (82.4 * 69) * 6 * 82.4 ** 2 / 8 / 36
check('CAST PLATES ARE TESTED AT THEIR REAL SIZE, not as small bars; a 6 mm floor bears %.2f MPa of the 5.77 a plate of such a mix bore' % q6, len(pl) == 4 and all(json.loads(x['size_mm_json'])[1] == 69.0 for x in pl) and abs(q6 - 0.48) < 0.01
      and not [x for x in samples if 'sample-bar' in x['name']])
a = C.after_crack(q6 / 6 * 8 * 36 / 82.4 ** 2, 82.4, 6.0, allow=105.0, **C.MESH)
thin = C.after_crack(q6 / 6 * 8 * 36 / 82.4 ** 2, 82.4, 6.0, allow=105.0, cover=2.0, wire=0.8, spacing=20.0)
try:
    C.after_crack(0.003, 82.4, 6.0, 2.0, 2.0, 10.0, 105.0)
    no = False
except ValueError:
    no = True
check('FERROCEMENT: once cracked, wires of 0.8 every 10 mm bear %.0f MPa, %.0f %% of what they may; half the wires, twice the stress; a mesh too thick for the plate is refused' % (a['mpa'], 100 * a['used']), a['used'] < 0.5 and abs(thin['mpa'] / a['mpa'] - 2) < 1e-9
      and a['room_mm'] >= 2.0 and no and 'case-floor-ferrocement' in f('wire mesh'), a)
m = S.moments(k)
rl, ft = S.pair(m['rail'], 2.0, 10.0), S.pair(m['foot'], 2.0, 15.0)
check('THIN WIRE ONLY: a rail of two 2 mm wires pulls %.0f N in each, a foot bent as a triangle %.0f N, both far below yield; by hand moment / height' % (rl['pull_n'], ft['pull_n']), rl['mpa'] < 105 and ft['mpa'] < 105
      and abs(ft['pull_n'] - k['front_n'] / 4 * 55 / 15) < 1e-9)
br = [x for x in ranges if x['material_ref'] in ('geopolymer-mortar', 'ceramic')]
from shelving.custom import case_studies as _CS  # noqa: E402
_no = []
try:
    _CS.brittle_limit('geopolymer', 'at 90 C')
except ValueError as _e:
    _no.append(str(_e))
check('CAST STRENGTH GOES WITH ITS CURING: 3.1 near 20 C, 2.76 at 40 to 50 C, and a way not held is refused', _CS.brittle_limit('geopolymer') == 3.1 and _CS.brittle_limit('geopolymer', 'at 40 to 50 C') == 2.76 and _CS.brittle_limit('fired-clay') == 3.4 and _no
      and all('20 C' in x['basis'] for x in ranges if x['material_ref'] == 'geopolymer-mortar'), _no)
check('BRITTLE ONES: geopolymer %.1f mm, set by its sand and not its strength, and fired clay %.1f mm by strength alone, for the drawer floor; their stated scatter is not allowed for and the row says so' % tuple(x['low'] for x in br if x['span_mm'] == 82.4), len(br) == 8 and next(x['low'] for x in br if x['material_ref'] == 'geopolymer-mortar' and x['span_mm'] == 82.4) == 6.0
      and all('NOT allowed for' in x['basis'] and x['high'] is None for x in br))
ten = [10 + 1.5 * z for z in (-1.5, -1.0, -0.7, -0.3, 0.0, 0.0, 0.3, 0.7, 1.0, 1.5)]
q = C.strength_from(ten, 0.95)
try:
    C.strength_from(ten[:4], 0.95)
    few = False
except ValueError:
    few = True
check('TEN BARS TO A STRENGTH TO PLAN WITH: mean %.1f, spread %.2f gives %.1f MPa; surer means less, more bars mean more, four bars are refused' % (q['mean'], q['spread'], q['use']), abs(q['use'] - (q['mean'] - 2.911 * q['spread'])) < 1e-9 and few
      and C.strength_from(ten, 0.99)['use'] < q['use'] < C.strength_from(ten * 2, 0.95)['use'] and C.strength_from(ten + [10.0], 0.95)['k'] == 2.911)
from shelving import shelving_seed  # noqa: E402
from shelving import structural_shelving_seed as SS  # noqa: E402
pairs = {p[0]: p for p in shelving_seed.shelving_seed_pairs()}
made = {n: [pairs[n][1](**{a: b for a, b in row.items() if a != '_converge'}) for row in pairs[n][2]] for n in ('StructuralCaseStudy', 'StructuralSample', 'StructuralParameterRange', 'StructuralSourceStudy', 'StructuralSizePoint')}
check('seeded with the module, every class takes every field, and a boot never writes over what people entered', [len(v) for v in made.values()] == [len(cases), len(samples), len(ranges), len(C.source_rows()), len(pairs['StructuralSizePoint'][2])] and not [
    1 for n in ('StructuralCaseStudy', 'StructuralSample') for row in pairs[n][2] if {'measured_json', 'measured_value', 'state', 'notes'} & set(row['_converge'])] and made['StructuralSample'][0].how)
page = json.loads(pairs['DisplayDefinition'][2][-1]['definition'])
items = [i['componentProps'] for r_ in page['rows'] for i in r_['items']]
tables, forms = ([i['inputs'] for i in items if i['componentName'] == n] for n in ('class-rows-table', 'door-form'))
cols = lambda t: set((t.get('columns') or '').split(','))
check('THE PAGE: every table reads one of the five classes and only columns they have; cases, pieces, ranges, sizes and sources have a search box; the form runs a seeded solution', len(tables) == 6 and all(
    cols(t) <= set(vars(made[t['className']][0])) for t in tables) and sum(bool(t.get('searchable')) for t in tables) == 5 and forms[0]['action']['body_template']['solutionName'] in {s['name'] for s in SS.SEED_STRUCTURAL_SHELVING_SOLUTIONS}
    and set(forms[0]['action']['body_template']['inputParams']) == set(json.loads(SS.SEED_STRUCTURAL_SHELVING_ANALYSES[0]['params_json'])), (len(tables), [t.get('className') for t in tables], [t.get('columns') for t in tables], forms))
shown = next(t for t in tables if t.get('selectScope') == 'case' or 'techniques_json' in t['columns'])['columns'].split(',')
box = lambda text: {c['name'] for c in cases if all(any(w in str(c[k]).lower() for k in shown) for w in text.split())}      # what the page's search box does: words in the columns shown
check('the search box on the page finds the same cases', all(box(q) == f(q) for q in ('al-5052 bent', 'die formed', 'origami', 'anisotropic', 'brittle', 'infill', 'wire', 'creep')), [(q, box(q) ^ f(q)) for q in ('al-5052 bent', 'die formed', 'origami', 'anisotropic', 'brittle', 'infill', 'wire', 'creep')])
rows_ = {r['name']: r for r in C.case_rows()}
cap = {n: C.capacity(json.loads(r['predicted_json']), json.loads(r['size_mm_json']), r['material_ref'], '') for n, r in rows_.items()}
al, st_ = cap['case-shelf-aluminium-bent'], cap['case-shelf-steel-bent']
print('\n'.join('  %s | %s | %s | %s | %s' % (n, r['stress_text'], r['holds_each'], r['holds_all'], r['storage_text']) for n, r in rows_.items()))
check('WHAT A SHELF HOLDS, by hand: a ledge of aluminium at 104.8 of 144.75 MPa takes %.2f times 1.96 kg, tipping lets all four together carry %.1f kg' % (al['times']['stress in the ledge'], al['total_all_out_kg']),
      abs(al['each_kg'] - 1.9638 * 144.75 / 104.82) < 0.01 and abs(al['total_all_out_kg'] - 4 * 1.9638 * 2.512 / 2.5) < 0.01 and abs(st_['each_kg'] - 1.967) < 0.005 and abs(al['inside_l'] - 1.0007) < 1e-3)
wk = S.need(60.0, 4)
fr_ = S.frame(wk, 0.039, 3.0, 5.0, 3.0)
rod = lambda d_, l_: 3.141592653589793 / 4 * d_ ** 2 * l_ * 7850e-9
L_ = wk['rail']
hand_kg = 6 * rod(3, fr_['size_mm'][2]) + 8 * rod(3, L_) + 4 * rod(3, 184.8) + 4 * rod(5, 80) + 3 * rod(3, L_ - 20) + 4 * 0.039
load_ = 4 * 1.9638 * (72 - 60) ** 2 / (2 * 69)                      # contents heaped before the feet's tips: only what lies past 60 of 72 pulls
hold_ = 3 * rod(3, fr_['size_mm'][2]) * (60 + 60 + L_) + 8 * rod(3, L_) * (60 + L_ / 2) + 2 * rod(3, 184.8) * (60 + 60 + L_) + 4 * rod(5, 80) * 40 + 3 * rod(3, L_ - 20) * (60 + (L_ + 20) / 2) + 4 * 0.039 * (60 - 36)
check('THE WIRE SHELF, every wire weighed by hand: %.3f kg, stands %.2f times; feet a centimetre shorter and it does not' % (hand_kg, hold_ / load_), abs(fr_['kg'] - hand_kg) < 1e-6 and abs(fr_['margin'] - hold_ / load_) < 0.01 and S.frame(S.need(50.0, 4), 0.039, 3.0, 5.0, 3.0)['margin'] < 2.5,
      (fr_['kg'], hand_kg, fr_['margin'], hold_ / load_))
check('A HOLLOW PRINT STANDS with a few millimetres more foot; the short one is kept beside it', cap['case-shelf-printed-hollow-foot']['tips_times'] >= 1 > cap['case-shelf-printed-hollow']['tips_times'])
check('the hollow print fails and says so; what nobody has measured is called not proven, slot nuts not known; nothing is 0', 'LESS THAN PLANNED' in rows_['case-shelf-printed-hollow']['holds_all'] and 'not known' in rows_['case-shelf-t-slot-metal']['holds_each']
      and all(r[k] for r in rows_.values() for k in ('stress_text', 'holds_each', 'holds_all', 'compartments', 'storage_text')) and all('not proven' in rows_[n]['holds_each'] for n in C.UNPROVEN))
from controlspace import control_analysis_seed as CAS  # noqa: E402
from robot_mounts import robot_mounts_seed as RMS  # noqa: E402
from shelving import shelving_seed as SHS  # noqa: E402

told = [p for m in (CAS, RMS, SHS) for k, v in vars(m).items() if k.endswith('PAIRS') and isinstance(v, list) for p in v] + [p for k, v in vars(CAS).items() if k.endswith('pairs') and callable(v) for p in v()] + list(pairs.values())
stays = [(p[0], r['name']) for p in told if p[0] in ('AnalysisDefinition', 'SolutionDefinition') for r in p[2] if not {'params_json', 'callable_ref'} <= set(r.get('_converge', ())) and 'definition' not in r.get('_converge', ())]
count = sum(len(p[2]) for p in told if p[0] in ('AnalysisDefinition', 'SolutionDefinition'))
check('A STORED ANALYSIS FOLLOWS THE CODE: all %d analyses and solutions of shelving, robot_mounts and controlspace say which fields an old database takes over; what a person switched off stays off' % count,
      count > 80 and not stays and not any('enabled' in r.get('_converge', ()) for p in told for r in p[2]), stays[:4])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
