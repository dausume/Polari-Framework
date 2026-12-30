"""Selftest of ao_gantries: several side rails with several arms each round one space, how many arms can have a target
at once, and the doorway a person reaches in through once the arms are out of the way. Host only.
The reach 408 mm is the PAROL6 README's (materialsScience/arm_models.py); the opening's least size and a person's reach are
the module's cited figures; EVERY OTHER number (space, rail and carriage sizes, parking boxes) is a selftest choice.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_gantries_selftest
"""
import itertools
import random
import sys

import numpy as np

from assembly_orchestrator.custom import ao_gantries as G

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


R_OUT = 408.0
SP = G.space([0, 0, 900], [1200, 600, 1300], 0)                  # 1.2 m wide, 0.6 m deep, bench at 0.9 m
TGT = {'%d%s' % (i, c): [x, y, 1000] for i, x in enumerate((150, 450, 750, 1050)) for c, y in (('near', 150), ('far', 450))}
PTS = {'near': [600, 150, 1000], 'middle': [600, 300, 1000], 'far': [600, 450, 1000]}
DOOR = G.doorway('front', 'y-', (300, 300 + G.OPENING_START_MM[0]), (900, 900 + G.OPENING_START_MM[1]))


def low(name, side, s=(0, 1200)):
    return G.track(name, side, s, (60, 160), (840, 900), 'selftest choice')


def high(name, side, s=(0, 1200)):
    return G.track(name, side, s, (60, 160), (1300, 1360), 'selftest choice')


def stand(name, on, tall=180.0):                                 # stands on a low rail
    return G.carriage(name, on, 200, -60, 1000, R_OUT, 0, (-160, 0), (900, 900 + tall))


def hang(name, on, tall=180.0):                                  # hangs from a high rail
    return G.carriage(name, on, 200, -60, 1200, R_OUT, 0, (-160, 0), (1300 - tall, 1300))


def many(make, on, n):
    return [make('%s%d' % (on, i), on) for i in range(n)]


def both(tracks, arms):
    return G.at_work(SP, tracks, arms, TGT), G.opens(SP, tracks, arms, DOOR, PTS, {})


# ---- arrangements side by side
LAYOUTS = [
    ('one low rail in front, 1 arm', [low('F', 'y-')], many(stand, 'F', 1)),
    ('the same rail, 2 arms', [low('F', 'y-')], many(stand, 'F', 2)),
    ('the same rail, 4 arms', [low('F', 'y-')], many(stand, 'F', 4)),
    ('low rails front and back, 2 + 4 arms', [low('F', 'y-'), low('B', 'y+')], many(stand, 'F', 2) + many(stand, 'B', 4)),
    ('low and high rails front and back, 2 + 2 + 2 + 2', [low('F', 'y-'), high('FH', 'y-'), low('B', 'y+'), high('BH', 'y+')],
     many(stand, 'F', 2) + many(hang, 'FH', 2) + many(stand, 'B', 2) + many(hang, 'BH', 2)),
    ('front rail run 200 mm past both corners, 4 arms', [low('F', 'y-', (-200, 1400))], many(stand, 'F', 4)),
]
res = {}
for label, tr, ar in LAYOUTS:
    w, d = both(tr, ar)
    res[label] = (w, d)
    print('     %-52s arms %d  at work at once %d  targets out of reach %d  doorway %s' % (
        label, len(ar), w['most'], len(w['unreachable']), 'opens' if d['ok'] else 'NO: %s' % (d['crossed_by'] or d['cannot_park'])[0]))
one, two, four, fb, tiers, past = (res[x[0]] for x in LAYOUTS)
check('MORE GANTRIES GIVE MORE ARMS AT ONCE: one arm on one rail %d; rails front and back %d of 8 targets at once, and the far row, '
      'out of reach from the front (%d targets), is reached; two tiers on each side %d. All three with the doorway opening'
      % (one[0]['most'], fb[0]['most'], len(one[0]['unreachable']), tiers[0]['most']),
      one[0]['most'] == 1 and len(one[0]['unreachable']) == 4 and fb[0]['most'] == 6 and not fb[0]['unreachable']
      and tiers[0]['most'] == 8 and one[1]['ok'] and fb[1]['ok'] and tiers[1]['ok'], res)
check('MORE ARMS ON ONE RAIL COST THE DOORWAY: 4 arms on the front rail all have work (%d) but cannot stand clear of a 600 mm '
      'opening in 1200 mm (%s); the same 4 on a rail run past the corners do (%s)'
      % (four[0]['most'], four[1]['cannot_park'], past[1]['parked']),
      four[0]['most'] == 4 and not four[1]['ok'] and four[1]['cannot_park'] and past[1]['ok'] and past[0]['most'] == 4
      and all(b <= 300 or a >= 900 for a, b in past[1]['parked'].values()), (four, past))

