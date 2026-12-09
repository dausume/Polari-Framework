"""
@module gears.custom.core_fit

THE CORE FIT of a gear set (2026-12-07, the user: "treat the center
as something we need to fit a bit into ... in this case since it is
a fidget spinner what we are fitting are actually ring sizes").

The centre of a gear set is where something goes IN. What goes in
decides the hole, and the hole decides how small the centre gear may
be. One spec, three kinds so far:

    finger-ring   a finger, stated the way a jeweller states it:
                  us_size (US / Canada ring size, quarter sizes
                  allowed), or iso_circumference_mm (ISO 8653: the
                  ring size IS the inner circumference in mm), or
                  diameter_mm (a measured finger)
    round-shaft   a round shaft: diameter_mm
    hex-bit       a hexagonal driver bit: across_flats_mm
                  (6.35 = the common 1/4 inch bit)

    ease_mm       room added to the stated size, across the hole
                  (default 0: the hole is drawn at exactly the stated
                  size). A printed hole comes out smaller than drawn,
                  by an amount that depends on the printer — so this
                  is a knob to tune after a first print, never a
                  number hidden in here.

THE US RING SIZE, cited: inner diameter = 0.458 in + 0.032 in per
whole size (11.63 mm + 0.8128 mm x size) — the straight-line rule
jewellers' charts follow (US 7 = 17.3 mm, US 10 = 19.8 mm). Which
sizes suit children, women and men is a retailers' statistic, not a
standard, and is NOT stated here: the caller names the size.

THE SIZING RULE (planetary_for_core_fit): with the tooth size
(module), the planets' tooth count and the planet count stated, the
centre gear gets the FEWEST teeth that (a) can be assembled, (b)
every member coheres with, and (c) leave the stated wall between
the hole and the tooth roots. Nothing is re-derived here: the set
is built by gears.custom.planetary_geometry and the wall is read
from the root radius it derived.

@consumers gears.gears_selftest; the print path (a set of shape
rows per core fit)
"""

import math

from gears.custom.planetary_geometry import planetary_shape_rows

KINDS = ('finger-ring', 'round-shaft', 'hex-bit')

US_RING_BASE_MM = 0.458 * 25.4      # inner diameter of US size 0
US_RING_STEP_MM = 0.032 * 25.4      # per whole US size
US_RING_SIZES = (0.0, 16.0)         # the range the charts cover


def ring_inner_diameter(us_size):
    """Inner diameter (mm) of a US / Canada ring size."""
    return US_RING_BASE_MM + US_RING_STEP_MM * float(us_size)


def _positive(spec, key, refusals):
    try:
        value = float(spec.get(key) or 0)
    except (TypeError, ValueError):
        value = 0.0
    if value <= 0:
        refusals.append(f'{key} must be > 0 (got {spec.get(key)!r})')
    return value


def _finger(spec, refusals):
    stated = [k for k in ('us_size', 'iso_circumference_mm',
                          'diameter_mm') if spec.get(k) is not None]
    if len(stated) != 1:
        refusals.append('a finger-ring states its size once: us_size, '
                        'or iso_circumference_mm, or diameter_mm '
                        f'(got {stated or "none"})')
        return 0.0, ''
    key = stated[0]
    if key == 'us_size':
        try:
            size = float(spec['us_size'])
        except (TypeError, ValueError):
            size = -1.0
        lo, hi = US_RING_SIZES
        if not (lo <= size <= hi and (size * 4).is_integer()):
            refusals.append(f'us_size must be {lo:g}..{hi:g} in '
                            f'quarter sizes (got {spec["us_size"]!r})')
            return 0.0, ''
        return ring_inner_diameter(size), f'ring size US {size:g}'
    value = _positive(spec, key, refusals)
    if key == 'iso_circumference_mm':
        return value / math.pi, f'ring size ISO {value:g}'
    return value, f'finger {value:g} mm'


