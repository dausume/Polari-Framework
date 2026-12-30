"""
@module mech_gearbox.custom.gear_generator

Arc mdg (Dustin 2026-12-28: "a gear generator and gear generator page similar to those in traditional cad"). What a CAD
gear generator gives, from the gear math Polari already holds: type in teeth, module, pressure angle and profile shift,
get the gear drawn with its reference circles, a dimension table, and an outline to cut from.

  gear / internal gear   one gear, its teeth by a MechanicalGearToothGenerator row (tooth_generator): the default one
                         keeps clear of undercut and refuses a gear that is not (mathshapes.custom.gear_geometry);
                         mgt-involute-rack-cut draws the tooth a rack leaves, undercut and all
                         (gears.custom.rack_cut_tooth), and says what the undercut cost
  pair                   two gears in mesh at their working centre distance (pygears gives it for shifted pairs)
  planetary stage        sun, planets and ring placed in mesh (gears.custom.planetary_geometry), from tooth counts or
                         from a stage of a MechanicalGearboxDefinition row

Dimension table, all exact involute relations: pitch, base, tip and root diameters, circular and base pitch, tooth
thickness at the pitch circle, tip land, the span measurement over k teeth
    W = m cos(a) [ pi (k - 0.5) + z inv(a) ] + 2 x m sin(a),   k = round(z a / pi + 0.5)
and for a mesh the centre distance, working pressure angle and contact ratio
    external: [ sqrt(ra1^2 - rb1^2) + sqrt(ra2^2 - rb2^2) - a sin(aw) ] / (pi m cos(a))
    internal: [ sqrt(ra_p^2 - rb_p^2) - sqrt(ra_r^2 - rb_r^2) + a sin(aw) ] / (pi m cos(a))

The outline goes out as SVG and as DXF polylines at one unit per millimetre, and the same gears as MathShapeDefinition
parameter sets (family gear) for the 3-D shape tools. Shift sign: positive = thicker tooth, also for a ring.

Not modelled: backlash allowance (teeth are drawn at zero backlash; give fit_clearance_mm to step every flank back),
tip relief, crowning, helix (spur outlines only), tolerances.

@consumers mech_gearbox.mech_gearbox_seed (analyses mech-gear-generate / mech-gear-planetary), mech_gearbox_page
"""
import json
import math

GAPS = ['backlash allowance (drawn at zero backlash unless fit_clearance_mm is given)', 'tip relief and crowning',
        'helix (spur outlines only)', 'manufacturing tolerances']
FLANK = 10


def _f(v, d=None):
    return float(v) if v not in ('', None) else d


def member(teeth, module_mm, shift=0.0, internal=False, pressure_angle_deg=20.0, face_width_mm=1.0, bore_mm=0.0,
           rim_mm=None, fit_clearance_mm=0.0, addendum_coeff=None, center=(0.0, 0.0), rotation_deg=0.0, gen=None,
           manager=None):
    """(dict(params, object, derived, outline), None) or (None, why), by a tooth generator row (gen: the dict
    gearbox.tooth_generator gives; None = the default one). A generator that makes no internal gear leaves the ring
    to the default one. shift: positive = thicker tooth"""
    from mech_gearbox.custom import gearbox as GB
    base, why = GB.tooth_generator(manager, '')
    if base is None:
        return None, why
    g = gen or base
    if ('internal' if internal else 'external') not in g['applies_to']:
        g = base
    out, why = GB.call(g['member_ref'])(teeth, module_mm, shift, internal, pressure_angle_deg, face_width_mm, bore_mm,
                                        rim_mm, fit_clearance_mm, addendum_coeff, center, rotation_deg, g['knobs'])
    if out is not None:
        out['generator'] = g['name']
    return out, why


def involute_clear_profile(teeth, module_mm, shift, internal, knobs, addendum_coeff=None):
    """profile_ref of mgt-involute-clear"""
    from gears.custom import tooth_profile as TP
    return TP.generated(teeth, module_mm, shift, internal, addendum_coeff=addendum_coeff)


def rack_cut_profile(teeth, module_mm, shift, internal, knobs, addendum_coeff=None):
    """profile_ref of mgt-involute-rack-cut (external gears)"""
    from gears.custom import rack_cut_tooth as RC
    return RC.generated(teeth, module_mm, shift, **{k: knobs[k] for k in ('tip_round_coeff', 'dedendum_coeff',
                                                                         'addendum_coeff') if k in knobs})


