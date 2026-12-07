"""
@module mech.mech_library_page

`/display/mech-library` - the parts library as a no-code page over the rows mech-run-library-refresh lists
(custom/library_rows), the generic replacement for the Angular part-implementations screens' data:

  sources          the two pinned packages, with Refresh (mech-run-library-refresh) - ok / error / when
  categories       the seven mechanical categories (click one = scope `category`) -> its included source parts and
                   its math definitions, each definition with Download (mech-run-library-definition)
  implementations  implementation groups (click one = scope `group`) -> its implementations, an asset-backed one with
                   Download CAD (mech-run-library-asset)

Every table reads a row class through the generic CRUDE door; every button runs a seeded solution; downloads are the
generic row action's then_download (the file the solution returned). No custom door. Nothing here edits the library:
the packages are administrator-pinned and hash-checked at every read.
"""
import json as _json

from polariApiServer.module_pages_seed import _page, _row, _table, _tab

_C = '{scope:category}'
_G = '{scope:group}'


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


def _categories_tab():
    return _tab('categories', 'Categories', [
        _row(0, [_table('mech-library-categories', 0, 12, 'Mechanical part categories - click one', 'MechLibraryCategory',
                        columns='priority,title,part_count,source_definition_count,definition_status,in_scope_json,'
                                'generator_ids_json',
                        filter_field='listed', filter_value='yes', select_field='name', select_scope='category',
                        selected_value=_C,
                        empty_text='Press Refresh on the sources table above to list the library.',
                        description='Purely mechanical and assembly parts only: motors, switches, fans, heaters and '
                                    'electronics are excluded by design.')], min_height=240),
        _row(1, [_table('mech-library-parts', 0, 7, 'Included source parts', 'MechLibrarySourcePart',
                        columns='label,source_pd,occurrence_count,status,definition_ref,limits_json',
                        filter_field='listed_under', filter_value=_C, empty_text='Pick a category above.',
                        description='From the pinned source inventory. Source references are provenance only; a '
                                    'definition does not certify fit, physics or equivalence.'),
                 _table('mech-library-definitions', 1, 5, 'Math definitions', 'MechLibraryDefinition',
                        columns='label,status,coverage,limits_json',
                        filter_field='listed_under', filter_value=_C, empty_text='None in this category.',
                        row_action=_run('mech-run-library-definition', 'Download',
                                        dict(category='{category_ref}', definition='{name}'), then_download=True),
                        description='Download re-validates the whole package before serving the pinned file.')],
             css_class='side-by-side'),
    ], description='Source-first inventory; definition availability does not certify fit, physics or equivalence.')


def _implementations_tab():
    return _tab('implementations', 'Implementations', [
        _row(0, [_table('mech-library-groups', 0, 12, 'Implementation groups - click one', 'MechImplementationGroup',
                        columns='label,family_ref,variant_ref,component_ref,catalog_scope,implementation_count,'
                                'reproduction_status',
                        filter_field='listed', filter_value='yes', select_field='name', select_scope='group',
                        selected_value=_G,
                        empty_text='No implementation library configured (POLARI_PART_IMPLEMENTATIONS_DIR), or not '
                                   'refreshed yet.',
                        description='One part\'s source CAD, compact recipe and regenerated CAD. Grouping never implies '
                                    'equivalence; a reproduction is recorded only by a current numerical comparison.')],
             min_height=220),
        _row(1, [_table('mech-library-implementations', 0, 12, 'Implementations', 'MechImplementation',
                        columns='implementation_id,label,kind,units,coverage,asset_format,revision',
                        column_formats='revision:sha',
                        filter_field='listed_under', filter_value=_G, empty_text='Pick a group above.',
                        row_action=_run('mech-run-library-asset', 'Download CAD',
                                        dict(group='{group_ref}', implementation='{implementation_id}'),
                                        then_download=True, show_when_field='asset_sha256'),
                        description='Download CAD re-checks the asset\'s pinned hash first. Recipes have no file; open '
                                    'them in the part generator.')]),
    ], description='Automatic substitution is never allowed; proofs are finite reference comparisons only.')


SEED_MECH_LIBRARY_PAGE_DISPLAYS = [_page(
    'mech-library', 'mech-library',
    'The mechanical parts library: categories from the pinned source inventory with their math definitions, and part '
    'implementation groups (source CAD, recipe, regenerated CAD) with their recorded comparisons.',
    'MechLibraryCategory',
    [_row(0, [_table('mech-library-sources', 0, 12, 'Library sources', 'MechLibrarySource',
                     columns='name,configured,ok,error,row_count,refreshed_at,scope_note',
                     row_action=_run('mech-run-library-refresh', 'Refresh', {}),
                     empty_text='Not read yet: run Refresh (any row) or the mech-run-library-refresh solution.',
                     description='The administrator-pinned packages (POLARI_MECHANICAL_LIBRARY_DIR, '
                                 'POLARI_PART_IMPLEMENTATIONS_DIR). A package that fails validation lists nothing.')],
              min_height=160)],
    title='Parts library',
    tabs=[_categories_tab(), _implementations_tab()],
    scope_query=['category', 'group'])]

# Re-read every table after a solution changes rows (the shape /display/mechanical uses).
for _display in SEED_MECH_LIBRARY_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows'] + [r for t in _definition.get('tabs') or [] for r in t['rows']]:
        for _item in _r['items']:
            _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
