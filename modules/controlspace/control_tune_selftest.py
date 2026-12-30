"""Selftest of tuning (cs-8): numbers of a design searched against a control-plant, every candidate kept, the best applied as
a new revision. Host only (numpy, scipy). From modules/:  PYTHONPATH=.:.. python3 -m controlspace.control_tune_selftest

The last part tunes the YH-JM1 drive unit's cascade and so builds on the rows of control_drive_unit_selftest, which it runs
first and requires to pass.
"""
import contextlib
import io
import json
import math
import sys
from types import SimpleNamespace

with contextlib.redirect_stdout(io.StringIO()):
    from controlspace import control_drive_unit_selftest as J
from controlspace.custom import control_analyses as A
from controlspace.custom import control_tune as TU
from polariNoCode.analysis_calls import is_read_only

ok = []
M, run = J.M, J.run


def check(label, cond, extra=''):
    ok.append(bool(cond))
    print('%s %s%s' % ('PASS' if cond else 'FAIL', label, '' if cond else '  -> %s' % (extra,)))


check('the drive unit selftest this builds on passes (%d checks)' % len(J.ok), all(J.ok))

# ---- a 1 kg mass with no damping under a PD loop: closed loop s2 + kd s + kp, so with kp = 400 the damping ratio
# is kd / 40 and the overshoot of a step is exp(-pi z / sqrt(1 - z2)) (the textbook second-order result).
M.objectTables['ControlPlant']['unit-mass'] = SimpleNamespace(
    name='unit-mass', kind='mass_damper', params_json=json.dumps(dict(mass=1.0, damping=0.0)), input_unit='N', output_unit='m',
    source='selftest: a 1 kg mass with no damping, chosen so the textbook second-order results apply')


def pd(name, **k):
    J.design(name, 0.001, [('sp', 'setpoint', dict(lo=-2.0, hi=2.0, unit='m'), []), ('y', 'measurement', dict(unit='m'), []),
                           ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']),
                           ('pid', 'pid', dict(kp=400.0, ki=0.0, kd=4.0, out_min=-1000.0, out_max=1000.0), ['err']),
                           ('out', 'output', dict(actuator='drive', unit='N'), ['pid'])], **k)


pd('pd', frac_bits=16)
KD = [4.0, 12.0, 20.0, 28.0, 40.0, 60.0]
ASK = dict(design_name='pd', control_plant='unit-mass', setpoint=1.0, t_end=2.0, search={'pid.kd': dict(values=KD)},
           objective='settling_s', limits=dict(overshoot_max=0.05))
t = run('controlspace-tune', **ASK)
cs = {c['params']['pid.kd']: c for c in t.get('candidates', [])}
theory = lambda kd: math.exp(-math.pi * (kd / 40.0) / math.sqrt(1 - (kd / 40.0) ** 2)) if kd < 40 else 0.0
check('a search runs EVERY stated value and returns each with what it did: six derivative gains of a PD loop on a '
      '1 kg mass give overshoots %s against the textbook %s; the limit (overshoot at most 5 %%) is met by kd 28, 40 '
      'and 60 and missed by 4, 12 and 20 (the loop is sampled at 1 ms, so it sits within 0.015 of the continuous result)' % (', '.join('%.3f' % cs[k]['metrics']['overshoot'] for k in KD),
                                              ', '.join('%.3f' % theory(k) for k in KD)),
      t['ok'] and is_read_only(A.tune) and t['counts'] == dict(tried=6, met=3, missed=3, diverged=0, refused=0, not_judged=0, unranked=0)
      and all(abs(cs[k]['metrics']['overshoot'] - theory(k)) < 0.015 for k in KD)
      and [cs[k]['verdict'] for k in KD] == ['missed'] * 3 + ['met'] * 3, t.get('counts') or t)
by_hand = {}
for k in KD:
    pd('pd-%g' % k)
    M.objectTables['ControlNode']['pd-%g:pid' % k].params_json = json.dumps(dict(kp=400.0, ki=0.0, kd=k, out_min=-1000.0, out_max=1000.0))
    by_hand[k] = run('controlspace-step-response', design_name='pd-%g' % k, control_plant='unit-mass', setpoint=1.0, t_end=2.0)['metrics']
