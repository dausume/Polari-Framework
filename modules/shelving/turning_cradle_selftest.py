"""Selftest of shelving.custom.turning_cradle.  From modules/: PYTHONPATH=.:.. python3 -m shelving.turning_cradle_selftest"""
import json
import math
import sys

from shelving.custom import turning_cradle as T

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


def refused(fn):
    try:
        fn()
    except ValueError:
        return True
    return False


# a Voron 0.2, econ 2026-12-31: turns from the maker's manual V0.2r1, weights and middles from his CAD, wires not counted
STAGES = [dict(name='before the mid panel', kg=3.33, middle_mm=[19.0, 34.0], stops_deg=[0, 90]), dict(name='before power supply and boards', kg=3.47, middle_mm=[21.0, 32.0], stops_deg=[90, 180]),
          dict(name='before side panels', kg=4.51, middle_mm=[12.0, -5.0], stops_deg=[180, 0])]
o = lambda **c: dict(dict(stages=STAGES, axis_mm=None, swing_mm=235.0, across_mm=230.0, gap_mm=16.0, over_mm=15.0, drag_over=1.3, drag_part=0.3, lever_mm=123.0, arm_push_n=40.0, jam_n=115.0, jam_mm=230.0, pin_mm=6.0, pin_r_mm=60.0, trunnion_mm=40.0,
                          board_mm=120.0, screws_mm=[[91.5, 50.0], [91.5, -50.0], [-123.5, 50.0], [-123.5, -50.0]], slip_n=150.0, sunk_axis_mm=100.0, slip_basis='ASSUMED for an M3 T-nut in a 1515 slot; try it', factor=1.5), **c)
e = T.at(STAGES, 15.0, 15.0)
check('ECON\'S AXIS, 15 back and 15 up, by hand: %s N m, as told 0.63, 0.61, 0.89' % ', '.join('%.2f' % v for v in e['each'].values()), all(abs(a - b) < 0.006 for a, b in zip(e['each'].values(), (0.63, 0.61, 0.89))))
a = T.axis(STAGES)
near = min(T.at(STAGES, a['back_mm'] + i, a['up_mm'] + j)['nm'] for i in range(-30, 31, 2) for j in range(-30, 31, 2))
check('THE BEST AXIS lies %.0f back and %.0f up: %.2f N m at the most instead of %.2f; no place on a grid round it is better' % (a['back_mm'], a['up_mm'], a['nm'], e['nm']), a['nm'] < e['nm'] and near >= a['nm'] - 1e-6)
c = T.build(o())
print('  drag %.2f N m, an arm pushes %.0f N at %.0f mm; axis %.0f over the table; uprights %.0f mm thick; room it asks %.0f x %.0f x %.0f; stops %s' % (c['drag_nm'], c['push_n'], 123, c['axis_over_table_mm'], c['board']['thick_mm'], *c['room_mm'], c['stops_deg']))
check('IT HOLDS AND AN ARM TURNS IT', c['ok'], c['why'])
low = c['drag_nm'] * 0.7
check('LET GO ANYWHERE IT STAYS: on its weakest day the drag is %.2f N m, the machine pulls %.2f at the most' % (low, a['nm']), low >= 1.3 * a['nm'] - 1e-9)
fr = [math.hypot(91.5, 50.0), math.hypot(123.5, 50.0)]
check('THE SCREWS LIE ON THE FRAME\'S UPRIGHTS, 91 and 123 from the axis, not on a small circle round it; the farthest bears %.0f N by hand' % c['screw_n'], abs(c['screw_n'] - (1.5 * 115 * 230 * fr[1] / (2 * (2 * fr[0] ** 2 + 2 * fr[1] ** 2)) + 1.5 * 4.51 * T.G / 8)) < 1e-9)
check('the pin by hand: %.0f MPa' % c['pin_mpa'], abs(c['pin_mpa'] - 1.5 * 115 * 230 / 60 / (math.pi * 9)) < 1e-9)
check('stops at 0, 90 and 180', c['stops_deg'] == [0.0, 90.0, 180.0])
bad = [('push', dict(lever_mm=40.0)), ('pin', dict(pin_mm=1.5)), ('slips', dict(slip_n=20.0)), ('beyond', dict(lever_mm=300.0)), ('uprights', dict(jam_n=9000.0))]
check('each fault by its name: ' + ', '.join(n for n, _ in bad), all(any(n in w for w in T.build(o(**k))['why']) for n, k in bad), [(n, T.build(o(**k))['why']) for n, k in bad])
check('a drag that only just holds is refused, so is what is not stated', refused(lambda: T.build(o(drag_over=1.0))) and refused(lambda: T.build({})) and refused(lambda: T.build(o(slip_basis=''))))
j = T.cradle_build(order_json=json.dumps(o()))
check('by name, as JSON', j['ok'] and json.dumps(j) and not T.cradle_build(order_json='{}')['ok'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
