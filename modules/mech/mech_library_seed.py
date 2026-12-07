"""
@module mech.mech_library_seed

The parts library's row classes (only the two unread MechLibrarySource rows are seeded: mech-run-library-refresh
lists the pinned packages) and its three
operations as AnalysisDefinition + one-call SolutionDefinition rows, run through /executeSolutionStepped:

  mech-library-refresh     -> mech-run-library-refresh     both pinned packages -> MechLibrary* / MechImplementation* rows
  mech-library-definition  -> mech-run-library-definition  (category, definition) -> pinned JSON text
  mech-library-asset       -> mech-run-library-asset       (group, implementation) -> pinned FreeCAD/STEP, base64
"""
import json

from mech import mech_library_basis as rows
from mech.mech_analysis_seed import _solution

_LIBRARY = (
    ('mech-library-refresh', 'refresh_library', {},
     'Read the pinned mechanical category package and part-implementation library (administrator settings) and '
     'list them as rows; a source that fails validation lists nothing.'),
    ('mech-library-definition', 'library_definition', {'category': 'category id', 'definition': 'definition id'},
     'One pinned math definition as JSON text; the whole package is re-validated first.'),
    ('mech-library-asset', 'library_asset', {'group': 'implementation group id', 'implementation': 'implementation id'},
     'One pinned native CAD asset (FreeCAD or STEP) as base64; its pinned hash is re-checked at download.'),
)
SEED_LIBRARY_ANALYSES = [dict(
    name=n, domain='mech', callable_ref='mech.custom.library_rows:' + fn, description=d, params_json=json.dumps(p),
    enabled=True, is_prior=False, provenance_id='mech-library-rows-v1',
    notes='The parts library on rows; replaces the /api/mech/part-categories and /api/mech/implementations doors.')
    for n, fn, p, d in _LIBRARY]
# the two sources, unread: the page's Refresh button rides these rows (refresh updates them in place)
SEED_LIBRARY_SOURCES = [dict(name=n, configured=False, ok=False, error='Not read yet: press Refresh.', scope_note='',
                             row_count=0, refreshed_at='') for n in ('categories', 'implementations')]
SEED_LIBRARY_SOLUTIONS = [_solution(n, p, d) for n, _, p, d in _LIBRARY]
LIBRARY_CLASSES = ('MechLibrarySource', 'MechLibraryCategory', 'MechLibrarySourcePart', 'MechLibraryDefinition',
                   'MechImplementationGroup', 'MechImplementation')


def library_seed_pairs():
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    return [(c, getattr(rows, c), SEED_LIBRARY_SOURCES if c == 'MechLibrarySource' else [])
            for c in LIBRARY_CLASSES] + [
        ('AnalysisDefinition', AnalysisDefinition, SEED_LIBRARY_ANALYSES),
        ('SolutionDefinition', SolutionDefinition, SEED_LIBRARY_SOLUTIONS)]
