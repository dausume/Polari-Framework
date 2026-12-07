"""
@module mathshapes.custom.gear_root

THE GENERATED ROOT of an external involute gear (2026-12-07, found
by measuring a planetary set: with the plain drawn root, the tip
of a mating tooth ran into the corner between flank and root).

A real gear is cut by a rack whose tooth tip is ROUNDED. The flank
of the rack makes the involute; the rounded tip makes the root
fillet, and that fillet is exactly the room a mating tooth tip
needs. The knob is the rounding of the rack tip:

    root_fillet_coeff   rounding radius / module. 0.38 is the
                        standard basic rack (ISO 53): with the
                        standard root depth of 1.25 modules the
                        rack flank is then straight to exactly 1.0
                        module below the pitch line — the depth the
                        classic undercut limit 2(1-x)/sin^2(alpha)
                        assumes. Absent or 0 = the plain root (the
                        gear rows that existed before this knob).

The math, derived (never a tuned picture): the centre of the
rounding is a point of the rack, so it travels a trochoid in the
gear's plane while the rack rolls on the pitch circle; the fillet
is that path moved out by the rounding radius along its normal (an
offset curve — and a fit clearance c simply makes the offset
rho + c, so the fillet steps back exactly as the involute does).
It hands over to the involute at the point of the rack where the
rounding meets the straight flank, tangent to it.

@consumers mathshapes.custom.gear_geometry (gear_coherence,
gear_profile); gears.custom.planetary_geometry (form radius)
"""

import math


def _rack(obj):
    """(u, v) of the rounding centre in the rack: u from the middle
    of the rack tooth, v from the pitch line (negative = toward the
    gear centre)."""
    m, alpha, rho = obj['m'], obj['alpha'], obj['rho']
    v = -(obj['hf'] - obj['x']) * m + rho
    u = (math.pi * m / 4.0 - (obj['hf'] * m - rho) * math.tan(alpha)
         - rho / math.cos(alpha))
    return u, v


def root_fillet_refusal(m, z, alpha, x, hf, coeff):
    """Why this rounding cannot cut this gear (or None), naming the
    knob and the value that clears it."""
    largest = ((math.pi / 4.0 - hf * math.tan(alpha))
               / (1.0 / math.cos(alpha) - math.tan(alpha)))
    if coeff < 0 or coeff > largest + 1e-9:
        return (f'root_fillet_coeff must be between 0 and '
                f'{math.floor(largest * 100) / 100:.2f} (the tip of '
                f'the cutting rack is only that wide; got {coeff:g})')
    if coeff >= hf - x:
        return (f'root_fillet_coeff {coeff:g} is deeper than the '
                f'tooth root itself at profile shift {x:g}')
    straight = (hf - x) - coeff * (1.0 - math.sin(alpha))
    limit = z * math.sin(alpha) ** 2 / 2.0
    if straight > limit + 1e-6:
        need = ((hf - x) - limit) / (1.0 - math.sin(alpha))
        return (f'the cutting rack stays straight {straight:.2f} '
                f'modules below the pitch line, which UNDERCUTS '
                f'{z} teeth (limit {limit:.2f}) — raise '
                f'root_fillet_coeff to >= '
                f'{math.ceil(need * 100) / 100:.2f}, or raise '
                f'profile_shift')
    return None


def root_fillet(obj, samples=4, clearance=None):
    """The fillet as [(radius, angle from the tooth centre)], from
    the root circle up to the point where the involute takes over
    (the last entry — the FORM point of the flank)."""
    c = obj.get('c', 0.0) if clearance is None else clearance
    r_p, off = obj['r_p'], obj['rho'] + c
    u, v = _rack(obj)
    # the rounding touches the straight flank where its normal is
    # the flank's normal: w / -v = 1 / tan(alpha).
    w_join = -v / math.tan(obj['alpha'])
    out = []
    for i in range(samples + 1):
        w = w_join * i / samples
        theta = (w - u) / r_p
        n = math.hypot(w, v)
        lx = w + off * w / n
        ly = r_p + v + off * v / n
        px = lx * math.cos(theta) - ly * math.sin(theta)
        py = lx * math.sin(theta) + ly * math.cos(theta)
        out.append((math.hypot(px, py),
                    math.pi / obj['z'] - math.atan2(px, py)))
    return out


def form_radius(obj):
    """Radius at which the theoretical involute begins (no
    clearance): the base circle for the plain root, the end of the
    fillet for a generated one. A mating tip must not work below
    it."""
    if not obj.get('rho'):
        return obj['r_b']
    return root_fillet(obj, samples=1, clearance=0.0)[-1][0]
