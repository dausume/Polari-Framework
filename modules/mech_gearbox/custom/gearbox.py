"""
@module mech_gearbox.custom.gearbox

Arc mdg (mdg-2). A gearbox checked at a load, and gearboxes SIZED for a ratio and a load, native to Polari: tooth
counts and build rules from gears.custom.planetary, tooth shapes from the gear math object (gears.custom.tooth_profile
over mathshapes.custom.gear_geometry), tooth bending, contact pressure and sliding loss from gears.custom.gear_strength.
Nothing here knows about a motor or an encoder.

check     ring-fixed planetary stages in series at an input torque and speed: each stage's output, after its loss,
          drives the next sun. Teeth measured from a drawing are used where the row holds them; otherwise they are
          generated from counts, module and shifts.
answer    the check plus a body: diameter, length, mass, inertia at the input (ESTIMATES from MechanicalGearboxSpace
          rules; every one says what it leaves out). One shape for a published gearbox and a sized one.
size      every way the space can make the ratio in one stage or more. Tooth bending goes as torque / (planets x sun
          teeth x module^2 x face) for a given tooth shape, so each stage's face width is solved, not searched:
            face = margin x s1 x 2000 T / (n z_sun m^2 x limit),  s1 = worst member's stress at module 1, face 1, 1 N.
          Shifts: the sun is shifted just clear of undercut, the planet by the opposite amount, the ring with the
          planet, so both centre distances stay standard (the YH-JM1 gears are cut this way: +0.38 / -0.38 / +0.38).
          Every candidate is kept with its status; the smallest are checked in full, the rest say they are sized only.

Shift sign: positive makes the tooth THICKER at the pitch circle, for all three members (as the YH-JM1 drawings state).

Left out, named in every answer: backlash, bearings and pins, carrier strength, planet
load sharing (taken as equal; the one-planet case is reported by the stage check), pitting limit, lubrication regime.

@consumers mech_gearbox.mech_gearbox_seed (analyses mech-gearbox-check / mech-gearbox-size), motors.custom.spm_radial
"""
import itertools
import json
import math

MATERIAL, LUBRICANT, SPACE = 'grb-medium-carbon-steel-proxy', 'grb-lube-50cp', 'mgs-planetary-small'
ALPHA = math.radians(20.0)        # the pressure angle gears.custom.gear_strength works at
GAPS = ['backlash', 'bearings and pins', 'carrier strength', 'planet load sharing (taken as equal)', 'pitting limit (contact pressure is reported without one)',
        'lubrication regime']
FIELDS = ('status', 'ratio', 'stages', 'load', 'check', 'dims', 'masses', 'inertia_at_input_kg_m2', 'materials', 'gaps',
          'basis')


def _j(v):
    return json.loads(v) if isinstance(v, str) and v else (v or {})


def row(manager, cls, name):
    """a row as a dict: the live one, else the seed"""
    for r in ((getattr(manager, 'objectTables', {}) or {}).get(cls, {}) or {}).values() if manager is not None else ():
        if getattr(r, 'name', None) == name:
            return {k: getattr(r, k) for k in dir(r) if not k.startswith('_') and not callable(getattr(r, k))}
    from mech_gearbox import mech_gearbox_seed as S
    return next((dict(r) for r in S.SEEDS.get(cls, ()) if r['name'] == name), None)


def tooth_generator(manager, name=''):
    """(the MechanicalGearToothGenerator row as a dict with its knobs' defaults, None) or (None, why); blank = the
    default row"""
    from mech_gearbox import mech_gearbox_seed as S
    if name:
        g = row(manager, 'MechanicalGearToothGenerator', name)
    else:
        live = [r for r in ((getattr(manager, 'objectTables', {}) or {}).get('MechanicalGearToothGenerator', {})
                            or {}).values()] if manager is not None else []
        d = next((r.name for r in live if getattr(r, 'is_default', False)), None) or next(
            r['name'] for r in S.SEED_GEAR_TOOTH_GENERATORS if r['is_default'])
        g = row(manager, 'MechanicalGearToothGenerator', d)
    if g is None:
        return None, 'no MechanicalGearToothGenerator %r' % name
    if g['status'] != 'built':
        return None, 'tooth generator %s is %s: %s' % (g['name'], g['status'], g['basis'])
    return dict(g, applies_to=_j(g['applies_to_json']) or [],
                knobs={k: v.get('default') for k, v in (_j(g['parameters_json']) or {}).items()}), None


def rack_knobs(gen):
    return {k: gen['knobs'][k] for k in ('tip_round_coeff', 'dedendum_coeff', 'addendum_coeff') if k in gen['knobs']}


