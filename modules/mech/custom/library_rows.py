"""
@module mech.custom.library_rows

The parts library on the object tree. AnalysisCall entry points (`fn(manager, **params) -> dict`, seeded in
mech_library_seed, run through /executeSolutionStepped) replacing the read-only library doors, which stay until
Dustin rules:

  door                                                           analysis                solution
  GET /api/mech/part-categories                                  mech-library-refresh    mech-run-library-refresh
  GET /api/mech/implementations                                    (both sources -> rows; pages read them by CRUDE)
  GET /api/mech/part-categories/{category}/definitions/{id}      mech-library-definition mech-run-library-definition
  GET /api/mech/implementations/{group}/assets/{implementation}  mech-library-asset      mech-run-library-asset

The packages are read and validated by exactly the code the doors used (mechanical_categories.categories,
implementation_groups.load_library) from the same administrator settings (POLARI_MECHANICAL_LIBRARY_DIR,
POLARI_PART_IMPLEMENTATIONS_DIR); no request names a path. Rows are created with manager= or updated through their
attributes and persisted by Polari (schedule_persist); nothing is deleted - a row the latest refresh did not list is
set listed='no'. A source that fails validation lists nothing (fail closed, as the doors answered 503).
Downloads re-validate the whole package (and the pinned hash) at download time, as the doors did.

  categories_view(manager) / implementations_view(manager)   the doors' payloads rebuilt from rows (the parity
                                                              selftest requires them equal to the doors' answers)
"""
# a pure read: runs without the single-writer lease (Dustin 2026-12-10, polariNoCode.analysis_calls)
from polariNoCode.analysis_calls import read_only
import base64
import datetime
import json
import os
from pathlib import Path
from types import SimpleNamespace

from mech import mech_library_basis as rows

CATEGORY_ERROR = 'Mechanical source catalog unavailable or failed validation.'
LIBRARY_ERROR = 'Implementation library is unavailable or failed integrity validation.'
_CLASSES = ('MechLibraryCategory', 'MechLibrarySourcePart', 'MechLibraryDefinition')
_IMPL_CLASSES = ('MechImplementationGroup', 'MechImplementation')


def _tables(manager):
    if getattr(manager, 'objectTables', None) is None:
        manager.objectTables = {}
    return manager.objectTables


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _all(manager, cls):
    return list((_tables(manager).get(cls) or {}).values())


def _put(manager, cls, fields):
    """Create (manager=) or update (attributes) one row; Polari persists it. Never deletes."""
    row = next((r for r in _all(manager, cls.__name__) if _g(r, 'name') == fields['name']), None)
    if row is None:
        if isinstance(manager, SimpleNamespace):                     # selftest stub tree
            row = dict(fields)
            _tables(manager).setdefault(cls.__name__, {})[fields['name']] = row
        else:
            row = cls(manager=manager, **fields)
        return row
    for k, v in fields.items():
        if isinstance(row, dict):
            row[k] = v
        elif getattr(row, k, None) != v:
            setattr(row, k, v)
    return row


def _unlist(manager, classes, keep):
    for cls in classes:
        for r in _all(manager, cls):
            if _g(r, 'name') not in keep and (_g(r, 'listed') != 'no' or _g(r, 'listed_under')):
                for k, v in (('listed', 'no'), ('listed_under', '')):
                    if isinstance(r, dict):
                        r[k] = v
                    elif hasattr(r, k):
                        setattr(r, k, v)


def _persist(manager, reason):
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason=reason)
    except Exception:                                      # noqa: BLE001 - a stub manager cannot persist
        pass


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _listed(manager, cls):
    return sorted((r for r in _all(manager, cls) if _g(r, 'listed') == 'yes'), key=lambda r: _g(r, 'position') or 0)


def _source(manager, name):
    return next((r for r in _all(manager, 'MechLibrarySource') if _g(r, 'name') == name), None)


# ---- refresh -----------------------------------------------------------------------------------------------------

