"""Selftest of shelving.custom.brakes.  From modules/: PYTHONPATH=.:.. python3 -m shelving.brakes_selftest"""
import copy
import json
import math
import sys

from shelving.custom import brakes as B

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


# at the motor shaft of the joint1 unit of plan A as a hoist: 23.9 kg m2 at its output, 282 to 1, 100 kg on a drum of 20 mm (econ, simulated). Friction and edge ASSUMED for the test; 1.29 rad/s, the fastest the motor map holds
R = 282.0
JOB = dict(inertia_kgm2=23.94 / R ** 2, speed_rad_s=1.29 * R, hang_nm=100 * 9.80665 * 0.020 / R, least_stop_s=5.0, hold_nm=1.25 * 100 * 9.80665 * 0.020 / R)
KINDS = dict(spring=dict(torque_nm=0.3, mu_low=0.10, mu_basis='assumed', gap_mm=0.3, wear_mm=0.2, across_mm=100.0, deep_mm=20.0, shaft_mm=8.0, supply_v=24.0, plate_mm=117.0, mu_high=0.3, ratio=R),
             pads=dict(disc_mm=80.0, thick_mm=2.0, metal='steel', r_mm=30.0, pad_mm2=200.0, mu_low=0.15, mu_high=0.45, mu_basis='assumed', lever_mm=30.0, pull_n=10.0, sprung=True, pad_mpa_most=2.0, warm_k_most=100.0),
             eddy=dict(metal='aluminium-5052', thick_mm=1.2, magnet_mm2=3000.0, gap_t=0.2, r_mm=30.0, edge=0.3, edge_basis='assumed', disc_mm=90.0, warm_k_most=60.0),
             regen=dict(map=B.SRX6, motors=2, map_basis=B.SRX6_BASIS, store_f=0.1, store_v=[24.0, 48.0]))
o = lambda job=None, **k: dict(job=dict(JOB, **(job or {})), kinds={n: dict(copy.deepcopy(KINDS[n]), **v) for n, v in (k or {n: {} for n in KINDS}).items()})
a = B.compare(o())
for n, r in a['kinds'].items():
    print('  %-6s %s; holds with the power off: %s; heat %s J, won back %.0f J; needs %s' % (n, 'fits' if r['ok'] else '; '.join(r['why']), 'yes' if r['holds_off'] else 'NO', '-' if r['heat_j'] is None else '%.0f' % r['heat_j'], r['back_j'], r['needs']))
check('FOUR KINDS FOR ONE SHAFT, all work; only the springs and the sprung pads can be a fence of a hoist', all(r['ok'] for r in a['kinds'].values()) and a['hold_with_power_off'] == ['spring', 'pads'] and a['spare_them'] == ['eddy', 'regen'], a['kinds'])
p = a['kinds']['pads']
check('THE PATENT\'S OWN FIGURES: 500 lb on 4 inch give 9000 lb of clamp; 10 N on 30 mm give %.0f N' % p['clamp_n'], abs(500 * 4.4482216 * 101.6 / B.LEAD_MM - 9000 * 4.4482216) < 1e-6 and abs(p['clamp_n'] - 300.0 / B.LEAD_MM) < 1e-9)


def run(torque, job, t_end, dt=1e-5):
    """the same stop step by step: speed, and what the brake turned into heat"""
    w, e, t = job['speed_rad_s'], 0.0, 0.0
    while w > 0 and t < t_end:
        m = torque(w)
        e += m * w * dt
        w += (job['hang_nm'] - m) / job['inertia_kgm2'] * dt
        t += dt
    return t, e, w


