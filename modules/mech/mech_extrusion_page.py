"""
@module mech.mech_extrusion_page

`/display/mech-beams` - extrusion beams as a no-code page over the MechExtrusion* rows (custom/extrusion_rows over
custom/families/extrusion_lattice and extrusion_beam):

  beams       beams (click one = scope `beam`): segments along the axis (click one = scope `segment`; edit length;
              remove), transitions with their continuity, slot runs, the machined segment's cells (machine away /
              restore), the process (printed / machined-from-stock), the math definition download
  profiles    the sections beams are made of: presets and editable copies (click one = scope `profile`), new beam
              from a profile, append to the selected beam, downloads
  configure   the selected profile's grid and length, and its elements - cells, cores, exposed sides, boundaries,
              junctions (click one = scope `element`) - beside the kinds each can take
  slots       the profile's slots and channels; catalogue: systems and every kind with its requirements

Every table reads a row class through the generic CRUDE door; every button runs a seeded solution; downloads are the
generic row action's then_download. No custom door.
"""
import json as _json

from polariApiServer.module_pages_seed import _page, _row, _table, _tab

_B = '{scope:beam}'
_S = '{scope:segment}'
_P = '{scope:profile}'
_E = '{scope:element}'
_F = '{scope:fitting}'


def _run(solution, label, params, **extra):
    return dict(label=label, method='POST', path='/executeSolutionStepped',
                body_template=dict(solutionName=solution, inputParams=params, targetRuntime='python_backend'), **extra)


def _elements(item_id, index, title, etype, description):
    return _table(item_id, index, 4, title, 'MechExtrusionElement', columns='label,kind_ref', filter_field='listed_under',
                  filter_value=_P + ':' + etype, select_field='element_key', select_scope='element', selected_value=_E,
                  max_height=300, description=description)


def _kinds(item_id, index, title, cls, columns, applies, description):
    return _table(item_id, index, 4, title, cls, columns=columns, filter_field='applies_to' if applies else '',
                  filter_value=applies, description=description,
                  row_action=_run('mech-run-extrusion-set-kind', 'Use on element', dict(profile=_P, element=_E, kind='{name}')))


def _materials(item_id, index, segments, title, solution, params, description):
    """Any core material (the one material model: MaterialsScienceMaterial) with a 'use' button."""
    return _table(item_id, index, segments, title, 'MaterialsScienceMaterial', columns='name,display_name,material_kind,category',
                  max_height=300, row_action=_run(solution, 'Use', params), description=description)