def rack_cut_member(teeth, module_mm, shift=0.0, internal=False, pressure_angle_deg=20.0, face_width_mm=1.0,
                    bore_mm=0.0, rim_mm=None, fit_clearance_mm=0.0, addendum_coeff=None, center=(0.0, 0.0),
                    rotation_deg=0.0, knobs=None):
    """member_ref of mgt-involute-rack-cut: an external gear as a rack cuts it"""
    from gears.custom import rack_cut_tooth as RC
    knobs = knobs or {}
    t, why = RC.tooth(teeth, module_mm, shift, pressure_angle_deg, fit_clearance_mm=fit_clearance_mm or 0.0,
                      **{k: knobs[k] for k in ('tip_round_coeff', 'dedendum_coeff', 'addendum_coeff') if k in knobs})
    if t is None:
        return None, why
    bore = float(bore_mm or 0.0) / 2.0
    if bore >= t['r_f']:
        return None, 'the bore (radius %.4g) swallows the root circle (%.4g)' % (bore, t['r_f'])
    obj = dict(m=t['m'], z=t['z'], alpha=t['alpha'], r_p=t['r_p'], r_b=t['r_b'], r_a=t['r_a'], r_f=t['r_f'],
               face=float(face_width_mm or 1.0), bore=bore)
    derived = dict(pitchRadius=t['r_p'], baseRadius=round(t['r_b'], 6), tipRadius=round(t['r_a'], 6),
                   rootRadius=round(t['r_f'], 6), toothThicknessAtPitch=round(t['thickness_at_pitch'], 6),
                   tipLand=round(t['tip_land'], 6), undercutLimitTeeth=round(t['undercut_free_from_teeth'], 2),
                   cutterTipRound=round(t['rho'], 6), formRadius=round(t['form_radius'], 6), undercut=t['undercut'],
                   involuteLost=round(t['involute_lost_mm'], 6), neckThickness=round(t['neck_thickness'], 6),
                   neckRadius=round(t['neck_radius'], 6))
    return dict(params=None, object=obj, derived=derived, outline=RC.outline(t, center, rotation_deg), internal=False,
                shift=float(shift), center=[float(center[0]), float(center[1])], form_radius=t['form_radius']), None


def involute_clear_member(teeth, module_mm, shift=0.0, internal=False, pressure_angle_deg=20.0, face_width_mm=1.0,
                          bore_mm=0.0, rim_mm=None, fit_clearance_mm=0.0, addendum_coeff=None, center=(0.0, 0.0),
                          rotation_deg=0.0, knobs=None):
    """member_ref of mgt-involute-clear: the gear math object draws it and refuses undercut and pointed teeth"""
    from mathshapes.custom.gear_geometry import gear_coherence, gear_profile
    if knobs is None:
        from mech_gearbox.custom import gearbox as GB
        knobs = GB.tooth_generator(None, 'mgt-involute-clear')[0]['knobs']
    p = dict(teeth=int(teeth), module=float(module_mm), pressure_angle_deg=float(pressure_angle_deg),
             profile_shift=-float(shift) if internal else float(shift), face_width=float(face_width_mm or 1.0),
             center=[float(center[0]), float(center[1]), 0.0], axis='z', rotation_deg=float(rotation_deg))
    if fit_clearance_mm:
        p['fit_clearance'] = float(fit_clearance_mm)
    if internal:
        p.update(kind='internal', rim_thickness=float(rim_mm) if rim_mm else knobs['rim_modules'] * float(module_mm))
        if addendum_coeff is not None:
            p['addendum_coeff'] = float(addendum_coeff)
    else:
        p['root_fillet_coeff'] = knobs['root_fillet_coeff']
        if bore_mm:
            p['bore_radius'] = float(bore_mm) / 2.0
    c = gear_coherence(p)
    if not c.get('ok'):
        return None, '; '.join(str(r) for r in c.get('refusals') or [c.get('refusal')])
    obj = c['object']
    pts = [[x + center[0], y + center[1]] for x, y in gear_profile(obj, flank_samples=FLANK)]
    return dict(params=p, object=obj, derived=c['derived'], outline=pts, internal=internal, shift=float(shift),
                center=[float(center[0]), float(center[1])]), None


