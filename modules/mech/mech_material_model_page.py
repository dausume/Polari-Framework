"""
@module mech.mech_material_model_page

`/display/materials` - the one material model as a no-code page: every core material (whichever module contributed
it), its sections and values with their basis, its constituents, and its coverage per physics. Coverage says, for each
kind of simulation or check, whether the material is valid, provisional (derived / knob / prior / stand-in values,
listed), invalid (missing properties, named) or excluded (declared not applicable); the '*' row lists every
vocabulary property not accounted for. Programs read the same MaterialCoverage rows before trusting a material.
"""
import json as _json

from polariApiServer.module_pages_seed import _page, _row, _table, _tab

_M = '{scope:material}'


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


SEED_MATERIAL_MODEL_PAGE_DISPLAYS = [_page(
    'materials', 'materials',
    'The one material model: core materials from every module, their sections and values, and their validity for '
    'each kind of simulation.',
    'MaterialsScienceMaterial',
    [_row(0, [_table('materials', 0, 12, 'Materials - click one', 'MaterialsScienceMaterial',
                     columns='name,display_name,material_kind,category,aliases_json,tags_json', select_field='name',
                     select_scope='material', selected_value=_M, max_height=380,
                     row_action=_run('mech-run-material-coverage', 'Grade coverage', dict(material='{name}')),
                     description='One row = one material, whichever module contributed it. Grade coverage re-checks it '
                                 'against every physics requirement.')], min_height=300),
     _row(1, [_table('material-coverage', 0, 12, 'Validity per physics', 'MaterialCoverage',
                     columns='physics,condition,status,missing_json,provisional_json,excluded_json,unaccounted_count,gaps_json',
                     filter_field='material_name', filter_value=_M, empty_text='Pick a material, then Grade coverage.',
                     description='valid: trusted values. provisional: derived / knob / prior / stand-in values (listed). '
                                 'invalid: missing properties (named). excluded: declared not applicable. The * row '
                                 'lists every vocabulary property not accounted for, by section.')], min_height=260)],
    title='Materials',
    tabs=[
        _tab('values', 'Sections and values', [
            _row(0, [_table('material-sections', 0, 12, 'Sections (sub-objects)', 'MaterialSection',
                            columns='section,condition,model,status,contributed_by,axes_note,notes', filter_field='material_name',
                            filter_value=_M, description='One row = one sub-object: a section in one condition (temper, '
                                                         'orientation, finish, process). status not-applicable = declared absent.')]),
            _row(1, [_table('material-values', 0, 12, 'Values', 'MaterialPropertyValue',
                            columns='section,property,direction,kind,value,low,high,text_value,unit,basis,is_prior,source,notes',
                            filter_field='material_name', filter_value=_M, max_height=420,
                            row_action=_run('mech-run-material-view', 'Download material JSON', dict(material='{material_name}'),
                                            then_download=True),
                            description='Canonical SI units. basis: cited (source given), measured, derived (rule given), '
                                        'knob (stated assumption); is_prior = verify before design use.')]),
            _row(2, [_table('material-constituents', 0, 12, 'Constituents', 'MaterialConstituent',
                            columns='constituent_name,role,volume_fraction,weight_fraction,form,aspect_ratio,orientation,source',
                            filter_field='material_name', filter_value=_M, description='-1 = fraction not held.')])]),
        _tab('physics', 'Physics requirements', [
            _row(0, [_table('physics-requirements', 0, 12, 'What each simulation needs', 'MaterialPhysicsRequirement',
                            columns='name,display_name,consumers,slots_json,required_sections_json,optional_json',
                            row_action=_run('mech-run-material-coverage', 'Grade all materials', {}),
                            description='A slot lists alternatives, preferred first; a later alternative makes the result '
                                        'provisional. Rows are editable.')])])],
    scope_query=['material'])]

for _display in SEED_MATERIAL_MODEL_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows'] + [r for t in _definition.get('tabs') or [] for r in t['rows']]:
        for _item in _r['items']:
            _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
