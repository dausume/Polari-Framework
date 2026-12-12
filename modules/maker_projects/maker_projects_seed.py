"""
@module maker_projects.maker_projects_seed

Seed rows of maker_projects (arc prj-1): the cited tool acquisition options, one example project, the analyses with
one-node solutions, the maker schedule calendar (people keep their own maker-time there) and the Project Management
page.
"""
import json

from polariNoCode import graph_builder as gb

from maker_projects._tool_options import OPTIONS
from maker_projects.objects.project._shared import PROV

_NOTE = 'arc prj (Dustin 2026-12-12: project management with viability and routes)'


def _j(x):
    return json.dumps(x, sort_keys=True)


SEED_OPTIONS = [dict(o, is_prior=True, provenance_id=PROV, notes=o.get('notes', '') or _NOTE) for o in OPTIONS]

#: an EXAMPLE project (is_prior): print a 120 mm cube-class part in PLA - the kind of job a Voron 0.2 does
SEED_PROJECTS = [dict(name='project:example-small-printed-part', title='Example: a small printed part (template)',
                      goal='Print a part that fits a 120 mm cube, in PLA, about 20 hours of printing.',
                      owner_ref='dustin', target_kind='free', target_ref='', start_on='', deadline='', budget=0.0,
                      budget_stated=False, currency='USD', status='idea',
                      description='A template showing the assessment: tools by reference (Voron 0.2 class), '
                                  'material, hours.', is_prior=True, provenance_id=PROV, notes=_NOTE)]
SEED_MEMBERS = [dict(name='project:example-small-printed-part|dustin', project_ref='project:example-small-printed-part',
                     profile_ref='dustin', role='lead', hours_pledged=0.0, since='', is_prior=True, provenance_id=PROV,
                     notes=_NOTE)]
SEED_NEEDS = [dict(name='project:example-small-printed-part|tool-voron-0-2-fdm',
                   project_ref='project:example-small-printed-part', kind='tool', capability_ref='voron-0.2-fdm',
                   process='fdm-print', min_envelope_json='{}', material='pla', hours_needed=20.0, derived_from='',
                   description='Any FDM printer at least as large as a Voron 0.2 (120 mm cube).', is_prior=True,
                   provenance_id=PROV, notes=_NOTE)]

_A = (
    ('maker-project-assess', 'assess', {'project': 'MakerProject name', 'week_of': 'ISO date of the week to plan '
                                        '(blank = this week)', 'write': 'yes | no'},
     'Is this project viable, and what does it take: per need, the routes in order - a member already has the tool, '
     'a member earns a sign-off, recruit someone with access, buy a kit of an open tool, buy it assembled, buy a '
     'commercial tool that runs open firmware, or a closed commercial tool that does more - with hours, weeks, cost '
     'and every gap.'),
    ('maker-project-create', 'create', {'title': 'project title', 'owner': 'AccessProfile name (the lead)',
                                        'goal': 'what done looks like', 'target_kind': 'part-variant | routing | '
                                        'assembly | free', 'target_ref': 'row name', 'budget': 'number (blank = not '
                                        'stated)', 'currency': 'USD', 'deadline': 'ISO date'},
     'Start a project; its lead is its first member.'),
    ('maker-project-add-member', 'add_member', {'project': 'MakerProject name', 'profile': 'AccessProfile name',
                                                'role': 'lead | member | invited', 'hours_pledged': 'hours a week'},
     'Add a person to a project.'),
    ('maker-project-add-need', 'add_need', {'project': 'MakerProject name', 'kind': 'tool | material | hours',
                                            'capability': 'reference tool (ManufacturingCapability)', 'process':
                                            'process', 'material': 'material key', 'hours_needed': 'hours',
                                            'min_envelope_json': '{"build_x": mm, ...}', 'description': 'words'},
     'Add something a project needs.'),
    ('maker-project-options', 'options', {'reference': 'reference tool (ManufacturingCapability)', 'process': 'process'},
     'The ways to acquire a tool like an open reference tool, in route order, with cited prices.'),
)
SEED_PRJ_ANALYSES = [dict(name=n, domain='maker_projects', callable_ref='maker_projects.custom.project_assess:' + fn,
                          description=d, params_json=_j(p), enabled=True, is_prior=True, provenance_id=PROV,
                          notes='arc prj') for n, fn, p, d in _A]


