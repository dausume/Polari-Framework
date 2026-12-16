"""
@module mechanical.custom.app_engine

The Mechanical assembly app's two AnalysisCall entry points (`fn(manager, **params) -> dict`). They run the SAME pure
functions the old read-only doors ran (custom/app_rows: piece_rows / engine_rows / design_rows, custom/design_checks)
and persist what they return as rows, so /display/mechanical reads plain CRUDE tables:

  mechanical-refresh-app      -> MechAppPiece (live counts), MechAppEngine (requires.engines resolved), and one
                                 MechDesignSummary per saved Bench design
  mechanical-check-design     -> for one design: its MechDesignSummary, MechDesignCheck, MechDesignStep and
                                 MechDesignFreedom rows (keyed by design@revision; nothing is deleted)

Field renames from the door payloads (kept 1:1 otherwise): `where` -> `location`, `group` -> `rigid_group`,
`route`/`id` stay as row fields `route`/`name`. Nothing here decides a check: design_checks and mech's engines do.
"""
import datetime
from types import SimpleNamespace

from mechanical import mechanical_app_basis as rows
from mechanical.custom import design_checks


def _now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _tables(manager):
    tables = getattr(manager, 'objectTables', None)
    if tables is None:
        tables = {}
        manager.objectTables = tables
    return tables


def _g(row, key, default=None):
    return row.get(key, default) if isinstance(row, dict) else getattr(row, key, default)


def _save(manager, cls, fields):
    """Create or update one row the Polari way: a new row is constructed with manager= (it registers itself in the
    object tree), an existing one is updated through its attributes (the tree's tracked setter). Persistence is
    Polari's: one schedule_persist per engine call (_persist), never a direct DB write. A SimpleNamespace stub
    manager (selftests) keeps plain dicts."""
    table = _tables(manager).setdefault(cls.__name__, {})
    row = next((r for r in table.values() if _g(r, 'name') == fields['name']), None)
    if row is None:
        if isinstance(manager, SimpleNamespace):
            row = dict(fields)
            table[fields['name']] = row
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
    """ONE trailing persist per engine call through Polari's debounce (ledger section 51). Never raises."""
    try:
        from polariApiServer.persist_debounce import schedule_persist
        schedule_persist(manager, reason=reason)
    except Exception:                                      # noqa: BLE001 - a stub manager cannot persist
        pass


def revision_key(design, revision):
    """The key every result row of one design revision carries (`check_key`): the page selects it, so a new
    revision's rows replace the old ones on screen while the old revision's rows stay as history. Nothing is deleted
    (Bench designs are never deleted either)."""
    return '%s@r%s' % (design, revision)


def _summary_fields(row, checked_at):
    return dict(name=row['id'], design_ref=row['id'], check_key=revision_key(row['id'], row.get('revision', -1)), display_name=row.get('name', ''),
                revision=row.get('revision', -1), occurrences=row.get('occurrences', -1), joins=row.get('joins', -1),
                ground=row.get('ground', '') or '', ground_basis=row.get('ground_basis', '') or '',
                planned_steps=row.get('planned_steps', '') or '',
                mobility=row['mobility'] if row.get('mobility') is not None else -1,
                dof_status=row.get('dof_status', ''), physically_verified=False, checked_at=checked_at)


def _catalog(manager):
    from mech.custom.bench_analyses import _catalog as bench_catalog
    return bench_catalog(manager)


def _design_summaries(manager):
    """Every saved Bench design (MechBenchDesign rows) with its check summary - design_rows of the old door, over
    the object tree instead of the store."""
    from mech.custom import bench_rows
    cat, out = _catalog(manager), []
    for d in bench_rows.saved(manager):
        try:
            out.append(design_checks.summary_row(d['id'], d['name'], d['revision'],
                                                 design_checks.run(cat, bench_rows.load(manager, d['id'])['design'])))
        except ValueError as exc:
            out.append({'id': d['id'], 'name': d['name'], 'revision': d['revision'],
                        'dof_status': 'does not compile: %s' % exc})
    return out


def refresh_app(manager, **_):
    """Pieces + engines + every design's summary, persisted. -> {ok, pieces, engines, designs}."""
    from mechanical.custom import app_rows as doors     # the very functions the retired doors ran
    at = _now()
    pieces = doors.piece_rows(manager)
    for i, p in enumerate(pieces):
        _save(manager, rows.MechAppPiece, dict(
            name=p['id'], title=p['piece'], what=p['what'], route=p['route'], count_key=p['counts'],
            count=p['count'] if p['count'] is not None else -1, position=i))
    engines = doors.engine_rows(manager)
    for e in engines:
        _save(manager, rows.MechAppEngine, dict(
            name=e['engine'], engine=e['engine'], kind=e['kind'], location=e['where'], state=e['state'],
            used_for=e['used_for'], checked_at=at))
    designs = _design_summaries(manager)
    for d in designs:
        _save(manager, rows.MechDesignSummary, _summary_fields(d, at))
    _persist(manager, 'mech-app-refresh')
    return {'ok': True, 'pieces': len(pieces), 'engines': len(engines), 'designs': len(designs)}


def check_design(manager, design='', **_):
    """One saved design through every assembly engine, persisted as rows. An unknown or uncompilable design is an
    honest refusal (ok False + why), never an exception and never a silent empty result."""
    from mech.custom import bench_rows
    from mech.custom.bench_design import short_id
    if not design:
        return {'ok': False, 'refusal': 'Pick a design (design=<Bench design id>).'}
    key = short_id(design)
    try:
        meta = next(d for d in bench_rows.saved(manager) if d['id'] == key)
    except StopIteration:
        return {'ok': False, 'refusal': 'No saved design %r on this instance.' % design}
    try:
        result = design_checks.run(_catalog(manager), bench_rows.load(manager, key)['design'])
    except ValueError as exc:
        _save(manager, rows.MechDesignSummary, _summary_fields(
            {'id': key, 'name': meta['name'], 'revision': meta['revision'],
             'dof_status': 'does not compile: %s' % exc}, _now()))
        _persist(manager, 'mech-design-check')
        return {'ok': False, 'refusal': 'Design %r does not compile: %s' % (key, exc)}
    at, rev = _now(), meta['revision']
    ck = revision_key(key, rev)
    _save(manager, rows.MechDesignSummary,
          _summary_fields(design_checks.summary_row(key, meta['name'], rev, result), at))
    for i, c in enumerate(design_checks.check_rows(result)):
        n = '%s:check:%02d' % (ck, i)
        _save(manager, rows.MechDesignCheck, dict(name=n, design_ref=key, check_key=ck, revision=rev, position=i, **c))
    for s in design_checks.step_rows(result):
        n = '%s:step:%02d' % (ck, s['sequence'])
        _save(manager, rows.MechDesignStep, dict(name=n, design_ref=key, check_key=ck, revision=rev, **s))
    for f in design_checks.dof_rows(result):
        n = '%s:dof:%s' % (ck, f['occurrence'])
        _save(manager, rows.MechDesignFreedom, dict(
            name=n, design_ref=key, check_key=ck, revision=rev, occurrence=f['occurrence'], part=f['part'], ground=f['ground'],
            rigid_group=f['group'], free=f['free'], free_count=f['free_count'], unintended=f['unintended']))
    _persist(manager, 'mech-design-check')
    return {'ok': True, 'design': key, 'revision': rev, 'checks': len(design_checks.check_rows(result)),
            'mobility': result['dof'].get('assembly_mobility')}
