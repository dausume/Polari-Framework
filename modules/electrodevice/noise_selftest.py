"""noise_selftest - noise-0 (AI-Notes/plans/NOISE_SIMULATION_PLAN.md): the noise catalogue is well-formed - every source and receiver
names real coupling mechanisms, every row carries a basis, every chip row is cited (never `unverified`), every mechanism reaches at
least one receiver, and no range has leaked in as a bare number a simulation could pick up.

    PYTHONPATH=.:modules python3 -m electrodevice.noise_selftest
"""
_results = []
SOURCE_KINDS = ('signal', 'component')
INPUT_KINDS = ('digital', 'analog', 'supply')


def check(label, cond, extra=''):
    _results.append(bool(cond))
    print('  [%s] %s%s' % ('PASS' if cond else 'FAIL', label, ('  ' + str(extra)[:300]) if (extra and not cond) else ''))


def _numbers(v):
    """every int / float anywhere in a row (a range must stay words until it is cited and turned into a fact)"""
    if isinstance(v, bool):
        return []
    if isinstance(v, (int, float)):
        return [v]
    if isinstance(v, dict):
        return [n for x in v.values() for n in _numbers(x)]
    if isinstance(v, (list, tuple)):
        return [n for x in v for n in _numbers(x)]
    return []


def run():
    from electrodevice.custom import noise_seed as N
    M, S, R = N.MECHANISMS, N.SOURCES, N.RECEIVERS
    check('MECHANISMS: %d coupling paths, each with a title, physics, the layout facts it needs, what it grows with, a signature and a basis' % len(M),
          len(M) >= 9 and all(all(m.get(k) for k in ('title', 'physics', 'layout_facts', 'grows_with', 'signature', 'basis')) for m in M.values()),
          [k for k, m in M.items() if not all(m.get(x) for x in ('title', 'physics', 'layout_facts', 'grows_with', 'signature', 'basis'))])
    names = [r['name'] for r in S] + [r['name'] for r in R]
    check('SOURCES %d + RECEIVERS %d: unique names' % (len(S), len(R)), len(set(names)) == len(names), sorted(n for n in names if names.count(n) > 1))
    bad_s = [r['name'] for r in S if r['kind'] not in SOURCE_KINDS or not set(r['mechanisms']) <= set(M) or not r['driven_by'] or not r['character']]
    check('every source is signal- or component-originating, says what drives it, and names only known mechanisms', not bad_s, bad_s)
    bad_r = [r['name'] for r in R if r['input_kind'] not in INPUT_KINDS or not r['susceptible_to'] or not set(r['susceptible_to']) <= set(M)
             or not r['margin'] or not r['failure']]
    check('every receiver names its input kind, what it is susceptible to (known mechanisms), its margin and its failure', not bad_r, bad_r)
    check('both kinds of source he asked for are there: signal / drive based and component originating',
          {r['kind'] for r in S} == set(SOURCE_KINDS) and any('drive strength' in ' '.join(r['driven_by']) for r in S))
    unreached = sorted(set(M) - {m for r in R for m in r['susceptible_to']})
    check('every mechanism reaches at least one receiver (a path nothing is susceptible to is not modelled)', not unreached, unreached)
    rows = list(M.values()) + S + R
    check('every row carries a basis and a provenance (cited / measured / simulated, or unverified until one of the three exists)',
          all(r.get('basis') and r.get('provenance') in N.PROVENANCES for r in rows), [r.get('name') or r.get('title') for r in rows if r.get('provenance') not in N.PROVENANCES])
    check('provenance agrees with basis: unverified rows say unverified, cited rows carry a page',
          all((r['basis'] == 'unverified') == (r['provenance'] == 'unverified') for r in rows)
          and all('p.' in r['basis'] for r in rows if r['provenance'] == 'cited'), [(r.get('name') or r.get('title'), r['provenance']) for r in rows])
    chip = [r for r in S + R if r['soc']]
    check('every chip row (%s) is CITED with a page - never unverified' % ', '.join(r['name'] for r in chip),
          chip and all(r['provenance'] != 'unverified' and 'p.' in r['basis'] for r in chip), [(r['name'], r['basis']) for r in chip])
    check('the ESP32-C3 rows cite TRM v1.4: drive strength p.174, power-up glitches Table 5.12-2 p.175, the input filter Figure 5.4-2 p.162',
          {r['name']: r['basis'].split(' (')[0] for r in chip} == {k: 'ESP32-C3 Technical Reference Manual v1.4' for k in ('c3-gpio-drive-strength', 'c3-power-up-glitch', 'c3-gpio-input-filter')}
          and 'p.174' in next(r for r in chip if r['name'] == 'c3-gpio-drive-strength')['basis']
          and 'p.175' in next(r for r in chip if r['name'] == 'c3-power-up-glitch')['basis']
          and 'p.162' in next(r for r in chip if r['name'] == 'c3-gpio-input-filter')['basis'])
    leaked = [(r.get('name') or r.get('title'), _numbers(r)) for r in rows if _numbers(r)]
    check('no bare numbers in any row: ranges stay words until cited (nothing a simulation could pick up silently)', not leaked, leaked)
    total, ok = len(_results), sum(_results)
    print('\n%d/%d checks passed' % (ok, total))
    return ok == total


if __name__ == '__main__':
    import sys
    sys.exit(0 if run() else 1)
