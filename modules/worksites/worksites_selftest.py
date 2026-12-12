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
    m = mgr(any_pla)
    m.objectTables['Worksite']['worksite:fx']['ownership'] = 'private-membership'
    m.objectTables['WorksiteMembership'] = {}
    r = W.part_feasibility(m, **base)
    mini = next(c for c in r['capabilities'] if c['capability'] == 'fx-mini')
    check('wks-3: a private site the profile is not a member of -> "membership at" joins needs, now -> after-sign-offs',
          mini['scenario'] == 'after-sign-offs' and 'membership at worksite:fx' in mini['needs'], str(mini['needs']))
    own = next(c for c in r['capabilities'] if c['capability'] == 'fx-kit')
    check('a machine no worksite records gets no site rules', 'site' not in own)


def people():
    """wks-3: ownership, standing, membership tiers, availability, hours, cost, routings"""
    print('ownership, membership, availability, hours and cost (wks-3)')
    from worksites.custom import worksite_time as T
    M = _manager()
    M.objectTables['PersonAvailability'] = {r['name']: SimpleNamespace(**r) for r in S.SEED_AVAILABILITY}
    M.objectTables['WorksiteMembership'] = {r['name']: dict(r) for r in S.SEED_MEMBERSHIPS}
    M.objectTables['WorksiteMembershipTier'] = {r['name']: dict(r) for r in S.SEED_TIERS}
    r = W.check(M, worksite='home-workshop-dustin', profile='dustin', machine='sovol-sv08-fdm')
    check('dustin owns his workshop', _status(r, 'site-standing') == ['passes'])
    r = W.check(M, worksite='home-workshop-dustin', profile='makerspace-member', machine='voron-0.2-fdm')
    check("someone else at dustin's personal workshop: blocked, not a member", _status(r, 'site-standing') == ['blocks'])
    check("...and dustin's personal Voron needs his permission", _status(r, 'machine-owner') == ['blocks'])
    r = W.check(M, worksite='nova-labs', profile='starter-voron-0.2', machine='novalabs-prusa-mini-fdm')
    check('a non-member at Nova Labs is blocked (private membership; only members use the tools, cited)',
          r['verdict'] == 'blocked' and 'blocks' in _status(r, 'membership-required'))
    r = W.check(M, worksite='nova-labs', profile='dustin', machine='novalabs-prusa-mk4s-fdm', material='pla')
    check('dustin is a member there: standing and membership pass', _status(r, 'site-standing') == ['passes']
          and _status(r, 'membership-required') == ['passes'])
    a = T.access(M, profile='dustin', worksite='home-workshop-dustin')
    check('own workshop: no fee; hours unknown until his availability is stated', a['cost']['per_week'] == 0.0 and
          a['hours_per_week'] is None and any('availability not stated' in g for g in a['gaps']))
    av = M.objectTables['PersonAvailability']['availability:dustin']
    av.windows_json, av.hours_per_week_max, av.stated = '{"sat": [["09:00", "17:00"]], "sun": [["09:00", "17:00"]]}', 10.0, True
    a = T.access(M, profile='dustin', worksite='home-workshop-dustin')
    check('16 h of windows capped by his 10 h a week', a['hours_per_week'] == 10.0 and a['verdict'] == 'allowed',
          str(a.get('limited_by')))
    a = T.access(M, profile='dustin', worksite='nova-labs')
    check('Nova Labs: his tier is not recorded, the fee is not stated -> unknown, upper bound his own 10 h',
          a['verdict'] == 'unknown' and a['cost'] is None and a['hours_per_week_upper_bound'] == 10.0)
    M.objectTables['WorksiteMembership']['dustin@worksite:nova-labs']['tier_ref'] = 'worksite:nova-labs|tier:key'
    a = T.access(M, profile='dustin', worksite='nova-labs')
    check('on Key (24/7, cited) the hours come from him alone; the fee still unknown',
          a['hours_per_week_upper_bound'] == 10.0 and 'access fee not stated' in a['gaps'])
    av.hours_per_week_max = 0.0
    a = T.access(M, profile='dustin', worksite='example-library-makerspace')
    check('public library: no standing needed; Tue-Sat 10-18 x his Sat/Sun 9-17 = 7 h a week, free',
          a['can_access'] and a['hours_per_week'] == 7.0 and a['cost']['per_week'] == 0.0, str(a))
    p = T.work_plan(M, profile='dustin', worksite='example-library-makerspace', hours_needed=21,
                    machine='example:fdm-printer', material='pla')
    check('21 h of printing there takes 3 weeks, costs nothing (unknown only because the example printer lists no '
          'materials)', p['weeks'] == 3.0 and p['cost']['total'] == 0.0 and p['verdict'] == 'unknown' and
          _status(p['check'], 'machine-materials') == ['unknown'], p['verdict'])
    M.objectTables['WorksiteMembershipTier']['worksite:nova-labs|tier:key'] = dict(
        S.SEED_TIERS[1], fee=50.0, fee_stated=True, period='month')
    av.hours_per_week_max = 10.0
    p = T.work_plan(M, profile='dustin', worksite='nova-labs', hours_needed=45, machine='novalabs-prusa-mk4s-fdm')
    check('45 h at 10 h a week = 4.5 weeks = 2 months of a $50 / month fee (test fee)',
          p['weeks'] == 4.5 and p['cost']['periods'] == 2 and p['cost']['total'] == 100.0, str(p.get('cost')))
    check('a garbled window is refused, naming the format', not T.access(
        SimpleNamespace(objectTables=dict(M.objectTables, PersonAvailability={'x': dict(
            name='x', profile_ref='dustin', windows_json='{"funday": []}', stated=True)})),
        profile='dustin', worksite='nova-labs')['ok'])
    r = T.set_availability(M, profile='makerspace-member', windows_json='{"wed": [["18:00", "22:00"]]}',
                           hours_per_week_max='3')
    check('set availability by hand: 4 h of windows, a 3 h cap, now stated', r['ok'] and r['window_hours_per_week'] ==
          4.0 and r['hours_per_week_max'] == 3.0 and r['stated'])
    check('...a bad window or cap is refused before writing', not T.set_availability(
        M, profile='makerspace-member', windows_json='{"wed": [["22:00", "18:00"]]}')['ok'] and not T.set_availability(
        M, profile='makerspace-member', hours_per_week_max='200')['ok'])
    M.objectTables['RoutingOperation'] = {
        'op1': dict(name='op1', routing_ref='rt', sequence=1, kind='shape',
                    tool_use_json='{"tool_refs": ["novalabs-prusa-mk4s-fdm"]}'),
        'op2': dict(name='op2', routing_ref='rt', sequence=2, kind='join',
                    tool_use_json='{"tool_refs": ["laser-not-there"]}')}
    r = T.routing_check(M, profile='dustin', worksite='nova-labs', routing='rt', material='pla')
    check('a routing: the step with a tool the site lacks is blocked and named', r['verdict'] == 'blocked' and
          r['blocked_steps'] == ['op2'], str([(s['operation'], s['verdict']) for s in r['steps']]))


if __name__ == '__main__':
    M = _manager()
    seeds()
    access(M)
    conditions(M)
    thermal(M)
    feasibility()
    people()
    print('\n%d/%d checks passed' % (sum(RESULTS), len(RESULTS)))
    sys.exit(0 if all(RESULTS) else 1)
