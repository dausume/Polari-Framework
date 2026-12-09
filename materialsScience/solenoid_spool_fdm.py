"""
@module materialsScience.solenoid_spool_fdm

mpe-9 (Dustin 2026-12-06): a solenoid spool (bobbin) printed on a standard FDM printer in PLA or PLA+, optionally
epoxy-coated, with printed grooves that guide the first layer of wire. This module holds the printability rules, the
spool material limits and the sizing that turns a design into a printable one. solenoid_geometry.generate applies it
when a design carries spool={'kind': 'fdm', ...}; designs without it are unchanged.

Printer (PRINTER): PrusaSlicer's own defaults for a 0.4 mm nozzle (PrusaResearch bundle 2.5.18, commit b3f8eff2e9dc,
prusa3d/PrusaSlicer-settings-prusa-fff, read 2026-12-06):
  [print:*common*]   perimeter_extrusion_width = 0.45, perimeters = 2
  [print:*0.20mm*]   layer_height = 0.2, top_solid_layers = 5, bottom_solid_layers = 4
  [printer:*common*] min_layer_height = 0.07, nozzle_diameter = 0.4 (MK3S; MK4 the same min)
  finest stock 0.4-nozzle print profiles: 0.10mm DETAIL @MK4 0.4 / 0.10mm FAST DETAIL @MK4IS 0.4 (layer 0.10)
The nozzle 0.4 is also the shop-profile ManufacturingLimit scale:nozzle_diameter rows (shopprofiles_seed, cited).

Rules (each derived from the printer numbers, or a knob that says it is one):
  wall      the tube wall prints as at least one closed line on each face: wall >= 2 x line width (0.9 mm), plus
            the groove depth cut out of it
  flange    printed flat, axis vertical: at least 2 x line width thick AND at least one default bottom skin
            (bottom_solid_layers x 0.20 mm = 0.8 mm): max = 0.9 mm
  slot      the lead slot is a gap in the layer plane: a gap narrower than one line width closes when printed, so
            slot >= line width (0.45 mm), else 1.5 x wire OD
  groove    helical, pitch = the first wire layer's pitch, circular profile of the wire radius, depth GROOVE_DEPTH_OD
            x OD (KNOB, ASSUMED: a quarter of the OD seats the wire and keeps the crest land). With the axis vertical
            the groove is resolved by LAYERS: od / layer >= GROOVE_MIN_LAYERS (KNOB, ASSUMED: below 4 layers per turn
            the groove is a staircase, not a seat), at the finest stock layer (0.10 mm); not printable -> no groove,
            stated (the wire is then layer-wound against the flanges, as usual for fine wire)
  two-piece the body (tube + lower flange, lower flange on the bed) and the cap (upper flange ring) print separately
            with no supports; the cap slides over the tube end with CAP_FIT_RADIAL (KNOB, ASSUMED: a glue / epoxy fit)
  overhang  the groove's upper flank is an overhang of acos((a - depth) / a) from vertical (60 deg at a quarter OD),
            over a height under two layers: reported, not a failure
  bore      FDM holes print undersize (no tolerance is cited here): the bore is to be reamed / drilled to size;
            a bore coat reduces the plunger clearance by its thickness: checked
  coating   epoxy is not a heat rating: XTC-3D states no thermal limit at all; MG 832C has Tg 53 C. The spool's
            limit stays the printed polymer's heat deflection temperature. A coat thicker than the groove depth fills
            the groove: the groove is to be masked (checked)

Material limits (SPOOL_MATERIALS) come from the material rows (mech.custom.material_printing, cited datasheets).
"""
import math

PRINTER = {
    'name': 'standard FDM, 0.4 mm nozzle (PrusaSlicer 2.5.18 PrusaResearch defaults)',
    'nozzle_mm': 0.4, 'line_width_mm': 0.45, 'perimeters': 2, 'layer_mm': 0.20, 'top_solid_layers': 5,
    'bottom_solid_layers': 4, 'min_layer_mm': 0.07, 'fine_layer_mm': 0.10,
    'source': 'prusa3d/PrusaSlicer-settings-prusa-fff PrusaResearch/2.5.18.ini @ b3f8eff2e9dc (read 2026-12-06): '
              '[print:*common*] perimeter_extrusion_width = 0.45, perimeters = 2; [print:*0.20mm*] layer_height = 0.2, '
              'top_solid_layers = 5, bottom_solid_layers = 4; [printer:*common*] min_layer_height = 0.07; '
              '0.10mm DETAIL @MK4 0.4 / 0.10mm FAST DETAIL @MK4IS 0.4',
}
GROOVE_DEPTH_OD = 0.25          # KNOB (ASSUMED)
GROOVE_MIN_LAYERS = 4.0         # KNOB (ASSUMED)
CAP_FIT_RADIAL_M = 0.0001       # KNOB (ASSUMED): 0.1 mm radial glue fit of the cap ring over the tube
COAT_ZONES = ('bore', 'flange-faces', 'groove')


