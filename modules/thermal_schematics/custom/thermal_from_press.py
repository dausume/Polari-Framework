"""
@module thermal_schematics.custom.thermal_from_press

arc tsc-1, test case 1: the HEAT PATH OF A HOT PRESS (mech_press) as a thermal schematic. The press check could only say
`hydraulic_side_temp` unknown / needs-check (it knew the flux through the board, not where that heat goes); here the
bottom platen, its insulation board and the cylinder-side plate (bolster) become a network, solved at both ends of the
environment's ambient range, and the hydraulic side is graded against the 65 C oil / equipment limit (mech_press LIMITS,
Enerpac L4215 Rev B, 2018).

    platen  --(conduction: board k A / t)-->  bolster  --(cooling)-->  ambient
       ^ heater on a thermostat at the platen temperature (heater_W_cm2 x panel area)

Cooling of the bolster, from the design's cylinder_side_cooling:
    none                   natural convection from its lower face (horizontal plate, hot side down) + radiation
    ventilated-gap         a fan stream (gap_flow_m3_h, stated) through a gap (gap_mm) under the bolster: the stream
                           carries the heat away (airflow) and the bolster gives it to the gap air (forced plate)
    water-cooled-bolster   the bolster is taken at the cooling water temperature (water_C, stated) - ideal cooling;
                           the run reports the heat load the water must take (W and BTU/h); the channel design is not
                           modelled (said in the gaps)

Said, never hidden: the bolster face temperature is used as the hydraulic side's (an upper bound - the cylinders sit
further from the heat); only the bottom platen is modelled (the cylinders are under it); platen edge losses are not
modelled (no platen thickness on the design), so the heater duty is a lower bound.
"""
import json

from thermal_schematics.custom.thermal_solve import _g, _num, _rows
from thermal_schematics.objects.thermal._shared import PROV

HYDRAULIC_PART = 'press-hydraulic-side'


def _design(manager, design, panel, drive, temperature_C, pressure_MPa):
    if design:
        d = next((r for r in _rows(manager, 'MechPressDesign') if _g(r, 'name') == design), None)
        if d is None:
            return None, 'no MechPressDesign %r' % design
        return ({k: _g(d, k) for k in ('name', 'panel_x_mm', 'panel_y_mm', 'temperature_C', 'heater_W_cm2',
                                       'insulation_ref', 'insulation_mm', 'cylinder_side_cooling', 'frame_material')},
                '')
    from mech_press.custom.press_design import generate
    try:
        X, Y = (float(v) for v in str(panel or '1000x1000').lower().split('x'))
    except ValueError:
        return None, 'panel must be <x mm>x<y mm>, got %r' % panel
    g = generate(manager, X, Y, float(pressure_MPa or 5.0), drive or 'electric', T=float(temperature_C or 200.0))
    if not g.get('design'):
        return None, g.get('error') or 'press not generated'
    d = dict(g['design'])
    d.setdefault('name', 'press:generated-%dx%d-%s' % (X, Y, drive or 'electric'))
    return d, ''


