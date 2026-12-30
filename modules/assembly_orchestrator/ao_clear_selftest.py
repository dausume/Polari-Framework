"""Selftest of assembly_orchestrator.custom.ao_clear: which steps of a plan could bring two arms closer than a stated
clearance, from what the plan itself orders. Two made-up planar arms (two links of 0.4 m, bases 1 m apart, the right
one the left one's mirror image), each three spheres of 0.05 m (elbow, half-way along the forearm, tool). Every
number is a selftest choice.
From modules/:  PYTHONPATH=.:.. python3 -m assembly_orchestrator.ao_clear_selftest
"""
import math
import sys

from assembly_orchestrator.custom import ao_clear as CL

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


L, R = 0.4, 0.05


def arm(base_x, side):
    def spheres(pose):
        a, b = pose['a'], pose['b']
        ex, ey = L * math.cos(a), L * math.sin(a)
        tx, ty = ex + L * math.cos(a + b), ey + L * math.sin(a + b)
        return [((base_x + side * x, y, 0.0), R) for x, y in ((ex, ey), ((ex + tx) / 2, (ey + ty) / 2), (tx, ty))]
    return spheres


REACH = dict(left=arm(0.0, 1), right=arm(1.0, -1))
HOME, UP = dict(a=2.0, b=0.0), dict(a=1.6, b=0.3)
MID = dict(a=1.318, b=-1.287)                        # the tool at (0.5, 0.4) of its own side: the same spot for both arms
START = dict(left=HOME, right=HOME)
mv = lambda dev, name, pose, after=(), **k: dict(name='%s: %s' % (dev, name), device=dev, kind='move_to', goal=dict(pose=pose, seconds=2.0, profile='smooth'),
                                                 after=['%s: %s' % (dev, a) if ':' not in a else a for a in after], **k)
both_in = [mv('left', 'in', MID), mv('left', 'out', HOME, ['in']), mv('right', 'in', MID), mv('right', 'out', HOME, ['in'])]
LEVER = dict(left=dict(a=2 * L, b=L), right=dict(a=2 * L, b=L))       # the tool is at most both links from the first joint's axis, one from the second's
STRAY0 = dict(left=dict(a=0.0, b=0.0), right=dict(a=0.0, b=0.0))       # the joints exactly on the plan's line, where a check is about the rest
SAMPLES = 200                                 # selftest choice: a 2 rad move's spheres are then grown by 2 mm between samples
go = lambda steps, clearance=0.05, samples=SAMPLES, start=START, reach=REACH, lever=LEVER, stray=STRAY0: CL.may_meet(
    steps, reach, start, clearance, samples, lever, stray)
A = go(both_in)
pairs = lambda r: sorted((x['a'][1] + ' ' + x['a'][2], x['b'][1] + ' ' + x['b'][2]) for x in r['may_meet'])
tool = REACH['left'](MID)[-1][0]
check('two arms whose plans both go to the same spot (each tool at (%.2f, %.2f) m) and back, with nothing in the plan ordering one '
      'arm against the other: %d pairs of steps could meet, the worst with the spheres %.3f m INTO each other (0.05 m asked '
      'between them). No time is trusted: what the plan does not order is taken as possibly at the same time. An arm that STANDS '
      'at the spot between its two moves counts like a move (%s)'
      % (tool[0], tool[1], len(A['may_meet']), -min(x['gap_m'] for x in A['may_meet']),
         'left standing after "in" against right moving in' if ('left: in standing', 'right: in moving') in pairs(A) else 'not found'),
      not A['ok'] and min(x['gap_m'] for x in A['may_meet']) < -0.09 and ('left: in moving', 'right: in moving') in pairs(A)
      and ('left: in standing', 'right: in moving') in pairs(A) and ('left: in standing', 'right: in standing') in pairs(A)
      and not any('(at the start)' in p[0] and '(at the start)' in p[1] for p in pairs(A)), (pairs(A), A['may_meet'][:2]))