def dimensions(g):
    """the dimension table of one gear"""
    o, d = g['object'], g['derived']
    m, z, a, x = o['m'], o['z'], o['alpha'], g['shift']
    inv = math.tan(a) - a
    out = dict(teeth=z, module_mm=m, pressure_angle_deg=round(math.degrees(a), 6), profile_shift=x,
               kind='internal' if g['internal'] else 'external',
               pitch_d_mm=2 * o['r_p'], base_d_mm=round(2 * o['r_b'], 6), tip_d_mm=round(2 * o['r_a'], 6),
               root_d_mm=round(2 * o['r_f'], 6), circular_pitch_mm=round(math.pi * m, 6),
               base_pitch_mm=round(math.pi * m * math.cos(a), 6), tip_land_mm=d.get('tipLand'),
               face_width_mm=o.get('face'), tooth_generator=g.get('generator'))
    if g['internal']:
        out.update(space_width_at_pitch_mm=d.get('spaceWidthAtPitch'),
                   tooth_thickness_at_pitch_mm=round(math.pi * m - d['spaceWidthAtPitch'], 6)
                   if d.get('spaceWidthAtPitch') is not None else None, outside_d_mm=round(2 * d['rimRadius'], 6)
                   if d.get('rimRadius') else None, full_involute_from_teeth=d.get('fullInvoluteLimitTeeth'))
    else:
        k = max(2, int(round(z * a / math.pi + 0.5)))
        out.update(tooth_thickness_at_pitch_mm=d.get('toothThicknessAtPitch'),
                   undercut_free_from_teeth=d.get('undercutLimitTeeth'), root_fillet_radius_mm=d.get('rootFilletRadius'),
                   cutter_tip_round_mm=d.get('cutterTipRound'), undercut=d.get('undercut', False),
                   involute_lost_to_undercut_mm=d.get('involuteLost'), neck_thickness_mm=d.get('neckThickness'),
                   form_d_mm=round(2 * d['formRadius'], 6) if d.get('formRadius') else None,
                   bore_d_mm=2 * o.get('bore', 0.0) or None, span_teeth=k,
                   span_measurement_mm=round(m * math.cos(a) * (math.pi * (k - 0.5) + z * inv) + 2 * x * m
                                             * math.sin(a), 5))
    return out


def mesh(g1, g2):
    """centre distance, working pressure angle and contact ratio of two members; g2 may be internal"""
    from gears.custom import pygears_bridge as PB
    o1, o2 = g1['object'], g2['object']
    m, a = o1['m'], o1['alpha']
    if abs(o2['m'] - m) > 1e-12 or abs(o2['alpha'] - a) > 1e-12:
        return dict(status='refused', why='the two gears differ in module or pressure angle: they cannot mesh')
    internal = g2['internal']
    if internal:
        r, why = PB.internal_centre_distance(m, o2['z'], o1['z'], -g2['shift'], g1['shift'], math.degrees(a))
    else:
        r, why = PB.centre_distance(m, o1['z'], o2['z'], g1['shift'], g2['shift'], math.degrees(a))
    balanced = abs(g1['shift'] - g2['shift'] if internal else g1['shift'] + g2['shift']) < 1e-12
    if r is None:
        if not balanced:
            return dict(status='unknown', why='shifted pair and ' + why)
        r = (m * ((o2['z'] - o1['z']) if internal else (o1['z'] + o2['z'])) / 2.0, math.degrees(a))
    dist, aw = r[0], math.radians(r[1])
    reach = lambda o: math.sqrt(max(o['r_a'] ** 2 - o['r_b'] ** 2, 0.0))  # noqa: E731
    pb = math.pi * m * math.cos(a)
    along = dist * math.sin(aw)
    # along the line of action from the first gear's base circle: contact runs from where the mate's tip meets the
    # flank to the gear's own tip. A rack-cut gear has involute only above its form radius: contact under it is lost
    start = lambda g: math.sqrt(max(g['form_radius'] ** 2 - g['object']['r_b'] ** 2, 0.0)) if g.get(  # noqa: E731
        'form_radius') else None
    lo, hi = (reach(o2) - along, reach(o1)) if internal else (along - reach(o2), reach(o1))
    full = hi - lo
    if start(g1) is not None:
        lo = max(lo, start(g1))
    if start(g2) is not None and not internal:
        hi = min(hi, along - start(g2))
    eps, lost = (hi - lo) / pb, (full - (hi - lo)) / pb
    return dict(status='ok', centre_distance_mm=round(dist, 6), working_pressure_angle_deg=round(math.degrees(aw), 5),
                contact_ratio=round(eps, 4), contact_ratio_lost_to_undercut=round(lost, 4), ratio=o2['z'] / o1['z'],
                internal=internal,
                centre_distance_by='pygears %s' % PB.version() if PB.version() else 'standard (shifts balance)',
                note=None if eps >= 1.2 else 'contact ratio under 1.2: the load passes abruptly from tooth to tooth'
                if eps >= 1.0 else 'contact ratio under 1: the teeth lose contact between meshes')


