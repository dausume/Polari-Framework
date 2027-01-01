"""
Selftest - w-1: the economic loop as SupplyNode rows (loop_seed) and its analysis (custom/loop_analysis).

Run from polari-framework/:
    PYTHONPATH=.:modules python3 -m supplychain.loop_selftest

The expected values come from the wheel's own JavaScript engine on the same 154 things (2026-12-31), run apart from
this code: three closed sets (count and fingerprint), the lasting imports, two start orders. Toy chains are by hand.
"""
import hashlib
import json
from types import SimpleNamespace

from polariNoCode.analysis_calls import is_read_only, resolve_callable
from supplychain.custom.loop_analysis import loop_closure, loop_lasting_imports, loop_sources, loop_start_order, loop_top_up
from supplychain.loop_seed import (CHAIN, ROUND_3, SEED_LOOP_ANALYSES, SEED_LOOP_CHAINS, SEED_LOOP_NODES,
                                   SEED_LOOP_NODES_R3)

_results = []


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print(('PASS ' if cond else 'FAIL ') + label + (('  ' + str(extra)) if not cond else ''))


def _mgr(nodes, chains):
    return SimpleNamespace(objectTables={
        'SupplyNode': {i: SimpleNamespace(**r) for i, r in enumerate(nodes)},
        'SupplyChainDefinition': {i: SimpleNamespace(**r) for i, r in enumerate(chains)}})


def _toy(*things):
    """things: (id, origin, kind, [[needs], ...])"""
    nodes = []
    for tid, origin, kind, ways in things:
        for k, w in enumerate(ways or [None]):
            nodes.append(dict(name='%s-%d' % (tid, k), module='toy' if w is not None else 'external-feedstock',
                              outputs_json=json.dumps([dict(resource=tid, origin=origin, kind=kind)]),
                              inputs_json=json.dumps([{'anyOf': n.split('|')} if '|' in n else {'resource': n}
                                                      for n in w or []])))
    return _mgr(nodes, [dict(name='toy', node_names_json=json.dumps([n['name'] for n in nodes]))])


def _print(names):
    return hashlib.sha256(','.join(sorted(names)).encode()).hexdigest()[:16]


