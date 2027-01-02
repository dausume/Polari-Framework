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
check('one motor is 29 long as the simulation has it; four with rings between and caps 148, two 82', abs(b['one_mm'] - 29.0) < 1e-9 and abs(b['long_mm'] - 148.0) < 1e-9 and abs(B.block(G, 2)['long_mm'] - 82.0) < 1e-9, (b['one_mm'], b['long_mm'], b['across_mm']))
_r = b['rod_circle_mm'] / 2
_gap = _r * math.sin(math.radians(30)) - (G['ro'] * math.sin(math.radians(15)) + 4.02) - 1.5
check('the tie rods clear the turning rotor, the rings and the coils', _r - 1.5 - (G['ro'] + 1.2) > 1.0 and b['inside_mm'] / 2 - _r - 1.5 > 0.4 and _gap > 1.5, (_r, b['inside_mm'], _gap))
check('the distance ring leaves both air gaps: rotor + 2 teeth + 2 gaps', abs(P['distance ring']['long'] - (5.6 + 14.0 + 1.0)) < 1e-9)
line = P['shaft']['collar'][1] + 3 * P['hub']['long'] + P['last hub']['long']
check('collar, three hubs and the last one fill the shaft from bearing to bearing', abs(line - (b['long_mm'] - 20.0)) < 1e-9, line)
check('every rotor comes out in the middle of its motor', all(abs(a + 2.8 - m) < 1e-9 for a, m in zip(P['hub']['at'] + P['last hub']['at'], b['rotors_mid_mm'])))
check('a hub\'s flange lies in the rotor\'s plane, its sleeve passes the discs', P['hub']['od'] < P['stator disc']['bore'] < P['hub']['flange'] < 2 * G['ri'])
c = B.checks(b, G, 3.0, 5400.0, 0.20)
bb = 4e-7 * math.pi * 66 * 3.0 / 0.5e-3
check('pull on one side by hand: B = mu0 N I / g, two teeth, B^2 A / 2 mu0', abs(c['pull_one_side_n'] - 2 * bb ** 2 * b['tooth_mm2'] * 1e-6 / (8e-7 * math.pi)) < 1e-6, c)
check('the shaft whirls at three times the speed it runs', c['whirl_margin'] > 3, c['whirl_rpm'])
check('thicker shafts whirl later, a rotor nearer the middle pulls less', B.checks(b, G, 3.0, 5400.0, 0.2, k=dict(B.KNOBS, shaft_mm=6.0))['whirl_rpm'] < c['whirl_rpm'] and B.checks(b, G, 3.0, 5400.0, 0.2, off_mm=0.05)['pull_all_n'] < c['pull_all_n'])
check('the spring behind the back bearing pushes harder than four rotors 0.1 off the middle pull', c['spring_n'] > c['pull_all_n'] > 0, c)
check('six M3 on 64 hold the gear case by clamping alone, and their threads in the cap hold more than the screws', c['face_holds_nm'] > 2 * 16.0 and c['thread_margin'] > 1.5, (c['face_holds_nm'], c['thread_margin']))
_c1, _c2, _c4 = (B.cooling(B.block(G, n), G, 6.72) for n in (1, 2, 4))
check('one motor alone in the block\'s sums may lose what the simulation allows it: 6.7 W', abs(_c1[0]['loss_w'] - 6.72) < 0.1 and _c1[0]['area_share'] == 1.0, _c1)
check('in a block less: two motors about three quarters each, the inner ones of four about half', all(0.74 < m['torque_share'] < 0.80 for m in _c2) and 0.48 < _c4[1]['torque_share'] < 0.55 and _c4[0]['torque_share'] == _c4[3]['torque_share'] == _c2[0]['torque_share'], (_c2, _c4))
check('the spider\'s rim holds the segments by itself at 5400 a minute, glue not counted: under a third of what 6061-T6 yields at (240 MPa)', 30 < c['rim_mpa'] < 80, c['rim_mpa'])
_w = B.winding(G, 2)
check('two motors: 24 coils of 66 turns in six layers; they fit between the teeth with room left for insulation', _w['coils'] == 24 and _w['layers'] == 6 and 0.5 < _w['left_for_insulation_mm'] < 1.0 and _w['high_mm'] < 6.5 and 100 < _w['wire_m'] < 110, _w)
_pitch = 24.0 * math.sin(math.pi / 16)
check('the hub\'s sixteen countersinks stay apart, and sink into its flange', _pitch - B.KNOBS['screw_head_mm'][0] > 0.5 and B.KNOBS['screw_head_mm'][1] < B.KNOBS['flange_thick_mm'] - 1.0, _pitch)
_gv, _dv = B.variant('gripper', G, 1), B.variant('driver', G, 2)
check('the gripper\'s motor is a variant of its own: one motor, 49 long, a shaft end of 3 and not 5', _gv['shaft_end_mm'] == 3.0 and _dv['shaft_end_mm'] == 5.0 and abs(_gv['long_mm'] - 49.0) < 1e-9 and '3 mm end' in next(p['made'] for p in _gv['parts'] if p['part'] == 'shaft'), _gv['long_mm'])
check('the screwdriver\'s shaft end is 13.8 long: clutch 2.3 to 9.1 before the cap, first sun 9.6 to 13.6, clear of the carrier at 14.1', abs(next(p for p in _dv['parts'] if p['part'] == 'shaft')['at'][0] + 13.8) < 1e-9 and abs(next(p for p in _gv['parts'] if p['part'] == 'shaft')['at'][0] + 7.0) < 1e-9)
check('the flat on that end turns the clutch\'s first disc: 3 across, pressed under 80 MPa at three times what the clutch lets through; the gripper\'s end has none', abs(_dv['end_flat']['chord_mm'] - 3.0) < 1e-9 and _dv['end_flat']['mpa_per_nm'] * 3 * 0.173 < 80 and 'end_flat' not in _gv, _dv['end_flat'])
_h, _t = B.KNOBS['sensor_hole'], lambda r, a: abs(r * math.sin(math.radians(a - B.KNOBS['sensor_hole'][2])))
check('the sensor\'s hole in the front cap keeps 4 mm of metal to every thread and to the bearing, and lies at the wire slots', min([_t(32.0, 60 * i) for i in range(6) if math.cos(math.radians(60 * i - _h[2])) > 0] + [_t(_dv['rod_circle_mm'] / 2, 30 + 60 * i) for i in range(6) if math.cos(math.radians(30 + 60 * i - _h[2])) > 0]) - _h[0] / 2 - 1.5 > 4.0
      and _dv['across_mm'] / 2 - _h[1] - B.KNOBS['bearing_mm'][1] / 2 > 4.0 and _h[2] == B.KNOBS['wire_slot'][2] and _h[0] < B.KNOBS['cap_mm'] / 2)
check('two motors are the same parts, fewer of them', {p['part'] for p in B.block(G, 2)['parts']} == {p['part'] for p in b['parts']})
print('\n%d/%d checks passed' % (sum(OK), len(OK)))
sys.exit(0 if all(OK) else 1)