def spool_material_limit(material):
    """{'material', 'limit_C', 'basis', 'source', 'tg_C'} from the cited material rows (lowest heat deflection
    temperature entered for the material)."""
    from mech.custom.material_printing import cited_printed_values, spool_new_materials
    sections = list(cited_printed_values().get(material, []))
    for m in spool_new_materials():
        if m['name'] == material:
            sections += m['sections']
    vals = {}
    for _sec, _cond, _model, vs in sections:
        for v in vs:
            vals.setdefault(v['property'], v)
    hdt, tg = vals.get('heatDeflection'), vals.get('glassTransition')
    if hdt is None:
        return {'material': material, 'limit_C': None, 'basis': 'no heat deflection temperature held'}
    return {'material': material, 'limit_C': hdt['value'], 'tg_C': tg['value'] if tg else None,
            'basis': 'heat deflection temperature (%s), the lowest datasheet value entered' % hdt.get('conditions'),
            'source': hdt.get('source'), 'note': hdt.get('notes')}


def coating_info(coating):
    if not coating:
        return None
    from mech.custom.material_printing import spool_new_materials
    m = next((x for x in spool_new_materials() if x['name'] == coating), None)
    if m is None:
        raise ValueError('unknown coating %r (have: epoxy-xtc3d, epoxy-832c)' % coating)
    vals = {}
    for _s, _c, _m, vs in m['sections']:
        for v in vs:
            vals[v['property']] = v
    out = {'material': coating, 'tg_C': vals.get('glassTransition', {}).get('value'),
           'max_service_C': vals.get('maxServiceTemperature', {}).get('value'),
           'per_coat_max_m': vals.get('layerHeight', {}).get('value'),
           'thermal_rating': 'none stated' if 'glassTransition' not in vals and 'maxServiceTemperature' not in vals
           else 'Tg %s C, service max %s C' % (vals.get('glassTransition', {}).get('value'),
                                               vals.get('maxServiceTemperature', {}).get('value'))}
    return out


def rules(printer=PRINTER):
    w, lay = printer['line_width_mm'] * 1e-3, printer['layer_mm'] * 1e-3
    return {'wall_min_m': 2 * w, 'flange_min_m': max(2 * w, printer['bottom_solid_layers'] * lay),
            'slot_min_m': w, 'groove_layer_m': printer['fine_layer_mm'] * 1e-3}


def groove(wire_od_m, printer=PRINTER):
    """Groove geometry and printability for a wire OD."""
    r = rules(printer)
    a = wire_od_m / 2
    depth = GROOVE_DEPTH_OD * wire_od_m
    layers = wire_od_m / r['groove_layer_m']
    ok = layers >= GROOVE_MIN_LAYERS
    return {'printable': ok, 'depth_m': depth if ok else 0.0, 'radius_m': a, 'layersPerPitch': layers,
            'minLayers': GROOVE_MIN_LAYERS, 'layer_m': r['groove_layer_m'],
            'overhangFromVerticalDeg': math.degrees(math.acos((a - depth) / a)),
            'crestLand_m': wire_od_m - 2 * math.sqrt(a * a - (a - depth) ** 2),
            'why': ('%.2f layers per turn at %.2f mm layers >= %g' if ok else
                    'only %.2f layers per turn at the finest stock %.2f mm layer (< %g): a printed groove would be a '
                    'staircase, not a seat; the wire is layer-wound against the flanges instead')
                   % (layers, r['groove_layer_m'] * 1e3, GROOVE_MIN_LAYERS)}


def fdm_variant(base, material='pla', coating=None, coat_zones=('bore', 'flange-faces'), coats=1, printer=PRINTER,
                title_suffix=None, coat_thickness_m=None):
    """A DESIGNS entry made printable: walls / flanges raised to the rules (never lowered), groove decided, the
    sizing recorded in 'fdmSizing'. Housing, window depth and coil length are kept: the housing grows outward with a
    thicker wall; a thicker flange shortens the window (the layout then needs more layers: checked by generate)."""
    from materialsScience.solenoid_geometry import DESIGNS
    d = dict(DESIGNS[base]) if isinstance(base, str) else dict(base)
    r = rules(printer)
    g = groove(d['wire_od_m'], printer)
    wall_need = r['wall_min_m'] + g['depth_m']
    changes = {}
    for key, need in (('spool_wall_m', wall_need), ('spool_flange_m', r['flange_min_m'])):
        if d[key] < need - 1e-12:
            new = math.ceil(need * 1e4 - 1e-9) / 1e4            # up to the next 0.1 mm
            changes[key] = {'was': d[key], 'now': new, 'rule_min': need}
            d[key] = new
    coat = coating_info(coating)
    d['spool'] = {'kind': 'fdm', 'material': material, 'coating': coating, 'coatZones': list(coat_zones) if coating else [],
                  'coats': coats if coating else 0, 'printer': dict(printer), 'groove': g,
                  'construction': 'two-piece: body (tube + lower flange, printed lower flange on the bed, axis '
                                  'vertical) + cap (upper flange ring, printed flat), no supports; cap glued over the '
                                  'tube end (radial fit %.2f mm, ASSUMED)' % (CAP_FIT_RADIAL_M * 1e3),
                  'coatingInfo': coat, 'coatThickness_m': coat_thickness_m}
    d['fdmSizing'] = {'rules': r, 'changes': changes, 'groove': g}
    d['title'] = d['title'] + (title_suffix or ' (printed %s spool%s)' % (material.upper().replace('-PLUS', '+'),
                                                                             ', %s coat' % coating if coating else ''))
    d['sources'] = dict(d['sources'], spool='printed %s (material rows, cited); sizing by solenoid_spool_fdm rules '
                                            '(PrusaSlicer 0.4 nozzle defaults)' % material)
    return d


