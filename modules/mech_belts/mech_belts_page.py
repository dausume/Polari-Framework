"""
@module mech_belts.mech_belts_page

`/display/mech-belts` - Mechanical Belts, Pulleys and Chains (arc mbl-1): the cited reference rows by family, and the read-only checks.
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


_F0 = _form('mbl-run-pulley', [('profile', 'Profile (e.g. G2M, GT2, T5, H5M, 40)'), ('teeth', 'Teeth')],
            'Pulley geometry', 'Checked; the answer is below.')
_F1 = _form('mbl-run-drive-check', [('profile', 'Profile'), ('teeth_1', 'Driver teeth'), ('teeth_2', 'Driven teeth'), ('centre_mm', 'Centre distance, mm'), ('idlers_json', 'Idlers JSON, e.g. [{"kind":"inside-flat","od_mm":10}]')],
            'Check the drive', 'Checked; the answer is below.')

SEED_MBL_PAGE_DISPLAYS = [_page(
    'mech-belts', 'mech-belts',
    'Mechanical Belts, Pulleys and Chains: open-source sizes and rules (open sources and our own math only; catalogue data removed) for belts, pulleys, sprockets and hubs. Every value carries its source and evidence (V '
    'maker or standard page, I third party, D derived, A assumption); unknown stays unknown.',
    'MechBeltReference',
    [_row(0, [_table('mbl-refs', 0, 12, 'Reference rows', 'MechBeltReference',
                     columns='name,family,ident,standard,source,evidence_json,note,data_json',
                     description='One row = one size, profile, rule table or open generator. data_json holds the '
                                 'full open-sourced row. Rows with family "removed" are emptied leftovers of non-open data.')], min_height=360),
     _row(1, [_component('mbl-form-0', 0, 6, 'Pulley geometry', 'door-form', _F0),
              _component('mbl-form-1', 1, 6, 'Check the drive', 'door-form', _F1)])],
    title='Mechanical Belts, Pulleys and Chains')]

for _display in SEED_MBL_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)