def _refresh_categories(manager):
    from mech.custom.mechanical_categories import categories
    root = os.environ.get('POLARI_MECHANICAL_LIBRARY_DIR') or None
    try:
        view = categories(root)
    except (ValueError, TypeError, KeyError, AttributeError, OSError):
        _unlist(manager, _CLASSES, set())
        _put(manager, rows.MechLibrarySource, dict(name='categories', configured=bool(root), ok=False,
                                                    error=CATEGORY_ERROR, scope_note='', row_count=0,
                                                    refreshed_at=_now()))
        return {'ok': False, 'error': CATEGORY_ERROR}
    keep = set()
    for c in view['categories']:
        keep.add(c['id'])
        _put(manager, rows.MechLibraryCategory, dict(
            name=c['id'], title=c['title'], priority=c['priority'], description=c['description'], listed='yes',
            part_count=c['part_count'], source_definition_count=c['source_definition_count'],
            definition_status=c['definition_status'], in_scope_json=json.dumps(c['in_scope']),
            excluded_json=json.dumps(c['excluded']), generator_ids_json=json.dumps(c['generator_ids']),
            next_work_json=json.dumps(c['next_work'])))
        for i, p in enumerate(c['parts']):
            keep.add(p['id'])
            _put(manager, rows.MechLibrarySourcePart, dict(
                name=p['id'], category_ref=c['id'], position=i, listed='yes', listed_under=c['id'], label=p['name'],
                source_pd=p['source_pd'], occurrence_count=p['occurrence_count'], status=p['status'],
                definition_ref=p.get('definition_ref', ''), definition_refs_json=json.dumps(p['definition_refs']),
                source_refs_json=json.dumps(p['source_refs']), limits_json=json.dumps(p['limits'])))
        for i, d in enumerate(c['math_definitions']):
            keep.add(d['id'])
            _put(manager, rows.MechLibraryDefinition, dict(
                name=d['id'], category_ref=c['id'], position=i, listed='yes', listed_under=c['id'], label=d['name'], status=d['status'],
                coverage=d['coverage'], limits_json=json.dumps(d['limits'])))
    _unlist(manager, _CLASSES, keep)
    _put(manager, rows.MechLibrarySource, dict(name='categories', configured=view['configured'], ok=True, error='',
                                                scope_note=view.get('scope', ''), row_count=len(keep),
                                                refreshed_at=_now()))
    return {'ok': True, 'configured': view['configured'], 'categories': len(view['categories']),
            'parts': sum(len(c['parts']) for c in view['categories']),
            'definitions': sum(len(c['math_definitions']) for c in view['categories'])}


def _refresh_implementations(manager):
    from mech.custom.implementation_groups import load_library
    configured = os.environ.get('POLARI_PART_IMPLEMENTATIONS_DIR', '')
    try:
        library = load_library(Path(configured).resolve()) if configured else dict(ok=True, configured=False, groups=[])
    except (ValueError, OSError, KeyError, TypeError):
        _unlist(manager, _IMPL_CLASSES, set())
        _put(manager, rows.MechLibrarySource, dict(name='implementations', configured=bool(configured), ok=False,
                                                    error=LIBRARY_ERROR, scope_note='', row_count=0,
                                                    refreshed_at=_now()))
        return {'ok': False, 'error': LIBRARY_ERROR}
    keep = set()
    rank = ('not-established', 'recorded-solid-reproduction', 'recorded-reproduction')
    for gi, g in enumerate(library['groups']):
        keep.add(g['id'])
        statuses = [r['status'] for r in g.get('reproductions', [])]
        _put(manager, rows.MechImplementationGroup, dict(
            name=g['id'], position=gi, listed='yes', label=g['name'], family_ref=g.get('family_ref', ''),
            variant_ref=g.get('variant_ref', ''), component_ref=g.get('component_ref', ''),
            catalog_scope=g.get('catalog_scope', ''), implementation_count=len(g['implementations']),
            reproduction_status=min(statuses, key=rank.index) if statuses else 'none', body_json=json.dumps(g)))
        for ni, n in enumerate(g['implementations']):
            key = '%s:%s' % (g['id'], n['id'])
            keep.add(key)
            _put(manager, rows.MechImplementation, dict(
                name=key, group_ref=g['id'], position=ni, listed='yes', listed_under=g['id'], implementation_id=n['id'], label=n['label'],
                kind=n['kind'], units=n['units'], coverage=n['coverage'], revision=n.get('revision', ''),
                asset_format=(n.get('asset') or {}).get('format', ''),
                asset_sha256=(n.get('asset') or {}).get('sha256', '')))
    _unlist(manager, _IMPL_CLASSES, keep)
    _put(manager, rows.MechLibrarySource, dict(name='implementations', configured=library['configured'], ok=True,
                                                error='', scope_note='', row_count=len(keep), refreshed_at=_now()))
    return {'ok': True, 'configured': library['configured'], 'groups': len(library['groups']),
            'implementations': sum(len(g['implementations']) for g in library['groups'])}


def refresh_library(manager, **_):
    """mech-library-refresh: read both pinned packages and list them as rows. -> {ok, categories, implementations}
    (ok is False when either source failed validation; that source then lists nothing)."""
    out = {'categories': _refresh_categories(manager), 'implementations': _refresh_implementations(manager)}
    _persist(manager, 'mech-library-refresh')
    return {'ok': out['categories']['ok'] and out['implementations']['ok'], **out}


# ---- downloads ---------------------------------------------------------------------------------------------------

