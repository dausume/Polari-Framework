"""
@module mathshapes.custom.gear_geometry

gr-3 (named a seam since the gears arc; demanded by Dustin
2026-08-01): "the math definition of the gear should be accurate,
showing the teeth of the gear and allowing the math definition of
those teeth to be tuned."

THE MATH OBJECT — a gear is fully determined by:

    m        module (mm per tooth of pitch diameter) — OR derived
             from a followed shape via the cascade (pitch radius =
             ref value x ratio, then m = 2 r_p / z)
    z        tooth count
    alpha    pressure angle (deg)
    x        profile-shift coefficient — THE low-tooth-count knob:
             clock pinions run 6-12 teeth, which UNDERCUT at x=0;
             shifting the profile outward restores a solid flank
    face     face width; bore radius; center; axis

and, since the planetary-gear work (2026-12-07, for printed gear
sets — every one optional, a plain spur gear is unchanged):

    kind             'external' (default) or 'internal' — the RING
                     gear: teeth point inward, cut into a ring whose
                     outside is rim_radius (or rim_thickness beyond
                     the tooth roots)
    helix_angle_deg  lean of the teeth at the pitch circle (+ is a
                     right-hand helix). The module stays the
                     TRANSVERSE one: the profile in the plane of
                     rotation is the spur profile, turned as it
                     climbs the face, so centre distances stay
                     m (z1 + z2) / 2
    herringbone      the lean reverses at mid-face (a V), which
                     holds a printed set together along its axis
    fit_clearance    how far EVERY tooth surface (flank, tip, root)
                     steps back from the theoretical one, in the
                     shape's units. The offset curve of an involute
                     is the same involute turned by c / r_b, so this
                     is exact, not an approximation. Two meshing
                     gears cut with c each leave 2c between flanks
    rotation_deg     the whole gear turned about its axis (how a
                     train is put in mesh: gears.custom.planetary
                     states the angle of each member)
    helix_slices     how many slices the face is meshed in (derived
                     from the twist when not given)
    root_fillet_coeff  external gears: the root as a cutting rack
                     with a rounded tip really leaves it (0.38 = the
                     standard rack) — the room a mating tooth tip
                     needs. See mathshapes.custom.gear_root
    bore_sides +     a straight-sided bore (6 = a hex bit) in place
    bore_across_flats  of the round bore_radius. See
                     mathshapes.custom.gear_bore
    rim_relief ...   internal gears: a pattern cut into the outside
                     of the ring (knurl, flutes, or a grid of
                     heights). See mathshapes.custom.gear_relief

Derived, never stated: pitch r_p = m z / 2, base r_b = r_p cos α,
tip r_a = r_p + m(1 + x), root r_f = r_p − m(1.25 − x), tooth
thickness at pitch. The flank is the true INVOLUTE of the base
circle: p(t) = r_b (cos t + t sin t, sin t − t cos t). For the
internal gear the same flank bounds the tooth SPACE: tip r_p −
m(1 − x) (inside), root r_p + m(1.25 + x) (outside).

Coherence refusals name the knob: z < 3, non-positive module, a
bore swallowing the root circle, and UNDERCUT (z below the shifted
limit) — the refusal states the minimum profile shift that clears
it. An internal gear refuses when its tooth tips reach inside its
own base circle (no involute exists there), naming the addendum
that clears it. Horological honesty: real clock trains historically
use CYCLOIDAL profiles for very low counts; that family stays a
named seam (gears.PROFILE_FAMILIES has it), and this
involute-with-shift object says so in its note rather than
pretending to be it.

@consumers mathshapes.custom.shape_analysis (family 'gear'),
motors.motor_shapes_seed seeds, gears.custom.planetary (the rows of
a planetary set), mathshapes.winding_selftest,
mathshapes.gear_selftest
"""

import math

