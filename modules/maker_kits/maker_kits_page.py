"""
@module maker_kits.maker_kits_page

`/display/maker-kits` - Maker Kits (arc kit-1): derive the kit for an assembly, then read its lines (from the bill of
materials) and the Gridfinity bins of its printed box (shelving's rows). Generic tables, door-forms and seeded
solutions only.
"""
import json as _json

from polariApiServer.module_pages_seed import _component, _page, _row, _table

_K = '{scope:kit}'


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


def _form(solution, fields, submit, success):
    return {'fields': [{'name': n, 'label': l} for n, l in fields],
            'action': _run(solution, submit, {n: '{%s}' % n for n, _l in fields}),
            'submit_label': submit, 'success_text': success}


_DERIVE = _form('maker-kit-run-derive', [
    ('title', 'Kit title'), ('assembly', 'Assembly it becomes (MechAssembly name)'),
    ('container_design', 'Pack in a recorded shelving design (blank = generate a kit box)'),
    ('container_params_json', 'Kit box parameters, JSON (optional)'),
    ('destination', 'maker | assembly-microfactory'), ('parent_kit', 'Part of kit (optional, kit:...)'),
    ('capability', 'Printer for the box and bins, e.g. voron-0.2-fdm')],
    'Derive the kit', 'Derived - pick it in the table.')
_STATUS = _form('maker-kit-run-set-status', [('kit', 'Kit (kit:...)'),
                                             ('status', 'planned | kitted | shipped | ingested | assembled')],
                'Set status', 'Updated.')

SEED_KITS_PAGE_DISPLAYS = [_page(
    'maker-kits', 'maker-kits',
    'Maker Kits: the parts to make one assembly, organised in a printed box with Gridfinity bins, ready for a maker '
    'to build by hand or for an assembly microfactory. A machine is a kit of kits, one per sub-assembly. Lines come '
    'from the assembly\'s bill of materials; the box and bins are shelving designs.',
    'MakerKit',
    [_row(0, [_table('kits', 0, 8, 'Kits - click one', 'MakerKit',
                     columns='title,assembly_ref,parent_kit_ref,destination,status,line_count,part_count,bin_lines,'
                             'loose_lines,unknown_size_lines,container_design_ref',
                     select_field='current_ref', select_scope='kit', selected_value=_K,
                     description='One row = one kit. bin_lines are packed in Gridfinity bins, loose_lines are too big '
                                 'for a bin and travel loose in the box, unknown_size_lines have no size held yet '
                                 '(a named gap).'),
              _component('kit-derive', 1, 4, 'Derive a kit', 'door-form', _DERIVE,
                         description='The lines are derived from the assembly; nothing is typed in.')],
          min_height=280),
     _row(1, [_table('kit-lines', 0, 8, 'What is in the kit', 'MakerKitLine',
                     columns='variant_ref,count,route,material,size_mm_json,packing,access,access_basis,bin_refs_json,'
                             'cost,currency,unpriced,print_hours', filter_field='kit_ref', filter_value=_K,
                     empty_text='Pick a kit above.',
                     description='One row = one part variant and how many. route print = made by printing, buy = '
                                 'bought. A cost of -1 is not priced (see unpriced). access: side-drawer (light, '
                                 'in a drawer in the side of the box) or top-lift (heavy or bulky, lifted from '
                                 'above out of the top tray), from the loaded bin mass against the lightest open '
                                 'robot arm payload.'),
              _component('kit-status', 1, 4, 'Kit status', 'door-form', _STATUS)], min_height=280),
     _row(2, [_table('kit-container', 0, 12, 'The container - labels and handling', 'MakerKitContainerPart',
                     columns='piece_kind,access_mode,made_by,material,label_method,label_text,grip_options_json,'
                             'human_grip,robot_grip,lid_or_lip,handling_status,gaps_json', filter_field='kit_ref', filter_value=_K,
                     empty_text='Pick a kit above.',
                     description='One row = one piece of the container (box, baseplate, bin). Each is labelled by '
                                 'how it was made: printed-in (text in the same print) or laser-engraved (plywood). '
                                 'Each must be handled by human and robotic hands: a human grip, a robot grip and a '
                                 'lid or lip; an empty cell is a feature not designed yet.')]),
     _row(3, [_table('kit-handlers', 0, 7, 'Who handles kits - open robot arms and the human hand', 'KitHandler',
                     columns='label,kind,licence,open_by_rule,payload_g,payload_basis,jaw_min_mm,jaw_max_mm,'
                             'finger_mm,finger_basis,pull_N,pull_basis,source',
                     description='The numbers grips and access modes are checked against, each with its basis (V '
                                 'maker page, I third party, D derived). -1 = not stated, never guessed.'),
              _table('kit-grips', 1, 5, 'Grip options', 'KitGripOption',
                     columns='label,access_mode,use,dims_json,handlers_json,basis,status',
                     description='Grip features a container can carry; handlers_json says which handlers can use '
                                 'each (yes / no / unknown from finger size and jaw span). Proposed, not yet '
                                 'printed or tested.')]),
     _row(4, [_table('kit-kits', 0, 12, 'Kits and their cost, print hours and gaps', 'MakerKit',
                     columns='title,cost_json,print_hours_json,gaps_json,words',
                     description='Cost per currency (never converted): parts, the container, the Gridfinity grid. '
                                 'Raw materials only. Print hours are a separate account.')])],
    title='Maker Kits',
    scope_query=['kit'])]

