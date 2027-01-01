"""Selftest of motors.custom.gang_block: a block of small motors on one shaft, laid out. From the framework's top: PYTHONPATH=.:modules:polariApiServer python3 modules/motors/gang_block_selftest.py"""
import math
import sys

from motors.custom import gang_block as B

OK = []


def check(name, cond, info=''):
    OK.append(bool(cond))
    print('  [%s] %s%s' % ('PASS' if cond else 'FAIL', name, '' if cond else ' :: %s' % (info,)))


# srx6-srm-axial-torque-s1 at scale 0.7, AWG 24, as campaign_srm derives it
G = dict(ri=15.75, ro=29.75, ht=7.0, tb=4.2, gap=0.5, tr=5.6, ns=6, nr=4, tooth_arc=30.0, segment_arc=32.0, steel_share=0.95, turns=66, awg=24, coil_kg=0.0101, cw=3.63, ch=6.5)
v4, v2, v3 = (B.vernier(16, 12, 30.0, n) for n in (4, 2, 3))
check('two hole circles, 16 and 12: every 7.5 degrees four holes meet, so four alike rotors stand a quarter stroke apart', v4['ok'] and v4['step_deg'] == 7.5 and v4['screws'] == 4 and v4['turns'] == [0.0, 7.5, 15.0, 22.5], v4)
for t in v4['turns']:
    met = sum(any(abs(((i * 22.5 - t - j * 30.0) + 180) % 360 - 180) < 1e-9 for j in range(12)) for i in range(16))
    check('turned by %g: counted hole by hole, %d meet' % (t, met), met == 4)
check('two motors fit the same holes, three do not (10 degrees), and it says so', v2['ok'] and not v3['ok'], v3)
b = B.block(G, 4)
P = {p['part'].split(' 8 x')[0]: p for p in b['parts']}
check('one motor is 29 long as the simulation has it; four with rings between and caps 148, 76 across', abs(b['one_mm'] - 29.0) < 1e-9 and abs(b['long_mm'] - 148.0) < 1e-9 and abs(b['across_mm'] - 75.96) < 1e-9, (b['one_mm'], b['long_mm'], b['across_mm']))
check('the distance ring leaves both air gaps: rotor + 2 teeth + 2 gaps', abs(P['distance ring']['long'] - (5.6 + 14.0 + 1.0)) < 1e-9)
line = P['front sleeve']['long'] + 3 * P['hub']['long'] + P['last hub']['long']
check('sleeve, three hubs and the last one fill the shaft from bearing to bearing', abs(line - (b['long_mm'] - 20.0)) < 1e-9, line)
check('every rotor comes out in the middle of its motor', all(abs(a + 2.8 - m) < 1e-9 for a, m in zip(P['hub']['at'] + P['last hub']['at'], b['rotors_mid_mm'])))
check('a hub\'s flange lies in the rotor\'s plane, its sleeve passes the discs', P['hub']['od'] < P['stator disc']['bore'] < P['hub']['flange'] < 2 * G['ri'])
c = B.checks(b, G, 3.0, 5400.0, 0.20)
bb = 4e-7 * math.pi * 66 * 3.0 / 0.5e-3
check('pull on one side by hand: B = mu0 N I / g, two teeth, B^2 A / 2 mu0', abs(c['pull_one_side_n'] - 2 * bb ** 2 * b['tooth_mm2'] * 1e-6 / (8e-7 * math.pi)) < 1e-6, c)
check('the shaft whirls at three times the speed it runs', c['whirl_margin'] > 3, c['whirl_rpm'])
check('thicker shafts whirl later, a rotor nearer the middle pulls less', B.checks(b, G, 3.0, 5400.0, 0.2, k=dict(B.KNOBS, shaft_mm=6.0))['whirl_rpm'] < c['whirl_rpm'] and B.checks(b, G, 3.0, 5400.0, 0.2, off_mm=0.05)['pull_all_n'] < c['pull_all_n'])
check('two motors are the same parts, fewer of them', {p['part'] for p in B.block(G, 2)['parts']} == {p['part'] for p in b['parts']})
print('\n%d/%d checks passed' % (sum(OK), len(OK)))
sys.exit(0 if all(OK) else 1)