def default_sun_shift(gen, z):
    """the sun shift a generator uses when none is given (its sun_shift_rule knob)"""
    return min_shift(z) if gen['knobs'].get('sun_shift_rule') == 'clear-undercut' else 0.0


def call(ref):
    """the function a row names as 'package.module:function'"""
    import importlib
    mod, fn = ref.split(':')
    return getattr(importlib.import_module(mod), fn)


def ratio_of(stages):
    out = 1.0
    for s in stages:
        out *= 1.0 + s['ring_teeth'] / s['sun_teeth']
    return out


def stage_geometry(st):
    """ratio, build rules and planet clearance of one stage"""
    from gears.custom.planetary import planetary_ratio
    r = planetary_ratio(st['sun_teeth'], st['ring_teeth'], st.get('configuration', 'ring-fixed'), st['planets'])
    m = float(st['module_mm'])
    zs, zp, n = st['sun_teeth'], st['planet_teeth'], st['planets']
    a = m * (zs + zp) / 2.0
    tip_p = m * (zp + 2 + 2 * float(st.get('planet_shift', 0.0)))
    return dict(r, stated_planet_teeth=zp, planet_teeth_ok=(r.get('planetTeeth') == zp), centre_distance_mm=a,
                planet_tip_d_mm=round(tip_p, 3), neighbour_room_mm=round(2 * a * math.sin(math.pi / n) - tip_p, 3),
                neighbour_ok=2 * a * math.sin(math.pi / n) > tip_p)


def cross_check(st):
    """the stage's two centre distances by pygears (an independent implementation): both must equal the carrier radius
    or the planets do not fit between sun and ring. -> dict, or {'unknown': why}"""
    from gears.custom import pygears_bridge as PB
    m, xs, xp, xr = (float(st['module_mm']), float(st.get('sun_shift', 0.0) or 0.0),
                     float(st.get('planet_shift', 0.0) or 0.0), float(st.get('ring_shift', 0.0) or 0.0))
    ext, why = PB.centre_distance(m, st['sun_teeth'], st['planet_teeth'], xs, xp)
    if ext is None:
        return dict(unknown=why)
    # a ring tooth thickened by x_r is, in the hob convention pygears uses, a ring shifted by -x_r
    inn, _ = PB.internal_centre_distance(m, st['ring_teeth'], st['planet_teeth'], -xr, xp)
    return dict(sun_planet_centre_mm=round(ext[0], 5), planet_ring_centre_mm=round(inn[0], 5),
                sun_planet_pressure_angle_deg=round(ext[1], 4), planet_ring_pressure_angle_deg=round(inn[1], 4),
                centres_agree=abs(ext[0] - inn[0]) < 1e-3 * m,
                by='pygears %s (GPL-3.0-or-later), gears.custom.pygears_bridge' % PB.version())


def mesh_fit(st, rim_modules=2.5, name='stage', manager=None):
    """do the generated teeth of one stage run together, by the stage's tooth generator (its row's fit_ref)"""
    gen, why = tooth_generator(manager, st.get('tooth_generator') or '')
    if gen is None:
        return dict(status='refused', why=why)
    return call(gen['fit_ref'])(st, rim_modules, name, gen)


def _balanced(st):
    x = float(st.get('sun_shift', 0.0) or 0.0)
    return (abs(float(st.get('planet_shift', 0.0) or 0.0) + x) < 1e-9
            and abs(float(st.get('ring_shift', 0.0) or 0.0) - x) < 1e-9)