def _beam_tab():
    return _tab('beam', 'Beam', [
        _row(0, [_table('beam-segments', 0, 7, 'Segments along the axis - click one', 'MechExtrusionSegment',
                        columns='position,kind,profile_ref,machined_from,removed_cells,start_mm,length_mm,area_mm2,valid',
                        column_formats='area_mm2:fixed:1', filter_field='listed_under', filter_value=_B,
                        select_field='name', select_scope='segment', selected_value=_S, edit_fields='length_mm',
                        edit_action=_run('mech-run-extrusion-beam-set-length', 'Save',
                                         dict(beam='{beam_ref}', segment='{position}', value='{value}')),
                        row_action=_run('mech-run-extrusion-beam-remove-segment', 'Remove', dict(beam='{beam_ref}', segment='{position}')),
                        empty_text='Pick a beam above.',
                        description='One row = one length of the beam. A profile segment uses a profile (Profiles tab: Append '
                                    'to beam); a machined segment is an earlier profile segment with whole cells machined away.'),
                 _table('beam-machine', 1, 5, 'Machine a copy of a segment', 'MechExtrusionSegment', columns='position,kind,profile_ref',
                        filter_field='listed_under', filter_value=_B,
                        row_action=_run('mech-run-extrusion-beam-machine', 'Add machined copy', dict(beam='{beam_ref}', segment='{position}')),
                        description='Adds a 100 mm machined segment at the end, cut from this profile segment (the stock). '
                                    'Then pick it and machine cells away below.')],
             css_class='side-by-side', min_height=240),
        _row(1, [_table('beam-cells', 0, 5, 'Cells of the selected machined segment', 'MechExtrusionSegmentCell',
                        columns='cell,state', filter_field='listed_under', filter_value=_S,
                        row_action=_run('mech-run-extrusion-beam-toggle-cell', 'Machine away / restore',
                                        dict(beam='{beam_ref}', segment='{segment}', cell='{cell}')),
                        empty_text='Pick a machined segment.',
                        description='Machining a cell away removes that sub-beam over this segment only. The faces left are '
                                    'raw cuts, not slots.'),
                 _table('beam-transitions', 1, 7, 'Transitions', 'MechExtrusionTransition',
                        columns='position,at_mm,continuous_cells,overlap_mm2,overlap_fraction,ok,changes',
                        column_formats='overlap_fraction:fixed:2', filter_field='listed_under', filter_value=_B,
                        description='Rule: at least one cell runs through every transition and the two sections share '
                                    'material. changes lists what differs at that station.')],
             css_class='side-by-side', min_height=220),
        _row(2, [_table('beam-runs', 0, 7, 'Slot runs along the beam', 'MechExtrusionSlotRun',
                        columns='side,kind,start_mm,end_mm,ends', filter_field='listed_under', filter_value=_B, max_height=320,
                        description='Each open slot\'s continuous runs. A run that reaches neither end takes drop-in T-nuts only.'),
                 _table('beam-process', 1, 5, 'How the beam is made', 'MechExtrusionSupportKind', columns='label,requires',
                        filter_field='applies_to', filter_value='process',
                        row_action=_run('mech-run-extrusion-beam-set-process', 'Use for beam', dict(beam=_B, process='{name}')),
                        description='Machined-from-stock: one profile segment is the stock and every other segment must lie '
                                    'inside it.')],
             css_class='side-by-side', min_height=220),
        _row(3, [_materials('beam-materials', 0, 7, 'Make the beam in any material', 'mech-run-extrusion-beam-set-material',
                            dict(beam=_B, material='{name}'), 'Every material in the one material model (mech, waxes, composites, '
                            'bio-steel ...). Mass and E*I follow its sections.'),
                 _table('beam-material-status', 1, 5, 'Beam material', 'MechExtrusionBeam',
                        columns='material_ref,mass_kg,min_ei_x_nm2,min_ei_y_nm2,material_status',
                        column_formats='mass_kg:fixed:3,min_ei_x_nm2:fixed:0,min_ei_y_nm2:fixed:0', filter_field='name', filter_value=_B,
                        description='-1 = unassessed (the material holds no density or modulus); the status says which.')],
             css_class='side-by-side', min_height=240),
        _row(4, [_table('beam-make-fittings', 0, 4, 'Fittings for this beam', 'MechExtrusionBeam', columns='name,status',
                        filter_field='name', filter_value=_B,
                        row_action=_run('mech-run-extrusion-beam-fittings', 'Make end caps and covers', dict(beam='{name}')),
                        description='An end cap for each end face and a flush cover for every slot run.'),
                 _table('beam-fittings', 1, 8, 'This beam\'s fittings', 'MechExtrusionFitting', columns='kind,at,status,hole_count,mass_g',
                        column_formats='mass_g:fixed:1', filter_field='listed_under', filter_value=_B, max_height=300,
                        row_action=_run('mech-run-extrusion-fitting-evaluate', 'Evaluate', dict(fitting='{name}')),
                        description='See the Fittings tab for downloads.')],
             css_class='side-by-side', min_height=200),
    ], description='Pick a beam on the top table. Profiles become segments from the Profiles tab.')


