"""
@module mech_rails.mech_rails_page

`/display/mech-rails` - Mechanical Rails and Linear Guides (arc mrl-1): the cited reference rows by family, and the read-only checks.
Generic tables, door-forms and seeded solutions only.
"""
import json as _json

from polariApiServer.module_pages_seed import _component, _page, _row, _table


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


def _form(solution, fields, submit, success):
    return {'fields': [{'name': n, 'label': l} for n, l in fields],
            'action': _run(solution, submit, {n: '{%s}' % n for n, _l in fields}),
            'submit_label': submit, 'success_text': success,
            # the checks write no row: the door-form shows the answer itself under the form (inputs kept)
            'show_result': True}


_F0 = _form('mrl-run-life', [('guide', 'Guide row (e.g. mrl-profile-rail-mgn7)'), ('load_N', 'Load per carriage, N'), ('fw', 'Load factor fW'), ('stroke_mm', 'Stroke, mm'), ('cycles_per_min', 'Cycles per minute')],
            'Rated life', 'Checked; the answer is below.')
_F1 = _form('mrl-run-rail-length', [('rail', 'Rail (e.g. MGN7)'), ('length_mm', 'Length, mm')],
            'Check the rail length', 'Checked; the answer is below.')

SEED_MRL_PAGE_DISPLAYS = [_page(
    'mech-rails', 'mech-rails',
    'Mechanical Rails and Linear Guides: open-source sizes and rules (open sources and our own math only; catalogue data removed) for linear guides: profile rails, shafts and bushings, supports, V-slot, slides. Every value carries its source and evidence (V '
    'maker or standard page, I third party, D derived, A assumption); unknown stays unknown.',
    'MechRailReference',
    [_row(0, [_table('mrl-refs', 0, 12, 'Reference rows', 'MechRailReference',
                     columns='name,family,ident,standard,source,evidence_json,note,data_json',
                     description='One row = one size, profile, rule table or open generator. data_json holds the '
                                 'full open-sourced row. Rows with family "removed" are emptied leftovers of non-open data.')], min_height=360),
     _row(1, [_component('mrl-form-0', 0, 6, 'Rated life', 'door-form', _F0),
              _component('mrl-form-1', 1, 6, 'Check the rail length', 'door-form', _F1)])],
    title='Mechanical Rails and Linear Guides')]

for _display in SEED_MRL_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)