def rack_cut_fit(st, rim_modules=2.5, name='stage', gen=None):
    """a stage whose sun and planets are rack-cut (gears.custom.rack_cut_tooth), undercut allowed. Sun and planet are
    both cut by the same rack, so neither can reach metal the rack left on the other: that mesh cannot jam, it only
    loses contact under the form radius. The ring is not a rack: its tips must stay on the planet's clean involute, so
    it is shortened to the planet's form radius. -> dict(status ok | refused, ring_addendum_coeff, ...)"""
    from gears.custom.planetary_geometry import planetary_layout
    from gears.custom import rack_cut_tooth as RC
    from gears.custom import tooth_profile as TP
    if not _balanced(st):
        return dict(status='unknown', why='shifts are not sun x / planet -x / ring x: the fit check draws only that set')
    if gen is None:
        gen, _why = tooth_generator(None, 'mgt-involute-rack-cut')
    m, x, n = float(st['module_mm']), float(st.get('sun_shift', 0.0) or 0.0), st['planets']
    lay = planetary_layout(st['sun_teeth'], st['ring_teeth'], n, m)
    if not lay.get('ok'):
        return dict(status='refused', why=lay.get('refusal'))
    teeth = {}
    for role, z, xx in (('sun', st['sun_teeth'], x), ('planet', lay['planetTeeth'], -x)):
        teeth[role], why = RC.tooth(z, m, xx, **rack_knobs(gen))
        if teeth[role] is None:
            return dict(status='refused', why='%s (%d teeth): %s' % (role, z, why))
    a = lay['centerDistance']
    gap = 2.0 * a * math.sin(math.pi / n) - 2.0 * teeth['planet']['r_a']
    if n > 1 and gap <= 0:
        return dict(status='refused', why='%d planets of %d teeth do not fit side by side (their tips overlap by %.3g)'
                                          % (n, lay['planetTeeth'], -gap))
    p, alpha = teeth['planet'], teeth['planet']['alpha']
    ha, shortened = float(st.get('ring_addendum_coeff', 1.0)), False
    for _ in range(2):
        ring, why = TP.math_object(st['ring_teeth'], m, -x, True, math.degrees(alpha), rim_mm=rim_modules * m,
                                   addendum_coeff=ha)
        if ring is None:
            return dict(status='refused', why='ring (%d teeth): %s' % (st['ring_teeth'], why))
        # the lowest point of the planet flank the ring tip touches must be on its clean involute
        tip_min = math.hypot(ring['r_b'], a * math.sin(alpha) + math.sqrt(max(p['form_radius'] ** 2 - p['r_b'] ** 2, 0.0)))
        over = tip_min - ring['r_a']
        if over <= 1e-9:
            break
        if shortened or 'ring_addendum_coeff' in st:
            return dict(status='refused', why='ring (%d teeth): its tips reach under the start of the planet\'s involute '
                                              'by %.3g mm' % (st['ring_teeth'], over))
        ha = math.floor(((ring['r_p'] - ring['r_a'] - over) / m - x) * 100.0 + 1e-9) / 100.0
        shortened = True
    return dict(status='ok', ring_addendum_coeff=ha, ring_shortened=shortened, planet_tip_gap_mm=round(gap, 6),
                rows=[], layout=lay, derived={},
                undercut={k: dict(undercut=t['undercut'], involute_lost_mm=round(t['involute_lost_mm'], 5),
                                  form_radius_mm=round(t['form_radius'], 5), neck_thickness_mm=round(
                                      t['neck_thickness'], 5)) for k, t in teeth.items()},
                basis='sun and planets rack-cut (%s): they cannot jam on each other; ring addendum %.2f m%s' % (
                    gen['name'], ha, ' (shortened to the planet\'s form radius)' if shortened else ''))


def involute_clear_fit(st, rim_modules=2.5, name='stage', gen=None):
    """do the generated teeth of one stage run together: undercut, tips clear of the mates' roots, planets clear of one
    another (gears.custom.planetary_geometry). A ring whose tips reach the planet's root is given the shortened
    addendum that clears it, the usual answer. -> dict(status ok | refused, ring_addendum_coeff, ...)"""
    from gears.custom.planetary_geometry import planetary_shape_rows
    m, x = float(st['module_mm']), float(st.get('sun_shift', 0.0) or 0.0)
    if not _balanced(st):
        return dict(status='unknown', why='shifts are not sun x / planet -x / ring x: the fit check draws only that set')
    kw = dict(module=m, face_width=float(st.get('face_width_mm') or 1.0), sun_shift=x, rim_thickness=rim_modules * m)
    ha = float(st.get('ring_addendum_coeff', 1.0))
    r = planetary_shape_rows(name, st['sun_teeth'], st['ring_teeth'], st['planets'], ring_addendum_coeff=ha, **kw)
    shortened = False
    if not r.get('ok') and r.get('ringAddendumLimit') is not None and 'ring_addendum_coeff' not in st:
        # the limit is the ring tooth's whole reach inside the pitch circle, in modules; the shift is part of it
        ha = math.floor((r['ringAddendumLimit'] - x) * 100.0 + 1e-9) / 100.0
        r = planetary_shape_rows(name, st['sun_teeth'], st['ring_teeth'], st['planets'], ring_addendum_coeff=ha, **kw)
        shortened = True
    if not r.get('ok'):
        return dict(status='refused', why=r.get('refusal'))
    return dict(status='ok', ring_addendum_coeff=ha, ring_shortened=shortened, planet_tip_gap_mm=r['planetTipGap'],
                rows=r['rows'], layout=r['layout'], derived=r['derived'],
                basis='tips checked against the start of each mate\'s involute; ring addendum %.2f m%s' % (
                    ha, ' (shortened to clear the planet root)' if shortened else ''))