want = min((k for k in KD if by_hand[k]['overshoot'] <= 0.05), key=lambda k: by_hand[k]['settling_s'])
check('the best is the candidate with the smallest objective AMONG THOSE THAT MEET THE LIMITS, and it is the one six '
      'separate step trials of six separately written designs pick (kd %g, settled in %.3f s); each candidate\'s '
      'metrics equal its separate trial\'s; the best is also run in the firmware\'s fixed point (%.2f counts from the '
      'float reference at 16 bits)' % (want, by_hand[want]['settling_s'], t['fixed'].get('worst_difference_counts', -1)),
      t['best']['params'] == {'pid.kd': want} and t['apply'] == {'pid.kd': want} and t['verdict'] == 'met'
      and all(abs(cs[k]['metrics'][m] - by_hand[k][m]) < 1e-12 for k in KD for m in ('overshoot', 'settling_s', 'rise_s'))
      and t['fixed']['overflow'] is False and t['fixed']['worst_difference_counts'] < 50, (t['best'], want, t['fixed']))
check('the answer is also a map: for each value of each axis, how many candidates met the limits and the best '
      'objective seen there (null where none did), so what does NOT work is as visible as what does',
      [(g['value'], g['met'], g['best_objective'] is None) for g in t['map']['pid.kd']]
      == [(k, 1 if k >= 28 else 0, k < 28) for k in KD] and t['owners'] == [dict(key='pid.kd', design='pd', node='pid', param='kd', now=4.0, uses_in_stack=1, design_rev=1)],
      t['map'])

# ---- the axes
ax = lambda **k: TU.axis('x', k)
check('an axis is a list of values, or a range whose scale is stated: 0.1 to 10 in 5 log steps is 0.1, 0.316, 1, '
      '3.16, 10; 0 to 1 in 5 linear steps is 0, 0.25, 0.5, 0.75, 1 (both ends are tried)',
      all(abs(a_ - b_) < 1e-12 for a_, b_ in zip(ax(lo=0.1, hi=10.0, steps=5, scale='log'), [0.1, 10 ** -0.5, 1.0, 10 ** 0.5, 10.0]))
      and ax(lo=0.0, hi=1.0, steps=5, scale='linear') == [0.0, 0.25, 0.5, 0.75, 1.0] and ax(values=[3.0, 1.0]) == [3.0, 1.0])
e = lambda **k: run('controlspace-tune', **dict(ASK, **k)).get('error', '')
check('nothing is assumed: no search, a node or a number the design does not have, a range without its scale, a log '
      'range from 0, one step, a value twice, no objective, an unknown limit, and more candidates than one search '
      'runs (2000) are each refused; a refusal names what the design does have',
      'state the search' in e(search=None) and 'its nodes: err, out, pid, sp, y' in e(search={'pidd.kd': dict(values=[1.0])})
      and 'its numbers are kd, ki, kp, out_max, out_min' in e(search={'pid.gain': dict(values=[1.0])})
      and 'missing scale' in e(search={'pid.kd': dict(lo=1.0, hi=2.0, steps=3)})
      and 'lo above 0' in e(search={'pid.kd': dict(lo=0.0, hi=2.0, steps=3, scale='log')})
      and '2 or more' in e(search={'pid.kd': dict(lo=1.0, hi=2.0, steps=1, scale='linear')})
      and 'listed twice' in e(search={'pid.kd': dict(values=[1.0, 1.0])}) and 'state the objective' in e(objective='')
      and 'unknown limit' in e(limits=dict(speed_max=1.0))
      and 'at most 2000' in e(search={'pid.kd': dict(lo=1.0, hi=2.0, steps=50, scale='linear'), 'pid.kp': dict(lo=1.0, hi=2.0, steps=50, scale='linear')}),
      [e(search={'pid.gain': dict(values=[1.0])}), e(search={'pid.kd': dict(lo=1.0, hi=2.0, steps=3)})])

# ---- two numbers at once, a drive limit, and a candidate that blows up
J.design('p-free', 0.01, [('sp', 'setpoint', dict(lo=-2.0, hi=2.0, unit='m'), []), ('y', 'measurement', dict(unit='m'), []),
                          ('err', 'sum', dict(signs=[1, -1]), ['sp', 'y']), ('k', 'gain', dict(k=1.0), ['err']),
                          ('out', 'output', dict(actuator='drive', unit='N'), ['k'])])
M.objectTables['ControlPlant']['damped-mass'] = SimpleNamespace(
    name='damped-mass', kind='mass_damper', params_json=json.dumps(dict(mass=1.0, damping=8.0)), input_unit='N', output_unit='m',
    source='selftest: 1 kg with 8 N s/m of damping')