from mathshapes.custom.gear_bore import (
    bore_area, bore_derived, bore_radius_at, bore_spec,
)
from mathshapes.custom.gear_relief import (
    densify, densify_counts, relief_derived, relief_mean_r2,
    relief_spec, relief_wall_refusal, rim_wall)
from mathshapes.custom.gear_root import (
    form_radius, root_fillet, root_fillet_refusal,
)

KINDS = ('external', 'internal')


def _involute_point(r_b, t):
    return (r_b * (math.cos(t) + t * math.sin(t)),
            r_b * (math.sin(t) - t * math.cos(t)))


def _involute_t_at(r_b, r):
    return math.sqrt(max(r * r / (r_b * r_b) - 1.0, 0.0))


def _inv_at(r_b, r):
    """Polar angle the involute has turned through when it reaches
    radius r (inv of the pressure angle there)."""
    t = _involute_t_at(r_b, r)
    return t - math.atan(t)


def gear_coherence(params, resolve_ref=None):
    """Validate the tunables into the gear MATH OBJECT (or refuse,
    naming every incoherence and its knob)."""
    refusals = []
    z = params.get('teeth', 0)
    alpha_deg = float(params.get('pressure_angle_deg', 20.0))
    x = float(params.get('profile_shift', 0.0))
    face = float(params.get('face_width', 0) or 0)
    bore = float(params.get('bore_radius', 0) or 0)
    center = [float(c) for c in params.get('center', [0, 0, 0])]
    axis = params.get('axis', 'z')
    kind = params.get('kind') or 'external'
    beta_deg = float(params.get('helix_angle_deg', 0.0) or 0.0)
    herringbone = bool(params.get('herringbone', False))
    c = float(params.get('fit_clearance', 0.0) or 0.0)
    rot = math.radians(float(params.get('rotation_deg', 0.0) or 0.0))
    if not (isinstance(z, (int, float)) and z >= 3
            and float(z).is_integer()):
        refusals.append(f'teeth must be a whole number >= 3 '
                        f'(got {z!r})')
    m = params.get('module')
    ref = params.get('ref')
    if ref and resolve_ref is not None:
        # the cascade: pitch radius follows a named derived value.
        got = resolve_ref(ref, params.get('radius_from',
                                          'flangeRadius'))
        if got is None:
            refusals.append(f'ref "{ref}" resolves no '
                            f'"{params.get("radius_from")}" value')
        elif refusals == []:
            r_p = got * float(params.get('radius_ratio', 1.0))
            m = 2.0 * r_p / int(z)
    if m is None:
        refusals.append('needs module (or ref + radius_ratio to '
                        'derive it through the cascade)')
    elif float(m) <= 0:
        refusals.append(f'module must be > 0 (got {m})')
    if face <= 0:
        refusals.append(f'face_width must be > 0 (got {face})')
    if not (0 < alpha_deg < 45):
        refusals.append(f'pressure_angle_deg must be in (0, 45) '
                        f'(got {alpha_deg})')
    if kind not in KINDS:
        refusals.append(f'kind must be one of {list(KINDS)} '
                        f'(got {kind!r})')
    if not (-45 < beta_deg < 45):
        refusals.append(f'helix_angle_deg must be in (-45, 45) '
                        f'(got {beta_deg:g})')
    if herringbone and beta_deg == 0:
        refusals.append('herringbone needs helix_angle_deg (the '
                        'lean of each half of the V; got 0)')
    if c < 0:
        refusals.append(f'fit_clearance must be >= 0 (got {c:g})')
    fillet = float(params.get('root_fillet_coeff', 0.0) or 0.0)
    if fillet and kind == 'internal':
        refusals.append('root_fillet_coeff is for external gears '
                        '(an internal gear is not cut by a rack)')
    sided, why = bore_spec(params, beta_deg != 0 and not herringbone)
    refusals += why
    if sided and kind == 'internal':
        refusals.append('an internal gear has no bore — drop '
                        'bore_sides / bore_across_flats')
    relief, why = relief_spec(params, kind == 'internal')
    refusals += why
    if refusals:
        return {'ok': False, 'refusals': refusals}
    bore = sided.get('bore', bore)
    z = int(z)
    m = float(m)
    alpha = math.radians(alpha_deg)
    ha = float(params.get('addendum_coeff', 1.0))
    hf = float(params.get('dedendum_coeff', 1.25))
    r_p = m * z / 2.0
    r_b = r_p * math.cos(alpha)
    common = {'m': m, 'z': z, 'alpha': alpha, 'x': x, 'face': face,
              'center': center, 'axis': axis, 'r_p': r_p,
              'r_b': r_b, 'kind': kind, 'c': c, 'rot': rot,
              'beta': math.radians(beta_deg),
              'herringbone': herringbone}
    common['slices'] = _slices(common, params.get('helix_slices'))
    if relief:
        common['relief'] = relief
    extra = _extra_derived(common, beta_deg)
    if kind == 'internal':
        return _internal_coherence(params, common, extra, ha, hf,
                                   bore)
    r_a = r_p + m * (ha + x) - c
    r_f = max(r_p - m * (hf - x) - c, 0.0)
    # undercut: the classic limit z_min = 2(1-x)/sin^2(alpha) —
    # below it the flank digs into the root. The refusal names the
    # shift that clears it.
    z_min = 2.0 * (1.0 - x) / (math.sin(alpha) ** 2)
    if z < z_min:
        x_needed = 1.0 - z * math.sin(alpha) ** 2 / 2.0
        return {'ok': False, 'refusals': [
            f'{z} teeth UNDERCUT at profile shift {x:g} (needs z '
            f'>= {z_min:.1f}) — raise profile_shift to '
            f'>= {x_needed:.2f}, or use the cycloidal profile '
            f'(the horological answer for low counts; a named '
            f'seam, not built here)']}
    if bore >= r_f:
        return {'ok': False, 'refusals': [
            (f'the corners of the bore (radius {bore:.4g}) swallow'
             if sided else f'bore_radius {bore} swallows')
            + f' the root circle ({r_f:.4g}) — no tooth would '
              f'remain attached']}
    common.update({k: v for k, v in sided.items() if k != 'bore'})
    extra = {**extra, **bore_derived({**sided})}
    if fillet:
        why = root_fillet_refusal(m, z, alpha, x, hf, fillet)
        if why:
            return {'ok': False, 'refusals': [why]}
        common.update(rho=fillet * m, hf=hf)
        extra = {**extra, 'rootFilletRadius': round(fillet * m, 6),
                 'formRadius': round(form_radius(common), 6)}
    # tip-thickness coherence: a shifted tooth SHARPENS as the
    # addendum grows; a tip that crosses zero is self-intersecting
    # geometry, not a gear. The refusal names both knobs.
    inv_a = math.tan(alpha) - alpha
    half_pitch = (math.pi / (2 * z)
                  + 2 * x * math.tan(alpha) / z) - c / r_b
    t_tip = math.sqrt(max((r_a / r_b) ** 2 - 1.0, 0.0))
    phi_tip = math.atan2(math.sin(t_tip) - t_tip * math.cos(t_tip),
                         math.cos(t_tip) + t_tip * math.sin(t_tip))
    tip_half_angle = half_pitch + inv_a - phi_tip
    if tip_half_angle <= 0:
        return {'ok': False, 'refusals': [
            f'the tooth tip sharpens to NOTHING at this tuning '
            f'(profile shift {x:g}, addendum_coeff {ha:g}'
            + (f', fit_clearance {c:g}' if c else '') + ') — '
            f'shorten the addendum (addendum_coeff) or reduce '
            f'profile_shift'
            + (' or fit_clearance' if c else '')]}
    tooth_thickness = (m * (math.pi / 2 + 2 * x * math.tan(alpha))
                       - 2 * c / math.cos(alpha))
    return {
        'ok': True,
        'object': {**common, 'bore': bore, 'r_a': r_a, 'r_f': r_f},
        'derived': {
            'pitchRadius': round(r_p, 6),
            'baseRadius': round(r_b, 6),
            'tipRadius': round(r_a, 6),
            'rootRadius': round(r_f, 6),
            'module': round(m, 6),
            'toothThicknessAtPitch': round(tooth_thickness, 6),
            'tipLand': round(2 * tip_half_angle * r_a, 6),
            'undercutLimitTeeth': round(z_min, 2),
            **extra,
        },
        'latex': (r'\text{flank: } p(t) = r_b\,(\cos t + t\sin t,'
                  r'\ \sin t - t\cos t),\quad r_p = \tfrac{mz}{2},'
                  r'\ r_b = r_p\cos\alpha'),
        'note': 'involute with profile shift; very low counts are '
                'historically CYCLOIDAL in clockwork — that '
                'profile family remains a named seam',
    }


