"""
@module mathshapes.custom.gear_bore

THE BORE of an external gear (2026-12-07, the user: "treat the center
as something we need to fit a bit into"). A gear's centre is where
something goes IN: a shaft, a driver bit, a finger. Two shapes:

    bore_radius           a round hole (as before; unchanged)
    bore_sides +          a straight-sided hole: bore_sides flats,
    bore_across_flats     bore_across_flats between opposite flats
                          (6 = a hex bit, 4 = a square drive; for an
                          odd count it is twice the distance from the
                          centre to a flat)

The hole is stated at its FINISHED size. What goes in, and how much
room it gets, is a fit question answered above this module
(gears.custom.core_fit); here the hole is only drawn.

A straight-sided hole does not turn with a helix (a bit is straight),
so it is drawn for spur and herringbone gears, where the bottom and
the top face show the same outline; a one-way helix refuses, naming
the knob.

@consumers mathshapes.custom.gear_geometry (gear_coherence,
gear_volume, gear_mesh)
"""

import math


def bore_spec(params, one_way_helix):
    """({fields of the math object}, [refusals]) for a straight-sided
    bore; ({}, []) when the row states none (the round bore path)."""
    sides = params.get('bore_sides', 0) or 0
    flats = float(params.get('bore_across_flats', 0) or 0)
    if not sides and not flats:
        return {}, []
    refusals = []
    if not (isinstance(sides, (int, float)) and float(sides).is_integer()
            and sides >= 3):
        refusals.append(f'bore_sides must be a whole number >= 3 '
                        f'(6 = a hex bit, 4 = a square drive; got '
                        f'{sides!r})')
    if flats <= 0:
        refusals.append(f'bore_across_flats must be > 0 when '
                        f'bore_sides is set (got {flats:g})')
    if float(params.get('bore_radius', 0) or 0) > 0:
        refusals.append('state the bore once: bore_radius (round) or '
                        'bore_sides + bore_across_flats '
                        '(straight-sided), not both')
    if one_way_helix:
        refusals.append('a straight-sided bore is drawn for spur and '
                        'herringbone gears only — set herringbone, '
                        'or helix_angle_deg 0, or use bore_radius')
    if refusals:
        return {}, refusals
    sides = int(sides)
    apothem = flats / 2.0
    return {'bore_sides': sides, 'bore_apothem': apothem,
            'bore': apothem / math.cos(math.pi / sides)}, []


def bore_derived(obj):
    """Derived values of a straight-sided bore ({} for a round one)."""
    if not obj.get('bore_sides'):
        return {}
    return {'boreSides': obj['bore_sides'],
            'boreAcrossFlats': round(2.0 * obj['bore_apothem'], 6),
            'boreCornerRadius': round(obj['bore'], 6)}


def bore_radius_at(obj, radius, angle):
    """Distance from the centre to the bore wall along the ray at
    `angle` from the gear's own zero (a corner of a straight-sided
    bore sits there). `radius` is the round bore's radius."""
    sides = obj.get('bore_sides')
    if not sides:
        return radius
    step = 2.0 * math.pi / sides
    off = (angle % step) - step / 2.0
    return obj['bore_apothem'] / math.cos(off)


def bore_area(obj):
    """Cross-section the bore removes (0 when none is stated)."""
    sides = obj.get('bore_sides')
    if sides:
        return (sides * obj['bore_apothem'] ** 2
                * math.tan(math.pi / sides))
    return math.pi * obj['bore'] ** 2 if obj['bore'] > 0 else 0.0