b = run('controlspace-tune', design_name='p-free', control_plant='damped-mass', setpoint=1.0, t_end=6.0,
        search={'k.k': dict(values=[4.0, 16.0, 64.0, 1e6])}, objective='settling_s', limits=dict(overshoot_max=0.1, drive_max=20.0))
bc = {c['params']['k.k']: c for c in b.get('candidates', [])}
check('a candidate that blows up is kept as `diverged` with why, and does not stop the search: a gain of 1e6 on a '
      'loop with no limit, sampled at 10 ms (%r). A limit on the drive is a requirement like the others: gain 64 '
      'settles fastest but asks 64 N of a 20 N drive, so the best is gain 16'
      % bc[1e6]['why'][:60], b['ok'] and bc[1e6]['verdict'] == 'diverged' and bc[1e6]['metrics'] is None and bc[1e6]['why']
      and b['counts']['diverged'] == 1 and bc[64.0]['verdict'] == 'missed' and bc[64.0]['margins']['drive_max'] < 0
      and abs(bc[64.0]['metrics']['peak_drive'] - 64.0) < 1e-9 and b['best']['params'] == {'k.k': 16.0}, (b.get('counts'), bc[64.0]))
g = run('controlspace-tune', design_name='pd', control_plant='unit-mass', setpoint=1.0, t_end=2.0, objective='iae',
        search={'pid.kd': dict(lo=20.0, hi=60.0, steps=3, scale='linear'), 'pid.kp': dict(values=[200.0, 400.0, 800.0])},
        limits=dict(overshoot_max=0.05))
check('two numbers are searched as a grid, every combination (3 x 3 = 9), and the map has one line per value of '
      'each; the objective may be the integral of the absolute error (best: kp %g, kd %g)'
      % (g['best']['params']['pid.kp'], g['best']['params']['pid.kd']),
      g['ok'] and g['counts']['tried'] == 9 and len(g['map']['pid.kd']) == 3 and len(g['map']['pid.kp']) == 3
      and sum(x['tried'] for x in g['map']['pid.kp']) == 9
      and g['best']['metrics']['iae'] == min(c['metrics']['iae'] for c in g['candidates'] if c['verdict'] == 'met'), g.get('best'))

# ---- nothing meets the limits: still an answer, still kept
n = run('controlspace-tune-record', **dict(ASK, limits=dict(overshoot_max=0.05, settling_s_max=0.01), notes='an impossible ask'))
kept = M.objectTables['ControlRun'][n['run']]
check('when no candidate meets the limits the search still answers (verdict missed, best none) and names the '
      'nearest miss, the candidate whose worst miss is the smallest fraction of its limit (kd %g); kept, the run '
      'holds all six candidates; applying it is refused, in words' % n['nearest_miss']['params']['pid.kd'],
      n['ok'] and n['best'] is None and n['verdict'] == 'missed' and n['apply'] == {} and n['nearest_miss'] is not None
      and kept.kind == 'tuning' and kept.verdict == 'missed' and len(json.loads(kept.trace_json)) == 6
      and 'nothing to apply' in run('controlspace-tune-apply', run_name=n['run'])['error'] and not is_read_only(A.tune_record), n.get('counts'))

# ---- kept, applied, and the design is a new revision
k = run('controlspace-tune-record', **ASK)
rev0 = M.objectTables['ControlDesign']['pd'].revision
ap = run('controlspace-tune-apply', run_name=k['run'])
after = run('controlspace-step-response', design_name='pd', control_plant='unit-mass', setpoint=1.0, t_end=2.0, limits=dict(overshoot_max=0.05))
again = run('controlspace-tune-apply', run_name=k['run'])
check('a kept search is applied by its name: the design\'s own row now holds kd %g (it was 4), its revision went from '
      '%d to %d, and a plain step trial of the design reproduces the candidate\'s metrics and meets the limit. Applying '
      'the same run again is refused: the design is no longer the revision that was tuned'
      % (want, rev0, ap.get('revisions', {}).get('pd', -1)),
      ap['ok'] and ap['changed'] == [dict(design='pd', node='pid', param='kd', was=4.0, now=want)] and ap['revisions'] == {'pd': rev0 + 1}
      and json.loads(M.objectTables['ControlNode']['pd:pid'].params_json)['kd'] == want
      and after['verdict'] == 'met' and abs(after['metrics']['settling_s'] - k['best']['metrics']['settling_s']) < 1e-12
      and after['design_rev'] == rev0 + 1 and 'search again' in again['error'], (ap, again))
