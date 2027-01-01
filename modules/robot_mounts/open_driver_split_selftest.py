"""Selftest of open_driver_split: four motors in two boxes, and choosing between the variants. Pure, seconds. From modules/:  PYTHONPATH=.:.. python3 -m robot_mounts.open_driver_split_selftest"""
import sys

from robot_mounts.custom import open_driver as O
from robot_mounts.custom import open_driver_hand as H
from robot_mounts.custom import open_driver_split as S

ok = []


def check(name, cond, info=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else '  -> %s' % (info,)))


#: guesses of this test: weights of what is not designed
CASE, GRIP, SIDE = dict(d_out=58.0, d_in=50.0, flange_mm=5.0), dict(kg=0.34, down_mm=50.0), (0.25, 150.0)
SMALL = [('clutch', 0.08, 7.0), ('spindle, bearings, bit holder', 0.10, 34.0), ('slides', 0.06, -30.0)]
ROBOT = 0.5                                                          # six solenoids, frames, coupling
a = {k: S.layout(k, CASE, SMALL, GRIP, SIDE) for k in ('two', 'four', 'beside', 'behind')}
f = {k: S.feel(v) for k, v in a.items()}
for k, v in f.items():
    print('     %-7s %.1f kg, %.0f long, %.0f wide, wrist %.1f N m, swing %.3f, roll %.3f kg m2' % (k, v['kg'], v['long_mm'], v['wide_mm'], v['down_nm'], v['swing'], v['roll']))
t = H.tool(4, a['four']['axis'], O.gears(O.STAGES_M8, O.MOTORS['block 4'], 2.0)['kg'], CASE, dict(wall_mm=1.0), [(n, k, a['four']['axis']['gears_end'] + z) for n, k, z in SMALL] + [('sensor', 0.02, -154.0), ('side handle', 0.25, 74.5), ('dog ring', H.dog_ring_kg(58.0), 71.5)], GRIP, None)
check('four in line weighs and balances as open_driver_hand has it', abs(t['kg'] - f['four']['kg']) < 0.01 and abs(t['balance_z'] - f['four']['grip_z']) < 1.0, (t['kg'], t['balance_z'], f['four']))
check('BOXES BESIDE THE GEARS: less than half as long as four in line, and %.0f %% easier to swing' % (100 * (1 - f['beside']['swing'] / f['four']['swing'])), f['beside']['long_mm'] < 0.5 * f['four']['long_mm'] and f['beside']['swing'] < 0.7 * f['four']['swing'])
check('   but heavier, and a screw may be no nearer to a wall than %.0f mm (in line %.0f)' % (f['beside']['half_mm'], f['four']['half_mm']), f['beside']['kg'] > f['four']['kg'] and f['beside']['half_mm'] > 2.5 * f['four']['half_mm'])
check('boxes behind: in between in width, no gain in swinging worth the weight', f['four']['half_mm'] < f['behind']['half_mm'] < f['beside']['half_mm'] and f['behind']['swing'] > 0.85 * f['four']['swing'])
r = S.hand_room(a['beside'])
check('a hand goes round the grip between the boxes: %.0f mm; the fork passes with %.1f mm each side' % (r['hand_mm'], r['fork_mm']), r['hand_mm'] > 90 and r['fork_mm'] > 5)
check('the case clears the boxes at the dog ring by only %.1f mm: the fork must pass behind it' % r['ring_mm'], 1.0 < r['ring_mm'] < 3.0)
for k in S.SPUR:
    s = S.spur(k, O.MOTORS['block 2']['most_nm'])
    check('%s: 3 to 1, centres %.1f, teeth %.0f MPa, rim %.1f m/s, the boxes do not touch each other' % (k, s['centre_mm'], s['mpa'], s['rim_m_s']), abs(s['ratio'] - 3) < 1e-9 and s['mpa'] < 60 and 2 * s['centre_mm'] > H.CAP['d_mm'])
two, fast = O.gears(O.STAGES_M8, O.MOTORS['block 2'], 2.0)['gears'], S.fast('beside')['gears']
check('every switched stage sees no more than with two motors, so it is the same part', all(q['hold_nm'] <= p['hold_nm'] + 1e-9 and q['rpm'] == 2 * p['rpm'] for p, q in zip(two, fast)))
V = S.variants(CASE, SMALL, GRIP, SIDE, ROBOT)
for n, v in V.items():
    print('     %-26s hand %.1f kg, robot %.1f kg, %.0f long, %.0f to the side, %s, wood %s' % (n, v['kg'], v['robot_kg'], v['long_mm'], v['half_mm'], v['seconds'], v['wood']))
check('the M5 tool is the lightest and cannot do M8', min(V, key=lambda n: V[n]['kg']) == 'two motors, to M5' and V['two motors, to M5']['seconds']['M8'] is None and all(v['seconds']['M8'] for n, v in V.items() if n != 'two motors, to M5'))
check('CHOOSING: M5 takes the small tool, M8 the two-motor one', S.choose(V, 'M5')[0][0] == 'two motors, to M5' and S.choose(V, 'M8')[0][0] == 'two motors, to M8')
p = {w: S.pause_s(V['four, boxes beside, to M8']['seconds']['M8'], w) for w in (S.LOSS_W[0.0], S.LOSS_W[0.5], O.ENDLESS[4]['loss_w'])}
check('HEAT: M8 x 30 from the boxes every %.0f s with air all round, %.0f half covered, %.0f if they cooled like inner motors in line' % tuple(p.values()), list(p.values()) == sorted(p.values()) and p[3.8] < 100)
c, no = S.choose(V, 'M8', long_mm=150.0)
check('little room behind the bit: only the boxes beside', c == ['four, boxes beside, to M8'], (c, no))
c, no = S.choose(V, 10, robot_kg=3.5, half_mm=50.0, motors=2)
check('10 mm wood screws, a robot for 3.5 kg, a wall at 50 mm, two motors: the two-motor tool, and why not the others', c == ['two motors, to M8'] and len(no['four, boxes beside, to M8']) == 3, (c, no))
check('a robot for 3.0 kg just misses it: %.2f kg' % V['two motors, to M8']['robot_kg'], S.choose(V, 10, robot_kg=3.0, motors=2)[0] == [])
c, no = S.choose(V, 'M8', carrier='arm')
check('a robot arm gets two motors at most', c == ['two motors, to M8'] and len(S.choose(V, 'M8', carrier='gantry')[0]) == 4, (c, no))
c, no = S.choose(V, 'M5', robot_kg=0.5)
check('A ROBOT THAT CARRIES 0.5 kg takes none of them: said, with the weight', c == [] and all(any('kg' in w for w in x) for x in no.values()), (c, no))
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
