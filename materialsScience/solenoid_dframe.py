"""
@module materialsScience.solenoid_dframe

mpe-17 V5, family F2: a D-frame solenoid built ENTIRELY from flat, epoxy-coated electrical-steel sheets (Dustin
2026-12-06: "focus on using sheets laminated with epoxy, multiple shapes using those"), with a printed rectangular
bobbin. Every magnetic part is the same sheet stack (depth d), so every flux path lies in the sheet plane: the
laminations run ALONG the flux by construction (bh_curves.stacked_curve 'along').

Section (sheet plane, plunger axis = +y, origin at the bottom-yoke centre):
    top yoke     y in [Y - t, Y], with an opening |x| < w_p/2 + c for the plunger (c = side clearance)
    legs         |x| in [X/2 - t, X/2], y in [t, Y - t]
    bottom yoke  y in [0, t], full width
    pole         |x| <= w_p/2, y in [t, y_pole]          (fixed stop)
    plunger      |x| <= w_p/2, y in [y_pole + s, y_pole + s + L_p] at rest (s = stroke = working gap), its top
                 passes through the top-yoke opening (parasitic side gap c)
    coil sides   go at +x, return at -x: x in [w_p/2 + c + wall, w_p/2 + c + wall + depth_w], y between the
                 bobbin flanges
Flux continuity (derived): each leg and each yoke carries half of the plunger's flux: t = w_p / 2.
Bobbin: printed (solenoid_spool_fdm rules), inner rectangle (w_p + 2c) x (d + 2c), wall / flanges / groove as the
round spool; turns are rounded rectangles: perimeter at offset s from the bobbin core = 2 (a + b) + 2 pi s.
What is NOT modelled: end turns and the field past the stack faces (2-D), the bobbin's corner fill (rounded turns
assumed), thermal of a rectangular winding (an equivalent round winding with the same inner perimeter: labelled).
"""
import math

RHO_CU_20C = 1.0 / 58e6          # ohm m, IEC 60028 (as solenoid_geometry)


