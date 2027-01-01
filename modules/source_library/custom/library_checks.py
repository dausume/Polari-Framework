"""
@module source_library.custom.library_checks

Read-only questions to the library: what stands behind a thing, which things have nothing behind them, and what still
has to go to the file store.
"""
import json

from polariNoCode.analysis_calls import read_only


def _rows(manager, cls):
    t = (getattr(manager, 'objectTables', None) or {}).get(cls) or {}
    return list(t.values()) if isinstance(t, dict) else list(t)


@read_only
def documents_for(manager, target='', **_):
    """analysis library-documents-for: target = target_ref, e.g. 'economic-loop-round-3:heatown'"""
    docs = {d.name: d for d in _rows(manager, 'SourceDocument')}
    out = [dict(document=u.document_ref, what_for=u.what_for, **{k: getattr(docs[u.document_ref], k) for k in (
        'title', 'kind', 'identifier', 'url', 'legal_status', 'licence', 'stored_at')})
        for u in _rows(manager, 'SourceDocumentUse') if u.target_ref == target and u.document_ref in docs]
    return {'ok': True, 'target': target, 'count': len(out), 'documents': out}


@read_only
def loop_coverage(manager, chain='economic-loop-round-3', **_):
    """analysis library-loop-coverage: which makeable things of a loop have a document behind them"""
    row = next((r for r in _rows(manager, 'SupplyChainDefinition') if r.name == chain), None)
    if row is None:
        return {'ok': False, 'error': "no SupplyChainDefinition named '%s'" % chain}
    names, made = set(json.loads(row.node_names_json or '[]')), {}
    for n in _rows(manager, 'SupplyNode'):
        if n.name in names and n.module != 'external-feedstock':
            for o in json.loads(n.outputs_json or '[]'):
                made[o['resource']] = o.get('label') or o['resource']
    have = {u.target_ref.split(':', 1)[1] for u in _rows(manager, 'SourceDocumentUse') if u.target_ref.startswith(chain + ':')}
    lost = sorted(have - set(made))
    return {'ok': True, 'chain': chain, 'makeable': len(made), 'withDocument': len(have & set(made)),
            'withoutDocument': {k: v for k, v in made.items() if k not in have}, 'usesOfThingsNotMade': lost}


@read_only
def storage_plan(manager, **_):
    """analysis library-storage-plan: files that may be stored and are not checked in the store yet"""
    docs = _rows(manager, 'SourceDocument')
    todo = [d for d in docs if d.store == 'yes' and d.sha256 and not d.stored_at]
    return {'ok': True, 'documents': len(docs), 'stored': sum(bool(d.stored_at) for d in docs),
            'linkOnly': sum(d.store != 'yes' for d in docs), 'toStore': len(todo),
            'toStoreBytes': sum(int(d.size_bytes) for d in todo),
            'files': [dict(document=d.name, bucket=d.bucket, key=d.object_key, sha256=d.sha256) for d in todo]}