# ---------------------------------------------------------------- drawing

def _path(pts):
    return 'M' + ' L'.join('%.4f %.4f' % (x, -y) for x, y in pts) + ' Z'


def svg(members, title, sub=''):
    """the members drawn in millimetre units (1 unit = 1 mm), with pitch (dash-dot), base (dotted) circles and
    centre marks"""
    xs, ys = [], []
    for g in members:
        r = g['derived'].get('rimRadius') or g['object']['r_a']
        xs += [g['center'][0] - r, g['center'][0] + r]
        ys += [g['center'][1] - r, g['center'][1] + r]
    pad = 0.06 * max(max(xs) - min(xs), max(ys) - min(ys))
    x0, y0, w, h = min(xs) - pad, -(max(ys) + pad), max(xs) - min(xs) + 2 * pad, max(ys) - min(ys) + 2 * pad
    sw, fs = w / 600.0, w / 64.0
    # no fixed size: the drawing fills the panel it is shown in; the DXF is the true-scale outline
    out = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="%.4f %.4f %.4f %.4f" font-family="sans-serif">' % (
               x0, y0 - 2.6 * fs, w, h + 2.6 * fs),
           '<title>%s</title>' % _esc(title),
           '<text x="%.4f" y="%.4f" font-size="%.4f" fill="#222">%s</text>' % (x0 + pad / 2, y0 - 1.3 * fs, fs,
                                                                             _esc(title)),
           '<text x="%.4f" y="%.4f" font-size="%.4f" fill="#555">%s</text>' % (x0 + pad / 2, y0 - 0.2 * fs, 0.8 * fs,
                                                                             _esc(sub))]
    for g in members:
        o, (cx, cy) = g['object'], g['center']
        d = _path(g['outline'])
        if g['internal']:
            rim = g['derived']['rimRadius']
            d = ('M%.4f %.4f A%.4f %.4f 0 1 0 %.4f %.4f A%.4f %.4f 0 1 0 %.4f %.4f Z ' % (
                cx - rim, -cy, rim, rim, cx + rim, -cy, rim, rim, cx - rim, -cy)) + d
        elif o.get('bore'):
            b = o['bore']
            d += (' M%.4f %.4f A%.4f %.4f 0 1 0 %.4f %.4f A%.4f %.4f 0 1 0 %.4f %.4f Z' % (
                cx - b, -cy, b, b, cx + b, -cy, b, b, cx - b, -cy))
        out.append('<path d="%s" fill="%s" fill-rule="evenodd" stroke="#1d3557" stroke-width="%.4f"/>' % (
            d, '#dfe7f1' if g['internal'] else '#c9d6e8', sw))
        out.append('<circle cx="%.4f" cy="%.4f" r="%.4f" fill="none" stroke="#c0392b" stroke-width="%.4f" '
                   'stroke-dasharray="%.3f %.3f %.3f %.3f"/>' % (cx, -cy, o['r_p'], sw * 0.7, 8 * sw, 3 * sw, sw,
                                                              3 * sw))
        out.append('<circle cx="%.4f" cy="%.4f" r="%.4f" fill="none" stroke="#2a9d8f" stroke-width="%.4f" '
                   'stroke-dasharray="%.3f %.3f"/>' % (cx, -cy, o['r_b'], sw * 0.7, 1.5 * sw, 3 * sw))
        k = 0.04 * o['r_p'] + 2 * sw
        out.append('<path d="M%.4f %.4f h%.4f M%.4f %.4f v%.4f" stroke="#444" stroke-width="%.4f"/>' % (
            cx - k, -cy, 2 * k, cx, -cy - k, 2 * k, sw * 0.7))
    out.append('<text x="%.4f" y="%.4f" font-size="%.4f" fill="#555">dash-dot red: pitch circle; dotted green: base '
               'circle; 1 unit = 1 mm</text>' % (x0 + pad / 2, y0 + h - 0.35 * fs, 0.7 * fs))
    out.append('</svg>')
    return '\n'.join(out)


