"""
@module worksites.worksites_page

`/display/worksites` - worksites (arc wks): each place work is done, its conditions (set by hand in the table: the
ambient range thermal schematics are solved at, humidity, noise limit, mains), its machines, the certifications it
issues and the policies that restrict work further than the physical limits do. Generic CRUDE tables and seeded
solutions only.
"""
import json as _json

from polariApiServer.module_pages_seed import _page, _row, _table

_W = '{scope:worksite}'


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


SEED_WORKSITES_PAGE_DISPLAYS = [_page(
    'worksites', 'worksites',
    'Worksites: each place work is done - a home workshop, a garage, a makerspace, a library - with its conditions set '
    'by hand, its machines, the certifications it issues and the policies that restrict work further than the '
    'long-term physical limits do (a sign-off for a class of machine, PLA-only printing).',
    'Worksite',
    [_row(0, [_table('worksites', 0, 12, 'Worksites - click one', 'Worksite',
                     columns='display_name,kind,venue_ref,description,source', select_field='name',
                     select_scope='worksite', selected_value=_W,
                     row_action=_run('worksite-run-summary', 'Summary', dict(worksite='{name}')),
                     description='One row = one place. Summary lists what is not stated yet.')], min_height=200),
     _row(1, [_table('worksite-conditions', 0, 12, 'Conditions - type a value to set it', 'WorksiteCondition',
                     columns='quantity,value,unit,stated,stated_by,notes', filter_field='worksite_ref',
                     filter_value=_W, edit_fields='value', edit_signed_field='signed',
                     edit_action=_run('worksite-run-set-condition', 'Save', dict(condition='{name}', value='{value}')),
                     empty_text='Pick a worksite above.',
                     description='One row = one condition of the site. stated = false means nobody has set it, and '
                                 'every check treats it as unknown (never as a default). Thermal schematics name a '
                                 'worksite as their environment and are solved at its ambient min and max.')]),
     _row(2, [_table('worksite-machines', 0, 6, 'Machines', 'WorksiteMachine',
                     columns='machine_ref,machine_class,count,readiness,source', filter_field='worksite_ref',
                     filter_value=_W, empty_text='Pick a worksite above.'),
              _table('worksite-certifications', 1, 6, 'Certifications / sign-offs', 'WorksiteCertification',
                     columns='title,covers_classes_json,prerequisites_json,source', filter_field='worksite_ref',
                     filter_value=_W, empty_text='None recorded for this site.')], css_class='side-by-side'),
     _row(3, [_table('worksite-policies', 0, 12, 'Policies (restrictions beyond the physical limits)', 'WorksitePolicy',
                     columns='kind,applies_to_json,materials_json,certification_ref,requirement,basis,source',
                     filter_field='worksite_ref', filter_value=_W, empty_text='None recorded for this site.',
                     description='One row = one rule: a certification required for a machine class, a material '
                                 'allow / block list, supervision or PPE. basis: cited (a site document), stated (the '
                                 'site\'s person), example (a template). worksite-check applies them.')]),
     _row(4, [_table('worksite-tiers', 0, 6, 'Membership tiers - fees and access hours', 'WorksiteMembershipTier',
                     columns='title,fee,fee_stated,currency,period,access_hours_json,hours_cap,source',
                     filter_field='worksite_ref', filter_value=_W, empty_text='No tiers recorded for this site.',
                     description='One row = one way to hold access (a membership level, a day pass, a library card). '
                                 'fee_stated false = the fee is not known (it is never read as 0). access hours: '
                                 '"24/7" or weekly windows; blank = not stated.'),
              _table('worksite-members', 1, 6, 'People with standing here', 'WorksiteMembership',
                     columns='profile_ref,role,tier_ref,since,source', filter_field='worksite_ref', filter_value=_W,
                     empty_text='Nobody recorded. The owner is on the worksite row.',
                     row_action=_run('worksite-run-access', 'Hours + cost', dict(profile='{profile_ref}',
                                                                                 worksite='{worksite_ref}')))],
          css_class='side-by-side'),
     _row(5, [_table('people-availability', 0, 12, 'People - availability (type a weekly maximum)', 'PersonAvailability',
                     columns='profile_ref,windows_json,hours_per_week_max,stated,source', edit_fields='hours_per_week_max',
                     edit_action=_run('worksite-run-set-availability', 'Save',
                                      dict(profile='{profile_ref}', hours_per_week_max='{value}')),
                     description='One row = one person (an AccessProfile). windows: when they can work, set with '
                                 'worksite-run-set-availability ("24/7" or {"sat": [["09:00", "17:00"]]}). stated false '
                                 '= nobody has said, so hours estimates for them are unknown. Their sign-offs are on '
                                 'their AccessProfile.')])],
    title='Worksites',
    scope_query=['worksite'])]

for _display in SEED_WORKSITES_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)
