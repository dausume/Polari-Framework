"""Selftest of ao_lasers: arm-alignment lasers against fixed photo-sensors; the twin's ray cast as what is expected,
the sensor's state as the validation; what a set of checks can and cannot catch; the arm-shift fault in simReal.
Host only. Every number is a selftest choice worked by hand, not a fact of any sensor.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_lasers_selftest
"""
import math
import sys

from assembly_orchestrator.custom import ao_cameras as CAM
from assembly_orchestrator.custom import ao_composite as CO
from assembly_orchestrator.custom import ao_lasers as LZ
from assembly_orchestrator.custom import ao_simreal as S

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
        return ''
    except ValueError as exc:
        return str(exc)


# a sensor in a corner, facing -x toward the work; a laser mount 500 mm in front of it
SN = LZ.sensor('corner-a', [500, 0, 300], [-1, 0, 0], 1.0, 10.0, 'selftest')
at = lambda y=0.0, z=300.0, axis=(1, 0, 0): CAM.view([0, y, z], axis, 'selftest')
c0 = LZ.cast(at(), SN)
c1 = LZ.cast(at(y=0.6), SN)
c2 = LZ.cast(at(y=1.4), SN)
tilt = lambda deg: (math.cos(math.radians(deg)), math.sin(math.radians(deg)), 0.0)
c3 = LZ.cast(at(axis=tilt(0.1)), SN)                    # 500 mm x tan(0.1 deg) = 0.873 mm: inside 1 mm
c4 = LZ.cast(at(axis=tilt(0.2)), SN)                    # 1.745 mm: outside
check('a ray cast, by hand: straight at the sensor from 500 mm it lands on the centre (miss %.3f mm, lit); 0.6 mm to the '
      'side still inside the 1 mm aperture; 1.4 mm outside (dark); tilted 0.1 deg it lands 500 x tan 0.1 = %.3f mm off '
      '(lit), 0.2 deg %.3f mm off (dark). A beam going away from the sensor, one arriving beyond its acceptance angle, '
      'and one blocked by a body are dark, each with its reason'
      % (c0['miss_mm'], c3['miss_mm'], c4['miss_mm']),
      c0['lit'] and abs(c0['miss_mm']) < 1e-9 and abs(c0['range_mm'] - 500) < 1e-9 and c1['lit'] and abs(c1['miss_mm'] - 0.6) < 1e-9
      and not c2['lit'] and '1.400 mm from the aperture' in c2['why']
      and c3['lit'] and abs(c3['miss_mm'] - 500 * math.tan(math.radians(0.1))) < 1e-6 and not c4['lit']
      and 'does not travel toward' in LZ.cast(at(axis=(-1, 0, 0)), SN)['why']
      and 'off the sensor\'s normal' in LZ.cast(LZ.aim([0, 200, 300], SN), SN)['why']
      and 'blocked by obstacle 0' in LZ.cast(at(), SN, [dict(center_mm=[250, 0, 300], r_mm=20)])['why'], (c0, c3, c4))

pair = lambda real, sim: LZ.laser('wrist-laser', 'arm-1', real, sim, 'selftest')
chk = LZ.check('pose-a', pair(at(), at()), SN)
res = LZ.resolution(chk)
good = LZ.validate(chk, LZ.sense(chk), 1.0)
off = LZ.check('pose-a', pair(at(y=1.4), at()), SN)      # the real arm is 1.4 mm off; the twin does not know
miss = LZ.validate(off, LZ.sense(off), 2.0)
small = LZ.check('pose-a', pair(at(y=0.6), at()), SN)    # 0.6 mm off: inside what the check can tell
under = LZ.validate(small, LZ.sense(small), 3.0)
blocked = LZ.validate(chk, LZ.sense(chk, [dict(center_mm=[250, 0, 300], r_mm=20)]), 4.0)
check('expected against actual: the twin casts the ray from where it holds the laser, the sensor says what is. Agreeing, '
      'they prove the arm aligned only within what the check can tell, and say so (%s). The real arm 1.4 mm off: the twin '
      'expects light, the sensor is dark, an alignment_mismatch event naming the arm. 0.6 mm off passes unseen: that is '
      'this check\'s resolution (%.1f mm, %.4f deg), not a fault of the monitor. A body the twin does not hold in the '
      'beam gives the same event' % (good['proves'], res['lateral_mm'], res['tilt_deg']),
      good['agree'] is True and good['event'] is None and 'within 1.000 mm sideways' in good['proves']
      and abs(res['tilt_deg'] - math.degrees(math.atan2(1.0, 500.0))) < 1e-9 and len(res['blind']) == 2
      and miss['agree'] is False and miss['event']['kind'] == 'alignment_mismatch' and miss['event']['subject'] == 'arm-1'
      and miss['expected_lit'] is True and miss['lit'] is False and under['agree'] is True and under['event'] is None
      and blocked['agree'] is False and 'alignment_mismatch' in CO.EVENT_KINDS
      and LZ.validate(chk, None, 0.0)['agree'] is None and LZ.validate(LZ.check('x', pair(at(), None), SN), True, 0.0)['agree'] is None,
      (good, miss, under))