def generate(p):
    """p: {'w_p_m', 'depth_m' (stack depth), 'stroke_m', 'coil_len_m' (between flanges + 2 flanges), 'window_m'
    (winding depth), 'wire_d_m', 'wire_od_m', 'fill', 'clearance_m', 'end_gap_m', 'spool': fdm dict (material,
    printer), 'sf', 'sheet_m', 'epoxy_m'}  -> {'ok', 'regions', 'coils', 'parts', 'turns', 'R_ohm_20C', 'box',
    'size', 'checks', 'thermalEquivalent', 'labels'}"""
    from materialsScience import solenoid_spool_fdm as sf
    rules = sf.rules(p['spool'].get('printer') or sf.PRINTER)
    g = sf.groove(p['wire_od_m'])
    wall = math.ceil((rules['wall_min_m'] + g['depth_m']) / 1e-4 - 1e-9) * 1e-4
    tf = max(math.ceil(rules['flange_min_m'] / 1e-4 - 1e-9) * 1e-4, wall)
    wp, d, s, c = p['w_p_m'], p['depth_m'], p['stroke_m'], p['clearance_m']
    t = wp / 2.0
    x_in = wp / 2 + c                          # bobbin bore half-width
    x_w0 = x_in + wall                          # winding inner face
    x_w1 = x_w0 + p['window_m']
    X2 = x_w1 + p.get('leg_gap_m', 0.0005) + t  # half outer width
    h_coil = p['coil_len_m']
    y_b0 = t                                    # bobbin sits on the bottom yoke
    y_b1 = y_b0 + h_coil
    Y = y_b1 + t
    y_pole = y_b0 + p.get('pole_frac', 0.25) * h_coil
    # residual gap at full stroke: a non-magnetic stop shim (0.1 mm ASSUMED unless given), as end_gap_m in the round
    # family; it also keeps an air layer for the Maxwell shell at the seated position
    eg = max(float(p.get('end_gap_m') or 0.0), 0.0001)
    L_p = (Y - (y_pole + s + eg)) + t           # plunger top stands proud of the top yoke by t (guidance)
    checks = []
    if y_pole + s + eg + 1e-12 >= Y - t:
        checks.append({'check': 'stroke fits below the top yoke', 'ok': False,
                       'detail': 'pole top %.2f mm + stroke %.2f mm >= %.2f mm' % (y_pole * 1e3, s * 1e3, (Y - t) * 1e3)})
    od = p['wire_od_m']
    win_h = h_coil - 2 * tf
    per_layer = int(math.floor(win_h / od + 1e-9))
    layers = int(math.floor((p['window_m'] + g['depth_m']) / od + 1e-9))
    fit = per_layer * layers
    fit_margin = min(win_h, p['window_m'] + g['depth_m']) / od - 1.0
    turns = int(p['fill'] * fit)
    if turns < 1:
        return {'ok': False, 'error': 'the bobbin window holds no turn', 'fitMargin': fit_margin, 'checks': checks}
    # rounded-rectangle turns: layer k at offset s_k from the bobbin core rectangle (w_p + 2c + 2 wall) x (d + 2c + 2 wall)
    a0, b0 = 2 * x_w0, d + 2 * (c + wall)
    length, left = 0.0, turns
    lay_list = []
    for k in range(layers):
        n = min(per_layer, left)
        sk = (k + 0.5) * od - g['depth_m']     # layer centre offset from the bobbin core (layer 1 sits in the groove)
        lay_list.append({'index': k, 'n': n, 'offset_m': sk})
        length += n * (2 * (a0 + b0) + 2 * math.pi * sk)
        left -= n
        if left <= 0:
            break
    R20 = RHO_CU_20C * length / (math.pi * p['wire_d_m'] ** 2 / 4)
    build = layers if turns >= fit else math.ceil(turns / per_layer)
    x_pack1 = x_w0 - g['depth_m'] + build * od
    regions, names = [], []

    def reg(name, x0, y0, x1, y1):
        regions.append({'x0': x0, 'y0': y0, 'x1': x1, 'y1': y1})
        names.append(name)
    reg('plunger', -wp / 2, y_pole + s + eg, wp / 2, y_pole + s + eg + L_p)
    reg('bottom-yoke', -X2, 0.0, X2, t)
    reg('leg-left', -X2, t, -X2 + t, Y - t)
    reg('leg-right', X2 - t, t, X2, Y - t)
    reg('top-yoke-left', -X2, Y - t, -x_in, Y)
    reg('top-yoke-right', x_in, Y - t, X2, Y)
    reg('pole', -wp / 2, t, wp / 2, y_pole)
    pack_y0, pack_y1 = y_b0 + tf, y_b0 + tf + min(turns, per_layer) * od
    coils = [{'x0': x_w0 - g['depth_m'], 'y0': pack_y0, 'x1': x_pack1, 'y1': pack_y1, 'sign': 1, 'turns': turns},
             {'x0': -x_pack1, 'y0': pack_y0, 'x1': -(x_w0 - g['depth_m']), 'y1': pack_y1, 'sign': -1, 'turns': turns}]
    if x_pack1 > X2 - t - 1e-12:
        checks.append({'check': 'winding clears the legs', 'ok': False})
    # printed bobbin: outer box (x) 2 (x_w1) wide (flanges), depth d + 2c + 2 wall + 2 window, height h_coil
    bob = {'w_mm': 2 * x_w1 * 1e3, 'd_mm': (d + 2 * (c + wall + p['window_m'])) * 1e3, 'h_mm': h_coil * 1e3}
    checks += [{'check': 'FDM bobbin wall >= rule + groove', 'ok': wall >= rules['wall_min_m'] + g['depth_m'] - 1e-12},
               {'check': 'FDM flange >= rule', 'ok': tf >= rules['flange_min_m'] - 1e-12}]
    # stack: sheets in the depth
    pitch = p['sheet_m'] + 2 * p['epoxy_m']
    n_sheets = int(math.ceil(d / pitch - 1e-9))
    # equivalent round winding for the thermal network (same inner perimeter, same build, same height)
    perim = 2 * (a0 + b0)
    r_eq0 = perim / (2 * math.pi)
    therm = {'r_inner_m': r_eq0, 'r_outer_m': r_eq0 + (x_pack1 - (x_w0 - g['depth_m'])), 'height_m': pack_y1 - pack_y0,
             'z0_m': pack_y0, 'turns': turns, 'note': 'EQUIVALENT round winding: same inner perimeter %.1f mm, same '
             'build and height (rectangular winding thermal not modelled)' % (perim * 1e3)}
    box = {'width_m': 2 * X2 * 6, 'height_m': (Y + L_p) * 5}
    xoff, yoff = box['width_m'] / 2, box['height_m'] / 2 - Y / 2
    for r in regions + coils:
        r['x0'] += xoff
        r['x1'] += xoff
        r['y0'] += yoff
        r['y1'] += yoff
    # the generator's own layout for detailed rendering (solenoid_geometry_bundle): solver frame = the region frame
    # (x across, y along the stroke, offset by xoff / yoff); depth z across the stack, centred on 0
    layout = {'xoff_m': xoff, 'yoff_m': yoff, 'depth_m': d, 'clearance_m': c, 'wall_m': wall, 'flange_m': tf,
              'x_in_m': x_in, 'x_w0_m': x_w0, 'x_w1_m': x_w1, 'window_m': p['window_m'], 'leg_t_m': t,
              'y_b0_m': y_b0 + yoff, 'y_b1_m': y_b1 + yoff, 'y_pole_m': y_pole + yoff, 'plunger_len_m': L_p,
              'core_a_m': a0, 'core_b_m': b0, 'per_layer': per_layer, 'layers': lay_list,
              'y_first_m': pack_y0 + yoff + od / 2, 'wire_od_m': od, 'wire_d_m': p['wire_d_m'], 'groove': g,
              'sheet_m': p['sheet_m'], 'epoxy_m': p['epoxy_m'], 'stack_pitch_m': pitch, 'n_sheets': n_sheets,
              'stacking_factor': p['sf']}
    return {'ok': all(c['ok'] for c in checks), 'regions': regions, 'names': names, 'coils': coils, 'turns': turns,
            'layout': layout,
            'turnsFit': fit, 'fitMargin': fit_margin, 'R_ohm_20C': R20, 'wireLengthM': length, 'box': box,
            'depthM': d, 'nSheets': n_sheets, 'bobbin': bob, 'thermalEquivalent': therm, 'checks': checks,
            'size': {'width_mm': 2 * X2 * 1e3, 'height_mm': (Y + t) * 1e3, 'depth_mm': d * 1e3},
            'massSteelKg': 7700 * p['sf'] * d * sum((r['x1'] - r['x0']) * (r['y1'] - r['y0']) for r in regions),
            'plungerMassKg': 7700 * p['sf'] * d * wp * L_p, 'stroke_m': s, 'endGapM': eg, 'labels': [
                'F2 D-frame, all parts one epoxy-coated sheet stack (flux along the sheets)',
                '2-D field in the sheet plane: end turns / field past the stack faces not modelled',
                'thermal: equivalent round winding (same inner perimeter)'],
            'error': '' if all(c['ok'] for c in checks) else 'checks failed'}


