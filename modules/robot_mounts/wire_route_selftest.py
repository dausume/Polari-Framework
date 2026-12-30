"""Selftest of robot_mounts.custom.wire_route (rm-wire-1), host only. The assembly is made up for the test: a box
60 mm square whose wire runs from a terminal round two corners to a second terminal. Its holders are names, not designs.
From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.wire_route_selftest
"""
import math
import sys

from robot_mounts.custom import wire_route as WR

ok = []


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


def bad(fn):
    try:
        fn()
    except ValueError as exc:
        return str(exc)
    return ''


WIRE = dict(kind='single core, covered', diameter_m=0.0012, least_bend_radius_m=0.005, stripped=True)
P = WR.point
UP = [0.0, 0.0, 1.0]
ROUTE = [P('t1', 'terminal', [0.0, 0.0, 0.0], holds_without_power='yes', outward=UP),
         P('c1', 'holder', [0.06, 0.0, 0.0], holder_ref='clip-a', holds_without_power='yes', bend_radius_m=0.006, outward=UP),
         P('b1', 'bend', [0.06, 0.03, 0.0], bend_radius_m=0.006, outward=UP),
         P('c2', 'holder', [0.03, 0.06, 0.0], holder_ref='clip-b', holds_without_power='yes', bend_radius_m=0.006, outward=UP),
         P('t2', 'terminal', [0.0, 0.06, 0.0], holds_without_power='yes', outward=UP)]
SPAN = (0.08, 'selftest: a made-up longest unheld span')
R = WR.check('test-box', WIRE, ROUTE, *SPAN)
L = 0.06 + 0.03 + math.hypot(0.03, 0.03) + 0.03
check('a route is points ON the assembly: two terminals, two holders named as parts of it and one bend. It is finished: both '
      'ends fixed, every holder keeps the wire with no power, each of the three bends (%s) is no tighter than the wire\'s 5 mm, '
      'and the three stretches between holding points (%s mm) are within the stated 80 mm. The wire is %.1f mm long and the '
      'parts that hold it are %s'
      % (', '.join('%.0f deg at %s' % (math.degrees(b['angle_rad']), b['at']) for b in R['bends']),
         ', '.join('%.1f' % (s['length_m'] * 1e3) for s in R['stretches']), R['length_m'] * 1e3, ', '.join(R['holders'])),
      R['ok'] is True and not R['why'] and not R['not_stated'] and abs(R['length_m'] - L) < 1e-12 and len(R['bends']) == 3
      and [(s['frm'], s['to']) for s in R['stretches']] == [('t1', 'c1'), ('c1', 'c2'), ('c2', 't2')]
      and abs(R['stretches'][1]['length_m'] - (0.03 + math.hypot(0.03, 0.03))) < 1e-12 and R['holders'] == ['clip-a', 'clip-b'], R)
swap = lambda i, p: ROUTE[:i] + [p] + ROUTE[i + 1:]
loose = WR.check('test-box', WIRE, swap(1, P('c1', 'holder', [0.06, 0.0, 0.0], holder_ref='magnet', holds_without_power='no', bend_radius_m=0.006)), *SPAN)
tight = WR.check('test-box', WIRE, swap(2, P('b1', 'bend', [0.06, 0.03, 0.0], bend_radius_m=0.002)), *SPAN)
hang = WR.check('test-box', WIRE, swap(1, P('c1', 'bend', [0.06, 0.0, 0.0], bend_radius_m=0.006)), *SPAN)
open_end = WR.check('test-box', WIRE, ROUTE[:-1], *SPAN)
check('NOT finished, each with its reason: a holder that keeps the wire only while something acts on it ("for good" is the '
      'requirement); a bend tighter than the wire allows; a stretch of %.0f mm with nothing holding it where 80 mm is the most; '
      'an end of the wire that is not at a terminal' % (hang['stretches'][0]['length_m'] * 1e3),
      loose['ok'] is False and 'for good' in loose['why'][0] and tight['ok'] is False and 'tighter' in tight['why'][0]
      and hang['ok'] is False and 'hangs' in hang['why'][0] and abs(hang['stretches'][0]['length_m'] - (0.09 + math.hypot(0.03, 0.03))) < 1e-12
      and open_end['ok'] is False and 'not fixed' in open_end['why'][0], (loose['why'], tight['why'], hang['why'], open_end['why']))