_S = '{scope:store}'        # with a comma before it the filter is a set: with no store picked an empty one, so no parts are shown instead of the parts of every store
_KEEP = _form('kit-run-storage-keep', [
    ('title', 'Name of the store'), ('parts_list', 'Parts list, e.g. voron-0.2 or openarm-own-a'), ('kits', 'For how many products'),
    ('products_json', 'Or several products, JSON: [{"parts_list": "voron-0.2", "kits": 5}, {"parts_list": "openarm-own-b7", "kits": 2}]'),
    ('form', 'auto | kit (carried boxes) | bench (drawers under the work top)'), ('arms', 'Robot arms on the bench (blank = none)'),
    ('robot_ready', 'For how many products parts are set out for a robot (blank = 1 with an arm)'), ('cradle', 'Room for a turning cradle: yes (blank = none)'), ('rank', 'cost | retrieval (fewest drawers opened)'),
    ('access', 'Who must get hold of the larger parts: hand | gripper | both (blank = packed tight, not judged)'),
    ('carriage', 'What carries the arm that fetches: overhead-gantry (sets trays on the top) | bench-gantry | front-gantry-tray | front-gantry-level | front-gantry | fixed-on-top | rail-on-top (blank = not judged)'),
    ('top_use', 'What its top is for: workspace | storage only (blank = workspace for a bench)'), ('handover', 'How parts get to the assembly: on the same top | a person carries it | a machine carries it (blank = not settled)'),
    ('materials_json', 'Materials, JSON: ["plywood", "steel"] (blank = both)'), ('knobs_json', 'Other choices, JSON, e.g. {"bench_height_mm": 850} (optional)')],
    'Search and keep', 'Kept - pick it in the table. Nothing passes? The row says why.')

SEED_KITS_PAGE_DISPLAYS.append(_page(
    'kit-storage', 'kit-storage',
    'Kit Storage: from a parts list to the boxes or the bench that hold it, and the place of every part. Small stores become boxes a person can carry, large ones drawers under the work top. '
    'Calculated from sheet prices and simple strength rules; none has been built yet. A bench with arms takes a few minutes to search.',
    'KitStorageDesign',
    [_row(0, [_table('stores', 0, 8, 'Stores - click one', 'KitStorageDesign',
                     columns='title,verdict,form,top_use,handover,tray_place_ref,assembly_ref,material,boxes,drawers,wide_mm,deep_mm,high_mm,empty_and_full_kg,kinds,pieces,total_usd,sheet_usd,trays_usd,drawers_opened,reached',
                     select_field='current_ref', select_scope='store', selected_value=_S,
                     description='One row = one store that was asked for. Prices are sheet and trays only: no screws, no slides, no work.'),
              _component('store-search', 1, 4, 'Search a store', 'door-form', _KEEP, description='The cheapest store that passes every limit is kept under its name.')], min_height=320),
     _row(1, [_table('store-places', 0, 12, 'Where every part lies', 'KitStoragePlace',
                     columns='part,pieces,words,from_left_mm,from_front_mm,place_mm,shares_with,robot_grip_json', filter_field='design_ref', filter_value=',' + _S, empty_text='Pick a store above.',
                     description='Drawers count from the bottom. from left / from front = the corner of the place, in the tray or straight in the drawer. A robot grip is given where every piece has a place of its own.')], min_height=320),
     _row(2, [_table('store-reasons', 0, 7, 'Why the other sizes fell out, and what nobody has checked', 'KitStorageDesign', columns='title,why_this_form,built_by,refused_json,not_checked_json,asked_json'),
              _table('store-lists', 1, 5, 'Parts lists to choose from', 'KitPartsList', columns='name,display_name,source,licence,left_out_json,notes',
                     description='A new product needs one row here: size, weight and number of every part.')]),
     _row(3, [_table('store-arms', 0, 6, 'Arms a bench may carry', 'KitBenchArm', columns='name,build_ref,is_default,lifts_kg,kg,reach_mm,motors,not_yet'),
              _table('store-sheets', 1, 6, 'Sheet materials', 'KitSheetMaterial', columns='name,floors_mm_json,usd_m2_mm,plan_mpa,blank_mm_json,basis')]),
     _row(5, [_table('store-carriages', 0, 12, 'Where an arm may stand that fetches from a bench', 'KitArmCarriage', columns='display_name,name,attached_to,serves,frame_ref,before_edge_mm,heights_from,heights_mm_json,along_step_mm,cabinets_level,basis')]),
     _row(6, [_table('store-tray-places', 0, 5, 'The marked place on a workbench where trays are set', 'KitTrayPlace', columns='display_name,name,tray_size_mm_json,end,from_end_mm,behind_edge_mm,set_by_json,basis'),
              _table('store-tray-loads', 1, 7, 'What lies where in each tray', 'KitTrayLoad', columns='trayful,thing,from_left_mm,from_front_mm,room_mm,grip_over_floor_mm,from_drawer', filter_field='design_ref', filter_value=',' + _S, empty_text='Pick a store above.',
                     description='In the order the trays come. An arm that assembles takes them from the marked place, whoever set the tray there.')], min_height=320),
     _row(4, [_table('store-knobs', 0, 12, 'The choices behind the search', 'KitStorageKnobs', columns='name,knobs_json,basis_json')])],
    title='Kit Storage', scope_query=['store']))

for _display in SEED_KITS_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows']:
        for _item in _r['items']:
            if _item['componentProps']['componentName'] == 'class-rows-table':
                _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
    _display['_converge'] = ('definition',)
