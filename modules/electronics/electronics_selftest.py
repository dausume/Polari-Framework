"""electronics_selftest — ea-1 (ELECTRONICS_APP_PLAN.md §1): the Electronics bench is ONE app, as data. The manifest
conforms; it names the thirteen modules of the bench and every one of them (and all they require in turn) is a module
this checkout has, with a manifest that holds; its six engine workers each resolve to the catalog tile that provides
them; the `electronics` row of the Polari apps names the same modules, and every page it opens is a page one of those
modules really seeds; the catalog shows the row as an app (launcher) with the instance that still has to carry it;
module health owes the thirteen modules (the app is online only where the instance carries them all).

Nothing here asks an engine, an instance or the isle: it reads manifests, the registry and seed tables.

    PYTHONPATH=.:modules python3 -m electronics.electronics_selftest      # from polari-framework/
"""
import importlib
import json
import re

passed = total = 0

MODULES = ('board', 'cmod', 'instruments', 'hwnocode', 'electrodevice', 'hwdigital', 'grpcbridge', 'pcb',
           'firmwarefaults', 'scoring', 'hwmap', 'mathproofs', 'uno_core_demo')
#: engine name -> (catalog tile, placement): the six workers of the bench (plan §1)
WORKERS = {'board': ('board-engines', 'any-member'), 'scope': ('scope-engines', 'any-member'),
           'formal': ('formal-engines', 'any-member'), 'esp': ('esp-engines', 'any-member'),
           'pcb': ('pcb-engines', 'any-member'), 'bridge': ('bridge-engines', 'with-usb-boards')}


def check(label, cond, extra=''):
    global passed, total
    total += 1
    passed += bool(cond)
    print('  [%s] %s %s' % ('\033[0;32mPASS\033[0m' if cond else '\033[0;31mFAIL\033[0m', label, extra if not cond else ''))


def closure(names, registry):
    """Every module reached from `names` through the registry's `requires`, and the names the registry does not have."""
    seen, unknown, todo = [], [], list(names)
    while todo:
        m = todo.pop(0)
        if m in seen or m in unknown:
            continue
        if m not in registry:
            unknown.append(m)
            continue
        seen.append(m)
        todo += registry[m].get('requires', [])
    return seen, unknown


def pages_by_route(modules):
    """{pageRoute: module} over the page displays the manifests of these modules name (their own seed tables)."""
    from moduleService.manifests import load
    out = {}
    for m in modules:
        for ref in (load(m) or {}).get('pages', []):
            mod, _, symbol = ref.partition(':')
            for row in getattr(importlib.import_module(mod), symbol):
                if row.get('isPage') and row.get('pageRoute'):
                    out[row['pageRoute']] = m
    return out


def app_row():
    from polariapps.apps_seed import SEED_POLARI_APPS
    return next((a for a in SEED_POLARI_APPS if a['name'] == 'electronics'), None)


def the_manifest():
    from moduleService.manifests import load, conform
    m = load('electronics') or {}
    app = m.get('app', {})
    check('polari-app.json loads', bool(m))
    check('it is a Polari app for the member tier, titled Electronics bench, in the hardware category',
          (app.get('kind'), app.get('agentTier'), app.get('category'), m.get('title')) == ('polari-app', 'member', 'hardware', 'Electronics bench'),
          (app.get('kind'), app.get('agentTier'), app.get('category'), m.get('title')))
    check('it adds no object, no door and no page of its own: the app is the manifest',
          (m.get('classes'), m.get('imports'), m.get('endpoints'), m.get('seedPairs'), m.get('pages')) == ([], [], None, None, []))
    r = conform('electronics')
    check('pol modules conform electronics is clean', r['ok'], r['findings'])
    return m


def the_modules(m):
    from moduleService.manifests import load, validate
    from moduleService.module_registry import load_registry
    registry = load_registry()['modules']
    named = m.get('requires', {}).get('modules', [])
    check('requires.modules names the thirteen modules of the bench, the light test among them', sorted(named) == sorted(MODULES),
          sorted(set(named) ^ set(MODULES)))
    check('the registry asks the same thirteen of it', sorted(registry.get('electronics', {}).get('requires', [])) == sorted(MODULES))
    seen, unknown = closure(named, registry)
    check('every module they require in turn is one the registry has', not unknown, unknown)
    check('none of them requires the app back', 'electronics' not in seen)
    absent = [x for x in seen if not registry[x].get('downloaded')]
    check('all %d modules of the closure are in this checkout' % len(seen), not absent, absent)
    broken = {x: validate(load(x) or {}) for x in seen}
    check('each has a manifest that holds', not any(broken.values()), {k: v[:2] for k, v in broken.items() if v})
    extra = sorted(set(seen) - set(MODULES))
    check('what the thirteen pull in beside themselves is the hardware map\'s own needs (hardwareapps, islemesh)',
          extra == ['hardwareapps', 'islemesh'], extra)
    return seen


def the_health(m):
    """What an instance's module health owes for this app, and that the boot lists it although it has nothing to load."""
    import os
    from moduleService.module_registrar import expected_from_manifest
    from polariApiServer.lazy_boot import apps_as_data_enabled
    exp = expected_from_manifest('electronics', m, '.')
    check('module health owes the thirteen modules of the app, and no class, door or seed',
          sorted((exp.get('modules') or {}).get('names', [])) == sorted(MODULES) and exp['classes'] == {'names': []}
          and not {'endpoints', 'routes', 'seeds', 'pages'} & set(exp), sorted(exp))
    before = os.environ.get('POLARI_MODULES')
    try:
        os.environ['POLARI_MODULES'] = 'electronics,board'
        named = 'electronics' in apps_as_data_enabled()
        os.environ['POLARI_MODULES'] = 'board'
        left_out = 'electronics' not in apps_as_data_enabled()
        os.environ.pop('POLARI_MODULES')
        by_default = 'electronics' in apps_as_data_enabled()
    finally:
        if before is None:
            os.environ.pop('POLARI_MODULES', None)
        else:
            os.environ['POLARI_MODULES'] = before
    check('the boot lists it where the instance names it (or names nothing), and not where the instance leaves it out',
          named and left_out and by_default, (named, left_out, by_default))