def profiles(st, manager=None):
    """(tooth profiles of sun, planet and ring, 'measured' | 'generated', None) or (None, None, why). Generated teeth
    come from the stage's tooth generator row (tooth_generator; blank = the default one); a ring from the default one
    when the stage's generator makes no internal gear"""
    held = st.get('tooth_profiles') or {}
    if all(held.get(k) for k in ('sun', 'planet', 'ring')):
        return held, 'measured', None
    gen, why = tooth_generator(manager, st.get('tooth_generator') or '')
    if gen is None:
        return None, None, why
    base, _why = tooth_generator(manager, '')
    m, out = float(st['module_mm']), {}
    for k, z, x, internal in (('sun', st['sun_teeth'], st.get('sun_shift', 0.0), False),
                              ('planet', st['planet_teeth'], st.get('planet_shift', 0.0), False),
                              ('ring', st['ring_teeth'], -float(st.get('ring_shift', 0.0)), True)):
        g = gen if ('internal' if internal else 'external') in gen['applies_to'] else base
        out[k], why = call(g['profile_ref'])(z, m, float(x or 0.0), internal, g['knobs'],
                                             addendum_coeff=st.get('ring_addendum_coeff') if internal else None)
        if out[k] is None:
            return None, None, '%s: %s' % (k, why)
    return out, 'generated', None


def check(manager, stages, torque_nm, w_in, material=MATERIAL, lubricant=LUBRICANT):
    """the stages in series at one input torque (N m) and speed (rad/s)"""
    from gears.custom import gear_strength as GS
    mat, lub = GS.basis_row(manager, material), GS.basis_row(manager, lubricant)
    if mat is None or lub is None:
        return dict(status='unknown', why='no GearRatingBasis %r' % (material if mat is None else lubricant))
    t, w, eta, out = torque_nm, w_in, 1.0, []
    for st in stages:
        if st.get('face_width_mm') and not all((st.get('tooth_profiles') or {}).get(k) for k in ('sun', 'planet', 'ring')):
            prof, _how, why = profiles(st, manager)
            if prof is None:
                return dict(status='refused', why=why, stages=out)
            st = dict(st, tooth_profiles=prof)
        c = GS.stage_check(st, t, w, mat, lub)
        out.append(c)
        if c['status'] != 'ok':
            return dict(status=c['status'], why=c.get('why'), stages=out)
        ratio = 1.0 + st['ring_teeth'] / st['sun_teeth']
        eta *= c['efficiency']
        t, w = t * ratio * c['efficiency'], w / ratio
    margins = [m['margin'] for c in out for m in c['members'].values() if m['margin'] is not None]
    return dict(status='ok', motor_torque_nm=torque_nm, motor_speed_rad_s=w_in, output_torque_nm=round(t, 3),
                efficiency=round(eta, 4), min_bending_margin=min(margins) if margins else None, stages=out,
                material=dict(ref=material, standing=mat['standing']), lubricant=dict(ref=lubricant,
                                                                                    standing=lub['standing']),
                basis='efficiency is an UPPER bound (tooth sliding only); bending margin against a fatigue limit, '
                      'whole load at the tooth tip, no fillet stress concentration')


def body(stages, rules, density):
    """diameter, length, mass and inertia at the input from the teeth and the space's body rules: ESTIMATES"""
    od, length, per, gears_kg, carrier_kg, inertia, i_before = 0.0, 0.0, [], 0.0, 0.0, 0.0, 1.0
    for st in stages:
        m, zs, zp, zr, n, face = (float(st['module_mm']), st['sun_teeth'], st['planet_teeth'], st['ring_teeth'],
                                  st['planets'], st.get('face_width_mm'))
        root = m * (zr / 2.0 + 1.25 + float(st.get('ring_shift', 0.0)))
        d = 2.0 * (root + rules['rim_modules'] * m)
        od = max(od, d)
        if not face:
            return dict(dims=dict(outer_d_mm=od, length_mm=None, basis='a stage states no face width'), masses=None,
                        inertia=None)
        plate = rules['carrier_plate_face_frac'] * face
        ln = face + plate + 2.0 * rules['axial_clearance_mm']
        length += ln
        per.append(dict(outer_d_mm=round(d, 3), length_mm=round(ln, 3), carrier_plate_mm=round(plate, 3)))
        if density:
            rs, rp, rr, a = m * zs / 2e3, m * zp / 2e3, m * zr / 2e3, m * (zs + zp) / 2e3
            f, k = face * 1e-3, 1.0 + zr / zs
            ms, mp = density * math.pi * rs * rs * f, density * math.pi * rp * rp * f
            mr = density * math.pi * ((d / 2e3) ** 2 - rr * rr) * f
            mc = density * math.pi * a * a * plate * 1e-3
            gears_kg += ms + n * mp + mr
            carrier_kg += mc
            # the sun turns at input speed; the planets spin at z_s / z_p of the sun's speed relative to the carrier
            # and orbit with it; the carrier turns 1 / k slower
            spin = (zs / zp) * (1.0 - 1.0 / k)
            j = 0.5 * ms * rs * rs + n * (0.5 * mp * rp * rp * spin ** 2 + mp * a * a / k ** 2) + 0.5 * mc * a * a / k ** 2
            inertia += j / i_before ** 2
            i_before *= k
    return dict(
        dims=dict(outer_d_mm=round(od, 3), length_mm=round(length, 3), stages=per,
                  basis='ESTIMATE: ring wall %.3g modules beyond the tooth roots, carrier plate %.3g of the face, %.3g mm '
                        'clear each side; housing, bearings and output shaft NOT included'
                        % (rules['rim_modules'], rules['carrier_plate_face_frac'], rules['axial_clearance_mm'])),
        masses=dict(gears_kg=gears_kg, carriers_kg=carrier_kg, total_kg=gears_kg + carrier_kg,
                    basis='ESTIMATE: gears as solid pitch cylinders, the ring as its wall, a solid carrier plate out to the '
                          'planet centres; pins, bearings, housing NOT included') if density else None,
        inertia=inertia if density else None)