def _esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def dxf(members):
    """the outlines as closed POLYLINE entities (DXF R12 ASCII), one layer per member, plus bore and rim circles"""
    out = ['0', 'SECTION', '2', 'ENTITIES']
    for i, g in enumerate(members):
        layer = 'GEAR_%d' % (i + 1)
        out += ['0', 'POLYLINE', '8', layer, '66', '1', '70', '1']
        for x, y in g['outline']:
            out += ['0', 'VERTEX', '8', layer, '10', '%.5f' % x, '20', '%.5f' % y]
        out += ['0', 'SEQEND']
        for r in (g['derived'].get('rimRadius') if g['internal'] else None, g['object'].get('bore') or None):
            if r:
                out += ['0', 'CIRCLE', '8', layer, '10', '%.5f' % g['center'][0], '20', '%.5f' % g['center'][1], '40',
                        '%.5f' % r]
    return '\n'.join(out + ['0', 'ENDSEC', '0', 'EOF']) + '\n'


def _shape_rows(name, members, roles):
    return [dict(name='%s-%s' % (name, role), family='gear', parameters_json=json.dumps(g['params']))
            for g, role in zip(members, roles) if g['params'] is not None]


def _result(kind, name, label, params, members, roles, meshes=None, extra=None):
    dims = dict(members={r: dimensions(g) for g, r in zip(members, roles)}, meshes=meshes or {}, **(extra or {}))
    bad = [m for m in (meshes or {}).values() if m.get('status') == 'refused']
    return dict(ok=True, kind=kind, label=label, status='refused' if bad else 'ok',
                why='; '.join(m['why'] for m in bad) or None, params=params, dimensions=dims,
                svg_text=svg(members, label, 'module %g, pressure angle %g deg' % (
                    members[0]['object']['m'], math.degrees(members[0]['object']['alpha']))),
                dxf_text=dxf(members), shape_rows=_shape_rows(name or kind, members, roles), gaps=list(GAPS),
                basis='MODEL. Teeth by %s (MechanicalGearToothGenerator rows); exact involute relations for the '
                      'table.' % ', '.join(sorted({g['generator'] for g in members})))


def write_drawing(manager, name, res):
    from mech_gearbox.objects.gearbox.MechanicalGearDrawing import MechanicalGearDrawing
    vals = dict(kind=res['kind'], label=res['label'], params_json=json.dumps(res['params']),
                dimensions_json=json.dumps(res['dimensions'], default=float), svg_text=res['svg_text'],
                dxf_text=res['dxf_text'], shape_rows_json=json.dumps(res['shape_rows']), status=res['status'],
                gaps_json=json.dumps(res['gaps']), basis=res['basis'], is_prior=False, provenance_id='mdg-2')
    r = next((r for r in manager.objectTables.get('MechanicalGearDrawing', {}).values() if r.name == name), None)
    if r is None:
        MechanicalGearDrawing(name=name, manager=manager, **vals)
        return 'created'
    for k, v in vals.items():
        setattr(r, k, v)
    return 'updated'


def _finish(manager, res, save_as, with_text):
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        res['written'] = write_drawing(manager, save_as, res)
    if not with_text:          # the drawing is on the row; an answer need not carry it twice
        res = dict(res, svg_text='(%d characters, on the row)' % len(res['svg_text']),
                   dxf_text='(%d characters, on the row)' % len(res['dxf_text']))
    return res


# ---------------------------------------------------------------- analyses