def schematic_rows(manager, design='', panel='', drive='', temperature_C='', pressure_MPa='', cooling='',
                   water_C='', gap_flow_m3_h='', gap_mm='', environment='thermal-env:workshop'):
    """The ThermalSchematic / ThermalNode / ThermalElement row dicts for a press, or {'ok': False, 'error'}."""
    d, why = _design(manager, design, panel, drive, temperature_C, pressure_MPa)
    if d is None:
        return {'ok': False, 'error': why}
    from mech_press.custom.press_design import _part
    X, Y = _num(d.get('panel_x_mm')), _num(d.get('panel_y_mm'))
    T, w2 = _num(d.get('temperature_C')), _num(d.get('heater_W_cm2'))
    ins = _part(manager, d.get('insulation_ref') or '')
    lam = _num(_g(ins, 'conductivity_W_mK')) if ins is not None else None
    t_ins = _num(d.get('insulation_mm'))
    cool = cooling or d.get('cylinder_side_cooling') or 'none'
    if not (X and Y and T):
        return {'ok': False, 'error': 'press design needs panel_x_mm, panel_y_mm and temperature_C'}
    A = X * Y / 1e6
    key = str(d.get('name') or 'press').replace('press:', '')
    sch = 'thermal:press-%s-%s' % (key, cool)
    gaps = ['platen edge losses not modelled (no platen thickness): the heater duty is a lower bound',
            'only the bottom platen (the cylinder side) is modelled',
            'the bolster face temperature stands for the hydraulic side (an upper bound)']
    nodes = [dict(key='platen', display_name='Bottom platen (heated)', material_ref=d.get('frame_material') or ''),
             dict(key='bolster', display_name='Bolster / cylinder-side plate', part_ref=HYDRAULIC_PART,
                  material_ref=d.get('frame_material') or ''),
             dict(key='ambient', display_name='Workshop air', boundary='ambient')]
    els = []
    if w2:
        els.append(dict(key='heater', kind_ref='thermal-el:heater', node_a='platen',
                        params_json=json.dumps({'P_max_W': w2 * X * Y / 100.0, 'set_C': T, 'band_K': 2.0}),
                        source_note='press design heater_W_cm2 x panel area; set point = platen temperature'))
    else:
        gaps.append('no heater_W_cm2 on the design: the platen is held at its temperature (no heater check)')
        nodes[0].update(boundary='fixed', fixed_C=T)
    els.append(dict(key='board', kind_ref='thermal-el:conduction', node_a='platen', node_b='bolster',
                    params_json=json.dumps({'area_m2': A, 'thickness_m': (t_ins or 0) / 1000.0,
                                            **({'k_W_mK': lam} if lam else {})}),
                    source_note='insulation board %s (%s), %s mm' % (d.get('insulation_ref'),
                                                                      'k from its datasheet row' if lam else
                                                                      'NO conductivity on its row', t_ins)))
    if cool == 'water-cooled-bolster':
        wc = _num(water_C)
        if wc is None:
            return {'ok': False, 'error': 'water-cooled bolster: state the cooling water temperature (water_C)'}
        nodes[1].update(boundary='fixed', fixed_C=wc)
        gaps.append('water cooling taken as ideal (bolster at %.1f C); the channel and flow are not designed - the run '
                    'gives the heat load the water must take' % wc)
    elif cool == 'ventilated-gap':
        q, gmm = _num(gap_flow_m3_h), _num(gap_mm)
        if not q or not gmm:
            return {'ok': False, 'error': 'ventilated gap: state the fan flow (gap_flow_m3_h) and the gap height (gap_mm)'}
        nodes.append(dict(key='gap-air', display_name='Air in the ventilated gap'))
        v = q / 3600.0 / (gmm / 1000.0 * Y / 1000.0)
        els += [dict(key='fan', kind_ref='thermal-el:airflow', node_a='ambient', node_b='gap-air',
                     params_json=json.dumps({'flow_m3_h': q}), source_note='stated fan flow'),
                dict(key='gap-convection', kind_ref='thermal-el:convection', node_a='bolster', node_b='gap-air',
                     params_json=json.dumps({'area_m2': A, 'correlation': 'forced-plate', 'length_m': X / 1000.0,
                                             'velocity_m_s': v}),
                     source_note='mean gap velocity = flow / (gap x width)')]
    else:
        els += [dict(key='bolster-convection', kind_ref='thermal-el:convection', node_a='bolster', node_b='ambient',
                     params_json=json.dumps({'area_m2': A, 'correlation': 'natural-horizontal-down',
                                             'length_m': min(X, Y) / 2000.0}),
                     source_note='lower face, hot side down; L_R = half the shorter side (Jaffer 2023 Eq. 57)'),
                dict(key='bolster-radiation', kind_ref='thermal-el:radiation', node_a='bolster', node_b='ambient',
                     params_json=json.dumps({'area_m2': A, 'emissivity_ref': 'steel-oxidised', 'view_factor': 1.0}),
                     source_note='lower face to the room')]
    ins_max = _num(_g(ins, 'max_temp_C')) if ins is not None else None
    windows = []
    if ins_max:
        windows.append(dict(name='thermal-window:%s|board-hot-face' % sch.replace('thermal:', ''),
                            display_name='Insulation board hot face', subject_ref=sch + '#platen', purpose='operate',
                            t_max_C=ins_max, given='max', basis='datasheet', near_margin_K=10.0,
                            consequence='damage-machine', source='%s max_temp_C (%s)' % (
                                d.get('insulation_ref'), _g(ins, 'source_url'))))
    srow = dict(name=sch, display_name='Press heat path: %s, %s' % (key, cool), subject_ref=d.get('name') or '',
                environment_ref=environment, states='hold', generated_by='tsc-from-press', gaps_json=json.dumps(gaps))
    for n in nodes:
        n.update(name='%s#%s' % (sch, n['key']), schematic_ref=sch)
    for e in els:
        e.update(name='%s#%s' % (sch, e['key']), schematic_ref=sch)
    return {'ok': True, 'schematic': srow, 'nodes': nodes, 'elements': els, 'windows': windows, 'design': d}