k2 = run('controlspace-tune-record', **dict(ASK, search={'pid.kd': dict(values=[30.0, 44.0])}))
M.objectTables['ControlNode']['pd:pid'].params_json = json.dumps(dict(kp=400.0, ki=0.0, kd=41.0, out_min=-1000.0, out_max=1000.0))
check('if the number was changed by hand after the search, applying is refused and nothing is changed',
      'not the' in run('controlspace-tune-apply', run_name=k2['run'])['error']
      and json.loads(M.objectTables['ControlNode']['pd:pid'].params_json)['kd'] == 41.0
      and 'no kept tuning run' in run('controlspace-tune-apply', run_name='nope')['error'])

# ---- a layered design: the drive unit's cascade, a number in the top layer and one inside a component
vel = json.loads(M.objectTables['ControlNode']['jm1-velocity:vpi'].params_json)
wp = 2 * math.pi * J.F_POSITION
LAY = dict(design_name='jm1-position', control_plant='yh-jm1', setpoint=0.5, t_end=0.4, measurements=J.MEAS, objective='settling_s',
           limits=dict(overshoot_max=0.02, drive_max=J.V_MAX),
           search={'pk.k': dict(values=[wp, 1.5 * wp, 2 * wp]), 'vel/vpi.kp': dict(values=[vel['kp'], 2 * vel['kp']])})
lay = run('controlspace-tune-record', **LAY)
hand = next(c for c in lay.get('candidates', []) if c['params'] == {'pk.k': wp, 'vel/vpi.kp': vel['kp']})
r_pos, r_vel = M.objectTables['ControlDesign']['jm1-position'].revision, M.objectTables['ControlDesign']['jm1-velocity'].revision
lap = run('controlspace-tune-apply', run_name=lay.get('run', ''))
check('numbers anywhere in a stack are searched by path: the position gain of the top layer and the velocity loop\'s '
      'kp inside the component (`vel/vpi.kp`) of the YH-JM1 cascade, 3 x 2 candidates against the three-state drive unit. '
      'The hand-picked gains settle in %.0f ms; the best candidate (position gain %.1f 1/s, velocity kp %.4f) in '
      '%.0f ms with %.3f overshoot, the drive within the bus\'s %.1f V. Applied, each number goes to the design that '
      'OWNS its node (jm1-position and jm1-velocity) and both get a new revision'
      % (hand['metrics']['settling_s'] * 1e3, lay['best']['params']['pk.k'], lay['best']['params']['vel/vpi.kp'],
         lay['best']['metrics']['settling_s'] * 1e3, lay['best']['metrics']['overshoot'], J.V_MAX),
      lay['ok'] and lay['counts']['tried'] == 6 and lay['best']['metrics']['settling_s'] <= hand['metrics']['settling_s']
      and lay['best']['metrics']['peak_drive'] <= J.V_MAX + 1e-9
      and {(o['key'], o['design'], o['node']) for o in lay['owners']} == {('pk.k', 'jm1-position', 'pk'), ('vel/vpi.kp', 'jm1-velocity', 'vpi')}
      and lap['ok'] and lap['revisions'] == {'jm1-position': r_pos + 1, 'jm1-velocity': r_vel + 1}
      and json.loads(M.objectTables['ControlNode']['jm1-velocity:vpi'].params_json)['kp'] == lay['best']['params']['vel/vpi.kp'],
      (lay.get('counts'), lay.get('best'), lap))

# ---- found by an independent review of this code (2026-12-27), each now held
pd('two')
tw = run('controlspace-tune-record', design_name='two', control_plant='unit-mass', setpoint=1.0, t_end=2.0, objective='settling_s',
         limits=dict(overshoot_max=0.05), search={'pid.kd': dict(values=[28.0, 40.0]), 'pid.kp': dict(values=[400.0, 500.0])})
twa = run('controlspace-tune-apply', run_name=tw['run'])
row = json.loads(M.objectTables['ControlNode']['two:pid'].params_json)
check('two numbers of ONE node are applied together: kp %g and kd %g are both in the row afterwards (an earlier '
      'version wrote the node once per number and kept only the last)' % (row['kp'], row['kd']),
      twa['ok'] and len(twa['changed']) == 2 and row['kp'] == tw['best']['params']['pid.kp'] and row['kd'] == tw['best']['params']['pid.kd'],
      (twa, row))