def gear_generate(manager=None, teeth='', module_mm='', pressure_angle_deg='', profile_shift='', internal='',
                  face_width_mm='', bore_mm='', rim_mm='', fit_clearance_mm='', mate_teeth='', mate_profile_shift='',
                  mate_internal='', tooth_generator='', save_as='', text='', **_):
    """analysis mech-gear-generate: one gear, or a pair when mate_teeth is given"""
    try:
        z, m = int(_f(teeth, 0)), _f(module_mm)
        if z < 3 or not m or m <= 0:
            return dict(ok=False, refusal='give teeth (3 or more) and module_mm')
        alpha, x = _f(pressure_angle_deg, 20.0), _f(profile_shift, 0.0)
        inner = str(internal).strip().lower() in ('yes', 'true', '1', 'internal')
        common = dict(pressure_angle_deg=alpha, face_width_mm=_f(face_width_mm, 1.0),
                      fit_clearance_mm=_f(fit_clearance_mm, 0.0))
        zm = int(_f(mate_teeth, 0))
        xm = _f(mate_profile_shift, 0.0)
        mate_inner = str(mate_internal).strip().lower() in ('yes', 'true', '1', 'internal')
    except ValueError as e:
        return dict(ok=False, refusal='not a number: %s' % e)
    from mech_gearbox.custom import gearbox as GB
    gen, why = GB.tooth_generator(manager, tooth_generator)
    if gen is None:
        return dict(ok=False, refusal=why)
    common.update(gen=gen, manager=manager)
    params = dict(teeth=z, module_mm=m, pressure_angle_deg=alpha, profile_shift=x, internal=inner,
                  tooth_generator=gen['name'],
                  face_width_mm=common['face_width_mm'], bore_mm=_f(bore_mm, 0.0), rim_mm=_f(rim_mm),
                  fit_clearance_mm=common['fit_clearance_mm'])
    g1, why = member(z, m, x, inner, bore_mm=_f(bore_mm, 0.0), rim_mm=_f(rim_mm), **common)
    if g1 is None:
        return dict(ok=False, refusal=why, tooth_generators=_others(manager, gen))
    if not zm:
        kind = 'internal-gear' if inner else 'gear'
        label = '%s gear, %d teeth, module %g, shift %+g' % ('Internal' if inner else 'External', z, m, x)
        return _finish(manager, _result(kind, save_as, label, params, [g1], ['gear']), save_as, text)
    if inner:
        return dict(ok=False, refusal='make the first gear the external one; set mate_internal for a ring mate')
    params.update(mate_teeth=zm, mate_profile_shift=xm, mate_internal=mate_inner)
    g2, why = member(zm, m, xm, mate_inner, rim_mm=_f(rim_mm), **common)
    if g2 is None:
        return dict(ok=False, refusal='mate: ' + why)
    ms = mesh(g1, g2)
    if ms['status'] == 'ok':
        # put the mate on the x axis at the working centre distance, a space facing the first gear's tooth
        a = ms['centre_distance_mm']
        turn = 180.0 + 180.0 / zm
        if mate_inner:
            g1, _ = member(z, m, x, False, bore_mm=_f(bore_mm, 0.0), center=(a, 0.0), **common)
            # a ring's outline is its opening: a space already faces angle 0, where the pinion's tooth points
        else:
            g2, _ = member(zm, m, xm, False, center=(a, 0.0), rotation_deg=turn, **common)
    label = '%d / %d teeth %s pair, module %g' % (z, zm, 'internal' if mate_inner else 'external', m)
    res = _result('internal-pair' if mate_inner else 'pair', save_as, label, params, [g2, g1]
                                    if mate_inner else [g1, g2], ['ring', 'pinion'] if mate_inner else
                                    ['gear', 'mate'], {'pair': ms})
    if mate_inner:
        res['gaps'].append('ring tips against the pinion root: checked only for a planetary stage (mech-gear-planetary)')
    return _finish(manager, res, save_as, text)


def _others(manager, gen):
    """the other built tooth generators, for a refusal to point at"""
    from mech_gearbox.custom import gearbox as GB
    from mech_gearbox import mech_gearbox_seed as S
    out = []
    for r in S.SEED_GEAR_TOOTH_GENERATORS:
        g = GB.row(manager, 'MechanicalGearToothGenerator', r['name'])
        if g and g['status'] == 'built' and g['name'] != gen['name']:
            out.append(dict(name=g['name'], label=g['label'], refuses=g['refuses']))
    return out


