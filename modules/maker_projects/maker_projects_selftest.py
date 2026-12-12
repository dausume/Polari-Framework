"""
@module maker_projects.maker_projects_selftest

Selftest of maker_projects (arc prj-1): project viability and routes over the shopprofiles people / Nova Labs fleet and
the worksites rows; availability from a person's own calendar maker-time; the route order; costs and budget; routing
targets; the cited options' shape.

    cd modules && PYTHONPATH=..:. python3 maker_projects/maker_projects_selftest.py
"""
import json
import sys
from types import SimpleNamespace

from maker_projects import maker_projects_seed as S
from maker_projects.custom import project_assess as P
from maker_projects.objects.project._shared import ACQUISITION_ROUTES, ROUTES
from shopprofiles.shopprofiles_seed import SHOPPROFILES_SEED_PAIRS
from worksites import worksites_seed as WS

RESULTS = []
WEEK = '2026-12-14'                                       # a Monday


def check(name, ok, detail=''):
    RESULTS.append(bool(ok))
    print('  [%s] %s %s' % ('PASS' if ok else 'FAIL', name, detail))


def _opt(ref, route, product, price=None, proc='fdm-print', specs=None, flash='yes', vs=''):
    com = route.startswith('commercial')
    return dict(name='%s|%s|%s' % (ref, route, product), tool_ref='' if com else ref, process=proc, route=route,
                product=product, maker='fixture', url='', price=float(price or 0.0), price_stated=price is not None,
                currency='USD', price_read_on='2026-12-12', design_licence='', firmware='', open_flashable=flash,
                specs_json=json.dumps(specs or {}), assembly_hours=0.0, assembly_hours_stated=False,
                meets_json=json.dumps({ref: 'yes'} if ref and com else {}),
                source='fixture')


FIXTURE_OPTIONS = [_opt('voron-0.2-fdm', 'kit-open', 'fixture kit', 500),
                   _opt('voron-0.2-fdm', 'commercial-open-flashable', 'fixture open printer', 400),
                   _opt('voron-0.2-fdm', 'commercial-closed-superset', 'fixture closed printer', 300, flash='no',
                        vs='superset'),
                   _opt('fx-mill', 'kit-open', 'fixture mill kit', 1200, proc='cnc-mill'),
                   _opt('fx-mill', 'assembled-open', 'fixture assembled mill', None, proc='cnc-mill')]


def _manager(options=FIXTURE_OPTIONS):
    t = {}
    from voron.voron_capability_seed import voron_capability_seed_pairs
    for cls, _c, rows in list(voron_capability_seed_pairs()) + list(SHOPPROFILES_SEED_PAIRS):
        if cls in ('ManufacturingCapability', 'ManufacturingLimit', 'AccessProfile', 'ToolAccess'):
            t.setdefault(cls, {}).update({r['name']: dict(r) for r in rows})
    for cls, _c, rows in WS.WORKSITES_SEED_PAIRS:
        if cls not in ('AnalysisDefinition', 'SolutionDefinition', 'DisplayDefinition'):
            t[cls] = {r['name']: dict(r) for r in rows}
    t['PersonAvailability'] = {r['name']: SimpleNamespace(**r) for r in WS.SEED_AVAILABILITY}
    t['ToolAcquisitionOption'] = {o['name']: dict(o) for o in options}
    t['MakerProject'] = {r['name']: dict(r) for r in S.SEED_PROJECTS}
    t['MakerProjectMember'] = {r['name']: dict(r) for r in S.SEED_MEMBERS}
    t['MakerProjectNeed'] = {r['name']: dict(r) for r in S.SEED_NEEDS}
    return SimpleNamespace(objectTables=t)


def _routes(need, route):
    return [r for r in need['routes'] if r['route'] == route]