# ---- what a set of checks catches of ONE rigid error of the arm's base
BASE = [0.0, 0.0, 0.0]
S2 = LZ.sensor('corner-b', [0, 500, 300], [0, -1, 0], 1.0, 10.0, 'selftest')
S3 = LZ.sensor('top', [0, 0, 800], [0, 0, -1], 1.0, 10.0, 'selftest')
mk = lambda name, pos, snr: LZ.check(name, pair(LZ.aim(pos, snr), LZ.aim(pos, snr)), snr)
one = LZ.observability([chk], BASE)
two = LZ.observability([chk, mk('pose-b', [0, 0, 300], S2)], BASE)
three = LZ.observability([chk, mk('pose-b', [0, 0, 300], S2), mk('pose-c', [0, 0, 300], S3)], BASE)
along = next((v for v in one['unobserved'] if abs(abs(v[0]) - 1.0) < 1e-6), None)
far = LZ.observability([chk, mk('pose-d', [200, 0, 300], S2)], BASE)
check('designing the apparatus: each beam gives two readings of the six directions of a base error. One beam along x '
      'catches %d and is blind to the other 4, a shift along the beam among them; a second beam to another corner makes '
      'it %d; a third, to a sensor above, catches all 6 and leaves nothing unobserved. A check whose beam does not reach '
      'its sensor in the twin (here it arrives outside the acceptance angle) is left out and named, so it is not '
      'counted on' % (one['rank'], two['rank']),
      one['rank'] == 2 and len(one['unobserved']) == 4 and along is not None and two['rank'] == 4 and len(two['unobserved']) == 2
      and three['rank'] == 6 and three['caught_all'] and three['unobserved'] == []
      and far['rank'] == 2 and 'off the sensor\'s normal' in far['unusable']['pose-d'], (one, two, three, far))

# ---- simReal: the arm's base is not where the twin holds it
TH = dict(position_m=0.002, camera_position_mm=2.0, camera_angle_deg=1.0, load_ratio=0.2, arm_position_mm=0.5, arm_angle_deg=0.05)
CHECKS = [chk, mk('pose-b', [0, 0, 300], S2)]


def run(f, checks=CHECKS, th=TH):
    real, twin = S.pair(S.world(checks=checks))
    S.inject(real, f)
    rep = S.perfect_monitor(real, twin, th, 1.0)
    return S.score([f], rep, real, twin, th), rep


side, rep_side = run(S.fault('shift_arm', 'arm-1', 0.5, by_mm=[0, 2.0, 0]))
blind, _r = run(S.fault('shift_arm', 'arm-1', 0.5, by_mm=[2.0, 0, 0]), checks=[chk])
tiny, _r = run(S.fault('shift_arm', 'arm-1', 0.5, by_mm=[0, 0.3, 0]))
none, _r = run(S.fault('shift_arm', 'arm-2', 0.5, by_mm=[0, 2.0, 0]))
unj, _r = run(S.fault('shift_arm', 'arm-1', 0.5, by_mm=[0, 2.0, 0]), th=dict(TH, arm_position_mm=None))
check('in simReal the fault `shift_arm` moves the real arm (and its laser) and leaves the twin alone. A 2 mm shift across '
      'a beam is caught as alignment_mismatch. The same 2 mm ALONG the only beam is a coverage gap (%r), which is the '
      'evidence for another sensor, not a miss. 0.3 mm is below the stated arm threshold and correctly silent. An arm '
      'with no laser is not judged at all, and with no arm threshold stated the difference is listed as unjudged'
      % blind['coverage_gaps'][0]['why'],
      len(side['caught']) == 1 and rep_side[0]['kind'] == 'alignment_mismatch' and rep_side[0]['subject'] == 'arm-1'
      and side['missed'] == [] and len(blind['coverage_gaps']) == 1 and 'beams are blind' in blind['coverage_gaps'][0]['why']
      and blind['missed'] == [] and tiny['below_threshold'] == [dict(fault='shift_arm', subject='arm-1')]
      and none['below_threshold'] == [dict(fault='shift_arm', subject='arm-2')] and unj['unjudged']
      and S.EXPECTED['alignment_mismatch'] == 'stop', (side, blind, tiny))
m = LZ.moved(at(), turn_deg=(0, 0, 90), about_mm=(0, 0, 0), shift_mm=(1, 0, 0))
check('nothing is assumed: an aperture radius and an acceptance angle are stated; a laser names its arm; a rigid error '
      'turns and shifts a view as it should (a quarter turn about z sends the x axis to y)',
      'aperture_radius_mm is not stated' in bad(lambda: LZ.sensor('s', [0, 0, 0], [1, 0, 0], None, 10.0))
      and 'below 90' in bad(lambda: LZ.sensor('s', [0, 0, 0], [1, 0, 0], 1.0, 90.0))
      and 'names the arm' in bad(lambda: LZ.laser('l', '', None, None))
      and abs(m['axis'][1] - 1.0) < 1e-12 and abs(m['position_mm'][0] - 1.0) < 1e-9 and abs(m['position_mm'][2] - 300) < 1e-9, m)


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