def _profiles_tab():
    return _tab('profiles', 'Profiles (sections)', [
        _row(0, [_table('ext-profiles', 0, 12, 'Profiles - click one', 'MechExtrusionProfile',
                        columns='label,system_ref,nx,ny,status,slot_count,area_mm2,mass_kg_per_m,ixx_mm4,iyy_mm4,wx_mm3,wy_mm3,like',
                        column_formats='area_mm2:fixed:1,mass_kg_per_m:fixed:3,ixx_mm4:fixed:0,iyy_mm4:fixed:0,wx_mm3:fixed:0,wy_mm3:fixed:0',
                        filter_field='listed', filter_value='yes', select_field='name', select_scope='profile', selected_value=_P,
                        row_action=_run('mech-run-extrusion-copy', 'Copy as editable', dict(profile='{name}'),
                                        then_scope=dict(key='profile', **{'from': 'profile'})),
                        max_height=380,
                        description='Presets follow catalogue layouts (like column) in Polari\'s own section design. Mass at '
                                    '2.70 g/cm3; I and W about the centroid. Copy one to configure it.')], min_height=280),
        _row(1, [_table('ext-to-beam', 0, 4, 'Use the selected profile', 'MechExtrusionProfile', columns='name,status',
                        filter_field='name', filter_value=_P,
                        row_action=_run('mech-run-extrusion-beam-append', 'Append to selected beam', dict(beam=_B, profile='{name}')),
                        empty_text='Pick a profile above.', description='Adds a 100 mm segment of it at the end of the selected beam.'),
                 _table('ext-new-beam', 1, 4, 'New beam', 'MechExtrusionProfile', columns='name,status', filter_field='name',
                        filter_value=_P,
                        row_action=_run('mech-run-extrusion-beam-new', 'New beam from profile', dict(profile='{name}'),
                                        then_scope=dict(key='beam', **{'from': 'beam'})),
                        empty_text='Pick a profile above.', description='One segment, at the profile\'s length.'),
                 _table('ext-downloads', 2, 2, 'Drawing', 'MechExtrusionProfile', columns='name',
                        filter_field='name', filter_value=_P,
                        row_action=_run('mech-run-extrusion-drawing', 'Section SVG', dict(profile='{name}'), then_download=True),
                        empty_text='Pick a profile above.', description='The section drawn from the math definition.'),
                 _table('ext-download-json', 3, 2, 'Math definition', 'MechExtrusionProfile', columns='name',
                        filter_field='name', filter_value=_P,
                        row_action=_run('mech-run-extrusion-definition', 'Download JSON', dict(profile='{name}'), then_download=True),
                        empty_text='Pick a profile above.', description='MathShape CSG + Matrix equation rows of one section.')],
             css_class='side-by-side', min_height=140),
        _row(2, [_materials('profile-materials', 0, 6, 'Make the profile in any material', 'mech-run-extrusion-set-material',
                            dict(profile=_P, material='{name}'), 'Editable profiles only (copy a preset first).'),
                 _table('profile-processes', 1, 2, 'Process', 'MechExtrusionSupportKind', columns='label', filter_field='applies_to',
                        filter_value='profile-process',
                        row_action=_run('mech-run-extrusion-set-process', 'Use', dict(profile=_P, process='{name}'))),
                 _table('profile-material-status', 2, 4, 'Material result', 'MechExtrusionProfile',
                        columns='material_ref,process,mass_kg_per_m,e_axial_gpa,ei_x_nm2,ei_y_nm2,material_status',
                        column_formats='mass_kg_per_m:fixed:3,ei_x_nm2:fixed:0,ei_y_nm2:fixed:0', filter_field='name', filter_value=_P,
                        description='E along the axis (E1 for orthotropic); E*I in N m2; -1 = unassessed.')],
             css_class='side-by-side', min_height=240),
    ])


