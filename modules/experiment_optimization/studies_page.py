"""
@module experiment_optimization.studies_page

`/display/studies` - Studies (arc std): the questions, their tries and what was found; generic tables and door-forms only.
"""
from polariApiServer.module_pages_seed import _component, _page, _row, _table

_S = '{scope:study}'


def _form(solution, fields, submit, success):
    return {'fields': [{'name': n, 'label': l} for n, l in fields], 'submit_label': submit, 'success_text': success,
            'action': dict(label=submit, method='POST', path='/executeSolutionStepped', body_template=dict(solutionName=solution, inputParams={n: '{%s}' % n for n, _l in fields}, targetRuntime='python_backend'))}


# with a comma before it the filter is a set: with no study picked an empty one, so nothing is shown instead of the tries of every study
SEED_STUDIES_PAGE_DISPLAYS = [_page(
    'studies', 'studies', 'Studies: a question, an approach, every try and what was found. Failed tries are kept with their reasons; tries found wrong stay too, marked void. Nearly all of it is calculated or simulated, see evidence.', 'Study',
    [_row(0, [_table('studies', 0, 8, 'Studies - click one', 'Study', columns='name,question,kind,approach_ref,state,serves,follows_ref', select_field='name', select_scope='study', selected_value=_S),
              _component('study-run', 1, 4, 'Go on with a study', 'door-form', _form('study-do-run', [('study', 'Study'), ('most', 'Tries at most (blank = 1)')], 'Run the next tries', 'Done - see the tries below. A try can take minutes.'))], min_height=300),
     _row(1, [_table('study-tries', 0, 12, 'Tries', 'StudyTry', columns='label,status,measures_json,reasons_json,void,void_reason,evidence,seconds,ran_at', filter_field='study_ref', filter_value=',' + _S, empty_text='Pick a study above.')], min_height=280),
     _row(2, [_table('study-findings', 0, 8, 'What was found', 'StudyFinding', columns='statement,sure,changed,try_refs_json,replaced_by_ref', filter_field='study_ref', filter_value=',' + _S, empty_text='Pick a study above, or nothing was concluded yet.'),
              _component('study-void', 1, 4, 'Set tries aside', 'door-form', _form('study-do-void', [('study', 'Study'), ('tries', 'Labels, comma between (blank = all)'), ('reason', 'Why they are wrong')], 'Mark void', 'Marked. They stay in the list.'))]),
     _row(3, [_table('study-approaches', 0, 7, 'Approaches', 'StudyApproach', columns='display_name,kind,fits_when,cannot_show,cost,engine_ref'), _table('study-measures', 1, 5, 'Measures', 'StudyMeasure', columns='display_name,unit,better,where_json')])],
    title='Studies', scope_query=['study'])]
for _d in SEED_STUDIES_PAGE_DISPLAYS:
    _d['_converge'] = ('definition',)
