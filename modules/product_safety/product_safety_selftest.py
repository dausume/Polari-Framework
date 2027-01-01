"""
@module product_safety.product_safety_selftest

Run from polari-framework/: PYTHONPATH=.:modules python3 -m product_safety.product_safety_selftest
"""
import json
from types import SimpleNamespace as N

from polariNoCode.analysis_calls import is_read_only, resolve_callable
from product_safety.custom.safety_checks import making_hazards, not_screened, product_screen
from product_safety.product_safety_basis import HazardAgent, ProductHazard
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
        p for p in P if p['name'] == 'sicnt:nanotubes'), proven=test))})))['products'][LOOP + ':sicnt']['verdict']
    check('tubes locked in silica: allowed only after a wear test', lock('') == 'lock and test' and lock('wear test x') == 'passes')
    check('raw, cleaned, soap-bound and wax-bound nanotubes never leave the factory', all(v[x] == 'factory only' for x in (
        'rawcarb', 'cnt', 'soapcnt', 'waxcnt', 'nanowax')))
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
    try:
        from supplychain.loop_seed import SEED_LOOP_CHAINS, SEED_LOOP_NODES_R3
    except ImportError:
        print('SKIP loop: supplychain is not present')
    else:
        have = {o['resource'] for n in SEED_LOOP_NODES_R3 for o in json.loads(n['outputs_json'])}
        lost = sorted({r.split(':', 1)[1] for r in [p['product_ref'] for p in P] + [x['maker_ref'] for x in W]} - have)
        check('every product and maker is a thing of the loop', not lost, lost)
        m.objectTables['SupplyNode'] = {i: N(**r) for i, r in enumerate(SEED_LOOP_NODES_R3)}
        m.objectTables['SupplyChainDefinition'] = {i: N(**r) for i, r in enumerate(SEED_LOOP_CHAINS)}
        g = not_screened(m)
        check('what nobody looked at is listed', g['ok'] and g['count'] > 100 and 'gears' in g['missing'], g.get('count'))
        print('     %d things not screened yet' % g['count'])
    check('unknown group, hold and path are refused', _refused(lambda: HazardAgent(iarc_group='9')) and _refused(
        lambda: ProductHazard(held='maybe')) and _refused(lambda: ProductHazard(paths_json='["luck"]')))
    check('every analysis row names a read-only function', all(is_read_only(resolve_callable(a['callable_ref'])) for a in SEED_SAFETY_ANALYSES))
    print('\n%d/%d passed' % (sum(_r), len(_r)))
    return 0 if all(_r) else 1


if __name__ == '__main__':
    raise SystemExit(main())
