"""
@module mech.mech_bench_page

cpc-2 (Dustin 2026-12-08: "convert the bespoke pages and expand capabilities as needed to make it possible"): the old
bench pages' parts-and-joins views as a CONFIGURED page (titled "Mechanical parts and joins" - not yet a bench, 2026-12-09), replacing the hand-built Angular /assembly-bench, /parts/bench and /parts/table (which never
reached the Angular dev). Pure data over the registered generic components; the bench's seeded solutions
(mech-run-bench-*) are read through the generic `solution:` data path (cpc A3) - no bench door, no page component.

  /display/mech-bench
    parts     every part the Bench can place (search box, cpc A4) - click one: its features, the mates it can make
              (with the thread-engagement check), and the saved designs using it
    fixture   generate a printable screw + insert fixture pair (door-form -> mech-run-bench-fixture); the generated
              fixture shows below with Download CAD (FreeCAD macro, then_download)
    designs   saved bench designs (MechBenchDesign rows) - click one: its join sequence replayed through the process
              planner (planned, never physical) and the mechanical assemblies it compiled to

Not here yet (the bespoke page's editor): placing parts and picking mates INTO a design. That needs an editing analysis
(add part / add mate / remove) and is the next slice; until then designs are made by mech-run-bench-save.
"""
from polariApiServer.module_pages_seed import _component, _page, _row, _tab, _table

_BENCH = 'solution:mech-run-bench-'


def _run(solution, label, inputs, download=False, then_scope=None):
    action = {'label': label, 'method': 'POST', 'path': '/executeSolutionStepped',
              'body_template': {'solutionName': solution, 'inputParams': inputs, 'targetRuntime': 'python_backend'}}
    if download:
        action['then_download'] = True
    if then_scope:
        action['then_scope'] = then_scope
    return action


_PARTS = _tab('parts', 'Parts', [
    _row(0, [_table('bench-parts', 0, 12, 'Parts the Bench can place - search, then click one', '',
                    columns='id,name,family,source,generated,definition_status',
                    data_path=_BENCH + 'parts#parts', select_field='id', select_scope='part',
                    selected_value='{scope:part}', searchable=True, search_placeholder='e.g. M3 4762, nut, rail',
                    max_height=420,
                    description='One row = one placeable part (catalogue variant or generated fixture). family = its '
                                'standard or generator; source = where the row came from; generated = a printed '
                                'fixture made here.')]),
    _row(1, [
        _table('bench-features', 0, 4, 'Its features', '', columns='id,kind,key,role',
               data_path=_BENCH + 'inspect?part={scope:part}#features', empty_text='Pick a part above.',
               description='One row = one joinable feature: kind (thread, face, hole ...), key (e.g. M3x0.5), role '
                           '(male / female / plane).'),
        _table('bench-mates', 1, 8, 'Mates it can make', '',
               columns='name,label,method,interface_key,feature,mate_feature,engagement',
               data_path=_BENCH + 'inspect?part={scope:part}#mates', empty_text='Pick a part above.',
               description='One row = one compatible part and how it joins. engagement = the thread-engagement check '
                           '(available vs required length, basis); a failed check is shown, never hidden.'),
    ], css_class='side-by-side'),
    _row(2, [_table('bench-used-by', 0, 12, 'Saved designs using it', '', columns='',
                    data_path=_BENCH + 'inspect?part={scope:part}#used_by', empty_text='Pick a part above.')]),
], description='Search the parts, click one to see how it can be joined.')

_FIXTURE = _tab('fixture', 'Fixture generator', [
    _row(0, [
        _component('bench-fixture-form', 0, 5, 'Generate a screw + insert fixture', 'door-form', {
            'fields': [
                {'name': 'major_diameter', 'label': 'Major diameter (mm)', 'type': 'number', 'required': True},
                {'name': 'pitch', 'label': 'Pitch (mm)', 'type': 'number', 'required': True},
                {'name': 'grip', 'label': 'Grip length (mm)', 'type': 'number', 'required': True},
                {'name': 'key_af', 'label': 'Key across flats (mm)', 'type': 'number', 'required': True},
                {'name': 'clearance', 'label': 'Clearance (mm)', 'type': 'number', 'required': True}],
            'action': _run('mech-run-bench-fixture', 'Generate', {'params': {
                'major_diameter': '{major_diameter}', 'pitch': '{pitch}', 'grip': '{grip}', 'key_af': '{key_af}',
                'clearance': '{clearance}'}}, then_scope={'key': 'fixture', 'from': 'screw.id'}),
            'submit_label': 'Generate fixture',
            'success_text': 'Generated - the screw is shown on the right.'},
            description='Printable thread fixtures within the generator range; out-of-range dimensions are refused '
                        'with the reason.'),
        _table('bench-fixture', 1, 7, 'Generated fixture', '', columns='id,name,family,generated,dimensions',
               data_path=_BENCH + 'inspect?part={scope:fixture}&fixtures=["{scope:fixture}"]#part',
               empty_text='Generate a fixture on the left.',
               row_action=_run('mech-run-bench-cad', 'Download CAD', {'part': '{id}'}, download=True),
               description='The generated part; Download CAD saves its FreeCAD macro.'),
    ], css_class='side-by-side'),
])

_DESIGNS = _tab('designs', 'Saved designs', [
    _row(0, [_table('bench-designs', 0, 12, 'Saved bench designs - click one', 'MechBenchDesign',
                    columns='name,display_name,revision,saved_at', select_field='name', select_scope='design',
                    selected_value='{scope:design}',
                    description='One row = one saved assembly design at its latest revision.')]),
    _row(1, [
        _table('bench-replay', 0, 5, 'Join sequence (planned, never physical)', '', columns='value',
               data_path=_BENCH + 'replay?design_name={scope:design}#steps', empty_text='Pick a design above.'),
        _table('bench-assemblies', 1, 7, 'Compiled mechanical assemblies', '', columns='',
               data_path=_BENCH + 'compile?design_name={scope:design}#objects.MechAssembly',
               empty_text='Pick a design above.'),
    ], css_class='side-by-side'),
])

SEED_MECH_BENCH_PAGE_DISPLAYS = [
    _page('mech-bench', 'mech-bench',
          'Mechanical parts and joins: every placeable part and how it can be joined, the printable fixture generator, and '
          'saved join designs with their planned sequence. A browser, not a bench: the Mechanical Bench, Assembly Bench and '
          'Part Editor are separate pages still to build (CONFIGURED_PAGES_CONVERSION_PLAN, Dustin 2026-12-09).',
          'MechBenchDesign', [], title='Mechanical parts and joins', tabs=[_PARTS, _FIXTURE, _DESIGNS],
          scope_query=['part', 'design']),
]

# An edited page reaches live instances (the core display seed only inserts a missing page).
for _display in SEED_MECH_BENCH_PAGE_DISPLAYS:
    _display['_converge'] = ('definition',)