t, e, _ = run(lambda w: p['torque_low_nm'], JOB, 10.0)
check('THE PADS\' STOP, step by step: %.2f s and %.0f J, the turning parts\' energy and the load\'s sinking together' % (t, e), abs(t - p['stop_s']) < 1e-3 and abs(e - p['heat_j']) < 0.2, (p['stop_s'], p['heat_j']))
q = a['kinds']['eddy']
still = B.compare(o(job=dict(hang_nm=0.0), eddy={}))['kinds']['eddy']
_, _, w = run(lambda w: still['nm_per_rad_s'] * w, dict(JOB, hang_nm=0.0), still['to_a_tenth_s'])
_, _, w2 = run(lambda w: q['nm_per_rad_s'] * w, JOB, 40 * JOB['inertia_kgm2'] / q['nm_per_rad_s'])
check('MAGNETS SLOW IT AND NEVER STOP IT: a tenth of its speed after %.1f s; with 100 kg hung it sinks on at %.1f rad/s, %.1f mm/s at the rope' % (still['to_a_tenth_s'], w2, w2 / R * 20), abs(w - 0.1 * JOB['speed_rad_s']) < 0.05 and abs(w2 - q['creeps_rad_s']) < 0.01 and not q['stops'] and not q['holds_off'], (w, w2, q))
g = a['kinds']['regen']
w, got, turned, dt = JOB['speed_rad_s'], 0.0, 0.0, 1e-5
while w > g['least_rad_s']:
    m, p_ = (2 * v for v in B.at_speed(B.SRX6, w))
    got, turned = got + p_ * dt, turned + w * dt
    w -= (m - JOB['hang_nm']) / JOB['inertia_kgm2'] * dt
gone = JOB['inertia_kgm2'] * (JOB['speed_rad_s'] ** 2 - g['least_rad_s'] ** 2) / 2 + JOB['hang_nm'] * turned
check('ENERGY IS NOT LOST ON THE WAY: the turning parts and the sinking load give %.1f J, %.1f come back and %.1f turn to heat; the store goes from 24 to %.1f V' % (gone, g['back_j'], g['heat_j'], g['store_v']),
      abs(g['back_j'] + g['heat_j'] - gone) < 0.02 and abs(got - g['back_j']) < 0.02 and abs(0.1 * (g['store_v'] ** 2 - 24 ** 2) / 2 - g['back_j']) < 1e-9, (gone, got))
e_ = B.even(B.SRX6)
check('BELOW %.0f rad/s (%.0f rpm) IT TAKES ENERGY to brake; above, up to 66 %% come back' % (e_, e_ * 30 / math.pi), abs(e_ - 800 * math.pi / 30) < 1e-6 and abs(39 / (0.16 * B.SRX6[-1][0]) - 0.665) < 1e-3 and abs(B.at_speed(B.SRX6, 1500 * math.pi / 30)[1] - 14.5) < 1e-9)
low = {v: B.lowering(100.0, 500.0, v, 20.0, R, 0.93, B.SRX6, 2) for v in (3.0, 10.0, 25.0)}
print('  100 kg let down 500 mm, %.0f J: ' % low[3.0]['work_j'] + '; '.join('at %.0f mm/s %+.0f J' % (v, q['back_j']) for v, q in low.items()))
check('SLOWLY LET DOWN IT COSTS, fast it gives back', low[3.0]['back_j'] < 0 < low[10.0]['back_j'] < low[25.0]['back_j'] < low[25.0]['work_j'] and refused(lambda: B.lowering(100.0, 500.0, 40.0, 20.0, R, 0.93, B.SRX6)))
check('WITHOUT POWER IT IS NOTHING: never a fence, and said', not g['holds_off'] and 'POWER' in g['needs'])
check('a small store cannot take it, and that is said; a slow shaft wins nothing back', 'resistor' in B.compare(o(regen=dict(store_f=0.001)))['kinds']['regen']['why'][0] and 'takes energy' in B.compare(o(job=dict(speed_rad_s=60.0), regen={}))['kinds']['regen']['why'][0])
loose = B.compare(o(pads=dict(sprung=False)))
check('PADS WITHOUT SPRINGS are no fence: a cut cable lets go', loose['kinds']['pads']['ok'] and not loose['kinds']['pads']['holds_off'] and not loose['fits'])
check('too weak, too hot, too hard on the pads, too fast: each by its reason', all(any(x in w_ for w_ in B.compare(o(**k))['kinds'][n]['why']) for n, k, x in (('pads', dict(pads=dict(pull_n=0.5)), 'worst day'), ('pads', dict(pads=dict(warm_k_most=0.3)), 'warms'),
      ('pads', dict(pads=dict(pad_mm2=10.0)), 'bear'), ('eddy', dict(eddy=dict(thick_mm=10.0)), 'too fast'), ('eddy', dict(eddy=dict(gap_t=0.02)), 'does not slow'))))