def _internal_coherence(params, common, extra, ha, hf, bore):
    """The RING gear: the involute bounds the tooth SPACE, the
    material is the ring around it."""
    m, z, alpha, x = (common['m'], common['z'], common['alpha'],
                      common['x'])
    r_p, r_b, c = common['r_p'], common['r_b'], common['c']
    r_tip = r_p - m * (ha - x)          # where the teeth end (inside)
    r_root = r_p + m * (hf + x)         # bottom of the spaces
    if bore > 0:
        return {'ok': False, 'refusals': [
            'an internal gear has no bore — its opening is the '
            'tooth circle; drop bore_radius (the outside is '
            'rim_radius)']}
    if r_tip < r_b - 1e-9:
        ha_max = z * (1.0 - math.cos(alpha)) / 2.0 + x
        z_need = math.ceil(2.0 * (ha - x)
                           / (1.0 - math.cos(alpha)))
        return {'ok': False, 'refusals': [
            f'the tooth tips of this internal gear (radius '
            f'{r_tip:.4g}) reach INSIDE its base circle '
            f'({r_b:.4g}), where no involute exists — shorten '
            f'them (addendum_coeff <= {ha_max:.2f}), raise '
            f'profile_shift, or use >= {z_need} teeth']}
    r_tip += c
    r_root += c
    inv_a = math.tan(alpha) - alpha
    half_space = (math.pi / (2 * z)
                  + 2 * x * math.tan(alpha) / z) + c / r_b
    top_half = half_space + inv_a - _inv_at(r_b, r_root)
    if top_half <= 0:
        return {'ok': False, 'refusals': [
            f'the tooth SPACE closes to nothing before it reaches '
            f'the root circle ({r_root:.4g}) — lower '
            f'dedendum_coeff ({hf:g}) or raise profile_shift']}
    land_half = (math.pi / z
                 - (half_space + inv_a - _inv_at(r_b, r_tip)))
    if land_half <= 0:
        return {'ok': False, 'refusals': [
            f'no tooth is left between two spaces at the tip '
            f'circle — lower fit_clearance ({c:g}) or '
            f'profile_shift ({x:g})']}
    rim = params.get('rim_radius')
    if rim is None and params.get('rim_thickness') is not None:
        rim = r_root + float(params['rim_thickness'])
    if rim is None:
        return {'ok': False, 'refusals': [
            'an internal gear needs rim_radius (the outside of '
            'the ring) or rim_thickness (the wall beyond the '
            f'tooth roots, which sit at {r_root:.4g})']}
    rim = float(rim)
    if rim <= r_root:
        return {'ok': False, 'refusals': [
            f'rim_radius {rim:g} leaves no wall beyond the tooth '
            f'roots ({r_root:.4g}) — raise it, or state '
            f'rim_thickness']}
    rel = common.get('relief')
    if rel:
        why = relief_wall_refusal(rel, rim, r_root)
        if why:
            return {'ok': False, 'refusals': [why]}
        extra = {**extra, **relief_derived(rel, rim, r_root)}
    return {
        'ok': True,
        'object': {**common, 'bore': 0.0, 'r_a': r_tip,
                   'r_f': r_root, 'rim': rim},
        'derived': {
            'pitchRadius': round(r_p, 6),
            'baseRadius': round(r_b, 6),
            'tipRadius': round(r_tip, 6),
            'rootRadius': round(r_root, 6),
            'rimRadius': round(rim, 6),
            'module': round(m, 6),
            'spaceWidthAtPitch': round(2 * half_space * r_p, 6),
            'tipLand': round(2 * land_half * r_tip, 6),
            'fullInvoluteLimitTeeth': round(
                2.0 * (ha - x) / (1.0 - math.cos(alpha)), 2),
            **extra,
        },
        'latex': (r'\text{space flank: } p(t) = r_b\,(\cos t + '
                  r't\sin t,\ \sin t - t\cos t),\quad r_p = '
                  r'\tfrac{mz}{2},\ r_b = r_p\cos\alpha'),
        'note': 'internal (ring) involute gear: the involute '
                'bounds the tooth space, the ring is the material',
    }


