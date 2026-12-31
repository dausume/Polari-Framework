"""
@module controlspace.custom.control_regions

Controllers per REGION of an arm's workspace, swapped as the arm moves (cs-17).

Why: the inertia a joint turns can change many times over with the pose of the joints after it (the first joint of
OpenArm v2: 0.020 to 0.470 kg m^2 over its sample set, cs-16). One controller for the whole range must have the gains
of the largest inertia and a period short enough for the smallest (control_arm_scene.derivative_ratio), which was
1 ms there while the other joints run at 5 and 10 ms. Cutting the range into regions gives each region gains for ITS
largest inertia at a period that suits ITS smallest, so the joint can run at a longer period, and the swap between
regions is the hand-over through the core that cs-15 made steady.

  regions(...)   the fewest regions that cover an inertia range at a stated period, each with its gains by formula;
                 neighbours overlap by a stated share so the arm does not swap back and forth at a border
  Scheduler      which region a value is in, keeping the current one while the value is inside its overlap
  on an ArmScene (ArmScene.schedule): each step the scheduled joint's value is worked out from the pose the arm is
                 COMMANDED to (the orchestrator knows it; the board does not), and when it leaves the current region
                 the next region's controller is selected from the board's kept library ('select'), through the core

The core must hold over the WHOLE range, since it is what runs during every swap: it is the one whole-range
controller, at the short period. The scheduled value is whatever the caller gives (here the joint's own inertia from
the model); a region is a range of that value, not of space.
"""
from controlspace.custom import control_arm_scene as AS


def regions(value_min, value_max, damping, omega, period_s, overlap):
    """The fewest regions covering inertia value_min..value_max (kg m^2) at control period period_s, for poles at
    -omega. overlap: the share by which each region's controller must also hold beyond its two borders (0.2 = it is
    made for 1.2 x its upper border and checked on its lower border / 1.2); the caller states it, 0.0 for none.
    The count is the fewest that can cover the range; the borders are then set in equal ratio, so no region is a
    sliver. Each region: gains for its largest covered inertia (control_arm_scene.gains), and the derivative ratio on its
    smallest covered inertia, which is at most 1. -> [dict(name, lo, hi, cover_lo, cover_hi, gains, ratio)] from the
    smallest inertia up. Refused when the period is too long for any region to have width."""
    if not 0 < value_min <= value_max or overlap is None or overlap < 0 or not period_s > 0 or not omega > 0 or damping is None or damping < 0:
        raise ValueError('regions: 0 < value_min <= value_max, a damping (0.0 for none), positive omega and period, an overlap (0.0 for none)')
    grow = 1.0 + overlap

    def reach(lo):
        """The upper border of the widest region that starts at lo."""
        return (lo / grow / period_s + damping) / (3.0 * omega) / grow

    n, lo = 0, value_min                      # how many regions, taking each as wide as it can be
    while True:
        n += 1
        hi = reach(lo)
        if hi >= value_max:
            break
        if hi <= lo * (1.0 + 1e-9):
            raise ValueError('regions: a period of %g s is too long for poles at -%g rad/s on an inertia of %g: no region has width '
                             '(shorten the period, lower omega or the overlap)' % (period_s, omega, lo))
        lo = hi
    step = (value_max / value_min) ** (1.0 / n)     # then that many regions of equal ratio, so none is a sliver
    out = []
    for k in range(n):
        lo, hi = value_min * step ** k, (value_max if k == n - 1 else value_min * step ** (k + 1))
        g = AS.gains(hi * grow, damping, omega)
        out.append(dict(name='r%d' % (k + 1), lo=lo, hi=hi, cover_lo=lo / grow, cover_hi=hi * grow, gains=g,
                        ratio=AS.derivative_ratio(g['kd'], lo / grow, period_s) if g['kd'] > 0 else 0.0))
    if max(r['ratio'] for r in out) > 1.0 + 1e-9:
        raise ValueError('regions: equal regions do not hold the derivative ratio (largest %.3f)' % max(r['ratio'] for r in out))
    return out


class Scheduler:
    def __init__(self, region_list, designs, value_of):
        """region_list: regions(...) (or any list of dict(name, lo, hi, cover_lo, cover_hi), ascending and touching).
        designs: {region name: the loop design to run there}. value_of(pose) -> the scheduled value at a pose."""
        if not region_list:
            raise ValueError('Scheduler: at least one region')
        for a, b in zip(region_list, region_list[1:]):
            if abs(a['hi'] - b['lo']) > 1e-12 * max(1.0, abs(a['hi'])):
                raise ValueError("Scheduler: regions '%s' and '%s' do not touch" % (a['name'], b['name']))
        if sorted(designs) != sorted(r['name'] for r in region_list):
            raise ValueError('Scheduler: one design for every region, and no other')
        self.regions, self.designs, self.value_of = list(region_list), designs, value_of
        self.by = {r['name']: r for r in region_list}

    def home(self, value):
        """The region a value lies in by the borders alone; below the first or above the last is refused (None)."""
        if value is None or value != value:                  # not a number lies in no region (every comparison with it is False)
            return None
        if value < self.regions[0]['lo'] * (1 - 1e-9) or value > self.regions[-1]['hi'] * (1 + 1e-9):
            return None
        return next((r['name'] for r in self.regions if value <= r['hi']), self.regions[-1]['name'])

    def pick(self, value, current):
        """The region to run at this value: the current one while the value is inside what its controller covers
        (its borders widened by the overlap), else the one the value lies in. None = outside every region."""
        if current is not None:
            c = self.by[current]
            if value is not None and c['cover_lo'] <= value <= c['cover_hi']:
                return current
        return self.home(value)