ordered = [both_in[0], both_in[1], dict(both_in[2], after=['left: out']), both_in[3]]
placed = [dict(both_in[0], takes=['middle']), dict(both_in[1], frees=['middle']), dict(both_in[2], takes=['middle']), dict(both_in[3], frees=['middle'])]
half = [dict(both_in[0], takes=['middle']), dict(both_in[1], frees=['middle']), both_in[2], both_in[3]]
B, P, H = go(ordered), go(placed), go(half)
check('the cures: the right arm\'s move in put AFTER the left arm\'s move out: nothing can meet; or both arms TAKE the shared place '
      '"middle" with their move in and free it with their move out (ao_plan holds the second arm back): nothing can meet. If '
      'only one arm takes it, the place orders nothing and the %d pairs are found again'
      % len(H['may_meet']), B['ok'] and P['ok'] and not H['ok'] and len(H['may_meet']) == len(A['may_meet']), (B, P['may_meet'][:2], pairs(H)))
parked = [mv('left', 'in', MID), mv('right', 'in', MID, ['left: in']), mv('right', 'out', HOME, ['in'])]
K = go(parked)
check('an arm PARKED in the way: the left arm goes to the spot and its plan ends there; the right arm\'s move in comes after it, so '
      'the two MOVES can never overlap, and a check of moves alone would pass. Found: %s'
      % '; '.join('%s against %s' % p for p in pairs(K)),
      not K['ok'] and ('left: in standing', 'right: in moving') in pairs(K) and ('left: in moving', 'right: in moving') not in pairs(K), pairs(K))
far = [mv('left', 'wave', UP), mv('left', 'back', HOME, ['wave']), mv('right', 'wave', UP), mv('right', 'back', HOME, ['wave'])]
F = go(far)
check('no false alarm: both arms moving at once on their own sides, with nothing ordered, pass (the closest any two spheres come '
      'is far more than the clearance), and so does one arm alone at the shared spot', F['ok'] and go(both_in[:2])['ok'], F)
sweep = [mv('left', 'sweep', dict(a=0.2, b=0.0))]
at_mid = dict(left=HOME, right=MID)
S2, S20, S0 = go(sweep, 0.1, 2, at_mid), go(sweep, 0.1, 20, at_mid), CL.may_meet(sweep, REACH, at_mid, 0.1, 2, dict(left=dict(a=1e-9, b=1e-9), right=dict(a=1e-9, b=1e-9)), STRAY0)
check('how finely a move is looked at changes how cautious the answer is, never whether a pass is found: the left arm sweeps past '
      'the right arm standing at the spot. Looked at only at its ends and its middle (samples 2) the spheres are grown by half '
      'of what a centre can move between two looks, and the pass is found (%.2f m into each other, mostly the growth); at 20 '
      'samples it is found too (%.3f m into each other). With the growth as good as taken away (a lever of a nanometre) samples 2 '
      'finds nothing: that is what the check did before an independent review, a false ok'
      % (-S2['may_meet'][0]['gap_m'] if S2['may_meet'] else float('nan'), -S20['may_meet'][0]['gap_m'] if S20['may_meet'] else float('nan')),
      not S2['ok'] and not S20['ok'] and S20['may_meet'][0]['gap_m'] < 0.0 and S2['may_meet'][0]['gap_m'] < S20['may_meet'][0]['gap_m']
      and any(m['b'] == ('right', '(at the start)', 'standing') for m in S20['may_meet']) and S0['ok'],
      (S2['may_meet'][:1], S20['may_meet'][:1], S0))
# a joint may be off the plan's line (lag, overshoot): the arms pass on their own sides with room, until the stated stray eats it
near = F['ok'] and go(far, stray=dict(left=dict(a=0.0, b=0.0), right=dict(a=0.0, b=0.0)))['ok']
wide = go(far, stray=dict(left=dict(a=0.5, b=0.5), right=dict(a=0.5, b=0.5)))
check('a joint is not exactly on the plan\'s line: with every joint allowed 0.5 rad off it (selftest choice) each sphere is grown by '
      'the sum over its joints of lever x stray (%.2f m), and the two arms that passed on their own sides could meet (%d findings); with 0 rad they pass'
      % ((2 * L + L) * 0.5, len(wide['may_meet'])), near and not wide['ok'] and wide['may_meet'], wide['may_meet'][:1])
