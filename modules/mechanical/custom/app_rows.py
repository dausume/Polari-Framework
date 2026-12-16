"""
@module mechanical.custom.app_rows

What the Mechanical app reports, computed from the Bench store: its pieces, engines, saved designs and one design's
check result. custom/app_engine writes these as MechApp* / MechDesign* rows that /display/mechanical reads through
generic CRUDE tables. Moved here 2026-12-09 from mechanical_api, whose read-only /api/mechanical/* doors were
retired (Dustin's go); the functions are unchanged.
"""
import json
import os
import shutil

from mech.custom import bench_store as store
from mech.custom.bench_catalog import Catalog
from mech.custom.bench_design import short_id

from mechanical.custom import design_checks

MANIFEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'polari-app.json')

#: The pieces live in mechanical_seed (the MechAppPiece seed rows).
from mechanical.mechanical_seed import PIECES  # noqa: E402


def manifest():
    with open(MANIFEST, encoding='utf-8') as fh:
        return json.load(fh)


def catalog(manager):
    """The Bench's catalog, built exactly as the Bench builds it (live tables + restored fixtures)."""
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