def _slices(obj, stated):
    """How many slices the face is meshed in: 1 for straight
    teeth; for a helix enough that no slice turns more than a
    twelfth of a tooth pitch (even for a herringbone, so one slice
    boundary is the point of the V)."""
    if not obj['beta']:
        return 1
    if stated:
        n = max(1, int(stated))
    else:
        total = abs(obj['face'] * math.tan(obj['beta']) / obj['r_p'])
        n = min(96, max(2, math.ceil(
            total / (2 * math.pi / obj['z'] / 12.0))))
    if obj['herringbone'] and n % 2:
        n += 1
    return n


def _extra_derived(obj, beta_deg):
    """The derived values only a non-default tuning has (a plain
    spur gear's derived block stays exactly what it was)."""
    extra = {}
    if obj['kind'] != 'external':
        extra['kind'] = obj['kind']
    if obj['c']:
        extra['fitClearance'] = round(obj['c'], 6)
    if obj['beta']:
        run = obj['face'] / (2.0 if obj['herringbone'] else 1.0)
        extra['helixAngleDeg'] = round(beta_deg, 6)
        extra['hand'] = 'right' if beta_deg > 0 else 'left'
        extra['toothForm'] = ('herringbone' if obj['herringbone']
                              else 'helical')
        extra['twistDeg'] = round(math.degrees(
            run * math.tan(obj['beta']) / obj['r_p']), 6)
        extra['slices'] = obj['slices']
    if obj['rot']:
        extra['rotationDeg'] = round(math.degrees(obj['rot']), 6)
    return extra