def _space(manager, name):
    sp = row(manager, 'MechanicalGearboxSpace', name or SPACE)
    return (None, None, 'no MechanicalGearboxSpace %r' % name) if sp is None else (_j(sp['ranges_json']),
                                                                                  _j(sp['rules_json']), None)


def answer(manager, stages, torque_nm, w_in, material=MATERIAL, lubricant=LUBRICANT, space=SPACE, min_margin=None):
    """(the common shape, None) or (None, why)"""
    from gears.custom import gear_strength as GS
    _ranges, rules, why = _space(manager, space)
    if why:
        return None, why
    geo = [stage_geometry(s) for s in stages]
    mat = GS.basis_row(manager, material)
    c = check(manager, stages, torque_nm, w_in, material, lubricant)
    B = body(stages, rules, (mat or {}).get('density_kg_m3'))
    how = [profiles(s, manager)[1] for s in stages]
    status = c['status']
    if not all(g.get('buildable') and g['planet_teeth_ok'] and g['neighbour_ok'] for g in geo):
        status = 'refused'
    elif status == 'ok' and min_margin is not None and c['min_bending_margin'] is not None:
        status = 'ok' if c['min_bending_margin'] >= min_margin * (1 - 1e-9) else 'not-met'
    return dict(status=status, ratio=ratio_of(stages),
                stages=[dict({k: v for k, v in s.items() if k != 'tooth_profiles'}, teeth=h, geometry=g,
                             centre_cross_check=cross_check(s),
                             mesh_fit=({k: v for k, v in mesh_fit(s, rules['rim_modules'], manager=manager).items()
                                        if k not in ('rows', 'layout', 'derived')} if h == 'generated' else
                                       dict(status='not-checked', why='teeth measured from the source: its own '
                                                                      'tip and root are what was cut')))
                        for s, g, h in zip(stages, geo, how)],
                load=dict(input_torque_nm=torque_nm, input_speed_rad_s=w_in, min_bending_margin=min_margin), check=c,
                dims=B['dims'], masses=B['masses'], inertia_at_input_kg_m2=B['inertia'],
                materials=dict(tooth_material=material, lubricant=lubricant, standing=(mat or {}).get('standing')),
                gaps=list(GAPS) + ([] if (mat or {}).get('density_kg_m3') else ['mass and inertia: %s holds no density'
                                                                                 % material]),
                basis='MODEL. gears.custom.gear_strength on %s teeth' % ' / '.join(how if all(how) else ['unknown'])), None


# ---------------------------------------------------------------- sizing

def min_shift(z):
    """the least shift that clears undercut for a rack-cut gear at 20 degrees, rounded up to 0.01"""
    x = 1.0 - z * math.sin(ALPHA) ** 2 / 2.0
    return math.ceil(x * 100.0) / 100.0 if x > 0 else 0.0


