"""@module composition.joining_selftest - arc join: cited limits, side-by-side standards, failures as completed runs."""
import json
import re
import types

from composition import joining_fatigue_seed as FS, joining_seed as S
from composition.custom import joining as J
from composition.custom.data_refs import rows
from composition.objects.interface._shared import RETENTION_SCHEMES
from composition.objects.joining import _shared as W

_res = []
ST, AL = 'steel, unalloyed', 'aluminium and aluminium alloys'


def check(label, ok, detail=''):
    _res.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else '  <- %s' % (detail,)))


def tbl(rs):
    return {r['name']: types.SimpleNamespace(**r) for r in rs}


def mgr(reqs=(), **extra):
    return types.SimpleNamespace(objectTables=dict(
        JoinProcess=tbl(S.SEED_JOIN_PROCESSES), JoinCriterion=tbl(S.SEED_JOIN_CRITERIA),
        JoinToolRequirement=tbl(S.SEED_JOIN_TOOLS),
        JoinDetailClass=tbl(FS.SEED_JOIN_DETAIL_CLASSES), JoinRequirement=tbl(reqs), JoinEvaluation={}, **extra))


def req(form='butt', a=ST, b=None, t=(10, 10), fit=None, procs=('stick-weld',), gov=(), ce=None, name='r'):
    return dict(name=name, joint_form=form, geometry_json=json.dumps({'t_a_mm': t[0], 't_b_mm': t[1]}),
                fit_up_json=json.dumps(fit or {}), material_group_a=a, material_group_b=a if b is None else b,
                material_facts_json=json.dumps({'carbon_equivalent': ce} if ce else {}),
                process_refs_json=json.dumps(list(procs)), governing_source_refs_json=json.dumps(list(gov)))


def run(r, **extra):
    out = J.join_evaluate(mgr([r], **extra), 'r', write='no')
    return out['runs'][0], {x['criterion']: x for x in out['runs'][0]['results']}


def mm(x):
    return {'mismatch_mm': {'low': 0, 'high': x}}