def seeds():
    print('seeds')
    check('route order is Dustin\'s: member, sign-off, recruit, kit, assembled, open commercial, closed commercial',
          ROUTES == ('member-access', 'get-certified', 'recruit', 'kit-open', 'assembled-open',
                     'commercial-open-flashable', 'commercial-closed-superset'))
    check('every seeded option uses a known route (or is retired) and says whether its price is stated', all(
        o['route'] in ACQUISITION_ROUTES + ('retired',) and isinstance(o['price_stated'], bool) for o in S.SEED_OPTIONS))
    stale = dict(S.SEED_OPTIONS[0], name='commercial|sovol-sv08', route='commercial-open-flashable',
                 meets_json='{"voron-2.4-350-fdm": "unclear"}', tool_ref='')
    retired = next(o for o in S.SEED_OPTIONS if o['name'] == 'commercial|sovol-sv08')
    check('a prj-1 row the code no longer seeds converges to route retired (its _converge carries route) and is then '
          'never offered', retired['route'] == 'retired' and 'route' in retired['_converge']
          and stale['route'] != retired['route'])
    check('every seeded option with a stated price names the date it was read and a source', all(
        o['price_read_on'] and (o['url'] or o['source']) for o in S.SEED_OPTIONS if o['price_stated']))
    check('the maker-schedule calendar layers people\'s own events', 'calendar-events' in S.SEED_CALENDARS[0]['definition'])


def example():
    print('the example project (a Voron 0.2 class print, 20 h, PLA)')
    M = _manager()
    r = P.assess(M, 'project:example-small-printed-part', week_of=WEEK, write='no')
    n = r['needs'][0]
    nova = [x for x in _routes(n, 'member-access') if x['worksite'] == 'worksite:nova-labs']
    check('Nova Labs printers at least 120 mm cube count as the reference class', {x['machine'] for x in nova} >= {
        'novalabs-prusa-mini-fdm', 'novalabs-prusa-core-one-fdm'}, str(sorted({x['machine'] for x in nova})))
    check('the resin printers do not count (another process)', not any('resin' in x['machine'] for x in n['routes']
                                                                       if 'machine' in x))
    check('dustin\'s own kits are in parts: member access there is blocked, not a route',
          all(x['status'] == 'blocked' for x in _routes(n, 'member-access') if x['worksite'] ==
              'worksite:home-workshop-dustin'))
    check('Nova Labs: readiness unconfirmed and no material policy -> member access unknown; verdict unknown',
          n['chosen']['route'] == 'member-access' and n['chosen']['status'] == 'unknown' and r['verdict'] == 'unknown')
    check('the acquisition options are listed in route order, cheapest first within a route',
          [x['product'] for x in n['routes'] if x['route'] in ACQUISITION_ROUTES] ==
          ['fixture kit', 'fixture open printer', 'fixture closed printer'])
    # the Nova Labs fleet confirmed operational and a stated material policy; dustin keeps maker time on his calendar
    for m in M.objectTables['WorksiteMachine'].values():
        if m['worksite_ref'] == 'worksite:nova-labs':
            m['readiness'] = 'operational'
    M.objectTables['WorksitePolicy']['worksite:nova-labs|any'] = dict(
        name='worksite:nova-labs|any', worksite_ref='worksite:nova-labs', kind='material-any', applies_to_json='{}',
        materials_json='[]', basis='example', source='selftest', roles_json='[]')
    M.objectTables['CalendarEvent'] = {'e1': dict(
        name='e1', person_name='dustin', category='maker-time', status='planned', span='{}',
        recurrence=json.dumps({'eventType': 'datetime_duration', 'frequency': 'weekly', 'byDay': ['SA'],
                               'startTime': '10:00', 'endTime': '14:00', 'rangeStart': '2026-01-03'}))}
    M.objectTables['WorksiteMembership']['dustin@worksite:nova-labs']['tier_ref'] = 'worksite:nova-labs|tier:key'
    r = P.assess(M, 'project:example-small-printed-part', week_of=WEEK, write='no')
    n = r['needs'][0]
    c = n['chosen']
    check('with those stated: viable now, dustin at Nova Labs', r['verdict'] == 'viable-now' and c['profile'] ==
          'dustin' and c['worksite'] == 'worksite:nova-labs', r['verdict'])
    check('his calendar gives 4 h a week (Saturdays 10-14): 20 h takes 5 weeks', c['hours_per_week'] == 4.0 and
          c['weeks'] == 5.0, '%s h, %s weeks' % (c.get('hours_per_week'), c.get('weeks')))
    check('the steps say who uses what, where, how long', r['steps'] and 'dustin uses' in r['steps'][0] and
          '5.0 weeks' in r['steps'][0], r['steps'][0] if r['steps'] else '')
    M.objectTables['MakerProjectMember']['project:example-small-printed-part|dustin']['hours_pledged'] = 2.0
    c = P.assess(M, 'project:example-small-printed-part', week_of=WEEK, write='no')['needs'][0]['chosen']
    check('a pledge of 2 h a week caps it: 10 weeks', c['hours_per_week'] == 2.0 and c['weeks'] == 10.0)
    return M


