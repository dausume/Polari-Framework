"""screw_rail: slot, gate and coasting by hand sums; with mujoco, screws let through one at a time on slippery and rough bars"""
import sys

from robot_mounts.custom import offset_head as H
from robot_mounts.custom import screw_rail as R

ok = []


def check(what, good, got=''):
    ok.append(bool(good))
    print('%s %s%s' % ('PASS' if good else 'FAIL', what, '' if good else ' -> %s' % (got,)))


s = {z: R.slot(z) for z in ('M6', 'M4')}
check('the heads rest on both bars, the shanks pass', all(x['holds'] and x['wide_mm'] > H.SCREWS[z]['d'] for z, x in s.items()), s)
check('a slot as wide as the head holds nothing', not R.slot('M6', dict(slot_play_mm=3.6))['holds'])
g = {z: R.gate(z) for z in s}
check('between two shanks there is room for the gate\'s pin', all(x['room_mm'] > 0.5 for x in g.values()), g)
check('THE CUP COMES DOWN BESIDE THE QUEUE with %.1f and %.1f free; in a queue without gate it would hit the neighbour' % (g['M6']['cup_free_mm'], g['M4']['cup_free_mm']), all(x['cup_free_mm'] > 2.0 for x in g.values()) and H.SCREWS['M6']['dk'][1] / 2.0 < H.cup('M6', 20.0)['flare_r'])
c = {(z, m): R.coast(z, m) for z in s for m in (0.1, 0.2, 0.3)}
check('friction 0.1 to 0.3: a screw let go slides on over the level end to the stop', all(x['slides'] and x['level_mm'] > 1.3 * x['must_mm'] for x in c.values()), c)
check('at 0.6 it would stay where it is', not R.coast('M6', 0.6)['slides'])
try:
    import mujoco  # noqa: F401
except ImportError:
    print('SKIPPED the runs: no mujoco here')
else:
    for z, long in (('M6', 40.0), ('M4', 16.0)):
        o = [x for m in (0.1, 0.2, 0.3) for x in R.run(z, long, 6, 5, m)]
        far = max(x['off_mm'] for x in o)
        catch = H.cup(z, long)['flare_r'] - H.SCREWS[z]['dk'][1] / 2.0
        check('%s x %g: %d of %d stand at the stop, upright, at most %.2f from where the cup aims; it catches %.2f, so the arm has %.2f' % (z, long, sum(x['arrived'] for x in o), len(o), far, catch, catch - far), len(o) == 15 and all(x['arrived'] and x['still'] and x['lean_deg'] < 1.0 for x in o) and catch - far > 0.3, o)
        check('   alone there, in %.1f s at most; the next waits %.1f away' % (max(x['seconds'] for x in o), min(x['next_mm'] for x in o)), all(x['next_mm'] > H.cup(z, long)['flare_r'] + H.SCREWS[z]['dk'][1] / 2.0 for x in o))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