def main():
    src = {s['name'] for s in S.SEED_JOIN_SOURCES}
    proc = {p['name'] for p in S.SEED_JOIN_PROCESSES}
    crit = S.SEED_JOIN_CRITERIA
    check('1. every criterion and tool need cites a source row and names real processes', all(
        c['source_ref'] in src and c['quote'] and set(json.loads(c['process_refs_json'])) <= proc for c in crit)
        and all(t['source_ref'] in src and t['quote'] and t['process_ref'] in proc for t in S.SEED_JOIN_TOOLS))
    bad = []
    for c in crit:
        nums = [float(x) for x in re.findall(r'\d*\.\d+|\d+', c['quote'])]
        for t in json.loads(c['rule_json']).get('terms', []):
            v = t['const'] if 'const' in t else t['frac'] * 100
            if not any(abs(n - v) < 1e-9 or abs(n * 25.4 - v) < 1e-9 for n in nums):
                bad.append((c['name'], v))
    check('1. every limit is printed in its quote (mm, per cent, or the printed inch x 25.4)', not bad, bad)
    check('1. words come from the shared lists', all(
        p['family'] in W.JOIN_FAMILIES and p['retention_scheme'] in RETENTION_SCHEMES for p in S.SEED_JOIN_PROCESSES)
        and all(c['quantity'] in W.QUANTITIES and c['check_kind'] in W.CHECK_KINDS for c in crit)
        and all(t['kind'] in W.TOOL_KINDS for t in S.SEED_JOIN_TOOLS))
    P = {tuple(p) for p in S.FRICTION_PAIRS}
    pair = lambda a, b: tuple(sorted((a, b))) in P
    check('2. Annex C: 101 marked pairs, each once; every one of the 20 groups joins itself', len(P) == 101
          and len(S.FRICTION_PAIRS) == 101 and all(pair(g, g) for g in W.MATERIAL_GROUPS), len(P))
    check('2. Annex C spot cells: Al-steel, Cu-Al, cast iron-steel marked; Al-niobium, Cu-nickel, Mg-low-alloy blank',
          pair(AL, ST) and pair('copper and copper alloys', AL) and pair('cast iron', ST) and not pair(AL, 'niobium')
          and not pair('copper and copper alloys', 'nickel and nickel alloys')
          and not pair('magnesium and magnesium alloys', 'steel, low-alloyed'))

    # hand cases: 10 mm steel butt, IS 9595 25 % = 2.5 mm; NASA min(1.5, 20 % = 2.0) = 1.5 mm
    r, x = run(req(fit=mm(2.0)))
    check('3. two standards side by side: 2.0 mm misalignment in 10 mm steel meets IS 9595 (2.5) and fails NASA (1.5)',
          json.loads(r['by_source_json']) == {'src-is-1024': 'unknown', 'src-is-9595': 'unknown', 'src-msfc-spec-3679': 'fails'}
          and x['is9595-butt-mismatch-thin']['verdict'] == 'meets' and x['is9595-butt-mismatch-thin']['limit'] == 2.5
          and x['nasa-fusion-steel-mismatch']['limit'] == 1.5, r['by_source_json'])
    check('3. signed margins by hand: (2.5-2)/2.5 = +0.2 and (1.5-2)/1.5 = -0.333333',
          x['is9595-butt-mismatch-thin']['margin'] == 0.2 and x['nasa-fusion-steel-mismatch']['margin'] == -0.333333)
    check('3. a design that fails is a COMPLETED run, and names its failure mode', r['run_status'] == 'completed'
          and r['failure_mode_refs_json'] == '["fm-weld-root-flaw"]')
    r, x = run(req(fit=dict(mm(9.0), peaking_deg={'low': 0, 'high': 8}), ce={'value': 0.6, 'source': 'mill cert'}))
    check('3. nothing stops at the first failure: four criteria fail, each with its margin', sum(
        v['verdict'] == 'fails' and v['margin'] < 0 for v in x.values()) == 4, [(k, v['verdict']) for k, v in x.items()])
    for v, want in ((1.5, 'meets'), (1.5001, 'fails'), (0.0, 'meets')):
        check('4. NASA steel limit at %s mm: %s' % (v, want), run(req(fit=mm(v)))[1]['nasa-fusion-steel-mismatch']
              ['verdict'] == want)
    ms = [run(req(fit=mm(v)))[1]['nasa-fusion-steel-mismatch']['margin'] for v in (0, 0.75, 1.5, 2.25, 3.0)]
    check('4. the margin is a straight line through 0 at the limit', ms == [1.0, 0.5, 0.0, -0.5, -1.0], ms)
    names = lambda t: {k for k, v in run(req(t=(t, t), fit=mm(1)))[1].items() if v['verdict'] != 'not-applicable'}
    check('4. 12 mm uses the 25 % rule, 12.1 mm the 3 mm rule', 'is9595-butt-mismatch-thin' in names(12)
          and 'is9595-butt-mismatch-thick' not in names(12) and 'is9595-butt-mismatch-thick' in names(12.1)
          and 'is9595-butt-mismatch-thin' not in names(12.1))
    check('4. the thinner part sets the limit', run(req(t=(20, 4), fit=mm(1)))[1]['nasa-fusion-steel-mismatch']['limit']
          == 0.8)
    _, x = run(req(a=AL, t=(8, 8), fit=mm(0.9), procs=('tig-weld',)))
    check('4. the NASA misprint is read from its inch value: 8 mm Al allows min(1.016, 0.8)',
          x['nasa-fusion-al-mismatch-thick']['limit'] == 0.8 and run(req(a=AL, t=(30, 30), fit=mm(0.9), procs=(
              'tig-weld',)))[1]['nasa-fusion-al-mismatch-thick']['limit'] == 1.016)

    r, x = run(req(a=AL, t=(8, 8), fit=dict(mm(0.5), gap_mm={'low': 0, 'high': 1.2}, peaking_deg={'low': 0, 'high': 1}),
                   procs=('friction-stir-weld',), gov=('src-msfc-spec-3679',)))
    check('5. friction stir, 8 mm aluminium: 0.5 mm step meets 0.508, a 1.2 mm gap fails 1.0: governing verdict fails',
          x['nasa-cfsw-mismatch']['verdict'] == 'meets' and x['nasa-cfsw-gap']['margin'] == -0.2
          and r['governing_verdict'] == 'fails')
    r, x = run(req(t=(8, 8), fit=mm(0.1), procs=('friction-stir-weld',)))
    check('5. friction stir in steel: no criterion covers it, so the run is refused, not passed',
          r['run_status'] == 'refused' and r['governing_verdict'] == '' and not json.loads(r['by_source_json']))
    r, _ = run(req(a=AL, t=(6.36, 6.36), fit=mm(0.1), procs=('friction-stir-weld',)))
    check('5. the printed range is open: 6.36 mm itself is outside', r['run_status'] == 'refused')

    r, x = run(req())
    check('6. nothing stated about fit-up: refused, every answer unknown, no margin and no 0', r['run_status'] ==
          'refused' and all(v['verdict'] in ('unknown', 'not-applicable') and v['margin'] is None and v['value'] is None
                            for v in x.values()), r['run_note'])
    r, _ = run(req(fit=mm(0.1), gov=('src-is-15728',)))
    check('6. a governing standard that is silent on the joint gives unknown', r['governing_verdict'] == 'unknown'
          and r['run_status'] == 'completed')
    r, x = run(req(b='', fit=mm(5)))
    check('6. one material unstated: unknown, but the margin is kept', x['nasa-fusion-steel-mismatch']['verdict'] ==
          'unknown' and x['nasa-fusion-steel-mismatch']['margin'] < 0)
    check('6. a carbon equivalent without a source is not used', run(req(fit=mm(1), ce={'value': 0.3}))[1]
          ['is9595-carbon-equivalent']['verdict'] == 'unknown')
    r, _ = run(req(form='glue', fit=mm(1)))
    check('6. bad input is an error run with its reason, not a design failure', r['run_status'] == 'error'
          and 'glue' in r['run_note'] and r['governing_verdict'] == '' and r['results_json'] == '[]')
    check('6. a step the other way counts too: -2.0 .. 0 is a 2.0 mm misalignment', run(req(fit={'mismatch_mm': {
        'low': -2.0, 'high': 0}}))[1]['nasa-fusion-steel-mismatch']['value'] == 2.0)

    fr = lambda a, b: run(req(form='end-to-end', a=a, b=b, procs=('rotary-friction-weld',)))[0]
    check('7. rotary friction: aluminium to steel is listed; copper to nickel is unknown, never a failure',
          json.loads(fr(AL, ST)['by_source_json']) == {'src-is-15728': 'meets'}
          and json.loads(fr('copper and copper alloys', 'nickel and nickel alloys')['by_source_json'])
          == {'src-is-15728': 'unknown'})

    stk = lambda links: tbl([dict(name='s', links_json=json.dumps(links), method='worst-case', from_datum_ref='',
                                  requirement_min_mm='', requirement_max_mm='')])
    full = [{'ref': 'a', 'sign': 1, 'nominal_mm': 0.8, 'plus_mm': 0.5, 'minus_mm': 0.5},
            {'ref': 'b', 'sign': 1, 'nominal_mm': 0.1, 'plus_mm': 0.3, 'minus_mm': 0.3}]
    tee = req(form='fillet-t', fit={'gap_mm': {'stack_ref': 's'}})
    _, x = run(tee, TolStack=stk(full))
    check('8. a tolerance stack gives the worst-case gap: 0.9 +/- 0.8 = 1.7 mm fails 1.5 though nominal 0.9 passes',
          x['is9595-fillet-gap']['value'] == 1.7 and x['is9595-fillet-gap']['verdict'] == 'fails', x['is9595-fillet-gap'])
    _, x = run(tee, TolStack=stk([{'ref': 'a', 'sign': 1, 'nominal_mm': 0.8}]))
    check('8. a stack with no tolerance stays unknown and says which stack', x['is9595-fillet-gap']['verdict'] ==
          'unknown' and 'stack s' in x['is9595-fillet-gap']['why'], x['is9595-fillet-gap'])

    made = []
    import importlib
    JE = importlib.import_module('composition.objects.joining.JoinEvaluation')
    real, m = JE.JoinEvaluation, mgr([req(fit=mm(2.0))])

    def fake(manager=None, **rec):
        made.append(rec)
        manager.objectTables['JoinEvaluation'][rec['name']] = types.SimpleNamespace(**rec)
    JE.JoinEvaluation = fake
    try:
        n = [J.join_evaluate(m, 'r')['rows_written'], J.join_evaluate(m, 'r')['rows_written']]
        rows(m, 'JoinRequirement')[0].fit_up_json = json.dumps(mm(1.0))
        n.append(J.join_evaluate(m, 'r')['rows_written'])
    finally:
        JE.JoinEvaluation = real
    check('9. runs are kept: same inputs, same row; changed inputs, a new row beside the old', n == [1, 0, 1]
          and len({x['name'] for x in made}) == 2, n)
    check('9. unknown names are refused', not J.join_evaluate(m, 'nope')['ok']
          and not J.join_catalogue(m, 'nope')['ok'] and len(J.join_catalogue(m)['processes']) == len(proc))
    import importlib
    check('9. all four analyses resolve to functions', all(callable(getattr(
        importlib.import_module(a['callable_ref'].split(':')[0]), a['callable_ref'].split(':')[1]))
        for a in S.analysis_rows())
          and [s['name'] for s in S.solution_rows()] == ['join-run-evaluate', 'join-run-catalogue',
                                                         'join-run-life-options', 'join-run-rank'])
    print('\n%d/%d checks passed' % (sum(_res), len(_res)))
    return 0 if all(_res) else 1


if __name__ == '__main__':
    raise SystemExit(main())
