"""@module composition.joining_fatigue_selftest - join-3: IS 1024 tables as printed, weld life by hand, bounds kept honest."""
import inspect
import itertools
import json
import math
import statistics
import types

from composition import joining_fatigue_seed as FS, joining_seed as S
from composition.custom import is1024_data as T, joining as J, joining_fatigue as F
from composition.joining_selftest import mgr, req
from composition.objects.joining import JoinDetailClass, JoinRequirement

_res = []
CL = {r['name']: F.load_class(r, lambda o, k: o[k]) for r in FS.SEED_JOIN_DETAIL_CLASSES}
C = {c['letter']: c for c in CL.values()}


def check(label, ok, detail=''):
    _res.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else '  <- %s' % (detail,)))


def near(a, b, rel=1e-5):
    return a is not None and abs(a - b) <= rel * abs(b)


def off_the_line():
    """printed values more than 1 % off the straight line 1/f makes against the ratio"""
    bad = set()
    for c in 'ABCDEFG':
        for side, rows in T.printed(c).items():
            for k, n in enumerate(T.CYCLES, 1):
                for lo, hi in ((-1, 0), (0, .5), (.5, 1)) if side == 'tension' else ((-1, 1),):
                    p = [(r[0], 1 / r[k]) for r in rows if lo <= r[0] <= hi and r[k]
                         and (side == 'tension' or r[k] < 432.4)]
                    if len(p) < 3:
                        continue
                    m = statistics.median((b[1] - a[1]) / (b[0] - a[0]) for a, b in itertools.combinations(p, 2))
                    q = statistics.median(y - m * x for x, y in p)
                    bad |= {(c, side, x, n) for x, y in p if abs(1 / (m * x + q) * y - 1) > 0.01}
    return bad


def joint(details, blocks=None, throat=None, need=None, form='fillet-t', procs=('stick-weld',), direction='', src='test',
          **k):
    r = req(form=form, procs=procs, **k)
    duty = {'source': src, 'direction': direction}
    if blocks:
        duty['blocks'] = [dict(n=n, max_mpa=a, min_mpa=b) for n, a, b in blocks]
    if throat:
        duty['throat_blocks'] = [dict(n=n, max_mpa=a, min_mpa=b) for n, a, b in throat]
    return dict(r, duty_json=json.dumps(duty), weld_details_json=json.dumps(details),
                required_life_json=json.dumps({'repeats': need, 'basis': 'test'} if need else {}))


def run(r):
    out = J.join_evaluate(mgr([r]), 'r', write='no')['runs'][0]
    return out, {x.get('detail') or x['criterion']: x for x in out['results'] if x['source'] == FS.SRC}