from shelving.custom import heavy_lift as H  # noqa: E402
DRUM = dict(disc_mm=140.0, thick_mm=4.0, metal='steel', r_mm=55.0, pad_mm2=1000.0, mu_low=0.15, mu_high=0.45, mu_basis='assumed', lever_mm=80.0, pull_n=120.0, sprung=True, pad_mpa_most=2.0, warm_k_most=100.0)
d = B.on_drum(1000.0, 20.0, DRUM, 23.9, 2.0, 74.0)
print('  pads on the drum: springs of %.0f N on a lever of %.0f mm, clamp %.0f N, disc of %.0f mm: hold %.0f N of rope on the worst day; biting early the teeth would bear %.0f N m of 74' % (DRUM['pull_n'], DRUM['lever_mm'], d['pads']['clamp_n'], DRUM['disc_mm'], d['fence']['rope_n'] if d['fence'] else 0, d['teeth_early_nm']))
unit = dict(name='A', pull_n=1000.0, falls_most=4, **H.FM_55_501, rope_breaks_n=5000.0, block_kg=1.0, hook_mm=[50.0, 500.0], hand_kg=1.0, fences=[dict(what='spring brake on the motor', side='motor', rope_n=0.3 * R / 0.020), d['fence']])
most = max((kg for kg in range(1, 1001) if H._hoist(unit, float(kg))[0]), default=0)
check('A HOIST WITH BOTH FENCES: the springs on the motor and these pads on the drum: accepted, up to %d kg over four falls; without the pads refused' % most, d['ok'] and most == 250 and not H._hoist(dict(unit, fences=unit['fences'][:1]), 50.0)[0], (d, most))
hard = B.on_drum(1000.0, 20.0, dict(DRUM, pull_n=160.0), 23.9, 2.0, 74.0)
check('IF THE PADS BITE BEFORE THE MOTOR STANDS the teeth must stop the rotors: %.0f N m of 74 here, but %.0f with springs of 160 N: those must come later than the motor\'s brake, and it says so' % (d['teeth_early_nm'], hard['teeth_early_nm']),
      not d['late'] and hard['late'] and abs(d['teeth_early_nm'] - (2 * 0.45 * d['pads']['clamp_n'] * 0.055 - 20.0)) < 1e-9)
check('unsprung or weak, they are no fence', B.on_drum(1000.0, 20.0, dict(DRUM, sprung=False), 23.9, 2.0, 74.0)['fence'] is None and B.on_drum(1000.0, 20.0, dict(DRUM, pull_n=50.0), 23.9, 2.0, 74.0)['fence'] is None)
check('what is not stated is asked for: a basis, a metal we do not hold, a steel disc under magnets', refused(lambda: B.compare(o(pads=dict(mu_basis='')))) and refused(lambda: B.compare(o(pads=dict(metal='gold')))) and refused(lambda: B.compare(o(eddy=dict(metal='steel')))) and refused(lambda: B.compare({})))
j = B.brakes_compare(order_json=json.dumps(o()))
check('by name, as JSON', j['ok'] and j['fits'] and json.dumps(j) and not B.brakes_compare(order_json='{}')['ok'])
print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
