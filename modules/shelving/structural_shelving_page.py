"""
@module shelving.structural_shelving_page

`/display/structural-shelving` - Structural Shelving: case studies of small shelves of one size and one task in many materials and ways of making (Dustin 2026-12-30: "a dedicated and searchable Structural
Shelving section ... Case Studies for structures basically").

  case studies      one row per shelf; the search box looks through its words (material, technique, what it teaches, what is open); click one = scope `case`
  samples           the test pieces, all of them, or those of the case picked
  measured a strip  weight, sag and sizes in, stiffness out
  published tests   what research on buildings and bridges teaches, and what of it does not carry over
  size ladder       the same shelves grown wider, deeper, higher, one size at a time, and which limit takes over
  search ranges     where a search for a material has to look, per span

Every table reads a row class through the generic CRUDE door. No custom door.
"""
import json as _json

from polariApiServer.module_pages_seed import _component, _page, _row, _table

_C = '{scope:case}'
_STRIP = {'fields': [{'name': n, 'label': l} for n, l in (
    ('sample', 'Sample (e.g. sample-strip-plywood-along)'), ('grams', 'Weight in the middle, g'), ('sag_mm', 'Sag, mm'), ('width_mm', 'Measured width, mm'), ('thickness_mm', 'Measured thickness, mm'),
    ('span_mm', 'Between the supports, mm (300)'))],
    'action': dict(label='Work out the stiffness', method='POST', path='/executeSolutionStepped', body_template=dict(
        solutionName='shelving-run-strip-result', inputParams={n: '{%s}' % n for n in ('sample', 'grams', 'sag_mm', 'width_mm', 'thickness_mm', 'span_mm')}, targetRuntime='python_backend')),
    'submit_label': 'Work out the stiffness', 'success_text': 'Stiffness worked out.'}

SEED_STRUCTURAL_SHELVING_PAGE_DISPLAYS = [_page(
    'structural-shelving', 'structural-shelving',
    'Structural Shelving: small shelves of one size and one task, made in many materials and ways, as case studies. What each teaches, what is predicted, what limits it, and the test pieces that turn a '
    'prediction into a measurement. Predictions are models, not measurements.',
    'StructuralCaseStudy',
    [_row(0, [_table('structural-cases', 0, 12, 'Case studies (click one)', 'StructuralCaseStudy', columns='display_name,material_ref,stress_text,holds_each,holds_all,compartments,storage_text,techniques_json,tags,twin_ref,twin_note,state,teaches,weakest,predicted_json,measured_json,open_json,our_tools_only',
                     select_field='name', select_scope='case', selected_value=_C, searchable=True, search_placeholder='plywood, bent, wire, brittle, grain ...',
                     description='One row = one shelf in one material and way of making; all of them have the same task: four drawers of 82 x 69 x 44 mm filled solid with steel, about 2 kg each: nothing usual weighs more in that room, so what a drawer holds beyond it is reserve. '
                                 'stress_text: how many times the planned load its hardest worked part allows. holds_all: tipping sets it, 2.5 times over. All computed, none measured. predicted_json: computed figures with '
                                 'their limits, null = open. measured_json: read from a real one. A case that fails is kept.')], min_height=420),
     _row(1, [_table('structural-samples-case', 0, 12, 'Test pieces of the case picked', 'StructuralSample', columns='display_name,technique,direction,size_mm_json,how,predicted_value,pass_value,measured_value,unit,gives,state',
                     filter_field='case_ref', filter_value=_C, empty_text='Pick a case study above.', description='The same rows as below, for one case.')], min_height=240),
     _row(2, [_table('structural-samples', 0, 8, 'All test pieces', 'StructuralSample', columns='display_name,material_ref,direction,how,predicted_value,pass_value,measured_value,unit,gives,state', searchable=True,
                     search_placeholder='across, corner, springback, wire ...',
                     description='One row = one test piece: what to do with it, what we expect to read, the least it must reach, and what was read. Two pieces that differ only in direction show how far a material '
                                 'depends on direction.'),
              _component('structural-strip-form', 1, 4, 'A strip was measured', 'door-form', _STRIP,
                         description='Lay the strip on two supports, hang weight in the middle, measure the sag. Out comes its stiffness and how far it lies from the figure our searches use.')], min_height=420),
     _row(3, [_table('structural-ranges', 0, 12, 'Where to search', 'StructuralParameterRange', columns='display_name,material_ref,direction,span_mm,low,high,unit,set_by,reachable,basis', searchable=True,
                     search_placeholder='aluminium, 150, strength ...',
                     description='One row = one parameter of one material at one size: low = the least that will do and what sets it, high = the most our tools can work (empty = not held). Measured pieces move both ends.')],
          min_height=420),
     _row(4, [_table('structural-sizes', 0, 12, 'Growing the small shelves', 'StructuralSizePoint', columns='display_name,drawers,planned_each_kg,planned_all_kg,inside_l,stretched_holds,stretched_text,fitted_text,fitted_governs,weight_text,carries_text,space_text,push_text,unknown_text',
                     searchable=True, search_placeholder='aluminium wider, sag, ledge, deeper 150 ...',
                     description='One row = one shelf at one size. One size is changed at a time from the small shelf of 82 x 69 mm drawers on 2 levels; every drawer is planned full of solid steel, the feet are found anew. stretched: '
                                 'with the small shelf\'s thickness, and which limit comes first (below 1.00 it fails). fitted: the lightest stock of ours that holds, with ribs under the drawers where a plain floor will not do. Computed, none built.')], min_height=420),
     _row(5, [_table('structural-sources', 0, 12, 'Published tests', 'StructuralSourceStudy', columns='display_name,material,reinforcement,size_mm_json,loading,first_crack_mpa,most_mpa,scatter,teaches,differs_json,strength_usable,read,cite',
                     searchable=True, search_placeholder='geopolymer, basalt, carbon, size ...',
                     description='One row = one test from the literature. What it teaches holds at our size too; its strength figure only when strength_usable says so: differs_json names what is not alike. size: span, '
                                 'width, thickness.')], min_height=360)],
    title='Structural Shelving', scope_query=['case'])]

for _display in SEED_STRUCTURAL_SHELVING_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)