def main():
    m, NO = _mgr(SEED_LOOP_NODES + SEED_LOOP_NODES_R3, SEED_LOOP_CHAINS), 'chipsown'       # the reference left the chip experiment out
    names = [n['name'] for n in SEED_LOOP_NODES]
    check('154 things in 164 rows, no name twice', len(names) == len(set(names)) == 164 and len(
        {json.loads(n['outputs_json'])[0]['resource'] for n in SEED_LOOP_NODES}) == 154, len(names))
    check('no row states a rate: unknown is not written as a number',
          not any('ratePerYear' in n['outputs_json'] + n['inputs_json'] for n in SEED_LOOP_NODES))

    print('reference: three closed sets')
    for held, n, mark in (('', 19, '39a4451f081d28dc'), ('@bought', 139, '08968636608fd767'),
                          ('@bought,@stand-in', 152, '2d9feee72e50637d')):
        r = loop_closure(m, held=held, excluded=NO)
        check('held %s: %d things inside, the same ones' % (held or 'nothing', n),
              r['ok'] and r['insideCount'] == n and _print(r['inside']) == mark, (r['insideCount'], _print(r['inside'])))

    print('reference: lasting imports and start orders')
    im = loop_lasting_imports(m, excluded=NO, strike_first='ctrlbuy, motors, bearings, rails, screwbuy, pump, magnets, '
                              'fast, cuwire, albar, sheetbuy, tslot, ply, chips')
    want = dict(chips=96, diamond=96, argon=96, graphite=96, heatwire=96, balls=96, standards=96, smallel=96, lasers=3,
                motors=1, lasertube=1, lithium=1)
    check('96 of 97 with 12 lasting imports', (im['makeableInside'], im['makeable']) == (96, 97)
          and {r['resource']: r['holds'] for r in im['imports']} == want, im['imports'])
    held = ','.join(want)
    for extra, order in (
            ('', 'furnace 6 bar 5 bio 4 voron 3 shelves 3 rebits 3 power 2 engine 3 billmod 3 ctrl 3 vacown 5 press 6 '
                 'grinder 21 copper 10 alown 19'),
            (',@stand-in', 'furnace 5 bio 4 power 3 engine 3 billmod 3 pumpown 7 vacown 9 grinder 15 copper 15 voron 7 '
                           'alown 19')):
        got = ' '.join('%s %d' % (r['resource'], r['unlocks'])
                       for r in loop_start_order(m, held=held + extra, excluded=NO)['getOnce'])
        check('start order%s, step by step' % (' with stand-ins' if extra else ''), got == order, got)

    print('losses')
    top = loop_top_up(m, held='@bought,@stand-in', excluded=NO)
    check('copper and aluminum live on scrap alone, steel does not', {'copper', 'alown'} <= set(top['needFreshSource'])
          and 'bar' not in top['needFreshSource'] + top['fallWithThem'], top)

    print('by hand')
    toy = _toy(('ore', 'natural', 'material', []), ('chip', 'bought', 'part', []),
               ('mill', 'made', 'machine', [['steel', 'mill']]), ('steel', 'made', 'material', [['ore', 'mill']]),
               ('robot', 'made', 'machine', [['steel', 'chip', 'mill']]))
    r = loop_closure(toy, 'toy')
    check('mill and steel keep each other going; the robot lacks its chip',
          set(r['inside']) == {'ore', 'mill', 'steel'} and r['outsideLacks'] == {'robot': [['chip']]}, r)
    check('the mill is needed once, and rather the mill than the steel',
          [x['resource'] for x in loop_start_order(toy, 'toy')['getOnce']] == ['mill'])
    check('the chip is the one lasting import, for one thing',
          [(x['resource'], x['holds']) for x in loop_lasting_imports(toy, 'toy')['imports']] == [('chip', 1)])
    loop = _toy(('ore', 'natural', 'material', []), ('scrap', 'recycled', 'recycled', [['bar']]),
                ('bar', 'made', 'material', [['scrap']]), ('tool', 'made', 'part', [['bar']]))
    t = loop_top_up(loop, 'toy')
    check('scrap makes bar makes scrap: closed on paper, yet bar needs a fresh source and the rest falls with it',
          loop_closure(loop, 'toy')['insideCount'] == 4 and t['needFreshSource'] == ['bar']
          and set(t['fallWithThem']) == {'scrap', 'tool'}, t)
    fresh = _toy(('ore', 'natural', 'material', []), ('scrap', 'recycled', 'recycled', [['bar']]),
                 ('bar', 'made', 'material', [['scrap'], ['ore']]))
    check('a second way from ore ends that', loop_top_up(fresh, 'toy')['needFreshSource'] == [])
    check('nothing stands on air', loop_closure(_toy(('a', 'made', 'part', [['b']]), ('b', 'made', 'part', [['x']]),
                                                     ('x', 'bought', 'part', [])), 'toy')['insideCount'] == 0)

    print('round 3 (draft): same answers as the JavaScript engine on the same data')
    for label, kw, n, mark in (('nothing held', {}, 30, 'a465aa5926985cfe'),
                               ('bought things', dict(held='@bought'), 244, '92a561fd42424a8c'),
                               ('bought and stand-ins', dict(held='@bought,@stand-in'), 257, '6278b9786f27014c'),
                               ('all research supposed', dict(held='@bought,@stand-in', suppose_research='yes'), 293,
                                '1ced00c0b026818b')):
        r = loop_closure(m, ROUND_3, **kw)
        check('%s: %d inside, the same ones' % (label, n), r['ok'] and r['insideCount'] == n
              and _print(r['inside']) == mark, (r.get('insideCount'), _print(r.get('inside', []))))
    src = loop_sources(m, ROUND_3)
    check('111 findings with 179 patents are attached to things, each with a legal status', src['findingCount'] == 111
          and len(src['patents']) == 179 and sum(src['byLegalStatus'].values()) == 111, src['byLegalStatus'])
    one = loop_sources(m, ROUND_3, 'heatown')['things']['heatown']
    check('heating elements name both recipes and still do not count', {'1550508', '1989736'} <= {
        p for s in one['sources'] for p in s['patents']} and one['research_until'], one)

    print('refusals')
    check('unknown chain, unknown thing, unnamed need, missing origin are refused by name',
          'nope' in loop_closure(m, 'nope')['error'] and 'unobtainium' in loop_closure(m, held='unobtainium')['error']
          and 'zz' in loop_closure(_toy(('a', 'made', 'part', [['zz']])), 'toy')['error']
          and 'origin' in loop_closure(_toy(('a', '', 'part', [])), 'toy')['error'])
    fns = [resolve_callable(a['callable_ref']) for a in SEED_LOOP_ANALYSES]
    check('every analysis row names a read-only function that runs on the seeded chain',
          len(fns) == 5 and all(is_read_only(f) and f(m, held='@bought')['chain'] == CHAIN for f in fns))

    bad = _results.count(False)
    print('\n%d/%d passed' % (len(_results) - bad, len(_results)))
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())