unk = WR.check('test-box', dict(WIRE, least_bend_radius_m=None), swap(2, P('b1', 'bend', [0.06, 0.03, 0.0])), None, '')
check('what is not stated is named and the route is then neither finished nor failed (ok is None): %s. Refused outright: a '
      'holder that names no part, a holding point that does not say whether it holds without power, two points at one place, '
      'a span with no source, no assembly' % '; '.join(unk['not_stated']),
      unk['ok'] is None and len(unk['not_stated']) == 3 and 'holder_ref' in bad(lambda: P('x', 'holder', [0, 0, 0], holds_without_power='yes'))
      and 'holds_without_power' in bad(lambda: P('x', 'terminal', [0, 0, 0]))
      and 'same place' in bad(lambda: WR.check('a', WIRE, [ROUTE[0], P('z', 'terminal', [0, 0, 0], holds_without_power='yes')], *SPAN))
      and 'source' in bad(lambda: WR.check('a', WIRE, ROUTE, 0.08, '')) and 'assembly' in bad(lambda: WR.check('', WIRE, ROUTE, *SPAN)), unk)
# a hairpin: two quarter turns of 6 mm radius (each no tighter than the wire's 5 mm) whose points stand gap apart; every
# place and radius here is a selftest choice
def hairpin(gap):
    return [P('t1', 'terminal', [0.0, 0.0, 0.0], holds_without_power='yes'),
            P('c1', 'holder', [0.04, 0.0, 0.0], holder_ref='clip-a', holds_without_power='yes'),
            P('b1', 'bend', [0.07, 0.0, 0.0], bend_radius_m=0.006),
            P('b2', 'bend', [0.07, gap, 0.0], bend_radius_m=0.006),
            P('c2', 'holder', [0.04, gap, 0.0], holder_ref='clip-b', holds_without_power='yes'),
            P('t2', 'terminal', [0.0, gap, 0.0], holds_without_power='yes')]


PIN_GAP, WIDE_GAP = 0.002, 0.015              # between the bends: 2 mm, and 15 mm (more than the 12 mm both arcs take): selftest choice
PIN = WR.check('test-box', WIRE, hairpin(PIN_GAP), *SPAN)
WIDE = WR.check('test-box', WIRE, hairpin(WIDE_GAP), *SPAN)
pin_b = [b for b in PIN['bends'] if b['at'] in ('b1', 'b2')]
tan_m = [b['radius_m'] * math.tan(b['angle_rad'] / 2.0) for b in pin_b]
run_m = lambda pts: math.dist(pts[2]['at_m'], pts[3]['at_m'])
check('two bends must fit in the run between them: a hairpin of two %s turns round %s mm, each passed on its own (%s), with '
      '%.0f mm between them is NOT finished ("%s"), because each arc takes r tan(angle/2) = %s mm of the straight on either side, '
      '%.0f mm in all; with %.0f mm between them the same two bends are finished'
      % (' and '.join('%.0f deg' % math.degrees(b['angle_rad']) for b in pin_b), ' and '.join('%.0f' % (b['radius_m'] * 1e3) for b in pin_b),
         ', '.join('%s ok %s' % (b['at'], b['ok']) for b in pin_b), run_m(hairpin(PIN_GAP)) * 1e3, '; '.join(PIN['why']),
         ' and '.join('%.0f' % (t * 1e3) for t in tan_m), sum(tan_m) * 1e3, run_m(hairpin(WIDE_GAP)) * 1e3),
      PIN['ok'] is False and len(PIN['why']) == 1 and "between 'b1' and 'b2'" in PIN['why'][0] and len(pin_b) == 2 and all(b['ok'] for b in pin_b)
      and sum(tan_m) > run_m(hairpin(PIN_GAP)) and sum(tan_m) < run_m(hairpin(WIDE_GAP)) and WIDE['ok'] is True and not WIDE['why'],
      (PIN['why'], PIN['bends'], WIDE['why']))