def others(M):
    print('other people, recruits, purchases')
    M.objectTables['MakerProject']['project:p2'] = dict(name='project:p2', title='p2', owner_ref='starter-voron-0.2',
                                                        target_kind='free', budget=0.0, budget_stated=False)
    M.objectTables['MakerProjectNeed']['project:p2|n'] = dict(
        name='project:p2|n', project_ref='project:p2', kind='tool', capability_ref='voron-0.2-fdm', process='',
        min_envelope_json='{}', material='pla', hours_needed=0.0)
    r = P.assess(M, 'project:p2', write='no')
    n = r['needs'][0]
    gc = _routes(n, 'get-certified')
    check('a non-member at Nova Labs: get-certified (membership + FDM 101) is a route', gc and any(
        'membership' in ' '.join(x['steps']) for x in gc), str(gc[0]['steps'] if gc else ''))
    check('dustin (not on this project) can: offered as a recruit', any(x['profile'] == 'dustin' for x in
                                                                        _routes(n, 'recruit')))
    check('the chosen route is the earliest in order (get-certified before recruit); verdict viable after steps',
          n['chosen']['route'] == 'get-certified' and r['verdict'] == 'viable-after-steps')
    M.objectTables['MakerProject']['project:p3'] = dict(name='project:p3', title='p3', owner_ref='dustin',
                                                        target_kind='free', budget=1000.0, budget_stated=True,
                                                        currency='USD')
    M.objectTables['MakerProjectNeed']['project:p3|mill'] = dict(
        name='project:p3|mill', project_ref='project:p3', kind='tool', capability_ref='fx-mill', process='cnc-mill',
        min_envelope_json='{}', material='', hours_needed=0.0)
    r = P.assess(M, 'project:p3', write='no')
    n = r['needs'][0]
    check('nobody has a mill: the kit of the open mill is chosen (before the assembled one)',
          n['chosen']['route'] == 'kit-open' and r['verdict'] == 'viable-after-steps')
    check('cost 1200 against a 1000 budget: over', r['cost']['acquisitions'] == 1200.0 and
          r['cost']['within_budget'] is False)
    M.objectTables['ToolAcquisitionOption'].pop('fx-mill|kit-open|fixture mill kit')
    r = P.assess(M, 'project:p3', write='no')
    check('only an unpriced option left: the cost is a lower bound, budget unknown',
          r['cost']['lower_bound'] and r['cost']['within_budget'] is None)
    M.objectTables['MakerProjectNeed']['project:p3|laser'] = dict(
        name='project:p3|laser', project_ref='project:p3', kind='tool', capability_ref='', process='laser-cut',
        min_envelope_json='{}', material='', hours_needed=0.0)
    r = P.assess(M, 'project:p3', write='no')
    check('a need nothing meets (no machine, no recruit, no option): not viable, and the gap is named',
          r['verdict'] == 'not-viable' and any('no ToolAcquisitionOption' in g for g in r['gaps']))
    M.objectTables['ToolAcquisitionOption']['big'] = _opt('voron-0.2-fdm', 'assembled-open', 'too small', 100,
                                                          proc='fdm-print', specs={'build_x': 100})
    M.objectTables['MakerProjectNeed']['project:p3|big'] = dict(
        name='project:p3|big', project_ref='project:p3', kind='tool', capability_ref='', process='fdm-print',
        min_envelope_json='{"build_x": 300}', material='', hours_needed=0.0)
    n = next(x for x in P.assess(M, 'project:p3', write='no')['needs'] if x['need'] == 'project:p3|big')
    check('an offer of an open tool whose envelope (Voron 0.2, 120 mm) is too small for the need is not offered', not any(
        x.get('product') == 'too small' for x in n['routes']))