loose = [mv('left', 'in', MID), mv('left', 'out', HOME), mv('right', 'wave', UP)]
N = go(loose)
N1 = go(both_in, reach=dict(left=REACH['left']))                                     # right has steps and no spheres
N2 = go(both_in[:2], reach=dict(left=REACH['left'], right=None))                    # right stated as not in this space
N3 = go([dict(name='left: odd', device='left', kind='move', goal=dict(a=0.2))])     # a kind not known to leave the arm standing
N4 = go(both_in[:2], reach=dict(left=REACH['left'], right=lambda pose: []))
check('what cannot be checked is named, not passed: a device whose own steps the plan does not put in one order has no known '
      'start for each ("%s"); a device of the plan with no spheres stated (a device that is NOT in this space is stated '
      'as None, and is then left out); a step of a kind not known to leave the arm where it stands; a reach that gives no '
      'spheres. Refused: no clearance, fewer than 2 samples, a device whose start pose, lever or stray is not stated'
      % (N['not_checked'][0][:90] if N['not_checked'] else ''),
      not N['ok'] and len(N['not_checked']) == 1 and "'left'" in N['not_checked'][0]
      and not N1['ok'] and "'right'" in N1['not_checked'][0] and N2['ok'] and not N3['ok'] and "kind 'move'" in N3['not_checked'][0]
      and not N4['ok'] and 'no spheres' in N4['not_checked'][0]
      and 'lever_m' in bad(lambda: go(both_in, lever=dict(left=LEVER['left'], right=dict(a=2 * L)))) and 'stray_rad' in bad(lambda: go(both_in, stray=dict(left=dict(a=0.0), right=STRAY0['right'])))
      and 'clearance_m' in bad(lambda: go(both_in, clearance=None)) and 'samples' in bad(lambda: go(both_in, samples=1))
      and 'at the start' in bad(lambda: go(both_in, start=dict(left=HOME))), (N, N1, N3, N4))

# ---- capsules: a link is long and thin
import random  # noqa: E402


def arm_caps(base_x, side):
    def caps(pose):
        a, b = pose['a'], pose['b']
        ex, ey = L * math.cos(a), L * math.sin(a)
        tx, ty = ex + L * math.cos(a + b), ey + L * math.sin(a + b)
        P0, P1, P2 = (base_x, 0.0, 0.0), (base_x + side * ex, ey, 0.0), (base_x + side * tx, ty, 0.0)
        return [((P0, P1), R), ((P1, P2), R)]                  # the two links, each a capsule of the spheres' radius
    return caps


rnd = random.Random(11)                                       # selftest choice
short, over = 0.0, 0
for _ in range(2000):                                         # selftest choice: how many pairs of lines
    Q = [[rnd.uniform(-1, 1) for _k in range(3)] for _p in range(4)]
    if rnd.random() < 0.2:
        Q[1] = Q[0]                                           # a line of no length: a sphere's centre
    d_ = CL._seg_dist(*Q)
    brute = min(math.dist([Q[0][k] + (Q[1][k] - Q[0][k]) * i / 40 for k in range(3)], [Q[2][k] + (Q[3][k] - Q[2][k]) * j / 40 for k in range(3)])
                for i in range(41) for j in range(41))
    over += d_ > brute + 1e-9
    short = max(short, brute - d_)
REACH_C = dict(left=arm_caps(0.0, 1), right=arm_caps(1.0, -1))
FC, AC = go(far, reach=REACH_C), go(both_in, reach=REACH_C)
# a thin thing between the elbow sphere and the mid-link sphere of the left arm: the three spheres do not cover the link there
gap_pose = dict(a=0.0, b=0.0)
quarter = (0.0 + L * 0.25, 0.0, 0.0)
hole_s = CL._gap(REACH['left'](gap_pose), [(quarter, 0.01)])
hole_c = CL._gap(REACH_C['left'](gap_pose), [(quarter, 0.01)])
check('a device may be given as CAPSULES (a sphere drawn along a line) as well as spheres. The distance between two lines is never '
      'above a 41 x 41 search along both (%d of 2000 random pairs above it; the search is at most %.4f m too long). The planar arm as two '
      'capsules, one a link: the arms on their own sides pass and the shared spot is found, as with spheres. And capsules COVER a '
      'link where three spheres leave holes: a 10 mm thing a quarter of the way along the first link is %.3f m clear of the '
      'spheres and %.3f m INTO the capsule' % (over, short, hole_s, -hole_c),
      over == 0 and short < 0.05 and FC['ok'] and not AC['ok'] and hole_s > 0 and hole_c < 0, (over, short, FC, AC['may_meet'][:1], hole_s, hole_c))

