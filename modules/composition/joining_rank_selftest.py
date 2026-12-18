"""@module composition.joining_rank_selftest - join-4: the ranking order, what decides each place, cost last."""
import inspect
import json
import types

from composition import joining_fatigue_seed as FS, joining_seed as S
from composition.custom import joining_rank as R
from composition.joining_fatigue_selftest import joint
from composition.joining_selftest import tbl
from composition.objects.joining import _shared as W
from composition.objects.joining.JoinProcessFact import JoinProcessFact

_res = []
ARC = ('stick-weld', 'mig-mag-weld', 'tig-weld')
FIT = dict(mismatch_mm={'low': 0, 'high': 1.0}, peaking_deg={'low': 0, 'high': 2.0})
CE = {'value': 0.3, 'source': 'mill cert'}
DUTY = [(1e6, 60, 0)]


def check(label, ok, detail=''):
    _res.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else '  <- %s' % (detail,)))


def rank(r, costs='', facts=None, tools=None):
    m = types.SimpleNamespace(objectTables=dict(
        JoinProcess=tbl(S.SEED_JOIN_PROCESSES), JoinCriterion=tbl(S.SEED_JOIN_CRITERIA),
        JoinToolRequirement=tbl(S.SEED_JOIN_TOOLS if tools is None else tools),
        JoinDetailClass=tbl(FS.SEED_JOIN_DETAIL_CLASSES),
        JoinProcessFact=tbl(S.SEED_JOIN_FACTS if facts is None else facts), JoinRequirement=tbl([r]), JoinEvaluation={}))
    return R.join_rank(m, 'r', costs=costs)


def butt(procs=ARC, need=3, fit=FIT, ce=CE, details=('is1024:e1',), **k):
    return joint(list(details), DUTY, need=need, form='butt', procs=procs, direction='transverse', fit=fit, ce=ce, **k)


def ids(o):
    return [(c['process'], c['detail'].replace('is1024:', '')) for c in o['ranked']]