def _solution(analysis_name, params, description):
    name = analysis_name.replace('maker-project-', 'maker-project-run-', 1)
    graph = gb.solution(
        name,
        gb.node('Start', 'DirectInvocation', {}, outs=[['Call']]),
        gb.node('Call', 'AnalysisCall', {'analysis': analysis_name, 'params': {p: gb.var_src(p) for p in params},
                                         'resultVariable': 'result'}, outs=[['Return']]),
        gb.ret('Return', 'result'),
    )
    return {'name': name, 'function_name': name.replace('-', '_'), 'target_runtime': 'python_backend',
            'definition': _j(graph),
            'contract_json': _j({'description': description,
                                 'inputs': [{'name': p, 'required': False, 'description': m} for p, m in params.items()],
                                 'returns': [{'name': 'result', 'description': 'the analysis dict'}],
                                 'executionRights': 'invoker'}),
            'category': ''}


SEED_PRJ_SOLUTIONS = [_solution(n, p, d) for n, fn, p, d in _A]

#: people keep their own schedules on the calendar (core CalendarEvent rows, person_name = their AccessProfile):
#: category 'maker-time' = when they can make things; worksite-access and maker-project-assess read it
SEED_EVENT_DEFINITIONS = [dict(
    name='maker-project-deadline', source_class='MakerProject', is_default_event=False, title_field='title',
    start_field='deadline', all_day=True, category='project-deadline', color='#6a1b9a', person_field='owner_ref',
    description='A maker project\'s deadline, on its lead\'s calendar.', is_prior=True, provenance_id=PROV)]
SEED_CALENDARS = [dict(
    name='maker-schedule', source_class='CalendarEvent', is_default_calendar=False, is_prior=True, provenance_id=PROV,
    description='Each person\'s own maker time and project deadlines. Add an event with category "maker-time" (one-off '
                'or weekly) for when you can work on projects; project assessments read it.',
    definition=_j({'calendarConfig': {
        'layers': [{'eventDefinition': 'calendar-events', 'visible': True},
                   {'eventDefinition': 'maker-project-deadline', 'visible': True}],
        'defaultView': 'timeGridWeek', 'editable': True, 'weekStart': 1, 'slotMinTime': '06:00',
        'slotMaxTime': '23:00', 'filters': {}}}))]


#: open REFERENCE tools the options compare with, where no module seeds them (mech ManufacturingCapability /
#: ManufacturingLimit rows, by name; voron seeds the Voron ones)
_MILO_SRC = ('Milo v1.5 FAQ (millenniummachines.github.io, read 2026-12-12; research_notes/tool_routes_cnc.md): '
             '340 x 160 x 60 mm work envelope, wood and aluminium')
_FAB_SRC = ('Fabulaser Mini V3 README (github.com/fab-machines/Fabulaser-Mini; LASER_CUTTERS_SURVEY.md): 40 W CO2, '
            '600 x 400 mm work area (author claim)')
_PRESS_SRC = ('mech_press press_family defaults (panels 200x200, 500x500, 1000x1000 mm; 5 MPa; 200 C): design targets, '
              'not a product')