@read_only
def library_definition(manager, category='', definition='', **_):
    """mech-library-definition: one pinned math definition as JSON text (whole package re-validated first)."""
    from mech.custom.mechanical_categories import definition_asset
    try:
        root = os.environ.get('POLARI_MECHANICAL_LIBRARY_DIR')
        if not root:
            raise KeyError('No mechanical definition package configured')
        path = definition_asset(root, category, definition)
        return {'ok': True, 'filename': definition + '.json', 'content_type': 'application/json',
                'text': path.read_bytes().decode('utf-8')}
    except KeyError:
        return {'ok': False, 'status': 404, 'error': 'Mechanical definition not found.'}
    except (ValueError, TypeError, AttributeError, OSError, UnicodeDecodeError):
        return {'ok': False, 'status': 503, 'error': 'Mechanical definition failed validation.'}


@read_only
def library_asset(manager, group='', implementation='', **_):
    """mech-library-asset: one pinned native CAD asset (FreeCAD or STEP), base64, hash re-checked at download."""
    from mech.custom.implementation_groups import _id, load_library
    from mech.custom.chassis.representation_bindings import _file
    try:
        _id(group)
        _id(implementation)
        configured = os.environ.get('POLARI_PART_IMPLEMENTATIONS_DIR', '')
        root = Path(configured).resolve() if configured else None
        library = load_library(root) if root else dict(groups=[])
        g = next((x for x in library['groups'] if x['id'] == group), None)
        node = next((n for n in g['implementations'] if n['id'] == implementation), None) if g else None
        if not root or not node or 'asset' not in node:
            return {'ok': False, 'status': 404, 'error': 'Native implementation asset not found.'}
        data = _file(root, node['asset']).read_bytes()
        ext = '.step' if node['asset']['format'] == 'STEP' else '.FCStd'
        return {'ok': True, 'filename': group + '-' + implementation + ext,
                'content_type': 'application/octet-stream', 'sha256': node['asset']['sha256'],
                'data_base64': base64.b64encode(data).decode('ascii')}
    except (ValueError, OSError, KeyError, TypeError):
        return {'ok': False, 'status': 503, 'error': LIBRARY_ERROR}


# ---- the doors' payloads, rebuilt from rows (parity) -------------------------------------------------------------

def categories_view(manager):
    src = _source(manager, 'categories')
    if src is None or not _g(src, 'ok'):
        return None
    parts, defs = _listed(manager, 'MechLibrarySourcePart'), _listed(manager, 'MechLibraryDefinition')
    out = []
    for c in sorted(_listed(manager, 'MechLibraryCategory'), key=lambda c: _g(c, 'priority')):
        cid = _g(c, 'name')
        cp = []
        for p in (p for p in parts if _g(p, 'category_ref') == cid):
            row = dict(id=_g(p, 'name'), name=_g(p, 'label'), source_pd=_g(p, 'source_pd'),
                       occurrence_count=_g(p, 'occurrence_count'), status=_g(p, 'status'),
                       source_refs=json.loads(_g(p, 'source_refs_json')), limits=json.loads(_g(p, 'limits_json')),
                       definition_refs=json.loads(_g(p, 'definition_refs_json')))
            if _g(p, 'definition_ref'):
                row['definition_ref'] = _g(p, 'definition_ref')
            cp.append(row)
        md = [dict(id=_g(d, 'name'), name=_g(d, 'label'), status=_g(d, 'status'), coverage=_g(d, 'coverage'),
                   limits=json.loads(_g(d, 'limits_json')), definition_ref=_g(d, 'name'),
                   download_url='solution:mech-run-library-definition?category=' + cid + '&definition=' + _g(d, 'name'))
              for d in defs if _g(d, 'category_ref') == cid]
        out.append(dict(id=cid, title=_g(c, 'title'), priority=_g(c, 'priority'), description=_g(c, 'description'),
                        in_scope=json.loads(_g(c, 'in_scope_json')), excluded=json.loads(_g(c, 'excluded_json')),
                        generator_ids=json.loads(_g(c, 'generator_ids_json')),
                        next_work=json.loads(_g(c, 'next_work_json')), part_count=_g(c, 'part_count'),
                        source_definition_count=_g(c, 'source_definition_count'),
                        definition_status=_g(c, 'definition_status'), parts=cp, math_definitions=md))
    result = dict(ok=True, configured=bool(_g(src, 'configured')), categories=out)
    if _g(src, 'scope_note'):
        result['scope'] = _g(src, 'scope_note')
    return result


def implementations_view(manager):
    src = _source(manager, 'implementations')
    if src is None or not _g(src, 'ok'):
        return None
    groups = []
    for g in _listed(manager, 'MechImplementationGroup'):
        body = json.loads(_g(g, 'body_json'))
        for node in body['implementations']:
            if 'asset' in node:
                node['download_url'] = 'solution:mech-run-library-asset?group=' + body['id'] + '&implementation=' + node['id']
        groups.append(body)
    return dict(ok=True, configured=bool(_g(src, 'configured')), groups=groups)