# ---- a rail does not move out of the way
mid = G.track('M', 'y-', (0, 1200), (60, 160), (1050, 1110))
split = [G.track('M1', 'y-', (0, 300), (60, 160), (1050, 1110)), G.track('M2', 'y-', (900, 1200), (60, 160), (1050, 1110))]
arm_m = lambda n, on: G.carriage(n, on, 200, -60, 1150, R_OUT, 0, (-160, 0), (1110, 1300))
m1 = G.opens(SP, [mid], [arm_m('a', 'M')], DOOR, PTS, {})
m2 = G.opens(SP, split, [arm_m('a', 'M1'), arm_m('b', 'M2')], DOOR, PTS, {})
post = G.opens(SP, [low('F', 'y-')], many(stand, 'F', 2), DOOR, PTS, {'post': ([590, -100, 0], [610, -80, 1400])})
check('A RAIL AT THE OPENING\'S HEIGHT CLOSES IT whatever the arms do (crossed by %s, though the arm itself parks clear); the rail '
      'split in two that stop at the opening\'s edges leaves it free (%s); a fixed post in front of it is named (%s)'
      % (m1['crossed_by'], m2['ok'], post['crossed_by']),
      not m1['ok'] and m1['crossed_by'] == ['M'] and not m1['cannot_park'] and m2['ok'] and post['crossed_by'] == ['post'], (m1, m2, post))

# ---- what a person can reach
r = one[1]['reach']
back = G.opens(SP, [low('F', 'y-')], many(stand, 'F', 1), DOOR, {'back': [600, 590, 1000], 'aside': [100, 100, 1000]}, {})
check('HOW FAR IN A PERSON REACHES counts from outside the rail, not from the space: a point 450 mm in is %.0f mm deep (rail out to '
      '160 mm), within 635; 590 mm in is refused (%r); a point beside the opening is not counted on (%r). At 510 mm deep 1220 mm '
      'high is allowed, at 511 it is not; 379 mm above the floor is too low'
      % (r['far']['depth_mm'], back['reach']['back']['why'], back['reach']['aside']['why']),
      abs(r['far']['depth_mm'] - 610) < 1e-9 and r['far']['why'] == '' and '750 mm deep' in back['reach']['back']['why'] and not back['ok']
      and 'in line' in back['reach']['aside']['why'] and G.reach_ok(510, 1220) == '' and G.reach_ok(511, 1220) and G.reach_ok(635, 1120) == ''
      and G.reach_ok(636, 1000) and G.reach_ok(100, 379), (r, back))
narrow = bad(lambda: G.doorway('d', 'y-', (0, 499), (900, 1300)))
check('an opening below the least for both arms is refused (%r); so are one past the end of its side, no points to reach, NaN, '
      'two arms of one name, an arm on no track, more carriages than the track is long' % narrow,
      'MIL-STD-1472F' in narrow and 'MIL-STD-1472F' in bad(lambda: G.doorway('d', 'y-', (0, 600), (900, 1000)))
      and 'past the end' in bad(lambda: G.opens(SP, [], [], G.doorway('d', 'x-', (200, 800), (900, 1300)), {'p': [100, 300, 1000]}, {}))
      and 'name the points' in bad(lambda: G.opens(SP, [], [], DOOR, {}, {}))
      and 'finite' in bad(lambda: G.opens(SP, [], [], DOOR, {'p': [float('nan'), 0, 1000]}, {}))
      and 'finite' in bad(lambda: G.track('t', 'y-', (0, float('nan')), (0, 1), (0, 1)))
      and 'share a name' in bad(lambda: G.at_work(SP, [low('F', 'y-')], many(stand, 'F', 1) * 2, TGT))
      and 'not there' in bad(lambda: G.at_work(SP, [], many(stand, 'F', 1), TGT))
      and 'arms need' in bad(lambda: G.at_work(SP, [low('F', 'y-')], many(stand, 'F', 7), TGT)), narrow)

# ---- parked arms of two tiers, and rails at a corner
tall = [low('F', 'y-'), high('FH', 'y-')]
t2 = G.opens(SP, tall, [stand('a', 'F', 300.0), stand('b', 'F', 300.0), hang('c', 'FH', 300.0), hang('d', 'FH', 300.0)], DOOR, PTS, {})
corner = G.rails_apart(SP, [low('F', 'y-', (-200, 1200)), low('L', 'x-', (-200, 600))])
check('PARKED ARMS MUST NOT SHARE A PLACE EITHER: two tiers 400 mm apart whose arms fold to 300 mm cannot all park beside the opening '
      '(%s), folded to 180 mm they can; rails of two sides that cross at a corner are named %s, the same rails on two tiers are not'
      % (t2['cannot_park'], corner),
      not t2['ok'] and 'into another' in t2['cannot_park'][0] and tiers[1]['ok'] and corner == [('F', 'L')]
      and G.rails_apart(SP, [low('F', 'y-', (-200, 1200)), high('L', 'x-', (-200, 600))]) == [], (t2, corner))