def the_engines(m):
    from islemesh.islemesh_catalog import SEED_CATALOG, resolve_worker_engines
    from moduleService.manifests import worker_engines
    engines = m.get('requires', {}).get('engines', [])
    check('requires.engines are the six workers and nothing else', {e.get('name'): e.get('kind') for e in engines} == dict.fromkeys(WORKERS, 'worker'),
          [(e.get('name'), e.get('kind')) for e in engines])
    check('each names its catalog tile and where it may run; the bridge runs where the USB boards are',
          {e.get('name'): (e.get('tile'), e.get('placement')) for e in engines} == WORKERS)
    provided = {e['name']: e.get('provides_engine') for e in SEED_CATALOG if e.get('provides_engine')}
    check('each tile is in the catalog and provides the engine of that name',
          all(provided.get(tile) == name for name, (tile, _place) in WORKERS.items()), provided)
    resolved = {r['name']: r for r in resolve_worker_engines(worker_engines(m))}
    check('the catalog resolves all six, each to its own verified address',
          len(resolved) == 6 and all(r['ok'] and r['url'] == 'https://%s.isle' % WORKERS[n][0] for n, r in resolved.items()),
          {n: r.get('refusal') or r.get('url') for n, r in resolved.items()})
    check('a tile without a published release names no deploy step and says why',
          all(r['deploy'] or 'has not been published' in r.get('deploy_note', '') for r in resolved.values()))


def the_app_row(m):
    row = app_row()
    check('the Polari apps carry an `electronics` row: its name equals the module\'s', row is not None)
    if row is None:
        return
    modules = json.loads(row['modules_json'])
    check('the row lists this module and the thirteen it requires', sorted(modules) == sorted(('electronics',) + MODULES),
          sorted(set(modules) ^ set(('electronics',) + MODULES)))
    check('its title is the manifest\'s', row['title'] == m.get('title'), row['title'])
    nav = json.loads(row['nav_json'])
    items = [it for g in nav for it in g['items']]
    routes = json.loads(row['pages_json']) + [it.get('route', '') for it in items]
    check('every entry of its menu is a page with a route', items and all(it.get('kind') == 'page' and it.get('route') for it in items))
    outside = sorted({r for r in routes if not r.startswith('/display/')})
    check('every route is a page display (nothing drawn by hand)', not outside, outside)
    have = pages_by_route(MODULES)

    def page(route):
        return re.split(r'[?#]', route[len('/display/'):])[0]
    missing = sorted({r for r in routes if r.startswith('/display/') and page(r) not in have})
    check('every page it opens is one a module of the bench seeds', not missing, missing)
    wrong = sorted({(it['route'], it.get('requires_module'), have.get(page(it['route']))) for it in items
                    if it['route'].startswith('/display/') and page(it['route']) in have and it.get('requires_module') != have[page(it['route'])]})
    check('every entry names the module that seeds its page', not wrong, wrong[:4])
    used = {have[page(r)] for r in routes if r.startswith('/display/') and page(r) in have}
    silent = sorted(x for x in MODULES if pages_by_route((x,)) and x not in used)
    check('every module of the bench that has a page is reachable from the menu', not silent, silent)
    return modules


def the_catalog(modules):
    from islemesh.islemesh_catalog import polari_app_options, option_install_plan, resolve_app_placement
    row = app_row()
    if row is None or not modules:
        check('the catalog shows the app', False, 'no electronics row')
        return
    options = polari_app_options([type('Row', (), row)()], [], set())
    check('the catalog shows it as an app that can be installed, with its module set',
          len(options) == 1 and options[0]['name'] == 'electronics' and options[0]['category'] == 'polari-app'
          and sorted(options[0]['modules']) == sorted(modules))
    check('installing it is one command: the launcher', option_install_plan(options[0])['steps'] == ['pol apps shell electronics'])
    core = [{'name': 'polari', 'device': 'isle-core', 'modules': ['islemesh', 'polariapps']}]
    place = resolve_app_placement('electronics', modules, core)
    check('on an isle whose instance carries none of the bench, every module is named as missing, each with the verb that adds it',
          not place['complete'] and sorted(place['missing']) == sorted(modules)
          and all(s['cmd'].startswith('isle polari module add ') for s in place['plan']), place['missing'])
    place = resolve_app_placement('electronics', modules, [])
    check('on an isle with no instance at all, the plan is one new instance that carries the whole set',
          len(place['plan']) == 1 and place['plan'][0]['cmd'] == 'isle polari instance deploy --modules ' + ','.join(modules), place['plan'])
    both = core + [{'name': 'polari-pol', 'device': 'pol-core', 'modules': list(modules)}]
    place = resolve_app_placement('electronics', modules, both)
    check('once one instance carries the module set, the placement is complete and nothing is planned',
          place['complete'] and not place['plan'])


if __name__ == '__main__':
    print('== electronics: the app as data (ea-1) ==')
    manifest = the_manifest()
    the_modules(manifest)
    the_health(manifest)
    the_engines(manifest)
    listed = the_app_row(manifest)
    the_catalog(listed)
    print('\n%d/%d passed' % (passed, total))
    raise SystemExit(0 if passed == total else 1)
