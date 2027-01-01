"""
@module product_safety.product_safety_selftest

Run from polari-framework/: PYTHONPATH=.:modules python3 -m product_safety.product_safety_selftest
"""
import json
from types import SimpleNamespace as N

from polariNoCode.analysis_calls import is_read_only, resolve_callable
from product_safety.custom.safety_checks import making_hazards, not_screened, product_screen
from product_safety.custom.health_checks import health_gaps, health_guidance, material_health
from product_safety.material_health_seed import SEED_HEALTH_ANALYSES, SEED_MATERIAL_FORMS, SEED_MATERIAL_RISKS
from product_safety.product_safety_basis import HazardAgent, MaterialRisk, ProductHazard, Protection, size_class
from product_safety.custom.protection_checks import protection_coverage, protection_order
from product_safety.protection_seed import SEED_PROTECTION_ANALYSES, SEED_PROTECTIONS
from product_safety.product_safety_seed import (LOOP, SEED_HAZARD_AGENTS, SEED_MAKING_HAZARDS, SEED_PRODUCT_HAZARDS,
                                                SEED_SAFETY_ANALYSES)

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
    A, P, W = SEED_HAZARD_AGENTS, SEED_PRODUCT_HAZARDS, SEED_MAKING_HAZARDS
    tables = {k: {i: N(**r) for i, r in enumerate(v)} for k, v in (('HazardAgent', A), ('ProductHazard', P), ('MakingHazard', W))}
    m = N(objectTables=tables)
    check('no name twice', all(len({r['name'] for r in v}) == len(v) for v in (A, P, W)))
    check('every row names an agent we have, every agent is used', {r['agent_ref'] for r in P + W} <= {a['name'] for a in A}
          and {a['name'] for a in A} - {r['agent_ref'] for r in P + W} <= {'antimony'})
    check('every agent has a source and a reason', all(a['source'] and a['why'] for a in A))
    check('everything that fails or must be sealed says what to change', all(p['change'] for p in P))
    s = product_screen(m)
    v = {k.split(':')[1]: x['verdict'] for k, x in s['products'].items()}
    for k in ('change', 'factory only', 'lock and test', 'seal and test', 'passes'):
        print('     %s: %s' % (k, ', '.join(sorted(n for n, y in v.items() if y == k))))
    worn = [dict(p, held='open') if p['agent_ref'] == 'nanotubes' and p['held'] == 'none' else p for p in P]
    f = product_screen(N(objectTables=dict(tables, ProductHazard={i: N(**r) for i, r in enumerate(worn)})))['products']
    check('with nanotubes, everything that wears or is touched would fail; as now designed none of it does', all(
        f[LOOP + ':' + x]['verdict'] == 'change' and v[x] != 'change' for x in ('esdfloor', 'abelt', 'crope', 'lagging', 'cpaper', 'cpla', 'carbpaint')))
    lock = lambda test: product_screen(N(objectTables=dict(tables, ProductHazard={0: N(**dict(next(
        p for p in P if p['name'] == 'sicntbead:nanotubes'), proven=test))})))['products'][LOOP + ':sicntbead']['verdict']
    check('tubes locked in silica: allowed only after a wear test', lock('') == 'lock and test' and lock('wear test x') == 'passes')
    check('raw, cleaned, soap-bound and wax-bound nanotubes never leave the factory', all(v[x] == 'factory only' for x in (
        'rawcarb', 'cnt', 'soapcnt', 'waxcnt', 'nanowax', 'sicnt')))
    check('linoleum with charcoal: seal and test; rubber seals cured with sulfur pass', v['lino'] == 'seal and test' and v['seals'] == 'passes')
    check('with charcoal and quartz-free sand the floor needs only its seal and test', s['products'][LOOP + ':esdfloor']['verdict'] == 'seal and test')
    proved = [dict(p, proven='test x') for p in P]
    f = product_screen(N(objectTables=dict(tables, ProductHazard={i: N(**r) for i, r in enumerate(proved)})))['products']
    check('a release test turns sealed into a pass', f[LOOP + ':esdfloor']['verdict'] == 'passes')
    check('a test does not turn an open hazard or a factory material into a product', f[LOOP + ':concrete']['verdict'] == 'change'
          and f[LOOP + ':wheels']['verdict'] == 'factory only')
    check('not looked at is not a pass', product_screen(m, product=LOOP + ':gears')['verdict'] == 'not screened')
    w = making_hazards(m)
    check('every hazard of making is automated, and says what hands still do', not w['open'] and all(r['byHand'] for r in w['rows']), w['open'])
    print('health of materials')
    F, R = SEED_MATERIAL_FORMS, SEED_MATERIAL_RISKS
    m.objectTables.update(MaterialForm={i: N(**r) for i, r in enumerate(F)}, MaterialRisk={i: N(**r) for i, r in enumerate(R)})
    check('no form and no rating twice, every rating has its form', len({f['name'] for f in F}) == len(F) and len({r['name'] for r in R}) == len(R)
          and {r['form_ref'] for r in R} == {f['name'] for f in F})
    check('every rating says why; sourced ones name a source, confirmed ones a person', all(r['why'] and (r['standing'] != 'sourced' or r['source'])
          and (r['standing'] == 'confirmed') == bool(r['confirmed_by']) for r in R))
    check('grain size and air: powder below 4, 10, 100 micrometers and beads above', [size_class(x) for x in (1, 7, 50, 100, None)] == [
        'reaches the deep lung', 'reaches the airways of the chest', 'can be breathed in', 'too coarse to breathe in', 'unknown'])
    sol = {x['form']: x for x in material_health(m, LOOP + ':solgel')['materials'].values()}
    bead = list(material_health(m, LOOP + ':sgbead')['materials'].values())[0]
    check('sol-gel: powder is worse to breathe than beads, beads are too coarse', sol['powder']['routes']['breathing']['level'] == 'moderate'
          and bead['routes']['breathing']['level'] == 'low' and bead['inAir'] == 'too coarse to breathe in', (sol, bead))
    tube = list(material_health(m, LOOP + ':sicntbead')['materials'].values())[0]
    check('nanotube beads count as the worst kind of tube and say what is unknown', tube['routes']['cancer']['level'] == 'high'
          and 'swallowing' in tube['unknown'], tube)
    check('a material nobody rated is not called safe', 'not safe' in material_health(m, LOOP + ':gears')['note'])
    gas = list(material_health(m, 'waste:co-rich')['materials'].values())[0]['routes']
    check('carbon monoxide: breathing and the unborn child high, both from the EU list', all(
        gas[t]['level'] == 'high' and gas[t]['standing'] == 'sourced' and 'H3' in gas[t]['source'] for t in ('breathing', 'reproduction')), gas)
    h = health_guidance(m)['guidance']
    for k, x in h.items():
        print('     %s (%d): %s' % (k, len(x), ', '.join(sorted(x))))
    check('guidance: nanotube powder and carbon monoxide in closed machines, sodium hands off, silica beads ordinary care', 'cnt:powder' in h['closed machines']
          and 'waste-co-rich:gas' in h['closed machines'] and 'sodium:solid' in h['hands off'] and 'sgbead:beads' in h['ordinary care'])
    check('guidance: nothing that burns or explodes badly, and no dust, counts as ordinary care', not {r['form_ref'] for r in R if r['level'] == 'high'}
          & set(h['ordinary care']) and {'waste-h2-waste:gas', 'waste-ch4-rich:gas', 'char:powder'} <= set(h['keep from fire'])
          and not any(x.endswith(':powder') for x in h['ordinary care']), h['ordinary care'])
    g = health_gaps(m)
    print('     %d materials and forms, %d ratings: %s; %d routes not rated; %d serious ones to confirm' % (
        len(F), g['ratings'], g['byStanding'], g['notRated'], len(g['toConfirm'])))
    check('a rating without source or person is refused', _refused(lambda: MaterialRisk(route='skin', standing='sourced')) and _refused(
        lambda: MaterialRisk(route='skin', standing='confirmed')))

    print('protection')
    Q = SEED_PROTECTIONS
    m.objectTables['Protection'] = {i: N(**r) for i, r in enumerate(Q)}
    forms = {f['name'] for f in F}
    check('no protection twice, every material named exists', len({q['name'] for q in Q}) == len(Q) and {
        x for q in Q for x in json.loads(q['only_json']) + json.loads(q['not_json'])} <= forms, {
        x for q in Q for x in json.loads(q['only_json']) + json.loads(q['not_json'])} - forms)
    c = protection_coverage(m)
    print('     %d materials need protection; uncovered: %s' % (c['count'], c['uncovered']))
    print('     open: ' + '; '.join(o['title'] for o in c['open']))
    check('nanotube powder: kept wet, in a cabinet, filtered, wiped up', c['materials']['cnt:powder']['breathing, powder'] == {
        'avoid': ['wet-route'], 'enclose': ['glove-cabinet', 'docking'], 'catch': ['fine-filter'], 'clean up': ['sealed-vacuum']}, c['materials']['cnt:powder'])
    check('no water near sodium, no wet route for burnt lime, no vacuum cleaner for light metal', c['materials']['sodium:solid']['fire, solid'] == {
        'put out': ['metal-fire-set']} and 'wet-route' not in str(c['materials']['lime:powder']) and 'sealed-vacuum' not in str(c['materials']['timet:powder']))
    check('gases without a chosen alarm are shown as uncovered, not hidden', all('detect' in c['uncovered'][x]['breathing, gas'] for x in (
        'waste-nox:gas', 'waste-so2:gas', 'waste-organic-fumes:gas')), c['uncovered'])
    bare = N(objectTables=dict(m.objectTables, Protection={}))
    check('with no protection at all every dangerous material is uncovered', set(protection_coverage(bare)['uncovered']) == set(c['materials']))
    check('the order starts with the safety loop and the alarms', {x['rank'] for x in protection_order(m)['order'][:2]} == {1})
    check('unknown layer and group are refused', _refused(lambda: Protection(layer='hope')) and _refused(lambda: Protection(layer='stop', groups_json='["luck"]')))

    try:
        from supplychain.loop_seed import SEED_LOOP_CHAINS, SEED_LOOP_NODES_R3
    except ImportError:
        print('SKIP loop: supplychain is not present')
    else:
        have = {o['resource'] for n in SEED_LOOP_NODES_R3 for o in json.loads(n['outputs_json'])}
        lost = sorted({r.split(':', 1)[1] for r in [p['product_ref'] for p in P] + [x['maker_ref'] for x in W] + [
            f['material_ref'] for f in F if not f['material_ref'].startswith('waste:')] + [q['thing_ref'] for q in Q if q['thing_ref']]} - have)
        from waste_conversion.waste_conversion_seed import SEED_WASTE_MATERIALS
        from source_library.source_library_seed import SEED_SOURCE_DOCUMENTS
        lost = {d for q in Q for d in json.loads(q['documents_json'])} - {d['name'] for d in SEED_SOURCE_DOCUMENTS}
        check('every patent named is in the source library', not lost, lost)
        check('every waste material has a health sheet', {w['name'] for w in SEED_WASTE_MATERIALS} == {
            f['material_ref'][6:] for f in F if f['material_ref'].startswith('waste:')})
        check('every product and maker is a thing of the loop', not lost, lost)
        m.objectTables['SupplyNode'] = {i: N(**r) for i, r in enumerate(SEED_LOOP_NODES_R3)}
        m.objectTables['SupplyChainDefinition'] = {i: N(**r) for i, r in enumerate(SEED_LOOP_CHAINS)}
        g = not_screened(m)
        check('what nobody looked at is listed', g['ok'] and g['count'] > 100 and 'gears' in g['missing'], g.get('count'))
        print('     %d things not screened yet' % g['count'])
    check('unknown group, hold and path are refused', _refused(lambda: HazardAgent(iarc_group='9')) and _refused(
        lambda: ProductHazard(held='maybe')) and _refused(lambda: ProductHazard(paths_json='["luck"]')))
    check('every analysis row names a read-only function', all(is_read_only(resolve_callable(a['callable_ref'])) for a in SEED_SAFETY_ANALYSES + SEED_HEALTH_ANALYSES + SEED_PROTECTION_ANALYSES))
    print('\n%d/%d passed' % (sum(_r), len(_r)))
    return 0 if all(_r) else 1


if __name__ == '__main__':
    raise SystemExit(main())