SEED_REFERENCE_CAPS = [dict(name='fabulaser-mini-laser', label='Fabulaser Mini V3 laser cutter (open, CERN-OHL-W-2.0)',
                            operation_kind='shape', process='laser-cut', tool_ref='', is_prior=False,
                            provenance_id=PROV, notes=_FAB_SRC),
                       ] + [dict(name='binderless-hot-press-%d' % w, label='Binderless hot press, %d x %d mm panel at '
                                 '5 MPa (our own design, mech_press press_family)' % (w, w),
                                 operation_kind='condition-change',
                                 process='hot-press', tool_ref='', is_prior=False, provenance_id=PROV, notes=_PRESS_SRC)
                            for w in (200, 500, 1000)] + [
                       dict(name='milo-v1.5-cnc', label='Millennium Machines Milo v1.5 desktop CNC mill (open, GPL-3.0)',
                            operation_kind='shape', process='cnc-mill', tool_ref='', is_prior=False,
                            provenance_id=PROV, notes=_MILO_SRC)]
SEED_REFERENCE_LIMITS = [dict(name='milo-v1.5-cnc:dimension:build_%s' % a, capability_ref='milo-v1.5-cnc',
                              group='dimension', key='build_%s' % a, kind='value', value=float(v), text_value='',
                              unit='mm', basis='cited', source=_MILO_SRC, is_prior=False, provenance_id=PROV,
                              notes='work envelope (travel)') for a, v in zip('xyz', (340, 160, 60))] + [
    dict(name='fabulaser-mini-laser:dimension:build_%s' % a, capability_ref='fabulaser-mini-laser', group='dimension',
         key='build_%s' % a, kind='value', value=float(v), text_value='', unit='mm', basis='cited', source=_FAB_SRC,
         is_prior=False, provenance_id=PROV, notes='work area') for a, v in zip('xy', (600, 400))] + [
    dict(name='binderless-hot-press-%d:%s:%s' % (w, g, k), capability_ref='binderless-hot-press-%d' % w, group=g, key=k,
         kind='value', value=float(v), text_value='', unit=u, basis='knob', source=_PRESS_SRC, is_prior=False,
         provenance_id=PROV, notes='design target')
    for w in (200, 500, 1000)
    for g, k, v, u in (('dimension', 'platen_x', w, 'mm'), ('dimension', 'platen_y', w, 'mm'),
                       ('force', 'pressure_MPa', 5.0, 'MPa'), ('thermal', 'max_temp_C', 200.0, 'C'))]


def _pairs():
    from polariApiServer.calendarDefinition import CalendarDefinition
    from polariApiServer.displayDefinition import DisplayDefinition
    from polariApiServer.eventDefinition import EventDefinition
    from polariApiServer.solutionDefinition import SolutionDefinition
    from polariNoCode.analysis_calls import AnalysisDefinition
    from maker_projects.maker_projects_basis import (MakerProject, MakerProjectAssessment, MakerProjectMember,
                                                     MakerProjectNeed, ToolAcquisitionOption)
    from maker_projects.maker_projects_page import SEED_PROJECTS_PAGE_DISPLAYS
    from mech.mech_capability_basis import ManufacturingCapability, ManufacturingLimit
    return [('ManufacturingCapability', ManufacturingCapability, SEED_REFERENCE_CAPS),
            ('ManufacturingLimit', ManufacturingLimit, SEED_REFERENCE_LIMITS),
            ('ToolAcquisitionOption', ToolAcquisitionOption, SEED_OPTIONS),
            ('MakerProject', MakerProject, SEED_PROJECTS), ('MakerProjectMember', MakerProjectMember, SEED_MEMBERS),
            ('MakerProjectNeed', MakerProjectNeed, SEED_NEEDS), ('MakerProjectAssessment', MakerProjectAssessment, []),
            ('AnalysisDefinition', AnalysisDefinition, SEED_PRJ_ANALYSES),
            ('SolutionDefinition', SolutionDefinition, SEED_PRJ_SOLUTIONS),
            ('EventDefinition', EventDefinition, SEED_EVENT_DEFINITIONS),
            ('CalendarDefinition', CalendarDefinition, SEED_CALENDARS),
            ('DisplayDefinition', DisplayDefinition, SEED_PROJECTS_PAGE_DISPLAYS)]


MAKER_PROJECTS_SEED_PAIRS = _pairs()