def _configure_tab():
    return _tab('configure', 'Configure profile', [
        _row(0, [_table('ext-parameters', 0, 5, 'Grid and length', 'MechExtrusionParameter', columns='label,value,unit',
                        filter_field='profile_ref', filter_value=_P, edit_fields='value', edit_enabled_field='editable',
                        edit_action=_run('mech-run-extrusion-set-parameter', 'Save', dict(profile='{profile_ref}', key='{key}', value='{value}')),
                        empty_text='Pick a profile on the Profiles tab.',
                        description='One numeric control per row. Presets are fixed: copy one to edit.'),
                 _table('ext-requirements', 1, 7, 'Status and requirement failures', 'MechExtrusionProfile',
                        columns='name,editable,status,problems_json', filter_field='name', filter_value=_P,
                        row_action=_run('mech-run-extrusion-evaluate', 'Evaluate', dict(profile='{name}')),
                        description='problems_json lists each failing rule with its element. A refused configuration is '
                                    'kept so it can be fixed here.')],
             css_class='side-by-side', min_height=200),
        _row(1, [_elements('ext-cells', 0, 'Cells - click one', 'cell', 'What ties each cell\'s core to its walls, or a void cell.'),
                 _elements('ext-cores', 1, 'Cores - click one', 'core', 'The centre of each occupied cell.'),
                 _elements('ext-junctions', 2, 'Junctions - click one', 'junction',
                           'Interior vertices where four occupied cells meet.')],
             css_class='side-by-side', min_height=240),
        _row(2, [_kinds('ext-cell-kinds', 0, 'Cell supports', 'MechExtrusionSupportKind', 'label,requires', 'cell', 'Use on a cell.'),
                 _kinds('ext-core-kinds', 1, 'Core kinds', 'MechExtrusionSupportKind', 'label,requires', 'core', 'Use on a core.'),
                 _kinds('ext-junction-kinds', 2, 'Junction kinds', 'MechExtrusionSupportKind', 'label,requires', 'junction',
                        'Use on a junction.')],
             css_class='side-by-side', min_height=200),
        _row(3, [_elements('ext-sides', 0, 'Exposed sides - click one', 'side', 'Outer faces and faces around a void cell (N/E/S/W).'),
                 _elements('ext-boundaries', 1, 'Cross boundaries - click one', 'boundary',
                           'The shared face of two occupied cells (E = to the right, N = above).'),
                 _table('ext-side-kinds', 2, 4, 'Side kinds', 'MechExtrusionSideKind', columns='label,slotted,requires',
                        row_action=_run('mech-run-extrusion-set-kind', 'Use on element', dict(profile=_P, element=_E, kind='{name}')),
                        description='Use on a side.')],
             css_class='side-by-side', min_height=240),
        _row(4, [_kinds('ext-boundary-kinds', 0, 'Boundary kinds', 'MechExtrusionSupportKind', 'label,requires', 'boundary',
                        'Use on a boundary.')], min_height=160),
    ], description='Select an editable profile, pick an element, then a kind for it. Requirements are re-checked on every change.')


def _fittings_tab():
    return _tab('fittings', 'Fittings', [
        _row(0, [_table('fittings', 0, 12, 'Joining plates, end caps and slot covers - click one', 'MechExtrusionFitting',
                        columns='label,kind,system_ref,listed_under,at,status,thickness_mm,hole_mm,screw,head,hole_count,mass_g,material,reference',
                        column_formats='mass_g:fixed:1', filter_field='listed', filter_value='yes', select_field='name',
                        select_scope='fitting', selected_value=_F, max_height=380,
                        row_action=_run('mech-run-extrusion-fitting-copy', 'Copy as editable', dict(fitting='{name}'),
                                        then_scope=dict(key='fitting', **{'from': 'fitting'})),
                        description='Generated from the system table. Hole pitch = system pitch with the first hole half a pitch '
                                    'in; holes ISO 273 fine or medium. The reference column names the published plate whose '
                                    'layout the rules reproduce (dimensions only; no source geometry is copied).')], min_height=300),
        _row(1, [_table('fitting-params', 0, 4, 'Parameters', 'MechExtrusionParameter', columns='label,value,unit',
                        filter_field='profile_ref', filter_value=_F, edit_fields='value', edit_enabled_field='editable',
                        edit_action=_run('mech-run-extrusion-fitting-set-parameter', 'Save', dict(fitting='{profile_ref}', key='{key}', value='{value}')),
                        empty_text='Pick an editable plate (copy one first).', description='Pads on the system pitch; 0 thickness = material table.'),
                 _table('fitting-choices', 1, 5, 'Plate choices', 'MechExtrusionSupportKind', columns='label,requires',
                        filter_field='applies_to', filter_value='plate-shape,plate-material,plate-fit,plate-head,plate-hull', max_height=300,
                        row_action=_run('mech-run-extrusion-fitting-set-choice', 'Use on plate', dict(fitting=_F, choice='{name}')),
                        description='Shape, material, hole fit, head and hull fill of the selected editable plate.'),
                 _table('fitting-status', 2, 3, 'Status and download', 'MechExtrusionFitting', columns='name,status,problems_json',
                        filter_field='name', filter_value=_F,
                        row_action=_run('mech-run-extrusion-fitting-definition', 'Download JSON', dict(fitting='{name}'), then_download=True),
                        empty_text='Pick a fitting above.', description='MathShape + Matrix rows of the fitting.')],
             css_class='side-by-side', min_height=240),
        _row(2, [_materials('fitting-materials', 0, 8, 'Make the fitting in any material', 'mech-run-extrusion-fitting-set-material',
                            dict(fitting=_F, material='{name}'), 'Editable fittings only.'),
                 _table('fitting-material-status', 1, 4, 'Fitting material', 'MechExtrusionFitting', columns='material_ref,mass_g,material_status',
                        column_formats='mass_g:fixed:1', filter_field='name', filter_value=_F)],
             css_class='side-by-side', min_height=220),
    ])