# ---- the four sides are the same but for direction
sq = G.space([0, 0, 900], [1200, 1200, 1300], 0)
same = []
for side in ('x-', 'x+', 'y-', 'y+'):
    p = {'x-': [200, 600], 'x+': [1000, 600], 'y-': [600, 200], 'y+': [600, 1000]}[side] + [1000]
    q = G.opens(sq, [low('F', side)], many(stand, 'F', 2), G.doorway('d', side, (300, 900), (900, 1300)), {'p': p}, {})
    w = G.at_work(sq, [low('F', side)], many(stand, 'F', 2), {'p': p})
    same.append((q['ok'], round(q['reach']['p']['depth_mm'], 6), sorted(q['parked'].values()), w['most']))
check('the four sides answer alike: a point 200 mm in is 360 mm deep from each, the arms park the same, one arm reaches it',
      all(x == (True, 360.0, [(0.0, 200.0), (1000.0, 1200.0)], 1) for x in same), same)

# ---- the count against a search that tries every place on a fine grid
rnd, worst = random.Random(4), []
for case in range(60):
    tr = [G.track('T0', 'y-', (0, 600), (60, 160), (840, 900)), G.track('T1', 'x-', (0, 500), (60, 160), (840, 900))]
    ar = [G.carriage('a%d' % i, rnd.choice(('T0', 'T1')), rnd.choice((100, 150, 200)), -60, 1000, rnd.choice((200.0, 300.0)),
                     rnd.choice((0.0, 120.0)), (-160, 0), (900, 1000)) for i in range(3)]
    if any(sum(a['length_mm'] for a in ar if a['on'] == t['name']) > 500 for t in tr):
        continue
    tg = {'t%d' % i: [rnd.uniform(0, 600), rnd.uniform(0, 500), 1000.0] for i in range(3)}
    got = G.at_work(SP, tr, ar, tg)
    # grid: every 10 mm along each track, order kept, carriages not overlapping; then the best matching by trying them all
    top = 0
    per = []
    for t in tr:
        rows = [a for a in ar if a['on'] == t['name']]
        opts = set()
        for ss in itertools.product(*[np.arange(t['s_mm'][0] + a['length_mm'] / 2, t['s_mm'][1] - a['length_mm'] / 2 + 1e-9, 10.0) for a in rows]):
            if all(ss[i + 1] - ss[i] >= (rows[i]['length_mm'] + rows[i + 1]['length_mm']) / 2 - 1e-9 for i in range(len(rows) - 1)):
                hit = []
                for a, s in zip(rows, ss):
                    sh = np.array([s, -60.0] if t['side'] == 'y-' else [-60.0, s])
                    hit.append(frozenset(n for n, p in tg.items() if a['r_in_mm'] <= np.linalg.norm(np.array(p[:2]) - sh) <= a['r_out_mm']))
                opts.add(tuple(hit))
        per.append(opts)
    for combo in itertools.product(*per):
        sets = [h for part in combo for h in part]
        for pick in itertools.product(*[[None] + sorted(h) for h in sets]):
            used = [x for x in pick if x]
            if len(used) == len(set(used)):
                top = max(top, len(used))
    # and the answer itself must stand up: right order, room, reach
    sound = True
    for t in tr:
        rows = [(a, got['assignment'][a['name']]) for a in ar if a['on'] == t['name'] and a['name'] in got['assignment']]
        for (a, x), (b, y) in zip(rows, rows[1:]):
            sound &= y['s_mm'] - x['s_mm'] >= (a['length_mm'] + b['length_mm']) / 2 - 1e-5
        for a, x in rows:
            sh = np.array([x['s_mm'], -60.0] if t['side'] == 'y-' else [-60.0, x['s_mm']])
            sound &= a['r_in_mm'] - 1e-5 <= np.linalg.norm(np.array(tg[x['target']][:2]) - sh) <= a['r_out_mm'] + 1e-5
    worst.append((got['most'], top, sound))
check('the count against trying every place on a 10 mm grid (%d random cases, two rails, three arms, some with a dead zone near the '
      'shoulder): never below the grid\'s best (%d cases equal, %d where a place between grid points gives one more), and every '
      'assignment it gives keeps order, room and reach'
      % (len(worst), sum(a == b for a, b, _ in worst), sum(a > b for a, b, _ in worst)),
      len(worst) >= 30 and all(a >= b and s for a, b, s in worst) and sum(a == b for a, b, _ in worst) >= 0.8 * len(worst)
      and len({a for a, _, _ in worst}) > 1, worst)

# ---- when the doorway may be unlocked
rest, hrest = dict(G.ARM_REST), dict(G.HOIST_REST)
yes = G.may_open({'a': rest, 'b': rest}, {'h': hrest})
no = G.may_open({'a': dict(rest, moving=True), 'b': dict(rest, rests_unpowered=None)}, {'h': dict(hrest, holds_load=True)})
check('THE DOORWAY STAYS LOCKED until every arm and hoist says it is at rest: all at rest opens it; one arm moving, one whose parking '
      'place is not known to carry it unpowered and a hoist with a load each keep it shut (%s); a state left out is refused' % no['why'],
      yes['ok'] and not no['ok'] and len(no['why']) == 3 and any('not known' in w for w in no['why'])
      and 'each of them' in bad(lambda: G.may_open({'a': dict(parked=True)}, {})), (yes, no))

print('%d/%d checks passed' % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