def main():
    src = {s['name'] for s in S.SEED_JOIN_SOURCES}
    proc = {p['name'] for p in S.SEED_JOIN_PROCESSES}
    modes = {f['name'] for f in S.SEED_JOIN_FAILURE_MODES}
    facts = S.SEED_JOIN_FACTS
    check('1. every fact cites a source row with a quote, names real processes, and uses a listed level', all(
        f['source_ref'] in src and f['quote'] and f['clause'] and set(json.loads(f['process_refs_json'])) <= proc
        and f['aspect'] in W.FACT_ASPECTS and f['level'] in W.FACT_LEVELS[f['aspect']]
        and (not f['failure_mode_ref'] or f['failure_mode_ref'] in modes)
        and set(f) <= set(inspect.signature(JoinProcessFact.__init__).parameters) for f in facts) and len(facts) == 4)
    check('1. the order is life, flaw detection, repair, tools, cost; the analysis is seeded with a runnable solution',
          R.STEPS == ('life', 'flaw-detection', 'repair', 'tools', 'cost')
          and any(a['name'] == 'join-rank' and a['callable_ref'] == 'composition.custom.joining_rank:join_rank'
                  for a in S.analysis_rows()) and any(s['name'] == 'join-run-rank' for s in S.solution_rows()))

    o = rank(butt())
    by = {i: c for i, c in zip(ids(o), o['ranked'])}
    check('2. a steel butt weld, 60 MPa a million times, three repeats needed: class A leads, then D, then E; within a '
          'class the process an OSE machine provides (MIG) leads',
          ids(o) == [('mig-mag-weld', 'a'), ('stick-weld', 'a'), ('tig-weld', 'a'), ('mig-mag-weld', 'd2'),
                     ('stick-weld', 'd1'), ('stick-weld', 'd2'), ('tig-weld', 'd2'), ('mig-mag-weld', 'e1'),
                     ('stick-weld', 'e1'), ('tig-weld', 'e1')], ids(o))
    check('2. what put each ahead of the next is named: tools between MIG and stick, life between classes',
          [c['ahead_of_next_by'] for c in o['ranked'][:4]] == ['tools', 'nothing: level on every step', 'life', 'tools']
          and o['ranked'][-1]['ahead_of_next_by'] == '')
    check('2. rank 1 is recommended because its life is known to meet the need; every arc option here can be inspected '
          'and repaired, by quoted clauses',
          o['recommended'] == {'process': 'mig-mag-weld', 'detail': 'is1024:a'} and o['why_none'] == '' and all(
              c['flaw_detection']['level'] == 'non-destructive' and c['repair']['level'] == 'in-place'
              and c['flaw_detection']['facts'][0]['quote'] and c['life']['verdict'] == 'meets' for c in o['ranked']))
    check('2. the suggestion names the better detail, its gain and what it demands',
          len(o['suggestions']) == 1 and 'is1024:a (class A) instead of is1024:e1 (class E)' in o['suggestions'][0]
          and 'ground or machined flush' in o['suggestions'][0]
          and 'past the table\'s last column' in o['suggestions'][0], o['suggestions'])

    # cost: the worst-life option made by far the cheapest, the best the dearest
    costs = json.dumps({'tig-weld': {'value': 1, 'unit': 'EUR', 'source': 'test'},
                        'stick-weld': {'value': 5, 'unit': 'EUR', 'source': 'test'},
                        'mig-mag-weld': {'value': 900, 'unit': 'EUR', 'source': 'test'}})
    oc = rank(butt(), costs=costs)
    check('3. cost cannot move a longer life, nor a provided tool: only stick and TIG, level on all else, swap',
          ids(oc) == [('mig-mag-weld', 'a'), ('tig-weld', 'a'), ('stick-weld', 'a'), ('mig-mag-weld', 'd2'),
                      ('tig-weld', 'd2'), ('stick-weld', 'd1'), ('stick-weld', 'd2'), ('mig-mag-weld', 'e1'),
                      ('tig-weld', 'e1'), ('stick-weld', 'e1')] and oc['recommended'] == o['recommended']
          and oc['ranked'][1]['ahead_of_next_by'] == 'cost' and oc['ranked'][0]['ahead_of_next_by'] == 'tools', ids(oc))
    bad = rank(butt(), costs=json.dumps({'tig-weld': {'value': 1, 'unit': 'EUR'}, 'stick-weld': {'value': 'x'}}))
    check('3. a cost with no source, or no number, is not used and says so',
          ids(bad) == ids(o) and len(bad['cost_notes']) == 2 and all(c['cost']['value'] is None for c in bad['ranked']))
    mixed = rank(butt(), costs=json.dumps({'tig-weld': {'value': 1, 'unit': 'EUR', 'source': 't'},
                                           'stick-weld': {'value': 5, 'unit': 'USD', 'source': 't'}}))
    check('3. costs in two units are not compared', ids(mixed) == ids(o) and 'different units' in mixed['cost_notes'][-1])

    n = rank(butt(need=None))
    check('4. no required life: lives are still ordered, nothing is recommended',
          n['recommended'] is None and n['why_none'] and ids(n) == ids(o)
          and all(c['life']['verdict'] == 'unknown' and c['life']['repeats'] for c in n['ranked']))
    u = rank(butt(fit=None, ce=None))
    check('4. fit-up not stated: a life that would meet is only unknown, and nothing is recommended',
          u['recommended'] is None and all(c['fit'] == 'unknown' and c['life']['verdict'] == 'unknown'
                                           and 'fit-up and material checks: unknown' in c['life']['why']
                                           for c in u['ranked']))
    f = rank(butt(need=100, details=('is1024:e1',)))
    fb = {i: c for i, c in zip(ids(f), f['ranked'])}
    check('4. needing 100 repeats: class E (44 repeats) fails and falls below every option that meets; still listed',
          fb[('stick-weld', 'e1')]['life']['verdict'] == 'fails' and ids(f)[-3:] == [
              ('mig-mag-weld', 'e1'), ('stick-weld', 'e1'), ('tig-weld', 'e1')]
          and 'fm-weld-toe-fatigue' in fb[('stick-weld', 'e1')]['failure_modes'])

    x = rank(butt(procs=('stick-weld', 'rotary-friction-weld'), need=None))
    last = x['ranked'][-1]
    check('5. friction weld: no life table, so its life is unknown and it ranks below every arc option with a life',
          last['process'] == 'rotary-friction-weld' and last['life']['repeats'] is None
          and last['flaw_detection']['level'] == 'destructive-only' and last['repair']['level'] == 'unknown'
          and last['failure_modes'] == ['fm-weld-kissing-bond'] and last['tools']['state'] == 'not provided')
    nd = joint([], None, form='butt', procs=('stick-weld', 'rotary-friction-weld'), fit=FIT, ce=CE)
    y = rank(nd)
    check('5. with no life known for either, the flaw that can be found leads: arc ahead of friction by flaw detection',
          [c['process'] for c in y['ranked']][-1] == 'rotary-friction-weld'
          and y['ranked'][-2]['ahead_of_next_by'] == 'flaw-detection' and y['recommended'] is None
          and any('state which weld detail' in s for s in y['suggestions']), [c['ahead_of_next_by'] for c in y['ranked']])
    worse = facts + [dict(facts[1], name='fact-test', process_refs_json=json.dumps(['stick-weld']))]
    w = rank(butt(procs=('stick-weld', 'tig-weld')), facts=worse)
    check('5. two sources on one process: the worse level stands, and stick falls behind TIG in the same class',
          ids(w)[:2] == [('tig-weld', 'a'), ('stick-weld', 'a')] and w['ranked'][0]['ahead_of_next_by'] == 'flaw-detection'
          and len(w['ranked'][1]['flaw_detection']['facts']) == 2)
    nq = rank(butt(procs=('stick-weld',)), facts=[dict(g, quote='') for g in facts])
    check('5. a fact without a quote is not used: unknown', all(
        c['flaw_detection']['level'] == 'unknown' and c['repair']['level'] == 'unknown' for c in nq['ranked']))

    t = rank(joint(['is1024:f2'], DUTY, need=3, form='fillet-t', procs=('stick-weld',),
                   fit={'gap_mm': {'low': 0, 'high': 1.0}}, ce=CE))
    check('6. a fillet weld: no source here says its flaws can be found, so unknown; repair is still stated',
          bool(t['ranked']) and all(c['flaw_detection']['level'] == 'unknown' and c['repair']['level'] == 'in-place'
                                    for c in t['ranked']), t.get('error'))

    ro = rank(butt(fit=dict(mismatch_mm={'low': 0, 'high': 3.0}, peaking_deg={'low': 0, 'high': 2.0}),
                   procs=('stick-weld',)))
    chg = [b['change'] for r_ in ro['ruled_out'] for b in r_['by']]
    check('7. a 3 mm step fails the 2.5 mm and the 1.5 mm limit: ruled out, not ranked, with the change each needs',
          ro['ranked'] == [] and ro['recommended'] is None and sorted(chg) == [
              'bring mismatch_mm down by 0.5 mm', 'bring mismatch_mm down by 1.5 mm']
          and sum('no longer rules it out' in s for s in ro['suggestions']) == 2, (chg, ro['suggestions']))
    g = rank(butt(fit=dict(mismatch_mm={'low': 0, 'high': 2.0}, peaking_deg={'low': 0, 'high': 2.0}),
                  procs=('stick-weld',), gov=('src-is-9595', 'src-is-1024')))
    check('7. the same joint at 2 mm, governed by IS 9595 and IS 1024: NASA\'s 1.5 mm does not rule it out',
          g['ruled_out'] == [] and g['recommended'] is not None and g['judged_by'] == ['src-is-9595', 'src-is-1024'])
    g2 = rank(butt(fit=dict(mismatch_mm={'low': 0, 'high': 2.0}, peaking_deg={'low': 0, 'high': 2.0}),
                   procs=('stick-weld',)))
    check('7. with no governing standard named, every source counts and the same joint is ruled out',
          len(g2['ruled_out']) == 1 and g2['ranked'] == [])
    check('8. an unknown joint is refused, not ranked', rank(butt(), costs='')['ok']
          and R.join_rank(types.SimpleNamespace(objectTables={'JoinRequirement': {}}), 'nope')['ok'] is False)
    check('8. what is missing: a fully stated joint lacks only its governing standards and consequence; a bare one '
          'lacks everything, in a fixed order',
          [m['what'] for m in o['missing']] == ['which standards govern this joint',
                                               'what a failure of this joint would cost (category A, B or C)']
          and len(R.what_is_missing(dict(name='x'))) == 9 and all(m['stops'] for m in R.what_is_missing({})))
    nosrc = butt()
    nosrc['duty_json'] = json.dumps(dict(json.loads(nosrc['duty_json']), source=''))
    check('8. a duty with no source is named as missing its source',
          'the source of the duty' in [m['what'] for m in R.what_is_missing(nosrc)])
    check('8. the result is plain JSON', bool(json.dumps(o, allow_nan=False)))
    print('\n%d/%d checks passed' % (sum(_res), len(_res)))
    return 0 if all(_res) else 1


if __name__ == '__main__':
    raise SystemExit(main())