def _write_rows(manager, rows):
    from thermal_schematics.objects.thermal.ThermalElement import ThermalElement
    from thermal_schematics.objects.thermal.ThermalNode import ThermalNode
    from thermal_schematics.objects.thermal.ThermalSchematic import ThermalSchematic
    from thermal_schematics.objects.thermal.ThermalWindow import ThermalWindow
    have = {_g(r, 'name') for r in _rows(manager, 'ThermalSchematic')}
    if rows['schematic']['name'] in have:
        return 'kept: %s already held (delete it to regenerate)' % rows['schematic']['name']
    ThermalSchematic(manager=manager, is_prior=False, provenance_id=PROV, **rows['schematic'])
    for n in rows['nodes']:
        ThermalNode(manager=manager, is_prior=False, provenance_id=PROV, **n)
    for e in rows['elements']:
        ThermalElement(manager=manager, is_prior=False, provenance_id=PROV, **e)
    held = {_g(r, 'name') for r in _rows(manager, 'ThermalWindow')}
    for w in rows['windows']:
        if w['name'] not in held:
            ThermalWindow(manager=manager, is_prior=False, provenance_id=PROV, **w)
    return 'written'


def from_press(manager=None, design='', panel='', drive='', temperature_C='', pressure_MPa='', cooling='', water_C='',
               gap_flow_m3_h='', gap_mm='', environment='', write='yes', **_):
    """A press's heat path as a thermal schematic, solved at both ambient ends; the hydraulic side graded vs 65 C.
    design = a MechPressDesign name, or (blank) a press generated from panel / drive / temperature_C / pressure_MPa."""
    from thermal_schematics.custom.thermal_solve import evaluate, _write
    environment = environment or 'thermal-env:workshop'
    rows = schematic_rows(manager, design, panel, drive, temperature_C, pressure_MPa, cooling, water_C, gap_flow_m3_h,
                          gap_mm, environment)
    if not rows.get('ok'):
        return rows
    res = evaluate(manager, None, environment, bundle=rows)
    if not res.get('ok'):
        return res
    res['design'] = {k: rows['design'].get(k) for k in ('name', 'panel_x_mm', 'panel_y_mm', 'temperature_C',
                                                        'heater_W_cm2', 'insulation_ref', 'insulation_mm')}
    res['rows'] = {'nodes': rows['nodes'], 'elements': rows['elements'], 'windows': rows['windows']}
    if str(write or 'yes').lower() in ('yes', 'true', '1') and manager is not None \
            and getattr(manager, 'objectTables', None) is not None:
        res['rows_written'] = _write_rows(manager, rows)
        res['run'] = _write(manager, res)
    return res