pd('inv')
inv = run('controlspace-tune', design_name='inv', control_plant='unit-mass', setpoint=1.0, t_end=2.0, objective='settling_s',
          search={'pid.out_max': dict(values=[-2000.0, 1000.0])})
ic = {c['params']['pid.out_max']: c for c in inv.get('candidates', [])}
check('a candidate that is not a valid design (an upper limit of -2000 under a lower limit of -1000) is kept as '
      '`refused` with the design check\'s own words and is never the best; the valid one runs',
      inv['ok'] and ic[-2000.0]['verdict'] == 'refused' and 'out_min is above out_max' in ic[-2000.0]['why']
      and inv['counts']['refused'] == 1 and inv['best']['params'] == {'pid.out_max': 1000.0}, inv.get('counts'))
short = run('controlspace-tune-record', design_name='inv', control_plant='unit-mass', setpoint=1.0, t_end=0.02, objective='rise_s',
            limits=dict(drive_max=2000.0), search={'pid.kd': dict(values=[28.0, 40.0])})
check('when candidates meet the limits but the objective never happened in the time given (no rise within 20 ms), '
      'the verdict is still `met`, there is no best, and the answer says why in words; applying that run is refused '
      'with the same words',
      short['ok'] and short['counts']['met'] == 2 and short['counts']['unranked'] == 2 and short['best'] is None and short['verdict'] == 'met'
      and 'none has a measured rise_s' in short['no_best']
      and 'none has a measured rise_s' in run('controlspace-tune-apply', run_name=short['run'])['error'], (short.get('counts'), short.get('no_best')))
pd('wide', frac_bits=16)
wide = run('controlspace-tune', design_name='wide', control_plant='unit-mass', setpoint=1.0, t_end=2.0, objective='settling_s',
           search={'pid.out_max': dict(values=[40000.0])})
check('a best candidate that does not fit the design\'s fixed point does not throw the search away: the candidates '
      'are returned and the fixed-point entry carries the compiler\'s refusal',
      wide['ok'] and len(wide['candidates']) == 1 and 'error' in wide['fixed'], wide.get('fixed') or wide)
names = sorted(n_ for n_ in M.objectTables['ControlRun'] if n_.startswith('pd@1:unit-mass:tune:'))
del M.objectTables['ControlRun'][names[0]]
again2 = run('controlspace-tune-record', **dict(ASK, design_name='pd-4'))
a3 = run('controlspace-tune-record', **dict(ASK, design_name='pd-4'))
del M.objectTables['ControlRun'][a3['run'][:-1] + '1']
a4 = run('controlspace-tune-record', **dict(ASK, design_name='pd-4'))
check('a kept run is never overwritten: after run 1 of a series is deleted the next one is numbered above the '
      'highest in use (%s), not given the number of one that still exists' % a4['run'],
      a3['run'].endswith(':2') and a4['run'].endswith(':3') and a3['run'] in M.objectTables['ControlRun'], (again2.get('run'), a3['run'], a4['run']))
J.design('twice', 0.001, [
    ('r', 'setpoint', dict(lo=-1.0, hi=1.0, unit='rad'), []), ('m', 'measurement', dict(unit='rad'), []),
    ('a', 'component', dict(design='pd', ports=['sp', 'y']), ['r', 'm']),
    ('b', 'component', dict(design='pd', ports=['sp', 'y']), ['a', 'm']),
    ('out', 'output', dict(actuator='drive', unit='N'), ['b'])])
tw2 = run('controlspace-tune-record', design_name='twice', control_plant='unit-mass', setpoint=0.5, t_end=1.0, objective='iae',
          search={'a/pid.kp': dict(values=[300.0, 400.0])})
check('a design used twice in one stack, searched in one place only, is not applied: that would change both uses, a '
      'stack that was never tried',
      tw2.get('ok') and tw2['owners'][0]['uses_in_stack'] == 2
      and 'used 2 times' in run('controlspace-tune-apply', run_name=tw2['run']).get('error', ''), tw2.get('error') or tw2.get('owners'))
pdk = run('controlspace-tune-record', design_name='pd', control_plant='unit-mass', setpoint=1.0, t_end=2.0, objective='settling_s',
          search={'pid.kd': dict(values=[30.0, 44.0])})
