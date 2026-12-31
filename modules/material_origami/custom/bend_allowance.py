"""
@module material_origami.custom.bend_allowance

How long the flat blank must be so that a bent sheet comes out at its stated outer sizes. Plain bends in metal; not for a V-groove fold in plywood, whose outer face does not stretch.

  allowance(t, r, turn_deg, k)            length of the neutral line in one bend: turn * (r + k t)
  flat_length(legs, t, r, k)              blank for legs given by their OUTER sizes, a 90 degree bend between each two
  k_from_test(flat, legs, t, r)           the k a test bend shows: measure the blank before, the outer legs after
  spread(bends, t, k_low, k_high)         how far the blank length is uncertain while k is only known to lie between two values, mm

k (the K factor) says where in the thickness the length stays the same: 0 at the inner face, 0.5 in the middle. It hangs on material, radius and tool; none is held here, so the caller STATES it with its
source, or finds it by a test bend. r is the inside radius that comes OUT, springback included. Pure; mm, degrees. (Gap found by econ, 2026-12-30.)
"""
import math


def _ok(t, r, k):
    if not (t > 0 and r >= 0 and 0 <= k <= 0.5):
        raise ValueError('bend_allowance: thickness above 0, radius 0 or more, k from 0 to 0.5')


def allowance(t, r, turn_deg, k):
    _ok(t, r, k)
    if not 0 < turn_deg <= 180:
        raise ValueError('bend_allowance: turn above 0, up to 180 degrees')
    return math.radians(turn_deg) * (r + k * t)


def flat_length(legs, t, r, k):
    _ok(t, r, k)
    back = r + t                                              # what one 90 degree bend takes from each outer leg
    inner = [leg - back * ((i > 0) + (i < len(legs) - 1)) for i, leg in enumerate(legs)]
    if not legs or min(inner) < 0:
        raise ValueError('bend_allowance: a leg is shorter than its bends')
    return sum(inner) + (len(legs) - 1) * allowance(t, r, 90.0, k)


def k_from_test(flat, legs, t, r):
    if len(legs) < 2:
        raise ValueError('bend_allowance: a test bend has two legs or more')
    k = ((flat - flat_length(legs, t, r, 0.0)) / (len(legs) - 1) / math.radians(90.0)) / t
    if not 0 <= k <= 0.5:
        raise ValueError('bend_allowance: the test gives k = %.2f, outside 0 to 0.5: measure again, legs, radius and angle' % k)
    return k


def spread(bends, t, k_low, k_high):
    return bends * (allowance(t, 0.0, 90.0, k_high) - allowance(t, 0.0, 90.0, k_low))
