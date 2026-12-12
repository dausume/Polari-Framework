"""
@module worksites.worksites_selftest

Selftest of worksites (arc wks): seeds, worksite-check over the Nova Labs sign-offs (shopprofiles rows as the live
tables), the example PLA-only policy, readiness, conditions set by hand, and thermal schematics solved at a worksite.

    cd modules && PYTHONPATH=..:. python3 worksites/worksites_selftest.py
"""
import sys
from types import SimpleNamespace

from shopprofiles.shopprofiles_seed import SHOPPROFILES_SEED_PAIRS, SO_FDM, SO_XL
from worksites import worksites_seed as S
from worksites.custom import worksite_check as W

RESULTS = []


def check(name, ok, detail=''):
    RESULTS.append(bool(ok))
    print('  [%s] %s %s' % ('PASS' if ok else 'FAIL', name, detail))


def _manager():
    """the shopprofiles rows (profiles, tool access, the Nova Labs capabilities and limits) + live WorksiteCondition
    objects, as a running backend would hold them"""
    tables = {}
    for cls, _c, rows in SHOPPROFILES_SEED_PAIRS:
        tables.setdefault(cls, {}).update({r['name']: dict(r) for r in rows})
    tables['WorksiteCondition'] = {r['name']: SimpleNamespace(**r) for r in S.SEED_CONDITIONS}
    return SimpleNamespace(objectTables=tables)


def _status(r, rule):
    return [x['status'] for x in r['rules'] if x['rule'] == rule]


def seeds():
    print('seeds')
    names = {w['name'] for w in S.SEED_WORKSITES}
    check('three worksites', names == {'worksite:nova-labs', 'worksite:home-workshop-dustin',
                                       'worksite:example-library-makerspace'})
    nova = [m for m in S.SEED_MACHINES if m['worksite_ref'] == 'worksite:nova-labs']
    check('Nova Labs fleet from shopprofiles, each with a machine class', len(nova) == 8 and all(
        m['machine_class'] for m in nova))
    check('no condition is stated by the seeds (set by hand)', not any(c['stated'] for c in S.SEED_CONDITIONS))
    xl = [c for c in S.SEED_CERTIFICATIONS if c['name'] == SO_XL]
    check('the XL sign-off needs FDM 101 first', xl and SO_FDM in xl[0]['prerequisites_json'])


def access(M):
    print('worksite-check')
    r = W.check(M, worksite='nova-labs', profile='dustin', machine='novalabs-prusa-mk4s-fdm', material='pla')
    check('dustin on the MK4S: FDM 101 held', _status(r, 'certification-required') == ['passes'] and
          _status(r, 'tool-access') == ['passes'])
    check('no material policy recorded at Nova Labs -> unknown, not allowed', 'unknown' in _status(r, 'material-policy')
          and r['verdict'] == 'unknown')
    r = W.check(M, worksite='nova-labs', profile='dustin', machine='novalabs-prusa-xl-fdm')
    check('dustin on the XL: blocked, the XL sign-off missing', r['verdict'] == 'blocked' and any(
        SO_XL in x['words'] for x in r['rules'] if x['status'] == 'blocks'))
    r = W.check(M, worksite='nova-labs', profile='makerspace-member', machine='novalabs-prusa-mini-fdm')
    check('a new member on the MINI: blocked until FDM 101', r['verdict'] == 'blocked')
    r = W.check(M, worksite='example-library-makerspace', machine='example:fdm-printer', material='petg')
    check('PLA-only site: PETG blocked', r['verdict'] == 'blocked' and _status(r, 'material-allowlist') == ['blocks'])
    r = W.check(M, worksite='example-library-makerspace', machine='example:fdm-printer', material='pla')
    check('PLA-only site: PLA passes the policy', _status(r, 'material-allowlist') == ['passes'])
    r = W.check(M, worksite='home-workshop-dustin', profile='dustin', machine='sovol-sv08-fdm')
    check('an SV08 kit in parts cannot be used yet', r['verdict'] == 'blocked' and _status(r, 'machine') == ['blocks'])
    r = W.check(M, worksite='nova-labs', machine='laser-from-elsewhere')
    check('a machine not at the site is blocked', r['verdict'] == 'blocked')
    check('unknown worksite -> error', not W.check(M, worksite='nowhere')['ok'])


def conditions(M):
    print('conditions')
    lo, hi, why = W.ambient(M, 'worksite:home-workshop-dustin')
    check('ambient not stated -> None and said', lo is None and hi is None and 'not stated' in why)
    r = W.set_condition(M, 'worksite:home-workshop-dustin|ambient-min-C', '-5')
    r2 = W.set_condition(M, 'worksite:home-workshop-dustin|ambient-max-C', '38')
    check('set by hand (negative temperatures allowed)', r['ok'] and r2['ok'])
    check('ambient now read', W.ambient(M, 'worksite:home-workshop-dustin')[:2] == (-5.0, 38.0))
    check('a negative humidity is refused', not W.set_condition(M, 'worksite:home-workshop-dustin|humidity-max-pct',
                                                                '-1')['ok'])
    s = W.summary(M, worksite='home-workshop-dustin')
    check('summary lists what is still unstated', s['ok'] and 'condition noise-limit-dBA not stated' in s['gaps'])


