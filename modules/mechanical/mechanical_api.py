"""
@module mechanical.mechanical_api

SUPERSEDED (2026-11-26) by row results: custom/app_engine (mech-run-app-refresh, mech-run-design-check) writes
MechAppPiece / MechAppEngine / MechDesignSummary / MechDesignCheck / MechDesignStep / MechDesignFreedom rows that
/display/mechanical reads through generic CRUDE tables. Kept, unchanged in behaviour, until Dustin rules it may go;
mechanical_selftest proves the rows equal these doors' payloads.

The Mechanical assembly app's own doors: read-only rows for `/display/mechanical` over what `mech` already does.
Every door answers `{rows: [...]}` (the shape class-rows-table reads). No door writes: designs are created and saved on
the Assembly Bench (`/api/mech/assembly-bench/designs/{id}`, mech's door), and this app only reads them back.

  GET /api/mechanical/pieces                    the app's pieces: what each is for, where it opens, a live count
  GET /api/mechanical/engines                   requires.engines of this app, resolved (worker tile / host binary)
  GET /api/mechanical/designs                   every saved Bench design with its check summary
  GET /api/mechanical/design-checks?design=     one row per assembly question, naming the engine that answered it
  GET /api/mechanical/design-steps?design=      the planned join sequence (replay), never a physical completion
  GET /api/mechanical/design-dof?design=        per occurrence: rigid group, free axes, unintended freedom
The design is a QUERY parameter so the page's tables wait, without fetching, until a design is picked (an empty
`design=` is what class-rows-table holds back on).
"""
import json
import os
import shutil

from mech.custom import bench_store as store
from mech.custom.bench_catalog import Catalog
from mech.custom.bench_design import short_id

from .custom import design_checks

BASE = '/api/mechanical'
MANIFEST = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'polari-app.json')

#: The pieces live in mechanical_seed (the MechAppPiece seed rows); this door re-uses the same tuple so the door
#: and the rows can never disagree while both exist.
from .mechanical_seed import PIECES  # noqa: E402


def manifest():
    with open(MANIFEST, encoding='utf-8') as fh:
        return json.load(fh)


def catalog(manager):
    """The Bench's catalog, built exactly as AssemblyBenchAPI builds it (live tables + restored fixtures)."""
    cat = Catalog(manager)
    store.restore_catalog(cat, manager=manager)
    for part in store.live_fixture_ids(manager=manager):
        cat.resolve(part)
    return cat


def _table_count(manager, cls):
    tables = getattr(manager, 'objectTables', {}) or {}
    return len(tables[cls]) if cls in tables else None


def counts(manager):
    designs = store.saved(manager=manager)
    try:
        from mech.custom.parametric_parts import family_schemas
        family_count = len(family_schemas())
    except Exception:                                        # noqa: BLE001 - a count is optional, never a refusal
        family_count = None
    return {'parts': len(catalog(manager).parts), 'designs': len(designs), 'families': family_count,
            'motion_cases': _table_count(manager, 'MechMotionCase'),
            'render_sessions': _table_count(manager, 'RenderSession')}


def piece_rows(manager):
    n = counts(manager)
    return [{'id': key, 'piece': title, 'what': what, 'count': n.get(count_key) if count_key else None, 'counts': count_key.replace('_', ' '),
             'route': route} for key, title, route, count_key, what in PIECES]


def engine_rows(manager, which=shutil.which):
    engines = (manifest().get('requires') or {}).get('engines') or []
    bindings = {getattr(r, 'name', ''): getattr(r, 'url', '')
                for r in ((getattr(manager, 'objectTables', {}) or {}).get('EngineProviderBinding') or {}).values()}
    from islemesh.islemesh_catalog import resolve_worker_engines
    workers = {w['name']: w for w in resolve_worker_engines([e for e in engines if e.get('kind') == 'worker'], bindings=bindings)}
    out = []
    for e in engines:
        if e.get('kind') == 'worker':
            w = workers[e['name']]
            if w['bound']:
                state = 'bound: ' + w['bound_url']
            elif w['ok']:
                state = 'not deployed on this isle (catalog tile %s%s)' % (w['tile'], ('; ' + w['deploy']) if w['deploy'] else '')
            else:
                state = 'refused: ' + w['refusal']
            out.append({'engine': e['name'], 'kind': 'worker', 'where': w['tile'], 'state': state, 'used_for': e.get('note', '')})
        else:
            # iwd-7b: the one lookup every program start uses (this device's NodeInstalledTool row, then the knob
            # POLARI_<TOOL>, then the PATH under each name the manifest gives), so this row and the code agree.
            from resources.custom.tool_lookup import program_for
            names = [e.get('probe') or e['name']] + [n for n in (e.get('probe_also') or []) if isinstance(n, str)]
            hit = program_for(e['name'], manager=manager, probes=names, which=which) if e['kind'] == 'system' else None
            path = hit['path'] if hit else (None if e['kind'] == 'system' else which(names[0]))
            out.append({'engine': e['name'], 'kind': e['kind'], 'where': path or '(not on this host)',
                        'state': 'found' if path else 'missing', 'used_for': e.get('note', '')})
    return out


def design_rows(manager):
    cat, out = catalog(manager), []
    for d in store.saved(manager=manager):
        snap = store.load(d['id'], manager=manager)
        try:
            out.append(design_checks.summary_row(d['id'], d['name'], d['revision'], design_checks.run(cat, snap['design'])))
        except ValueError as exc:   # a saved design the current catalog can no longer compile says so in its row
            out.append({'id': d['id'], 'name': d['name'], 'revision': d['revision'], 'dof_status': 'does not compile: %s' % exc})
    return out


def design_result(manager, key):
    return design_checks.run(catalog(manager), store.load(short_id(key), manager=manager)['design'])


class MechanicalAppAPI:
    def __init__(self, polServer):
        self.manager = polServer.manager
        app = polServer.falconServer
        for path, suffix in (('/pieces', 'pieces'), ('/engines', 'engines'), ('/designs', 'designs'),
                             ('/design-checks', 'checks'), ('/design-steps', 'steps'), ('/design-dof', 'dof')):
            app.add_route(BASE + path, self, suffix=suffix)

    def on_get_pieces(self, req, resp):
        resp.media = {'rows': piece_rows(self.manager)}

    def on_get_engines(self, req, resp):
        resp.media = {'rows': engine_rows(self.manager)}

    def on_get_designs(self, req, resp):
        resp.media = {'rows': design_rows(self.manager)}

    def _design(self, req, resp, rows_of):
        key = req.get_param('design') or ''
        if not key:
            resp.media = {'rows': []}
            return
        try:
            resp.media = {'rows': rows_of(design_result(self.manager, key))}
        except KeyError:
            resp.status, resp.media = '404 Not Found', {'error': 'No saved design %r.' % key, 'rows': []}
        except ValueError as exc:
            resp.status, resp.media = '400 Bad Request', {'error': str(exc), 'rows': []}

    def on_get_checks(self, req, resp):
        self._design(req, resp, design_checks.check_rows)

    def on_get_steps(self, req, resp):
        self._design(req, resp, design_checks.step_rows)

    def on_get_dof(self, req, resp):
        self._design(req, resp, design_checks.dof_rows)