def main():
    check('1. seven classes of 21 ratios by 5 cycle counts, and full reversal prints the same on both sides', all(
        len(T.printed(c)[s]) == 21 and all(len(r) == 6 for r in T.printed(c)[s]) for c in C for s in ('tension', 'compression'))
        and len(C) == 7 and all(T.table(c)['tension'][-1] == T.table(c)['compression'][-1] for c in C))
    check('1. exactly three printed values break the tables\' own pattern, and each is on record', off_the_line()
          == set(T.MISPRINTS), off_the_line() ^ set(T.MISPRINTS))
    check('1. a correction is never above the printed value (never less safe)', all(
        use <= was for was, use, _w in T.MISPRINTS.values()) and sum(
        len(json.loads(r['corrections_json'])) for r in FS.SEED_JOIN_DETAIL_CLASSES) == 3)
    bad = []
    for c in C.values():
        for side, rows in c['table'].items():
            for r in rows:
                for n, f in zip(T.CYCLES, r[1:]):
                    if f is None or f == 432.4:
                        continue
                    want = max(m for m, g in zip(T.CYCLES, r[1:]) if g == f)     # a flat stretch: its far end
                    got = F.life(c, side, r[0], f)
                    if got[0] != 'at' or not near(got[1], want):
                        bad.append((c['letter'], side, r[0], n, got))
    check('1. every printed stress gives back its printed cycles', not bad, bad[:3])
    check('1. rows use only their class\'s parameters; details have unique keys and real clauses', all(
        set(r) <= set(inspect.signature(JoinDetailClass.__init__).parameters) for r in FS.SEED_JOIN_DETAIL_CLASSES)
        and {'duty_json', 'weld_details_json'} <= set(inspect.signature(JoinRequirement.__init__).parameters)
        and len({d['key'] for v in FS.DETAILS.values() for d in v}) == sum(map(len, FS.DETAILS.values()))
        and all(d['clause'][0] == '5' and d['text'] for v in FS.DETAILS.values() for d in v))

    # by hand, class F, 0 to max: 99.9 MPa lasts 6e5, 77.2 MPa lasts 2e6. 1e5/6e5 + 5e5/2e6 = 0.416667
    duty = [(1e5, 99.9, 0), (5e5, 77.2, 0)]
    _, x = run(joint(['is1024:f2'], duty, need=1))
    f2 = x['is1024:f2']
    check('2. a two-stress duty uses 1/6 + 1/4 = 0.416667 of a class F life: 2.4 repeats, 1.44 million cycles',
          near(f2['value'], 5 / 12) and near(f2['life_repeats'], 2.4) and near(f2['life_cycles'], 1.44e6)
          and f2['verdict'] == 'meets' and near(f2['margin'], 7 / 12), f2)
    r, x = run(joint(['is1024:f2'], duty, need=3))
    check('2. asked for 3 repeats it fails by -0.25, as a completed run that names its failure mode',
          x['is1024:f2']['verdict'] == 'fails' and near(x['is1024:f2']['margin'], -0.25)
          and r['run_status'] == 'completed' and 'fm-weld-toe-fatigue' in r['failure_mode_refs_json'])
    r2 = joint(['is1024:f2'], duty)
    r2['required_life_json'] = json.dumps({'cycles': 1.2e6})
    check('2. a life given in cycles: 1.2 million of 0.6 million per pass is 2 repeats', near(
        run(r2)[1]['is1024:f2']['value'], 5 / 6))
    n = 10 ** (math.log10(6e5) + math.log10(2e6 / 6e5) * math.log10(99.9 / 85) / math.log10(99.9 / 77.2))
    check('3. between columns: log stress against log cycles', near(F.life(C['F'], 'tension', 0, 85)[1], n)
          and 6e5 < n < 2e6)
    check('3. between ratios: never above the straight line between the printed stresses', all(
        99.9 < f <= (119.7 + 108.9) / 2 for f in [F.curve(C['F'], 'tension', 0.15)[1]])
        and near(F.curve(C['F'], 'tension', 0.15)[1], 2 / (1 / 119.7 + 1 / 108.9)))
    n = 10 ** (8 + math.log10(33.4 / 33.0) / math.log10(54.7 / 33.4))
    check('3. past 100 million cycles: the printed formula', near(F.life(C['F'], 'tension', 0, 33.0)[1], n) and n > 1e8)
    d = F.damage(CL, C['F'], [dict(n=1e9, max_mpa=32.8, min_mpa=0), dict(n=2e6, max_mpa=77.2, min_mpa=0)])
    check('3. a life that rests on that formula says so; one inside the table does not', [run(joint(
        ['is1024:f2'], [(1e6, s, 0)], need=1))[1]['is1024:f2']['life_is'] for s in (33.0, 54.7)]
        == ['about, by the formula past the last column', 'about'])
    check('3. 5.3.2 a: stresses at or below the class G floor (32.8 MPa) use nothing up, however often', near(d['damage'], 1))
    check('3. a zero or an all-ignored duty is not limited by fatigue, and says so', run(joint(
        ['is1024:f2'], [(1e9, 20, 0)], need=5))[1]['is1024:f2']['life_is'] == 'not limited by fatigue in this table')

    g = lambda cyc, need: run(joint(['is1024:g3'], [(cyc, 200, 0)], need=need))[1]['is1024:g3']
    check('4. 200 MPa is off the top of class G: 1e4 cycles is unknown, 2e5 certainly fails', g(1e4, 1)['verdict']
          == 'unknown' and g(1e4, 1)['margin'] is None and g(1e4, 1)['life_is'] == 'less than'
          and g(2e5, 1)['verdict'] == 'fails' and g(2e5, 1)['margin'] == -1.0)
    check('4. compression where the table prints a dash is unknown, not safe', run(joint(
        ['is1024:g3'], [(1e6, -100, -90)], need=1))[1]['is1024:g3']['verdict'] == 'unknown')
    check('4. which stress is larger decides the side: +20 / -80 is compression at ratio -0.25', [
        (b['side'], b['ratio']) for b in F.damage(CL, C['F'], [dict(n=1, max_mpa=20, min_mpa=-80)])['rows']]
        == [('compression', -0.25)])
    u = lambda **k: run(joint(**k))[1]
    check('4. no duty, no source for the duty, no required life, no detail: each unknown with its own reason', [
        u(details=['is1024:f2'])['is1024:f2']['why'], u(details=['is1024:f2'], blocks=duty, src='')['is1024:f2']['why'],
        u(details=['is1024:f2'], blocks=duty)['is1024:f2']['why'], u(details=[], blocks=duty)['is1024-fatigue']['why']]
        == ['no duty stated for the stress beside the weld', 'the duty has no source', 'no required life is stated',
            'which weld detail this joint is has not been stated'])
    check('4. without a required life the life itself is still given', near(u(details=['is1024:f2'], blocks=duty)
                                                                         ['is1024:f2']['life_repeats'], 2.4))
    check('4. an unknown detail or a nonsense block is an error run, not a verdict', run(joint(['is1024:zz'], duty))[0]
          ['run_status'] == 'error' and run(joint(['is1024:f2'], [(-5, 50, 0)]))[0]['run_status'] == 'error')

    # load carrying fillet: plate class F and throat class G. Throat 51.0 MPa 0 to max lasts 2e6
    _, x = run(joint(['is1024:f3'], [(1e6, 54.7, 0)], [(1e6, 51.0, 0)], need=1))
    check('5. a load carrying fillet is judged in the plate (0.1) and on its throat (0.5), and statically (51 of 100 MPa)',
          near(x['is1024:f3']['value'], 0.1) and near(x['is1024:throat']['value'], 0.5)
          and near(x['is1024-fillet-throat-stress']['margin'], 0.49), x)
    r, x = run(joint(['is1024:f3'], [(1e6, 54.7, 0)], need=1, gov=(FS.SRC,)))
    check('5. its throat stress left out: the standard\'s verdict is unknown, not a pass on the plate alone',
          x['is1024:f3']['verdict'] == 'meets' and r['governing_verdict'] == 'unknown')
    _, x = run(joint(['is1024:f3'], [(10, 200, 180)], [(10, 150, 140)], need=1))
    check('5. high steady stress: fatigue passes, the static throat limit still fails (150 of 100 MPa)',
          x['is1024-fillet-throat-stress']['margin'] == -0.5)
    check('5. a detail that is not this joint does not count', run(joint(['is1024:a'], duty, need=1))[1]['is1024:a']
          ['verdict'] == 'not-applicable')
    al = 'aluminium and aluminium alloys'
    check('5. aluminium gets no life from a steel table', run(joint(['is1024:f2'], duty, need=1, a=al))[1]
          ['is1024-fatigue']['verdict'] == 'not-applicable')

    opt = lambda r: J.join_life_options(mgr([r]), 'r')
    o = opt(joint(['is1024:e1'], [(1e6, 100.4, 0)], form='butt', direction='transverse',
                  procs=('stick-weld', 'tig-weld', 'rotary-friction-weld')))
    check('6. one butt joint, loaded across, every way: A, then D, then E; the stated detail is marked', [
        (x['detail_class'], x['stated']) for x in o['options']] == [('A', False), ('D', False), ('D', False), ('E', True)]
        and near(o['options'][-1]['life_repeats'], 2), [(x['detail'], x['life_repeats']) for x in o['options']])
    check('6. class A demands flush grinding and a proof of no defects', any(
        'non-destructive' in n for n in o['options'][0]['needs']) and any('flush' in n for n in o['options'][0]['needs']))
    check('6. friction welding is listed as having no life data, not left out and not given one',
          list(o['no_life_data']) == ['rotary-friction-weld'])
    check('6. down-hand stick welding is offered for stick only', [x['processes'] for x in o['options'] if x['detail']
                                                                  == 'is1024:d1'] == [['stick-weld']])
    o = opt(joint([], [(1e6, 54.7, 0)], direction='transverse'))
    check('6. a load carrying fillet with no throat stress has an unknown life and sorts last', o['options'][-1]
          ['detail'] == 'is1024:f3' and o['options'][-1]['life_is'] == 'unknown', [x['detail'] for x in o['options']])

    a, b = run(joint(['is1024:f2'], duty, need=1))[0], run(joint(['is1024:f2'], duty, need=2))[0]
    check('7. a changed duty or life is a new run', a['name'] != b['name'])
    print('\n%d/%d checks passed' % (sum(_res), len(_res)))
    return 0 if all(_res) else 1


if __name__ == '__main__':
    raise SystemExit(main())