# ---- a lever per shape: a shape is moved only by the joints between it and the base
# the planar arm's three spheres: elbow (moved by a only, lever L), mid second link (a: at most 1.5 L, b: 0.5 L), tool (a: 2 L, b: L)
PER = dict(a=[L, 1.5 * L, 2 * L], b=[0.0, 0.5 * L, L])
LEVER_S = dict(left=PER, right=PER)
# two arms whose ELBOWS pass close while only the wrists move: both stand up (a = pi/2), bases 0.2 m apart here,
# the second links already bent 1.0 rad outward
CLOSE = dict(left=arm(0.0, 1), right=arm(0.2, -1))
UPR = dict(a=math.pi / 2, b=1.0)
OUT_L = dict(a=math.pi / 2, b=1.4)                           # the second link swings outward, away from the other arm (selftest choice)
wr = [mv('left', 'bend', OUT_L), mv('right', 'bend', OUT_L)]
st_b = dict(left=dict(a=0.0, b=0.2), right=dict(a=0.0, b=0.2))          # only the WRIST joint may stray (selftest choice)
one = go(wr, start=dict(left=UPR, right=UPR), reach=CLOSE, stray=st_b)
per = go(wr, start=dict(left=UPR, right=UPR), reach=CLOSE, stray=st_b, lever=LEVER_S)
# the truth by brute force: every pose pair along both moves with each wrist anywhere within its stray
true_least = min(CL._gap(CLOSE['left'](dict(a=math.pi / 2, b=1.0 + 0.4 * i / 30 + sa)), CLOSE['right'](dict(a=math.pi / 2, b=1.0 + 0.4 * k / 30 + sb)))
                 for i in range(31) for k in range(31) for sa in (-0.2, 0.0, 0.2) for sb in (-0.2, 0.0, 0.2))
# per-shape levers must stay sound: sampled truth of each sphere's motion per radian against the stated list
worst = {j: [0.0, 0.0, 0.0] for j in 'ab'}
for _ in range(400):
    q = dict(a=rnd.uniform(-3, 3), b=rnd.uniform(-3, 3))
    for j in 'ab':
        q2 = dict(q)
        q2[j] += 1e-6
        for i_, (s1, s2) in enumerate(zip(REACH['left'](q), REACH['left'](q2))):
            worst[j][i_] = max(worst[j][i_], math.dist(s1[0], s2[0]) / 1e-6)
check('a lever may be stated PER SHAPE (a shape is moved only by the joints between it and the base). Two upright arms 0.2 m '
      'apart bend only their wrists farther outward, and only the wrist may stray (0.2 rad): with one lever for the whole arm the ELBOWS, '
      'which the wrist cannot move, are grown too and the plan is flagged (gap %.3f m); with the lever per shape it passes, and a '
      'search over both moves and strays finds the true least gap %.3f m (clearance 0.05). The stated lists bound what each sphere '
      'does (most seen per rad: a %s, b %s against %s and %s). Refused: a list of the wrong length, a figure below 0'
      % (one['may_meet'][0]['gap_m'] if one['may_meet'] else float('nan'), true_least,
         ['%.3f' % v for v in worst['a']], ['%.3f' % v for v in worst['b']], PER['a'], PER['b']),
      not one['ok'] and per['ok'] and true_least >= 0.05
      and all(worst[j][i_] <= PER[j][i_] + 1e-6 for j in 'ab' for i_ in range(3))
      and 'one figure for each' in bad(lambda: go(wr, lever=dict(left=dict(a=[L, L], b=L), right=PER)))
      and 'lever_m' in bad(lambda: go(wr, lever=dict(left=dict(a=[L, -1.0, L], b=L), right=PER))), (one, per, true_least, worst))

print('%d/%d checks passed' % (sum(ok), len(ok)))
if __name__ == '__main__':
    sys.exit(0 if all(ok) else 1)