def checks(d, gen_geom):
    """Printability / coating / bore checks for a generated FDM design. gen_geom: {'bore_clearance_m', 'slot_w_m'}."""
    sp = d['spool']
    r = rules(sp['printer'])
    bl = d.get('bore_liner')
    tube_check = ({'check': 'bore liner: the tube is a bought %s tube (%s), not printed' % (
        bl['material'], bl['key']), 'ok': True, 'detail': '%.2f x %.2f mm (%s)' % (
            bl['od_m'] * 1e3, bl['wall_m'] * 1e3, bl['source'][:60])} if bl else
        {'check': 'FDM: tube wall >= 2 line widths + groove depth', 'ok': d['spool_wall_m'] >= r['wall_min_m'] +
         sp['groove']['depth_m'] - 1e-12, 'detail': '%.2f mm vs %.2f mm' % (d['spool_wall_m'] * 1e3,
                                                                            (r['wall_min_m'] + sp['groove']['depth_m']) * 1e3)})
    out = [
        tube_check,
        {'check': 'FDM: flanges >= max(2 line widths, one bottom skin)', 'ok': d['spool_flange_m'] >= r['flange_min_m'] - 1e-12,
         'detail': '%.2f mm vs %.2f mm' % (d['spool_flange_m'] * 1e3, r['flange_min_m'] * 1e3)},
        {'check': 'FDM: lead slot >= one line width', 'ok': gen_geom['slot_w_m'] >= r['slot_min_m'] - 1e-12,
         'detail': '%.3f mm vs %.2f mm' % (gen_geom['slot_w_m'] * 1e3, r['slot_min_m'] * 1e3)},
    ]
    coat = sp.get('coatingInfo')
    if coat:
        per = sp.get('coatThickness_m') or coat['per_coat_max_m']
        if per is None:
            out.append({'check': 'coat thickness known (needed for the bore / groove checks)', 'ok': False,
                        'detail': '%s states no per-coat thickness (a potting compound): give coat_thickness_m'
                                  % coat['material']})
            return out
        t = per * sp['coats']
        if 'bore' in sp['coatZones']:
            out.append({'check': 'coated bore keeps plunger clearance (coat %.2f mm x %d)' % (per * 1e3, sp['coats']), 'ok': gen_geom['bore_clearance_m'] - t > 0,
                'detail': 'clearance %.2f mm - coat %.2f mm = %.2f mm' % (
                    gen_geom['bore_clearance_m'] * 1e3, t * 1e3, (gen_geom['bore_clearance_m'] - t) * 1e3)})
        if 'groove' in sp['coatZones'] and sp['groove']['printable']:
            out.append({'check': 'coat does not fill the wire groove', 'ok': t < sp['groove']['depth_m'],
                        'detail': 'coat %.2f mm vs groove depth %.3f mm' % (t * 1e3, sp['groove']['depth_m'] * 1e3)})
    return out


def thermal_verdict(spool, hot_spot_K, winding_mean_K=None):
    """The printed spool against the steady winding hot spot (the spool face touches the winding's inner surface,
    the hottest place when heat leaves outward: a conservative spool temperature)."""
    lim = spool_material_limit(spool['material'])
    coat = spool.get('coatingInfo')
    if lim.get('limit_C') is None or hot_spot_K is None:
        return {'ok': None, 'why': 'no limit or no hot spot', 'limit': lim}
    t_c = hot_spot_K - 273.15
    margin = lim['limit_C'] - t_c
    v = {'ok': margin > 0, 'spoolFaceC': t_c, 'limitC': lim['limit_C'], 'marginK': margin, 'limit': lim,
         'basis': 'steady winding hot spot (two-node model, cycle-averaged heat) vs the spool polymer\'s heat '
                  'deflection temperature; the spool face is taken at the hot spot (conservative)'}
    if coat:
        v['coating'] = {'material': coat['material'], 'rating': coat['thermal_rating'],
                        'aboveCoatTg': (coat['tg_C'] is not None and t_c > coat['tg_C'])}
    return v