def _slots_tab():
    return _tab('slots', 'Slots and catalogue', [
        _row(0, [_table('ext-slots', 0, 12, 'Slots and channels of the selected profile', 'MechExtrusionSlot',
                        columns='element,kind,face_x_mm,face_y_mm,outward,opening_mm,depth_mm,undercut_mm',
                        filter_field='listed_under', filter_value=_P, empty_text='Pick and evaluate a profile.',
                        description='Interface points for T-nuts, slot keys and brackets. opening 0 = covered channel.')]),
        _row(1, [_table('ext-systems', 0, 12, 'Systems (series)', 'MechExtrusionSystem',
                        columns='name,pitch_mm,slot_opening_mm,slot_lip_mm,slot_depth_mm,slot_undercut_mm,bore_mm,end_tap,wall_mm,'
                                'tie_mm,core_radius_mm,source',
                        row_action=_run('mech-run-extrusion-refresh', 'Refresh catalogue', {}),
                        description='Slot interface values cite their source (EXTRUSION_FASTENER_TABLES.md); walls, ties and '
                                    'core are Polari\'s own design. Refresh re-lists and re-evaluates the presets.')]),
        _row(2, [_table('ext-all-sides', 0, 6, 'Side kinds', 'MechExtrusionSideKind', columns='name,label,slotted,channel,requires'),
                 _table('ext-all-supports', 1, 6, 'Every other kind', 'MechExtrusionSupportKind', columns='name,applies_to,label,requires')],
             css_class='side-by-side'),
    ])


SEED_MECH_EXTRUSION_PAGE_DISPLAYS = [_page(
    'mech-beams', 'mech-beams',
    'Extrusion beams: lattice profiles (an N x M grid of cells, each cell, core, side, boundary and junction configured '
    'separately) placed in segments along the beam axis, with transition rules checked and section properties, mass, '
    'slot runs and end taps computed from the math definition.',
    'MechExtrusionBeam',
    [_row(0, [_table('beams', 0, 12, 'Beams - click one', 'MechExtrusionBeam',
                     columns='label,process,length_mm,segment_count,status,mass_kg,min_ixx_mm4,min_iyy_mm4,through_cells,end_taps,problems_json',
                     column_formats='mass_kg:fixed:3,min_ixx_mm4:fixed:0,min_iyy_mm4:fixed:0',
                     filter_field='listed', filter_value='yes', select_field='name', select_scope='beam', selected_value=_B,
                     row_action=_run('mech-run-extrusion-beam-evaluate', 'Evaluate', dict(beam='{name}')),
                     empty_text='No beams yet: on the Profiles tab pick a profile and press New beam from profile.',
                     description='One row = one beam. min I = the weakest segment\'s second moment. through_cells = sub-beams '
                                 'that run the whole length.')], min_height=200),
     _row(1, [_table('beam-download', 0, 12, 'Math definition of the selected beam', 'MechExtrusionBeam', columns='name,identity',
                     column_formats='identity:sha', filter_field='name', filter_value=_B,
                     row_action=_run('mech-run-extrusion-beam-definition', 'Download JSON', dict(beam='{name}'), then_download=True),
                     empty_text='Pick a beam above.', description='Every segment\'s MathShape prism, unioned, plus Matrix equation rows.')],
          min_height=110)],
    title='Extrusion beams',
    tabs=[_beam_tab(), _profiles_tab(), _configure_tab(), _fittings_tab(), _slots_tab()],
    scope_query=['beam', 'segment', 'profile', 'element', 'fitting'])]

# Re-read every table after a solution changes rows (the shape /display/mechanical uses).
for _display in SEED_MECH_EXTRUSION_PAGE_DISPLAYS:
    _definition = _json.loads(_display['definition'])
    for _r in _definition['rows'] + [r for t in _definition.get('tabs') or [] for r in t['rows']]:
        for _item in _r['items']:
            _item['componentProps']['inputs']['refreshKey'] = '{scope:rev}'
    _display['definition'] = _json.dumps(_definition)