def core_fit(spec):
    """What goes into the centre, resolved to the hole: {ok, kind,
    label, nominalMm, easeMm, holeMm, bore (the bore knobs of the
    centre gear's shape row), reach (how far from the centre the
    hole reaches)}. Refuses naming the knob."""
    spec = dict(spec or {})
    kind = spec.get('kind')
    if kind not in KINDS:
        return {'ok': False, 'refusals': [
            f'kind must be one of {list(KINDS)} (got {kind!r})']}
    refusals = []
    try:
        ease = float(spec.get('ease_mm') or 0)
    except (TypeError, ValueError):
        ease = -1.0
    if ease < 0:
        refusals.append(f'ease_mm must be >= 0 '
                        f'(got {spec.get("ease_mm")!r})')
    if kind == 'finger-ring':
        nominal, label = _finger(spec, refusals)
    elif kind == 'round-shaft':
        nominal = _positive(spec, 'diameter_mm', refusals)
        label = f'shaft {nominal:g} mm'
    else:
        nominal = _positive(spec, 'across_flats_mm', refusals)
        label = f'hex bit {nominal:g} mm across flats'
    if refusals:
        return {'ok': False, 'refusals': refusals}
    hole = nominal + ease
    if kind == 'hex-bit':
        bore = {'bore_sides': 6, 'bore_across_flats': round(hole, 6)}
        reach = hole / 2.0 / math.cos(math.pi / 6)
    else:
        bore = {'bore_radius': round(hole / 2.0, 6)}
        reach = hole / 2.0
    return {'ok': True, 'kind': kind, 'label': label,
            'nominalMm': round(nominal, 4), 'easeMm': ease,
            'holeMm': round(hole, 4), 'bore': bore,
            'reach': round(reach, 6)}


def planetary_for_core_fit(name, spec, *, module, wall,
                           planet_teeth=18, n_planets=3,
                           max_sun_teeth=120, **knobs):
    """The planetary set around one core fit: the fewest centre-gear
    teeth that assemble, cohere and keep `wall` between the hole and
    the tooth roots. `knobs` go to planetary_shape_rows unchanged
    (face_width, helix_angle_deg, herringbone, fit_clearance,
    rim_thickness, ...). When the ring's teeth must be shortened the
    height the set itself names is used, and reported.

    Returns planetary_shape_rows' answer plus 'coreFit' and 'chosen'
    {sunTeeth, ringTeeth, wall, ringAddendumCoeff}; a refusal lists
    why each smaller centre gear was passed over."""
    fit = core_fit(spec)
    if not fit['ok']:
        return {'ok': False, 'refusal': '; '.join(fit['refusals'])}
    if wall <= 0:
        return {'ok': False,
                'refusal': f'wall must be > 0 (got {wall:g})'}
    asked = float(knobs.pop('ring_addendum_coeff', 1.0))
    passed = []
    for z_s in range(3, int(max_sun_teeth) + 1):
        z_r = z_s + 2 * int(planet_teeth)
        if (z_s + z_r) % int(n_planets):
            continue            # cannot be assembled: not a candidate
        ha = asked
        got = planetary_shape_rows(
            name, z_s, z_r, n_planets, module=module,
            sun_bore=fit['bore'], ring_addendum_coeff=ha, **knobs)
        if not got.get('ok') and got.get('ringAddendumLimit'):
            ha = got['ringAddendumLimit']
            got = planetary_shape_rows(
                name, z_s, z_r, n_planets, module=module,
                sun_bore=fit['bore'], ring_addendum_coeff=ha, **knobs)
        if not got.get('ok'):
            passed.append(f'{z_s} teeth: {got.get("refusal")}')
            continue
        left = got['derived'][f'{name}-sun']['rootRadius'] - fit['reach']
        if left < wall:
            passed.append(f'{z_s} teeth: only {left:.2f} of wall '
                          f'around the hole')
            continue
        return {**got, 'coreFit': fit, 'passedOver': passed,
                'chosen': {'sunTeeth': z_s, 'ringTeeth': z_r,
                           'wall': round(left, 4),
                           'ringAddendumCoeff': ha}}
    return {'ok': False, 'passedOver': passed,
            'refusal': f'no centre gear up to {max_sun_teeth} teeth '
                       f'holds {fit["label"]} with a wall of '
                       f'{wall:g} — raise module or max_sun_teeth, '
                       f'or lower wall'}