# the assembly stands turned a quarter turn about z, 0.4 m in front of the arm, 0.2 m up; the tool runs 10 mm off its top
ROT = [[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]]
tp = WR.tool_points(ROUTE, ROT, [0.4, 0.0, 0.2], 0.01)
check('the route in the arm\'s frame, the assembly standing at a stated pose and the tool a stated 10 mm off its surface: the '
      'first point is at (%.3f, %.3f, %.3f) and the second at (%.3f, %.3f, %.3f), the same 60 mm apart; a point with no '
      'outward direction, a standoff not stated and a rotation that is not one are refused' % tuple(tp[0] + tp[1]),
      all(abs(a - b) < 1e-12 for a, b in zip(tp[0], [0.4, 0.0, 0.21])) and all(abs(a - b) < 1e-12 for a, b in zip(tp[1], [0.4, 0.06, 0.21]))
      and 'outward' in bad(lambda: WR.tool_points([P('x', 'bend', [0, 0, 0])], ROT, [0, 0, 0], 0.01))
      and 'standoff' in bad(lambda: WR.tool_points(ROUTE, ROT, [0, 0, 0], None))
      and 'not a rotation' in bad(lambda: WR.tool_points(ROUTE, [[1, 0, 0], [0, 2, 0], [0, 0, 1]], [0, 0, 0], 0.01)), tp[:2])
poses = [[dict(a=0.0), dict(a=0.1)], [dict(a=0.1), dict(a=0.2), dict(a=0.3)], [dict(a=0.3), dict(a=0.4)]]
steps, missing = WR.lay_steps(R, poses, 0.03, dict(holder=0.5))
check('the lay as task steps: one path per stretch at the stated 30 mm/s (%.1f, %.1f, %.1f s) and a stop at each holder; how '
      'long seating the wire in a terminal takes is not stated, so it is named and the task\'s time is a lower bound'
      % tuple(s[2] for s in steps if s[0] == 'path'),
      [s[0] for s in steps] == ['path', 'wait', 'path', 'wait', 'path'] and abs(steps[0][2] - 2.0) < 1e-9 and steps[1] == ('wait', 0.5)
      and missing == ['how long seating the wire in a terminal takes'] and 'one list of poses' in bad(lambda: WR.lay_steps(R, poses[:2], 0.03, {})), (steps, missing))

ps, pm = WR.plan_steps(R, poses, 0.03, 'line', dict(holder=0.5, terminal=0.8), 'arm', after=['at the start'], feed_speed_m_s=0.05)
check('the lay as steps of the orchestrator\'s plan: %d steps for the three stretches (%s), each after the one before and the '
      'first after the step it is told to follow; with both seating times stated nothing is left out. An UNFINISHED route is '
      'not laid ("%s"), nor one of which something is not stated; an arm that would outrun the wire feed is refused; with no '
      'feed speed stated that is named'
      % (len(ps), '; '.join(p_['name'] for p_ in ps[:2]) + '; ...', bad(lambda: WR.plan_steps(hang, poses, 0.03, 'line', {}, 'arm'))[:80]),
      [p_['kind'] for p_ in ps] == ['path', 'wait', 'path', 'wait', 'path', 'wait'] and ps[0]['after'] == ['at the start']
      and ps[1]['after'] == [ps[0]['name']] and ps[2]['after'] == [ps[1]['name']] and ps[5]['goal'] == dict(seconds=0.8) and pm == []
      and ps[0]['goal']['profile'] == 'line' and abs(ps[0]['goal']['seconds'] - 2.0) < 1e-9
      and 'not finished' in bad(lambda: WR.plan_steps(hang, poses, 0.03, 'line', {}, 'arm'))
      and 'not stated' in bad(lambda: WR.plan_steps(unk, poses, 0.03, 'line', {}, 'arm'))
      and 'outrun' in bad(lambda: WR.plan_steps(R, poses, 0.03, 'smooth', {}, 'arm', feed_speed_m_s=0.04))
      and any('feed' in x for x in WR.plan_steps(R, poses, 0.03, 'line', {}, 'arm')[1]), (ps, pm))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