def force_over_stroke(gen, current, curve, fractions=(0.0, 0.5, 1.0), cell_m=None):
    """Plunger force (+y toward the pole is NEGATIVE y here: the pole is below) at fractions of the stroke, planar
    engine, every part on `curve` (a stacked 'along' curve name). -> {'ok', 'points': [{x_m, force_N, peakB_T}]}"""
    from materialsScience.engines.fem_planar_magnetostatic_nl import solve_planar_magnetostatic_nl
    out = []
    s = gen['stroke_m']
    for f in fractions:
        x = f * s                               # plunger moved DOWN toward the pole by x
        regs = [dict(r, bh=curve) for r in gen['regions']]
        regs[0] = dict(regs[0], y0=regs[0]['y0'] - x, y1=regs[0]['y1'] - x)
        cell = cell_m or min(0.0005, (gen['regions'][0]['x1'] - gen['regions'][0]['x0']) / 16)
        res = solve_planar_magnetostatic_nl(gen['box']['width_m'], gen['box']['height_m'], gen['depthM'],
                                            coils=gen['coils'], regions=regs, current=current, refine=6,
                                            mesh_focus={'cell_m': cell}, force_bodies={'plunger': [0]})
        if not res.get('ok'):
            return {'ok': False, 'error': 'x = %g m: %s' % (x, res.get('error'))}
        if res['bodyForceRefused'].get('plunger'):
            return {'ok': False, 'error': res['bodyForceRefused']['plunger']}
        out.append({'x_m': x, 'force_N': -res['bodyForceN']['plunger'][1], 'peakB_T': res['peakBT']})
    return {'ok': True, 'points': out}