def routing(M):
    print('routing targets and forms')
    M.objectTables['RoutingOperation'] = {
        'op1': dict(name='op1', routing_ref='rt', sequence=1, kind='shape',
                    tool_use_json='{"tool_refs": ["voron-0.2-fdm"]}'),
        'op2': dict(name='op2', routing_ref='rt', sequence=2, kind='join', tool_use_json='{"tool_refs": ["fx-mill"]}')}
    M.objectTables['MakerProject']['project:p4'] = dict(name='project:p4', title='p4', owner_ref='dustin',
                                                        target_kind='routing', target_ref='rt')
    r = P.assess(M, 'project:p4', write='no')
    check('a routing target: one tool need per tool of each step', [n['capability'] for n in r['needs']] ==
          ['voron-0.2-fdm', 'fx-mill'] and all(n['need'].startswith('project:p4|op') for n in r['needs']))
    check('a project with no needs and no target: unknown, saying so', P.assess(
        SimpleNamespace(objectTables=dict(M.objectTables, MakerProjectNeed={'x': {}},
                                          MakerProject={'project:e': dict(name='project:e', owner_ref='dustin')})),
        'project:e', write='no')['verdict'] == 'unknown')
    check('forms refuse bad input before writing', not P.create(M, title='', owner='dustin')['ok'] and not P.create(
        M, title='x', owner='nobody')['ok'] and not P.add_need(M, project='project:p3', kind='tool')['ok'] and not
          P.add_member(M, project='project:p3', profile='nobody')['ok'])
    o = P.options(M, reference='voron-0.2-fdm')
    check('options by route', o['by_route']['kit-open'] == ['fixture kit'] and
          o['by_route']['commercial-closed-superset'] == ['fixture closed printer'])


