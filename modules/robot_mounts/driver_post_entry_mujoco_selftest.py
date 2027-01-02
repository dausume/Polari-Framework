"""Selftest of robot_mounts.custom.driver_post_entry: the screwdriver comes down a little off and finds its two posts. NEEDS MUJOCO (skipped, and said so, without it). About a minute.
How soft the tool hangs and friction are stated, not known.  From modules/: PYTHONPATH=.:.. python3 -m robot_mounts.driver_post_entry_mujoco_selftest"""
import sys

try:
    import mujoco  # noqa: F401
except ImportError:
    print('SKIPPED: mujoco is not installed here; nothing was checked')
    sys.exit(0)
from robot_mounts.custom import driver_post_entry as E
from robot_mounts.custom import open_driver_dock as K

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def go(off, toward=90.0, turn=0.0, tilt=0.0, tilt_toward=90.0, soft=1.0, push=50.0, friction=0.2, twist=0.0):
    return E.enter(off, toward, turn, tilt, tilt_toward, 3.0, soft, (2.0 if soft == 1.0 else 10.0) * soft, 20.0 * soft, push, friction, 150.0, 22.0, twist_nm=twist)


paper = K.catches(E.POST['d'], E.POST['point_d'], E.BUSH['open_mm'])
a = {o: go(o) for o in (7.0, 8.0)}
check('THE POSTS CATCH as far as reckoned on paper, %.0f mm: 7 goes in, 8 stands on the point' % paper, paper == 7.0 and a[7.0]['went_in'] and not a[8.0]['went_in'] and a[8.0]['depth_mm'] < 2.0, a)
b = go(2.0, turn=4.0)
check('2 mm off and turned by 4 degrees: in', b['went_in'], b)
c = go(2.0, tilt=3.0)
check('2 mm off and leaning 3 degrees: in, but it takes the whole push (%.0f N)' % c['push_n'], c['went_in'] and c['push_n'] > 40.0, c)
d = go(2.0, 45.0, 2.0, 1.0, 45.0, push=1.0, twist=39.3)
check('ALL AT ONCE, 2 mm, 2 degrees turned, 1 leaning: in by its own weight, and pulls the lift with only %.0f N' % d['side_n'], d['went_in'] and d['side_n'] < 10.0, d)
check('THE SCREW\'S TORQUE STAYS IN THE POSTS: of 39 N m %.3f reach the lift' % (d['leak_nm'] or 9.0), d['leak_nm'] is not None and d['leak_nm'] < 0.1, d)
e = go(2.0, 45.0, 2.0, 1.0, 45.0, soft=20.0)
check('HUNG STIFF IT JAMS: the same errors at 20 N/mm stop it %.0f mm down, pulling the lift with %.0f N' % (e['depth_mm'], e['side_n']), not e['went_in'], e)
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