def stage_options(ranges, gen=None):
    """every (sun, planet, ring, planets) the space allows, with why not when it cannot be built; shifts by the tooth
    generator's rule"""
    if gen is None:
        gen, _why = tooth_generator(None, '')
    lo, hi = ranges['sun_teeth']
    out = []
    for zs in range(lo, hi + 1):
        xs = default_sun_shift(gen, zs)
        for zp in range(ranges['planet_teeth_min'], (ranges['ring_teeth_max'] - zs) // 2 + 1):
            zr = zs + 2 * zp
            for n in ranges['planets']:
                why = None
                if (zr + zs) % n:
                    why = 'planets cannot be spaced evenly'
                elif (zs + zp) * math.sin(math.pi / n) <= zp + 2 - 2 * xs:
                    why = 'neighbouring planets touch'
                out.append(dict(sun_teeth=zs, planet_teeth=zp, ring_teeth=zr, planets=n, sun_shift=xs, planet_shift=-xs,
                                ring_shift=xs, ratio=1.0 + zr / zs, why=why, tooth_generator=gen['name']))
    return out


_UNIT = {}


def unit_stress(o):
    """(worst member's bending stress in MPa at module 1 mm, face 1 mm, 1 N on the tooth tip; which member), or
    (None, why): the tooth shape decides it, and the shape scales with the module"""
    from gears.custom import gear_strength as GS
    key = (o['sun_teeth'], o['planet_teeth'], o['ring_teeth'], o['sun_shift'], o.get('tooth_generator') or '')
    if key not in _UNIT:
        prof, _how, why = profiles(dict(o, module_mm=1.0))
        if prof is None:
            _UNIT[key] = (None, why)
        else:
            s = {k: GS.lewis(prof[k]['r_t_mm'], prof[k]['tip_radius_mm'], z / 2.0, 1.0, 1.0, internal=(k == 'ring'))
                 for k, z in (('sun', o['sun_teeth']), ('planet', o['planet_teeth']), ('ring', o['ring_teeth']))}
            worst = max(s, key=lambda k: s[k]['stress_mpa'])
            _UNIT[key] = (s[worst]['stress_mpa'], worst)
    return _UNIT[key]


def _size_stage(o, torque_nm, modules, rules, limit, margin, max_od):
    """the stage at every module: face solved for the margin, then what does not fit, named"""
    s1, which = unit_stress(o)
    if s1 is None:
        return [dict(why='cannot be cut: ' + which)]
    out = []
    for m in modules:
        face = margin * s1 * 2000.0 * torque_nm / (o['planets'] * o['sun_teeth'] * m * m * limit)
        face = max(rules['face_min_mm'], math.ceil(face * 10.0 - 1e-9) / 10.0)
        st = dict(kind='planetary', configuration='ring-fixed', module_mm=m, face_width_mm=face,
                  **{k: o[k] for k in ('sun_teeth', 'planet_teeth', 'ring_teeth', 'planets', 'sun_shift', 'planet_shift',
                                       'ring_shift', 'tooth_generator')})
        d = 2.0 * m * (o['ring_teeth'] / 2.0 + 1.25 + o['ring_shift'] + rules['rim_modules'])
        why = None
        if face > rules['face_per_sun_diameter_max'] * m * o['sun_teeth']:
            why = 'face %.3g mm is over %.3g of the sun diameter' % (face, rules['face_per_sun_diameter_max'])
        elif max_od and d > max_od:
            why = 'ring needs %.4g mm, over %.4g' % (d, max_od)
        out.append(dict(stage=st, outer_d_mm=d, weakest=which, why=why,
                        margin=limit * o['planets'] * o['sun_teeth'] * m * m * face / (s1 * 2000.0 * torque_nm)))
    return out


def reach(manager, space=SPACE, generator=''):
    """the largest reduction the gear space's tooth counts make, before strength: (ratio, None) | (None, why).
    One stage's largest, to the power of the stages allowed"""
    ranges, _rules, why = _space(manager, space)
    if why:
        return None, why
    gen, why = tooth_generator(manager, generator)
    if gen is None:
        return None, why
    good = [o['ratio'] for o in stage_options(ranges, gen) if not o['why']]
    if not good:
        return None, 'no stage of %s can be built' % space
    return max(good) ** int(ranges['stages_max']), None


def size(manager, ratio, torque_nm, w_in, ratio_tol=0.02, outer_d_mm=None, length_mm=None, min_margin=1.0,
         material=MATERIAL, lubricant=LUBRICANT, space=SPACE, generator=''):
    """-> dict(ok, rows [every candidate], counts by status)"""
    from gears.custom import gear_strength as GS
    ranges, rules, why = _space(manager, space)
    if why:
        return dict(ok=False, refusal=why)
    mat = GS.basis_row(manager, material)
    if mat is None or not mat.get('bending_fatigue_limit_mpa'):
        return dict(ok=False, refusal='%r holds no bending fatigue limit: a face width cannot be sized' % material)
    gen, why = tooth_generator(manager, generator)
    if gen is None:
        return dict(ok=False, refusal=why)
    limit, opts = mat['bending_fatigue_limit_mpa'], stage_options(ranges, gen)
    good = [o for o in opts if not o['why']]
    lo, hi = ratio * (1 - ratio_tol), ratio * (1 + ratio_tol)
    combos = [(o,) for o in good if lo <= o['ratio'] <= hi]
    if ranges['stages_max'] >= 2:
        by = sorted(good, key=lambda o: o['ratio'])
        rs = [o['ratio'] for o in by]
        import bisect
        for a in good:
            for b in by[bisect.bisect_left(rs, lo / a['ratio']):bisect.bisect_right(rs, hi / a['ratio'])]:
                combos.append((a, b))
    if ranges['stages_max'] >= 3 and ranges.get('three_stage_rule') == 'first-two-alike':
        # three stages whose first two are the same stage: the same parts twice. Still far more sets than two
        # stages give (every module of every stage), so a size here takes minutes
        for a in good:
            for b in by[bisect.bisect_left(rs, lo / a['ratio'] ** 2):bisect.bisect_right(rs, hi / a['ratio'] ** 2)]:
                combos.append((a, a, b))
    rows, unbuildable = [], sum(1 for o in opts if o['why'])
    for combo in combos:
        t, per = torque_nm, []
        for o in combo:
            per.append(_size_stage(o, t, ranges['modules_mm'], rules, limit, min_margin, outer_d_mm))
            t *= o['ratio']                              # no loss credited: the later stage is sized for more
        for pick in itertools.product(*per):
            if any('stage' not in p for p in pick):
                rows.append(dict(status='refused', why='; '.join(p['why'] for p in pick if 'stage' not in p),
                                 teeth=[[o['sun_teeth'], o['planet_teeth'], o['ring_teeth'], o['planets']] for o in combo]))
                break
            stages = [p['stage'] for p in pick]
            B = body(stages, rules, mat.get('density_kg_m3'))
            why = [p['why'] for p in pick if p['why']]
            if length_mm and B['dims']['length_mm'] > length_mm:
                why.append('length %.4g mm, over %.4g' % (B['dims']['length_mm'], length_mm))
            r = ratio_of(stages)
            rows.append(dict(status='not-met' if why else 'sized', why='; '.join(why), stages=stages, ratio=r,
                             ratio_error=r / ratio - 1.0, outer_d_mm=B['dims']['outer_d_mm'],
                             length_mm=B['dims']['length_mm'], mass_kg=B['masses'] and B['masses']['total_kg'],
                             inertia_at_input_kg_m2=B['inertia'], min_bending_margin=min(p['margin'] for p in pick),
                             weakest=[p['weakest'] for p in pick]))
    fit = [r for r in rows if r['status'] == 'sized']
    # the sets no other set beats. A set that beats another sorts before it, and whatever beats a set is itself on
    # the front or beaten by one that is: so each set is weighed against the front so far only (a three-stage
    # space sizes hundreds of thousands of sets; weighing every pair took most of the time)
    ahead = []
    for r in sorted(fit, key=lambda r: (r['outer_d_mm'], r['length_mm'], r['mass_kg'] or 0.0)):
        r['pareto'] = not any(_beats(q, r) for q in ahead)
        if r['pareto']:
            ahead.append(r)
    front = sorted((r for r in fit if r['pareto']), key=lambda r: (r['outer_d_mm'] * r['length_mm'], abs(r['ratio_error'])))
    for r in front[:int(rules['full_checks_max'])]:
        fits = [mesh_fit(st, rules['rim_modules'], manager=manager) for st in r['stages']]
        if any(f['status'] != 'ok' for f in fits):
            r.update(status='refused', why='; '.join(f['why'] for f in fits if f['status'] != 'ok'))
            continue
        r['stages'] = [dict(st, ring_addendum_coeff=f['ring_addendum_coeff']) for st, f in zip(r['stages'], fits)]
        r['mesh_fit'] = [dict(ring_addendum_coeff=f['ring_addendum_coeff'], ring_shortened=f['ring_shortened'],
                              planet_tip_gap_mm=f['planet_tip_gap_mm']) for f in fits]
        c = check(manager, r['stages'], torque_nm, w_in, material, lubricant)
        r.update(status='ok' if c['status'] == 'ok' and c['min_bending_margin'] >= min_margin * (1 - 1e-6) else
                 'not-met' if c['status'] == 'ok' else c['status'], why=c.get('why') or r['why'],
                 efficiency=c.get('efficiency'), output_torque_nm=c.get('output_torque_nm'),
                 min_bending_margin=c.get('min_bending_margin', r['min_bending_margin']))
    counts = {}
    for r in rows:
        counts[r['status']] = counts.get(r['status'], 0) + 1
    order = {'ok': 0, 'sized': 1, 'not-met': 2, 'refused': 3}
    rows.sort(key=lambda r: (order.get(r['status'], 4), not r.get('pareto', False),
                             r.get('outer_d_mm', 0) * r.get('length_mm', 0)))
    return dict(ok=True, asked=dict(ratio=ratio, ratio_tol=ratio_tol, input_torque_nm=torque_nm, input_speed_rad_s=w_in,
                                    outer_d_mm=outer_d_mm, length_mm=length_mm, min_bending_margin=min_margin),
                space=space or SPACE, material=material, lubricant=lubricant, tooth_generator=gen['name'], n=len(rows), counts=counts,
                tooth_sets_that_cannot_be_built=unbuildable, rows=rows, gaps=list(GAPS),
                basis='MODEL. ok = checked in full (teeth generated and run together: undercut, tip clearance, the '
                      'ring shortened where its tips would reach the planet root; bending; sliding loss); sized = face '
                      'width from the bending relation only, not yet checked; later stages sized as if the earlier ones '
                      'lost nothing')


def _beats(q, r):
    k = ('outer_d_mm', 'length_mm', 'mass_kg')
    if any(q[x] is None or r[x] is None for x in k):
        k = k[:2]
    return all(q[x] <= r[x] + 1e-12 for x in k) and any(q[x] < r[x] - 1e-12 for x in k)


# ---------------------------------------------------------------- analyses

def _f(v):
    return float(v) if v not in ('', None) else None


def write_candidate(manager, name, ans, gearbox='', space=''):
    from mech_gearbox.objects.gearbox.MechanicalGearboxCandidate import MechanicalGearboxCandidate
    vals = dict(gearbox_ref=gearbox, space_ref=space, status=ans['status'], ratio=ans['ratio'],
                inertia_at_input_kg_m2=ans['inertia_at_input_kg_m2'], basis=ans['basis'], is_prior=False,
                provenance_id='mdg-2', **{k + '_json': json.dumps(ans[k], default=float) for k in (
                    'stages', 'load', 'check', 'dims', 'masses', 'materials', 'gaps')})
    r = next((r for r in manager.objectTables.get('MechanicalGearboxCandidate', {}).values() if r.name == name), None)
    if r is None:
        MechanicalGearboxCandidate(name=name, manager=manager, **vals)
        return 'created'
    for k, v in vals.items():
        setattr(r, k, v)
    return 'updated'


def gearbox_check(manager=None, gearbox='', torque_nm='', speed_rad_s='', min_bending_margin='', material='',
                  lubricant='', space='', save_as='', **_):
    """analysis mech-gearbox-check"""
    g = row(manager, 'MechanicalGearboxDefinition', gearbox or 'gbx-yh-jm1')
    if g is None:
        return dict(ok=False, refusal='no MechanicalGearboxDefinition %r' % gearbox)
    if _f(torque_nm) is None or _f(speed_rad_s) is None:
        return dict(ok=False, refusal='give the input torque_nm and speed_rad_s: a gearbox has no rating without a load')
    ans, why = answer(manager, _j(g['stages_json']), _f(torque_nm), _f(speed_rad_s), material or MATERIAL,
                      lubricant or LUBRICANT, space or SPACE, _f(min_bending_margin))
    if why:
        return dict(ok=False, refusal=why)
    out = dict(ok=True, gearbox=g['name'], **ans)
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        out['written'] = write_candidate(manager, save_as, ans, g['name'])
    return out


def gearbox_size(manager=None, ratio='', torque_nm='', speed_rad_s='', ratio_tol='', outer_d_mm='', length_mm='',
                 min_bending_margin='', material='', lubricant='', space='', limit='', save='', save_as='',
                 tooth_generator='', **_):
    """analysis mech-gearbox-size"""
    if None in (_f(ratio), _f(torque_nm), _f(speed_rad_s)):
        return dict(ok=False, refusal='give ratio, torque_nm and speed_rad_s (at the input)')
    out = size(manager, _f(ratio), _f(torque_nm), _f(speed_rad_s), _f(ratio_tol) or 0.02, _f(outer_d_mm),
               _f(length_mm), _f(min_bending_margin) or 1.0, material or MATERIAL, lubricant or LUBRICANT, space or SPACE,
               tooth_generator)
    if not out['ok']:
        return out
    if save_as:
        if manager is None:
            return dict(ok=False, refusal='nowhere to save %r: no manager' % save_as)
        i = int(_f(save) or 0)
        if i >= len(out['rows']) or 'stages' not in out['rows'][i]:
            return dict(ok=False, refusal='row %d holds no gearbox to save' % i)
        ans, why = answer(manager, out['rows'][i]['stages'], _f(torque_nm), _f(speed_rad_s), material or MATERIAL,
                          lubricant or LUBRICANT, space or SPACE, _f(min_bending_margin) or 1.0)
        if why:
            return dict(ok=False, refusal=why)
        out['written'] = write_candidate(manager, save_as, ans, '', space or SPACE)
    n = int(_f(limit) or 60)
    out.update(listed=min(n, len(out['rows'])), not_listed=max(0, len(out['rows']) - n), rows=out['rows'][:n])
    return out
