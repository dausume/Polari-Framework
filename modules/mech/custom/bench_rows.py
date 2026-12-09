"""
@module mech.custom.bench_rows

The Assembly Bench store as object-tree rows: the same six functions as custom/bench_store (saved, used_by,
live_fixture_ids, load, restore_catalog, save) with the same results and the same revision rule, over
MechBenchDesign / MechBenchGeneratedPart rows in the object tree; Polari persists them (schedule_persist).
bench_store dispatches here when POLARI_BENCH_STORE=rows (custom/bench_store.backend). bench_rows_selftest runs one
operation script through both backends and requires identical answers.

  import_sqlite(manager)   one-way copy of the existing bench SQLite file into rows (idempotent; never overwrites a
                           row with a newer revision) - run it before switching an instance to rows
"""
import datetime
import json
import threading
from types import SimpleNamespace

from mech import mech_bench_basis as rows
from mech.custom.bench_store import RevisionConflict   # one exception class whichever backend answers

_LOCK = threading.RLock()   # the SQLite store's BEGIN IMMEDIATE: one save at a time, revision checked inside


def _tables(manager):
    if getattr(manager, 'objectTables', None) is None:
        manager.objectTables = {}
    return manager.objectTables


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _all(manager, cls):
    return list((_tables(manager).get(cls) or {}).values())


def _find(manager, cls, name):
    return next((r for r in _all(manager, cls) if _g(r, 'name') == name), None)


def _put(manager, cls, fields):
    """Create or update one row the Polari way: construct with manager= (registers in the object tree) or set its
    attributes (the tree's tracked setter). Persistence is Polari's own (_persist -> schedule_persist), never a
    direct DB call; nothing here deletes a row."""
    row = _find(manager, cls.__name__, fields['name'])
    if row is None:
        if isinstance(manager, SimpleNamespace):
            row = dict(fields)
            _tables(manager).setdefault(cls.__name__, {})[fields['name']] = row
        else:
            row = cls(manager=manager, **fields)
    else:
        for k, v in fields.items():
            if isinstance(row, dict):
                row[k] = v
            else:
                setattr(row, k, v)
    return row


def _persist(manager, reason):
    """ONE trailing persist per operation through Polari's debounce. Never raises (a stub manager cannot persist)."""
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason=reason)
    except Exception:                                      # noqa: BLE001
        pass


def _designs(manager):
    return [d for d in _all(manager, 'MechBenchDesign') if (_g(d, 'revision') or 0) > 0]


# ---- the six bench_store functions ------------------------------------------------------------------------------

def saved(manager):
    out = [dict(id=_g(r, 'name'), name=_g(r, 'display_name'), revision=_g(r, 'revision'))
           for r in _all(manager, 'MechBenchDesign') if (_g(r, 'revision') or 0) > 0]
    return sorted(out, key=lambda d: (d['name'], d['id']))


def used_by(manager, part):
    """The reverse "used by" index, read from the saved designs themselves (bench_store kept a separate uses table;
    here the design rows ARE the index, so a re-save can never leave a stale use behind)."""
    result = []
    for d in sorted(_designs(manager), key=lambda d: (_g(d, 'display_name') or '', _g(d, 'name'))):
        design = json.loads(_g(d, 'body_json'))
        parts = {p['id']: p['part'] for p in design['parts']}
        hits = sorted(p['id'] for p in design['parts'] if p['part'] == part)
        if not hits:
            continue
        joins = {p: [] for p in parts}
        for step in design['steps']:
            for first, second in (('a', 'b'), ('b', 'a')):
                joins[step[first]].append(dict(step=step['id'], method=step['method'], mate=parts[step[second]],
                                               mate_occurrence=step[second]))
        result += [dict(id=_g(d, 'name'), name=_g(d, 'display_name'), occurrence=o, joins=joins[o]) for o in hits]
    return result


def live_fixture_ids(manager):
    import fnmatch
    return sorted({p['part'] for d in _designs(manager) for p in json.loads(_g(d, 'body_json'))['parts']
                   if fnmatch.fnmatchcase(p['part'] or '', 'printed-*~*')})


def load(manager, key):
    d = _find(manager, 'MechBenchDesign', key)
    if d is None or int(_g(d, 'revision') or 0) <= 0:     # cpc-2: a revision read back as text ('1') still compares
        raise KeyError(key)
    return dict(design=json.loads(_g(d, 'body_json')), objects=json.loads(_g(d, 'objects_json')),
                revision=_g(d, 'revision'))


def restore_catalog(manager, catalog):
    for g in _all(manager, 'MechBenchGeneratedPart'):
        table = catalog.parts if _g(g, 'kind') == 'MechPartVariant' else catalog.features
        table.setdefault(_g(g, 'part_name'), json.loads(_g(g, 'definition_json')))


def save(manager, design, objects, revision, definitions=()):
    if type(revision) is not int or revision < 0:
        raise ValueError('Expected non-negative revision.')
    key = design['id']
    with _LOCK:
        current = _find(manager, 'MechBenchDesign', key)
        if ((_g(current, 'revision') or 0) if current is not None else 0) != revision:
            raise RevisionConflict('A newer revision exists. Reopen it before saving.')
        new = revision + 1
        _put(manager, rows.MechBenchDesign, dict(
            name=key, display_name=design['name'], revision=new, body_json=json.dumps(design),
            objects_json=json.dumps(objects), saved_at=datetime.datetime.now(datetime.timezone.utc).isoformat()))
        for kind, row in definitions:
            name = '%s:%s' % (kind, row['name'])
            if _find(manager, 'MechBenchGeneratedPart', name) is None:         # INSERT OR IGNORE
                _put(manager, rows.MechBenchGeneratedPart, dict(
                    name=name, kind=kind, part_name=row['name'], definition_json=json.dumps(row)))
    _persist(manager, 'mech bench save')
    return new


# ---- migration ---------------------------------------------------------------------------------------------------

def import_sqlite(manager, **_):
    """AnalysisCall entry point (mech-bench-import-sqlite): copy the bench SQLite file into rows. A design already in
    rows at the same or a newer revision is left alone. -> {ok, designs, imported, skipped, generated}."""
    from mech.custom import bench_store as sql
    imported, skipped = [], []
    with _LOCK:
        for meta in sql._sqlite_saved():
            current = _find(manager, 'MechBenchDesign', meta['id'])
            if current is not None and (_g(current, 'revision') or 0) >= meta['revision']:
                skipped.append(meta['id'])
                continue
            snap = sql._sqlite_load(meta['id'])
            _put(manager, rows.MechBenchDesign, dict(
                name=meta['id'], display_name=meta['name'], revision=snap['revision'],
                body_json=json.dumps(snap['design']), objects_json=json.dumps(snap['objects']),
                saved_at='imported from bench sqlite'))
            imported.append(meta['id'])
        generated = 0
        for kind, name, definition in sql._sqlite_generated():
            key = '%s:%s' % (kind, name)
            if _find(manager, 'MechBenchGeneratedPart', key) is None:
                _put(manager, rows.MechBenchGeneratedPart, dict(name=key, kind=kind, part_name=name,
                                                                definition_json=definition))
                generated += 1
    _persist(manager, 'mech-bench-import-sqlite')
    return {'ok': True, 'designs': len(imported) + len(skipped), 'imported': imported, 'skipped': skipped,
            'generated': generated}