rev_twice = M.objectTables['ControlDesign']['twice'].revision
pda = run('controlspace-tune-apply', run_name=pdk['run'])
check('applying to a design that other designs hold as a component raises THEIR revision too (their firmware '
      'changes with it): `twice` goes from %d to %d when `pd` is retuned' % (rev_twice, pda.get('revisions', {}).get('twice', -1)),
      pda['ok'] and pda['revisions'].get('twice') == rev_twice + 1 and 'pd' in pda['revisions'], pda)

# ---- the weights of an LQR law, searched the same way (on the drive unit's linear model)
RS = [1.0, 0.1, 0.01, 0.001]
LQ = dict(control_plant='yh-jm1', period_s=1 / J.F_CTRL, q=[0.0, 0.01, 100.0], r=0.01, setpoint=0.5, t_end=0.6,
          search={'r': dict(values=RS)}, objective='settling_s')
free = run('controlspace-lqr-tune', **LQ)
lim = run('controlspace-lqr-tune', **dict(LQ, limits=dict(drive_max=J.V_MAX)))
fr = {c['params']['r']: c for c in free.get('candidates', [])}
one = run('controlspace-lqr', control_plant='yh-jm1', period_s=1 / J.F_CTRL, q=[0.0, 0.01, 100.0], r=0.01, setpoint=0.5, t_end=0.6)
check('LQR weights are searched by the same grid: four weights on the drive, each solved for its gain row and tried '
      'as a step on the drive unit\'s linear model. A cheaper drive is asked for more (peak %s V for r = %s), and each '
      'candidate equals the plain LQR door at the same weights. With no limit stated the candidates are not judged '
      'and the fastest wins (r %g); held to the bus\'s %.1f V the best is r %g, and its gain row is returned'
      % (', '.join('%.1f' % fr[r_]['metrics']['peak_drive'] for r_ in RS), ', '.join('%g' % r_ for r_ in RS),
         free['best']['params']['r'], J.V_MAX, lim['best']['params']['r']),
      free['ok'] and lim['ok'] and is_read_only(A.lqr_tune) and free['counts']['not_judged'] == 4
      and all(fr[a_]['metrics']['peak_drive'] < fr[b_]['metrics']['peak_drive'] for a_, b_ in zip(RS, RS[1:]))
      and abs(fr[0.01]['metrics']['peak_drive'] - one['response']['largest_drive']) < 1e-9
      and fr[0.01]['metrics']['settling_s'] == one['response']['metrics']['settling_s']
      and lim['best']['metrics']['peak_drive'] <= J.V_MAX and lim['weights']['r'] == lim['best']['params']['r']
      and lim['best']['metrics']['settling_s'] == min(c['metrics']['settling_s'] for c in lim['candidates'] if c['verdict'] == 'met')
      and any(c['verdict'] == 'missed' for c in lim['candidates']) and len(lim['K'][0]) == 3, (free.get('best'), lim.get('counts'), lim.get('error')))
qg = run('controlspace-lqr-tune-record', **dict(LQ, search={'q[2]': dict(lo=1.0, hi=100.0, steps=3, scale='log'), 'r': dict(values=[0.1, 0.01])},
                                               limits=dict(drive_max=J.V_MAX, overshoot_max=0.05)))
le = lambda **k: run('controlspace-lqr-tune', **dict(LQ, **k)).get('error', '')
check('an entry of q is searched by its index (`q[2]`, the position weight) together with r: 3 x 2 candidates, kept '
      'as one run of kind lqr-tuning with all six. A weight that is not there, a full-matrix q and a weight of 0 on '
      'the drive are refused or kept as a candidate that did not run, never guessed',
      qg['ok'] and qg['counts']['tried'] == 6 and M.objectTables['ControlRun'][qg['run']].kind == 'lqr-tuning'
      and len(json.loads(M.objectTables['ControlRun'][qg['run']].trace_json)) == 6
      and 'q[0]..q[2]' in le(search={'q[3]': dict(values=[1.0])}) and 'q[0]..q[2]' in le(search={'k': dict(values=[1.0])})
      and 'as its diagonal' in le(q=[[0.0, 0, 0], [0, 0.01, 0], [0, 0, 100.0]])
      and run('controlspace-lqr-tune', **dict(LQ, search={'r': dict(values=[0.0, 0.01])}))['counts']['diverged'] == 1,
      (qg.get('counts'), qg.get('error'), le(search={'q[3]': dict(values=[1.0])})))


def main():
    print('%d/%d checks passed' % (sum(ok), len(ok)))
    return 0 if all(ok) else 1


if __name__ == '__main__':
    sys.exit(main())
