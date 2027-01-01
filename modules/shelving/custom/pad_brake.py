"""
@module shelving.custom.pad_brake

THE DISC BRAKE WITH PADS as a thing to make: a disc on the rope drum, a caliper milled as one U that slides on two pins, a pad on each side, and a head that a spring-pulled lever turns to squeeze them; the second fence of a
hoist (brakes.on_drum). After US 5529150 (expired 2015), with one change for our tools:

  head 'balls'   as in the patent: three balls between two rings of ramps. A ball bears on a point, so the ramps must be hard: ball_mpa() tells how hard. We hold no way to harden steel
  head 'screw'   a fast screw instead, bought: Tr8x8, four starts, 8 mm a turn, and its brass nut. The load lies on its flanks, nothing need be hard; it does not lock by itself, so the brake opens again when the spring is drawn

  size(order)   -> dict(ok, why, ...) with lever pull, travel, stresses, parts
      order dict(clamp_n, disc_mm, disc_thick_mm, r_mm (middle of the pads), pad_mm [along the disc, radial, thick], air_mm (each side, open), wear_mm (each side, before new pads), lever_mm, swing_deg, arm_mm (thickness of the
      U's two arms), bridge_mm (radial, of its back), wide_mm (along the disc), mu_screw, mu_basis, metal, factor)
mm, N, N m, MPa. Pure. Nothing made.
"""
import math

from shelving.custom import arm_brackets as AB
from shelving.custom import microfactory_hoist as MH

BALL_LIMIT = 4200.0                                                 # MPa, where hardened ball races begin to dent (ISO 76's static limit)
LEAD, CORE, MEAN, DEPTH, NUT_TURNS = 8.0, 5.5, 7.0, 1.0, 5.0        # Tr8x8 (mech_screw's rows: pitch 2, four starts); a nut 10 long
SLOT_CUTTER = 8.0


def ball_mpa(clamp_n, balls, ball_mm, slope_deg):
    """Hertz: the pressure under a steel ball on flat steel; in a groove it is less, so this is the safe side"""
    f = clamp_n / balls / math.cos(math.radians(slope_deg))
    e = 210000.0 / (2.0 * (1.0 - 0.3 ** 2))
    return (6.0 * f * e ** 2 / (math.pi ** 3 * (ball_mm / 2.0) ** 2)) ** (1.0 / 3.0)


def size(o):
    need = {'clamp_n', 'disc_mm', 'disc_thick_mm', 'r_mm', 'pad_mm', 'air_mm', 'wear_mm', 'lever_mm', 'swing_deg', 'arm_mm', 'bridge_mm', 'wide_mm', 'mu_screw', 'mu_basis', 'metal', 'factor'}
    if set(o) != need or not o['mu_basis'] or min(v for k, v in o.items() if k not in ('pad_mm', 'mu_basis', 'metal')) <= 0 or o['factor'] < 1:
        raise ValueError('pad_brake: an order states %s, each above 0, and where the friction is from' % ', '.join(sorted(need)))
    y, rho, e = AB._metal(o['metal'])
    s = MH.screw(8.0, 2.0, 4, mu_kinetic=o['mu_screw'], mu_static=o['mu_screw'], mu_basis=o['mu_basis'])
    turn_nm = o['clamp_n'] * LEAD / (2.0 * math.pi * s['efficiency']) * 1e-3
    pull = turn_nm * 1e3 / o['lever_mm']
    f = o['factor'] * o['clamp_n']
    along, radial, thick = o['pad_mm']
    gap = o['disc_thick_mm'] + 2.0 * (thick + o['air_mm'])               # the U's slot
    outer = o['disc_mm'] / 2.0 + 2.0                                     # its bridge begins here
    reach = outer - o['r_mm']                                           # from the clamp to the bridge's inner face
    arm = f * reach / (o['wide_mm'] * o['arm_mm'] ** 2 / 6.0)
    bridge = f * (reach + o['bridge_mm'] / 2.0) / (o['wide_mm'] * o['bridge_mm'] ** 2 / 6.0) + f / (o['wide_mm'] * o['bridge_mm'])
    # both arms bend away and the bridge turns with them: travel lost
    i_a, i_b = o['wide_mm'] * o['arm_mm'] ** 3 / 12.0, o['wide_mm'] * o['bridge_mm'] ** 3 / 12.0
    spread = 2.0 * o['clamp_n'] * reach ** 3 / (3.0 * e * i_a) + o['clamp_n'] * (reach + o['bridge_mm'] / 2.0) ** 2 * (gap + o['arm_mm']) / (e * i_b)
    travel = math.radians(o['swing_deg']) * LEAD / (2.0 * math.pi)
    asked = 2.0 * (o['air_mm'] + o['wear_mm']) + spread
    core = f / (math.pi / 4.0 * CORE ** 2)
    nut = f / (math.pi * MEAN * DEPTH * NUT_TURNS)
    limit = AB.USE * y
    why = [w for w, bad in (('the arms bear %.0f MPa, %.0f allowed' % (arm, limit), arm > limit), ('the bridge bears %.0f MPa, %.0f allowed' % (bridge, limit), bridge > limit),
                            ('the lever moves the pads %.2f mm, %.2f asked with worn pads' % (travel, asked), travel < asked), ('the screw locks by itself: the brake would not open again', s['self_locking']),
                            ('the pads reach over the edge of the disc', o['r_mm'] + radial / 2.0 > o['disc_mm'] / 2.0), ('the pads are wider than the caliper', along > o['wide_mm'] - 4.0),
                            ('the slot, %.1f wide, is narrower than the cutter' % gap, gap < SLOT_CUTTER)) if bad]
    inner = o['r_mm'] - radial / 2.0 - 2.0
    block = (o['wide_mm'], outer + o['bridge_mm'] - inner, gap + 2.0 * o['arm_mm'])
    kg = (block[0] * block[1] * block[2] - o['wide_mm'] * gap * (outer - inner)) * rho * 1e-9
    return dict(ok=not why, why=why, turn_nm=turn_nm, lever_pull_n=pull, screw_efficiency=s['efficiency'], slot_mm=gap, arm_mpa=arm, bridge_mpa=bridge, screw_mpa=core, nut_mpa=nut, spread_mm=spread, travel_mm=travel, travel_asked_mm=asked,
                open_j=turn_nm * math.radians(o['swing_deg']), block_mm=block, caliper_kg=kg, inner_mm=inner, outer_mm=outer, pad_mpa=o['clamp_n'] / (along * radial),
                not_checked=['the pads: which lining, how it is fixed to its backing', 'the spring, and what draws the lever open against it', 'the slide pins\' play: the disc must find its middle', 'the disc on the drum', 'wear of the brass nut',
                             'the screw locks if its friction rises above 0.35: keep it greased'])
