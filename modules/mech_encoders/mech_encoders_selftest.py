"""
@module mech_encoders.mech_encoders_selftest

Arc mdg (mdg-3): position sensing rows, the counting relations, the magnet field and the vernier search, against the two
published YHorizon-JM actuators and against magpylib's field values.
Run: PYTHONPATH=.:modules:polariApiServer python3 modules/mech_encoders/mech_encoders_selftest.py
"""
import importlib
import json
import math
import sys

CHECKS = []


def check(name, ok, extra=''):
    CHECKS.append((name, bool(ok)))
    print(('PASS ' if ok else 'FAIL ') + name + ((' :: ' + str(extra)) if extra and not ok else ''), flush=True)


from mech_encoders.custom import encoder as E  # noqa: E402
from mech_encoders import mech_encoders_seed as S  # noqa: E402

near = lambda a, b, rel=1e-6: abs(a - b) <= rel * max(abs(b), 1e-12)  # noqa: E731

bad = []
for n, c, rows in S.MECH_ENCODERS_SEED_PAIRS:
    for r in rows:
        o = c(**{k: v for k, v in r.items() if not k.startswith('_')})
        bad += [(n, r['name'], k) for k in r if not k.startswith('_') and getattr(o, k) != r[k]]
check('every seed row constructs', not bad and {'MechanicalEncoderDefinition', 'MechanicalEncoderSpace',
                                               'AnalysisDefinition'} <= {n for n, _c, _r in S.MECH_ENCODERS_SEED_PAIRS}, bad)
man = json.load(open('modules/mech_encoders/polari-app.json'))
reg = json.load(open('modules/polari-modules.json'))['modules']
check('manifest and module register list it', set(man['classes']) == {c.__name__ for c in importlib.import_module(
    'mech_encoders.mech_encoders_basis').MECH_ENCODERS_CLASSES} and reg['mech_encoders']['path'] == 'modules/mech_encoders')
check('the analysis callables resolve', all(callable(getattr(importlib.import_module(a['callable_ref'].split(':')[0]),
                                                             a['callable_ref'].split(':')[1], None))
                                            for a in S.SEED_ANALYSES))
sp = S.SEED_ENCODER_SPACES[0]
check('every range and rule of the space states why', set(json.loads(sp['ranges_json'])) | set(json.loads(
    sp['rules_json'])) <= set(json.loads(sp['basis_json'])))
check('no sensor figure is held that the source does not state', not any(
    k in json.loads(e['sensing_json']) for e in S.SEED_ENCODERS
    for k in ('counts_per_turn', 'sensor_error_deg', 'delay_s', 'field_min_t', 'field_max_t', 'remanence_t')))

# range
s = E.span([30, 31], 8.0)
check('30 / 31 pair: 31 motor turns, 3.875 output turns through 8:1 (the JM1 README figure)', s['motor_turns'] == 31
      and s['output_turns'] == 3.875)
check('through 240/7: 0.904 output turns = the README\'s +/-0.452', near(E.span([30, 31], 240 / 7)['output_turns'],
                                                                         0.9042, 1e-4))
check('a pair with a common factor repeats sooner (30 / 32: 16 turns)', E.span([30, 32])['motor_turns'] == 16)