def cited():
    """the cited options (research 2026-12-12) on a project nobody can do yet"""
    print('the cited options')
    M = _manager(options=S.SEED_OPTIONS)
    M.objectTables['ManufacturingCapability'].update({r['name']: dict(r) for r in S.SEED_OPEN_TOOLS})
    M.objectTables['ManufacturingLimit'].update({r['name']: dict(r) for r in S.SEED_OPEN_TOOL_LIMITS})
    M.objectTables['WorksiteMachine'] = {'none': dict(name='none', worksite_ref='', machine_ref='')}  # no machines
    M.objectTables['MakerProject']['project:c'] = dict(name='project:c', title='c', owner_ref='dustin',
                                                       currency='USD', budget=500.0, budget_stated=True)
    M.objectTables['MakerProjectNeed'] = {'project:c|v0': dict(
        name='project:c|v0', project_ref='project:c', kind='tool', capability_ref='voron-0.2-fdm', process='',
        min_envelope_json='{}', material='', hours_needed=0.0)}
    r = P.assess(M, 'project:c', write='no')
    n = r['needs'][0]
    check('no machine anywhere: the cheapest USD kit of the open tool is chosen (Formbot 0.2, USD 349)',
          n['chosen']['route'] == 'kit-open' and n['chosen']['product'].startswith('Formbot') and
          r['cost']['within_budget'] is True, '%s %s' % (n['chosen']['product'], n['chosen'].get('price')))
    routes = {x['route'] for x in n['routes']}
    check('all four acquisition routes are offered', set(ACQUISITION_ROUTES) <= routes, str(sorted(routes)))
    assembled = [x for x in n['routes'] if x['route'] == 'assembled-open']
    check('assembled options priced in CNY / INR are listed but never summed into USD', {x['currency'] for x in
                                                                                       assembled} >= {'CNY', 'INR'})
    closed = [x['product'] for x in n['routes'] if x['route'] == 'commercial-closed-superset']
    com = [x for x in n['routes'] if x['route'] in ('commercial-open-flashable', 'commercial-closed-superset')]
    check('commercial products appear only by their checklist (D-prj-6): no specs or comparison carried',
          com and all(x['meets'] in ('yes', 'unclear') and 'vs_reference' not in x for x in com) and not any(
              'A1 mini' in x['product'] for x in com), str([(x['product'], x['meets']) for x in com][:4]))
    M.objectTables['MakerProjectNeed']['project:c|v0']['capability_ref'] = 'voron-2.4-350-fdm'
    n = P.assess(M, 'project:c', write='no')['needs'][0]
    check('a Voron 2.4 350 need drops machines under 350 mm (CORE One L, Rat Rig, Bambu)', not any(
        k in x.get('product', '') for x in n['routes'] for k in ('CORE One L', 'Rat Rig', 'Bambu')))
    by = {x.get('product', ''): x for x in n['routes']}
    sv = next((x for k, x in by.items() if k.startswith('Sovol SV08')), None)
    tri = next((x for k, x in by.items() if 'Trident' in k), None)
    check('open tools are first class: the SV08 (GPL-3.0 design) is an assembled open tool that fits the 2.4 350 need '
          'by its own limits; the Trident (no Z height read) is offered as unknown',
          sv and sv['route'] == 'assembled-open' and sv['status'] == 'steps' and tri and tri['status'] == 'unknown',
          '%s / %s' % (sv and sv['match'], tri and tri['match']))
    v24 = [x for x in n['routes'] if x.get('tool') == 'voron-2.4-350-fdm']
    check('offers of the Voron 2.4 350 say it is simulated (it has a digital twin); the Trident is not yet',
          v24 and all(x['simulated'] for x in v24) and tri and tri['simulated'] is False)
    M.objectTables['MakerProjectNeed']['project:c|v0'].update(capability_ref='milo-v2.0-cnc')
    n = P.assess(M, 'project:c', write='no')['needs'][0]
    names = [x.get('product', '') for x in n['routes']]
    check('Milo V2.0 is its own reference: its kit is chosen; the V1.5 kit (60 mm Z) is not offered',
          n['chosen'].get('product', '').startswith('LDO Milo V2.0') and not any('V1.5' in k for k in names),
          n['chosen'].get('product'))
    M.objectTables['MakerProjectNeed']['project:c|v0'].update(capability_ref='milo-v1.5-cnc')
    n = P.assess(M, 'project:c', write='no')['needs'][0]
    names = [x.get('product', '') for x in n['routes']]
    check('a Milo V1.5 need: the V1.5 kit is chosen and the V2.0 kit (bigger) is offered too',
          n['chosen'].get('product', '').startswith('LDO Milo V1.5') and any('V2.0' in k for k in names))
    M.objectTables['MakerProjectNeed']['project:c|v0'].update(
        capability_ref='binderless-hot-press-200', process='', min_envelope_json='{}')
    n = P.assess(M, 'project:c', write='no')['needs'][0]
    names = [x.get('product', '') for x in n['routes']]
    check('our 200 mm / 5 MPa press as the reference: the open sheet presses under 5 MPa are dropped by its '
          'envelope; the commercial press ticked "yes" (MSE 30 t) is chosen', n['chosen']['product'].startswith('MSE')
          and not any(k in ' '.join(names) for k in ('Woods', 'Recreus')), n['chosen'].get('product'))


if __name__ == '__main__':
    seeds()
    M = example()
    others(M)
    routing(M)
    cited()
    print('\n%d/%d checks passed' % (sum(RESULTS), len(RESULTS)))
    sys.exit(0 if all(RESULTS) else 1)
