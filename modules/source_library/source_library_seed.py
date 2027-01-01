"""
@module source_library.source_library_seed

The catalogue (custom/library_data/documents.json): the patents cited for the economic loop and the papers behind its
checks, opened 2026-12-31. Titles of scanned patents are not read off yet, so they are empty, not guessed.
"""
import json
import os

PROV = 'src-lib-1'
LOOP = 'economic-loop-round-3'
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'custom', 'library_data', 'documents.json'),
          encoding='utf-8') as _f:
    _D = json.load(_f)

SEED_SOURCE_DOCUMENTS = [dict(d, provenance_id=PROV) for d in _D['documents']]
SEED_SOURCE_DOCUMENT_USES = [dict(
    name='%s:%s%s' % (u['document'], u['target'], ':' + u['finding'] if u['finding'] else ''), document_ref=u['document'],
    target_class='SupplyChainDefinition', target_ref='%s:%s' % (LOOP, u['target']), what_for=u['what'],
    finding_ref=u['finding'], provenance_id=PROV) for u in _D['uses']]
SEED_SOURCE_LIBRARY_ANALYSES = [dict(
    name=n, domain='source_library', callable_ref='source_library.custom.library_checks:' + fn, description=d,
    params_json=json.dumps(p), enabled=True, is_prior=True, provenance_id=PROV, notes='') for n, fn, p, d in (
    ('library-documents-for', 'documents_for', {'target': "target_ref, e.g. 'economic-loop-round-3:heatown'"},
     'The documents behind one thing.'),
    ('library-loop-coverage', 'loop_coverage', {'chain': 'SupplyChainDefinition name'},
     'Which makeable things of the loop have a document behind them, and which have none.'),
    ('library-storage-plan', 'storage_plan', {}, 'Documents that may be stored and are not in the file store yet.'))]


def _pairs():
    from polariNoCode.analysis_calls import AnalysisDefinition
    from source_library.source_library_basis import SourceDocument, SourceDocumentUse
    return [('SourceDocument', SourceDocument, SEED_SOURCE_DOCUMENTS),
            ('SourceDocumentUse', SourceDocumentUse, SEED_SOURCE_DOCUMENT_USES),
            ('AnalysisDefinition', AnalysisDefinition, SEED_SOURCE_LIBRARY_ANALYSES)]


SOURCE_LIBRARY_SEED_PAIRS = _pairs()
