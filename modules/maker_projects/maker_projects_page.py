"""
@module maker_projects.maker_projects_page

`/display/projects` - Project Management (arc prj-1): start a project, add people and needs, assess its viability, and
read the routes per need - a member already has the tool, a sign-off to earn, someone to recruit, or a tool to acquire
(kit / assembled open / commercial open-firmware / closed commercial). Generic tables, door-forms and seeded solutions
only.
"""
import json as _json

from polariApiServer.module_pages_seed import _component, _page, _row, _table

_P = '{scope:project}'


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


def _form(solution, fields, submit, success):
    return {'fields': [{'name': n, 'label': l} for n, l in fields],
            'action': _run(solution, submit, {n: '{%s}' % n for n, _l in fields}),
            'submit_label': submit, 'success_text': success}


_CREATE = _form('maker-project-run-create', [
    ('title', 'Project title'), ('owner', 'Lead (your profile name)'), ('goal', 'What done looks like'),
    ('target_kind', 'Target: free | part-variant | routing | assembly'), ('target_ref', 'Target row name (optional)'),
    ('budget', 'Budget (blank = not stated)'), ('deadline', 'Deadline (YYYY-MM-DD, optional)')],
    'Start the project', 'Started - pick it in the table.')
_MEMBER = _form('maker-project-run-add-member', [
    ('project', 'Project name (project:...)'), ('profile', 'Person (profile name)'), ('role', 'lead | member | invited'),
    ('hours_pledged', 'Hours a week for this project (blank = their availability)')], 'Add the person', 'Added.')
_NEED = _form('maker-project-run-add-need', [
    ('project', 'Project name (project:...)'), ('kind', 'tool | material | hours'),
    ('capability', 'Reference tool, e.g. voron-0.2-fdm (optional if a process is given)'),
    ('process', 'Process, e.g. fdm-print, cnc-mill, laser-cut'), ('material', 'Material, e.g. pla'),
    ('hours_needed', 'Working hours on that tool'), ('min_envelope_json', 'Smallest envelope {"build_x": 120, ...}')],
    'Add the need', 'Added - assess again to see its routes.')

SEED_PROJECTS_PAGE_DISPLAYS = [_page(
    'projects', 'projects',
    'Project Management: say what you want to make, who is on it and what it needs; the assessment says whether it '
    'is viable now and what to do if not - in order: a member already has the tool, a member earns a sign-off, '
    'recruit someone with access, buy a kit of an open tool, buy it assembled, buy a commercial tool that runs open '
    'firmware (preferred), or a closed commercial tool that does more. People keep their own maker time on the '
    '"maker-schedule" calendar (category maker-time).',
    'MakerProject',
    [_row(0, [_table('projects', 0, 8, 'Projects - click one', 'MakerProject',
                     columns='title,owner_ref,status,target_kind,target_ref,deadline,budget,budget_stated',
                     select_field='name', select_scope='project', selected_value=_P,
                     row_action=_run('maker-project-run-assess', 'Assess', dict(project='{name}', write='yes')),
                     description='One row = one project. Assess checks every need against the members\' worksites, '
                                 'sign-offs, memberships and hours, then the people who could be recruited and the '
                                 'tools that could be bought.'),
              _component('project-create', 1, 4, 'Start a project', 'door-form', _CREATE,
                         description='The lead is a person (an access profile); they become the first member.')],
          min_height=260),
     _row(1, [_table('project-assessment', 0, 12, 'Assessment - verdict, steps, cost, gaps', 'MakerProjectAssessment',
                     columns='verdict,steps_json,cost_json,gaps_json,assessed_at', filter_field='project_ref',
                     filter_value=_P, empty_text='Pick a project and press Assess.',
                     description='verdict: viable-now (members can do every need now), viable-after-steps (each need '
                                 'has a route: a sign-off, a recruit, a purchase), unknown (some need cannot be judged '
                                 'yet - see gaps), not-viable (some need has no route). Cost adds the chosen '
                                 'purchases\' stated prices; an unstated price makes it a lower bound.')]),
     _row(2, [_table('project-members', 0, 6, 'People on the project', 'MakerProjectMember',
                     columns='profile_ref,role,hours_pledged', filter_field='project_ref', filter_value=_P,
                     empty_text='Pick a project above.'),
              _component('project-add-member', 1, 6, 'Add a person', 'door-form', _MEMBER)], min_height=240),
     _row(3, [_table('project-needs', 0, 6, 'What the project needs', 'MakerProjectNeed',
                     columns='kind,capability_ref,process,material,hours_needed,min_envelope_json,derived_from',
                     filter_field='project_ref', filter_value=_P, empty_text='Pick a project above.',
                     description='One row = one need. A tool need names a reference tool (its process and envelope are '
                                 'the bar) or a process with a smallest envelope. A routing target adds one tool need '
                                 'per tool of each step.'),
              _component('project-add-need', 1, 6, 'Add a need', 'door-form', _NEED)], min_height=280),
     _row(4, [_table('tool-options', 0, 12, 'Ways to get a tool - by route, with cited prices', 'ToolAcquisitionOption',
                     columns='reference_capability,route,product,maker,price,price_stated,currency,price_read_on,'
                             'open_flashable,meets_json,vs_reference,design_licence,firmware,url', searchable=True,
                     description='One row = one product that gives a tool like an open reference tool. route: '
                                 'kit-open (build the open tool), assembled-open, commercial-open-flashable (runs or '
                                 'can be flashed with open firmware - preferred among commercial), '
                                 'commercial-closed-superset (closed, does more than the open tool). Commercial rows are only a checklist '
                                 '(meets_json): which open reference tools they meet the standard of - yes / unclear / '
                                 'no; no specs are kept for them. Prices as read '
                                 'on the date shown; vendor specs are vendor claims.')])],
    title='Project Management',
    scope_query=['project'])]

for _display in SEED_PROJECTS_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)