# turn count: brute force against the relation
def reads_right(za, zb, err_deg):
    """decode every turn with the worst-signed error on the difference; True when none is misread"""
    g = math.gcd(za, zb)
    n = zb // g
    for turn in range(n):
        for frac in (0.0, 0.31, 0.77):
            th = turn + frac
            a, b = th % 1.0, (th * za / zb) % 1.0
            for sgn in (1, -1):
                d = (b + sgn * err_deg / 360.0 - a * za / zb) % 1.0
                k = round(d * zb / g) % n                 # which multiple of g / zb
                got = next(t for t in range(n) if (t * za // g) % n == k)
                if got != turn:
                    return False
    return True


d = E.decode([30, 31])
check('30 / 31: the turn count survives 5.806 deg of error at the second gear', near(d['allowed_error_deg'], 180 / 31))
check('... and a brute-force decode agrees: right just under it, wrong just over', reads_right(30, 31, d[
    'allowed_error_deg'] * 0.98) and not reads_right(30, 31, d['allowed_error_deg'] * 1.02))
d2 = E.decode([20, 23])
check('... also for a pair three teeth apart', reads_right(20, 23, d2['allowed_error_deg'] * 0.98)
      and not reads_right(20, 23, d2['allowed_error_deg'] * 1.02))
dm = E.decode([30, 31], sensor_error_deg=1.0, pair_backlash_deg=0.5)
check('margin = allowed / (sensor error x (1 + za/zb) + backlash)', near(dm['margin'], (180 / 31) / (1 + 30 / 31 + 0.5)))
check('without both errors the margin is unknown, not assumed', d['margin'] is None)

# resolution and timing
r = E.resolution(16384, 8.0)
check('14 bits on the motor shaft through 8:1: 0.00275 deg at the output', near(r['output_step_deg'], 360 / 16384 / 8)
      and near(r['bits'], 14))
check('no counts stated: resolution unknown', E.resolution(None, 8.0)['output_step_deg'] is None)
t = E.timing(100.0, 1e-4, 20000.0, 7)
check('100 rad/s, 0.1 ms old, 7 pole pairs: 0.573 deg, 4.01 deg electrical', near(t['lag_deg'], math.degrees(0.01))
      and near(t['electrical_lag_deg'], 7 * math.degrees(0.01)))

# magnet field against magpylib 5.1.1 (BSD-2-Clause), Cylinder polarization (1 T, 0, 0), 5 x 2 mm: getB at the point
MAGPYLIB = [((0.0, 0.0, 2.0), (-0.09920765081081805, 0.0, 0.0)),
            ((0.3, 0.0, 2.0), (-0.09860135328402067, 0.0, 0.016209408772441508)),
            ((0.2, 0.4, 2.5), (-0.07402097255683157, 0.00045378320054035096, 0.008681554154128301)),
            ((1.0, -0.5, 1.6), (-0.11762301210527135, -0.0014761482287257849, 0.06554056611980237))]
worst = max(abs(u - v) for p, ref in MAGPYLIB for u, v in zip(E.disc_field(1.0, 5.0, 2.0, p), ref))
check('disc magnet field equals magpylib at four points on and off the axis (1e-11 T per T)', worst < 1e-11, worst)
far = E.disc_field(1.0, 5.0, 2.0, (0.0, 0.0, 200.0))[0]
check('far away it is the dipole field -Br R^2 t / (4 z^3)', near(far, -1.0 * 2.5 ** 2 * 2.0 / (4 * 200.0 ** 3), 1e-3))
check('a sensor on the axis reads no wander', E.runout_error_deg(5.0, 2.0, 1.0, 0.0) < 1e-9)
w1, w2 = E.runout_error_deg(5.0, 2.0, 1.0, 0.15), E.runout_error_deg(5.0, 2.0, 1.0, 0.3)
check('off the axis the read angle wanders, about as the offset squared', 0 < w1 < w2 and 3.0 < w2 / w1 < 5.0, (w1, w2))
f = E.field(dict(magnet_d_mm=5.0, magnet_t_mm=2.0, air_gap_mm=1.0, remanence_t=1.2, sensor_offset_mm=0.3), 0.005)
check('field in tesla needs the remanence; stray field turns the reading by asin(Bs / B)', near(
    f['field_t'], 1.2 * 0.09920765081081805) and near(f['stray_error_deg'], math.degrees(math.asin(0.005 / f['field_t']))))
check('no gap stated: field unknown', E.field(dict(magnet_d_mm=5.0, magnet_t_mm=2.0))['field_per_remanence'] is None)

# the analyses
a = E.encoder_check(None, 'enc-yh-jm1', ratio='8', absolute_output_turns='1')
check('JM1 against one absolute output turn: met, and the answer has every field', a['ok'] and a['status'] == 'ok'
      and all(k in a for k in E.FIELDS) and a['span']['output_turns'] == 3.875)
a2 = E.encoder_check(None, 'enc-yh-jm2', ratio=str(240 / 7), absolute_output_turns='1')
check('JM2 against one absolute output turn: not met (0.904)', a2['status'] == 'not-met')
a3 = E.encoder_check(None, 'enc-yh-jm1', ratio='8', absolute_output_turns='1', output_resolution_deg='0.01')
check('asked for a resolution the source gives no counts for: unknown, not a guess', a3['status'] == 'unknown'
      and [i for i in a3['items'] if i['item'].startswith('resolution')][0]['status'] == 'unknown')
a4 = E.encoder_check(None, 'enc-yh-jm1', ratio='8', absolute_output_turns='1', output_resolution_deg='0.01',
                     counts_per_turn='16384', air_gap_mm='1.0')
check('with counts given it is met; with a gap given the JM1 magnet\'s field per remanence appears', a4['status'] == 'ok'
      and near(a4['field']['field_per_remanence'], 0.09920765081081805))
check('an unknown row and a non-number are refused', not E.encoder_check(None, 'enc-none')['ok']
      and not E.encoder_check(None, 'enc-yh-jm1', ratio='eight')['ok'])

z = E.encoder_size(None, ratio=str(240 / 7), absolute_output_turns='1')
check('sizing JM2 for one absolute turn: every pair kept with a status', z['ok'] and z['n'] == sum(z['counts'].values())
      and z['n'] == 49 * 6)
first = z['rows'][0]
check('the first pair gives the range with the widest turn-count step (35 teeth beside)', first['status'] == 'unknown'
      and first['motor_turns'] >= 240 / 7 and first['vernier_teeth'][1] == 35, first)
check('the published 30 / 31 pair is listed as too short for it', [r for r in E.size(None, 240 / 7, 1.0)['rows']
                                                                  if r['vernier_teeth'] == [30, 31]][0]['status'] == 'not-met')
z2 = E.encoder_size(None, ratio='8', absolute_output_turns='1', sensor_error_deg='1.0', pair_backlash_deg='0.5',
                    output_resolution_deg='0.01', counts_per_turn='4096', limit='5')
check('with the errors given the pairs are ok or not-met, never unknown; the list is cut to the limit', z2['ok']
      and 'unknown' not in z2['counts'] and z2['listed'] == 5 and z2['rows'][0]['status'] == 'ok'
      and z2['rows'][0]['margin'] >= 2.0)
check('counts needed for the resolution: 4500 -> 13 bits; 4096 given is not enough', z2['counts_per_turn']['bits_needed']
      == 13 and z2['counts_per_turn']['status'] == 'not-met')
check('a missing ratio and an unknown space are refused', not E.encoder_size(None)['ok']
      and not E.encoder_size(None, ratio='8', absolute_output_turns='1', space='mes-none')['ok'])

n_ok = sum(1 for _, ok in CHECKS if ok)
print('%d/%d checks passed' % (n_ok, len(CHECKS)))
sys.exit(0 if n_ok == len(CHECKS) else 1)
