"""
@module source_library.source_library_selftest

Run from polari-framework/: PYTHONPATH=.:modules python3 -m source_library.source_library_selftest
"""
import os
import re
from types import SimpleNamespace as N

from polariNoCode.analysis_calls import is_read_only, resolve_callable
from source_library.custom.library_checks import documents_for, loop_coverage, storage_plan
from source_library.source_library_basis import SourceDocument
from source_library.source_library_seed import (SEED_SOURCE_DOCUMENT_USES, SEED_SOURCE_DOCUMENTS,
                                                SEED_SOURCE_LIBRARY_ANALYSES)

_r = []


def check(label, ok, extra=''):
    _r.append(bool(ok))
    print(('PASS ' if ok else 'FAIL ') + label + ('' if ok else '  ' + str(extra)))


def main():
    docs, uses = SEED_SOURCE_DOCUMENTS, SEED_SOURCE_DOCUMENT_USES
    names = {d['name'] for d in docs}
    check('no document and no use twice', len(names) == len(docs) and len({u['name'] for u in uses}) == len(uses))
    check('every use names a document, every document is used', {u['document_ref'] for u in uses} == names)
    check('159 patents, each with number, link and fingerprint', sum(d['kind'] == 'patent' for d in docs) == 159 and all(
        re.fullmatch(r'US [\d,]+', d['identifier']) and d['url'] and re.fullmatch('[0-9a-f]{64}', d['sha256'])
        for d in docs if d['kind'] == 'patent'))
    check('only documents that may be stored have a place in the store', all(
        bool(d['object_key']) == (d['store'] == 'yes') for d in docs))
    check('nothing claims to be in the store yet', not any(d.get('stored_at') for d in docs))
    here = os.path.dirname(os.path.abspath(__file__))
    held = [f for _, _, fs in os.walk(here) for f in fs if f.lower().endswith(('.pdf', '.djvu', '.epub', '.png', '.xml'))]
    check('no document file lies in the module', not held, held)
    try:
        SourceDocument(name='x', kind='rumour', manager=N(idList=[], objectTables={}))
        check('an unknown kind is refused', False)
    except ValueError:
        check('an unknown kind is refused', True)
    m = N(objectTables={'SourceDocument': {i: N(**dict(dict(stored_at='', bucket='source-documents'), **d)) for i, d in
                                           enumerate(docs)}, 'SourceDocumentUse': {i: N(**u) for i, u in enumerate(uses)}})
    got = {d['identifier'] for d in documents_for(m, 'economic-loop-round-3:heatown')['documents']}
    check('heating elements: the alloy and the rod patent', {'US 1,550,508', 'US 1,989,736'} <= got, got)
    plan = storage_plan(m)
    check('storage plan lists what may be stored', plan['toStore'] == sum(d['store'] == 'yes' for d in docs) > 159, plan)
    try:
        from supplychain.loop_seed import SEED_LOOP_CHAINS, SEED_LOOP_NODES_R3
    except ImportError:
        print('SKIP coverage: supplychain is not present')
    else:
        m.objectTables['SupplyNode'] = {i: N(**r) for i, r in enumerate(SEED_LOOP_NODES_R3)}
        m.objectTables['SupplyChainDefinition'] = {i: N(**r) for i, r in enumerate(SEED_LOOP_CHAINS)}
        c = loop_coverage(m)
        check('every use points at a makeable thing of the loop', c['ok'] and not c['usesOfThingsNotMade'], c)
        print('     %d of %d makeable things have a document' % (c['withDocument'], c['makeable']))
    check('every analysis row names a read-only function', all(
        is_read_only(resolve_callable(a['callable_ref'])) for a in SEED_SOURCE_LIBRARY_ANALYSES))
    print('\n%d/%d passed' % (sum(_r), len(_r)))
    return 0 if all(_r) else 1


if __name__ == '__main__':
    raise SystemExit(main())