def thermal(M):
    print('thermal schematics at a worksite')
    from mech.custom.material_core_selftest import M as CORE
    from thermal_schematics.custom.thermal_solve import solve
    saved = CORE.objectTables.get('WorksiteCondition')
    CORE.objectTables['WorksiteCondition'] = {}
    try:
        r = solve(CORE, 'thermal:example-18650-box', environment='worksite:nova-labs', write='no')
        check('a worksite with no stated ambient cannot be solved at, and says why', not r['ok'] and
              'not stated' in r['error'])
        CORE.objectTables['WorksiteCondition'] = M.objectTables['WorksiteCondition']
        r = solve(CORE, 'thermal:example-18650-box', environment='worksite:home-workshop-dustin', write='no')
        check('solved at the hand-set -5 / 38 C', r['ok'] and [c['ambient_C'] for c in r['cases']] == [-5.0, 38.0],
              r.get('verdict') or r.get('error'))
    finally:
        if saved is None:
            CORE.objectTables.pop('WorksiteCondition', None)
        else:
            CORE.objectTables['WorksiteCondition'] = saved


def feasibility():
    """wks-2: mech-part-feasibility-for-profile with the venue's policies (mech's own access fixtures)"""
    print('part feasibility with site policies (wks-2)')
    import contextlib
    import io
    with contextlib.redirect_stdout(io.StringIO()):
        from mech import mech_access_selftest as F
    from mech.custom.profile_feasibility import part_feasibility_for_profile

    def mgr(policies, machines=(('fx-mini', 'normal-fdm'), ('fx-xl', 'multi-filament-fdm'),
                                ('fx-big-petg', 'normal-fdm'))):
        m = F._mgr()
        m.objectTables['Worksite'] = {'worksite:fx': dict(name='worksite:fx', venue_ref='fx-space', kind='example')}
        m.objectTables['WorksiteMachine'] = {'worksite:fx|' + c: dict(name='worksite:fx|' + c, worksite_ref='worksite:fx',
                                                                      machine_ref=c, machine_class=k,
                                                                      readiness='operational') for c, k in machines}
        m.objectTables['WorksiteCertification'] = {'fx/orientation': dict(name='fx/orientation',
                                                                          worksite_ref='worksite:fx')}
        m.objectTables['WorksitePolicy'] = {p['name']: dict(p, worksite_ref='worksite:fx') for p in policies}
        return m

    def pol(slug, kind, classes, materials=(), cert='', req=''):
        import json
        return dict(name='worksite:fx|' + slug, kind=kind, applies_to_json=json.dumps({'machine_classes': classes}),
                    materials_json=json.dumps(list(materials)), certification_ref=cert, requirement=req,
                    basis='example', source='selftest')

    base = dict(variant=F.B1200.name, profile='fx-maker', material='pla')
    plain = part_feasibility_for_profile(F._mgr(), **base)
    any_pla = [pol('any', 'material-any', ['normal-fdm', 'multi-filament-fdm'])]
    r = W.part_feasibility(mgr(any_pla), **base)
    check('no blocking site rule: the same answer as mech alone',
          r['by_scenario']['now']['answer'] == plain['by_scenario']['now']['answer'], r['by_scenario']['now']['answer'])
    check('the best route names its worksite', r['by_scenario']['now']['best'].get('site') == 'worksite:fx')
    r = W.part_feasibility(mgr([pol('petg-only', 'material-allowlist', ['normal-fdm', 'multi-filament-fdm'],
                                    ['petg'])]), **base)
    mini = next(c for c in r['capabilities'] if c['capability'] == 'fx-mini')
    check('a PETG-only site excludes its machines for PLA, naming the site rule',
          mini['status'] == 'excluded' and 'site policy' in mini['reason'], mini.get('reason', ''))
    r = W.part_feasibility(mgr(any_pla + [pol('orient', 'certification-required', ['normal-fdm'],
                                              cert='fx/orientation')]), **base)
    mini = next(c for c in r['capabilities'] if c['capability'] == 'fx-mini')
    check('a site certification the profile lacks moves the machine from now to after-sign-offs',
          mini['scenario'] == 'after-sign-offs' and any('fx/orientation' in n for n in mini['needs']), str(mini['needs']))
    check('...and the ToolAccess sign-off is not named twice', sum('fx/basic' in n for n in mini['needs']) == 0)
    r = W.part_feasibility(mgr([]), **base)
    mini = next(c for c in r['capabilities'] if c['capability'] == 'fx-mini')
    check('a site with no material policy: the candidate stays, undetermined, with a site gap',
          mini['status'] == 'candidate' and mini['verdict'] == 'undetermined' and any(
              g.startswith('site:') for g in mini['gaps']))
    r = W.part_feasibility(mgr(any_pla + [pol('sup', 'supervision-required', ['normal-fdm'], req='staff present')]),
                           **base)
    mini = next(c for c in r['capabilities'] if c['capability'] == 'fx-mini')
    check('supervision is carried as a site condition', mini.get('site_conditions') == ['staff present'])
    own = next(c for c in r['capabilities'] if c['capability'] == 'fx-kit')
    check('a machine no worksite records gets no site rules', 'site' not in own)


if __name__ == '__main__':
    M = _manager()
    seeds()
    access(M)
    conditions(M)
    thermal(M)
    feasibility()
    print('\n%d/%d checks passed' % (sum(RESULTS), len(RESULTS)))
    sys.exit(0 if all(RESULTS) else 1)