def gear_twist(obj, s):
    """How far the profile has turned (radians) at the fraction s
    of the face (0 = bottom, 1 = top). Zero at mid-face, so the
    stated rotation is the gear's angle at its middle plane."""
    beta = obj.get('beta', 0.0)
    if not beta:
        return 0.0
    k = obj['face'] * math.tan(beta) / obj['r_p']
    if obj.get('herringbone'):
        return -k * abs(s - 0.5)
    return k * (s - 0.5)


def gear_profile(obj, flank_samples=8, twist=0.0):
    """One revolution of the 2D tooth profile (list of [px, py] in
    the gear plane, counter-clockwise, closed implicitly). For an
    internal gear this is the outline of the OPENING (the tooth
    spaces reach outward to the root circle)."""
    z, r_b = obj['z'], obj['r_b']
    internal = obj.get('kind') == 'internal'
    # r_hi: where the involute-bounded lobe ends; r_lo: the arc
    # between two lobes. External: tooth tip / root. Internal: the
    # lobe is the SPACE, so root (outside) / tooth tip (inside).
    r_hi, r_lo = ((obj['r_f'], obj['r_a']) if internal
                  else (obj['r_a'], obj['r_f']))
    # angular half-thickness of the tooth at the pitch circle,
    # shifted; involute angle bookkeeping (inv α).
    alpha = obj['alpha']
    inv = math.tan(alpha) - alpha
    half_pitch = (math.pi / (2 * obj['z'])
                  + 2 * obj['x'] * math.tan(alpha) / obj['z'])
    c = obj.get('c', 0.0)
    if c:
        # the offset of an involute is the same involute turned by
        # c / r_b: material steps back, so an external tooth thins
        # and an internal space widens.
        half_pitch += (c if internal else -c) / r_b
    turn = obj.get('rot', 0.0) + twist
    # the flank starts where the lobe leaves the arc between lobes
    # — at the base circle when that arc lies inside it (below the
    # base circle the flank is the radial line down to the arc).
    t0 = _involute_t_at(r_b, max(r_lo, r_b))
    t_tip = _involute_t_at(r_b, r_hi)
    offs = half_pitch + inv
    # a GENERATED root: the fillet a rounded rack tip leaves runs
    # from the root circle up to the form point, and the involute
    # starts there instead.
    fillet = []
    if obj.get('rho') and not internal:
        fillet = root_fillet(obj, max(3, flank_samples // 2))
        t0 = _involute_t_at(r_b, fillet[-1][0])
        fillet = fillet[:-1]
    prof = []
    for k in range(z):
        base_ang = 2 * math.pi * k / z + turn
        # tooth centered on base_ang: rising flank, tip arc,
        # falling flank, then root arc to the next tooth.
        rise = [(r, offs - psi) for r, psi in fillet]
        fall = []
        for i in range(flank_samples + 1):
            t = t0 + (t_tip - t0) * i / flank_samples
            px, py = _involute_point(r_b, t)
            r = math.hypot(px, py)
            phi = math.atan2(py, px)          # involute rolls +phi
            rise.append((r, phi))
        # place flanks symmetric about the tooth center: the
        # involute at the pitch radius sits inv(alpha) past its
        # base-circle start; rotate so pitch-thickness lands right.
        for r, phi in rise:
            a = base_ang - offs + phi
            fall.append((r, base_ang + offs - phi))
            prof.append([r * math.cos(a), r * math.sin(a)])
        for r, a in reversed(fall):
            prof.append([r * math.cos(a), r * math.sin(a)])
        # root arc between this tooth's falling flank and the next
        # tooth's rising flank.
        a0 = base_ang + offs - rise[0][1]
        a1 = base_ang + 2 * math.pi / z - offs + rise[0][1]
        for i in range(1, 4):
            a = a0 + (a1 - a0) * i / 4
            prof.append([r_lo * math.cos(a), r_lo * math.sin(a)])
    return prof


def gear_volume(obj, flank_samples=8):
    """Exact volume of the extruded solid: shoelace area of the
    tooth-profile polygon minus the bore disc, times face width —
    the same profile the mesh draws, so bill and picture agree.
    (A helix only turns the profile as it climbs, so the volume is
    the same.) Internal: the rim disc minus the opening."""
    prof = gear_profile(obj, flank_samples=flank_samples)
    area2 = 0.0
    for i in range(len(prof)):
        x0, y0 = prof[i - 1]
        x1, y1 = prof[i]
        area2 += x0 * y1 - x1 * y0
    area = abs(area2) / 2.0
    if obj.get('kind') == 'internal':
        rim2 = (relief_mean_r2(obj) if obj.get('relief')
                else obj['rim'] ** 2)
        return max(math.pi * rim2 - area, 0.0) * obj['face']
    area -= bore_area(obj)
    return max(area, 0.0) * obj['face']


def gear_mesh(obj, flank_samples=8):
    """Extruded gear solid: profile walls + bore walls + top and
    bottom annuli, one vertex set (the tube_mesh idiom). A helix
    stacks the profile in slices, each turned by gear_twist; the
    plain wall (bore, or the rim of an internal gear) keeps two
    rings, turned with the bottom and top slice — unless the rim
    carries a relief, which is meshed in its own levels."""
    internal = obj.get('kind') == 'internal'
    layers = int(obj.get('slices', 1) or 1)
    rings = [gear_profile(obj, flank_samples=flank_samples,
                          twist=gear_twist(obj, l / layers))
             for l in range(layers + 1)]
    rel = obj.get('relief') if internal else None
    if rel:
        # the rim wall shares the rays of the outline, so the
        # outline gets points wherever the pattern needs them.
        counts = densify_counts(rings[0], rel['step'] / obj['rim'])
        rings = [densify(ring, counts) for ring in rings]
    n = len(rings[0])
    levels = [0.0, 1.0]
    c, axis, face = obj['center'], obj['axis'], obj['face']
    ai = {'x': 0, 'y': 1, 'z': 2}[axis]
    p0, p1 = (ai + 1) % 3, (ai + 2) % 3

    def lift(p2, t):
        p = [0.0, 0.0, 0.0]
        p[ai] = c[ai] - face / 2 + t * face
        p[p0] = c[p0] + p2[0]
        p[p1] = c[p1] + p2[1]
        return p

    if rel:
        plain, levels = rim_wall(
            obj, rings[0],
            gear_twist(obj, 1.0) - gear_twist(obj, 0.0))
    elif internal:
        # the rim point of each profile point lies on the same ray:
        # the wall is thin, so the end faces must not cross a space.
        rim = obj['rim']
        plain = [[[rim * p[0] / math.hypot(p[0], p[1]),
                   rim * p[1] / math.hypot(p[0], p[1])]
                  for p in ring] for ring in (rings[0], rings[-1])]
    else:
        bore_r = obj['bore'] if obj['bore'] > 0 else obj['r_f'] * 0.25
        # ray i of the bore follows point i of the outline; a
        # straight-sided bore stays put on the gear (it only turns
        # with rotation_deg), so its wall is read along that ray.
        rot = obj.get('rot', 0.0)
        plain = [[[bore_radius_at(obj, bore_r, a - rot) * math.cos(a),
                   bore_radius_at(obj, bore_r, a - rot) * math.sin(a)]
                  for a in (2 * math.pi * i / n + rot + twist
                            for i in range(n))]
                 for twist in (gear_twist(obj, 0.0),
                               gear_twist(obj, 1.0))]
    pts = []
    for l, ring in enumerate(rings):
        pts += [lift(p, l / layers) for p in ring]
    for ring, t in zip(plain, levels):
        pts += [lift(p, t) for p in ring]
    ob, ot = 0, layers * n
    ib = (layers + 1) * n
    it_ = ib + (len(plain) - 1) * n
    tris = []
    for j in range(n):
        jn = (j + 1) % n
        for l in range(layers):
            a, b = l * n, (l + 1) * n
            tris.append([a + j, a + jn, b + j])      # toothed wall
            tris.append([a + jn, b + jn, b + j])
        for k in range(len(plain) - 1):
            a, b = ib + k * n, ib + (k + 1) * n
            tris.append([a + j, b + j, a + jn])      # plain wall
            tris.append([a + jn, b + j, b + jn])
        tris.append([ob + j, ib + j, ob + jn])       # bottom
        tris.append([ob + jn, ib + j, ib + jn])
        tris.append([ot + j, ot + jn, it_ + j])      # top
        tris.append([ot + jn, it_ + jn, it_ + j])
    if internal:
        # the toothed wall is now the INSIDE of the solid: every
        # face turns over.
        tris = [[a, c_, b] for a, b, c_ in tris]
    return pts, tris
