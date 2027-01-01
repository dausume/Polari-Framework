"""
@module waste_conversion.waste_conversion_selftest

Run from polari-framework/: PYTHONPATH=.:modules python3 -m waste_conversion.waste_conversion_selftest
"""
import json
from types import SimpleNamespace as N

from polariNoCode.analysis_calls import is_read_only, resolve_callable
from waste_conversion.custom.reactions import atoms, kg_per_kg, molar, unbalanced
from waste_conversion.custom.waste_checks import waste_closure, waste_plan, waste_uses
from waste_conversion.waste_conversion_basis import WasteConversion, WasteMaterial
from waste_conversion.waste_conversion_seed import (LOOP, SEED_WASTE_ANALYSES, SEED_WASTE_CONVERSIONS, SEED_WASTE_MATERIALS,
                                                    SEED_WASTE_SOURCES)

_r = []


def check(label, ok, extra=''):
    _r.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else '  ' + str(extra)))


def _refused(make):
    try:
        make()
    except ValueError:
        return True
    return False


def main():
    M, S, C = SEED_WASTE_MATERIALS, SEED_WASTE_SOURCES, SEED_WASTE_CONVERSIONS
    m = N(objectTables={k: {i: N(**r) for i, r in enumerate(rows)} for k, rows in (
        ('WasteMaterial', M), ('WasteSource', S), ('WasteConversion', C))})
    names = {x['name'] for x in M}
    check('no name twice', all(len({r['name'] for r in rows}) == len(rows) for rows in (M, S, C)))
    check('every source and conversion names a waste we have', {r['waste_ref'] for r in S + C} <= names and {
        x for c in C for x in json.loads(c['leaves_json'])} <= names)
    wrong = {r['name']: unbalanced(r['reaction']) for r in S + C if r['reaction'] and unbalanced(r['reaction'])}
    check('every equation balances, atom by atom', not wrong, wrong)
    check('every equation holds the formulas it is asked for', all(
        kg_per_kg(r['reaction'], r['waste_formula'], r['product_formula']) > 0 for r in S + C if r['reaction']))
    check('formula reading: Ca(OH)2, and its weight', atoms('Ca(OH)2') == {'Ca': 1, 'O': 2, 'H': 2}
          and abs(molar('Ca(OH)2') - 74.092) < .01)
    check('a wrong equation is caught', unbalanced('CO -> C + CO2') == {'C': -1, 'O': -1})
    check('known to be documented only with a document', all(bool(json.loads(c['documents_json'])) == (c['state'] != 'idea') for c in C))
    check('a harmful waste must be converted, and has at least one way or a note why not', all(
        r['must_convert'] == r['harmful'] and (not r['harmful'] or any(c['waste_ref'] == r['name'] for c in C) or r['notes'])
        for r in M))
    check('the same gas in several strengths leaves no gap', all(
        sorted((r['fraction_min'], r['fraction_max']) for r in M if r['species'] == s)[i + 1][0]
        == sorted((r['fraction_min'], r['fraction_max']) for r in M if r['species'] == s)[i][1]
        for s, k in (('carbon-monoxide', 3), ('carbon-dioxide', 2), ('methane', 2)) for i in range(k - 1)))

    print('what becomes of it')
    p = waste_plan(m, LOOP + ':coatmet', kg=.717)
    tubes = p['products'][LOOP + ':cnt']
    check('717 g chromium: 579 g carbon monoxide, at most 124 g nanotubes', abs(p['steps'][0]['kg'] - .5794) < .001
          and abs(tubes - .1242) < .0005, p['steps'])
    check('half the carbon leaves as carbon dioxide and takes 1.2 kg of calcium silicate', abs(
        p['steps'][1]['kg'] - .4552) < .001 and abs(p['feeds']['CaSiO3'] - 1.2015) < .003, p)
    q = waste_plan(m, LOOP + ':coatmet', kg=.717, recycle=.5)
    check('sending half round again through charcoal doubles the tubes and leaves as much for stone', abs(
        q['products'][LOOP + ':cnt'] / tubes - 2) < 1e-9 and abs(q['steps'][1]['kg'] - p['steps'][1]['kg']) < 1e-9, q)
    cin = .717 * kg_per_kg('Cr2O3 + 3 C -> 2 Cr + 3 CO', 'C', 'Cr') + q['feeds']['C (charcoal)']
    check('carbon in equals carbon in tubes and stone', abs(
        cin - q['products'][LOOP + ':cnt'] - q['products'][LOOP + ':castone'] * 12.011 / molar('CaCO3')) < 1e-9)
    u = waste_plan(m, LOOP + ':char')
    check('an unknown amount stays unknown, not zero', len(u['unknown']) == 2 and not u['steps'], u)
    check('no source, no plan; a full circle is refused', 'error' in waste_plan(m, 'x:y')
          and 'error' in waste_plan(m, LOOP + ':tic', recycle=1))

    print('is anything left')
    doc, idea = waste_closure(m), waste_closure(m, state='idea')
    print('     documented: open', ', '.join(sorted(doc['open'])))
    print('     with ideas: open', ', '.join(sorted(idea['open'])))
    check('laughing gas is open even with ideas', set(idea['open']) == {'n2o-trace'}, idea['open'])
    check('carbon dioxide closes as stone on documents, and never by going round in a circle',
          doc['closed'].get('co2-rich') == 'co2-rich:to:castone' and idea['closed']['co2-rich'] != 'co2-rich:to:cnt')
    check('carbon monoxide is not closed on documents while loose nanotubes are not', 'co-rich' in doc['open'])
    one = waste_uses(m, 'co-rich')
    check('rich carbon monoxide: nanotubes first, with their machines', one['uses'][0]['product'] == LOOP + ':cnt'
          and LOOP + ':cntreact' in one['uses'][0]['machines'] and len(one['from']) == 5, one)

    try:
        from supplychain.loop_seed import SEED_LOOP_NODES_R3
    except ImportError:
        print('SKIP loop: supplychain is not present')
    else:
        have = {o['resource'] for n in SEED_LOOP_NODES_R3 for o in json.loads(n['outputs_json'])}
        refs = {r['maker_ref'] for r in S} | {c['product_ref'] for c in C} | {x for c in C for x in json.loads(c['machines_json'])}
        lost = sorted(r for r in refs if r.split(':', 1)[1] not in have)
        check('every maker, product and machine is a thing of the loop', not lost, lost)
    try:
        from source_library.source_library_seed import SEED_SOURCE_DOCUMENTS
    except ImportError:
        print('SKIP documents: source_library is not present')
    else:
        lost = {d for c in C for d in json.loads(c['documents_json'])} - {d['name'] for d in SEED_SOURCE_DOCUMENTS}
        check('every document named is in the source library', not lost, lost)
    check('unknown form, harm, role and state are refused', _refused(lambda: WasteMaterial(form='mood')) and _refused(
        lambda: WasteMaterial(harm_if_leaked='["boredom"]')) and _refused(lambda: WasteConversion(role='maybe')) and _refused(
        lambda: WasteConversion(state='surely')))
    check('every analysis row names a read-only function', all(
        is_read_only(resolve_callable(a['callable_ref'])) for a in SEED_WASTE_ANALYSES))
    print('\n%d/%d passed' % (sum(_r), len(_r)))
    return 0 if all(_r) else 1


if __name__ == '__main__':
    raise SystemExit(main())