def planetary_generate(manager=None, gearbox='', stage='', sun_teeth='', ring_teeth='', planets='', module_mm='',
                       face_width_mm='', sun_shift='', tooth_generator='', save_as='', text='', **_):
    """analysis mech-gear-planetary: a planetary stage placed in mesh, from tooth counts or a gearbox row's stage"""
    from mech_gearbox.custom import gearbox as GB
    gen, why = GB.tooth_generator(manager, tooth_generator)
    if gen is None:
        return dict(ok=False, refusal=why)
    try:
        if gearbox:
            g = GB.row(manager, 'MechanicalGearboxDefinition', gearbox) or \
                GB.row(manager, 'MechanicalGearboxCandidate', gearbox)
            if g is None:
                return dict(ok=False, refusal='no MechanicalGearboxDefinition or Candidate %r' % gearbox)
            stages = json.loads(g['stages_json'])
            i = int(_f(stage, 1)) - 1
            if not 0 <= i < len(stages):
                return dict(ok=False, refusal='%s has stages 1 to %d' % (gearbox, len(stages)))
            st = {k: v for k, v in stages[i].items() if k not in ('tooth_profiles', 'geometry', 'teeth',
                                                                  'centre_cross_check', 'mesh_fit')}
        else:
            zs, zr = int(_f(sun_teeth, 0)), int(_f(ring_teeth, 0))
            if zs < 3 or zr <= zs or not _f(module_mm):
                return dict(ok=False, refusal='give a gearbox row, or sun_teeth, ring_teeth and module_mm')
            if (zr - zs) % 2:
                return dict(ok=False, refusal='ring minus sun teeth must be even: the planet has (ring - sun) / 2')
            x = _f(sun_shift) if _f(sun_shift) is not None else GB.default_sun_shift(gen, zs)
            st = dict(sun_teeth=zs, planet_teeth=(zr - zs) // 2, ring_teeth=zr, planets=int(_f(planets, 3)),
                      module_mm=_f(module_mm), face_width_mm=_f(face_width_mm, 1.0), sun_shift=x, planet_shift=-x,
                      ring_shift=x)
    except ValueError as e:
        return dict(ok=False, refusal='not a number: %s' % e)
    if tooth_generator or not st.get('tooth_generator'):
        st['tooth_generator'] = gen['name']
    else:
        gen, why = GB.tooth_generator(manager, st['tooth_generator'])
        if gen is None:
            return dict(ok=False, refusal=why)
    fit = GB.mesh_fit(st, name=save_as or 'stage', manager=manager)
    if fit['status'] != 'ok':
        return dict(ok=False, refusal=fit['why'], stage=st, tooth_generators=_others(manager, gen),
                    note='a published gearbox whose teeth are not on the sun x / planet -x / ring x rule cannot be '
                         'redrawn from counts alone; one whose teeth are undercut as drawn needs a tooth generator '
                         'that draws undercut' if gearbox else None)
    lay, m = fit['layout'], float(st['module_mm'])
    x, face = float(st.get('sun_shift', 0.0) or 0.0), float(st.get('face_width_mm') or 1.0)
    kw = dict(face_width_mm=face, gen=gen, manager=manager)
    sun, _ = member(st['sun_teeth'], m, x, **kw)
    ring, _ = member(st['ring_teeth'], m, x, True, addendum_coeff=fit['ring_addendum_coeff'],
                     rotation_deg=lay['ring']['rotationDeg'], **kw)
    pl = [member(st['planet_teeth'], m, -x, center=p['center'], rotation_deg=p['rotationDeg'], **kw)[0]
          for p in lay['planets']]
    meshes = {'sun-planet': mesh(sun, pl[0]), 'planet-ring': mesh(pl[0], ring)}
    label = 'Planetary stage %d / %d / %d teeth, %d planets, module %g, ratio %g' % (
        st['sun_teeth'], st['planet_teeth'], st['ring_teeth'], st['planets'], m, 1 + st['ring_teeth'] / st['sun_teeth'])
    res = _result('planetary-stage', save_as, label, dict(st, source=gearbox or 'tooth counts'), [ring, sun] + pl,
                  ['ring', 'sun'] + ['planet-%d' % (i + 1) for i in range(len(pl))], meshes,
                  dict(ratio_ring_fixed=1 + st['ring_teeth'] / st['sun_teeth'],
                       carrier_radius_mm=lay['centerDistance'], planet_tip_gap_mm=fit['planet_tip_gap_mm'],
                       ring_addendum_coeff=fit['ring_addendum_coeff'], ring_shortened=fit['ring_shortened'],
                       undercut=fit.get('undercut')))
    if not fit['rows']:
        res['gaps'].append('no 3-D shape rows: the gear math object refuses an undercut gear')
    res['shape_rows'] = [dict(name=r['name'], family='gear', parameters_json=r['parameters_json']) for r in fit['rows']]
    return _finish(manager, res, save_as, text)
